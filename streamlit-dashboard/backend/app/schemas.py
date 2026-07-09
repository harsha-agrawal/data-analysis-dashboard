from __future__ import annotations
from pydantic import BaseModel
from typing import List, Optional


class Filters(BaseModel):
    regions: Optional[List[str]] = None
    products: Optional[List[str]] = None
    segments: Optional[List[str]] = None
