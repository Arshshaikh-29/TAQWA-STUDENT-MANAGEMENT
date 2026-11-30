from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_PARENT,
    ROLE_STUDENT,
    ROLE_TEACHER,
    get_current_user,
    get_parent_linked_student_ids,
    get_student_for_user,
    get_teacher_for_user,
    require_roles,
)
from app.models.academics import Timetable
from app.models.auth import User
from app.models.engagement import Notification
from app.models.institute import Batch, SchoolClass, Subject
from app.models.people import Student, Teacher
from app.schemas.academics import TimetableSlotCreate, TimetableSlotUpdate

router = APIRouter(prefix="/timetable", tags=["Timetable"])

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _check_timetable_conflicts(
    db: Session,
    *,
    academic_year_id: int,
    day_of_week: int,
    start_time,
    end_time,
    teacher_id: int,
    room: str,
    class_id: int,
    batch_id: Optional[int],
    exclude_slot_id: Optional[int] = None,
) -> None:
    if end_time <= start_time:
        raise HTTPException(status_code=400, detail="Lecture end time must be after start time.")

    stmt = select(Timetable).where(
        Timetable.academic_year_id == academic_year_id,
        Timetable.day_of_week == day_of_week,
        Timetable.is_cancelled.is_(False),
        Timetable.start_time < end_time,
        Timetable.end_time > start_time,
    )
    if exclude_slot_id is not None:
        stmt = stmt.where(Timetable.id != exclude_slot_id)

    overlapping = db.execute(stmt).scalars().all()
    for slot in overlapping:
        active_teacher = slot.substitute_teacher_id or slot.teacher_id
        if active_teacher == teacher_id or slot.teacher_id == teacher_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Teacher schedule conflict: Teacher is already booked on {DAY_NAMES[day_of_week]} "
                    f"from {slot.start_time.strftime('%H:%M')} to {slot.end_time.strftime('%H:%M')}."
                ),
            )
        if slot.room.strip().lower() == room.strip().lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Room conflict: {room} is already occupied on {DAY_NAMES[day_of_week]} "
                    f"from {slot.start_time.strftime('%H:%M')} to {slot.end_time.strftime('%H:%M')}."
                ),
            )
        if slot.class_id == class_id and (
            slot.batch_id is None or batch_id is None or slot.batch_id == batch_id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Class/Batch conflict: Class already has a lecture scheduled on {DAY_NAMES[day_of_week]} "
                    f"from {slot.start_time.strftime('%H:%M')} to {slot.end_time.strftime('%H:%M')}."
                ),
            )


@router.get("")
def list_timetable(
    class_id: Optional[int] = None,
    batch_id: Optional[int] = None,
    teacher_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    day_of_week: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Timetable).order_by(Timetable.day_of_week, Timetable.start_time)
    role = current_user.role.name

    if role == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        stmt = stmt.where((Timetable.teacher_id == t.id) | (Timetable.substitute_teacher_id == t.id))
    elif role == ROLE_STUDENT:
        st = get_student_for_user(db, current_user)
        stmt = stmt.where(Timetable.class_id == st.class_id)
        if st.batch_id:
            stmt = stmt.where((Timetable.batch_id.is_(None)) | (Timetable.batch_id == st.batch_id))
    elif role == ROLE_PARENT:
        linked_ids = get_parent_linked_student_ids(db, current_user)
        if not linked_ids:
            return []
        students = db.execute(select(Student).where(Student.id.in_(linked_ids))).scalars().all()
        allowed_classes = {s.class_id for s in students}
        stmt = stmt.where(Timetable.class_id.in_(allowed_classes))
    else:
        if teacher_id:
            stmt = stmt.where(Timetable.teacher_id == teacher_id)

    if class_id:
        stmt = stmt.where(Timetable.class_id == class_id)
    if batch_id:
        stmt = stmt.where(Timetable.batch_id == batch_id)
    if subject_id:
        stmt = stmt.where(Timetable.subject_id == subject_id)
    if day_of_week is not None:
        stmt = stmt.where(Timetable.day_of_week == day_of_week)

    rows = db.execute(stmt).scalars().all()
    classes = {c.id: c.name for c in db.execute(select(SchoolClass)).scalars().all()}
    batches = {b.id: b.name for b in db.execute(select(Batch)).scalars().all()}
    subjects = {s.id: s.name for s in db.execute(select(Subject)).scalars().all()}
    teachers = {t.id: t.full_name for t in db.execute(select(Teacher)).scalars().all()}

    return [
        {
            "id": r.id,
            "academic_year_id": r.academic_year_id,
            "class_id": r.class_id,
            "class_name": classes.get(r.class_id, ""),
            "batch_id": r.batch_id,
            "batch_name": batches.get(r.batch_id, "All Batches") if r.batch_id else "All Batches",
            "subject_id": r.subject_id,
            "subject_name": subjects.get(r.subject_id, ""),
            "teacher_id": r.teacher_id,
            "teacher_name": teachers.get(r.teacher_id, ""),
            "substitute_teacher_id": r.substitute_teacher_id,
            "substitute_teacher_name": teachers.get(r.substitute_teacher_id) if r.substitute_teacher_id else None,
            "day_of_week": r.day_of_week,
            "day_name": DAY_NAMES[r.day_of_week],
            "start_time": r.start_time.strftime("%H:%M"),
            "end_time": r.end_time.strftime("%H:%M"),
            "duration_minutes": (
                (r.end_time.hour * 60 + r.end_time.minute) - (r.start_time.hour * 60 + r.start_time.minute)
            ),
            "room": r.room,
            "is_cancelled": r.is_cancelled,
            "cancellation_note": r.cancellation_note,
        }
        for r in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_timetable_slot(
    payload: TimetableSlotCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    _check_timetable_conflicts(
        db,
        academic_year_id=payload.academic_year_id,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
        teacher_id=payload.teacher_id,
        room=payload.room,
        class_id=payload.class_id,
        batch_id=payload.batch_id,
    )
    slot = Timetable(**payload.model_dump())
    db.add(slot)
    db.flush()
    record_audit_log(
        db,
        action="timetable.slot_created",
        entity_type="timetable",
        entity_id=str(slot.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"day": DAY_NAMES[slot.day_of_week], "teacher_id": slot.teacher_id, "room": slot.room},
        request=request,
    )
    db.commit()
    return {"id": slot.id, "message": "Timetable lecture scheduled without conflicts."}


@router.patch("/{slot_id}")
def update_timetable_slot(
    slot_id: int,
    payload: TimetableSlotUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    slot = db.get(Timetable, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Timetable slot not found.")

    new_day = payload.day_of_week if payload.day_of_week is not None else slot.day_of_week
    new_start = payload.start_time or slot.start_time
    new_end = payload.end_time or slot.end_time
    new_teacher = payload.substitute_teacher_id or payload.teacher_id or slot.teacher_id
    new_room = payload.room or slot.room
    new_cancelled = payload.is_cancelled if payload.is_cancelled is not None else slot.is_cancelled

    if not new_cancelled:
        _check_timetable_conflicts(
            db,
            academic_year_id=slot.academic_year_id,
            day_of_week=new_day,
            start_time=new_start,
            end_time=new_end,
            teacher_id=new_teacher,
            room=new_room,
            class_id=slot.class_id,
            batch_id=slot.batch_id,
            exclude_slot_id=slot.id,
        )

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(slot, k, v)

    # Notify affected class on cancellation or substitution
    if payload.is_cancelled:
        subj = db.get(Subject, slot.subject_id)
        db.add(
            Notification(
                target_class_id=slot.class_id,
                category="Timetable",
                title=f"Lecture Cancelled: {subj.name if subj else 'Class Lecture'}",
                message=(
                    f"{DAY_NAMES[slot.day_of_week]} {slot.start_time.strftime('%H:%M')} lecture has been cancelled. "
                    f"{payload.cancellation_note or ''}"
                ).strip(),
                created_by_user_id=current_user.id,
            )
        )
    elif payload.substitute_teacher_id:
        sub_t = db.get(Teacher, payload.substitute_teacher_id)
        db.add(
            Notification(
                target_class_id=slot.class_id,
                category="Timetable",
                title="Substitute Faculty Assigned",
                message=(
                    f"{sub_t.full_name if sub_t else 'Substitute teacher'} will conduct the "
                    f"{DAY_NAMES[slot.day_of_week]} {slot.start_time.strftime('%H:%M')} lecture in {slot.room}."
                ),
                created_by_user_id=current_user.id,
            )
        )

    record_audit_log(
        db,
        action="timetable.slot_updated",
        entity_type="timetable",
        entity_id=str(slot.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details=payload.model_dump(exclude_unset=True, mode="json"),
        request=request,
    )
    db.commit()
    return {"id": slot.id, "message": "Timetable updated."}


@router.delete("/{slot_id}")
def delete_timetable_slot(
    slot_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    slot = db.get(Timetable, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Timetable slot not found.")
    db.delete(slot)
    record_audit_log(
        db,
        action="timetable.slot_deleted",
        entity_type="timetable",
        entity_id=str(slot_id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        request=request,
    )
    db.commit()
    return {"message": "Timetable slot removed."}
