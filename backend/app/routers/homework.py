from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_PARENT,
    ROLE_STUDENT,
    ROLE_TEACHER,
    assert_teacher_scope,
    get_current_user,
    get_parent_linked_student_ids,
    get_student_for_user,
    get_teacher_assignments,
    get_teacher_for_user,
    require_roles,
)
from app.models.academics import Homework, HomeworkSubmission, StudyMaterial
from app.models.auth import User
from app.models.engagement import Notification
from app.models.institute import SchoolClass, Subject
from app.models.people import Student, Teacher
from app.schemas.academics import (
    HomeworkCreate,
    HomeworkReviewRequest,
    HomeworkSubmissionRequest,
    StudyMaterialCreate,
)

router = APIRouter(prefix="/homework", tags=["Homework & Study Materials"])


@router.get("")
def list_homework(
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    student_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Homework).order_by(desc(Homework.due_date), desc(Homework.created_at))
    role = current_user.role.name
    student_ctx_id: Optional[int] = None

    if role == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        cids = {a.class_id for a in get_teacher_assignments(db, t.id)}
        stmt = stmt.where(Homework.class_id.in_(cids)) if cids else stmt.where(Homework.id == -1)
    elif role == ROLE_STUDENT:
        st = get_student_for_user(db, current_user)
        student_ctx_id = st.id
        stmt = stmt.where(Homework.class_id == st.class_id)
        if st.batch_id:
            stmt = stmt.where((Homework.batch_id.is_(None)) | (Homework.batch_id == st.batch_id))
    elif role == ROLE_PARENT:
        linked = get_parent_linked_student_ids(db, current_user)
        if not linked:
            return []
        if student_id:
            if student_id not in linked:
                raise HTTPException(status_code=403, detail="Not linked to this student.")
            st = db.get(Student, student_id)
            student_ctx_id = st.id
            stmt = stmt.where(Homework.class_id == st.class_id)
        else:
            sts = db.execute(select(Student).where(Student.id.in_(linked))).scalars().all()
            cids = {s.class_id for s in sts}
            stmt = stmt.where(Homework.class_id.in_(cids))

    if class_id:
        stmt = stmt.where(Homework.class_id == class_id)
    if subject_id:
        stmt = stmt.where(Homework.subject_id == subject_id)

    rows = db.execute(stmt).scalars().all()
    classes = {c.id: c.name for c in db.execute(select(SchoolClass)).scalars().all()}
    subjects = {s.id: s.name for s in db.execute(select(Subject)).scalars().all()}
    teachers = {t.id: t.full_name for t in db.execute(select(Teacher)).scalars().all()}

    out = []
    for hw in rows:
        subs = db.execute(
            select(HomeworkSubmission).where(HomeworkSubmission.homework_id == hw.id)
        ).scalars().all()
        my_sub = None
        if student_ctx_id:
            s = next((x for x in subs if x.student_id == student_ctx_id), None)
            if s:
                my_sub = {
                    "id": s.id,
                    "status": s.status,
                    "submission_text": s.submission_text,
                    "attachment_file_id": s.attachment_file_id,
                    "submitted_at": s.submitted_at.isoformat() if s.submitted_at else None,
                    "teacher_feedback": s.teacher_feedback,
                }
        out.append(
            {
                "id": hw.id,
                "title": hw.title,
                "description": hw.description,
                "chapter_name": hw.chapter_name,
                "class_id": hw.class_id,
                "class_name": classes.get(hw.class_id, ""),
                "batch_id": hw.batch_id,
                "subject_id": hw.subject_id,
                "subject_name": subjects.get(hw.subject_id, ""),
                "teacher_id": hw.teacher_id,
                "teacher_name": teachers.get(hw.teacher_id, "Administration") if hw.teacher_id else "Administration",
                "due_date": str(hw.due_date),
                "allow_submission": hw.allow_submission,
                "attachment_file_id": hw.attachment_file_id,
                "is_important_questions": hw.is_important_questions,
                "submissions_count": len(subs),
                "checked_count": sum(1 for x in subs if x.status == "Checked"),
                "my_submission": my_sub,
            }
        )
    return out


@router.post("", status_code=status.HTTP_201_CREATED)
def create_homework(
    payload: HomeworkCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    teacher = assert_teacher_scope(
        db,
        current_user,
        class_id=payload.class_id,
        batch_id=payload.batch_id,
        subject_id=payload.subject_id,
    )
    hw = Homework(
        title=payload.title.strip(),
        description=payload.description.strip(),
        chapter_name=payload.chapter_name,
        class_id=payload.class_id,
        batch_id=payload.batch_id,
        subject_id=payload.subject_id,
        teacher_id=teacher.id if teacher else None,
        due_date=payload.due_date,
        allow_submission=payload.allow_submission,
        attachment_file_id=payload.attachment_file_id,
        is_important_questions=payload.is_important_questions,
    )
    db.add(hw)
    db.flush()

    subj = db.get(Subject, payload.subject_id)
    db.add(
        Notification(
            target_class_id=payload.class_id,
            category="Homework",
            title=f"New Homework: {hw.title}",
            message=f"{subj.name if subj else 'Subject'} assignment due on {hw.due_date.strftime('%d %b %Y')}.",
            created_by_user_id=current_user.id,
        )
    )
    record_audit_log(
        db,
        action="homework.created",
        entity_type="homework",
        entity_id=str(hw.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"title": hw.title, "class_id": hw.class_id},
        request=request,
    )
    db.commit()
    return {"id": hw.id, "message": "Homework assigned successfully."}


@router.post("/{homework_id}/submit")
def submit_homework(
    homework_id: int,
    payload: HomeworkSubmissionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_STUDENT)),
):
    hw = db.get(Homework, homework_id)
    if not hw:
        raise HTTPException(status_code=404, detail="Homework not found.")
    student = get_student_for_user(db, current_user)
    if hw.class_id != student.class_id or (hw.batch_id and hw.batch_id != student.batch_id):
        raise HTTPException(status_code=403, detail="This homework is not assigned to your class/batch.")
    if not hw.allow_submission:
        raise HTTPException(status_code=400, detail="Online submission is disabled for this assignment.")

    now = datetime.now(timezone.utc)
    existing = db.execute(
        select(HomeworkSubmission).where(
            HomeworkSubmission.homework_id == hw.id,
            HomeworkSubmission.student_id == student.id,
        )
    ).scalar_one_or_none()

    sub_status = "Late" if now.date() > hw.due_date else "Submitted"
    if existing:
        existing.submission_text = payload.submission_text
        existing.attachment_file_id = payload.attachment_file_id or existing.attachment_file_id
        existing.submitted_at = now
        existing.status = sub_status
    else:
        existing = HomeworkSubmission(
            homework_id=hw.id,
            student_id=student.id,
            status=sub_status,
            submission_text=payload.submission_text,
            attachment_file_id=payload.attachment_file_id,
            submitted_at=now,
        )
        db.add(existing)
    db.commit()
    return {"id": existing.id, "status": existing.status, "message": "Homework submitted."}


@router.get("/{homework_id}/submissions")
def list_homework_submissions(
    homework_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    hw = db.get(Homework, homework_id)
    if not hw:
        raise HTTPException(status_code=404, detail="Homework not found.")
    assert_teacher_scope(db, current_user, class_id=hw.class_id, batch_id=hw.batch_id, subject_id=hw.subject_id)

    students = db.execute(
        select(Student).where(Student.class_id == hw.class_id, Student.is_active.is_(True))
    ).scalars().all()
    subs_map = {
        s.student_id: s
        for s in db.execute(
            select(HomeworkSubmission).where(HomeworkSubmission.homework_id == hw.id)
        ).scalars().all()
    }
    return [
        {
            "submission_id": subs_map[st.id].id if st.id in subs_map else None,
            "student_id": st.id,
            "student_code": st.student_code,
            "student_name": st.full_name,
            "status": subs_map[st.id].status if st.id in subs_map else "Pending",
            "submission_text": subs_map[st.id].submission_text if st.id in subs_map else None,
            "attachment_file_id": subs_map[st.id].attachment_file_id if st.id in subs_map else None,
            "submitted_at": (
                subs_map[st.id].submitted_at.isoformat()
                if (st.id in subs_map and subs_map[st.id].submitted_at)
                else None
            ),
            "teacher_feedback": subs_map[st.id].teacher_feedback if st.id in subs_map else None,
        }
        for st in students
    ]


@router.patch("/submissions/{submission_id}/review")
def review_homework_submission(
    submission_id: int,
    payload: HomeworkReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    sub = db.get(HomeworkSubmission, submission_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    hw = db.get(Homework, sub.homework_id)
    assert_teacher_scope(db, current_user, class_id=hw.class_id, subject_id=hw.subject_id)
    sub.status = payload.status
    sub.teacher_feedback = payload.teacher_feedback
    db.commit()
    return {"message": "Submission reviewed.", "status": sub.status}


@router.get("/materials")
def list_study_materials(
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(StudyMaterial).order_by(desc(StudyMaterial.created_at))
    role = current_user.role.name

    if role == ROLE_STUDENT:
        st = get_student_for_user(db, current_user)
        stmt = stmt.where(StudyMaterial.class_id == st.class_id)
    elif role == ROLE_PARENT:
        linked = get_parent_linked_student_ids(db, current_user)
        if not linked:
            return []
        sts = db.execute(select(Student).where(Student.id.in_(linked))).scalars().all()
        stmt = stmt.where(StudyMaterial.class_id.in_({s.class_id for s in sts}))
    elif role == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        cids = {a.class_id for a in get_teacher_assignments(db, t.id)}
        stmt = stmt.where(StudyMaterial.class_id.in_(cids)) if cids else stmt.where(StudyMaterial.id == -1)

    if class_id:
        stmt = stmt.where(StudyMaterial.class_id == class_id)
    if subject_id:
        stmt = stmt.where(StudyMaterial.subject_id == subject_id)
    if category:
        stmt = stmt.where(StudyMaterial.category == category)

    rows = db.execute(stmt).scalars().all()
    classes = {c.id: c.name for c in db.execute(select(SchoolClass)).scalars().all()}
    subjects = {s.id: s.name for s in db.execute(select(Subject)).scalars().all()}
    return [
        {
            "id": r.id,
            "title": r.title,
            "category": r.category,
            "chapter_name": r.chapter_name,
            "description": r.description,
            "class_id": r.class_id,
            "class_name": classes.get(r.class_id, ""),
            "subject_id": r.subject_id,
            "subject_name": subjects.get(r.subject_id, ""),
            "file_id": r.file_id,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/materials", status_code=status.HTTP_201_CREATED)
def create_study_material(
    payload: StudyMaterialCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    assert_teacher_scope(
        db, current_user, class_id=payload.class_id, batch_id=payload.batch_id, subject_id=payload.subject_id
    )
    mat = StudyMaterial(
        title=payload.title.strip(),
        category=payload.category,
        chapter_name=payload.chapter_name,
        description=payload.description,
        class_id=payload.class_id,
        batch_id=payload.batch_id,
        subject_id=payload.subject_id,
        uploaded_by_user_id=current_user.id,
        file_id=payload.file_id,
    )
    db.add(mat)
    db.flush()
    record_audit_log(
        db,
        action="study_material.uploaded",
        entity_type="study_material",
        entity_id=str(mat.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"title": mat.title, "category": mat.category},
        request=request,
    )
    db.commit()
    return {"id": mat.id, "message": "Study material published."}
