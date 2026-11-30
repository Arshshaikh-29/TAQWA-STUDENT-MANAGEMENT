from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_PARENT,
    ROLE_STUDENT,
    ROLE_TEACHER,
    assert_student_access,
    get_current_user,
    get_parent_for_user,
    get_parent_linked_student_ids,
    get_student_for_user,
    get_teacher_assignments,
    get_teacher_for_user,
    require_roles,
)
from app.models.auth import User
from app.models.engagement import (
    AdmissionEnquiry,
    Notification,
    ParentMeeting,
    RCARecord,
    StudentRemark,
)
from app.models.institute import SchoolClass
from app.models.people import Enrollment, Parent, Student, Teacher
from app.routers.students import generate_student_code
from app.schemas.engagement import (
    AdmissionEnquiryCreate,
    AdmissionEnquiryUpdate,
    ConvertEnquiryRequest,
    NotificationCreate,
    ParentMeetingCreate,
    ParentMeetingUpdate,
    RCARecordCreate,
    RCARecordUpdate,
    StudentRemarkCreate,
)
from app.services.rca_service import analyze_student_rca

router = APIRouter(prefix="/engagement", tags=["RCA, CRM, Meetings & Notifications"])


# ============================================================
# 1. ROOT CAUSE ANALYSIS (RCA)
# ============================================================
@router.get("/rca/student/{student_id}/live")
def get_live_student_rca(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    student = assert_student_access(db, current_user, student_id)
    return analyze_student_rca(db, student)


@router.get("/rca/overview")
def list_rca_overview(
    class_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    stmt = select(Student).where(Student.is_active.is_(True))
    if current_user.role.name == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        cids = {a.class_id for a in get_teacher_assignments(db, t.id)}
        stmt = stmt.where(Student.class_id.in_(cids)) if cids else stmt.where(Student.id == -1)
    if class_id:
        stmt = stmt.where(Student.class_id == class_id)
    students = db.execute(stmt.order_by(Student.full_name)).scalars().all()
    classes = {c.id: c.name for c in db.execute(select(SchoolClass)).scalars().all()}
    results = []
    for st in students:
        res = analyze_student_rca(db, st)
        res["class_name"] = classes.get(st.class_id, "")
        results.append(res)
    priority_order = {"High Support Priority": 0, "Moderate Support": 1, "On Track": 2}
    results.sort(key=lambda x: priority_order.get(x["support_priority"], 3))
    return results


@router.get("/rca/records")
def list_rca_records(
    student_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    stmt = select(RCARecord).order_by(desc(RCARecord.created_at))
    if current_user.role.name == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        cids = {a.class_id for a in get_teacher_assignments(db, t.id)}
        allowed_st_ids = set(
            db.execute(select(Student.id).where(Student.class_id.in_(cids))).scalars().all()
        ) if cids else set()
        stmt = stmt.where(RCARecord.student_id.in_(allowed_st_ids)) if allowed_st_ids else stmt.where(RCARecord.id == -1)
    if student_id:
        assert_student_access(db, current_user, student_id)
        stmt = stmt.where(RCARecord.student_id == student_id)

    rows = db.execute(stmt).scalars().all()
    students = {s.id: s for s in db.execute(select(Student)).scalars().all()}
    return [
        {
            "id": r.id,
            "student_id": r.student_id,
            "student_name": students[r.student_id].full_name if r.student_id in students else "",
            "student_code": students[r.student_id].student_code if r.student_id in students else "",
            "support_priority": r.support_priority,
            "measured_metrics": r.measured_metrics,
            "advisory_recommendations": r.advisory_recommendations,
            "weak_topics": r.weak_topics,
            "teacher_observations": r.teacher_observations,
            "remedial_plan": r.remedial_plan,
            "extra_practice_assigned": r.extra_practice_assigned,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/rca/records", status_code=status.HTTP_201_CREATED)
def create_rca_record(
    payload: RCARecordCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    student = assert_student_access(db, current_user, payload.student_id)
    live = analyze_student_rca(db, student)
    rec = RCARecord(
        student_id=student.id,
        created_by_user_id=current_user.id,
        support_priority=live["support_priority"],
        measured_metrics=live["measured_data"],
        advisory_recommendations=live["advisory_recommendations"],
        weak_topics=payload.weak_topics,
        teacher_observations=payload.teacher_observations,
        remedial_plan=payload.remedial_plan,
        extra_practice_assigned=payload.extra_practice_assigned,
        status=payload.status,
    )
    db.add(rec)
    db.flush()
    record_audit_log(
        db,
        action="rca.created",
        entity_type="rca_record",
        entity_id=str(rec.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"student_id": student.id, "priority": rec.support_priority},
        request=request,
    )
    db.commit()
    return {"id": rec.id, "support_priority": rec.support_priority, "message": "RCA action plan recorded."}


@router.patch("/rca/records/{record_id}")
def update_rca_record(
    record_id: int,
    payload: RCARecordUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    rec = db.get(RCARecord, record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="RCA record not found.")
    assert_student_access(db, current_user, rec.student_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)
    db.commit()
    return {"id": rec.id, "status": rec.status, "message": "RCA record updated."}


# ============================================================
# 2. STUDENT REMARKS
# ============================================================
@router.get("/remarks/student/{student_id}")
def list_student_remarks(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    assert_student_access(db, current_user, student_id)
    stmt = select(StudentRemark).where(StudentRemark.student_id == student_id).order_by(desc(StudentRemark.created_at))
    if current_user.role.name in (ROLE_PARENT, ROLE_STUDENT):
        stmt = stmt.where(StudentRemark.visible_to_parent.is_(True))
    rows = db.execute(stmt).scalars().all()
    users = {u.id: u.full_name for u in db.execute(select(User)).scalars().all()}
    return [
        {
            "id": r.id,
            "student_id": r.student_id,
            "category": r.category,
            "remark": r.remark,
            "visible_to_parent": r.visible_to_parent,
            "author_name": users.get(r.author_user_id, "Faculty"),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/remarks", status_code=status.HTTP_201_CREATED)
def add_student_remark(
    payload: StudentRemarkCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    student = assert_student_access(db, current_user, payload.student_id)
    teacher_id = None
    if current_user.role.name == ROLE_TEACHER:
        teacher_id = get_teacher_for_user(db, current_user).id
    rem = StudentRemark(
        student_id=student.id,
        teacher_id=teacher_id,
        author_user_id=current_user.id,
        category=payload.category,
        remark=payload.remark.strip(),
        visible_to_parent=payload.visible_to_parent,
    )
    db.add(rem)
    db.commit()
    return {"id": rem.id, "message": "Remark saved."}


# ============================================================
# 3. ADMISSION CRM
# ============================================================
@router.get("/enquiries")
def list_enquiries(
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    stmt = select(AdmissionEnquiry).order_by(desc(AdmissionEnquiry.created_at))
    if status_filter:
        stmt = stmt.where(AdmissionEnquiry.status == status_filter)
    if search:
        q = f"%{search.strip()}%"
        stmt = stmt.where(
            AdmissionEnquiry.student_name.ilike(q)
            | AdmissionEnquiry.parent_name.ilike(q)
            | AdmissionEnquiry.parent_contact.ilike(q)
        )
    rows = db.execute(stmt).scalars().all()
    users = {u.id: u.full_name for u in db.execute(select(User)).scalars().all()}
    return [
        {
            "id": e.id,
            "student_name": e.student_name,
            "parent_name": e.parent_name,
            "parent_contact": e.parent_contact,
            "interested_standard": e.interested_standard,
            "board": e.board,
            "source": e.source,
            "status": e.status,
            "counsellor_user_id": e.counsellor_user_id,
            "counsellor_name": users.get(e.counsellor_user_id) if e.counsellor_user_id else "Unassigned",
            "follow_up_date": str(e.follow_up_date) if e.follow_up_date else None,
            "remarks": e.remarks,
            "converted_student_id": e.converted_student_id,
            "created_at": e.created_at.isoformat(),
        }
        for e in rows
    ]


@router.post("/enquiries", status_code=status.HTTP_201_CREATED)
def create_enquiry(
    payload: AdmissionEnquiryCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    enq = AdmissionEnquiry(
        **payload.model_dump(),
    )
    if not enq.counsellor_user_id:
        enq.counsellor_user_id = current_user.id
    db.add(enq)
    db.flush()
    record_audit_log(
        db,
        action="crm.enquiry_created",
        entity_type="admission_enquiry",
        entity_id=str(enq.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"student_name": enq.student_name, "standard": enq.interested_standard},
        request=request,
    )
    db.commit()
    return {"id": enq.id, "message": "Admission enquiry logged."}


@router.patch("/enquiries/{enquiry_id}")
def update_enquiry(
    enquiry_id: int,
    payload: AdmissionEnquiryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    enq = db.get(AdmissionEnquiry, enquiry_id)
    if not enq:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(enq, k, v)
    db.commit()
    return {"id": enq.id, "status": enq.status, "message": "Enquiry updated."}


@router.post("/enquiries/{enquiry_id}/convert")
def convert_enquiry_to_student(
    enquiry_id: int,
    payload: ConvertEnquiryRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    enq = db.get(AdmissionEnquiry, enquiry_id)
    if not enq:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    if enq.converted_student_id:
        raise HTTPException(status_code=400, detail="Enquiry has already been converted to a student.")

    today = date.today()
    code = generate_student_code(db, today.year)
    st = Student(
        student_code=code,
        full_name=enq.student_name,
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        class_id=payload.class_id,
        batch_id=payload.batch_id,
        academic_year_id=payload.academic_year_id,
        board=enq.board,
        guardian_name=enq.parent_name,
        guardian_phone=enq.parent_contact,
        guardian_relation=payload.guardian_relation,
        address=payload.address,
        admission_date=today,
        is_active=True,
    )
    db.add(st)
    db.flush()
    db.add(
        Enrollment(
            student_id=st.id,
            academic_year_id=payload.academic_year_id,
            class_id=payload.class_id,
            batch_id=payload.batch_id,
            status="Active",
        )
    )
    enq.status = "Admitted"
    enq.converted_student_id = st.id

    record_audit_log(
        db,
        action="crm.enquiry_converted",
        entity_type="admission_enquiry",
        entity_id=str(enq.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"student_id": st.id, "student_code": st.student_code},
        request=request,
    )
    db.commit()
    return {
        "message": f"Enquiry converted to admitted student {st.student_code}.",
        "student_id": st.id,
        "student_code": st.student_code,
    }


# ============================================================
# 4. PARENT MEETINGS
# ============================================================
@router.get("/meetings")
def list_parent_meetings(
    student_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(ParentMeeting).order_by(desc(ParentMeeting.meeting_date))
    role = current_user.role.name

    if role == ROLE_PARENT:
        linked = get_parent_linked_student_ids(db, current_user)
        stmt = stmt.where(ParentMeeting.student_id.in_(linked)) if linked else stmt.where(ParentMeeting.id == -1)
    elif role == ROLE_STUDENT:
        st = get_student_for_user(db, current_user)
        stmt = stmt.where(ParentMeeting.student_id == st.id)
    elif role == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        stmt = stmt.where(ParentMeeting.teacher_id == t.id)

    if student_id:
        assert_student_access(db, current_user, student_id)
        stmt = stmt.where(ParentMeeting.student_id == student_id)

    rows = db.execute(stmt).scalars().all()
    students = {s.id: s for s in db.execute(select(Student)).scalars().all()}
    teachers = {t.id: t.full_name for t in db.execute(select(Teacher)).scalars().all()}
    return [
        {
            "id": m.id,
            "title": m.title,
            "student_id": m.student_id,
            "student_name": students[m.student_id].full_name if m.student_id in students else "",
            "guardian_name": students[m.student_id].guardian_name if m.student_id in students else "",
            "teacher_id": m.teacher_id,
            "teacher_name": teachers.get(m.teacher_id, "Administration") if m.teacher_id else "Administration",
            "meeting_date": str(m.meeting_date),
            "time_slot": m.time_slot,
            "status": m.status,
            "parent_attended": m.parent_attended,
            "academic_concerns": m.academic_concerns,
            "meeting_remarks": m.meeting_remarks,
            "follow_up_actions": m.follow_up_actions,
        }
        for m in rows
    ]


@router.post("/meetings", status_code=status.HTTP_201_CREATED)
def schedule_parent_meeting(
    payload: ParentMeetingCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    student = assert_student_access(db, current_user, payload.student_id)
    teacher_id = payload.teacher_id
    if current_user.role.name == ROLE_TEACHER and not teacher_id:
        teacher_id = get_teacher_for_user(db, current_user).id

    m = ParentMeeting(
        title=payload.title.strip(),
        student_id=student.id,
        parent_id=payload.parent_id,
        teacher_id=teacher_id,
        meeting_date=payload.meeting_date,
        time_slot=payload.time_slot,
        academic_concerns=payload.academic_concerns,
        status="Scheduled",
    )
    db.add(m)
    db.flush()
    record_audit_log(
        db,
        action="meeting.scheduled",
        entity_type="parent_meeting",
        entity_id=str(m.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"student_id": student.id, "date": str(m.meeting_date)},
        request=request,
    )
    db.commit()
    return {"id": m.id, "message": "Parent meeting scheduled."}


@router.patch("/meetings/{meeting_id}")
def update_parent_meeting(
    meeting_id: int,
    payload: ParentMeetingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    m = db.get(ParentMeeting, meeting_id)
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    assert_student_access(db, current_user, m.student_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(m, k, v)
    db.commit()
    return {"id": m.id, "status": m.status, "message": "Meeting updated."}


# ============================================================
# 5. NOTIFICATION CENTRE
# ============================================================
@router.get("/notifications")
def list_notifications(
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role = current_user.role.name
    filters = [
        Notification.recipient_user_id == current_user.id,
        Notification.target_role == "all",
        Notification.target_role == role,
    ]
    if role == ROLE_STUDENT:
        st = get_student_for_user(db, current_user)
        filters.append(Notification.target_class_id == st.class_id)
    elif role == ROLE_PARENT:
        linked = get_parent_linked_student_ids(db, current_user)
        if linked:
            cids = {s.class_id for s in db.execute(select(Student).where(Student.id.in_(linked))).scalars().all()}
            if cids:
                filters.append(Notification.target_class_id.in_(cids))

    stmt = select(Notification).order_by(desc(Notification.created_at)).limit(100)
    if role not in ADMIN_ROLES:
        stmt = stmt.where(or_(*filters))
    if category:
        stmt = stmt.where(Notification.category == category)

    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": n.id,
            "category": n.category,
            "title": n.title,
            "message": n.message,
            "target_role": n.target_role,
            "target_class_id": n.target_class_id,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/notifications", status_code=status.HTTP_201_CREATED)
def send_notification(
    payload: NotificationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    n = Notification(
        recipient_user_id=payload.recipient_user_id,
        target_role=payload.target_role,
        target_class_id=payload.target_class_id,
        category=payload.category,
        title=payload.title.strip(),
        message=payload.message.strip(),
        created_by_user_id=current_user.id,
    )
    db.add(n)
    db.flush()
    record_audit_log(
        db,
        action="notification.created",
        entity_type="notification",
        entity_id=str(n.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"category": n.category, "target_role": n.target_role},
        request=request,
    )
    db.commit()
    return {"id": n.id, "message": "Notification sent."}


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    n = db.get(Notification, notification_id)
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}
