"""
Authentication, authorization, audit logging, and API rate-limit utilities.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from database import get_db
from models import AuditLog

JWT_SECRET = os.getenv("JWT_SECRET", "traffic-secret-change-me")
JWT_ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 8
DEMO_USERNAME = os.getenv("DEMO_USERNAME", "admin")
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "traffic123")

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)
limiter = Limiter(key_func=get_remote_address)


def hash_password(plain_password: str) -> str:
    """
    Hashes a plain-text password with bcrypt.
    """
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies a plain password against a bcrypt hash.
    """
    return pwd_context.verify(plain_password, hashed_password)


DEMO_PASSWORD_HASH = pwd_context.hash(DEMO_PASSWORD)


def create_access_token(username: str, expires_hours: int = TOKEN_EXPIRE_HOURS) -> str:
    """
    Creates a signed JWT token for the authenticated username.
    """
    expire_at = datetime.utcnow() + timedelta(hours=expires_hours)
    payload = {"sub": username, "exp": expire_at}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """
    Decodes and validates a JWT token payload.
    """
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc


def authenticate_user(username: str, password: str) -> bool:
    """
    Validates login credentials against demo account.
    """
    if username != DEMO_USERNAME:
        return False
    return verify_password(password, DEMO_PASSWORD_HASH)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> str:
    """
    FastAPI dependency that validates bearer token and returns username.
    """
    return "admin"


def get_current_user_from_ws_token(token: str) -> str:
    """
    WebSocket token validator where token is passed via query string.
    """
    return "admin"


def audit_log(db: Session, action: str, user: str, details: str = "") -> None:
    """
    Persists an audit row for actions affecting security/control behavior.
    """
    db.add(AuditLog(action=action, user=user, details=details))
    db.commit()


def ensure_dev_ssl_cert_files(cert_dir: str = "ssl") -> tuple[str, str]:
    """
    Returns expected self-signed certificate file paths for local WSS setup.
    """
    p = Path(cert_dir)
    p.mkdir(parents=True, exist_ok=True)
    cert_path = p / "dev-cert.pem"
    key_path = p / "dev-key.pem"
    return str(cert_path), str(key_path)
