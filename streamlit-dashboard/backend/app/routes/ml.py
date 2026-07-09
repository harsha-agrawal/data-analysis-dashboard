from __future__ import annotations
import os
import pandas as pd
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import List, Optional, Dict, Any

from utils.data_loader import load_default_data
from ..ml.automl import LumenAutoML
from ..auth import get_current_user_optional

router = APIRouter()

class TrainRequest(BaseModel):
    model_type: str = "random_forest"
    target_col: str = "revenue"
    model_name: Optional[str] = None

class TrainResponse(BaseModel):
    message: str
    model_name: str
    metrics: Dict[str, Any]
    feature_importance: Dict[str, Any] # Changed from float to Any to handle notes/fallback

@router.post("/train", response_model=TrainResponse)
async def train_model(request: TrainRequest, user: Optional[dict] = Depends(get_current_user_optional)):
    """
    Trigger model training.
    """
    try:
        df = load_default_data()
        if request.target_col not in df.columns:
            raise HTTPException(status_code=400, detail=f"Target column {request.target_col} not found in dataset.")
        
        # Initialize and train
        automl = LumenAutoML(model_type=request.model_type)
        metrics = automl.train(df, request.target_col)
        
        # Save model
        model_name = request.model_name or f"{request.model_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        automl.save(model_name)
        
        return {
            "message": "Model trained successfully",
            "model_name": model_name,
            "metrics": metrics,
            "feature_importance": automl.feature_importance
        }
    except Exception as e:
        print(f"❌ ML Training Error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
@router.get("/models")
def list_models(user: Optional[dict] = Depends(get_current_user_optional)):
    """
    List all trained models.
    """
    return {"models": LumenAutoML.list_models()}

@router.get("/anomalies")
def get_anomalies(col: str = "revenue", user: Optional[dict] = Depends(get_current_user_optional)):
    """
    Run anomaly detection on the current dataset.
    """
    try:
        df = load_default_data()
        automl = LumenAutoML()
        df_anomalies = automl.detect_anomalies(df, col)
        
        # Return only the anomalies to save bandwidth
        anomalies = df_anomalies[df_anomalies["is_anomaly"] == True]
        return {
            "total_anomalies": len(anomalies),
            "anomalies": anomalies.to_dict(orient="records")
        }
    except Exception as e:
        print(f"❌ Anomaly Detection Error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


