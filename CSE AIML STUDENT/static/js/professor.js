/**
 * Professor Portal Views: Attendance + Audit, Marks Entry, Assignments & Projects, Class Analytics.
 */
const ProfessorView = (() => {
  const esc = API.escapeHtml;
  let assignedSubjects = [];

  async function ensureSubjects() {
    assignedSubjects = await API.request("/api/professor/subjects");
    return assignedSubjects;
  }

  function todayIso() {
    return new Date().toISOString().slice(0, 10);
  }

  function currentMonthIso() {
    return new Date().toISOString().slice(0, 7);
  }

  function buildSubjectOptions(subjects, selectedId) {
    if (!subjects.length) return `<option value="">No assigned subjects</option>`;
    return subjects
      .map(
        (s) =>
          `<option value="${s.id}" ${Number(selectedId) === s.id ? "selected" : ""}>Y${s.academic_year} · Sem ${s.semester} · ${esc(s.code)} — ${esc(s.name)}</option>`
      )
      .join("");
  }

  async function renderAttendance(container) {
    await ensureSubjects();
    let activeSubTab = "register";
    let selectedYear = "";
    let selectedSem = "";
    let selectedSubjectId = assignedSubjects[0]?.id || "";
    let selectedDate = todayIso();
    let selectedMonth = currentMonthIso();
    let currentSheet = null;
    let draftStatuses = {};

    container.innerHTML = `
      <div class="card">
        <div class="sub-tabs">
          <button class="sub-tab active" data-subtab="register">Daily Attendance Register</button>
          <button class="sub-tab" data-subtab="monthly">Monthly Attendance Report</button>
          <button class="sub-tab" data-subtab="audits">Attendance Audit History</button>
        </div>
        <div id="prof-att-body"></div>
      </div>
    `;

    const body = container.querySelector("#prof-att-body");
    container.querySelectorAll("[data-subtab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        container.querySelectorAll("[data-subtab]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeSubTab = btn.dataset.subtab;
        renderSubTab();
      });
    });

    function filteredSubjects() {
      return assignedSubjects.filter((s) => {
        if (selectedYear && s.academic_year !== Number(selectedYear)) return false;
        if (selectedSem && s.semester !== Number(selectedSem)) return false;
        return true;
      });
    }

    async function renderSubTab() {
      const subs = filteredSubjects();
      if (subs.length && !subs.some((s) => s.id === Number(selectedSubjectId))) {
        selectedSubjectId = subs[0].id;
      }

      if (activeSubTab === "register") {
        body.innerHTML = `
          <div class="toolbar" style="margin-bottom:1rem;">
            <div class="toolbar-field">
              <label>Academic Year</label>
              <select id="att-yr" class="control-input">
                <option value="">All Assigned Years</option>
                <option value="1" ${selectedYear === "1" ? "selected" : ""}>1st Year</option>
                <option value="2" ${selectedYear === "2" ? "selected" : ""}>2nd Year</option>
                <option value="3" ${selectedYear === "3" ? "selected" : ""}>3rd Year</option>
              </select>
            </div>
            <div class="toolbar-field">
              <label>Semester</label>
              <select id="att-sem" class="control-input">
                <option value="">All Semesters</option>
                ${[1, 2, 3, 4, 5, 6].map((n) => `<option value="${n}" ${selectedSem === String(n) ? "selected" : ""}>Semester ${n}</option>`).join("")}
              </select>
            </div>
            <div class="toolbar-field" style="min-width:260px;flex:1;">
              <label>Subject</label>
              <select id="att-sub" class="control-input">${buildSubjectOptions(subs, selectedSubjectId)}</select>
            </div>
            <div class="toolbar-field">
              <label>Date</label>
              <input id="att-date" type="date" class="control-input" value="${selectedDate}" />
            </div>
            <button id="att-load-btn" class="btn btn-secondary" type="button">Load Sheet</button>
          </div>
          <div id="att-sheet-wrap"><p class="page-subtitle">Loading attendance register...</p></div>
        `;

        body.querySelector("#att-yr").addEventListener("change", (e) => {
          selectedYear = e.target.value;
          renderSubTab();
        });
        body.querySelector("#att-sem").addEventListener("change", (e) => {
          selectedSem = e.target.value;
          renderSubTab();
        });
        body.querySelector("#att-sub").addEventListener("change", (e) => {
          selectedSubjectId = e.target.value;
          loadSheet();
        });
        body.querySelector("#att-date").addEventListener("change", (e) => {
          selectedDate = e.target.value;
          loadSheet();
        });
        body.querySelector("#att-load-btn").addEventListener("click", loadSheet);
        await loadSheet();
      } else if (activeSubTab === "monthly") {
        body.innerHTML = `
          <div class="toolbar" style="margin-bottom:1rem;">
            <div class="toolbar-field" style="min-width:260px;flex:1;">
              <label>Subject</label>
              <select id="mo-sub" class="control-input">${buildSubjectOptions(assignedSubjects, selectedSubjectId)}</select>
            </div>
            <div class="toolbar-field">
              <label>Month</label>
              <input id="mo-month" type="month" class="control-input" value="${selectedMonth}" />
            </div>
            <button id="mo-gen-btn" class="btn btn-primary" type="button">Generate Report</button>
            <button id="mo-csv-btn" class="btn btn-secondary" type="button">Export CSV</button>
          </div>
          <div id="mo-table-wrap"></div>
        `;
        body.querySelector("#mo-gen-btn").addEventListener("click", loadMonthly);
        body.querySelector("#mo-sub").addEventListener("change", (e) => { selectedSubjectId = e.target.value; loadMonthly(); });
        body.querySelector("#mo-month").addEventListener("change", (e) => { selectedMonth = e.target.value; loadMonthly(); });
        body.querySelector("#mo-csv-btn").addEventListener("click", async () => {
          try {
            await API.downloadCsv(
              `/api/reports/attendance-monthly.csv?subject_id=${selectedSubjectId}&month=${selectedMonth}`,
              `attendance_${selectedMonth}.csv`
            );
            App.toast("Monthly attendance CSV downloaded.", "success");
          } catch (err) {
            App.toast(err.message, "error");
          }
        });
        await loadMonthly();
      } else {
        body.innerHTML = `<p class="page-subtitle">Loading audit history...</p>`;
        const audits = await API.request("/api/professor/attendance/audits");
        if (!audits.length) {
          body.innerHTML = `<div class="alert alert-info">No attendance modifications logged yet.</div>`;
          return;
        }
        body.innerHTML = `
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Subject</th><th>Student</th><th>Change</th><th>Reason</th><th>Edited By</th><th>Timestamp</th></tr></thead>
              <tbody>
                ${audits
                  .map(
                    (a) => `<tr>
                      <td>${esc(a.attendance_date)}</td>
                      <td><strong>${esc(a.subject_code)}</strong></td>
                      <td>${esc(a.roll_number)} · ${esc(a.student_name)}</td>
                      <td><span class="badge badge-warning">${esc(a.previous_status)} &rarr; ${esc(a.new_status)}</span></td>
                      <td>${esc(a.reason)}</td>
                      <td>${esc(a.edited_by)}</td>
                      <td>${esc(a.edited_at.slice(0, 16).replace("T", " "))}</td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        `;
      }
    }

    async function loadSheet() {
      const wrap = body.querySelector("#att-sheet-wrap");
      if (!selectedSubjectId || !selectedDate) {
        wrap.innerHTML = `<div class="alert alert-info">Select a subject and date to view students.</div>`;
        return;
      }
      try {
        currentSheet = await API.request(`/api/professor/attendance/sheet?subject_id=${selectedSubjectId}&attendance_date=${selectedDate}`);
        draftStatuses = {};
        currentSheet.students.forEach((st) => {
          draftStatuses[st.student_id] = { status: st.status, remarks: st.remarks || "" };
        });
        renderSheetRows(wrap);
      } catch (err) {
        wrap.innerHTML = `<div class="alert alert-error">${esc(err.message)}</div>`;
      }
    }

    function renderSheetRows(wrap) {
      const isEdit = currentSheet.already_saved_for_date;
      wrap.innerHTML = `
        <div class="card-header" style="margin-top:0.5rem;">
          <div>
            <strong>${esc(currentSheet.subject.code)} — ${esc(currentSheet.subject.name)}</strong>
            <span class="badge ${isEdit ? "badge-warning" : "badge-info"}" style="margin-left:0.5rem;">
              ${isEdit ? "Saved Record (Editing Audited)" : "New Daily Sheet"}
            </span>
          </div>
          <div style="display:flex;gap:0.5rem;flex-wrap:wrap;">
            <button id="mark-all-present" class="btn btn-secondary btn-sm" type="button">Mark All Present</button>
            <button id="save-att-btn" class="btn btn-primary btn-sm" type="button">Save Daily Attendance</button>
          </div>
        </div>
        ${isEdit ? `
          <div class="field" style="margin-bottom:0.85rem;">
            <span>Audit Reason (Required if changing any previously saved status)</span>
            <input id="att-edit-reason" type="text" placeholder="e.g. Approved On Duty slip for AI Symposium" />
          </div>` : ""}
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Roll No</th>
                <th>Student Name</th>
                <th>Sec</th>
                <th>Overall Subject %</th>
                <th>Mark Status</th>
                <th>Remarks</th>
                <th>Profile</th>
              </tr>
            </thead>
            <tbody>
              ${currentSheet.students
                .map((st) => {
                  const cur = draftStatuses[st.student_id]?.status || "Present";
                  const pctBadge = st.attendance_pct >= 75 ? "badge-success" : st.attendance_pct >= 65 ? "badge-warning" : "badge-danger";
                  return `<tr>
                    <td><strong>${esc(st.roll_number)}</strong></td>
                    <td>${esc(st.full_name)}</td>
                    <td>${esc(st.section)}</td>
                    <td><span class="badge ${pctBadge}">${st.attendance_pct}% (${st.attended_classes}/${st.total_classes})</span></td>
                    <td>
                      <div class="att-toggle-group" data-stu="${st.student_id}">
                        ${["Present", "Absent", "On Duty"]
                          .map((opt) => {
                            const cls = cur === opt ? `active-${opt.replace(" ", "")}` : "";
                            return `<button type="button" class="att-pill ${cls}" data-status="${opt}">${opt}</button>`;
                          })
                          .join("")}
                      </div>
                    </td>
                    <td><input type="text" class="control-input att-rem-input" data-stu="${st.student_id}" value="${esc(draftStatuses[st.student_id]?.remarks || "")}" placeholder="Optional note" style="min-width:130px;padding:0.3rem 0.5rem;font-size:0.8rem;" /></td>
                    <td><button type="button" class="btn btn-secondary btn-sm view-stu-att" data-stu="${st.student_id}">Details</button></td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      `;

      wrap.querySelectorAll(".att-toggle-group .att-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          const group = btn.closest(".att-toggle-group");
          const sid = Number(group.dataset.stu);
          const newStatus = btn.dataset.status;
          draftStatuses[sid].status = newStatus;
          group.querySelectorAll(".att-pill").forEach((p) => {
            p.className = "att-pill";
            if (p.dataset.status === newStatus) {
              p.classList.add(`active-${newStatus.replace(" ", "")}`);
            }
          });
        });
      });

      wrap.querySelectorAll(".att-rem-input").forEach((inp) => {
        inp.addEventListener("input", () => {
          draftStatuses[Number(inp.dataset.stu)].remarks = inp.value;
        });
      });

      wrap.querySelector("#mark-all-present").addEventListener("click", () => {
        Object.keys(draftStatuses).forEach((sid) => { draftStatuses[sid].status = "Present"; });
        renderSheetRows(wrap);
      });

      wrap.querySelector("#save-att-btn").addEventListener("click", async () => {
        const reasonInput = wrap.querySelector("#att-edit-reason");
        const payload = {
          subject_id: Number(selectedSubjectId),
          attendance_date: selectedDate,
          edit_reason: reasonInput ? reasonInput.value.trim() : null,
          entries: currentSheet.students.map((st) => ({
            student_id: st.student_id,
            status: draftStatuses[st.student_id].status,
            remarks: draftStatuses[st.student_id].remarks || null,
          })),
        };
        try {
          const res = await API.request("/api/professor/attendance/save", {
            method: "POST",
            body: JSON.stringify(payload),
          });
          App.toast(`Attendance saved (${res.created} new, ${res.updated} updated).`, "success");
          await loadSheet();
        } catch (err) {
          App.toast(err.message, "error");
        }
      });

      wrap.querySelectorAll(".view-stu-att").forEach((btn) => {
        btn.addEventListener("click", () => openStudentAttendanceModal(Number(btn.dataset.stu)));
      });
    }

    async function loadMonthly() {
      const wrap = body.querySelector("#mo-table-wrap");
      if (!selectedSubjectId || !selectedMonth) return;
      try {
        const rep = await API.request(`/api/professor/attendance/monthly-report?subject_id=${selectedSubjectId}&month=${selectedMonth}`);
        wrap.innerHTML = `
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>Roll No</th><th>Student Name</th><th>Sec</th><th>Present</th><th>On Duty</th><th>Absent</th><th>Total</th><th>Attendance %</th><th>Status</th></tr>
              </thead>
              <tbody>
                ${rep.rows
                  .map((r) => {
                    const b = r.eligibility === "Eligible" ? "badge-success" : r.eligibility === "Warning" ? "badge-warning" : "badge-danger";
                    return `<tr>
                      <td><strong>${esc(r.roll_number)}</strong></td>
                      <td>${esc(r.full_name)}</td>
                      <td>${esc(r.section)}</td>
                      <td>${r.present}</td>
                      <td>${r.on_duty}</td>
                      <td>${r.absent}</td>
                      <td>${r.total_classes}</td>
                      <td><strong>${r.attendance_pct}%</strong></td>
                      <td><span class="badge ${b}">${esc(r.eligibility)}</span></td>
                    </tr>`;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
        `;
      } catch (err) {
        wrap.innerHTML = `<div class="alert alert-error">${esc(err.message)}</div>`;
      }
    }

    await renderSubTab();
  }

  async function openStudentAttendanceModal(studentId) {
    try {
      const data = await API.request(`/api/professor/attendance/student/${studentId}`);
      const html = `
        <p style="margin-bottom:0.85rem;"><strong>${esc(data.student.roll_number)} · ${esc(data.student.full_name)}</strong> (Year ${data.student.academic_year}, Sem ${data.student.current_semester}, Sec ${esc(data.student.section)})</p>
        <h4 style="margin-bottom:0.45rem;">Subject-wise Attendance</h4>
        <div class="table-wrap" style="margin-bottom:1rem;">
          <table>
            <thead><tr><th>Code</th><th>Subject</th><th>Attended</th><th>%</th></tr></thead>
            <tbody>
              ${data.subject_breakdown
                .map((s) => `<tr><td>${esc(s.code)}</td><td>${esc(s.name)}</td><td>${s.attended}/${s.total}</td><td><strong>${s.attendance_pct}%</strong></td></tr>`)
                .join("")}
            </tbody>
          </table>
        </div>
        <h4 style="margin-bottom:0.45rem;">Recent Daily Logs</h4>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Date</th><th>Subject</th><th>Status</th><th>Remarks</th></tr></thead>
            <tbody>
              ${data.recent_logs
                .slice(0, 12)
                .map((l) => `<tr><td>${esc(l.date)}</td><td>${esc(l.subject_code)}</td><td><span class="badge ${l.status === "Absent" ? "badge-danger" : "badge-success"}">${esc(l.status)}</span></td><td>${esc(l.remarks)}</td></tr>`)
                .join("")}
            </tbody>
          </table>
        </div>
      `;
      App.openModal("Individual Student Attendance", html);
    } catch (err) {
      App.toast(err.message, "error");
    }
  }

  function calcTotalAndGrade(i1, i2, asg, lab, ext) {
    const total = Math.min(100, Math.round((((i1 + i2) / 2) + asg + lab + ext) * 100) / 100);
    const scale = [
      [90, "O"], [80, "A+"], [70, "A"], [60, "B+"], [50, "B"], [40, "C"], [0, "F"],
    ];
    const grade = scale.find(([cutoff]) => total >= cutoff)?.[1] || "F";
    return { total, grade };
  }

  async function renderMarks(container) {
    await ensureSubjects();
    let selectedSubjectId = assignedSubjects[0]?.id || "";

    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div class="toolbar" style="flex:1;">
            <div class="toolbar-field" style="min-width:280px;flex:1;">
              <label>Select Subject for Marks Entry</label>
              <select id="marks-sub" class="control-input">${buildSubjectOptions(assignedSubjects, selectedSubjectId)}</select>
            </div>
            <div class="toolbar-field" style="min-width:220px;">
              <label>Audit Note</label>
              <input id="marks-audit-note" type="text" class="control-input" value="Internal & External Examination Update" />
            </div>
          </div>
          <button id="save-marks-btn" class="btn btn-primary" type="button">Save Examination Marks</button>
        </div>
        <div id="marks-table-wrap"><p class="page-subtitle">Loading marks sheet...</p></div>
      </div>
    `;

    const wrap = container.querySelector("#marks-table-wrap");
    let sheetData = null;

    async function loadMarks() {
      if (!selectedSubjectId) {
        wrap.innerHTML = `<div class="alert alert-info">No subjects assigned.</div>`;
        return;
      }
      sheetData = await API.request(`/api/professor/marks/sheet?subject_id=${selectedSubjectId}`);
      wrap.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Roll No</th>
                <th>Student Name</th>
                <th>IA-1 (20)</th>
                <th>IA-2 (20)</th>
                <th>Assign (10)</th>
                <th>Lab (10)</th>
                <th>External (60)</th>
                <th>Total (100)</th>
                <th>Grade</th>
              </tr>
            </thead>
            <tbody>
              ${sheetData.students
                .map(
                  (st) => `<tr data-stu="${st.student_id}">
                    <td><strong>${esc(st.roll_number)}</strong></td>
                    <td>${esc(st.full_name)}</td>
                    <td><input type="number" step="0.5" min="0" max="20" class="num-input m-i1" value="${st.internal_1}" /></td>
                    <td><input type="number" step="0.5" min="0" max="20" class="num-input m-i2" value="${st.internal_2}" /></td>
                    <td><input type="number" step="0.5" min="0" max="10" class="num-input m-asg" value="${st.assignment_score}" /></td>
                    <td><input type="number" step="0.5" min="0" max="10" class="num-input m-lab" value="${st.lab_score}" /></td>
                    <td><input type="number" step="0.5" min="0" max="60" class="num-input m-ext" value="${st.external_marks}" /></td>
                    <td class="m-total"><strong>${st.total_marks}</strong></td>
                    <td class="m-grade"><span class="badge ${st.grade === "F" ? "badge-danger" : "badge-success"}">${esc(st.grade)}</span></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `;

      wrap.querySelectorAll("tr[data-stu] input").forEach((inp) => {
        inp.addEventListener("input", () => {
          const row = inp.closest("tr");
          const i1 = Number(row.querySelector(".m-i1").value) || 0;
          const i2 = Number(row.querySelector(".m-i2").value) || 0;
          const asg = Number(row.querySelector(".m-asg").value) || 0;
          const lab = Number(row.querySelector(".m-lab").value) || 0;
          const ext = Number(row.querySelector(".m-ext").value) || 0;
          const { total, grade } = calcTotalAndGrade(i1, i2, asg, lab, ext);
          row.querySelector(".m-total").innerHTML = `<strong>${total}</strong>`;
          row.querySelector(".m-grade").innerHTML = `<span class="badge ${grade === "F" ? "badge-danger" : "badge-success"}">${grade}</span>`;
        });
      });
    }

    container.querySelector("#marks-sub").addEventListener("change", (e) => {
      selectedSubjectId = e.target.value;
      loadMarks();
    });

    container.querySelector("#save-marks-btn").addEventListener("click", async () => {
      const entries = [];
      wrap.querySelectorAll("tr[data-stu]").forEach((row) => {
        entries.push({
          student_id: Number(row.dataset.stu),
          internal_1: Number(row.querySelector(".m-i1").value) || 0,
          internal_2: Number(row.querySelector(".m-i2").value) || 0,
          assignment_score: Number(row.querySelector(".m-asg").value) || 0,
          lab_score: Number(row.querySelector(".m-lab").value) || 0,
          external_marks: Number(row.querySelector(".m-ext").value) || 0,
        });
      });
      try {
        const res = await API.request("/api/professor/marks/save", {
          method: "POST",
          body: JSON.stringify({
            subject_id: Number(selectedSubjectId),
            edit_details: container.querySelector("#marks-audit-note").value.trim() || "Marks updated",
            entries,
          }),
        });
        App.toast(`Marks saved (${res.created} created, ${res.updated} updated).`, "success");
        await loadMarks();
      } catch (err) {
        App.toast(err.message, "error");
      }
    });

    await loadMarks();
  }

  async function renderAssignmentsAndProjects(container) {
    await ensureSubjects();
    const [assignments, projects] = await Promise.all([
      API.request("/api/professor/assignments"),
      API.request("/api/professor/projects"),
    ]);

    container.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Publish New Assignment</h3></div>
          <form id="create-asg-form" class="login-form">
            <label class="field">
              <span>Subject</span>
              <select id="asg-sub" required>${buildSubjectOptions(assignedSubjects, assignedSubjects[0]?.id)}</select>
            </label>
            <label class="field">
              <span>Assignment Title</span>
              <input id="asg-title" type="text" required placeholder="e.g. Backpropagation from Scratch" />
            </label>
            <label class="field">
              <span>Instructions</span>
              <textarea id="asg-desc" rows="2" required placeholder="Dataset, metrics, and notebook deliverables"></textarea>
            </label>
            <div class="grid-2">
              <label class="field"><span>Due Date</span><input id="asg-due" type="date" required value="${todayIso()}" /></label>
              <label class="field"><span>Max Marks</span><input id="asg-max" type="number" step="0.5" value="10" required /></label>
            </div>
            <button type="submit" class="btn btn-primary">Publish Assignment</button>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Published Assignments (${assignments.length})</h3></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Subject</th><th>Title</th><th>Due</th><th>Submissions</th><th>Action</th></tr></thead>
              <tbody>
                ${assignments
                  .map(
                    (a) => `<tr>
                      <td><strong>${esc(a.subject_code)}</strong></td>
                      <td>${esc(a.title)}</td>
                      <td>${esc(a.due_date)}</td>
                      <td><span class="badge badge-info">${a.graded_count}/${a.submission_count} graded</span></td>
                      <td><button class="btn btn-secondary btn-sm grade-asg-btn" data-id="${a.id}" type="button">Review</button></td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Student Projects Evaluation</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Student</th><th>Subject</th><th>Project Title &amp; Domain</th><th>Tech Stack</th><th>Status</th><th>Score</th><th>Action</th></tr></thead>
            <tbody>
              ${projects
                .map(
                  (p) => `<tr>
                    <td><strong>${esc(p.roll_number)}</strong><br/><span class="page-subtitle">${esc(p.student_name)}</span></td>
                    <td>${esc(p.subject_code)}</td>
                    <td><strong>${esc(p.title)}</strong><br/><span class="page-subtitle">${esc(p.domain)}</span></td>
                    <td>${esc(p.tech_stack)}</td>
                    <td><span class="badge ${p.status === "Evaluated" ? "badge-success" : "badge-warning"}">${esc(p.status)}</span></td>
                    <td><strong>${p.score !== null ? p.score + "/100" : "—"}</strong></td>
                    <td><button class="btn btn-secondary btn-sm eval-proj-btn" data-id="${p.id}" data-score="${p.score ?? 80}" data-rem="${esc(p.faculty_remarks)}" type="button">Evaluate</button></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    container.querySelector("#create-asg-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await API.request("/api/professor/assignments", {
          method: "POST",
          body: JSON.stringify({
            subject_id: Number(container.querySelector("#asg-sub").value),
            title: container.querySelector("#asg-title").value,
            description: container.querySelector("#asg-desc").value,
            due_date: container.querySelector("#asg-due").value,
            max_marks: Number(container.querySelector("#asg-max").value),
          }),
        });
        App.toast("Assignment published!", "success");
        await renderAssignmentsAndProjects(container);
      } catch (err) {
        App.toast(err.message, "error");
      }
    });

    container.querySelectorAll(".grade-asg-btn").forEach((btn) => {
      btn.addEventListener("click", () => openSubmissionsModal(Number(btn.dataset.id), container));
    });

    container.querySelectorAll(".eval-proj-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pid = Number(btn.dataset.id);
        App.openModal(
          "Evaluate Student Project",
          `<form id="eval-proj-form" class="login-form">
            <label class="field"><span>Score (out of 100)</span><input id="ep-score" type="number" step="0.5" min="0" max="100" value="${esc(btn.dataset.score)}" required /></label>
            <label class="field"><span>Faculty Remarks</span><textarea id="ep-rem" rows="3">${esc(btn.dataset.rem)}</textarea></label>
            <button type="submit" class="btn btn-primary">Save Evaluation</button>
          </form>`
        );
        document.querySelector("#eval-proj-form").addEventListener("submit", async (ev) => {
          ev.preventDefault();
          try {
            await API.request(`/api/professor/projects/${pid}/evaluate`, {
              method: "POST",
              body: JSON.stringify({
                score: Number(document.querySelector("#ep-score").value),
                status: "Evaluated",
                faculty_remarks: document.querySelector("#ep-rem").value,
              }),
            });
            App.closeModal();
            App.toast("Project evaluation saved.", "success");
            await renderAssignmentsAndProjects(container);
          } catch (err) {
            App.toast(err.message, "error");
          }
        });
      });
    });
  }

  async function openSubmissionsModal(assignmentId, parentContainer) {
    try {
      const data = await API.request(`/api/professor/assignments/${assignmentId}/submissions`);
      if (!data.submissions.length) {
        App.openModal(data.assignment.title, `<div class="alert alert-info">No student submissions yet.</div>`);
        return;
      }
      const rows = data.submissions
        .map(
          (s) => `<div style="border:1px solid var(--border);border-radius:10px;padding:0.85rem;margin-bottom:0.75rem;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem;">
              <strong>${esc(s.roll_number)} · ${esc(s.student_name)}</strong>
              <span class="badge ${s.status === "Graded" ? "badge-success" : "badge-info"}">${esc(s.status)}</span>
            </div>
            <p style="font-size:0.85rem;margin-bottom:0.5rem;">${esc(s.submission_text)}</p>
            <div style="display:flex;gap:0.5rem;align-items:center;flex-wrap:wrap;">
              <input type="number" step="0.5" min="0" max="${data.assignment.max_marks}" class="num-input sub-mark" data-sub="${s.id}" value="${s.marks_awarded ?? ""}" placeholder="/${data.assignment.max_marks}" />
              <input type="text" class="control-input sub-fb" data-sub="${s.id}" value="${esc(s.feedback)}" placeholder="Feedback" style="flex:1;min-width:160px;padding:0.35rem 0.6rem;" />
              <button type="button" class="btn btn-primary btn-sm save-sub-grade" data-sub="${s.id}">Grade</button>
            </div>
          </div>`
        )
        .join("");
      App.openModal(`Submissions: ${data.assignment.title}`, rows);

      document.querySelectorAll(".save-sub-grade").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const sid = Number(btn.dataset.sub);
          const markVal = document.querySelector(`.sub-mark[data-sub="${sid}"]`).value;
          const fbVal = document.querySelector(`.sub-fb[data-sub="${sid}"]`).value;
          try {
            await API.request(`/api/professor/submissions/${sid}/grade`, {
              method: "POST",
              body: JSON.stringify({ marks_awarded: Number(markVal), feedback: fbVal }),
            });
            App.toast("Submission graded.", "success");
            await renderAssignmentsAndProjects(parentContainer);
          } catch (err) {
            App.toast(err.message, "error");
          }
        });
      });
    } catch (err) {
      App.toast(err.message, "error");
    }
  }

  async function renderAnalytics(container) {
    const data = await API.request("/api/professor/analytics");
    container.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Assigned Subjects</div>
          <div class="kpi-value">${data.subjects.length}</div>
          <div class="kpi-sub">CSE (AI &amp; ML)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Cohort Students</div>
          <div class="kpi-value">${data.cohort_students.length}</div>
          <div class="kpi-sub">Across your assigned years</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">At-Risk Watchlist</div>
          <div class="kpi-value">${data.at_risk_students.length}</div>
          <div class="kpi-sub">Moderate / High / Critical</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">ML Model CV-R&sup2;</div>
          <div class="kpi-value">${data.regression_metrics.cv_r2}</div>
          <div class="kpi-sub">MAE: ${data.regression_metrics.mae} pts</div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Subject Average Score &amp; Pass Rate</h3></div>
          <div id="prof-sub-chart" class="chart-box"></div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Subject Performance &amp; Correlation</h3></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Subject</th><th>Avg Score</th><th>Pass %</th><th>Diff Index</th><th>Att-Score r</th></tr></thead>
              <tbody>
                ${data.subjects
                  .map(
                    (s) => `<tr>
                      <td><strong>${esc(s.code)}</strong><br/><span class="page-subtitle">${esc(s.name)}</span></td>
                      <td>${s.avg_score}</td>
                      <td><span class="badge ${s.pass_rate >= 85 ? "badge-success" : "badge-warning"}">${s.pass_rate}%</span></td>
                      <td>${s.difficulty_index}</td>
                      <td><strong>${s.attendance_score_corr}</strong></td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">ML Early-Warning At-Risk Students</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Roll No</th><th>Student</th><th>Year</th><th>Attendance</th><th>Score</th><th>Risk Prob</th><th>Tier</th><th>Primary Driver</th></tr></thead>
            <tbody>
              ${data.at_risk_students
                .map((s) => {
                  const b = s.risk_tier === "Critical" || s.risk_tier === "High" ? "badge-danger" : "badge-warning";
                  return `<tr>
                    <td><strong>${esc(s.roll_number)}</strong></td>
                    <td>${esc(s.full_name)}</td>
                    <td>Y${s.academic_year}</td>
                    <td>${s.attendance_pct}%</td>
                    <td>${s.overall_score}</td>
                    <td><strong>${s.risk_probability}%</strong></td>
                    <td><span class="badge ${b}">${esc(s.risk_tier)}</span></td>
                    <td>${esc(s.risk_drivers[0] || "")}</td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    Charts.renderBarChart(
      container.querySelector("#prof-sub-chart"),
      data.subjects.map((s) => ({
        label: s.name,
        shortLabel: s.code,
        value: s.avg_score,
        color: s.avg_score >= 75 ? "#10b981" : "#4f46e5",
      }))
    );
  }

  return {
    renderAttendance,
    renderMarks,
    renderAssignmentsAndProjects,
    renderAnalytics,
  };
})();
