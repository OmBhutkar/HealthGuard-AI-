"""
Groq LLM integration.

Features
- Care plan generation (structured JSON)
- Intervention recommendations
- Health summary narrative, medication schedule
- Medication interaction & safety review (structured JSON)
- Symptom triage (structured JSON)
- Smart vitals extraction from free text / voice notes (structured JSON)
- Daily AI briefing across the caseload
- RAG-grounded, patient-aware streaming chat assistant
- Speech-to-text (Whisper) for voice notes
"""

from __future__ import annotations

import json
import logging
import re
from typing import Iterator

from app.config import settings

log = logging.getLogger("healthguard.ai")

CARE_PLAN_FIELDS = ["diagnosis", "goals", "medications", "diet",
                    "exercise", "monitoring", "follow_up", "ai_notes"]

DISCLAIMER = "AI-generated guidance — always confirm with a qualified clinician."


class AIUnavailable(RuntimeError):
    """Raised when the LLM is not configured or the provider call fails."""


_client = None


def _get_client():
    global _client
    if not settings.ai_enabled:
        raise AIUnavailable("AI features are disabled: set GROQ_API_KEY in the .env file.")
    if _client is None:
        from groq import Groq
        _client = Groq(api_key=settings.groq_api_key, timeout=90, max_retries=2)
    return _client


def _model_kwargs(model: str) -> dict:
    # gpt-oss reasoning models: keep reasoning light for responsiveness
    return {"reasoning_effort": "low"} if "gpt-oss" in model else {}


def _with_locale(messages: list[dict]) -> list[dict]:
    note = (f"Locale note: the local emergency number is {settings.emergency_number}. "
            f"Whenever you advise calling emergency services, say 'call {settings.emergency_number}'. "
            "Use metric units (°C, kg, mg/dL).")
    return [{"role": "system", "content": note}] + messages


def _chat(messages: list[dict], max_tokens: int = 1500, temperature: float = 0.5,
          json_mode: bool = False, fast: bool = False) -> str:
    client = _get_client()
    model = settings.groq_fast_model if fast else settings.groq_model
    kwargs = dict(model=model, messages=_with_locale(messages), max_tokens=max_tokens,
                  temperature=temperature, **_model_kwargs(model))
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    try:
        resp = client.chat.completions.create(**kwargs)
    except Exception as exc:
        log.warning("Groq call failed (%s): %s", model, exc)
        raise AIUnavailable(_friendly_error(exc)) from exc
    return (resp.choices[0].message.content or "").strip()


def _json(messages: list[dict], max_tokens: int = 1800, fast: bool = False) -> dict:
    raw = _chat(messages, max_tokens=max_tokens, temperature=0.3, json_mode=True, fast=fast)
    try:
        return json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
    except (ValueError, json.JSONDecodeError):
        log.warning("Model returned invalid JSON: %s", raw[:300])
        raise AIUnavailable("The AI returned an unexpected response. Please try again.")


def _friendly_error(exc: Exception) -> str:
    text = str(exc).lower()
    if "401" in text or "invalid_api_key" in text:
        return "The Groq API key was rejected. Check GROQ_API_KEY in your .env file."
    if "429" in text or "rate limit" in text:
        return "The AI service is rate-limited right now. Please try again in a moment."
    if "model_not_found" in text or "decommission" in text or "does not exist" in text:
        return "The configured AI model is unavailable. Update GROQ_MODEL in .env."
    if "timeout" in text or "timed out" in text:
        return "The AI service took too long to respond. Please try again."
    return "The AI service could not be reached. Check your internet connection and try again."


# ── Prompt helpers ───────────────────────────────────────────────────────────────────

def _patient_block(patient: dict) -> str:
    return (
        f"- Name: {patient.get('full_name')}\n"
        f"- Age: {patient.get('age')}, Gender: {patient.get('gender') or 'unspecified'}\n"
        f"- Existing conditions: {patient.get('conditions') or 'None recorded'}\n"
        f"- Current medications: {patient.get('medications') or 'None recorded'}"
    )


def _vitals_block(v: dict) -> str:
    return (
        f"- Heart rate: {v.get('heart_rate')} bpm\n"
        f"- Blood pressure: {v.get('blood_pressure_sys')}/{v.get('blood_pressure_dia')} mmHg\n"
        f"- Temperature: {v.get('temperature')} °C\n"
        f"- Oxygen saturation: {v.get('oxygen_saturation')} %\n"
        f"- Glucose: {v.get('glucose_level')} mg/dL\n"
        f"- Pain level: {v.get('pain_level')}/10\n"
        f"- Weight: {v.get('weight') or 'n/a'} kg"
    )


def _kb_block(chunks: list[dict]) -> str:
    if not chunks:
        return ""
    return "\n\n".join(f"[{i + 1}] {c['title']}:\n{c['text']}" for i, c in enumerate(chunks))


# ── Care plan ────────────────────────────────────────────────────────────────────────

def generate_care_plan(patient: dict, vitals: dict, risk_label: str, risk_score: float,
                       guidance: list[dict] | None = None, focus: str = "") -> dict:
    kb = _kb_block(guidance or [])
    prompt = f"""You are a senior home-healthcare clinical specialist. Create a structured, personalised
home care plan for the patient below.

Patient profile:
{_patient_block(patient)}
- Current risk level: {risk_label} (score {risk_score}/100)

Latest vitals:
{_vitals_block(vitals)}
{f'''
Caregiver's focus / concerns: {focus}''' if focus else ''}
{f'''
Relevant clinical guidance from the knowledge base (use where applicable):
{kb}''' if kb else ''}

Respond with a JSON object with exactly these keys:
"diagnosis", "goals", "medications", "diet", "exercise", "monitoring", "follow_up", "ai_notes".
Each value must be an ARRAY of 3-5 short bullet points for a home caregiver:
- each point max 12 words, plain and actionable, start with a verb where possible
- include specific numbers (targets, times, amounts) instead of long explanations
- no full paragraphs, no repetition across sections, no markdown symbols
Do not invent new prescription drugs; refer medication changes to the treating physician."""
    data = _json([{"role": "user", "content": prompt}], max_tokens=2500)
    plan = {}
    for f in CARE_PLAN_FIELDS:
        v = data.get(f, "")
        points = v if isinstance(v, list) else [x for x in re.split(r"(?<=[.!?])\s+|\n+", str(v))]
        points = [re.sub(r"^[-*•\d.)\s]+", "", str(x)).strip() for x in points]
        plan[f] = "\n".join(f"- {x}" for x in points if x) or "—"
    return plan


# ── Intervention ─────────────────────────────────────────────────────────────────────

def recommend_intervention(patient: dict, vitals: dict, triggers: list[dict], risk_label: str) -> str:
    alerts = "\n".join(f"- {t['message']}" for t in triggers) or "- No vitals out of range"
    prompt = f"""You are a home-healthcare assistant. A caregiver needs an immediate intervention plan.

Patient:
{_patient_block(patient)}
Risk level: {risk_label}

Current vitals:
{_vitals_block(vitals)}

Triggered alerts:
{alerts}

Give 3-5 concise, actionable bullet points (each line starts with "- ") for what the caregiver
should do at home right now, ordered by urgency. If any reading suggests an emergency, the first
bullet must say to call emergency services. No preamble."""
    return _chat([{"role": "user", "content": prompt}], max_tokens=1200, temperature=0.4)


# ── Summaries & schedules ────────────────────────────────────────────────────────────

def generate_health_summary(patient: dict, summary: dict, trends: dict, latest: dict | None) -> str:
    prompt = f"""You are a home-healthcare AI. Write a brief, professional health summary for the caregiver
in markdown: three short sections with bold headings **Current status**, **Trends & concerns**,
**Focus areas** (the last one as a bullet list).

Patient:
{_patient_block(patient)}

Latest reading: {json.dumps(latest or {}, default=str)}

Vital statistics (mean/std/min/max over all logs):
{json.dumps(summary)}

Trend analysis (linear regression, chronological):
{json.dumps(trends)}"""
    return _chat([{"role": "user", "content": prompt}], max_tokens=1600, temperature=0.5)


def generate_medication_schedule(patient: dict) -> str:
    prompt = f"""Patient:
{_patient_block(patient)}

Create a simple daily medication reminder schedule in markdown, grouped under bold headings
**Morning**, **Afternoon**, **Evening**, **Night** (omit empty ones), with brief notes such as
"with food". Base it only on the listed medications; if none are listed, say so briefly.
End with one line reminding to confirm doses with the prescribing physician."""
    return _chat([{"role": "user", "content": prompt}], max_tokens=1200, temperature=0.3)


def medication_review(patient: dict, extra_medications: str = "") -> dict:
    meds = ", ".join(x for x in [patient.get("medications"), extra_medications] if x)
    prompt = f"""You are a clinical pharmacist assistant reviewing a home-care patient's medicines.

Patient:
{_patient_block(patient)}
Medications to review: {meds or 'none listed'}

Return a JSON object:
{{
 "overall": "safe" | "caution" | "review_needed",
 "summary": "2 sentences",
 "interactions": [{{"drugs": "A + B", "severity": "minor|moderate|major", "detail": "...", "advice": "..."}}],
 "condition_cautions": [{{"medication": "...", "condition": "...", "detail": "..."}}],
 "monitoring": ["what the caregiver should watch for"],
 "questions_for_doctor": ["..."]
}}
Use empty lists when nothing applies. Be conservative and factual."""
    data = _json([{"role": "user", "content": prompt}], max_tokens=2500)
    data.setdefault("interactions", [])
    data.setdefault("condition_cautions", [])
    data.setdefault("monitoring", [])
    data.setdefault("questions_for_doctor", [])
    data["overall"] = data.get("overall") if data.get("overall") in ("safe", "caution", "review_needed") else "caution"
    return data


# ── Symptom triage ───────────────────────────────────────────────────────────────────

def symptom_triage(symptoms: str, patient: dict | None, latest: dict | None, guidance: list[dict]) -> dict:
    prompt = f"""You are a home-healthcare triage assistant supporting a caregiver.

Reported symptoms: {symptoms}
{f'''Patient:
{_patient_block(patient)}''' if patient else 'Patient: not specified'}
{f'Latest vitals: {json.dumps(latest, default=str)}' if latest else ''}
{f'''Reference guidance:
{_kb_block(guidance)}''' if guidance else ''}

Return a JSON object:
{{
 "urgency": "emergency" | "urgent" | "routine" | "self_care",
 "headline": "one sentence telling the caregiver what to do",
 "reasoning": "2-3 sentences",
 "possible_causes": ["..."],
 "immediate_actions": ["ordered steps"],
 "red_flags": ["symptoms that mean call emergency services now"],
 "monitor": ["what to check and how often"]
}}
"emergency" = call emergency services now; "urgent" = see a doctor within hours;
"routine" = book an appointment; "self_care" = manage at home. When in doubt, escalate."""
    data = _json([{"role": "user", "content": prompt}], max_tokens=2200)
    if data.get("urgency") not in ("emergency", "urgent", "routine", "self_care"):
        data["urgency"] = "urgent"
    for k in ("possible_causes", "immediate_actions", "red_flags", "monitor"):
        data.setdefault(k, [])
    return data


# ── Smart vitals extraction ──────────────────────────────────────────────────────────

def extract_vitals(text: str) -> dict:
    prompt = f"""Extract vital signs from this caregiver note. Note: "{text}"

Return a JSON object with these keys (number or null when not mentioned):
"heart_rate" (bpm), "blood_pressure_sys", "blood_pressure_dia" (mmHg), "temperature" (Celsius —
convert from Fahrenheit if needed), "oxygen_saturation" (%), "glucose_level" (mg/dL — convert from
mmol/L by multiplying by 18), "weight" (kg — convert from lb), "pain_level" (0-10),
and "notes": any remaining observations as a short sentence (or "")."""
    data = _json([{"role": "user", "content": prompt}], max_tokens=900, fast=True)
    out = {}
    for k in ("heart_rate", "blood_pressure_sys", "blood_pressure_dia", "temperature",
              "oxygen_saturation", "glucose_level", "weight", "pain_level"):
        try:
            out[k] = float(data[k]) if data.get(k) is not None else None
        except (TypeError, ValueError):
            out[k] = None
    out["notes"] = str(data.get("notes") or "")
    return out


# ── Daily briefing ───────────────────────────────────────────────────────────────────

def daily_briefing(user_name: str, stats: dict, attention: list[dict], interventions: list[dict]) -> str:
    rows = "\n".join(
        f"- {p['full_name']} ({p['age']}y, {p['conditions'] or 'no conditions listed'}): "
        f"latest {p['last_risk_label']} {p['last_risk_score']}/100 at {p['last_log_at']}"
        for p in attention[:8]) or "- none"
    open_iv = "\n".join(f"- {i.get('patient_name')}: {i['trigger'][:140]} ({i['status']})"
                        for i in interventions[:6]) or "- none"
    prompt = f"""You are the AI care coordinator for {user_name}. Write today's short briefing in markdown.

Caseload stats: {json.dumps(stats)}
Patients needing attention:
{rows}
Open interventions:
{open_iv}

Format: one-sentence overview, then **Priorities today** as 2-4 bullets naming specific patients and
the concrete next action, then one encouraging closing line. Under 140 words. If nothing needs
attention, say so and suggest routine monitoring."""
    return _chat([{"role": "user", "content": prompt}], max_tokens=1000, temperature=0.5, fast=True)


# ── Chat assistant (RAG) ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are HealthBot, an expert AI assistant for home-healthcare caregivers.
You help caregivers monitor patients, interpret vital signs and plan day-to-day care.
Be empathetic, precise and practical. Format answers in markdown with short paragraphs and bullet lists.
When knowledge-base excerpts are provided, ground your answer in them and cite them inline as [1], [2].
When patient data is provided, refer to the actual readings.
For anything that may be an emergency, clearly advise contacting emergency services or a doctor
immediately. You do not replace a physician's judgement."""


def _chat_messages(history: list[dict], message: str, context: str, knowledge: list[dict]) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if context:
        messages.append({"role": "system", "content": f"Patient record:\n{context}"})
    if knowledge:
        messages.append({"role": "system", "content": f"Knowledge-base excerpts:\n{_kb_block(knowledge)}"})
    for m in history[-16:]:
        if m.get("role") in ("user", "assistant") and m.get("content"):
            messages.append({"role": m["role"], "content": str(m["content"])[:4000]})
    messages.append({"role": "user", "content": message})
    return messages


def stream_chat(history: list[dict], message: str, context: str = "",
                knowledge: list[dict] | None = None) -> Iterator[str]:
    """Opens the stream eagerly (so configuration/auth errors raise AIUnavailable here),
    then returns an iterator of text deltas."""
    client = _get_client()
    model = settings.groq_model
    try:
        stream = client.chat.completions.create(
            model=model, messages=_with_locale(_chat_messages(history, message, context, knowledge or [])),
            max_tokens=2000, temperature=0.6, stream=True, **_model_kwargs(model),
        )
    except Exception as exc:
        raise AIUnavailable(_friendly_error(exc)) from exc

    def _iter() -> Iterator[str]:
        try:
            for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield delta
        except Exception as exc:
            log.warning("Groq stream interrupted: %s", exc)
            yield "\n\n_[Response interrupted — please try again.]_"

    return _iter()


def suggest_followups(question: str, answer: str) -> list[str]:
    try:
        data = _json([{"role": "user", "content":
                       f"A caregiver asked: {question[:500]}\nThe assistant answered: {answer[:1500]}\n"
                       'Suggest 3 short follow-up questions the caregiver might ask next (max 9 words each). '
                       'Return JSON {"questions": ["...", "...", "..."]}'}], max_tokens=600, fast=True)
        return [str(q) for q in data.get("questions", [])][:3]
    except AIUnavailable:
        return []


# ── Speech to text ───────────────────────────────────────────────────────────────────

def transcribe(filename: str, audio: bytes) -> str:
    client = _get_client()
    try:
        res = client.audio.transcriptions.create(
            file=(filename or "voice.webm", audio), model=settings.groq_stt_model,
            response_format="json", language="en",
            prompt="Caregiver voice note with vital signs: blood pressure, pulse, temperature, oxygen, glucose.",
        )
    except Exception as exc:
        log.warning("Transcription failed: %s", exc)
        raise AIUnavailable(_friendly_error(exc)) from exc
    return (getattr(res, "text", "") or "").strip()
