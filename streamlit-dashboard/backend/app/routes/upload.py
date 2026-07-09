from __future__ import annotations
import os
import io
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
import pandas as pd

from backend.app.db import SessionLocal
from backend.app import crud

router = APIRouter()
from backend.app.auth import get_current_user_optional


@router.post("/")
async def upload_csv(file: UploadFile = File(...), user: dict | None = Depends(get_current_user_optional)):
    if not file.filename.lower().endswith((".csv", ".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Unsupported file type")

    contents = await file.read()
    try:
        if file.filename.lower().endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(contents))
        else:
            # Try UTF-8 first, fall back to Latin-1 for Indian/Legacy datasets
            try:
                df = pd.read_csv(io.BytesIO(contents), encoding="utf-8")
            except (UnicodeDecodeError, ValueError):
                df = pd.read_csv(io.BytesIO(contents), encoding="latin1")
        
        # --- CRITICAL: Normalize columns to match DB schema ---
        from utils.data_loader import normalize_columns
        df = normalize_columns(df)
        
    except Exception as e:
        print(f"DEBUG: Upload Parse Error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=f"Failed to parse or normalize file: {e}")

    os.makedirs("backend/storage/uploads", exist_ok=True)
    dest = os.path.join("backend/storage/uploads", file.filename)
    with open(dest, "wb") as f:
        f.write(contents)

    try:
        db = SessionLocal()
        try:
            crud.bulk_insert_from_df(db, df, source_file=file.filename)
        finally:
            db.close()
    except Exception as e:
        print(f"DEBUG: Upload DB Error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=f"Database insertion failed: {e}")

    return {"inserted_rows": len(df), "file": file.filename}
