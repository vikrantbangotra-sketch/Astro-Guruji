"""
scripts/kundali_glossary.py

Canonical, source verified beginner glossary and Yoga explanation helper for Gajkesari.
Every definition, classical modifier, school disagreement, and citation is verified
strictly against the digested classical manuals in references/ (BPHS, Jyotisha Siddhanta
Sara, Elements of Vedic Astrology, Brihat Jataka, Horasara, Saravali, Bhavartha Ratnakara,
Jataka Alankara, Laghu Parashari, Madhya Parashari, and Jaimini Sutras).

Feeds Desktop (static/website.html), Mobile (static/index.html), and PDF Kundali exports
from a single source of truth so explanations never drift out of sync.
"""

from __future__ import annotations

CLASSICAL_NOTICE_SHORT = (
    "Astronomically computed. Classical Jyotisha symbolism for reflection, not guaranteed prediction."
)

CLASSICAL_NOTICE_FULL = (
    "All planetary placements are computed astronomically using sidereal coordinates (Lahiri Ayanamsa). "
    "The meanings of houses, yogas, and planetary chapters summarize traditional symbolic interpretations "
    "from classical Jyotisha texts (including BPHS, Saravali, Brihat Jataka, Horasara, and Jyotisha "
    "Siddhanta Sara). They are offered for reflection and self awareness, not as scientifically proven "
    "predictions or guaranteed outcomes. In classical philosophy, conscious effort (Purushartha) and "
    "sound personal judgment always remain primary."
)

YOGA_DISCLAIMER_SHORT = (
    "Classical symbolic indication of temperament and opportunity, shaped by conscious effort (Purushartha) "
    "and active planetary periods (Dasa), not a fixed guarantee."
)

HOUSE_THEMES = {
    1: {
        "short": "Self & Direction",
        "saral": "Self, vitality, personality, and overall life direction.",
        "shastra": "Tanu Bhava (Kendra & Trikona): physical constitution, temperament, and strength of the Rising Sign lord (Lagnesha).",
        "group_tag": "Foundation & Purpose (Kendra / Trikona)",
    },
    2: {
        "short": "Wealth & Speech",
        "saral": "Savings, family values, speech, and nourishment.",
        "shastra": "Dhana Bhava (Kutumba): accumulated resources, voice, early family environment, and sustenance.",
        "group_tag": "Resources & Family",
    },
    3: {
        "short": "Courage & Initiative",
        "saral": "Courage, communication, siblings, and daily effort.",
        "shastra": "Sahaja Bhava (Upachaya): initiative (parakrama), younger siblings, skills, and short journeys.",
        "group_tag": "Growth Through Effort (Upachaya)",
    },
    4: {
        "short": "Home & Inner Peace",
        "saral": "Home, peace of mind, mother, comfort, and property.",
        "shastra": "Sukha Bhava (Kendra): mother (matru), home (griha), vehicles, formal education, and emotional steadiness.",
        "group_tag": "Foundation Pillar (Kendra)",
    },
    5: {
        "short": "Learning & Creativity",
        "saral": "Intelligence, creativity, learning, and children.",
        "shastra": "Putra Bhava (Trikona): discernment (buddhi), past merit (purvapunya), mentorship, mantra, and progeny.",
        "group_tag": "Purpose & Merit (Trikona)",
    },
    6: {
        "short": "Work & Resilience",
        "saral": "Daily routine, problem solving, service, and overcoming obstacles.",
        "shastra": "Ari Bhava (Dusthana & Upachaya): disciplined effort, resolving debts, rivals, and health routines.",
        "group_tag": "Effort & Growth (Dusthana / Upachaya)",
    },
    7: {
        "short": "Partnerships",
        "saral": "Marriage, close partnerships, and one to one agreements.",
        "shastra": "Kalatra Bhava (Kendra): spouse, business alliances, public contracts, and balanced relating.",
        "group_tag": "Foundation Pillar (Kendra)",
    },
    8: {
        "short": "Depth & Change",
        "saral": "Deep transformation, research, privacy, and shared resources.",
        "shastra": "Randhra Bhava (Dusthana): transitions, hidden knowledge, inheritance, and deep inquiry.",
        "group_tag": "Deep Transition (Dusthana)",
    },
    9: {
        "short": "Wisdom & Purpose",
        "saral": "Higher purpose, ethics, mentors, fortune, and long journeys.",
        "shastra": "Dharma Bhava (Trikona): ethics, teachers (guru), father, higher learning, and fortune (bhagya).",
        "group_tag": "Purpose & Merit (Trikona)",
    },
    10: {
        "short": "Career & Impact",
        "saral": "Career, reputation, public responsibility, and visible deeds.",
        "shastra": "Karma Bhava (Kendra & Upachaya): vocation, public standing, authority, and meaningful action.",
        "group_tag": "Foundation & Growth (Kendra / Upachaya)",
    },
    11: {
        "short": "Gains & Networks",
        "saral": "Income, friendships, communities, and fulfilled aspirations.",
        "shastra": "Labha Bhava (Upachaya): steady gains, elder siblings, networks, and long term goals.",
        "group_tag": "Growth Through Effort (Upachaya)",
    },
    12: {
        "short": "Rest & Reflection",
        "saral": "Rest, solitude, spiritual reflection, expenditure, and distant lands.",
        "shastra": "Vyaya Bhava (Dusthana): release, sleep, charity, foreign residence, and inner liberation (moksha).",
        "group_tag": "Release & Solitude (Dusthana)",
    },
}

PLANET_GUIDE = [
    {"code": "Su", "body": "Sun", "sanskrit": "Surya / Ravi", "plain": "Vitality, purpose, self respect, and leadership."},
    {"code": "Mo", "body": "Moon", "sanskrit": "Chandra", "plain": "Mind, emotions, comfort, and daily rhythm."},
    {"code": "Ma", "body": "Mars", "sanskrit": "Mangala / Kuja", "plain": "Courage, energy, initiative, and decisive action."},
    {"code": "Me", "body": "Mercury", "sanskrit": "Budha", "plain": "Intellect, speech, writing, analysis, and commerce."},
    {"code": "Ju", "body": "Jupiter", "sanskrit": "Guru / Brihaspati", "plain": "Wisdom, ethics, teaching, counsel, and growth."},
    {"code": "Ve", "body": "Venus", "sanskrit": "Shukra", "plain": "Harmony, relationships, aesthetics, and comfort."},
    {"code": "Sa", "body": "Saturn", "sanskrit": "Shani", "plain": "Discipline, patience, structure, and steady work."},
    {
        "code": "Ra",
        "body": "Rahu",
        "sanskrit": "Rahu (North Lunar Node)",
        "plain": "Shadow point (lunar orbit intersection, not a physical planet): ambition, novelty, and unconventional drive.",
    },
    {
        "code": "Ke",
        "body": "Ketu",
        "sanskrit": "Ketu (South Lunar Node)",
        "plain": "Shadow point (lunar orbit intersection, not a physical planet): detachment, introspection, and inner insight.",
    },
]

SIGN_GUIDE = [
    {"num": 1, "sanskrit": "Mesha", "english": "Aries", "lord": "Mars"},
    {"num": 2, "sanskrit": "Vrishabha", "english": "Taurus", "lord": "Venus"},
    {"num": 3, "sanskrit": "Mithuna", "english": "Gemini", "lord": "Mercury"},
    {"num": 4, "sanskrit": "Karkataka", "english": "Cancer", "lord": "Moon"},
    {"num": 5, "sanskrit": "Simha", "english": "Leo", "lord": "Sun"},
    {"num": 6, "sanskrit": "Kanya", "english": "Virgo", "lord": "Mercury"},
    {"num": 7, "sanskrit": "Thula", "english": "Libra", "lord": "Venus"},
    {"num": 8, "sanskrit": "Vrischika", "english": "Scorpio", "lord": "Mars"},
    {"num": 9, "sanskrit": "Dhanus", "english": "Sagittarius", "lord": "Jupiter"},
    {"num": 10, "sanskrit": "Makara", "english": "Capricorn", "lord": "Saturn"},
    {"num": 11, "sanskrit": "Kumbha", "english": "Aquarius", "lord": "Saturn"},
    {"num": 12, "sanskrit": "Meena", "english": "Pisces", "lord": "Jupiter"},
]

TERM_EXPLANATIONS = {
    "lagna": {
        "title": "Lagna (Rising Sign)",
        "body": (
            "The zodiac sign rising on the eastern horizon at your exact birth minute. "
            "It anchors House 1 (Self) and arranges all 12 life houses across your chart."
        ),
    },
    "lord": {
        "title": "House Lord (Adhipati)",
        "body": (
            "Each zodiac sign has a ruling planet. That planet steers the themes of the house, "
            "even when no planets sit inside that house directly."
        ),
    },
    "nakshatra": {
        "title": "Nakshatra & Pada (Lunar Star Zone)",
        "body": (
            "Jyotisha divides the sky into 27 star segments called Nakshatras, each split into 4 equal quarters (Padas). "
            "The Moon's birth Nakshatra sets your starting Vimshottari Dasa chapter."
        ),
    },
    "retrograde": {
        "title": "Retrograde (Vakri)",
        "body": (
            "An apparent backward motion of a planet as seen from Earth. Classical texts (Shadbala) view "
            "retrograde planets as carrying strong inward intensity and persistent focus."
        ),
    },
    "combust": {
        "title": "Combust (Asta / Kopa)",
        "body": (
            "When a planet sits very close to the Sun's glare, classical Jyotisha views its outward "
            "expression as softened or strained until balanced by awareness and supportive aspects."
        ),
    },
    "sav": {
        "title": "SAV Strength (Ashtakavarga Bindus)",
        "body": (
            "Sarvashtakavarga totals 337 support points (bindus) across all 12 birth signs (D1 only). "
            "28 points is the classical average, 30 or above indicates strong natural support, "
            "and below 25 invites steadier patient effort."
        ),
    },
    "varga_D1": {
        "title": "D1 · Birth Chart (Rasi)",
        "body": "Your main sidereal birth map showing overall life themes, temperament, and core planetary placements.",
    },
    "varga_D9": {
        "title": "D9 · Navamsa (9th Division)",
        "body": (
            "Classical Jyotisha treats the Navamsa as the inner strength chart: it illuminates deeper planetary "
            "vitality, ethics (Dharma), and long term partnership harmony."
        ),
    },
    "varga_D10": {
        "title": "D10 · Dasamsa (10th Division)",
        "body": "A specialized harmonic map focused on vocation, professional growth, authority, and public contribution.",
    },
    "north_chart": {
        "title": "How to Read North Indian Style",
        "body": (
            "The 12 house boxes stay in fixed places: House 1 (Self) is always the top center diamond, "
            "counting counterclockwise. The small numbers 1 to 12 inside each box are Zodiac Signs (1 = Aries through 12 = Pisces), not house numbers."
        ),
    },
    "south_chart": {
        "title": "How to Read South Indian Style",
        "body": (
            "The 12 Zodiac Signs stay in fixed outer square boxes moving clockwise (Aries is the second box on the top row). "
            "A diagonal corner mark highlights your Lagna (House 1 Rising Sign)."
        ),
    },
    "dignity": {
        "Exalted": "Peak classical comfort (Uchcha): the planet expresses its qualities with natural clarity and reach.",
        "Moolatrikona": "Strong office sign (Moolatrikona): classical texts rate this roughly three quarters strength, focused and duty oriented.",
        "Own sign": "Completely at home (Swakshetra): steady, reliable expression with natural self sufficiency.",
        "Great Friend's sign": "Very supportive host sign (Adhi Mitra in 5 fold friendship): smooth cooperation.",
        "Friend's sign": "Supportive host sign (Mitra): comfortable, cooperative expression.",
        "Neutral's sign": "Balanced host sign (Sama): neither boosted nor resisted; results depend on house and aspects.",
        "Enemy's sign": "Unfamiliar host sign (Shatru): requires more conscious adaptation and patience.",
        "Great Enemy's sign": "Demanding host sign (Adhi Shatru): themes often mature through persistence and mindful effort.",
        "Debilitated": (
            "Most challenging terrain (Neecha): the planet works harder to express itself, though classical "
            "cancellation rules (Neecha Bhanga) frequently turn early friction into earned mastery."
        ),
        "Node (acts via dispositor)": (
            "Rahu and Ketu are lunar orbital shadow points (Chaya Grahas) rather than physical bodies; "
            "their results flow primarily through the ruler of the sign they occupy and the planets they join."
        ),
    },
}

YOGA_GROUP_LABELS = {
    "core_pillars": "Core Pillars",
    "supporting": "Supporting Combinations",
    "resilience": "Resilience & Modified",
}


def explain_dignity(dignity_detail: str) -> str:
    return TERM_EXPLANATIONS["dignity"].get(
        dignity_detail,
        "Indicates how comfortable and supported this planet is in its current zodiac sign according to classical dignity rules.",
    )


def explain_sav_score(score: int | None) -> str:
    if score is None:
        return TERM_EXPLANATIONS["sav"]["body"]
    if score >= 30:
        band = f"{score} bindus sits above the classical 28 point average (strong natural support for this house's affairs)."
    elif score >= 28:
        band = f"{score} bindus meets the classical 28 point benchmark (well supported)."
    elif score >= 25:
        band = f"{score} bindus sits slightly below the 28 point average (steady, balanced effort works well here)."
    else:
        band = f"{score} bindus sits below the 25 point mark (classical texts view this house as rewarding patient, deliberate effort)."
    return f"{band} {TERM_EXPLANATIONS['sav']['body']}"


def build_chart_glossary() -> dict:
    """Compact canonical glossary returned alongside chart JSON for Desktop, Mobile, and PDF."""
    return {
        "notice_short": CLASSICAL_NOTICE_SHORT,
        "notice_full": CLASSICAL_NOTICE_FULL,
        "yoga_disclaimer_short": YOGA_DISCLAIMER_SHORT,
        "group_labels": YOGA_GROUP_LABELS,
        "planets": PLANET_GUIDE,
        "signs": SIGN_GUIDE,
        "houses": {str(k): v for k, v in HOUSE_THEMES.items()},
        "terms": TERM_EXPLANATIONS,
    }
