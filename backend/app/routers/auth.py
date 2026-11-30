from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import get_client_ip, record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import (
    get_current_user,
    get_effective_permissions,
)
from app.core.security import (
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    create_access_token,
    generate_csrf_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    needs_rehash,
    set_auth_cookies,
    validate_password_strength,
    verify_password,
)
from app.models.auth import LoginAttempt, Role, RolePermission, User, UserPermission, UserSession
from app.models.people import Parent, Student, Teacher
from app.schemas.auth import (
    ChangePasswordRequest,
    GoogleLoginRequest,
    LoginRequest,
    UserMeResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


def verify_google_id_token(credential: str, client_id: str) -> Dict[str, Any]:
    """Verifies a Google Identity Services ID token cryptographically via Google certs."""
    return google_id_token.verify_oauth2_token(
        credential,
        google_requests.Request(),
        client_id,
    )


def _build_user_me(db: Session, user: User) -> UserMeResponse:
    teacher_id = None
    student_id = None
    parent_id = None
    if user.role.name == "teacher":
        t = db.execute(select(Teacher.id).where(Teacher.user_id == user.id)).scalar_one_or_none()
        teacher_id = t
    elif user.role.name == "student":
        s = db.execute(select(Student.id).where(Student.user_id == user.id)).scalar_one_or_none()
        student_id = s
    elif user.role.name == "parent":
        p = db.execute(select(Parent.id).where(Parent.user_id == user.id)).scalar_one_or_none()
        parent_id = p

    return UserMeResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role.name,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        permissions=sorted(get_effective_permissions(user)),
        last_login_at=user.last_login_at,
        teacher_id=teacher_id,
        student_id=student_id,
        parent_id=parent_id,
    )


@router.post("/login", response_model=UserMeResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    ip = get_client_ip(request)
    now = datetime.now(timezone.utc)

    user = db.execute(
        select(User)
        .options(
            joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
            joinedload(User.user_permissions).joinedload(UserPermission.permission),
        )
        .where(User.email == email)
    ).unique().scalar_one_or_none()

    if not user:
        db.add(LoginAttempt(email=email, ip_address=ip, success=False, reason="unknown_account"))
        record_audit_log(
            db,
            action="auth.login_failed",
            entity_type="user",
            status="failure",
            details={"email": email, "reason": "invalid_credentials"},
            request=request,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if not user.is_active:
        db.add(LoginAttempt(email=email, ip_address=ip, success=False, reason="inactive_account"))
        record_audit_log(
            db,
            action="auth.login_failed",
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            actor_role=user.role.name,
            status="failure",
            details={"reason": "account_deactivated"},
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact Taqwa Education Hub administration.",
        )

    if user.locked_until and user.locked_until > now:
        remaining = int((user.locked_until - now).total_seconds() // 60) + 1
        db.add(LoginAttempt(email=email, ip_address=ip, success=False, reason="locked_out"))
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Account temporarily locked due to repeated failed attempts. Try again in {remaining} minute(s).",
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_count += 1
        reason = "invalid_password"
        if user.failed_login_count >= settings.LOGIN_MAX_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
            reason = "lockout_triggered"
        db.add(LoginAttempt(email=email, ip_address=ip, success=False, reason=reason))
        record_audit_log(
            db,
            action="auth.login_failed",
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            actor_role=user.role.name,
            status="failure",
            details={"reason": reason, "failed_count": user.failed_login_count},
            request=request,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    # Successful authentication
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now

    raw_refresh = generate_refresh_token()
    csrf_token = generate_csrf_token()
    session_obj = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        csrf_token_hash=hash_token(csrf_token),
        ip_address=ip,
        user_agent=request.headers.get("user-agent", "")[:255],
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        is_revoked=False,
    )
    db.add(session_obj)
    db.flush()

    access_token = create_access_token(
        user_id=user.id,
        role_name=user.role.name,
        session_id=session_obj.id,
    )
    db.add(LoginAttempt(email=email, ip_address=ip, success=True, reason="authenticated"))
    record_audit_log(
        db,
        action="auth.login_success",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        actor_role=user.role.name,
        status="success",
        details={"session_id": session_obj.id},
        request=request,
    )
    db.commit()

    set_auth_cookies(response, access_token, raw_refresh, csrf_token)
    return _build_user_me(db, user)


@router.get("/google/config")
def get_google_auth_config():
    return {
        "enabled": bool(settings.GOOGLE_CLIENT_ID),
        "client_id": settings.GOOGLE_CLIENT_ID or None,
    }


@router.post("/google", response_model=UserMeResponse)
def google_login(
    payload: GoogleLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """
    Authenticates a pre-registered Taqwa Education Hub user via verified Google / Gmail ID token.
    Strictly refuses unregistered Gmail accounts to preserve RBAC boundaries.
    """
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google Sign-In is not configured on the server. Set GOOGLE_CLIENT_ID in backend/.env.",
        )

    ip = get_client_ip(request)
    now = datetime.now(timezone.utc)

    try:
        id_info = verify_google_id_token(payload.credential, settings.GOOGLE_CLIENT_ID)
    except Exception:
        record_audit_log(
            db,
            action="auth.google_login_failed",
            entity_type="user",
            status="failure",
            details={"reason": "invalid_google_token"},
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google authentication token is invalid or expired.",
        )

    issuer = id_info.get("iss")
    if issuer not in {"accounts.google.com", "https://accounts.google.com"}:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Google token issuer.")

    if not id_info.get("email_verified"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your Google / Gmail email address must be verified before signing in.",
        )

    email = str(id_info.get("email", "")).strip().lower()
    sub = str(id_info.get("sub", "")).strip()
    if not email or not sub:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incomplete Google identity token.")

    user = db.execute(
        select(User)
        .options(
            joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
            joinedload(User.user_permissions).joinedload(UserPermission.permission),
        )
        .where((User.google_sub == sub) | (User.email == email))
    ).unique().scalar_one_or_none()

    if not user:
        db.add(LoginAttempt(email=email, ip_address=ip, success=False, reason="google_unregistered"))
        record_audit_log(
            db,
            action="auth.google_login_failed",
            entity_type="user",
            status="failure",
            details={"email": email, "reason": "unregistered_gmail"},
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This Gmail address is not registered at Taqwa Education Hub. Please contact the administrator to register your Gmail account.",
        )

    if not user.is_active:
        record_audit_log(
            db,
            action="auth.google_login_failed",
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            actor_role=user.role.name,
            status="failure",
            details={"reason": "account_deactivated"},
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact Taqwa Education Hub administration.",
        )

    # Bind google_sub on first sign-in; reject mismatched subject to prevent takeover
    if user.google_sub and user.google_sub != sub:
        record_audit_log(
            db,
            action="auth.google_login_failed",
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            actor_role=user.role.name,
            status="failure",
            details={"reason": "google_sub_mismatch"},
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Google account identity mismatch. Contact administrator.",
        )

    user.google_sub = sub
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now

    raw_refresh = generate_refresh_token()
    csrf_token = generate_csrf_token()
    session_obj = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        csrf_token_hash=hash_token(csrf_token),
        ip_address=ip,
        user_agent=request.headers.get("user-agent", "")[:255],
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        is_revoked=False,
    )
    db.add(session_obj)
    db.flush()

    access_token = create_access_token(
        user_id=user.id,
        role_name=user.role.name,
        session_id=session_obj.id,
    )
    db.add(LoginAttempt(email=email, ip_address=ip, success=True, reason="google_authenticated"))
    record_audit_log(
        db,
        action="auth.google_login_success",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        actor_role=user.role.name,
        status="success",
        details={"session_id": session_obj.id, "provider": "google"},
        request=request,
    )
    db.commit()

    set_auth_cookies(response, access_token, raw_refresh, csrf_token)
    return _build_user_me(db, user)


@router.post("/refresh", response_model=UserMeResponse)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    refresh_cookie: Optional[str] = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
):
    if not refresh_cookie:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session missing.")

    now = datetime.now(timezone.utc)
    token_digest = hash_token(refresh_cookie)
    session_obj = db.execute(
        select(UserSession).where(UserSession.refresh_token_hash == token_digest)
    ).scalar_one_or_none()

    if not session_obj or session_obj.is_revoked or session_obj.expires_at < now:
        clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session expired or revoked.")

    user = db.execute(
        select(User)
        .options(
            joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
            joinedload(User.user_permissions).joinedload(UserPermission.permission),
        )
        .where(User.id == session_obj.user_id)
    ).unique().scalar_one_or_none()

    if not user or not user.is_active:
        session_obj.is_revoked = True
        session_obj.revoked_at = now
        db.commit()
        clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account deactivated.")

    # Rotate refresh token & CSRF token
    new_refresh = generate_refresh_token()
    new_csrf = generate_csrf_token()
    session_obj.refresh_token_hash = hash_token(new_refresh)
    session_obj.csrf_token_hash = hash_token(new_csrf)
    session_obj.expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    db.commit()

    access_token = create_access_token(
        user_id=user.id,
        role_name=user.role.name,
        session_id=session_obj.id,
    )
    set_auth_cookies(response, access_token, new_refresh, new_csrf)
    return _build_user_me(db, user)


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sid = getattr(request.state, "session_id", None)
    if sid:
        sess = db.get(UserSession, sid)
        if sess:
            sess.is_revoked = True
            sess.revoked_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        action="auth.logout",
        entity_type="user",
        entity_id=str(current_user.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        request=request,
    )
    db.commit()
    clear_auth_cookies(response)
    return {"message": "Logged out securely."}


@router.get("/me", response_model=UserMeResponse)
def get_me(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _build_user_me(db, current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")

    try:
        validate_password_strength(payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    current_user.password_hash = hash_password(payload.new_password)
    current_user.must_change_password = False

    # Revoke all OTHER active sessions for security
    current_sid = getattr(request.state, "session_id", None)
    now = datetime.now(timezone.utc)
    other_sessions = db.execute(
        select(UserSession).where(
            UserSession.user_id == current_user.id,
            UserSession.is_revoked.is_(False),
            UserSession.id != current_sid,
        )
    ).scalars().all()
    for sess in other_sessions:
        sess.is_revoked = True
        sess.revoked_at = now

    record_audit_log(
        db,
        action="auth.password_changed",
        entity_type="user",
        entity_id=str(current_user.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"revoked_other_sessions": len(other_sessions)},
        request=request,
    )
    db.commit()
    return {"message": "Password updated successfully."}
