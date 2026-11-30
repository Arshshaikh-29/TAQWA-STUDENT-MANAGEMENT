from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_SUPER_ADMIN,
    get_current_user,
    get_effective_permissions,
    require_roles,
)
from app.core.security import hash_password, validate_password_strength
from app.models.auth import Permission, Role, RolePermission, User, UserPermission, UserSession
from app.models.engagement import AuditLog
from app.models.institute import InstituteSettings
from app.schemas.auth import (
    AdminResetPasswordRequest,
    UpdateUserPermissionsRequest,
    UserCreateRequest,
    UserListItem,
    UserUpdateRequest,
)
from app.schemas.institute import InstituteSettingsResponse, InstituteSettingsUpdate

router = APIRouter(prefix="/admin", tags=["Admin & Governance"])


def _get_or_init_settings(db: Session) -> InstituteSettings:
    inst = db.execute(select(InstituteSettings).limit(1)).scalar_one_or_none()
    if not inst:
        inst = InstituteSettings()
        db.add(inst)
        db.commit()
        db.refresh(inst)
    return inst


@router.get("/institute/public")
def get_public_institute_info(db: Session = Depends(get_db)):
    inst = _get_or_init_settings(db)
    return {
        "institute_name": inst.institute_name,
        "tagline": inst.tagline,
        "address": inst.address,
        "contact_phone": inst.contact_phone,
        "supported_boards": inst.supported_boards,
    }


@router.get("/institute/settings", response_model=InstituteSettingsResponse)
def get_institute_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    return _get_or_init_settings(db)


@router.put("/institute/settings", response_model=InstituteSettingsResponse)
def update_institute_settings(
    payload: InstituteSettingsUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    inst = _get_or_init_settings(db)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(inst, k, v)
    record_audit_log(
        db,
        action="institute.settings_updated",
        entity_type="institute_settings",
        entity_id=str(inst.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"updated_fields": list(updates.keys())},
        request=request,
    )
    db.commit()
    db.refresh(inst)
    return inst


@router.get("/users", response_model=List[UserListItem])
def list_users(
    role: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    stmt = (
        select(User)
        .options(
            joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
            joinedload(User.user_permissions).joinedload(UserPermission.permission),
        )
        .order_by(desc(User.created_at))
    )
    users = db.execute(stmt).unique().scalars().all()
    out = []
    for u in users:
        if role and u.role.name != role:
            continue
        if search:
            q = search.lower()
            if q not in u.full_name.lower() and q not in u.email.lower():
                continue
        out.append(
            UserListItem(
                id=u.id,
                email=u.email,
                full_name=u.full_name,
                phone=u.phone,
                role=u.role.name,
                is_active=u.is_active,
                last_login_at=u.last_login_at,
                created_at=u.created_at,
                permissions=sorted(get_effective_permissions(u)),
            )
        )
    return out


@router.post("/users", response_model=UserListItem, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    if payload.role_name == ROLE_SUPER_ADMIN and current_user.role.name != ROLE_SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Super Admin can create another Super Admin account.",
        )

    email = payload.email.strip().lower()
    if db.execute(select(User).where(User.email == email)).scalar_one_or_none():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    role = db.execute(select(Role).where(Role.name == payload.role_name)).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role specified.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        role_id=role.id,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        action="admin.user_created",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"email": user.email, "role": role.name},
        request=request,
    )
    db.commit()
    db.refresh(user)
    return UserListItem(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=role.name,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        permissions=[],
    )


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    target = db.execute(
        select(User).options(joinedload(User.role)).where(User.id == user_id)
    ).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    if target.role.name == ROLE_SUPER_ADMIN and current_user.role.name != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Cannot modify a Super Admin account.")

    if payload.role_name == ROLE_SUPER_ADMIN and current_user.role.name != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Privilege escalation blocked.")

    changes = {}
    if payload.email is not None:
        new_email = payload.email.strip().lower()
        if new_email != target.email:
            dup_email = db.execute(select(User).where(User.email == new_email)).scalar_one_or_none()
            if dup_email:
                raise HTTPException(status_code=400, detail="Email address is already in use.")
            target.email = new_email
            target.google_sub = None  # Re-bind Google identity when Gmail changes
            changes["email"] = new_email
    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()
        changes["full_name"] = target.full_name
    if payload.phone is not None:
        target.phone = payload.phone
        changes["phone"] = payload.phone
    if payload.role_name is not None:
        new_role = db.execute(select(Role).where(Role.name == payload.role_name)).scalar_one_or_none()
        if not new_role:
            raise HTTPException(status_code=400, detail="Role not found.")
        target.role_id = new_role.id
        changes["role"] = payload.role_name
    if payload.is_active is not None:
        if target.id == current_user.id and not payload.is_active:
            raise HTTPException(status_code=400, detail="You cannot deactivate your own active session.")
        target.is_active = payload.is_active
        changes["is_active"] = payload.is_active
        if not payload.is_active:
            # Immediately revoke all sessions for deactivated user
            now = datetime.now(timezone.utc)
            sessions = db.execute(
                select(UserSession).where(
                    UserSession.user_id == target.id,
                    UserSession.is_revoked.is_(False),
                )
            ).scalars().all()
            for s in sessions:
                s.is_revoked = True
                s.revoked_at = now
            changes["sessions_revoked"] = len(sessions)

    record_audit_log(
        db,
        action="admin.user_updated",
        entity_type="user",
        entity_id=str(target.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details=changes,
        request=request,
    )
    db.commit()
    return {"message": "User updated successfully.", "user_id": target.id, "is_active": target.is_active}


@router.post("/users/{user_id}/reset-password")
def admin_reset_password(
    user_id: int,
    payload: AdminResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    target = db.execute(
        select(User).options(joinedload(User.role)).where(User.id == user_id)
    ).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.role.name == ROLE_SUPER_ADMIN and current_user.role.name != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Only Super Admin can reset Super Admin passwords.")

    try:
        validate_password_strength(payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    target.password_hash = hash_password(payload.new_password)
    target.must_change_password = payload.must_change_password
    target.failed_login_count = 0
    target.locked_until = None

    now = datetime.now(timezone.utc)
    sessions = db.execute(
        select(UserSession).where(UserSession.user_id == target.id, UserSession.is_revoked.is_(False))
    ).scalars().all()
    for s in sessions:
        s.is_revoked = True
        s.revoked_at = now

    record_audit_log(
        db,
        action="admin.password_reset",
        entity_type="user",
        entity_id=str(target.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"sessions_revoked": len(sessions)},
        request=request,
    )
    db.commit()
    return {"message": "Password reset and active sessions revoked."}


@router.get("/permissions")
def list_permissions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    perms = db.execute(select(Permission).order_by(Permission.module, Permission.code)).scalars().all()
    return [
        {"id": p.id, "code": p.code, "module": p.module, "description": p.description}
        for p in perms
    ]


@router.put("/users/{user_id}/permissions")
def update_coadmin_permissions(
    user_id: int,
    payload: UpdateUserPermissionsRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    perm_map = {
        p.code: p.id for p in db.execute(select(Permission)).scalars().all()
    }
    # Clear and rewrite overrides
    existing = db.execute(
        select(UserPermission).where(UserPermission.user_id == user_id)
    ).scalars().all()
    for e in existing:
        db.delete(e)
    db.flush()

    applied = []
    for item in payload.overrides:
        pid = perm_map.get(item.permission_code)
        if not pid:
            raise HTTPException(status_code=400, detail=f"Unknown permission code: {item.permission_code}")
        db.add(UserPermission(user_id=user_id, permission_id=pid, is_granted=item.is_granted))
        applied.append({"code": item.permission_code, "granted": item.is_granted})

    record_audit_log(
        db,
        action="admin.permissions_updated",
        entity_type="user",
        entity_id=str(user_id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"overrides": applied},
        request=request,
    )
    db.commit()
    return {"message": "Co-admin permissions updated.", "overrides": applied}


@router.get("/audit-logs")
def list_audit_logs(
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    stmt = select(AuditLog).order_by(desc(AuditLog.created_at))
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    rows = db.execute(stmt.offset(offset).limit(limit)).scalars().all()
    user_ids = {r.actor_user_id for r in rows if r.actor_user_id}
    users_by_id = {}
    if user_ids:
        for u in db.execute(select(User).where(User.id.in_(user_ids))).scalars().all():
            users_by_id[u.id] = u.full_name

    return [
        {
            "id": r.id,
            "actor_user_id": r.actor_user_id,
            "actor_name": users_by_id.get(r.actor_user_id, "System / Anonymous"),
            "actor_role": r.actor_role,
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "status": r.status,
            "ip_address": r.ip_address,
            "details": r.details,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
