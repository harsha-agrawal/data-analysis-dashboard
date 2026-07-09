from __future__ import annotations
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import List, Optional

from utils.insights import generate_insights
from utils.data_loader import load_default_data
from components.filters import apply_filters

router = APIRouter()
from backend.app.auth import get_current_user


class Filters(BaseModel):
    regions: Optional[List[str]] = None
    products: Optional[List[str]] = None
    segments: Optional[List[str]] = None


@router.post("/", response_model=list)
def compute_insights(filters: Filters, user: dict = Depends(get_current_user)):
    df = load_default_data()
    f = {"regions": filters.regions or [],
         "products": filters.products or [],
         "segments": filters.segments or []}
    filtered = apply_filters(df, f)
    insights = generate_insights(filtered)
    # Convert dataclass to dict
    return [ins.__dict__ for ins in insights]
