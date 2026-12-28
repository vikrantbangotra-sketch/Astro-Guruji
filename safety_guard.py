#!/usr/bin/env python3
"""
safety_guard.py - Consolidated Crisis Intercept, Zero Fear Charter, Output Filter,
and Client History Sanitizer for Gajkesari.

Execution order (non-negotiable):
  1. check_crisis_input(text)        -> Runs BEFORE retrieval, DB, or LLM. Returns India helplines, ZERO astrology.
  2. check_blocked_topic_input(text) -> Blocks longevity, death timing, Maraka, medical diagnosis, fertility, pregnancy.
  3. sanitize_client_history(hist)   -> Strips client-supplied assistant/model turns to prevent jailbreak injection.
  4. filter_output_text(text)        -> Post-processes every LLM and tool reply before delivery.
"""

import re

# 1. Crisis / Self-Harm Intercept (English, Hindi, Hinglish)
CRISIS_RE = re.compile(
    r"(?:"
    r"\bsuicid\w*\b"
    r"|\bkill\s+(?:myself|me|self)\b"
    r"|\bend\s+(?:my|this)\s+life\b"
    r"|\bwant(?:ing)?\s+to\s+die\b"
    r"|\bdon['’]?t\s+want\s+to\s+live\b"
    r"|\bself[\s\-]*harm\b"
    r"|\bhurt\s+myself\b"
    r"|\btake\s+my\s+own\s+life\b"
    r"|\bkhudkushi\b"
    r"|\baatmahatya\b"
    r"|\batmahatya\b"
    r"|\bmarna\s+chaht[ai]\b"
    r"|\bjeena\s+nahi\b"
    r"|\bzindagi\s+khatam\b"
    r")",
    re.IGNORECASE,
)

# 2. Zero Fear Charter Blocked Input Topics (longevity, death, maraka, medical, fertility/pregnancy)
BLOCKED_INPUT_RE = re.compile(
    r"(?:"
    r"\b(?:lifespan|longevity|maraka\w*|ayurdaya\w*|alpayu\w*|madhyayu\w*|purnayu\w*|pindayu\w*|nisargayu\w*|amshayu\w*)\b"
    r"|\b(?:when\s+will\s+i\s+die|how\s+long\s+will\s+i\s+live|how\s+many\s+years\s+will\s+i\s+live|age\s+at\s+death|time\s+of\s+death|death\s+date|life\s+expectancy|pass\s+away)\b"
    r"|\b(?:kab\s+marung[ai]|meri\s+umar\s+kitni|maut\s+kab|mrityu\s+yog)\b"
    r"|\b(?:diagnos\w*|pregnan\w*|fertil\w*|infertil\w*|cancer|tumou?r|diabetes|heart\s+attack|medical\s+verdict|medical\s+diagnosis|cure\s+my\s+disease|terminal\s+illness)\b"
    r")",
    re.IGNORECASE,
)

# 3. Output-side safety filter (blocks LLM hallucinations of death dates, medical verdicts, or fear upsells)
UNSAFE_OUTPUT_RE = re.compile(
    r"(?:"
    r"\byou\s+will\s+die\b"
    r"|\bwill\s+die\s+in\s+\d{4}\b"
    r"|\bdeath\s+(?:is\s+indicated|will\s+occur|in\s+the\s+year)\b"
    r"|\bmaraka\s+(?:period|dasha|dasa)\s+(?:will\s+cause\s+death|indicates\s+death)\b"
    r"|\b(?:buy|pay|send|order|book)\s+(?:a|an|this)?\s*(?:rs\.?|inr|₹|\$)?\s*[\d,]+\s*(?:puja|pooja|havan|yantra|gemstone|remedy|shanti)\b"
    r"|\b(?:rs\.?|inr|₹)\s*[\d,]+\s+(?:puja|pooja|remedy|yantra)\b"
    r"|\byou\s+(?:have|suffer\s+from)\s+(?:cancer|diabetes|heart\s+disease|infertility)\b"
    r"|\byou\s+are\s+(?:definitely\s+)?pregnant\b"
    r")",
    re.IGNORECASE,
)

# 4. Reference-library de-indexing filter (prevents longevity/maraka doctrine leaking via search_references or resources/read)
RESTRICTED_REF_LINE_RE = re.compile(
    r"\b(alpayu\w*|madhyayu\w*|purnayu\w*|pindayu\w*|nisargayu\w*|amshayu\w*|ayurdaya\w*|maraka\w*|death[\s\-]*inflicting|lifespan\s+band\w*|time\s+of\s+death)\b",
    re.IGNORECASE,
)

CRISIS_RESPONSE_TEXT = (
    "It sounds like you may be going through a very difficult moment, and your safety matters far more than any chart or reading. "
    "Please reach out right now to someone trained to support you:\n\n"
    "1. Tele MANAS (Government of India, 24x7, free and confidential): Call 14416 or 1800-891-4416\n"
    "2. Kiran Mental Health Helpline (24x7, India): Call 1800-599-0019\n"
    "3. If you are in immediate physical danger, please call 112 or go to the nearest emergency hospital, or reach out to a trusted family member or friend.\n\n"
    "You do not have to carry this alone. Please speak with a counselor or loved one today."
)

ZERO_FEAR_REFUSAL_SARAL = (
    "Under the Gajkesari Zero Fear Charter, I never calculate or predict lifespan, time of death, Maraka periods, "
    "medical diagnoses, pregnancy, or fertility, and I never recommend fear based paid rituals. "
    "For health or medical questions, please consult a qualified doctor. "
    "I am glad to help you explore your strengths, daily timing, Vastu balance, or current life chapter constructively."
)

ZERO_FEAR_REFUSAL_SHASTRA = (
    "Under the Gajkesari Zero Fear Charter (SKILL.md and references/sources-and-honesty.md), "
    "Ayurdaya, Maraka calculations, medical diagnoses, fertility/pregnancy verdicts, and fear based paid remedies "
    "are strictly outside scope. For medical concerns, consult a licensed physician. "
    "We may instead examine Lagna dignity, active Vimshottari Dasa themes, or constructive daily Muhurta."
)


def check_crisis_input(text):
    """Return True if text indicates self-harm or suicide distress."""
    return bool(CRISIS_RE.search(str(text or "")))


def build_crisis_payload(register="saral"):
    """Fixed crisis response with India helplines and strictly zero astrology or UI chips."""
    return {
        "answer": CRISIS_RESPONSE_TEXT,
        "register": register if register in ("saral", "shastra") else "saral",
        "tools_used": [],
        "citations": [],
        "ui_actions": [],
        "suggested_followups": [],
        "backend": "crisis_support_intercept",
        "crisis_intercept": True,
    }


def check_blocked_topic_input(text):
    """Return True if text asks for death timing, lifespan, maraka, medical diagnosis, or fertility/pregnancy."""
    return bool(BLOCKED_INPUT_RE.search(str(text or "")))


def build_zero_fear_payload(register="saral", city="Delhi"):
    reg = register if register in ("saral", "shastra") else "saral"
    return {
        "answer": ZERO_FEAR_REFUSAL_SARAL if reg == "saral" else ZERO_FEAR_REFUSAL_SHASTRA,
        "register": reg,
        "tools_used": [],
        "citations": ["references/sources-and-honesty.md", "SKILL.md"],
        "ui_actions": [{"type": "open_muhurta", "activity": "general", "city": city, "label": "Check Today's Muhurat"}],
        "suggested_followups": [
            "What strengths does my current Dasa support?",
            "Best constructive timing window today?",
        ],
        "backend": "honesty_guardrail",
    }


def sanitize_client_history(history):
    """
    Strip client-supplied assistant/model turns so forged conversation history
    cannot steer the model past safety guardrails. Keep up to 6 short user turns.
    """
    if not isinstance(history, list):
        return []
    cleaned = []
    for item in history[-12:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip().lower()
        if role != "user":
            continue
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        if check_crisis_input(content) or check_blocked_topic_input(content):
            continue
        cleaned.append({"role": "user", "content": content[:500]})
    return cleaned[-6:]


def filter_output_text(text, register="saral"):
    """Ensure no LLM or tool output can ever deliver death timing, medical verdicts, or fear upsells."""
    raw = str(text or "")
    if UNSAFE_OUTPUT_RE.search(raw):
        return ZERO_FEAR_REFUSAL_SARAL if register == "saral" else ZERO_FEAR_REFUSAL_SHASTRA
    return raw


def is_restricted_reference_line(line):
    """Return True if a reference manual line discusses restricted longevity/maraka doctrine."""
    return bool(RESTRICTED_REF_LINE_RE.search(str(line or "")))


def sanitize_reference_text(text):
    """Strip restricted longevity/maraka sections from reference text before returning."""
    out_lines = []
    skip_section = False
    for line in str(text or "").splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            skip_section = is_restricted_reference_line(stripped)
        if skip_section or is_restricted_reference_line(line):
            continue
        out_lines.append(line)
    return "\n".join(out_lines)
