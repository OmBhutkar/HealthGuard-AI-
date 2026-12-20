"""Authentication & account API."""

import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from app import db
from app.config import ADMIN_USER_ID, SIGNUP_ROLES
from app.security import (admin_user, current_user, hash_password, is_admin_login,
                          verify_password)
from app.services import repo

router = APIRouter(prefix="/api/auth", tags=["auth"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=200)


class SignupIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(max_length=150)
    username: str = Field(min_length=3, max_length=40)
    role: str
    password: str = Field(min_length=8, max_length=200)

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        v = v.strip()
        if not EMAIL_RE.match(v):
            raise ValueError("Enter a valid email address")
        return v

    @field_validator("username")
    @classmethod
    def _username(cls, v):
        v = v.strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", v):
            raise ValueError("Use letters, numbers, dot, dash or underscore only")
        return v

    @field_validator("role")
    @classmethod
    def _role(cls, v):
        if v not in SIGNUP_ROLES:
            raise ValueError("Choose a valid role")
        return v


class ProfileIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(max_length=150)

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        v = v.strip()
        if not EMAIL_RE.match(v):
            raise ValueError("Enter a valid email address")
        return v


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=200)


@router.post("/login")
def login(body: LoginIn, request: Request):
    if is_admin_login(body.username.strip(), body.password):
        request.session.clear()
        request.session["uid"] = ADMIN_USER_ID
        return {"user": admin_user()}
    user = repo.find_user_by_login(body.username)
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect username or password.")
    user["last_login"] = repo.now()
    db.upsert("users", user)
    request.session.clear()
    request.session["uid"] = user["user_id"]
    return {"user": repo.public_user(user)}


@router.post("/signup", status_code=201)
def signup(body: SignupIn, request: Request):
    if body.username.lower() == ADMIN_USER_ID.lower():
        raise HTTPException(status_code=409, detail="That username is reserved.")
    clash = repo.username_or_email_taken(body.username, body.email)
    if clash:
        raise HTTPException(status_code=409, detail=clash)
    user = db.insert("users", {
        "username": body.username, "email": body.email, "full_name": body.full_name.strip(),
        "role": body.role, "password_hash": hash_password(body.password),
        "created_at": repo.now(), "last_login": repo.now(),
    })
    request.session.clear()
    request.session["uid"] = user["user_id"]
    return {"user": repo.public_user(user)}


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return {"user": user}


@router.put("/profile")
def update_profile(body: ProfileIn, user: dict = Depends(current_user)):
    if user.get("is_admin"):
        raise HTTPException(status_code=400, detail="The built-in administrator profile is configured in .env.")
    clash = repo.username_or_email_taken(user["username"], body.email, exclude_id=user["user_id"])
    if clash:
        raise HTTPException(status_code=409, detail=clash)
    rec = db.get("users", user["user_id"])
    rec.update(full_name=body.full_name.strip(), email=body.email)
    db.upsert("users", rec)
    return {"user": repo.public_user(rec)}


@router.post("/password")
def change_password(body: PasswordIn, user: dict = Depends(current_user)):
    if user.get("is_admin"):
        raise HTTPException(status_code=400, detail="Change the administrator password via ADMIN_PASSWORD in .env.")
    rec = db.get("users", user["user_id"])
    if not verify_password(body.current_password, rec["password_hash"]):
        raise HTTPException(status_code=400, detail="Your current password is incorrect.")
    rec["password_hash"] = hash_password(body.new_password)
    db.upsert("users", rec)
    return {"ok": True}
