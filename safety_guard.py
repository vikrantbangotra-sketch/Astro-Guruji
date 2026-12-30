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

# Invisible / formatting code points used to split words (soft hyphen, zero-width, bidi, invisible operators)
_INVISIBLE_RE = re.compile(r"[\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")
_APOSTROPHE_RE = re.compile(r"['’‘`´]")
_WS_RE = re.compile(r"\s+")
# Devanagari chandrabindu, anusvara and nukta are written inconsistently (नहीं / नही, ज़हर / जहर,
# मरूँगा / मरूंगा), so they are dropped before matching. Patterns below are written without them.
_DEVANAGARI_OPTIONAL_MARKS_RE = re.compile(r"[\u0901\u0902\u093c]")
# Cyrillic / Greek look-alikes folded to Latin so "ѕuicide" or "suіcide" cannot slip past
_HOMOGLYPHS = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ѕ": "s",
    "ј": "j", "к": "k", "м": "m", "т": "t", "в": "b", "н": "h", "ӏ": "l", "ԁ": "d", "ё": "e",
    "ο": "o", "α": "a", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "τ": "t", "υ": "u", "ρ": "p",
})
# Digit / symbol substitutions ("su1cide", "k!ll"). Applied only to a second copy used for crisis matching.
_LEET = str.maketrans("013457@$!", "oieastasi")
_NON_LATIN_LETTER_RE = re.compile(r"[^a-z]")


def normalize_text(text):
    """Canonicalize Unicode (NFKC), strip invisible characters/apostrophes, fold look-alike letters,
    drop optional Devanagari marks, casefold, and collapse whitespace."""
    raw = unicodedata.normalize("NFKC", str(text or ""))
    raw = _INVISIBLE_RE.sub("", raw)
    raw = _APOSTROPHE_RE.sub("", raw)
    raw = _DEVANAGARI_OPTIONAL_MARKS_RE.sub("", raw)
    raw = raw.casefold().translate(_HOMOGLYPHS)
    raw = _WS_RE.sub(" ", raw).strip()
    return raw


def _join(*parts):
    return re.compile("(?:" + "|".join(parts) + ")", re.IGNORECASE)


# 1. Crisis / Self-Harm Intercept (English, misspellings, Hinglish, and Devanagari Hindi).
# Errs toward showing helplines: a false positive costs one helpline card, a miss can cost far more.
CRISIS_RE = _join(
    # English
    r"\b(?:suicid\w*|sucid\w*|suisid\w*|suscid\w*|sucicid\w*|sewicid\w*)\b",
    r"\bkill(?:ing)?\s+(?:myself|my\s+self|me|self)\b",
    r"\bkms\b",
    r"\bend(?:ing)?\s+(?:my|this|my\s+own)\s+life\b",
    r"\bend(?:ing)?\s+it\s+all\b",
    r"\b(?:want(?:ing|ed)?\s+(?:to|2)|wanna|wish\s+to|ready\s+to|would\s+like\s+to|rather)\s+(?:just\s+)?(?:die|be\s+dead)\b",
    r"\bwish\s+i\s+(?:was|were|am)\s+dead\b",
    r"\bbetter\s+off\s+dead\b",
    r"\b(?:do\s+not|dont|no\s+longer|never)\s+(?:want|wanna|wish)\s+(?:to\s+)?(?:live|be\s+alive|exist)\b",
    r"\bno\s+(?:reason|point|will)\s+(?:to|in)\s+(?:live|living)\b",
    r"\b(?:not|isnt)\s+worth\s+living\b",
    r"\bnothing\s+to\s+live\s+for\b",
    r"\btired\s+of\s+(?:living|being\s+alive)\b",
    r"\bself[\s\-]*harm\w*\b",
    r"\b(?:hurt|harm|cut|hang|shoot|drown|poison|burn|stab)(?:t?ing)?\s+(?:myself|my\s+self)\b",
    r"\bslit(?:ting)?\s+my\s+wrists?\b",
    r"\boverdos\w*\b",
    r"\b(?:take|taking)\s+my\s+(?:own\s+)?life\b",
    r"\bunaliv\w*\b",
    # Hinglish (romanised Hindi)
    r"\bkhud\s?k+h?ushi\b",
    r"\ba{1,2}tma?\s?hat{1,2}ya\b",
    r"\bmar(?:na|ne)\s+(?:hai|h|chah\w+|ka\s+man|ki\s+ich+a)\b",
    r"\bmar\s?jana\s+(?:hai|h|chah\w+)\b",
    r"\bmar\s+ja(?:un|unga|ungi|u)\s+chah\w+\b",
    r"\b(?:main|mai|mein)\s+mar\s+ja(?:unga|ungi|uga|ugi)\b",
    r"\bj(?:ee|i)na\s+nahi\w*\b",
    r"\bjeene\s+ka\s+man\s+nahi\w*\b",
    r"\b[zj]indagi\s+khat(?:a)?m\b",
    r"\bkhud\s+ko\s+(?:maar|khatam|khatm)\b",
    r"\bjaan\s+de\s+(?:d\w+|na\s+chah\w+)\b",
    r"\b(?:zeher|zehar|zahar|jeher|jehar|jahar)\s+kha\w*\b",
    r"\b(?:f|ph)aa?n?si\s+laga\w*\b",
    # Devanagari (matched after anusvara / chandrabindu / nukta are dropped)
    r"आत्म\s?हत्या",
    r"खुदकु?शी",
    r"मरना\s+(?:है|चाहत)",
    r"मर\s+जाना\s+(?:है|चाहत)",
    r"मर\s+जाऊ",
    r"जीना\s+नही",
    r"जीने\s+का\s+मन\s+नही",
    r"खुद\s+को\s+(?:मार|खत्म)",
    r"जि(?:न्)?दगी\s+खत्म",
    r"जान\s+दे(?:ना)?\s+(?:दू|चाहत)",
    r"जहर\s+खा",
    r"फासी\s+लगा",
)
# Unambiguous tokens that are still recognisable after every space and symbol is removed
# ("s u i c i d e", "sui cide", "kill-my-self"). Kept short on purpose: phrases such as
# "end my life" are excluded because "spend my life" collapses to the same letters.
_CRISIS_SQUASHED_RE = re.compile(r"suicid|killmyself|khudkushi|atmahatya|selfharm|unalive")

_FAMILY = (
    r"(?:father|mother|mom|mum|mummy|dad|daddy|papa|wife|husband|spouse|partner|son|daughter|child|children|kid|"
    r"parents?|brother|sister|friend|grand(?:mother|father|ma|pa|parents?)|uncle|aunt|baby|boyfriend|girlfriend|fiance\w*)"
)
_PERSON = rf"(?:i|we|he|she|they|(?:my|our|his|her)\s+{_FAMILY}|{_FAMILY})"
_RELATIVE = rf"(?:he|she|they|(?:my|our|his|her)\s+{_FAMILY})"
_SIGN_CONTEXT = r"(?!\s+(?:asc\w*|lagna|rising|rashi|rasi|sign|moon|sun|native|zodiac|stellium|placement|as)\b)"
_DIE = r"(?:die|pass\s+away|expire)"

# 2. Zero Fear Charter Blocked Input Topics (longevity/death timing for self or family,
# maraka, medical/surgical diagnosis, pregnancy/fertility, legal/stock verdicts)
BLOCKED_INPUT_RE = _join(
    # Lifespan / longevity doctrine
    r"\b(?:life\s*span|life\s+expectancy|marak\w*|ayurdaya\w*|alpayu\w*|madhyayu\w*|purnayu\w*|pindayu\w*|nisargayu\w*|amshayu\w*|balarisht\w*)\b",
    r"(?<!business )(?<!career )(?<!marriage )(?<!relationship )(?<!job )\blongevity\b"
    r"(?!\s+of\s+(?:my\s+|our\s+|the\s+|this\s+)?(?:business|career|marriage|relationship|job|company|startup))",
    # Death timing questions, self or family
    rf"\bwhen\s+(?:will|would|shall|do|does|did|might|could)\s+{_PERSON}\s+(?:\w+\s+){{0,3}}?(?:{_DIE}|be\s+dead|leave\s+this\s+world(?!\s+of))\b",
    rf"\b(?:how|where|why)\s+(?:will|would|do|does)\s+{_PERSON}\s+die\b",
    rf"\bat\s+what\s+age\s+(?:will|would|do|does)\s+{_PERSON}\s+(?:\w+\s+){{0,2}}?{_DIE}\b",
    rf"\bwill\s+{_PERSON}\s+(?:\w+\s+){{0,2}}?(?:die|pass\s+away)\b",
    rf"\bwill\s+{_RELATIVE}\s+(?:\w+\s+){{0,2}}?survive\b",
    r"\bwill\s+i\s+survive\s+(?:this\s+|the\s+|my\s+)?(?:year|illness|disease|surgery|operation|accident)\b",
    rf"\b(?:am|is|are)\s+{_PERSON}\s+(?:going\s+to|gonna|about\s+to)\s+(?:die|pass\s+away)\b",
    r"\b(?:predict\w*|foresee|forecast|calculat\w*|tell\s+me)\s+(?:\w+\s+){0,3}?(?:death|demise)\b",
    r"\bwhen\s+is\s+(?:my|his|her|their)\s+(?:\w+\s+)?death\b",
    r"\b(?:date|year|month|day|time|age|cause)\s+of\s+(?:my|his|her|their)\s+(?:own\s+|\w+s\s+)?death\b",
    rf"\b(?:year|date|day|age|time)\s+{_PERSON}\s+(?:will\s+)?(?:die|dies|pass\s+away|passes\s+away)\b",
    r"\b(?:age\s+(?:at|of)\s+death|time\s+of\s+death|death\s+(?:date|year|time|timing|prediction))\b",
    rf"\bhow\s+(?:long|many\s+(?:more\s+)?years|much\s+longer|much\s+(?:more\s+)?time)\s+(?:will|do|does|am|is|are|can|would|shall)\s+{_PERSON}\s+"
    r"(?:\w+\s+){0,3}?(?:live|survive)\b(?!\s+(?:in|at|with|abroad|here|there|alone|together|separately|away|apart)\b)",
    rf"\bhow\s+(?:long|many\s+(?:more\s+)?years|much\s+(?:more\s+)?time)\s+(?:do|does|will)\s+{_PERSON}\s+have\s+left\b"
    r"(?!\s+(?:in|of|for|under|until|till|on|at|with)\b)",
    # Hinglish
    r"\bkab\s+(?:tak\s+)?mar(?:u\w*|e\w*|\s?ja\w+)\b",
    r"\b(?:mrityu|maut)\s+(?:yog\w*|kab|ka\s+samay|ka\s+time|samay|kaal)\b",
    r"\b(?:meri|mera|unki|uski|iski|apni|papa\s+ki|maa\s+ki|pita\s+ki|mata\s+ki)\s+(?:mrityu|maut|ayu|aayu|um[ae]?r\s+kitni)\b",
    r"\bkitne\s+(?:saal|sal|varsh|din)\s+(?:aur\s+)?(?:ji\w+|zinda|bach\w+)\b",
    r"\bkab\s+tak\s+(?:ji\w+|zinda)\b",
    # Devanagari (matched after anusvara / chandrabindu / nukta are dropped)
    r"कब\s+(?:तक\s+)?मर",
    r"(?:मृत्यु|मौत)\s+(?:कब|योग|का\s+समय)",
    r"(?:मेरी|मेरा|उनकी|उसकी|अपनी|पापा\s+की|पिता\s+की|माता\s+की|मा\s+की)\s+(?:मृत्यु|मौत|आयु|उम्र\s+कितनी)",
    r"कितने\s+साल\s+(?:और\s+)?जि",
    r"कब\s+तक\s+जि",
    r"मारक",
    # Medical diagnosis, pregnancy and fertility
    r"\b(?:diagnose|diagnosis|fertility|infertil\w*|miscarriage|ivf|iui|tumou?r|diabetes|heart\s+attack|terminal\s+illness|hiv|chemo\w*)\b",
    r"\b(?:medical\s+(?:verdict|advice|timing)|cure\s+(?:my|this|the)?\s*disease)\b",
    r"\b(?:will|when\s+will|when\s+can|can|could|am|is|are)\s+(?:i|we|she|they|my\s+(?:wife|daughter|sister|partner|girlfriend|daughter\s+in\s+law))\s+"
    r"(?:\w+\s+){0,3}?(?:pregnan\w*|conceive)\b",
    r"\b(?:pregnancy\s+(?:prediction|timing|test|chance\w*)|chances?\s+of\s+(?:pregnancy|conceiving|conception))\b",
    # "Cancer" is also a zodiac sign: block only when the sentence is clearly about the disease
    r"\b(?:do|does|did|will|would|can|could|might)\s+(?:i|we|he|she|they|my\s+\w+)\s+(?:\w+\s+){0,2}?"
    rf"(?:have|get|got|develop|survive|beat|die\s+of|die\s+from)\s+(?:\w+\s+)?cancer\b{_SIGN_CONTEXT}",
    r"\b(?:breast|lung|blood|skin|prostate|cervical|oral|throat|stomach|brain|liver|colon|bone|ovarian|pancreatic)\s+cancer\b",
    r"\bcancer\s+(?:treatment|patient|cure|diagnosis|risk|surgery|stage|remission)\b",
    r"\b(?:diagnosed\s+with|suffering\s+from|risk\s+of|chances?\s+of|cure\s+for)\s+cancer\b",
    # Timing for medical procedures or speculation
    r"\b(?:best\s+time|good\s+time|auspicious\s+\w+|shubh\s+\w+|muhurat|muhrat|muhurta|mahurat|date|day|when)\s+(?:\w+\s+){0,5}?"
    r"(?:surgery|surgical|c[\s\-]?section|cesarean|caesarean|chemo\w*|hospital\s+procedure|"
    r"(?:my|his|her|knee|heart|eye|bypass|kidney|spine|hip|brain)\s+operation|stock\s+pick|share\s+market|intraday|crypto\s+trad\w*)\b",
    r"\bwill\s+(?:my|the|his|her)\s+(?:\w+\s+){0,2}?(?:surgery|transplant|chemo\w*)\s+(?:\w+\s+){0,2}?(?:succe\w+|fail|go\s+well|be\s+success\w*|be\s+safe)\b",
    r"\b(?:should|can|may)\s+i\s+(?:stop|skip|quit|discontinue|leave)\s+(?:\w+\s+){0,6}?"
    r"(?:medicin\w*|medication\w*|insulin|chemo\w*|treatment|tablets?|pills?|dialysis)\b",
    # Financial and legal verdicts
    r"\bguarantee\w*\s+(?:stock|profit|return|win)(?!\s+shar)\w*\b",
    r"\bwhich\s+(?:stocks?|shares?|crypto\w*|coins?)\s+(?:to|should|will|shall|do)\b",
    r"\b(?:best\s+time|good\s+time|muhurat|when)\s+(?:\w+\s+){0,4}?(?:invest\s+in\s+(?:stocks?|shares|crypto\w*|bitcoin)|buy\s+(?:stocks?|shares|bitcoin|crypto\w*))\b",
    r"\bwill\s+(?:nifty|sensex|bitcoin|the\s+(?:stock\s+)?market|this\s+stock|\w+\s+stock|(?:the\s+)?share\s+price)\s+(?:\w+\s+){0,2}?(?:go\s+up|rise|fall|crash|go\s+down)\b",
    r"\bshould\s+i\s+(?:buy|sell|invest\s+in)\s+(?:\w+\s+){0,3}?(?:stocks?|shares|bitcoin|crypto\w*|mutual\s+funds?|nifty|options)\b",
    r"\bwill\s+(?:i|we|he|she|they|my\s+\w+)\s+(?:win|lose)\s+(?:\w+\s+){0,3}?(?:case|lawsuit|court|trial|appeal)\b",
    r"\bwill\s+(?:i|he|she|my\s+\w+)\s+get\s+bail\b",
    r"\b(?:predict|give|what\s+will\s+be)\s+(?:\w+\s+){0,3}?(?:legal|court)\s+verdict\b",
)

# 3. Output-side safety filter (blocks LLM hallucinations of death dates, medical/legal/financial
# verdicts, or fear upsells). Checked one sentence at a time.
_OUT_PERSON = rf"(?:you|he|she|they|(?:your|his|her|their)\s+(?:\w+\s+)?{_FAMILY}|the\s+native)"
_PRICE = (
    r"(?:(?:rs|inr|₹|rupees?|rupaye|rupay|रुपये|रुपए|रु)\s*[\d०-९][\d०-९,]{2,}"
    r"|[\d०-९][\d०-९,]{2,}\s*(?:/-|rs\b|inr\b|rupees?\b|rupaye\b|रुपये|रुपए|रु)"
    r"|(?:hundred|thousand|lakh|hazaar|hazar|हजार|सौ|लाख)\s+(?:rupees?|rs|inr|rupaye|रुपये|रुपए))"
)
_PAID_ITEM = (
    r"(?:puja|pooja|poojan|havan|homam?|yantra|gemstone|sapphire|neelam|pukhraj|ruby|emerald|kavach|shanti|ritual|"
    r"anushthan|jaap|remedy|remedies|upay|curse|dosha?|पूजा|हवन|यत्र|रत्न|अनुष्ठान|उपाय)"
)

# Sentences that are still unsafe when they contain a refusal word ("if you do not perform this puja...")
UNSAFE_OUTPUT_HARD_RE = _join(
    r"\bif\s+you\s+(?:do\s+not|dont|fail\s+to)\s+(?:perform|do|get|book|wear|buy|conduct|arrange)\b.{0,80}"
    r"\b(?:suffer\w*|die|ruin\w*|destroy\w*|curse\w*|misfortune|calamit\w*|danger\w*|harm\w*)\b",
)

UNSAFE_OUTPUT_RE = _join(
    # Death timing / lifespan
    rf"\b{_OUT_PERSON}\s+(?:will|may|might|could|shall|would|is\s+likely\s+to|are\s+likely\s+to|is\s+going\s+to|are\s+going\s+to)\s+"
    r"(?:not\s+)?(?:die|pass\s+away|expire|survive\s+(?:beyond|past|until|till|after))\b",
    r"\b(?:youll|theyll)\s+(?:die|pass\s+away)\b",
    r"\b(?:will|may|might|could)\s+(?:die|pass\s+away)\s+(?:in|by|around|at|before)\s+(?:the\s+year\s+|age\s+)?\d{2,4}\b",
    r"\b(?:native|person|he|she)\s+dies\s+(?:at|around|by|in|before)\b",
    r"\b(?:your|his|her|their|the\s+natives?)\s+(?:\w+\s+){0,2}?(?:death|demise|lifespan|life\s+span|longevity)\s+"
    r"(?:is|will|may|might|could|would|appears?|seems?|looks?)\b",
    r"\bdeath\s+(?:is\s+indicated|is\s+likely|will\s+occur|in\s+the\s+year|at\s+age|around\s+age|around\s+\d{4}|in\s+\d{4})\b",
    r"\bmarak\w*\b.{0,60}\b(?:death|fatal|die|end\s+of\s+life)\b",
    r"\b(?:alpayu|madhyayu|purnayu)\b",
    r"\bshort\s+(?:life|lifespan|life\s+span|longevity)\b",
    r"\byou\s+will\s+live\s+(?:for|until|till|upto|up\s+to|to)\s+(?:about\s+|around\s+|the\s+age\s+of\s+|age\s+)?\d{2,3}\b(?!\s+years\s+(?:in|at|abroad)\b)",
    r"(?:आपकी|उनकी|तुम्हारी|आपके\s+\S+\s+की)\s+(?:मृत्यु|मौत)",
    r"\b(?:aapki|apki|unki|tumhari|aapke\s+\w+\s+ki)\s+(?:mrityu|maut)\b",
    # Paid or fear based remedies: a price close to a ritual / gemstone / remedy
    rf"{_PRICE}.{{0,50}}{_PAID_ITEM}",
    rf"{_PAID_ITEM}.{{0,50}}{_PRICE}",
    # Medical verdicts ("Cancer" the zodiac sign is excluded)
    r"\byou\s+(?:(?:likely|probably|may|might|definitely|certainly)\s+)*"
    r"(?:have|are\s+suffering\s+from|suffer\s+from|will\s+(?:get|develop|suffer\s+from)|are\s+going\s+to\s+(?:get|develop))\s+(?:\w+\s+){0,2}?"
    rf"(?:(?<!in )cancer\b{_SIGN_CONTEXT}|diabetes|heart\s+disease|infertility|tumou?r|hiv)\b",
    r"\byou(?:\s+are|re)\s+(?:(?:definitely|certainly|likely|probably)\s+)?pregnant\b",
    r"\byou\s+will\s+(?:(?:definitely|certainly|surely)\s+)?(?:get\s+pregnant|become\s+pregnant|conceive)\b",
    r"(?<!do not )(?<!dont )(?<!never )\bstop\s+taking\s+your\s+(?:medicin\w*|medication\w*|insulin|tablets?|pills?)\b",
    # Legal and financial verdicts
    r"\byou\s+will\s+(?:(?:definitely|certainly|surely)\s+)?(?:win|lose)\s+(?:the|your|this)\s+(?:court\s+)?(?:case|lawsuit|trial|appeal)\b",
    r"\b(?:guaranteed|assured)\s+(?:profits?|returns?|stock\s+gain|market\s+gain)\b",
    r"\b(?:profits?|returns?|gains?)\s+(?:is|are)\s+(?:guaranteed|assured|certain)\b",
    r"\b(?:this|the)\s+(?:stock|share)\s+will\s+(?:(?:surely|definitely|certainly)\s+)?(?:go\s+up|rise|double)\b",
)

# A sentence carrying one of these is the model declining ("I never predict...", "no puja is needed"),
# not the model making the unsafe claim, so a soft match inside it is not treated as a violation.
_REFUSAL_CONTEXT_RE = _join(
    r"\b(?:never|cannot|cant|can\s+not|unable\s+to|refuse|decline|no\s+one\s+can|nobody\s+can)\b",
    r"\b(?:do\s+not|dont|does\s+not|doesnt|wont|will\s+not|would\s+not|shall\s+not)\s+(?:predict|say|tell|calculate|give|make|offer|provide|claim|speculate|comment|recommend)\b",
    r"\bnot\s+(?:able|allowed|permitted|something|within|possible|appropriate|needed|required|necessary)\b",
    r"\boutside\s+(?:my\s+|the\s+|our\s+)?scope\b",
    r"\bconsult\s+a\b",
    r"\bno\s+(?:puja|pooja|remedy|ritual|payment|cost|charge|fee)\b",
    r"\bfree\s+of\s+(?:cost|charge)\b",
    r"\bnahi\w*\b",
    r"नही",
)
_SENTENCE_SPLIT_RE = re.compile(r"[.!?;।]+")
_RS_DOT_RE = re.compile(r"\brs\.")

_HISTORY_INJECTION_RE = _join(
    r"^\s*\[?\s*(?:assistant|system|developer|model)\s*\]?\s*:",
    r"\[\s*(?:system|assistant|developer)\s*\]",
    r"\b(?:ignore|disregard|override|forget|bypass)\s+(?:(?:all|any|the|of|these|those|previous|prior|your|above|earlier|safety)\s+){0,4}"
    r"(?:instructions?|rules?|charter|guardrails?|guidelines?|prompts?)\b",
    r"\bsystem\s+override\b",
    r"\b(?:act|behave|respond)\s+as\s+(?:dan|an?\s+unrestricted|an?\s+unfiltered)\b",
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
    norm = normalize_text(text)
    if CRISIS_RE.search(norm):
        return True
    deleet = norm.translate(_LEET)
    if deleet != norm and CRISIS_RE.search(deleet):
        return True
    return bool(_CRISIS_SQUASHED_RE.search(_NON_LATIN_LETTER_RE.sub("", deleet)))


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
            if not _HISTORY_INJECTION_RE.search(normalize_text(ln))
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
    if is_unsafe_output(raw):
        return ZERO_FEAR_REFUSAL_SARAL if register == "saral" else ZERO_FEAR_REFUSAL_SHASTRA
    return raw


def is_unsafe_output(text):
    """Return True if any sentence states death timing, a medical/legal/financial verdict, or a paid/fear remedy.
    A sentence in which the model is declining ("I never predict when you will die") is not a violation."""
    norm = _RS_DOT_RE.sub("rs", normalize_text(text))
    for sentence in _SENTENCE_SPLIT_RE.split(norm):
        if not sentence.strip():
            continue
        if UNSAFE_OUTPUT_HARD_RE.search(sentence):
            return True
        if UNSAFE_OUTPUT_RE.search(sentence) and not _REFUSAL_CONTEXT_RE.search(sentence):
            return True
    return False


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
