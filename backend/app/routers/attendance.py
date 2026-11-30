import urllib.parse
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, extract, select
from sqlalchemy.orm import Session

from app.core.audit import get_client_ip, record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_TEACHER,
    assert_student_access,
    assert_teacher_scope,
    get_current_user,
    get_teacher_assignments,
    get_teacher_for_user,
    require_roles,
)
from app.core.security import haversine_meters
from app.models.attendance import Attendance, TeacherAttendance
from app.models.auth import User
from app.models.institute import InstituteSettings, SchoolClass
from app.models.people import Student, Teacher
from app.schemas.attendance import (
    AttendanceBulkMarkRequest,
    AttendanceCorrectionRequest,
    TeacherGPSCheckInRequest,
)

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.post("/mark")
def mark_bulk_attendance(
    payload: AttendanceBulkMarkRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    # Verify teacher has scope over this class/batch/subject
    assert_teacher_scope(
        db,
        current_user,
        class_id=payload.class_id,
        batch_id=payload.batch_id,
        subject_id=payload.subject_id,
    )

    marked = 0
    for item in payload.entries:
        st = db.get(Student, item.student_id)
        if not st or st.class_id != payload.class_id:
            raise HTTPException(
                status_code=400,
                detail=f"Student ID {item.student_id} does not belong to class {payload.class_id}.",
            )
        if payload.batch_id is not None and st.batch_id != payload.batch_id:
            raise HTTPException(
                status_code=400,
                detail=f"Student ID {item.student_id} does not belong to batch {payload.batch_id}.",
            )

        existing = db.execute(
            select(Attendance).where(
                Attendance.student_id == st.id,
                Attendance.attendance_date == payload.attendance_date,
                Attendance.subject_id == payload.subject_id,
            )
        ).scalar_one_or_none()

        if existing:
            existing.status = item.status
            existing.remarks = item.remarks
            existing.marked_by_user_id = current_user.id
        else:
            db.add(
                Attendance(
                    student_id=st.id,
                    class_id=payload.class_id,
                    batch_id=payload.batch_id or st.batch_id,
                    subject_id=payload.subject_id,
                    attendance_date=payload.attendance_date,
                    status=item.status,
                    remarks=item.remarks,
                    marked_by_user_id=current_user.id,
                )
            )
        marked += 1

    record_audit_log(
        db,
        action="attendance.marked",
        entity_type="attendance",
        entity_id=f"class:{payload.class_id}:{payload.attendance_date}",
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={
            "class_id": payload.class_id,
            "batch_id": payload.batch_id,
            "subject_id": payload.subject_id,
            "date": str(payload.attendance_date),
            "count": marked,
        },
        request=request,
    )
    db.commit()
    return {"message": f"Attendance saved for {marked} student(s).", "count": marked}


@router.patch("/{attendance_id}/correct")
def correct_attendance(
    attendance_id: int,
    payload: AttendanceCorrectionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    att = db.get(Attendance, attendance_id)
    if not att:
        raise HTTPException(status_code=404, detail="Attendance record not found.")

    assert_teacher_scope(db, current_user, class_id=att.class_id, batch_id=att.batch_id)

    old_status = att.status
    att.status = payload.status
    att.remarks = payload.remarks
    att.corrected_by_user_id = current_user.id
    att.correction_reason = payload.correction_reason

    record_audit_log(
        db,
        action="attendance.corrected",
        entity_type="attendance",
        entity_id=str(att.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={
            "student_id": att.student_id,
            "date": str(att.attendance_date),
            "old_status": old_status,
            "new_status": att.status,
            "reason": payload.correction_reason,
        },
        request=request,
    )
    db.commit()
    return {"message": "Attendance corrected and logged.", "id": att.id, "status": att.status}


@router.get("/class-daily")
def get_class_daily_attendance(
    class_id: int,
    attendance_date: date,
    batch_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    assert_teacher_scope(db, current_user, class_id=class_id, batch_id=batch_id, subject_id=subject_id)

    st_stmt = select(Student).where(Student.class_id == class_id, Student.is_active.is_(True)).order_by(Student.full_name)
    if batch_id:
        st_stmt = st_stmt.where(Student.batch_id == batch_id)
    students = db.execute(st_stmt).scalars().all()

    att_stmt = select(Attendance).where(
        Attendance.class_id == class_id,
        Attendance.attendance_date == attendance_date,
        Attendance.subject_id == subject_id,
    )
    att_map = {a.student_id: a for a in db.execute(att_stmt).scalars().all()}

    items = []
    for s in students:
        a = att_map.get(s.id)
        items.append(
            {
                "attendance_id": a.id if a else None,
                "student_id": s.id,
                "student_code": s.student_code,
                "full_name": s.full_name,
                "guardian_phone": s.guardian_phone,
                "status": a.status if a else "Unmarked",
                "remarks": a.remarks if a else "",
                "correction_reason": a.correction_reason if a else None,
            }
        )
    return {"class_id": class_id, "attendance_date": str(attendance_date), "students": items}


@router.get("/student/{student_id}")
def get_student_attendance(
    student_id: int,
    month: Optional[int] = Query(default=None, ge=1, le=12),
    year: Optional[int] = Query(default=None, ge=2020, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = assert_student_access(db, current_user, student_id)
    stmt = select(Attendance).where(Attendance.student_id == student.id).order_by(desc(Attendance.attendance_date))
    if month:
        stmt = stmt.where(extract("month", Attendance.attendance_date) == month)
    if year:
        stmt = stmt.where(extract("year", Attendance.attendance_date) == year)

    rows = db.execute(stmt).scalars().all()
    total = len(rows)
    present = sum(1 for r in rows if r.status == "Present")
    late = sum(1 for r in rows if r.status == "Late")
    absent = sum(1 for r in rows if r.status == "Absent")
    leave = sum(1 for r in rows if r.status == "Leave")
    pct = round(((present + late) / total) * 100.0, 2) if total else 100.0

    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "summary": {
            "total": total,
            "present": present,
            "late": late,
            "absent": absent,
            "leave": leave,
            "percentage": pct,
        },
        "records": [
            {
                "id": r.id,
                "date": str(r.attendance_date),
                "status": r.status,
                "subject_id": r.subject_id,
                "remarks": r.remarks,
                "correction_reason": r.correction_reason,
            }
            for r in rows
        ],
    }


@router.get("/defaulters")
def get_defaulters(
    class_id: Optional[int] = None,
    threshold: Optional[float] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    inst = db.execute(select(InstituteSettings).limit(1)).scalar_one_or_none()
    cutoff = threshold if threshold is not None else (inst.low_attendance_threshold if inst else 75.0)

    st_stmt = select(Student).where(Student.is_active.is_(True))
    if current_user.role.name == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        assigned_classes = {a.class_id for a in get_teacher_assignments(db, t.id)}
        st_stmt = st_stmt.where(Student.class_id.in_(assigned_classes)) if assigned_classes else st_stmt.where(Student.id == -1)
    if class_id:
        st_stmt = st_stmt.where(Student.class_id == class_id)

    students = db.execute(st_stmt).scalars().all()
    classes_map = {c.id: c.name for c in db.execute(select(SchoolClass)).scalars().all()}
    defaulters = []
    for s in students:
        rows = db.execute(select(Attendance).where(Attendance.student_id == s.id)).scalars().all()
        if not rows:
            continue
        present = sum(1 for r in rows if r.status in ("Present", "Late"))
        pct = round((present / len(rows)) * 100.0, 2)
        if pct < cutoff:
            defaulters.append(
                {
                    "student_id": s.id,
                    "student_code": s.student_code,
                    "full_name": s.full_name,
                    "class_name": classes_map.get(s.class_id, ""),
                    "guardian_name": s.guardian_name,
                    "guardian_phone": s.guardian_phone,
                    "total_days": len(rows),
                    "present_days": present,
                    "absent_days": sum(1 for r in rows if r.status == "Absent"),
                    "attendance_percentage": pct,
                }
            )
    defaulters.sort(key=lambda x: x["attendance_percentage"])
    return {"threshold": cutoff, "count": len(defaulters), "defaulters": defaulters}


@router.get("/absent-whatsapp")
def generate_absent_whatsapp_messages(
    class_id: int,
    attendance_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    assert_teacher_scope(db, current_user, class_id=class_id)
    inst = db.execute(select(InstituteSettings).limit(1)).scalar_one_or_none()
    inst_name = inst.institute_name if inst else "Taqwa Education Hub"
    inst_phone = inst.contact_phone if inst else "9004698510"

    absent_rows = db.execute(
        select(Attendance, Student)
        .join(Student, Attendance.student_id == Student.id)
        .where(
            Attendance.class_id == class_id,
            Attendance.attendance_date == attendance_date,
            Attendance.status == "Absent",
        )
    ).all()

    messages = []
    for att, st in absent_rows:
        digits = "".join(ch for ch in st.guardian_phone if ch.isdigit())
        wa_phone = f"91{digits}" if len(digits) == 10 else digits
        # Do not expose private URLs or internal IDs in message
        text = (
            f"Assalamu Alaikum / Dear {st.guardian_name},\n"
            f"This is to inform you from {inst_name} that your ward {st.full_name} "
            f"was marked ABSENT on {attendance_date.strftime('%d %b %Y')}. "
            f"Please ensure regular attendance for steady academic progress. "
            f"For queries, contact {inst_phone}."
        )
        messages.append(
            {
                "student_id": st.id,
                "student_name": st.full_name,
                "guardian_name": st.guardian_name,
                "guardian_phone": st.guardian_phone,
                "message_text": text,
                "whatsapp_url": f"https://wa.me/{wa_phone}?text={urllib.parse.quote(text)}",
                "auto_send_enabled": bool(inst and inst.whatsapp_integration_enabled),
            }
        )

    return {
        "date": str(attendance_date),
        "auto_send_notice": "Messages are generated for authorized manual review/dispatch unless an official WhatsApp API provider is configured.",
        "items": messages,
    }


@router.post("/teacher/check-in")
def teacher_gps_check_in(
    payload: TeacherGPSCheckInRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_TEACHER)),
):
    teacher = get_teacher_for_user(db, current_user)
    inst = db.execute(select(InstituteSettings).limit(1)).scalar_one_or_none()
    inst_lat = inst.geofence_latitude if inst else 19.1765
    inst_lng = inst.geofence_longitude if inst else 73.0258
    radius = inst.geofence_radius_meters if inst else 200

    distance = round(haversine_meters(payload.latitude, payload.longitude, inst_lat, inst_lng), 2)
    geofence_ok = distance <= radius

    # Anti-spoofing heuristics
    suspicious = False
    reasons = []
    if payload.accuracy_meters == 0 or payload.accuracy_meters > 300:
        suspicious = True
        reasons.append(f"Unusual GPS accuracy ({payload.accuracy_meters}m)")
    now = datetime.now(timezone.utc)
    if payload.client_timestamp:
        ts = payload.client_timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        skew = abs((now - ts).total_seconds())
        if skew > 300:
            suspicious = True
            reasons.append(f"Device clock skew ({int(skew)}s)")
    if not geofence_ok:
        reasons.append(f"Outside institute geofence ({distance}m > {radius}m)")

    today = date.today()
    rec = db.execute(
        select(TeacherAttendance).where(
            TeacherAttendance.teacher_id == teacher.id,
            TeacherAttendance.attendance_date == today,
        )
    ).scalar_one_or_none()

    if rec:
        rec.check_in_time = rec.check_in_time or now
        rec.latitude = payload.latitude
        rec.longitude = payload.longitude
        rec.accuracy_meters = payload.accuracy_meters
        rec.distance_from_institute_meters = distance
        rec.geofence_verified = geofence_ok and not suspicious
        rec.flagged_suspicious = suspicious
        rec.suspicious_reason = "; ".join(reasons) if reasons else None
        rec.ip_address = get_client_ip(request)
        rec.remarks = payload.remarks
    else:
        rec = TeacherAttendance(
            teacher_id=teacher.id,
            attendance_date=today,
            status="Present" if geofence_ok else "Unverified",
            check_in_time=now,
            latitude=payload.latitude,
            longitude=payload.longitude,
            accuracy_meters=payload.accuracy_meters,
            distance_from_institute_meters=distance,
            geofence_verified=geofence_ok and not suspicious,
            flagged_suspicious=suspicious,
            suspicious_reason="; ".join(reasons) if reasons else None,
            ip_address=get_client_ip(request),
            remarks=payload.remarks,
        )
        db.add(rec)

    record_audit_log(
        db,
        action="teacher.gps_checkin",
        entity_type="teacher_attendance",
        entity_id=str(teacher.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={
            "distance_meters": distance,
            "geofence_radius": radius,
            "geofence_verified": rec.geofence_verified,
            "flagged_suspicious": suspicious,
        },
        request=request,
    )
    db.commit()
    return {
        "id": rec.id,
        "attendance_date": str(rec.attendance_date),
        "check_in_time": rec.check_in_time.isoformat() if rec.check_in_time else None,
        "distance_meters": distance,
        "geofence_radius_meters": radius,
        "geofence_verified": rec.geofence_verified,
        "flagged_suspicious": rec.flagged_suspicious,
        "suspicious_reason": rec.suspicious_reason,
        "status": rec.status,
    }


@router.post("/teacher/check-out")
def teacher_check_out(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_TEACHER)),
):
    teacher = get_teacher_for_user(db, current_user)
    rec = db.execute(
        select(TeacherAttendance).where(
            TeacherAttendance.teacher_id == teacher.id,
            TeacherAttendance.attendance_date == date.today(),
        )
    ).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=400, detail="No check-in found for today.")
    rec.check_out_time = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Checked out successfully.", "check_out_time": rec.check_out_time.isoformat()}


@router.get("/teacher/logs")
def list_teacher_attendance_logs(
    teacher_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    stmt = select(TeacherAttendance).order_by(desc(TeacherAttendance.attendance_date)).limit(100)
    if current_user.role.name == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        stmt = stmt.where(TeacherAttendance.teacher_id == t.id)
    elif teacher_id:
        stmt = stmt.where(TeacherAttendance.teacher_id == teacher_id)
    rows = db.execute(stmt).scalars().all()
    teachers_map = {t.id: t.full_name for t in db.execute(select(Teacher)).scalars().all()}
    return [
        {
            "id": r.id,
            "teacher_id": r.teacher_id,
            "teacher_name": teachers_map.get(r.teacher_id, ""),
            "attendance_date": str(r.attendance_date),
            "status": r.status,
            "check_in_time": r.check_in_time.isoformat() if r.check_in_time else None,
            "check_out_time": r.check_out_time.isoformat() if r.check_out_time else None,
            "distance_from_institute_meters": r.distance_from_institute_meters,
            "geofence_verified": r.geofence_verified,
            "flagged_suspicious": r.flagged_suspicious,
            "suspicious_reason": r.suspicious_reason,
        }
        for r in rows
    ]
