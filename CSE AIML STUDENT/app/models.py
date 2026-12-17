"""Relational SQLAlchemy ORM models for the CSE (AI & ML) Academic System."""

from datetime import datetime, date
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


class User(Base):
    """Unified authentication table supporting Professor, Student, and Admin/HOD roles."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    user_code = Column(String(32), unique=True, index=True, nullable=False)
    full_name = Column(String(120), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), index=True, nullable=False)  # 'professor' | 'student' | 'admin'
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    professor_profile = relationship("ProfessorProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    student_profile = relationship("StudentProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")


class ProfessorProfile(Base):
    """Faculty profile for CSE (AI & ML) department."""

    __tablename__ = "professor_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    designation = Column(String(80), nullable=False, default="Assistant Professor")
    specialization = Column(String(150), nullable=False, default="Artificial Intelligence & Machine Learning")
    phone = Column(String(30), nullable=True)

    user = relationship("User", back_populates="professor_profile")
    subjects = relationship("Subject", back_populates="professor")


class StudentProfile(Base):
    """Student academic profile across Year 1, Year 2, and Year 3."""

    __tablename__ = "student_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    roll_number = Column(String(32), unique=True, index=True, nullable=False)
    academic_year = Column(Integer, index=True, nullable=False)  # 1, 2, or 3
    current_semester = Column(Integer, index=True, nullable=False)  # 1..6
    section = Column(String(10), nullable=False, default="A")
    batch = Column(String(20), nullable=False, default="2024-2028")
    mentor_name = Column(String(120), nullable=True)

    user = relationship("User", back_populates="student_profile")
    attendance_records = relationship("AttendanceRecord", back_populates="student", cascade="all, delete-orphan")
    marks = relationship("ExamMark", back_populates="student", cascade="all, delete-orphan")
    submissions = relationship("AssignmentSubmission", back_populates="student", cascade="all, delete-orphan")
    projects = relationship("StudentProject", back_populates="student", cascade="all, delete-orphan")


class Subject(Base):
    """CSE (AI & ML) curriculum subject mapped to year, semester, and assigned professor."""

    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, index=True, nullable=False)
    name = Column(String(150), nullable=False)
    academic_year = Column(Integer, index=True, nullable=False)  # 1, 2, or 3
    semester = Column(Integer, index=True, nullable=False)  # 1..6
    credits = Column(Integer, nullable=False, default=4)
    category = Column(String(40), nullable=False, default="Core AI/ML")
    professor_id = Column(Integer, ForeignKey("professor_profiles.id", ondelete="SET NULL"), nullable=True)

    professor = relationship("ProfessorProfile", back_populates="subjects")
    attendance_records = relationship("AttendanceRecord", back_populates="subject", cascade="all, delete-orphan")
    marks = relationship("ExamMark", back_populates="subject", cascade="all, delete-orphan")
    assignments = relationship("Assignment", back_populates="subject", cascade="all, delete-orphan")
    projects = relationship("StudentProject", back_populates="subject")


class AttendanceRecord(Base):
    """Daily subject-wise attendance record for a student."""

    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("student_id", "subject_id", "attendance_date", name="uq_student_subject_date"),
    )

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("student_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), index=True, nullable=False)
    attendance_date = Column(Date, index=True, nullable=False, default=date.today)
    status = Column(String(20), nullable=False)  # 'Present' | 'Absent' | 'On Duty'
    marked_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    remarks = Column(String(255), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    student = relationship("StudentProfile", back_populates="attendance_records")
    subject = relationship("Subject", back_populates="attendance_records")
    audits = relationship("AttendanceAudit", back_populates="attendance", cascade="all, delete-orphan")


class AttendanceAudit(Base):
    """Immutable audit log whenever attendance is modified after creation."""

    __tablename__ = "attendance_audits"

    id = Column(Integer, primary_key=True, index=True)
    attendance_id = Column(Integer, ForeignKey("attendance_records.id", ondelete="CASCADE"), index=True, nullable=False)
    edited_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    previous_status = Column(String(20), nullable=False)
    new_status = Column(String(20), nullable=False)
    reason = Column(String(255), nullable=False)
    edited_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    attendance = relationship("AttendanceRecord", back_populates="audits")


class ExamMark(Base):
    """Internal, assignment, lab, and external examination marks per student & subject."""

    __tablename__ = "exam_marks"
    __table_args__ = (
        UniqueConstraint("student_id", "subject_id", name="uq_marks_student_subject"),
    )

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("student_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), index=True, nullable=False)
    internal_1 = Column(Float, nullable=False, default=0.0)       # out of 25
    internal_2 = Column(Float, nullable=False, default=0.0)       # out of 25
    assignment_score = Column(Float, nullable=False, default=0.0) # out of 10
    lab_score = Column(Float, nullable=False, default=0.0)        # out of 10 (total internal = 40 using avg(I1,I2)+assign+lab or scaled)
    external_marks = Column(Float, nullable=False, default=0.0)   # out of 60
    total_marks = Column(Float, nullable=False, default=0.0)      # out of 100
    grade = Column(String(5), nullable=False, default="F")
    grade_points = Column(Float, nullable=False, default=0.0)
    updated_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    student = relationship("StudentProfile", back_populates="marks")
    subject = relationship("Subject", back_populates="marks")
    audits = relationship("MarksAudit", back_populates="exam_mark", cascade="all, delete-orphan")


class MarksAudit(Base):
    """Audit trail for changes made to student examination marks."""

    __tablename__ = "marks_audits"

    id = Column(Integer, primary_key=True, index=True)
    exam_mark_id = Column(Integer, ForeignKey("exam_marks.id", ondelete="CASCADE"), index=True, nullable=False)
    edited_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    previous_total = Column(Float, nullable=False)
    new_total = Column(Float, nullable=False)
    details = Column(String(255), nullable=False)
    edited_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    exam_mark = relationship("ExamMark", back_populates="audits")


class Assignment(Base):
    """Subject assignments published by professors."""

    __tablename__ = "assignments"

    id = Column(Integer, primary_key=True, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(180), nullable=False)
    description = Column(Text, nullable=False)
    due_date = Column(Date, nullable=False)
    max_marks = Column(Float, nullable=False, default=10.0)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    subject = relationship("Subject", back_populates="assignments")
    submissions = relationship("AssignmentSubmission", back_populates="assignment", cascade="all, delete-orphan")


class AssignmentSubmission(Base):
    """Student submissions and professor evaluations for assignments."""

    __tablename__ = "assignment_submissions"
    __table_args__ = (
        UniqueConstraint("assignment_id", "student_id", name="uq_assignment_student"),
    )

    id = Column(Integer, primary_key=True, index=True)
    assignment_id = Column(Integer, ForeignKey("assignments.id", ondelete="CASCADE"), index=True, nullable=False)
    student_id = Column(Integer, ForeignKey("student_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    submission_text = Column(Text, nullable=False)
    artifact_url = Column(String(255), nullable=True)
    status = Column(String(20), nullable=False, default="Submitted")  # Submitted | Graded | Late
    marks_awarded = Column(Float, nullable=True)
    feedback = Column(String(255), nullable=True)
    submitted_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    assignment = relationship("Assignment", back_populates="submissions")
    student = relationship("StudentProfile", back_populates="submissions")


class StudentProject(Base):
    """AI/ML academic mini-projects and capstones tracked by students and evaluated by faculty."""

    __tablename__ = "student_projects"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("student_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(180), nullable=False)
    domain = Column(String(80), nullable=False)  # e.g., Deep Learning, NLP, Computer Vision, Data Science
    tech_stack = Column(String(200), nullable=False)
    summary = Column(Text, nullable=False)
    repo_url = Column(String(255), nullable=True)
    status = Column(String(30), nullable=False, default="In Progress")  # Proposed | In Progress | Evaluated
    score = Column(Float, nullable=True)  # out of 100
    faculty_remarks = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    student = relationship("StudentProfile", back_populates="projects")
    subject = relationship("Subject", back_populates="projects")
