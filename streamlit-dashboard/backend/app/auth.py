from __future__ import annotations
import os
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from jose import JWTError, jwt

from .db import SessionLocal
from . import crud

# Configuration
SECRET_KEY = os.environ.get("JWT_SECRET", "dev_secret_change_me")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def authenticate_user(username: str, password: str) -> Optional[dict]:
    db = SessionLocal()
    try:
        user = crud.get_user_by_username(db, username)
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        
        # Default permissions if none set
        perms = user.permissions
        if not perms:
            if user.role == "Admin": perms = ["*"]
            elif user.role == "Analyst": perms = ["view_dashboard", "export_data", "train_models", "view_financials"]
            else: perms = ["view_dashboard"]

        return {
            "username": user.username,
            "email": user.email,
            "role": user.role, 
            "full_name": user.full_name,
            "permissions": perms,
            "region_restriction": user.region_restriction
        }
    finally:
        db.close()


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    db = SessionLocal()
    try:
        user = crud.get_user_by_username(db, username)
        if user is None:
            raise credentials_exception
        
        perms = user.permissions
        if not perms:
            if user.role == "Admin": perms = ["*"]
            elif user.role == "Analyst": perms = ["view_dashboard", "export_data", "train_models", "view_financials"]
            else: perms = ["view_dashboard"]

        return {
            "username": user.username, 
            "email": user.email,
            "role": user.role, 
            "full_name": user.full_name,
            "permissions": perms,
            "region_restriction": user.region_restriction
        }
    finally:
        db.close()


class PermissionChecker:
    def __init__(self, required_permission: str):
        self.required_permission = required_permission

    def __call__(self, user: dict = Depends(get_current_user)):
        perms = user.get("permissions", [])
        if "*" in perms:
            return user
        if self.required_permission not in perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {self.required_permission}"
            )
        return user


def get_current_user_optional(token: str = Depends(oauth2_scheme)) -> dict | None:
    """Optional auth dependency: returns user dict or None if no/invalid token."""
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            return None
    except JWTError:
        return None
    db = SessionLocal()
    try:
        user = crud.get_user_by_username(db, username)
        if user is None:
            return None
        return {"username": user.username, "email": user.email, "role": user.role, "full_name": user.full_name}
    finally:
        db.close()
