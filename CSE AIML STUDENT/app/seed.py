"""Deterministic rich seed dataset for CSE (AI & ML) across Years 1, 2, and 3."""

import random
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.config import compute_grade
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


def seed_database(db: Session) -> None:
    """Populate initial academic records if the database has no users yet."""
    if db.query(User).count() > 0:
        return

    rng = random.Random(2026)
    admin_hash = hash_password("Admin@123")
    prof_hash = hash_password("Prof@123")
    student_hash = hash_password("Student@123")

    # 1. HOD / Admin
    hod = User(
        user_code="HOD-001",
        full_name="Dr. Meera Subramanian",
        email="hod.aiml@college.edu",
        password_hash=admin_hash,
        role="admin",
    )
    db.add(hod)
    db.flush()

    # 2. Professors
    prof_specs = [
        ("PROF-101", "Dr. Arjun Deshmukh", "arjun.deshmukh@college.edu", "Professor", "Deep Learning & Computer Vision"),
        ("PROF-102", "Prof. Kavitha Nair", "kavitha.nair@college.edu", "Associate Professor", "Statistical ML & Data Science"),
        ("PROF-103", "Dr. Rohan Kulkarni", "rohan.kulkarni@college.edu", "Associate Professor", "Algorithms & Scalable Databases"),
        ("PROF-104", "Prof. Sneha Iyer", "sneha.iyer@college.edu", "Assistant Professor", "Python, Mathematics & NLP"),
    ]
    prof_by_code = {}
    for code, name, email, desig, spec in prof_specs:
        u = User(
            user_code=code,
            full_name=name,
            email=email,
            password_hash=prof_hash,
            role="professor",
        )
        db.add(u)
        db.flush()
        p = ProfessorProfile(
            user_id=u.id,
            designation=desig,
            specialization=spec,
            phone="+91-98450-11220",
        )
        db.add(p)
        db.flush()
        prof_by_code[code] = p

    # 3. Curriculum Subjects (Years 1, 2, 3 -> Semesters 1..6)
    subject_specs = [
        ("AIML101", "Linear Algebra & Calculus", 1, 1, 4, "Foundation Math", "PROF-104"),
        ("AIML102", "Python for Data Science", 1, 1, 4, "Core Computing", "PROF-104"),
        ("AIML103", "Data Structures & Algorithms", 1, 2, 4, "Core Computing", "PROF-103"),
        ("AIML104", "Discrete Mathematics", 1, 2, 3, "Foundation Math", "PROF-102"),
        ("AIML201", "Probability & Statistics for AI", 2, 3, 4, "Foundation Math", "PROF-102"),
        ("AIML202", "Database Management Systems", 2, 3, 4, "Core Computing", "PROF-103"),
        ("AIML203", "Machine Learning", 2, 4, 4, "Core AI/ML", "PROF-102"),
        ("AIML204", "Design & Analysis of Algorithms", 2, 4, 4, "Core Computing", "PROF-103"),
        ("AIML301", "Deep Learning & Neural Networks", 3, 5, 4, "Core AI/ML", "PROF-101"),
        ("AIML302", "Natural Language Processing", 3, 5, 4, "Core AI/ML", "PROF-104"),
        ("AIML303", "Computer Vision", 3, 6, 4, "Core AI/ML", "PROF-101"),
        ("AIML304", "Big Data & MLOps Engineering", 3, 6, 3, "Applied AI/ML", "PROF-101"),
    ]
    subjects = []
    for code, name, yr, sem, cr, cat, pcode in subject_specs:
        sub = Subject(
            code=code,
            name=name,
            academic_year=yr,
            semester=sem,
            credits=cr,
            category=cat,
            professor_id=prof_by_code[pcode].id,
        )
        db.add(sub)
        subjects.append(sub)
    db.flush()

    # 4. Students across Year 1 (Sem 2), Year 2 (Sem 4), Year 3 (Sem 6)
    # Each student has a target latent capability tier so ML patterns are realistic & correlated.
    student_roster = [
        # Year 1 (current_semester = 2)
        ("AIML-101", "Aarav Sharma", 1, 2, "A", "2026-2030", 0.92, "Prof. Sneha Iyer"),
        ("AIML-102", "Diya Menon", 1, 2, "A", "2026-2030", 0.86, "Prof. Sneha Iyer"),
        ("AIML-103", "Vihaan Verma", 1, 2, "A", "2026-2030", 0.78, "Dr. Rohan Kulkarni"),
        ("AIML-104", "Ananya Reddy", 1, 2, "A", "2026-2030", 0.74, "Dr. Rohan Kulkarni"),
        ("AIML-105", "Kabir Joshi", 1, 2, "B", "2026-2030", 0.64, "Prof. Kavitha Nair"),
        ("AIML-106", "Ishita Bose", 1, 2, "B", "2026-2030", 0.81, "Prof. Kavitha Nair"),
        ("AIML-107", "Ritik Chauhan", 1, 2, "B", "2026-2030", 0.44, "Prof. Sneha Iyer"),
        ("AIML-108", "Megha Krishnan", 1, 2, "B", "2026-2030", 0.56, "Dr. Rohan Kulkarni"),
        # Year 2 (current_semester = 4)
        ("AIML-201", "Aditya Narayan", 2, 4, "A", "2025-2029", 0.94, "Prof. Kavitha Nair"),
        ("AIML-202", "Neha Deshpande", 2, 4, "A", "2025-2029", 0.84, "Prof. Kavitha Nair"),
        ("AIML-203", "Siddharth Rao", 2, 4, "A", "2025-2029", 0.75, "Dr. Rohan Kulkarni"),
        ("AIML-204", "Priya Malhotra", 2, 4, "A", "2025-2029", 0.89, "Dr. Rohan Kulkarni"),
        ("AIML-205", "Tanishq Gupta", 2, 4, "B", "2025-2029", 0.62, "Prof. Kavitha Nair"),
        ("AIML-206", "Shruti Hegde", 2, 4, "B", "2025-2029", 0.71, "Dr. Rohan Kulkarni"),
        ("AIML-207", "Devansh Tiwari", 2, 4, "B", "2025-2029", 0.41, "Prof. Kavitha Nair"),
        ("AIML-208", "Kiran Patil", 2, 4, "B", "2025-2029", 0.53, "Dr. Rohan Kulkarni"),
        # Year 3 (current_semester = 6)
        ("AIML-301", "Rhea Chatterjee", 3, 6, "A", "2024-2028", 0.95, "Dr. Arjun Deshmukh"),
        ("AIML-302", "Pranav Nambiar", 3, 6, "A", "2024-2028", 0.88, "Dr. Arjun Deshmukh"),
        ("AIML-303", "Yashika Agarwal", 3, 6, "A", "2024-2028", 0.80, "Prof. Sneha Iyer"),
        ("AIML-304", "Harshvardhan Singh", 3, 6, "A", "2024-2028", 0.68, "Prof. Sneha Iyer"),
        ("AIML-305", "Nandini Pillai", 3, 6, "B", "2024-2028", 0.76, "Dr. Arjun Deshmukh"),
        ("AIML-306", "Omkar Sawant", 3, 6, "B", "2024-2028", 0.58, "Dr. Arjun Deshmukh"),
        ("AIML-307", "Aryan Saxena", 3, 6, "B", "2024-2028", 0.42, "Prof. Sneha Iyer"),
        ("AIML-308", "Tanya Kapoor", 3, 6, "B", "2024-2028", 0.85, "Dr. Arjun Deshmukh"),
    ]

    students = []
    student_ability = {}
    for code, name, yr, sem, sec, batch, ability, mentor in student_roster:
        email = f"{code.lower().replace('-', '.')}@student.college.edu"
        u = User(
            user_code=code,
            full_name=name,
            email=email,
            password_hash=student_hash,
            role="student",
        )
        db.add(u)
        db.flush()
        sp = StudentProfile(
            user_id=u.id,
            roll_number=code,
            academic_year=yr,
            current_semester=sem,
            section=sec,
            batch=batch,
            mentor_name=mentor,
        )
        db.add(sp)
        db.flush()
        students.append(sp)
        student_ability[sp.id] = ability

    # 5. Attendance Records (last 18 weekdays for each student's active year subjects)
    today = date.today()
    weekdays = []
    cursor = today
    while len(weekdays) < 18:
        if cursor.weekday() < 5:
            weekdays.append(cursor)
        cursor -= timedelta(days=1)
    weekdays.reverse()

    first_att_record = None
    for sp in students:
        ability = student_ability[sp.id]
        # Attendance probability scales with ability, with slight noise
        att_prob = min(0.97, max(0.48, 0.36 + 0.62 * ability + rng.uniform(-0.04, 0.04)))
        yr_subjects = [s for s in subjects if s.academic_year == sp.academic_year]
        for sub in yr_subjects:
            prof_user_id = sub.professor.user_id if sub.professor else hod.id
            for d_idx, dt in enumerate(weekdays):
                roll = rng.random()
                if roll < att_prob:
                    status = "On Duty" if (roll > att_prob - 0.04 and ability > 0.72) else "Present"
                else:
                    status = "Absent"
                rec = AttendanceRecord(
                    student_id=sp.id,
                    subject_id=sub.id,
                    attendance_date=dt,
                    status=status,
                    marked_by_user_id=prof_user_id,
                    remarks="Hackathon / Lab Duty" if status == "On Duty" else None,
                )
                db.add(rec)
                if first_att_record is None and status == "Present":
                    db.flush()
                    first_att_record = rec

    db.flush()
    if first_att_record:
        db.add(
            AttendanceAudit(
                attendance_id=first_att_record.id,
                edited_by_user_id=hod.id,
                previous_status="Absent",
                new_status="On Duty",
                reason="Verified AI/ML symposium participation letter",
            )
        )

    # 6. Examination Marks (for all subjects up to student's current_semester)
    first_mark_record = None
    for sp in students:
        ability = student_ability[sp.id]
        relevant_subjects = [s for s in subjects if s.semester <= sp.current_semester]
        for sub in relevant_subjects:
            # Slight downward difficulty adjustment for Deep Learning & DAA
            diff_offset = -4.0 if sub.code in ("AIML301", "AIML204", "AIML201") else 1.5
            sem_growth = 0.02 * (sub.semester - 1) if ability >= 0.7 else -0.02 * (sub.semester - 1)
            eff = max(0.28, min(0.98, ability + sem_growth))

            i1 = round(max(4.0, min(20.0, eff * 19.5 + rng.uniform(-2.2, 1.8) + diff_offset * 0.15)), 1)
            i2 = round(max(4.0, min(20.0, eff * 19.8 + rng.uniform(-2.0, 2.0) + diff_offset * 0.15)), 1)
            assign = round(max(2.0, min(10.0, eff * 9.6 + rng.uniform(-1.0, 0.8))), 1)
            lab = round(max(2.0, min(10.0, eff * 9.7 + rng.uniform(-0.9, 0.7))), 1)
            ext = round(max(12.0, min(60.0, eff * 57.5 + rng.uniform(-5.5, 4.5) + diff_offset * 0.6)), 1)

            internal_total = ((i1 + i2) / 2.0) + assign + lab
            total = round(min(100.0, internal_total + ext), 2)
            _, letter, gp = compute_grade(total, 100.0)

            prof_user_id = sub.professor.user_id if sub.professor else hod.id
            em = ExamMark(
                student_id=sp.id,
                subject_id=sub.id,
                internal_1=i1,
                internal_2=i2,
                assignment_score=assign,
                lab_score=lab,
                external_marks=ext,
                total_marks=total,
                grade=letter,
                grade_points=gp,
                updated_by_user_id=prof_user_id,
            )
            db.add(em)
            if first_mark_record is None:
                db.flush()
                first_mark_record = em

    db.flush()
    if first_mark_record:
        db.add(
            MarksAudit(
                exam_mark_id=first_mark_record.id,
                edited_by_user_id=hod.id,
                previous_total=max(0.0, round(first_mark_record.total_marks - 2.0, 2)),
                new_total=first_mark_record.total_marks,
                details="Re-evaluation bonus after lab viva verification",
            )
        )

    # 7. Assignments & Submissions for current semester subjects
    assignment_templates = {
        "AIML103": ("Implement AVL Tree & Graph Traversal Benchmarks", "Benchmark BFS/DFS and AVL rotations on synthetic graphs with Big-O complexity plots."),
        "AIML104": ("Propositional Logic & Graph Coloring Solver", "Submit Python script solving 4-coloring on planar graphs with formal proof notes."),
        "AIML203": ("End-to-End Customer Churn Classifier", "Compare Logistic Regression, Random Forest, and XGBoost with ROC-AUC & feature importance."),
        "AIML204": ("Dynamic Programming & Dijkstra Route Optimizer", "Analyze runtime scaling across sparse and dense road networks."),
        "AIML303": ("YOLOv8 Real-Time Traffic Sign Detector", "Train and evaluate object detection precision/recall on custom annotated dataset."),
        "AIML304": ("Spark Streaming & MLflow Model Registry Pipeline", "Build reproducible training pipeline with drift monitoring metrics."),
    }
    for sub in subjects:
        if sub.code in assignment_templates:
            title, desc = assignment_templates[sub.code]
            prof_user_id = sub.professor.user_id if sub.professor else hod.id
            asg = Assignment(
                subject_id=sub.id,
                title=title,
                description=desc,
                due_date=today + timedelta(days=5),
                max_marks=10.0,
                created_by_user_id=prof_user_id,
            )
            db.add(asg)
            db.flush()

            # Grade submissions for ~75% of students in that year
            yr_students = [s for s in students if s.academic_year == sub.academic_year]
            for s_idx, sp in enumerate(yr_students):
                ability = student_ability[sp.id]
                if ability < 0.48 and s_idx % 2 == 0:
                    continue  # leave pending for realism
                awarded = round(max(3.5, min(10.0, ability * 9.8 + rng.uniform(-0.8, 0.6))), 1)
                db.add(
                    AssignmentSubmission(
                        assignment_id=asg.id,
                        student_id=sp.id,
                        submission_text=f"Implemented {title} with reproducible experiments and analysis notebook.",
                        artifact_url=f"https://github.com/cse-aiml/{sp.roll_number.lower()}-{sub.code.lower()}",
                        status="Graded",
                        marks_awarded=awarded,
                        feedback="Clean implementation and solid metric evaluation." if awarded >= 7.5 else "Add stronger baseline comparison and error analysis.",
                    )
                )

    # 8. AI/ML Student Projects
    project_ideas = [
        ("Medical X-Ray Pneumonia Classifier using ResNet-50", "Computer Vision", "PyTorch, FastAPI, OpenCV", "AIML303"),
        ("College Chatbot with RAG & Vector Search", "Natural Language Processing", "Python, SentenceTransformers, FAISS", "AIML302"),
        ("Predictive Campus Energy Load Forecasting", "Data Science", "Scikit-Learn, XGBoost, Pandas", "AIML203"),
        ("Real-Time Sign Language Gesture Translator", "Deep Learning", "MediaPipe, TensorFlow, WebRTC", "AIML301"),
        ("Graph-Based Fraud Transaction Detector", "Machine Learning", "NetworkX, PyTorch Geometric", "AIML203"),
        ("Algorithm Visualizer & Complexity Profiler", "Algorithms", "Python, D3.js, FastAPI", "AIML103"),
    ]
    for idx, sp in enumerate(students):
        title, domain, stack, scode = project_ideas[idx % len(project_ideas)]
        sub = next((s for s in subjects if s.code == scode), None)
        ability = student_ability[sp.id]
        score = round(max(48.0, min(98.0, ability * 94.0 + rng.uniform(-4.0, 5.0))), 1)
        db.add(
            StudentProject(
                student_id=sp.id,
                subject_id=sub.id if sub else None,
                title=f"{title} ({sp.roll_number})",
                domain=domain,
                tech_stack=stack,
                summary=f"End-to-end {domain} project led by {sp.roll_number} featuring dataset preprocessing, model validation, and deployment metrics.",
                repo_url=f"https://github.com/cse-aiml/{sp.roll_number.lower()}-capstone",
                status="Evaluated",
                score=score,
                faculty_remarks="Strong experimental rigor and clear ablation study." if score >= 80 else "Good prototype; improve dataset augmentation and latency.",
            )
        )

    db.commit()
