from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_PARENT,
    get_parent_for_user,
    require_roles,
)
from app.core.security import hash_password, validate_password_strength
from app.models.auth import Role, User
from app.models.institute import Batch, SchoolClass
from app.models.people import Parent, ParentStudentLink, Student
from app.schemas.people import ParentCreate, ParentLinkRequest

router = APIRouter(prefix="/parents", tags=["Parents"])


def _serialize_parent(db: Session, p: Parent):
    links = db.execute(
        select(ParentStudentLink).where(ParentStudentLink.parent_id == p.id)
    ).scalars().all()
    children = []
    for lnk in links:
        st = db.get(Student, lnk.student_id)
        if not st:
            continue
        sc = db.get(SchoolClass, st.class_id)
        bt = db.get(Batch, st.batch_id) if st.batch_id else None
        children.append(
            {
                "student_id": st.id,
                "student_code": st.student_code,
                "full_name": st.full_name,
                "class_id": st.class_id,
                "class_name": sc.name if sc else "",
                "batch_name": bt.name if bt else "",
                "board": st.board,
                "relationship_type": lnk.relationship_type,
                "is_primary": lnk.is_primary,
                "photo_file_id": st.photo_file_id,
            }
        )
    return {
        "id": p.id,
        "user_id": p.user_id,
        "full_name": p.full_name,
        "email": p.email,
        "phone": p.phone,
        "occupation": p.occupation,
        "address": p.address,
        "is_active": p.is_active,
        "children": children,
    }


@router.get("/my-children")
def get_my_children(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_PARENT)),
):
    parent = get_parent_for_user(db, current_user)
    return _serialize_parent(db, parent)["children"]


@router.get("")
def list_parents(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    parents = db.execute(select(Parent).order_by(Parent.full_name)).scalars().all()
    return [_serialize_parent(db, p) for p in parents]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_parent(
    payload: ParentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    email = payload.email.strip().lower()
    if db.execute(select(User).where(User.email == email)).scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email is already registered.")
    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    role = db.execute(select(Role).where(Role.name == ROLE_PARENT)).scalar_one()
    u = User(
        email=email,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        role_id=role.id,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(u)
    db.flush()

    parent = Parent(
        user_id=u.id,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        email=email,
        occupation=payload.occupation,
        address=payload.address,
        is_active=True,
    )
    db.add(parent)
    db.flush()

    for sid in payload.student_ids:
        if db.get(Student, sid):
            db.add(
                ParentStudentLink(
                    parent_id=parent.id,
                    student_id=sid,
                    relationship_type=payload.relationship_type,
                    is_primary=True,
                )
            )

    record_audit_log(
        db,
        action="parent.created",
        entity_type="parent",
        entity_id=str(parent.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"email": email, "linked_students": payload.student_ids},
        request=request,
    )
    db.commit()
    return _serialize_parent(db, parent)


@router.post("/{parent_id}/link-student", status_code=status.HTTP_201_CREATED)
def link_student_to_parent(
    parent_id: int,
    payload: ParentLinkRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    if not db.get(Parent, parent_id):
        raise HTTPException(status_code=404, detail="Parent not found.")
    if not db.get(Student, payload.student_id):
        raise HTTPException(status_code=404, detail="Student not found.")

    dup = db.execute(
        select(ParentStudentLink).where(
            ParentStudentLink.parent_id == parent_id,
            ParentStudentLink.student_id == payload.student_id,
        )
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(status_code=400, detail="Student is already linked to this parent.")

    db.add(
        ParentStudentLink(
            parent_id=parent_id,
            student_id=payload.student_id,
            relationship_type=payload.relationship_type,
            is_primary=payload.is_primary,
        )
    )
    record_audit_log(
        db,
        action="parent.student_linked",
        entity_type="parent_student_link",
        entity_id=f"{parent_id}:{payload.student_id}",
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        request=request,
    )
    db.commit()
    return {"message": "Student linked to parent successfully."}


@router.delete("/{parent_id}/unlink-student/{student_id}")
def unlink_student_from_parent(
    parent_id: int,
    student_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    lnk = db.execute(
        select(ParentStudentLink).where(
            ParentStudentLink.parent_id == parent_id,
            ParentStudentLink.student_id == student_id,
        )
    ).scalar_one_or_none()
    if not lnk:
        raise HTTPException(status_code=404, detail="Link not found.")
    db.delete(lnk)
    record_audit_log(
        db,
        action="parent.student_unlinked",
        entity_type="parent_student_link",
        entity_id=f"{parent_id}:{student_id}",
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        request=request,
    )
    db.commit()
    return {"message": "Student unlinked from parent."}
