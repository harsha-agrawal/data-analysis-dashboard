"""
utils/nlp_engine.py
===================
Standalone NLP query engine for Lumen Analytics.
Converts natural language questions into structured QueryPlan objects,
executes them against a pandas DataFrame, selects charts, and generates insights.

No SQL is ever executed — all filtering/aggregation is done via pandas,
making SQL injection impossible by design.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

# ── Constants ────────────────────────────────────────────────────────────────

ALLOWED_COLUMNS = {
    "date", "month", "region", "product", "category",
    "customer_segment", "units", "revenue", "cost", "profit",
}

NUMERIC_COLUMNS = {"units", "revenue", "cost", "profit"}

AGG_VERBS = {
    "total": "sum", "sum": "sum", "summed": "sum",
    "average": "mean", "avg": "mean", "mean": "mean",
    "maximum": "max", "max": "max", "highest": "max", "top": "max",
    "minimum": "min", "min": "min", "lowest": "min",
    "count": "count", "number": "count", "how many": "count",
}

CHART_HINTS = {
    "trend": "line", "over time": "line", "monthly": "line", "daily": "line",
    "by month": "line", "growth": "line",
    "breakdown": "bar", "by region": "bar", "by product": "bar",
    "by category": "bar", "by segment": "bar", "compare": "bar",
    "share": "pie", "mix": "pie", "proportion": "pie", "distribution": "pie",
    "total": "metric", "overall": "metric", "single": "metric",
}

SUGGESTION_QUERIES = [
    "Show total revenue by state",
    "Top 5 crops by production",
    "Monthly revenue trend this year",
    "Revenue breakdown by district",
    "Average production by farmer type",
    "Compare revenue and profit by mandi",
]


# ── Data Model ───────────────────────────────────────────────────────────────

@dataclass
class QueryPlan:
    """Validated, structured representation of a natural-language query."""
    question:    str               = ""
    filters:     Dict[str, Any]    = field(default_factory=dict)
    date_range:  Optional[tuple]   = None   # (start_date_str, end_date_str)
    groupby:     List[str]         = field(default_factory=list)
    agg_column:  str               = "revenue"
    agg_func:    str               = "sum"
    sort_desc:   bool              = True
    limit:       int               = 100
    chart_type:  str               = "bar"
    explanation: str               = ""
    is_valid:    bool              = True
    error:       str               = ""

    def to_dict(self) -> dict:
        return {
            "question":   self.question,
            "filters":    self.filters,
            "date_range": list(self.date_range) if self.date_range else None,
            "groupby":    self.groupby,
            "agg_column": self.agg_column,
            "agg_func":   self.agg_func,
            "sort_desc":  self.sort_desc,
            "limit":      self.limit,
            "chart_type": self.chart_type,
            "explanation":self.explanation,
            "is_valid":   self.is_valid,
        }


# ── Rule-Based Parser ────────────────────────────────────────────────────────

class RuleBasedParser:
    """
    Regex + keyword parser that handles common analytical queries without
    needing an LLM.  Handles:
      - Date ranges: "last N days/weeks/months", "this month/year"
      - Region/product/category/segment filters (value matching against known lists)
      - Groupby: "by <column>"
      - Aggregation verbs: total, average, max, top N
      - Numeric column selection: revenue, profit, units, cost
    """

    # Known domain values (lower-cased for matching)
    _REGIONS   = {
        "mumbai, maharashtra", "bengaluru, karnataka", "chennai, tamil nadu", "ahmedabad, gujarat", "new delhi, delhi", 
        "kolkata, west bengal", "lucknow, uttar pradesh", "hyderabad, telangana", "jaipur, rajasthan", "amritsar, punjab", 
        "kochi, kerala", "bhopal, madhya pradesh",
        "mumbai", "maharashtra", "bengaluru", "karnataka", "chennai", "tamil nadu", "ahmedabad", "gujarat", "delhi", "new delhi",
        "kolkata", "west bengal", "lucknow", "uttar pradesh", "hyderabad", "telangana", "jaipur", "rajasthan", "amritsar", "punjab",
        "kochi", "kerala", "bhopal", "madhya pradesh"
    }
    _SEGMENTS  = {"enterprise", "mid-market", "smb", "consumer", "farmer", "marginal", "small", "large"}
    _CATEGORIES = {"energy", "technology", "finance", "telecom", "fmcg", "engineering"}
    _PRODUCTS  = {
        "reliance industries", "reliance", "tcs", "hdfc bank", "hdfc", "infosys", "icici bank", "icici", "sbi",
        "bharti airtel", "airtel", "itc limited", "itc", "l&t", "hul", "hindustan unilever"
    }

    # ── date range helpers ────────────────────────────────────────────────────

    @staticmethod
    def _parse_date_range(text: str) -> Optional[tuple]:
        text_l = text.lower()
        today  = datetime.today()

        # "last N days / weeks / months"
        m = re.search(r"last\s+(\d+)\s+(day|week|month)s?", text_l)
        if m:
            n, unit = int(m.group(1)), m.group(2)
            delta = {"day": n, "week": n * 7, "month": n * 30}[unit]
            start = (today - timedelta(days=delta)).strftime("%Y-%m-%d")
            end   = today.strftime("%Y-%m-%d")
            return start, end

        # "this month"
        if "this month" in text_l:
            start = today.replace(day=1).strftime("%Y-%m-%d")
            return start, today.strftime("%Y-%m-%d")

        # "this year"
        if "this year" in text_l:
            start = today.replace(month=1, day=1).strftime("%Y-%m-%d")
            return start, today.strftime("%Y-%m-%d")

        # "last month"
        if "last month" in text_l:
            first_this = today.replace(day=1)
            last_m_end = first_this - timedelta(days=1)
            last_m_start = last_m_end.replace(day=1)
            return last_m_start.strftime("%Y-%m-%d"), last_m_end.strftime("%Y-%m-%d")

        return None

    # ── aggregation verb ──────────────────────────────────────────────────────

    @staticmethod
    def _parse_agg(text: str) -> tuple[str, str]:
        text_l = text.lower()
        for phrase, func in AGG_VERBS.items():
            if phrase in text_l:
                return func, func
        return "sum", "sum"

    # ── numeric column ────────────────────────────────────────────────────────

    @staticmethod
    def _parse_measure(text: str) -> str:
        text_l = text.lower()
        if "profit" in text_l or "margin" in text_l:
            return "profit"
        if "cost" in text_l or "expense" in text_l:
            return "cost"
        if "unit" in text_l or "qty" in text_l or "quantity" in text_l or "area" in text_l or "production" in text_l:
            return "units"
        return "revenue"

    # ── groupby ───────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_groupby(text: str) -> List[str]:
        text_l = text.lower()
        groups = []
        col_map = {
            "region":   "region",
            "state":    "region",
            "district": "region",
            "market":   "region",
            "mandi":    "region",
            "location": "region",
            "product":  "product",
            "crop":     "product",
            "item":     "product",
            "category": "category",
            "class":    "category",
            "season":   "category",
            "segment":  "customer_segment",
            "type":     "customer_segment",
            "month":    "month",
            "date":     "date",
            "year":     "month",
        }
        # "by <col>" pattern
        m = re.findall(r"\bby\s+(\w+)", text_l)
        for token in m:
            if token in col_map:
                groups.append(col_map[token])
        # standalone column mentions
        if not groups:
            for kw, col in col_map.items():
                if re.search(rf"\b{kw}\b", text_l) and col not in groups:
                    groups.append(col)
        # default groupby
        if not groups:
            groups = ["region"]
        return groups

    # ── filters ───────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_filters(text: str) -> dict:
        text_l = text.lower()
        filters: dict = {}

        for val in RuleBasedParser._REGIONS:
            if val in text_l:
                # Try to get the properly-cased value
                filters["region"] = val.title()
                break
        for val in RuleBasedParser._SEGMENTS:
            if val in text_l:
                filters["customer_segment"] = val.title()
                break
        for val in RuleBasedParser._CATEGORIES:
            if val in text_l:
                filters["category"] = val.title()
                break
        for val in RuleBasedParser._PRODUCTS:
            if val in text_l:
                filters["product"] = val.title()
                break
        return filters

    # ── limit ─────────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_limit(text: str) -> int:
        m = re.search(r"\btop\s+(\d+)\b", text.lower())
        return int(m.group(1)) if m else 100

    # ── chart type ────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_chart(text: str, groupby: List[str]) -> str:
        text_l = text.lower()
        for hint, chart in CHART_HINTS.items():
            if hint in text_l:
                return chart
        # heuristic: time groupby → line
        if groupby and groupby[0] in ("month", "date"):
            return "line"
        if len(groupby) == 0:
            return "metric"
        return "bar"

    # ── main entry point ──────────────────────────────────────────────────────

    def parse(self, question: str) -> QueryPlan:
        date_range = self._parse_date_range(question)
        agg_func, _ = self._parse_agg(question)
        measure    = self._parse_measure(question)
        groupby    = self._parse_groupby(question)
        filters    = self._parse_filters(question)
        limit      = self._parse_limit(question)
        chart      = self._parse_chart(question, groupby)

        parts = []
        if filters:
            parts.append(f"filtered to {', '.join(f'{k}={v}' for k,v in filters.items())}")
        if date_range:
            parts.append(f"date range {date_range[0]} → {date_range[1]}")
        if groupby:
            parts.append(f"grouped by {', '.join(groupby)}")
        parts.append(f"{agg_func}({measure})")
        explanation = "Query: " + " | ".join(parts)

        return QueryPlan(
            question=question,
            filters=filters,
            date_range=date_range,
            groupby=groupby,
            agg_column=measure,
            agg_func=agg_func,
            sort_desc=True,
            limit=min(limit, 5000),
            chart_type=chart,
            explanation=explanation,
            is_valid=True,
        )


# ── LLM Parser ───────────────────────────────────────────────────────────────

OPENAI_SYSTEM_PROMPT = """
You are a BI Data Assistant for 'Lumen Analytics'.
Convert the user's natural-language question into a structured JSON query plan.

Available dataset columns (and their synonyms):
  - date (YYYY-MM-DD)
  - month (YYYY-MM) [Synonyms: year, season]
  - region [Synonyms: state, district, market, mandi, location]
  - product [Synonyms: crop, item, variety]
  - category [Synonyms: class]
  - customer_segment [Synonyms: segment, type, farmer_type]
  - units [Synonyms: qty, quantity, area, production, acreage]
  - revenue [Synonyms: sales, amount, value]
  - cost [Synonyms: expense, cogs]
  - profit [Synonyms: margin, net_income]

Return ONLY valid JSON in this exact schema:
{
  "explanation": "one-line summary of what this query does",
  "filters": {"column": "exact_value"},
  "date_range": ["YYYY-MM-DD", "YYYY-MM-DD"] or null,
  "groupby": ["col1"],
  "agg_column": "revenue",
  "agg_func": "sum",
  "sort_desc": true,
  "limit": 100,
  "chart_type": "bar" | "line" | "pie" | "metric",
  "is_valid": true
}

Rules:
- Only use columns listed above. Unknown columns → set is_valid=false.
- date_range uses today as reference for relative phrases like "last 30 days".
- chart_type: line for time series, pie for proportions, metric for single values, bar otherwise.
- If the question is unrelated to data, set is_valid=false.
"""


def parse_with_llm(question: str) -> QueryPlan:
    """Use OpenAI GPT to parse the question into a QueryPlan."""
    import json, os
    from openai import OpenAI

    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))
    today  = datetime.today().strftime("%Y-%m-%d")

    resp = client.chat.completions.create(
        model="gpt-3.5-turbo-1106",
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": OPENAI_SYSTEM_PROMPT},
            {"role": "user",   "content": f"Today is {today}. Question: {question}"},
        ],
        temperature=0,
        max_tokens=512,
    )

    raw  = json.loads(resp.choices[0].message.content)

    if not raw.get("is_valid", True):
        return QueryPlan(question=question, is_valid=False,
                         explanation=raw.get("explanation", "Query not understood."))

    dr = raw.get("date_range")
    return QueryPlan(
        question    = question,
        filters     = raw.get("filters", {}),
        date_range  = tuple(dr) if dr else None,
        groupby     = raw.get("groupby", []),
        agg_column  = raw.get("agg_column", "revenue"),
        agg_func    = raw.get("agg_func", "sum"),
        sort_desc   = raw.get("sort_desc", True),
        limit       = min(int(raw.get("limit", 100)), 5000),
        chart_type  = raw.get("chart_type", "bar"),
        explanation = raw.get("explanation", ""),
        is_valid    = True,
    )


# ── Query Validator ──────────────────────────────────────────────────────────

class QueryValidator:
    """
    Validates a QueryPlan against a whitelist of allowed columns.
    Raises ValueError with a user-friendly message on any violation.
    """

    def validate(self, plan: QueryPlan) -> QueryPlan:
        # Filter columns
        for col in plan.filters:
            if col not in ALLOWED_COLUMNS:
                raise ValueError(
                    f"Unknown column '{col}'. Allowed: {sorted(ALLOWED_COLUMNS)}"
                )
        # Groupby columns
        for col in plan.groupby:
            if col not in ALLOWED_COLUMNS:
                raise ValueError(
                    f"Unknown groupby column '{col}'. Allowed: {sorted(ALLOWED_COLUMNS)}"
                )
        # Agg column
        if plan.agg_column not in ALLOWED_COLUMNS:
            plan.agg_column = "revenue"   # safe default
        if plan.agg_column not in NUMERIC_COLUMNS:
            plan.agg_column = "revenue"

        # Row limit
        plan.limit = min(plan.limit, 5000)

        # Chart type
        if plan.chart_type not in ("bar", "line", "pie", "metric", "table"):
            plan.chart_type = "bar"

        return plan


# ── Pandas Executor ───────────────────────────────────────────────────────────

class PandasExecutor:
    """Executes a validated QueryPlan against a pandas DataFrame."""

    def execute(self, df: pd.DataFrame, plan: QueryPlan) -> pd.DataFrame:
        result = df.copy()

        # 1. Column filters (exact match, case-insensitive)
        for col, val in plan.filters.items():
            if col in result.columns:
                result = result[
                    result[col].astype(str).str.lower() == str(val).lower()
                ]

        # 2. Date range filter
        if plan.date_range and "date" in result.columns:
            try:
                result["_date_parsed"] = pd.to_datetime(result["date"], errors="coerce")
                start = pd.to_datetime(plan.date_range[0])
                end   = pd.to_datetime(plan.date_range[1])
                result = result[
                    result["_date_parsed"].between(start, end, inclusive="both")
                ]
                result = result.drop(columns=["_date_parsed"])
            except Exception:
                pass

        # 3. Groupby + aggregation
        groupby = [g for g in plan.groupby if g in result.columns]
        agg_col = plan.agg_column if plan.agg_column in result.columns else "revenue"

        if groupby:
            result = (
                result.groupby(groupby, as_index=False)[agg_col]
                .agg(plan.agg_func)
                .rename(columns={agg_col: f"{plan.agg_func}_{agg_col}"})
            )
            agg_col = f"{plan.agg_func}_{agg_col}"
        else:
            # Single aggregate value
            val = result[agg_col].agg(plan.agg_func) if agg_col in result.columns else 0
            result = pd.DataFrame([{agg_col: round(float(val), 2)}])
            agg_col = agg_col

        # 4. Sort
        sort_col = agg_col if agg_col in result.columns else result.columns[-1]
        if sort_col in result.columns and pd.api.types.is_numeric_dtype(result[sort_col]):
            result = result.sort_values(sort_col, ascending=not plan.sort_desc)

        # 5. Limit
        result = result.head(plan.limit)

        return result.reset_index(drop=True)


# ── Chart Selector ────────────────────────────────────────────────────────────

class ChartSelector:
    """Determines the best chart type and config from the result shape."""

    def select(self, result: pd.DataFrame, plan: QueryPlan) -> tuple[str, dict]:
        """Returns (chart_type, chart_config)."""
        cols = list(result.columns)
        numeric = [c for c in cols if pd.api.types.is_numeric_dtype(result[c])]
        categorical = [c for c in cols if c not in numeric]

        chart_type = plan.chart_type

        # Override heuristics for single-row results
        if len(result) == 1 and len(numeric) == 1:
            chart_type = "metric"

        # Time-series override
        if categorical and categorical[0] in ("month", "date"):
            chart_type = "line"

        # Pie: only when small number of categories
        if chart_type == "pie" and len(result) > 10:
            chart_type = "bar"

        x = categorical[0]  if categorical else (cols[0] if cols else "index")
        y = numeric[0]      if numeric     else (cols[-1] if cols else "value")

        title_map = {
            "bar":    f"{plan.agg_func.title()} of {plan.agg_column} by {x}",
            "line":   f"{plan.agg_column.title()} trend over {x}",
            "pie":    f"{plan.agg_column.title()} share by {x}",
            "metric": f"Total {plan.agg_column.title()}",
        }

        config = {
            "x":     x,
            "y":     y,
            "title": title_map.get(chart_type, plan.explanation),
        }
        return chart_type, config


# ── Insight Generator ─────────────────────────────────────────────────────────

class InsightGenerator:
    """Produces 3 bullet-point insights from the result DataFrame."""

    def generate(self, result: pd.DataFrame, plan: QueryPlan) -> List[str]:
        insights: List[str] = []
        if result.empty:
            return ["No data matched your query — try adjusting the filters."]

        cols    = list(result.columns)
        numeric = [c for c in cols if pd.api.types.is_numeric_dtype(result[c])]
        categ   = [c for c in cols if c not in numeric]
        y_col   = numeric[0]  if numeric  else None
        x_col   = categ[0]    if categ    else None

        # 1. Top performer
        if x_col and y_col and len(result) > 1:
            top_row = result.loc[result[y_col].idxmax()]
            top_val = top_row[y_col]
            top_lbl = top_row[x_col]
            pct = (top_val / result[y_col].sum() * 100) if result[y_col].sum() else 0
            insights.append(
                f"🏆 **{top_lbl}** leads with **${top_val:,.0f}** "
                f"({pct:.1f}% of total)."
            )

        # 2. Bottom performer or total
        if y_col:
            total = result[y_col].sum()
            if x_col and len(result) > 1:
                bot_row = result.loc[result[y_col].idxmin()]
                bot_val = bot_row[y_col]
                bot_lbl = bot_row[x_col]
                insights.append(
                    f"📉 Lowest: **{bot_lbl}** at **${bot_val:,.0f}**. "
                    f"Overall total: **${total:,.0f}**."
                )
            else:
                insights.append(f"💰 Grand total: **${total:,.0f}**.")

        # 3. Trend or spread
        if y_col and len(result) >= 3:
            std  = result[y_col].std()
            mean = result[y_col].mean()
            cv   = std / mean if mean else 0
            if cv > 0.5:
                insights.append(
                    f"⚡ High variability detected (CV={cv:.2f}) — "
                    "significant spread across categories."
                )
            else:
                insights.append(
                    f"📊 Distribution is relatively uniform (CV={cv:.2f}) "
                    "across all groups."
                )
        elif y_col and len(result) == 2 and x_col:
            a, b = result[y_col].iloc[0], result[y_col].iloc[1]
            delta_pct = ((a - b) / b * 100) if b else 0
            insights.append(
                f"📈 {result[x_col].iloc[0]} is **{abs(delta_pct):.1f}%** "
                f"{'higher' if delta_pct > 0 else 'lower'} than {result[x_col].iloc[1]}."
            )

        # Pad to exactly 3
        while len(insights) < 3:
            if y_col:
                mean = result[y_col].mean()
                insights.append(f"📌 Average {y_col}: **${mean:,.0f}** across {len(result)} records.")
            else:
                insights.append(f"📌 Query returned {len(result)} records.")

        return insights[:3]


# ── High-level pipeline function ──────────────────────────────────────────────

def run_nlp_pipeline(
    question: str,
    df: pd.DataFrame,
    use_llm: bool = True,
) -> dict:
    """
    End-to-end pipeline:
      question + DataFrame → {data, chart_type, chart_config, insights, explanation, plan, is_valid}
    """
    # 1. Parse
    plan: QueryPlan
    try:
        if use_llm:
            import os
            if os.environ.get("OPENAI_API_KEY"):
                plan = parse_with_llm(question)
            else:
                plan = RuleBasedParser().parse(question)
        else:
            plan = RuleBasedParser().parse(question)
    except Exception as exc:
        plan = RuleBasedParser().parse(question)
        plan.explanation += f" (LLM fallback: {exc})"

    if not plan.is_valid:
        return {
            "is_valid":    False,
            "explanation": plan.explanation or "Query not understood.",
            "data":        [],
            "chart_type":  "metric",
            "chart_config":{},
            "insights":    [],
            "plan":        plan.to_dict(),
            "row_count":   0,
        }

    # 2. Validate
    try:
        plan = QueryValidator().validate(plan)
    except ValueError as exc:
        return {
            "is_valid":    False,
            "explanation": str(exc),
            "data":        [],
            "chart_type":  "metric",
            "chart_config":{},
            "insights":    [],
            "plan":        plan.to_dict(),
            "row_count":   0,
        }

    # 3. Execute
    result = PandasExecutor().execute(df, plan)

    # 4. Chart
    chart_type, chart_config = ChartSelector().select(result, plan)

    # 5. Insights
    insights = InsightGenerator().generate(result, plan)

    return {
        "is_valid":    True,
        "explanation": plan.explanation,
        "data":        result.to_dict(orient="records"),
        "chart_type":  chart_type,
        "chart_config":chart_config,
        "insights":    insights,
        "plan":        plan.to_dict(),
        "row_count":   len(result),
    }
