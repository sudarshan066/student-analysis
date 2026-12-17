"""Pure-Python Data Science & Machine Learning Engine for Academic Intelligence.

Implements:
1. Feature Engineering across attendance, internals, assignments, projects, and semester trends.
2. Standardized Multiple Ridge Regression (closed-form Normal Equation via Gauss-Jordan elimination)
   with 5-fold cross-validation R^2 and MAE + interactive What-If simulation.
3. L2-Regularized Logistic Regression (gradient descent) for At-Risk Student Classification
   with feature-level explainability and intervention recommendations.
4. Deterministic K-Means++ Clustering (k=4) for Student Performance Archetype segmentation.
5. Pearson Correlation Matrix, Z-Scores, Percentile Ranks, and Subject Difficulty Index.
"""

import math
import random
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session, joinedload

from app.config import ATTENDANCE_CRITICAL_THRESHOLD, ATTENDANCE_MIN_THRESHOLD
from app.models import (
    AssignmentSubmission,
    AttendanceRecord,
    ExamMark,
    ProfessorProfile,
    StudentProfile,
    StudentProject,
    Subject,
)


def _mean(vals: List[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def _std(vals: List[float]) -> float:
    if len(vals) < 2:
        return 1.0
    mu = _mean(vals)
    var = sum((v - mu) ** 2 for v in vals) / len(vals)
    s = math.sqrt(var)
    return s if s > 1e-9 else 1.0


def _pearson(xs: List[float], ys: List[float]) -> float:
    if len(xs) != len(ys) or len(xs) < 2:
        return 0.0
    mx, my = _mean(xs), _mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mx) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - my) ** 2 for y in ys))
    if den_x < 1e-9 or den_y < 1e-9:
        return 0.0
    return round(num / (den_x * den_y), 4)


def _ols_slope(xs: List[float], ys: List[float]) -> float:
    if len(xs) < 2 or len(xs) != len(ys):
        return 0.0
    mx, my = _mean(xs), _mean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den < 1e-9:
        return 0.0
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return round(num / den, 4)


def _solve_linear_system(A: List[List[float]], b: List[float]) -> List[float]:
    """Solve A * x = b via Gauss-Jordan elimination with partial pivoting."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[pivot_row] = M[pivot_row], M[col]
        pivot = M[col][col]
        if abs(pivot) < 1e-10:
            M[col][col] = 1e-6
            pivot = 1e-6
        for j in range(col, n + 1):
            M[col][j] /= pivot
        for r in range(n):
            if r != col and abs(M[r][col]) > 1e-12:
                factor = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= factor * M[col][j]

    return [M[i][n] for i in range(n)]


def _fit_ridge(X_raw: List[List[float]], y: List[float], l2_alpha: float = 1.0) -> Dict[str, Any]:
    """Fit standardized multiple Ridge regression: y ~ b0 + sum(bj * z_j)."""
    n = len(X_raw)
    d = len(X_raw[0]) if n > 0 else 4
    if n < 3:
        mu_y = _mean(y) if y else 70.0
        return {
            "means": [75.0] * d,
            "stds": [15.0] * d,
            "weights": [mu_y] + [0.0] * d,
            "r2": 0.0,
            "mae": 0.0,
        }

    means = [_mean([row[j] for row in X_raw]) for j in range(d)]
    stds = [_std([row[j] for row in X_raw]) for j in range(d)]

    Z = [[1.0] + [(row[j] - means[j]) / stds[j] for j in range(d)] for row in X_raw]
    p = d + 1

    # Normal equation: (Z^T Z + lambda * I_no_intercept) w = Z^T y
    XtX = [[0.0] * p for _ in range(p)]
    Xty = [0.0] * p
    for row, yi in zip(Z, y):
        for i in range(p):
            Xty[i] += row[i] * yi
            for j in range(p):
                XtX[i][j] += row[i] * row[j]
    for i in range(1, p):
        XtX[i][i] += l2_alpha

    weights = _solve_linear_system(XtX, Xty)
    preds = [max(0.0, min(100.0, sum(w * z for w, z in zip(weights, row)))) for row in Z]
    mae = round(_mean([abs(yi - pi) for yi, pi in zip(y, preds)]), 2)

    mu_y = _mean(y)
    ss_tot = sum((yi - mu_y) ** 2 for yi in y)
    ss_res = sum((yi - pi) ** 2 for yi, pi in zip(y, preds))
    r2 = round(1.0 - (ss_res / ss_tot), 4) if ss_tot > 1e-9 else 0.0

    return {
        "means": means,
        "stds": stds,
        "weights": weights,
        "r2": max(0.0, r2),
        "mae": mae,
    }


def _predict_ridge(model: Dict[str, Any], x: List[float]) -> float:
    means = model["means"]
    stds = model["stds"]
    weights = model["weights"]
    z = [1.0] + [(x[j] - means[j]) / stds[j] for j in range(len(x))]
    pred = sum(w * zi for w, zi in zip(weights, z))
    return round(max(0.0, min(100.0, pred)), 2)


def _cross_val_ridge(X_raw: List[List[float]], y: List[float], folds: int = 5) -> Dict[str, float]:
    n = len(X_raw)
    if n < 10:
        model = _fit_ridge(X_raw, y)
        return {"cv_r2": model["r2"], "cv_mae": model["mae"]}

    indices = list(range(n))
    random.Random(42).shuffle(indices)
    fold_size = max(2, n // folds)
    y_true_all, y_pred_all = [], []

    for f in range(folds):
        start = f * fold_size
        end = n if f == folds - 1 else min(n, start + fold_size)
        val_idx = set(indices[start:end])
        if not val_idx:
            continue
        X_tr = [X_raw[i] for i in range(n) if i not in val_idx]
        y_tr = [y[i] for i in range(n) if i not in val_idx]
        if len(X_tr) < 4:
            continue
        m = _fit_ridge(X_tr, y_tr)
        for i in val_idx:
            y_true_all.append(y[i])
            y_pred_all.append(_predict_ridge(m, X_raw[i]))

    if not y_true_all:
        return {"cv_r2": 0.0, "cv_mae": 0.0}
    mu = _mean(y_true_all)
    ss_tot = sum((yt - mu) ** 2 for yt in y_true_all)
    ss_res = sum((yt - yp) ** 2 for yt, yp in zip(y_true_all, y_pred_all))
    cv_r2 = round(max(0.0, 1.0 - ss_res / ss_tot), 4) if ss_tot > 1e-9 else 0.0
    cv_mae = round(_mean([abs(yt - yp) for yt, yp in zip(y_true_all, y_pred_all)]), 2)
    return {"cv_r2": cv_r2, "cv_mae": cv_mae}


def _sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-min(z, 35.0)))
    ez = math.exp(max(z, -35.0))
    return ez / (1.0 + ez)


def _fit_logistic(X_raw: List[List[float]], y_bin: List[int], lr: float = 0.2, epochs: int = 450, l2: float = 0.05) -> Dict[str, Any]:
    """Fit L2-regularized Logistic Regression on standardized features."""
    n = len(X_raw)
    d = len(X_raw[0]) if n > 0 else 4
    means = [_mean([row[j] for row in X_raw]) for j in range(d)] if n else [75.0] * d
    stds = [_std([row[j] for row in X_raw]) for j in range(d)] if n else [15.0] * d
    Z = [[1.0] + [(row[j] - means[j]) / stds[j] for j in range(d)] for row in X_raw]

    w = [0.0] * (d + 1)
    if n >= 4 and len(set(y_bin)) > 1:
        for _ in range(epochs):
            grad = [0.0] * (d + 1)
            for row, yi in zip(Z, y_bin):
                p = _sigmoid(sum(wi * xi for wi, xi in zip(w, row)))
                err = p - yi
                for j in range(d + 1):
                    grad[j] += err * row[j]
            for j in range(d + 1):
                reg = l2 * w[j] if j > 0 else 0.0
                w[j] -= lr * ((grad[j] / n) + reg)
    elif n > 0:
        # Fallback prior probability when only one class exists
        prior = max(0.05, min(0.95, _mean([float(v) for v in y_bin])))
        w[0] = math.log(prior / (1.0 - prior))

    probs = [_sigmoid(sum(wi * xi for wi, xi in zip(w, row))) for row in Z]
    preds = [1 if p >= 0.5 else 0 for p in probs]
    acc = round(_mean([1.0 if p == y else 0.0 for p, y in zip(preds, y_bin)]), 4) if n else 1.0
    tp = sum(1 for p, y in zip(preds, y_bin) if p == 1 and y == 1)
    fp = sum(1 for p, y in zip(preds, y_bin) if p == 1 and y == 0)
    fn = sum(1 for p, y in zip(preds, y_bin) if p == 0 and y == 1)
    f1 = round((2 * tp) / (2 * tp + fp + fn), 4) if (2 * tp + fp + fn) > 0 else 1.0

    return {
        "means": means,
        "stds": stds,
        "weights": w,
        "accuracy": acc,
        "f1_score": f1,
    }


def _predict_logistic(model: Dict[str, Any], x: List[float]) -> float:
    z = [1.0] + [(x[j] - model["means"][j]) / model["stds"][j] for j in range(len(x))]
    return round(_sigmoid(sum(wi * xi for wi, xi in zip(model["weights"], z))), 4)


def _kmeans_cluster(X_raw: List[List[float]], k: int = 4, max_iter: int = 40) -> Tuple[List[int], List[str], List[Dict[str, Any]]]:
    """Run deterministic K-Means++ on standardized 4D academic features."""
    n = len(X_raw)
    if n == 0:
        return [], [], []
    k = min(k, n)
    d = len(X_raw[0])
    means = [_mean([r[j] for r in X_raw]) for j in range(d)]
    stds = [_std([r[j] for r in X_raw]) for j in range(d)]
    Z = [[(r[j] - means[j]) / stds[j] for j in range(d)] for r in X_raw]

    rng = random.Random(42)
    centroids = [Z[0][:]]
    while len(centroids) < k:
        dists = []
        for row in Z:
            min_d = min(sum((row[j] - c[j]) ** 2 for j in range(d)) for c in centroids)
            dists.append(min_d)
        total_d = sum(dists)
        if total_d <= 1e-12:
            centroids.append(Z[len(centroids) % n][:])
        else:
            r_val = rng.random() * total_d
            acc = 0.0
            chosen = Z[-1]
            for row, dist in zip(Z, dists):
                acc += dist
                if acc >= r_val:
                    chosen = row
                    break
            centroids.append(chosen[:])

    labels = [0] * n
    for _ in range(max_iter):
        changed = False
        for i, row in enumerate(Z):
            best_c = min(range(k), key=lambda c_idx: sum((row[j] - centroids[c_idx][j]) ** 2 for j in range(d)))
            if labels[i] != best_c:
                labels[i] = best_c
                changed = True
        new_centroids = []
        for c_idx in range(k):
            members = [Z[i] for i in range(n) if labels[i] == c_idx]
            if members:
                new_centroids.append([_mean([m[j] for m in members]) for j in range(d)])
            else:
                new_centroids.append(centroids[c_idx])
        centroids = new_centroids
        if not changed:
            break

    # Rank clusters from highest composite centroid score to lowest
    cluster_strength = []
    for c_idx in range(k):
        members_raw = [X_raw[i] for i in range(n) if labels[i] == c_idx]
        avg_strength = _mean([_mean(m) for m in members_raw]) if members_raw else 0.0
        cluster_strength.append((c_idx, avg_strength, members_raw))

    cluster_strength.sort(key=lambda item: item[1], reverse=True)
    archetype_names = [
        "High Achievers",
        "Consistent Performers",
        "Developing / Practical",
        "At-Risk / Needs Support",
    ]
    c_to_name = {}
    cluster_summaries = []
    for rank_idx, (c_idx, avg_strength, members_raw) in enumerate(cluster_strength):
        name = archetype_names[min(rank_idx, len(archetype_names) - 1)]
        c_to_name[c_idx] = name
        cluster_summaries.append({
            "cluster_id": rank_idx,
            "label": name,
            "count": len(members_raw),
            "avg_attendance": round(_mean([m[0] for m in members_raw]), 1),
            "avg_internals": round(_mean([m[1] for m in members_raw]), 1),
            "avg_assignments": round(_mean([m[2] for m in members_raw]), 1),
            "avg_projects": round(_mean([m[3] for m in members_raw]), 1),
        })

    assigned_names = [c_to_name[lbl] for lbl in labels]
    rank_map = {c_idx: rank_idx for rank_idx, (c_idx, _, _) in enumerate(cluster_strength)}
    ranked_labels = [rank_map[lbl] for lbl in labels]
    return ranked_labels, assigned_names, cluster_summaries


def extract_student_features(db: Session) -> List[Dict[str, Any]]:
    """Aggregate attendance, exam marks, assignments, projects, and trends per student."""
    students = (
        db.query(StudentProfile)
        .options(
            joinedload(StudentProfile.user),
            joinedload(StudentProfile.attendance_records),
            joinedload(StudentProfile.marks).joinedload(ExamMark.subject),
            joinedload(StudentProfile.submissions).joinedload(AssignmentSubmission.assignment),
            joinedload(StudentProfile.projects),
        )
        .all()
    )

    records = []
    for s in students:
        att_list = s.attendance_records
        total_att = len(att_list)
        present_att = sum(1 for a in att_list if a.status in ("Present", "On Duty"))
        attendance_pct = round((present_att / total_att) * 100.0, 2) if total_att else 0.0

        marks_list = s.marks
        if marks_list:
            internal_pcts = [((m.internal_1 + m.internal_2) / 40.0) * 100.0 for m in marks_list]
            internal_avg_pct = round(_mean(internal_pcts), 2)
            external_avg_pct = round(_mean([(m.external_marks / 60.0) * 100.0 for m in marks_list]), 2)
            overall_score = round(_mean([m.total_marks for m in marks_list]), 2)
            total_credits = sum((m.subject.credits if m.subject else 4) for m in marks_list)
            weighted_gp = sum(m.grade_points * (m.subject.credits if m.subject else 4) for m in marks_list)
            cgpa = round(weighted_gp / total_credits, 2) if total_credits else 0.0
            fail_count = sum(1 for m in marks_list if m.grade == "F")

            # Semester-wise SGPA trend
            sem_groups = defaultdict(list)
            for m in marks_list:
                sem_num = m.subject.semester if m.subject else s.current_semester
                sem_groups[sem_num].append((m.grade_points, m.subject.credits if m.subject else 4))
            sem_nums = sorted(sem_groups.keys())
            sem_sgpas = [
                sum(gp * cr for gp, cr in sem_groups[sn]) / max(1, sum(cr for _, cr in sem_groups[sn]))
                for sn in sem_nums
            ]
            trend_slope = _ols_slope([float(sn) for sn in sem_nums], sem_sgpas) if len(sem_nums) >= 2 else 0.0

            mark_assign_pcts = [((m.assignment_score + m.lab_score) / 20.0) * 100.0 for m in marks_list]
        else:
            internal_avg_pct = 0.0
            external_avg_pct = 0.0
            overall_score = 0.0
            cgpa = 0.0
            fail_count = 0
            trend_slope = 0.0
            mark_assign_pcts = []

        sub_pcts = [
            (sub.marks_awarded / sub.assignment.max_marks) * 100.0
            for sub in s.submissions
            if sub.marks_awarded is not None and sub.assignment and sub.assignment.max_marks > 0
        ]
        combined_assign = sub_pcts + mark_assign_pcts
        assignment_pct = round(_mean(combined_assign), 2) if combined_assign else 70.0

        eval_projects = [p.score for p in s.projects if p.score is not None]
        project_score = round(_mean(eval_projects), 2) if eval_projects else 72.0

        records.append({
            "student_id": s.id,
            "user_id": s.user_id,
            "roll_number": s.roll_number,
            "full_name": s.user.full_name if s.user else s.roll_number,
            "email": s.user.email if s.user else "",
            "academic_year": s.academic_year,
            "current_semester": s.current_semester,
            "section": s.section,
            "attendance_pct": attendance_pct,
            "total_classes": total_att,
            "attended_classes": present_att,
            "internal_avg_pct": internal_avg_pct,
            "assignment_pct": assignment_pct,
            "project_score": project_score,
            "external_avg_pct": external_avg_pct,
            "overall_score": overall_score,
            "cgpa": cgpa,
            "fail_count": fail_count,
            "trend_slope": trend_slope,
            "project_count": len(s.projects),
        })

    return records


def _build_explainability(rec: Dict[str, Any], risk_prob: float) -> Tuple[str, List[str], List[str]]:
    """Determine risk tier, human-readable drivers, and actionable ML interventions."""
    drivers = []
    actions = []

    if rec["attendance_pct"] < ATTENDANCE_CRITICAL_THRESHOLD:
        drivers.append(f"Critical attendance deficit ({rec['attendance_pct']}% < {ATTENDANCE_CRITICAL_THRESHOLD}%)")
        actions.append("Schedule immediate mentor check-in and attendance recovery plan.")
    elif rec["attendance_pct"] < ATTENDANCE_MIN_THRESHOLD:
        drivers.append(f"Attendance below 75% eligibility threshold ({rec['attendance_pct']}%)")
        actions.append("Maintain >= 85% attendance over the next 3 weeks to regain exam eligibility.")

    if rec["internal_avg_pct"] < 55.0:
        drivers.append(f"Low internal exam average ({rec['internal_avg_pct']}%)")
        actions.append("Focus on foundational theory revisions and weekly faculty office hours.")

    if rec["assignment_pct"] < 65.0:
        drivers.append(f"Assignment & lab consistency lag ({rec['assignment_pct']}%)")
        actions.append("Complete pending lab worksheets and submit upcoming assignments on time.")

    if rec["fail_count"] > 0:
        drivers.append(f"{rec['fail_count']} subject(s) currently below passing grade")
        actions.append("Enroll in remedial peer-tutoring sessions for failed/borderline core subjects.")

    if rec["trend_slope"] < -0.35:
        drivers.append(f"Declining semester SGPA trajectory (slope {rec['trend_slope']})")
        actions.append("Review workload balance and target high-credit core subjects first.")

    if not drivers:
        drivers.append("Strong academic indicators across attendance, internals, and coursework")
        actions.append("Continue current study cadence; consider advanced research or Kaggle/capstone challenges.")

    if risk_prob >= 0.72 or rec["attendance_pct"] < ATTENDANCE_CRITICAL_THRESHOLD or rec["fail_count"] >= 2:
        tier = "Critical"
    elif risk_prob >= 0.48 or rec["attendance_pct"] < ATTENDANCE_MIN_THRESHOLD or rec["fail_count"] == 1:
        tier = "High"
    elif risk_prob >= 0.28 or rec["overall_score"] < 68.0:
        tier = "Moderate"
    else:
        tier = "Low"

    return tier, drivers, actions


def run_academic_ml_pipeline(db: Session) -> Dict[str, Any]:
    """Execute full Data Science pipeline over all CSE (AI & ML) student records."""
    features = extract_student_features(db)
    if not features:
        return {
            "students": [],
            "regression": {"r2": 0.0, "mae": 0.0, "cv_r2": 0.0, "cv_mae": 0.0, "feature_importance": []},
            "classification": {"accuracy": 1.0, "f1_score": 1.0},
            "clusters": [],
            "correlation_matrix": {"labels": [], "matrix": []},
        }

    X = [
        [r["attendance_pct"], r["internal_avg_pct"], r["assignment_pct"], r["project_score"]]
        for r in features
    ]
    y_score = [r["overall_score"] for r in features]
    y_risk = [
        1 if (r["overall_score"] < 60.0 or r["attendance_pct"] < ATTENDANCE_MIN_THRESHOLD or r["fail_count"] > 0) else 0
        for r in features
    ]

    reg_model = _fit_ridge(X, y_score, l2_alpha=1.5)
    cv_metrics = _cross_val_ridge(X, y_score, folds=5)
    clf_model = _fit_logistic(X, y_risk)
    cluster_ids, cluster_names, cluster_summaries = _kmeans_cluster(X, k=4)

    # Z-scores & percentile ranks across cohort
    scores_sorted = sorted(y_score)
    mu_score = _mean(y_score)
    sd_score = _std(y_score)

    enriched = []
    for idx, rec in enumerate(features):
        pred_score = _predict_ridge(reg_model, X[idx])
        risk_prob = _predict_logistic(clf_model, X[idx])
        tier, drivers, actions = _build_explainability(rec, risk_prob)

        rank_pos = sum(1 for v in scores_sorted if v <= rec["overall_score"])
        percentile = round((rank_pos / len(scores_sorted)) * 100.0, 1)
        z_score = round((rec["overall_score"] - mu_score) / sd_score, 2)

        enriched.append({
            **rec,
            "predicted_score": pred_score,
            "risk_probability": round(risk_prob * 100.0, 1),
            "risk_tier": tier,
            "risk_drivers": drivers,
            "recommendations": actions,
            "cluster_id": cluster_ids[idx],
            "cluster_label": cluster_names[idx],
            "z_score": z_score,
            "percentile_rank": percentile,
        })

    # Feature importance from standardized regression weights
    feat_names = ["Attendance %", "Internal Exams %", "Assignments & Labs %", "Course Projects"]
    abs_weights = [abs(w) for w in reg_model["weights"][1:]]
    total_abs = sum(abs_weights) or 1.0
    feature_importance = [
        {
            "feature": feat_names[i],
            "standardized_weight": round(reg_model["weights"][i + 1], 3),
            "importance_pct": round((abs_weights[i] / total_abs) * 100.0, 1),
        }
        for i in range(len(feat_names))
    ]
    feature_importance.sort(key=lambda f: f["importance_pct"], reverse=True)

    # 5x5 Pearson Correlation Matrix
    corr_labels = ["Attendance %", "Internals %", "Assignments %", "Projects", "Overall Score"]
    series = [
        [r["attendance_pct"] for r in features],
        [r["internal_avg_pct"] for r in features],
        [r["assignment_pct"] for r in features],
        [r["project_score"] for r in features],
        y_score,
    ]
    corr_matrix = [
        [_pearson(series[i], series[j]) for j in range(len(corr_labels))]
        for i in range(len(corr_labels))
    ]

    return {
        "students": enriched,
        "regression": {
            "model_name": "Standardized Ridge Regression (L2=1.5)",
            "r2": reg_model["r2"],
            "mae": reg_model["mae"],
            "cv_r2": cv_metrics["cv_r2"],
            "cv_mae": cv_metrics["cv_mae"],
            "feature_importance": feature_importance,
            "model_params": reg_model,
        },
        "classification": {
            "model_name": "L2-Regularized Logistic Regression",
            "accuracy": clf_model["accuracy"],
            "f1_score": clf_model["f1_score"],
            "model_params": clf_model,
        },
        "clusters": cluster_summaries,
        "correlation_matrix": {
            "labels": corr_labels,
            "matrix": corr_matrix,
        },
    }


def simulate_student_what_if(
    db: Session,
    attendance_pct: float,
    internal_avg_pct: float,
    assignment_pct: float,
    project_score: float,
) -> Dict[str, Any]:
    """Run live ML What-If simulation using the fitted Ridge and Logistic models."""
    pipeline = run_academic_ml_pipeline(db)
    reg_params = pipeline["regression"].get("model_params")
    clf_params = pipeline["classification"].get("model_params")
    x = [attendance_pct, internal_avg_pct, assignment_pct, project_score]

    if reg_params and clf_params:
        pred_score = _predict_ridge(reg_params, x)
        risk_prob = _predict_logistic(clf_params, x)
    else:
        pred_score = round(0.2 * attendance_pct + 0.45 * internal_avg_pct + 0.2 * assignment_pct + 0.15 * project_score, 2)
        risk_prob = 0.25 if pred_score >= 65 else 0.75

    estimated_cgpa = round(max(4.0, min(10.0, pred_score / 10.0 + 0.35)), 2)
    dummy_rec = {
        "attendance_pct": attendance_pct,
        "internal_avg_pct": internal_avg_pct,
        "assignment_pct": assignment_pct,
        "fail_count": 1 if pred_score < 45 else 0,
        "trend_slope": 0.0,
        "overall_score": pred_score,
    }
    tier, drivers, actions = _build_explainability(dummy_rec, risk_prob)
    return {
        "predicted_score": pred_score,
        "estimated_cgpa": estimated_cgpa,
        "risk_probability": round(risk_prob * 100.0, 1),
        "risk_tier": tier,
        "drivers": drivers,
        "recommendations": actions,
    }


def compute_subject_analytics(db: Session) -> List[Dict[str, Any]]:
    """Compute subject-level pass rate, average score, attendance correlation, and difficulty index."""
    subjects = (
        db.query(Subject)
        .options(joinedload(Subject.professor).joinedload(ProfessorProfile.user))
        .all()
    )
    all_marks = db.query(ExamMark).all()
    all_att = db.query(AttendanceRecord).all()

    marks_by_sub = defaultdict(list)
    for m in all_marks:
        marks_by_sub[m.subject_id].append(m)

    att_by_sub_stu = defaultdict(list)
    for a in all_att:
        att_by_sub_stu[(a.subject_id, a.student_id)].append(1.0 if a.status in ("Present", "On Duty") else 0.0)

    results = []
    for sub in subjects:
        s_marks = marks_by_sub.get(sub.id, [])
        totals = [m.total_marks for m in s_marks]
        avg_total = round(_mean(totals), 2) if totals else 0.0
        std_total = round(_std(totals), 2) if len(totals) >= 2 else 0.0
        pass_rate = round((sum(1 for m in s_marks if m.grade != "F") / len(s_marks)) * 100.0, 1) if s_marks else 0.0

        # Correlation between subject attendance % and subject total marks
        att_xs, mark_ys = [], []
        for m in s_marks:
            att_vals = att_by_sub_stu.get((sub.id, m.student_id), [])
            if att_vals:
                att_xs.append(_mean(att_vals) * 100.0)
                mark_ys.append(m.total_marks)
        att_corr = _pearson(att_xs, mark_ys)

        prof_name = sub.professor.user.full_name if (sub.professor and sub.professor.user) else "Unassigned"
        results.append({
            "subject_id": sub.id,
            "code": sub.code,
            "name": sub.name,
            "academic_year": sub.academic_year,
            "semester": sub.semester,
            "credits": sub.credits,
            "category": sub.category,
            "professor_name": prof_name,
            "evaluated_students": len(s_marks),
            "avg_score": avg_total,
            "std_dev": std_total,
            "pass_rate": pass_rate,
            "difficulty_index": round(max(0.0, 100.0 - avg_total), 1) if s_marks else 0.0,
            "attendance_score_corr": att_corr,
        })

    return results
