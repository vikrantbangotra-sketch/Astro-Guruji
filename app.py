#!/usr/bin/env python3
"""
app.py  -  Gajkesari Full-Stack Prototype Server

Serves the mobile-first 5-Tab Gajkesari Prototype Web App and exposes deterministic
REST APIs backed by `scripts/cast_chart.py` and the 17 classical reference manuals in `references/`:

  GET  /                     -> Interactive Mobile App Shell (static/gajkesari.html & static/index.html)
  POST /api/chart            -> Computes full natal + Prashna + Vastu + Gochara analysis
  GET  /api/pdf              -> Generates & downloads A4 North/South Indian PDF Kundali
  POST /api/ask              -> Guru Ji Dual-Register (Saral / Shastra) Shastra Consultation Engine
  GET  /api/references       -> Lists & searches the 17 digested classical reference manuals
  GET  /api/acharyas         -> Returns verified human astrologer marketplace roster & pricing tiers
"""

import argparse
import base64
import concurrent.futures
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import tempfile
import time
import traceback
import urllib.parse
import urllib.request

import anyio

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(ROOT_DIR, "scripts"))
import cast_chart as cc

import db
import rate_limiter

_COPILOT_EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="gk-copilot")

SESSION_COOKIE_NAME = "gajkesari_sid"
OAUTH_STATE_COOKIE_NAME = "gajkesari_oauth_state"
_EPHEMERAL_OAUTH_SECRET = secrets.token_hex(32)
MOBILE_UA_RE = re.compile(r"(android|iphone|ipad|ipod|mobile|opera mini|iemobile)", re.IGNORECASE)
DEFAULT_ALLOWED_ORIGINS = {
    "https://thegajakesari.com",
    "https://www.thegajakesari.com",
    "capacitor://localhost",
    "ionic://localhost",
    "https://localhost",
    "http://localhost",
    "http://127.0.0.1:8765",
}


def _allowed_origins():
    extra = os.environ.get("ALLOWED_ORIGINS") or ""
    origins = set(DEFAULT_ALLOWED_ORIGINS)
    for item in extra.split(","):
        val = item.strip().rstrip("/")
        if val:
            origins.add(val)
    return origins


# ----------------------------- Transit (Gochara) & Vedha Engine -----------------------------

GOCHARA_FAVOURABLE = {
    "Sun":     {3: 9, 6: 12, 10: 4, 11: 5},
    "Moon":    {1: 5, 3: 9, 6: 12, 7: 2, 10: 4, 11: 8},
    "Mars":    {3: 12, 6: 9, 11: 5},
    "Mercury": {2: 5, 4: 3, 6: 9, 8: 1, 10: 8, 11: 12},
    "Jupiter": {2: 12, 5: 4, 7: 3, 9: 10, 11: 8},
    "Venus":   {1: 8, 2: 7, 3: 1, 4: 10, 5: 9, 8: 5, 9: 11, 11: 6, 12: 3},
    "Saturn":  {3: 12, 6: 9, 11: 5},
    "Rahu":    {3: 12, 6: 9, 11: 5},
    "Ketu":    {3: 12, 6: 9, 11: 5},
}


def compute_live_gochara(natal_data, transit_date=None, transit_time="12:00"):
    """Computes today's planetary transits (Gochara) from the Natal Moon with Vedha checks."""
    now = dt.datetime.now()
    t_date = transit_date or now.strftime("%Y-%m-%d")
    inp = natal_data["input"]

    t_args = argparse.Namespace(
        date=t_date, time=transit_time, tz=float(inp["tz"]),
        lat=float(inp["lat"]), lon=float(inp["lon"]),
        city=inp.get("city"), name="Transit",
        ayanamsa=inp.get("ayanamsa", "lahiri"),
        node=inp.get("node", "mean"),
        query_date=t_date, prashna=True, pdf=None, style="north"
    )
    t_chart = cc.compute(t_args)
    natal_moon_sign = next(p["sign_idx"] for p in natal_data["planets"] if p["body"] == "Moon")
    natal_lagna_sign = natal_data["lagna"]["sign_idx"]
    bav = natal_data["ashtakavarga"]["bhinnashtakavarga"]
    sav = natal_data["ashtakavarga"]["sarvashtakavarga_by_sign_idx"]

    transit_houses_from_moon = {}
    for tp in t_chart["planets"]:
        h_moon = ((tp["sign_idx"] - natal_moon_sign) % 12) + 1
        transit_houses_from_moon[tp["body"]] = h_moon

    transits = []
    for tp in t_chart["planets"]:
        nm = tp["body"]
        t_sign_idx = tp["sign_idx"]
        h_moon = transit_houses_from_moon[nm]
        h_lagna = ((t_sign_idx - natal_lagna_sign) % 12) + 1
        fav_map = GOCHARA_FAVOURABLE.get(nm, {})
        is_fav = h_moon in fav_map
        vedha_by = []
        if is_fav:
            vedha_house = fav_map[h_moon]
            for other_nm, other_hm in transit_houses_from_moon.items():
                if other_nm == nm or other_nm in ("Rahu", "Ketu"):
                    continue
                # Classical exceptions: Sun-Saturn and Moon-Mercury do not cause Vedha to each other
                if {nm, other_nm} == {"Sun", "Saturn"} or {nm, other_nm} == {"Moon", "Mercury"}:
                    continue
                if other_hm == vedha_house:
                    vedha_by.append(other_nm)

        bav_score = bav[nm]["by_sign_idx"][t_sign_idx] if nm in bav else None
        sav_score = sav[t_sign_idx]

        if is_fav and not vedha_by:
            status = "Favourable (Subha Gochara)"
            tone = "positive"
        elif is_fav and vedha_by:
            status = f"Obstructed by Vedha ({', '.join(vedha_by)} in House {fav_map[h_moon]} from Moon)"
            tone = "mixed"
        else:
            status = "Neutral / Requires Effort"
            tone = "neutral"

        # Check Sade Sati for Saturn
        sade_sati_note = ""
        if nm == "Saturn":
            if h_moon in (12, 1, 2):
                phase = {12: "Rising (1st Phase)", 1: "Peak (2nd Phase)", 2: "Setting (3rd Phase)"}[h_moon]
                sade_sati_note = f"Sade Sati Active — {phase}"
            elif h_moon in (4, 8):
                sade_sati_note = f"Dhaiya / Kantaka Sani (House {h_moon} from Moon)"

        transits.append({
            "body": nm,
            "transit_sign": tp["sign"],
            "transit_sign_en": tp["sign_en"],
            "transit_deg": tp["deg"],
            "retro": tp["retro"],
            "house_from_moon": h_moon,
            "house_from_lagna": h_lagna,
            "status": status,
            "tone": tone,
            "vedha_obstructors": vedha_by,
            "bav_bindus": bav_score,
            "sav_bindus": sav_score,
            "sade_sati_note": sade_sati_note,
        })

    return {
        "transit_date": t_date,
        "today_panchanga": t_chart["panchanga"],
        "transits": transits,
    }


import safety_guard

# ----------------------------- Guru Ji Dual-Register Consultation Engine -----------------------------

LONGEVITY_KEYWORDS = safety_guard.BLOCKED_INPUT_RE


def answer_guruji_question(question, register, chart_data):
    """
    Deterministic + Shastra-Grounded Dual-Register (Saral vs Shastra) Response Generator.
    Synthesizes the user's computed chart (`chart_data`) and the 18 reference manuals.
    """
    q = (question or "").strip()
    q_low = q.lower()
    is_saral = (register or "saral").lower() == "saral"

    # 0. Crisis intercept FIRST before touching chart data
    if safety_guard.check_crisis_input(q):
        return {
            "register": "saral" if is_saral else "shastra",
            "title": "Immediate Support Resources",
            "answer": safety_guard.CRISIS_RESPONSE_TEXT,
            "highlight_houses": [],
            "citations": [],
            "crisis_intercept": True,
        }

    # 1. Hard Honesty Guardrail: Death / Lifespan / Maraka / Medical / Pregnancy
    if safety_guard.check_blocked_topic_input(q):
        return {
            "register": "saral" if is_saral else "shastra",
            "title": "Gajkesari Zero Fear Charter",
            "answer": safety_guard.ZERO_FEAR_REFUSAL_SARAL if is_saral else safety_guard.ZERO_FEAR_REFUSAL_SHASTRA,
            "highlight_houses": [],
            "citations": ["references/sources-and-honesty.md", "SKILL.md"],
        }

    lg = chart_data["lagna"]
    jn = chart_data["janma_nakshatra"]
    p_map = {p["body"]: p for p in chart_data["planets"]}
    active_dasa = chart_data.get("active_dasa") or {}
    yogas = chart_data.get("yogas") or []
    ak_info = chart_data["jaimini"]["chara_karakas"]
    al_info = chart_data["arudha_padas"]["A1"]
    ul_info = chart_data["arudha_padas"]["A12"]
    sav_houses = chart_data["ashtakavarga"]["sarvashtakavarga_by_house"]

    # 2. Vastu / Chair / Desk / Bed / Direction Question (single unified block, word-boundary matched, chart-derived)
    if re.search(r"\b(vastu|vaastu|chair|desk|bed|sleep|direction|compass|stove|kitchen|locker|north|east|south|west|bedroom|study room|puja room)\b", q_low):
        vc = chart_data["vastu_compass"]
        ne = vc["directional_zones"]["NE"]
        e_z = vc["directional_zones"]["E"]
        n_z = vc["directional_zones"]["N"]
        ne_dig = ne.get("natal_dignity") or "balanced"
        ne_sav = ne.get("directional_sav_bindus")
        e_sav = e_z.get("directional_sav_bindus")
        if is_saral:
            return {
                "register": "saral",
                "title": "Personalized Vastu & Directional Guidance (Saral View)",
                "answer": (
                    f"For your work or study chair, face **North-East (45°)** or **East (90°)** with a solid wall behind you. "
                    f"In your computed chart, Jupiter (ruling North-East) sits in House {ne['natal_graha_house']} ({ne_dig}, "
                    f"Directional SAV {ne_sav} bindus) while East holds {e_sav} SAV bindus. "
                    "For your bed, point your head toward the **South (180°)** or **East (90°)**. "
                    "Open the **Vastu Compass tab** to align your furniture live."
                ),
                "highlight_houses": [1, 4, 10],
                "citations": ["Vastu Shastra & Natal Chart Synthesis"],
            }
        return {
            "register": "shastra",
            "title": "Vastu Purusha Mandala & Natal Directional Synthesis (Shastra View)",
            "answer": (
                f"1. **Ishanya (North-East, 45° — Ruled by Guru/Ishana):** In your chart, Guru sits in House {ne['natal_graha_house']} "
                f"({ne['natal_graha_sign']}, *{ne_dig}*, Vimsopaka {ne['vimsopaka_score_20']}/20, Directional SAV {ne_sav} bindus).\n"
                f"2. **Purva (East, 90° — Ruled by Ravi/Indra):** Directional SAV = {e_sav} bindus.\n"
                f"3. **Uttara (North, 0° — Ruled by Budha/Kubera):** Directional SAV = {n_z['directional_sav_bindus']} bindus. Ideal for commerce and safe/locker opening."
            ),
            "highlight_houses": [1, 4, 10],
            "citations": ["astronomy-philosophy-and-allied.md (Vastu Directions)", "vastu-shastra-complete.md"],
        }

    # 3. Career / Profession / Work / 10th House
    if any(k in q_low for k in ("career", "job", "profession", "work", "promotion", "business", "10th", "karma")):
        h10_sign_idx = (lg["sign_idx"] + 9) % 12
        h10_lord = cc.SIGN_LORDS[h10_sign_idx]
        p10 = p_map[h10_lord]
        d9_of_10_lord_sign = p10["navamsa"]
        d9_10_dispositor = cc.SIGN_LORDS[cc.SIGNS.index(d9_of_10_lord_sign)]
        h10_occ = [p["body"] for p in chart_data["planets"] if p["house"] == 10]
        h10_sav = sav_houses["House_10"]["bindus"]
        h11_sav = sav_houses["House_11"]["bindus"]
        d10_lagna = chart_data["vargas"]["D10"]["lagna"]["sign"]

        if is_saral:
            occ_txt = f"With {', '.join(h10_occ)} directly in your career house, you" if h10_occ else f"Through your career ruler {h10_lord}, you"
            return {
                "register": "saral",
                "title": "Your Career & Vocation Pattern (Saral View)",
                "answer": (
                    f"{occ_txt} naturally thrive in roles that value wisdom, structured guidance, and independent responsibility. "
                    f"Right now you are in the **{active_dasa.get('mahadasa', 'current')} – {active_dasa.get('antardasa', '')}** period "
                    f"(until {active_dasa.get('antardasa_end', '')}), which favors steady skill-building, teaching, advisory work, "
                    "and ethical leadership rather than impulsive jumps. Your career house carries a solid support score "
                    f"({h10_sav} points, rising to {h11_sav} points in your house of gains), suggesting that patient effort brings durable rewards. "
                    "Treat this as a traditional reflection on your strengths alongside your own practical career judgment."
                ),
                "highlight_houses": [10, 11, p10["house"]],
                "citations": ["Traditional Reading (Saral Mode)"],
            }
        return {
            "register": "shastra",
            "title": "Karmajeeva & Dasamsa (D10) Analysis (Shastra View)",
            "answer": (
                f"1. **10th Bhava & Lord from Lagna ({lg['sign']}):** The 10th house falls in **{cc.SIGNS[h10_sign_idx]}**, ruled by **{h10_lord}**, "
                f"which sits in House {p10['house']} ({p10['sign']}, *{p10['dignity_detail']}*, Vimsopaka {chart_data['vimsopaka_bala'][h10_lord]['score_out_of_20']}/20). "
                f"Occupants of the 10th: **{', '.join(h10_occ) if h10_occ else 'None'}**.\n"
                f"2. **Varahamihira's Karmajeeva Key (*Brihat Jataka* Ch. 10 & *Horasara* Ch. 22):** Your 10th lord {h10_lord} occupies "
                f"**{d9_of_10_lord_sign} Navamsa (D9)**, ruled by **{d9_10_dispositor}** — colouring your vocation with {d9_10_dispositor}'s analytical and advisory qualities.\n"
                f"3. **Dasamsa (D10) & Arudha Lagna (AL):** Your D10 Lagna rises in **{d10_lagna}**, and your *Arudha Lagna (AL)* sits in **{al_info['sign']}** (House {al_info['house_from_lagna']}).\n"
                f"4. **Ashtakavarga & Active Dasa:** House 10 holds **{h10_sav} SAV bindus** and House 11 (Laabha) holds **{h11_sav} bindus**. "
                f"You are running **{active_dasa.get('mahadasa')} Mahadasa → {active_dasa.get('antardasa')} Antardasa → {active_dasa.get('pratyantardasa')} Pratyantardasa**."
            ),
            "highlight_houses": [10, 11, p10["house"], al_info["house_from_lagna"]],
            "citations": ["Brihat Jataka Ch. 10 (Karmajeeva)", "Horasara Ch. 22", "BPHS Ch. 6 (D10 Dasamsa)", "Charak Ch. XXX (Ashtakavarga)"],
        }

    # 3. Marriage / Relationships / Spouse / 7th House / Upapada
    if any(k in q_low for k in ("marriage", "spouse", "partner", "love", "relationship", "wife", "husband", "7th", "upapada")):
        h7_sign_idx = (lg["sign_idx"] + 6) % 12
        h7_lord = cc.SIGN_LORDS[h7_sign_idx]
        p7 = p_map[h7_lord]
        ve = p_map["Venus"]
        d9_lagna = chart_data["vargas"]["D9"]["lagna"]["sign"]

        if is_saral:
            return {
                "register": "saral",
                "title": "Relationships & Partnership Harmony (Saral View)",
                "answer": (
                    f"In relationships, you value deep intellectual companionship, loyalty, and mutual respect over superficial glamour. "
                    f"Because your partnership ruler ({h7_lord}) sits in House {p7['house']} and Venus is in House {ve['house']} ({ve['sign']}), "
                    "you do best with a partner who is articulate, grounded, and communicative. When stress arises, avoid over-analyzing "
                    "or withdrawing into silence—warm, direct conversation keeps your bond thriving. "
                    "(This is a symbolic reflection from the tradition, never a fixed verdict on any real relationship.)"
                ),
                "highlight_houses": [7, p7["house"], ul_info["house_from_lagna"]],
                "citations": ["Traditional Reading (Saral Mode)"],
            }
        return {
            "register": "shastra",
            "title": "Kalatra Bhava (7th), Navamsa (D9) & Upapada (UL) Synthesis",
            "answer": (
                f"1. **7th Bhava & Lord:** From {lg['sign']} Lagna, the 7th house is **{cc.SIGNS[h7_sign_idx]}**, ruled by **{h7_lord}** "
                f"(placed in House {p7['house']}, {p7['sign']}, *{p7['dignity_detail']}*, combust={p7['combust']}).\n"
                f"2. **Kalatra Karaka (Venus) & Darakaraka (DK):** Natural karaka **Sukra (Venus)** occupies House {ve['house']} ({ve['sign']}, *{ve['dignity_detail']}*), "
                f"while your Jaimini *Darakaraka (DK)* is **{ak_info['seven_karaka_scheme'][-1]['planet']}**.\n"
                f"3. **Upapada Lagna (UL — BPHS Ch. 30 & Jaimini 1.4):** Your *Upapada (A12)* falls in **{ul_info['sign']}** (House {ul_info['house_from_lagna']}) "
                f"with occupants: **{', '.join(ul_info['occupants']) if ul_info['occupants'] else 'None'}**. The 2nd from UL is **{cc.SIGNS[(ul_info['sign_idx']+1)%12]}**.\n"
                f"4. **Navamsa (D9):** Your D9 Lagna rises in **{d9_lagna}**, where {h7_lord} occupies **{p7['navamsa']}**."
            ),
            "highlight_houses": [7, p7["house"], ve["house"], ul_info["house_from_lagna"]],
            "citations": ["BPHS Ch. 30 (Upapada)", "Jaimini Sutras 1.4", "Charak Ch. X (Navamsa)"],
        }

    # 4. Wealth / Finance / Dhana / 2nd & 11th Houses
    if any(k in q_low for k in ("wealth", "money", "finance", "income", "dhana", "rich", "2nd", "11th")):
        h2_lord = cc.SIGN_LORDS[(lg["sign_idx"] + 1) % 12]
        h11_lord = cc.SIGN_LORDS[(lg["sign_idx"] + 10) % 12]
        h2_sav = sav_houses["House_2"]["bindus"]
        h11_sav = sav_houses["House_11"]["bindus"]
        h12_sav = sav_houses["House_12"]["bindus"]

        if is_saral:
            return {
                "register": "saral",
                "title": "Financial Pattern & Resource Flow (Saral View)",
                "answer": (
                    f"Your chart shows steady, merit-earned financial stability rather than speculative windfalls. "
                    f"Your house of gains carries **{h11_sav} support points** compared to **{h12_sav} points** in expenditure, "
                    "which is a healthy classical cushion for long-term saving. Always rely on sound financial planning and professional advice for investments."
                ),
                "highlight_houses": [2, 11, 5, 9],
                "citations": ["Traditional Reading (Saral Mode)"],
            }
        return {
            "register": "shastra",
            "title": "Dhana Yogas, Hora (D2) & Arudha Ekadasha Analysis",
            "answer": (
                f"1. **Dhana & Laabha Lords:** 2nd lord **{h2_lord}** sits in House {p_map[h2_lord]['house']} ({p_map[h2_lord]['sign']}, *{p_map[h2_lord]['dignity_detail']}*) "
                f"and 11th lord **{h11_lord}** sits in House {p_map[h11_lord]['house']} ({p_map[h11_lord]['sign']}, *{p_map[h11_lord]['dignity_detail']}*).\n"
                f"2. **Ashtakavarga Gradient:** House 2 (Dhana) = **{h2_sav} bindus**, House 10 (Karma) = **{sav_houses['House_10']['bindus']} bindus**, "
                f"House 11 (Laabha) = **{h11_sav} bindus**, House 12 (Vyaya) = **{h12_sav} bindus**.\n"
                f"3. **11th & 12th from Arudha Lagna (*Jaimini Sutras* 1.3):** From AL ({al_info['sign']}), the 11th sign is **{cc.SIGNS[(al_info['sign_idx']+10)%12]}** (gains) "
                f"and the 12th sign is **{cc.SIGNS[(al_info['sign_idx']+11)%12]}** (expenditure)."
            ),
            "highlight_houses": [2, 11, p_map[h2_lord]["house"], p_map[h11_lord]["house"]],
            "citations": ["BPHS Ch. 41 (Dhana Yogas)", "Bhavartha Ratnakara Ch. 2", "Jaimini Sutras 1.3"],
        }

    # 6. Default Comprehensive Chart Overview (Lagna, Moon, Atmakaraka, Top Yogas, Active Dasa)
    top_yogas = ", ".join(y["name"] for y in yogas[:5]) if yogas else "Balanced foundational placements"
    ll = p_map[lg["lord"]]
    mo = p_map["Moon"]
    ak_planet = ak_info["atmakaraka"]
    kk = ak_info["karakamsa"]

    if is_saral:
        return {
            "register": "saral",
            "title": f"Overview of Your Sky ({lg['sign_en']} Ascendant, {mo['sign_en']} Moon)",
            "answer": (
                f"Welcome, child. You were born under **{lg['sign_en']} ({lg['sign']}) Ascendant** with your Moon in **{mo['sign_en']} ({jn['name']} star)**. "
                f"Your chart ruler **{lg['lord']}** is strongly placed in your {ll['house']}th house, giving you natural wisdom, integrity, and a love for teaching or guiding others. "
                f"Key strengths in your chart include **{top_yogas}**. "
                f"Currently, you are walking through the **{active_dasa.get('mahadasa', '')} – {active_dasa.get('antardasa', '')}** chapter "
                f"(until {active_dasa.get('antardasa_end', '')}), a fruitful time to combine intellect with structured mentorship. "
                "(Ask me about your career, relationships, dasha timing, or Vastu directions—or tap 'Shastra' at the top anytime you want me to teach you the full planetary reasoning!)"
            ),
            "highlight_houses": [1, ll["house"], mo["house"]],
            "citations": ["Traditional Reading (Saral Mode)"],
        }

    return {
        "register": "shastra",
        "title": f"Shastra Synthesis: {lg['sign']} Lagna, {jn['name']} Nakshatra",
        "answer": (
            f"1. **Lagna & Lagnesha:** **{lg['sign']} ({lg['sign_en']}) {lg['deg']}** rises in *{lg['nakshatra']}* pada {lg['pada']}. "
            f"Lagnesha **{lg['lord']}** occupies House {ll['house']} ({ll['sign']}, *{ll['dignity_detail']}*, Vimsopaka {chart_data['vimsopaka_bala'][lg['lord']]['score_out_of_20']}/20).\n"
            f"2. **Chandra & Janma Nakshatra:** Moon sits in House {mo['house']} (**{mo['sign']} {mo['deg']}**, *{jn['name']}* pada {jn['pada']}, lord {jn['lord']}, "
            f"Pushkara Navamsa={mo['pushkara_navamsa']}).\n"
            f"3. **Jaimini Atmakaraka & Karakamsa:** **{ak_planet}** is your *Atmakaraka (AK)*, placing your *Karakamsa* in **{kk['sign']}** (House {kk['house_in_d1']} of D1, House {kk['house_in_d9']} of D9). "
            f"*Arudha Lagna (AL)* is in **{al_info['sign']}** and *Upapada (UL)* is in **{ul_info['sign']}**.\n"
            f"4. **Verified Classical Yogas ({len(yogas)}):** {top_yogas}.\n"
            f"5. **Active Vimshottari Dasa:** **{active_dasa.get('mahadasa')} Mahadasa → {active_dasa.get('antardasa')} Antardasa → {active_dasa.get('pratyantardasa')} Pratyantardasa**."
        ),
        "highlight_houses": [1, ll["house"], mo["house"]],
        "citations": ["BPHS", "Brihat Jataka", "Saravali", "Jaimini Sutras", "Charak Elements of Vedic Astrology"],
    }


# ----------------------------- Reference Library Loader -----------------------------

def load_references_summary():
    ref_dir = os.path.join(ROOT_DIR, "references")
    items = []
    for fname in sorted(os.listdir(ref_dir)):
        if not fname.endswith(".md"):
            continue
        fpath = os.path.join(ref_dir, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            txt = f.read()
        lines = [ln.strip() for ln in txt.split("\n") if ln.strip()]
        title = lines[0].lstrip("# ").strip() if lines else fname
        headings = [ln.lstrip("# ").strip() for ln in lines if ln.startswith("## ")][:8]
        items.append({
            "file": fname,
            "title": title,
            "sections": headings,
            "size_kb": round(len(txt) / 1024.0, 1),
            "preview": "\n".join(lines[1:12]),
        })
    return items


# ----------------------------- Palm Reading (Hastarekha) Engine -----------------------------

PALM_RULES = [
    ("W1", "western", "head", "straight_across", "Cheiro associates a straight central head crease with practical reasoning. (Cheiro, Part I Ch. II)"),
    ("W2", "western", "head", "descends_moon", "Cheiro associates a head crease descending toward the Moon region with imagination. (Cheiro, Part I Ch. II)"),
    ("W3", "western", "head", "joined_life", "Cheiro notes that a shared initial segment of head and life creases is traditionally linked with caution in taking action. (Cheiro, Part I Ch. II)"),
    ("W4", "western", "head", "separated_life", "Cheiro notes that a clear initial separation between head and life creases is associated with independent initiative. (Cheiro, Part I Ch. II)"),
    ("W5", "western", "mars", "inner_arc", "Cheiro associates an inner arc following the life crease with support or resilience. (Cheiro, Part I Ch. IV)"),
    ("W6", "western", "fate", "rises_moon", "Cheiro associates a fate crease rising from the Moon region with the influence of other people on one's path. (Cheiro, Part I Ch. V)"),
    ("W7", "western", "fate", "rises_life", "Cheiro associates a fate crease rising from the life arc with family circumstances and one's path. (Cheiro, Part I Ch. V)"),
    ("W8", "western", "sun", "clear_ring", "Cheiro associates a clear sun track below the ring finger with recognition or creative expression. (Cheiro, Part I Ch. VI)"),
    ("W9", "western", "heart", "reaches_index", "Cheiro associates a heart crease reaching beneath the index finger with idealism in affection. (Cheiro, Part I Ch. VII)"),
    ("I1", "indian", "sign", "fish_closed", "K. C. Sen records an unambiguous closed fish emblem as a traditional symbol of prosperity. (Sen, The Fish)"),
    ("I2", "indian", "head", "clear_central", "Sen records the name Matri Rekha for this central crease, a maternal naming association without inferring about a relative. (Sen, Intro)"),
    ("I3", "indian", "heart", "clear_upper", "Sen records Ayu Rekha for this upper crease in one naming scheme; never remap it onto the thumb arc or estimate lifespan. (Sen, Intro)"),
    ("I4", "indian", "sign", "central_triangle", "Dale associates a closed central triangle bounded by life, head, and a Mercury track with wit and courage. (Dale, Plain of Mars)"),
]

MOUNT_TO_GRAHA = {
    "jupiter": "Jupiter",
    "saturn": "Saturn",
    "apollo": "Sun",
    "mercury": "Mercury",
    "mars": "Mars",
    "venus": "Venus",
    "moon": "Moon",
}


def evaluate_palm_reading(body):
    """Evaluate structured palm observations under scripts/hastarekha_rules.py."""
    for forbidden in ("image", "image_base64", "photo", "data_url"):
        if body.get(forbidden):
            raise ValueError("Raw palm images must stay on-device and are not accepted by /api/palm. Use /api/palm/scan for RAM-only detection.")

    import hastarekha_rules as hr

    mode = body.get("mode", "compare")
    if mode not in ("observe", "western", "indian", "compare"):
        mode = "compare"
    register = body.get("register", "saral")
    if register not in ("saral", "shastra"):
        register = "saral"
    dominant = body.get("dominant_hand", "right")
    if dominant not in ("left", "right"):
        dominant = "right"

    raw_palms = body.get("palms", [])
    if not isinstance(raw_palms, list) or not raw_palms:
        raise ValueError("Provide at least one structured palm entry in 'palms'.")

    out_palms = []
    all_comparison = []
    for idx, p in enumerate(raw_palms[:2]):
        img_id = str(p.get("image_id") or (idx + 1))
        side = p.get("side", "unknown")
        if side not in ("left", "right", "unknown"):
            side = "unknown"
        quality = p.get("quality", "ok")
        if quality not in ("ok", "partial", "retake"):
            quality = "partial"

        issues = [str(x)[:140] for x in (p.get("issues") or [])][:6]
        retake_advice = ""
        if quality != "ok":
            retake_advice = str(p.get("retake_advice") or "Use indirect daylight, keep the camera parallel to a relaxed open palm, and include fingertips through wrist.")

        findings = []
        readings = []
        comp_rows = []
        raw_findings = p.get("findings") or []

        if quality != "retake":
            for f_idx, f in enumerate(raw_findings[:18]):
                fid = str(f.get("id") or f"{img_id}{chr(97 + (f_idx % 26))}")
                feat = str(f.get("feature", "unclassified"))
                state = f.get("state", "visible")
                if state not in ("visible", "partial", "unclear", "not_seen"):
                    state = "unclear"
                conf = f.get("confidence", "medium")
                if conf not in ("high", "medium", "low"):
                    conf = "low"
                evidence = str(f.get("evidence", ""))[:260]
                tag = str(f.get("tag", ""))
                source_kind = str(f.get("source", "auto_cv"))
                findings.append({
                    "id": fid,
                    "feature": feat,
                    "state": state,
                    "confidence": conf,
                    "evidence": evidence,
                    "tag": tag,
                    "source": source_kind,
                })

            if mode != "observe":
                readings, comp_rows = hr.evaluate_findings_rules(findings, mode=mode, register=register, side=side)
                all_comparison.extend(comp_rows)

        out_palms.append({
            "image_id": img_id,
            "side": side,
            "quality": quality,
            "issues": issues,
            "retake_advice": retake_advice,
            "findings": findings,
            "readings": readings,
            "comparison": comp_rows,
        })

    # Optional Dual-Hand Comparison (Left vs Right)
    dual_hand_notes = None
    left_p = next((p for p in out_palms if p["side"] == "left"), None)
    right_p = next((p for p in out_palms if p["side"] == "right"), None)
    if left_p and right_p:
        dual_hand_notes = hr.compare_dual_hands(left_p, right_p, dominant=dominant)

    # Optional Combined Hastarekha + Jyotisha synthesis (never hides silently)
    combined = None
    combined_status = "disabled"
    chart_data = body.get("chart")
    selected_mounts = [str(m).lower() for m in (body.get("mounts") or []) if str(m).lower() in MOUNT_TO_GRAHA]
    if body.get("combined"):
        if isinstance(chart_data, dict) and chart_data.get("planets"):
            combined_status = "ok"
            raw_planets = chart_data["planets"]
            p_map = raw_planets if isinstance(raw_planets, dict) else {
                (pl.get("body") or pl.get("name")): pl
                for pl in raw_planets
                if isinstance(pl, dict) and (pl.get("body") or pl.get("name"))
            }
            dasa = chart_data.get("active_dasa", {})
            md = dasa.get("mahadasa")
            ad = dasa.get("antardasa")
            md_lbl = md.get("lord", "?") if isinstance(md, dict) else (str(md) if md else "?")
            ad_lbl = ad.get("lord", "?") if isinstance(ad, dict) else (str(ad) if ad else "?")
            parallel_notes = []
            for m_key in selected_mounts[:4]:
                graha = MOUNT_TO_GRAHA[m_key]
                pl = p_map.get(graha)
                if pl:
                    parallel_notes.append({
                        "mount": m_key.title(),
                        "graha": graha,
                        "natal_house": pl.get("house"),
                        "natal_sign": pl.get("sign"),
                        "dignity": pl.get("dignity_detail"),
                        "vimsopaka_bala": pl.get("vimsopaka_bala"),
                        "note": (
                            f"{m_key.title()} Mount observed alongside Natal {graha} in House {pl.get('house')} "
                            f"({pl.get('sign')}, {pl.get('dignity_detail')}). Presented as parallel symbolism."
                        ),
                    })
            combined = {
                "active_dasa": f"{md_lbl} / {ad_lbl}" if (md or ad) else "Not available",
                "lagna": chart_data.get("lagna", {}).get("sign"),
                "parallel_correlations": parallel_notes,
                "honesty_note": "Hastarekha and Jyotisha are presented as parallel traditional lenses; palm observations never alter natal Graha strength.",
            }
        else:
            combined_status = "needs_birth_chart"
            combined = {
                "message": "Add or select a birth profile to view your natal Lagna, Dasa, and planet correlations alongside your palm lines.",
            }

    # Build real Saral vs Shastra summary & answer the user's question directly
    first_readings = out_palms[0]["readings"] if out_palms else []
    question = str(body.get("question", "")).strip()
    question_answer = ""
    if question:
        q_low = question.lower()
        if safety_guard.check_crisis_input(question):
            question_answer = safety_guard.CRISIS_RESPONSE_TEXT
        elif safety_guard.check_blocked_topic_input(question):
            question_answer = safety_guard.ZERO_FEAR_REFUSAL_SARAL if register == "saral" else safety_guard.ZERO_FEAR_REFUSAL_SHASTRA
        elif first_readings:
            if any(k in q_low for k in ("career", "job", "work", "money", "finance", "business", "success")):
                relevant = [r for r in first_readings if any(w in (r["name"] + " " + r["text"]).lower() for w in ("fate", "sun", "head", "career", "practical", "initiative", "effort", "peer"))] or first_readings[:2]
                lead = "Looking strictly at the lines actually detected on your palm: " if register == "saral" else "Shastra synthesis grounded in confirmed palm landmarks for vocation and initiative: "
                question_answer = lead + " ".join(r["text"] for r in relevant[:2])
                if combined_status == "ok":
                    question_answer += f" In parallel, your chart is running {combined['active_dasa']} Dasa from {combined.get('lagna') or 'your'} Lagna."
            elif any(k in q_low for k in ("love", "marriage", "partner", "relationship", "heart", "family")):
                relevant = [r for r in first_readings if any(w in (r["name"] + " " + r["text"]).lower() for w in ("heart", "affection", "ideal", "life", "family", "emotion"))] or first_readings[:2]
                lead = "For relationships and emotional tendencies based on confirmed creases: " if register == "saral" else "Traditional Hridaya and associated crease synthesis: "
                question_answer = lead + " ".join(r["text"] for r in relevant[:2])
            else:
                question_answer = "Based on the high-confidence creases detected on your palm: " + " ".join(r["text"] for r in first_readings[:2])
        else:
            question_answer = (
                "I cannot answer that from your palm yet because no high-confidence creases were confirmed. "
                "Capture or upload a clear, well-lit open palm photo (or confirm visible creases manually) first."
            )

    if register == "saral":
        summary = (
            f"Found {len(first_readings)} grounded theme(s) from the clearly visible lines on your palm."
            if first_readings
            else "No high-confidence palm lines were confirmed yet. Capture a sharp, well-lit photo of your open palm to trace real creases."
        )
    else:
        summary = (
            f"Rule engine v{hr.RULE_VERSION} matched {len(first_readings)} classical rule(s) strictly from high-confidence visible findings (Cheiro, Benham, Dale, and K. C. Sen)."
            if first_readings
            else f"Rule engine v{hr.RULE_VERSION} withheld all interpretive rules because no high-confidence visible creases met the evidence threshold."
        )

    return {
        "version": hr.RULE_VERSION,
        "mode": mode,
        "register": register,
        "question": question,
        "question_answer": question_answer,
        "notice": "Traditional cultural symbolism for reflection and entertainment. Palm lines cannot establish personality, health, lifespan, or predict future events.",
        "palms": out_palms,
        "comparison": all_comparison,
        "dual_hand_comparison": dual_hand_notes,
        "combined_status": combined_status,
        "combined_jyotisha": combined,
        "summary": summary,
    }


# ----------------------------- HTTP Handler -----------------------------

# ----------------------------- FastAPI + Uvicorn ASGI Application -----------------------------

import asyncio
import io
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    RedirectResponse,
    StreamingResponse,
)

import acharya_service as acs
import llm_proxy


async def _ttl_sweeper_loop():
    """Periodic background retention sweeper (DPDP Act 2023) every 15 minutes."""
    while True:
        try:
            await asyncio.sleep(900)
            await anyio.to_thread.run_sync(db.expire_stale_consultations, 72)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            print(f"[app] TTL sweeper warning: {type(exc).__name__}", file=sys.stderr, flush=True)


@asynccontextmanager
async def _lifespan(_app):
    db.init_db()
    rate_limiter.validate_runtime_config()
    sweeper = asyncio.create_task(_ttl_sweeper_loop())
    try:
        yield
    finally:
        sweeper.cancel()
        try:
            await sweeper
        except asyncio.CancelledError:
            pass
        db.close_pool()


_IS_PROD = (os.environ.get("APP_ENV") or "").strip().lower() == "production"
api = FastAPI(
    title="Gajkesari",
    lifespan=_lifespan,
    docs_url=None if _IS_PROD else "/docs",
    redoc_url=None if _IS_PROD else "/redoc",
    openapi_url=None if _IS_PROD else "/openapi.json",
)
api.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(_allowed_origins()),
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@api.middleware("http")
async def _security_headers_middleware(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "geolocation=(), payment=(), usb=()")
    # Report-Only CSP in Wave 1 until Wave 4 self-hosts Tailwind & removes inline handlers
    resp.headers.setdefault(
        "Content-Security-Policy-Report-Only",
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; connect-src 'self' wss: https:; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; frame-ancestors 'none';",
    )
    return resp


def _is_https_req(request: Request):
    proto = (request.headers.get("x-forwarded-proto") or "").lower()
    return proto == "https" or request.url.scheme == "https" or bool(os.environ.get("FORCE_SECURE_COOKIES"))


def _get_session_token(request: Request):
    auth_hdr = (request.headers.get("authorization") or "").strip()
    if auth_hdr.lower().startswith("bearer "):
        tok = auth_hdr[7:].strip()
        if tok:
            return tok
    return request.cookies.get(SESSION_COOKIE_NAME)


def _current_user(request: Request):
    return db.get_user_by_session(_get_session_token(request))


def _require_user(request: Request):
    user = _current_user(request)
    if not user:
        return None, JSONResponse({"error": "Sign in required."}, status_code=401)
    return user, None


def _require_approved_acharya(request: Request):
    user, err = _require_user(request)
    if err:
        return None, None, err
    prof = db.get_acharya_profile(user["id"])
    if not prof:
        return None, None, JSONResponse({"error": "Acharya profile required. Apply at /acharya first."}, status_code=403)
    if prof["verification_status"] != "approved":
        return None, None, JSONResponse({"error": f"Acharya verification is {prof['verification_status']}."}, status_code=403)
    return user, prof, None


def _require_admin(request: Request):
    user, err = _require_user(request)
    if err:
        return None, err
    if not user.get("is_admin"):
        return None, JSONResponse({"error": "Admin privileges required."}, status_code=403)
    return user, None


def _attach_session_cookie(resp: Response, request: Request, token: str, max_age: int = 2592000):
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=max_age,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_https_req(request),
    )
    return resp


async def _read_json_obj(request: Request, max_bytes: int = 524288):
    cl_hdr = request.headers.get("content-length")
    if cl_hdr:
        try:
            if int(cl_hdr) > max_bytes:
                return None, JSONResponse({"error": f"Payload exceeds {max_bytes} byte limit."}, status_code=413)
        except ValueError:
            return None, JSONResponse({"error": "Invalid Content-Length header."}, status_code=400)
    chunks = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > max_bytes:
            return None, JSONResponse({"error": f"Payload exceeds {max_bytes} byte limit."}, status_code=413)
        chunks.append(chunk)
    raw = b"".join(chunks)
    if not raw or not raw.strip():
        return {}, None
    try:
        body = json.loads(raw.decode("utf-8"))
    except Exception:
        return None, JSONResponse({"error": "Malformed JSON body."}, status_code=400)
    if not isinstance(body, dict):
        return None, JSONResponse({"error": "JSON body must be an object."}, status_code=400)
    return body, None


@api.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception):
    traceback.print_exc()
    sys.stderr.flush()
    return JSONResponse({"error": "Internal server error."}, status_code=500)


# ----------------------------- Health, Assets & QR Code -----------------------------

@api.get("/livez")
async def livez():
    """Fast zero-DB liveness probe for load balancers and container orchestrators."""
    return {"status": "alive"}


@api.get("/readyz")
async def readyz():
    """Readiness probe verifying database connectivity."""
    try:
        ok = await anyio.to_thread.run_sync(db.check_db_ready)
        if ok:
            return {"status": "ready", "db": db.get_backend_name(), "pool": db.get_pool_status()}
    except Exception:
        pass
    return JSONResponse({"status": "not_ready"}, status_code=503)


@api.get("/health")
async def health():
    return {
        "status": "ok",
        "server": "fastapi-uvicorn",
        "db": db.get_backend_name(),
        "pool": db.get_pool_status(),
        "migrations": [m["version"] for m in db.list_applied_migrations()],
        "domain": os.environ.get("APP_DOMAIN", "https://thegajakesari.com"),
        "llm_providers": llm_proxy.get_provider_status(),
        "livekit_configured": bool(
            os.environ.get("LIVEKIT_URL") and os.environ.get("LIVEKIT_API_KEY") and os.environ.get("LIVEKIT_API_SECRET")
        ),
    }


@api.get("/favicon.ico")
async def favicon():
    svg_icon = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="16" fill="#0D1016"/>'
        '<circle cx="32" cy="32" r="11" fill="none" stroke="#E5C57B" stroke-width="2.6"/>'
        '<circle cx="32" cy="32" r="2.5" fill="#E5C57B"/>'
        '<path d="M32 7v7M32 50v7M7 32h7M50 32h7M14.3 14.3l5 5M44.7 44.7l5 5M49.7 14.3l-5 5M19.3 44.7l-5 5" '
        'fill="none" stroke="#E5C57B" stroke-width="2.4" stroke-linecap="round"/></svg>'
    )
    return Response(content=svg_icon, media_type="image/svg+xml")


@api.get("/api/qr")
async def generate_qr(target: str = "palm"):
    domain = (os.environ.get("APP_DOMAIN") or "https://thegajakesari.com").rstrip("/")
    t = (target or "palm").lower()
    if t == "vastu":
        url = f"{domain}/app#vastu"
    elif t == "acharya":
        url = f"{domain}/acharya"
    elif t == "app":
        url = f"{domain}/app"
    else:
        url = f"{domain}/app#palm"
    try:
        import segno
        qr = segno.make(url, error="m")
        buf = io.BytesIO()
        qr.save(buf, kind="svg", scale=4, border=1, dark="#E5C57B", light="#0D1016", xmldecl=False)
        return Response(content=buf.getvalue(), media_type="image/svg+xml")
    except Exception:
        fallback = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 40"><rect width="120" height="40" fill="#0D1016"/><text x="60" y="24" text-anchor="middle" fill="#E5C57B" font-size="10">{t}</text></svg>'
        return Response(content=fallback, media_type="image/svg+xml")


# ----------------------------- Page Routes (Website / Mobile App / Acharya Console) -----------------------------

@api.get("/app")
@api.get("/app/")
@api.get("/mobile")
@api.get("/gajkesari.html")
async def serve_mobile_app():
    return FileResponse(os.path.join(ROOT_DIR, "static", "index.html"), media_type="text/html; charset=utf-8")


@api.get("/acharya")
@api.get("/acharya/")
async def serve_acharya_console():
    return FileResponse(os.path.join(ROOT_DIR, "static", "acharya.html"), media_type="text/html; charset=utf-8")


def _rate_limit_or_429(request: Request, bucket: str, max_req: int, win_sec: int, identity: str | None = None):
    ident = identity or rate_limiter.get_client_ip(request)
    allowed, retry_after = rate_limiter.check_limit(bucket, ident, max_req, win_sec)
    if not allowed:
        return JSONResponse(
            {"error": f"Too many requests. Please try again in {retry_after} seconds."},
            status_code=429,
            headers={"Retry-After": str(retry_after)},
        )
    return None


@api.get("/static/css/{filename}")
async def serve_static_css(filename: str):
    safe = os.path.basename(filename)
    if not safe.endswith(".css"):
        return JSONResponse({"error": "Not found."}, status_code=404)
    fpath = os.path.join(ROOT_DIR, "static", "css", safe)
    if not os.path.isfile(fpath):
        return JSONResponse({"error": "Not found."}, status_code=404)
    return FileResponse(fpath, media_type="text/css; charset=utf-8", headers={"Cache-Control": "public, max-age=86400"})


@api.get("/static/vendor/{filename}")
async def serve_static_vendor(filename: str):
    safe = os.path.basename(filename)
    if not safe.endswith(".js"):
        return JSONResponse({"error": "Not found."}, status_code=404)
    fpath = os.path.join(ROOT_DIR, "static", "vendor", safe)
    if not os.path.isfile(fpath):
        return JSONResponse({"error": "Not found."}, status_code=404)
    return FileResponse(fpath, media_type="application/javascript; charset=utf-8", headers={"Cache-Control": "public, max-age=86400"})


_MEDIAPIPE_MEDIA_TYPES = {
    ".mjs": "application/javascript; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".wasm": "application/wasm",
    ".task": "application/octet-stream",
}


@api.get("/static/vendor/mediapipe/{relpath:path}")
async def serve_mediapipe_asset(relpath: str):
    ext = os.path.splitext(relpath)[1].lower()
    media_type = _MEDIAPIPE_MEDIA_TYPES.get(ext)
    if not media_type or ".." in relpath or "\\" in relpath:
        return JSONResponse({"error": "Not found."}, status_code=404)
    base_dir = os.path.realpath(os.path.join(ROOT_DIR, "static", "vendor", "mediapipe"))
    target = os.path.realpath(os.path.join(base_dir, relpath))
    if not target.startswith(base_dir + os.sep) or not os.path.isfile(target):
        return JSONResponse({"error": "Not found."}, status_code=404)
    return FileResponse(target, media_type=media_type, headers={"Cache-Control": "public, max-age=604800"})


_SANCTUM_MEDIA_TYPES = {
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
}


@api.get("/static/assets/sanctum/{filename}")
async def serve_sanctum_asset(filename: str):
    safe = os.path.basename(filename)
    ext = os.path.splitext(safe)[1].lower()
    media_type = _SANCTUM_MEDIA_TYPES.get(ext)
    if not media_type:
        return JSONResponse({"error": "Not found."}, status_code=404)
    fpath = os.path.join(ROOT_DIR, "static", "assets", "sanctum", safe)
    if not os.path.isfile(fpath):
        return JSONResponse({"error": "Not found."}, status_code=404)
    return FileResponse(fpath, media_type=media_type, headers={"Cache-Control": "public, max-age=604800"})


@api.get("/privacy")
@api.get("/terms")
@api.get("/refund")
@api.get("/contact")
@api.get("/grievance")
async def serve_legal_pages():
    return FileResponse(os.path.join(ROOT_DIR, "static", "legal.html"), media_type="text/html; charset=utf-8")


@api.get("/")
@api.get("/index.html")
@api.get("/website")
async def serve_website(request: Request, view: str = ""):
    ua = request.headers.get("user-agent") or ""
    vp = (view or "").lower()
    if request.url.path != "/website" and (vp == "app" or (vp != "desktop" and MOBILE_UA_RE.search(ua))):
        return RedirectResponse(url="/app", status_code=302, headers={"Vary": "User-Agent"})
    web_path = os.path.join(ROOT_DIR, "static", "website.html")
    if not os.path.exists(web_path):
        web_path = os.path.join(ROOT_DIR, "static", "index.html")
    return FileResponse(web_path, media_type="text/html; charset=utf-8", headers={"Vary": "User-Agent"})


# ----------------------------- Auth & Cloud Sync APIs -----------------------------

@api.get("/api/auth/me")
async def auth_me(request: Request):
    user = _current_user(request)
    if not user:
        return {"authenticated": False}
    state = db.get_full_user_state(user["id"])
    if not state:
        return {"authenticated": False}
    ach_prof = db.get_acharya_profile(user["id"])
    if ach_prof:
        state["acharya_profile"] = ach_prof
    return state


@api.post("/api/auth/register")
async def auth_register(request: Request):
    rl = _rate_limit_or_429(request, "auth_register", 10, 3600)
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    try:
        user = await anyio.to_thread.run_sync(
            lambda: db.create_user(
                email=body.get("email"),
                password=body.get("password"),
                display_name=body.get("display_name") or body.get("name") or "",
            )
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    imported = None
    if isinstance(body.get("guest_bundle"), dict):
        try:
            imported = db.import_guest_bundle(user["id"], body["guest_bundle"])
        except ValueError:
            imported = {"profiles": 0, "palms": 0, "vastu_maps": 0}
    token, exp = db.create_session(user["id"])
    state = db.get_full_user_state(user["id"])
    state["access_token"] = token
    state["token_type"] = "Bearer"
    state["expires_at"] = exp
    if imported is not None:
        state["imported"] = imported
    resp = JSONResponse(state)
    return _attach_session_cookie(resp, request, token)


@api.post("/api/auth/login")
async def auth_login(request: Request):
    rl = _rate_limit_or_429(request, "auth_login", 15, 300)
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    email_raw = body.get("email")
    client_ip = rate_limiter.get_client_ip(request)
    ok_bo, retry_bo = rate_limiter.check_login_backoff(email_raw, client_ip=client_ip)
    if not ok_bo:
        return JSONResponse(
            {"error": f"Too many failed sign-in attempts. Please wait {retry_bo} seconds."},
            status_code=429,
            headers={"Retry-After": str(retry_bo)},
        )
    user, token, exp = await anyio.to_thread.run_sync(
        db.authenticate_and_create_session, email_raw, body.get("password")
    )
    if not user or not token:
        rate_limiter.record_login_failure(email_raw, client_ip=client_ip)
        return JSONResponse({"error": "Invalid email or password."}, status_code=401)
    rate_limiter.clear_login_failures(email_raw, client_ip=client_ip)
    imported = None
    if isinstance(body.get("guest_bundle"), dict):
        try:
            imported = db.import_guest_bundle(user["id"], body["guest_bundle"])
        except ValueError:
            imported = {"profiles": 0, "palms": 0, "vastu_maps": 0}
    state = db.get_full_user_state(user["id"])
    state["access_token"] = token
    state["token_type"] = "Bearer"
    state["expires_at"] = exp
    ach_prof = db.get_acharya_profile(user["id"])
    if ach_prof:
        state["acharya_profile"] = ach_prof
    if imported is not None:
        state["imported"] = imported
    resp = JSONResponse(state)
    return _attach_session_cookie(resp, request, token)


@api.post("/api/auth/logout")
async def auth_logout(request: Request):
    db.revoke_session(_get_session_token(request))
    resp = JSONResponse({"authenticated": False})
    return _attach_session_cookie(resp, request, "", max_age=0)


# ----------------------------- Google OAuth 2.0 + PKCE -----------------------------

_SAFE_OAUTH_NEXT_RE = re.compile(r"^(/|/app|/website|/acharya)(#[a-z0-9_-]{1,32})?$", re.IGNORECASE)


def _is_production_env() -> bool:
    return (os.environ.get("APP_ENV") or "").strip().lower() == "production"


def _google_oauth_config():
    cid = (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()
    csec = (os.environ.get("GOOGLE_CLIENT_SECRET") or "").strip()
    if not cid or not csec:
        return "", ""
    if _is_production_env():
        sess_sec = (os.environ.get("SESSION_SECRET") or "").strip()
        redir = (os.environ.get("GOOGLE_REDIRECT_URI") or "").strip()
        if not sess_sec or not redir.startswith("https://"):
            print(
                "[app] WARNING: Google OAuth disabled in production because SESSION_SECRET or https:// GOOGLE_REDIRECT_URI is missing.",
                file=sys.stderr,
                flush=True,
            )
            return "", ""
    return cid, csec


def _safe_oauth_next(raw_next: str) -> str:
    val = str(raw_next or "").strip()
    if _SAFE_OAUTH_NEXT_RE.match(val):
        return val
    return "/app"


def _oauth_state_secret() -> bytes:
    raw = (
        os.environ.get("SESSION_SECRET")
        or os.environ.get("GOOGLE_CLIENT_SECRET")
        or _EPHEMERAL_OAUTH_SECRET
    )
    return hashlib.sha256(f"gk-oauth-state:{raw}".encode()).digest()


def _sign_oauth_state(payload: dict) -> str:
    body = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ).decode("ascii").rstrip("=")
    sig = hmac.new(_oauth_state_secret(), body.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def _verify_oauth_state(raw_cookie: str):
    if not raw_cookie or "." not in raw_cookie:
        return None
    body, sig = raw_cookie.rsplit(".", 1)
    expected = hmac.new(_oauth_state_secret(), body.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        pad = "=" * (-len(body) % 4)
        data = json.loads(base64.urlsafe_b64decode(body + pad).decode("utf-8"))
        if not isinstance(data, dict) or float(data.get("exp") or 0) < time.time():
            return None
        return data
    except Exception:
        return None


def _google_redirect_uri(request: Request) -> str:
    explicit = (os.environ.get("GOOGLE_REDIRECT_URI") or "").strip()
    if explicit:
        return explicit
    if _is_production_env():
        domain = (os.environ.get("APP_DOMAIN") or "https://thegajakesari.com").rstrip("/")
        return f"{domain}/api/auth/google/callback"
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "http").split(",")[0].strip()
    host = (request.headers.get("host") or request.url.netloc or "").split(",")[0].strip()
    if host:
        return f"{proto}://{host}/api/auth/google/callback"
    domain = (os.environ.get("APP_DOMAIN") or "https://thegajakesari.com").rstrip("/")
    return f"{domain}/api/auth/google/callback"


def _exchange_google_code(code: str, code_verifier: str, redirect_uri: str, client_id: str, client_secret: str) -> dict:
    form = urllib.parse.urlencode({
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,
    }).encode("utf-8")
    tok_req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=form,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(tok_req, timeout=12) as resp:
        tok_data = json.loads(resp.read().decode("utf-8"))
    access_token = str(tok_data.get("access_token") or "").strip()
    if not access_token:
        raise ValueError("Google token exchange did not return an access token.")
    ui_req = urllib.request.Request(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )
    with urllib.request.urlopen(ui_req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _redirect_with_auth_error(next_path: str, err_code: str, request: Request) -> RedirectResponse:
    base = next_path.split("#", 1)[0]
    frag = "#" + next_path.split("#", 1)[1] if "#" in next_path else ""
    sep = "&" if "?" in base else "?"
    resp = RedirectResponse(url=f"{base}{sep}auth_error={urllib.parse.quote(err_code)}{frag}", status_code=302)
    resp.set_cookie(
        key=OAUTH_STATE_COOKIE_NAME,
        value="",
        max_age=0,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_https_req(request),
    )
    return resp


@api.get("/api/auth/config")
async def auth_config():
    cid, csec = _google_oauth_config()
    return {
        "google_enabled": bool(cid and csec),
        "google_start_url": "/api/auth/google/start",
    }


@api.get("/api/auth/google/start")
async def auth_google_start(request: Request, next: str = "/app"):
    rl = _rate_limit_or_429(request, "auth_google_start", 25, 300)
    if rl:
        return rl
    safe_next = _safe_oauth_next(next)
    cid, csec = _google_oauth_config()
    if not cid or not csec:
        return _redirect_with_auth_error(safe_next, "google_not_configured", request)

    state = secrets.token_urlsafe(24)
    code_verifier = secrets.token_urlsafe(48)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode("ascii")).digest()
    ).decode("ascii").rstrip("=")
    redirect_uri = _google_redirect_uri(request)

    params = urllib.parse.urlencode({
        "client_id": cid,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    })
    signed_state = _sign_oauth_state({
        "state": state,
        "verifier": code_verifier,
        "next": safe_next,
        "redirect_uri": redirect_uri,
        "exp": time.time() + 600,
    })
    resp = RedirectResponse(url=f"https://accounts.google.com/o/oauth2/v2/auth?{params}", status_code=302)
    resp.set_cookie(
        key=OAUTH_STATE_COOKIE_NAME,
        value=signed_state,
        max_age=600,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_https_req(request),
    )
    return resp


@api.get("/api/auth/google/callback")
async def auth_google_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    rl = _rate_limit_or_429(request, "auth_google_callback", 25, 300)
    if rl:
        return rl
    saved = _verify_oauth_state(request.cookies.get(OAUTH_STATE_COOKIE_NAME) or "")
    safe_next = _safe_oauth_next(saved.get("next") if saved else "/app")

    if error:
        return _redirect_with_auth_error(safe_next, "google_cancelled", request)
    if not saved or not state or not hmac.compare_digest(str(saved.get("state") or ""), str(state)):
        return _redirect_with_auth_error(safe_next, "google_state_invalid", request)
    if not code:
        return _redirect_with_auth_error(safe_next, "google_code_missing", request)

    cid, csec = _google_oauth_config()
    if not cid or not csec:
        return _redirect_with_auth_error(safe_next, "google_not_configured", request)

    redirect_uri = str(saved.get("redirect_uri") or _google_redirect_uri(request))
    code_verifier = str(saved.get("verifier") or "")
    try:
        userinfo = await anyio.to_thread.run_sync(
            _exchange_google_code, code, code_verifier, redirect_uri, cid, csec
        )
        if userinfo.get("email_verified") is not True:
            return _redirect_with_auth_error(safe_next, "google_email_unverified", request)
        user = await anyio.to_thread.run_sync(
            lambda: db.upsert_oauth_user(
                provider="google",
                provider_sub=userinfo.get("sub"),
                email=userinfo.get("email"),
                display_name=userinfo.get("name") or userinfo.get("given_name") or "",
                avatar_url=userinfo.get("picture") or "",
            )
        )
    except Exception:
        return _redirect_with_auth_error(safe_next, "google_auth_failed", request)

    token, _exp = db.create_session(user["id"])
    resp = RedirectResponse(url=safe_next, status_code=302)
    resp.set_cookie(
        key=OAUTH_STATE_COOKIE_NAME,
        value="",
        max_age=0,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_https_req(request),
    )
    return _attach_session_cookie(resp, request, token)


@api.get("/api/account/export")
async def account_export(request: Request):
    user, err = _require_user(request)
    if err:
        return err
    payload = db.export_user_data(user["id"])
    return JSONResponse(
        payload,
        headers={"Content-Disposition": 'attachment; filename="gajkesari_account_export.json"'},
    )


@api.delete("/api/account")
async def account_delete(request: Request):
    user, err = _require_user(request)
    if err:
        return err
    db.delete_user_account(user["id"])
    resp = JSONResponse({"deleted": True})
    return _attach_session_cookie(resp, request, "", max_age=0)


@api.post("/api/profiles")
async def profiles_upsert(request: Request):
    user, err = _require_user(request)
    if err:
        return err
    body, jerr = await _read_json_obj(request)
    if jerr:
        return jerr
    try:
        saved = db.upsert_profile(user["id"], body)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"profile": saved, "profiles": db.list_profiles(user["id"])}


@api.delete("/api/profiles/{profile_id}")
async def profiles_delete(profile_id: str, request: Request):
    user, err = _require_user(request)
    if err:
        return err
    ok = db.delete_profile(user["id"], profile_id)
    return JSONResponse({"deleted": ok, "profiles": db.list_profiles(user["id"])}, status_code=200 if ok else 404)


@api.post("/api/palms/sync")
async def palms_sync(request: Request):
    user, err = _require_user(request)
    if err:
        return err
    body, jerr = await _read_json_obj(request)
    if jerr:
        return jerr
    try:
        saved = db.upsert_palm_record(user["id"], body)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"record": saved, "palm_records": db.list_palm_records(user["id"])}


@api.delete("/api/palms/{rec_id}")
async def palms_delete(rec_id: str, request: Request):
    user, err = _require_user(request)
    if err:
        return err
    ok = db.delete_palm_record(user["id"], rec_id)
    return JSONResponse({"deleted": ok, "palm_records": db.list_palm_records(user["id"])}, status_code=200 if ok else 404)


@api.post("/api/vastu/maps")
async def vastu_maps_upsert(request: Request):
    user, err = _require_user(request)
    if err:
        return err
    body, jerr = await _read_json_obj(request)
    if jerr:
        return jerr
    try:
        saved = db.upsert_vastu_map(user["id"], body)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"map": saved, "vastu_maps": db.list_vastu_maps(user["id"])}


@api.delete("/api/vastu/maps/{map_id}")
async def vastu_maps_delete(map_id: str, request: Request):
    user, err = _require_user(request)
    if err:
        return err
    ok = db.delete_vastu_map(user["id"], map_id)
    return JSONResponse({"deleted": ok, "vastu_maps": db.list_vastu_maps(user["id"])}, status_code=200 if ok else 404)


# ----------------------------- Core Astrology, Muhurat, Palm, Vastu, MCP & Agent APIs -----------------------------

@api.get("/api/vastu/items")
async def vastu_items():
    import vastu_engine as ve
    return ve.get_vastu_catalog()


@api.get("/api/references")
async def references_list():
    return {"references": load_references_summary()}


@api.get("/api/mcp/tools")
async def mcp_tools_list(request: Request):
    _, err = _require_user(request)
    if err:
        return err
    import mcp_server
    return {"tools": mcp_server.MCP_TOOLS, "resources": mcp_server.list_resources()}


@api.get("/api/pdf")
async def pdf_download_get_deprecated():
    return JSONResponse(
        {"error": "Use POST /api/pdf with a JSON body so birth details are never logged in URLs."},
        status_code=405,
    )


@api.post("/api/pdf")
async def pdf_download_post(request: Request):
    rl = _rate_limit_or_429(request, "pdf", 15, 60)
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    date_s = str(body.get("date") or "").strip()
    time_s = str(body.get("time") or "").strip()
    if not date_s or not time_s:
        return JSONResponse({"error": "Provide 'date' and 'time' in request body for PDF."}, status_code=400)
    city_s = str(body.get("city") or "Delhi").strip()
    name_s = str(body.get("name") or "Seeker").strip()[:60]
    style_s = "south" if str(body.get("style") or "north").lower() == "south" else "north"
    ayan_s = str(body.get("ayanamsa") or "lahiri").lower()
    try:
        tz_val = float(body.get("tz", 5.5))
    except (TypeError, ValueError):
        return JSONResponse({"error": "Invalid timezone offset."}, status_code=400)
    args = argparse.Namespace(
        date=date_s, time=time_s, tz=tz_val, lat=body.get("lat"), lon=body.get("lon"),
        city=city_s, name=name_s, ayanamsa=ayan_s, node="mean",
        query_date=None, prashna=False, pdf=None, style=style_s,
    )

    def _build_pdf_bytes():
        data = cc.compute(args)
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
            tmp_pdf = tf.name
        try:
            cc.make_pdf(data, tmp_pdf, style=style_s)
            with open(tmp_pdf, "rb") as fp:
                return fp.read()
        finally:
            if os.path.exists(tmp_pdf):
                os.remove(tmp_pdf)

    try:
        pdf_bytes = await anyio.to_thread.run_sync(_build_pdf_bytes)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    safe_name = re.sub(r"[^A-Za-z0-9_-]", "_", name_s)[:40] or "Seeker"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Kundali_{safe_name}.pdf"'},
    )


@api.post("/api/chart")
async def cast_chart_api(request: Request):
    rl = _rate_limit_or_429(request, "chart", 30, 60)
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    date_s = body.get("date")
    time_s = body.get("time")
    if not date_s or not time_s:
        return JSONResponse({"error": "Provide 'date' and 'time' in birth profile."}, status_code=400)
    tz_val = float(body.get("tz", 5.5))
    city_s = body.get("city") or "Delhi"
    lat_val = body.get("lat")
    lon_val = body.get("lon")
    city_raw = (city_s or "").strip()
    city_resolved = True
    city_warning = ""
    if city_raw and city_raw.lower() in cc.CITIES:
        lat_val, lon_val = None, None
    elif lat_val is None or lon_val is None:
        city_resolved = False
        city_warning = f"City '{city_raw}' was not found in the offline gazetteer; fell back to Delhi coordinates."
        city_s = "Delhi"
    args = argparse.Namespace(
        date=date_s, time=time_s, tz=tz_val,
        lat=float(lat_val) if lat_val is not None else None,
        lon=float(lon_val) if lon_val is not None else None,
        city=city_s, name=body.get("name", "Seeker"),
        ayanamsa=body.get("ayanamsa", "lahiri"),
        node=body.get("node", "mean"),
        query_date=body.get("query_date"),
        prashna=True, pdf=None, style=body.get("style", "north"),
    )

    def _compute_all():
        cd = cc.compute(args)
        cd["city_resolved"] = city_resolved
        if city_warning:
            cd["city_warning"] = city_warning
        cd["gochara"] = compute_live_gochara(cd)
        return cd

    try:
        return await anyio.to_thread.run_sync(_compute_all)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


@api.post("/api/ask")
@api.post("/api/agent")
async def agent_api(request: Request):
    import agent_engine
    auth_user = await anyio.to_thread.run_sync(_current_user, request)
    rl = _rate_limit_or_429(
        request,
        "agent_ask",
        40 if auth_user else 20,
        60,
        identity=f"u:{auth_user['id']}" if auth_user else None,
    )
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    return await anyio.to_thread.run_sync(
        lambda: agent_engine.run_server_agent(
            question=body.get("question", ""),
            register=body.get("register", "saral"),
            chart_data=body.get("chart"),
            city=body.get("city", "Delhi"),
            palm_payload=body.get("palm"),
            history=body.get("history"),
            ui_context=body.get("ui_context"),
            auth_user_id=auth_user["id"] if auth_user else None,
        )
    )


@api.post("/api/gochara")
async def gochara_api(request: Request):
    rl = _rate_limit_or_429(request, "gochara", 30, 60)
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    chart_data = body.get("chart")
    if not chart_data:
        return JSONResponse({"error": "Provide 'chart' object for Gochara."}, status_code=400)
    return await anyio.to_thread.run_sync(
        lambda: compute_live_gochara(chart_data, transit_date=body.get("date"), transit_time=body.get("time", "12:00"))
    )


@api.post("/api/mcp/call")
async def mcp_call_api(request: Request):
    import mcp_server
    user, err = await anyio.to_thread.run_sync(_require_user, request)
    if err:
        return err
    rl = _rate_limit_or_429(request, "mcp_call", 40, 60, identity=f"u:{user['id']}")
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    t_name = body.get("tool") or body.get("name")
    t_args = body.get("arguments") or {}
    try:
        res = await anyio.to_thread.run_sync(lambda: mcp_server.call_tool(t_name, t_args, auth_user_id=user["id"]))
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"tool": t_name, "result": res}


@api.post("/mcp")
async def mcp_jsonrpc(request: Request):
    import mcp_server
    user, err = await anyio.to_thread.run_sync(_require_user, request)
    if err:
        return err
    rl = _rate_limit_or_429(request, "mcp_rpc", 40, 60, identity=f"u:{user['id']}")
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    rpc_resp = await anyio.to_thread.run_sync(
        lambda: mcp_server.handle_jsonrpc(body, auth_user_id=user["id"], require_auth_for_resources=True)
    )
    if rpc_resp is None:
        return Response(status_code=204)
    return rpc_resp


@api.post("/api/matchmaking")
async def matchmaking_api(request: Request):
    """Compute deterministic Kundali Milan (36 Guna Ashtakoota, Manglik + Parihara, D1/D9 synastry, and 5 pillar synthesis)."""
    from scripts.matchmaking_engine import compute_matchmaking
    rl = _rate_limit_or_429(request, "matchmaking", 30, 60)
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    bride = body.get("bride")
    groom = body.get("groom")
    if not isinstance(bride, dict) or not isinstance(groom, dict):
        return JSONResponse({"error": "Provide both 'bride' and 'groom' birth profiles."}, status_code=400)
    ayanamsa = str(body.get("ayanamsa") or "lahiri").lower()
    if ayanamsa not in ("lahiri", "raman", "kp"):
        ayanamsa = "lahiri"
    try:
        return await anyio.to_thread.run_sync(
            lambda: compute_matchmaking(bride=bride, groom=groom, ayanamsa=ayanamsa)
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except (TypeError, OverflowError):
        return JSONResponse({"error": "Invalid birth date, time, or time zone for matchmaking."}, status_code=400)


@api.post("/api/muhurta")
async def muhurta_api(request: Request):
    rl = _rate_limit_or_429(request, "muhurta", 60, 60)
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    try:
        # "tz" says how to read date/time: a number is a UTC offset (e.g. the browser's), null means
        # "already in the city's local time". The engine always answers in the city's own time.
        tz_val = float(body["tz"]) if body.get("tz") is not None else (None if "tz" in body else 5.5)
        now_at_tz = dt.datetime.now(dt.UTC).replace(tzinfo=None) + dt.timedelta(hours=tz_val if tz_val is not None and abs(tz_val) <= 14 else 5.5)
        date_s = str(body.get("date") or now_at_tz.strftime("%Y-%m-%d"))
        time_s = str(body.get("time") or now_at_tz.strftime("%H:%M"))
        return await anyio.to_thread.run_sync(
            lambda: cc.compute_muhurta(
                date_str=date_s,
                time_str=time_s,
                tz_hours=tz_val,
                lat=float(body["lat"]) if body.get("lat") is not None else None,
                lon=float(body["lon"]) if body.get("lon") is not None else None,
                city=str(body.get("city") or "Delhi"),
                activity=str(body.get("activity") or "general"),
                ayanamsa=str(body.get("ayanamsa") or "lahiri"),
                natal_moon_lon=float(body["natal_moon_lon"]) if body.get("natal_moon_lon") is not None else None,
            )
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except (TypeError, OverflowError):
        return JSONResponse({"error": "Invalid date, time, time zone or coordinates."}, status_code=400)


@api.post("/api/palm/scan")
async def palm_scan_api(request: Request):
    import palm_vision as pv
    rl = _rate_limit_or_429(request, "palm_scan", 12, 60)
    if rl:
        return rl
    body, err = await _read_json_obj(request, max_bytes=6291456)
    if err:
        return err
    image_b64 = body.get("image") or body.get("data_url") or ""
    frames_b64 = body.get("frames") if isinstance(body.get("frames"), list) else None
    landmarks = body.get("landmarks") if "landmarks" in body else None
    handedness = body.get("handedness") if isinstance(body.get("handedness"), str) else None
    try:
        return await anyio.to_thread.run_sync(
            lambda: pv.analyze_palm_image(
                image_b64=image_b64,
                side=str(body.get("side") or "unknown"),
                existing_palms=body.get("existing_palms") or [],
                return_enhanced=bool(body.get("return_enhanced", True)),
                frames_b64=frames_b64,
                landmarks=landmarks,
                handedness=handedness,
            )
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


@api.post("/api/vastu")
async def vastu_api(request: Request):
    import vastu_engine as ve
    rl = _rate_limit_or_429(request, "vastu", 60, 60)
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    if isinstance(body.get("home_map"), list):
        return ve.evaluate_home_map(body["home_map"], chart_data=body.get("chart"))
    item_key = str(body.get("item") or "work_chair")
    try:
        heading_val = float(body.get("heading", 0.0))
    except (TypeError, ValueError):
        return JSONResponse({"error": "Invalid 'heading' degrees value."}, status_code=400)
    return ve.evaluate_vastu_heading(
        item_key=item_key,
        heading_deg=heading_val,
        chart_data=body.get("chart"),
        mode=str(body.get("mode") or "facing"),
    )


@api.post("/api/palm")
async def palm_eval_api(request: Request):
    rl = _rate_limit_or_429(request, "palm_eval", 20, 60)
    if rl:
        return rl
    body, err = await _read_json_obj(request)
    if err:
        return err
    try:
        return evaluate_palm_reading(body)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


# ----------------------------- Acharya Platform & Live Consultation APIs -----------------------------

@api.get("/api/acharyas")
async def acharyas_public():
    """Returns ONLY Admin-approved real Acharyas from DB plus accurate live online_count."""
    return db.get_public_acharyas()


@api.get("/api/acharyas/{acharya_id}/slots")
async def acharya_slots(acharya_id: str, days: int = 7):
    prof = db.get_acharya_profile(acharya_id)
    if not prof or prof["verification_status"] != "approved":
        return JSONResponse({"error": "Acharya not found."}, status_code=404)
    sched = db.get_acharya_schedule(acharya_id)
    booked = db.get_booked_slot_starts(acharya_id)
    slots = acs.compute_available_slots(sched["rules"], booked, sched["slot_duration_min"], days_ahead=min(14, max(1, days)))
    return {"acharya_user_id": acharya_id, "slot_duration_min": sched["slot_duration_min"], "slots": slots}


@api.post("/api/consultations")
async def consultations_create(request: Request):
    user, err = await anyio.to_thread.run_sync(_require_user, request)
    if err:
        return err
    rl = _rate_limit_or_429(request, "consultations", 15, 60, identity=f"u:{user['id']}")
    if rl:
        return rl
    body, jerr = await _read_json_obj(request, max_bytes=1048576)
    if jerr:
        return jerr
    try:
        consult = await anyio.to_thread.run_sync(db.create_consultation, user["id"], body)
    except FileExistsError as exc:
        return JSONResponse({"error": str(exc)}, status_code=409)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    # Publish real-time alert IMMEDIATELY after DB commit (zero wait on LLM Copilot)
    target = [consult["assigned_acharya_id"]] if consult.get("assigned_acharya_id") else None
    event_name = "slot_booked" if consult["status"] == "scheduled" else "new_ticket"
    acs.EVENT_HUB.publish(
        event_name,
        {
            "id": consult["id"],
            "seeker_name": consult.get("seeker_name") or user["display_name"],
            "question_preview": consult["question_text"][:140],
            "channel": consult["channel"],
            "status": consult["status"],
            "slot_start_utc": consult.get("slot_start_utc"),
        },
        target_ids=target,
    )

    def _copilot_bg():
        try:
            # P1-6: Fire push notification immediately before potentially slow LLM Copilot synthesis
            if consult.get("assigned_acharya_id"):
                ap = db.get_acharya_profile(consult["assigned_acharya_id"])
                if ap and ap.get("fcm_token"):
                    acs.send_fcm_alert(ap["fcm_token"], "New Seeker Consultation", consult["question_text"][:120], {"consultation_id": consult["id"]})
            draft = acs.generate_acharya_copilot_draft(consult["question_text"], consult.get("shared_snapshot") or {})
            db.set_consultation_ai_draft(consult["id"], draft)
        except Exception as exc:
            print(f"[app] Copilot worker error: {type(exc).__name__}", file=sys.stderr, flush=True)

    _COPILOT_EXECUTOR.submit(_copilot_bg)
    return {"consultation": consult}


@api.get("/api/consultations/mine")
async def consultations_mine(request: Request):
    user, err = _require_user(request)
    if err:
        return err
    return {"consultations": db.list_seeker_consultations(user["id"])}


@api.post("/api/consultations/{cid}/call-token")
async def consultation_call_token(cid: str, request: Request):
    user, err = _require_user(request)
    if err:
        return err
    consult = db.get_consultation_by_id(cid)
    if not consult:
        return JSONResponse({"error": "Consultation not found."}, status_code=404)
    allowed_ids = {consult["seeker_user_id"], consult.get("assigned_acharya_id")}
    if user["id"] not in allowed_ids:
        return JSONResponse({"error": "You are not authorized for this call room."}, status_code=403)
    if consult["status"] in ("closed", "cancelled"):
        return JSONResponse({"error": "This consultation session is closed."}, status_code=400)
    return acs.mint_livekit_token(consult["livekit_room"], user["id"], user["display_name"])


# ----------------------------- Acharya Console Routes (RBAC Protected) -----------------------------

@api.post("/api/acharya/apply")
async def acharya_apply(request: Request):
    user, err = _require_user(request)
    if err:
        return err
    body, jerr = await _read_json_obj(request)
    if jerr:
        return jerr
    prof = db.apply_acharya(user["id"], body)
    return {"acharya_profile": prof}


@api.get("/api/acharya/me")
async def acharya_me(request: Request):
    user = _current_user(request)
    if not user:
        return {"authenticated": False, "user": None, "acharya_profile": None}
    return {"authenticated": True, "user": user, "acharya_profile": db.get_acharya_profile(user["id"])}


@api.post("/api/acharya/heartbeat")
async def acharya_heartbeat(request: Request):
    user, _prof, err = _require_approved_acharya(request)
    if err:
        return err
    body, jerr = await _read_json_obj(request)
    if jerr:
        return jerr
    updated = db.heartbeat_acharya(user["id"], body.get("availability_status", "online"), fcm_token=body.get("fcm_token"))
    return {"acharya_profile": updated, "online_count": db.get_public_acharyas()["online_count"]}


@api.get("/api/acharya/stream")
async def acharya_stream(request: Request):
    user, _prof, err = await anyio.to_thread.run_sync(_require_approved_acharya, request)
    if err:
        return err
    loop = asyncio.get_running_loop()
    q = acs.EVENT_HUB.subscribe(user["id"], loop=loop)

    async def event_gen():
        try:
            yield f"event: connected\ndata: {json.dumps({'ok': True, 'user_id': user['id']})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=20.0)
                    yield f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            acs.EVENT_HUB.unsubscribe(user["id"], q)

    return StreamingResponse(event_gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@api.get("/api/acharya/queue")
async def acharya_queue(request: Request):
    user, _prof, err = _require_approved_acharya(request)
    if err:
        return err
    return {"consultations": db.list_acharya_queue(user["id"]), "online_count": db.get_public_acharyas()["online_count"]}


@api.post("/api/acharya/consultations/{cid}/claim")
async def acharya_claim(cid: str, request: Request):
    user, _prof, err = _require_approved_acharya(request)
    if err:
        return err
    claimed = db.claim_consultation(user["id"], cid)
    if not claimed:
        return JSONResponse({"error": "Consultation already claimed or unavailable."}, status_code=409)
    return {"consultation": claimed}


@api.post("/api/acharya/consultations/{cid}/reply")
async def acharya_reply(cid: str, request: Request):
    user, _prof, err = _require_approved_acharya(request)
    if err:
        return err
    body, jerr = await _read_json_obj(request)
    if jerr:
        return jerr
    try:
        updated = db.reply_consultation(user["id"], cid, body.get("reply", ""), close_session=bool(body.get("close_session", True)))
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    if not updated:
        return JSONResponse({"error": "Consultation not found or not assigned to you."}, status_code=404)
    return {"consultation": updated}


@api.get("/api/acharya/schedule")
async def acharya_get_schedule(request: Request):
    user, _prof, err = _require_approved_acharya(request)
    if err:
        return err
    return db.get_acharya_schedule(user["id"])


@api.post("/api/acharya/schedule")
async def acharya_save_schedule(request: Request):
    user, _prof, err = _require_approved_acharya(request)
    if err:
        return err
    body, jerr = await _read_json_obj(request)
    if jerr:
        return jerr
    try:
        sched = db.save_acharya_schedule(user["id"], body.get("slot_duration_min", 15), body.get("rules") or [])
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return sched


# ----------------------------- Admin Approval Routes (ADMIN_EMAILS Only) -----------------------------

@api.get("/api/admin/acharyas")
async def admin_list_acharyas(request: Request):
    _user, err = _require_admin(request)
    if err:
        return err
    return {"acharyas": db.list_all_acharyas_admin()}


@api.post("/api/admin/acharyas/{acharya_user_id}/status")
async def admin_set_acharya_status(acharya_user_id: str, request: Request):
    _user, err = _require_admin(request)
    if err:
        return err
    body, jerr = await _read_json_obj(request)
    if jerr:
        return jerr
    try:
        updated = db.set_acharya_verification(acharya_user_id, str(body.get("status") or ""))
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    if not updated:
        return JSONResponse({"error": "Acharya not found."}, status_code=404)
    return {"acharya": updated}


def main():
    import uvicorn
    env_port = os.environ.get("PORT")
    default_port = int(env_port) if env_port and env_port.isdigit() else 8765
    default_host = "0.0.0.0" if env_port else "127.0.0.1"
    ap = argparse.ArgumentParser(description="Run the Gajkesari ASGI Server.")
    ap.add_argument("--port", type=int, default=default_port)
    ap.add_argument("--host", default=default_host)
    args = ap.parse_args()
    db.init_db()
    print(f"Gajkesari FastAPI Server running at http://{args.host}:{args.port} (db={db.get_backend_name()})")
    uvicorn.run(api, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
