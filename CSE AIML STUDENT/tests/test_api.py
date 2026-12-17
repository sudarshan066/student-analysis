"""End-to-end API integration tests covering 3-role auth, RBAC, attendance audit, marks, and ML analytics."""

import os
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Point database to an isolated test SQLite file before importing app modules
TEST_DB_PATH = Path(__file__).resolve().parent / "test_cse_aiml.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def _login(client: TestClient, identifier: str, password: str, expected_role: str):
    res = client.post(
        "/api/auth/login",
        json={"identifier": identifier, "password": password, "expected_role": expected_role},
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_three_role_logins_and_rbac(client: TestClient):
    prof_auth = _login(client, "PROF-101", "Prof@123", "professor")
    stu_auth = _login(client, "AIML-301", "Student@123", "student")
    adm_auth = _login(client, "HOD-001", "Admin@123", "admin")

    assert prof_auth["role"] == "professor"
    assert stu_auth["role"] == "student"
    assert adm_auth["role"] == "admin"

    # Cross-role portal mismatch should return 403
    bad_portal = client.post(
        "/api/auth/login",
        json={"identifier": "AIML-301", "password": "Student@123", "expected_role": "professor"},
    )
    assert bad_portal.status_code == 403

    # RBAC checks
    stu_headers = {"Authorization": f"Bearer {stu_auth['access_token']}"}
    prof_headers = {"Authorization": f"Bearer {prof_auth['access_token']}"}

    assert client.get("/api/professor/subjects", headers=stu_headers).status_code == 403
    assert client.get("/api/admin/overview", headers=stu_headers).status_code == 403
    assert client.get("/api/admin/ml-analytics", headers=prof_headers).status_code == 403


def test_professor_attendance_save_audit_and_monthly_csv(client: TestClient):
    prof = _login(client, "PROF-101", "Prof@123", "professor")
    headers = {"Authorization": f"Bearer {prof['access_token']}"}

    subs = client.get("/api/professor/subjects", headers=headers).json()
    assert len(subs) >= 1
    sub_id = subs[0]["id"]

    # Professor cannot access unassigned subject (PROF-101 does not teach AIML101)
    adm = _login(client, "HOD-001", "Admin@123", "admin")
    adm_headers = {"Authorization": f"Bearer {adm['access_token']}"}
    all_subs = client.get("/api/admin/users", headers=adm_headers).json()["subjects"]
    unassigned = next(s for s in all_subs if s["code"] == "AIML101")
    assert client.get(
        f"/api/professor/attendance/sheet?subject_id={unassigned['id']}&attendance_date=2026-12-17",
        headers=headers,
    ).status_code == 403

    # Save fresh attendance for future/test date
    test_dt = "2026-12-28"
    sheet = client.get(
        f"/api/professor/attendance/sheet?subject_id={sub_id}&attendance_date={test_dt}",
        headers=headers,
    ).json()
    assert len(sheet["students"]) >= 8

    entries = [
        {"student_id": s["student_id"], "status": "Present", "remarks": "Initial mark"}
        for s in sheet["students"]
    ]
    save_res = client.post(
        "/api/professor/attendance/save",
        headers=headers,
        json={"subject_id": sub_id, "attendance_date": test_dt, "entries": entries},
    )
    assert save_res.status_code == 200
    assert save_res.json()["created"] == len(entries)

    # Modify status without edit_reason must fail (400)
    entries[0]["status"] = "Absent"
    no_reason = client.post(
        "/api/professor/attendance/save",
        headers=headers,
        json={"subject_id": sub_id, "attendance_date": test_dt, "entries": entries},
    )
    assert no_reason.status_code == 400

    # Modify status with valid edit_reason succeeds and logs audit
    with_reason = client.post(
        "/api/professor/attendance/save",
        headers=headers,
        json={
            "subject_id": sub_id,
            "attendance_date": test_dt,
            "edit_reason": "Late entry corrected after lab check",
            "entries": entries,
        },
    )
    assert with_reason.status_code == 200
    assert with_reason.json()["updated"] == 1

    audits = client.get(f"/api/professor/attendance/audits?subject_id={sub_id}", headers=headers).json()
    assert any(a["reason"] == "Late entry corrected after lab check" for a in audits)

    # Monthly CSV report
    mo = date.today().strftime("%Y-%m")
    csv_res = client.get(f"/api/reports/attendance-monthly.csv?subject_id={sub_id}&month={mo}", headers=headers)
    assert csv_res.status_code == 200
    assert "Roll Number,Student Name" in csv_res.text


def test_professor_marks_entry_and_student_flow(client: TestClient):
    prof = _login(client, "PROF-101", "Prof@123", "professor")
    p_headers = {"Authorization": f"Bearer {prof['access_token']}"}
    sub_id = client.get("/api/professor/subjects", headers=p_headers).json()[0]["id"]

    sheet = client.get(f"/api/professor/marks/sheet?subject_id={sub_id}", headers=p_headers).json()
    first_stu = sheet["students"][0]
    save_res = client.post(
        "/api/professor/marks/save",
        headers=p_headers,
        json={
            "subject_id": sub_id,
            "edit_details": "Verified final lab marks",
            "entries": [
                {
                    "student_id": first_stu["student_id"],
                    "internal_1": 19.0,
                    "internal_2": 19.0,
                    "assignment_score": 9.5,
                    "lab_score": 9.5,
                    "external_marks": 55.0,
                }
            ],
        },
    )
    assert save_res.status_code == 200

    updated_sheet = client.get(f"/api/professor/marks/sheet?subject_id={sub_id}", headers=p_headers).json()
    updated_first = next(s for s in updated_sheet["students"] if s["student_id"] == first_stu["student_id"])
    assert updated_first["total_marks"] == 93.0
    assert updated_first["grade"] == "O"

    # Student portal checks
    stu = _login(client, "AIML-301", "Student@123", "student")
    s_headers = {"Authorization": f"Bearer {stu['access_token']}"}
    dash = client.get("/api/student/dashboard", headers=s_headers).json()
    assert dash["kpis"]["cgpa"] > 0
    assert "predicted_score" in dash["ml_insights"]

    att = client.get("/api/student/attendance", headers=s_headers).json()
    assert len(att["subjects"]) >= 1

    sim = client.post(
        "/api/student/simulate",
        headers=s_headers,
        json={"attendance_pct": 92, "internal_avg_pct": 88, "assignment_pct": 90, "project_score": 92},
    )
    assert sim.status_code == 200
    assert sim.json()["predicted_score"] > 75


def test_admin_ml_command_center_and_crud(client: TestClient):
    adm = _login(client, "HOD-001", "Admin@123", "admin")
    headers = {"Authorization": f"Bearer {adm['access_token']}"}

    overview = client.get("/api/admin/overview", headers=headers).json()
    assert len(overview["year_summary"]) == 3
    assert overview["kpis"]["total_students"] >= 24

    ml = client.get("/api/admin/ml-analytics", headers=headers).json()
    assert ml["regression"]["r2"] > 0.5
    assert len(ml["clusters"]) == 4
    assert len(ml["correlation_matrix"]["matrix"]) == 5

    # Enroll new student
    new_stu = client.post(
        "/api/admin/students",
        headers=headers,
        json={
            "user_code": "AIML-199",
            "full_name": "Test Enrollee",
            "email": "aiml.199@student.college.edu",
            "password": "Student@123",
            "academic_year": 1,
            "current_semester": 2,
        },
    )
    assert new_stu.status_code == 200
