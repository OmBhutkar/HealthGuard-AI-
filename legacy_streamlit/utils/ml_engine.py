"""
utils/ml_engine.py
AI/ML core: risk scoring, anomaly detection, trend analysis using scikit-learn.
"""

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression


# ── VITAL SIGN NORMAL RANGES ─────────────────────────────────────────────────

NORMAL_RANGES = {
    "heart_rate":           (60, 100),
    "blood_pressure_sys":   (90, 120),
    "blood_pressure_dia":   (60, 80),
    "temperature":          (36.1, 37.2),
    "oxygen_saturation":    (95, 100),
    "glucose_level":        (70, 140),
    "pain_level":           (0, 3),
}

WEIGHTS = {
    "heart_rate": 1.5,
    "blood_pressure_sys": 2.0,
    "blood_pressure_dia": 1.5,
    "temperature": 1.8,
    "oxygen_saturation": 2.5,
    "glucose_level": 1.6,
    "pain_level": 1.2,
}


def compute_risk_score(vitals: dict) -> tuple[float, str]:
    """
    Rule-based + weighted deviation risk scoring (0-100).
    Returns (score, label): label in ['Low Risk', 'Moderate Risk', 'High Risk']
    """
    score = 0.0
    total_weight = sum(WEIGHTS.values())

    for key, (low, high) in NORMAL_RANGES.items():
        val = vitals.get(key)
        if val is None:
            continue
        w = WEIGHTS.get(key, 1.0)
        if val < low:
            deviation = (low - val) / max(low, 1)
        elif val > high:
            deviation = (val - high) / max(high, 1)
        else:
            deviation = 0.0
        score += min(deviation * w * 20, 20)  # cap per metric at 20

    normalized = min((score / (total_weight * 20)) * 100, 100)

    if normalized < 30:
        label = "Low Risk"
    elif normalized < 60:
        label = "Moderate Risk"
    else:
        label = "High Risk"

    return round(normalized, 2), label


def detect_anomalies(logs_df: pd.DataFrame) -> pd.DataFrame:
    """
    Use Isolation Forest to flag anomalous health log entries.
    Returns df with added 'anomaly' column: True = anomaly.
    """
    feature_cols = [
        "heart_rate", "blood_pressure_sys", "blood_pressure_dia",
        "temperature", "oxygen_saturation", "glucose_level"
    ]
    available = [c for c in feature_cols if c in logs_df.columns]
    if len(available) < 2 or len(logs_df) < 5:
        logs_df["anomaly"] = False
        return logs_df

    X = logs_df[available].fillna(logs_df[available].mean())
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = IsolationForest(contamination=0.1, random_state=42)
    preds = model.fit_predict(X_scaled)
    logs_df = logs_df.copy()
    logs_df["anomaly"] = preds == -1
    return logs_df


def trend_analysis(logs_df: pd.DataFrame, metric: str) -> dict:
    """
    Linear regression trend for a given metric over time.
    Returns slope, direction, and percent change.
    """
    if metric not in logs_df.columns or len(logs_df) < 3:
        return {"direction": "insufficient data", "slope": 0, "pct_change": 0}

    series = logs_df[metric].dropna().reset_index(drop=True)
    X = np.arange(len(series)).reshape(-1, 1)
    y = series.values

    model = LinearRegression()
    model.fit(X, y)
    slope = model.coef_[0]
    pct_change = ((series.iloc[-1] - series.iloc[0]) / max(abs(series.iloc[0]), 1)) * 100

    direction = "stable"
    if slope > 0.5:
        direction = "increasing"
    elif slope < -0.5:
        direction = "decreasing"

    return {
        "direction": direction,
        "slope": round(float(slope), 3),
        "pct_change": round(float(pct_change), 2)
    }


def generate_risk_triggers(vitals: dict, score: float, label: str) -> list[str]:
    """
    Rule-based triggers that explain WHY a risk score was assigned.
    """
    triggers = []
    for key, (low, high) in NORMAL_RANGES.items():
        val = vitals.get(key)
        if val is None:
            continue
        name = key.replace("_", " ").title()
        if val < low:
            triggers.append(f"⚠️ {name} is LOW ({val} < {low})")
        elif val > high:
            triggers.append(f"⚠️ {name} is HIGH ({val} > {high})")
    if not triggers:
        triggers.append("✅ All vitals within normal range")
    return triggers


def get_vitals_summary(logs_df: pd.DataFrame) -> dict:
    """
    Compute mean, std, min, max for each vital metric.
    """
    metrics = [
        "heart_rate", "blood_pressure_sys", "blood_pressure_dia",
        "temperature", "oxygen_saturation", "glucose_level", "weight"
    ]
    summary = {}
    for m in metrics:
        if m in logs_df.columns and logs_df[m].notna().sum() > 0:
            summary[m] = {
                "mean": round(logs_df[m].mean(), 2),
                "std":  round(logs_df[m].std(), 2),
                "min":  round(logs_df[m].min(), 2),
                "max":  round(logs_df[m].max(), 2),
            }
    return summary


def patient_health_score(logs_df: pd.DataFrame) -> float:
    """
    Overall health score 0-100 based on average risk scores (inverted).
    """
    if logs_df.empty or "risk_score" not in logs_df.columns:
        return 75.0
    avg_risk = logs_df["risk_score"].mean()
    return round(max(0, 100 - avg_risk), 1)
