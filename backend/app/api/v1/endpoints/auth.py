"""Authentication, Registration, Academic Sandbox Session, Logout, Admin Setup & API Keys."""
import secrets
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_current_user,
    get_optional_user,
    hash_api_key,
    hash_password_pbkdf2,
    require_roles,
    verify_password,
)
from app.db.session import get_db
from app.models.user import UserAccount, RevokedToken, IngestApiKey

router = APIRouter()


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)
    use_cookie: bool = Field(default=False)


class BootstrapAdminRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=10, max_length=128)
    full_name: str = Field(default="LogCluster Administrator", min_length=2, max_length=120)


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)


def _issue_session(user: UserAccount, response: Response, use_cookie: bool = False) -> dict:
    token, _, exp = create_access_token(user.id, user.email, user.role)
    csrf_token = None
    if use_cookie:
        csrf_token = secrets.token_urlsafe(24)
        response.set_cookie(
            key=settings.AUTH_COOKIE_NAME,
            value=token,
            httponly=True,
            samesite="lax",
            max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
        response.set_cookie(
            key=settings.CSRF_COOKIE_NAME,
            value=csrf_token,
            httponly=False,
            samesite="lax",
            max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": exp,
        "csrf_token": csrf_token,
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
        },
    }


@router.get("/status")
def auth_status(user: Optional[UserAccount] = Depends(get_optional_user), db: Session = Depends(get_db)):
    has_admin = db.query(UserAccount).filter(UserAccount.role == "ADMIN").count() > 0
    return {
        "authenticated": user is not None,
        "demo_mode_enabled": bool(settings.LOGCLUSTER_DEMO_MODE),
        "admin_initialized": has_admin,
        "user": (
            {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}
            if user
            else None
        ),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=422, detail="Valid email address required")
    if db.query(UserAccount).filter(UserAccount.email == email).first():
        raise HTTPException(status_code=409, detail="Email is already registered")
    pw_hash, salt = hash_password_pbkdf2(req.password)
    user = UserAccount(
        email=email,
        full_name=req.full_name.strip(),
        role="ANALYST",
        password_hash=pw_hash,
        salt=salt,
        is_active=True,
        last_login_at=datetime.utcnow(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _issue_session(user, response)


@router.post("/login")
def login(req: LoginRequest, response: Response, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    user = db.query(UserAccount).filter(UserAccount.email == email).first()
    if not user or not verify_password(req.password, user.salt, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is disabled")
    user.last_login_at = datetime.utcnow()
    db.commit()
    return _issue_session(user, response, use_cookie=req.use_cookie)


@router.post("/demo-session")
def create_academic_demo_session(
    response: Response,
    role: str = "ANALYST",
    db: Session = Depends(get_db),
):
    """
    Controlled Academic Demo Mode:
    Issues an isolated, non-admin sandbox session (ANALYST or VIEWER) so visitors
    can evaluate ML, uploads, commerce, and correlation safely without admin access.
    """
    if not settings.LOGCLUSTER_DEMO_MODE:
        raise HTTPException(status_code=403, detail="Academic demo mode is disabled")
    target_role = role.upper()
    if target_role not in ("VIEWER", "ANALYST"):
        raise HTTPException(status_code=403, detail="Demo session cannot assume ADMIN role")

    sandbox_email = f"demo-{secrets.token_hex(4)}@sandbox.logcluster.local"
    pw_hash, salt = hash_password_pbkdf2(secrets.token_urlsafe(24))
    user = UserAccount(
        email=sandbox_email,
        full_name=f"Academic Demo {target_role.title()}",
        role=target_role,
        password_hash=pw_hash,
        salt=salt,
        is_active=True,
        last_login_at=datetime.utcnow(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _issue_session(user, response)


@router.post("/bootstrap-admin", status_code=status.HTTP_201_CREATED)
def bootstrap_admin(req: BootstrapAdminRequest, response: Response, db: Session = Depends(get_db)):
    """One-time secure administrator setup allowed only when zero ADMIN accounts exist."""
    if db.query(UserAccount).filter(UserAccount.role == "ADMIN").count() > 0:
        raise HTTPException(
            status_code=403,
            detail="Administrator account already initialized. Use admin credentials to manage users.",
        )
    email = req.email.strip().lower()
    pw_hash, salt = hash_password_pbkdf2(req.password)
    admin = UserAccount(
        email=email,
        full_name=req.full_name.strip(),
        role="ADMIN",
        password_hash=pw_hash,
        salt=salt,
        is_active=True,
        last_login_at=datetime.utcnow(),
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return _issue_session(admin, response)


@router.get("/me")
def get_me(user: UserAccount = Depends(get_current_user)):
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
    }


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    auth_header = request.headers.get("Authorization") or ""
    token = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else request.cookies.get(settings.AUTH_COOKIE_NAME)
    if token:
        try:
            payload = decode_access_token(token, db=db)
            jti = payload.get("jti")
            if jti and not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
                db.add(
                    RevokedToken(
                        jti=jti,
                        user_id=payload.get("sub"),
                        expires_at=datetime.utcfromtimestamp(int(payload.get("exp", 0))),
                    )
                )
                db.commit()
        except HTTPException:
            pass
    response.delete_cookie(settings.AUTH_COOKIE_NAME)
    response.delete_cookie(settings.CSRF_COOKIE_NAME)
    return {"status": "LOGGED_OUT"}


@router.post("/api-keys", status_code=status.HTTP_201_CREATED)
def create_ingest_api_key(
    req: ApiKeyCreateRequest,
    user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
    db: Session = Depends(get_db),
):
    raw_key = f"lc_ingest_{secrets.token_urlsafe(24)}"
    rec = IngestApiKey(
        name=req.name.strip(),
        key_prefix=raw_key[:14],
        key_hash=hash_api_key(raw_key),
        owner_id=user.id,
        is_active=True,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "name": rec.name,
        "key_prefix": rec.key_prefix,
        "api_key": raw_key,
        "created_at": rec.created_at,
    }


@router.get("/api-keys")
def list_ingest_api_keys(
    user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
    db: Session = Depends(get_db),
):
    q = db.query(IngestApiKey)
    if user.role != "ADMIN":
        q = q.filter(IngestApiKey.owner_id == user.id)
    rows = q.order_by(IngestApiKey.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "key_prefix": r.key_prefix,
            "is_active": r.is_active,
            "created_at": r.created_at,
        }
        for r in rows
    ]
