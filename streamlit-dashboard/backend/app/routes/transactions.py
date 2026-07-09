from __future__ import annotations
from fastapi import APIRouter, Query, Depends
from typing import Optional

from utils.data_loader import load_default_data
from components.filters import apply_filters

router = APIRouter()
from backend.app.auth import get_current_user_optional

from backend.app.db import SessionLocal
from backend.app import crud, models


@router.get("/", response_model=list)
def list_transactions(limit: Optional[int] = Query(200, ge=1, le=10000),
                           region: Optional[str] = None,
                           product: Optional[str] = None,
                           segment: Optional[str] = None,
                           user: dict | None = Depends(get_current_user_optional)):
     # Prefer DB-backed results if available (after uploads); fall back to bundled sample CSV.
     db = SessionLocal()
     try:
          db_rows = crud.query_filtered(db, regions=[region] if region else None,
                                               products=[product] if product else None,
                                               segments=[segment] if segment else None,
                                               limit=limit,
                                               user=user)
          if db_rows:
               # Column-Level Security (CLS)
               all_cols = [c.name for c in models.Sale.__table__.columns]
               sensitive_cols = {"profit", "cost"}
               
               has_financials = True
               if user:
                    perms = user.get("permissions", [])
                    if "*" not in perms and "view_financials" not in perms:
                         has_financials = False
               
               out = []
               for r in db_rows:
                    if has_financials:
                         d = {c: getattr(r, c) for c in all_cols}
                    else:
                         d = {c: getattr(r, c) for c in all_cols if c not in sensitive_cols}
                    out.append(d)
               return out
     finally:
          db.close()

     # Fallback to sample dataset when DB empty or unavailable
     df = load_default_data()
     f = {"regions": [region] if region else [],
           "products": [product] if product else [],
           "segments": [segment] if segment else []}
     filtered = apply_filters(df, f)
     records = filtered.sort_values("date", ascending=False).head(limit).to_dict(orient="records")
     return records
