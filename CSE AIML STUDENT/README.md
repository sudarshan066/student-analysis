# Student Performance Analysis System — CSE (AI & ML)

A full-stack, mobile-responsive **Student Performance Analysis and Academic Management System** built for a **Computer Science and Engineering (Artificial Intelligence & Machine Learning)** department across **1st Year, 2nd Year, and 3rd Year** cohorts.

## Key Capabilities

1. **Three Role-Based Portals (`bcrypt` + `HS256 JWT` + RBAC)**
   - **Professor Portal**: Daily attendance marking (`Present`, `Absent`, `On Duty`), individual student attendance inspection, monthly attendance reports + CSV export, immutable attendance audit logs (requiring edit reasons), internal/assignment/lab/external examination marks entry with auto-grading, assignment publishing & grading, student project evaluation, and class risk analytics.
   - **Student Portal**: Personal CGPA/SGPA & cohort percentile dashboard, subject-wise attendance tracker with 75% recovery calculator, semester transcript + CSV export, assignment submissions, project portfolio, and an interactive **What-If ML Score Simulator**.
   - **HOD / Admin Portal**: Department-wide KPIs across 1st, 2nd, and 3rd Year, semester & subject difficulty analytics, **Data Science & ML Command Center**, student/professor/subject management, and unified department audit trail.

2. **Data Science & Machine Learning Engine (`app/ml_engine.py`)**
   - **Standardized Multiple Ridge Regression** (closed-form Normal Equation via Gauss-Jordan elimination + 5-fold cross-validation $R^2$ and MAE) for score prediction and feature importance.
   - **L2-Regularized Logistic Regression** for At-Risk Student Classification (`Low`, `Moderate`, `High`, `Critical`) with explainable risk drivers and study interventions.
   - **Deterministic K-Means++ Clustering** ($k=4$) over standardized 4D academic features (`Attendance %`, `Internals %`, `Assignments %`, `Projects`) to segment performance archetypes.
   - **5×5 Pearson Correlation Matrix**, Z-scores, percentile ranks, and semester SGPA OLS trend slopes.

## Quick Start

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser (API docs available at `http://127.0.0.1:8000/docs`).

### Demo Credentials
- **Professor**: `PROF-101` / `Prof@123` (also `PROF-102`, `PROF-103`, `PROF-104`)
- **Student**: `AIML-301` (High Achiever) or `AIML-207` (At-Risk) / `Student@123`
- **HOD / Admin**: `HOD-001` / `Admin@123`

## Running Tests

```powershell
python -m pytest -v
```
