"""
Printable PDF reports (ReportLab): patient health report and practice summary report.
"""

from __future__ import annotations

import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from app.services import ml_engine

INK = colors.HexColor("#0F172A")
MUTED = colors.HexColor("#64748B")
LINE = colors.HexColor("#E2E8F0")
SOFT = colors.HexColor("#F8FAFC")
BRAND = colors.HexColor("#0D9488")
RISK = {"Low Risk": colors.HexColor("#059669"), "Moderate Risk": colors.HexColor("#D97706"),
        "High Risk": colors.HexColor("#DC2626")}

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
CONTENT_W = PAGE_W - 2 * MARGIN

S = {
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=INK, spaceAfter=2),
    "sub": ParagraphStyle("sub", fontName="Helvetica", fontSize=10, leading=14, textColor=MUTED, spaceAfter=10),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=16, textColor=BRAND,
                         spaceBefore=12, spaceAfter=6),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=INK, alignment=TA_LEFT),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8, leading=11, textColor=MUTED),
    "label": ParagraphStyle("label", fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=MUTED),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.5, leading=11.5, textColor=INK),
    "kpi": ParagraphStyle("kpi", fontName="Helvetica-Bold", fontSize=16, leading=19, textColor=INK),
}


def _p(text, style="body") -> Paragraph:
    return Paragraph(escape(str(text if text not in (None, "") else "—")), S[style])


def _fmt(v, nd=1) -> str:
    if v is None or v == "":
        return "—"
    try:
        f = float(v)
        return f"{f:.{nd}f}".rstrip("0").rstrip(".") if nd else str(int(round(f)))
    except (TypeError, ValueError):
        return str(v)


class _Decor:
    def __init__(self, title: str, author: str):
        self.title, self.author = title, author

    def __call__(self, c, doc):
        c.saveState()
        c.setFillColor(BRAND)
        c.rect(0, PAGE_H - 6, PAGE_W, 6, fill=1, stroke=0)
        c.setFont("Helvetica-Bold", 10)
        c.setFillColor(INK)
        c.drawString(MARGIN, PAGE_H - 14 * mm, "HealthGuard AI")
        c.setFont("Helvetica", 8.5)
        c.setFillColor(MUTED)
        c.drawRightString(PAGE_W - MARGIN, PAGE_H - 14 * mm, self.title)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        c.line(MARGIN, PAGE_H - 16.5 * mm, PAGE_W - MARGIN, PAGE_H - 16.5 * mm)
        c.line(MARGIN, 14 * mm, PAGE_W - MARGIN, 14 * mm)
        c.setFont("Helvetica", 7.5)
        c.drawString(MARGIN, 9 * mm,
                     f"Generated {datetime.now():%d %b %Y, %H:%M} by {self.author}  ·  Confidential health information")
        c.drawRightString(PAGE_W - MARGIN, 9 * mm, f"Page {doc.page}")
        c.restoreState()


def _doc(buf, title):
    return SimpleDocTemplate(buf, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                             topMargin=24 * mm, bottomMargin=20 * mm, title=title, author="HealthGuard AI")


def _table(rows, widths, header=True, zebra=True):
    t = Table(rows, colWidths=widths, hAlign="LEFT", repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), SOFT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, BRAND)]
    if zebra and len(rows) > 2:
        for i in range(2 if header else 1, len(rows), 2):
            style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#FCFDFE")))
    t.setStyle(TableStyle(style))
    return t


def _bullets(text) -> Paragraph:
    lines = [l.strip() for l in str(text or "—").splitlines() if l.strip()]
    if len(lines) > 1 and all(l.startswith("- ") for l in lines):
        return Paragraph("<br/>".join("&bull;&nbsp;" + escape(l[2:]) for l in lines), S["cell"])
    return _p(text, "cell")


def _kv_table(pairs):
    rows = [[_p(k, "label"), _bullets(v)] for k, v in pairs]
    return _table(rows, [38 * mm, CONTENT_W - 38 * mm], header=False, zebra=False)


def _kpis(items):
    w = CONTENT_W / len(items)
    cells = []
    for label, value, color in items:
        st = ParagraphStyle("k", parent=S["kpi"], textColor=color or INK)
        cells.append([Paragraph(escape(str(value)), st), _p(label, "label")])
    t = Table([[Table([[c[0]], [c[1]]], colWidths=[w - 10]) for c in cells]], colWidths=[w] * len(items))
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.6, LINE),
        ("BACKGROUND", (0, 0), (-1, -1), SOFT),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def _vitals_rows(v: dict):
    rows = [[_p("VITAL", "label"), _p("READING", "label"), _p("NORMAL RANGE", "label"), _p("STATUS", "label")]]
    sev = ml_engine.vital_severities(v)
    for key, (label, unit, low, high) in ml_engine.VITALS.items():
        val = v.get(key)
        if val in (None, ""):
            continue
        s = sev.get(key, 0)
        status, col = ("Normal", RISK["Low Risk"]) if s == 0 else (
            ("Critical", RISK["High Risk"]) if s >= 0.6 else ("Abnormal", RISK["Moderate Risk"]))
        rows.append([_p(label, "cell"), _p(f"{_fmt(val)} {unit}", "cell"), _p(f"{low:g} – {high:g} {unit}", "cell"),
                     Paragraph(f'<font color="{col.hexval().replace("0x", "#")}"><b>{status}</b></font>', S["cell"])])
    if v.get("weight") not in (None, ""):
        rows.append([_p("Weight", "cell"), _p(f"{_fmt(v['weight'])} kg", "cell"), _p("—", "cell"), _p("—", "cell")])
    return rows


def _risk_para(label, score):
    col = RISK.get(label, INK).hexval().replace("0x", "#")
    return Paragraph(f'<font color="{col}"><b>{escape(label or "No data")}</b></font>'
                     f'{"  ·  score " + _fmt(score) + "/100" if score is not None else ""}', S["body"])


CARE_PLAN_TITLES = [("diagnosis", "Clinical assessment"), ("goals", "Care goals"),
                    ("medications", "Medications"), ("diet", "Diet & nutrition"),
                    ("exercise", "Activity & exercise"), ("monitoring", "Monitoring"),
                    ("follow_up", "Follow-up"), ("ai_notes", "Additional notes")]


def patient_report(patient: dict, logs: list[dict], plan: dict | None,
                   interventions: list[dict], author: str) -> bytes:
    buf = io.BytesIO()
    doc = _doc(buf, f"Patient report — {patient['full_name']}")
    story = [_p(patient["full_name"], "h1"),
             _p(f"Patient health report  ·  ID {patient['patient_id']}  ·  {datetime.now():%d %B %Y}", "sub")]

    hs = ml_engine.health_score(logs)
    latest = logs[0] if logs else None
    story.append(_kpis([
        ("HEALTH SCORE", _fmt(hs) if hs is not None else "—", BRAND),
        ("LATEST RISK", latest["risk_label"].replace(" Risk", "") if latest else "—",
         RISK.get(latest["risk_label"]) if latest else None),
        ("READINGS", len(logs), None),
        ("HIGH-RISK READINGS", sum(1 for l in logs if l["risk_label"] == "High Risk"), RISK["High Risk"]),
    ]))

    story.append(_p("Profile", "h2"))
    story.append(_kv_table([
        ("Age / gender", f"{patient.get('age') or '—'} years · {patient.get('gender') or '—'}"),
        ("Contact", patient.get("contact")), ("Address", patient.get("address")),
        ("Conditions", patient.get("conditions")), ("Medications", patient.get("medications")),
        ("Emergency contact", patient.get("emergency_contact")),
        ("Registered", str(patient.get("registered_at") or "")[:10]),
    ]))

    if latest:
        story.append(_p("Latest vital signs", "h2"))
        story.append(_p(f"Recorded {latest['timestamp']}", "small"))
        story.append(_risk_para(latest["risk_label"], latest["risk_score"]))
        story.append(Spacer(1, 4))
        story.append(_table(_vitals_rows(latest), [45 * mm, 35 * mm, 50 * mm, CONTENT_W - 130 * mm]))

        trends = ml_engine.trend_report(logs)
        rows = [[_p(h, "label") for h in ("METRIC", "TREND", "CHANGE", "MEAN", "RANGE")]]
        summary = ml_engine.vitals_summary(logs)
        for m, t in trends.items():
            if m not in summary:
                continue
            label = ml_engine.VITALS.get(m, ("Weight" if m == "weight" else "Risk score",))[0]
            sm = summary[m]
            rows.append([_p(label, "cell"), _p(t["direction"].capitalize(), "cell"),
                         _p(f"{t['pct_change']:+.1f}%", "cell"), _p(_fmt(sm["mean"]), "cell"),
                         _p(f"{_fmt(sm['min'])} – {_fmt(sm['max'])}", "cell")])
        if len(rows) > 1:
            story.append(KeepTogether([_p("Trends & statistics", "h2"),
                                       _table(rows, [42 * mm, 35 * mm, 28 * mm, 28 * mm, CONTENT_W - 133 * mm])]))

        hist = [[_p(h, "label") for h in ("DATE", "HR", "BP", "TEMP", "SPO₂".replace("₂", "2"), "GLUCOSE", "RISK")]]
        for l in logs[:15]:
            hist.append([_p(str(l["timestamp"])[:16], "cell"), _p(_fmt(l["heart_rate"], 0), "cell"),
                         _p(f"{_fmt(l['blood_pressure_sys'], 0)}/{_fmt(l['blood_pressure_dia'], 0)}", "cell"),
                         _p(_fmt(l["temperature"]), "cell"), _p(_fmt(l["oxygen_saturation"], 0), "cell"),
                         _p(_fmt(l["glucose_level"], 0), "cell"), _risk_para(l["risk_label"], None)])
        story.append(_p(f"Recent readings ({min(15, len(logs))} of {len(logs)})", "h2"))
        story.append(_table(hist, [32 * mm, 15 * mm, 22 * mm, 17 * mm, 17 * mm, 22 * mm, CONTENT_W - 125 * mm]))
    else:
        story.append(_p("Vital signs", "h2"))
        story.append(_p("No vital sign readings have been recorded for this patient yet."))

    if plan:
        block = [_p("Current care plan", "h2"),
                 _p(f"Created {plan['created_at']}  ·  at {plan.get('risk_label') or 'unknown'} risk", "small"),
                 Spacer(1, 4)]
        block.append(_kv_table([(t, plan.get(k)) for k, t in CARE_PLAN_TITLES]))
        story += block

    if interventions:
        rows = [[_p(h, "label") for h in ("DATE", "STATUS", "TRIGGER")]]
        for it in interventions[:8]:
            rows.append([_p(str(it["timestamp"])[:16], "cell"), _p(it["status"], "cell"), _p(it["trigger"], "cell")])
        story.append(_p("Interventions", "h2"))
        story.append(_table(rows, [32 * mm, 22 * mm, CONTENT_W - 54 * mm]))

    story += [Spacer(1, 14), _p("This report is generated by HealthGuard AI for informational purposes and does "
                                "not replace professional medical judgement.", "small")]
    decor = _Decor("Patient health report", author)
    doc.build(story, onFirstPage=decor, onLaterPages=decor)
    return buf.getvalue()


def summary_report(user: dict, patients: list[dict], logs: list[dict],
                   interventions: list[dict], anomaly_ids: set[str]) -> bytes:
    buf = io.BytesIO()
    doc = _doc(buf, "Practice summary")
    story = [_p("Practice summary", "h1"),
             _p(f"{user['full_name']} ({user['role']})  ·  {datetime.now():%d %B %Y}", "sub")]
    high = sum(1 for l in logs if l["risk_label"] == "High Risk")
    story.append(_kpis([("PATIENTS", len(patients), None), ("READINGS", len(logs), None),
                        ("HIGH-RISK READINGS", high, RISK["High Risk"]),
                        ("ANOMALIES", len(anomaly_ids), RISK["Moderate Risk"])]))

    if logs:
        dist = {k: sum(1 for l in logs if l["risk_label"] == k) for k in ml_engine.RISK_LABELS}
        rows = [[_p(h, "label") for h in ("RISK LEVEL", "READINGS", "SHARE")]]
        for k, n in dist.items():
            rows.append([_risk_para(k, None), _p(n, "cell"), _p(f"{n / len(logs) * 100:.1f}%", "cell")])
        story += [_p("Risk distribution", "h2"), _table(rows, [60 * mm, 40 * mm, 40 * mm])]

    from app.services.repo import patient_rollup
    roll = [r for r in patient_rollup(patients, logs) if r["log_count"]]
    roll.sort(key=lambda r: (r["health_score"] if r["health_score"] is not None else 101))
    if roll:
        rows = [[_p(h, "label") for h in ("PATIENT", "AGE", "CONDITIONS", "HEALTH SCORE", "LATEST RISK")]]
        for r in roll[:25]:
            rows.append([_p(r["full_name"], "cell"), _p(r["age"], "cell"), _p(r["conditions"], "cell"),
                         _p(_fmt(r["health_score"]), "cell"), _risk_para(r["last_risk_label"], None)])
        story += [_p("Patients by health score (lowest first)", "h2"),
                  _table(rows, [45 * mm, 14 * mm, CONTENT_W - 119 * mm, 26 * mm, 34 * mm])]

    if interventions:
        names = {p["patient_id"]: p["full_name"] for p in patients}
        rows = [[_p(h, "label") for h in ("DATE", "PATIENT", "STATUS", "TRIGGER")]]
        for it in interventions[:12]:
            rows.append([_p(str(it["timestamp"])[:16], "cell"), _p(names.get(it["patient_id"], it["patient_id"]), "cell"),
                         _p(it["status"], "cell"), _p(it["trigger"], "cell")])
        story += [_p("Recent interventions", "h2"),
                  _table(rows, [30 * mm, 36 * mm, 20 * mm, CONTENT_W - 86 * mm])]

    story += [Spacer(1, 14), _p("Generated by HealthGuard AI. For informational purposes only.", "small")]
    decor = _Decor("Practice summary", user["full_name"])
    doc.build(story, onFirstPage=decor, onLaterPages=decor)
    return buf.getvalue()
