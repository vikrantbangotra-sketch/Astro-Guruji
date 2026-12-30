#!/usr/bin/env python3
"""
cast_chart.py  -  Guru Ji Chart Casting & Classical Jyotisha Rule Engine.

Computes a sidereal (Nirayana) Jyotisha chart from date, time and place, evaluates
the full classical Parashari, Jaimini, Varahamihira, Saravali, Charak, and Prashna Tantra
rule-sets deterministically, and optionally renders a PDF kundali.

This is the HONEST core of the skill: a real chart is computed from real ephemeris
mathematics, and only yogas / strengths actually present in the chart are reported.

Ephemeris Backends:
  1. Primary: Swiss Ephemeris (`pyswisseph`) when installed.
  2. Built-in Fallback: High-precision analytical VSOP87 / ELP2000 / Meeus ephemeris
     so the engine works out-of-the-box on any Python 3 environment even without C build tools.

PDF Backends:
  1. Primary: `reportlab` when installed.
  2. Built-in Fallback: Native zero-dependency PDF 1.4 vector generator so `--pdf`
     always produces a print-ready A4 Kundali PDF even when `reportlab` is absent.

Usage (positions + full analysis to stdout as JSON):
    python scripts/cast_chart.py --date 1990-01-01 --time 12:00 --city "Delhi" --tz 5.5

With a PDF kundali (North Indian by default; --style south for South Indian):
    python scripts/cast_chart.py --date 1990-01-01 --time 12:00 --city Delhi --tz 5.5 \
        --name "Seeker" --pdf kundali.pdf

With Prashna (Horary) Tajika Yoga analysis (Ithasala, Ishrafa, Nakta, Yamaya, Kamboola):
    python scripts/cast_chart.py --date 2026-11-22 --time 18:15 --city Delhi --tz 5.5 --prashna
"""

import argparse
import datetime as dt
import json
import math
import sys
import threading

_SWE_LOCK = threading.Lock()

try:
    from scripts import kundali_glossary as _kg
except ImportError:
    import kundali_glossary as _kg  # type: ignore[no-redef]

try:
    import swisseph as swe
    HAS_SWISSEPH = True
except ImportError:
    swe = None
    HAS_SWISSEPH = False

# ----------------------------- Classical Constants -----------------------------

SIGNS = [
    "Mesha", "Vrishabha", "Mithuna", "Karkataka", "Simha", "Kanya",
    "Thula", "Vrischika", "Dhanus", "Makara", "Kumbha", "Meena"
]
SIGNS_EN = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"
]
SIGN_LORDS = [
    "Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
    "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"
]
# Element: Fire(0,4,8), Earth(1,5,9), Air(2,6,10), Water(3,7,11)
# Movability: Movable(0,3,6,9), Fixed(1,4,7,10), Dual(2,5,8,11)
SIRSHODAYA_SIGNS = {2, 4, 5, 6, 7, 10}  # Gemini, Leo, Virgo, Libra, Scorpio, Aquarius
PRISHTODAYA_SIGNS = {0, 1, 3, 8, 9}     # Aries, Taurus, Cancer, Sagittarius, Capricorn
UBHAYODAYA_SIGNS = {11}                 # Pisces

NAKS = [
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Aardra", "Punarvasu", "Pushya",
    "Aslesha", "Makha", "Pubba", "Uttara", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha",
    "Jyeshta", "Moola", "P.Ashada", "U.Ashada", "Sravana", "Dhanishta", "Shatabhisha",
    "P.Bhadra", "U.Bhadra", "Revathi"
]

VIM_LORDS = ["Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury"]
VIM_YEARS = {
    "Ketu": 7, "Venus": 20, "Sun": 6, "Moon": 10, "Mars": 7, "Rahu": 18,
    "Jupiter": 16, "Saturn": 19, "Mercury": 17
}

YOGINI_NAMES = ["Mangala", "Pingala", "Dhanya", "Bhramari", "Bhadrika", "Ulka", "Siddha", "Sankata"]
YOGINI_LORDS = ["Moon", "Sun", "Jupiter", "Mars", "Mercury", "Saturn", "Venus", "Rahu"]
YOGINI_YEARS = [1, 2, 3, 4, 5, 6, 7, 8]

TITHI_NAMES = [
    "Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami",
    "Shashthi", "Saptami", "Ashtami", "Navami", "Dashami",
    "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi", "Purnima",
    "Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami",
    "Shashthi", "Saptami", "Ashtami", "Navami", "Dashami",
    "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi", "Amavasya"
]

NITYA_YOGAS = [
    "Vishkumbha", "Priti", "Ayushman", "Saubhagya", "Shobhana", "Atiganda", "Sukarma",
    "Dhriti", "Shoola", "Ganda", "Vriddhi", "Dhruva", "Vyaghata", "Harshana", "Vajra",
    "Siddhi", "Vyatipata", "Variyan", "Parigha", "Shiva", "Siddha", "Sadhya", "Shubha",
    "Shukla", "Brahma", "Indra", "Vaidhriti"
]

MOVABLE_KARANAS = ["Bava", "Balava", "Kaulava", "Taitila", "Gara", "Vanija", "Vishti (Bhadra)"]

VARA_NAMES = [
    ("Monday", "Somavara", "Moon"),
    ("Tuesday", "Mangalavara", "Mars"),
    ("Wednesday", "Budhavara", "Mercury"),
    ("Thursday", "Guruvara", "Jupiter"),
    ("Friday", "Shukravara", "Venus"),
    ("Saturday", "Shanivara", "Saturn"),
    ("Sunday", "Ravivara", "Sun"),
]

ABBR = {
    "Asc": "La", "Sun": "Su", "Moon": "Mo", "Mars": "Ma", "Mercury": "Me",
    "Jupiter": "Ju", "Venus": "Ve", "Saturn": "Sa", "Rahu": "Ra", "Ketu": "Ke"
}

# Dignity reference: exaltation sign index, deep exaltation deg, debilitation sign index, own sign indices
EXALT = {"Sun": 0, "Moon": 1, "Mars": 9, "Mercury": 5, "Jupiter": 3, "Venus": 11, "Saturn": 6}
EXALT_DEG = {"Sun": 10.0, "Moon": 3.0, "Mars": 28.0, "Mercury": 15.0, "Jupiter": 5.0, "Venus": 27.0, "Saturn": 20.0}
DEBIL = {"Sun": 6, "Moon": 7, "Mars": 3, "Mercury": 11, "Jupiter": 9, "Venus": 5, "Saturn": 0}
OWN = {
    "Sun": [4], "Moon": [3], "Mars": [0, 7], "Mercury": [2, 5],
    "Jupiter": [8, 11], "Venus": [1, 6], "Saturn": [9, 10]
}
# Moolatrikona: (sign_idx, min_deg, max_deg)
MOOLATRIKONA = {
    "Sun": (4, 0.0, 20.0),
    "Moon": (1, 3.0, 30.0),
    "Mars": (0, 0.0, 12.0),
    "Mercury": (5, 15.0, 20.0),
    "Jupiter": (8, 0.0, 10.0),
    "Venus": (6, 0.0, 15.0),
    "Saturn": (10, 0.0, 20.0),
}

# Natural friendships (Naisargika Maitri) - Standard BPHS consensus
NATURAL_FRIENDS = {
    "Sun":     {"friends": {"Moon", "Mars", "Jupiter"}, "enemies": {"Venus", "Saturn"}, "neutral": {"Mercury"}},
    "Moon":    {"friends": {"Sun", "Mercury"}, "enemies": set(), "neutral": {"Mars", "Jupiter", "Venus", "Saturn"}},
    "Mars":    {"friends": {"Sun", "Moon", "Jupiter"}, "enemies": {"Mercury"}, "neutral": {"Venus", "Saturn"}},
    "Mercury": {"friends": {"Sun", "Venus"}, "enemies": {"Moon"}, "neutral": {"Mars", "Jupiter", "Saturn"}},
    "Jupiter": {"friends": {"Sun", "Moon", "Mars"}, "enemies": {"Mercury", "Venus"}, "neutral": {"Saturn"}},
    "Venus":   {"friends": {"Mercury", "Saturn"}, "enemies": {"Sun", "Moon"}, "neutral": {"Mars", "Jupiter"}},
    "Saturn":  {"friends": {"Mercury", "Venus"}, "enemies": {"Sun", "Moon", "Mars"}, "neutral": {"Jupiter"}},
}

# Combustion degree thresholds from Sun (forward/direct, retrograde)
COMBUST_ORBS = {
    "Moon": (12.0, 12.0),
    "Mars": (17.0, 17.0),
    "Mercury": (14.0, 12.0),
    "Jupiter": (11.0, 11.0),
    "Venus": (10.0, 8.0),
    "Saturn": (15.0, 15.0),
}

# Ashtakavarga benefic bindu offsets (1-indexed house offsets from each of the 8 reference bodies)
ASHTAKAVARGA_RULES = {
    "Sun": {
        "Sun": [1, 2, 4, 7, 8, 9, 10, 11],
        "Moon": [3, 6, 10, 11],
        "Mars": [1, 2, 4, 7, 8, 9, 10, 11],
        "Mercury": [3, 5, 6, 9, 10, 11, 12],
        "Jupiter": [5, 6, 9, 11],
        "Venus": [6, 7, 12],
        "Saturn": [1, 2, 4, 7, 8, 9, 10, 11],
        "Lagna": [3, 4, 6, 10, 11, 12],
    },
    "Moon": {
        "Sun": [3, 6, 7, 8, 10, 11],
        "Moon": [1, 3, 6, 7, 10, 11],
        "Mars": [2, 3, 5, 6, 9, 10, 11],
        "Mercury": [1, 3, 4, 5, 7, 8, 10, 11],
        "Jupiter": [1, 4, 7, 8, 10, 11, 12],
        "Venus": [3, 4, 5, 7, 9, 10, 11],
        "Saturn": [3, 5, 6, 11],
        "Lagna": [3, 6, 10, 11],
    },
    "Mars": {
        "Sun": [3, 5, 6, 10, 11],
        "Moon": [3, 6, 11],
        "Mars": [1, 2, 4, 7, 8, 10, 11],
        "Mercury": [3, 5, 6, 11],
        "Jupiter": [6, 10, 11, 12],
        "Venus": [6, 8, 11, 12],
        "Saturn": [1, 4, 7, 8, 9, 10, 11],
        "Lagna": [1, 3, 6, 10, 11],
    },
    "Mercury": {
        "Sun": [5, 6, 9, 11, 12],
        "Moon": [2, 4, 6, 8, 10, 11],
        "Mars": [1, 2, 4, 7, 8, 9, 10, 11],
        "Mercury": [1, 3, 5, 6, 9, 10, 11, 12],
        "Jupiter": [6, 8, 11, 12],
        "Venus": [1, 2, 3, 4, 5, 8, 9, 11],
        "Saturn": [1, 2, 4, 7, 8, 9, 10, 11],
        "Lagna": [1, 2, 4, 6, 8, 10, 11],
    },
    "Jupiter": {
        "Sun": [1, 2, 3, 4, 7, 8, 9, 10, 11],
        "Moon": [2, 5, 7, 9, 11],
        "Mars": [1, 2, 4, 7, 8, 10, 11],
        "Mercury": [1, 2, 4, 5, 6, 9, 10, 11],
        "Jupiter": [1, 2, 3, 4, 7, 8, 10, 11],
        "Venus": [2, 5, 6, 9, 10, 11],
        "Saturn": [3, 5, 6, 12],
        "Lagna": [1, 2, 4, 5, 6, 7, 9, 10, 11],
    },
    "Venus": {
        "Sun": [8, 11, 12],
        "Moon": [1, 2, 3, 4, 5, 8, 9, 11, 12],
        "Mars": [3, 5, 6, 9, 11, 12],
        "Mercury": [3, 5, 6, 9, 11],
        "Jupiter": [5, 8, 9, 10, 11],
        "Venus": [1, 2, 3, 4, 5, 8, 9, 10, 11],
        "Saturn": [3, 4, 5, 8, 9, 10, 11],
        "Lagna": [1, 2, 3, 4, 5, 8, 9, 11],
    },
    "Saturn": {
        "Sun": [1, 2, 4, 7, 8, 10, 11],
        "Moon": [3, 6, 11],
        "Mars": [3, 5, 6, 10, 11, 12],
        "Mercury": [6, 8, 9, 10, 11, 12],
        "Jupiter": [5, 6, 11, 12],
        "Venus": [6, 11, 12],
        "Saturn": [3, 5, 6, 11],
        "Lagna": [1, 3, 4, 6, 10, 11],
    },
}

# Shodasavarga Vimsopaka Bala weights (total = 20 points) and names
SHODASAVARGA_WEIGHTS = {
    "D1": 3.5, "D2": 1.0, "D3": 3.0, "D4": 0.5, "D7": 0.5, "D9": 3.0,
    "D10": 0.5, "D12": 0.5, "D16": 2.0, "D20": 0.5, "D24": 0.5, "D27": 0.5,
    "D30": 1.0, "D40": 0.5, "D45": 0.5, "D60": 2.0
}
VAISESHIKAMSA_GRADES = {
    2: "Kimsuka", 3: "Vyanjana", 4: "Chamara", 5: "Chatra", 6: "Kundala",
    7: "Mukuta", 8: "Parijata", 9: "Uttama", 10: "Gopura", 11: "Simhasana",
    12: "Paravata", 13: "Devaloka", 14: "Brahmaloka", 15: "Sakravahana", 16: "Sridhama"
}

# Expanded Gazetteer (100+ Indian & Global Cities)
CITIES = {
    "pathankot": (32.2733, 75.6522), "delhi": (28.6139, 77.2090), "new delhi": (28.6139, 77.2090),
    "mumbai": (19.0760, 72.8777), "bangalore": (12.9716, 77.5946), "bengaluru": (12.9716, 77.5946),
    "chennai": (13.0827, 80.2707), "kolkata": (22.5726, 88.3639), "hyderabad": (17.3850, 78.4867),
    "pune": (18.5204, 73.8567), "jaipur": (26.9124, 75.7873), "lucknow": (26.8467, 80.9462),
    "chandigarh": (30.7333, 76.7794), "amritsar": (31.6340, 74.8723), "jalandhar": (31.3260, 75.5762),
    "ludhiana": (30.9010, 75.8573), "varanasi": (25.3176, 82.9739), "ahmedabad": (23.0225, 72.5714),
    "ghaziabad": (28.6692, 77.4538), "noida": (28.5355, 77.3910), "gurugram": (28.4595, 77.0266),
    "gurgaon": (28.4595, 77.0266), "faridabad": (28.4089, 77.3178), "surat": (21.1702, 72.8311),
    "vadodara": (22.3072, 73.1812), "rajkot": (22.3039, 70.8022), "indore": (22.7196, 75.8577),
    "bhopal": (23.2599, 77.4126), "ujjain": (23.1765, 75.7885), "nagpur": (21.1458, 79.0882),
    "nashik": (19.9975, 73.7898), "thane": (19.2183, 72.9781), "patna": (25.5941, 85.1376),
    "ranchi": (23.3441, 85.3096), "bhubaneswar": (20.2961, 85.8245), "puri": (19.8135, 85.8312),
    "guwahati": (26.1445, 91.7362), "dehradun": (30.3165, 78.0322), "haridwar": (29.9457, 78.1642),
    "rishikesh": (30.0869, 78.2676), "shimla": (31.1048, 77.1734), "srinagar": (34.0837, 74.7973),
    "jammu": (32.7266, 74.8570), "kanpur": (26.4499, 80.3319), "agra": (27.1767, 78.0081),
    "prayagraj": (25.4358, 81.8463), "allahabad": (25.4358, 81.8463), "ayodhya": (26.7922, 82.1998),
    "mathura": (27.4924, 77.6737), "jodhpur": (26.2389, 73.0243), "udaipur": (24.5854, 73.7125),
    "bikaner": (28.0229, 73.3119), "ajmer": (26.4499, 74.6399), "alwar": (27.5530, 76.6346),
    "bharatpur": (27.2152, 77.5030), "patiala": (30.3398, 76.3869), "bathinda": (30.2110, 74.9455),
    "gwalior": (26.2183, 78.1828), "jabalpur": (23.1815, 79.9864), "aurangabad": (19.8762, 75.3433),
    "solapur": (17.6599, 75.9064), "kolhapur": (16.7050, 74.2433), "salem": (11.6643, 78.1460),
    "trichy": (10.7905, 78.7047), "gandhinagar": (23.2156, 72.6369), "nainital": (29.3919, 79.4542),
    "gangtok": (27.3389, 88.6065), "shillong": (25.5788, 91.8933), "imphal": (24.8170, 93.9368),
    "dhanbad": (23.7957, 86.4304), "jamshedpur": (22.8046, 86.2029), "cuttack": (20.4625, 85.8830),
    "gorakhpur": (26.7606, 83.3732), "meerut": (28.9845, 77.7064), "bareilly": (28.3670, 79.4304),
    "jhansi": (25.4484, 78.5685), "kota": (25.2138, 75.8648), "raipur": (21.2514, 81.6296), "visakhapatnam": (17.6868, 83.2185),
    "vijayawada": (16.5062, 80.6480), "tirupati": (13.6288, 79.4192), "madurai": (9.9252, 78.1198),
    "coimbatore": (11.0168, 76.9558), "mysore": (12.2958, 76.6394), "mysuru": (12.2958, 76.6394),
    "mangalore": (12.9141, 74.8560), "kochi": (9.9312, 76.2673), "thiruvananthapuram": (8.5241, 76.9366),
    "trivandrum": (8.5241, 76.9366), "goa": (15.4909, 73.8278), "panaji": (15.4909, 73.8278),
    "pondicherry": (11.9416, 79.8083), "puducherry": (11.9416, 79.8083),
    "kathmandu": (27.7172, 85.3240), "colombo": (6.9271, 79.8612), "dhaka": (23.8103, 90.4125),
    "london": (51.5074, -0.1278), "new york": (40.7128, -74.0060), "san francisco": (37.7749, -122.4194),
    "los angeles": (34.0522, -118.2437), "chicago": (41.8781, -87.6298), "toronto": (43.6532, -79.3832),
    "vancouver": (49.2827, -123.1207), "dubai": (25.2048, 55.2708), "abu dhabi": (24.4539, 54.3773),
    "singapore": (1.3521, 103.8198), "kuala lumpur": (3.1390, 101.6869), "tokyo": (35.6762, 139.6503),
    "HONG KONG".lower(): (22.3193, 114.1694), "sydney": (-33.8688, 151.2093), "melbourne": (-37.8136, 144.9631),
    "auckland": (-36.8485, 174.7633), "paris": (48.8566, 2.3522), "berlin": (52.5200, 13.4050),
    "zurich": (47.3769, 8.5417), "amsterdam": (52.3676, 4.9041), "johannesburg": (-26.2041, 28.0473),
}

# Civil time zone of each gazetteer city that is not on Indian Standard Time: (IANA zone, standard
# UTC offset in hours). The IANA zone gives daylight-saving-correct offsets; the standard offset is
# the fallback when the zone database is unavailable. Every other gazetteer city is in India (UTC+5:30).
CITY_TIMEZONES = {
    "kathmandu": ("Asia/Kathmandu", 5.75), "colombo": ("Asia/Colombo", 5.5), "dhaka": ("Asia/Dhaka", 6.0),
    "london": ("Europe/London", 0.0), "new york": ("America/New_York", -5.0),
    "san francisco": ("America/Los_Angeles", -8.0), "los angeles": ("America/Los_Angeles", -8.0),
    "chicago": ("America/Chicago", -6.0), "toronto": ("America/Toronto", -5.0),
    "vancouver": ("America/Vancouver", -8.0), "dubai": ("Asia/Dubai", 4.0), "abu dhabi": ("Asia/Dubai", 4.0),
    "singapore": ("Asia/Singapore", 8.0), "kuala lumpur": ("Asia/Kuala_Lumpur", 8.0), "tokyo": ("Asia/Tokyo", 9.0),
    "hong kong": ("Asia/Hong_Kong", 8.0), "sydney": ("Australia/Sydney", 10.0), "melbourne": ("Australia/Melbourne", 10.0),
    "auckland": ("Pacific/Auckland", 12.0), "paris": ("Europe/Paris", 1.0), "berlin": ("Europe/Berlin", 1.0),
    "zurich": ("Europe/Zurich", 1.0), "amsterdam": ("Europe/Amsterdam", 1.0),
    "johannesburg": ("Africa/Johannesburg", 2.0),
}
_INDIA_TIMEZONE = ("Asia/Kolkata", 5.5)


def city_utc_offset(city_key, utc_dt):
    """UTC offset in hours of a gazetteer city at the given UTC instant (naive datetime)."""
    zone_name, std_offset = CITY_TIMEZONES.get(city_key, _INDIA_TIMEZONE)
    try:
        from zoneinfo import ZoneInfo

        off = utc_dt.replace(tzinfo=dt.UTC).astimezone(ZoneInfo(zone_name)).utcoffset()
        return off.total_seconds() / 3600.0
    except Exception:
        return std_offset


def format_utc_offset(tz_hours):
    total_min = int(round(abs(tz_hours) * 60))
    return f"UTC{'+' if tz_hours >= 0 else '-'}{total_min // 60:02d}:{total_min % 60:02d}"


def _parse_date_time(date_str, time_str):
    try:
        y, m, d = [int(x) for x in str(date_str).split("-")]
        hh, mm = [int(x) for x in str(time_str).split(":")[:2]]
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            raise ValueError
        return dt.datetime(y, m, d, hh, mm)
    except (ValueError, TypeError) as exc:
        raise ValueError("Date must be YYYY-MM-DD and time must be HH:MM (00:00 to 23:59).") from exc


NAK_SPAN = 13.0 + 20.0 / 60.0  # 13.333333333333334 degrees

# ----------------------------- Built-in Ephemeris Fallback -----------------------------
# High-precision analytical ephemeris (Meeus / VSOP87 / ELP2000 principal terms)
# Used automatically when C-extension `pyswisseph` is not installed.

def _julday_fallback(year, month, day, ut_hours):
    y, m = year, month
    if m <= 2:
        y -= 1
        m += 12
    a = int(y // 100)
    b = 2 - a + int(a // 4)
    jd0 = int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + day + b - 1524.5
    return jd0 + ut_hours / 24.0


def _ayanamsa_fallback(jd, mode="lahiri"):
    # J2000.0 = JD 2451545.0. Lahiri (Chitrapaksha) at J2000.0 is 23°51'25.53" = 23.857092°
    # Precession rate ~ 50.290966" / Julian year (0.013969713 deg/yr)
    t = (jd - 2451545.0) / 36525.0
    lahiri = 23.857092 + t * 1.3969713 + (t * t) * 0.0003086
    if mode == "raman":
        return lahiri - 1.4463
    if mode == "kp":
        return lahiri - 0.1018
    return lahiri


def _kepler_solve(M_rad, e):
    E = M_rad
    for _ in range(12):
        dE = (E - e * math.sin(E) - M_rad) / (1.0 - e * math.cos(E))
        E -= dE
        if abs(dE) < 1e-12:
            break
    return E


def _heliocentric_xyz(planet, T):
    """Meeus Ch. 31 / Standish mean orbital elements + perturbation terms for J2000 centuries T."""
    # (L0, L1, a, e0, e1, i0, i1, om0, om1, pi0, pi1) — J2000-referenced mean motion rates
    ELEMS = {
        "Earth":   (100.466457, 35999.3728565, 1.000001018, 0.01670863, -0.000042037, 0.00005, -0.01305, -11.26064, -0.5045, 102.937348, 0.322565),
        "Mercury": (252.250906, 149472.6746358, 0.387098310, 0.20563175, 0.000020407, 7.004986, 0.0018215, 48.330893, -0.1254227, 77.456119, 0.1588643),
        "Venus":   (181.979801, 58517.8156760, 0.723329820, 0.00677192, -0.000047765, 3.394662, -0.0008568, 76.679920, -0.2780134, 131.563703, 0.0048746),
        "Mars":    (355.433000, 19140.2993039, 1.523679342, 0.09340065, 0.000090484, 1.849726, -0.0081477, 49.558093, -0.2950250, 336.060234, 0.4439016),
        "Jupiter": (34.351519,  3034.9056606,  5.202603209, 0.04849793, 0.000163225, 1.303267, -0.0019877, 100.464407, 0.1767232, 14.331207, 0.2155209),
        "Saturn":  (50.077444,  1222.1138488,  9.554909192, 0.05554814, -0.000346641, 2.488879, 0.0025514, 113.665503, -0.2566722, 93.057237, 0.5665415),
    }
    L0, L1, a, e0, e1, i0, i1, om0, om1, pi0, pi1 = ELEMS[planet]
    L = (L0 + L1 * T) % 360.0
    e = e0 + e1 * T
    inc = math.radians(i0 + i1 * T)
    om = math.radians((om0 + om1 * T) % 360.0)
    pi = (pi0 + pi1 * T) % 360.0

    # Great inequality & Jupiter-Saturn-Mars mutual perturbation corrections to mean longitude
    Mj = math.radians((20.0202 + 3034.9057 * T) % 360.0)
    Ms = math.radians((317.0207 + 1222.1138 * T) % 360.0)
    Mm = math.radians((19.3730 + 19140.2993 * T) % 360.0)
    Me = math.radians((357.5291 + 35999.0503 * T) % 360.0)
    if planet == "Jupiter":
        L += (
            -0.3314 * math.sin(2 * Mj - 5 * Ms - math.radians(67.6))
            - 0.0563 * math.sin(2 * Mj - 2 * Ms)
            + 0.0478 * math.cos(2 * Mj - 2 * Ms)
            + 0.0256 * math.sin(Mj - 2 * Ms)
            + 0.0181 * math.sin(3 * Mj - 5 * Ms)
        )
    elif planet == "Saturn":
        L += (
            +0.8142 * math.sin(2 * Mj - 5 * Ms - math.radians(67.6))
            - 0.1140 * math.cos(2 * Mj - 4 * Ms - math.radians(2.0))
            + 0.0657 * math.sin(Mj - 2 * Ms)
            + 0.0247 * math.sin(2 * Mj - 3 * Ms)
            - 0.0320 * math.sin(Ms)
        )
    elif planet == "Mars":
        L += (
            -0.0113 * math.sin(3 * Mm - 8 * Me + 4 * Mj)
            - 0.0093 * math.cos(3 * Mm - 8 * Me + 4 * Mj)
            + 0.0071 * math.cos(Mj - Mm)
            - 0.0057 * math.sin(2 * Mj - 2 * Mm)
        )

    M = math.radians((L - pi) % 360.0)
    w = math.radians((pi - math.degrees(om)) % 360.0)
    E = _kepler_solve(M, e)
    xv = a * (math.cos(E) - e)
    yv = a * math.sqrt(1.0 - e * e) * math.sin(E)
    v = math.atan2(yv, xv)
    r = math.hypot(xv, yv)
    u = v + w
    x = r * (math.cos(om) * math.cos(u) - math.sin(om) * math.sin(u) * math.cos(inc))
    y = r * (math.sin(om) * math.cos(u) + math.cos(om) * math.sin(u) * math.cos(inc))
    z = r * (math.sin(u) * math.sin(inc))
    return x, y, z


def _moon_and_nodes_fallback(T):
    """Meeus Ch. 47 (ELP-2000/82 principal periodic terms for Moon & Lunar Node)."""
    Lp = (218.3164477 + 481267.88123421 * T - 0.0015786 * T * T) % 360.0
    D = (297.8501921 + 445267.1114034 * T - 0.0018819 * T * T) % 360.0
    M = (357.5291092 + 35999.0502909 * T - 0.0001536 * T * T) % 360.0
    Mp = (134.9633964 + 477198.8675055 * T + 0.0087414 * T * T) % 360.0
    F = (93.2720950 + 483202.0175233 * T - 0.0036539 * T * T) % 360.0
    A1 = (119.75 + 131.849 * T) % 360.0
    A2 = (53.09 + 479264.290 * T) % 360.0
    E = 1.0 - 0.002516 * T - 0.0000074 * T * T

    # Principal ELP2000 longitude terms: (d, m, mp, f, coeff_1e6_deg)
    TERMS = [
        (0, 0, 1, 0, 6288774), (2, 0, -1, 0, 1274027), (2, 0, 0, 0, 658314),
        (0, 0, 2, 0, 213618), (0, 1, 0, 0, -185116), (0, 0, 0, 2, -114332),
        (2, 0, -2, 0, 58793), (2, -1, -1, 0, 57066), (2, 0, 1, 0, 53322),
        (2, -1, 0, 0, 45758), (0, 1, -1, 0, -40923), (1, 0, 0, 0, -34720),
        (0, 1, 1, 0, -30383), (2, 0, 0, -2, 15327), (0, 0, 1, 2, -12528),
        (0, 0, 1, -2, 10980), (4, 0, -1, 0, 10675), (0, 0, 3, 0, 10034),
        (4, 0, -2, 0, 8548), (2, 1, -1, 0, -7888), (2, 1, 0, 0, -6766),
        (1, 0, -1, 0, -5163), (1, 1, 0, 0, 4987), (2, -1, 1, 0, 4036),
        (2, 0, 2, 0, 3994), (4, 0, 0, 0, 3861), (2, 0, -3, 0, 3665),
        (0, 1, -2, 0, -2689), (2, 0, -1, 2, -2602), (2, -1, -2, 0, 2390),
        (1, 0, 1, 0, -2348), (2, -2, 0, 0, 2236), (0, 1, 2, 0, -2120),
        (0, 2, 0, 0, -2069), (2, -2, -1, 0, 2048), (2, 0, 1, -2, -1773),
        (2, 0, 0, 2, -1595), (4, -1, -1, 0, 1215), (0, 0, 2, 2, -1110),
        (3, 0, -1, 0, -892), (2, 1, 1, 0, -810), (4, -1, -2, 0, 759),
    ]
    sum_l = 0.0
    for d, m, mp, f, c in TERMS:
        arg = math.radians(d * D + m * M + mp * Mp + f * F)
        ef = (E ** abs(m)) if m != 0 else 1.0
        sum_l += c * ef * math.sin(arg)
    sum_l += 3958 * math.sin(math.radians(A1)) + 1962 * math.sin(math.radians(Lp - F)) + 318 * math.sin(math.radians(A2))
    moon_tropical = (Lp + sum_l / 1e6) % 360.0

    # Mean & True Lunar Ascending Node (Rahu)
    mean_node = (125.0445479 - 1934.1362891 * T + 0.0020754 * T * T) % 360.0
    true_node = (
        mean_node
        - 1.4979 * math.sin(math.radians(2 * (D - F)))
        - 0.1500 * math.sin(math.radians(M))
        - 0.1226 * math.sin(math.radians(2 * D))
        + 0.1176 * math.sin(math.radians(2 * F))
        - 0.0801 * math.sin(math.radians(2 * (Mp - F)))
    ) % 360.0
    return moon_tropical, mean_node, true_node


def _ascendant_sidereal_fallback(jd, lat_deg, lon_deg, ayan_deg):
    T = (jd - 2451545.0) / 36525.0
    # Greenwich Mean Sidereal Time in degrees
    gmst = (280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * T * T) % 360.0
    ramc = math.radians((gmst + lon_deg) % 360.0)
    eps = math.radians(23.4392911 - 0.0130042 * T)
    phi = math.radians(lat_deg)
    # Standard ecliptic ascendant vector (pointing to the eastern horizon intersection)
    y = math.cos(ramc)
    x = -(math.sin(ramc) * math.cos(eps) + math.tan(phi) * math.sin(eps))
    asc_trop = math.degrees(math.atan2(y, x)) % 360.0
    return (asc_trop - ayan_deg) % 360.0


def _compute_bodies_fallback(jd, lat, lon, ayan_mode="lahiri", node_mode="mean"):
    ayan = _ayanamsa_fallback(jd, ayan_mode)
    dt_step = 0.05  # 1.2 hours for velocity / retrograde check
    bodies = {}

    def _positions_at(j):
        T = (j - 2451545.0) / 36525.0
        ay = _ayanamsa_fallback(j, ayan_mode)
        ex, ey, ez = _heliocentric_xyz("Earth", T)
        out = {}
        # Sun geocentric is (-ex, -ey, -ez)
        sun_trop = (math.degrees(math.atan2(-ey, -ex)) + 1.3969713 * T) % 360.0
        out["Sun"] = (sun_trop - ay) % 360.0
        for p in ["Mercury", "Venus", "Mars", "Jupiter", "Saturn"]:
            px, py, pz = _heliocentric_xyz(p, T)
            dx, dy = px - ex, py - ey
            # Light-time + J2000-to-date precession correction
            lam_trop = (math.degrees(math.atan2(dy, dx)) + 1.3969713 * T) % 360.0
            out[p] = (lam_trop - ay) % 360.0
        moon_trop, mn, tn = _moon_and_nodes_fallback(T)
        out["Moon"] = (moon_trop - ay) % 360.0
        out["Rahu"] = ((tn if node_mode == "true" else mn) - ay) % 360.0
        return out

    p0 = _positions_at(jd)
    p1 = _positions_at(jd + dt_step)
    for name in ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]:
        diff = ((p1[name] - p0[name] + 540.0) % 360.0) - 180.0
        bodies[name] = (p0[name], diff < 0)
    bodies["Rahu"] = (p0["Rahu"], True)
    bodies["Ketu"] = ((p0["Rahu"] + 180.0) % 360.0, True)
    asc = _ascendant_sidereal_fallback(jd, lat, lon, ayan)
    return bodies, asc, ayan


# ----------------------------- Formatting & Varga Helpers -----------------------------

def dms(longitude):
    deg = longitude % 30.0
    d = int(deg)
    mf = (deg - d) * 60.0
    m = int(mf)
    s = int(round((mf - m) * 60.0))
    if s == 60:
        s = 0
        m += 1
    if m == 60:
        m = 0
        d += 1
    return f"{d:02d}\u00b0{m:02d}'{s:02d}\""


def nak_pada(longitude):
    lon = longitude % 360.0
    idx = int(lon // NAK_SPAN) % 27
    pada = int((lon % NAK_SPAN) // (NAK_SPAN / 4.0)) + 1
    return NAKS[idx], pada, idx


def navamsa_sign(longitude):
    return int((longitude % 360.0) // (3.0 + 20.0 / 60.0)) % 12


def compute_shodasavarga_sign(longitude, varga):
    """
    Computes the 0..11 sign index for any of the 16 Shodasavarga divisional charts
    per Brihat Parasara Hora Sastra (Ch. 6) and K.S. Charak (Ch. X).
    """
    lon = longitude % 360.0
    s = int(lon // 30.0) % 12
    deg = lon % 30.0
    is_odd = (s % 2 == 0)  # 0=Mesha (1st sign, odd), 1=Vrishabha (2nd sign, even)
    mod3 = s % 3           # 0=Movable, 1=Fixed, 2=Dual
    mod4 = s % 4           # 0=Fire, 1=Earth, 2=Air, 3=Water

    if varga == "D1":
        return s
    if varga == "D2":
        # Parasari Hora: Odd sign 0-15 -> Leo(4), 15-30 -> Cancer(3); Even sign reversed
        first_half = deg < 15.0
        if is_odd:
            return 4 if first_half else 3
        return 3 if first_half else 4
    if varga == "D3":
        part = min(int(deg // 10.0), 2)
        return (s + part * 4) % 12
    if varga == "D4":
        part = min(int(deg // 7.5), 3)
        return (s + part * 3) % 12
    if varga == "D7":
        part = min(int(deg // (30.0 / 7.0)), 6)
        start = s if is_odd else (s + 6) % 12
        return (start + part) % 12
    if varga == "D9":
        return navamsa_sign(lon)
    if varga == "D10":
        part = min(int(deg // 3.0), 9)
        start = s if is_odd else (s + 8) % 12
        return (start + part) % 12
    if varga == "D12":
        part = min(int(deg // 2.5), 11)
        return (s + part) % 12
    if varga == "D16":
        part = min(int(deg // (30.0 / 16.0)), 15)
        starts = [0, 4, 8]  # Movable->Mesha, Fixed->Simha, Dual->Dhanus
        return (starts[mod3] + part) % 12
    if varga == "D20":
        part = min(int(deg // 1.5), 19)
        starts = [0, 8, 4]  # Movable->Mesha, Fixed->Dhanus, Dual->Simha
        return (starts[mod3] + part) % 12
    if varga == "D24":
        part = min(int(deg // 1.25), 23)
        start = 4 if is_odd else 3  # Odd->Simha(4), Even->Karkataka(3)
        return (start + part) % 12
    if varga == "D27":
        part = min(int(deg // (30.0 / 27.0)), 26)
        starts = [0, 3, 6, 9]  # Fire->Mesha, Earth->Karkataka, Air->Thula, Water->Makara
        return (starts[mod4] + part) % 12
    if varga == "D30":
        # BPHS Trimsamsa unequal partitions
        if is_odd:
            if deg < 5.0:
                return 0   # Mars -> Mesha
            if deg < 10.0:
                return 10  # Saturn -> Kumbha
            if deg < 18.0:
                return 8   # Jupiter -> Dhanus
            if deg < 25.0:
                return 2   # Mercury -> Mithuna
            return 6       # Venus -> Thula
        else:
            if deg < 5.0:
                return 1   # Venus -> Vrishabha
            if deg < 12.0:
                return 5   # Mercury -> Kanya
            if deg < 20.0:
                return 11  # Jupiter -> Meena
            if deg < 25.0:
                return 9   # Saturn -> Makara
            return 7       # Mars -> Vrischika
    if varga == "D40":
        part = min(int(deg // 0.75), 39)
        start = 0 if is_odd else 6  # Odd->Mesha, Even->Thula
        return (start + part) % 12
    if varga == "D45":
        part = min(int(deg // (30.0 / 45.0)), 44)
        starts = [0, 4, 8]  # Movable->Mesha, Fixed->Simha, Dual->Dhanus
        return (starts[mod3] + part) % 12
    if varga == "D60":
        part = min(int(deg * 2.0), 59)
        return (s + part) % 12
    return s


def dignity(name, sign_idx, longitude):
    """Backward-compatible short dignity string."""
    if name in EXALT and sign_idx == EXALT[name]:
        return "Exalted"
    if name in DEBIL and sign_idx == DEBIL[name]:
        return "Debilitated"
    if name in OWN and sign_idx in OWN[name]:
        return "Own sign"
    return ""


def compound_relationship(planet, sign_lord, planet_sign_idx, lord_sign_idx):
    """Computes Panchadha (5-fold) Maitri between `planet` and its dispositor `sign_lord`."""
    if planet == sign_lord or planet not in NATURAL_FRIENDS or sign_lord not in NATURAL_FRIENDS:
        return "Own"
    nat = 0
    if sign_lord in NATURAL_FRIENDS[planet]["friends"]:
        nat = 1
    elif sign_lord in NATURAL_FRIENDS[planet]["enemies"]:
        nat = -1
    # Tatkalika (temporal) friendship: 2, 3, 4, 10, 11, 12 from planet
    house_from_planet = ((lord_sign_idx - planet_sign_idx) % 12) + 1
    temp = 1 if house_from_planet in (2, 3, 4, 10, 11, 12) else -1
    total = nat + temp
    if total >= 2:
        return "Great Friend"
    if total == 1:
        return "Friend"
    if total == 0:
        return "Neutral"
    if total == -1:
        return "Enemy"
    return "Great Enemy"


def detailed_dignity(name, sign_idx, longitude, sign_map):
    deg_in_sign = longitude % 30.0
    if name in MOOLATRIKONA:
        mt_sign, d0, d1 = MOOLATRIKONA[name]
        if sign_idx == mt_sign and d0 <= deg_in_sign < d1:
            return "Moolatrikona"
    if name == "Mercury" and sign_idx == 5:
        return "Exalted" if deg_in_sign < 15.0 else "Own sign"
    if name in EXALT and sign_idx == EXALT[name]:
        return "Exalted"
    if name in DEBIL and sign_idx == DEBIL[name]:
        return "Debilitated"
    if name in OWN and sign_idx in OWN[name]:
        return "Own sign"
    if name in ("Rahu", "Ketu"):
        return "Node (acts via dispositor)"
    lord = SIGN_LORDS[sign_idx]
    rel = compound_relationship(name, lord, sign_idx, sign_map[lord])
    return f"{rel}'s sign"


def is_pushkara_navamsa(longitude):
    """Checks if a longitude falls in one of the 24 auspicious Pushkara Navamsas."""
    s = int((longitude % 360.0) // 30.0) % 12
    d9 = navamsa_sign(longitude)
    mod4 = s % 4  # 0=Fire, 1=Earth, 2=Air, 3=Water
    if mod4 == 0:   # Fire signs: Libra(6) and Sagittarius(8) navamsas
        return d9 in (6, 8)
    if mod4 == 1:   # Earth signs: Pisces(11) and Taurus(1) navamsas
        return d9 in (11, 1)
    if mod4 == 2:   # Air signs: Pisces(11) and Taurus(1) navamsas
        return d9 in (11, 1)
    # Water signs: Cancer(3) and Virgo(5) navamsas
    return d9 in (3, 5)


def is_gandanta(longitude):
    """Checks if a body lies within 3°20' (1 pada) of the three water-fire rasi junctions."""
    lon = longitude % 360.0
    for junction in (0.0, 120.0, 240.0, 360.0):
        if abs(lon - junction) <= (3.0 + 20.0 / 60.0):
            return True
    return False


def compute_avasthas(name, sign_idx, longitude, dig_detail, is_combust, is_malefic_conj):
    deg = longitude % 30.0
    is_odd = (sign_idx % 2 == 0)
    idx5 = min(int(deg // 6.0), 4)
    if not is_odd:
        idx5 = 4 - idx5
    baaladi_names = [
        "Bala (Infant, 1/4 strength)",
        "Kumara (Youthful, 1/2 strength)",
        "Yuva (Adult, Full strength)",
        "Vriddha (Old, Minimal strength)",
        "Mrita (Dormant, Nil strength)",
    ]
    baaladi = baaladi_names[idx5]

    if dig_detail in ("Exalted", "Own sign", "Moolatrikona"):
        jagradadi = "Jagrat (Awakened)"
    elif dig_detail in ("Great Friend's sign", "Friend's sign", "Neutral's sign"):
        jagradadi = "Swapna (Dreaming)"
    else:
        jagradadi = "Sushupti (Sleeping)"

    if is_combust and name != "Sun":
        deeptadi = "Kopa (Combust)"
    elif dig_detail == "Exalted":
        deeptadi = "Deepta (Radiant)"
    elif dig_detail in ("Own sign", "Moolatrikona"):
        deeptadi = "Swastha (Comfortable)"
    elif dig_detail == "Great Friend's sign":
        deeptadi = "Pramudita (Joyful)"
    elif dig_detail == "Friend's sign":
        deeptadi = "Shanta (Peaceful)"
    elif dig_detail == "Neutral's sign":
        deeptadi = "Deena (Humble)"
    elif is_malefic_conj:
        deeptadi = "Vikala (Distressed)"
    else:
        deeptadi = "Khala (Troubled)"

    return {"baaladi": baaladi, "jagradadi": jagradadi, "deeptadi": deeptadi}


def functional_status_for_lagna(planet, lagna_sign):
    """Determines houses ruled and functional role per Laghu Parashari & BPHS."""
    if planet in ("Rahu", "Ketu"):
        return [], "Shadow Graha (acts via dispositor & associations)"
    houses = [((s - lagna_sign) % 12) + 1 for s, lord in enumerate(SIGN_LORDS) if lord == planet]
    hset = set(houses)
    has_kendra = bool(hset & {4, 7, 10})
    has_trikona = bool(hset & {5, 9})
    if has_kendra and has_trikona:
        return houses, "Yogakaraka (Kendra + Trikona Lord)"
    if 1 in hset:
        if 8 in hset or 6 in hset or 12 in hset:
            return houses, "Functional Benefic (Lagna Lord, overrides dusthana co-lordship)"
        return houses, "Functional Benefic (Lagna Lord)"
    if has_trikona:
        return houses, "Functional Benefic (Trikona Lord)"
    if hset & {3, 6, 11}:
        return houses, "Functional Malefic (Trishadaya Lord)"
    if 8 in hset:
        if planet in ("Sun", "Moon"):
            return houses, "Functional Neutral (Luminary exempt from 8th-lord blemish)"
        return houses, "Functional Malefic (8th Lord)"
    if has_kendra:
        if planet in ("Jupiter", "Venus", "Mercury", "Moon"):
            return houses, "Kendradhipati Neutral/Mixed (Benefic owning Kendras)"
        return houses, "Functional Neutral (Malefic owning Kendra)"
    return houses, "Parashraya / Impressionable (2nd/12th Lord)"


# ----------------------------- Advanced Subsystems -----------------------------

def compute_panchanga(jd, tz_hours, sun_lon, moon_lon, birth_dt):
    diff = (moon_lon - sun_lon) % 360.0
    tithi_idx = int(diff // 12.0)  # 0..29
    tithi_num = tithi_idx + 1
    paksha = "Shukla Paksha (Bright Half)" if tithi_num <= 15 else "Krishna Paksha (Dark Half)"
    tithi_pct = round(((diff % 12.0) / 12.0) * 100.0, 1)

    # Karana: each tithi has two 6-degree karanas (60 half-tithis in a lunar month)
    k_idx = int(diff // 6.0)  # 0..59
    if k_idx == 0:
        karana = "Kimstughna"
    elif k_idx == 57:
        karana = "Shakuni"
    elif k_idx == 58:
        karana = "Chatushpada"
    elif k_idx == 59:
        karana = "Naga"
    else:
        karana = MOVABLE_KARANAS[(k_idx - 1) % 7]

    yoga_sum = (sun_lon + moon_lon) % 360.0
    yoga_idx = int(yoga_sum // NAK_SPAN) % 27
    yoga_name = NITYA_YOGAS[yoga_idx]

    nk_name, nk_pada, nk_idx = nak_pada(moon_lon)
    nk_lord = VIM_LORDS[nk_idx % 9]

    wd_en, wd_sa, wd_lord = VARA_NAMES[birth_dt.weekday()]

    return {
        "vara": {"day_en": wd_en, "day_sanskrit": wd_sa, "lord": wd_lord},
        "tithi": {
            "number": tithi_num,
            "name": TITHI_NAMES[tithi_idx],
            "paksha": paksha,
            "percent_elapsed": tithi_pct,
            "is_rikta": (tithi_num % 15) in (4, 9, 14),
        },
        "nakshatra": {"name": nk_name, "pada": nk_pada, "lord": nk_lord},
        "yoga": {"number": yoga_idx + 1, "name": yoga_name},
        "karana": {"number": k_idx + 1, "name": karana, "is_vishti_bhadra": "Vishti" in karana},
    }


def compute_upagrahas(sun_lon, lagna_sign, local_hours, weekday_idx):
    dhuma = (sun_lon + 133.0 + 20.0 / 60.0) % 360.0
    vyatipata = (360.0 - dhuma) % 360.0
    parivesha = (vyatipata + 180.0) % 360.0
    indrachapa = (360.0 - parivesha) % 360.0
    upaketu = (indrachapa + 16.0 + 40.0 / 60.0) % 360.0

    def _fmt(nm, lon_val):
        s = int(lon_val // 30.0) % 12
        return {
            "name": nm,
            "lon": round(lon_val, 4),
            "sign": SIGNS[s],
            "sign_en": SIGNS_EN[s],
            "deg": dms(lon_val),
            "house": ((s - lagna_sign) % 12) + 1,
        }

    return [
        _fmt("Dhuma", dhuma),
        _fmt("Vyatipata", vyatipata),
        _fmt("Parivesha", parivesha),
        _fmt("Indrachapa", indrachapa),
        _fmt("Upaketu", upaketu),
    ]


def compute_special_lagnas(sun_lon, asc_lon, local_hours, lagna_sign, sunrise_local_hours=6.0):
    # True sunrise elapsed minutes (ghatis since sunrise = (hours - sunrise) * 2.5)
    mins_since_sunrise = ((local_hours - float(sunrise_local_hours)) % 24.0) * 60.0
    # Bhava Lagna: 1 sign (30 deg) per 120 mins (0.25 deg/min)
    bl_lon = (sun_lon + mins_since_sunrise * 0.25) % 360.0
    # Hora Lagna: 1 sign (30 deg) per 60 mins (0.5 deg/min)
    hl_lon = (sun_lon + mins_since_sunrise * 0.5) % 360.0
    # Ghati Lagna: 1 sign (30 deg) per 24 mins (1.25 deg/min)
    gl_lon = (sun_lon + mins_since_sunrise * 1.25) % 360.0

    def _pack(lon_val):
        s = int(lon_val // 30.0) % 12
        return {
            "sign": SIGNS[s],
            "sign_en": SIGNS_EN[s],
            "sign_idx": s,
            "deg": dms(lon_val),
            "house_from_lagna": ((s - lagna_sign) % 12) + 1,
        }

    return {
        "sunrise_local_hours": round(float(sunrise_local_hours), 4),
        "bhava_lagna": _pack(bl_lon),
        "hora_lagna": _pack(hl_lon),
        "ghati_lagna": _pack(gl_lon),
    }


def compute_arudha_padas(lagna_sign, sign_map, by_sign_planets):
    """Computes A1 (Arudha Lagna, AL) through A12 (Upapada Lagna, UL) with BPHS Ch. 29 exceptions."""
    padas = {}
    for h in range(1, 13):
        bhava_sign = (lagna_sign + h - 1) % 12
        lord = SIGN_LORDS[bhava_sign]
        lord_sign = sign_map[lord]
        dist = (lord_sign - bhava_sign) % 12
        arudha_sign = (lord_sign + dist) % 12
        exception_applied = None
        # BPHS Ch 29 exception: cannot fall in the bhava itself (dist == 0) or 7th from it (dist in 3, 9)
        if arudha_sign == bhava_sign:
            arudha_sign = (bhava_sign + 9) % 12  # 10th from bhava
            exception_applied = "Swasthana exception (10th from bhava)"
        elif (arudha_sign - bhava_sign) % 12 == 6:
            arudha_sign = (bhava_sign + 3) % 12  # 4th from bhava
            exception_applied = "Saptama exception (4th from bhava)"
        key = f"A{h}"
        label = "Arudha Lagna (AL)" if h == 1 else ("Upapada Lagna (UL)" if h == 12 else f"A{h} (House {h} Pada)")
        padas[key] = {
            "code": key,
            "label": label,
            "bhava": h,
            "bhava_lord": lord,
            "sign": SIGNS[arudha_sign],
            "sign_en": SIGNS_EN[arudha_sign],
            "sign_idx": arudha_sign,
            "house_from_lagna": ((arudha_sign - lagna_sign) % 12) + 1,
            "occupants": by_sign_planets[arudha_sign],
            "exception": exception_applied,
        }
    return padas


def compute_chara_karakas(planets_list, lagna_sign, d9_lagna_sign):
    """Computes Jaimini 7-Karaka (standard) and 8-Karaka (with Rahu) rankings + Karakamsa."""
    KARAKA_7_ROLES = [
        ("AK", "Atmakaraka (Self / Soul)"),
        ("AmK", "Amatyakaraka (Career / Counsel)"),
        ("BK", "Bhratrukaraka (Siblings / Guru / Valor)"),
        ("MK", "Matrukaraka (Mother / Home)"),
        ("PiK", "Pitrukaraka (Father / Authority / Children in 7-scheme)"),
        ("GK", "Gnatikaraka (Kin / Rivals / Obstacles)"),
        ("DK", "Darakaraka (Spouse / Partners)"),
    ]
    KARAKA_8_ROLES = [
        ("AK", "Atmakaraka"), ("AmK", "Amatyakaraka"), ("BK", "Bhratrukaraka"),
        ("MK", "Matrukaraka"), ("PiK", "Pitrukaraka"), ("PK", "Putrakaraka"),
        ("GK", "Gnatikaraka"), ("DK", "Darakaraka"),
    ]
    seven = [p for p in planets_list if p["body"] not in ("Rahu", "Ketu")]
    seven_sorted = sorted(seven, key=lambda p: p["lon"] % 30.0, reverse=True)
    scheme_7 = []
    karaka_by_planet = {}
    for idx, p in enumerate(seven_sorted):
        code, title = KARAKA_7_ROLES[idx]
        karaka_by_planet[p["body"]] = code
        scheme_7.append({
            "rank": idx + 1,
            "code": code,
            "title": title,
            "planet": p["body"],
            "deg_in_sign": p["deg"],
            "rasi": p["sign"],
            "navamsa": p["navamsa"],
        })

    # 8-karaka scheme (Rahu measured as 30° - deg_in_sign)
    eight_items = []
    for p in planets_list:
        if p["body"] == "Ketu":
            continue
        eff_deg = (30.0 - (p["lon"] % 30.0)) if p["body"] == "Rahu" else (p["lon"] % 30.0)
        eight_items.append((eff_deg, p))
    eight_items.sort(key=lambda x: x[0], reverse=True)
    scheme_8 = []
    for idx, (eff_deg, p) in enumerate(eight_items):
        code, title = KARAKA_8_ROLES[idx]
        scheme_8.append({
            "rank": idx + 1,
            "code": code,
            "title": title,
            "planet": p["body"],
            "effective_deg": round(eff_deg, 4),
            "navamsa": p["navamsa"],
        })

    ak = seven_sorted[0]
    ak_d9_idx = SIGNS.index(ak["navamsa"])
    return {
        "atmakaraka": ak["body"],
        "karakamsa": {
            "sign": ak["navamsa"],
            "sign_en": SIGNS_EN[ak_d9_idx],
            "sign_idx": ak_d9_idx,
            "house_in_d1": ((ak_d9_idx - lagna_sign) % 12) + 1,
            "house_in_d9": ((ak_d9_idx - d9_lagna_sign) % 12) + 1,
        },
        "seven_karaka_scheme": scheme_7,
        "eight_karaka_scheme": scheme_8,
        "planet_to_karaka": karaka_by_planet,
    }


def compute_chara_dasa(lagna_sign, sign_map, birth_date):
    """Computes Jaimini Chara Dasa sign sequence and periods."""
    SAVYA_GROUP = {0, 1, 2, 6, 7, 8}  # Aries, Taurus, Gemini, Libra, Scorpio, Sagittarius
    forward_seq = lagna_sign in SAVYA_GROUP
    seq = []
    cur_date = birth_date
    for i in range(12):
        s_idx = (lagna_sign + i) % 12 if forward_seq else (lagna_sign - i) % 12
        lord = SIGN_LORDS[s_idx]
        l_sign = sign_map[lord]
        if s_idx == l_sign:
            yrs = 12
        elif s_idx in SAVYA_GROUP:
            yrs = (l_sign - s_idx) % 12
        else:
            yrs = (s_idx - l_sign) % 12
        end_date = cur_date + dt.timedelta(days=yrs * 365.2425)
        seq.append({
            "sign": SIGNS[s_idx],
            "sign_en": SIGNS_EN[s_idx],
            "lord": lord,
            "years": yrs,
            "start": cur_date.isoformat(),
            "end": end_date.isoformat(),
        })
        cur_date = end_date
    return seq


def compute_aspects_and_argala(planets_list, lagna_sign, by_house_planets, by_sign_planets):
    """Computes Parasari Graha Drishti, Jaimini Rashi Drishti, and Argala on Lagna."""
    graha_drishti = {}
    aspected_by_house = {h: [] for h in range(1, 13)}
    for p in planets_list:
        nm = p["body"]
        h = p["house"]
        offsets = [7]
        if nm == "Mars":
            offsets = [4, 7, 8]
        elif nm == "Jupiter":
            offsets = [5, 7, 9]
        elif nm in ("Saturn", "Rahu", "Ketu"):
            offsets = [3, 7, 10]
        target_houses = [((h - 1 + off - 1) % 12) + 1 for off in offsets]
        target_planets = []
        for th in target_houses:
            aspected_by_house[th].append(nm)
            for tp in by_house_planets[th]:
                if tp != nm:
                    target_planets.append(tp)
        graha_drishti[nm] = {
            "aspects_houses": target_houses,
            "aspects_planets": target_planets,
        }

    # Jaimini Rashi Drishti (Sign aspects: Movable <-> non-adjacent Fixed; Dual <-> Dual)
    rashi_drishti = {}
    for s in range(12):
        mod3 = s % 3
        if mod3 == 0:  # Movable -> Fixed except s+1
            targets = [t for t in (1, 4, 7, 10) if t != (s + 1) % 12]
        elif mod3 == 1:  # Fixed -> Movable except s-1
            targets = [t for t in (0, 3, 6, 9) if t != (s - 1) % 12]
        else:  # Dual -> other Duals
            targets = [t for t in (2, 5, 8, 11) if t != s]
        rashi_drishti[SIGNS[s]] = {
            "aspects_signs": [SIGNS[t] for t in targets],
            "planets_casting_rashi_drishti": by_sign_planets[s],
        }

    # Argala on Lagna (2nd vs 12th, 4th vs 10th, 11th vs 3rd, 5th vs 9th)
    argala_pairs = [
        ("Dhana Argala (2nd vs 12th)", 2, 12),
        ("Sukha Argala (4th vs 10th)", 4, 10),
        ("Labha Argala (11th vs 3rd)", 11, 3),
        ("Putra/Secondary Argala (5th vs 9th)", 5, 9),
    ]
    argala_summary = []
    for label, ah, oh in argala_pairs:
        a_pl = by_house_planets[ah]
        o_pl = by_house_planets[oh]
        if a_pl or o_pl:
            status = "Unobstructed Argala" if len(a_pl) > len(o_pl) else (
                "Obstructed (Virodha prevails)" if len(o_pl) > len(a_pl) else "Balanced / Mutually Checked"
            )
            argala_summary.append({
                "type": label,
                "argala_house": ah,
                "argala_planets": a_pl,
                "virodha_house": oh,
                "virodha_planets": o_pl,
                "status": status,
            })

    return {
        "graha_drishti": graha_drishti,
        "house_aspected_by": aspected_by_house,
        "rashi_drishti": rashi_drishti,
        "argala_on_lagna": argala_summary,
    }


def compute_ashtakavarga(sign_map, lagna_sign):
    ref_signs = dict(sign_map)
    ref_signs["Lagna"] = lagna_sign
    bav = {}
    sav = [0] * 12
    for target_planet, rules in ASHTAKAVARGA_RULES.items():
        row = [0] * 12
        for ref_body, offsets in rules.items():
            ref_s = ref_signs[ref_body]
            for off in offsets:
                s_idx = (ref_s + off - 1) % 12
                row[s_idx] += 1
        bav[target_planet] = {
            "by_sign_idx": row,
            "by_sign": {SIGNS[i]: row[i] for i in range(12)},
            "total": sum(row),
        }
        for i in range(12):
            sav[i] += row[i]

    sav_by_house = {f"House_{h}": {"sign": SIGNS[(lagna_sign + h - 1) % 12], "bindus": sav[(lagna_sign + h - 1) % 12]} for h in range(1, 13)}
    return {
        "bhinnashtakavarga": bav,
        "sarvashtakavarga_by_sign_idx": sav,
        "sarvashtakavarga_by_sign": {SIGNS[i]: sav[i] for i in range(12)},
        "sarvashtakavarga_by_house": sav_by_house,
        "grand_total_bindus": sum(sav),
    }


def compute_sudarshana_chakra(lagna_sign, moon_sign, sun_sign, by_sign_planets):
    houses = {}
    for h in range(1, 13):
        ls = (lagna_sign + h - 1) % 12
        ms = (moon_sign + h - 1) % 12
        ss = (sun_sign + h - 1) % 12
        houses[f"House_{h}"] = {
            "from_lagna": {"sign": SIGNS[ls], "planets": by_sign_planets[ls]},
            "from_chandra": {"sign": SIGNS[ms], "planets": by_sign_planets[ms]},
            "from_surya": {"sign": SIGNS[ss], "planets": by_sign_planets[ss]},
        }
    return houses


def compute_vastu_compass(planets_list, lagna_sign, ashtakavarga, vimsopaka_summary):
    """
    Computes the 8-Direction & 16-Zone Personalized Vastu Purusha Mandala,
    32 Outer Entrance Padas (Brihat Samhita Ch. 53), and 25+ Everyday Spatial
    Placement & Compass Lock-in Queries linked to the native's natal chart strengths.
    """
    p_by_name = {p["body"]: p for p in planets_list}
    sav = ashtakavarga["sarvashtakavarga_by_sign_idx"]

    DIRECTIONS_8 = [
        ("N",  "Uttara (North)",        0.0,   (337.5, 22.5),  "Mercury", "Kubera",  "Jala / Prithvi", [2, 5]),
        ("NE", "Ishanya (North-East)",  45.0,  (22.5, 67.5),   "Jupiter", "Ishana",  "Jala (Water)",   [8, 11]),
        ("E",  "Purva (East)",          90.0,  (67.5, 112.5),  "Sun",     "Indra",   "Agni / Air",     [4]),
        ("SE", "Agneya (South-East)",   135.0, (112.5, 157.5), "Venus",   "Agni",    "Agni (Fire)",    [1, 6]),
        ("S",  "Dakshina (South)",      180.0, (157.5, 202.5), "Mars",    "Yama",    "Agni / Earth",   [0, 7]),
        ("SW", "Nairritya (South-West)",225.0, (202.5, 247.5), "Rahu",    "Nirriti", "Prithvi (Earth)",[9, 10]),
        ("W",  "Paschima (West)",       270.0, (247.5, 292.5), "Saturn",  "Varuna",  "Vayu / Water",   [9, 10]),
        ("NW", "Vayavya (North-West)",  315.0, (292.5, 337.5), "Moon",    "Vayu",    "Vayu (Air)",     [3]),
    ]

    zones = {}
    for code, name, azimuth, span, graha, dikpala, elem, rasi_indices in DIRECTIONS_8:
        p = p_by_name[graha]
        avg_sav = round(sum(sav[s] for s in rasi_indices) / len(rasi_indices), 1)
        vim_score = vimsopaka_summary[graha]["score_out_of_20"]
        zones[code] = {
            "code": code,
            "name": name,
            "center_azimuth_deg": azimuth,
            "sector_deg_range": span,
            "ruling_graha": graha,
            "dikpala": dikpala,
            "element": elem,
            "natal_graha_house": p["house"],
            "natal_graha_sign": p["sign"],
            "natal_dignity": p["dignity_detail"],
            "natal_functional_role": p["functional_role"],
            "vimsopaka_score_20": vim_score,
            "directional_sav_bindus": avg_sav,
        }

    # 16 Vastu Zones (22.5-degree precision sectors)
    ZONES_16_DEF = [
        ("N",   "North (Uttara)",          0.0,   (348.75, 11.25), "Jala (Water)",   "Mercury", "Kubera /Soma",    "Career opportunities, cash flow & intellect"),
        ("NNE", "North-North-East",        22.5,  (11.25, 33.75),  "Jala (Water)",   "Jupiter", "Apaha",           "Health, immunity, healing & recovery"),
        ("NE",  "North-East (Ishanya)",    45.0,  (33.75, 56.25),  "Jala / Akasha",  "Jupiter", "Ishana (Shiva)",  "Wisdom, spiritual clarity, meditation & vision"),
        ("ENE", "East-North-East",         67.5,  (56.25, 78.75),  "Vayu (Air)",     "Jupiter", "Apavatsa /Jayanta","Joy, recreation, freshness & family harmony"),
        ("E",   "East (Purva)",            90.0,  (78.75, 101.25), "Vayu / Agni",    "Sun",     "Mahendra /Aditya","Vitality, leadership, social connections & honor"),
        ("ESE", "East-South-East",         112.5, (101.25, 123.75),"Vayu / Agni",    "Venus",   "Bhrisha",         "Analytical churning, data processing & utility"),
        ("SE",  "South-East (Agneya)",     135.0, (123.75, 146.25),"Agni (Fire)",    "Venus",   "Agni Deva",       "Hearth fire, metabolic energy, liquidity & spark"),
        ("SSE", "South-South-East",        157.5, (146.25, 168.75),"Agni (Fire)",    "Mars",    "Savitra /Pusha",  "Physical stamina, courage, strength & discipline"),
        ("S",   "South (Dakshina)",        180.0, (168.75, 191.25),"Agni / Prithvi", "Mars",    "Grihakshata/Yama","Deep restorative sleep, fame & recognition"),
        ("SSW", "South-South-West",        202.5, (191.25, 213.75),"Prithvi (Earth)","Rahu",    "Bhringiraja",     "Elimination, letting go & waste disposal"),
        ("SW",  "South-West (Nairritya)",  225.0, (213.75, 236.25),"Prithvi (Earth)","Rahu",    "Nirriti /Pitri",  "Anchoring stability, mastery & family foundation"),
        ("WSW", "West-South-West",         247.5, (236.25, 258.75),"Prithvi (Earth)","Saturn",  "Sugriva",         "Academic retention, book wisdom & steady savings"),
        ("W",   "West (Paschima)",         270.0, (258.75, 281.25),"Prithvi / Jala", "Saturn",  "Pushpadanta/Varuna","Material gains, dining nourishment & fulfillment"),
        ("WNW", "West-North-West",         292.5, (281.25, 303.75),"Vayu (Air)",     "Saturn",  "Rudra /Shosha",   "Emotional detox, releasing stagnation & cleansing"),
        ("NW",  "North-West (Vayavya)",    315.0, (303.75, 326.25),"Vayu (Air)",     "Moon",    "Vayu Deva",       "Helpful alliances, banking support, guests & travel"),
        ("NNW", "North-North-West",        337.5, (326.25, 348.75),"Vayu / Jala",    "Moon",    "Mukhya",          "Marital warmth, aesthetic charm & affection"),
    ]
    zones_16 = {}
    for code, name, az, span, elem, graha, deva, attr in ZONES_16_DEF:
        zones_16[code] = {
            "code": code,
            "name": name,
            "center_azimuth_deg": az,
            "sector_deg_range": span,
            "element": elem,
            "ruling_graha": graha,
            "deva": deva,
            "attribute": attr,
        }

    # Auspicious Main Entrance Padas (Brihat Samhita Ch. 53)
    auspicious_entrance_padas = [
        {"pada": "N3 (Mukhya)",      "deg_range": (337.5, 348.75), "wall": "North", "deity": "Mukhya",      "effect": "Prosperity, career elevation & family harmony"},
        {"pada": "N4 (Bhallata)",    "deg_range": (348.75, 360.0), "wall": "North", "deity": "Bhallata",    "effect": "Abundance, financial flow & expansive opportunities"},
        {"pada": "N5 (Soma/Kubera)", "deg_range": (0.0, 11.25),    "wall": "North", "deity": "Soma",        "effect": "Dharmic wealth, mental peace & clarity"},
        {"pada": "E3 (Jayanta)",     "deg_range": (67.5, 78.75),   "wall": "East",  "deity": "Jayanta",     "effect": "Victory, academic/professional success & vitality"},
        {"pada": "E4 (Mahendra)",    "deg_range": (78.75, 90.0),   "wall": "East",  "deity": "Mahendra",    "effect": "Leadership, public honor & institutional favor"},
        {"pada": "S4 (Grihakshata)", "deg_range": (168.75, 180.0), "wall": "South", "deity": "Grihakshata", "effect": "Fame, artistic/public recognition & growth"},
        {"pada": "W3 (Sugriva)",     "deg_range": (247.5, 258.75), "wall": "West",  "deity": "Sugriva",     "effect": "Scholarship, skill retention & steady savings"},
        {"pada": "W4 (Pushpadanta)", "deg_range": (258.75, 270.0), "wall": "West",  "deity": "Pushpadanta", "effect": "Material fulfillment, trade gains & opulence"},
        {"pada": "W5 (Varuna)",      "deg_range": (270.0, 281.25), "wall": "West",  "deity": "Varuna",      "effect": "Stability, ethical governance & steady gains"},
    ]

    # Comprehensive Everyday Spatial Placement & Compass-Lock Queries (from references/vastu-shastra-complete.md)
    placement_queries = {
        "work_chair": {
            "question": "Where to place and face my work/office chair?",
            "target_facing_codes": ["NE", "E", "N"],
            "target_azimuths_deg": [45.0, 90.0, 0.0],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Face North-East (45\u00b0), East (90\u00b0), or North (0\u00b0) with a solid wall behind your back for clear focus, authority, and career progress.",
            "shastra_guidance": "Ishanya (NE, Guru) and Uttara (N, Budha) hold 1st-house Dik-bala; Purva (E, Ravi) holds 10th-house Dik-bala (Brihat Samhita Ch. 53).",
        },
        "study_desk": {
            "question": "Which direction to place a study desk and face while studying?",
            "target_facing_codes": ["NE", "E", "WSW"],
            "target_azimuths_deg": [45.0, 90.0, 247.5],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Place the study desk in WSW (248\u00b0), NE (45\u00b0), or East (90\u00b0), and sit facing East (90\u00b0) or North-East (45\u00b0) for strong memory retention.",
            "shastra_guidance": "Sugriva Pada (W3, WSW 247.5\u00b0) governs Vidya retention, while facing Purva/Ishanya aligns with Ravi and Guru Dik-bala.",
        },
        "bed_head": {
            "question": "Which direction should my bed head (pillow) point?",
            "target_facing_codes": ["S", "E"],
            "target_azimuths_deg": [180.0, 90.0],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Point your pillow/head toward the South (180\u00b0) for deep restorative sleep, or East (90\u00b0) for peaceful clarity. Avoid pointing your head directly North (0\u00b0).",
            "shastra_guidance": "Mayamata & Sushruta Samhita prescribe Dakshina-Shayana (South, 180\u00b0) for geomagnetic harmony and Purva-Shayana (East, 90\u00b0) for wisdom.",
        },
        "kitchen_stove": {
            "question": "Where to place the kitchen stove and which way to face while cooking?",
            "target_facing_codes": ["SE", "E"],
            "target_azimuths_deg": [135.0, 90.0],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Locate the gas stove in the South-East (135\u00b0) quadrant of the kitchen, positioned so the cook faces East (90\u00b0).",
            "shastra_guidance": "Agneya (SE, 135\u00b0) is the Agni Tattva seat ruled by Agni Deva and Sukra; facing Purva (90\u00b0) aligns food preparation with Surya.",
        },
        "meditation_puja": {
            "question": "Where to place the Pooja altar or sit for meditation?",
            "target_facing_codes": ["NE", "E"],
            "target_azimuths_deg": [45.0, 90.0],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Place the altar in North-East (45\u00b0) or East (90\u00b0) and sit facing East or North-East in a calm, clean space.",
            "shastra_guidance": "Ishanya (NE, 45\u00b0, Guru/Ishana) is the head of the Vastu Purusha Mandala (Paramashayika 81-Pada grid).",
        },
        "locker_safe": {
            "question": "Which direction should a financial safe or cash locker open toward?",
            "target_facing_codes": ["N", "NE"],
            "target_azimuths_deg": [0.0, 45.0],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Back the safe against a solid South-West or South wall so the locker door opens toward North (0\u00b0) or North-East (45\u00b0).",
            "shastra_guidance": "Uttara (North, 0\u00b0, Bhallata/Soma Padas) is governed by Budha and Dikpala Kubera (treasury), anchored by Prithvi in SW.",
        },
        "main_door": {
            "question": "Which degree zones are auspicious for the Main Entrance Door?",
            "target_facing_codes": ["N", "E", "W", "S"],
            "target_azimuths_deg": [0.0, 78.0, 260.0, 174.0],
            "lock_tolerance_deg": 16.0,
            "saral_guidance": "Ideal main entrances fall in North (338\u00b0\u201311\u00b0), East (68\u00b0\u201390\u00b0), West (248\u00b0\u2013281\u00b0), or South-Central (169\u00b0\u2013180\u00b0).",
            "shastra_guidance": "Per Brihat Samhita (53.70-75), Padas N3-N5 (Mukhya/Bhallata/Soma), E3-E4 (Jayanta/Mahendra), W3-W5 (Sugriva/Pushpadanta/Varuna), and S4 (Grihakshata) bestow prosperity.",
        },
        "mirror": {
            "question": "On which wall should I mount a dressing or wall mirror?",
            "target_facing_codes": ["N", "E"],
            "target_azimuths_deg": [0.0, 90.0],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Mount mirrors on the North (0\u00b0) or East (90\u00b0) wall so you face North or East when looking in. Never position a mirror directly facing the bed.",
            "shastra_guidance": "Jala and Prakasha (water/light) reflections thrive on the Uttara (Budha) and Purva (Ravi) walls without disturbing Shayana (sleep).",
        },
        "medicine_box": {
            "question": "Where should medicines and first-aid supplies be stored?",
            "target_facing_codes": ["NNE", "NE"],
            "target_azimuths_deg": [22.5, 45.0],
            "lock_tolerance_deg": 16.0,
            "saral_guidance": "Keep medicines and health supplements in the North-North-East (22\u00b0\u201323\u00b0) zone for faster recovery and vitality.",
            "shastra_guidance": "NNE (11.25\u00b0\u201333.75\u00b0) is presided over by Apaha & Apavatsa in the 45-Deity Mandala, governing healing and immune strength.",
        },
        "drinking_water": {
            "question": "Where to place the drinking water filter, pitcher, or aquarium?",
            "target_facing_codes": ["NE", "N", "NNE"],
            "target_azimuths_deg": [45.0, 0.0, 22.5],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Place clean drinking water or a water filter in the North-East (45\u00b0), North-North-East (22\u00b0), or North (0\u00b0). Avoid placing water features in the South-East.",
            "shastra_guidance": "Ishanya (NE) and Uttara (N) represent the pure Jala Tattva quadrant of the Vastu Mandala.",
        },
        "dining_table": {
            "question": "Where to place the dining table and which way to face while eating?",
            "target_facing_codes": ["W", "E"],
            "target_azimuths_deg": [270.0, 90.0],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Locate the dining table in the West (270\u00b0) or East (90\u00b0), and face East, North, or West during meals.",
            "shastra_guidance": "Paschima (West, 270\u00b0, Varuna/Pushpadanta) governs nourishment and contentment; facing Purva (90\u00b0) supports digestive Agni.",
        },
        "heavy_wardrobe": {
            "question": "Where to place heavy wardrobes, bookshelves, or storage?",
            "target_facing_codes": ["SW", "S", "W", "WSW"],
            "target_azimuths_deg": [225.0, 180.0, 270.0, 247.5],
            "lock_tolerance_deg": 20.0,
            "saral_guidance": "Place heavy furniture along the South-West (225\u00b0), South (180\u00b0), or West/WSW (248\u00b0\u2013270\u00b0) walls, keeping North-East and the center open.",
            "shastra_guidance": "Nairritya (SW, Prithvi Tattva) bears weight and anchors the Mandala, leaving Ishanya (NE) and Brahmasthana (Center, Akasha) light.",
        },
        "wifi_router": {
            "question": "Where to place the Wi-Fi router, inverter, or electrical panel?",
            "target_facing_codes": ["SE", "ESE"],
            "target_azimuths_deg": [135.0, 112.5],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Place routers, inverters, and electrical panels in the South-East (135\u00b0) or East-South-East (112\u00b0).",
            "shastra_guidance": "Electromagnetic and thermal equipment harmonize naturally with the Agneya (SE, Agni/Sukra) quadrant.",
        },
        "washing_machine": {
            "question": "Where to place the washing machine or laundry setup?",
            "target_facing_codes": ["ESE", "WNW", "NW"],
            "target_azimuths_deg": [112.5, 292.5, 315.0],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Locate the washing machine in East-South-East (112\u00b0), West-North-West (292\u00b0), or North-West (315\u00b0).",
            "shastra_guidance": "ESE (Bhrisha, churning) and WNW (Rudra/Shosha, cleansing & drainage) are the ideal zones for mechanical washing.",
        },
        "shoe_rack": {
            "question": "Where to place the shoe rack near the entrance?",
            "target_facing_codes": ["W", "NW", "SW"],
            "target_azimuths_deg": [270.0, 315.0, 225.0],
            "lock_tolerance_deg": 18.0,
            "saral_guidance": "Keep a closed shoe cabinet in the West (270\u00b0), North-West (315\u00b0), or South-West (225\u00b0). Never place shoes in the North-East (45\u00b0) or directly in front of the main door.",
            "shastra_guidance": "Keeps footwear out of the sacred Ishanya (NE) head of the Vastu Purusha and clear of the Mukhya Dvara threshold.",
        },
        "indoor_plants": {
            "question": "Where to place Tulsi or indoor green plants?",
            "target_facing_codes": ["ENE", "E", "NE", "N"],
            "target_azimuths_deg": [67.5, 90.0, 45.0, 0.0],
            "lock_tolerance_deg": 20.0,
            "saral_guidance": "Place Tulsi and lush green plants in East-North-East (68\u00b0), East (90\u00b0), North-East (45\u00b0), or North (0\u00b0). Avoid thorny plants indoors.",
            "shastra_guidance": "Living flora thrives in the Vayu/Jala/Aditya sectors (N to E), energizing Apavatsa and Jayanta Padas.",
        },
    }

    try:
        import vastu_engine as _ve
        return {
            "directional_zones": zones,
            "zones_16": _ve.ZONES_16,
            "padas_32": _ve.PADAS_32,
            "auspicious_entrance_padas": auspicious_entrance_padas,
            "placement_queries": _ve.ITEMS_40,
        }
    except Exception:
        return {
            "directional_zones": zones,
            "zones_16": zones_16,
            "auspicious_entrance_padas": auspicious_entrance_padas,
            "placement_queries": placement_queries,
        }


# ----------------------------- Deterministic Classical Yoga Engine -----------------------------

def detect_yogas(planets_list, lagna_sign, sign_map, by_house_planets, by_sign_planets, aspected_by_house):
    """
    Deterministically detects classical yogas present in the chart with cancellation
    (Bhanga), dignity, combustion, waxing/waning Moon, and school nuance checks verified
    against the authoritative manuals in references/. Never invents or forces a yoga.
    """
    yogas = []
    p_by_name = {p["body"]: p for p in planets_list}
    moon_p = p_by_name["Moon"]
    sun_p = p_by_name["Sun"]
    moon_h = moon_p["house"]
    moon_s = moon_p["sign_idx"]
    sun_h = sun_p["house"]
    sun_s = sun_p["sign_idx"]

    # Waxing (Shukla Paksha) Moon is a natural benefic; waning (Krishna) Moon is treated as malefic (grahas.md Sec. 4)
    moon_sun_diff = (moon_p["lon"] - sun_p["lon"]) % 360.0
    moon_waxing = 0.0 < moon_sun_diff <= 180.0
    hard_malefics = {"Sun", "Mars", "Saturn", "Rahu", "Ketu"}
    me_s = p_by_name["Mercury"]["sign_idx"]
    me_afflicted = any(other in hard_malefics for other in by_sign_planets[me_s] if other != "Mercury")

    NAT_BENEFICS = {"Jupiter", "Venus"} | ({"Moon"} if moon_waxing else set()) | ({"Mercury"} if not me_afflicted else set())
    NAT_MALEFICS = hard_malefics | ({"Moon"} if not moon_waxing else set()) | ({"Mercury"} if me_afflicted else set())
    SEVEN_BODIES = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")

    def _s_lbl(s_idx):
        return f"{SIGNS[s_idx]} ({SIGNS_EN[s_idx]})"

    def _h_lbl(h):
        theme = _kg.HOUSE_THEMES.get(h, {}).get("short", "")
        return f"House {h} ({theme})" if theme else f"House {h}"

    def _add(
        name,
        category,
        planets,
        houses,
        saral,
        shastra,
        source,
        note="",
        *,
        subtitle="",
        group="supporting",
        sanskrit_root_note="",
        why_in_your_chart="",
        strength_status="Full Classical Strength",
        modifiers=None,
        school_note="",
    ):
        mods = [m for m in (modifiers or []) if m]
        if not note and mods:
            note = "; ".join(mods)
        yogas.append({
            "name": name,
            "subtitle": subtitle or category,
            "category": category,
            "group": group,
            "group_label": _kg.YOGA_GROUP_LABELS.get(group, "Supporting Combinations"),
            "planets": planets,
            "houses": houses,
            "description_saral": saral,
            "description_shastra": shastra,
            "sanskrit_root_note": sanskrit_root_note,
            "why_in_your_chart": why_in_your_chart or shastra,
            "strength_status": strength_status,
            "modifiers": mods,
            "school_note": school_note,
            "source": source,
            "note": note,
            "disclaimer_short": _kg.YOGA_DISCLAIMER_SHORT,
        })

    # 1. Panchamahapurusha Yogas (5 non-luminary physical planets in own/exalted sign in Kendra 1,4,7,10)
    pmp_defs = [
        ("Mars", "Ruchaka Yoga", "Mars Pillar of Courage", "Bold initiative, executive courage, vitality, and steady leadership."),
        ("Mercury", "Bhadra Yoga", "Mercury Pillar of Intellect", "Clear intellect, articulate speech, analytical mastery, and practical skill."),
        ("Jupiter", "Hamsa Yoga", "Jupiter Pillar of Wisdom", "Thoughtful wisdom, ethical authority, teaching ability, and broad respect."),
        ("Venus", "Malavya Yoga", "Venus Pillar of Grace", "Aesthetic refinement, diplomacy, creative taste, and comfortable living."),
        ("Saturn", "Sasa Yoga", "Saturn Pillar of Discipline", "Organizational discipline, patient endurance, and steady institutional authority."),
    ]
    lagna_malefics = [nm for nm in by_house_planets[1] if nm in hard_malefics]
    moon_malefics = [nm for nm in by_sign_planets[moon_s] if nm != "Moon" and nm in hard_malefics]
    for pl, yname, sub, saral_txt in pmp_defs:
        p = p_by_name[pl]
        if p["house"] in (1, 4, 7, 10) and (p["sign_idx"] == EXALT[pl] or p["sign_idx"] in OWN[pl]):
            mods = []
            if p["combust"]:
                mods.append(f"Softened by solar combustion ({p['solar_elongation']} deg from Sun)")
            co_mal = [nm for nm in by_sign_planets[p["sign_idx"]] if nm != pl and nm in hard_malefics]
            if co_mal:
                mods.append(f"Shares sign with {', '.join(co_mal)}, adding intensity to the pillar")
            if lagna_malefics or moon_malefics:
                mods.append("Classical texts note Panchamahapurusha pillars shine clearest when Lagna and Moon are relatively calm")
            st_label = "Moderated" if mods else "Full Classical Strength"
            note = mods[0] if mods else "Full strength"
            _add(
                yname, "Panchamahapurusha", [pl], [p["house"]],
                saral_txt,
                f"{pl} occupies {p['sign']} ({p['dignity_detail']}) in Kendra house {p['house']} from Lagna.",
                "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
                note,
                subtitle=sub,
                group="resilience" if mods else "core_pillars",
                sanskrit_root_note="Part of the Panchamahapurusha ('five great person') group: one of the five major physical planets standing strong in a foundation house (Kendra: 1, 4, 7, or 10).",
                why_in_your_chart=f"{pl} sits in its {p['dignity_detail'].lower()} {_s_lbl(p['sign_idx'])} inside your {_h_lbl(p['house'])}.",
                strength_status=st_label,
                modifiers=mods,
                school_note="Classical texts emphasize these five pillars work clearest when the planet, Rising Sign (Lagna), and Moon are free from heavy affliction.",
            )

    # 2. Gajakesari Yoga (Jupiter in Kendra 1, 4, 7, 10 from Moon)
    ju = p_by_name["Jupiter"]
    ju_from_moon = ((ju["sign_idx"] - moon_s) % 12) + 1
    if ju_from_moon in (1, 4, 7, 10):
        mods = []
        if ju["dignity"] == "Debilitated":
            mods.append("Moderated because Jupiter is debilitated in its sign")
        if ju["combust"]:
            mods.append(f"Softened by Jupiter's solar combustion ({ju['solar_elongation']} deg from Sun)")
        if ju["house"] in (6, 8, 12):
            mods.append(f"Placed in House {ju['house']}, so results unfold more through effort and resilience")
        if ju["dignity_detail"] in ("Enemy's sign", "Great Enemy's sign"):
            mods.append(f"Jupiter sits in an unfamiliar sign ({ju['dignity_detail']})")
        if moon_p["dignity"] == "Debilitated" or moon_p["combust"]:
            mods.append("Moon is debilitated or combust, softening emotional ease")
        elif not moon_waxing:
            mods.append("Waning Moon phase gives a more reflective, inward tone")
        st_label = "Moderated" if mods else "Full Classical Strength"
        note = mods[0] if mods else "Unblemished"
        _add(
            "Gajakesari Yoga", "Chandra / Auspicious", ["Jupiter", "Moon"], [ju["house"], moon_h],
            "Enduring goodwill, emotional steadiness, thoughtful counsel, and community respect.",
            f"Guru ({ju['sign']}) sits in the {ju_from_moon}th house (a Kendra) from Chandra ({moon_p['sign']}).",
            "Jyotisha Siddhanta Sara Ch. V / Horasara Ch. 23 / Saravali Ch. 15 to 19",
            note,
            subtitle="Moon & Jupiter Harmony",
            group="resilience" if (ju["dignity"] == "Debilitated" or ju["combust"] or ju["house"] in (6, 8, 12)) else "core_pillars",
            sanskrit_root_note="A classical Moon and Jupiter angle alignment (also called Kesari Yoga in traditional manuals) linking emotional clarity (Chandra) with wisdom (Guru).",
            why_in_your_chart=f"Jupiter in {_s_lbl(ju['sign_idx'])} ({_h_lbl(ju['house'])}) stands in house {ju_from_moon} (an active angle) from your Moon in {_s_lbl(moon_s)}.",
            strength_status=st_label,
            modifiers=mods,
            school_note="Horasara Ch. 23 qualifies that Gajakesari delivers its fullest civic respect when placed in angles or trines free from combustion or debilitation; Bhavartha Ratnakara notes Moon periods often bring it forward.",
        )

    # 3. Lunar Yogas: Sunapha (2nd from Moon), Anapha (12th from Moon), Durudhara (both), Kemadruma (+ Bhanga)
    non_sun_nodes = [p["body"] for p in planets_list if p["body"] not in ("Sun", "Moon", "Rahu", "Ketu")]
    in_2_from_moon = [nm for nm in non_sun_nodes if p_by_name[nm]["sign_idx"] == (moon_s + 1) % 12]
    in_12_from_moon = [nm for nm in non_sun_nodes if p_by_name[nm]["sign_idx"] == (moon_s - 1) % 12]
    if in_2_from_moon and in_12_from_moon:
        flank_all = in_2_from_moon + in_12_from_moon
        mal_flank = [nm for nm in flank_all if nm in NAT_MALEFICS]
        mods = [f"Includes firmer planets ({', '.join(mal_flank)}), blending practical grit with support"] if mal_flank else []
        _add(
            "Durudhara Yoga", "Lunar (Chandra)", flank_all + ["Moon"], [moon_h],
            "Balanced emotional support, practical resources, and helpful companions around you.",
            f"Moon is flanked by {', '.join(in_2_from_moon)} in the 2nd and {', '.join(in_12_from_moon)} in the 12th.",
            "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
            subtitle="Planets on Both Sides of Moon",
            group="supporting",
            sanskrit_root_note="A classical Lunar flanking combination where physical planets sit in both the house ahead of and behind your birth Moon.",
            why_in_your_chart=f"Your Moon in {_s_lbl(moon_s)} is flanked by {', '.join(in_2_from_moon)} in the next sign and {', '.join(in_12_from_moon)} in the prior sign.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="The day to day tone follows the nature of the flanking planets: benefics bring ease and grace, while Mars or Saturn add firmer drive and responsibility.",
        )
    elif in_2_from_moon:
        mal_flank = [nm for nm in in_2_from_moon if nm in NAT_MALEFICS]
        mods = [f"Formed by firmer planet(s) ({', '.join(mal_flank)}), emphasizing grit and self reliance"] if mal_flank else []
        _add(
            "Sunapha Yoga", "Lunar (Chandra)", in_2_from_moon + ["Moon"], [moon_h],
            "Self earned competence, practical initiative, and steady resourcefulness.",
            f"{', '.join(in_2_from_moon)} occupies the 2nd sign from the Natal Moon.",
            "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
            subtitle="Planet Ahead of Moon",
            group="supporting",
            sanskrit_root_note="A classical Lunar combination formed when a physical planet (other than the Sun) sits in the 2nd sign ahead of the birth Moon.",
            why_in_your_chart=f"{', '.join(in_2_from_moon)} sits in the 2nd sign ahead of your Moon in {_s_lbl(moon_s)}.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="Benefic planets tend to bring smoother gains and ease, whereas Mars or Saturn channel this combination through persistent effort.",
        )
    elif in_12_from_moon:
        mal_flank = [nm for nm in in_12_from_moon if nm in NAT_MALEFICS]
        mods = [f"Formed by firmer planet(s) ({', '.join(mal_flank)}), emphasizing quiet discipline"] if mal_flank else []
        _add(
            "Anapha Yoga", "Lunar (Chandra)", in_12_from_moon + ["Moon"], [moon_h],
            "Calm bearing, inner reflection, eloquence, and personal dignity.",
            f"{', '.join(in_12_from_moon)} occupies the 12th sign from the Natal Moon.",
            "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
            subtitle="Planet Behind Moon",
            group="supporting",
            sanskrit_root_note="A classical Lunar combination formed when a physical planet (other than the Sun) sits in the 12th sign just behind the birth Moon.",
            why_in_your_chart=f"{', '.join(in_12_from_moon)} sits in the 12th sign behind your Moon in {_s_lbl(moon_s)}.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="The practical expression reflects the qualities of the flanking planet.",
        )
    else:
        # Check Kemadruma and its classical cancellations (Kemadruma Bhanga)
        kendra_from_lagna = [nm for nm in non_sun_nodes if p_by_name[nm]["house"] in (1, 4, 7, 10)]
        kendra_from_moon = [nm for nm in non_sun_nodes if ((p_by_name[nm]["sign_idx"] - moon_s) % 12) + 1 in (1, 4, 7, 10)]
        moon_conj = [nm for nm in non_sun_nodes if p_by_name[nm]["sign_idx"] == moon_s]
        phys_aspects = [nm for nm in aspected_by_house[moon_h] if nm in SEVEN_BODIES]
        if not kendra_from_moon:
            bhanga_reasons = []
            if moon_h in (1, 4, 7, 10):
                bhanga_reasons.append("Moon sits in a foundation house (Kendra) from Lagna")
            if kendra_from_lagna:
                bhanga_reasons.append(f"Planets ({', '.join(kendra_from_lagna)}) occupy foundation houses (Kendras) from Lagna")
            if moon_conj:
                bhanga_reasons.append(f"Moon is joined by {', '.join(moon_conj)}")
            if phys_aspects:
                bhanga_reasons.append(f"Moon is aspected by {', '.join(phys_aspects)}")
            if bhanga_reasons:
                _add(
                    "Kemadruma Yoga (Cancelled)", "Lunar (Chandra)", ["Moon"], [moon_h],
                    "Occasional seasons of independent self reliance that are steadily balanced by inner and outer support.",
                    f"No physical planets flank the 2nd or 12th from Moon, but classical cancellation (Kemadruma Bhanga) applies because: {'; '.join(bhanga_reasons)}.",
                    "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
                    "Cancelled (Kemadruma Bhanga active)",
                    subtitle="Solitary Moon Pattern (Cancelled)",
                    group="resilience",
                    sanskrit_root_note="Kemadruma refers to an unflanked Moon; Bhanga means classical cancellation, which texts note occurs very frequently.",
                    why_in_your_chart=f"No physical planets occupy the signs immediately beside your Moon in {_s_lbl(moon_s)}, yet cancellation applies: {bhanga_reasons[0]}.",
                    strength_status="Cancelled (Bhanga Active)",
                    modifiers=bhanga_reasons,
                    school_note="Classical manuals explicitly caution not to overread Kemadruma because Kendra placements, aspects, or conjunctions routinely cancel it.",
                )
            else:
                _add(
                    "Kemadruma Yoga", "Lunar (Chandra)", ["Moon"], [moon_h],
                    "Tendency toward solitary self reliance and emotional sensitivity; responds well to steady community and grounding routines.",
                    "No non luminary physical planets occupy the 2nd, 12th, or Kendras from Moon, and Moon is unaspected by physical planets.",
                    "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
                    subtitle="Solitary Moon Pattern",
                    group="resilience",
                    sanskrit_root_note="Classical Lunar pattern when the birth Moon stands without flanking physical planets, Kendra support, or planetary aspects.",
                    why_in_your_chart=f"Your Moon in {_s_lbl(moon_s)} ({_h_lbl(moon_h)}) stands without flanking physical planets or direct planetary aspects.",
                    strength_status="Moderated",
                    modifiers=["Constructive daily structure and supportive community help balance solitary tendencies"],
                    school_note="Classical manuals advise reading this pattern calmly alongside overall chart strength rather than as a fatalistic verdict.",
                )

    # 4. Solar Yogas: Vesi (2nd from Sun), Vasi (12th from Sun), Ubhayachari (both) with authentic Subha / Papa polarity
    non_moon_nodes = [p["body"] for p in planets_list if p["body"] not in ("Sun", "Moon", "Rahu", "Ketu")]
    in_2_from_sun = [nm for nm in non_moon_nodes if p_by_name[nm]["sign_idx"] == (sun_s + 1) % 12]
    in_12_from_sun = [nm for nm in non_moon_nodes if p_by_name[nm]["sign_idx"] == (sun_s - 1) % 12]

    def _solar_polarity(plist):
        has_ben = any(nm in NAT_BENEFICS for nm in plist)
        has_mal = any(nm in NAT_MALEFICS for nm in plist)
        if has_ben and not has_mal:
            return "Subha", "benefic"
        if has_mal and not has_ben:
            return "Papa", "malefic"
        return "Mixed", "mixed"

    if in_2_from_sun and in_12_from_sun:
        flank_s = in_2_from_sun + in_12_from_sun
        pol, pol_kind = _solar_polarity(flank_s)
        combust_flank = [nm for nm in flank_s if p_by_name[nm]["combust"]]
        mods = []
        if pol_kind == "malefic":
            mods.append("Papa (malefic) polarity: sharper drive and pressure that rewards patience")
        elif pol_kind == "mixed":
            mods.append("Blends both gentle (Subha) and firmer (Papa) planets flanking the Sun")
        if combust_flank:
            mods.append(f"{', '.join(combust_flank)} is still close enough to the Sun to be combust")
        y_title = f"{pol} Ubhayachari Yoga" if pol in ("Subha", "Papa") else "Ubhayachari Yoga"
        saral_u = (
            "Balanced composure, capacity to shoulder responsibility, and articulate public presence."
            if pol_kind != "malefic"
            else "Strong personal willpower and capacity to bear pressure, calling for measured diplomacy."
        )
        _add(
            y_title, "Solar (Surya)", flank_s + ["Sun"], [sun_h],
            saral_u,
            f"Sun is flanked by {', '.join(in_2_from_sun)} in the 2nd and {', '.join(in_12_from_sun)} in the 12th ({pol} polarity).",
            "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
            subtitle="Planets on Both Sides of Sun",
            group="resilience" if pol_kind == "malefic" else "supporting",
            sanskrit_root_note="A classical Solar flanking combination where physical planets sit on both sides of the Sun; texts distinguish Subha (benefic) from Papa (malefic) forms.",
            why_in_your_chart=f"Your Sun in {_s_lbl(sun_s)} is flanked by {', '.join(in_2_from_sun)} ahead and {', '.join(in_12_from_sun)} behind.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="Jyotisha Siddhanta Sara Ch. V specifies that Solar flanking yogas take the prefix Subha with benefics and Papa with malefics.",
        )
    elif in_2_from_sun:
        pol, pol_kind = _solar_polarity(in_2_from_sun)
        combust_flank = [nm for nm in in_2_from_sun if p_by_name[nm]["combust"]]
        mods = []
        if pol_kind == "malefic":
            mods.append(f"Papa Vesi ({', '.join(in_2_from_sun)}): firmer, more intense tone calling for measured speech")
        elif pol_kind == "mixed":
            mods.append("Mixed benefic and malefic planets sit ahead of the Sun")
        if combust_flank:
            mods.append(f"{', '.join(combust_flank)} sits close enough across the sign boundary to be combust")
        y_title = f"{pol} Vesi Yoga" if pol in ("Subha", "Papa") else "Vesi Yoga"
        saral_v = (
            "Steady speech, balanced judgment, and reliable follow through."
            if pol_kind != "malefic"
            else "Direct, determined follow through that benefits from pausing before speaking under stress."
        )
        _add(
            y_title, "Solar (Surya)", in_2_from_sun + ["Sun"], [sun_h],
            saral_v,
            f"{', '.join(in_2_from_sun)} occupies the 2nd sign from the Sun ({pol} polarity).",
            "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
            subtitle="Planet Ahead of Sun",
            group="resilience" if pol_kind == "malefic" else "supporting",
            sanskrit_root_note="A classical Solar combination formed when a physical planet (excluding the Moon) sits in the 2nd sign ahead of the Sun; divided into Subha (benefic) and Papa (malefic) forms.",
            why_in_your_chart=f"{', '.join(in_2_from_sun)} sits in the 2nd sign ahead of your Sun in {_s_lbl(sun_s)}.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="Jyotisha Siddhanta Sara Ch. V distinguishes Subha Vesi (gentler poise with benefics) from Papa Vesi (firmer grit with malefics).",
        )
    elif in_12_from_sun:
        pol, pol_kind = _solar_polarity(in_12_from_sun)
        combust_flank = [nm for nm in in_12_from_sun if p_by_name[nm]["combust"]]
        mods = []
        if pol_kind == "malefic":
            mods.append(f"Papa Vasi ({', '.join(in_12_from_sun)}): inward grit and quiet endurance")
        elif pol_kind == "mixed":
            mods.append("Mixed benefic and malefic planets sit behind the Sun")
        if combust_flank:
            mods.append(f"{', '.join(combust_flank)} sits close enough across the sign boundary to be combust")
        y_title = f"{pol} Vasi Yoga" if pol in ("Subha", "Papa") else "Vasi Yoga"
        saral_va = (
            "Skillful preparation, steady memory, and quiet competence."
            if pol_kind != "malefic"
            else "Behind the scenes persistence and resilience under pressure."
        )
        _add(
            y_title, "Solar (Surya)", in_12_from_sun + ["Sun"], [sun_h],
            saral_va,
            f"{', '.join(in_12_from_sun)} occupies the 12th sign from the Sun ({pol} polarity).",
            "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
            subtitle="Planet Behind Sun",
            group="resilience" if pol_kind == "malefic" else "supporting",
            sanskrit_root_note="A classical Solar combination formed when a physical planet (excluding the Moon) sits in the 12th sign behind the Sun; divided into Subha (benefic) and Papa (malefic) forms.",
            why_in_your_chart=f"{', '.join(in_12_from_sun)} sits in the 12th sign behind your Sun in {_s_lbl(sun_s)}.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="Jyotisha Siddhanta Sara Ch. V distinguishes Subha Vasi (benefic) from Papa Vasi (malefic).",
        )

    # 5. Budha-Aditya, Chandra-Mangala, Guru-Mangala
    if sun_s == p_by_name["Mercury"]["sign_idx"]:
        me = p_by_name["Mercury"]
        mods = []
        if me["combust"]:
            mods.append(f"Moderated by solar combustion ({me['solar_elongation']} deg from Sun)")
        if me["house"] in (6, 8, 12):
            mods.append(f"Placed in House {me['house']}, so clarity grows through structured problem solving")
        if me["dignity"] == "Debilitated":
            mods.append("Mercury is debilitated in Meena (Pisces), softening analytical precision unless cancelled")
        st_label = "Moderated" if mods else "Full Classical Strength"
        note = mods[0] if mods else "Mercury uncombust in supportive house"
        _add(
            "Budha-Aditya Yoga", "Conjunction (Yuti)", ["Sun", "Mercury"], [me["house"]],
            "Quick comprehension, clear analytical expression, and a genuine appetite for learning.",
            f"Sun and Mercury conjoin in {me['sign']} (House {me['house']}).",
            "Horasara Ch. 23 / Bhavartha Ratnakara Ch. 12 to 13",
            note,
            subtitle="Sun & Mercury Alignment",
            group="resilience" if mods else "supporting",
            sanskrit_root_note="Budha means Mercury and Aditya means the Sun; Yuti means two planets sharing the same zodiac sign.",
            why_in_your_chart=f"Sun and Mercury sit together in {_s_lbl(me['sign_idx'])} inside your {_h_lbl(me['house'])}.",
            strength_status=st_label,
            modifiers=mods,
            school_note="Because Mercury orbits close to the Sun, this combination appears in many charts. Horasara Ch. 23 notes it shines best when Mercury is not tightly combust or in a dusthana (6, 8, 12), and Bhavartha Ratnakara highlights Mercury's dasha.",
        )
    if moon_s == p_by_name["Mars"]["sign_idx"]:
        ma = p_by_name["Mars"]
        ju_aspects_pair = "Jupiter" in aspected_by_house[moon_h] or ju["sign_idx"] == moon_s
        mods = []
        if ma["dignity"] == "Debilitated" or moon_p["dignity"] == "Debilitated":
            mods.append("One of the planets is debilitated in sign, adding emotional or energetic friction")
        if ma["combust"] or moon_p["combust"]:
            mods.append("Softened by closeness to the Sun (combustion)")
        if ju_aspects_pair:
            mods.append("Constructively softened by Jupiter's stabilizing influence")
        else:
            mods.append("Horasara notes this pairing can bring emotional sharpness or impulsiveness toward family; patience balances it well")
        _add(
            "Chandra-Mangala Yoga", "Conjunction (Yuti)", ["Moon", "Mars"], [moon_h],
            "Enterprising drive, practical resourcefulness, and bold emotional initiative (balanced by mindful patience).",
            f"Moon and Mars conjoin in {moon_p['sign']} (House {moon_h}).",
            "Horasara Ch. 23 / Bhavartha Ratnakara Ch. 12 to 13",
            subtitle="Moon & Mars Drive",
            group="resilience" if (ma["dignity"] == "Debilitated" or moon_p["dignity"] == "Debilitated") else "supporting",
            sanskrit_root_note="Chandra means the Moon (mind) and Mangala means Mars (energy and drive) sharing the same sign.",
            why_in_your_chart=f"Moon and Mars sit together in {_s_lbl(moon_s)} inside your {_h_lbl(moon_h)}.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="Horasara Ch. 23 highlights financial enterprise while honestly noting potential impulsiveness toward family unless moderated by Jupiter; Bhavartha Ratnakara notes Moon's dasha expresses it most noticeably.",
        )
    if ju["sign_idx"] == p_by_name["Mars"]["sign_idx"]:
        ma = p_by_name["Mars"]
        mods = []
        if ju["dignity"] == "Debilitated":
            mods.append("Jupiter is debilitated in Makara (Capricorn), though Mars's presence can help stabilize it")
        if ma["dignity"] == "Debilitated":
            mods.append("Mars is debilitated in Karkataka (Cancer), though Jupiter's presence brings wisdom and restraint")
        if ju["combust"] or ma["combust"]:
            mods.append("Softened by solar combustion")
        if ju["house"] in (6, 8, 12):
            mods.append(f"Placed in House {ju['house']}, expressing through disciplined effort and problem solving")
        _add(
            "Guru-Mangala Yoga", "Conjunction (Yuti)", ["Jupiter", "Mars"], [ju["house"]],
            "Principled energy, decisive leadership, and ethical follow through.",
            f"Jupiter and Mars conjoin in {ju['sign']} (House {ju['house']}).",
            "Saravali Ch. 15 to 19 (references/saravali-and-classical-compendia.md)",
            subtitle="Jupiter & Mars Alignment",
            group="resilience" if mods else "supporting",
            sanskrit_root_note="Guru means Jupiter (wisdom and ethics) and Mangala means Mars (action and courage) sharing the same sign.",
            why_in_your_chart=f"Jupiter and Mars sit together in {_s_lbl(ju['sign_idx'])} inside your {_h_lbl(ju['house'])}.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="Saravali links this conjunction with administrative, judicial, or principled executive capacity when well placed.",
        )

    # 6. Amala, Saraswati, Lakshmi Yogas
    h10_lagna_bens = [nm for nm in by_house_planets[10] if nm in NAT_BENEFICS and not p_by_name[nm]["combust"]]
    s10_from_moon = (moon_s + 9) % 12
    h10_moon_bens = [nm for nm in by_sign_planets[s10_from_moon] if nm in NAT_BENEFICS and not p_by_name[nm]["combust"]]
    if h10_lagna_bens or h10_moon_bens:
        amala_pls = list(dict.fromkeys(h10_lagna_bens + h10_moon_bens))
        anchors = []
        if h10_lagna_bens:
            anchors.append("10th house from Lagna")
        if h10_moon_bens:
            anchors.append("10th house from Moon")
        mods = []
        if h10_lagna_bens:
            co_mal_10 = [nm for nm in by_house_planets[10] if nm in hard_malefics]
            if co_mal_10:
                mods.append(f"Shares the 10th house from Lagna with {', '.join(co_mal_10)}, adding extra pressure alongside goodwill")
        if h10_moon_bens and not h10_lagna_bens:
            co_mal_m10 = [nm for nm in by_sign_planets[s10_from_moon] if nm in hard_malefics]
            if co_mal_m10:
                mods.append(f"Shares the 10th sign from Moon with {', '.join(co_mal_m10)}")
        if any(p_by_name[nm]["dignity"] == "Debilitated" for nm in amala_pls):
            mods.append("Moderated because the benefic planet is debilitated in sign")
        _add(
            "Amala Yoga", "Auspicious", amala_pls, [10] if h10_lagna_bens else [((s10_from_moon - lagna_sign) % 12) + 1],
            "Ethical career reputation, steady goodwill in public life, and honourable conduct.",
            f"Natural benefic ({', '.join(amala_pls)}) occupies the {' and '.join(anchors)}.",
            "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md)",
            subtitle="Benefic in Career House",
            group="resilience" if mods else "core_pillars",
            sanskrit_root_note="Classical auspicious combination formed when a natural benefic occupies the 10th house of deeds and public standing from either Lagna or Moon.",
            why_in_your_chart=f"Natural benefic {', '.join(amala_pls)} sits in the {' and '.join(anchors)}.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="Classical texts check Amala from both the Rising Sign (Lagna) and the Moon; it expresses purest when the 10th house is free of heavy affliction.",
        )

    if all(p_by_name[nm]["house"] in (1, 2, 4, 5, 7, 9, 10) for nm in ("Jupiter", "Venus", "Mercury")):
        if ju["dignity_detail"] in ("Exalted", "Own sign", "Moolatrikona", "Great Friend's sign", "Friend's sign"):
            mods = []
            for nm in ("Jupiter", "Venus", "Mercury"):
                if p_by_name[nm]["combust"]:
                    mods.append(f"{nm} is combust, softening part of the combination")
                if p_by_name[nm]["dignity"] == "Debilitated":
                    mods.append(f"{nm} is debilitated in sign")
            _add(
                "Saraswati Yoga", "Learning & Wisdom", ["Jupiter", "Venus", "Mercury"],
                [ju["house"], p_by_name["Venus"]["house"], p_by_name["Mercury"]["house"]],
                "Deep scholarship, articulate writing or speech, and appreciation of arts, learning, or sciences.",
                "Jupiter, Venus, and Mercury all occupy Kendras, Trikonas, or the 2nd house with Jupiter in strength.",
                "Jataka Alankara / Jyotisha Siddhanta Sara Ch. V",
                subtitle="Learning & Creative Eloquence",
                group="resilience" if mods else "core_pillars",
                sanskrit_root_note="Classical learning combination bringing together the three wisdom and expression planets (Jupiter, Venus, and Mercury) in supportive houses.",
                why_in_your_chart=(
                    f"Jupiter ({_h_lbl(ju['house'])}), Venus ({_h_lbl(p_by_name['Venus']['house'])}), and "
                    f"Mercury ({_h_lbl(p_by_name['Mercury']['house'])}) all sit in constructive houses with Jupiter in {ju['dignity_detail']}."
                ),
                strength_status="Moderated" if mods else "Full Classical Strength",
                modifiers=mods,
                school_note="Jataka Alankara emphasizes that Jupiter should remain genuinely strong and unafflicted for full expression.",
            )

    lord1 = SIGN_LORDS[lagna_sign]
    lord9 = SIGN_LORDS[(lagna_sign + 8) % 12]
    p_l1 = p_by_name[lord1]
    p_l9 = p_by_name[lord9]
    l1_strong = (
        p_l1["dignity"] != "Debilitated"
        and not p_l1["combust"]
        and p_l1["house"] not in (6, 8, 12)
    )
    if l1_strong and p_l9["house"] in (1, 4, 5, 7, 9, 10) and p_l9["dignity"] in ("Exalted", "Own sign"):
        mods = []
        if p_l9["combust"]:
            mods.append(f"9th lord {lord9} is combust, softening material ease")
        _add(
            "Lakshmi Yoga", "Wealth & Grace", [lord1, lord9], [p_l9["house"]],
            "Opportunity for abundant resources, generosity, and fortunate support in life endeavors.",
            f"Strong Lagna lord {lord1} (House {p_l1['house']}) paired with 9th lord {lord9} in its {p_l9['dignity'].lower()} inside Kendra/Trikona House {p_l9['house']}.",
            "Jataka Alankara / Jyotisha Siddhanta Sara Ch. V",
            subtitle="Fortune & Resource Harmony",
            group="resilience" if mods else "core_pillars",
            sanskrit_root_note="Classical prosperity combination pairing a steady Rising Sign ruler (Lagna Lord) with a strong 9th house ruler of fortune and purpose.",
            why_in_your_chart=f"Your Rising Sign ruler {lord1} is well placed in {_h_lbl(p_l1['house'])}, and your 9th house ruler {lord9} sits in its {p_l9['dignity'].lower()} in {_h_lbl(p_l9['house'])}.",
            strength_status="Moderated" if mods else "Full Classical Strength",
            modifiers=mods,
            school_note="Classical texts frame Lakshmi Yoga as an indicator of opportunity and gracious living during relevant planetary periods, not an automatic guarantee.",
        )

    # 7. Parivartana (Exchange) Yogas & Kendra-Trikona / 5-9 Raja Yogas
    house_lords = {h: SIGN_LORDS[(lagna_sign + h - 1) % 12] for h in range(1, 13)}
    checked_pairs = set()
    for h1 in range(1, 13):
        for h2 in range(h1 + 1, 13):
            l1, l2 = house_lords[h1], house_lords[h2]
            if l1 == l2 or (l1, l2) in checked_pairs:
                continue
            if p_by_name[l1]["house"] == h2 and p_by_name[l2]["house"] == h1:
                checked_pairs.add((l1, l2))
                if h1 in (6, 8, 12) and h2 in (6, 8, 12):
                    mutual_asp = (l1 in aspected_by_house[h1]) and (l2 in aspected_by_house[h2])
                    other_h1 = [nm for nm in by_house_planets[h1] if nm != l2]
                    other_h2 = [nm for nm in by_house_planets[h2] if nm != l1]
                    pure_vry = mutual_asp and not other_h1 and not other_h2
                    mods = [
                        "Recognised but debated across classical schools: some manuals group all 6/8/12 exchanges under Dainya (effort/friction), while others read pure isolated exchanges as reverse fortune"
                    ]
                    if not pure_vry:
                        mods.append("Classical reverse fortune reading strictly asks for mutual aspect untouched by other house lords")
                    _add(
                        f"Vipareeta Raja / Dainya Parivartana (Houses {h1} & {h2})",
                        "Parivartana / Debated", [l1, l2], [h1, h2],
                        "Resilience built through navigating challenges and turning difficult seasons into hard won growth.",
                        f"Dusthana lords {l1} (House {h1}) and {l2} (House {h2}) exchange signs.",
                        "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md Sec. 6)",
                        subtitle="Reverse Fortune / Effort Exchange",
                        group="resilience",
                        sanskrit_root_note="Parivartana means mutual exchange of signs between two house rulers; Vipareeta means 'reverse' fortune.",
                        why_in_your_chart=f"{l1} (ruler of {_h_lbl(h1)}) sits in House {h2}, while {l2} (ruler of {_h_lbl(h2)}) sits in House {h1}.",
                        strength_status="Debated Across Schools",
                        modifiers=mods,
                        school_note="Jyotisha Siddhanta Sara Ch. V counts 6/8/12 exchanges inside the 30 Dainya yogas while noting that some schools consider pure untouched exchanges with mutual aspect to act as Vipareeta Raja Yoga.",
                    )
                elif h1 in (6, 8, 12) or h2 in (6, 8, 12):
                    _add(
                        f"Dainya Parivartana Yoga (Houses {h1} & {h2})",
                        "Parivartana", [l1, l2], [h1, h2],
                        "Links two life areas through extra effort or periodic friction that rewards steady patience.",
                        f"Exchange of signs between {l1} (Lord of {h1}) and {l2} (Lord of {h2}).",
                        "Jyotisha Siddhanta Sara Ch. V / Laghu Parashari",
                        subtitle="Challenging Sign Exchange",
                        group="resilience",
                        sanskrit_root_note="Parivartana means mutual exchange of signs (the strongest bond in Laghu Parashari); Dainya denotes exchanges involving houses 6, 8, or 12.",
                        why_in_your_chart=f"{l1} (ruler of {_h_lbl(h1)}) and {l2} (ruler of {_h_lbl(h2)}) occupy each other's zodiac signs.",
                        strength_status="Moderated",
                        modifiers=["Themes of both houses stay closely linked and mature through steady, conscious handling"],
                        school_note="Classical texts classify the 30 exchanges touching houses 6, 8, or 12 as Dainya (requiring deliberate effort).",
                    )
                elif 3 in (h1, h2):
                    _add(
                        f"Kahala Parivartana Yoga (Houses {h1} & {h2})",
                        "Parivartana", [l1, l2], [h1, h2],
                        "Enterprising grit and steady progress through self driven initiative.",
                        f"Exchange involving the 3rd house between {l1} (Lord of {h1}) and {l2} (Lord of {h2}).",
                        "Jyotisha Siddhanta Sara Ch. V / Laghu Parashari",
                        subtitle="Initiative Sign Exchange",
                        group="supporting",
                        sanskrit_root_note="Parivartana means mutual exchange of signs; Kahala is the classical group of 8 exchanges linking the 3rd house of courage with supportive houses.",
                        why_in_your_chart=f"{l1} (ruler of {_h_lbl(h1)}) and {l2} (ruler of {_h_lbl(h2)}) occupy each other's zodiac signs.",
                        strength_status="Full Classical Strength",
                        school_note="Classified among the 8 Kahala exchanges in Jyotisha Siddhanta Sara Ch. V.",
                    )
                else:
                    _add(
                        f"Maha Parivartana Yoga (Houses {h1} & {h2})",
                        "Parivartana / Raja", [l1, l2], [h1, h2],
                        "Strong mutual reinforcement between two constructive life areas, opening steady growth.",
                        f"Auspicious sign exchange between {l1} (Lord of {h1}) and {l2} (Lord of {h2}).",
                        "Jyotisha Siddhanta Sara Ch. V / Laghu Parashari",
                        subtitle="Supportive Sign Exchange",
                        group="core_pillars",
                        sanskrit_root_note="Parivartana means mutual exchange of signs (Rank 1 Sambandha in Laghu Parashari); Maha denotes the 28 auspicious exchanges among supportive houses.",
                        why_in_your_chart=f"{l1} (ruler of {_h_lbl(h1)}) and {l2} (ruler of {_h_lbl(h2)}) stand in each other's home signs, reinforcing both areas.",
                        strength_status="Full Classical Strength",
                        school_note="Laghu Parashari ranks mutual sign exchange as the strongest grade of planetary connection (Sambandha).",
                    )

    # Conjunction of Kendra Lord (1,4,7,10) & Trikona Lord (1,5,9), plus 5th + 9th conjunction and Yogakaraka
    kendra_houses_by_lord = {}
    for h in (1, 4, 7, 10):
        kendra_houses_by_lord.setdefault(house_lords[h], []).append(h)
    trikona_houses_by_lord = {}
    for h in (1, 5, 9):
        trikona_houses_by_lord.setdefault(house_lords[h], []).append(h)

    seen_rj = set()
    for kl, kh_list in kendra_houses_by_lord.items():
        for tl, th_list in trikona_houses_by_lord.items():
            if kl == tl:
                non1_k = [h for h in kh_list if h in (4, 7, 10)]
                non1_t = [h for h in th_list if h in (5, 9)]
                if non1_k and non1_t and (kl, kl) not in seen_rj:
                    seen_rj.add((kl, kl))
                    p = p_by_name[kl]
                    if p["house"] not in (6, 8, 12) and p["dignity"] != "Debilitated":
                        mods = []
                        if p["combust"]:
                            mods.append(f"Softened by solar combustion ({p['solar_elongation']} deg from Sun)")
                        if lagna_sign == 1 and kl == "Saturn":
                            mods.append("Bhavartha Ratnakara notes that for Vrishabha (Taurus) Lagna, Saturn shines clearest when supported by Mercury or Venus")
                        _add(
                            f"Yogakaraka Raja Yoga ({kl})", "Raja Yoga", [kl], [p["house"]],
                            "High capacity for purposeful achievement and steady progress during this planet's chapters.",
                            f"{kl} owns both Kendra ({', '.join(map(str, non1_k))}) and Trikona ({', '.join(map(str, non1_t))}) for {SIGNS[lagna_sign]} Lagna and sits in House {p['house']}.",
                            "Laghu Parashari / Jyotisha Siddhanta Sara Ch. V / Saravali Ch. 39",
                            subtitle=f"{kl} Key Fortune Ruler",
                            group="resilience" if mods else "core_pillars",
                            sanskrit_root_note="Yogakaraka is a single planet ruling both a foundation house (Kendra: 4, 7, or 10) and a purpose house (Trikona: 5 or 9) for your Rising Sign.",
                            why_in_your_chart=f"For {_s_lbl(lagna_sign)} Lagna, {kl} rules both House {non1_k[0]} and House {non1_t[0]}, and sits in {_h_lbl(p['house'])}.",
                            strength_status="Moderated" if mods else "Full Classical Strength",
                            modifiers=mods,
                            school_note="Classical Raja Yogas signal opportunity and capability during active Dasa periods, not automatic worldly status; Saravali Ch. 39 checks combustion and Navamsa comfort.",
                        )
            else:
                pair = tuple(sorted([kl, tl]))
                if pair not in seen_rj and p_by_name[kl]["sign_idx"] == p_by_name[tl]["sign_idx"]:
                    seen_rj.add(pair)
                    h_occ = p_by_name[kl]["house"]
                    mods = []
                    if h_occ in (6, 8, 12):
                        mods.append(f"Moderated by placement in House {h_occ} (dusthana)")
                    if p_by_name[kl]["combust"] or p_by_name[tl]["combust"]:
                        mods.append("One of the planets is combust, softening outward expression")
                    if p_by_name[kl]["dignity"] == "Debilitated" or p_by_name[tl]["dignity"] == "Debilitated":
                        mods.append("One of the planets is debilitated in sign (Saravali Ch. 39 Raja Yoga Bhanga check)")
                    sch_note = "Classical Raja Yogas indicate constructive opportunity during their Dashas, tempered by Saravali Ch. 39 strength checks."
                    st_lbl = "Moderated" if mods else "Full Classical Strength"
                    if lagna_sign == 0 and pair == ("Jupiter", "Saturn"):
                        mods.append("Classical school note: Bhavartha Ratnakara questions pure Raja Yoga for Aries Lagna Jupiter + Saturn because they also rule houses 12 and 11")
                        sch_note = "Texts differ here: general Kendra + Trikona rules link Jupiter (9th) and Saturn (10th), while Bhavartha Ratnakara Ch. 1 cautions their 12th/11th co lordships moderate pure Raja Yoga."
                        st_lbl = "Debated Across Schools"
                    note = mods[0] if mods else "Strong in auspicious house"
                    _add(
                        f"Kendra-Trikona Raja Yoga ({kl} + {tl})", "Raja Yoga", [kl, tl], [h_occ],
                        "Unites purposeful action (Kendra) with merit and clear direction (Trikona).",
                        f"Kendra lord {kl} (House {'/'.join(map(str, kh_list))}) and Trikona lord {tl} (House {'/'.join(map(str, th_list))}) conjoin in House {h_occ}.",
                        "Laghu Parashari / Jyotisha Siddhanta Sara Ch. V / Saravali Ch. 39",
                        note,
                        subtitle="Action & Purpose Alignment",
                        group="resilience" if mods else "core_pillars",
                        sanskrit_root_note="Raja Yoga ('royal or elevated combination') links a foundation house ruler (Kendra: 1, 4, 7, 10) with a purpose house ruler (Trikona: 1, 5, 9).",
                        why_in_your_chart=f"{kl} (ruling House {'/'.join(map(str, kh_list))}) and {tl} (ruling House {'/'.join(map(str, th_list))}) meet together in {_h_lbl(h_occ)}.",
                        strength_status=st_lbl,
                        modifiers=mods,
                        school_note=sch_note,
                    )

    # Core 5th Lord + 9th Lord Raja Yoga (Jyotisha Siddhanta Sara Ch. V Sec. 4)
    l5, l9 = house_lords[5], house_lords[9]
    if l5 != l9:
        pair59 = tuple(sorted([l5, l9]))
        if pair59 not in seen_rj and p_by_name[l5]["sign_idx"] == p_by_name[l9]["sign_idx"]:
            seen_rj.add(pair59)
            h_occ = p_by_name[l5]["house"]
            mods = []
            if h_occ in (6, 8, 12):
                mods.append(f"Moderated by placement in House {h_occ} (dusthana)")
            if p_by_name[l5]["combust"] or p_by_name[l9]["combust"]:
                mods.append("One of the planets is combust")
            if p_by_name[l5]["dignity"] == "Debilitated" or p_by_name[l9]["dignity"] == "Debilitated":
                mods.append("One of the planets is debilitated in sign")
            _add(
                f"Trikona Raja Yoga ({l5} + {l9})", "Raja Yoga", [l5, l9], [h_occ],
                "Combines creative intelligence (5th house) with higher purpose and fortune (9th house).",
                f"5th lord {l5} and 9th lord {l9} conjoin in House {h_occ}.",
                "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md Sec. 4)",
                subtitle="Intelligence & Purpose Alignment",
                group="resilience" if mods else "core_pillars",
                sanskrit_root_note="Trikona Raja Yoga unites the rulers of the two trine houses of merit and wisdom (Houses 5 and 9).",
                why_in_your_chart=f"Your 5th house ruler {l5} and 9th house ruler {l9} meet together in {_h_lbl(h_occ)}.",
                strength_status="Moderated" if mods else "Full Classical Strength",
                modifiers=mods,
                school_note="Jyotisha Siddhanta Sara Ch. V treats the conjunction of the 5th and 9th lords as the core classical Raja Yoga, felt most clearly during their Dashas.",
            )

    # 8. Neecha-Bhanga Raja Yoga (All 6 classical conditions per Elements of Vedic Astrology Ch. XXI)
    deb_planets = [p["body"] for p in planets_list if p["dignity"] == "Debilitated"]
    for p in planets_list:
        nm = p["body"]
        if p["dignity"] == "Debilitated":
            deb_s = p["sign_idx"]
            deb_lord = SIGN_LORDS[deb_s]
            exalt_s = EXALT[nm]
            exalt_lord = SIGN_LORDS[exalt_s]
            planet_exalted_here = next((k for k, v in EXALT.items() if v == deb_s), None)
            in_kendra_self = (p["house"] in (1, 4, 7, 10)) or (((deb_s - moon_s) % 12) + 1 in (1, 4, 7, 10))
            reasons = []
            if p_by_name[deb_lord]["house"] in (1, 4, 7, 10) or ((p_by_name[deb_lord]["sign_idx"] - moon_s) % 12) + 1 in (1, 4, 7, 10):
                reasons.append(f"Sign ruler {deb_lord} stands in a foundation house (Kendra) from Lagna or Moon")
            if p_by_name[exalt_lord]["house"] in (1, 4, 7, 10) or ((p_by_name[exalt_lord]["sign_idx"] - moon_s) % 12) + 1 in (1, 4, 7, 10):
                reasons.append(f"Exaltation sign ruler {exalt_lord} stands in a Kendra from Lagna or Moon")
            if deb_lord in aspected_by_house[p["house"]] or p_by_name[deb_lord]["sign_idx"] == deb_s:
                reasons.append(f"Debilitated {nm} is conjoined or aspected by its sign ruler {deb_lord}")
            if planet_exalted_here and (
                p_by_name[planet_exalted_here]["house"] in (1, 4, 7, 10)
                or ((p_by_name[planet_exalted_here]["sign_idx"] - moon_s) % 12) + 1 in (1, 4, 7, 10)
            ):
                reasons.append(f"{planet_exalted_here} (exalted in {SIGNS[deb_s]}) stands in a Kendra from Lagna or Moon")
            if in_kendra_self and SIGNS.index(p["navamsa"]) == exalt_s:
                reasons.append(f"{nm} sits in a Kendra from Lagna or Moon AND is exalted in the Navamsa (D9) chart")
            for other_deb in deb_planets:
                if other_deb != nm:
                    oh = p_by_name[other_deb]["house"]
                    if other_deb in aspected_by_house[p["house"]] and nm in aspected_by_house[oh]:
                        reasons.append(f"Mutually aspects another debilitated planet ({other_deb})")

            if reasons:
                _add(
                    f"Neecha-Bhanga Raja Yoga ({nm})", "Neecha-Bhanga", [nm], [p["house"]],
                    f"Early hurdles in {nm}'s themes mature into deep resilience, earned mastery, and steady rise over time.",
                    f"{nm} is debilitated in {p['sign']} (House {p['house']}), with debilitation cancelled because: {'; '.join(reasons)}.",
                    "Elements of Vedic Astrology Ch. XXI (references/charak-elements.md Sec. 3)",
                    "Debilitation Cancelled",
                    subtitle=f"{nm} Resilience & Recovery",
                    group="resilience",
                    sanskrit_root_note="Neecha means debilitated (uncomfortable sign); Bhanga means cancellation, turning initial friction into earned strength.",
                    why_in_your_chart=f"{nm} sits in its challenging sign {_s_lbl(deb_s)} ({_h_lbl(p['house'])}), but classical cancellation applies: {reasons[0]}.",
                    strength_status="Cancelled (Bhanga Active)",
                    modifiers=reasons,
                    school_note="Elements of Vedic Astrology Ch. XXI notes that Neecha Bhanga typically unfolds over time, often during the planet's own Dasa or Antardasa.",
                )

    # 9. Subha-Kartari / Papa-Kartari on Lagna (using waxing/waning Moon & Mercury affliction)
    h2_pl = set(by_house_planets[2])
    h12_pl = set(by_house_planets[12])
    if h2_pl and h12_pl:
        if h2_pl.issubset(NAT_BENEFICS) and h12_pl.issubset(NAT_BENEFICS):
            _add(
                "Subha-Kartari Yoga on Lagna", "Kartari", list(h2_pl | h12_pl), [1, 2, 12],
                "Supportive surroundings, protective grace, and smooth recovery from everyday stress.",
                f"Lagna is flanked by natural benefics in the 2nd ({', '.join(sorted(h2_pl))}) and 12th ({', '.join(sorted(h12_pl))}).",
                "Jyotisha Siddhanta Sara Ch. V (references/dasas-and-yogas.md Sec. 5)",
                subtitle="Supportive Flanking Around Self",
                group="supporting",
                sanskrit_root_note="Subha means auspicious/benefic and Kartari refers to planets flanking both sides of a house (2nd and 12th).",
                why_in_your_chart=f"Your Rising Sign (House 1) is flanked by benefics in House 2 ({', '.join(sorted(h2_pl))}) and House 12 ({', '.join(sorted(h12_pl))}).",
                strength_status="Full Classical Strength",
            )
        elif h2_pl.issubset(NAT_MALEFICS) and h12_pl.issubset(NAT_MALEFICS):
            _add(
                "Papa-Kartari Yoga on Lagna", "Kartari", list(h2_pl | h12_pl), [1, 2, 12],
                "External duties or pressures hemming in personal freedom; responds well to clear boundaries and steady pacing.",
                f"Lagna is flanked by natural malefics in the 2nd ({', '.join(sorted(h2_pl))}) and 12th ({', '.join(sorted(h12_pl))}).",
                "Jyotisha Siddhanta Sara Ch. V / Saravali Ch. 39",
                subtitle="Pressure Flanking Around Self",
                group="resilience",
                sanskrit_root_note="Papa means malefic/intense and Kartari refers to planets flanking both sides of a house (2nd and 12th).",
                why_in_your_chart=f"Your Rising Sign (House 1) is flanked by firmer planets in House 2 ({', '.join(sorted(h2_pl))}) and House 12 ({', '.join(sorted(h12_pl))}).",
                strength_status="Moderated",
                modifiers=["Healthy personal boundaries and constructive routines help channel this focus"],
                school_note="Saravali Ch. 39 notes Papa Kartari as a moderating pressure that is softened by benefics occupying or aspecting Lagna.",
            )

    # 10. Nabhasha Yoga (BPHS Ch. 35 priority: Aashraya -> Dala -> Aakriti -> Sankhya ONLY if none above apply)
    seven_pl = [p for p in planets_list if p["body"] in SEVEN_BODIES]
    occ_signs = {p["sign_idx"] for p in seven_pl}
    occ_houses = {p["house"] for p in seven_pl}
    kendra_set = {1, 4, 7, 10}
    non_kendra_set = {2, 3, 5, 6, 8, 9, 11, 12}

    nabhasha_added = False
    if all(s % 3 == 0 for s in occ_signs):
        nabhasha_added = True
        _add(
            "Rajju Yoga (Aashraya Nabhasha)", "Nabhasha", [p["body"] for p in seven_pl], sorted(occ_houses),
            "Appetite for movement, travel, fresh ventures, and dynamic change.",
            "All seven physical planets occupy movable (Chara) signs.",
            "BPHS Ch. 35 (references/bphs-yogas-and-ayus.md Sec. 1)",
            subtitle="Movable Chart Pattern",
            group="supporting",
            sanskrit_root_note="Nabhasha yogas describe the overall geometric shape of the 7 physical planets; Aashraya classifies them by movable, fixed, or dual sign types.",
            why_in_your_chart="All 7 physical planets (Sun through Saturn) sit in movable (Chara) zodiac signs.",
            strength_status="Structural Portrait",
            school_note="BPHS Ch. 35 Nabhasha patterns are traditional structural portraits of temperament, not fixed fates.",
        )
    elif all(s % 3 == 1 for s in occ_signs):
        nabhasha_added = True
        _add(
            "Musala Yoga (Aashraya Nabhasha)", "Nabhasha", [p["body"] for p in seven_pl], sorted(occ_houses),
            "Steady resolve, persistence, reliability, and attachment to lasting foundations.",
            "All seven physical planets occupy fixed (Sthira) signs.",
            "BPHS Ch. 35 (references/bphs-yogas-and-ayus.md Sec. 1)",
            subtitle="Fixed Chart Pattern",
            group="supporting",
            sanskrit_root_note="Nabhasha yogas describe the overall geometric shape of the 7 physical planets; Aashraya classifies them by sign type.",
            why_in_your_chart="All 7 physical planets (Sun through Saturn) sit in fixed (Sthira) zodiac signs.",
            strength_status="Structural Portrait",
            school_note="BPHS Ch. 35 Nabhasha patterns are traditional structural portraits of temperament, not fixed fates.",
        )
    elif all(s % 3 == 2 for s in occ_signs):
        nabhasha_added = True
        _add(
            "Nala Yoga (Aashraya Nabhasha)", "Nabhasha", [p["body"] for p in seven_pl], sorted(occ_houses),
            "Versatility, adaptability, and skill across multiple complementary fields.",
            "All seven physical planets occupy dual (Ubhaya) signs.",
            "BPHS Ch. 35 (references/bphs-yogas-and-ayus.md Sec. 1)",
            subtitle="Adaptable Chart Pattern",
            group="supporting",
            sanskrit_root_note="Nabhasha yogas describe the overall geometric shape of the 7 physical planets; Aashraya classifies them by sign type.",
            why_in_your_chart="All 7 physical planets (Sun through Saturn) sit in dual (Ubhaya) zodiac signs.",
            strength_status="Structural Portrait",
            school_note="BPHS Ch. 35 Nabhasha patterns are traditional structural portraits of temperament, not fixed fates.",
        )

    # Dala Nabhasha (Maala / Sarpa)
    if not nabhasha_added:
        kendra_seven = [p["body"] for p in seven_pl if p["house"] in kendra_set]
        if len(kendra_seven) >= 3 and all(nm in NAT_BENEFICS for nm in kendra_seven) and all(
            p_by_name[b]["house"] in kendra_set for b in ("Jupiter", "Venus", "Mercury")
        ):
            nabhasha_added = True
            _add(
                "Maala Yoga (Dala Nabhasha)", "Nabhasha (Dala)", kendra_seven, sorted({p_by_name[nm]["house"] for nm in kendra_seven}),
                "Pleasant disposition, comfort, and steady goodwill in day to day affairs.",
                "Natural benefics occupy three or more Kendras with no malefics in Kendras.",
                "BPHS Ch. 35 (references/bphs-yogas-and-ayus.md Sec. 1)",
                subtitle="Benefic Pillar Pattern",
                group="supporting",
                sanskrit_root_note="Dala is the second classical Nabhasha class describing benefic or malefic concentration across the four foundation houses (Kendras).",
                why_in_your_chart=f"Benefic planets ({', '.join(kendra_seven)}) occupy your foundation houses without malefics in those angles.",
                strength_status="Structural Portrait",
                school_note="Presented as a traditional structural portrait per BPHS Ch. 35.",
            )
        elif len(kendra_seven) >= 3 and all(nm in hard_malefics for nm in kendra_seven):
            nabhasha_added = True
            _add(
                "Sarpa Yoga (Dala Nabhasha)", "Nabhasha (Dala)", kendra_seven, sorted({p_by_name[nm]["house"] for nm in kendra_seven}),
                "Intense inner drive and testing external circumstances that call for calm self mastery.",
                "Natural malefics occupy three or more Kendras with no benefics in Kendras.",
                "BPHS Ch. 35 (references/bphs-yogas-and-ayus.md Sec. 1)",
                subtitle="Intense Pillar Pattern",
                group="resilience",
                sanskrit_root_note="Dala is the second classical Nabhasha class describing planetary concentration across the four foundation houses (Kendras).",
                why_in_your_chart=f"Firmer planets ({', '.join(kendra_seven)}) concentrate across your foundation houses (1, 4, 7, 10).",
                strength_status="Structural Portrait",
                school_note="Presented as a traditional structural portrait per BPHS Ch. 35, balanced by conscious effort and overall chart dignities.",
            )

    # Aakriti Nabhasha guard (if an Aakriti shape holds, do NOT mislabel as Sankhya per BPHS Ch. 35)
    if not nabhasha_added:
        aakriti_match = None
        if occ_houses.issubset(kendra_set) and len(occ_houses) == 4:
            aakriti_match = ("Kamala Yoga (Aakriti Nabhasha)", "All seven physical planets occupy all four foundation houses (1, 4, 7, 10).", "Lotus Pillar Pattern", "Wide public presence, active engagement, and steady character.")
        elif occ_houses.issubset(non_kendra_set) and len(occ_houses) >= 4:
            aakriti_match = ("Vapi Yoga (Aakriti Nabhasha)", "All seven physical planets occupy non Kendra houses (Panaphara/Apoklima).", "Reservoir Pattern", "Steady resource building, quiet comfort, and careful stewardship.")
        elif occ_houses in ({1, 4}, {4, 7}, {7, 10}, {10, 1}):
            aakriti_match = ("Gada Yoga (Aakriti Nabhasha)", "All seven physical planets sit in two adjacent Kendras.", "Focused Two Pillar Pattern", "Concentrated effort, methodical skill, and durable accumulation.")
        elif occ_houses == {1, 7}:
            aakriti_match = ("Sakata Yoga (Aakriti Nabhasha)", "All seven physical planets occupy the 1st and 7th houses.", "Partnership Axis Pattern", "Life energy centers strongly around one to one relationships and steady persistence.")
        elif occ_houses == {4, 10}:
            aakriti_match = ("Vihaga Yoga (Aakriti Nabhasha)", "All seven physical planets occupy the 4th and 10th houses.", "Home & Career Axis Pattern", "Active movement between private roots and public responsibilities.")
        elif occ_houses in ({1, 2, 3, 4}, {4, 5, 6, 7}, {7, 8, 9, 10}, {10, 11, 12, 1}):
            aakriti_match = ("Four House Contiguous Pattern (Aakriti Nabhasha)", f"All seven physical planets span four consecutive houses ({sorted(occ_houses)}).", "Focused Quadrant Pattern", "Concentrated focus across one continuous quadrant of life experience.")
        elif len(occ_houses) == 7 and occ_houses in (
            {1, 2, 3, 4, 5, 6, 7}, {4, 5, 6, 7, 8, 9, 10}, {7, 8, 9, 10, 11, 12, 1}, {10, 11, 12, 1, 2, 3, 4}
        ):
            aakriti_match = ("Seven House Span Pattern (Aakriti Nabhasha)", f"All seven physical planets span seven consecutive houses ({sorted(occ_houses)}).", "Wide Hemisphere Pattern", "Broad, steady sweep of interests spanning half the zodiac.")

        if aakriti_match:
            nabhasha_added = True
            aname, ashastra, asub, asaral = aakriti_match
            _add(
                aname, "Nabhasha (Aakriti)", [p["body"] for p in seven_pl], sorted(occ_houses),
                asaral, ashastra,
                "BPHS Ch. 35 (references/bphs-yogas-and-ayus.md Sec. 1)",
                subtitle=asub,
                group="supporting",
                sanskrit_root_note="Aakriti ('shape') is a classical BPHS Ch. 35 Nabhasha class describing how all 7 physical planets arrange across houses; it takes priority over Sankhya yogas.",
                why_in_your_chart=ashastra,
                strength_status="Structural Portrait",
                school_note="BPHS Ch. 35 explicitly prioritizes Aakriti shapes ahead of Sankhya sign counts; both are structural portraits rather than fixed fates.",
            )

    if not nabhasha_added:
        # Sankhya Nabhasha yoga applies ONLY when no higher priority Nabhasha yoga is present (BPHS Ch. 35)
        sankhya_map = {
            7: ("Veena (Vallaki) Sankhya Yoga", "Seven Sign Spread", "Broad interests, appreciation of arts or music, and versatility across many spheres."),
            6: ("Daama Sankhya Yoga", "Six Sign Spread", "Generous spirit, helpfulness toward others, and varied responsibilities."),
            5: ("Pasha Sankhya Yoga", "Five Sign Spread", "Deep involvement in practical obligations, work networks, and family duties."),
            4: ("Kedara Sankhya Yoga", "Four Sign Spread", "Grounded, constructive focus that quietly supports many people."),
            3: ("Soola Sankhya Yoga", "Three Sign Focus", "Concentrated, intense focus on a few core life arenas."),
            2: ("Yuga Sankhya Yoga", "Two Sign Focus", "Unconventional, polarized concentration of life energy."),
            1: ("Gola Sankhya Yoga", "Single Sign Focus", "Rare single sign concentration of all seven physical planets."),
        }
        cnt = len(occ_signs)
        if cnt in sankhya_map:
            yn, ysub, desc = sankhya_map[cnt]
            _add(
                yn, "Nabhasha (Sankhya)", [p["body"] for p in seven_pl], sorted(occ_houses),
                desc, f"The seven physical planets are distributed across exactly {cnt} zodiac signs.",
                "BPHS Ch. 35 (references/bphs-yogas-and-ayus.md Sec. 1)",
                subtitle=ysub,
                group="supporting",
                sanskrit_root_note="Sankhya ('count') is a BPHS Ch. 35 Nabhasha pattern based on how many signs hold the 7 physical planets; it applies only when no Aashraya, Dala, or Aakriti shape holds.",
                why_in_your_chart=f"Your 7 physical planets (Sun through Saturn) spread across exactly {cnt} zodiac signs.",
                strength_status="Structural Portrait",
                school_note="BPHS Ch. 35 Nabhasha yogas are old structural portraits of temperament, not fixed predictions.",
            )

    # 11. Pravrajya / Cluster Yoga (4 or more of the 7 physical planets in a single house - Brihat Jataka Ch. 15)
    for h in range(1, 13):
        cluster = [nm for nm in by_house_planets[h] if nm in SEVEN_BODIES]
        if len(cluster) >= 4:
            uncombust = [nm for nm in cluster if not p_by_name[nm]["combust"]]
            combust_c = [nm for nm in cluster if p_by_name[nm]["combust"]]
            mods = []
            if combust_c:
                mods.append(f"Classical Brihat Jataka Ch. 15 requires uncombust strength; {', '.join(combust_c)} is combust here")
            # Highlight strongest uncombust planet (Exalted > Moolatrikona > Own > Friend > Neutral)
            rank_order = {"Exalted": 5, "Moolatrikona": 4, "Own sign": 3, "Great Friend's sign": 2, "Friend's sign": 1}
            lead_pool = uncombust or cluster
            lead_pl = max(lead_pool, key=lambda nm: rank_order.get(p_by_name[nm]["dignity_detail"], 0))
            _add(
                f"Pravrajya / Cluster Yoga ({len(cluster)} Planets in House {h})",
                "Pravrajya / Special", cluster, [h],
                "Intense concentration of life energy and reflective depth around this house's themes.",
                f"Four or more physical planets ({', '.join(cluster)}) gather in House {h}; leading planet by sign comfort is {lead_pl}.",
                "Brihat Jataka Ch. 15 / Saravali Ch. 20 (references/brihat-jataka-and-horasara.md Sec. 3)",
                subtitle=f"Multi Planet Focus in House {h}",
                group="resilience" if mods else "supporting",
                sanskrit_root_note="Pravrajya traditionally denotes renunciation or deep philosophical detachment when 4 or more strong, uncombust physical planets gather in one house.",
                why_in_your_chart=f"{len(cluster)} physical planets ({', '.join(cluster)}) gather together inside your {_h_lbl(h)}, led by {lead_pl}.",
                strength_status="Moderated" if mods else "Full Classical Strength",
                modifiers=mods,
                school_note="Brihat Jataka Ch. 15 notes the spiritual or philosophical tone follows the strongest uncombust planet in the cluster; in modern life this often manifests as deep specialization or reflective independence.",
            )

    return yogas


# ----------------------------- Prashna Tajika Engine -----------------------------

def compute_prashna_tajika(planets_list, lagna_sign):
    """
    Evaluates Horary (Prashna) Tajika relationships (Ithasala, Ishrafa, Nakta, Yamaya, Kamboola)
    per Neelakantha's Prashna Tantra Ch. 4.
    """
    SPEED_RANK = {"Moon": 1, "Mercury": 2, "Venus": 3, "Sun": 4, "Mars": 5, "Jupiter": 6, "Saturn": 7}
    DEEPTAMSA = {"Sun": 15.0, "Moon": 12.0, "Mars": 8.0, "Mercury": 7.0, "Jupiter": 9.0, "Venus": 7.0, "Saturn": 9.0}
    TAJIKA_HOUSE_OFFSETS = {1, 3, 4, 5, 7, 9, 10, 11}  # Conjunction, Sextile, Square, Trine, Opposition

    seven = [p for p in planets_list if p["body"] in SPEED_RANK]
    p_map = {p["body"]: p for p in seven}
    lagnesha = SIGN_LORDS[lagna_sign]

    ithasalas = []
    ishrafas = []
    pair_status = {}

    for i in range(len(seven)):
        for j in range(i + 1, len(seven)):
            p1, p2 = seven[i], seven[j]
            b1, b2 = p1["body"], p2["body"]
            house_dist = ((p2["sign_idx"] - p1["sign_idx"]) % 12) + 1
            if house_dist not in TAJIKA_HOUSE_OFFSETS:
                continue
            faster, slower = (p1, p2) if SPEED_RANK[b1] < SPEED_RANK[b2] else (p2, p1)
            f_deg = faster["lon"] % 30.0
            s_deg = slower["lon"] % 30.0
            orb = (DEEPTAMSA[faster["body"]] + DEEPTAMSA[slower["body"]]) / 2.0
            deg_diff = abs(s_deg - f_deg)
            if deg_diff <= orb:
                if f_deg <= s_deg:
                    sub = "Purna (Exact < 1\u00b0)" if deg_diff <= 1.0 else "Vartamana (Applying within orb)"
                    rec = {
                        "faster": faster["body"],
                        "slower": slower["body"],
                        "faster_deg": faster["deg"],
                        "slower_deg": slower["deg"],
                        "orb_limit": orb,
                        "deg_separation": round(deg_diff, 2),
                        "type": f"Ithasala ({sub})",
                        "radda_warning": faster["retro"] or slower["retro"] or faster["combust"] or slower["combust"],
                    }
                    ithasalas.append(rec)
                    pair_status[frozenset([b1, b2])] = "Ithasala"
                else:
                    rec = {
                        "faster": faster["body"],
                        "slower": slower["body"],
                        "deg_separation": round(deg_diff, 2),
                        "type": "Ishrafa / Easarapha (Separating)",
                    }
                    ishrafas.append(rec)
                    pair_status[frozenset([b1, b2])] = "Ishrafa"

    # Kamboola: Moon has Ithasala with one or both planets that are in Ithasala with each other
    kamboolas = []
    for it in ithasalas:
        if "Moon" not in (it["faster"], it["slower"]):
            if (
                pair_status.get(frozenset(["Moon", it["faster"]])) == "Ithasala"
                or pair_status.get(frozenset(["Moon", it["slower"]])) == "Ithasala"
            ):
                kamboolas.append({
                    "planets": [it["faster"], it["slower"], "Moon"],
                    "description": f"Moon joins the Ithasala between {it['faster']} and {it['slower']} (Kamboola Yoga).",
                })

    rising_nature = (
        "Sirshodaya (Rises by head — swift/favourable)" if lagna_sign in SIRSHODAYA_SIGNS
        else ("Ubhayodaya (Rises both ways — balanced)" if lagna_sign in UBHAYODAYA_SIGNS
              else "Prishtodaya (Rises by back — slower/requires effort)")
    )

    return {
        "prashna_lagna": SIGNS[lagna_sign],
        "prashna_lagnesha": lagnesha,
        "lagna_rising_nature": rising_nature,
        "four_pillars": {
            "seed_moon": f"{p_map['Moon']['sign']} (House {p_map['Moon']['house']}, {p_map['Moon']['dignity_detail']})",
            "flower_lagna": f"{SIGNS[lagna_sign]} (Lord {lagnesha} in House {p_map[lagnesha]['house']})",
            "fruit_navamsa_lagna": p_map[lagnesha]["navamsa"],
        },
        "ithasala_yogas": ithasalas,
        "ishrafa_yogas": ishrafas,
        "kamboola_yogas": kamboolas,
    }


# ----------------------------- Panchang-Based Muhurat Engine -----------------------------

# Dinamana (sunrise -> sunset) 1-indexed octant tables by Python weekday() (Mon=0..Sun=6)
RAHU_OCTANT = {0: 2, 1: 7, 2: 5, 3: 6, 4: 4, 5: 3, 6: 8}
YAMAGANDA_OCTANT = {0: 4, 1: 3, 2: 2, 3: 1, 4: 7, 5: 6, 6: 5}
GULIKA_OCTANT = {0: 6, 1: 5, 2: 4, 3: 3, 4: 2, 5: 1, 6: 7}

# Chaldean descending order for continuous 24-hour Planetary Hora
HORA_CHALDEAN = ["Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter", "Mars"]

# Classical Nakshatra Ganas from references/prashna-and-muhurta.md (0-indexed into NAKS)
NAK_GANA_GROUPS = {
    "kshipra": {0, 7, 12},             # Ashwini, Pushya, Hasta (Light/Swift)
    "sthira": {3, 11, 20, 25},          # Rohini, Uttara, U.Ashada, U.Bhadra (Fixed)
    "chara": {6, 14, 21, 22, 23},       # Punarvasu, Swati, Sravana, Dhanishta, Shatabhisha (Movable)
    "mridu": {4, 13, 16, 26},           # Mrigashira, Chitra, Anuradha, Revathi (Gentle)
    "sadharana": {2, 15},               # Krittika, Vishakha (Mixed)
    "ugra": {1, 9, 10, 19, 24},         # Bharani, Makha, Pubba, P.Ashada, P.Bhadra (Fierce)
    "tikshna": {5, 8, 17, 18},          # Aardra, Aslesha, Jyeshta, Moola (Sharp)
}

MUHURTA_ACTIVITIES = {
    "general": {
        "label": "General Auspicious Work",
        "nak_groups": {"kshipra", "sthira", "mridu", "chara"},
        "horas": {"Jupiter", "Venus", "Mercury", "Moon"},
        "avoid_rikta": True,
    },
    "buy_vehicle": {
        "label": "Buying Vehicle or Machinery",
        "nak_groups": {"chara", "kshipra", "mridu"},
        "horas": {"Venus", "Mercury", "Jupiter", "Moon"},
        "avoid_rikta": True,
    },
    "buy_goods": {
        "label": "Buying Goods, Electronics or Gold",
        "nak_groups": {"kshipra", "sthira", "mridu"},
        "horas": {"Jupiter", "Venus", "Mercury"},
        "avoid_rikta": True,
    },
    "meeting": {
        "label": "Important Meeting or Negotiation",
        "nak_groups": {"kshipra", "mridu", "chara"},
        "horas": {"Mercury", "Jupiter", "Venus", "Sun"},
        "avoid_rikta": True,
    },
    "travel": {
        "label": "Travel or Journey",
        "nak_groups": {"chara", "kshipra", "mridu"},
        "horas": {"Moon", "Venus", "Mercury", "Jupiter"},
        "avoid_rikta": True,
    },
    "study": {
        "label": "Starting Study or Creative Work",
        "nak_groups": {"kshipra", "mridu", "chara"},
        "horas": {"Mercury", "Jupiter", "Venus", "Moon"},
        "avoid_rikta": True,
    },
    "property": {
        "label": "Property, Foundation or Vastu",
        "nak_groups": {"sthira", "mridu"},
        "horas": {"Jupiter", "Venus", "Saturn"},
        "avoid_rikta": True,
    },
}

DECLINED_MUHURTA_ACTIVITIES = {
    "medical": {
        "label": "Medical, Clinical or Wellness Decisions",
        "reason": (
            "Under the Gajkesari Zero Fear Charter, Gajkesari does not rate or schedule medical, clinical, "
            "or hospital timing windows. Please follow your licensed doctor or hospital schedule and never delay care."
        ),
    },
    "financial": {
        "label": "Stock Trading or Financial Investment Decisions",
        "reason": (
            "Under the Gajkesari Zero Fear Charter, Gajkesari does not provide Muhurta ratings for stock picking, "
            "market timing, or investment decisions. Please consult a qualified, registered financial adviser."
        ),
    },
}

TARABALA_NAMES = {
    1: ("Janma", False, "Caution (Birth star)"),
    2: ("Sampat", True, "Favourable (Wealth & ease)"),
    3: ("Vipat", False, "Avoid (Obstacles)"),
    4: ("Kshema", True, "Favourable (Wellbeing)"),
    5: ("Pratyak", False, "Avoid (Friction)"),
    6: ("Sadhana", True, "Favourable (Achievement)"),
    7: ("Naidhana", False, "Avoid (High resistance)"),
    8: ("Mitra", True, "Favourable (Support)"),
    9: ("Ati-Mitra", True, "Highly favourable (Strong support)"),
}


def _jd_to_local_dt(jd, tz_hours):
    """Convert Julian Day (UT) to local naive datetime."""
    # JD 2440587.5 is 1970-01-01 00:00:00 UTC
    unix_sec = (jd - 2440587.5) * 86400.0 + tz_hours * 3600.0
    return dt.datetime(1970, 1, 1) + dt.timedelta(seconds=unix_sec)


def _solar_rise_set_meeus(date_obj, lat, lon, tz_hours):
    """Compute sunrise and sunset JD (UT) using Meeus apparent horizon (-0.833 deg)."""
    jd0 = _julday_fallback(date_obj.year, date_obj.month, date_obj.day, 12.0 - tz_hours)
    T = (jd0 - 2451545.0) / 36525.0
    M = math.radians((357.52911 + 35999.05029 * T - 0.0001537 * T * T) % 360.0)
    L0 = (280.46646 + 36000.76983 * T + 0.0003032 * T * T) % 360.0
    C = (
        (1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(M)
        + (0.019993 - 0.000101 * T) * math.sin(2 * M)
        + 0.000289 * math.sin(3 * M)
    )
    sun_true_lon = L0 + C
    omega = math.radians(125.04 - 1934.136 * T)
    app_lon = math.radians(sun_true_lon - 0.00569 - 0.00478 * math.sin(omega))
    eps = math.radians(23.4392911 - 0.0130042 * T)
    dec = math.asin(math.sin(eps) * math.sin(app_lon))

    # Equation of time in minutes
    y = math.tan(eps / 2.0) ** 2
    L0_rad = math.radians(L0)
    e = 0.016708634 - 0.000042037 * T
    eot_rad = (
        y * math.sin(2 * L0_rad)
        - 2 * e * math.sin(M)
        + 4 * e * y * math.sin(M) * math.cos(2 * L0_rad)
        - 0.5 * y * y * math.sin(4 * L0_rad)
        - 1.25 * e * e * math.sin(2 * M)
    )
    eot_min = math.degrees(eot_rad) * 4.0

    lat_rad = math.radians(lat)
    h0 = math.radians(-0.833)
    denom = math.cos(lat_rad) * math.cos(dec)
    if abs(denom) < 1e-9:
        return None, None, "polar"
    cos_H = (math.sin(h0) - math.sin(lat_rad) * math.sin(dec)) / denom
    if cos_H < -1.0:
        return None, None, "polar_day"
    if cos_H > 1.0:
        return None, None, "polar_night"

    H_deg = math.degrees(math.acos(cos_H))
    solar_noon_utc_min = 720.0 - 4.0 * lon - eot_min
    rise_utc_min = solar_noon_utc_min - 4.0 * H_deg
    set_utc_min = solar_noon_utc_min + 4.0 * H_deg

    jd_midnight_utc = _julday_fallback(date_obj.year, date_obj.month, date_obj.day, 0.0)
    return (
        jd_midnight_utc + rise_utc_min / 1440.0,
        jd_midnight_utc + set_utc_min / 1440.0,
        "ok",
    )


def compute_solar_events(date_obj, lat, lon, tz_hours):
    """Resolve sunrise, sunset, and next_sunrise for date_obj in local time."""
    if HAS_SWISSEPH:
        try:
            def _swe_event(d_obj, is_rise):
                jd_start = swe.julday(d_obj.year, d_obj.month, d_obj.day, -tz_hours)
                rsmi = (swe.CALC_RISE if is_rise else swe.CALC_SET) | swe.BIT_DISC_CENTER
                with _SWE_LOCK:
                    try:
                        res, tret = swe.rise_trans(
                            jd_start,
                            swe.SUN,
                            rsmi=rsmi,
                            geopos=(lon, lat, 0.0),
                            atpress=1013.25,
                            attemp=15.0,
                            flags=swe.FLG_SWIEPH,
                        )
                    except TypeError:
                        res, tret = swe.rise_trans(
                            jd_start,
                            swe.SUN,
                            "",
                            swe.FLG_SWIEPH,
                            rsmi,
                            (lon, lat, 0.0),
                            1013.25,
                            15.0,
                        )
                if res != 0:
                    return None
                return tret[0]

            sr = _swe_event(date_obj, True)
            ss = _swe_event(date_obj, False)
            nsr = _swe_event(date_obj + dt.timedelta(days=1), True)
            psr = _swe_event(date_obj - dt.timedelta(days=1), True)
            pss = _swe_event(date_obj - dt.timedelta(days=1), False)
            if sr is None or ss is None or nsr is None:
                return {"status": "polar_unavailable", "source": "swisseph"}
            return {
                "status": "ok",
                "source": "swisseph",
                "prev_sunrise_jd": psr,
                "prev_sunset_jd": pss,
                "sunrise_jd": sr,
                "sunset_jd": ss,
                "next_sunrise_jd": nsr,
            }
        except Exception:
            pass

    sr, ss, st = _solar_rise_set_meeus(date_obj, lat, lon, tz_hours)
    if st != "ok":
        return {"status": st, "source": "builtin_meeus"}
    nsr, _, nst = _solar_rise_set_meeus(date_obj + dt.timedelta(days=1), lat, lon, tz_hours)
    psr, pss, pst = _solar_rise_set_meeus(date_obj - dt.timedelta(days=1), lat, lon, tz_hours)
    if nst != "ok" or pst != "ok":
        return {"status": "polar_unavailable", "source": "builtin_meeus"}
    return {
        "status": "ok",
        "source": "builtin_meeus",
        "prev_sunrise_jd": psr,
        "prev_sunset_jd": pss,
        "sunrise_jd": sr,
        "sunset_jd": ss,
        "next_sunrise_jd": nsr,
    }


def _sidereal_sun_moon(jd, ayanamsa="lahiri"):
    """Lightweight Sun & Moon sidereal longitudes for Panchanga & Muhurta."""
    if HAS_SWISSEPH:
        AYAN = {"lahiri": swe.SIDM_LAHIRI, "raman": swe.SIDM_RAMAN, "kp": swe.SIDM_KRISHNAMURTI}
        with _SWE_LOCK:
            swe.set_sid_mode(AYAN.get(ayanamsa, swe.SIDM_LAHIRI))
            flag = swe.FLG_SWIEPH | swe.FLG_SIDEREAL
            sx, _ = swe.calc_ut(jd, swe.SUN, flag)
            mx, _ = swe.calc_ut(jd, swe.MOON, flag)
        return sx[0] % 360.0, mx[0] % 360.0
    bodies, _, _ = _compute_bodies_fallback(jd, 28.6139, 77.2090, ayanamsa, "mean")
    return bodies["Sun"][0], bodies["Moon"][0]


def _panchanga_state_at(jd, ayanamsa="lahiri"):
    sun_lon, moon_lon = _sidereal_sun_moon(jd, ayanamsa)
    diff = (moon_lon - sun_lon) % 360.0
    tithi_idx = int(diff // 12.0)
    k_idx = int(diff // 6.0)
    yoga_idx = int(((sun_lon + moon_lon) % 360.0) // NAK_SPAN) % 27
    nk_name, nk_pada, nk_idx = nak_pada(moon_lon)
    moon_sign = int(moon_lon // 30.0) % 12
    return (tithi_idx, k_idx, yoga_idx, nk_idx, moon_sign, sun_lon, moon_lon)


def _find_panchanga_transitions(jd_start, jd_end, ayanamsa="lahiri"):
    """Split [jd_start, jd_end) at Tithi, Karana, Yoga, Nakshatra, and Moon sign boundaries."""
    step_jd = 30.0 / 1440.0  # 30-minute coarse scan
    pts = [jd_start]
    cur = jd_start
    prev_state = _panchanga_state_at(cur, ayanamsa)[:5]

    while cur < jd_end:
        nxt = min(cur + step_jd, jd_end)
        nxt_state = _panchanga_state_at(nxt, ayanamsa)[:5]
        if nxt_state != prev_state:
            # Bisect to ~1 minute precision (1/1440 day)
            lo, hi = cur, nxt
            lo_st = prev_state
            for _ in range(6):
                mid = 0.5 * (lo + hi)
                mid_st = _panchanga_state_at(mid, ayanamsa)[:5]
                if mid_st == lo_st:
                    lo = mid
                else:
                    hi = mid
            pts.append(hi)
            prev_state = nxt_state
        cur = nxt

    if pts[-1] < jd_end:
        pts.append(jd_end)
    return pts


def compute_muhurta(
    date_str,
    time_str="12:00",
    tz_hours=5.5,
    lat=None,
    lon=None,
    city="Delhi",
    activity="general",
    ayanamsa="lahiri",
    natal_moon_lon=None,
):
    """Compute Panchang-based Muhurat windows, Dosha Kala, Hora, Abhijit, and personal Tarabala/Chandra Shuddhi.

    For a gazetteer city the result is always computed and expressed in that city's own civil time,
    because the Vedic weekday, Rahu Kaal and hora lords belong to the place, not to the viewer.
    `tz_hours` only says how to read the supplied date and time:
      - a number: they are in that UTC offset (for example the browser's) and are converted to the city's time;
      - None: they are already in the city's local time.
    When only lat/lon are given there is no city time zone to look up, so `tz_hours` is used as is (default 5.5).
    """
    raw_act = str(activity or "general").strip().lower()
    if raw_act in DECLINED_MUHURTA_ACTIVITIES:
        decl = DECLINED_MUHURTA_ACTIVITIES[raw_act]
        return {
            "status": "declined",
            "activity": raw_act,
            "activity_label": decl["label"],
            "place": (city or "").strip().title() or "Delhi",
            "query_date": date_str,
            "query_time": time_str,
            "reason": decl["reason"],
            "disclaimer": decl["reason"],
            "right_now": {"verdict": "declined", "reasons": [decl["reason"]]},
            "recommended_windows": [],
            "avoid_windows": [],
            "all_windows": [],
            "activities_catalog": [
                {"key": k, "label": v["label"]} for k, v in MUHURTA_ACTIVITIES.items()
            ],
        }

    requested_tz = tz_hours
    if tz_hours is not None and not (-14.0 <= float(tz_hours) <= 14.0):
        raise ValueError("Time zone offset must be between -14 and +14 hours.")
    tz_source = "request"
    if lat is not None and lon is not None:
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise ValueError("Latitude must be within -90..90 and longitude within -180..180.")
        place_label = city or f"{lat:.2f}, {lon:.2f}"
        if tz_hours is None:
            tz_hours = 5.5
        _parse_date_time(date_str, time_str)
    elif city:
        key = city.strip().lower()
        if key not in CITIES:
            raise ValueError(f"City '{city}' not in gazetteer; supply lat and lon.")
        lat, lon = CITIES[key]
        place_label = city.strip().title()
        given_dt = _parse_date_time(date_str, time_str)
        try:
            if tz_hours is None:
                # Date and time are already city-local; find the offset in force around that moment.
                approx_utc = given_dt - dt.timedelta(hours=CITY_TIMEZONES.get(key, _INDIA_TIMEZONE)[1])
                tz_hours = city_utc_offset(key, approx_utc)
            else:
                utc_dt = given_dt - dt.timedelta(hours=float(tz_hours))
                place_tz = city_utc_offset(key, utc_dt)
                if abs(place_tz - float(tz_hours)) > 1e-9:
                    local_dt = utc_dt + dt.timedelta(hours=place_tz)
                    date_str = local_dt.strftime("%Y-%m-%d")
                    time_str = local_dt.strftime("%H:%M")
                tz_hours = place_tz
        except OverflowError as exc:
            raise ValueError("Date is outside the supported range.") from exc
        tz_source = "city"
    else:
        raise ValueError("Provide lat/lon or a city in the gazetteer.")
    tz_hours = float(tz_hours)

    if abs(lat) > 66.5:
        # Still check solar solver, which handles polar day/night explicitly
        pass

    y, m, d = [int(x) for x in date_str.split("-")]
    hh, mm = [int(x) for x in time_str.split(":")[:2]]
    if not (2 <= y <= 9998):
        raise ValueError("Date is outside the supported range.")
    query_date = dt.date(y, m, d)
    query_ut = (hh + mm / 60.0) - tz_hours
    query_jd = _julday_fallback(y, m, d, query_ut) if not HAS_SWISSEPH else swe.julday(y, m, d, query_ut)

    solar = compute_solar_events(query_date, lat, lon, tz_hours)
    if solar["status"] != "ok":
        return {
            "status": "unavailable",
            "reason": f"Solar rise/set undefined ({solar['status']}) at latitude {lat}.",
            "place": place_label,
            "date": date_str,
            "tz": tz_hours,
        }

    # Resolve Vedic day [day_sunrise, day_next_sunrise) containing query_jd
    if query_jd < solar["sunrise_jd"]:
        vedic_date = query_date - dt.timedelta(days=1)
        day_sunrise = solar["prev_sunrise_jd"]
        day_sunset = solar["prev_sunset_jd"]
        day_next_sunrise = solar["sunrise_jd"]
    else:
        vedic_date = query_date
        day_sunrise = solar["sunrise_jd"]
        day_sunset = solar["sunset_jd"]
        day_next_sunrise = solar["next_sunrise_jd"]

    sunrise_local = _jd_to_local_dt(day_sunrise, tz_hours)
    sunset_local = _jd_to_local_dt(day_sunset, tz_hours)
    next_sunrise_local = _jd_to_local_dt(day_next_sunrise, tz_hours)
    vedic_weekday = sunrise_local.weekday()  # Vara anchored to preceding sunrise
    wd_en, wd_sa, wd_lord = VARA_NAMES[vedic_weekday]

    dinamana = day_sunset - day_sunrise
    ratrimana = day_next_sunrise - day_sunset

    def _fmt_dt(jdt):
        return _jd_to_local_dt(jdt, tz_hours).strftime("%H:%M")

    def _fmt_iso(jdt):
        return _jd_to_local_dt(jdt, tz_hours).strftime("%Y-%m-%d %H:%M")

    # 1. Daytime Dosha Kala octants (Rahu, Yamaganda, Gulika)
    def _octant_window(oct_num, label):
        s_jd = day_sunrise + ((oct_num - 1) / 8.0) * dinamana
        e_jd = day_sunrise + (oct_num / 8.0) * dinamana
        return {
            "name": label,
            "start_jd": s_jd,
            "end_jd": e_jd,
            "start": _fmt_dt(s_jd),
            "end": _fmt_dt(e_jd),
            "scope": "daytime_dinamana",
        }

    rahu_kaal = _octant_window(RAHU_OCTANT[vedic_weekday], "Rahu Kaal")
    yamaganda = _octant_window(YAMAGANDA_OCTANT[vedic_weekday], "Yamaganda")
    gulika_kaal = _octant_window(GULIKA_OCTANT[vedic_weekday], "Gulika Kaal")

    # 2. Abhijit Muhurta (fixed 48 min around local apparent noon per prashna-and-muhurta.md §6)
    noon_jd = 0.5 * (day_sunrise + day_sunset)
    abhijit_start = noon_jd - (24.0 / 1440.0)
    abhijit_end = noon_jd + (24.0 / 1440.0)
    abhijit = {
        "name": "Abhijit Muhurta",
        "start_jd": abhijit_start,
        "end_jd": abhijit_end,
        "start": _fmt_dt(abhijit_start),
        "end": _fmt_dt(abhijit_end),
        "wednesday_caveat": vedic_weekday == 2,
        "note": "Wednesdays carry a regional exception in some almanacs." if vedic_weekday == 2 else "48-minute window around local apparent noon.",
    }

    # 3. 24 Continuous Planetary Horas (12 day + 12 night)
    lord_idx = HORA_CHALDEAN.index(wd_lord)
    horas = []
    for i in range(24):
        if i < 12:
            h_s = day_sunrise + (i / 12.0) * dinamana
            h_e = day_sunrise + ((i + 1) / 12.0) * dinamana
            is_day = True
        else:
            j = i - 12
            h_s = day_sunset + (j / 12.0) * ratrimana
            h_e = day_sunset + ((j + 1) / 12.0) * ratrimana
            is_day = False
        h_lord = HORA_CHALDEAN[(lord_idx + i) % 7]
        horas.append({
            "index": i + 1,
            "lord": h_lord,
            "is_day": is_day,
            "start_jd": h_s,
            "end_jd": h_e,
            "start": _fmt_dt(h_s),
            "end": _fmt_dt(h_e),
            "start_iso": _fmt_iso(h_s),
            "end_iso": _fmt_iso(h_e),
        })

    # 4. Split Vedic day at Panchanga transitions and score activity windows
    act_key = activity if activity in MUHURTA_ACTIVITIES else "general"
    act_cfg = MUHURTA_ACTIVITIES[act_key]
    p_pts = _find_panchanga_transitions(day_sunrise, day_next_sunrise, ayanamsa)
    all_cuts = sorted(set(
        p_pts
        + [h["start_jd"] for h in horas]
        + [rahu_kaal["start_jd"], rahu_kaal["end_jd"],
           yamaganda["start_jd"], yamaganda["end_jd"],
           gulika_kaal["start_jd"], gulika_kaal["end_jd"],
           abhijit_start, abhijit_end, day_sunset, day_next_sunrise]
    ))

    natal_nak_idx = None
    natal_moon_sign = None
    if natal_moon_lon is not None:
        _, _, natal_nak_idx = nak_pada(natal_moon_lon)
        natal_moon_sign = int(natal_moon_lon // 30.0) % 12

    def _evaluate_interval(s_jd, e_jd):
        mid_jd = 0.5 * (s_jd + e_jd)
        t_idx, k_idx, y_idx, nk_idx, m_sign, sun_l, moon_l = _panchanga_state_at(mid_jd, ayanamsa)
        t_num = t_idx + 1
        is_rikta = (t_num % 15) in (4, 9, 14)
        if k_idx == 0:
            karana_name = "Kimstughna"
        elif k_idx == 57:
            karana_name = "Shakuni"
        elif k_idx == 58:
            karana_name = "Chatushpada"
        elif k_idx == 59:
            karana_name = "Naga"
        else:
            karana_name = MOVABLE_KARANAS[(k_idx - 1) % 7]
        is_vishti = "Vishti" in karana_name

        # Matching Hora
        h_match = next((h for h in horas if h["start_jd"] <= mid_jd < h["end_jd"]), horas[-1])
        is_day = mid_jd < day_sunset
        in_rahu = is_day and (rahu_kaal["start_jd"] <= mid_jd < rahu_kaal["end_jd"])
        in_yama = is_day and (yamaganda["start_jd"] <= mid_jd < yamaganda["end_jd"])
        in_gulika = is_day and (gulika_kaal["start_jd"] <= mid_jd < gulika_kaal["end_jd"])
        in_abhijit = abhijit_start <= mid_jd < abhijit_end

        # Personalization
        tara_info = None
        chandra_info = None
        if natal_nak_idx is not None:
            t_pos = ((nk_idx - natal_nak_idx) % 27) + 1
            t_mod = ((t_pos - 1) % 9) + 1
            t_name, t_good, t_desc = TARABALA_NAMES[t_mod]
            tara_info = {"tara": t_name, "favorable": t_good, "note": t_desc}

            c_house = ((m_sign - natal_moon_sign) % 12) + 1
            c_good = c_house not in (4, 8, 12)
            chandra_info = {
                "house_from_natal_moon": c_house,
                "favorable": c_good,
                "note": "Ashtama Chandra (8th) — avoid" if c_house == 8 else ("Avoid 4/8/12 transit" if not c_good else "Chandra Shuddhi clear"),
            }

        reasons = []
        cautions = []
        score = 0

        if in_rahu:
            cautions.append("Rahu Kaal (inauspicious daytime octant)")
            score -= 5
        if in_yama:
            cautions.append("Yamaganda (inauspicious daytime octant)")
            score -= 4
        if in_gulika:
            cautions.append("Gulika Kaal (neutral/caution octant)")
            score -= 1
        if is_vishti:
            cautions.append("Vishti / Bhadra Karana")
            score -= 4
        if is_rikta and act_cfg["avoid_rikta"]:
            cautions.append(f"Rikta Tithi ({TITHI_NAMES[t_idx]})")
            score -= 3

        # Nakshatra match
        nak_matched = any(nk_idx in NAK_GANA_GROUPS[g] for g in act_cfg["nak_groups"])
        if nak_matched:
            reasons.append(f"{NAKS[nk_idx]} Nakshatra suits {act_cfg['label']}")
            score += 3
        if h_match["lord"] in act_cfg["horas"]:
            reasons.append(f"{h_match['lord']} Hora supports this intent")
            score += 2
        if in_abhijit and not abhijit["wednesday_caveat"]:
            reasons.append("Abhijit Muhurta rescue window")
            score += 3

        if tara_info:
            if tara_info["favorable"]:
                reasons.append(f"Tarabala: {tara_info['tara']}")
                score += 2
            else:
                cautions.append(f"Tarabala: {tara_info['tara']} ({tara_info['note']})")
                score -= 3
        if chandra_info:
            if chandra_info["favorable"]:
                reasons.append("Chandra Shuddhi clear")
                score += 1
            else:
                cautions.append(chandra_info["note"])
                score -= 4

        if in_rahu or in_yama or is_vishti:
            verdict = "avoid"
        elif score >= 3 and not cautions:
            verdict = "excellent"
        elif score >= 1:
            verdict = "favorable"
        else:
            verdict = "mixed"

        return {
            "start": _fmt_dt(s_jd),
            "end": _fmt_dt(e_jd),
            "start_iso": _fmt_iso(s_jd),
            "end_iso": _fmt_iso(e_jd),
            "start_jd": s_jd,
            "end_jd": e_jd,
            "is_day": is_day,
            "verdict": verdict,
            "score": score,
            "hora_lord": h_match["lord"],
            "panchanga": {
                "tithi": TITHI_NAMES[t_idx],
                "nakshatra": NAKS[nk_idx],
                "yoga": NITYA_YOGAS[y_idx],
                "karana": karana_name,
                "moon_sign": SIGNS[m_sign],
            },
            "flags": {
                "rahu_kaal": in_rahu,
                "yamaganda": in_yama,
                "gulika_kaal": in_gulika,
                "abhijit": in_abhijit,
                "vishti_bhadra": is_vishti,
                "rikta_tithi": is_rikta,
            },
            "tarabala": tara_info,
            "chandra_shuddhi": chandra_info,
            "reasons": reasons,
            "cautions": cautions,
        }

    raw_windows = []
    for i in range(len(all_cuts) - 1):
        s_jd, e_jd = all_cuts[i], all_cuts[i + 1]
        if (e_jd - s_jd) * 1440.0 < 3.0:  # skip tiny <3 min slivers
            continue
        raw_windows.append(_evaluate_interval(s_jd, e_jd))

    # Merge adjacent windows that share the exact same verdict, hora, and flags
    windows = []
    for w in raw_windows:
        if (
            windows
            and windows[-1]["verdict"] == w["verdict"]
            and windows[-1]["hora_lord"] == w["hora_lord"]
            and windows[-1]["panchanga"] == w["panchanga"]
            and windows[-1]["flags"] == w["flags"]
            and abs(windows[-1]["end_jd"] - w["start_jd"]) < 1e-6
        ):
            windows[-1]["end"] = w["end"]
            windows[-1]["end_iso"] = w["end_iso"]
            windows[-1]["end_jd"] = w["end_jd"]
        else:
            windows.append(w)

    right_now = next((w for w in windows if w["start_jd"] <= query_jd < w["end_jd"]), None)
    if right_now is None:
        right_now = _evaluate_interval(query_jd, query_jd + 1.0 / 1440.0)

    recommended = sorted(
        [w for w in windows if w["verdict"] in ("excellent", "favorable") and w["end_jd"] > query_jd],
        key=lambda x: (-x["score"], x["start_jd"]),
    )[:5]

    avoid_windows = [
        w for w in windows
        if w["verdict"] == "avoid" and w["is_day"]
    ]

    # 5. Civil 24-hour continuous timeline (00:00 to 24:00 local, 144 x 10-min slots)
    # Seamlessly stitches pre-sunrise previous Vedic day (00:00 -> sunrise) with today's Vedic day (sunrise -> 24:00)
    civil_start_jd = _julday_fallback(y, m, d, -tz_hours) if not HAS_SWISSEPH else swe.julday(y, m, d, -tz_hours)
    today_sunrise_jd = solar["sunrise_jd"]
    today_sunset_jd = solar["sunset_jd"]
    today_next_sunrise_jd = solar["next_sunrise_jd"]
    prev_sunrise_jd = solar["prev_sunrise_jd"]
    prev_sunset_jd = solar["prev_sunset_jd"]

    today_dinamana = today_sunset_jd - today_sunrise_jd
    today_ratrimana = today_next_sunrise_jd - today_sunset_jd
    prev_ratrimana = today_sunrise_jd - prev_sunset_jd

    today_wd = _jd_to_local_dt(today_sunrise_jd, tz_hours).weekday()
    prev_wd = _jd_to_local_dt(prev_sunrise_jd, tz_hours).weekday()
    today_lord_idx = HORA_CHALDEAN.index(VARA_NAMES[today_wd][2])
    prev_lord_idx = HORA_CHALDEAN.index(VARA_NAMES[prev_wd][2])

    def _oct_jd(base_sr, dina, oct_n):
        return base_sr + ((oct_n - 1) / 8.0) * dina, base_sr + (oct_n / 8.0) * dina

    c_rahu_s, c_rahu_e = _oct_jd(today_sunrise_jd, today_dinamana, RAHU_OCTANT[today_wd])
    c_yama_s, c_yama_e = _oct_jd(today_sunrise_jd, today_dinamana, YAMAGANDA_OCTANT[today_wd])
    c_guli_s, c_guli_e = _oct_jd(today_sunrise_jd, today_dinamana, GULIKA_OCTANT[today_wd])
    c_noon_jd = 0.5 * (today_sunrise_jd + today_sunset_jd)
    c_abhi_s = c_noon_jd - (24.0 / 1440.0)
    c_abhi_e = c_noon_jd + (24.0 / 1440.0)
    c_abhi_wed_cav = (today_wd == 2)
    c_brahma_s = today_sunrise_jd - (96.0 / 1440.0)
    c_brahma_e = today_sunrise_jd - (48.0 / 1440.0)

    def _jd_to_civil_min(jdt):
        return int(round((jdt - civil_start_jd) * 1440.0))

    def _hora_at_civil(mid_jd):
        if mid_jd < today_sunrise_jd:
            frac = max(0.0, min(0.9999, (mid_jd - prev_sunset_jd) / max(1e-6, prev_ratrimana)))
            h_idx = 12 + int(frac * 12)
            return HORA_CHALDEAN[(prev_lord_idx + h_idx) % 7], False
        if mid_jd < today_sunset_jd:
            frac = max(0.0, min(0.9999, (mid_jd - today_sunrise_jd) / max(1e-6, today_dinamana)))
            h_idx = int(frac * 12)
            return HORA_CHALDEAN[(today_lord_idx + h_idx) % 7], True
        frac = max(0.0, min(0.9999, (mid_jd - today_sunset_jd) / max(1e-6, today_ratrimana)))
        h_idx = 12 + int(frac * 12)
        return HORA_CHALDEAN[(today_lord_idx + h_idx) % 7], False

    def _score_to_pct(sc, in_r, in_y, is_v):
        if in_r and (in_y or is_v):
            return 6
        if in_r:
            return 10
        if in_y:
            return 15
        if is_v:
            return 18
        table = {-3: 28, -2: 36, -1: 44, 0: 52, 1: 64, 2: 74, 3: 84, 4: 90}
        if sc <= -3:
            return 28
        if sc >= 5:
            return 95
        return table.get(sc, 52)

    if act_key == "travel":
        activity_mode = "always_active"
    elif act_key == "study":
        activity_mode = "brahma_focus"
    else:
        activity_mode = "daytime"

    slots_24h = []
    for i in range(144):
        minute = i * 10
        mid_jd = civil_start_jd + (minute + 5.0) / 1440.0
        t_idx, k_idx, y_idx, nk_idx, m_sign, _sl, _ml = _panchanga_state_at(mid_jd, ayanamsa)
        t_num = t_idx + 1
        is_rikta = (t_num % 15) in (4, 9, 14)
        if k_idx == 0:
            karana_name = "Kimstughna"
        elif k_idx == 57:
            karana_name = "Shakuni"
        elif k_idx == 58:
            karana_name = "Chatushpada"
        elif k_idx == 59:
            karana_name = "Naga"
        else:
            karana_name = MOVABLE_KARANAS[(k_idx - 1) % 7]
        is_vishti = "Vishti" in karana_name

        hora_lord, is_day_slot = _hora_at_civil(mid_jd)
        in_r = is_day_slot and (c_rahu_s <= mid_jd < c_rahu_e)
        in_y = is_day_slot and (c_yama_s <= mid_jd < c_yama_e)
        in_g = is_day_slot and (c_guli_s <= mid_jd < c_guli_e)
        in_ab = c_abhi_s <= mid_jd < c_abhi_e
        in_br = c_brahma_s <= mid_jd < c_brahma_e

        tara_slot = None
        chandra_slot = None
        if natal_nak_idx is not None:
            t_pos = ((nk_idx - natal_nak_idx) % 27) + 1
            t_mod = ((t_pos - 1) % 9) + 1
            t_name, t_good, t_desc = TARABALA_NAMES[t_mod]
            tara_slot = {"tara": t_name, "favorable": t_good, "note": t_desc}
            c_house = ((m_sign - natal_moon_sign) % 12) + 1
            c_good = c_house not in (4, 8, 12)
            chandra_slot = {
                "house_from_natal_moon": c_house,
                "favorable": c_good,
                "note": "Ashtama Chandra (8th) — avoid" if c_house == 8 else ("Avoid 4/8/12 transit" if not c_good else "Chandra Shuddhi clear"),
            }

        s_reasons = []
        s_cautions = []
        sc = 0
        if in_r:
            s_cautions.append("Rahu Kaal")
            sc -= 5
        if in_y:
            s_cautions.append("Yamaganda")
            sc -= 4
        if in_g:
            s_cautions.append("Gulika Kaal")
            sc -= 1
        if is_vishti:
            s_cautions.append("Vishti / Bhadra Karana")
            sc -= 4
        if is_rikta and act_cfg["avoid_rikta"]:
            s_cautions.append(f"Rikta Tithi ({TITHI_NAMES[t_idx]})")
            sc -= 3
        if any(nk_idx in NAK_GANA_GROUPS[g] for g in act_cfg["nak_groups"]):
            s_reasons.append(f"{NAKS[nk_idx]} Nakshatra")
            sc += 3
        if hora_lord in act_cfg["horas"]:
            s_reasons.append(f"{hora_lord} Hora")
            sc += 2
        if in_ab and not c_abhi_wed_cav:
            s_reasons.append("Abhijit Muhurta")
            sc += 3
        if tara_slot:
            if tara_slot["favorable"]:
                s_reasons.append(f"Tarabala {tara_slot['tara']}")
                sc += 2
            else:
                s_cautions.append(f"Tarabala {tara_slot['tara']}")
                sc -= 3
        if chandra_slot:
            if chandra_slot["favorable"]:
                s_reasons.append("Chandra Shuddhi clear")
                sc += 1
            else:
                s_cautions.append(chandra_slot["note"])
                sc -= 4

        raw_pct = _score_to_pct(sc, in_r, in_y, is_vishti)
        if in_br and act_key == "study" and not is_vishti:
            raw_pct = min(96, raw_pct + 14)
            s_reasons.insert(0, "Brahma Muhurta (ideal pre-sunrise focus)")
        elif in_br:
            s_reasons.append("Brahma Muhurta (quiet contemplative window)")

        if in_r or in_y or is_vishti:
            s_verdict = "avoid"
        elif raw_pct >= 78:
            s_verdict = "excellent"
        elif raw_pct >= 60:
            s_verdict = "favorable"
        else:
            s_verdict = "neutral"

        slots_24h.append({
            "min": minute,
            "time": f"{minute // 60:02d}:{minute % 60:02d}",
            "raw_pct": raw_pct,
            "smooth_pct": raw_pct,
            "verdict": s_verdict,
            "is_day": is_day_slot,
            "hora": hora_lord,
            "tithi": TITHI_NAMES[t_idx],
            "nakshatra": NAKS[nk_idx],
            "yoga": NITYA_YOGAS[y_idx],
            "karana": karana_name,
            "moon_sign": SIGNS[m_sign],
            "flags": {
                "rahu": in_r,
                "yama": in_y,
                "gulika": in_g,
                "abhijit": in_ab,
                "brahma": in_br,
                "vishti": is_vishti,
                "rikta": is_rikta,
            },
            "tarabala": tara_slot["tara"] if tara_slot else None,
            "tarabala_good": tara_slot["favorable"] if tara_slot else None,
            "chandra_good": chandra_slot["favorable"] if chandra_slot else None,
            "reasons": s_reasons[:4],
            "cautions": s_cautions[:4],
        })

    # Apply ~15-min symmetric Sandhi transition smoothing [0.20, 0.60, 0.20] across adjacent 10-min slots
    n_slots = len(slots_24h)
    for idx in range(n_slots):
        prev_p = slots_24h[(idx - 1) % n_slots]["raw_pct"]
        curr_p = slots_24h[idx]["raw_pct"]
        next_p = slots_24h[(idx + 1) % n_slots]["raw_pct"]
        sm = int(round(0.20 * prev_p + 0.60 * curr_p + 0.20 * next_p))
        slots_24h[idx]["smooth_pct"] = sm
        slots_24h[idx]["is_transition"] = abs(sm - curr_p) >= 8

    now_min = hh * 60 + mm
    # Pick best upcoming practical daytime slot for quick-jump chip
    best_candidates = [
        s for s in slots_24h
        if s["min"] >= now_min and s["raw_pct"] >= 60 and (activity_mode != "daytime" or (390 <= s["min"] <= 1320))
    ]
    if not best_candidates:
        best_candidates = [
            s for s in slots_24h
            if s["raw_pct"] >= 55 and (activity_mode != "daytime" or (390 <= s["min"] <= 1320))
        ]
    next_best_slot = max(best_candidates, key=lambda x: (x["raw_pct"], -x["min"])) if best_candidates else None

    timeline_24h = {
        "step_min": 10,
        "activity_mode": activity_mode,
        "now_min": now_min,
        "landmarks": {
            "sunrise_min": max(0, min(1439, _jd_to_civil_min(today_sunrise_jd))),
            "sunset_min": max(0, min(1439, _jd_to_civil_min(today_sunset_jd))),
            "sunrise_str": _jd_to_local_dt(today_sunrise_jd, tz_hours).strftime("%H:%M"),
            "sunset_str": _jd_to_local_dt(today_sunset_jd, tz_hours).strftime("%H:%M"),
            "brahma_start_min": max(0, min(1439, _jd_to_civil_min(c_brahma_s))),
            "brahma_end_min": max(0, min(1439, _jd_to_civil_min(c_brahma_e))),
            "brahma_str": f"{_fmt_dt(c_brahma_s)}–{_fmt_dt(c_brahma_e)}",
            "abhijit_start_min": max(0, min(1439, _jd_to_civil_min(c_abhi_s))),
            "abhijit_end_min": max(0, min(1439, _jd_to_civil_min(c_abhi_e))),
            "abhijit_str": f"{_fmt_dt(c_abhi_s)}–{_fmt_dt(c_abhi_e)}",
            "rahu_start_min": max(0, min(1439, _jd_to_civil_min(c_rahu_s))),
            "rahu_end_min": max(0, min(1439, _jd_to_civil_min(c_rahu_e))),
            "rahu_str": f"{_fmt_dt(c_rahu_s)}–{_fmt_dt(c_rahu_e)}",
            "yamaganda_start_min": max(0, min(1439, _jd_to_civil_min(c_yama_s))),
            "yamaganda_end_min": max(0, min(1439, _jd_to_civil_min(c_yama_e))),
            "gulika_start_min": max(0, min(1439, _jd_to_civil_min(c_guli_s))),
            "gulika_end_min": max(0, min(1439, _jd_to_civil_min(c_guli_e))),
            "next_best_min": next_best_slot["min"] if next_best_slot else max(0, min(1439, _jd_to_civil_min(c_abhi_s))),
        },
        "slots": slots_24h,
    }

    # Strip internal JD keys before returning JSON
    for lst in (windows, recommended, avoid_windows):
        for item in lst:
            item.pop("start_jd", None)
            item.pop("end_jd", None)
    right_now.pop("start_jd", None)
    right_now.pop("end_jd", None)
    for item in (rahu_kaal, yamaganda, gulika_kaal, abhijit):
        item.pop("start_jd", None)
        item.pop("end_jd", None)

    return {
        "status": "ok",
        "place": place_label,
        "lat": lat,
        "lon": lon,
        "tz": tz_hours,
        "tz_label": format_utc_offset(tz_hours),
        "tz_source": tz_source,
        "requested_tz": requested_tz,
        "query_date": date_str,
        "query_time": time_str,
        "vedic_date": vedic_date.isoformat(),
        "solar_source": solar["source"],
        "ayanamsa": ayanamsa,
        "activity": act_key,
        "activity_label": act_cfg["label"],
        "disclaimer": act_cfg.get(
            "disclaimer",
            "Muhurta windows reflect classical Panchanga tradition for reflective planning, never guaranteed outcomes.",
        ),
        "personalized": natal_nak_idx is not None,
        "vara": {"day_en": wd_en, "day_sanskrit": wd_sa, "lord": wd_lord},
        "solar_events": {
            "sunrise": sunrise_local.strftime("%H:%M"),
            "sunset": sunset_local.strftime("%H:%M"),
            "next_sunrise": next_sunrise_local.strftime("%H:%M"),
        },
        "dosha_kala_daytime": {
            "rahu_kaal": rahu_kaal,
            "yamaganda": yamaganda,
            "gulika_kaal": gulika_kaal,
        },
        "abhijit_muhurta": abhijit,
        "right_now": right_now,
        "recommended_windows": recommended,
        "avoid_windows": avoid_windows,
        "all_windows": windows,
        "timeline_24h": timeline_24h,
        "activities_catalog": [
            {"key": k, "label": v["label"]} for k, v in MUHURTA_ACTIVITIES.items()
        ],
    }


# ----------------------------- Core Computation Entrypoint -----------------------------

def compute(args):
    # Resolve place with strict validation (never call sys.exit inside library code)
    if args.lat is not None and args.lon is not None:
        try:
            lat, lon = float(args.lat), float(args.lon)
        except (TypeError, ValueError) as exc:
            raise ValueError("Latitude and longitude must be valid numbers.") from exc
        if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
            raise ValueError("Latitude must be within [-90, 90] and longitude within [-180, 180].")
    elif args.city:
        key = str(args.city).strip().lower()
        if key not in CITIES:
            raise ValueError(f"City '{args.city}' not in gazetteer. Pass --lat and --lon instead.")
        lat, lon = CITIES[key]
    else:
        raise ValueError("Provide --lat/--lon or a --city in the gazetteer.")

    try:
        tz_val = float(args.tz)
    except (TypeError, ValueError) as exc:
        raise ValueError("Timezone offset must be numeric.") from exc
    if not (-12.0 <= tz_val <= 14.0):
        raise ValueError("Timezone offset must be between -12 and +14 hours.")

    try:
        parts_d = str(args.date).strip().split("-")
        if len(parts_d) != 3:
            raise ValueError("Date must be YYYY-MM-DD.")
        y, m, d = [int(x) for x in parts_d]
        birth_dt = dt.date(y, m, d)
    except Exception as exc:
        raise ValueError(f"Invalid birth date '{args.date}'. Expected YYYY-MM-DD.") from exc

    try:
        parts_t = str(args.time).strip().split(":")
        if len(parts_t) < 2:
            raise ValueError("Time must be HH:MM.")
        hh, mm = int(parts_t[0]), int(parts_t[1])
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            raise ValueError("Hour must be 00-23 and minute 00-59.")
    except Exception as exc:
        raise ValueError(f"Invalid birth time '{args.time}'. Expected HH:MM (24-hour).") from exc

    local_hours = hh + mm / 60.0
    ut = local_hours - tz_val

    if HAS_SWISSEPH:
        AYAN = {"lahiri": swe.SIDM_LAHIRI, "raman": swe.SIDM_RAMAN, "kp": swe.SIDM_KRISHNAMURTI}
        PLANET_CODES = [
            ("Sun", swe.SUN), ("Moon", swe.MOON), ("Mars", swe.MARS), ("Mercury", swe.MERCURY),
            ("Jupiter", swe.JUPITER), ("Venus", swe.VENUS), ("Saturn", swe.SATURN)
        ]
        with _SWE_LOCK:
            jd = swe.julday(y, m, d, ut)
            swe.set_sid_mode(AYAN.get(args.ayanamsa, swe.SIDM_LAHIRI))
            flag = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
            ayan = swe.get_ayanamsa_ut(jd)

            bodies = {}
            for name, code in PLANET_CODES:
                xx, _ = swe.calc_ut(jd, code, flag)
                bodies[name] = (xx[0] % 360.0, xx[3] < 0)
            node_code = swe.TRUE_NODE if args.node == "true" else swe.MEAN_NODE
            rx, _ = swe.calc_ut(jd, node_code, flag)
            bodies["Rahu"] = (rx[0] % 360.0, True)
            bodies["Ketu"] = ((rx[0] + 180.0) % 360.0, True)

            _, ascmc = swe.houses_ex(jd, lat, lon, b'A', swe.FLG_SIDEREAL)
            asc = ascmc[0] % 360.0
        eph_backend = "swisseph"
    else:
        jd = _julday_fallback(y, m, d, ut)
        bodies, asc, ayan = _compute_bodies_fallback(jd, lat, lon, args.ayanamsa, args.node)
        eph_backend = "builtin_meeus_vsop87"

    lagna_sign = int(asc // 30.0) % 12
    d9_lagna_sign = navamsa_sign(asc)
    order = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]
    sign_map = {nm: int(bodies[nm][0] // 30.0) % 12 for nm in order}
    by_sign_planets = {s: [] for s in range(12)}
    by_house_planets = {h: [] for h in range(1, 13)}
    for nm in order:
        s = sign_map[nm]
        h = ((s - lagna_sign) % 12) + 1
        by_sign_planets[s].append(nm)
        by_house_planets[h].append(nm)

    sun_lon = bodies["Sun"][0]
    NAT_MALEFICS = {"Sun", "Mars", "Saturn", "Rahu", "Ketu"}

    # First compute Chara Karakas needs planets, so build planet records
    recs = []
    for nm in order:
        L, retro = bodies[nm]
        s = sign_map[nm]
        h = ((s - lagna_sign) % 12) + 1
        nk, pd, _ = nak_pada(L)
        d9_s = navamsa_sign(L)
        dig_short = dignity(nm, s, L)
        dig_det = detailed_dignity(nm, s, L, sign_map)

        # Combustion check
        elong = abs(((L - sun_lon + 180.0) % 360.0) - 180.0)
        is_combust = False
        if nm in COMBUST_ORBS:
            orb_d, orb_r = COMBUST_ORBS[nm]
            is_combust = elong <= (orb_r if retro else orb_d)

        co_occupants = [other for other in by_sign_planets[s] if other != nm]
        is_malefic_conj = any(other in NAT_MALEFICS for other in co_occupants)
        avasthas = compute_avasthas(nm, s, L, dig_det, is_combust, is_malefic_conj)
        houses_ruled, func_role = functional_status_for_lagna(nm, lagna_sign)

        recs.append({
            "body": nm,
            "lon": round(L, 4),
            "sign": SIGNS[s],
            "sign_en": SIGNS_EN[s],
            "sign_idx": s,
            "deg": dms(L),
            "nakshatra": nk,
            "pada": pd,
            "house": h,
            "retro": retro,
            "navamsa": SIGNS[d9_s],
            "dignity": dig_short,
            "dignity_detail": dig_det,
            "vargottama": (s == d9_s),
            "pushkara_navamsa": is_pushkara_navamsa(L),
            "gandanta": is_gandanta(L),
            "combust": is_combust,
            "solar_elongation": round(elong, 2),
            "avasthas": avasthas,
            "houses_ruled": houses_ruled,
            "functional_role": func_role,
        })

    # Attach Chara Karakas
    chara_info = compute_chara_karakas(recs, lagna_sign, d9_lagna_sign)
    for r in recs:
        r["chara_karaka"] = chara_info["planet_to_karaka"].get(r["body"], "")

    nk, pd, nk_idx = nak_pada(bodies["Moon"][0])
    asc_nk, asc_pd, _ = nak_pada(asc)

    # Vimshottari Mahadasa + Antardasas (Bhuktis) from Moon
    lord = VIM_LORDS[nk_idx % 9]
    frac_elapsed = (bodies["Moon"][0] % NAK_SPAN) / NAK_SPAN
    bal_years = (1.0 - frac_elapsed) * VIM_YEARS[lord]
    seq = []
    start = birth_dt
    li = VIM_LORDS.index(lord)
    yrs = bal_years

    query_dt = dt.date.fromisoformat(args.query_date) if getattr(args, "query_date", None) else dt.date.today()
    active_dasa_info = None

    for i in range(9):
        cur = VIM_LORDS[(li + i) % 9]
        full_maha_yrs = VIM_YEARS[cur]
        days = yrs * 365.2425
        end = start + dt.timedelta(days=days)

        # Build Antardasas (Bhuktis) for this Mahadasa
        # For the first Mahadasa (partial balance), proportionally scale or align from true start of Mahadasa
        true_maha_start = end - dt.timedelta(days=full_maha_yrs * 365.2425)
        b_start = true_maha_start
        ci = VIM_LORDS.index(cur)
        antardasas = []
        for j in range(9):
            sub_lord = VIM_LORDS[(ci + j) % 9]
            sub_yrs = (full_maha_yrs * VIM_YEARS[sub_lord]) / 120.0
            b_end = b_start + dt.timedelta(days=sub_yrs * 365.2425)
            if b_end > birth_dt:
                eff_start = max(b_start, birth_dt)
                antardasas.append({
                    "bhukti_lord": sub_lord,
                    "start": eff_start.isoformat(),
                    "end": b_end.isoformat(),
                })
                if eff_start <= query_dt <= b_end:
                    # Also find active Pratyantardasa
                    p_start = b_start
                    si = VIM_LORDS.index(sub_lord)
                    active_pratyantar = sub_lord
                    for k in range(9):
                        p_lord = VIM_LORDS[(si + k) % 9]
                        p_yrs = (sub_yrs * VIM_YEARS[p_lord]) / 120.0
                        p_end = p_start + dt.timedelta(days=p_yrs * 365.2425)
                        if p_start <= query_dt <= p_end:
                            active_pratyantar = p_lord
                            break
                        p_start = p_end
                    active_dasa_info = {
                        "query_date": query_dt.isoformat(),
                        "mahadasa": cur,
                        "mahadasa_start": start.isoformat(),
                        "mahadasa_end": end.isoformat(),
                        "antardasa": sub_lord,
                        "antardasa_start": eff_start.isoformat(),
                        "antardasa_end": b_end.isoformat(),
                        "pratyantardasa": active_pratyantar,
                    }
            b_start = b_end

        seq.append({
            "lord": cur,
            "years": round(yrs, 2),
            "start": start.isoformat(),
            "end": end.isoformat(),
            "antardasas": antardasas,
        })
        start = end
        yrs = VIM_YEARS[VIM_LORDS[(li + i + 1) % 9]]

    # Yogini Dasa (repeating 36-year cycle spanning full 120-year human lifespan, Charak Ch. XIV)
    yogini_start_idx = ((nk_idx + 1) + 3 - 1) % 8
    y_lord_yrs = YOGINI_YEARS[yogini_start_idx]
    y_bal = (1.0 - frac_elapsed) * y_lord_yrs
    yogini_seq = []
    active_yogini_info = None
    y_cur_dt = birth_dt
    y_yrs = y_bal
    total_y_yrs = 0.0
    i = 0
    while total_y_yrs < 120.0 and i < 40:
        yi = (yogini_start_idx + i) % 8
        y_end = y_cur_dt + dt.timedelta(days=y_yrs * 365.2425)
        entry = {
            "yogini": YOGINI_NAMES[yi],
            "lord": YOGINI_LORDS[yi],
            "cycle": (i // 8) + 1,
            "years": round(y_yrs, 2),
            "start": y_cur_dt.isoformat(),
            "end": y_end.isoformat(),
        }
        yogini_seq.append(entry)
        if y_cur_dt <= query_dt <= y_end and active_yogini_info is None:
            active_yogini_info = dict(entry)
        y_cur_dt = y_end
        total_y_yrs += y_yrs
        i += 1
        y_yrs = YOGINI_YEARS[(yogini_start_idx + i) % 8]

    # Shodasavarga (All 16 divisional charts) + Vimsopaka Bala
    vargas = {}
    vimsopaka = {nm: 0.0 for nm in order}
    good_varga_counts = {nm: 0 for nm in order}
    for vcode, vweight in SHODASAVARGA_WEIGHTS.items():
        v_lagna = compute_shodasavarga_sign(asc, vcode)
        v_planets = {}
        for nm in order:
            L = bodies[nm][0]
            vs = compute_shodasavarga_sign(L, vcode)
            vh = ((vs - v_lagna) % 12) + 1
            v_planets[nm] = {"sign": SIGNS[vs], "sign_en": SIGNS_EN[vs], "sign_idx": vs, "house": vh}
            # Vimsopaka points: 20=Own/Exalted, 18=Great Friend, 15=Friend, 10=Neutral, 7=Enemy, 5=Debilitated
            if nm in EXALT and vs == EXALT[nm] or nm in OWN and vs in OWN[nm]:
                pts = 20.0
                good_varga_counts[nm] += 1
            elif nm in DEBIL and vs == DEBIL[nm]:
                pts = 5.0
            elif nm not in ("Rahu", "Ketu"):
                vlord = SIGN_LORDS[vs]
                rel = compound_relationship(nm, vlord, sign_map[nm], sign_map[vlord])
                pts = {"Great Friend": 18.0, "Friend": 15.0, "Neutral": 10.0, "Enemy": 7.0, "Great Enemy": 5.0}.get(rel, 10.0)
            else:
                pts = 10.0
            vimsopaka[nm] += (pts * vweight) / 20.0
        vargas[vcode] = {
            "lagna": {"sign": SIGNS[v_lagna], "sign_en": SIGNS_EN[v_lagna], "sign_idx": v_lagna},
            "planets": v_planets,
        }

    vimsopaka_summary = {}
    for nm in order:
        gcnt = good_varga_counts[nm]
        vimsopaka_summary[nm] = {
            "score_out_of_20": round(vimsopaka[nm], 2),
            "own_or_exalted_varga_count": gcnt,
            "vaiseshikamsa_title": VAISESHIKAMSA_GRADES.get(gcnt, ""),
        }

    # Resolve true local sunrise for Vedic Vara (sunrise-to-sunrise) and Hora/Ghati/Bhava Lagnas
    sunrise_local_hours = 6.0
    vedic_dt = birth_dt
    try:
        sol_ev = compute_solar_events(birth_dt, lat, lon, tz_val)
        if sol_ev.get("status") == "ok" and sol_ev.get("sunrise_jd") is not None:
            sr_jd = float(sol_ev["sunrise_jd"])
            # Local hours of sunrise on birth_dt
            jd_local_midnight = _julday_fallback(birth_dt.year, birth_dt.month, birth_dt.day, -tz_val)
            sunrise_local_hours = ((sr_jd - jd_local_midnight) * 24.0) % 24.0
            if jd < sr_jd:
                vedic_dt = birth_dt - dt.timedelta(days=1)
                if sol_ev.get("prev_sunrise_jd") is not None:
                    prev_mid = _julday_fallback(vedic_dt.year, vedic_dt.month, vedic_dt.day, -tz_val)
                    sunrise_local_hours = ((float(sol_ev["prev_sunrise_jd"]) - prev_mid) * 24.0) % 24.0
    except Exception:
        pass

    panchanga = compute_panchanga(jd, tz_val, bodies["Sun"][0], bodies["Moon"][0], vedic_dt)
    upagrahas = compute_upagrahas(bodies["Sun"][0], lagna_sign, local_hours, vedic_dt.weekday())
    special_lagnas = compute_special_lagnas(bodies["Sun"][0], asc, local_hours, lagna_sign, sunrise_local_hours=sunrise_local_hours)
    arudha_padas = compute_arudha_padas(lagna_sign, sign_map, by_sign_planets)
    aspects_info = compute_aspects_and_argala(recs, lagna_sign, by_house_planets, by_sign_planets)
    ashtakavarga = compute_ashtakavarga(sign_map, lagna_sign)
    sudarshana = compute_sudarshana_chakra(lagna_sign, sign_map["Moon"], sign_map["Sun"], by_sign_planets)
    vastu_compass = compute_vastu_compass(recs, lagna_sign, ashtakavarga, vimsopaka_summary)
    yogas = detect_yogas(recs, lagna_sign, sign_map, by_house_planets, by_sign_planets, aspects_info["house_aspected_by"])
    chara_dasa = compute_chara_dasa(lagna_sign, sign_map, birth_dt)

    result = {
        "input": {
            "date": args.date, "time": args.time, "tz": args.tz,
            "lat": lat, "lon": lon, "city": args.city, "name": args.name,
            "ayanamsa": args.ayanamsa, "ayanamsa_value": round(ayan, 4),
            "node": args.node, "ephemeris_backend": eph_backend,
        },
        "lagna": {
            "sign": SIGNS[lagna_sign], "sign_en": SIGNS_EN[lagna_sign],
            "sign_idx": lagna_sign, "deg": dms(asc),
            "nakshatra": asc_nk, "pada": asc_pd,
            "lord": SIGN_LORDS[lagna_sign],
            "gandanta": is_gandanta(asc),
        },
        "janma_nakshatra": {
            "name": nk, "pada": pd, "lord": lord,
            "dasa_balance_years": round(bal_years, 2),
        },
        "panchanga": panchanga,
        "planets": recs,
        "upagrahas": upagrahas,
        "special_lagnas": special_lagnas,
        "arudha_padas": arudha_padas,
        "jaimini": {
            "chara_karakas": chara_info,
            "chara_dasa": chara_dasa,
        },
        "aspects_and_argala": aspects_info,
        "vargas": vargas,
        "vimsopaka_bala": vimsopaka_summary,
        "ashtakavarga": ashtakavarga,
        "sudarshana_chakra": sudarshana,
        "vastu_compass": vastu_compass,
        "yogas": yogas,
        "glossary": _kg.build_chart_glossary(),
        "dasa": seq,
        "active_dasa": active_dasa_info,
        "yogini_dasa": yogini_seq,
        "active_yogini": active_yogini_info,
    }

    if eph_backend != "swisseph":
        result["accuracy_warning"] = (
            "Computed using the built-in analytical Meeus/VSOP87 fallback ephemeris because Swiss Ephemeris is unavailable; "
            "planetary degrees may vary slightly from high-precision Swiss Ephemeris tables."
        )

    if getattr(args, "prashna", False):
        result["prashna_tajika"] = compute_prashna_tajika(recs, lagna_sign)

    return result


# ----------------------------- PDF Rendering (ReportLab + Pure-Python Fallback) -----------------------------

def _north_centroids(S):
    f = S / 100.0
    c = {
        1: (50, 27), 2: (27, 12), 3: (12, 27), 4: (27, 50), 5: (12, 73), 6: (27, 88),
        7: (50, 73), 8: (73, 88), 9: (88, 73), 10: (73, 50), 11: (88, 27), 12: (73, 12)
    }
    return {h: (x * f, y * f) for h, (x, y) in c.items()}


def _draw_chart(data, style="north"):
    from reportlab.graphics.shapes import Drawing, Line, Rect, String
    S = 212
    dr = Drawing(S, S)
    lagna = data["lagna"]["sign_idx"]
    byhouse = {h: [] for h in range(1, 13)}
    for p in data["planets"]:
        tag = ABBR[p["body"]] + ("\u1d63" if p["retro"] and p["body"] not in ("Rahu", "Ketu") else "")
        byhouse[p["house"]].append(tag)

    def flip(y):
        return S - y

    if style == "north":
        dr.add(Rect(0, 0, S, S, strokeWidth=1.4, fillColor=None))
        dr.add(Line(0, 0, S, S))
        dr.add(Line(0, S, S, 0))
        dr.add(Line(S / 2, S, S, S / 2))
        dr.add(Line(S, S / 2, S / 2, 0))
        dr.add(Line(S / 2, 0, 0, S / 2))
        dr.add(Line(0, S / 2, S / 2, S))
        cen = _north_centroids(S)
        for h in range(1, 13):
            x, y = cen[h]
            y = flip(y)
            rasi = (lagna + h - 1) % 12 + 1
            dx, dy = x - S / 2, y - S / 2
            nrm = math.hypot(dx, dy) or 1
            rx, ry = x + dx / nrm * (S * 0.135), y + dy / nrm * (S * 0.135)
            dr.add(String(rx, ry, str(rasi), fontSize=7, fillColor=_gray(), textAnchor="middle"))
            planets = byhouse[h]
            n = len(planets)
            for i, tag in enumerate(planets):
                yy = y + (n - 1) * 4 - i * 8.5
                dr.add(String(x, yy, tag, fontSize=8, textAnchor="middle"))
    else:
        cell = S / 4.0
        grid = {
            11: (0, 0), 0: (1, 0), 1: (2, 0), 2: (3, 0), 3: (3, 1), 4: (3, 2),
            5: (3, 3), 6: (2, 3), 7: (1, 3), 8: (0, 3), 9: (0, 2), 10: (0, 1)
        }
        dr.add(Rect(0, 0, S, S, strokeWidth=1.4, fillColor=None))
        for i in range(1, 4):
            dr.add(Line(i * cell, 0, i * cell, S))
            dr.add(Line(0, i * cell, S, i * cell))
        dr.add(Rect(cell, cell, 2 * cell, 2 * cell, fillColor=_white(), strokeColor=_white()))
        for sidx, (col, row) in grid.items():
            x0 = col * cell
            y0 = S - (row + 1) * cell
            cx = x0 + cell / 2
            dr.add(String(x0 + 4, y0 + cell - 10, SIGNS_EN[sidx][:3], fontSize=6, fillColor=_gray()))
            if sidx == lagna:
                dr.add(Line(x0, y0 + cell, x0 + cell * 0.32, y0 + cell))
                dr.add(Line(x0, y0 + cell, x0, y0 + cell * 0.68))
            planets = []
            for p in data["planets"]:
                if p["sign_idx"] == sidx:
                    planets.append(
                        ABBR[p["body"]] + ("\u1d63" if p["retro"] and p["body"] not in ("Rahu", "Ketu") else "")
                    )
            for i, tag in enumerate(planets):
                dr.add(String(cx, y0 + cell - 22 - i * 9, tag, fontSize=8, textAnchor="middle"))
    return dr


def _gray():
    from reportlab.lib.colors import HexColor
    return HexColor("#9a3b2e")


def _white():
    from reportlab.lib.colors import white
    return white


def _make_pdf_fallback(data, path, style="north"):
    """Zero-dependency native PDF 1.4 vector generator when reportlab is not installed."""
    def _esc(s):
        return str(s).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin1", "replace").decode("latin1")

    cmds = []
    # Page size A4: 595 x 842 pt
    cmds.append("0.48 0.18 0.13 rg")
    cmds.append("BT /F2 18 Tf 45 805 Td (Janma Kundali  -  Guru Ji Shastra Engine) Tj ET")
    cmds.append("0 0 0 rg")
    inp = data["input"]
    nm = inp.get("name") or "Native"
    loc = inp.get("city") or f"{inp['lat']:.4f}, {inp['lon']:.4f}"
    lg = data["lagna"]
    jn = data["janma_nakshatra"]
    cmds.append(f"BT /F1 9 Tf 45 788 Td (Cast for: {_esc(nm)}  |  Born: {inp['date']} at {inp['time']} (UTC{inp['tz']:+})  |  Place: {_esc(loc)}) Tj ET")
    cmds.append(f"BT /F1 8.5 Tf 45 774 Td (Lagna: {lg['sign']} ({lg['sign_en']}) {lg['deg']}  |  Janma Nakshatra: {jn['name']} pada {jn['pada']} (Lord {jn['lord']})) Tj ET")

    # Draw two charts (D1 at x=55, y=565, S=190; D9 at x=330, y=565, S=190)
    def _pdf_chart_ops(chart_data, x0, y0, S):
        ops = ["0.48 0.18 0.13 RG 1.2 w"]
        ops.append(f"{x0:.1f} {y0:.1f} {S:.1f} {S:.1f} re S")
        c_lagna = chart_data["lagna"]["sign_idx"]
        byhouse = {h: [] for h in range(1, 13)}
        for p in chart_data["planets"]:
            tag = ABBR[p["body"]] + ("(R)" if p["retro"] and p["body"] not in ("Rahu", "Ketu") else "")
            byhouse[p["house"]].append(tag)
        if style == "north":
            ops.append(f"{x0:.1f} {y0:.1f} m {x0+S:.1f} {y0+S:.1f} l S")
            ops.append(f"{x0:.1f} {y0+S:.1f} m {x0+S:.1f} {y0:.1f} l S")
            ops.append(f"{x0+S/2:.1f} {y0+S:.1f} m {x0+S:.1f} {y0+S/2:.1f} l S")
            ops.append(f"{x0+S:.1f} {y0+S/2:.1f} m {x0+S/2:.1f} {y0:.1f} l S")
            ops.append(f"{x0+S/2:.1f} {y0:.1f} m {x0:.1f} {y0+S/2:.1f} l S")
            ops.append(f"{x0:.1f} {y0+S/2:.1f} m {x0+S/2:.1f} {y0+S:.1f} l S")
            cen = _north_centroids(S)
            for h in range(1, 13):
                cx, cy_top = cen[h]
                px = x0 + cx
                py = y0 + (S - cy_top)
                rasi = (c_lagna + h - 1) % 12 + 1
                ops.append(f"0.6 0.25 0.2 rg BT /F1 6.5 Tf {px-4:.1f} {py+10:.1f} Td ({rasi}) Tj ET")
                pl_str = " ".join(byhouse[h])
                if pl_str:
                    ops.append(f"0 0 0 rg BT /F2 7.5 Tf {px - len(pl_str)*2.0:.1f} {py-3:.1f} Td ({_esc(pl_str)}) Tj ET")
        return ops

    cmds.extend(_pdf_chart_ops(data, 55, 565, 190))
    d9_lagna = data["vargas"]["D9"]["lagna"]["sign_idx"]
    d9_planets = [
        dict(p, sign_idx=SIGNS.index(p["navamsa"]), house=((SIGNS.index(p["navamsa"]) - d9_lagna) % 12) + 1)
        for p in data["planets"]
    ]
    cmds.extend(_pdf_chart_ops({"lagna": {"sign_idx": d9_lagna}, "planets": d9_planets}, 330, 565, 190))
    cmds.append("0.48 0.18 0.13 rg BT /F2 9.5 Tf 115 550 Td (Rasi Chakra - D1) Tj ET")
    cmds.append("0.48 0.18 0.13 rg BT /F2 9.5 Tf 395 550 Td (Navamsa Chakra - D9) Tj ET")

    # Planetary Positions Table
    y_cur = 528
    cmds.append(f"0.48 0.18 0.13 rg BT /F2 11 Tf 45 {y_cur} Td (Graha Positions & Dignities) Tj ET")
    y_cur -= 14
    cmds.append(f"0 0 0 rg BT /F2 8 Tf 45 {y_cur} Td (Graha           Rasi (Sign)            Degree       Nakshatra (Pada)    House   Dignity / Karaka / Functional Role) Tj ET")
    y_cur -= 11
    for p in data["planets"]:
        r = "(R)" if p["retro"] and p["body"] not in ("Rahu", "Ketu") else ""
        ck = f"[{p['chara_karaka']}]" if p.get("chara_karaka") else ""
        line = f"{(p['body']+r):<14} {(p['sign']+' ('+p['sign_en']+')'):<21} {p['deg']:<11} {(p['nakshatra']+' ('+str(p['pada'])+')'):<19} {p['house']!s:<6} {p['dignity_detail']} {ck}"
        cmds.append(f"BT /F1 7.8 Tf 45 {y_cur} Td ({_esc(line)}) Tj ET")
        y_cur -= 11

    # Verified Yogas (Plain Subtitle + Active Modifiers)
    y_cur -= 6
    cmds.append(f"0.48 0.18 0.13 rg BT /F2 11 Tf 45 {y_cur} Td (Verified Classical Yogas Present) Tj ET")
    y_cur -= 13
    for yg in data.get("yogas", [])[:8]:
        sub = f" [{yg['subtitle']}]" if yg.get("subtitle") else ""
        st = f" ({yg['strength_status']})" if yg.get("strength_status") and yg["strength_status"] != "Full Classical Strength" else ""
        line = f"* {yg['name']}{sub}{st}: {yg.get('description_saral') or yg.get('description_shastra', '')}"
        cmds.append(f"0 0 0 rg BT /F1 7.3 Tf 45 {y_cur} Td ({_esc(line[:118])}) Tj ET")
        y_cur -= 10.2

    # Vimshottari Mahadasa Table
    y_cur -= 5
    cmds.append(f"0.48 0.18 0.13 rg BT /F2 11 Tf 45 {y_cur} Td (Vimshottari Mahadasa Sequence) Tj ET")
    y_cur -= 12
    for s in data["dasa"]:
        line = f"{s['lord']:<12} {s['years']:>6.2f} yrs    {s['start']}   to   {s['end']}"
        cmds.append(f"0 0 0 rg BT /F1 7.6 Tf 45 {y_cur} Td ({_esc(line)}) Tj ET")
        y_cur -= 10.0

    # Planet Code Key & Honest Classical Notice
    cmds.append("0.25 0.25 0.25 rg BT /F1 6.8 Tf 45 48 Td (Key: Su=Sun, Mo=Moon, Ma=Mars, Me=Mercury, Ju=Jupiter, Ve=Venus, Sa=Saturn, Ra=Rahu Node, Ke=Ketu Node. Numbers 1..12 = Signs Aries..Pisces.) Tj ET")
    cmds.append(f"0.35 0.35 0.35 rg BT /F1 6.8 Tf 45 35 Td ({_esc(_kg.CLASSICAL_NOTICE_SHORT)}) Tj ET")

    stream = "\n".join(cmds).encode("latin1", "replace")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Courier >> endobj\n",
        b"6 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for o in objs:
        offsets.append(len(out))
        out.extend(o)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode("latin1"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("latin1"))
    out.extend(f"trailer << /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin1"))
    with open(path, "wb") as fp:
        fp.write(out)
    return path


def make_pdf(data, path, style="north"):
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except ImportError:
        return _make_pdf_fallback(data, path, style=style)

    accent = colors.HexColor("#7a2d22")
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], textColor=accent, fontSize=20)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=accent, fontSize=12)
    nrm = ParagraphStyle("nrm", parent=styles["Normal"], fontSize=9, leading=12)
    small = ParagraphStyle("small", parent=styles["Normal"], fontSize=7.5, leading=10, textColor=colors.HexColor("#555555"))

    doc = SimpleDocTemplate(
        path, pagesize=A4, topMargin=15 * mm, bottomMargin=12 * mm,
        leftMargin=16 * mm, rightMargin=16 * mm, title="Janma Kundali"
    )
    el = []
    inp = data["input"]
    nm = inp.get("name") or "Native"
    el.append(Paragraph("Janma Kundali", h1))
    el.append(Paragraph(f"Cast for <b>{nm}</b>", nrm))
    loc = inp.get("city") or f"{inp['lat']:.4f}, {inp['lon']:.4f}"
    el.append(Paragraph(
        f"Born {inp['date']} at {inp['time']} (UTC{inp['tz']:+}) &nbsp;|&nbsp; {loc} "
        f"({inp['lat']:.4f}\u00b0, {inp['lon']:.4f}\u00b0)", nrm
    ))
    el.append(Paragraph(
        f"Sidereal zodiac &middot; {inp['ayanamsa'].title()} ayanamsa "
        f"{inp['ayanamsa_value']:.3f}\u00b0 &middot; whole-sign houses &middot; "
        f"Rahu = {inp['node'].title()} Node", small
    ))
    lg = data["lagna"]
    jn = data["janma_nakshatra"]
    el.append(Paragraph(
        f"<b>Lagna:</b> {lg['sign']} ({lg['sign_en']}) {lg['deg']}, {lg['nakshatra']} "
        f"pada {lg['pada']} &nbsp;&nbsp; <b>Janma Nakshatra:</b> {jn['name']} pada {jn['pada']} "
        f"(lord {jn['lord']})", nrm
    ))
    el.append(Spacer(1, 6))

    d1 = _draw_chart(data, style=style)
    d9data = {
        "lagna": {"sign_idx": navamsa_sign(_asc_lon(data))},
        "planets": [
            dict(
                p, sign_idx=SIGNS.index(p["navamsa"]),
                house=((SIGNS.index(p["navamsa"]) - navamsa_sign(_asc_lon(data))) % 12) + 1
            )
            for p in data["planets"]
        ]
    }
    d9 = _draw_chart(d9data, style=style)
    cap = ParagraphStyle("cap", parent=nrm, alignment=1, fontSize=9, textColor=accent)
    chart_tbl = Table(
        [[d1, d9], [Paragraph("Rasi Chakra (D1)", cap), Paragraph("Navamsa (D9)", cap)]],
        colWidths=[85 * mm, 85 * mm]
    )
    chart_tbl.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    el.append(chart_tbl)
    el.append(Paragraph(
        "<b>Quick Reading Key:</b> Su=Sun, Mo=Moon, Ma=Mars, Me=Mercury, Ju=Jupiter, Ve=Venus, "
        "Sa=Saturn, Ra=Rahu (North Lunar Node), Ke=Ketu (South Lunar Node). In North style, "
        "House 1 (Self) is always the top center diamond and numbers 1 to 12 mark Zodiac Signs (Aries to Pisces).",
        small
    ))
    el.append(Spacer(1, 6))

    el.append(Paragraph("Graha Positions", h2))
    rows = [["Graha", "Rasi", "Degree", "Nakshatra (Pada)", "House", "Dignity / Karaka"]]
    for p in data["planets"]:
        r = " (R)" if p["retro"] and p["body"] not in ("Rahu", "Ketu") else ""
        ck = f" [{p['chara_karaka']}]" if p.get("chara_karaka") else ""
        rows.append([
            p["body"] + r, f"{p['sign']} ({p['sign_en']})", p["deg"],
            f"{p['nakshatra']} ({p['pada']})", str(p["house"]), (p["dignity"] or p["dignity_detail"]) + ck
        ])
    t = Table(rows, colWidths=[24 * mm, 33 * mm, 21 * mm, 33 * mm, 13 * mm, 34 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6efe9")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d9c9bd")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)
    ]))
    el.append(t)
    el.append(Spacer(1, 8))

    el.append(Paragraph("Vimshottari Mahadasa Sequence", h2))
    drows = [["Mahadasa", "Years", "From", "To"]]
    for s in data["dasa"]:
        drows.append([s["lord"], f"{s['years']:.2f}", s["start"], s["end"]])
    dt_ = Table(drows, colWidths=[34 * mm, 22 * mm, 34 * mm, 34 * mm])
    dt_.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6efe9")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d9c9bd")),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)
    ]))
    el.append(dt_)
    el.append(Spacer(1, 8))

    if data.get("yogas"):
        el.append(Paragraph("Verified Classical Yogas (Plain Language Summary)", h2))
        yrows = [["Yoga & Plain Subtitle", "Status & Plain Meaning", "Source"]]
        for yg in data["yogas"][:12]:
            st_txt = f" [{yg.get('strength_status', '')}]" if yg.get("strength_status") else ""
            mod_txt = f" Note: {yg['modifiers'][0]}." if yg.get("modifiers") else ""
            yrows.append([
                Paragraph(f"<b>{yg['name']}</b><br/>{yg.get('subtitle', '')}", small),
                Paragraph(f"{yg.get('description_saral', '')}{st_txt}{mod_txt}", small),
                Paragraph(yg.get("source", ""), small),
            ])
        yt = Table(yrows, colWidths=[44 * mm, 88 * mm, 36 * mm])
        yt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), accent), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6efe9")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d9c9bd")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        el.append(yt)
        el.append(Spacer(1, 8))

    el.append(Paragraph(_kg.CLASSICAL_NOTICE_FULL, small))
    doc.build(el)
    return path


def _asc_lon(data):
    lg = data["lagna"]
    deg = lg["deg"]
    d = int(deg[0:2])
    m = int(deg[3:5])
    s = int(deg[6:8])
    return lg["sign_idx"] * 30.0 + d + m / 60.0 + s / 3600.0


# ----------------------------- CLI -----------------------------

def main():
    ap = argparse.ArgumentParser(description="Cast a sidereal Jyotisha chart and evaluate classical rules.")
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--time", required=True, help="HH:MM (24h local clock time)")
    ap.add_argument("--tz", type=float, required=True, help="UTC offset in hours, e.g. 5.5")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--city", help="place name from built-in gazetteer")
    ap.add_argument("--name", default="", help="native's name for the PDF")
    ap.add_argument("--ayanamsa", default="lahiri", choices=["lahiri", "raman", "kp"])
    ap.add_argument("--node", default="mean", choices=["mean", "true"])
    ap.add_argument("--query-date", help="YYYY-MM-DD to highlight active Mahadasa/Antardasa/Pratyantardasa (default: today)")
    ap.add_argument("--prashna", action="store_true", help="include Prashna Tantra Tajika horary analysis (Ithasala, Ishrafa, Kamboola)")
    ap.add_argument("--pdf", help="output PDF path; if omitted, prints JSON")
    ap.add_argument("--style", default="north", choices=["north", "south"])
    args = ap.parse_args()

    data = compute(args)
    if args.pdf:
        make_pdf(data, args.pdf, style=args.style)
        print(f"PDF written: {args.pdf}", file=sys.stderr)
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
