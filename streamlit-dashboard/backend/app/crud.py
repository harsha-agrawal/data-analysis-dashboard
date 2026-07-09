from __future__ import annotations
from sqlalchemy.orm import Session
from . import models
import pandas as pd


def bulk_insert_from_df(db: Session, df: pd.DataFrame, source_file: str | None = None):
    # Ensure numeric columns are clean and converted to Python native types
    int_cols = ["units", "revenue", "cost", "profit"]
    for col in int_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
    
    # Replace remaining NaN with None (SQL NULL)
    df = df.where(pd.notnull(df), None)
    
    records = df.to_dict(orient="records")
    objs = []
    # Allow only columns that exist on the Sale model; ignore extra columns from uploaded files
    allowed_cols = {c.name for c in models.Sale.__table__.columns if c.name != "id"}
    for r in records:
        r_copy = r.copy()
        # Filter out any unexpected columns to avoid TypeError from SQLAlchemy constructor
        filtered = {k: v for k, v in r_copy.items() if k in allowed_cols}
        filtered["source_file"] = source_file
        objs.append(models.Sale(**filtered))
    
    if objs:
        db.bulk_save_objects(objs)
        db.commit()


def query_filtered(db: Session, regions=None, products=None, segments=None, limit=500, user: dict | None = None):
    q = db.query(models.Sale)
    
    # Apply Row-Level Security (RLS)
    if user and user.get("region_restriction"):
        q = q.filter(models.Sale.region == user["region_restriction"])
    elif regions:
        q = q.filter(models.Sale.region.in_(regions))
        
    if products:
        q = q.filter(models.Sale.product.in_(products))
    if segments:
        q = q.filter(models.Sale.customer_segment.in_(segments))
    return q.order_by(models.Sale.date.desc()).limit(limit).all()


### User helpers
def get_user_by_username(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()


def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()


def create_user(db: Session, username: str, hashed_password: str, email: str | None = None,
                full_name: str | None = None, role: str = "Viewer"):
    user = models.User(username=username, hashed_password=hashed_password,
                       email=email, full_name=full_name, role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user_password(db: Session, username: str, new_hashed: str):
    user = get_user_by_username(db, username)
    if not user:
        return None
    user.hashed_password = new_hashed
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_password_reset(db: Session, username: str, token: str, expires_at):
    pr = models.PasswordReset(username=username, token=token, expires_at=expires_at)
    db.add(pr)
    db.commit()
    db.refresh(pr)
    return pr


def get_password_reset(db: Session, token: str):
    return db.query(models.PasswordReset).filter(models.PasswordReset.token == token).first()


def delete_password_reset(db: Session, token: str):
    pr = get_password_reset(db, token)
    if pr:
        db.delete(pr)
        db.commit()
    return True
