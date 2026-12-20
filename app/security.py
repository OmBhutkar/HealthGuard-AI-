"""
Authentication: password hashing, session handling and FastAPI dependencies.
"""

from __future__ import annotations

import hmac

import bcrypt
from fastapi import Depends, HTTPException, Request

from app import db
from app.config import ADMIN_USER_ID, settings


class LoginRequired(Exception):
    """Raised from page dependencies; handled by redirecting to /login."""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except (ValueError, TypeError):
        return False


def admin_user() -> dict:
    return {
        "user_id": ADMIN_USER_ID,
        "username": settings.admin_username,
        "email": "",
        "full_name": "System Administrator",
        "role": "Super Admin",
        "created_at": "",
        "last_login": "",
        "is_admin": True,
    }


def is_admin_login(username: str, password: str) -> bool:
    if not settings.admin_password:  # admin login disabled until ADMIN_PASSWORD is set in .env
        return False
    return (hmac.compare_digest(username, settings.admin_username)
            and hmac.compare_digest(password, settings.admin_password))


def _load_user(request: Request) -> dict | None:
    uid = request.session.get("uid")
    if not uid:
        return None
    if uid == ADMIN_USER_ID:
        return admin_user()
    user = db.get("users", uid)
    if not user:
        request.session.clear()
        return None
    user = {k: v for k, v in user.items() if k != "password_hash"}
    user["is_admin"] = False
    return user


def current_user(request: Request) -> dict:
    """API dependency: 401 JSON when not signed in."""
    user = _load_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")
    return user


def page_user(request: Request) -> dict:
    """Page dependency: redirect to /login when not signed in."""
    user = _load_user(request)
    if not user:
        raise LoginRequired()
    return user


def admin_required(user: dict = Depends(current_user)) -> dict:
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return user


def scope_of(user: dict) -> str | None:
    """Caregiver id used to filter data; None means all data (super admin)."""
    return None if user.get("is_admin") else user["user_id"]
