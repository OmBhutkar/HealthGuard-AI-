"""
utils/charts.py
Plotly chart builders for health dashboards and analytics.
"""

import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np

COLORS = {
    "primary":   "#00C9A7",
    "secondary": "#845EC2",
    "danger":    "#FF6B6B",
    "warning":   "#FFC75F",
    "info":      "#4ECDC4",
    "bg":        "#0F1923",
    "card":      "#1A2535",
    "text":      "#E8F4FD",
}

LAYOUT_BASE = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color=COLORS["text"], family="Nunito"),
    margin=dict(l=10, r=10, t=40, b=10),
)


def vitals_line_chart(logs_df: pd.DataFrame, metric: str, title: str) -> go.Figure:
    if logs_df.empty or metric not in logs_df.columns:
        fig = go.Figure()
        fig.add_annotation(text="No data available", x=0.5, y=0.5, showarrow=False)
        fig.update_layout(**LAYOUT_BASE, title=title)
        return fig

    df = logs_df.sort_values("timestamp")
    normal = {
        "heart_rate": (60, 100),
        "blood_pressure_sys": (90, 120),
        "blood_pressure_dia": (60, 80),
        "temperature": (36.1, 37.2),
        "oxygen_saturation": (95, 100),
        "glucose_level": (70, 140),
    }

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["timestamp"], y=df[metric],
        mode="lines+markers",
        name=title,
        line=dict(color=COLORS["primary"], width=2.5),
        marker=dict(size=6, color=COLORS["primary"]),
        fill="tozeroy",
        fillcolor=f"rgba(0,201,167,0.08)"
    ))

    if metric in normal:
        lo, hi = normal[metric]
        fig.add_hrect(y0=lo, y1=hi, fillcolor="rgba(0,201,167,0.06)",
                      line_width=0, annotation_text="Normal", annotation_position="top right")

    fig.update_layout(**LAYOUT_BASE, title=title,
                      xaxis=dict(gridcolor="#1E2E40", showgrid=True),
                      yaxis=dict(gridcolor="#1E2E40", showgrid=True))
    return fig


def risk_gauge(score: float, label: str) -> go.Figure:
    color = COLORS["primary"] if score < 30 else (COLORS["warning"] if score < 60 else COLORS["danger"])
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        title={"text": f"Risk Score — {label}", "font": {"color": COLORS["text"], "size": 14}},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": COLORS["text"]},
            "bar": {"color": color},
            "steps": [
                {"range": [0, 30], "color": "rgba(0,201,167,0.15)"},
                {"range": [30, 60], "color": "rgba(255,199,95,0.15)"},
                {"range": [60, 100], "color": "rgba(255,107,107,0.15)"},
            ],
            "threshold": {"line": {"color": color, "width": 4}, "value": score}
        },
        number={"font": {"color": color, "size": 32}}
    ))
    fig.update_layout(**LAYOUT_BASE, height=250)
    return fig


def multi_vitals_radar(vitals: dict) -> go.Figure:
    metrics_map = {
        "Heart Rate":    ("heart_rate",         60, 100),
        "BP Systolic":   ("blood_pressure_sys",  90, 120),
        "BP Diastolic":  ("blood_pressure_dia",  60, 80),
        "Temperature":   ("temperature",         36.1, 37.2),
        "SpO2":          ("oxygen_saturation",   95, 100),
        "Glucose":       ("glucose_level",       70, 140),
    }

    categories, values_pct = [], []
    for label, (key, lo, hi) in metrics_map.items():
        val = vitals.get(key)
        if val is not None:
            pct = max(0, min(100, ((val - lo) / (hi - lo)) * 100)) if hi > lo else 50
            categories.append(label)
            values_pct.append(pct)

    if not categories:
        return go.Figure()

    fig = go.Figure(go.Scatterpolar(
        r=values_pct + [values_pct[0]],
        theta=categories + [categories[0]],
        fill="toself",
        line_color=COLORS["primary"],
        fillcolor="rgba(0,201,167,0.15)"
    ))
    fig.update_layout(
        **LAYOUT_BASE,
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(visible=True, range=[0, 100], gridcolor="#1E2E40"),
            angularaxis=dict(gridcolor="#1E2E40")
        ),
        title="Vital Signs Radar"
    )
    return fig


def risk_distribution_pie(logs_df: pd.DataFrame) -> go.Figure:
    if logs_df.empty or "risk_label" not in logs_df.columns:
        return go.Figure()
    counts = logs_df["risk_label"].value_counts()
    fig = go.Figure(go.Pie(
        labels=counts.index.tolist(),
        values=counts.values.tolist(),
        marker=dict(colors=[COLORS["primary"], COLORS["warning"], COLORS["danger"]]),
        hole=0.5,
        textinfo="label+percent"
    ))
    fig.update_layout(**LAYOUT_BASE, title="Risk Distribution",
                      showlegend=True,
                      legend=dict(font=dict(color=COLORS["text"])))
    return fig


def health_trend_bar(logs_df: pd.DataFrame) -> go.Figure:
    if logs_df.empty or "risk_score" not in logs_df.columns:
        return go.Figure()
    df = logs_df.tail(20).sort_values("timestamp")
    bar_colors = df["risk_score"].apply(
        lambda s: COLORS["primary"] if s < 30 else (COLORS["warning"] if s < 60 else COLORS["danger"])
    )
    fig = go.Figure(go.Bar(
        x=df["timestamp"], y=df["risk_score"],
        marker_color=bar_colors.tolist(),
        name="Risk Score"
    ))
    fig.update_layout(**LAYOUT_BASE, title="Risk Score Over Time",
                      xaxis=dict(gridcolor="#1E2E40"),
                      yaxis=dict(gridcolor="#1E2E40", range=[0, 100]))
    return fig


def patient_comparison_chart(all_logs_df: pd.DataFrame, patient_names: dict) -> go.Figure:
    """Bar chart comparing average risk scores across patients."""
    if all_logs_df.empty or "risk_score" not in all_logs_df.columns:
        return go.Figure()

    avg = all_logs_df.groupby("patient_id")["risk_score"].mean().reset_index()
    avg["name"] = avg["patient_id"].map(patient_names).fillna(avg["patient_id"])
    avg = avg.sort_values("risk_score", ascending=True)

    colors = avg["risk_score"].apply(
        lambda s: COLORS["primary"] if s < 30 else (COLORS["warning"] if s < 60 else COLORS["danger"])
    )

    fig = go.Figure(go.Bar(
        y=avg["name"], x=avg["risk_score"],
        orientation="h",
        marker_color=colors.tolist()
    ))
    fig.update_layout(**LAYOUT_BASE, title="Patient Risk Comparison",
                      xaxis=dict(range=[0, 100], gridcolor="#1E2E40"),
                      yaxis=dict(gridcolor="#1E2E40"))
    return fig
