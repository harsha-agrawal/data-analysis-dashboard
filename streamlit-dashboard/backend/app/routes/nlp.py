from __future__ import annotations
import os
import json
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Any

from utils.data_loader import load_default_data
from utils.nlp_engine import run_nlp_pipeline, SUGGESTION_QUERIES
from backend.app.auth import get_current_user_optional

router = APIRouter()

class NLPQueryRequest(BaseModel):
    question: str
    df_json: Optional[str] = None  # Optional base64 or raw JSON of current data

class NLPQueryResponse(BaseModel):
    explanation: str
    plan: dict
    data: List[dict]
    chart_type: str
    chart_config: dict
    insights: List[str]
    row_count: int
    is_valid: bool

@router.post("/query", response_model=NLPQueryResponse)
def nlp_query(request: NLPQueryRequest, user: Optional[dict] = Depends(get_current_user_optional)):
    """
    Main NLP query endpoint. 
    Accepts a natural language question and returns data, chart config, and insights.
    """
    try:
        # 1. Load data (prioritize user context if provided, else default)
        # Note: In a production app, we might parse df_json. 
        # For now, we use the default data loader which handles caching.
        df = load_default_data()

        # 2. Run the NLP pipeline
        result = run_nlp_pipeline(
            question=request.question,
            df=df,
            use_llm=True # Internal logic handles OpenAI key check
        )

        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/suggestions")
def get_suggestions():
    """Returns example queries for the UI."""
    return {"suggestions": SUGGESTION_QUERIES}

@router.post("/")
def legacy_nlp_endpoint(request: NLPQueryRequest, user: Optional[dict] = Depends(get_current_user_optional)):
    """Backward compatibility endpoint."""
    return nlp_query(request, user)
