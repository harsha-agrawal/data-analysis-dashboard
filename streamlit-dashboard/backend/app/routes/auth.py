from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from datetime import timedelta, datetime
from pydantic import BaseModel
import secrets

from backend.app.auth import authenticate_user, create_access_token, pwd_context
from backend.app.db import SessionLocal
from backend.app import crud

router = APIRouter()


class RegisterPayload(BaseModel):
    username: str
    password: str
    email: str | None = None
    full_name: str | None = None
    role: str | None = "Viewer"


@router.post("/token")
def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect username or password")
    access_token_expires = timedelta(minutes=60)
    access_token = create_access_token(data={"sub": user["username"]}, expires_delta=access_token_expires)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }


@router.post("/register")
def register(payload: RegisterPayload):
    db = SessionLocal()
    try:
        existing = crud.get_user_by_username(db, payload.username)
        if existing:
            raise HTTPException(status_code=400, detail="Username already exists")
        hashed = pwd_context.hash(payload.password)
        user = crud.create_user(db, username=payload.username, hashed_password=hashed,
                                email=payload.email, full_name=payload.full_name, role=payload.role)
        return {"username": user.username, "email": user.email, "role": user.role}
    finally:
        db.close()


class ResetRequest(BaseModel):
    username: str


@router.post("/request-reset")
def request_reset(req: ResetRequest):
    db = SessionLocal()
    try:
        user = crud.get_user_by_username(db, req.username)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        token = secrets.token_urlsafe(24)
        expires = datetime.utcnow() + timedelta(hours=1)
        crud.create_password_reset(db, username=req.username, token=token, expires_at=expires)
        # In production, email the token to the user. Here we return it for demo.
        return {"reset_token": token, "expires_at": expires.isoformat()}
    finally:
        db.close()


class ResetConfirm(BaseModel):
    token: str
    new_password: str


@router.post("/reset")
def confirm_reset(payload: ResetConfirm):
    db = SessionLocal()
    try:
        pr = crud.get_password_reset(db, payload.token)
        if not pr:
            raise HTTPException(status_code=400, detail="Invalid or expired token")
        if pr.expires_at < datetime.utcnow():
            raise HTTPException(status_code=400, detail="Token expired")
        hashed = pwd_context.hash(payload.new_password)
        crud.update_user_password(db, pr.username, hashed)
        crud.delete_password_reset(db, payload.token)
        return {"status": "ok"}
    finally:
        db.close()
