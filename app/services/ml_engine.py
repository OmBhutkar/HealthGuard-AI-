"""
AI/ML core: risk scoring, anomaly detection (Isolation Forest), trend analysis (Linear Regression).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

# metric -> (label, unit, normal_low, normal_high)
VITALS = {
    "heart_rate":         ("Heart Rate", "bpm", 60, 100),
    "blood_pressure_sys": ("Systolic BP", "mmHg", 90, 120),
    "blood_pressure_dia": ("Diastolic BP", "mmHg", 60, 80),
    "temperature":        ("Temperature", "°C", 36.1, 37.2),
    "oxygen_saturation":  ("SpO₂", "%", 95, 100),
    "glucose_level":      ("Glucose", "mg/dL", 70, 140),
    "pain_level":         ("Pain Level", "/10", 0, 3),
}

# Relative importance of each vital in the overall score.
WEIGHTS = {
    "heart_rate": 1.5, "blood_pressure_sys": 2.0, "blood_pressure_dia": 1.5,
    "temperature": 1.8, "oxygen_saturation": 2.5, "glucose_level": 1.6, "pain_level": 1.2,
}

# Absolute deviation outside the normal range at which a vital is considered critical
# (severity = 1.0). E.g. SpO2 at 95 - 10 = 85% is critical; temperature 37.2 + 2.0 = 39.2 °C.
CRITICAL_DEVIATION = {
    "heart_rate":         (25, 50),   # (below low, above high)
    "blood_pressure_sys": (20, 60),
    "blood_pressure_dia": (20, 40),
    "temperature":        (2.0, 2.0),
    "oxygen_saturation":  (10, 1),
    "glucose_level":      (30, 160),
    "pain_level":         (1, 7),
}

TREND_METRICS = ["heart_rate", "blood_pressure_sys", "blood_pressure_dia",
                 "temperature", "oxygen_saturation", "glucose_level", "weight", "risk_score"]

ANOMALY_FEATURES = ["heart_rate", "blood_pressure_sys", "blood_pressure_dia",
                    "temperature", "oxygen_saturation", "glucose_level"]

RISK_LABELS = ("Low Risk", "Moderate Risk", "High Risk")


def risk_label_for(score: float) -> str:
    if score < 30:
        return "Low Risk"
    if score < 60:
        return "Moderate Risk"
    return "High Risk"


def _num(v) -> float | None:
    try:
        f = float(v)
        return None if np.isnan(f) else f
    except (TypeError, ValueError):
        return None


def vital_severities(vitals: dict) -> dict[str, float]:
    """Severity 0..1 per vital: 0 = within normal range, 1 = critical."""
    out = {}
    for key, (_, _, low, high) in VITALS.items():
        val = _num(vitals.get(key))
        if val is None:
            continue
        crit_low, crit_high = CRITICAL_DEVIATION[key]
        if val < low:
            sev = (low - val) / crit_low
        elif val > high:
            sev = (val - high) / crit_high
        else:
            sev = 0.0
        out[key] = round(min(sev, 1.0), 4)
    return out


def compute_risk_score(vitals: dict) -> tuple[float, str]:
    """
    Risk score 0-100 blending the single worst vital (so one critical reading is enough to flag
    a patient) with the weighted average of all vitals (so several mild deviations add up).
        score = 100 * (0.65 * max_severity + 0.35 * weighted_mean_severity)
    """
    sev = vital_severities(vitals)
    if not sev:
        return 0.0, "Low Risk"
    peak = max(sev.values())
    total_w = sum(WEIGHTS[k] for k in sev)
    mean = sum(WEIGHTS[k] * s for k, s in sev.items()) / total_w
    score = round(min(100.0, 100 * (0.65 * peak + 0.35 * mean)), 1)
    return score, risk_label_for(score)


def generate_risk_triggers(vitals: dict) -> list[dict]:
    """Explain WHY a score was assigned: one entry per out-of-range vital."""
    sev = vital_severities(vitals)
    triggers = []
    for key, (label, unit, low, high) in VITALS.items():
        val = _num(vitals.get(key))
        if val is None or sev.get(key, 0) == 0:
            continue
        direction = "low" if val < low else "high"
        s = sev[key]
        level = "high" if s >= 0.6 else ("moderate" if s >= 0.25 else "low")
        bound = low if direction == "low" else high
        triggers.append({
            "metric": key,
            "label": label,
            "value": val,
            "unit": unit,
            "direction": direction,
            "severity": s,
            "level": level,
            "message": f"{label} is {direction.upper()} ({_fmt(val)} {unit}; normal {_fmt(low)}–{_fmt(high)})",
            "bound": bound,
        })
    triggers.sort(key=lambda t: -t["severity"])
    return triggers


def triggers_text(triggers: list[dict]) -> str:
    if not triggers:
        return "All vitals within normal range"
    return " | ".join(t["message"] for t in triggers)


def _fmt(v: float) -> str:
    return f"{v:g}"


def logs_frame(logs: list[dict]) -> pd.DataFrame:
    """Chronological (oldest first) DataFrame of health logs with numeric vitals."""
    if not logs:
        return pd.DataFrame()
    df = pd.DataFrame(logs)
    for c in TREND_METRICS + ["pain_level"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["_ts"] = pd.to_datetime(df["timestamp"], errors="coerce")
    return df.sort_values("_ts", kind="stable").reset_index(drop=True)


def detect_anomalies(logs: list[dict], contamination: float = 0.1) -> set[str]:
    """Isolation Forest over standardised vitals. Returns the set of anomalous log_ids."""
    df = logs_frame(logs)
    if len(df) < 8:
        return set()
    cols = [c for c in ANOMALY_FEATURES if c in df.columns and df[c].notna().any()]
    if len(cols) < 2:
        return set()
    X = df[cols].fillna(df[cols].mean())
    if (X.std(ddof=0) == 0).all():
        return set()
    X_scaled = StandardScaler().fit_transform(X)
    preds = IsolationForest(contamination=contamination, random_state=42, n_estimators=150).fit_predict(X_scaled)
    return set(df.loc[preds == -1, "log_id"].astype(str))


def trend_analysis(logs: list[dict] | pd.DataFrame, metric: str) -> dict:
    """Linear regression of a metric over chronological readings."""
    df = logs if isinstance(logs, pd.DataFrame) else logs_frame(logs)
    if df.empty or metric not in df.columns:
        return {"metric": metric, "direction": "insufficient data", "slope": 0.0, "pct_change": 0.0, "n": 0}
    series = df[metric].dropna().reset_index(drop=True)
    if len(series) < 3:
        return {"metric": metric, "direction": "insufficient data", "slope": 0.0, "pct_change": 0.0, "n": len(series)}

    X = np.arange(len(series)).reshape(-1, 1)
    slope = float(LinearRegression().fit(X, series.values).coef_[0])
    first, last = float(series.iloc[0]), float(series.iloc[-1])
    pct = (last - first) / max(abs(first), 1) * 100

    # Direction threshold relative to the metric's typical magnitude (0.5% of mean per reading)
    threshold = max(abs(float(series.mean())) * 0.005, 0.05)
    direction = "stable"
    if slope > threshold:
        direction = "increasing"
    elif slope < -threshold:
        direction = "decreasing"

    return {"metric": metric, "direction": direction, "slope": round(slope, 3),
            "pct_change": round(pct, 2), "n": int(len(series))}


def trend_report(logs: list[dict]) -> dict[str, dict]:
    df = logs_frame(logs)
    return {m: trend_analysis(df, m) for m in TREND_METRICS}


def vitals_summary(logs: list[dict]) -> dict[str, dict]:
    df = logs_frame(logs)
    out = {}
    for m in TREND_METRICS:
        if m in df.columns and df[m].notna().sum() > 0:
            s = df[m].dropna()
            out[m] = {
                "mean": round(float(s.mean()), 2),
                "std": round(float(s.std()), 2) if len(s) > 1 else 0.0,
                "min": round(float(s.min()), 2),
                "max": round(float(s.max()), 2),
            }
    return out


def health_score(logs: list[dict]) -> float | None:
    """0-100 (higher is healthier), weighting recent readings more. None if no data."""
    scores = [_num(l.get("risk_score")) for l in sorted(logs, key=lambda l: l.get("timestamp", ""))]
    scores = [s for s in scores if s is not None]
    if not scores:
        return None
    weights = np.linspace(1.0, 2.0, len(scores))
    avg = float(np.average(scores, weights=weights))
    return round(max(0.0, 100 - avg), 1)
