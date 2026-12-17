"""Student dashboard API routes: overview, attendance, marks, assignments, projects, AI simulator."""

import math
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.auth import require_role
from app.config import ATTENDANCE_CRITICAL_THRESHOLD, ATTENDANCE_MIN_THRESHOLD
from app.database import get_db
from app.ml_engine import run_academic_ml_pipeline, simulate_student_what_if
from app.models import (
    Assignment,
    AssignmentSubmission,
    AttendanceRecord,
    ExamMark,
    StudentProfile,
    StudentProject,
    Subject,
    User,
)
from app.schemas import AssignmentSubmitRequest, ProjectCreateRequest, WhatIfSimulationRequest

router = APIRouter(prefix="/api/student", tags=["Student"])


def _get_student_profile(db: Session, user: User) -> StudentProfile:
    stu = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if not stu:
        raise HTTPException(status_code=404, detail="Student profile not found.")
    return stu


@router.get("/dashboard")
def get_student_dashboard(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """Return personalized academic KPIs, ML predictions, risk tier, and study recommendations."""
    stu = _get_student_profile(db, current_user)
    ml_out = run_academic_ml_pipeline(db)
    me_ml = next((s for s in ml_out["students"] if s["student_id"] == stu.id), None)
    if not me_ml:
        raise HTTPException(status_code=404, detail="Analytics record unavailable.")

    # Current semester SGPA
    cur_marks = (
        db.query(ExamMark)
        .join(Subject)
        .filter(ExamMark.student_id == stu.id, Subject.semester == stu.current_semester)
        .all()
    )
    if cur_marks:
        tot_cr = sum(m.subject.credits for m in cur_marks)
        cur_sgpa = round(sum(m.grade_points * m.subject.credits for m in cur_marks) / max(1, tot_cr), 2)
    else:
        cur_sgpa = me_ml["cgpa"]

    year_peers = [s for s in ml_out["students"] if s["academic_year"] == stu.academic_year]
    year_peers_sorted = sorted(year_peers, key=lambda s: s["overall_score"], reverse=True)
    year_rank = next((idx + 1 for idx, s in enumerate(year_peers_sorted) if s["student_id"] == stu.id), 1)

    return {
        "profile": {
            "student_id": stu.id,
            "roll_number": stu.roll_number,
            "full_name": current_user.full_name,
            "academic_year": stu.academic_year,
            "current_semester": stu.current_semester,
            "section": stu.section,
            "batch": stu.batch,
            "mentor_name": stu.mentor_name or "Department Mentor",
        },
        "kpis": {
            "cgpa": me_ml["cgpa"],
            "current_sgpa": cur_sgpa,
            "overall_score": me_ml["overall_score"],
            "attendance_pct": me_ml["attendance_pct"],
            "attended_classes": me_ml["attended_classes"],
            "total_classes": me_ml["total_classes"],
            "year_rank": year_rank,
            "year_cohort_size": len(year_peers_sorted),
            "percentile_rank": me_ml["percentile_rank"],
            "z_score": me_ml["z_score"],
        },
        "ml_insights": {
            "predicted_score": me_ml["predicted_score"],
            "risk_probability": me_ml["risk_probability"],
            "risk_tier": me_ml["risk_tier"],
            "cluster_label": me_ml["cluster_label"],
            "trend_slope": me_ml["trend_slope"],
            "risk_drivers": me_ml["risk_drivers"],
            "recommendations": me_ml["recommendations"],
            "internal_avg_pct": me_ml["internal_avg_pct"],
            "assignment_pct": me_ml["assignment_pct"],
            "project_score": me_ml["project_score"],
        },
    }


@router.get("/attendance")
def get_student_attendance(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """Return subject-wise attendance stats, 75% recovery calculator, and recent daily logs."""
    stu = _get_student_profile(db, current_user)
    subjects = db.query(Subject).filter(Subject.academic_year == stu.academic_year).order_by(Subject.semester, Subject.code).all()
    records = (
        db.query(AttendanceRecord)
        .options(joinedload(AttendanceRecord.subject))
        .filter(AttendanceRecord.student_id == stu.id)
        .order_by(AttendanceRecord.attendance_date.desc())
        .all()
    )

    by_sub = defaultdict(list)
    for r in records:
        by_sub[r.subject_id].append(r)

    subject_stats = []
    for sub in subjects:
        s_recs = by_sub.get(sub.id, [])
        total = len(s_recs)
        present = sum(1 for r in s_recs if r.status == "Present")
        on_duty = sum(1 for r in s_recs if r.status == "On Duty")
        absent = sum(1 for r in s_recs if r.status == "Absent")
        attended = present + on_duty
        pct = round((attended / total) * 100.0, 1) if total else 0.0

        # Calculate classes needed to hit 75%: (attended + k) / (total + k) >= 0.75 => k >= 3*total - 4*attended
        if total == 0:
            recovery_msg = "No classes logged yet"
        elif pct >= ATTENDANCE_MIN_THRESHOLD:
            safe_skips = max(0, int(math.floor((attended / 0.75) - total)))
            recovery_msg = f"Eligible (buffer: {safe_skips} class{'es' if safe_skips != 1 else ''})"
        else:
            needed = max(1, int(math.ceil(3 * total - 4 * attended)))
            recovery_msg = f"Attend next {needed} consecutive class{'es' if needed != 1 else ''} for 75%"

        tier = "Eligible" if pct >= ATTENDANCE_MIN_THRESHOLD else ("Warning" if pct >= ATTENDANCE_CRITICAL_THRESHOLD else "Shortage")
        subject_stats.append({
            "subject_id": sub.id,
            "code": sub.code,
            "name": sub.name,
            "semester": sub.semester,
            "present": present,
            "on_duty": on_duty,
            "absent": absent,
            "total": total,
            "attendance_pct": pct,
            "status_tier": tier,
            "guidance": recovery_msg,
        })

    return {
        "subjects": subject_stats,
        "recent_logs": [
            {
                "date": r.attendance_date.isoformat(),
                "subject_code": r.subject.code if r.subject else "",
                "subject_name": r.subject.name if r.subject else "",
                "status": r.status,
                "remarks": r.remarks or "",
            }
            for r in records[:50]
        ],
    }


@router.get("/marks")
def get_student_marks(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """Return subject-wise marks and semester-wise SGPA progression."""
    stu = _get_student_profile(db, current_user)
    marks = (
        db.query(ExamMark)
        .options(joinedload(ExamMark.subject))
        .filter(ExamMark.student_id == stu.id)
        .all()
    )

    rows = []
    sem_groups = defaultdict(list)
    for m in marks:
        if not m.subject:
            continue
        internal_comp = round(((m.internal_1 + m.internal_2) / 2.0) + m.assignment_score + m.lab_score, 2)
        rows.append({
            "subject_id": m.subject_id,
            "code": m.subject.code,
            "name": m.subject.name,
            "semester": m.subject.semester,
            "credits": m.subject.credits,
            "internal_1": m.internal_1,
            "internal_2": m.internal_2,
            "assignment_score": m.assignment_score,
            "lab_score": m.lab_score,
            "internal_total": internal_comp,
            "external_marks": m.external_marks,
            "total_marks": m.total_marks,
            "grade": m.grade,
            "grade_points": m.grade_points,
        })
        sem_groups[m.subject.semester].append((m.grade_points, m.subject.credits, m.total_marks))

    rows.sort(key=lambda r: (r["semester"], r["code"]))
    sgpa_trend = []
    for sem in sorted(sem_groups.keys()):
        items = sem_groups[sem]
        cr = sum(c for _, c, _ in items)
        sgpa = round(sum(gp * c for gp, c, _ in items) / max(1, cr), 2)
        avg_score = round(sum(t for _, _, t in items) / len(items), 1)
        sgpa_trend.append({"semester": sem, "sgpa": sgpa, "avg_score": avg_score})

    return {"marks": rows, "sgpa_trend": sgpa_trend}


@router.get("/assignments")
def get_student_assignments(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """List assignments for the student's academic year alongside personal submission status."""
    stu = _get_student_profile(db, current_user)
    assignments = (
        db.query(Assignment)
        .join(Subject)
        .options(joinedload(Assignment.subject))
        .filter(Subject.academic_year == stu.academic_year)
        .order_by(Assignment.due_date.desc())
        .all()
    )
    subs = {
        s.assignment_id: s
        for s in db.query(AssignmentSubmission).filter(AssignmentSubmission.student_id == stu.id).all()
    }
    return [
        {
            "id": a.id,
            "subject_code": a.subject.code if a.subject else "",
            "subject_name": a.subject.name if a.subject else "",
            "title": a.title,
            "description": a.description,
            "due_date": a.due_date.isoformat(),
            "max_marks": a.max_marks,
            "status": subs[a.id].status if a.id in subs else "Pending",
            "submission_text": subs[a.id].submission_text if a.id in subs else "",
            "artifact_url": subs[a.id].artifact_url if a.id in subs else "",
            "marks_awarded": subs[a.id].marks_awarded if a.id in subs else None,
            "feedback": subs[a.id].feedback if a.id in subs else "",
        }
        for a in assignments
    ]


@router.post("/assignments/{assignment_id}/submit")
def submit_assignment(
    assignment_id: int,
    payload: AssignmentSubmitRequest,
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """Submit or update a student's assignment work."""
    stu = _get_student_profile(db, current_user)
    asg = db.query(Assignment).options(joinedload(Assignment.subject)).filter(Assignment.id == assignment_id).first()
    if not asg:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if asg.subject and asg.subject.academic_year != stu.academic_year:
        raise HTTPException(status_code=403, detail="Assignment belongs to another academic year.")

    existing = (
        db.query(AssignmentSubmission)
        .filter(AssignmentSubmission.assignment_id == assignment_id, AssignmentSubmission.student_id == stu.id)
        .first()
    )
    if existing:
        existing.submission_text = payload.submission_text.strip()
        existing.artifact_url = payload.artifact_url
        if existing.status != "Graded":
            existing.status = "Submitted"
    else:
        db.add(
            AssignmentSubmission(
                assignment_id=assignment_id,
                student_id=stu.id,
                submission_text=payload.submission_text.strip(),
                artifact_url=payload.artifact_url,
                status="Submitted",
            )
        )
    db.commit()
    return {"message": "Assignment submitted successfully."}


@router.get("/projects")
def get_student_projects(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """List the student's AI/ML projects and available year subjects."""
    stu = _get_student_profile(db, current_user)
    projs = (
        db.query(StudentProject)
        .options(joinedload(StudentProject.subject))
        .filter(StudentProject.student_id == stu.id)
        .order_by(StudentProject.created_at.desc())
        .all()
    )
    year_subjects = db.query(Subject).filter(Subject.academic_year == stu.academic_year).all()
    return {
        "projects": [
            {
                "id": p.id,
                "title": p.title,
                "domain": p.domain,
                "tech_stack": p.tech_stack,
                "summary": p.summary,
                "repo_url": p.repo_url or "",
                "subject_code": p.subject.code if p.subject else "Capstone",
                "status": p.status,
                "score": p.score,
                "faculty_remarks": p.faculty_remarks or "",
            }
            for p in projs
        ],
        "subjects": [{"id": s.id, "code": s.code, "name": s.name} for s in year_subjects],
    }


@router.post("/projects")
def create_student_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """Register a new AI/ML project in the student's academic portfolio."""
    stu = _get_student_profile(db, current_user)
    proj = StudentProject(
        student_id=stu.id,
        subject_id=payload.subject_id,
        title=payload.title.strip(),
        domain=payload.domain.strip(),
        tech_stack=payload.tech_stack.strip(),
        summary=payload.summary.strip(),
        repo_url=payload.repo_url,
        status="In Progress",
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)
    return {"message": "Project added to your portfolio.", "id": proj.id}


@router.post("/simulate")
def run_what_if_simulation(
    payload: WhatIfSimulationRequest,
    current_user: User = Depends(require_role("student", "professor", "admin")),
    db: Session = Depends(get_db),
):
    """Run live Ridge + Logistic ML What-If performance simulation."""
    return simulate_student_what_if(
        db,
        attendance_pct=payload.attendance_pct,
        internal_avg_pct=payload.internal_avg_pct,
        assignment_pct=payload.assignment_pct,
        project_score=payload.project_score,
    )
