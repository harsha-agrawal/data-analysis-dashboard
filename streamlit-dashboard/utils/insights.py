"""Rule-based / statistical insight generation."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass
class Insight:
    kind: str  # 'trend' | 'anomaly' | 'recommendation' | 'highlight'
    title: str
    detail: str


def generate_insights(df: pd.DataFrame) -> list[Insight]:
    if df.empty:
        return []
    insights: list[Insight] = []

    # MoM trend
    monthly = df.groupby("month")["revenue"].sum().sort_index()
    if len(monthly) >= 2:
        last, prev = monthly.iloc[-1], monthly.iloc[-2]
        delta = (last - prev) / max(prev, 1) * 100
        direction = "up" if delta >= 0 else "down"
        insights.append(Insight(
            "trend",
            f"Revenue {direction} {abs(delta):.1f}% MoM",
            f"{monthly.index[-2]} → {monthly.index[-1]}: "
            f"${prev/1000:.1f}K to ${last/1000:.1f}K",
        ))

    # Top region
    by_region = df.groupby("region")["revenue"].sum().sort_values(ascending=False)
    total = df["revenue"].sum()
    top_region = by_region.index[0]
    insights.append(Insight(
        "highlight",
        f"{top_region} leads all regions",
        f"{by_region.iloc[0]/total*100:.1f}% of total revenue "
        f"(${by_region.iloc[0]/1000:.0f}K)",
    ))

    # Anomaly via z-score
    revs = df["revenue"].to_numpy()
    z = (revs - revs.mean()) / (revs.std() or 1)
    anomalies = df[np.abs(z) > 3]
    if not anomalies.empty:
        a = anomalies.iloc[0]
        insights.append(Insight(
            "anomaly",
            f"{len(anomalies)} revenue anomal{'y' if len(anomalies)==1 else 'ies'} detected",
            f"e.g. {a['product']} in {a['region']} on {a['date']}: "
            f"${a['revenue']:,} (z > 3)",
        ))

    # Best product by profit
    by_product = df.groupby("product")["profit"].sum().sort_values(ascending=False)
    top_product = by_product.index[0]
    insights.append(Insight(
        "recommendation",
        f"Double down on {top_product}",
        f"Highest-profit product line — ${by_product.iloc[0]/1000:.0f}K profit. "
        f"Consider increasing marketing spend.",
    ))

    # Margin
    margin = (df["revenue"].sum() - df["cost"].sum()) / max(df["revenue"].sum(), 1) * 100
    insights.append(Insight(
        "recommendation",
        f"Gross margin at {margin:.1f}%",
        "Below industry benchmark (45%). Review pricing on Hardware lines."
        if margin < 45 else "Healthy margin — sustain current pricing strategy.",
    ))

    return insights
