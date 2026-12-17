"""Professor dashboard API routes: attendance, audit, marks, assignments, projects, analytics."""

from collections import defaultdict
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.auth import require_role
from app.config import ATTENDANCE_CRITICAL_THRESHOLD, ATTENDANCE_MIN_THRESHOLD, compute_grade
from app.database import get_db
from app.ml_engine import compute_subject_analytics, run_academic_ml_pipeline
from app.models import (
    Assignment,
    AssignmentSubmission,
    AttendanceAudit,
    AttendanceRecord,
    ExamMark,
    MarksAudit,
    ProfessorProfile,
    StudentProfile,
    StudentProject,
    Subject,
    User,
)
from app.schemas import (
    AssignmentCreateRequest,
    AssignmentGradeRequest,
    AttendanceBulkSaveRequest,
    AttendanceEditRequest,
    MarksBulkSaveRequest,
    ProjectEvaluateRequest,
)

router = APIRouter(prefix="/api/professor", tags=["Professor"])


def _get_authorized_subject(db: Session, current_user: User, subject_id: int) -> Subject:
    """Verify subject exists and current professor is assigned to it (or user is admin)."""
    subject = db.query(Subject).filter(Subject.id == subject_id).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found.")
    if current_user.role == "admin":
        return subject
    prof = db.query(ProfessorProfile).filter(ProfessorProfile.user_id == current_user.id).first()
    if not prof or subject.professor_id != prof.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to manage records for this subject.",
        )
    return subject


def _student_subject_attendance_pct(db: Session, student_id: int, subject_id: int):
    recs = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.student_id == student_id, AttendanceRecord.subject_id == subject_id)
        .all()
    )
    total = len(recs)
    attended = sum(1 for r in recs if r.status in ("Present", "On Duty"))
    pct = round((attended / total) * 100.0, 1) if total else 0.0
    return attended, total, pct


@router.get("/subjects")
def list_assigned_subjects(
    academic_year: Optional[int] = Query(default=None, ge=1, le=3),
    semester: Optional[int] = Query(default=None, ge=1, le=6),
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """List subjects assigned to the logged-in professor (or all subjects for admin)."""
    q = db.query(Subject)
    if current_user.role == "professor":
        prof = db.query(ProfessorProfile).filter(ProfessorProfile.user_id == current_user.id).first()
        if not prof:
            return []
        q = q.filter(Subject.professor_id == prof.id)
    if academic_year is not None:
        q = q.filter(Subject.academic_year == academic_year)
    if semester is not None:
        q = q.filter(Subject.semester == semester)
    subjects = q.order_by(Subject.academic_year, Subject.semester, Subject.code).all()
    return [
        {
            "id": s.id,
            "code": s.code,
            "name": s.name,
            "academic_year": s.academic_year,
            "semester": s.semester,
            "credits": s.credits,
            "category": s.category,
        }
        for s in subjects
    ]


@router.get("/attendance/sheet")
def get_attendance_sheet(
    subject_id: int,
    attendance_date: date,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Load complete student list for the subject's year alongside existing attendance for date."""
    subject = _get_authorized_subject(db, current_user, subject_id)
    students = (
        db.query(StudentProfile)
        .options(joinedload(StudentProfile.user))
        .filter(StudentProfile.academic_year == subject.academic_year)
        .order_by(StudentProfile.roll_number)
        .all()
    )
    day_records = {
        r.student_id: r
        for r in db.query(AttendanceRecord)
        .filter(AttendanceRecord.subject_id == subject_id, AttendanceRecord.attendance_date == attendance_date)
        .all()
    }

    rows = []
    for stu in students:
        rec = day_records.get(stu.id)
        attended, total, pct = _student_subject_attendance_pct(db, stu.id, subject_id)
        rows.append({
            "student_id": stu.id,
            "roll_number": stu.roll_number,
            "full_name": stu.user.full_name if stu.user else stu.roll_number,
            "section": stu.section,
            "attendance_id": rec.id if rec else None,
            "status": rec.status if rec else "Present",
            "already_marked": rec is not None,
            "remarks": rec.remarks if rec else "",
            "attended_classes": attended,
            "total_classes": total,
            "attendance_pct": pct,
        })

    return {
        "subject": {
            "id": subject.id,
            "code": subject.code,
            "name": subject.name,
            "academic_year": subject.academic_year,
            "semester": subject.semester,
        },
        "attendance_date": attendance_date.isoformat(),
        "already_saved_for_date": len(day_records) > 0,
        "students": rows,
    }


@router.post("/attendance/save")
def save_daily_attendance(
    payload: AttendanceBulkSaveRequest,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Save or update daily attendance for a subject; logs immutable audit entries on edits."""
    _get_authorized_subject(db, current_user, payload.subject_id)

    created_count = 0
    updated_count = 0

    for item in payload.entries:
        existing = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.student_id == item.student_id,
                AttendanceRecord.subject_id == payload.subject_id,
                AttendanceRecord.attendance_date == payload.attendance_date,
            )
            .first()
        )
        if existing:
            if existing.status != item.status:
                reason = (payload.edit_reason or "").strip()
                if len(reason) < 3:
                    raise HTTPException(
                        status_code=400,
                        detail="An edit reason (min 3 characters) is required when modifying previously saved attendance.",
                    )
                db.add(
                    AttendanceAudit(
                        attendance_id=existing.id,
                        edited_by_user_id=current_user.id,
                        previous_status=existing.status,
                        new_status=item.status,
                        reason=reason,
                    )
                )
                existing.status = item.status
                updated_count += 1
            if item.remarks is not None:
                existing.remarks = item.remarks
            existing.marked_by_user_id = current_user.id
        else:
            db.add(
                AttendanceRecord(
                    student_id=item.student_id,
                    subject_id=payload.subject_id,
                    attendance_date=payload.attendance_date,
                    status=item.status,
                    remarks=item.remarks,
                    marked_by_user_id=current_user.id,
                )
            )
            created_count += 1

    db.commit()
    return {
        "message": "Attendance saved successfully.",
        "created": created_count,
        "updated": updated_count,
    }


@router.patch("/attendance/{attendance_id}")
def edit_attendance_record(
    attendance_id: int,
    payload: AttendanceEditRequest,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Edit an existing attendance record with mandatory authorization & audit history."""
    rec = db.query(AttendanceRecord).filter(AttendanceRecord.id == attendance_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Attendance record not found.")
    _get_authorized_subject(db, current_user, rec.subject_id)

    prev = rec.status
    rec.status = payload.status
    if payload.remarks is not None:
        rec.remarks = payload.remarks
    rec.marked_by_user_id = current_user.id

    db.add(
        AttendanceAudit(
            attendance_id=rec.id,
            edited_by_user_id=current_user.id,
            previous_status=prev,
            new_status=payload.status,
            reason=payload.reason.strip(),
        )
    )
    db.commit()
    return {"message": "Attendance updated and audited.", "previous_status": prev, "new_status": payload.status}


@router.get("/attendance/student/{student_id}")
def get_individual_student_attendance(
    student_id: int,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Inspect an individual student's subject-wise attendance and recent daily logs."""
    stu = (
        db.query(StudentProfile)
        .options(joinedload(StudentProfile.user))
        .filter(StudentProfile.id == student_id)
        .first()
    )
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found.")

    subjects = db.query(Subject).filter(Subject.academic_year == stu.academic_year).all()
    subject_breakdown = []
    for sub in subjects:
        attended, total, pct = _student_subject_attendance_pct(db, stu.id, sub.id)
        subject_breakdown.append({
            "subject_id": sub.id,
            "code": sub.code,
            "name": sub.name,
            "attended": attended,
            "total": total,
            "attendance_pct": pct,
        })

    recent_logs = (
        db.query(AttendanceRecord)
        .options(joinedload(AttendanceRecord.subject))
        .filter(AttendanceRecord.student_id == stu.id)
        .order_by(AttendanceRecord.attendance_date.desc())
        .limit(40)
        .all()
    )

    return {
        "student": {
            "student_id": stu.id,
            "roll_number": stu.roll_number,
            "full_name": stu.user.full_name if stu.user else stu.roll_number,
            "academic_year": stu.academic_year,
            "current_semester": stu.current_semester,
            "section": stu.section,
        },
        "subject_breakdown": subject_breakdown,
        "recent_logs": [
            {
                "attendance_id": r.id,
                "date": r.attendance_date.isoformat(),
                "subject_code": r.subject.code if r.subject else "",
                "subject_name": r.subject.name if r.subject else "",
                "status": r.status,
                "remarks": r.remarks or "",
            }
            for r in recent_logs
        ],
    }


@router.get("/attendance/monthly-report")
def get_monthly_attendance_report(
    subject_id: int,
    month: str = Query(..., pattern=r"^\d{4}-\d{2}$", description="YYYY-MM"),
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Generate monthly attendance report for a subject."""
    subject = _get_authorized_subject(db, current_user, subject_id)
    yr_num, mo_num = map(int, month.split("-"))
    start_dt = date(yr_num, mo_num, 1)
    end_dt = date(yr_num + (1 if mo_num == 12 else 0), (1 if mo_num == 12 else mo_num + 1), 1)

    students = (
        db.query(StudentProfile)
        .options(joinedload(StudentProfile.user))
        .filter(StudentProfile.academic_year == subject.academic_year)
        .order_by(StudentProfile.roll_number)
        .all()
    )
    recs = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.subject_id == subject_id,
            AttendanceRecord.attendance_date >= start_dt,
            AttendanceRecord.attendance_date < end_dt,
        )
        .all()
    )
    by_stu = defaultdict(list)
    for r in recs:
        by_stu[r.student_id].append(r)

    report_rows = []
    for stu in students:
        s_recs = by_stu.get(stu.id, [])
        present = sum(1 for r in s_recs if r.status == "Present")
        on_duty = sum(1 for r in s_recs if r.status == "On Duty")
        absent = sum(1 for r in s_recs if r.status == "Absent")
        total = len(s_recs)
        pct = round(((present + on_duty) / total) * 100.0, 1) if total else 0.0
        if pct >= ATTENDANCE_MIN_THRESHOLD:
            status_flag = "Eligible"
        elif pct >= ATTENDANCE_CRITICAL_THRESHOLD:
            status_flag = "Warning"
        else:
            status_flag = "Shortage"
        report_rows.append({
            "student_id": stu.id,
            "roll_number": stu.roll_number,
            "full_name": stu.user.full_name if stu.user else stu.roll_number,
            "section": stu.section,
            "present": present,
            "on_duty": on_duty,
            "absent": absent,
            "total_classes": total,
            "attendance_pct": pct,
            "eligibility": status_flag,
        })

    return {
        "subject": {"id": subject.id, "code": subject.code, "name": subject.name, "academic_year": subject.academic_year},
        "month": month,
        "rows": report_rows,
    }


@router.get("/attendance/audits")
def list_attendance_audits(
    subject_id: Optional[int] = None,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Return attendance edit audit history for professor's subjects."""
    q = (
        db.query(AttendanceAudit)
        .options(
            joinedload(AttendanceAudit.attendance).joinedload(AttendanceRecord.student).joinedload(StudentProfile.user),
            joinedload(AttendanceAudit.attendance).joinedload(AttendanceRecord.subject),
        )
        .order_by(AttendanceAudit.edited_at.desc())
    )
    audits = q.limit(100).all()

    allowed_sub_ids = None
    if current_user.role == "professor":
        prof = db.query(ProfessorProfile).filter(ProfessorProfile.user_id == current_user.id).first()
        allowed_sub_ids = {s.id for s in (prof.subjects if prof else [])}

    editor_names = {u.id: u.full_name for u in db.query(User).all()}
    result = []
    for a in audits:
        att = a.attendance
        if not att or not att.subject:
            continue
        if allowed_sub_ids is not None and att.subject_id not in allowed_sub_ids:
            continue
        if subject_id is not None and att.subject_id != subject_id:
            continue
        result.append({
            "audit_id": a.id,
            "attendance_date": att.attendance_date.isoformat(),
            "subject_code": att.subject.code,
            "subject_name": att.subject.name,
            "roll_number": att.student.roll_number if att.student else "",
            "student_name": att.student.user.full_name if (att.student and att.student.user) else "",
            "previous_status": a.previous_status,
            "new_status": a.new_status,
            "reason": a.reason,
            "edited_by": editor_names.get(a.edited_by_user_id, "System"),
            "edited_at": a.edited_at.isoformat(),
        })
    return result


@router.get("/marks/sheet")
def get_marks_sheet(
    subject_id: int,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Fetch examination marks sheet for a subject across all students of that year."""
    subject = _get_authorized_subject(db, current_user, subject_id)
    students = (
        db.query(StudentProfile)
        .options(joinedload(StudentProfile.user))
        .filter(StudentProfile.academic_year == subject.academic_year)
        .order_by(StudentProfile.roll_number)
        .all()
    )
    existing = {
        m.student_id: m
        for m in db.query(ExamMark).filter(ExamMark.subject_id == subject_id).all()
    }
    rows = []
    for stu in students:
        m = existing.get(stu.id)
        rows.append({
            "student_id": stu.id,
            "roll_number": stu.roll_number,
            "full_name": stu.user.full_name if stu.user else stu.roll_number,
            "section": stu.section,
            "internal_1": m.internal_1 if m else 0.0,
            "internal_2": m.internal_2 if m else 0.0,
            "assignment_score": m.assignment_score if m else 0.0,
            "lab_score": m.lab_score if m else 0.0,
            "external_marks": m.external_marks if m else 0.0,
            "total_marks": m.total_marks if m else 0.0,
            "grade": m.grade if m else "F",
            "grade_points": m.grade_points if m else 0.0,
        })
    return {
        "subject": {"id": subject.id, "code": subject.code, "name": subject.name, "academic_year": subject.academic_year, "semester": subject.semester},
        "students": rows,
    }


@router.post("/marks/save")
def save_marks_sheet(
    payload: MarksBulkSaveRequest,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Save or update internal, assignment, lab, and external marks with audit trail."""
    _get_authorized_subject(db, current_user, payload.subject_id)
    updated_count = 0
    created_count = 0

    for item in payload.entries:
        internal_avg = (item.internal_1 + item.internal_2) / 2.0
        total = round(min(100.0, internal_avg + item.assignment_score + item.lab_score + item.external_marks), 2)
        _, letter, gp = compute_grade(total, 100.0)

        existing = (
            db.query(ExamMark)
            .filter(ExamMark.student_id == item.student_id, ExamMark.subject_id == payload.subject_id)
            .first()
        )
        if existing:
            if abs(existing.total_marks - total) > 0.01:
                db.add(
                    MarksAudit(
                        exam_mark_id=existing.id,
                        edited_by_user_id=current_user.id,
                        previous_total=existing.total_marks,
                        new_total=total,
                        details=payload.edit_details or "Faculty marks revision",
                    )
                )
            existing.internal_1 = item.internal_1
            existing.internal_2 = item.internal_2
            existing.assignment_score = item.assignment_score
            existing.lab_score = item.lab_score
            existing.external_marks = item.external_marks
            existing.total_marks = total
            existing.grade = letter
            existing.grade_points = gp
            existing.updated_by_user_id = current_user.id
            updated_count += 1
        else:
            db.add(
                ExamMark(
                    student_id=item.student_id,
                    subject_id=payload.subject_id,
                    internal_1=item.internal_1,
                    internal_2=item.internal_2,
                    assignment_score=item.assignment_score,
                    lab_score=item.lab_score,
                    external_marks=item.external_marks,
                    total_marks=total,
                    grade=letter,
                    grade_points=gp,
                    updated_by_user_id=current_user.id,
                )
            )
            created_count += 1

    db.commit()
    return {"message": "Examination marks saved.", "created": created_count, "updated": updated_count}


@router.get("/assignments")
def list_professor_assignments(
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """List assignments for subjects taught by this professor."""
    q = db.query(Assignment).options(joinedload(Assignment.subject), joinedload(Assignment.submissions))
    if current_user.role == "professor":
        prof = db.query(ProfessorProfile).filter(ProfessorProfile.user_id == current_user.id).first()
        sub_ids = [s.id for s in (prof.subjects if prof else [])]
        if not sub_ids:
            return []
        q = q.filter(Assignment.subject_id.in_(sub_ids))
    items = q.order_by(Assignment.due_date.desc()).all()
    return [
        {
            "id": a.id,
            "subject_id": a.subject_id,
            "subject_code": a.subject.code if a.subject else "",
            "subject_name": a.subject.name if a.subject else "",
            "academic_year": a.subject.academic_year if a.subject else 1,
            "title": a.title,
            "description": a.description,
            "due_date": a.due_date.isoformat(),
            "max_marks": a.max_marks,
            "submission_count": len(a.submissions),
            "graded_count": sum(1 for sub in a.submissions if sub.marks_awarded is not None),
        }
        for a in items
    ]


@router.post("/assignments")
def create_assignment(
    payload: AssignmentCreateRequest,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Create a new subject assignment."""
    _get_authorized_subject(db, current_user, payload.subject_id)
    asg = Assignment(
        subject_id=payload.subject_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        due_date=payload.due_date,
        max_marks=payload.max_marks,
        created_by_user_id=current_user.id,
    )
    db.add(asg)
    db.commit()
    db.refresh(asg)
    return {"message": "Assignment published.", "id": asg.id}


@router.get("/assignments/{assignment_id}/submissions")
def list_assignment_submissions(
    assignment_id: int,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """List student submissions for an assignment."""
    asg = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not asg:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    _get_authorized_subject(db, current_user, asg.subject_id)
    subs = (
        db.query(AssignmentSubmission)
        .options(joinedload(AssignmentSubmission.student).joinedload(StudentProfile.user))
        .filter(AssignmentSubmission.assignment_id == assignment_id)
        .order_by(AssignmentSubmission.submitted_at.desc())
        .all()
    )
    return {
        "assignment": {"id": asg.id, "title": asg.title, "max_marks": asg.max_marks},
        "submissions": [
            {
                "id": s.id,
                "student_id": s.student_id,
                "roll_number": s.student.roll_number if s.student else "",
                "student_name": s.student.user.full_name if (s.student and s.student.user) else "",
                "submission_text": s.submission_text,
                "artifact_url": s.artifact_url or "",
                "status": s.status,
                "marks_awarded": s.marks_awarded,
                "feedback": s.feedback or "",
                "submitted_at": s.submitted_at.isoformat(),
            }
            for s in subs
        ],
    }


@router.post("/submissions/{submission_id}/grade")
def grade_submission(
    submission_id: int,
    payload: AssignmentGradeRequest,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Grade a student assignment submission."""
    sub = db.query(AssignmentSubmission).options(joinedload(AssignmentSubmission.assignment)).filter(AssignmentSubmission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    _get_authorized_subject(db, current_user, sub.assignment.subject_id)
    if payload.marks_awarded > sub.assignment.max_marks:
        raise HTTPException(status_code=400, detail=f"Marks cannot exceed max_marks ({sub.assignment.max_marks}).")
    sub.marks_awarded = payload.marks_awarded
    sub.feedback = payload.feedback
    sub.status = "Graded"
    db.commit()
    return {"message": "Submission graded."}


@router.get("/projects")
def list_projects_for_professor(
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """List AI/ML student projects linked to professor's subjects or department."""
    q = db.query(StudentProject).options(
        joinedload(StudentProject.student).joinedload(StudentProfile.user),
        joinedload(StudentProject.subject),
    )
    if current_user.role == "professor":
        prof = db.query(ProfessorProfile).filter(ProfessorProfile.user_id == current_user.id).first()
        sub_ids = {s.id for s in (prof.subjects if prof else [])}
        projects = [p for p in q.order_by(StudentProject.created_at.desc()).all() if (p.subject_id in sub_ids or p.subject_id is None)]
    else:
        projects = q.order_by(StudentProject.created_at.desc()).all()

    return [
        {
            "id": p.id,
            "student_id": p.student_id,
            "roll_number": p.student.roll_number if p.student else "",
            "student_name": p.student.user.full_name if (p.student and p.student.user) else "",
            "academic_year": p.student.academic_year if p.student else 1,
            "subject_code": p.subject.code if p.subject else "Capstone",
            "title": p.title,
            "domain": p.domain,
            "tech_stack": p.tech_stack,
            "summary": p.summary,
            "repo_url": p.repo_url or "",
            "status": p.status,
            "score": p.score,
            "faculty_remarks": p.faculty_remarks or "",
        }
        for p in projects
    ]


@router.post("/projects/{project_id}/evaluate")
def evaluate_project(
    project_id: int,
    payload: ProjectEvaluateRequest,
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Evaluate and score a student's AI/ML project."""
    proj = db.query(StudentProject).filter(StudentProject.id == project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    if proj.subject_id is not None:
        _get_authorized_subject(db, current_user, proj.subject_id)
    proj.score = payload.score
    proj.status = payload.status
    proj.faculty_remarks = payload.faculty_remarks
    db.commit()
    return {"message": "Project evaluation saved."}


@router.get("/analytics")
def get_professor_analytics(
    current_user: User = Depends(require_role("professor", "admin")),
    db: Session = Depends(get_db),
):
    """Return subject-level analytics and at-risk students across professor's classes."""
    sub_analytics = compute_subject_analytics(db)
    ml_out = run_academic_ml_pipeline(db)

    if current_user.role == "professor":
        prof = db.query(ProfessorProfile).filter(ProfessorProfile.user_id == current_user.id).first()
        assigned_ids = {s.id for s in (prof.subjects if prof else [])}
        assigned_years = {s.academic_year for s in (prof.subjects if prof else [])}
        sub_analytics = [sa for sa in sub_analytics if sa["subject_id"] in assigned_ids]
        cohort_students = [st for st in ml_out["students"] if st["academic_year"] in assigned_years]
    else:
        cohort_students = ml_out["students"]

    at_risk = [
        st for st in cohort_students if st["risk_tier"] in ("Critical", "High", "Moderate")
    ]
    at_risk.sort(key=lambda s: s["risk_probability"], reverse=True)

    return {
        "subjects": sub_analytics,
        "at_risk_students": at_risk,
        "cohort_students": cohort_students,
        "regression_metrics": {
            "r2": ml_out["regression"]["r2"],
            "cv_r2": ml_out["regression"]["cv_r2"],
            "mae": ml_out["regression"]["mae"],
        },
    }
