from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_TEACHER,
    get_current_user,
    get_teacher_assignments,
    get_teacher_for_user,
    require_roles,
)
from app.core.security import hash_password, validate_password_strength
from app.models.academics import Homework, HomeworkSubmission, Mark, TeacherLeave, Timetable
from app.models.attendance import TeacherAttendance
from app.models.auth import Role, User
from app.models.institute import Batch, SchoolClass, Subject
from app.models.people import Teacher, TeacherAssignment
from app.schemas.academics import TeacherLeaveCreate, TeacherLeaveReview
from app.schemas.people import TeacherCreate, TeacherUpdate

router = APIRouter(prefix="/teachers", tags=["Teachers"])


def _next_employee_code(db: Session) -> str:
    cnt = db.execute(select(func.count(Teacher.id))).scalar_one() + 1
    while True:
        code = f"TCH-{cnt:03d}"
        if not db.execute(select(Teacher.id).where(Teacher.employee_code == code)).scalar_one_or_none():
            return code
        cnt += 1


def _serialize_teacher(db: Session, t: Teacher):
    asgns = get_teacher_assignments(db, t.id)
    assigned_items = []
    for a in asgns:
        sc = db.get(SchoolClass, a.class_id)
        bt = db.get(Batch, a.batch_id) if a.batch_id else None
        sb = db.get(Subject, a.subject_id)
        assigned_items.append(
            {
                "assignment_id": a.id,
                "class_id": a.class_id,
                "class_name": sc.name if sc else "",
                "batch_id": a.batch_id,
                "batch_name": bt.name if bt else "All Batches",
                "subject_id": a.subject_id,
                "subject_name": sb.name if sb else "",
            }
        )
    return {
        "id": t.id,
        "user_id": t.user_id,
        "employee_code": t.employee_code,
        "full_name": t.full_name,
        "email": t.email,
        "phone": t.phone,
        "qualification": t.qualification,
        "experience_years": t.experience_years,
        "specialization": t.specialization,
        "joining_date": str(t.joining_date),
        "employment_status": t.employment_status,
        "photo_file_id": t.photo_file_id,
        "address": t.address,
        "is_active": t.is_active,
        "assignments": assigned_items,
    }


@router.get("")
def list_teachers(
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    if current_user.role.name == ROLE_TEACHER:
        # Teachers only access their own restricted profile
        t = get_teacher_for_user(db, current_user)
        return [_serialize_teacher(db, t)]

    stmt = select(Teacher).order_by(Teacher.full_name)
    if search:
        q = f"%{search.strip()}%"
        stmt = stmt.where(
            Teacher.full_name.ilike(q)
            | Teacher.employee_code.ilike(q)
            | Teacher.specialization.ilike(q)
        )
    teachers = db.execute(stmt).scalars().all()
    return [_serialize_teacher(db, t) for t in teachers]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_teacher(
    payload: TeacherCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    email = payload.email.strip().lower()
    if db.execute(select(User).where(User.email == email)).scalar_one_or_none():
        raise HTTPException(status_code=400, detail="A user with this email already exists.")
    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    role = db.execute(select(Role).where(Role.name == ROLE_TEACHER)).scalar_one()
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        role_id=role.id,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    teacher = Teacher(
        user_id=user.id,
        employee_code=_next_employee_code(db),
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone.strip(),
        qualification=payload.qualification.strip(),
        experience_years=payload.experience_years,
        specialization=payload.specialization.strip(),
        joining_date=payload.joining_date,
        employment_status=payload.employment_status,
        address=payload.address,
        is_active=True,
    )
    db.add(teacher)
    db.flush()
    record_audit_log(
        db,
        action="teacher.created",
        entity_type="teacher",
        entity_id=str(teacher.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"employee_code": teacher.employee_code, "full_name": teacher.full_name},
        request=request,
    )
    db.commit()
    return _serialize_teacher(db, teacher)


@router.patch("/{teacher_id}")
def update_teacher(
    teacher_id: int,
    payload: TeacherUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    teacher = db.get(Teacher, teacher_id)
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(teacher, k, v)
    if "is_active" in updates:
        u = db.get(User, teacher.user_id)
        if u:
            u.is_active = bool(updates["is_active"])
    record_audit_log(
        db,
        action="teacher.updated",
        entity_type="teacher",
        entity_id=str(teacher.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"updated_fields": list(updates.keys())},
        request=request,
    )
    db.commit()
    return _serialize_teacher(db, teacher)


@router.get("/{teacher_id}/performance")
def get_teacher_performance(
    teacher_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    teacher = db.get(Teacher, teacher_id)
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found.")
    if current_user.role.name == ROLE_TEACHER and teacher.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot view another teacher's performance metrics.")

    att_rows = db.execute(
        select(TeacherAttendance).where(TeacherAttendance.teacher_id == teacher.id)
    ).scalars().all()
    present_days = sum(1 for a in att_rows if a.status == "Present")
    gps_verified_days = sum(1 for a in att_rows if a.geofence_verified)

    lectures_weekly = db.execute(
        select(func.count(Timetable.id)).where(
            Timetable.teacher_id == teacher.id, Timetable.is_cancelled.is_(False)
        )
    ).scalar_one()

    hw_rows = db.execute(select(Homework).where(Homework.teacher_id == teacher.id)).scalars().all()
    hw_ids = [h.id for h in hw_rows]
    checked_subs = 0
    total_subs = 0
    if hw_ids:
        subs = db.execute(
            select(HomeworkSubmission).where(HomeworkSubmission.homework_id.in_(hw_ids))
        ).scalars().all()
        total_subs = len(subs)
        checked_subs = sum(1 for s in subs if s.status == "Checked")

    marks_entered = db.execute(
        select(func.count(Mark.id)).where(Mark.entered_by_user_id == teacher.user_id)
    ).scalar_one()

    asgns = get_teacher_assignments(db, teacher.id)
    subj_ids = list({a.subject_id for a in asgns})
    syllabus_progress = []
    if subj_ids:
        for s in db.execute(select(Subject).where(Subject.id.in_(subj_ids))).scalars().all():
            pct = round((s.completed_chapters / s.total_chapters) * 100.0, 1) if s.total_chapters else 0.0
            syllabus_progress.append(
                {
                    "subject_id": s.id,
                    "subject_name": s.name,
                    "completed_chapters": s.completed_chapters,
                    "total_chapters": s.total_chapters,
                    "completion_percent": pct,
                }
            )

    return {
        "teacher_id": teacher.id,
        "teacher_name": teacher.full_name,
        "employee_code": teacher.employee_code,
        "methodology": "Transparent activity indicators based solely on recorded institute logs (no arbitrary rankings).",
        "metrics": {
            "attendance_days_recorded": len(att_rows),
            "present_days": present_days,
            "gps_verified_checkins": gps_verified_days,
            "weekly_scheduled_lectures": lectures_weekly,
            "homework_assigned_count": len(hw_rows),
            "homework_submissions_received": total_subs,
            "homework_submissions_checked": checked_subs,
            "test_marks_entries_submitted": marks_entered,
            "assigned_subjects_count": len(subj_ids),
        },
        "syllabus_progress": syllabus_progress,
    }


@router.get("/leaves/list")
def list_teacher_leaves(
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    stmt = select(TeacherLeave).order_by(desc(TeacherLeave.created_at))
    if current_user.role.name == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        stmt = stmt.where(TeacherLeave.teacher_id == t.id)
    if status_filter:
        stmt = stmt.where(TeacherLeave.status == status_filter)
    rows = db.execute(stmt).scalars().all()
    teachers_map = {t.id: t.full_name for t in db.execute(select(Teacher)).scalars().all()}
    return [
        {
            "id": r.id,
            "teacher_id": r.teacher_id,
            "teacher_name": teachers_map.get(r.teacher_id, ""),
            "start_date": str(r.start_date),
            "end_date": str(r.end_date),
            "reason": r.reason,
            "status": r.status,
            "review_remarks": r.review_remarks,
            "substitute_teacher_id": r.substitute_teacher_id,
            "substitute_teacher_name": teachers_map.get(r.substitute_teacher_id) if r.substitute_teacher_id else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/leaves", status_code=status.HTTP_201_CREATED)
def request_leave(
    payload: TeacherLeaveCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_TEACHER)),
):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot be earlier than start date.")
    teacher = get_teacher_for_user(db, current_user)
    leave = TeacherLeave(
        teacher_id=teacher.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason=payload.reason.strip(),
        status="Pending",
    )
    db.add(leave)
    db.flush()
    record_audit_log(
        db,
        action="teacher.leave_requested",
        entity_type="teacher_leave",
        entity_id=str(leave.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"start_date": str(leave.start_date), "end_date": str(leave.end_date)},
        request=request,
    )
    db.commit()
    return {"id": leave.id, "status": leave.status, "message": "Leave request submitted."}


@router.patch("/leaves/{leave_id}/review")
def review_leave(
    leave_id: int,
    payload: TeacherLeaveReview,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    leave = db.get(TeacherLeave, leave_id)
    if not leave:
        raise HTTPException(status_code=404, detail="Leave request not found.")
    leave.status = payload.status
    leave.review_remarks = payload.review_remarks
    leave.substitute_teacher_id = payload.substitute_teacher_id
    leave.reviewed_by_user_id = current_user.id

    record_audit_log(
        db,
        action="teacher.leave_reviewed",
        entity_type="teacher_leave",
        entity_id=str(leave.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"status": leave.status, "substitute_teacher_id": leave.substitute_teacher_id},
        request=request,
    )
    db.commit()
    return {"id": leave.id, "status": leave.status, "message": f"Leave {leave.status.lower()}."}
