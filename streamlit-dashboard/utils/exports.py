"""Simple branded PDF report using reportlab."""
from __future__ import annotations
import io
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
)


def build_pdf_report(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                             leftMargin=2*cm, rightMargin=2*cm,
                             topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="LumenH1", parent=styles["Title"],
                               textColor=HexColor("#4F46E5"), fontSize=22,
                               spaceAfter=4))
    styles.add(ParagraphStyle(name="LumenSub", parent=styles["Normal"],
                               textColor=HexColor("#64748B"), fontSize=10,
                               spaceAfter=18))

    story = [
        Paragraph("Lumen Analytics — Executive Report", styles["LumenH1"]),
        Paragraph(f"Generated for {len(df):,} rows of data", styles["LumenSub"]),
    ]

    # KPI table (safe access when columns may be missing)
    def _safe_sum(col):
        if col in df.columns:
            return pd.to_numeric(df[col], errors="coerce").sum()
        return None

    def _safe_mean(col):
        if col in df.columns:
            return pd.to_numeric(df[col], errors="coerce").mean()
        return None

    total_revenue = _safe_sum("revenue")
    total_profit = _safe_sum("profit")
    avg_deal = _safe_mean("revenue")
    gross_margin = None
    if total_revenue and total_revenue > 0 and total_profit is not None:
        gross_margin = (total_profit / total_revenue) * 100

    def _fmt_money(v):
        return f"Rs. {v:,.0f}" if v is not None and not pd.isna(v) else "N/A"

    def _fmt_percent(v):
        return f"{v:.1f}%" if v is not None and not pd.isna(v) else "N/A"

    kpis = [
        ["Total revenue", _fmt_money(total_revenue)],
        ["Total profit", _fmt_money(total_profit)],
        ["Gross margin", _fmt_percent(gross_margin)],
        ["Avg deal size", _fmt_money(avg_deal)],
    ]
    t = Table(kpis, colWidths=[6*cm, 6*cm])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, HexColor("#E2E8F0")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 0), (0, -1), HexColor("#0F172A")),
        ("TEXTCOLOR", (1, 0), (1, -1), HexColor("#4F46E5")),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(t)
    story.append(Spacer(1, 24))

    # Top regions table (only if data present)
    rt = None
    if "region" in df.columns and "revenue" in df.columns:
        by_region = df.groupby("region")["revenue"].sum().sort_values(ascending=False)
        if not by_region.empty:
            region_data = [["Region", "Revenue", "Share"]]
            total = by_region.sum()
            for reg, val in by_region.items():
                region_data.append([reg, _fmt_money(val), f"{val/total*100:.1f}%"])
            rt = Table(region_data, colWidths=[5*cm, 5*cm, 4*cm])
    if rt is not None:
        rt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#4F46E5")),
            ("TEXTCOLOR", (0, 0), (-1, 0), HexColor("#FFFFFF")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, HexColor("#E2E8F0")),
            ("BOX", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
    story.append(Paragraph("<b>Revenue by region</b>", styles["Heading3"]))
    story.append(Spacer(1, 8))
    if rt is not None:
        story.append(rt)
    else:
        # Fallback: list top categorical breakdowns if revenue/region not available
        fallbacks = []
        if "product" in df.columns:
            top_products = df["product"].value_counts().head(5)
            fallbacks.append(["Top products", ", ".join([f"{i} ({c})" for i, c in zip(top_products.index, top_products.values)])])
        if "customer_segment" in df.columns:
            segs = df["customer_segment"].value_counts().head(5)
            fallbacks.append(["Top segments", ", ".join([f"{i} ({c})" for i, c in zip(segs.index, segs.values)])])
        if fallbacks:
            ft = Table([["Metric", "Value"]] + fallbacks, colWidths=[6*cm, 8*cm])
            ft.setStyle(TableStyle([
                ("BOX", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, HexColor("#E2E8F0")),
            ]))
            story.append(ft)
        else:
            story.append(Paragraph("No regional revenue or product/segment breakdown available for this dataset.", styles["Normal"]))

    doc.build(story)
    buf.seek(0)
    return buf.getvalue()
