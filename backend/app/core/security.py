"""
LogCluster V6.2 — Authentication, Authorization, Token Revocation & Ownership Controls.
Implements PBKDF2-HMAC-SHA256 hashing, HMAC-SHA256 signed JWTs with expiration/jti,
double-submit CSRF validation for cookie auth, API-key verification, and role/owner checks.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, Iterable
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.user import UserAccount, RevokedToken, IngestApiKey


VALID_ROLES = ("VIEWER", "ANALYST", "ADMIN")


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def hash_password_pbkdf2(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    """Derives a PBKDF2-HMAC-SHA256 password digest with per-user salt."""
    actual_salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        actual_salt.encode("utf-8"),
        200_000,
    )
    return dk.hex(), actual_salt


def verify_password(password: str, salt: str, stored_hash: str) -> bool:
    """Verifies PBKDF2 hash (and legacy salted SHA-256 format for backward commerce migration)."""
    if len(stored_hash) == 64:
        derived, _ = hash_password_pbkdf2(password, salt)
        if hmac.compare_digest(derived, stored_hash):
            return True
        legacy = hashlib.sha256((password + salt).encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy, stored_hash)
    derived, _ = hash_password_pbkdf2(password, salt)
    return hmac.compare_digest(derived, stored_hash)


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def create_access_token(
    user_id: str,
    email: str,
    role: str,
    expires_minutes: Optional[int] = None,
) -> tuple[str, str, int]:
    """Creates a signed HS256 JWT token returning (token, jti, expires_at_unix)."""
    now = int(time.time())
    ttl = int((expires_minutes if expires_minutes is not None else settings.ACCESS_TOKEN_EXPIRE_MINUTES) * 60)
    exp = now + ttl
    jti = uuid.uuid4().hex
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "jti": jti,
        "iat": now,
        "exp": exp,
    }
    signing_input = (
        f"{_b64url_encode(json.dumps(header, separators=(',', ':')).encode('utf-8'))}."
        f"{_b64url_encode(json.dumps(payload, separators=(',', ':')).encode('utf-8'))}"
    )
    sig = hmac.new(
        settings.get_signing_secret().encode("utf-8"),
        signing_input.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return f"{signing_input}.{_b64url_encode(sig)}", jti, exp


def decode_access_token(token: str, db: Optional[Session] = None) -> Dict[str, Any]:
    """Validates JWT signature, expiration, and server-side revocation."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed token format")
        signing_input = f"{parts[0]}.{parts[1]}"
        expected_sig = hmac.new(
            settings.get_signing_secret().encode("utf-8"),
            signing_input.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        provided_sig = _b64url_decode(parts[2])
        if not hmac.compare_digest(expected_sig, provided_sig):
            raise ValueError("Invalid token signature")

        payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
        exp = int(payload.get("exp", 0))
        if int(time.time()) >= exp:
            raise ValueError("Token has expired")

        jti = payload.get("jti")
        if db is not None and jti:
            revoked = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
            if revoked:
                raise ValueError("Token has been revoked")
        return payload
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _extract_token_and_csrf_check(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization") or ""
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()

    cookie_tok = request.cookies.get(settings.AUTH_COOKIE_NAME)
    if cookie_tok:
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME) or ""
            csrf_hdr = request.headers.get("X-CSRF-Token") or ""
            if not csrf_cookie or not csrf_hdr or not hmac.compare_digest(csrf_cookie, csrf_hdr):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="CSRF token missing or invalid for cookie-authenticated request",
                )
        return cookie_tok
    return None


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
) -> Optional[UserAccount]:
    """
    Returns authenticated UserAccount when credentials are provided, or None for anonymous visitor.
    Raises HTTP 401 immediately if an invalid, expired, or revoked credential is supplied.
    """
    token = _extract_token_and_csrf_check(request)
    if not token:
        return None
    payload = decode_access_token(token, db=db)
    user = db.query(UserAccount).filter(UserAccount.id == payload.get("sub")).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account disabled or unavailable",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> UserAccount:
    """Requires a valid, non-expired, non-revoked authenticated user session."""
    user = get_optional_user(request, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in or register to perform this action.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(*allowed_roles: str):
    def _dep(user: UserAccount = Depends(get_current_user)) -> UserAccount:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {', '.join(allowed_roles)}.",
            )
        return user
    return _dep


def assert_dataset_read_access(dataset: Optional[Dataset], user: Optional[UserAccount]) -> Dataset:
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    if dataset.is_public_demo:
        return dataset
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access private datasets",
        )
    if user.role == "ADMIN" or (dataset.owner_id and dataset.owner_id == user.id):
        return dataset
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another user's dataset")


def assert_dataset_write_access(dataset: Optional[Dataset], user: UserAccount) -> Dataset:
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    if user.role not in ("ANALYST", "ADMIN"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewer role cannot run mutations or ML jobs")
    if user.role == "ADMIN":
        return dataset
    if dataset.owner_id and dataset.owner_id == user.id:
        return dataset
    if settings.LOGCLUSTER_DEMO_MODE and dataset.is_public_demo:
        return dataset
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to modify another user's dataset")


def assert_dataset_delete_access(dataset: Optional[Dataset], user: UserAccount) -> Dataset:
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    if user.role == "ADMIN":
        return dataset
    if user.role not in ("ANALYST", "ADMIN"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role to delete dataset")
    if dataset.is_public_demo:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only administrators may delete shared public sample datasets")
    if dataset.owner_id and dataset.owner_id == user.id:
        return dataset
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete another user's dataset")


def verify_ingest_auth(
    request: Request,
    x_api_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Validates external log ingestion using either a configured/DB X-API-Key
    or an authenticated ANALYST/ADMIN user token.
    """
    if x_api_key:
        raw_key = x_api_key.strip()
        for configured in settings.get_ingest_api_keys():
            if hmac.compare_digest(raw_key, configured):
                return {"auth_type": "api_key_env", "owner_id": None}
        digest = hash_api_key(raw_key)
        db_key = db.query(IngestApiKey).filter(
            IngestApiKey.key_hash == digest,
            IngestApiKey.is_active == True,
        ).first()
        if db_key:
            return {"auth_type": "api_key_db", "owner_id": db_key.owner_id, "key_id": db_key.id}
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid ingestion X-API-Key")

    user = get_optional_user(request, db)
    if user and user.role in ("ANALYST", "ADMIN"):
        return {"auth_type": "bearer", "owner_id": user.id, "role": user.role}
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Valid X-API-Key or authenticated analyst credentials required",
    )


def ensure_bootstrap_admin(db: Session) -> Optional[UserAccount]:
    """
    Provisions initial admin account only when LOGCLUSTER_ADMIN_EMAIL and
    LOGCLUSTER_ADMIN_PASSWORD env vars are explicitly configured.
    Never embeds hardcoded passwords in source code.
    """
    email = (settings.LOGCLUSTER_ADMIN_EMAIL or os.getenv("LOGCLUSTER_ADMIN_EMAIL") or "").strip().lower()
    password = (settings.LOGCLUSTER_ADMIN_PASSWORD or os.getenv("LOGCLUSTER_ADMIN_PASSWORD") or "").strip()
    if not email or not password:
        return None
    existing = db.query(UserAccount).filter(UserAccount.email == email).first()
    if existing:
        return existing
    pw_hash, salt = hash_password_pbkdf2(password)
    admin = UserAccount(
        email=email,
        full_name="LogCluster Administrator",
        role="ADMIN",
        password_hash=pw_hash,
        salt=salt,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin
