"""Application configuration and academic constants for CSE (AI & ML)."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "cse_aiml_academic.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH.as_posix()}")

SECRET_KEY = os.getenv(
    "JWT_SECRET_KEY",
    "cse-aiml-academic-intelligence-dev-secret-2026-change-in-prod",
)
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 12  # 12 hours

DEPARTMENT_NAME = "Computer Science and Engineering (AI & ML)"
DEPARTMENT_CODE = "CSE (AI & ML)"

# Engineering grading scale (10-point CBCS scale)
GRADE_SCALE = [
    (90, "O", 10.0),
    (80, "A+", 9.0),
    (70, "A", 8.0),
    (60, "B+", 7.0),
    (50, "B", 6.0),
    (40, "C", 5.0),
    (0, "F", 0.0),
]

ATTENDANCE_MIN_THRESHOLD = 75.0
ATTENDANCE_CRITICAL_THRESHOLD = 65.0


def compute_grade(total_marks: float, max_marks: float = 100.0):
    """Return (percentage, letter_grade, grade_points) for a score."""
    if max_marks <= 0:
        return 0.0, "F", 0.0
    pct = round((total_marks / max_marks) * 100.0, 2)
    for cutoff, letter, points in GRADE_SCALE:
        if pct >= cutoff:
            return pct, letter, points
    return pct, "F", 0.0
