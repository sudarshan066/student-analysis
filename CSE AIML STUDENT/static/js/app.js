/**
 * Main SPA Controller: 3-Portal Authentication, Role Navigation, Modals, Toasts.
 */
const App = (() => {
  const esc = API.escapeHtml;
  let currentRolePortal = "professor";
  let currentUser = null;
  let activeRoute = "";

  const PORTAL_META = {
    professor: {
      label: "Professor ID",
      placeholder: "e.g. PROF-101",
      btnText: "Sign In as Professor",
      hint: "Manage subject attendance, audit logs, internal/external marks, assignments, and class analytics.",
    },
    student: {
      label: "Student Roll No / ID",
      placeholder: "e.g. AIML-301",
      btnText: "Sign In as Student",
      hint: "Track your attendance, semester SGPA/CGPA, assignments, academic projects, and What-If score predictions.",
    },
    admin: {
      label: "HOD / Admin ID",
      placeholder: "e.g. HOD-001",
      btnText: "Sign In as HOD / Admin",
      hint: "Access CSE (AI & ML) department analytics, ML clustering & risk command center, user CRUD, and audit trails.",
    },
  };

  const ROLE_ROUTES = {
    professor: [
      { id: "prof-attendance", label: "Attendance Management", subtitle: "Daily Register, Monthly Reports & Audit History", render: (c) => ProfessorView.renderAttendance(c) },
      { id: "prof-marks", label: "Examination Marks", subtitle: "Enter & Edit Internal, Assignment, Lab & External Marks", render: (c) => ProfessorView.renderMarks(c) },
      { id: "prof-assignments", label: "Assignments & Projects", subtitle: "Publish Assignments, Grade Submissions & Evaluate Student Projects", render: (c) => ProfessorView.renderAssignmentsAndProjects(c) },
      { id: "prof-analytics", label: "Class Analytics & Risk", subtitle: "Subject Pass Rates, Correlation & Early-Warning Watchlist", render: (c) => ProfessorView.renderAnalytics(c) },
    ],
    student: [
      { id: "stu-overview", label: "Academic Overview", subtitle: "CGPA, Rank, ML Predictions & Personalized Study Insights", render: (c) => StudentView.renderOverview(c) },
      { id: "stu-attendance", label: "Attendance Tracker", subtitle: "Subject-wise Attendance & 75% Eligibility Calculator", render: (c) => StudentView.renderAttendance(c) },
      { id: "stu-marks", label: "Marks & Transcripts", subtitle: "Semester SGPA Trend & Detailed Marks Card", render: (c) => StudentView.renderMarks(c) },
      { id: "stu-work", label: "Assignments & Projects", subtitle: "Submit Assignments & Showcase Project Portfolio", render: (c) => StudentView.renderAssignmentsAndProjects(c) },
      { id: "stu-sim", label: "Score Simulator", subtitle: "Interactive Ridge + Logistic Regression What-If Predictor", render: (c) => StudentView.renderSimulator(c) },
    ],
    admin: [
      { id: "adm-overview", label: "Department Overview", subtitle: "1st, 2nd & 3rd Year CSE (AI & ML) Performance Summary", render: (c) => AdminView.renderOverview(c) },
      { id: "adm-ml", label: "ML Command Center", subtitle: "Ridge Regression, Logistic Risk Classifier, K-Means++ & Correlations", render: (c) => AdminView.renderMlCommandCenter(c) },
      { id: "adm-users", label: "Users & Curriculum", subtitle: "Enroll Students, Manage Faculty & Assign Subjects", render: (c) => AdminView.renderManagement(c) },
      { id: "adm-audits", label: "Audit Logs", subtitle: "Immutable Attendance & Marks Edit History", render: (c) => AdminView.renderAudits(c) },
    ],
  };

  function toast(message, type = "info") {
    const box = document.querySelector("#toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => el.remove(), 3400);
  }

  function openModal(title, htmlBody) {
    document.querySelector("#modal-title").textContent = title;
    document.querySelector("#modal-body").innerHTML = htmlBody;
    document.querySelector("#modal-backdrop").classList.remove("hidden");
  }

  function closeModal() {
    document.querySelector("#modal-backdrop").classList.add("hidden");
  }

  function selectLoginPortal(role) {
    currentRolePortal = role;
    document.querySelectorAll(".role-tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.role === role);
    });
    const meta = PORTAL_META[role];
    document.querySelector("#identifier-label").textContent = meta.label;
    document.querySelector("#login-identifier").placeholder = meta.placeholder;
    document.querySelector("#login-submit-btn").textContent = meta.btnText;
    document.querySelector("#portal-hint").textContent = meta.hint;
    document.querySelector("#login-error").classList.add("hidden");
  }

  function showAuth() {
    document.querySelector("#auth-view").classList.remove("hidden");
    document.querySelector("#app-view").classList.add("hidden");
  }

  function showApp(user) {
    currentUser = user;
    document.querySelector("#auth-view").classList.add("hidden");
    document.querySelector("#app-view").classList.remove("hidden");

    document.querySelector("#user-display-name").textContent = user.full_name;
    document.querySelector("#user-display-role").textContent = `${user.user_code} · ${user.role.toUpperCase()}`;
    document.querySelector("#user-avatar").textContent = (user.full_name || "U").charAt(0).toUpperCase();
    document.querySelector("#topbar-role-badge").textContent = `${user.role} portal`;

    const routes = ROLE_ROUTES[user.role] || [];
    const nav = document.querySelector("#sidebar-nav");
    nav.innerHTML = routes
      .map((r) => `<button class="nav-item" data-route="${r.id}" type="button">${esc(r.label)}</button>`)
      .join("");

    nav.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        navigate(btn.dataset.route);
        document.querySelector("#sidebar").classList.remove("open");
      });
    });

    if (routes.length) {
      navigate(routes[0].id);
    }
  }

  async function navigate(routeId) {
    const routes = ROLE_ROUTES[currentUser?.role] || [];
    const route = routes.find((r) => r.id === routeId) || routes[0];
    if (!route) return;
    activeRoute = route.id;

    document.querySelectorAll("#sidebar-nav .nav-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.route === route.id);
    });
    document.querySelector("#page-title").textContent = route.label;
    document.querySelector("#page-subtitle").textContent = route.subtitle;

    const main = document.querySelector("#main-content");
    main.innerHTML = `<div class="card"><p class="page-subtitle">Loading ${esc(route.label)}...</p></div>`;
    try {
      await route.render(main);
    } catch (err) {
      main.innerHTML = `<div class="alert alert-error">${esc(err.message)}</div>`;
    }
  }

  function init() {
    document.querySelectorAll(".role-tab").forEach((tab) => {
      tab.addEventListener("click", () => selectLoginPortal(tab.dataset.role));
    });

    document.querySelectorAll(".demo-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        selectLoginPortal(chip.dataset.demoRole);
        document.querySelector("#login-identifier").value = chip.dataset.id;
        document.querySelector("#login-password").value = chip.dataset.pw;
      });
    });

    document.querySelector("#login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.querySelector("#login-error");
      errBox.classList.add("hidden");
      try {
        const res = await API.request("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({
            identifier: document.querySelector("#login-identifier").value.trim(),
            password: document.querySelector("#login-password").value,
            expected_role: currentRolePortal,
          }),
        });
        API.setSession(res.access_token, res);
        toast(`Welcome, ${res.full_name}!`, "success");
        showApp(res);
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("hidden");
      }
    });

    document.querySelector("#logout-btn").addEventListener("click", () => {
      API.clearSession();
      currentUser = null;
      showAuth();
      toast("Signed out cleanly.");
    });

    document.querySelector("#change-pw-btn").addEventListener("click", () => {
      openModal(
        "Change Account Password",
        `<form id="pw-form" class="login-form">
          <label class="field"><span>Current Password</span><input id="cp-old" type="password" required /></label>
          <label class="field"><span>New Password (min 6 chars)</span><input id="cp-new" type="password" minlength="6" required /></label>
          <button type="submit" class="btn btn-primary">Update Password</button>
        </form>`
      );
      document.querySelector("#pw-form").addEventListener("submit", async (ev) => {
        ev.preventDefault();
        try {
          await API.request("/api/auth/change-password", {
            method: "POST",
            body: JSON.stringify({
              current_password: document.querySelector("#cp-old").value,
              new_password: document.querySelector("#cp-new").value,
            }),
          });
          closeModal();
          toast("Password updated successfully.", "success");
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });

    document.querySelector("#modal-close-btn").addEventListener("click", closeModal);
    document.querySelector("#modal-backdrop").addEventListener("click", (e) => {
      if (e.target.id === "modal-backdrop") closeModal();
    });

    document.querySelector("#menu-toggle-btn").addEventListener("click", () => {
      document.querySelector("#sidebar").classList.add("open");
    });
    document.querySelector("#close-sidebar-btn").addEventListener("click", () => {
      document.querySelector("#sidebar").classList.remove("open");
    });

    window.addEventListener("auth:expired", () => {
      showAuth();
      toast("Session expired. Please sign in again.", "error");
    });

    const token = API.getToken();
    const stored = API.getStoredUser();
    if (token && stored) {
      API.request("/api/auth/me")
        .then((me) => showApp(me))
        .catch(() => {
          API.clearSession();
          showAuth();
        });
    } else {
      showAuth();
    }
  }

  document.addEventListener("DOMContentLoaded", init);

  return { toast, openModal, closeModal, navigate };
})();
