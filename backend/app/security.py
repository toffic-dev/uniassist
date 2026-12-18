"""Password hashing (bcrypt) and JWT authentication for administrator endpoints."""
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Admin

_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def create_token(admin: Admin) -> tuple[str, int]:
    s = get_settings()
    expires = s.jwt_expiry_minutes * 60
    payload = {"sub": str(admin.admin_id), "role": admin.role,
               "exp": datetime.now(timezone.utc) + timedelta(seconds=expires)}
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256"), expires


def current_admin(creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
                  db: Session = Depends(get_db)) -> Admin:
    unauthorised = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated",
                                 headers={"WWW-Authenticate": "Bearer"})
    if creds is None:
        raise unauthorised
    try:
        payload = jwt.decode(creds.credentials, get_settings().jwt_secret, algorithms=["HS256"])
        admin = db.get(Admin, uuid.UUID(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorised
    if admin is None:
        raise unauthorised
    return admin


def require_admin_role(admin: Admin = Depends(current_admin)) -> Admin:
    if admin.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only administrators can do this")
    return admin
