/**
 * HOD / Admin Portal Views: Department Overview, ML Command Center, Academic Management, Audit Logs.
 */
const AdminView = (() => {
  const esc = API.escapeHtml;

  async function renderOverview(container) {
    const data = await API.request("/api/admin/overview");
    const { kpis, year_summary, semester_summary, subjects } = data;

    container.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Total Students</div>
          <div class="kpi-value">${kpis.total_students}</div>
          <div class="kpi-sub">Across 1st, 2nd &amp; 3rd Year</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Faculty &amp; Subjects</div>
          <div class="kpi-value">${kpis.total_professors} <span style="font-size:0.95rem;color:var(--text-muted);">/ ${kpis.total_subjects}</span></div>
          <div class="kpi-sub">CSE (AI &amp; ML) Curriculum</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Dept Avg Attendance</div>
          <div class="kpi-value">${kpis.avg_attendance}%</div>
          <div class="kpi-sub">Target threshold: 75%</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Dept Avg CGPA</div>
          <div class="kpi-value">${kpis.avg_cgpa}</div>
          <div class="kpi-sub">Pass Rate: ${kpis.pass_rate}%</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">High / Critical Risk</div>
          <div class="kpi-value" style="color:var(--danger);">${kpis.at_risk_count}</div>
          <div class="kpi-sub">Flagged by Logistic ML</div>
        </div>
      </div>

      <div class="grid-3">
        ${year_summary
          .map(
            (y) => `<div class="card">
              <div class="card-header">
                <h3 class="card-title">${esc(y.label)} CSE (AI &amp; ML)</h3>
                <span class="badge badge-info">${y.student_count} Students</span>
              </div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.6rem;font-size:0.86rem;">
                <div><span class="page-subtitle">Avg Attendance</span><br/><strong>${y.avg_attendance}%</strong></div>
                <div><span class="page-subtitle">Avg CGPA</span><br/><strong>${y.avg_cgpa}</strong></div>
                <div><span class="page-subtitle">Avg Score</span><br/><strong>${y.avg_score}/100</strong></div>
                <div><span class="page-subtitle">High Risk</span><br/><strong style="color:var(--danger);">${y.at_risk_count}</strong></div>
              </div>
            </div>`
          )
          .join("")}
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Year-Wise Score &amp; Attendance Comparison</h3></div>
          <div id="adm-year-chart" class="chart-box"></div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Semester-Wise Average Score Trend</h3></div>
          <div id="adm-sem-chart" class="chart-box"></div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Subject-Wise Academic &amp; Difficulty Analytics</h3>
          <button id="adm-export-csv" class="btn btn-secondary btn-sm" type="button">Export Dept ML CSV</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Year/Sem</th><th>Code &amp; Subject</th><th>Faculty</th><th>Avg Score</th><th>Std Dev</th><th>Pass Rate</th><th>Difficulty</th><th>Att-Score r</th></tr></thead>
            <tbody>
              ${subjects
                .map(
                  (s) => `<tr>
                    <td>Y${s.academic_year} · S${s.semester}</td>
                    <td><strong>${esc(s.code)}</strong> · ${esc(s.name)}</td>
                    <td>${esc(s.professor_name)}</td>
                    <td><strong>${s.avg_score}</strong></td>
                    <td>${s.std_dev}</td>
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
    `;

    Charts.renderBarChart(
      container.querySelector("#adm-year-chart"),
      year_summary.map((y) => ({
        label: y.label,
        shortLabel: y.label,
        value: y.avg_score,
        color: "#4f46e5",
      }))
    );

    Charts.renderLineChart(
      container.querySelector("#adm-sem-chart"),
      semester_summary.map((s) => ({ label: s.label, value: s.avg_score })),
      { minValue: 40, maxValue: 100, color: "#06b6d4" }
    );

    container.querySelector("#adm-export-csv").addEventListener("click", async () => {
      try {
        await API.downloadCsv("/api/reports/department-analytics.csv", "cse_aiml_ml_analytics.csv");
        App.toast("Department ML report downloaded.", "success");
      } catch (err) {
        App.toast(err.message, "error");
      }
    });
  }

  async function renderMlCommandCenter(container) {
    let selectedYear = "";

    async function loadMl() {
      const qs = selectedYear ? `?academic_year=${selectedYear}` : "";
      const data = await API.request(`/api/admin/ml-analytics${qs}`);
      const { students, regression, classification, clusters, correlation_matrix } = data;

      container.innerHTML = `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Data Science &amp; ML Model Telemetry</h3>
              <p class="page-subtitle">${esc(regression.model_name)} &amp; ${esc(classification.model_name)}</p>
            </div>
            <div class="toolbar">
              <select id="ml-yr-filter" class="control-input">
                <option value="">All Academic Years</option>
                <option value="1" ${selectedYear === "1" ? "selected" : ""}>1st Year</option>
                <option value="2" ${selectedYear === "2" ? "selected" : ""}>2nd Year</option>
                <option value="3" ${selectedYear === "3" ? "selected" : ""}>3rd Year</option>
              </select>
              <button id="ml-csv-btn" class="btn btn-secondary btn-sm" type="button">Download ML CSV</button>
            </div>
          </div>
          <div class="kpi-grid">
            <div class="kpi-card">
              <div class="kpi-label">Regression R&sup2; (Train)</div>
              <div class="kpi-value">${regression.r2}</div>
              <div class="kpi-sub">5-Fold CV-R&sup2;: ${regression.cv_r2}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Regression MAE</div>
              <div class="kpi-value">${regression.mae} pts</div>
              <div class="kpi-sub">5-Fold CV-MAE: ${regression.cv_mae} pts</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Risk Classifier Accuracy</div>
              <div class="kpi-value">${Math.round(classification.accuracy * 100)}%</div>
              <div class="kpi-sub">F1 Score: ${classification.f1_score}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">K-Means++ Clusters</div>
              <div class="kpi-value">${clusters.length}</div>
              <div class="kpi-sub">4D Standardized Feature Space</div>
            </div>
          </div>
        </div>

        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">K-Means++ Student Performance Clusters</h3></div>
            <div id="ml-scatter-box" class="chart-box"></div>
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Standardized Feature Importance (Ridge &beta;)</h3></div>
            <div id="ml-feat-box" class="chart-box"></div>
            <div class="table-wrap" style="margin-top:0.85rem;">
              <table>
                <thead><tr><th>Cluster Archetype</th><th>Count</th><th>Avg Att %</th><th>Avg Int %</th><th>Avg Proj</th></tr></thead>
                <tbody>
                  ${clusters
                    .map(
                      (c) => `<tr>
                        <td><strong>${esc(c.label)}</strong></td>
                        <td>${c.count}</td>
                        <td>${c.avg_attendance}%</td>
                        <td>${c.avg_internals}%</td>
                        <td>${c.avg_projects}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">5&times;5 Pearson Correlation Matrix (Academic Features)</h3></div>
          <div id="ml-corr-box"></div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">At-Risk Student Early Warning Leaderboard</h3></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Roll No</th><th>Name</th><th>Year</th><th>Att %</th><th>Score (Pred)</th><th>CGPA</th><th>Cluster</th><th>Risk Prob</th><th>Tier</th><th>Key Driver</th></tr></thead>
              <tbody>
                ${students
                  .map((s) => {
                    const b = s.risk_tier === "Critical" || s.risk_tier === "High" ? "badge-danger" : s.risk_tier === "Moderate" ? "badge-warning" : "badge-success";
                    return `<tr>
                      <td><strong>${esc(s.roll_number)}</strong></td>
                      <td>${esc(s.full_name)}</td>
                      <td>Y${s.academic_year}</td>
                      <td>${s.attendance_pct}%</td>
                      <td>${s.overall_score} <span class="page-subtitle">(${s.predicted_score})</span></td>
                      <td>${s.cgpa}</td>
                      <td>${esc(s.cluster_label)}</td>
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

      Charts.renderScatterClusters(container.querySelector("#ml-scatter-box"), students);
      Charts.renderBarChart(
        container.querySelector("#ml-feat-box"),
        regression.feature_importance.map((f) => ({
          label: f.feature,
          shortLabel: f.feature.split(" ")[0],
          value: f.importance_pct,
          color: "#06b6d4",
        }))
      );
      Charts.renderCorrelationHeatmap(
        container.querySelector("#ml-corr-box"),
        correlation_matrix.labels,
        correlation_matrix.matrix
      );

      container.querySelector("#ml-yr-filter").addEventListener("change", (e) => {
        selectedYear = e.target.value;
        loadMl();
      });
      container.querySelector("#ml-csv-btn").addEventListener("click", async () => {
        try {
          await API.downloadCsv("/api/reports/department-analytics.csv", "cse_aiml_ml_analytics.csv");
          App.toast("CSV exported.", "success");
        } catch (err) {
          App.toast(err.message, "error");
        }
      });
    }

    await loadMl();
  }

  async function renderManagement(container) {
    const data = await API.request("/api/admin/users");
    const { students, professors, subjects } = data;

    container.innerHTML = `
      <div class="grid-3">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Enroll Student</h3></div>
          <form id="add-stu-form" class="login-form">
            <label class="field"><span>Roll Number</span><input id="ns-code" type="text" required placeholder="AIML-109" /></label>
            <label class="field"><span>Full Name</span><input id="ns-name" type="text" required /></label>
            <label class="field"><span>Email</span><input id="ns-email" type="email" required /></label>
            <label class="field"><span>Initial Password</span><input id="ns-pw" type="password" value="Student@123" required /></label>
            <div class="grid-2">
              <label class="field"><span>Year</span>
                <select id="ns-yr"><option value="1">1st Year</option><option value="2">2nd Year</option><option value="3">3rd Year</option></select>
              </label>
              <label class="field"><span>Semester</span>
                <select id="ns-sem">${[1,2,3,4,5,6].map((n) => `<option value="${n}">Sem ${n}</option>`).join("")}</select>
              </label>
            </div>
            <button type="submit" class="btn btn-primary btn-sm">Add Student</button>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Register Professor</h3></div>
          <form id="add-prof-form" class="login-form">
            <label class="field"><span>Professor ID</span><input id="np-code" type="text" required placeholder="PROF-105" /></label>
            <label class="field"><span>Full Name</span><input id="np-name" type="text" required /></label>
            <label class="field"><span>Email</span><input id="np-email" type="email" required /></label>
            <label class="field"><span>Initial Password</span><input id="np-pw" type="password" value="Prof@123" required /></label>
            <label class="field"><span>Specialization</span><input id="np-spec" type="text" value="Generative AI & LLMs" required /></label>
            <button type="submit" class="btn btn-primary btn-sm">Add Professor</button>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Add Curriculum Subject</h3></div>
          <form id="add-sub-form" class="login-form">
            <label class="field"><span>Subject Code</span><input id="nsub-code" type="text" required placeholder="AIML305" /></label>
            <label class="field"><span>Subject Name</span><input id="nsub-name" type="text" required placeholder="Reinforcement Learning" /></label>
            <div class="grid-2">
              <label class="field"><span>Year</span>
                <select id="nsub-yr"><option value="1">1st Year</option><option value="2">2nd Year</option><option value="3" selected>3rd Year</option></select>
              </label>
              <label class="field"><span>Semester</span>
                <select id="nsub-sem">${[1,2,3,4,5,6].map((n) => `<option value="${n}" ${n === 6 ? "selected" : ""}>Sem ${n}</option>`).join("")}</select>
              </label>
            </div>
            <label class="field"><span>Assign Faculty</span>
              <select id="nsub-prof">
                <option value="">Unassigned</option>
                ${professors.map((p) => `<option value="${p.professor_id}">${esc(p.full_name)}</option>`).join("")}
              </select>
            </label>
            <button type="submit" class="btn btn-primary btn-sm">Create Subject</button>
          </form>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Subject Faculty Mapping (${subjects.length} Subjects)</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Code</th><th>Subject Name</th><th>Year/Sem</th><th>Credits</th><th>Assigned Professor</th><th>Update</th></tr></thead>
            <tbody>
              ${subjects
                .map(
                  (sub) => `<tr>
                    <td><strong>${esc(sub.code)}</strong></td>
                    <td>${esc(sub.name)}</td>
                    <td>Y${sub.academic_year} · S${sub.semester}</td>
                    <td>${sub.credits}</td>
                    <td>
                      <select class="control-input assign-prof-sel" data-sub="${sub.id}" style="padding:0.35rem 0.6rem;">
                        <option value="">Unassigned</option>
                        ${professors
                          .map((p) => `<option value="${p.professor_id}" ${sub.professor_id === p.professor_id ? "selected" : ""}>${esc(p.full_name)}</option>`)
                          .join("")}
                      </select>
                    </td>
                    <td><button class="btn btn-secondary btn-sm save-assign-btn" data-sub="${sub.id}" type="button">Assign</button></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Enrolled Students Directory (${students.length})</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Roll No</th><th>Name</th><th>Email</th><th>Year/Sem</th><th>Sec</th><th>Att %</th><th>CGPA</th><th>Risk</th></tr></thead>
            <tbody>
              ${students
                .map((s) => {
                  const b = s.risk_tier === "Critical" || s.risk_tier === "High" ? "badge-danger" : s.risk_tier === "Moderate" ? "badge-warning" : "badge-success";
                  return `<tr>
                    <td><strong>${esc(s.user_code)}</strong></td>
                    <td>${esc(s.full_name)}</td>
                    <td>${esc(s.email)}</td>
                    <td>Y${s.academic_year} · S${s.current_semester}</td>
                    <td>${esc(s.section)}</td>
                    <td>${s.attendance_pct}%</td>
                    <td>${s.cgpa}</td>
                    <td><span class="badge ${b}">${esc(s.risk_tier)}</span></td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    container.querySelector("#add-stu-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await API.request("/api/admin/students", {
          method: "POST",
          body: JSON.stringify({
            user_code: container.querySelector("#ns-code").value,
            full_name: container.querySelector("#ns-name").value,
            email: container.querySelector("#ns-email").value,
            password: container.querySelector("#ns-pw").value,
            academic_year: Number(container.querySelector("#ns-yr").value),
            current_semester: Number(container.querySelector("#ns-sem").value),
          }),
        });
        App.toast("Student enrolled!", "success");
        await renderManagement(container);
      } catch (err) {
        App.toast(err.message, "error");
      }
    });

    container.querySelector("#add-prof-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await API.request("/api/admin/professors", {
          method: "POST",
          body: JSON.stringify({
            user_code: container.querySelector("#np-code").value,
            full_name: container.querySelector("#np-name").value,
            email: container.querySelector("#np-email").value,
            password: container.querySelector("#np-pw").value,
            specialization: container.querySelector("#np-spec").value,
          }),
        });
        App.toast("Professor registered!", "success");
        await renderManagement(container);
      } catch (err) {
        App.toast(err.message, "error");
      }
    });

    container.querySelector("#add-sub-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const pid = container.querySelector("#nsub-prof").value;
      try {
        await API.request("/api/admin/subjects", {
          method: "POST",
          body: JSON.stringify({
            code: container.querySelector("#nsub-code").value,
            name: container.querySelector("#nsub-name").value,
            academic_year: Number(container.querySelector("#nsub-yr").value),
            semester: Number(container.querySelector("#nsub-sem").value),
            professor_id: pid ? Number(pid) : null,
          }),
        });
        App.toast("Subject created!", "success");
        await renderManagement(container);
      } catch (err) {
        App.toast(err.message, "error");
      }
    });

    container.querySelectorAll(".save-assign-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const subId = Number(btn.dataset.sub);
        const selVal = container.querySelector(`.assign-prof-sel[data-sub="${subId}"]`).value;
        try {
          await API.request(`/api/admin/subjects/${subId}/assign`, {
            method: "PATCH",
            body: JSON.stringify({ professor_id: selVal ? Number(selVal) : null }),
          });
          App.toast("Subject assignment updated.", "success");
        } catch (err) {
          App.toast(err.message, "error");
        }
      });
    });
  }

  async function renderAudits(container) {
    const events = await API.request("/api/admin/audits");
    container.innerHTML = `
      <div class="card">
        <div class="card-header"><h3 class="card-title">Department-Wide Compliance &amp; Audit Trail</h3></div>
        ${events.length === 0
          ? `<div class="alert alert-info">No audit events recorded yet.</div>`
          : `<div class="table-wrap">
              <table>
                <thead><tr><th>Event Type</th><th>Subject</th><th>Student</th><th>Change</th><th>Reason / Details</th><th>Edited By</th><th>Timestamp</th></tr></thead>
                <tbody>
                  ${events
                    .map(
                      (ev) => `<tr>
                        <td><span class="badge ${ev.type.includes("Attendance") ? "badge-warning" : "badge-info"}">${esc(ev.type)}</span></td>
                        <td><strong>${esc(ev.subject_code)}</strong></td>
                        <td>${esc(ev.student)}</td>
                        <td>${esc(ev.change)}</td>
                        <td>${esc(ev.reason)}</td>
                        <td>${esc(ev.edited_by)}</td>
                        <td>${esc(ev.edited_at.slice(0, 16).replace("T", " "))}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>`}
      </div>
    `;
  }

  return {
    renderOverview,
    renderMlCommandCenter,
    renderManagement,
    renderAudits,
  };
})();
