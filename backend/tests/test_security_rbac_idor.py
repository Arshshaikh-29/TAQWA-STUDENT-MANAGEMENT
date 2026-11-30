"""
Mandatory security, authentication, RBAC, and IDOR verification test suite.
Verifies every control listed in Section 17 of the specification.
"""
from datetime import date

from fastapi.testclient import TestClient

from app.core.security import verify_password
from tests.conftest import login_client


def test_security_headers_and_argon2id_hashing(client: TestClient, seeded_world):
    # Verify Argon2id hash prefix ($argon2id$)
    assert seeded_world["u_admin"].password_hash.startswith("$argon2id$")
    assert verify_password(seeded_world["password"], seeded_world["u_admin"].password_hash)

    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert "content-security-policy" in res.headers


def test_csrf_protection_enforced_on_mutations(client: TestClient, seeded_world):
    login_client(client, "superadmin@test.taqwa", seeded_world["password"])
    # Missing X-CSRF-Token header must fail with 403
    res = client.post(
        "/api/v1/academics/classes",
        json={"standard": 5, "board": "CBSE", "division": "A"},
    )
    assert res.status_code == 403
    assert "CSRF" in res.json()["detail"]


def test_bruteforce_lockout_and_audit_log_redaction(client: TestClient, seeded_world):
    for _ in range(5):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "student1@test.taqwa", "password": "WrongPassword#1"},
        )
        assert r.status_code == 401

    # 6th attempt even with correct password must be locked out (429)
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "student1@test.taqwa", "password": seeded_world["password"]},
    )
    assert locked.status_code == 429

    # Audit logs must record failed login events without storing passwords
    headers = login_client(client, "superadmin@test.taqwa", seeded_world["password"])
    logs = client.get("/api/v1/admin/audit-logs?action=auth.login_failed", headers=headers).json()
    assert len(logs) >= 5
    serialized = str(logs)
    assert "WrongPassword#1" not in serialized
    assert seeded_world["password"] not in serialized


def test_student_cannot_access_another_student_or_modify_records(client: TestClient, seeded_world):
    s1 = seeded_world["s1"]
    s2 = seeded_world["s2"]
    headers = login_client(client, "student1@test.taqwa", seeded_world["password"])

    # Own data allowed
    assert client.get(f"/api/v1/students/{s1.id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/attendance/student/{s1.id}", headers=headers).status_code == 200

    # IDOR: another student's profile, attendance, results, analytics MUST be 403
    assert client.get(f"/api/v1/students/{s2.id}", headers=headers).status_code == 403
    assert client.get(f"/api/v1/attendance/student/{s2.id}", headers=headers).status_code == 403
    assert client.get(f"/api/v1/examinations/student/{s2.id}/results", headers=headers).status_code == 403
    assert client.get(f"/api/v1/analytics/student/{s2.id}/overview", headers=headers).status_code == 403

    # Students must NEVER mark attendance or enter marks
    assert (
        client.post(
            "/api/v1/attendance/mark",
            headers=headers,
            json={
                "class_id": s1.class_id,
                "attendance_date": str(date.today()),
                "entries": [{"student_id": s1.id, "status": "Present"}],
            },
        ).status_code
        == 403
    )


def test_parent_cannot_access_unrelated_students(client: TestClient, seeded_world):
    s1 = seeded_world["s1"]
    s2 = seeded_world["s2"]
    headers = login_client(client, "parent1@test.taqwa", seeded_world["password"])

    # Linked child allowed
    children = client.get("/api/v1/parents/my-children", headers=headers).json()
    assert [c["student_id"] for c in children] == [s1.id]
    assert client.get(f"/api/v1/students/{s1.id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/attendance/student/{s1.id}", headers=headers).status_code == 200

    # Unrelated student MUST be 403
    assert client.get(f"/api/v1/students/{s2.id}", headers=headers).status_code == 403
    assert client.get(f"/api/v1/attendance/student/{s2.id}", headers=headers).status_code == 403
    assert client.get(f"/api/v1/examinations/student/{s2.id}/results", headers=headers).status_code == 403
    assert client.get(f"/api/v1/finance/fees?student_id={s2.id}", headers=headers).status_code == 403


def test_teacher_cannot_access_unauthorized_batches_or_finance_or_other_teachers(client: TestClient, seeded_world):
    s1 = seeded_world["s1"]  # Std 10 Morning (assigned to Teacher 1)
    s2 = seeded_world["s2"]  # Std 9 Evening (NOT assigned to Teacher 1)
    t2 = seeded_world["t2"]
    headers = login_client(client, "teacher1@test.taqwa", seeded_world["password"])

    # Assigned student allowed
    assert client.get(f"/api/v1/students/{s1.id}", headers=headers).status_code == 200

    # Unassigned class/batch student MUST be 403
    assert client.get(f"/api/v1/students/{s2.id}", headers=headers).status_code == 403
    assert (
        client.post(
            "/api/v1/attendance/mark",
            headers=headers,
            json={
                "class_id": seeded_world["c9"].id,
                "batch_id": seeded_world["b9_e"].id,
                "attendance_date": str(date.today()),
                "entries": [{"student_id": s2.id, "status": "Present"}],
            },
        ).status_code
        == 403
    )

    # Other teacher's restricted performance data MUST be 403
    assert client.get(f"/api/v1/teachers/{t2.id}/performance", headers=headers).status_code == 403

    # Financial records MUST be strictly blocked (403) for teachers
    assert client.get("/api/v1/finance/fees", headers=headers).status_code == 403
    assert client.get("/api/v1/finance/reports/summary", headers=headers).status_code == 403
    assert (
        client.post(
            "/api/v1/finance/fees",
            headers=headers,
            json={
                "student_id": s1.id,
                "academic_year_id": seeded_world["ay"].id,
                "tuition_fee": 20000,
            },
        ).status_code
        == 403
    )


def test_unauthorized_users_cannot_access_admin_endpoints(client: TestClient, seeded_world):
    for email in ("teacher1@test.taqwa", "student1@test.taqwa", "parent1@test.taqwa"):
        headers = login_client(client, email, seeded_world["password"])
        assert client.get("/api/v1/admin/users", headers=headers).status_code == 403
        assert client.get("/api/v1/admin/audit-logs", headers=headers).status_code == 403
        assert client.get("/api/v1/admin/institute/settings", headers=headers).status_code == 403
        assert client.get("/api/v1/engagement/enquiries", headers=headers).status_code == 403
        assert client.get("/api/v1/analytics/admin/dashboard", headers=headers).status_code == 403


def test_disabled_account_immediately_loses_api_access(client: TestClient, seeded_world):
    # 1. Teacher logs in and obtains valid session cookies
    t_client = TestClient(client.app)
    t_headers = login_client(t_client, "teacher1@test.taqwa", seeded_world["password"])
    assert t_client.get("/api/v1/auth/me", headers=t_headers).status_code == 200

    # 2. Admin deactivates Teacher 1
    a_headers = login_client(client, "superadmin@test.taqwa", seeded_world["password"])
    deact = client.patch(
        f"/api/v1/admin/users/{seeded_world['u_t1'].id}",
        headers=a_headers,
        json={"is_active": False},
    )
    assert deact.status_code == 200

    # 3. Teacher's existing valid cookie MUST immediately fail with 401!
    assert t_client.get("/api/v1/auth/me", headers=t_headers).status_code == 401
    assert t_client.get("/api/v1/students", headers=t_headers).status_code == 401

    # 4. Re-login attempt MUST fail with 403
    relogin = t_client.post(
        "/api/v1/auth/login",
        json={"email": "teacher1@test.taqwa", "password": seeded_world["password"]},
    )
    assert relogin.status_code == 403


def test_google_gmail_oauth_login_security(client: TestClient, seeded_world, monkeypatch):
    from app.routers import auth as auth_router

    monkeypatch.setattr(auth_router.settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")

    # 1. Valid verified Google token for a registered user succeeds and issues cookies
    monkeypatch.setattr(
        auth_router,
        "verify_google_id_token",
        lambda cred, cid: {
            "iss": "https://accounts.google.com",
            "sub": "google-uid-12345",
            "email": "superadmin@test.taqwa",
            "email_verified": True,
        },
    )
    ok = client.post("/api/v1/auth/google", json={"credential": "valid-google-id-token-payload-123456"})
    assert ok.status_code == 200
    assert ok.json()["email"] == "superadmin@test.taqwa"
    assert ok.cookies.get("taqwa_access_token")
    assert ok.cookies.get("taqwa_csrf_token")

    # 2. Mismatched Google sub for same email must be blocked (403 account takeover protection)
    monkeypatch.setattr(
        auth_router,
        "verify_google_id_token",
        lambda cred, cid: {
            "iss": "https://accounts.google.com",
            "sub": "different-attacker-sub",
            "email": "superadmin@test.taqwa",
            "email_verified": True,
        },
    )
    mismatch = client.post("/api/v1/auth/google", json={"credential": "different-sub-token-payload-123456"})
    assert mismatch.status_code == 403

    # 3. Unregistered Gmail must be rejected (403 — no unauthorized auto-signup)
    monkeypatch.setattr(
        auth_router,
        "verify_google_id_token",
        lambda cred, cid: {
            "iss": "https://accounts.google.com",
            "sub": "stranger-sub-999",
            "email": "stranger@gmail.com",
            "email_verified": True,
        },
    )
    unreg = client.post("/api/v1/auth/google", json={"credential": "stranger-token-payload-123456"})
    assert unreg.status_code == 403

    # 4. Unverified Gmail email must be rejected (403)
    monkeypatch.setattr(
        auth_router,
        "verify_google_id_token",
        lambda cred, cid: {
            "iss": "https://accounts.google.com",
            "sub": "unverified-sub",
            "email": "student1@test.taqwa",
            "email_verified": False,
        },
    )
    unver = client.post("/api/v1/auth/google", json={"credential": "unverified-token-payload-123456"})
    assert unver.status_code == 403

    # 5. Forged/invalid token must return 401
    def _raise_invalid(cred, cid):
        raise ValueError("Invalid token")

    monkeypatch.setattr(auth_router, "verify_google_id_token", _raise_invalid)
    forged = client.post("/api/v1/auth/google", json={"credential": "forged-invalid-token-payload-123456"})
    assert forged.status_code == 401

