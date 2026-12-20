"""
utils/groq_ai.py
Groq LLM integration: care plan generation, AI assistant, intervention recommendations.
"""

import os
from groq import Groq

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

_client = None

def get_client():
    global _client
    if _client is None:
        _client = Groq(api_key=GROQ_API_KEY)
    return _client


def _chat(messages: list, max_tokens=1024, temperature=0.7) -> str:
    client = get_client()
    resp = client.chat.completions.create(
        model="llama3-8b-8192",
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    return resp.choices[0].message.content.strip()


# ── CARE PLAN GENERATION ─────────────────────────────────────────────────────

def generate_care_plan(patient: dict, vitals: dict, risk_label: str) -> dict:
    """
    Generate a personalized care plan using AI.
    """
    prompt = f"""
You are a senior home healthcare AI specialist. Generate a structured, personalized care plan.

Patient Profile:
- Name: {patient.get('full_name')}
- Age: {patient.get('age')}, Gender: {patient.get('gender')}
- Existing Conditions: {patient.get('conditions')}
- Current Medications: {patient.get('medications')}
- Risk Level: {risk_label}

Latest Vitals:
- Heart Rate: {vitals.get('heart_rate')} bpm
- Blood Pressure: {vitals.get('blood_pressure_sys')}/{vitals.get('blood_pressure_dia')} mmHg
- Temperature: {vitals.get('temperature')}°C
- Oxygen Saturation: {vitals.get('oxygen_saturation')}%
- Glucose: {vitals.get('glucose_level')} mg/dL
- Pain Level: {vitals.get('pain_level')}/10

Return ONLY a JSON object with these keys:
diagnosis, goals, medications, diet, exercise, monitoring, follow_up, ai_notes

Each key should have a concise string value (2-4 sentences max). No markdown, no extra text.
"""
    import json
    raw = _chat([{"role": "user", "content": prompt}], max_tokens=800, temperature=0.4)
    try:
        # Try to extract JSON from response
        start = raw.find("{")
        end = raw.rfind("}") + 1
        plan = json.loads(raw[start:end])
    except Exception:
        plan = {
            "diagnosis": "Based on current vitals and history.",
            "goals": "Stabilize vital signs and improve patient comfort.",
            "medications": patient.get("medications", "As prescribed by physician."),
            "diet": "Balanced diet with adequate hydration.",
            "exercise": "Light activity as tolerated.",
            "monitoring": "Daily vital sign monitoring.",
            "follow_up": "Weekly caregiver review.",
            "ai_notes": raw[:500]
        }
    return plan


# ── INTERVENTION RECOMMENDATION ──────────────────────────────────────────────

def recommend_intervention(patient: dict, vitals: dict, triggers: list, risk_label: str) -> str:
    """
    AI-generated intervention recommendation based on risk triggers.
    """
    trigger_text = "\n".join(triggers)
    prompt = f"""
You are a home healthcare AI assistant. A patient needs an intervention recommendation.

Patient: {patient.get('full_name')}, Age {patient.get('age')}, Conditions: {patient.get('conditions')}
Risk Level: {risk_label}
Triggered Alerts:
{trigger_text}

Provide a concise, actionable intervention plan in 3-5 bullet points.
Focus on immediate actions a caregiver should take at home.
Keep it practical and clear.
"""
    return _chat([{"role": "user", "content": prompt}], max_tokens=400)


# ── AI HEALTH ASSISTANT CHATBOT ──────────────────────────────────────────────

SYSTEM_PROMPT = """You are HealthBot, an expert AI assistant for home healthcare.
You help caregivers monitor patients, understand health metrics, and provide guidance.
You have access to patient vitals and health data.
Always be empathetic, precise, and practical.
For serious emergencies, always advise contacting a doctor immediately.
Keep responses concise and actionable."""


def chat_with_assistant(conversation_history: list, user_message: str,
                        patient_context: str = "") -> str:
    """
    Multi-turn conversation with the health AI assistant.
    """
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if patient_context:
        messages.append({
            "role": "system",
            "content": f"Current patient context:\n{patient_context}"
        })
    messages.extend(conversation_history)
    messages.append({"role": "user", "content": user_message})
    return _chat(messages, max_tokens=600)


# ── PREDICTIVE HEALTH SUMMARY ────────────────────────────────────────────────

def generate_health_summary(patient: dict, logs_summary: dict, trend_data: dict) -> str:
    """
    AI-generated narrative health summary from trend and stats data.
    """
    prompt = f"""
You are a home healthcare AI. Write a brief health summary report (3-4 paragraphs).

Patient: {patient.get('full_name')}, Age {patient.get('age')}
Conditions: {patient.get('conditions')}

Health Statistics (last 30 logs):
{logs_summary}

Trend Analysis:
{trend_data}

Write a professional, empathetic summary covering:
1. Current health status
2. Notable trends or concerns  
3. Recommended focus areas for the caregiver
"""
    return _chat([{"role": "user", "content": prompt}], max_tokens=500, temperature=0.6)


# ── MEDICATION REMINDER GENERATOR ────────────────────────────────────────────

def generate_medication_schedule(patient: dict) -> str:
    """Generate a structured medication reminder schedule."""
    prompt = f"""
Patient: {patient.get('full_name')}, Age {patient.get('age')}
Current Medications: {patient.get('medications')}
Conditions: {patient.get('conditions')}

Create a simple daily medication schedule with timing suggestions.
Format as a clear, readable schedule. Keep it brief and practical.
"""
    return _chat([{"role": "user", "content": prompt}], max_tokens=300, temperature=0.3)
