"""HOD / Admin dashboard API routes: department analytics, ML command center, user & subject CRUD, audits."""

from collections import defaultdict
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.auth import hash_password, require_role
from app.database import get_db
from app.ml_engine import compute_subject_analytics, run_academic_ml_pipeline
from app.models import (
    AttendanceAudit,
    AttendanceRecord,
    ExamMark,
    MarksAudit,
    ProfessorProfile,
    StudentProfile,
    Subject,
    User,
)
from app.schemas import (
    ProfessorCreateRequest,
    StudentCreateRequest,
    SubjectAssignProfessorRequest,
    SubjectCreateRequest,
)

router = APIRouter(prefix="/api/admin", tags=["HOD / Admin"])


@router.get("/overview")
def get_department_overview(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Department-wide KPIs, year-wise (1st/2nd/3rd) comparison, semester trends, and subject analytics."""
    ml_out = run_academic_ml_pipeline(db)
    students_ml = ml_out["students"]
    subjects_stats = compute_subject_analytics(db)
    prof_count = db.query(ProfessorProfile).count()

    total_students = len(students_ml)
    avg_att = round(sum(s["attendance_pct"] for s in students_ml) / total_students, 1) if total_students else 0.0
    avg_cgpa = round(sum(s["cgpa"] for s in students_ml) / total_students, 2) if total_students else 0.0
    avg_score = round(sum(s["overall_score"] for s in students_ml) / total_students, 1) if total_students else 0.0
    at_risk_count = sum(1 for s in students_ml if s["risk_tier"] in ("Critical", "High"))
    pass_students = sum(1 for s in students_ml if s["fail_count"] == 0)
    pass_rate = round((pass_students / total_students) * 100.0, 1) if total_students else 0.0

    # Year-wise breakdown (1st, 2nd, 3rd Year)
    year_summary = []
    for yr in (1, 2, 3):
        cohort = [s for s in students_ml if s["academic_year"] == yr]
        if not cohort:
            year_summary.append({
                "academic_year": yr,
                "label": f"{yr}{'st' if yr == 1 else 'nd' if yr == 2 else 'rd'} Year",
                "student_count": 0,
                "avg_attendance": 0.0,
                "avg_cgpa": 0.0,
                "avg_score": 0.0,
                "at_risk_count": 0,
            })
            continue
        year_summary.append({
            "academic_year": yr,
            "label": f"{yr}{'st' if yr == 1 else 'nd' if yr == 2 else 'rd'} Year",
            "student_count": len(cohort),
            "avg_attendance": round(sum(s["attendance_pct"] for s in cohort) / len(cohort), 1),
            "avg_cgpa": round(sum(s["cgpa"] for s in cohort) / len(cohort), 2),
            "avg_score": round(sum(s["overall_score"] for s in cohort) / len(cohort), 1),
            "at_risk_count": sum(1 for s in cohort if s["risk_tier"] in ("Critical", "High")),
        })

    # Semester-wise aggregation from ExamMark
    all_marks = db.query(ExamMark).options(joinedload(ExamMark.subject)).all()
    sem_buckets = defaultdict(list)
    for m in all_marks:
        if m.subject:
            sem_buckets[m.subject.semester].append(m)
    semester_summary = []
    for sem in sorted(sem_buckets.keys()):
        ms = sem_buckets[sem]
        semester_summary.append({
            "semester": sem,
            "label": f"Sem {sem}",
            "avg_score": round(sum(m.total_marks for m in ms) / len(ms), 1),
            "pass_rate": round((sum(1 for m in ms if m.grade != "F") / len(ms)) * 100.0, 1),
        })

    return {
        "kpis": {
            "total_students": total_students,
            "total_professors": prof_count,
            "total_subjects": len(subjects_stats),
            "avg_attendance": avg_att,
            "avg_cgpa": avg_cgpa,
            "avg_score": avg_score,
            "pass_rate": pass_rate,
            "at_risk_count": at_risk_count,
        },
        "year_summary": year_summary,
        "semester_summary": semester_summary,
        "subjects": subjects_stats,
    }


@router.get("/ml-analytics")
def get_ml_analytics(
    academic_year: Optional[int] = Query(default=None, ge=1, le=3),
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Return complete Data Science & ML Command Center output."""
    ml_out = run_academic_ml_pipeline(db)
    students = ml_out["students"]
    if academic_year is not None:
        students = [s for s in students if s["academic_year"] == academic_year]

    students_sorted = sorted(students, key=lambda s: s["risk_probability"], reverse=True)

    # Strip internal model_params from JSON response
    reg_clean = {k: v for k, v in ml_out["regression"].items() if k != "model_params"}
    clf_clean = {k: v for k, v in ml_out["classification"].items() if k != "model_params"}

    return {
        "students": students_sorted,
        "regression": reg_clean,
        "classification": clf_clean,
        "clusters": ml_out["clusters"],
        "correlation_matrix": ml_out["correlation_matrix"],
    }


@router.get("/users")
def list_users_and_subjects(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """List all students, professors, and curriculum subjects for admin management."""
    ml_out = run_academic_ml_pipeline(db)
    ml_map = {s["student_id"]: s for s in ml_out["students"]}

    students = (
        db.query(StudentProfile)
        .options(joinedload(StudentProfile.user))
        .order_by(StudentProfile.academic_year, StudentProfile.roll_number)
        .all()
    )
    professors = (
        db.query(ProfessorProfile)
        .options(joinedload(ProfessorProfile.user), joinedload(ProfessorProfile.subjects))
        .all()
    )
    subjects = (
        db.query(Subject)
        .options(joinedload(Subject.professor).joinedload(ProfessorProfile.user))
        .order_by(Subject.academic_year, Subject.semester, Subject.code)
        .all()
    )

    return {
        "students": [
            {
                "student_id": s.id,
                "user_code": s.user.user_code if s.user else s.roll_number,
                "full_name": s.user.full_name if s.user else s.roll_number,
                "email": s.user.email if s.user else "",
                "academic_year": s.academic_year,
                "current_semester": s.current_semester,
                "section": s.section,
                "batch": s.batch,
                "cgpa": ml_map.get(s.id, {}).get("cgpa", 0.0),
                "attendance_pct": ml_map.get(s.id, {}).get("attendance_pct", 0.0),
                "risk_tier": ml_map.get(s.id, {}).get("risk_tier", "Low"),
            }
            for s in students
        ],
        "professors": [
            {
                "professor_id": p.id,
                "user_code": p.user.user_code if p.user else "",
                "full_name": p.user.full_name if p.user else "",
                "email": p.user.email if p.user else "",
                "designation": p.designation,
                "specialization": p.specialization,
                "subject_count": len(p.subjects),
                "subject_codes": [sub.code for sub in p.subjects],
            }
            for p in professors
        ],
        "subjects": [
            {
                "id": sub.id,
                "code": sub.code,
                "name": sub.name,
                "academic_year": sub.academic_year,
                "semester": sub.semester,
                "credits": sub.credits,
                "category": sub.category,
                "professor_id": sub.professor_id,
                "professor_name": sub.professor.user.full_name if (sub.professor and sub.professor.user) else "Unassigned",
            }
            for sub in subjects
        ],
    }


@router.post("/students")
def create_student(
    payload: StudentCreateRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Enroll a new student into CSE (AI & ML)."""
    if db.query(User).filter((User.user_code == payload.user_code) | (User.email == payload.email)).first():
        raise HTTPException(status_code=400, detail="User code or email already exists.")
    u = User(
        user_code=payload.user_code.strip().upper(),
        full_name=payload.full_name.strip(),
        email=payload.email.strip().lower(),
        password_hash=hash_password(payload.password),
        role="student",
    )
    db.add(u)
    db.flush()
    sp = StudentProfile(
        user_id=u.id,
        roll_number=u.user_code,
        academic_year=payload.academic_year,
        current_semester=payload.current_semester,
        section=payload.section.upper(),
        batch=payload.batch,
        mentor_name=payload.mentor_name,
    )
    db.add(sp)
    db.commit()
    return {"message": f"Student {u.user_code} enrolled successfully.", "student_id": sp.id}


@router.post("/professors")
def create_professor(
    payload: ProfessorCreateRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Register a new faculty member in CSE (AI & ML)."""
    if db.query(User).filter((User.user_code == payload.user_code) | (User.email == payload.email)).first():
        raise HTTPException(status_code=400, detail="User code or email already exists.")
    u = User(
        user_code=payload.user_code.strip().upper(),
        full_name=payload.full_name.strip(),
        email=payload.email.strip().lower(),
        password_hash=hash_password(payload.password),
        role="professor",
    )
    db.add(u)
    db.flush()
    pp = ProfessorProfile(
        user_id=u.id,
        designation=payload.designation.strip(),
        specialization=payload.specialization.strip(),
        phone=payload.phone,
    )
    db.add(pp)
    db.commit()
    return {"message": f"Professor {u.user_code} added successfully.", "professor_id": pp.id}


@router.post("/subjects")
def create_subject(
    payload: SubjectCreateRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Create a new curriculum subject."""
    if db.query(Subject).filter(Subject.code == payload.code.strip().upper()).first():
        raise HTTPException(status_code=400, detail="Subject code already exists.")
    sub = Subject(
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        academic_year=payload.academic_year,
        semester=payload.semester,
        credits=payload.credits,
        category=payload.category.strip(),
        professor_id=payload.professor_id,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return {"message": f"Subject {sub.code} created.", "id": sub.id}


@router.patch("/subjects/{subject_id}/assign")
def assign_subject_professor(
    subject_id: int,
    payload: SubjectAssignProfessorRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Assign or reassign a professor to a curriculum subject."""
    sub = db.query(Subject).filter(Subject.id == subject_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subject not found.")
    if payload.professor_id is not None:
        prof = db.query(ProfessorProfile).filter(ProfessorProfile.id == payload.professor_id).first()
        if not prof:
            raise HTTPException(status_code=404, detail="Professor not found.")
    sub.professor_id = payload.professor_id
    db.commit()
    return {"message": "Subject faculty assignment updated."}


@router.get("/audits")
def get_department_audits(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Return unified audit logs for attendance edits and examination marks edits."""
    users_map = {u.id: u.full_name for u in db.query(User).all()}

    att_audits = (
        db.query(AttendanceAudit)
        .options(
            joinedload(AttendanceAudit.attendance).joinedload(AttendanceRecord.student).joinedload(StudentProfile.user),
            joinedload(AttendanceAudit.attendance).joinedload(AttendanceRecord.subject),
        )
        .order_by(AttendanceAudit.edited_at.desc())
        .limit(80)
        .all()
    )
    mark_audits = (
        db.query(MarksAudit)
        .options(
            joinedload(MarksAudit.exam_mark).joinedload(ExamMark.student).joinedload(StudentProfile.user),
            joinedload(MarksAudit.exam_mark).joinedload(ExamMark.subject),
        )
        .order_by(MarksAudit.edited_at.desc())
        .limit(80)
        .all()
    )

    events = []
    for a in att_audits:
        att = a.attendance
        if not att:
            continue
        events.append({
            "type": "Attendance Edit",
            "subject_code": att.subject.code if att.subject else "",
            "student": f"{att.student.roll_number} - {att.student.user.full_name}" if (att.student and att.student.user) else "",
            "change": f"{a.previous_status} -> {a.new_status} ({att.attendance_date.isoformat()})",
            "reason": a.reason,
            "edited_by": users_map.get(a.edited_by_user_id, "System"),
            "edited_at": a.edited_at.isoformat(),
        })
    for m in mark_audits:
        em = m.exam_mark
        if not em:
            continue
        events.append({
            "type": "Marks Edit",
            "subject_code": em.subject.code if em.subject else "",
            "student": f"{em.student.roll_number} - {em.student.user.full_name}" if (em.student and em.student.user) else "",
            "change": f"Total {m.previous_total} -> {m.new_total}",
            "reason": m.details,
            "edited_by": users_map.get(m.edited_by_user_id, "System"),
            "edited_at": m.edited_at.isoformat(),
        })

    events.sort(key=lambda e: e["edited_at"], reverse=True)
    return events
