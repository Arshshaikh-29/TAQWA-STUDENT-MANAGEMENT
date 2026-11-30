import os
import sys
from datetime import date
from pathlib import Path
from typing import Dict

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

# Read local .env to derive taqwa_test PostgreSQL URL safely
env_path = BACKEND_ROOT / ".env"
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

BASE_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    os.environ.get("DATABASE_URL", "").replace("/taqwa_education_hub", "/taqwa_test"),
)

from app.core.bootstrap import bootstrap_rbac_and_institute
from app.core.database import Base, get_db
from app.core.security import CSRF_COOKIE_NAME, hash_password
from app.main import app
from app.models.auth import Role, User
from app.models.institute import AcademicYear, Batch, SchoolClass, Subject
from app.models.people import (
    Enrollment,
    Parent,
    ParentStudentLink,
    Student,
    Teacher,
    TeacherAssignment,
)

test_engine = create_engine(BASE_DB_URL, poolclass=NullPool, future=True)
TestingSessionLocal = sessionmaker(bind=test_engine, autocommit=False, autoflush=False, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def setup_test_schema():
    with test_engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    Base.metadata.create_all(bind=test_engine)
    yield
    test_engine.dispose()


@pytest.fixture(scope="function")
def db_session() -> Session:
    with test_engine.begin() as conn:
        table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        if table_names:
            conn.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))
    session = TestingSessionLocal()
    bootstrap_rbac_and_institute(session)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="function")
def client(db_session: Session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login_client(client: TestClient, email: str, password: str) -> Dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.text}"
    csrf = resp.cookies.get(CSRF_COOKIE_NAME) or client.cookies.get(CSRF_COOKIE_NAME)
    assert csrf, "CSRF cookie missing after login"
    return {"X-CSRF-Token": csrf}


@pytest.fixture(scope="function")
def seeded_world(db_session: Session) -> Dict:
    """Creates a clean multi-role world for RBAC, IDOR, and E2E testing."""
    roles = {r.name: r for r in db_session.execute(select(Role)).scalars().all()}
    pw = "StrongTest#2026!"

    ay = AcademicYear(name="2026-2027", start_date=date(2026, 6, 1), end_date=date(2027, 4, 30), is_current=True)
    db_session.add(ay)
    db_session.flush()

    c10 = SchoolClass(name="Std 10 (MSB) - A", standard=10, board="Maharashtra State Board", division="A")
    c9 = SchoolClass(name="Std 9 (ICSE) - A", standard=9, board="ICSE", division="A")
    db_session.add_all([c10, c9])
    db_session.flush()

    b10_m = Batch(class_id=c10.id, name="Morning", timing="07:30-09:30", room="Room 202-A")
    b10_e = Batch(class_id=c10.id, name="Evening", timing="17:00-19:00", room="Room 202-B")
    b9_e = Batch(class_id=c9.id, name="Evening", timing="17:00-19:00", room="Room 202-C")
    db_session.add_all([b10_m, b10_e, b9_e])
    db_session.flush()

    sub_math = Subject(class_id=c10.id, name="Mathematics", code="MTH10", max_marks=100, total_chapters=12)
    sub_sci = Subject(class_id=c10.id, name="Science", code="SCI10", max_marks=100, total_chapters=14)
    sub_phy9 = Subject(class_id=c9.id, name="Physics", code="PHY9", max_marks=100, total_chapters=10)
    db_session.add_all([sub_math, sub_sci, sub_phy9])
    db_session.flush()

    # Users
    u_admin = User(email="superadmin@test.taqwa", full_name="Super Admin", role_id=roles["super_admin"].id, password_hash=hash_password(pw))
    u_t1 = User(email="teacher1@test.taqwa", full_name="Teacher One", role_id=roles["teacher"].id, password_hash=hash_password(pw))
    u_t2 = User(email="teacher2@test.taqwa", full_name="Teacher Two", role_id=roles["teacher"].id, password_hash=hash_password(pw))
    u_s1 = User(email="student1@test.taqwa", full_name="Student One", role_id=roles["student"].id, password_hash=hash_password(pw))
    u_s2 = User(email="student2@test.taqwa", full_name="Student Two", role_id=roles["student"].id, password_hash=hash_password(pw))
    u_p1 = User(email="parent1@test.taqwa", full_name="Parent One", role_id=roles["parent"].id, password_hash=hash_password(pw))
    db_session.add_all([u_admin, u_t1, u_t2, u_s1, u_s2, u_p1])
    db_session.flush()

    t1 = Teacher(user_id=u_t1.id, employee_code="TCH-001", full_name="Teacher One", email=u_t1.email, phone="9000000001", qualification="M.Sc", experience_years=5, specialization="Maths", joining_date=date(2024, 1, 1))
    t2 = Teacher(user_id=u_t2.id, employee_code="TCH-002", full_name="Teacher Two", email=u_t2.email, phone="9000000002", qualification="M.Sc", experience_years=4, specialization="Physics", joining_date=date(2024, 1, 1))
    db_session.add_all([t1, t2])
    db_session.flush()

    # Teacher 1 is ONLY assigned to Std 10 Morning Maths! (NOT Science, NOT Evening, NOT Std 9!)
    db_session.add(TeacherAssignment(teacher_id=t1.id, class_id=c10.id, batch_id=b10_m.id, subject_id=sub_math.id, academic_year_id=ay.id))
    db_session.add(TeacherAssignment(teacher_id=t2.id, class_id=c9.id, batch_id=b9_e.id, subject_id=sub_phy9.id, academic_year_id=ay.id))

    s1 = Student(user_id=u_s1.id, student_code="TEH-2026-0001", full_name="Student One", date_of_birth=date(2011, 5, 1), gender="Male", class_id=c10.id, batch_id=b10_m.id, academic_year_id=ay.id, board="Maharashtra State Board", guardian_name="Parent One", guardian_phone="9800000001", address="Mumbra", admission_date=date(2026, 6, 1))
    s2 = Student(user_id=u_s2.id, student_code="TEH-2026-0002", full_name="Student Two", date_of_birth=date(2012, 5, 1), gender="Female", class_id=c9.id, batch_id=b9_e.id, academic_year_id=ay.id, board="ICSE", guardian_name="Parent Two", guardian_phone="9800000002", address="Mumbra", admission_date=date(2026, 6, 1))
    db_session.add_all([s1, s2])
    db_session.flush()

    db_session.add(Enrollment(student_id=s1.id, academic_year_id=ay.id, class_id=c10.id, batch_id=b10_m.id))
    db_session.add(Enrollment(student_id=s2.id, academic_year_id=ay.id, class_id=c9.id, batch_id=b9_e.id))

    p1 = Parent(user_id=u_p1.id, full_name="Parent One", email=u_p1.email, phone="9800000001")
    db_session.add(p1)
    db_session.flush()
    # Parent 1 is ONLY linked to Student 1 (NOT Student 2!)
    db_session.add(ParentStudentLink(parent_id=p1.id, student_id=s1.id, relationship_type="Father"))
    db_session.commit()

    return {
        "password": pw,
        "ay": ay,
        "c10": c10,
        "c9": c9,
        "b10_m": b10_m,
        "b10_e": b10_e,
        "b9_e": b9_e,
        "sub_math": sub_math,
        "sub_sci": sub_sci,
        "sub_phy9": sub_phy9,
        "u_admin": u_admin,
        "u_t1": u_t1,
        "u_t2": u_t2,
        "u_s1": u_s1,
        "u_s2": u_s2,
        "u_p1": u_p1,
        "t1": t1,
        "t2": t2,
        "s1": s1,
        "s2": s2,
        "p1": p1,
    }
