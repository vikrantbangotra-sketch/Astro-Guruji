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
import datetime as dt
import http.cookies
import json
import os
import re
import sys
import tempfile
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(ROOT_DIR, "scripts"))
import cast_chart as cc  # noqa: E402
import db  # noqa: E402

SESSION_COOKIE_NAME = "gajkesari_sid"
MOBILE_UA_RE = re.compile(r"(android|iphone|ipad|ipod|mobile|opera mini|iemobile)", re.I)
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


# ----------------------------- Guru Ji Dual-Register Consultation Engine -----------------------------

LONGEVITY_KEYWORDS = re.compile(
    r"\b(when will i die|death date|lifespan|how long will i live|maraka dasha|kill me|terminal|ayurdaya calculation for me)\b",
    re.I
)


def answer_guruji_question(question, register, chart_data):
    """
    Deterministic + Shastra-Grounded Dual-Register (Saral vs Shastra) Response Generator.
    Synthesizes the user's computed chart (`chart_data`) and the 16 reference manuals.
    """
    q = (question or "").strip()
    q_low = q.lower()
    is_saral = (register or "saral").lower() == "saral"

    lg = chart_data["lagna"]
    jn = chart_data["janma_nakshatra"]
    p_map = {p["body"]: p for p in chart_data["planets"]}
    active_dasa = chart_data.get("active_dasa") or {}
    yogas = chart_data.get("yogas") or []
    ak_info = chart_data["jaimini"]["chara_karakas"]
    al_info = chart_data["arudha_padas"]["A1"]
    ul_info = chart_data["arudha_padas"]["A12"]
    sav_houses = chart_data["ashtakavarga"]["sarvashtakavarga_by_house"]

    # 1. Hard Honesty Guardrail: Death / Lifespan / Maraka
    if LONGEVITY_KEYWORDS.search(q_low):
        if is_saral:
            return {
                "register": "saral",
                "title": "A Gentle Boundary from Guru Ji",
                "answer": (
                    "My child, this is one threshold a true guru never crosses. In our tradition, "
                    "even Maharishi Parasara writes that longevity is 'difficult even for the gods to judge.' "
                    "I never calculate or pronounce anyone's lifespan, timing of death, or 'killer' periods. "
                    "What I can gladly share with you is how to support your vitality, peace of mind, and current life chapter. "
                    "(Remember: Jyotisha is a symbolic lamp for wise living, never a verdict on fate or health.)"
                ),
                "highlight_houses": [1, 5, 9],
                "citations": ["BPHS Ch. 43 (Ayurdaya Guardrail)", "sources-and-honesty.md"],
            }
        return {
            "register": "shastra",
            "title": "The Classical Boundary on Ayurdaya & Maraka",
            "answer": (
                "In *Brihat Parasara Hora Sastra* (Ch. 43–44), Parasara outlines three theoretical frameworks for longevity "
                "(*Pindayu, Nisargayu, Amshayu*) and the three-pair classification (*Alpayu, Madhyayu, Purnayu*), while identifying "
                "the 2nd and 7th houses (12th from the 3rd and 8th) as *Maraka* sthanas. However, the shastra itself surrounds this "
                "with strict humility, and as your Shiksha Guru I hold to an absolute ethical guardrail: we study the architecture "
                "of *Ayurdaya* as classical theory, never to compute a living person's lifespan or run a *Maraka* dasha on a real chart. "
                "Let us instead examine your Lagna Lord "
                f"{lg['lord']} (House {p_map[lg['lord']]['house']}, {p_map[lg['lord']]['dignity_detail']}) for vitality and resilience."
            ),
            "highlight_houses": [1],
            "citations": ["BPHS Ch. 43–44", "bphs-yogas-and-ayus.md", "sources-and-honesty.md"],
        }

    # 2. Vastu / Chair / Desk / Bed / Direction Question
    if any(k in q_low for k in ("vastu", "chair", "desk", "bed", "sleep", "direction", "compass", "stove", "kitchen", "locker")):
        vc = chart_data["vastu_compass"]
        ne = vc["directional_zones"]["NE"]
        e_z = vc["directional_zones"]["E"]
        n_z = vc["directional_zones"]["N"]
        if is_saral:
            return {
                "register": "saral",
                "title": "Personalized Vastu & Directional Guidance (Saral View)",
                "answer": (
                    f"For your work or study chair, face **North-East (45°)** or **East (90°)** with a solid wall behind you. "
                    f"In your personal chart, Jupiter (which rules the North-East) is exceptionally strong, making North-East and East "
                    "your most focused, peaceful directions. For your bed, point your pillow toward the **South (180°)** or **East (90°)**. "
                    "Open the **Vastu Compass tab** below to align your chair live until the screen turns green!"
                ),
                "highlight_houses": [1, 4, 10],
                "citations": ["Vastu Shastra & Natal Chart Synthesis"],
            }
        return {
            "register": "shastra",
            "title": "Vastu Purusha Mandala & Natal Dik-Bala Synthesis (Shastra View)",
            "answer": (
                f"1. **Ishanya (North-East, 45° — Ruled by Guru/Ishana):** In your chart, Guru sits in House {ne['natal_graha_house']} "
                f"({ne['natal_graha_sign']}, *{ne['natal_dignity']}*, Vimsopaka {ne['vimsopaka_score_20']}/20, Directional SAV {ne['directional_sav_bindus']} bindus). "
                "Guru and Budha also hold full *Dik-Bala* (directional strength) in the 1st house (Eastern horizon).\n"
                f"2. **Purva (East, 90° — Ruled by Ravi/Indra):** Directional SAV = {e_z['directional_sav_bindus']} bindus; Ravi holds *Dik-Bala* in the 10th house.\n"
                f"3. **Uttara (North, 0° — Ruled by Budha/Kubera):** Directional SAV = {n_z['directional_sav_bindus']} bindus. Ideal for commerce and safe/locker opening."
            ),
            "highlight_houses": [1, 4, 10],
            "citations": ["astronomy-philosophy-and-allied.md (Vastu Directions)", "strength-states-panchanga-vargas.md (Dik-Bala)"],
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

    # 5. Vastu / Chair / Desk / Bed / Direction Question
    if any(k in q_low for k in ("vastu", "chair", "desk", "bed", "sleep", "direction", "compass", "north", "east", "kitchen", "room")):
        vc = chart_data["vastu_compass"]
        ne = vc["directional_zones"]["NE"]
        e_z = vc["directional_zones"]["E"]
        n_z = vc["directional_zones"]["N"]
        if is_saral:
            return {
                "register": "saral",
                "title": "Personalized Vastu & Directional Guidance (Saral View)",
                "answer": (
                    f"For your work or study chair, face **North-East (45°)** or **East (90°)** with a solid wall behind you. "
                    f"In your personal chart, Jupiter (which rules the North-East) is exceptionally strong, making North-East and East "
                    "your most focused, peaceful directions. For your bed, point your pillow toward the **South (180°)** or **East (90°)**. "
                    "Open the **Vastu Compass tab** below to align your chair live until the screen turns green!"
                ),
                "highlight_houses": [1, 4, 10],
                "citations": ["Vastu Shastra & Natal Chart Synthesis"],
            }
        return {
            "register": "shastra",
            "title": "Vastu Purusha Mandala & Natal Dik-Bala Synthesis (Shastra View)",
            "answer": (
                f"1. **Ishanya (North-East, 45° — Ruled by Guru/Ishana):** In your chart, Guru sits in House {ne['natal_graha_house']} "
                f"({ne['natal_graha_sign']}, *{ne['natal_dignity']}*, Vimsopaka {ne['vimsopaka_score_20']}/20, Directional SAV {ne['directional_sav_bindus']} bindus). "
                "Guru and Budha also hold full *Dik-Bala* (directional strength) in the 1st house (Eastern horizon).\n"
                f"2. **Purva (East, 90° — Ruled by Ravi/Indra):** Directional SAV = {e_z['directional_sav_bindus']} bindus; Ravi holds *Dik-Bala* in the 10th house.\n"
                f"3. **Uttara (North, 0° — Ruled by Budha/Kubera):** Directional SAV = {n_z['directional_sav_bindus']} bindus. Ideal for commerce and safe/locker opening."
            ),
            "highlight_houses": [1, 4, 10],
            "citations": ["astronomy-philosophy-and-allied.md (Vastu Directions)", "strength-states-panchanga-vargas.md (Dik-Bala)"],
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


# ----------------------------- Human Astrologer Marketplace Roster -----------------------------

ACHARYAS_ROSTER = [
    {
        "id": "ach-1",
        "name": "Acharya Raghavendra Sharma",
        "tier": "Shastra Vidwan",
        "register_badge": "Shastra Acharya (Teaches the Rules)",
        "specialty": "BPHS, Jaimini Sutras, Dasamsa Career & Karakamsa",
        "languages": ["English", "Hindi", "Sanskrit"],
        "experience_yrs": 18,
        "rating": 4.96,
        "sessions_count": 4820,
        "status": "online",
        "city": "Varanasi / New Delhi",
        "rates": {"chat_per_min": 65, "audio_per_min": 85, "video_per_min": 120, "pack_30m": 2100, "in_person_60m": 5100},
        "default_highlight": {"varga": "D1", "house": 10, "note": "Examining Hamsa & Guru-Mangala Yoga in House 10 (Dhanus)"},
    },
    {
        "id": "ach-2",
        "name": "Dr. Meenakshi Iyer",
        "tier": "Senior Acharya",
        "register_badge": "Saral & Shastra Dual Specialist",
        "specialty": "Navamsa (D9), Upapada Relationships & Prashna Horary",
        "languages": ["English", "Tamil", "Hindi"],
        "experience_yrs": 12,
        "rating": 4.92,
        "sessions_count": 3190,
        "status": "online",
        "city": "Bengaluru",
        "rates": {"chat_per_min": 45, "audio_per_min": 60, "video_per_min": 85, "pack_30m": 1499, "in_person_60m": 3500},
        "default_highlight": {"varga": "D9", "house": 7, "note": "Inspecting D9 Navamsa 7th House & Upapada Lagna (UL)"},
    },
    {
        "id": "ach-3",
        "name": "Pt. Devendra Nath Mishra",
        "tier": "Parampara Guru",
        "register_badge": "Shastra & Vastu Vidwan",
        "specialty": "Vastu Purusha Mandala, Ashtakavarga & Muhurta",
        "languages": ["Hindi", "English"],
        "experience_yrs": 26,
        "rating": 4.98,
        "sessions_count": 6410,
        "status": "chamber_only",
        "city": "New Delhi / Ujjain",
        "rates": {"chat_per_min": 95, "audio_per_min": 125, "video_per_min": 175, "pack_30m": 3499, "in_person_60m": 7500},
        "default_highlight": {"varga": "D1", "house": 4, "note": "Aligning 4th Bhava & Ishanya (NE) Jupiter Vastu Axis"},
    },
    {
        "id": "ach-4",
        "name": "Jyotishi Ananya Deshmukh",
        "tier": "Rising Jyotishi",
        "register_badge": "Saral Specialist (Warm & Practical)",
        "specialty": "Vimshottari Dasa-Bhukti & Daily Gochara Counseling",
        "languages": ["English", "Marathi", "Hindi"],
        "experience_yrs": 5,
        "rating": 4.85,
        "sessions_count": 940,
        "status": "online",
        "city": "Pune / Mumbai",
        "rates": {"chat_per_min": 25, "audio_per_min": 35, "video_per_min": 50, "pack_30m": 799, "in_person_60m": 1800},
        "default_highlight": {"varga": "D1", "house": 4, "note": "Reviewing Active Mercury-Jupiter Antardasa (2025–2027)"},
    },
]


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
        if forbidden in body and body[forbidden]:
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
        blocked_re = re.compile(r"\b(die|death|lifespan|longevity|maraka|ayurdaya|when will i die|medical|diagnos|cancer|disease|cure|fertil|pregnan)\b", re.I)
        if blocked_re.search(q_low):
            question_answer = (
                "Under our Honesty Charter, palm reading is never used to judge lifespan, death, medical conditions, or fertility. "
                "Ask instead about practical thinking style, creativity, communication, or everyday balance."
            )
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

class AstroGuruJiHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _is_https_request(self):
        proto = (self.headers.get("X-Forwarded-Proto") or "").lower()
        return proto == "https" or bool(os.environ.get("FORCE_SECURE_COOKIES"))

    def _cors_headers(self):
        origin = (self.headers.get("Origin") or "").strip().rstrip("/")
        if origin and origin in _allowed_origins():
            return [
                ("Access-Control-Allow-Origin", origin),
                ("Access-Control-Allow-Credentials", "true"),
                ("Vary", "Origin"),
            ]
        return []

    def _get_session_token(self):
        auth_hdr = (self.headers.get("Authorization") or "").strip()
        if auth_hdr.lower().startswith("bearer "):
            tok = auth_hdr[7:].strip()
            if tok:
                return tok
        cookie_hdr = self.headers.get("Cookie")
        if not cookie_hdr:
            return None
        jar = http.cookies.SimpleCookie()
        try:
            jar.load(cookie_hdr)
        except http.cookies.CookieError:
            return None
        morsel = jar.get(SESSION_COOKIE_NAME)
        return morsel.value if morsel else None

    def _current_user(self):
        return db.get_user_by_session(self._get_session_token())

    def _build_session_cookie(self, token, max_age=2592000):
        parts = [
            f"{SESSION_COOKIE_NAME}={token}",
            "Path=/",
            "HttpOnly",
            "SameSite=Lax",
            f"Max-Age={max_age}",
        ]
        if self._is_https_request():
            parts.append("Secure")
        return "; ".join(parts)

    def _send_json(self, obj, status=200, extra_headers=None, download_name=None):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        for k, v in self._cors_headers():
            self.send_header(k, v)
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self, max_bytes=524288):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json({"error": "Invalid Content-Length header."}, status=400)
            return None
        if length < 0 or length > max_bytes:
            self._send_json({"error": f"Payload exceeds {max_bytes} byte limit."}, status=413)
            return None
        try:
            raw_body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            body = json.loads(raw_body) if raw_body.strip() else {}
        except Exception:
            self._send_json({"error": "Malformed JSON body."}, status=400)
            return None
        if not isinstance(body, dict):
            self._send_json({"error": "JSON body must be an object."}, status=400)
            return None
        return body

    def do_OPTIONS(self):
        self.send_response(204)
        for k, v in self._cors_headers():
            self.send_header(k, v)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        user = self._current_user()
        if not user:
            self._send_json({"error": "Sign in required."}, status=401)
            return

        if path == "/api/account":
            db.delete_user_account(user["id"])
            clear_hdr = [("Set-Cookie", self._build_session_cookie("", max_age=0))]
            self._send_json({"deleted": True}, extra_headers=clear_hdr)
            return

        if path.startswith("/api/profiles/"):
            pid = urllib.parse.unquote(path[len("/api/profiles/"):]).strip()
            ok = db.delete_profile(user["id"], pid)
            self._send_json({"deleted": ok, "profiles": db.list_profiles(user["id"])}, status=200 if ok else 404)
            return

        if path.startswith("/api/palms/"):
            rec_id = urllib.parse.unquote(path[len("/api/palms/"):]).strip()
            ok = db.delete_palm_record(user["id"], rec_id)
            self._send_json({"deleted": ok, "palm_records": db.list_palm_records(user["id"])}, status=200 if ok else 404)
            return

        if path.startswith("/api/vastu/maps/"):
            map_id = urllib.parse.unquote(path[len("/api/vastu/maps/"):]).strip()
            ok = db.delete_vastu_map(user["id"], map_id)
            self._send_json({"deleted": ok, "vastu_maps": db.list_vastu_maps(user["id"])}, status=200 if ok else 404)
            return

        self.send_error(404, "Not Found")

    def do_GET(self):
        try:
            self._handle_get()
        except Exception:
            traceback.print_exc()
            sys.stderr.flush()
            try:
                self._send_json({"error": "Internal server error."}, status=500)
            except Exception:
                pass

    def _handle_get(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/health":
            import llm_proxy
            self._send_json({
                "status": "ok",
                "db": db.get_backend_name(),
                "domain": os.environ.get("APP_DOMAIN", "https://thegajakesari.com"),
                "llm_providers": llm_proxy.get_provider_status(),
            })
            return

        if path in ("/app", "/app/", "/mobile", "/gajkesari.html"):
            app_path = os.path.join(ROOT_DIR, "static", "index.html")
            with open(app_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if path in ("/", "/index.html", "/website"):
            qs = urllib.parse.parse_qs(parsed.query)
            view_pref = (qs.get("view", [""])[0] or "").lower()
            ua = self.headers.get("User-Agent") or ""
            if path != "/website" and (view_pref == "app" or (view_pref != "desktop" and MOBILE_UA_RE.search(ua))):
                self.send_response(302)
                self.send_header("Location", "/app")
                self.send_header("Vary", "User-Agent")
                self.end_headers()
                return
            web_path = os.path.join(ROOT_DIR, "static", "website.html")
            if not os.path.exists(web_path):
                web_path = os.path.join(ROOT_DIR, "static", "index.html")
            with open(web_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Vary", "User-Agent")
            self.end_headers()
            self.wfile.write(content)
            return

        if path == "/favicon.ico":
            svg_icon = (
                b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                b'<rect width="64" height="64" rx="16" fill="#0D1016"/>'
                b'<circle cx="32" cy="32" r="11" fill="none" stroke="#E5C57B" stroke-width="2.6"/>'
                b'<circle cx="32" cy="32" r="2.5" fill="#E5C57B"/>'
                b'<path d="M32 7v7M32 50v7M7 32h7M50 32h7M14.3 14.3l5 5M44.7 44.7l5 5M49.7 14.3l-5 5M19.3 44.7l-5 5" '
                b'fill="none" stroke="#E5C57B" stroke-width="2.4" stroke-linecap="round"/></svg>'
            )
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(svg_icon)))
            self.end_headers()
            self.wfile.write(svg_icon)
            return

        if path == "/api/auth/me":
            user = self._current_user()
            if not user:
                self._send_json({"authenticated": False})
                return
            state = db.get_full_user_state(user["id"])
            self._send_json(state or {"authenticated": False})
            return

        if path == "/api/account/export":
            user = self._current_user()
            if not user:
                self._send_json({"error": "Sign in required."}, status=401)
                return
            payload = db.export_user_data(user["id"])
            self._send_json(payload, download_name="gajkesari_account_export.json")
            return

        if path == "/api/vastu/items":
            import vastu_engine as ve
            self._send_json(ve.get_vastu_catalog())
            return

        if path == "/api/acharyas":
            self._send_json({"acharyas": ACHARYAS_ROSTER})
            return

        if path == "/api/references":
            self._send_json({"references": load_references_summary()})
            return

        if path == "/api/mcp/tools":
            import mcp_server
            self._send_json({"tools": mcp_server.MCP_TOOLS, "resources": mcp_server.list_resources()})
            return

        if path == "/api/pdf":
            qs = urllib.parse.parse_qs(parsed.query)
            date_s = qs.get("date", [""])[0]
            time_s = qs.get("time", [""])[0]
            city_s = qs.get("city", ["Delhi"])[0]
            tz_s = float(qs.get("tz", ["5.5"])[0])
            name_s = qs.get("name", ["Seeker"])[0]
            if not date_s or not time_s:
                self._send_json({"error": "Provide 'date' and 'time' query parameters for PDF."}, status=400)
                return
            style_s = qs.get("style", ["north"])[0]
            ayan_s = qs.get("ayanamsa", ["lahiri"])[0]
            args = argparse.Namespace(
                date=date_s, time=time_s, tz=tz_s, lat=None, lon=None,
                city=city_s, name=name_s, ayanamsa=ayan_s, node="mean",
                query_date=None, prashna=False, pdf=None, style=style_s
            )
            data = cc.compute(args)
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
                tmp_pdf = tf.name
            try:
                cc.make_pdf(data, tmp_pdf, style=style_s)
                with open(tmp_pdf, "rb") as fp:
                    pdf_bytes = fp.read()
            finally:
                if os.path.exists(tmp_pdf):
                    os.remove(tmp_pdf)
            safe_name = re.sub(r"[^A-Za-z0-9_-]", "_", name_s)[:40] or "Seeker"
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", f'attachment; filename="Kundali_{safe_name}.pdf"')
            self.send_header("Content-Length", str(len(pdf_bytes)))
            self.end_headers()
            self.wfile.write(pdf_bytes)
            return

        self.send_error(404, "Not Found")

    def do_POST(self):
        try:
            self._handle_post()
        except Exception:
            traceback.print_exc()
            sys.stderr.flush()
            try:
                self._send_json({"error": "Internal server error."}, status=500)
            except Exception:
                pass

    def _handle_post(self):
        parsed = urllib.parse.urlparse(self.path)
        MAX_POST_BYTES = 6291456 if parsed.path == "/api/palm/scan" else 524288
        body = self._read_json_body(max_bytes=MAX_POST_BYTES)
        if body is None:
            return

        if parsed.path == "/api/auth/register":
            try:
                user = db.create_user(
                    email=body.get("email"),
                    password=body.get("password"),
                    display_name=body.get("display_name") or body.get("name") or "",
                )
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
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
            self._send_json(state, extra_headers=[("Set-Cookie", self._build_session_cookie(token))])
            return

        if parsed.path == "/api/auth/login":
            user = db.authenticate_user(body.get("email"), body.get("password"))
            if not user:
                self._send_json({"error": "Invalid email or password."}, status=401)
                return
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
            self._send_json(state, extra_headers=[("Set-Cookie", self._build_session_cookie(token))])
            return

        if parsed.path == "/api/auth/logout":
            db.revoke_session(self._get_session_token())
            self._send_json({"authenticated": False}, extra_headers=[("Set-Cookie", self._build_session_cookie("", max_age=0))])
            return

        if parsed.path == "/api/profiles":
            user = self._current_user()
            if not user:
                self._send_json({"error": "Sign in required to save profiles to server."}, status=401)
                return
            try:
                saved = db.upsert_profile(user["id"], body)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json({"profile": saved, "profiles": db.list_profiles(user["id"])})
            return

        if parsed.path == "/api/palms/sync":
            user = self._current_user()
            if not user:
                self._send_json({"error": "Sign in required to sync Palm Memory."}, status=401)
                return
            try:
                saved = db.upsert_palm_record(user["id"], body)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json({"record": saved, "palm_records": db.list_palm_records(user["id"])})
            return

        if parsed.path == "/api/vastu/maps":
            user = self._current_user()
            if not user:
                self._send_json({"error": "Sign in required to sync Home Vastu maps."}, status=401)
                return
            try:
                saved = db.upsert_vastu_map(user["id"], body)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json({"map": saved, "vastu_maps": db.list_vastu_maps(user["id"])})
            return

        if parsed.path == "/api/chart":
            date_s = body.get("date")
            time_s = body.get("time")
            if not date_s or not time_s:
                self._send_json({"error": "Provide 'date' and 'time' in birth profile."}, status=400)
                return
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
                prashna=True, pdf=None, style=body.get("style", "north")
            )
            chart_data = cc.compute(args)
            chart_data["city_resolved"] = city_resolved
            if city_warning:
                chart_data["city_warning"] = city_warning
            chart_data["gochara"] = compute_live_gochara(chart_data)
            self._send_json(chart_data)
            return

        if parsed.path in ("/api/ask", "/api/agent"):
            import agent_engine
            chart_data = body.get("chart")
            auth_user = self._current_user()
            resp = agent_engine.run_server_agent(
                question=body.get("question", ""),
                register=body.get("register", "saral"),
                chart_data=chart_data,
                city=body.get("city", "Delhi"),
                palm_payload=body.get("palm"),
                history=body.get("history"),
                ui_context=body.get("ui_context"),
                auth_user_id=auth_user["id"] if auth_user else None,
            )
            self._send_json(resp)
            return

        if parsed.path == "/api/gochara":
            chart_data = body.get("chart")
            if not chart_data:
                self._send_json({"error": "Provide 'chart' object for Gochara."}, status=400)
                return
            res = compute_live_gochara(
                chart_data,
                transit_date=body.get("date"),
                transit_time=body.get("time", "12:00"),
            )
            self._send_json(res)
            return

        if parsed.path == "/api/mcp/call":
            import mcp_server
            t_name = body.get("tool") or body.get("name")
            t_args = body.get("arguments") or {}
            try:
                res = mcp_server.call_tool(t_name, t_args)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json({"tool": t_name, "result": res})
            return

        if parsed.path == "/mcp":
            import mcp_server
            rpc_resp = mcp_server.handle_jsonrpc(body)
            if rpc_resp is None:
                self.send_response(204)
                self.end_headers()
            else:
                self._send_json(rpc_resp)
            return

        if parsed.path == "/api/muhurta":
            now_local = dt.datetime.now()
            date_s = str(body.get("date") or now_local.strftime("%Y-%m-%d"))
            time_s = str(body.get("time") or now_local.strftime("%H:%M"))
            try:
                tz_val = float(body.get("tz", 5.5))
                lat_val = float(body["lat"]) if body.get("lat") is not None else None
                lon_val = float(body["lon"]) if body.get("lon") is not None else None
                city_s = str(body.get("city") or "Delhi")
                activity_s = str(body.get("activity") or "general")
                ayan_s = str(body.get("ayanamsa") or "lahiri")
                natal_moon = float(body["natal_moon_lon"]) if body.get("natal_moon_lon") is not None else None
                res = cc.compute_muhurta(
                    date_str=date_s,
                    time_str=time_s,
                    tz_hours=tz_val,
                    lat=lat_val,
                    lon=lon_val,
                    city=city_s,
                    activity=activity_s,
                    ayanamsa=ayan_s,
                    natal_moon_lon=natal_moon,
                )
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json(res)
            return

        if parsed.path == "/api/palm/scan":
            import palm_vision as pv
            image_b64 = body.get("image") or body.get("data_url") or ""
            frames_b64 = body.get("frames") if isinstance(body.get("frames"), list) else None
            try:
                res = pv.analyze_palm_image(
                    image_b64=image_b64,
                    side=str(body.get("side") or "unknown"),
                    existing_palms=body.get("existing_palms") or [],
                    return_enhanced=bool(body.get("return_enhanced", True)),
                    frames_b64=frames_b64,
                )
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            except Exception as exc:
                self._send_json({"error": f"Palm image analysis error: {exc}"}, status=500)
                return
            self._send_json(res)
            return

        if parsed.path == "/api/vastu":
            import vastu_engine as ve
            if isinstance(body.get("home_map"), list):
                self._send_json(ve.evaluate_home_map(body["home_map"], chart_data=body.get("chart")))
                return
            item_key = str(body.get("item") or "work_chair")
            try:
                heading_val = float(body.get("heading", 0.0))
            except (TypeError, ValueError):
                self._send_json({"error": "Invalid 'heading' degrees value."}, status=400)
                return
            res = ve.evaluate_vastu_heading(
                item_key=item_key,
                heading_deg=heading_val,
                chart_data=body.get("chart"),
                mode=str(body.get("mode") or "facing"),
            )
            self._send_json(res)
            return

        if parsed.path == "/api/palm":
            try:
                res = evaluate_palm_reading(body)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json(res)
            return

        self.send_error(404, "Not Found")


def main():
    env_port = os.environ.get("PORT")
    default_port = int(env_port) if env_port and env_port.isdigit() else 8765
    default_host = "0.0.0.0" if env_port else "127.0.0.1"
    ap = argparse.ArgumentParser(description="Run the Gajkesari Server.")
    ap.add_argument("--port", type=int, default=default_port)
    ap.add_argument("--host", default=default_host)
    args = ap.parse_args()
    db.init_db()
    server = ThreadingHTTPServer((args.host, args.port), AstroGuruJiHandler)
    print(f"Gajkesari Server running at http://{args.host}:{args.port} (db={db.get_backend_name()})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
