from datetime import datetime, timezone
from typing import Iterable, Optional, Set

from fastapi import Cookie, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import ACCESS_COOKIE_NAME, decode_access_token
from app.models.auth import Permission, Role, RolePermission, User, UserPermission, UserSession
from app.models.people import Parent, ParentStudentLink, Student, Teacher, TeacherAssignment

ROLE_SUPER_ADMIN = "super_admin"
ROLE_ADMIN = "admin"
ROLE_TEACHER = "teacher"
ROLE_STUDENT = "student"
ROLE_PARENT = "parent"

ADMIN_ROLES = {ROLE_SUPER_ADMIN, ROLE_ADMIN}


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    access_cookie: Optional[str] = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
) -> User:
    token = access_cookie
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access session.",
        )

    try:
        user_id = int(payload["sub"])
        session_id = int(payload["sid"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed session token.",
        )

    session_obj = db.get(UserSession, session_id)
    now = datetime.now(timezone.utc)
    if (
        not session_obj
        or session_obj.user_id != user_id
        or session_obj.is_revoked
        or session_obj.expires_at < now
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired or been revoked.",
        )

    user = db.execute(
        select(User)
        .options(
            joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
            joinedload(User.user_permissions).joinedload(UserPermission.permission),
        )
        .where(User.id == user_id)
    ).unique().scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is deactivated or unavailable.",
        )

    request.state.user_id = user.id
    request.state.user_role = user.role.name
    request.state.session_id = session_id
    return user


def get_effective_permissions(user: User) -> Set[str]:
    if user.role.name == ROLE_SUPER_ADMIN:
        return {"*"}
    perms: Set[str] = {rp.permission.code for rp in user.role.role_permissions}
    for up in user.user_permissions:
        if up.is_granted:
            perms.add(up.permission.code)
        else:
            perms.discard(up.permission.code)
    return perms


def has_permission(user: User, permission_code: str) -> bool:
    perms = get_effective_permissions(user)
    return "*" in perms or permission_code in perms


def require_roles(*allowed_roles: str):
    allowed = set(allowed_roles)

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.name not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return current_user

    return _checker


def require_permission(permission_code: str):
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if not has_permission(current_user, permission_code):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission_code}",
            )
        return current_user

    return _checker


def get_teacher_for_user(db: Session, user: User) -> Teacher:
    teacher = db.execute(select(Teacher).where(Teacher.user_id == user.id)).scalar_one_or_none()
    if not teacher or not teacher.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher profile not found.")
    return teacher


def get_student_for_user(db: Session, user: User) -> Student:
    student = db.execute(select(Student).where(Student.user_id == user.id)).scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student profile not found.")
    return student


def get_parent_for_user(db: Session, user: User) -> Parent:
    parent = db.execute(select(Parent).where(Parent.user_id == user.id)).scalar_one_or_none()
    if not parent:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Parent profile not found.")
    return parent


def get_parent_linked_student_ids(db: Session, user: User) -> Set[int]:
    parent = get_parent_for_user(db, user)
    rows = db.execute(
        select(ParentStudentLink.student_id).where(ParentStudentLink.parent_id == parent.id)
    ).scalars().all()
    return set(rows)


def get_teacher_assignments(db: Session, teacher_id: int) -> list[TeacherAssignment]:
    return list(
        db.execute(
            select(TeacherAssignment).where(
                TeacherAssignment.teacher_id == teacher_id,
                TeacherAssignment.is_active.is_(True),
            )
        ).scalars().all()
    )


def assert_teacher_scope(
    db: Session,
    user: User,
    *,
    class_id: int,
    batch_id: Optional[int] = None,
    subject_id: Optional[int] = None,
) -> Optional[Teacher]:
    if user.role.name in ADMIN_ROLES:
        return None
    if user.role.name != ROLE_TEACHER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher or Admin access required.")

    teacher = get_teacher_for_user(db, user)
    assignments = get_teacher_assignments(db, teacher.id)
    for asgn in assignments:
        if asgn.class_id != class_id:
            continue
        if batch_id is not None and asgn.batch_id is not None and asgn.batch_id != batch_id:
            continue
        if subject_id is not None and asgn.subject_id != subject_id:
            continue
        return teacher

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not assigned to this class, batch, or subject.",
    )


def assert_student_access(db: Session, user: User, student_id: int) -> Student:
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    role = user.role.name
    if role in ADMIN_ROLES:
        return student
    if role == ROLE_STUDENT:
        if student.user_id != user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access another student's data.")
        return student
    if role == ROLE_PARENT:
        linked_ids = get_parent_linked_student_ids(db, user)
        if student.id not in linked_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student is not linked to your parent account.")
        return student
    if role == ROLE_TEACHER:
        assert_teacher_scope(db, user, class_id=student.class_id, batch_id=student.batch_id)
        return student

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
