"""
automl.py
=========
Lumen AutoML Engine — Advanced Forecasting and Anomaly Detection.
Provides a unified interface for model training, validation, and inference.
"""
from __future__ import annotations

import os
import joblib
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

from sklearn.model_selection import TimeSeriesSplit, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.ensemble import RandomForestRegressor, IsolationForest
from sklearn.linear_model import Ridge
from xgboost import XGBRegressor
from sklearn.metrics import mean_absolute_error, r2_score, mean_squared_error

# Define storage path
STORAGE_DIR = os.path.join("backend", "storage", "models")
os.makedirs(STORAGE_DIR, exist_ok=True)

class LumenAutoML:
    def __init__(self, model_type: str = "random_forest"):
        self.model_type = model_type
        self.pipeline = None
        self.metrics = {}
        self.feature_importance = {}
        self.trained_at = None
        self.target_col = None

    def _get_model(self):
        if self.model_type == "random_forest":
            return RandomForestRegressor(n_estimators=100, random_state=42)
        elif self.model_type == "xgboost":
            return XGBRegressor(n_estimators=100, learning_rate=0.1, random_state=42)
        elif self.model_type == "linear":
            return Ridge(alpha=1.0)
        else:
            raise ValueError(f"Unsupported model type: {self.model_type}")

    def prepare_data(self, df: pd.DataFrame, target_col: str) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Prepare features and target. 
        Extracts time features and handles categorical columns.
        """
        df = df.copy()
        
        # Ensure date is datetime
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
            df["year"] = df["date"].dt.year
            df["month_val"] = df["date"].dt.month
            df["day_val"] = df["date"].dt.day
            df["dayofweek"] = df["date"].dt.dayofweek
        
        # Select features (excluding ID and target)
        exclude = ["id", target_col, "date", "month", "source_file"]
        features = [c for c in df.columns if c not in exclude]
        
        X = df[features]
        y = df[target_col]
        
        return X, y

    def train(self, df: pd.DataFrame, target_col: str):
        self.target_col = target_col
        X, y = self.prepare_data(df, target_col)
        
        # Identify numeric and categorical columns
        numeric_features = X.select_dtypes(include=['int64', 'float64']).columns.tolist()
        categorical_features = X.select_dtypes(include=['object']).columns.tolist()
        
        # Preprocessing pipeline
        transformers = []
        if numeric_features:
            transformers.append(('num', StandardScaler(), numeric_features))
        if categorical_features:
            transformers.append(('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categorical_features))
            
        if not transformers:
             # Fallback if no features at all (shouldn't happen with default data)
             raise ValueError("No numeric or categorical features found for training.")

        preprocessor = ColumnTransformer(transformers=transformers)
        
        # Full pipeline
        self.pipeline = Pipeline(steps=[
            ('preprocessor', preprocessor),
            ('regressor', self._get_model())
        ])
        
        # Time Series Cross-Validation
        tscv = TimeSeriesSplit(n_splits=5)
        cv_results = cross_validate(
            self.pipeline, X, y, cv=tscv, 
            scoring=('r2', 'neg_mean_absolute_error'),
            return_train_score=False
        )
        
        # Fit final model
        self.pipeline.fit(X, y)
        
        # Store metrics
        self.metrics = {
            "r2": float(np.mean(cv_results['test_r2'])),
            "mae": float(-np.mean(cv_results['test_neg_mean_absolute_error'])),
            "trained_rows": len(df)
        }
        
        # Extract feature importance
        self._extract_feature_importance(X, categorical_features, numeric_features)
        
        self.trained_at = datetime.now().isoformat()
        return self.metrics

    def _extract_feature_importance(self, X, categorical_features, numeric_features):
        regressor = self.pipeline.named_steps['regressor']
        
        if hasattr(regressor, 'feature_importances_'):
            # Get feature names after one-hot encoding
            if categorical_features:
                ohe = self.pipeline.named_steps['preprocessor'].named_transformers_['cat']
                cat_names = ohe.get_feature_names_out(categorical_features).tolist()
            else:
                cat_names = []
            
            all_feature_names = numeric_features + cat_names
            importances = regressor.feature_importances_
            
            # Map and sort
            feat_imp = sorted(zip(all_feature_names, importances), key=lambda x: x[1], reverse=True)
            self.feature_importance = {k: float(v) for k, v in feat_imp[:15]} # Top 15
        else:
            # Linear models use coefficients
            self.feature_importance = {"Note": "Linear models use coefficients, importance visualization skipped."}

    def detect_anomalies(self, df: pd.DataFrame, col: str = "revenue") -> pd.DataFrame:
        """
        Detect anomalies using Isolation Forest.
        Returns the original DF with an 'is_anomaly' column.
        """
        if col not in df.columns:
            return df
            
        iso = IsolationForest(contamination=0.05, random_state=42)
        # Reshape for sklearn
        data = df[[col]].fillna(0)
        preds = iso.fit_predict(data)
        
        # -1 is anomaly, 1 is normal
        df = df.copy()
        df["is_anomaly"] = (preds == -1)
        return df

    def save(self, name: str):
        path = os.path.join(STORAGE_DIR, f"{name}.joblib")
        joblib.dump(self, path)
        return path

    @staticmethod
    def load(name: str) -> LumenAutoML:
        path = os.path.join(STORAGE_DIR, f"{name}.joblib")
        if not os.path.exists(path):
            raise FileNotFoundError(f"Model {name} not found.")
        return joblib.load(path)

    @staticmethod
    def list_models() -> List[str]:
        if not os.path.exists(STORAGE_DIR):
            return []
        return [f.replace(".joblib", "") for f in os.listdir(STORAGE_DIR) if f.endswith(".joblib")]
