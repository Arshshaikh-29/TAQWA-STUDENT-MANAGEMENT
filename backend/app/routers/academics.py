from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_TEACHER,
    assert_teacher_scope,
    get_current_user,
    get_teacher_assignments,
    get_teacher_for_user,
    require_roles,
)
from app.models.auth import User
from app.models.institute import AcademicYear, Batch, SchoolClass, Subject
from app.models.people import Teacher, TeacherAssignment
from app.schemas.institute import (
    AcademicYearCreate,
    AcademicYearResponse,
    BatchCreate,
    BatchResponse,
    SchoolClassCreate,
    SchoolClassResponse,
    SubjectChapterUpdate,
    SubjectCreate,
    SubjectResponse,
)
from app.schemas.people import TeacherAssignmentCreate

router = APIRouter(prefix="/academics", tags=["Academics Structure"])


@router.get("/academic-years", response_model=List[AcademicYearResponse])
def list_academic_years(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list(db.execute(select(AcademicYear).order_by(AcademicYear.start_date.desc())).scalars().all())


@router.post("/academic-years", response_model=AcademicYearResponse, status_code=status.HTTP_201_CREATED)
def create_academic_year(
    payload: AcademicYearCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    if payload.end_date <= payload.start_date:
        raise HTTPException(status_code=400, detail="End date must be after start date.")
    if payload.is_current:
        for yr in db.execute(select(AcademicYear).where(AcademicYear.is_current.is_(True))).scalars().all():
            yr.is_current = False
    obj = AcademicYear(**payload.model_dump())
    db.add(obj)
    db.flush()
    record_audit_log(
        db,
        action="academics.year_created",
        entity_type="academic_year",
        entity_id=str(obj.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"name": obj.name},
        request=request,
    )
    db.commit()
    db.refresh(obj)
    return obj


@router.get("/classes", response_model=List[SchoolClassResponse])
def list_classes(
    board: Optional[str] = None,
    standard: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(SchoolClass).where(SchoolClass.is_active.is_(True)).order_by(
        SchoolClass.standard, SchoolClass.board, SchoolClass.division
    )
    if current_user.role.name == ROLE_TEACHER:
        teacher = get_teacher_for_user(db, current_user)
        assigned_class_ids = {a.class_id for a in get_teacher_assignments(db, teacher.id)}
        if not assigned_class_ids:
            return []
        stmt = stmt.where(SchoolClass.id.in_(assigned_class_ids))
    if board:
        stmt = stmt.where(SchoolClass.board == board)
    if standard:
        stmt = stmt.where(SchoolClass.standard == standard)
    return list(db.execute(stmt).scalars().all())


@router.post("/classes", response_model=SchoolClassResponse, status_code=status.HTTP_201_CREATED)
def create_class(
    payload: SchoolClassCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    board_short = (
        "MSB" if "maharashtra" in payload.board.lower() else payload.board.upper()
    )
    name = payload.name or f"Std {payload.standard} ({board_short}) - Div {payload.division}"
    dup = db.execute(
        select(SchoolClass).where(
            SchoolClass.standard == payload.standard,
            SchoolClass.board == payload.board,
            SchoolClass.division == payload.division,
        )
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(status_code=400, detail="Class with same standard, board, and division already exists.")

    obj = SchoolClass(
        name=name,
        standard=payload.standard,
        board=payload.board,
        division=payload.division,
    )
    db.add(obj)
    db.flush()
    record_audit_log(
        db,
        action="academics.class_created",
        entity_type="class",
        entity_id=str(obj.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"name": obj.name},
        request=request,
    )
    db.commit()
    db.refresh(obj)
    return obj


@router.get("/batches", response_model=List[BatchResponse])
def list_batches(
    class_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Batch).where(Batch.is_active.is_(True)).order_by(Batch.class_id, Batch.name)
    if class_id:
        stmt = stmt.where(Batch.class_id == class_id)
    if current_user.role.name == ROLE_TEACHER:
        teacher = get_teacher_for_user(db, current_user)
        asgns = get_teacher_assignments(db, teacher.id)
        allowed_classes = {a.class_id for a in asgns}
        stmt = stmt.where(Batch.class_id.in_(allowed_classes)) if allowed_classes else stmt.where(Batch.id == -1)
    return list(db.execute(stmt).scalars().all())


@router.post("/batches", response_model=BatchResponse, status_code=status.HTTP_201_CREATED)
def create_batch(
    payload: BatchCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    if not db.get(SchoolClass, payload.class_id):
        raise HTTPException(status_code=404, detail="Class not found.")
    dup = db.execute(
        select(Batch).where(Batch.class_id == payload.class_id, Batch.name == payload.name)
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(status_code=400, detail="Batch name already exists in this class.")
    obj = Batch(**payload.model_dump())
    db.add(obj)
    db.flush()
    record_audit_log(
        db,
        action="academics.batch_created",
        entity_type="batch",
        entity_id=str(obj.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"name": obj.name, "class_id": obj.class_id},
        request=request,
    )
    db.commit()
    db.refresh(obj)
    return obj


@router.get("/subjects", response_model=List[SubjectResponse])
def list_subjects(
    class_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Subject).where(Subject.is_active.is_(True)).order_by(Subject.class_id, Subject.name)
    if class_id:
        stmt = stmt.where(Subject.class_id == class_id)
    if current_user.role.name == ROLE_TEACHER:
        teacher = get_teacher_for_user(db, current_user)
        subj_ids = {a.subject_id for a in get_teacher_assignments(db, teacher.id)}
        stmt = stmt.where(Subject.id.in_(subj_ids)) if subj_ids else stmt.where(Subject.id == -1)
    return list(db.execute(stmt).scalars().all())


@router.post("/subjects", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    if not db.get(SchoolClass, payload.class_id):
        raise HTTPException(status_code=404, detail="Class not found.")
    dup = db.execute(
        select(Subject).where(Subject.class_id == payload.class_id, Subject.name == payload.name)
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(status_code=400, detail="Subject already exists for this class.")
    obj = Subject(**payload.model_dump())
    db.add(obj)
    db.flush()
    record_audit_log(
        db,
        action="academics.subject_created",
        entity_type="subject",
        entity_id=str(obj.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"name": obj.name, "class_id": obj.class_id},
        request=request,
    )
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/subjects/{subject_id}/chapters", response_model=SubjectResponse)
def update_subject_chapters(
    subject_id: int,
    payload: SubjectChapterUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    subj = db.get(Subject, subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found.")
    assert_teacher_scope(db, current_user, class_id=subj.class_id, subject_id=subj.id)

    if payload.total_chapters is not None:
        subj.total_chapters = payload.total_chapters
    if payload.completed_chapters > subj.total_chapters:
        raise HTTPException(status_code=400, detail="Completed chapters cannot exceed total chapters.")
    subj.completed_chapters = payload.completed_chapters

    record_audit_log(
        db,
        action="academics.chapters_updated",
        entity_type="subject",
        entity_id=str(subj.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"completed": subj.completed_chapters, "total": subj.total_chapters},
        request=request,
    )
    db.commit()
    db.refresh(subj)
    return subj


@router.get("/assignments")
def list_teacher_assignments(
    teacher_id: Optional[int] = None,
    class_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    stmt = select(TeacherAssignment).where(TeacherAssignment.is_active.is_(True))
    if current_user.role.name == ROLE_TEACHER:
        teacher = get_teacher_for_user(db, current_user)
        stmt = stmt.where(TeacherAssignment.teacher_id == teacher.id)
    elif teacher_id:
        stmt = stmt.where(TeacherAssignment.teacher_id == teacher_id)
    if class_id:
        stmt = stmt.where(TeacherAssignment.class_id == class_id)

    rows = db.execute(stmt).scalars().all()
    out = []
    for r in rows:
        t = db.get(Teacher, r.teacher_id)
        c = db.get(SchoolClass, r.class_id)
        b = db.get(Batch, r.batch_id) if r.batch_id else None
        s = db.get(Subject, r.subject_id)
        out.append(
            {
                "id": r.id,
                "teacher_id": r.teacher_id,
                "teacher_name": t.full_name if t else "",
                "class_id": r.class_id,
                "class_name": c.name if c else "",
                "batch_id": r.batch_id,
                "batch_name": b.name if b else "All Batches",
                "subject_id": r.subject_id,
                "subject_name": s.name if s else "",
                "academic_year_id": r.academic_year_id,
            }
        )
    return out


@router.post("/assignments", status_code=status.HTTP_201_CREATED)
def create_teacher_assignment(
    payload: TeacherAssignmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    if not db.get(Teacher, payload.teacher_id):
        raise HTTPException(status_code=404, detail="Teacher not found.")
    subj = db.get(Subject, payload.subject_id)
    if not subj or subj.class_id != payload.class_id:
        raise HTTPException(status_code=400, detail="Subject does not belong to the specified class.")
    dup = db.execute(
        select(TeacherAssignment).where(
            TeacherAssignment.teacher_id == payload.teacher_id,
            TeacherAssignment.class_id == payload.class_id,
            TeacherAssignment.batch_id == payload.batch_id,
            TeacherAssignment.subject_id == payload.subject_id,
            TeacherAssignment.academic_year_id == payload.academic_year_id,
        )
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(status_code=400, detail="This teacher assignment already exists.")

    obj = TeacherAssignment(**payload.model_dump())
    db.add(obj)
    db.flush()
    record_audit_log(
        db,
        action="academics.teacher_assigned",
        entity_type="teacher_assignment",
        entity_id=str(obj.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details=payload.model_dump(),
        request=request,
    )
    db.commit()
    return {"id": obj.id, "message": "Teacher assigned successfully."}


@router.delete("/assignments/{assignment_id}")
def delete_teacher_assignment(
    assignment_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    obj = db.get(TeacherAssignment, assignment_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    db.delete(obj)
    record_audit_log(
        db,
        action="academics.assignment_removed",
        entity_type="teacher_assignment",
        entity_id=str(assignment_id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        request=request,
    )
    db.commit()
    return {"message": "Assignment removed."}
