"""Pydantic v2 request and response schemas with strict domain validation."""

from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=64, description="User Code (e.g. PROF-101, AIML-101, HOD-001)")
    password: str = Field(..., min_length=4, max_length=128)
    expected_role: Optional[Literal["professor", "student", "admin"]] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_code: str
    full_name: str
    email: str


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=4, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class AttendanceEntryItem(BaseModel):
    student_id: int
    status: Literal["Present", "Absent", "On Duty"]
    remarks: Optional[str] = Field(default=None, max_length=200)


class AttendanceBulkSaveRequest(BaseModel):
    subject_id: int
    attendance_date: date
    edit_reason: Optional[str] = Field(default=None, max_length=255)
    entries: List[AttendanceEntryItem] = Field(..., min_length=1)


class AttendanceEditRequest(BaseModel):
    status: Literal["Present", "Absent", "On Duty"]
    reason: str = Field(..., min_length=3, max_length=255)
    remarks: Optional[str] = Field(default=None, max_length=200)


class MarkEntryItem(BaseModel):
    student_id: int
    internal_1: float = Field(..., ge=0.0, le=20.0)
    internal_2: float = Field(..., ge=0.0, le=20.0)
    assignment_score: float = Field(..., ge=0.0, le=10.0)
    lab_score: float = Field(..., ge=0.0, le=10.0)
    external_marks: float = Field(..., ge=0.0, le=60.0)


class MarksBulkSaveRequest(BaseModel):
    subject_id: int
    edit_details: Optional[str] = Field(default="Marks updated by faculty", max_length=255)
    entries: List[MarkEntryItem] = Field(..., min_length=1)


class AssignmentCreateRequest(BaseModel):
    subject_id: int
    title: str = Field(..., min_length=3, max_length=180)
    description: str = Field(..., min_length=5, max_length=2000)
    due_date: date
    max_marks: float = Field(default=10.0, gt=0.0, le=100.0)


class AssignmentSubmitRequest(BaseModel):
    submission_text: str = Field(..., min_length=5, max_length=4000)
    artifact_url: Optional[str] = Field(default=None, max_length=255)


class AssignmentGradeRequest(BaseModel):
    marks_awarded: float = Field(..., ge=0.0, le=100.0)
    feedback: Optional[str] = Field(default=None, max_length=255)


class ProjectCreateRequest(BaseModel):
    subject_id: Optional[int] = None
    title: str = Field(..., min_length=3, max_length=180)
    domain: str = Field(..., min_length=2, max_length=80)
    tech_stack: str = Field(..., min_length=2, max_length=200)
    summary: str = Field(..., min_length=10, max_length=2000)
    repo_url: Optional[str] = Field(default=None, max_length=255)


class ProjectEvaluateRequest(BaseModel):
    score: float = Field(..., ge=0.0, le=100.0)
    status: Literal["Proposed", "In Progress", "Evaluated"] = "Evaluated"
    faculty_remarks: Optional[str] = Field(default=None, max_length=255)


class WhatIfSimulationRequest(BaseModel):
    attendance_pct: float = Field(..., ge=0.0, le=100.0)
    internal_avg_pct: float = Field(..., ge=0.0, le=100.0)
    assignment_pct: float = Field(..., ge=0.0, le=100.0)
    project_score: float = Field(..., ge=0.0, le=100.0)


class StudentCreateRequest(BaseModel):
    user_code: str = Field(..., min_length=4, max_length=32)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)
    academic_year: int = Field(..., ge=1, le=3)
    current_semester: int = Field(..., ge=1, le=6)
    section: str = Field(default="A", min_length=1, max_length=10)
    batch: str = Field(default="2024-2028", min_length=4, max_length=20)
    mentor_name: Optional[str] = Field(default=None, max_length=120)


class ProfessorCreateRequest(BaseModel):
    user_code: str = Field(..., min_length=4, max_length=32)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)
    designation: str = Field(default="Assistant Professor", min_length=3, max_length=80)
    specialization: str = Field(default="Artificial Intelligence & Machine Learning", min_length=3, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=30)


class SubjectCreateRequest(BaseModel):
    code: str = Field(..., min_length=3, max_length=20)
    name: str = Field(..., min_length=3, max_length=150)
    academic_year: int = Field(..., ge=1, le=3)
    semester: int = Field(..., ge=1, le=6)
    credits: int = Field(default=4, ge=1, le=6)
    category: str = Field(default="Core AI/ML", min_length=2, max_length=40)
    professor_id: Optional[int] = None


class SubjectAssignProfessorRequest(BaseModel):
    professor_id: Optional[int] = None
