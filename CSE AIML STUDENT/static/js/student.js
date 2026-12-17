/**
 * Student Portal Views: Overview + ML Insights, Attendance Tracker, Marks & Transcript, Assignments & Projects, What-If Simulator.
 */
const StudentView = (() => {
  const esc = API.escapeHtml;

  async function renderOverview(container) {
    const data = await API.request("/api/student/dashboard");
    const { profile, kpis, ml_insights } = data;
    const riskClass =
      ml_insights.risk_tier === "Low" ? "badge-success" : ml_insights.risk_tier === "Moderate" ? "badge-warning" : "badge-danger";

    container.innerHTML = `
      <div class="alert alert-info">
        <strong>${esc(profile.roll_number)} · ${esc(profile.full_name)}</strong> —
        Year ${profile.academic_year}, Semester ${profile.current_semester} (Sec ${esc(profile.section)}, Batch ${esc(profile.batch)}) ·
        Faculty Mentor: <strong>${esc(profile.mentor_name)}</strong>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Cumulative CGPA</div>
          <div class="kpi-value">${kpis.cgpa}</div>
          <div class="kpi-sub">Current SGPA: ${kpis.current_sgpa}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Attendance</div>
          <div class="kpi-value">${kpis.attendance_pct}%</div>
          <div class="kpi-sub">${kpis.attended_classes}/${kpis.total_classes} sessions</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Cohort Rank</div>
          <div class="kpi-value">#${kpis.year_rank} <span style="font-size:0.9rem;color:var(--text-muted);">/ ${kpis.year_cohort_size}</span></div>
          <div class="kpi-sub">${kpis.percentile_rank}th percentile (z=${kpis.z_score})</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">ML Predicted Score</div>
          <div class="kpi-value">${ml_insights.predicted_score}</div>
          <div class="kpi-sub">Actual Avg: ${kpis.overall_score}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Academic Risk Tier</div>
          <div class="kpi-value"><span class="badge ${riskClass}" style="font-size:0.95rem;">${esc(ml_insights.risk_tier)}</span></div>
          <div class="kpi-sub">Cluster: ${esc(ml_insights.cluster_label)}</div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">ML Explainability &amp; Risk Drivers</h3></div>
          <ul class="insight-list">
            ${ml_insights.risk_drivers.map((d) => `<li>${esc(d)}</li>`).join("")}
          </ul>
          <h4 style="margin:1rem 0 0.5rem;">Recommended Study Actions</h4>
          <ul class="insight-list">
            ${ml_insights.recommendations.map((r) => `<li style="border-left-color:var(--success);">${esc(r)}</li>`).join("")}
          </ul>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Performance Pillar Breakdown</h3></div>
          <div id="stu-pillar-chart" class="chart-box"></div>
        </div>
      </div>
    `;

    Charts.renderBarChart(
      container.querySelector("#stu-pillar-chart"),
      [
        { label: "Attendance", shortLabel: "Attend %", value: kpis.attendance_pct, color: "#06b6d4" },
        { label: "Internal Exams", shortLabel: "Internals", value: ml_insights.internal_avg_pct, color: "#4f46e5" },
        { label: "Assignments", shortLabel: "Assign", value: ml_insights.assignment_pct, color: "#8b5cf6" },
        { label: "Course Projects", shortLabel: "Projects", value: ml_insights.project_score, color: "#10b981" },
      ]
    );
  }

  async function renderAttendance(container) {
    const data = await API.request("/api/student/attendance");
    container.innerHTML = `
      <div class="card">
        <div class="card-header"><h3 class="card-title">Subject-wise Attendance &amp; 75% Eligibility Tracker</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Code</th><th>Subject</th><th>Present</th><th>On Duty</th><th>Absent</th><th>Total</th><th>%</th><th>Guidance</th></tr></thead>
            <tbody>
              ${data.subjects
                .map((s) => {
                  const b = s.status_tier === "Eligible" ? "badge-success" : s.status_tier === "Warning" ? "badge-warning" : "badge-danger";
                  return `<tr>
                    <td><strong>${esc(s.code)}</strong></td>
                    <td>${esc(s.name)}</td>
                    <td>${s.present}</td>
                    <td>${s.on_duty}</td>
                    <td>${s.absent}</td>
                    <td>${s.total}</td>
                    <td><span class="badge ${b}">${s.attendance_pct}%</span></td>
                    <td>${esc(s.guidance)}</td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Recent Daily Attendance History</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Date</th><th>Subject</th><th>Status</th><th>Remarks</th></tr></thead>
            <tbody>
              ${data.recent_logs
                .map((l) => `<tr>
                  <td>${esc(l.date)}</td>
                  <td><strong>${esc(l.subject_code)}</strong> · ${esc(l.subject_name)}</td>
                  <td><span class="badge ${l.status === "Absent" ? "badge-danger" : l.status === "On Duty" ? "badge-info" : "badge-success"}">${esc(l.status)}</span></td>
                  <td>${esc(l.remarks)}</td>
                </tr>`)
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  async function renderMarks(container) {
    const data = await API.request("/api/student/marks");
    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Semester SGPA Progression</h3>
          <button id="dl-transcript-btn" class="btn btn-secondary btn-sm" type="button">Export Transcript CSV</button>
        </div>
        <div id="stu-sgpa-chart" class="chart-box"></div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Detailed Examination Transcript</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Sem</th><th>Subject</th><th>Cr</th><th>IA-1 (20)</th><th>IA-2 (20)</th><th>Assign (10)</th><th>Lab (10)</th><th>Ext (60)</th><th>Total (100)</th><th>Grade</th></tr></thead>
            <tbody>
              ${data.marks
                .map(
                  (m) => `<tr>
                    <td>Sem ${m.semester}</td>
                    <td><strong>${esc(m.code)}</strong> · ${esc(m.name)}</td>
                    <td>${m.credits}</td>
                    <td>${m.internal_1}</td>
                    <td>${m.internal_2}</td>
                    <td>${m.assignment_score}</td>
                    <td>${m.lab_score}</td>
                    <td>${m.external_marks}</td>
                    <td><strong>${m.total_marks}</strong></td>
                    <td><span class="badge ${m.grade === "F" ? "badge-danger" : "badge-success"}">${esc(m.grade)}</span></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    Charts.renderLineChart(
      container.querySelector("#stu-sgpa-chart"),
      data.sgpa_trend.map((t) => ({ label: `Sem ${t.semester}`, value: t.sgpa })),
      { minValue: 4, maxValue: 10, color: "#4f46e5" }
    );

    container.querySelector("#dl-transcript-btn").addEventListener("click", async () => {
      try {
        await API.downloadCsv("/api/reports/student-transcript.csv", "my_transcript.csv");
        App.toast("Transcript CSV downloaded.", "success");
      } catch (err) {
        App.toast(err.message, "error");
      }
    });
  }

  async function renderAssignmentsAndProjects(container) {
    const [assignments, projData] = await Promise.all([
      API.request("/api/student/assignments"),
      API.request("/api/student/projects"),
    ]);

    container.innerHTML = `
      <div class="card">
        <div class="card-header"><h3 class="card-title">Course Assignments</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Subject</th><th>Title</th><th>Due Date</th><th>Status</th><th>Score</th><th>Action</th></tr></thead>
            <tbody>
              ${assignments
                .map(
                  (a) => `<tr>
                    <td><strong>${esc(a.subject_code)}</strong></td>
                    <td><strong>${esc(a.title)}</strong><br/><span class="page-subtitle">${esc(a.description)}</span></td>
                    <td>${esc(a.due_date)}</td>
                    <td><span class="badge ${a.status === "Graded" ? "badge-success" : a.status === "Submitted" ? "badge-info" : "badge-warning"}">${esc(a.status)}</span></td>
                    <td>${a.marks_awarded !== null ? `<strong>${a.marks_awarded}/${a.max_marks}</strong>` : "Pending"}</td>
                    <td><button class="btn btn-primary btn-sm submit-asg-btn" data-id="${a.id}" data-title="${esc(a.title)}" data-text="${esc(a.submission_text)}" data-url="${esc(a.artifact_url)}" type="button">${a.status === "Pending" ? "Submit" : "Update"}</button></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Register Academic Project</h3></div>
          <form id="stu-proj-form" class="login-form">
            <label class="field"><span>Project Title</span><input id="sp-title" type="text" required placeholder="e.g. Transformer Resume Ranker" /></label>
            <div class="grid-2">
              <label class="field"><span>Domain</span><input id="sp-domain" type="text" required placeholder="NLP / Vision / Data Science" /></label>
              <label class="field"><span>Linked Subject</span>
                <select id="sp-sub">
                  <option value="">Department Capstone</option>
                  ${projData.subjects.map((s) => `<option value="${s.id}">${esc(s.code)} — ${esc(s.name)}</option>`).join("")}
                </select>
              </label>
            </div>
            <label class="field"><span>Tech Stack</span><input id="sp-stack" type="text" required placeholder="PyTorch, FastAPI, Scikit-Learn" /></label>
            <label class="field"><span>Project Summary</span><textarea id="sp-sum" rows="2" required placeholder="Dataset, model architecture, and evaluation approach"></textarea></label>
            <label class="field"><span>GitHub / Demo URL</span><input id="sp-url" type="url" placeholder="https://github.com/..." /></label>
            <button type="submit" class="btn btn-primary">Add Project</button>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">My Project Portfolio (${projData.projects.length})</h3></div>
          <div style="display:flex;flex-direction:column;gap:0.75rem;">
            ${projData.projects
              .map(
                (p) => `<div style="border:1px solid var(--border);border-radius:10px;padding:0.85rem;">
                  <div style="display:flex;justify-content:space-between;align-items:center;">
                    <strong>${esc(p.title)}</strong>
                    <span class="badge ${p.status === "Evaluated" ? "badge-success" : "badge-info"}">${esc(p.status)}${p.score !== null ? ` · ${p.score}/100` : ""}</span>
                  </div>
                  <div class="page-subtitle" style="margin:0.25rem 0;">${esc(p.domain)} · ${esc(p.tech_stack)}</div>
                  <p style="font-size:0.84rem;">${esc(p.summary)}</p>
                  ${p.faculty_remarks ? `<div style="margin-top:0.4rem;font-size:0.8rem;color:#047857;"><strong>Faculty Remarks:</strong> ${esc(p.faculty_remarks)}</div>` : ""}
                </div>`
              )
              .join("")}
          </div>
        </div>
      </div>
    `;

    container.querySelectorAll(".submit-asg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const aid = Number(btn.dataset.id);
        App.openModal(
          `Submit: ${btn.dataset.title}`,
          `<form id="stu-submit-asg" class="login-form">
            <label class="field"><span>Implementation Summary / Notes</span><textarea id="sub-txt" rows="4" required>${esc(btn.dataset.text)}</textarea></label>
            <label class="field"><span>GitHub / Colab URL</span><input id="sub-url" type="url" value="${esc(btn.dataset.url)}" placeholder="https://github.com/..." /></label>
            <button type="submit" class="btn btn-primary">Submit Assignment</button>
          </form>`
        );
        document.querySelector("#stu-submit-asg").addEventListener("submit", async (ev) => {
          ev.preventDefault();
          try {
            await API.request(`/api/student/assignments/${aid}/submit`, {
              method: "POST",
              body: JSON.stringify({
                submission_text: document.querySelector("#sub-txt").value,
                artifact_url: document.querySelector("#sub-url").value || null,
              }),
            });
            App.closeModal();
            App.toast("Assignment submitted!", "success");
            await renderAssignmentsAndProjects(container);
          } catch (err) {
            App.toast(err.message, "error");
          }
        });
      });
    });

    container.querySelector("#stu-proj-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const subVal = container.querySelector("#sp-sub").value;
        await API.request("/api/student/projects", {
          method: "POST",
          body: JSON.stringify({
            subject_id: subVal ? Number(subVal) : null,
            title: container.querySelector("#sp-title").value,
            domain: container.querySelector("#sp-domain").value,
            tech_stack: container.querySelector("#sp-stack").value,
            summary: container.querySelector("#sp-sum").value,
            repo_url: container.querySelector("#sp-url").value || null,
          }),
        });
        App.toast("Project added to portfolio!", "success");
        await renderAssignmentsAndProjects(container);
      } catch (err) {
        App.toast(err.message, "error");
      }
    });
  }

  async function renderSimulator(container) {
    const dash = await API.request("/api/student/dashboard");
    const initAtt = Math.round(dash.kpis.attendance_pct || 80);
    const initInt = Math.round(dash.ml_insights.internal_avg_pct || 75);
    const initAsg = Math.round(dash.ml_insights.assignment_pct || 80);
    const initProj = Math.round(dash.ml_insights.project_score || 80);

    container.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Interactive ML What-If Score Simulator</h3></div>
          <p class="page-subtitle" style="margin-bottom:1rem;">Adjust your target metrics to simulate your Ridge Regression Final Score &amp; Logistic Risk Probability.</p>
          <div class="login-form">
            <label class="field">
              <span>Projected Attendance: <strong id="val-att">${initAtt}%</strong></span>
              <input id="sim-att" type="range" min="40" max="100" value="${initAtt}" />
            </label>
            <label class="field">
              <span>Internal Exams Average: <strong id="val-int">${initInt}%</strong></span>
              <input id="sim-int" type="range" min="25" max="100" value="${initInt}" />
            </label>
            <label class="field">
              <span>Assignments &amp; Labs: <strong id="val-asg">${initAsg}%</strong></span>
              <input id="sim-asg" type="range" min="30" max="100" value="${initAsg}" />
            </label>
            <label class="field">
              <span>Project Score: <strong id="val-proj">${initProj}/100</strong></span>
              <input id="sim-proj" type="range" min="40" max="100" value="${initProj}" />
            </label>
            <button id="run-sim-btn" class="btn btn-primary" type="button">Run ML Prediction</button>
          </div>
        </div>
        <div class="card" id="sim-output-card">
          <div class="card-header"><h3 class="card-title">Predicted Outcome</h3></div>
          <div id="sim-result-body"><p class="page-subtitle">Running initial baseline...</p></div>
        </div>
      </div>
    `;

    const attEl = container.querySelector("#sim-att");
    const intEl = container.querySelector("#sim-int");
    const asgEl = container.querySelector("#sim-asg");
    const projEl = container.querySelector("#sim-proj");

    const syncLabels = () => {
      container.querySelector("#val-att").textContent = `${attEl.value}%`;
      container.querySelector("#val-int").textContent = `${intEl.value}%`;
      container.querySelector("#val-asg").textContent = `${asgEl.value}%`;
      container.querySelector("#val-proj").textContent = `${projEl.value}/100`;
    };

    [attEl, intEl, asgEl, projEl].forEach((el) => el.addEventListener("input", syncLabels));

    async function runSim() {
      syncLabels();
      const res = await API.request("/api/student/simulate", {
        method: "POST",
        body: JSON.stringify({
          attendance_pct: Number(attEl.value),
          internal_avg_pct: Number(intEl.value),
          assignment_pct: Number(asgEl.value),
          project_score: Number(projEl.value),
        }),
      });
      const b = res.risk_tier === "Low" ? "badge-success" : res.risk_tier === "Moderate" ? "badge-warning" : "badge-danger";
      container.querySelector("#sim-result-body").innerHTML = `
        <div class="kpi-grid" style="margin-bottom:1rem;">
          <div class="kpi-card">
            <div class="kpi-label">Predicted Score</div>
            <div class="kpi-value">${res.predicted_score}</div>
            <div class="kpi-sub">Est. CGPA: ${res.estimated_cgpa}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Risk Probability</div>
            <div class="kpi-value">${res.risk_probability}%</div>
            <div class="kpi-sub"><span class="badge ${b}">${esc(res.risk_tier)} Risk</span></div>
          </div>
        </div>
        <h4 style="margin-bottom:0.45rem;">Recommended Actions</h4>
        <ul class="insight-list">
          ${res.recommendations.map((r) => `<li>${esc(r)}</li>`).join("")}
        </ul>
      `;
    }

    container.querySelector("#run-sim-btn").addEventListener("click", runSim);
    await runSim();
  }

  return {
    renderOverview,
    renderAttendance,
    renderMarks,
    renderAssignmentsAndProjects,
    renderSimulator,
  };
})();
