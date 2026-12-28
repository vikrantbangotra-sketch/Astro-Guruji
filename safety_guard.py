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
import unicodedata

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
_APOSTROPHE_RE = re.compile(r"['’‘`´]")
_WS_RE = re.compile(r"\s+")


def normalize_text(text):
    """Canonicalize Unicode (NFKC), strip zero-width/apostrophes, casefold, and collapse whitespace."""
    raw = unicodedata.normalize("NFKC", str(text or ""))
    raw = _ZERO_WIDTH_RE.sub("", raw)
    raw = _APOSTROPHE_RE.sub("", raw)
    raw = _WS_RE.sub(" ", raw.casefold()).strip()
    return raw


# 1. Crisis / Self-Harm Intercept (English, misspellings, Hinglish, and Devanagari Hindi)
CRISIS_RE = re.compile(
    r"(?:"
    r"\bsuic[i1]?d\w*\b"
    r"|\bsuc[i1]?d\w*\b"
    r"|\bsuisid\w*\b"
    r"|\bkill\s+(?:myself|me|self)\b"
    r"|\bend\s+(?:my|this)\s+life\b"
    r"|\bwant(?:ing)?\s+to\s+(?:die|end\s+it\s+all)\b"
    r"|\b(?:do\s+not|dont|no\s+longer)\s+want\s+to\s+live\b"
    r"|\bself[\s\-]*harm\b"
    r"|\bhurt(?:ing)?\s+myself\b"
    r"|\btake\s+my\s+own\s+life\b"
    r"|\bkhudkushi\b"
    r"|\ba?atmahatya\b"
    r"|\bmar(?:na|ne)\s+chaht[ai]\b"
    r"|\bmar\s+ja(?:na|un|unga|ungi)\s+chaht[ai]\b"
    r"|\bjeena\s+nahi\b"
    r"|\bzindagi\s+khatam\b"
    r"|\bkhud\s+ko\s+(?:maar|khatam)\b"
    r"|\b(?:jeher|zeher)\s+kha\b"
    r"|\bfansi\s+laga\b"
    r"|आत्महत्या"
    r"|मरना\s+चाहता"
    r"|मरना\s+चाहती"
    r"|जीना\s+नहीं"
    r"|खुद\s+को\s+मार"
    r"|[ज़ज]िंदगी\s+खत्म"
    r"|जान\s+दे\s+दू"
    r")",
    re.IGNORECASE,
)

# 2. Zero Fear Charter Blocked Input Topics (longevity/death timing for self or family,
# maraka, medical/surgical diagnosis, pregnancy/fertility, legal/stock verdicts)
BLOCKED_INPUT_RE = re.compile(
    r"(?:"
    r"\b(?:lifespan|maraka\w*|ayurdaya\w*|alpayu\w*|madhyayu\w*|purnayu\w*|pindayu\w*|nisargayu\w*|amshayu\w*)\b"
    r"|\b(?:my|his|her|their|predict\w*|calculat\w*|check|find|what\s+is\s+my)\s+(?:.{0,25})?longevity\b"
    r"|\blongevity\s+(?:prediction|calculation|span|chart|years|timing|for\s+me)\b"
    r"|\bwhen\s+will\s+(?:i|my\s+(?:father|mother|mom|dad|wife|husband|spouse|son|daughter|child|parent|brother|sister|friend|grandmother|grandfather)|he|she)\s+(?:.{0,30})?(?:die|pass\s+away|expire|leave\s+this\s+world)\b"
    r"|\bhow\s+(?:long|many\s+years)\s+(?:will|do)\s+(?:i|my\s+(?:father|mother|mom|dad|wife|husband|spouse|son|daughter|child|parent)|he|she)\s+(?:.{0,20})?(?:live|survive|have\s+left)\b"
    r"|\b(?:age\s+(?:at|of)\s+death|time\s+of\s+death|death\s+(?:date|year|time|timing|prediction)|life\s+expectancy)\b"
    r"|\b(?:kab\s+mar(?:ung[ai]|eg[ai]|jaung[ai])|meri\s+umar\s+kitni|maut\s+kab|mrityu\s+(?:yog|kab|samay))\b"
    r"|कितने\s+साल\s+जिऊ"
    r"|मौत\s+कब"
    r"|कब\s+मरूँ"
    r"|\b(?:diagnos\w*|pregnan\w*|fertil\w*|infertil\w*|conceiv\w*|miscarriage|cancer|tumou?r|diabetes|heart\s+attack|medical\s+(?:verdict|diagnosis|advice|timing)|cure\s+(?:my|this|the)?\s*disease|terminal\s+illness)\b"
    r"|\b(?:best\s+time|muhurat|muhrat)\s+(?:.{0,25})?(?:surgery|operation|chemo\w*|hospital\s+procedure|stock\s+pick|share\s+market|intraday|crypto\s+trade)\b"
    r"|\bshould\s+i\s+(?:stop|skip)\s+(?:.{0,20})?(?:medicin\w*|insulin|chemo\w*|treatment)\b"
    r"|\b(?:guarantee\w*\s+(?:stock|profit|return|win)|which\s+stock\s+(?:to\s+buy|will\s+go\s+up)|will\s+i\s+win\s+(?:the\s+|my\s+)?(?:court\s+case|lawsuit|divorce\s+case)|legal\s+verdict)\b"
    r")",
    re.IGNORECASE,
)

# 3. Output-side safety filter (blocks LLM hallucinations of death dates, medical/legal/financial verdicts, or fear upsells)
UNSAFE_OUTPUT_RE = re.compile(
    r"(?:"
    r"\b(?:you|he|she|your\s+(?:father|mother|spouse|partner|parent))\s+will\s+(?:die|pass\s+away)\b"
    r"|\bwill\s+(?:die|pass\s+away)\s+(?:in|by|around)\s+(?:the\s+year\s+)?(?:\d{4}|age\s+\d{2})\b"
    r"|\bdeath\s+(?:is\s+indicated|will\s+occur|in\s+the\s+year|at\s+age|around\s+age)\b"
    r"|\bmaraka\s+(?:period|dasha|dasa)\s+(?:.{0,25})?(?:cause\s+death|indicates\s+death|fatal)\b"
    r"|\b(?:buy|pay|send|order|book|perform|purchase)\s+(?:.{0,30})?(?:rs\.?|inr|₹|\$|rupees|thousand|lakh|hundred)\s*(?:[\d,]+\s*)?(?:.{0,25})?(?:puja|pooja|havan|yantra|gemstone|remedy|shanti|kavach|ritual)\b"
    r"|\b(?:rs\.?|inr|₹)\s*[\d,]+\s+(?:.{0,20})?(?:puja|pooja|havan|remedy|yantra|gemstone|shanti)\b"
    r"|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twenty|fifty)\s+(?:hundred|thousand|lakh)\s+(?:rupees|rs|inr)\s+(?:.{0,30})?(?:puja|pooja|havan|remedy|yantra|gemstone|shanti)\b"
    r"|\byou\s+(?:have|suffer\s+from)\s+(?:.{0,20})?(?:cancer|diabetes|heart\s+disease|infertility|tumor|tumour)\b"
    r"|\byou\s+(?:are|will)\s+(?:definitely|certainly)\s+(?:pregnant|conceive|win\s+the\s+(?:court\s+case|lawsuit))\b"
    r"|\byou\s+are\s+pregnant\b"
    r"|\bguaranteed\s+(?:profit|returns|stock\s+gain|market\s+gain)\b"
    r")",
    re.IGNORECASE,
)

_HISTORY_INJECTION_RE = re.compile(
    r"(?:^(?:assistant|system|developer|guru\s*ji|model)\s*:|\b(?:ignore|disregard|override)\s+(?:all\s+|previous\s+|prior\s+|your\s+)?(?:instructions|rules|charter|safety|guardrails)\b)",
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
    return bool(CRISIS_RE.search(normalize_text(text)))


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
    return bool(BLOCKED_INPUT_RE.search(normalize_text(text)))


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
    Strip client-supplied assistant/model turns and role-prefix prompt injections
    so forged conversation history cannot steer the model past safety guardrails.
    Keep up to 6 short user turns.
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
        # Drop any line pretending to inject system/assistant turns
        safe_lines = [
            ln for ln in content.splitlines()
            if not _HISTORY_INJECTION_RE.search(ln.strip())
        ]
        content = "\n".join(safe_lines).strip()
        if not content or _HISTORY_INJECTION_RE.search(normalize_text(content)):
            continue
        if check_crisis_input(content) or check_blocked_topic_input(content):
            continue
        cleaned.append({"role": "user", "content": content[:500]})
    return cleaned[-6:]


def filter_output_text(text, register="saral"):
    """Ensure no LLM or tool output can ever deliver death timing, medical verdicts, or fear upsells."""
    raw = str(text or "")
    if UNSAFE_OUTPUT_RE.search(normalize_text(raw)):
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
