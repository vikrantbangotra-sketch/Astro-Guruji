"""
scripts/matchmaking_engine.py

Deterministic Vedic Kundali Milan (Matchmaking) Engine for Gajkesari.
Aligned cell-for-cell with Dr. K.S. Charak's *Elements of Vedic Astrology*
(Chapter XXVII, Tables XXVII-1 through XXVII-8) and *Muhurta Chintamani*.

Includes:
- Exact 36 Guna Ashtakoota (Varna, Vashya, Tara, Yoni, Graha Maitri, Gana, Bhakoot, Nadi)
- Charak Mangala (Kuja) Dosha across houses {1, 4, 7, 8, 12} from Lagna & Moon
  with classical neutralisation (mutual Manglik, partner malefic in 1/4/7/8/12,
  Mars own/exalted dignity, benefic Jupiter aspect on Mars)
- True cross-chart D1 & D9 Navamsa synastry (Ascendant axis, cross Venus-Mars,
  D9 Lagna & D9 7th lord strength, symmetric Vimshottari Dasa sync)
- Tiered Practical Solutions & Verified Acharya Guidance:
  * Easy/mild frictions get immediate, free, self-guided practical steps.
  * Difficult/active doshas (uncancelled Nadi, Bhakoot, active Manglik, or < 18 Gunas)
    provide constructive guidance and route personalized remedial solutions directly
    to verified human Acharyas — zero fear, zero fatalism, zero automated paid rituals.
"""

from __future__ import annotations

import argparse
import datetime as dt
import math
from typing import Any

from scripts.cast_chart import (
    CITIES,
    DEBIL,
    EXALT,
    NAKS,
    NATURAL_FRIENDS,
    OWN,
    SIGN_LORDS,
    SIGNS,
    SIGNS_EN,
    city_utc_offset,
    compute as compute_chart,
    format_utc_offset,
)

# ---------------------------------------------------------------------------
# 1. DR. K.S. CHARAK CH. XXVII EXACT TABLES
# ---------------------------------------------------------------------------

# Table XXVII-1: Varna rank by sign index (0=Aries .. 11=Pisces)
# Brahmin=4 (Cancer, Scorpio, Pisces), Kshatriya=3 (Aries, Leo, Sagittarius),
# Vaishya=2 (Taurus, Virgo, Capricorn), Shudra=1 (Gemini, Libra, Aquarius)
SIGN_VARNA_RANK = [3, 2, 1, 4, 3, 2, 1, 4, 3, 2, 1, 4]
VARNA_NAMES = {4: "Brahmin", 3: "Kshatriya", 2: "Vaishya", 1: "Shudra"}

# Table XXVII-2 (p. 454): Exact Charak Vashya Matrix — VASHYA_MATRIX[bride][groom]
# Notice Simha (Vanachara) bride scores 0 with Chatushpada, Manava, Jalachara, and Keeta.
VASHYA_MATRIX = {
    "Chatushpada": {"Chatushpada": 2.0, "Manava": 1.0, "Jalachara": 1.0, "Vanachara": 0.5, "Keeta": 1.0},
    "Manava":      {"Chatushpada": 1.0, "Manava": 2.0, "Jalachara": 0.5, "Vanachara": 0.0, "Keeta": 1.0},
    "Jalachara":   {"Chatushpada": 1.0, "Manava": 0.5, "Jalachara": 2.0, "Vanachara": 1.0, "Keeta": 1.0},
    "Vanachara":   {"Chatushpada": 0.0, "Manava": 0.0, "Jalachara": 0.0, "Vanachara": 2.0, "Keeta": 0.0},
    "Keeta":       {"Chatushpada": 1.0, "Manava": 1.0, "Jalachara": 1.0, "Vanachara": 0.0, "Keeta": 2.0},
}

# Table XXVII-4 (p. 456-457): 27 Nakshatras -> 14 Animal Yonis
NAK_YONI = [
    "Horse", "Elephant", "Sheep", "Serpent", "Serpent", "Dog", "Cat", "Sheep", "Cat",
    "Rat", "Rat", "Cow", "Buffalo", "Tiger", "Buffalo", "Tiger", "Deer", "Deer",
    "Dog", "Monkey", "Mongoose", "Monkey", "Lion", "Horse", "Lion", "Cow", "Elephant",
]

# Exact 14x14 Yoni Matrix from Dr. K.S. Charak, Elements of Vedic Astrology, Table XXVII-4 (p. 457)
_YONI_ORDER = [
    "Horse", "Elephant", "Sheep", "Serpent", "Dog", "Cat", "Rat",
    "Cow", "Buffalo", "Tiger", "Deer", "Monkey", "Mongoose", "Lion",
]
_YONI_ROWS = [
    [4, 2, 3, 2, 2, 3, 3, 2, 0, 1, 3, 2, 2, 1],  # Ashwa (Horse)
    [2, 4, 3, 2, 2, 3, 2, 3, 3, 1, 3, 2, 2, 0],  # Gaja (Elephant)
    [3, 3, 4, 2, 2, 3, 2, 3, 3, 1, 3, 0, 2, 1],  # Mesha (Sheep/Ram)
    [2, 2, 2, 4, 2, 1, 1, 2, 2, 2, 2, 1, 0, 2],  # Sarpa (Serpent)
    [2, 2, 2, 2, 4, 1, 1, 2, 2, 2, 0, 2, 2, 2],  # Shwana (Dog)
    [3, 3, 3, 1, 1, 4, 0, 3, 3, 2, 3, 2, 2, 2],  # Marjara (Cat)
    [3, 2, 2, 1, 1, 0, 4, 3, 3, 2, 3, 2, 1, 2],  # Mushaka (Rat)
    [2, 3, 3, 2, 2, 3, 3, 4, 3, 0, 3, 2, 2, 1],  # Gau (Cow)
    [0, 3, 3, 2, 2, 3, 3, 3, 4, 1, 3, 2, 2, 1],  # Mahisha (Buffalo)
    [1, 1, 1, 2, 2, 2, 2, 0, 1, 4, 1, 2, 2, 3],  # Vyaghra (Tiger)
    [3, 3, 3, 2, 0, 3, 3, 3, 3, 1, 4, 2, 2, 1],  # Mriga (Deer)
    [2, 2, 0, 1, 2, 2, 2, 2, 2, 2, 2, 4, 2, 2],  # Vanara (Monkey)
    [2, 2, 2, 0, 2, 2, 1, 2, 2, 2, 2, 2, 4, 2],  # Nakula (Mongoose)
    [1, 0, 1, 2, 2, 2, 2, 1, 1, 3, 1, 2, 2, 4],  # Simha (Lion)
]
YONI_INDEX = {name: i for i, name in enumerate(_YONI_ORDER)}

# Table XXVII-6 (p. 458): Gana groups & directional matrix
DEVA_NAKS = {0, 4, 6, 7, 12, 14, 16, 21, 26}
MANUSHYA_NAKS = {1, 3, 5, 10, 11, 19, 20, 24, 25}
RAKSHASA_NAKS = {2, 8, 9, 13, 15, 17, 18, 22, 23}

GANA_MATRIX = {
    "Deva":     {"Deva": 6.0, "Manushya": 5.0, "Rakshasa": 1.0},
    "Manushya": {"Deva": 6.0, "Manushya": 6.0, "Rakshasa": 0.0},
    "Rakshasa": {"Deva": 0.0, "Manushya": 0.0, "Rakshasa": 6.0},
}

# Table XXVII-8 (p. 460): Nadi groups
ADI_NAKS = {0, 5, 6, 11, 12, 17, 18, 23, 24}
MADHYA_NAKS = {1, 4, 7, 10, 13, 16, 19, 22, 25}
ANTYA_NAKS = {2, 3, 8, 9, 14, 15, 20, 21, 26}

# Table XXVII-3 (p. 455): Tara names & benefic/malefic flags
TARA_LABELS = {
    1: ("Janma", True),
    2: ("Sampat", True),
    3: ("Vipat", False),
    4: ("Kshema", True),
    5: ("Pratyari", False),
    6: ("Sadhaka", True),
    7: ("Naidhana", False),
    8: ("Mitra", True),
    9: ("Parama Mitra", True),
}

# Charak Ch. XXVII p. 451: Mangala Dosha houses {1, 4, 7, 8, 12} from Lagna and Moon
MANGLIK_HOUSES = {1, 4, 7, 8, 12}
COUNTER_MALEFICS = ("Sun", "Saturn", "Rahu", "Ketu")

# Common spelling aliases & diaspora city coordinates/timezones beyond cast_chart.CITIES
_CITY_ALIASES = {
    "dehli": "delhi",
    "new dehli": "new delhi",
    "bombay": "mumbai",
    "calcutta": "kolkata",
    "madras": "chennai",
    "poona": "pune",
    "benares": "varanasi",
    "baroda": "vadodara",
    "cochin": "kochi",
    "nyc": "new york",
    "new york city": "new york",
    "sf": "san francisco",
    "la": "los angeles",
}
_EXTRA_CITIES = {
    "houston": (29.7604, -95.3698, "America/Chicago", -6.0),
    "dallas": (32.7767, -96.7970, "America/Chicago", -6.0),
    "austin": (30.2672, -97.7431, "America/Chicago", -6.0),
    "seattle": (47.6062, -122.3321, "America/Los_Angeles", -8.0),
    "boston": (42.3601, -71.0589, "America/New_York", -5.0),
    "atlanta": (33.7490, -84.3880, "America/New_York", -5.0),
    "washington": (38.9072, -77.0369, "America/New_York", -5.0),
    "miami": (25.7617, -80.1918, "America/New_York", -5.0),
    "philadelphia": (39.9526, -75.1652, "America/New_York", -5.0),
    "phoenix": (33.4484, -112.0740, "America/Phoenix", -7.0),
    "denver": (39.7392, -104.9903, "America/Denver", -7.0),
    "san jose": (37.3382, -121.8863, "America/Los_Angeles", -8.0),
    "doha": (25.2854, 51.5310, "Asia/Qatar", 3.0),
    "riyadh": (24.7136, 46.6753, "Asia/Riyadh", 3.0),
    "muscat": (23.5880, 58.3829, "Asia/Muscat", 4.0),
    "bangkok": (13.7563, 100.5018, "Asia/Bangkok", 7.0),
    "jakarta": (-6.2088, 106.8456, "Asia/Jakarta", 7.0),
    "frankfurt": (50.1109, 8.6821, "Europe/Berlin", 1.0),
    "munich": (48.1351, 11.5820, "Europe/Berlin", 1.0),
    "dublin": (53.3498, -6.2603, "Europe/Dublin", 0.0),
    "manchester": (53.4808, -2.2426, "Europe/London", 0.0),
    "birmingham": (52.4862, -1.8904, "Europe/London", 0.0),
    "brampton": (43.7315, -79.7624, "America/Toronto", -5.0),
    "mississauga": (43.5890, -79.6441, "America/Toronto", -5.0),
    "calgary": (51.0447, -114.0719, "America/Edmonton", -7.0),
    "brisbane": (-27.4698, 153.0251, "Australia/Brisbane", 10.0),
    "perth": (-31.9505, 115.8605, "Australia/Perth", 8.0),
}


def _sign_deg_float(deg_str: str) -> float:
    parts = str(deg_str or "0:0:0").replace("°", ":").replace("'", ":").replace('"', "").split(":")
    try:
        d = float(parts[0])
        m = float(parts[1]) if len(parts) > 1 and parts[1] else 0.0
        s = float(parts[2]) if len(parts) > 2 and parts[2] else 0.0
        return d + m / 60.0 + s / 3600.0
    except Exception:
        return 15.0


def _vashya_class(sign_idx: int, deg_in_sign: float) -> str:
    if sign_idx in (0, 1):
        return "Chatushpada"
    if sign_idx in (2, 5, 6, 10):
        return "Manava"
    if sign_idx in (3, 11):
        return "Jalachara"
    if sign_idx == 4:
        return "Vanachara"
    if sign_idx == 7:
        return "Keeta"
    if sign_idx == 8:
        return "Manava" if deg_in_sign < 15.0 else "Chatushpada"
    return "Chatushpada" if deg_in_sign < 15.0 else "Jalachara"


_NAK_ALIASES: dict[str, int] = {
    "ashvini": 0,
    "ardra": 5,
    "ashlesha": 8,
    "magha": 9,
    "purva phalguni": 10,
    "p.phalguni": 10,
    "uttara phalguni": 11,
    "u.phalguni": 11,
    "jyeshtha": 17,
    "mula": 18,
    "purva ashadha": 19,
    "purva ashada": 19,
    "uttara ashadha": 20,
    "uttara ashada": 20,
    "shravana": 21,
    "shatabisha": 23,
    "purva bhadrapada": 24,
    "purva bhadra": 24,
    "uttara bhadrapada": 25,
    "uttara bhadra": 25,
    "revati": 26,
}


def _nak_idx(name: str) -> int:
    if name in NAKS:
        return NAKS.index(name)
    low = str(name or "").strip().lower()
    if low in _NAK_ALIASES:
        return _NAK_ALIASES[low]
    for i, n in enumerate(NAKS):
        if n.lower() == low:
            return i
    return 0


def _gana_of(nak_idx: int) -> str:
    if nak_idx in DEVA_NAKS:
        return "Deva"
    if nak_idx in MANUSHYA_NAKS:
        return "Manushya"
    return "Rakshasa"


def _nadi_of(nak_idx: int) -> str:
    if nak_idx in ADI_NAKS:
        return "Adi (Vata)"
    if nak_idx in MADHYA_NAKS:
        return "Madhya (Pitta)"
    return "Antya (Kapha)"


def _natural_rel(p1: str, p2: str) -> str:
    if p1 == p2:
        return "same"
    row = NATURAL_FRIENDS.get(p1, {})
    if p2 in row.get("friends", set()):
        return "friend"
    if p2 in row.get("enemies", set()):
        return "enemy"
    return "neutral"


def _symmetric_lord_rapport(lord_a: str, lord_b: str) -> tuple[str, int]:
    """Symmetric natural friendship assessment between two planetary lords (invariant under swap)."""
    if lord_a == lord_b:
        return "Same planetary lord", 90
    if lord_a not in NATURAL_FRIENDS or lord_b not in NATURAL_FRIENDS:
        return "Independent nodal chapter", 65
    r1 = _natural_rel(lord_a, lord_b)
    r2 = _natural_rel(lord_b, lord_a)
    pair = {r1, r2}
    if r1 == "friend" and r2 == "friend":
        return "Mutual natural friends", 86
    if pair == {"friend", "neutral"}:
        return "Friendly and neutral rapport", 78
    if r1 == "neutral" and r2 == "neutral":
        return "Balanced neutral rapport", 68
    if pair == {"friend", "enemy"}:
        return "Mixed attraction and adjustment", 58
    if pair == {"neutral", "enemy"}:
        return "Uneven pacing requiring patience", 52
    return "Contrasting planetary agendas", 46


def _graha_maitri_score(lord_a: str, lord_b: str) -> tuple[float, str]:
    if lord_a == lord_b:
        return 5.0, f"Both Moon signs share {lord_a} as lord (complete natural harmony)."
    r1 = _natural_rel(lord_a, lord_b)
    r2 = _natural_rel(lord_b, lord_a)
    pair = {r1, r2}
    if r1 == "friend" and r2 == "friend":
        return 5.0, f"{lord_a} and {lord_b} are mutual natural friends."
    if pair == {"friend", "neutral"}:
        return 4.0, f"{lord_a} and {lord_b} share friendly and neutral rapport."
    if r1 == "neutral" and r2 == "neutral":
        return 3.0, f"{lord_a} and {lord_b} hold balanced neutral rapport."
    if pair == {"friend", "enemy"}:
        return 1.0, f"{lord_a} and {lord_b} have mixed one sided attraction and friction."
    if pair == {"neutral", "enemy"}:
        return 0.5, f"{lord_a} and {lord_b} carry uneven mental wavelength."
    return 0.0, f"{lord_a} and {lord_b} are natural planetary rivals requiring mindful communication."


def _planet_by_name(chart: dict[str, Any], body: str) -> dict[str, Any]:
    for p in chart.get("planets", []):
        if p.get("body") == body:
            return p
    return {}


def _house_between(from_sign: int, target_sign: int) -> int:
    return ((target_sign - from_sign) % 12) + 1


def _dignity_label(body: str, sign_idx: int) -> tuple[str, int]:
    if EXALT.get(body) == sign_idx:
        return "Exalted (Uchcha)", 3
    if sign_idx in OWN.get(body, []):
        return "Own Sign (Swakshetra)", 2
    if DEBIL.get(body) == sign_idx:
        return "Debilitated (Neecha)", -1
    lord = SIGN_LORDS[sign_idx]
    rel = _natural_rel(body, lord)
    if rel == "friend":
        return "Friendly Sign", 1
    if rel == "enemy":
        return "Enemy Sign", 0
    return "Neutral Sign", 1


def _partner_counter_malefics(partner_chart: dict[str, Any]) -> list[str]:
    """Check Charak p. 451 (b): Sun, Saturn, Rahu, or Ketu in houses 1, 4, 7, 8, or 12 of partner chart."""
    p_lagna = int(partner_chart["lagna"]["sign_idx"])
    p_moon = int(_planet_by_name(partner_chart, "Moon").get("sign_idx", 0))
    hits: list[str] = []
    for m_body in COUNTER_MALEFICS:
        mp = _planet_by_name(partner_chart, m_body)
        if not mp:
            continue
        ms = int(mp.get("sign_idx", 0))
        hl = _house_between(p_lagna, ms)
        hm = _house_between(p_moon, ms)
        if hl in MANGLIK_HOUSES:
            hits.append(f"{m_body} in House {hl} from Lagna")
        elif hm in MANGLIK_HOUSES:
            hits.append(f"{m_body} in House {hm} from Moon")
    return hits


def _evaluate_manglik(chart: dict[str, Any]) -> dict[str, Any]:
    """Evaluate Mangala Dosha strictly per Charak Ch. XXVII p. 451: Mars in {1, 4, 7, 8, 12} from Lagna or Moon."""
    lagna_idx = int(chart["lagna"]["sign_idx"])
    mars = _planet_by_name(chart, "Mars")
    moon = _planet_by_name(chart, "Moon")
    jupiter = _planet_by_name(chart, "Jupiter")

    mars_sign = int(mars.get("sign_idx", 0))
    moon_sign = int(moon.get("sign_idx", 0))
    jup_sign = int(jupiter.get("sign_idx", 0))

    h_lagna = _house_between(lagna_idx, mars_sign)
    h_moon = _house_between(moon_sign, mars_sign)

    from_lagna = h_lagna in MANGLIK_HOUSES
    from_moon = h_moon in MANGLIK_HOUSES
    raw_present = from_lagna or from_moon

    cancellations: list[str] = []
    if raw_present:
        if mars_sign in OWN["Mars"] or mars_sign == EXALT["Mars"]:
            cancellations.append(
                f"Mars occupies strong dignity ({SIGNS[mars_sign]} / {SIGNS_EN[mars_sign]}), moderating Kuja intensity."
            )
        jup_to_mars = _house_between(jup_sign, mars_sign)
        if jup_to_mars in (1, 5, 7, 9):
            cancellations.append(
                f"Benefic Jupiter casts direct aspect ({jup_to_mars}th from Jupiter) onto Mars, moderating friction."
            )

    if not raw_present:
        level = "none"
    elif cancellations:
        level = "cancelled"
    elif from_lagna and h_lagna in (1, 7, 8):
        level = "high"
    else:
        level = "moderate"

    return {
        "present": raw_present,
        "from_lagna": from_lagna,
        "from_moon": from_moon,
        "mars_house_lagna": h_lagna,
        "mars_house_moon": h_moon,
        "mars_sign": SIGNS[mars_sign],
        "mars_sign_en": SIGNS_EN[mars_sign],
        "cancellations": cancellations,
        "level": level,
    }


def _d9_sign_idx(chart: dict[str, Any], body: str, fallback: int) -> int:
    d9 = (chart.get("vargas") or {}).get("D9") or {}
    d9_planets = d9.get("planets") or {}
    if isinstance(d9_planets, dict) and body in d9_planets:
        return int(d9_planets[body].get("sign_idx", fallback))
    p = _planet_by_name(chart, body)
    if p.get("navamsa") in SIGNS:
        return SIGNS.index(p["navamsa"])
    return int(p.get("sign_idx", fallback))


def _evaluate_d1_d9_partnership(chart: dict[str, Any]) -> dict[str, Any]:
    lagna_idx = int(chart["lagna"]["sign_idx"])
    seventh_idx = (lagna_idx + 6) % 12
    seventh_lord = SIGN_LORDS[seventh_idx]
    seventh_lord_p = _planet_by_name(chart, seventh_lord)
    sl_sign = int(seventh_lord_p.get("sign_idx", seventh_idx))
    sl_house = int(seventh_lord_p.get("house", 1))
    sl_dig, _ = _dignity_label(seventh_lord, sl_sign)

    venus = _planet_by_name(chart, "Venus")
    jupiter = _planet_by_name(chart, "Jupiter")
    ve_sign = int(venus.get("sign_idx", 0))
    ju_sign = int(jupiter.get("sign_idx", 0))
    ve_dig, _ = _dignity_label("Venus", ve_sign)
    ju_dig, _ = _dignity_label("Jupiter", ju_sign)

    # True D9 Navamsa evaluation: evaluate D9 7th lord's actual D9 sign dignity!
    d9 = (chart.get("vargas") or {}).get("D9") or {}
    d9_lagna_idx = int((d9.get("lagna") or {}).get("sign_idx", lagna_idx))
    d9_7_idx = (d9_lagna_idx + 6) % 12
    d9_7_lord = SIGN_LORDS[d9_7_idx]
    d9_7_lord_sign = _d9_sign_idx(chart, d9_7_lord, d9_7_idx)
    d9_7_lord_dig, _ = _dignity_label(d9_7_lord, d9_7_lord_sign)

    d9_ve_sign = _d9_sign_idx(chart, "Venus", ve_sign)
    d9_ju_sign = _d9_sign_idx(chart, "Jupiter", ju_sign)
    d9_ve_dig, _ = _dignity_label("Venus", d9_ve_sign)

    return {
        "lagna_idx": lagna_idx,
        "lagna": f"{SIGNS[lagna_idx]} ({SIGNS_EN[lagna_idx]})",
        "seventh_sign": f"{SIGNS[seventh_idx]} ({SIGNS_EN[seventh_idx]})",
        "seventh_lord": seventh_lord,
        "seventh_lord_house": sl_house,
        "seventh_lord_dignity": sl_dig,
        "venus_sign_idx": ve_sign,
        "venus_sign": f"{SIGNS[ve_sign]} ({SIGNS_EN[ve_sign]})",
        "venus_dignity": ve_dig,
        "jupiter_sign": f"{SIGNS[ju_sign]} ({SIGNS_EN[ju_sign]})",
        "jupiter_dignity": ju_dig,
        "d9_lagna_idx": d9_lagna_idx,
        "d9_lagna": f"{SIGNS[d9_lagna_idx]} ({SIGNS_EN[d9_lagna_idx]})",
        "d9_seventh_lord": d9_7_lord,
        "d9_seventh_lord_sign": f"{SIGNS[d9_7_lord_sign]} ({SIGNS_EN[d9_7_lord_sign]})",
        "d9_seventh_lord_dignity": d9_7_lord_dig,
        "d9_venus_sign": f"{SIGNS[d9_ve_sign]} ({SIGNS_EN[d9_ve_sign]})",
        "d9_venus_dignity": d9_ve_dig,
        "d9_jupiter_sign": f"{SIGNS[d9_ju_sign]} ({SIGNS_EN[d9_ju_sign]})",
    }


def _compute_cross_synastry(
    b_chart: dict[str, Any],
    g_chart: dict[str, Any],
    b_syn: dict[str, Any],
    g_syn: dict[str, Any],
) -> dict[str, Any]:
    """True cross-chart synastry between Bride and Groom D1 & D9 placements."""
    b_lag = b_syn["lagna_idx"]
    g_lag = g_syn["lagna_idx"]
    lagna_axis = _house_between(b_lag, g_lag)
    lagna_supportive = lagna_axis in (1, 3, 4, 5, 7, 9, 10, 11)

    b_d9_lag = b_syn["d9_lagna_idx"]
    g_d9_lag = g_syn["d9_lagna_idx"]
    d9_axis = _house_between(b_d9_lag, g_d9_lag)
    d9_supportive = d9_axis in (1, 3, 4, 5, 7, 9, 10, 11)

    # Cross Venus-Mars attraction (Bride Venus <-> Groom Mars, Groom Venus <-> Bride Mars)
    b_ve = b_syn["venus_sign_idx"]
    g_ve = g_syn["venus_sign_idx"]
    b_ma = int(_planet_by_name(b_chart, "Mars").get("sign_idx", 0))
    g_ma = int(_planet_by_name(g_chart, "Mars").get("sign_idx", 0))
    ax_bv_gm = _house_between(b_ve, g_ma)
    ax_gv_bm = _house_between(g_ve, b_ma)
    vm_harmonious = (ax_bv_gm in (1, 5, 7, 9, 3, 11)) or (ax_gv_bm in (1, 5, 7, 9, 3, 11))

    return {
        "lagna_axis": f"{lagna_axis}/{((14 - lagna_axis) % 12) or 12}",
        "lagna_supportive": lagna_supportive,
        "lagna_note": (
            f"Ascendants ({b_syn['lagna']} and {g_syn['lagna']}) stand in a harmonious axis, supporting shared lifestyle rhythm."
            if lagna_supportive
            else f"Ascendants ({b_syn['lagna']} and {g_syn['lagna']}) stand in an adjustment axis; conscious scheduling and personal space balance daily life."
        ),
        "d9_axis_supportive": d9_supportive,
        "d9_note": (
            f"Navamsa (D9) Lagnas ({b_syn['d9_lagna']} and {g_syn['d9_lagna']}) align constructively for long term partnership maturity."
            if d9_supportive
            else f"Navamsa (D9) Lagnas ({b_syn['d9_lagna']} and {g_syn['d9_lagna']}) bring complementary growth lessons over time."
        ),
        "venus_mars_harmonious": vm_harmonious,
        "venus_mars_note": (
            "Cross chart Venus and Mars form a supportive trine, opposition, or conjunction, encouraging natural chemistry."
            if vm_harmonious
            else "Cross chart Venus and Mars operate on distinct wavelengths; intentional affection and patience nourish closeness."
        ),
    }


def _dasa_summary(chart: dict[str, Any]) -> dict[str, str]:
    """Extract active Mahadasa/Antardasa from real cast_chart.py flat schema (or nested fallback)."""
    ad = chart.get("active_dasa") or {}
    md = ad.get("mahadasa")
    ant = ad.get("antardasa")
    if isinstance(md, dict):
        md_lord = str(md.get("lord") or "Unknown")
        md_end = str(md.get("end") or "")
    else:
        md_lord = str(md or "Unknown")
        md_end = str(ad.get("mahadasa_end") or "")

    if isinstance(ant, dict):
        ant_lord = str(ant.get("lord") or "Unknown")
        ant_end = str(ant.get("end") or "")
    else:
        ant_lord = str(ant or "Unknown")
        ant_end = str(ad.get("antardasa_end") or "")

    return {
        "mahadasa": md_lord,
        "antardasa": ant_lord,
        "mahadasa_end": md_end,
        "antardasa_end": ant_end,
    }


def _band_from_ratio(ratio: float) -> tuple[str, str]:
    if ratio >= 0.72:
        return "Strong Harmony", "strong"
    if ratio >= 0.45:
        return "Balanced · Mindful Growth", "moderate"
    return "Needs Conscious Alignment", "caution"


def compute_matchmaking_from_charts(
    bride_chart: dict[str, Any],
    groom_chart: dict[str, Any],
    bride_name: str = "Bride",
    groom_name: str = "Groom",
) -> dict[str, Any]:
    """Compute Charak Ch. XXVII Ashtakoota (36 Gunas), Manglik, Cross D1/D9 Synastry, and Tiered Solutions."""
    b_moon = _planet_by_name(bride_chart, "Moon")
    g_moon = _planet_by_name(groom_chart, "Moon")

    b_sign = int(b_moon.get("sign_idx", 0))
    g_sign = int(g_moon.get("sign_idx", 0))
    b_deg = _sign_deg_float(b_moon.get("deg", "15:00:00"))
    g_deg = _sign_deg_float(g_moon.get("deg", "15:00:00"))
    b_nak = _nak_idx(b_moon.get("nakshatra", NAKS[0]))
    g_nak = _nak_idx(g_moon.get("nakshatra", NAKS[0]))
    b_pada = int(b_moon.get("pada", 1))
    g_pada = int(g_moon.get("pada", 1))

    # 1. VARNA (1 pt) — Table XXVII-1
    b_varna_r = SIGN_VARNA_RANK[b_sign]
    g_varna_r = SIGN_VARNA_RANK[g_sign]
    varna_score = 1.0 if g_varna_r >= b_varna_r else 0.0
    varna_koota = {
        "key": "varna",
        "name": "Varna",
        "max": 1.0,
        "score": varna_score,
        "bride_val": VARNA_NAMES[b_varna_r],
        "groom_val": VARNA_NAMES[g_varna_r],
        "status": "strong" if varna_score == 1.0 else "caution",
        "saral": (
            "Shared outlook on duty, personal growth, and mutual respect."
            if varna_score == 1.0
            else "Slightly different pace around responsibility and ambition; mutual respect bridges this easily."
        ),
        "shastra": (
            f"Bride {VARNA_NAMES[b_varna_r]} vs Groom {VARNA_NAMES[g_varna_r]} Varna (Charak Ch. XXVII, Table XXVII-1: Groom >= Bride awards 1/1)."
        ),
    }

    # 2. VASHYA (2 pts) — Table XXVII-2 (exact Charak table)
    b_vashya = _vashya_class(b_sign, b_deg)
    g_vashya = _vashya_class(g_sign, g_deg)
    vashya_score = VASHYA_MATRIX[b_vashya][g_vashya]
    vashya_koota = {
        "key": "vashya",
        "name": "Vashya",
        "max": 2.0,
        "score": vashya_score,
        "bride_val": b_vashya,
        "groom_val": g_vashya,
        "status": "strong" if vashya_score >= 1.5 else ("moderate" if vashya_score >= 1.0 else "caution"),
        "saral": (
            "Natural mutual pull and effortless adaptability in daily life."
            if vashya_score >= 1.5
            else (
                "Balanced give and take with healthy personal independence."
                if vashya_score >= 1.0
                else "Both partners hold independent wills; conscious turn taking in decisions keeps everyday life smooth."
            )
        ),
        "shastra": (
            f"Bride {b_vashya} vs Groom {g_vashya} Vashya class from Moon Rasi degree ({b_deg:.1f} deg / {g_deg:.1f} deg) awards {vashya_score}/2 (Charak Table XXVII-2)."
        ),
    }

    # 3. TARA (3 pts) — Table XXVII-3
    d_bg = ((g_nak - b_nak) % 27) + 1
    d_gb = ((b_nak - g_nak) % 27) + 1
    rem_bg = d_bg % 9 or 9
    rem_gb = d_gb % 9 or 9
    t_bg_name, t_bg_ok = TARA_LABELS[rem_bg]
    t_gb_name, t_gb_ok = TARA_LABELS[rem_gb]
    tara_score = 3.0 if (t_bg_ok and t_gb_ok) else (1.5 if (t_bg_ok or t_gb_ok) else 0.0)
    tara_koota = {
        "key": "tara",
        "name": "Tara",
        "max": 3.0,
        "score": tara_score,
        "bride_val": f"{NAKS[b_nak]} ({t_bg_name})",
        "groom_val": f"{NAKS[g_nak]} ({t_gb_name})",
        "status": "strong" if tara_score == 3.0 else ("moderate" if tara_score == 1.5 else "caution"),
        "saral": (
            "Supportive birth star rhythm that brings steady fortune and calm timing together."
            if tara_score == 3.0
            else (
                "One partner anchors steady timing while the other brings fresh perspective."
                if tara_score == 1.5
                else "Birth star rhythms move at different cadences; patience during transitions helps greatly."
            )
        ),
        "shastra": (
            f"Bride to Groom count {d_bg} ({t_bg_name}, R={rem_bg}); Groom to Bride count {d_gb} ({t_gb_name}, R={rem_gb}) awards {tara_score}/3 (Charak Table XXVII-3)."
        ),
    }

    # 4. YONI (4 pts) — Table XXVII-4 (exact 14x14 Charak table)
    b_yoni = NAK_YONI[b_nak]
    g_yoni = NAK_YONI[g_nak]
    yoni_score = float(_YONI_ROWS[YONI_INDEX[b_yoni]][YONI_INDEX[g_yoni]])
    yoni_koota = {
        "key": "yoni",
        "name": "Yoni",
        "max": 4.0,
        "score": yoni_score,
        "bride_val": b_yoni,
        "groom_val": g_yoni,
        "status": "strong" if yoni_score >= 3.0 else ("moderate" if yoni_score == 2.0 else "caution"),
        "saral": (
            "Warm instinctive chemistry, comfort, and natural physical closeness."
            if yoni_score >= 3.0
            else (
                "Steady practical affection that deepens naturally through shared routines."
                if yoni_score == 2.0
                else "Instinctive styles and personal space needs differ; open affectionate communication matters."
            )
        ),
        "shastra": (
            f"Bride {b_yoni} Yoni ({NAKS[b_nak]}) vs Groom {g_yoni} Yoni ({NAKS[g_nak]}) scores {yoni_score}/4 (Charak Table XXVII-4)."
        ),
    }

    # 5. GRAHA MAITRI (5 pts) — Table XXVII-5
    b_lord = SIGN_LORDS[b_sign]
    g_lord = SIGN_LORDS[g_sign]
    maitri_score, maitri_note = _graha_maitri_score(b_lord, g_lord)
    maitri_koota = {
        "key": "graha_maitri",
        "name": "Graha Maitri",
        "max": 5.0,
        "score": maitri_score,
        "bride_val": f"{SIGNS[b_sign]} ({b_lord})",
        "groom_val": f"{SIGNS[g_sign]} ({g_lord})",
        "status": "strong" if maitri_score >= 4.0 else ("moderate" if maitri_score >= 3.0 else "caution"),
        "saral": (
            "Deep mental friendship: you naturally understand how each other thinks and feels."
            if maitri_score >= 4.0
            else (
                "Respectful mental rapport with room to learn each other's emotional cues."
                if maitri_score >= 3.0
                else "Different emotional processing styles; listening without rushing to judge builds strong trust."
            )
        ),
        "shastra": f"{maitri_note} Awards {maitri_score}/5 (Charak Table XXVII-5, Naisargika Maitri of Chandra Rasi lords).",
    }

    # 6. GANA (6 pts) — Table XXVII-6
    b_gana = _gana_of(b_nak)
    g_gana = _gana_of(g_nak)
    gana_score = GANA_MATRIX[b_gana][g_gana]
    gana_dosha = gana_score <= 1.0
    gana_cancelled = gana_dosha and (maitri_score >= 4.0)
    gana_koota = {
        "key": "gana",
        "name": "Gana",
        "max": 6.0,
        "score": gana_score,
        "bride_val": b_gana,
        "groom_val": g_gana,
        "status": "strong" if gana_score >= 5.0 else ("moderate" if gana_cancelled else "caution"),
        "saral": (
            "Well aligned day to day temperament and emotional reactions."
            if gana_score >= 5.0
            else (
                "Contrasting temperaments softened by strong mental friendship."
                if gana_cancelled
                else "Contrasting temperaments (gentle vs intense); calm household agreements prevent needless friction."
            )
        ),
        "shastra": (
            f"Bride {b_gana} Gana ({NAKS[b_nak]}) vs Groom {g_gana} Gana ({NAKS[g_nak]}) scores {gana_score}/6 (Charak Table XXVII-6)."
            + (" Graha Maitri >= 4 offers classical Parihara relief." if gana_cancelled else "")
        ),
    }

    # 7. BHAKOOT (7 pts) — Table XXVII-7 + Charak p. 459 Parihara
    axis_num = _house_between(b_sign, g_sign)
    bhakoot_axis_labels = {
        1: "1/1 (Ekarashi Same Sign)",
        2: "2/12 (Dwidwadasha)",
        3: "3/11 (Tritiya Ekadasha)",
        4: "4/10 (Chaturtha Dashama)",
        5: "5/9 (Navapanchama)",
        6: "6/8 (Shadashtaka)",
        7: "7/7 (Samasaptama Opposite)",
        8: "6/8 (Shadashtaka)",
        9: "5/9 (Navapanchama)",
        10: "4/10 (Chaturtha Dashama)",
        11: "3/11 (Tritiya Ekadasha)",
        12: "2/12 (Dwidwadasha)",
    }
    bhakoot_dosha_raw = axis_num in (2, 5, 6, 8, 9, 12)
    bhakoot_score = 0.0 if bhakoot_dosha_raw else 7.0
    bhakoot_cancellations: list[str] = []
    bhakoot_notes: list[str] = []
    if bhakoot_dosha_raw:
        if b_lord == g_lord:
            bhakoot_cancellations.append(
                f"Both Moon signs share {b_lord} as planetary lord, cancelling Bhakoot Dosha (Charak p. 459)."
            )
        elif maitri_score == 5.0:
            bhakoot_cancellations.append(
                f"Moon sign lords {b_lord} and {g_lord} are mutual natural friends (Graha Maitri 5/5), granting Bhakoot Parihara (Charak p. 459)."
            )
        if axis_num in (5, 9) and not bhakoot_cancellations:
            bhakoot_notes.append(
                "Note: 5/9 trine (Navapanchama) scores 0 in Ashtakoota, though many classical schools review Jupiter and 5th/9th house strength before treating it as severe."
            )
    bhakoot_cancelled = bhakoot_dosha_raw and bool(bhakoot_cancellations)
    bhakoot_koota = {
        "key": "bhakoot",
        "name": "Bhakoot",
        "max": 7.0,
        "score": bhakoot_score,
        "bride_val": SIGNS[b_sign],
        "groom_val": SIGNS[g_sign],
        "axis": bhakoot_axis_labels[axis_num],
        "dosha": bhakoot_dosha_raw,
        "cancelled": bhakoot_cancelled,
        "status": "strong" if not bhakoot_dosha_raw else ("moderate" if bhakoot_cancelled else "caution"),
        "saral": (
            "Strong long term alignment in family flow, shared finances, and life milestones."
            if not bhakoot_dosha_raw
            else (
                "Classical Moon sign gap is softened by strong planetary friendship between both charts."
                if bhakoot_cancelled
                else "Different life rhythms around family priorities or financial style; clear planning and Acharya review are advised."
            )
        ),
        "shastra": (
            f"Moon axis {bhakoot_axis_labels[axis_num]} ({SIGNS[b_sign]} to {SIGNS[g_sign]}) awards {bhakoot_score}/7 (Charak Table XXVII-7)."
            + (f" Parihara: {' '.join(bhakoot_cancellations)}" if bhakoot_cancellations else "")
        ),
    }

    # 8. NADI (8 pts) — Table XXVII-8 + Charak p. 460 Parihara
    b_nadi = _nadi_of(b_nak)
    g_nadi = _nadi_of(g_nak)
    nadi_dosha_raw = b_nadi == g_nadi
    nadi_score = 0.0 if nadi_dosha_raw else 8.0
    nadi_cancellations: list[str] = []
    nadi_notes: list[str] = []
    if nadi_dosha_raw:
        if b_sign == g_sign and b_nak != g_nak:
            nadi_cancellations.append(
                f"Same Moon Rasi ({SIGNS[b_sign]}) with distinct Nakshatras ({NAKS[b_nak]} vs {NAKS[g_nak]}): Nadi Dosha does not apply (Charak p. 460)."
            )
        elif b_nak == g_nak and b_sign != g_sign:
            nadi_cancellations.append(
                f"Same Nakshatra ({NAKS[b_nak]}) spanning distinct Moon Rasis ({SIGNS[b_sign]} vs {SIGNS[g_sign]}): Nadi Dosha does not apply (Charak p. 460)."
            )
        elif b_nak == g_nak and b_pada != g_pada:
            nadi_notes.append(
                f"Same Nakshatra ({NAKS[b_nak]}) with different Padas (Pada {b_pada} vs Pada {g_pada}): some modern traditions allow partial relief while Charak treats it conservatively — consult a verified Acharya."
            )
    nadi_cancelled = nadi_dosha_raw and bool(nadi_cancellations)
    nadi_koota = {
        "key": "nadi",
        "name": "Nadi",
        "max": 8.0,
        "score": nadi_score,
        "bride_val": b_nadi,
        "groom_val": g_nadi,
        "dosha": nadi_dosha_raw,
        "cancelled": nadi_cancelled,
        "status": "strong" if not nadi_dosha_raw else ("moderate" if nadi_cancelled else "caution"),
        "saral": (
            "Complementary energy constitutions that balance daily vitality and household calm."
            if not nadi_dosha_raw
            else (
                "Same energetic constitution, with a clear classical exception present."
                if nadi_cancelled
                else "Both partners share the exact same energetic constitution; pacing household stress and consulting a verified Acharya for a tailored path is classically advised."
            )
        ),
        "shastra": (
            f"Bride {b_nadi} vs Groom {g_nadi} awards {nadi_score}/8 (Charak Table XXVII-8)."
            + (f" Parihara: {' '.join(nadi_cancellations)}" if nadi_cancellations else "")
        ),
    }

    kootas = [
        varna_koota,
        vashya_koota,
        tara_koota,
        yoni_koota,
        maitri_koota,
        gana_koota,
        bhakoot_koota,
        nadi_koota,
    ]
    total_score = round(sum(k["score"] for k in kootas), 1)

    # 2. MANGLIK (KUJA DOSHA) — Charak Ch. XXVII p. 451 & p. 462
    b_manglik = _evaluate_manglik(bride_chart)
    g_manglik = _evaluate_manglik(groom_chart)
    mutual_manglik = b_manglik["present"] and g_manglik["present"]
    if mutual_manglik:
        b_manglik["cancellations"].append("Mutual Manglik balance: both charts carry Mars in 1/4/7/8/12 (Charak p. 451).")
        g_manglik["cancellations"].append("Mutual Manglik balance: both charts carry Mars in 1/4/7/8/12 (Charak p. 451).")
        b_manglik["level"] = "cancelled"
        g_manglik["level"] = "cancelled"
    else:
        # Charak p. 451 (b): Neutralisation by partner having Sun, Saturn, Rahu, or Ketu in {1, 4, 7, 8, 12}
        if b_manglik["present"] and b_manglik["level"] != "cancelled":
            counter = _partner_counter_malefics(groom_chart)
            if counter:
                b_manglik["cancellations"].append(
                    f"Neutralised by {groom_name}'s chart ({counter[0]} — Charak p. 451 rule b)."
                )
                b_manglik["level"] = "cancelled"
        if g_manglik["present"] and g_manglik["level"] != "cancelled":
            counter = _partner_counter_malefics(bride_chart)
            if counter:
                g_manglik["cancellations"].append(
                    f"Neutralised by {bride_name}'s chart ({counter[0]} — Charak p. 451 rule b)."
                )
                g_manglik["level"] = "cancelled"

    manglik_active = (
        (b_manglik["present"] and b_manglik["level"] in ("high", "moderate"))
        or (g_manglik["present"] and g_manglik["level"] in ("high", "moderate"))
    )

    # 3. PROMINENT TRADITIONAL DOSHA ALERTS (Strictly separating true Parihara cancellations from commentary notes)
    dosha_alerts: list[dict[str, Any]] = []
    if nadi_dosha_raw:
        dosha_alerts.append({
            "key": "nadi",
            "title": "Nadi Dosha",
            "severity": "cancelled" if nadi_cancelled else "high",
            "status_label": "Classical Parihara Present" if nadi_cancelled else "Active Traditional Dosha",
            "detail_saral": (
                f"Both charts share {b_nadi} constitution, and a classical Charak exception applies."
                if nadi_cancelled
                else f"Both charts share {b_nadi} Nadi (0/8 points). Traditionally considered an important compatibility factor; a verified Acharya can inspect full D1/D9 chart strength and suggest a tailored path forward."
            ),
            "detail_shastra": nadi_koota["shastra"],
            "cancellations": nadi_cancellations,
            "notes": nadi_notes,
        })
    if bhakoot_dosha_raw:
        dosha_alerts.append({
            "key": "bhakoot",
            "title": f"Bhakoot Dosha ({bhakoot_axis_labels[axis_num]})",
            "severity": "cancelled" if bhakoot_cancelled else "high",
            "status_label": "Classical Parihara Present" if bhakoot_cancelled else "Active Traditional Dosha",
            "detail_saral": (
                f"Moon signs form a {bhakoot_axis_labels[axis_num]} axis, softened by strong planetary friendship."
                if bhakoot_cancelled
                else f"Moon signs sit in a {bhakoot_axis_labels[axis_num]} axis (0/7 points). Traditionally signals distinct family or financial rhythms — a verified Acharya can evaluate full chart balance and guide practical alignment."
            ),
            "detail_shastra": bhakoot_koota["shastra"],
            "cancellations": bhakoot_cancellations,
            "notes": bhakoot_notes,
        })
    if b_manglik["present"] or g_manglik["present"]:
        if mutual_manglik:
            m_subject = (
                f"Both {bride_name} (Mars H{b_manglik['mars_house_lagna']} Lagna / H{b_manglik['mars_house_moon']} Moon) and "
                f"{groom_name} (Mars H{g_manglik['mars_house_lagna']} Lagna / H{g_manglik['mars_house_moon']} Moon)"
            )
            m_cands = list(dict.fromkeys(b_manglik["cancellations"] + g_manglik["cancellations"]))
        elif b_manglik["present"]:
            m_subject = (
                f"{bride_name} (Bride: Mars in House {b_manglik['mars_house_lagna']} from Lagna, "
                f"House {b_manglik['mars_house_moon']} from Moon)"
            )
            m_cands = list(b_manglik["cancellations"])
        else:
            m_subject = (
                f"{groom_name} (Groom: Mars in House {g_manglik['mars_house_lagna']} from Lagna, "
                f"House {g_manglik['mars_house_moon']} from Moon)"
            )
            m_cands = list(g_manglik["cancellations"])

        dosha_alerts.append({
            "key": "manglik",
            "title": "Manglik (Kuja Dosha)",
            "severity": "high" if manglik_active else "cancelled",
            "status_label": "Active Kuja Placement" if manglik_active else "Classical Parihara / Neutralised",
            "detail_saral": (
                f"{m_subject} carries Manglik placement. "
                + (
                    "Classical Charak neutralisation applies."
                    if not manglik_active
                    else "Traditionally highlights assertive drive and occasional temperamental heat; a verified Acharya can assess full chart balance and provide personalized guidance."
                )
            ),
            "detail_shastra": (
                f"Bride Mars H{b_manglik['mars_house_lagna']} Lagna / H{b_manglik['mars_house_moon']} Moon ({b_manglik['mars_sign']}); "
                f"Groom Mars H{g_manglik['mars_house_lagna']} Lagna / H{g_manglik['mars_house_moon']} Moon ({g_manglik['mars_sign']}); "
                "evaluated on Charak Ch. XXVII houses {1, 4, 7, 8, 12}."
            ),
            "cancellations": m_cands,
            "notes": [],
        })
    if gana_dosha:
        dosha_alerts.append({
            "key": "gana",
            "title": "Gana Temperament Friction",
            "severity": "cancelled" if gana_cancelled else "moderate",
            "status_label": "Softened by Graha Maitri" if gana_cancelled else "Temperament Alert",
            "detail_saral": (
                f"{bride_name} ({b_gana}) and {groom_name} ({g_gana}) hold contrasting temperaments ({gana_score}/6), eased by strong mental friendship."
                if gana_cancelled
                else f"{bride_name} ({b_gana}) and {groom_name} ({g_gana}) hold contrasting emotional temperaments ({gana_score}/6); calm conflict agreements and optional Acharya counsel help."
            ),
            "detail_shastra": gana_koota["shastra"],
            "cancellations": (
                ["Graha Maitri >= 4 softens Gana friction per classical commentary."] if gana_cancelled else []
            ),
            "notes": [],
        })

    has_active_dosha = any(a["severity"] in ("high", "moderate") for a in dosha_alerts)
    has_severe_dosha = any(a["severity"] == "high" for a in dosha_alerts)

    # Honest tier classification: NEVER hide an active severe Dosha behind a clean green High badge
    if total_score >= 28.0:
        if has_severe_dosha:
            tier = "High Score · Acharya Review Advised (Active Dosha)"
            tier_key = "moderate"
        else:
            tier = "Uttama (High Classical Alignment)"
            tier_key = "high"
    elif total_score >= 18.0:
        if has_severe_dosha:
            tier = "Moderate Score · Acharya Review Advised (Active Dosha)"
            tier_key = "review"
        else:
            tier = "Madhyama (Balanced Alignment)"
            tier_key = "moderate"
    else:
        tier = "Needs Deeper Acharya Chart Review"
        tier_key = "review"

    # 4. TRUE CROSS-CHART D1 & D9 SYNASTRY + SYMMETRIC DASA SYNC
    b_syn = _evaluate_d1_d9_partnership(bride_chart)
    g_syn = _evaluate_d1_d9_partnership(groom_chart)
    cross_syn = _compute_cross_synastry(bride_chart, groom_chart, b_syn, g_syn)
    b_dasa = _dasa_summary(bride_chart)
    g_dasa = _dasa_summary(groom_chart)
    dasa_rapport_label, dasa_sync_score = _symmetric_lord_rapport(b_dasa["mahadasa"], g_dasa["mahadasa"])

    # 5. FIVE-PILLAR "LIFE TOGETHER" SYNTHESIS (Transparent Qualitative Bands, Zero Invented Black-Box Weights)
    emo_band, emo_status = _band_from_ratio(((maitri_score / 5.0) + (vashya_score / 2.0)) / 2.0)
    comm_band, comm_status = _band_from_ratio(((gana_score / 6.0) + (bhakoot_score / 7.0) + (varna_score / 1.0)) / 3.0)
    prosper_ratio = (
        (tara_score / 3.0)
        + (1.0 if cross_syn["lagna_supportive"] else 0.35)
        + (1.0 if cross_syn["d9_axis_supportive"] else 0.35)
    ) / 3.0
    prosper_band, prosper_status = _band_from_ratio(prosper_ratio)
    chem_ratio = (
        (yoni_score / 4.0)
        + (nadi_score / 8.0)
        + (1.0 if cross_syn["venus_mars_harmonious"] else 0.35)
    ) / 3.0
    chem_band, chem_status = _band_from_ratio(chem_ratio)
    dasa_band, dasa_status = _band_from_ratio(dasa_sync_score / 100.0)

    life_together = [
        {
            "key": "emotional",
            "title": "Emotional Bond & Daily Harmony",
            "band": emo_band,
            "status": emo_status,
            "saral": (
                "Strong everyday warmth and mutual understanding — you tend to feel heard and emotionally supported at home."
                if emo_status == "strong"
                else (
                    "Steady companionship that grows stronger through predictable routines and calm check ins."
                    if emo_status == "moderate"
                    else "Emotional styles operate differently; setting clear, gentle habits for expressing feelings helps immensely."
                )
            ),
            "shastra": (
                f"Graha Maitri {maitri_score}/5 ({b_lord} & {g_lord}) + Vashya {vashya_score}/2 ({b_vashya} & {g_vashya}); "
                f"Moon axis {bhakoot_axis_labels[axis_num]}."
            ),
        },
        {
            "key": "communication",
            "title": "Communication, Temperament & Family Rhythm",
            "band": comm_band,
            "status": comm_status,
            "saral": (
                "Natural ease around family expectations, shared decisions, and resolving day to day disagreements calmly."
                if comm_status == "strong"
                else (
                    "Workable household rhythm with occasional contrasting reactions; agreeing on family boundaries early keeps peace."
                    if comm_status == "moderate"
                    else "Contrasting temperaments and family cadence; clear conflict rules and respectful pacing keep home harmonious."
                )
            ),
            "shastra": (
                f"Gana {gana_score}/6 ({b_gana} vs {g_gana}), Bhakoot {bhakoot_score}/7 ({bhakoot_axis_labels[axis_num]}), "
                f"Varna {varna_score}/1 ({VARNA_NAMES[b_varna_r]} vs {VARNA_NAMES[g_varna_r]})."
            ),
        },
        {
            "key": "prosperity",
            "title": "Shared Career, Finances & Home Building",
            "band": prosper_band,
            "status": prosper_status,
            "saral": (
                "Constructive support for long term stability, home building, and cheering each other's career milestones."
                if prosper_status == "strong"
                else (
                    "Balanced practical partnership; clear budgeting and shared financial milestones keep growth steady."
                    if prosper_status == "moderate"
                    else "Different pace around finances and career priorities; deliberate joint planning strengthens long term security."
                )
            ),
            "shastra": (
                f"Tara {tara_score}/3; Cross D1 Ascendants ({cross_syn['lagna_axis']}) & D9 Navamsa Lagnas "
                f"({b_syn['d9_lagna']} / {g_syn['d9_lagna']}); D9 7th lords {b_syn['d9_seventh_lord']} ({b_syn['d9_seventh_lord_dignity']}) "
                f"& {g_syn['d9_seventh_lord']} ({g_syn['d9_seventh_lord_dignity']})."
            ),
        },
        {
            "key": "vitality",
            "title": "Intimacy, Chemistry & Vitality",
            "band": chem_band,
            "status": chem_status,
            "saral": (
                "Comfortable instinctive chemistry and complementary household energy levels."
                if chem_status == "strong"
                else (
                    "Warm bond that benefits from unhurried quality time and balancing busy schedules."
                    if chem_status == "moderate"
                    else "Energy patterns and closeness styles differ noticeably; patience, rest, and attentive affection bridge the gap."
                )
            ),
            "shastra": (
                f"Yoni {yoni_score}/4 ({b_yoni} vs {g_yoni}), Nadi {nadi_score}/8 ({b_nadi} vs {g_nadi}); "
                f"{cross_syn['venus_mars_note']}"
            ),
        },
        {
            "key": "dasa_sync",
            "title": "Active Dasa Timing Sync",
            "band": dasa_band,
            "status": dasa_status,
            "saral": (
                f"Both partners are currently running harmonious life chapters ({b_dasa['mahadasa']} and {g_dasa['mahadasa']}), supporting smoother mutual alignment right now."
                if dasa_status == "strong"
                else f"Each partner is in a distinct current chapter ({b_dasa['mahadasa']} vs {g_dasa['mahadasa']}), bringing varied priorities that benefit from mutual patience."
            ),
            "shastra": (
                f"{bride_name}: {b_dasa['mahadasa']} MD"
                + (f" (until {b_dasa['mahadasa_end']})" if b_dasa["mahadasa_end"] else "")
                + f" / {b_dasa['antardasa']} AD; "
                f"{groom_name}: {g_dasa['mahadasa']} MD"
                + (f" (until {g_dasa['mahadasa_end']})" if g_dasa["mahadasa_end"] else "")
                + f" / {g_dasa['antardasa']} AD — Symmetric rapport: {dasa_rapport_label}."
            ),
        },
    ]

    # 6. TIERED SOLUTIONS & VERIFIED ACHARYA GUIDANCE (Easy Self-Guided vs. Difficult -> Acharya!)
    easy_solutions: list[dict[str, str]] = []
    if varna_score == 0.0:
        easy_solutions.append({
            "area": "Varna (Shared Ambition & Duty)",
            "action": "Align expectations early on career priorities and household responsibilities so both partners feel equally respected.",
        })
    if vashya_score < 1.0:
        easy_solutions.append({
            "area": "Vashya (Mutual Adaptability)",
            "action": "Divide ownership of everyday decisions cleanly (each partner leads specific domains) rather than debating small daily choices.",
        })
    if tara_score <= 1.5:
        easy_solutions.append({
            "area": "Tara (Timing & Transitions)",
            "action": "Plan major moves, job shifts, and family milestones with generous buffer time so neither partner feels rushed.",
        })
    if yoni_score <= 2.0:
        easy_solutions.append({
            "area": "Yoni (Daily Comfort & Closeness)",
            "action": "Schedule unhurried weekly quality time away from devices and openly share preferences around rest and affection.",
        })
    if maitri_score < 3.0:
        easy_solutions.append({
            "area": "Graha Maitri (Emotional Wavelength)",
            "action": "Use calm weekly check ins to listen before problem solving — you process emotions differently, and clarity prevents misunderstanding.",
        })
    if gana_dosha and gana_cancelled:
        easy_solutions.append({
            "area": "Gana (Softened by Friendship)",
            "action": "Your strong mental friendship already cushions contrasting reactions; agree on a cool down pause whenever debates heat up.",
        })
    for a in dosha_alerts:
        if a["severity"] == "cancelled":
            easy_solutions.append({
                "area": f"{a['title']} (Classical Parihara Active)",
                "action": "Classical cancellation applies to this placement — no complex ritual is required; steady communication and mutual kindness suffice.",
            })
    if not easy_solutions:
        easy_solutions.append({
            "area": "Strong Natural Foundation",
            "action": "Your core Ashtakoota markers are well aligned. Protect this natural harmony with regular open conversations and shared long term goals.",
        })

    difficult_factors = [a["title"] for a in dosha_alerts if a["severity"] in ("high", "moderate")]
    if total_score < 18.0:
        difficult_factors.append(f"Ashtakoota score below 18 ({total_score}/36)")

    acharya_recommended = bool(difficult_factors)
    solutions_plan = {
        "tier": "acharya_recommended" if acharya_recommended else "self_guided",
        "headline": (
            "Want to Move Forward With This Match? Get a Personalized Acharya Path"
            if acharya_recommended
            else "Easy Practical Steps You Can Apply Right Away"
        ),
        "summary": (
            f"Because this match shows {', '.join(difficult_factors)}, generic software rules are not enough. "
            "If you care deeply about this person, a verified Vedic Acharya can inspect full Navamsa (D9), Ashtakavarga bindus, "
            "and Dasa timing to confirm hidden chart strengths and guide authentic, personalized traditional solutions."
            if acharya_recommended
            else "Your match shows no severe uncancelled Doshas. Simple, practical everyday habits below will keep your partnership thriving, with optional Acharya review anytime before finalizing dates."
        ),
        "easy_solutions": easy_solutions,
        "difficult_factors": difficult_factors,
        "acharya_cta_label": (
            "Get a Personalized Solution from a Verified Acharya"
            if acharya_recommended
            else "Optional: Book a Pre Marriage Muhurat & Chart Review"
        ),
    }

    acharya_summary = (
        f"Kundali Milan Guidance Request: {bride_name} ({SIGNS[b_sign]} / {NAKS[b_nak]} P{b_pada}) & "
        f"{groom_name} ({SIGNS[g_sign]} / {NAKS[g_nak]} P{g_pada}) — "
        f"{total_score}/36 Gunas ({tier}). "
        + (
            "Key items for Acharya review: " + ", ".join(f"{a['title']} ({a['status_label']})" for a in dosha_alerts) + "."
            if dosha_alerts
            else "No major Dosha alerts; seeking pre marriage confirmation and auspicious date guidance."
        )
    )

    return {
        "status": "ok",
        "bride": {
            "name": bride_name,
            "moon_sign": SIGNS[b_sign],
            "moon_sign_en": SIGNS_EN[b_sign],
            "nakshatra": NAKS[b_nak],
            "pada": b_pada,
            "lagna": b_syn["lagna"],
            "d1_d9": b_syn,
            "manglik": b_manglik,
            "active_dasa": b_dasa,
        },
        "groom": {
            "name": groom_name,
            "moon_sign": SIGNS[g_sign],
            "moon_sign_en": SIGNS_EN[g_sign],
            "nakshatra": NAKS[g_nak],
            "pada": g_pada,
            "lagna": g_syn["lagna"],
            "d1_d9": g_syn,
            "manglik": g_manglik,
            "active_dasa": g_dasa,
        },
        "ashtakoota": {
            "total": total_score,
            "max": 36.0,
            "pct": round((total_score / 36.0) * 100),
            "tier": tier,
            "tier_key": tier_key,
            "source_text": "Dr. K.S. Charak, Elements of Vedic Astrology (Ch. XXVII) & Muhurta Chintamani",
            "kootas": kootas,
        },
        "cross_synastry": cross_syn,
        "dosha_alerts": dosha_alerts,
        "has_active_dosha": has_active_dosha,
        "solutions_plan": solutions_plan,
        "remedy_policy": (
            "Easy, practical communication steps are provided free on screen. For active classical Doshas or complex charts, "
            "personalized Vedic remedies and exception checks are handled exclusively by verified human Acharyas."
        ),
        "life_together": life_together,
        "acharya_prefill": acharya_summary,
        "disclaimer": (
            "Kundali Milan follows Dr. K.S. Charak's Elements of Vedic Astrology (Ch. XXVII) and classical Jyotisha traditions "
            "for thoughtful reflection, never deterministic verdicts on marriage longevity, health, or fate."
        ),
    }


def _resolve_city_and_tz(
    city_raw: str,
    date_s: str,
    time_s: str,
    tz_supplied: Any,
    lat_val: Any,
    lon_val: Any,
) -> tuple[str, float | None, float | None, float, str, str]:
    """Normalize city names (e.g. 'Mumbai, India', 'Dehli'), resolve extra diaspora cities, and auto-compute historical/DST UTC offset."""
    cleaned = str(city_raw or "Delhi").strip() or "Delhi"
    primary = cleaned.split(",")[0].strip().lower()
    primary = _CITY_ALIASES.get(primary, primary)

    warning = ""
    city_s = primary
    extra_zone: tuple[str, float] | None = None

    if primary in CITIES:
        lat_out, lon_out = None, None
    elif primary in _EXTRA_CITIES:
        elat, elon, zname, std_off = _EXTRA_CITIES[primary]
        lat_out, lon_out = elat, elon
        extra_zone = (zname, std_off)
        city_s = cleaned.split(",")[0].strip()
    elif lat_val is not None and lon_val is not None:
        lat_out, lon_out = float(lat_val), float(lon_val)
        if not (math.isfinite(lat_out) and math.isfinite(lon_out)):
            raise ValueError("Latitude and longitude must be finite numbers.")
        if not (-90.0 <= lat_out <= 90.0):
            raise ValueError("Latitude must be between -90 and +90 degrees.")
        if not (-180.0 <= lon_out <= 180.0):
            raise ValueError("Longitude must be between -180 and +180 degrees.")
        city_s = cleaned
    else:
        warning = (
            f"Birth city '{cleaned}' was not found in the offline gazetteer; fell back to Delhi coordinates and IST (UTC+05:30). "
            "Check spelling or use a major nearby city."
        )
        city_s = "delhi"
        lat_out, lon_out = None, None

    # Resolve timezone: explicit numeric tz if supplied, else auto-detect exact historical/DST offset for city!
    if tz_supplied is not None and str(tz_supplied).strip() != "":
        tz_val = float(tz_supplied)
        if not math.isfinite(tz_val) or abs(tz_val) > 14.0:
            raise ValueError("Time zone offset must be a finite number between -14 and +14 hours.")
    else:
        try:
            y, m, d = [int(x) for x in date_s.split("-")]
            hh, mm = [int(x) for x in time_s.split(":")[:2]]
            approx_dt = dt.datetime(y, m, d, hh, mm)
        except Exception:
            approx_dt = dt.datetime(2000, 1, 1, 12, 0)

        if extra_zone is not None:
            zname, std_off = extra_zone
            try:
                from zoneinfo import ZoneInfo

                off = approx_dt.replace(tzinfo=ZoneInfo(zname)).utcoffset()
                tz_val = off.total_seconds() / 3600.0 if off is not None else std_off
            except Exception:
                tz_val = std_off
        else:
            # First estimate standard offset, then evaluate ZoneInfo at approximate UTC instant for accurate DST
            est = city_utc_offset(city_s.lower(), approx_dt)
            utc_approx = approx_dt - dt.timedelta(hours=est)
            tz_val = city_utc_offset(city_s.lower(), utc_approx)

    return city_s, lat_out, lon_out, tz_val, format_utc_offset(tz_val), warning


def _cast_partner(person: dict[str, Any], default_name: str, ayanamsa: str) -> tuple[dict[str, Any], str, str]:
    date_s = str(person.get("date") or "").strip()
    time_s = str(person.get("time") or "").strip()
    if not date_s or not time_s:
        raise ValueError(f"Provide both date and time for {default_name}.")
    city_s, lat_val, lon_val, tz_val, tz_label, warning = _resolve_city_and_tz(
        city_raw=str(person.get("city") or "Delhi"),
        date_s=date_s,
        time_s=time_s,
        tz_supplied=person.get("tz"),
        lat_val=person.get("lat"),
        lon_val=person.get("lon"),
    )
    ns = argparse.Namespace(
        date=date_s,
        time=time_s,
        tz=tz_val,
        lat=lat_val,
        lon=lon_val,
        city=city_s,
        name=str(person.get("name") or default_name).strip() or default_name,
        ayanamsa=ayanamsa,
        node="mean",
        query_date=None,
        prashna=False,
        pdf=None,
        style="north",
    )
    return compute_chart(ns), tz_label, warning


def compute_matchmaking(
    bride: dict[str, Any],
    groom: dict[str, Any],
    ayanamsa: str = "lahiri",
) -> dict[str, Any]:
    """Cast both sidereal charts deterministically with city-accurate timezones and return full Kundali Milan analysis."""
    b_chart, b_tz_lbl, b_warn = _cast_partner(bride, "Bride", ayanamsa)
    g_chart, g_tz_lbl, g_warn = _cast_partner(groom, "Groom", ayanamsa)
    res = compute_matchmaking_from_charts(
        bride_chart=b_chart,
        groom_chart=g_chart,
        bride_name=str(bride.get("name") or "Bride").strip() or "Bride",
        groom_name=str(groom.get("name") or "Groom").strip() or "Groom",
    )
    res["bride"]["tz_label"] = b_tz_lbl
    res["groom"]["tz_label"] = g_tz_lbl
    res["ephemeris_note"] = b_chart.get("ephemeris_note") or g_chart.get("ephemeris_note") or ""
    warnings = [w for w in (b_warn, g_warn) if w]
    if warnings:
        res["city_warnings"] = warnings
    return res
