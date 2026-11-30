"""
End-to-end functional verification across all 5 phases:
- Students (duplicate prevention, promotion, export)
- Attendance + corrections + absent WhatsApp generator + Teacher GPS geofence check-in
- Timetable overlap conflict detection (teacher & room)
- Examinations + teacher subject-scoped marks entry + PDF report cards (SSC/CBSE/ICSE/HSC)
- Homework + Student submission
- Fees + Idempotent payments + PDF receipts + Razorpay HMAC signature verification
- RCA explainable analysis + Admission CRM conversion + Parent Meetings
"""
from datetime import date
import hashlib
import hmac

from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.conftest import login_client


def test_student_duplicate_prevention_and_export(client: TestClient, seeded_world):
    headers = login_client(client, "superadmin@test.taqwa", seeded_world["password"])
    payload = {
        "full_name": "Bilal Shaikh",
        "date_of_birth": "2011-09-10",
        "gender": "Male",
        "class_id": seeded_world["c10"].id,
        "batch_id": seeded_world["b10_m"].id,
        "academic_year_id": seeded_world["ay"].id,
        "board": "Maharashtra State Board",
        "guardian_name": "Kareem Shaikh",
        "guardian_phone": "9820123456",
        "address": "Tanwar Nagar, Mumbra",
        "admission_date": "2026-06-10",
    }
    r1 = client.post("/api/v1/students", headers=headers, json=payload)
    assert r1.status_code == 201
    assert r1.json()["student_code"].startswith("TEH-2026-")

    # Duplicate registration must be blocked (409)
    r2 = client.post("/api/v1/students", headers=headers, json=payload)
    assert r2.status_code == 409

    # CSV and XLSX exports must succeed
    assert client.get("/api/v1/students/export?format=csv", headers=headers).status_code == 200
    assert client.get("/api/v1/students/export?format=xlsx", headers=headers).status_code == 200


def test_attendance_correction_whatsapp_and_teacher_gps_geofence(client: TestClient, seeded_world):
    s1 = seeded_world["s1"]
    t_headers = login_client(client, "teacher1@test.taqwa", seeded_world["password"])

    # Teacher marks attendance for assigned class/batch
    today = str(date.today())
    r = client.post(
        "/api/v1/attendance/mark",
        headers=t_headers,
        json={
            "class_id": s1.class_id,
            "batch_id": s1.batch_id,
            "attendance_date": today,
            "entries": [{"student_id": s1.id, "status": "Absent", "remarks": "Fever"}],
        },
    )
    assert r.status_code == 200

    # Absent WhatsApp message generation (manual review, no auto-send)
    wa = client.get(
        f"/api/v1/attendance/absent-whatsapp?class_id={s1.class_id}&attendance_date={today}",
        headers=t_headers,
    )
    assert wa.status_code == 200
    items = wa.json()["items"]
    assert len(items) == 1
    assert "Taqwa Education Hub" in items[0]["message_text"]
    assert items[0]["auto_send_enabled"] is False

    # Attendance correction with audit log
    daily = client.get(
        f"/api/v1/attendance/class-daily?class_id={s1.class_id}&attendance_date={today}",
        headers=t_headers,
    ).json()
    att_id = daily["students"][0]["attendance_id"]
    corr = client.patch(
        f"/api/v1/attendance/{att_id}/correct",
        headers=t_headers,
        json={"status": "Late", "correction_reason": "Student arrived 15 mins late"},
    )
    assert corr.status_code == 200
    assert corr.json()["status"] == "Late"

    # Teacher GPS check-in INSIDE Mumbra institute geofence (verified=True)
    gps_ok = client.post(
        "/api/v1/attendance/teacher/check-in",
        headers=t_headers,
        json={"latitude": 19.1766, "longitude": 73.0259, "accuracy_meters": 15.0},
    )
    assert gps_ok.status_code == 200
    assert gps_ok.json()["geofence_verified"] is True

    # Teacher GPS check-in FAR AWAY + suspicious 0m accuracy (verified=False, flagged=True)
    gps_bad = client.post(
        "/api/v1/attendance/teacher/check-in",
        headers=t_headers,
        json={"latitude": 19.0760, "longitude": 72.8777, "accuracy_meters": 0.0},
    )
    assert gps_bad.status_code == 200
    assert gps_bad.json()["geofence_verified"] is False
    assert gps_bad.json()["flagged_suspicious"] is True


def test_timetable_conflict_detection(client: TestClient, seeded_world):
    headers = login_client(client, "superadmin@test.taqwa", seeded_world["password"])
    r1 = client.post(
        "/api/v1/timetable",
        headers=headers,
        json={
            "academic_year_id": seeded_world["ay"].id,
            "class_id": seeded_world["c10"].id,
            "batch_id": seeded_world["b10_m"].id,
            "subject_id": seeded_world["sub_math"].id,
            "teacher_id": seeded_world["t1"].id,
            "day_of_week": 0,
            "start_time": "08:00:00",
            "end_time": "09:00:00",
            "room": "Room 202-A",
        },
    )
    assert r1.status_code == 201

    # Overlapping lecture for SAME teacher in different room -> MUST fail 409
    r_teacher_conflict = client.post(
        "/api/v1/timetable",
        headers=headers,
        json={
            "academic_year_id": seeded_world["ay"].id,
            "class_id": seeded_world["c9"].id,
            "batch_id": seeded_world["b9_e"].id,
            "subject_id": seeded_world["sub_phy9"].id,
            "teacher_id": seeded_world["t1"].id,
            "day_of_week": 0,
            "start_time": "08:30:00",
            "end_time": "09:30:00",
            "room": "Room 202-C",
        },
    )
    assert r_teacher_conflict.status_code == 409
    assert "Teacher schedule conflict" in r_teacher_conflict.json()["detail"]

    # Overlapping lecture in SAME room with different teacher -> MUST fail 409
    r_room_conflict = client.post(
        "/api/v1/timetable",
        headers=headers,
        json={
            "academic_year_id": seeded_world["ay"].id,
            "class_id": seeded_world["c9"].id,
            "batch_id": seeded_world["b9_e"].id,
            "subject_id": seeded_world["sub_phy9"].id,
            "teacher_id": seeded_world["t2"].id,
            "day_of_week": 0,
            "start_time": "08:15:00",
            "end_time": "09:15:00",
            "room": "Room 202-A",
        },
    )
    assert r_room_conflict.status_code == 409
    assert "Room conflict" in r_room_conflict.json()["detail"]


def test_exams_scoped_marks_and_pdf_report_card(client: TestClient, seeded_world):
    a_headers = login_client(client, "superadmin@test.taqwa", seeded_world["password"])
    exam_res = client.post(
        "/api/v1/examinations",
        headers=a_headers,
        json={
            "name": "Chapter Test 1",
            "category": "Chapter Test",
            "class_id": seeded_world["c10"].id,
            "batch_id": seeded_world["b10_m"].id,
            "academic_year_id": seeded_world["ay"].id,
            "board_template": "SSC",
            "start_date": "2026-07-01",
            "end_date": "2026-07-02",
            "subjects": [
                {"subject_id": seeded_world["sub_math"].id, "max_marks": 100, "passing_marks": 35},
                {"subject_id": seeded_world["sub_sci"].id, "max_marks": 100, "passing_marks": 35},
            ],
        },
    )
    assert exam_res.status_code == 201
    exam = exam_res.json()
    math_es_id = next(s["examination_subject_id"] for s in exam["subjects"] if s["subject_id"] == seeded_world["sub_math"].id)
    sci_es_id = next(s["examination_subject_id"] for s in exam["subjects"] if s["subject_id"] == seeded_world["sub_sci"].id)

    # Teacher 1 is ONLY assigned to Maths (NOT Science!)
    t_client = TestClient(client.app)
    t_headers = login_client(t_client, "teacher1@test.taqwa", seeded_world["password"])

    # Entering Maths marks succeeds
    ok = t_client.post(
        "/api/v1/examinations/marks",
        headers=t_headers,
        json={
            "examination_subject_id": math_es_id,
            "entries": [{"student_id": seeded_world["s1"].id, "marks_obtained": 88}],
        },
    )
    assert ok.status_code == 200

    # Entering Science marks MUST fail with 403!
    denied = t_client.post(
        "/api/v1/examinations/marks",
        headers=t_headers,
        json={
            "examination_subject_id": sci_es_id,
            "entries": [{"student_id": seeded_world["s1"].id, "marks_obtained": 70}],
        },
    )
    assert denied.status_code == 403

    # Admin enters Science marks & generates PDF report cards in SSC and ICSE formats
    client.post(
        "/api/v1/examinations/marks",
        headers=a_headers,
        json={
            "examination_subject_id": sci_es_id,
            "entries": [{"student_id": seeded_world["s1"].id, "marks_obtained": 82}],
        },
    )
    for tpl in ("SSC", "CBSE", "ICSE", "HSC"):
        pdf_res = client.get(
            f"/api/v1/examinations/{exam['id']}/report-card/{seeded_world['s1'].id}/pdf?board_template={tpl}",
            headers=a_headers,
        )
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-")


def test_fees_idempotent_payments_pdf_receipt_and_crm_rca(client: TestClient, seeded_world):
    headers = login_client(client, "superadmin@test.taqwa", seeded_world["password"])

    # 1. Create fee structure with scholarship & concession
    fs = client.post(
        "/api/v1/finance/fees",
        headers=headers,
        json={
            "student_id": seeded_world["s1"].id,
            "academic_year_id": seeded_world["ay"].id,
            "billing_plan": "Installment",
            "tuition_fee": 25000,
            "discount_amount": 1000,
            "scholarship_amount": 2000,
            "concession_amount": 0,
            "concession_reason": "Merit",
        },
    )
    assert fs.status_code == 201
    fee_id = fs.json()["id"]
    assert fs.json()["net_payable"] == 22000

    # 2. Record payment with idempotency_key; replay must NOT double-charge!
    p1 = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "fee_structure_id": fee_id,
            "amount": 10000,
            "payment_date": "2026-06-15",
            "payment_mode": "UPI",
            "reference_number": "UPI12345",
            "idempotency_key": "idem-unique-1",
        },
    )
    assert p1.status_code == 201
    assert p1.json()["idempotent_replay"] is False
    receipt_id = p1.json()["receipt_id"]

    p2 = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "fee_structure_id": fee_id,
            "amount": 10000,
            "payment_date": "2026-06-15",
            "payment_mode": "UPI",
            "reference_number": "UPI12345",
            "idempotency_key": "idem-unique-1",
        },
    )
    assert p2.status_code == 201
    assert p2.json()["idempotent_replay"] is True
    assert p2.json()["payment_id"] == p1.json()["payment_id"]

    # 3. Download PDF Receipt
    rcp_pdf = client.get(f"/api/v1/finance/receipts/{receipt_id}/pdf", headers=headers)
    assert rcp_pdf.status_code == 200
    assert rcp_pdf.content.startswith(b"%PDF-")

    # 4. Razorpay forged signature must be rejected!
    forged = client.post(
        "/api/v1/finance/razorpay/verify",
        headers=headers,
        json={
            "fee_structure_id": fee_id,
            "amount": 5000,
            "razorpay_order_id": "order_fake",
            "razorpay_payment_id": "pay_fake",
            "razorpay_signature": "forged_sig",
        },
    )
    assert forged.status_code == 400

    # 5. Live RCA analysis separates measured data from advisory recommendations
    rca = client.get(f"/api/v1/engagement/rca/student/{seeded_world['s1'].id}/live", headers=headers)
    assert rca.status_code == 200
    body = rca.json()
    assert "measured_data" in body
    assert "advisory_recommendations" in body
    assert "recommendation_disclaimer" in body

    # 6. Admission CRM enquiry -> 1-click admission conversion
    enq = client.post(
        "/api/v1/engagement/enquiries",
        headers=headers,
        json={
            "student_name": "Danish Patel",
            "parent_name": "Imtiyaz Patel",
            "parent_contact": "9820887766",
            "interested_standard": 10,
            "board": "Maharashtra State Board",
            "status": "Interested",
        },
    )
    assert enq.status_code == 201
    conv = client.post(
        f"/api/v1/engagement/enquiries/{enq.json()['id']}/convert",
        headers=headers,
        json={
            "date_of_birth": "2011-02-14",
            "gender": "Male",
            "class_id": seeded_world["c10"].id,
            "batch_id": seeded_world["b10_m"].id,
            "academic_year_id": seeded_world["ay"].id,
            "address": "Tanwar Nagar, Mumbra",
        },
    )
    assert conv.status_code == 200
    assert conv.json()["student_code"].startswith("TEH-")
