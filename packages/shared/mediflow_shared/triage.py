"""Shared deterministic symptom assessment (triage) engine.

Used identically by the REST API (/triage/score), the Triage Engine Kafka consumer,
and ClinicalAgent. LLMs must NEVER independently calculate acuity scores.
"""

from dataclasses import dataclass

DISCLAIMER = (
    "MediFlow provides educational and operational decision support. "
    "It does not diagnose medical conditions or replace qualified medical professionals."
)


@dataclass(frozen=True)
class TriageLevelInfo:
    level: str
    min_score: int
    max_score: int
    label: str
    guidance: str


TRIAGE_LEVELS: tuple[TriageLevelInfo, ...] = (
    TriageLevelInfo(
        level="LOW",
        min_score=0,
        max_score=24,
        label="Routine / Low Acuity",
        guidance="Schedule a standard outpatient consultation or monitor symptoms.",
    ),
    TriageLevelInfo(
        level="MODERATE",
        min_score=25,
        max_score=49,
        label="Moderate Acuity",
        guidance="Book a prompt outpatient appointment within 24-48 hours.",
    ),
    TriageLevelInfo(
        level="HIGH",
        min_score=50,
        max_score=74,
        label="High Acuity",
        guidance="Seek same-day urgent clinical evaluation. Contact triage desk if worsening.",
    ),
    TriageLevelInfo(
        level="EMERGENCY",
        min_score=75,
        max_score=100,
        label="Emergency / Critical Warning",
        guidance=(
            "Seek immediate emergency medical care or call emergency services now. "
            "Do not wait for an appointment or AI response."
        ),
    ),
)

RISK_LEVELS: dict[int, dict] = {
    5: {
        "name": "CRITICAL",
        "keywords": [
            "cardiac arrest",
            "unconscious",
            "not breathing",
            "stroke",
            "facial drooping",
            "severe chest pain",
            "severe bleeding",
            "seizure",
            "anaphylaxis",
            "unresponsive",
            "accident",
            "trauma",
        ],
    },
    4: {
        "name": "HIGH",
        "keywords": [
            "chest pain",
            "difficulty breathing",
            "suspected sepsis",
            "severe abdominal pain",
            "blood in vomit",
            "sudden weakness",
            "severe dehydration",
        ],
    },
    3: {
        "name": "URGENT",
        "keywords": [
            "persistent fever",
            "severe headache",
            "dizziness",
            "repeated vomiting",
            "worsening infection",
            "persistent bleeding",
        ],
    },
    2: {
        "name": "MODERATE",
        "keywords": [
            "mild fever",
            "cough",
            "sore throat",
            "body pain",
            "mild headache",
            "fatigue",
            "mild nausea",
        ],
    },
    1: {
        "name": "ROUTINE",
        "keywords": [
            "general checkup",
            "vaccination",
            "follow-up",
            "health screening",
            "prescription renewal",
            "normal checking",
        ],
    },
}

_RED_FLAG_KEYWORDS: dict[str, tuple[int, str, str]] = {
    **{kw: (85, f"L5_{kw.upper().replace(' ', '_')}", kw.title()) for kw in RISK_LEVELS[5]["keywords"]},
    **{kw: (65, f"L4_{kw.upper().replace(' ', '_')}", kw.title()) for kw in RISK_LEVELS[4]["keywords"]},
    "shortness of breath": (55, "RED_FLAG_SOB", "Shortness of breath"),
    "fainting": (55, "RED_FLAG_SYNCOPE", "Fainting or syncope"),
    "slurred speech": (75, "RED_FLAG_NEURO", "Slurred speech or facial droop"),
    "cyanosis": (85, "RED_FLAG_CYANOSIS", "Bluish lips or skin (cyanosis)"),
    "suicidal": (85, "RED_FLAG_CRISIS", "Acute mental health crisis"),
}

_MODERATE_KEYWORDS: dict[str, tuple[int, str, str]] = {
    **{kw: (45, f"L3_{kw.upper().replace(' ', '_')}", kw.title()) for kw in RISK_LEVELS[3]["keywords"]},
    **{kw: (22, f"L2_{kw.upper().replace(' ', '_')}", kw.title()) for kw in RISK_LEVELS[2]["keywords"]},
    "high fever": (40, "HIGH_FEVER", "High fever"),
    "fracture": (55, "FRACTURE", "Suspected fracture"),
    "burn": (45, "BURN", "Burn injury"),
    "fever": (35, "FEVER", "Fever"),
    "persistent vomiting": (40, "VOMITING", "Persistent vomiting"),
    "abdominal pain": (35, "ABDOMINAL_PAIN", "Abdominal pain"),
    "palpitations": (45, "PALPITATIONS", "Heart palpitations"),
    "wheezing": (45, "WHEEZING", "Wheezing"),
    "confusion": (50, "CONFUSION", "Acute confusion"),
    "headache": (20, "HEADACHE", "Headache"),
    "rash": (20, "RASH", "Skin rash"),
}

_ROUTINE_KEYWORDS: tuple[str, ...] = tuple(RISK_LEVELS[1]["keywords"]) + (
    "normal check",
    "routine check",
    "regular checkup",
    "follow up",
    "outpatient consultation",
)

_CONTEXT_MODIFIERS: dict[str, tuple[int, str, str]] = {
    "pregnant": (15, "CTX_PREGNANCY", "Pregnancy context modifier"),
    "elderly": (10, "CTX_ELDERLY", "Older adult risk modifier"),
    "infant": (15, "CTX_INFANT", "Infant risk modifier"),
    "immunocompromised": (15, "CTX_IMMUNO", "Immunocompromised status"),
    "diabetic": (10, "CTX_DIABETES", "Diabetes history"),
    "heart disease": (15, "CTX_CARDIAC", "Known cardiac history"),
    "asthma": (10, "CTX_ASTHMA", "Known asthma history"),
}


def score_symptoms(symptoms: str, duration: str = "", context: str = "") -> dict:
    """Deterministically score symptoms into 0-100 acuity, level, indicators, and guidance."""
    text = f"{symptoms} {context}".lower().strip()
    duration_text = duration.lower().strip()

    score = 5 if text else 0
    indicators: list[dict[str, str]] = []
    seen_codes: set[str] = set()
    has_red_flag = False

    for phrase, (weight, code, label) in _RED_FLAG_KEYWORDS.items():
        if phrase == "chest pain" and "severe chest pain" in text:
            continue
        if phrase in text and code not in seen_codes:
            score += weight
            seen_codes.add(code)
            has_red_flag = True
            indicators.append({"code": code, "label": label, "severity": "CRITICAL"})

    for phrase, (weight, code, label) in _MODERATE_KEYWORDS.items():
        if phrase == "fever" and ("high fever" in text or "persistent fever" in text or "mild fever" in text):
            continue
        if phrase == "headache" and ("severe headache" in text or "mild headache" in text):
            continue
        if phrase == "abdominal pain" and "severe abdominal pain" in text:
            continue
        if phrase in text and code not in seen_codes:
            score += weight
            seen_codes.add(code)
            indicators.append({"code": code, "label": label, "severity": "MODERATE"})

    for phrase, (weight, code, label) in _CONTEXT_MODIFIERS.items():
        if phrase in text and code not in seen_codes:
            score += weight
            seen_codes.add(code)
            indicators.append({"code": code, "label": label, "severity": "CONTEXT"})

    if any(tok in duration_text for tok in ("week", "month", "chronic")):
        score += 5
    elif any(tok in duration_text for tok in ("sudden", "minute", "hour")):
        score += 10

    score = max(0, min(100, score))

    # Any critical red flag forces at least HIGH; >=75 is EMERGENCY.
    if has_red_flag and score < 50:
        score = 50

    if not indicators and any(rk in text for rk in _ROUTINE_KEYWORDS):
        score = min(score, 10)

    if score >= 80:
        risk_level = 5
        risk_label = f"Level 5 — {RISK_LEVELS[5]['name']}"
    elif score >= 60:
        risk_level = 4
        risk_label = f"Level 4 — {RISK_LEVELS[4]['name']}"
    elif score >= 40:
        risk_level = 3
        risk_label = f"Level 3 — {RISK_LEVELS[3]['name']}"
    elif score >= 20:
        risk_level = 2
        risk_label = f"Level 2 — {RISK_LEVELS[2]['name']}"
    else:
        risk_level = 1
        risk_label = f"Level 1 — {RISK_LEVELS[1]['name']}"

    matched_level = TRIAGE_LEVELS[0]
    for lvl in TRIAGE_LEVELS:
        if lvl.min_score <= score <= lvl.max_score:
            matched_level = lvl
            break

    emergency_guidance = matched_level.level == "EMERGENCY" or has_red_flag or risk_level == 5
    recommended_department = _suggest_department(text, emergency_guidance)

    explanation_parts = [
        f"Deterministic acuity score: {score}/100 ({risk_label}).",
    ]
    if indicators:
        labels = ", ".join(ind["label"] for ind in indicators)
        explanation_parts.append(f"Matched indicators: {labels}.")
    else:
        explanation_parts.append("No predefined warning indicators matched.")
    explanation_parts.append(matched_level.guidance)

    return {
        "acuity_score": score,
        "risk_level": risk_level,
        "risk_label": risk_label,
        "level": matched_level.level,
        "label": matched_level.label,
        "indicators": indicators,
        "emergency_guidance": emergency_guidance,
        "guidance": matched_level.guidance,
        "recommended_department": recommended_department,
        "explanation": " ".join(explanation_parts),
        "disclaimer": DISCLAIMER,
    }


def _suggest_department(text: str, emergency: bool) -> str:
    if emergency:
        return "EMERGENCY"
    if any(k in text for k in ("chest", "palpitation", "heart", "blood pressure")):
        return "CARDIOLOGY"
    if any(k in text for k in ("breathing", "wheezing", "cough", "asthma")):
        return "PULMONOLOGY"
    if any(k in text for k in ("headache", "dizziness", "seizure", "slurred", "confusion")):
        return "NEUROLOGY"
    if any(k in text for k in ("infant", "child", "pediatric")):
        return "PEDIATRICS"
    return "GENERAL_MEDICINE"
