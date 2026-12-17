"""CSV report download endpoints for Attendance, Department Analytics, and Transcripts."""

import csv
import io
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_user, require_role
from app.database import get_db
from app.ml_engine import run_academic_ml_pipeline
from app.models import ExamMark, StudentProfile, User
from app.routers.professor_router import get_monthly_attendance_report

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _csv_response(filename: str, headers: list, rows: list) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/attendance-monthly.csv")
def export_monthly_attendance_csv(
    subject_id: int,
    month: str = Query(..., pattern=r"^\d{4}-\d{2}$"),
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Download monthly attendance report as CSV."""
    report = get_monthly_attendance_report(subject_id=subject_id, month=month, current_user=current_user, db=db)
    headers = ["Roll Number", "Student Name", "Section", "Present", "On Duty", "Absent", "Total Classes", "Attendance %", "Eligibility"]
    rows = [
        [
            r["roll_number"],
            r["full_name"],
            r["section"],
            r["present"],
            r["on_duty"],
            r["absent"],
            r["total_classes"],
            r["attendance_pct"],
            r["eligibility"],
        ]
        for r in report["rows"]
    ]
    sub_code = report["subject"]["code"]
    return _csv_response(f"attendance_{sub_code}_{month}.csv", headers, rows)


@router.get("/department-analytics.csv")
def export_department_analytics_csv(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Download department-wide student ML analytics & risk report as CSV."""
    ml_out = run_academic_ml_pipeline(db)
    headers = [
        "Roll Number",
        "Name",
        "Year",
        "Semester",
        "Section",
        "Attendance %",
        "Internal Avg %",
        "Assignment %",
        "Project Score",
        "Overall Score",
        "Predicted Score",
        "CGPA",
        "Percentile Rank",
        "Risk Probability %",
        "Risk Tier",
        "ML Cluster",
    ]
    rows = [
        [
            s["roll_number"],
            s["full_name"],
            s["academic_year"],
            s["current_semester"],
            s["section"],
            s["attendance_pct"],
            s["internal_avg_pct"],
            s["assignment_pct"],
            s["project_score"],
            s["overall_score"],
            s["predicted_score"],
            s["cgpa"],
            s["percentile_rank"],
            s["risk_probability"],
            s["risk_tier"],
            s["cluster_label"],
        ]
        for s in ml_out["students"]
    ]
    return _csv_response("cse_aiml_department_ml_analytics.csv", headers, rows)


@router.get("/student-transcript.csv")
def export_student_transcript_csv(
    student_id: int = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download academic transcript CSV for the logged-in student (or specified student for faculty/HOD)."""
    if current_user.role == "student":
        stu = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    else:
        if student_id is None:
            raise HTTPException(status_code=400, detail="student_id is required for faculty/admin export.")
        stu = db.query(StudentProfile).filter(StudentProfile.id == student_id).first()

    if not stu:
        raise HTTPException(status_code=404, detail="Student not found.")

    marks = (
        db.query(ExamMark)
        .options(joinedload(ExamMark.subject))
        .filter(ExamMark.student_id == stu.id)
        .all()
    )
    marks.sort(key=lambda m: (m.subject.semester if m.subject else 0, m.subject.code if m.subject else ""))

    headers = ["Semester", "Subject Code", "Subject Name", "Credits", "Internal 1 (20)", "Internal 2 (20)", "Assignment (10)", "Lab (10)", "External (60)", "Total (100)", "Grade", "Grade Points"]
    rows = [
        [
            m.subject.semester if m.subject else "",
            m.subject.code if m.subject else "",
            m.subject.name if m.subject else "",
            m.subject.credits if m.subject else "",
            m.internal_1,
            m.internal_2,
            m.assignment_score,
            m.lab_score,
            m.external_marks,
            m.total_marks,
            m.grade,
            m.grade_points,
        ]
        for m in marks
    ]
    return _csv_response(f"transcript_{stu.roll_number}.csv", headers, rows)
