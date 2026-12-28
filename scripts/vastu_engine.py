#!/usr/bin/env python3
"""
vastu_engine.py - Complete 16-Zone, 32-Pada, 40-Item & Personal Astro-Vastu Engine

Synthesized directly from `references/vastu-shastra-complete.md` (Brihat Samhita Ch. 53,
Mayamata, Manasara, Vishwakarma Prakash, and BPHS Chaturthamsa D4 / Dik-Bala / SAV).

Supports:
  1. All 16 compass zones (22.5 deg sectors)
  2. All 32 outer Mukhya Dvara Padas (11.25 deg arcs, N1-W8)
  3. All 40 exact everyday items with 6-way spatial measurement clarity
  4. Circular boundary proximity math (`angular_diff_signed`, `nearest_sector_delta`)
  5. 7-tier audio/haptic homing beacon profile (`locked`, `precision`, `close`,
     `approaching`, `far`, `avoid_warning`)
  6. Zero-demolition remedy hierarchy (reorient -> reposition -> reassign ->
     declutter -> light/plant -> symbolic)
  7. Personal Astro-Vastu synthesis (D1 4th house, D4 Chaturthamsa, Dik-Bala, SAV)
  8. Persistent My Home Vastu Map scoring & before/after simulation
"""

import math

# ----------------------------- 16 Directional Zones (22.5 deg each) -----------------------------

ZONES_16_DEF = [
    ("N",   "North (Uttara)",          0.0,   (348.75, 11.25),  "Jala (Water)",   "Mercury", "Kubera / Soma",       "Career opportunities, cash flow & intellect",         "Work desk, locker opening North, mirror, living room",     "Kitchen stove, toilet, heavy red/maroon clutter"),
    ("NNE", "North-North-East",        22.5,  (11.25, 33.75),   "Jala (Water)",   "Jupiter", "Apaha",               "Health, immunity, healing & recovery",                "Medicine cabinet, drinking water filter, calm seating",    "Toilet, dustbin, heavy storage"),
    ("NE",  "North-East (Ishanya)",    45.0,  (33.75, 56.25),   "Jala / Akasha",  "Jupiter", "Ishana (Shiva)",      "Wisdom, spiritual clarity, meditation & vision",      "Pooja/meditation altar, study corner, morning light",      "Kitchen stove, toilet, heavy staircase, shoe rack"),
    ("ENE", "East-North-East",         67.5,  (56.25, 78.75),   "Vayu (Air)",     "Jupiter", "Apavatsa / Jayanta",  "Joy, recreation, freshness & family harmony",         "Living lounge, indoor plants, morning reading chair",      "Dark heavy storage, laundry dump"),
    ("E",   "East (Purva)",            90.0,  (78.75, 101.25),  "Vayu / Agni",    "Sun",     "Mahendra / Aditya",   "Vitality, leadership, social connections & honor",    "Main entrance (E3/E4), work/study chair facing East",      "Toilet, windowless dead storage"),
    ("ESE", "East-South-East",         112.5, (101.25, 123.75), "Vayu / Agni",    "Venus",   "Bhrisha",             "Analytical churning, data processing & utility",      "Washing machine, mixer/grinder, router, utility room",     "Master bed (overthinking at night)"),
    ("SE",  "South-East (Agneya)",     135.0, (123.75, 146.25), "Agni (Fire)",    "Venus",   "Agni Deva",           "Hearth fire, metabolic energy, liquidity & spark",    "Kitchen stove, electrical panel, inverter, router",        "Underground water tank, mirror, dark blue/black"),
    ("SSE", "South-South-East",        157.5, (146.25, 168.75), "Agni (Fire)",    "Mars",    "Savitra / Pusha",     "Physical stamina, courage, strength & discipline",    "Home gym/yoga mat, pantry, grain storage",                 "Water fountain, septic tank"),
    ("S",   "South (Dakshina)",        180.0, (168.75, 191.25), "Agni / Prithvi", "Mars",    "Grihakshata / Yama",  "Deep restorative sleep, fame & recognition",          "Bed head pointing South, awards/certificates wall",        "Open water feature, North-pointing bed head"),
    ("SSW", "South-South-West",        202.5, (191.25, 213.75), "Prithvi (Earth)","Rahu",    "Bhringiraja",         "Elimination, letting go & waste disposal",            "Toilet/WC, dustbin, broom/mop closet",                     "Pooja altar, cash locker, work desk, master bed"),
    ("SW",  "South-West (Nairritya)",  225.0, (213.75, 236.25), "Prithvi (Earth)","Rahu",    "Nirriti / Pitri",     "Anchoring stability, mastery & family foundation",    "Master bedroom, heavy wardrobe, safe backed to SW",        "Underground water sump, toilet, main door"),
    ("WSW", "West-South-West",         247.5, (236.25, 258.75), "Prithvi (Earth)","Saturn",  "Sugriva",             "Academic retention, book wisdom & steady savings",    "Bookshelf, library, study table, savings locker",          "Kitchen stove, toilet"),
    ("W",   "West (Paschima)",         270.0, (258.75, 281.25), "Prithvi / Jala", "Saturn",  "Pushpadanta / Varuna","Material gains, dining nourishment & fulfillment",    "Dining table, accounts ledger, West door (W3-W5)",         "Direct Agni burner clash with Varuna"),
    ("WNW", "West-North-West",         292.5, (281.25, 303.75), "Vayu (Air)",     "Saturn",  "Rudra / Shosha",      "Emotional detox, releasing stagnation & cleansing",   "Washing machine, bathroom/toilet, guest washroom",         "Master bedroom, cash safe, meditation altar"),
    ("NW",  "North-West (Vayavya)",    315.0, (303.75, 326.25), "Vayu (Air)",     "Moon",    "Vayu Deva",           "Helpful alliances, banking support, guests & travel", "Guest bedroom, parking/garage, utility storage",           "Heavy permanent clutter blocking airflow"),
    ("NNW", "North-North-West",        337.5, (326.25, 348.75), "Vayu / Jala",    "Moon",    "Mukhya",              "Marital warmth, aesthetic charm & affection",         "Couple lounge, art/music corner, warm lighting",           "Heavy machinery, garbage bin"),
]

ZONES_16 = {
    code: {
        "code": code,
        "name": name,
        "center_azimuth_deg": az,
        "sector_deg_range": list(span),
        "element": elem,
        "ruling_graha": graha,
        "deva": deva,
        "attribute": attr,
        "ideal_for": ideal_for,
        "avoid_for": avoid_for,
    }
    for code, name, az, span, elem, graha, deva, attr, ideal_for, avoid_for in ZONES_16_DEF
}

# ----------------------------- All 32 Outer Mukhya Dvara Padas (11.25 deg each) -----------------------------

PADAS_32 = [
    # North wall (315 -> 45)
    {"code": "N1", "wall": "North", "start_deg": 315.00, "end_deg": 326.25, "deity": "Roga",              "verdict": "avoid",             "effect": "Corner weakness linked with chronic fatigue and restlessness.",                      "remedy": "Keep threshold brightly lit, clean, and use a grounded wooden doormat."},
    {"code": "N2", "wall": "North", "start_deg": 326.25, "end_deg": 337.50, "deity": "Naga / Ahi",        "verdict": "avoid",             "effect": "May encourage friction, suspicion, or scattered focus.",                             "remedy": "Maintain warm welcoming lighting and declutter the entry corridor."},
    {"code": "N3", "wall": "North", "start_deg": 337.50, "end_deg": 348.75, "deity": "Mukhya",            "verdict": "highly_auspicious", "effect": "Chief architectural deity supporting career growth, prosperity, and harmony.",      "remedy": "Keep unobstructed, clean, and softly illuminated."},
    {"code": "N4", "wall": "North", "start_deg": 348.75, "end_deg": 360.00, "deity": "Bhallata",          "verdict": "highly_auspicious", "effect": "Abundance, steady cash flow, and expansive opportunities.",                         "remedy": "Keep door hardware smooth and threshold well maintained."},
    {"code": "N5", "wall": "North", "start_deg":   0.00, "end_deg":  11.25, "deity": "Soma (Kubera)",     "verdict": "highly_auspicious", "effect": "Calmness, dharmic wealth, intellectual clarity, and household peace.",              "remedy": "Add subtle greenery nearby without blocking door swing."},
    {"code": "N6", "wall": "North", "start_deg":  11.25, "end_deg":  22.50, "deity": "Bhujanga / Argala", "verdict": "caution",           "effect": "Impulsive disputes or over-reactivity if ungrounded.",                              "remedy": "Keep entry calm and free of sharp clutter; avoid glaring red paint."},
    {"code": "N7", "wall": "North", "start_deg":  22.50, "end_deg":  33.75, "deity": "Aditi",             "verdict": "mixed",             "effect": "Independence and strong personal will; works best when orderly.",                   "remedy": "Keep well-lit and clutter-free."},
    {"code": "N8", "wall": "North", "start_deg":  33.75, "end_deg":  45.00, "deity": "Diti",              "verdict": "caution",           "effect": "High vision, though extreme NE corner openings weaken structural framing.",         "remedy": "Keep lightweight, clean, and avoid shoe racks near the frame."},
    # East wall (45 -> 135)
    {"code": "E1", "wall": "East",  "start_deg":  45.00, "end_deg":  56.25, "deity": "Shikhi (Agni)",     "verdict": "avoid",             "effect": "NE corner cut linked with restlessness or hasty spending.",                        "remedy": "Keep door smooth and keep a small green plant outside the corner."},
    {"code": "E2", "wall": "East",  "start_deg":  56.25, "end_deg":  67.50, "deity": "Parjanya",          "verdict": "mixed",             "effect": "Creative and social warmth, though expenses can outpace savings.",                  "remedy": "Keep tidy and balance bright light with natural wood tones."},
    {"code": "E3", "wall": "East",  "start_deg":  67.50, "end_deg":  78.75, "deity": "Jayanta",           "verdict": "highly_auspicious", "effect": "Victory, academic and professional excellence, and joyful vitality.",               "remedy": "Welcome morning sunlight and keep entry open and clean."},
    {"code": "E4", "wall": "East",  "start_deg":  78.75, "end_deg":  90.00, "deity": "Mahendra (Indra)",  "verdict": "highly_auspicious", "effect": "Leadership, public honor, institutional support, and high standing.",               "remedy": "Keep threshold elevated, spotless, and free of squeaking hinges."},
    {"code": "E5", "wall": "East",  "start_deg":  90.00, "end_deg": 101.25, "deity": "Surya (Aditya)",    "verdict": "mixed",             "effect": "Strong authority and intellect; cultivate patience to avoid sharp speech.",         "remedy": "Use warm neutral finishes and gentle lighting."},
    {"code": "E6", "wall": "East",  "start_deg": 101.25, "end_deg": 112.50, "deity": "Satya",             "verdict": "caution",           "effect": "Over-idealism; document agreements and commitments clearly.",                       "remedy": "Keep threshold tidy and well-lit."},
    {"code": "E7", "wall": "East",  "start_deg": 112.50, "end_deg": 123.75, "deity": "Bhrisha",           "verdict": "avoid",             "effect": "Excessive mental churning and argumentative friction.",                             "remedy": "Keep door firmly shut when unused; soften with natural wood mat."},
    {"code": "E8", "wall": "East",  "start_deg": 123.75, "end_deg": 135.00, "deity": "Antariksha",        "verdict": "avoid",             "effect": "SE corner instability and scattered focus.",                                        "remedy": "Ensure clean framing, warm lighting, and zero clutter beside the door."},
    # South wall (135 -> 225)
    {"code": "S1", "wall": "South", "start_deg": 135.00, "end_deg": 146.25, "deity": "Anila (Vayu)",      "verdict": "avoid",             "effect": "Fire-corner draft linked with restlessness and domestic friction.",                 "remedy": "Seal excessive drafts and maintain calm warm lighting."},
    {"code": "S2", "wall": "South", "start_deg": 146.25, "end_deg": 157.50, "deity": "Pusha",             "verdict": "mixed",             "effect": "Supports salaried/service discipline, slower for independent enterprise.",          "remedy": "Use warm earthy accents and keep foyer uncluttered."},
    {"code": "S3", "wall": "South", "start_deg": 157.50, "end_deg": 168.75, "deity": "Vitatha",           "verdict": "caution",           "effect": "Pragmatic for commercial negotiation; balance calmly in homes.",                    "remedy": "Keep well-lit with clean brass/wood hardware."},
    {"code": "S4", "wall": "South", "start_deg": 168.75, "end_deg": 180.00, "deity": "Grihakshata",       "verdict": "auspicious",        "effect": "Premier South entrance (Brihat Samhita) supporting fame, arts, and prosperity.",    "remedy": "Keep door well-proportioned and smoothly maintained."},
    {"code": "S5", "wall": "South", "start_deg": 180.00, "end_deg": 191.25, "deity": "Yama",              "verdict": "avoid",             "effect": "Rigid pressure and heavy obligations.",                                             "remedy": "Add warm earthy tones and ensure the doorway closes quietly."},
    {"code": "S6", "wall": "South", "start_deg": 191.25, "end_deg": 202.50, "deity": "Gandharva",         "verdict": "avoid",             "effect": "Distraction and delayed professional recognition.",                                 "remedy": "Keep entryway minimal and free of loud visual clutter."},
    {"code": "S7", "wall": "South", "start_deg": 202.50, "end_deg": 213.75, "deity": "Bhringiraja",       "verdict": "avoid",             "effect": "Exhaustion and higher expenditure (SSW disposal sector).",                          "remedy": "Keep closed when unused and add grounded beige/earth mat tones."},
    {"code": "S8", "wall": "South", "start_deg": 213.75, "end_deg": 225.00, "deity": "Mriga",             "verdict": "avoid",             "effect": "Breaches the heavy Earth anchor (Nairritya) of the dwelling.",                      "remedy": "Anchor with sturdy wooden frame and warm lighting; no demolition required."},
    # West wall (225 -> 315)
    {"code": "W1", "wall": "West",  "start_deg": 225.00, "end_deg": 236.25, "deity": "Pitri (Ancestors)", "verdict": "avoid",             "effect": "Opens the SW Earth anchor, reducing steadiness.",                                   "remedy": "Use a solid heavy wooden door tone and calm threshold lighting."},
    {"code": "W2", "wall": "West",  "start_deg": 236.25, "end_deg": 247.50, "deity": "Dauvarika",         "verdict": "mixed",             "effect": "Hard work and vigilance; good for study when tidy.",                                "remedy": "Keep foyer neat and brightly illuminated."},
    {"code": "W3", "wall": "West",  "start_deg": 247.50, "end_deg": 258.75, "deity": "Sugriva",           "verdict": "highly_auspicious", "effect": "Scholarship, skill mastery, steady savings, and long-term retention.",              "remedy": "Keep threshold clean and uncluttered."},
    {"code": "W4", "wall": "West",  "start_deg": 258.75, "end_deg": 270.00, "deity": "Pushpadanta",       "verdict": "highly_auspicious", "effect": "Material fulfillment, business gains, and prosperous investments.",                 "remedy": "Maintain clean, welcoming foyer lighting."},
    {"code": "W5", "wall": "West",  "start_deg": 270.00, "end_deg": 281.25, "deity": "Varuna",            "verdict": "auspicious",        "effect": "Stability, ethical governance, and dependable partnerships.",                       "remedy": "Keep balanced and clean."},
    {"code": "W6", "wall": "West",  "start_deg": 281.25, "end_deg": 292.50, "deity": "Asura",             "verdict": "avoid",             "effect": "Unnecessary mental worry and workplace contention.",                                "remedy": "Keep threshold clean, well-lit, and use neutral light colors."},
    {"code": "W7", "wall": "West",  "start_deg": 292.50, "end_deg": 303.75, "deity": "Shosha",            "verdict": "avoid",             "effect": "Emotional fatigue and low motivation (WNW detox zone).",                            "remedy": "Ensure strong ventilation and soft warm entryway lighting."},
    {"code": "W8", "wall": "West",  "start_deg": 303.75, "end_deg": 315.00, "deity": "Papayakshma",       "verdict": "avoid",             "effect": "NW corner restlessness and hasty decisions.",                                       "remedy": "Keep orderly, avoid clutter directly outside the doorway."},
]

# ----------------------------- All 40 Exact Everyday Items -----------------------------
# Format: key -> metadata strictly aligned with references/vastu-shastra-complete.md Section 5

def _item(
    category, label, measurement_type, ideal_zones, secondary_zones, avoid_zones,
    targets, avoid_deg, stand_instr, hold_instr, saral, shastra, remedies, conflicts=None, tol=16.0
):
    return {
        "category": category,
        "label": label,
        "question": f"How should I place or align {label}?",
        "measurement_type": measurement_type,
        "ideal_zones": ideal_zones,
        "secondary_zones": secondary_zones,
        "avoid_zones": avoid_zones,
        "target_facing_codes": ideal_zones + secondary_zones,
        "target_azimuths_deg": targets,
        "avoid_azimuths_deg": avoid_deg,
        "lock_tolerance_deg": tol,
        "stand_instruction": stand_instr,
        "hold_instruction": hold_instr,
        "saral_guidance": saral,
        "shastra_guidance": shastra,
        "conflicts_with": conflicts or [],
        "remedies": remedies,
        "source": "references/vastu-shastra-complete.md",
    }

ITEMS_40 = {
    # A. Work, Study & Electronics (1-8)
    "work_chair": _item(
        "Work, Study & Electronics", "Work / Office Chair", "facing_direction",
        ["NE", "E", "N"], [], ["SSW"], [45.0, 90.0, 0.0], [202.5],
        "Sit in your work chair looking straight at where your eyes face.",
        "Hold the phone flat in front of your chest pointing the top edge straight ahead.",
        "Sit with a solid wall behind you, facing North-East (45°), East (90°), or North (0°) for clear focus.",
        "Ishanya (NE, Guru) and Uttara (N, Budha) carry 1st-house Dik-Bala; Purva (E, Ravi) carries 10th-house Dik-Bala.",
        [{"step": 1, "action": "Rotate the chair to face N, NE, or E with a solid back wall.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Direct back to doorway or toilet wall"], 18.0,
    ),
    "study_desk": _item(
        "Work, Study & Electronics", "Study Desk for Students", "both_location_and_facing",
        ["WSW", "NE", "E"], ["N"], ["SSW"], [247.5, 45.0, 90.0], [202.5],
        "Stand in the room center to locate the desk corner, then sit to measure facing direction.",
        "Hold phone flat pointing from seat toward the desk front edge.",
        "Place the study desk in WSW (248°), NE (45°), or East (90°), and sit facing East or North-East.",
        "Sugriva Pada (W3, WSW 247.5°) governs Vidya retention; facing Purva/Ishanya aligns with Ravi and Guru Dik-Bala.",
        [{"step": 1, "action": "Pull desk away from a blank South wall so the student faces East or NE.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Overhead heavy beam", "Cluttered surface"], 18.0,
    ),
    "bookshelf": _item(
        "Work, Study & Electronics", "Bookshelf / Library", "zone_location",
        ["WSW", "W", "SW"], [], ["NE"], [247.5, 270.0, 225.0], [45.0],
        "Stand at the center of your room or home.",
        "Hold phone flat pointing toward the bookshelf wall.",
        "Place heavy bookshelves along the WSW (248°), West (270°), or SW (225°) wall. Avoid crowding NE.",
        "Nairritya and Sugriva (Prithvi quadrant) anchor heavy books and scholarly retention.",
        [{"step": 1, "action": "Shift heavy stacks out of the NE corner to West/WSW shelves.", "cost": "Free", "difficulty": "Medium", "renter_friendly": True, "reversible": True}],
        ["Heavy storage in NE"], 18.0,
    ),
    "laptop_screen": _item(
        "Work, Study & Electronics", "Computer Monitor / Laptop", "facing_direction",
        ["E", "N", "NE"], [], ["SSW"], [90.0, 0.0, 45.0], [202.5],
        "Sit in front of your screen as you normally work.",
        "Hold phone flat pointing behind the screen (the direction you face while working).",
        "Orient your screen setup so you face East (90°), North (0°), or NE (45°) while working, with tidy cables.",
        "Aligns visual attention with Surya (East), Budha (North), and Guru (NE) zones.",
        [{"step": 1, "action": "Angle the desk or monitor slightly toward N/NE/E; organize cables.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Glare behind screen"], 18.0,
    ),
    "wifi_router": _item(
        "Work, Study & Electronics", "Wi-Fi Router & Inverter / UPS", "zone_location",
        ["SE", "ESE"], ["NW"], ["NE", "SW"], [135.0, 112.5], [45.0, 225.0],
        "Stand at the center of your home or room.",
        "Hold phone flat pointing toward the router/inverter location.",
        "Keep Wi-Fi routers, inverters, and electrical panels in the South-East (135°) or ESE (112.5°).",
        "Thermal and electromagnetic equipment harmonizes with the Agneya (SE, Agni/Sukra) quadrant.",
        [{"step": 1, "action": "Relocate router to a ventilated SE or ESE shelf away from bed heads.", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Directly next to pillow", "Next to water purifier"], 18.0,
    ),
    "certificates": _item(
        "Work, Study & Electronics", "Certificates, Degrees & Trophies", "zone_location",
        ["S", "WSW"], ["W"], ["SSW"], [180.0, 247.5], [202.5],
        "Stand in the center of the room.",
        "Hold phone flat pointing toward the display wall.",
        "Display certificates and awards on the South (180°) or WSW (247.5°) wall.",
        "Dakshina (S) governs fame and recognition; WSW (Sugriva) honors scholarly mastery.",
        [{"step": 1, "action": "Move framed diplomas to the South or WSW wall in even lighting.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 18.0,
    ),
    "printer": _item(
        "Work, Study & Electronics", "Home Printer / Scanner", "zone_location",
        ["ESE", "NW"], ["SE"], ["NE"], [112.5, 315.0], [45.0],
        "Stand in the center of your study or office.",
        "Hold phone flat pointing toward the printer.",
        "Place printers and scanners in ESE (112.5°) or NW (315°) where active flow is supported.",
        "Vayu/Agni sectors handle rapid mechanical and communication output.",
        [{"step": 1, "action": "Keep paper tray closed and position on an ESE or NW side table.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 18.0,
    ),
    "music_art": _item(
        "Work, Study & Electronics", "Musical Instruments / Creative Art", "zone_location",
        ["ENE", "NNW", "SE"], ["E"], ["SSW"], [67.5, 337.5, 135.0], [202.5],
        "Stand at the center of the room.",
        "Hold phone flat pointing toward where instruments or art sit.",
        "Place musical instruments and creative art in ENE (68°), NNW (338°), or SE (135°).",
        "Apavatsa (ENE), Chandra/Budha (NNW), and Sukra (SE) nourish creativity and joy.",
        [{"step": 1, "action": "Display instruments in a bright ENE or SE corner free from dampness.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 20.0,
    ),

    # B. Bedroom, Sleep & Personal (9-15)
    "bed_head": _item(
        "Bedroom, Sleep & Personal", "Bed Headboard / Pillow Direction", "facing_direction",
        ["S", "E"], ["W"], ["N"], [180.0, 90.0], [0.0],
        "Lie or stand beside the bed looking toward the headboard/pillow wall.",
        "Hold phone flat pointing from the foot of the bed toward the pillow.",
        "Point your pillow/head South (180°) for deep rest or East (90°) for peaceful clarity. Avoid North (0°).",
        "Mayamata and Sushruta Samhita prescribe Dakshina-Shayana (180°) and Purva-Shayana (90°), avoiding Uttara (0°).",
        [{"step": 1, "action": "Rotate bed 90° or swap pillow end so head points South or East.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Mirror facing the bed", "Heavy beam overhead"], 18.0,
    ),
    "master_bedroom": _item(
        "Bedroom, Sleep & Personal", "Master Bed Room Zone", "zone_location",
        ["SW", "S"], ["W"], ["ESE", "SSW", "NE"], [225.0, 180.0], [112.5, 202.5, 45.0],
        "Stand at the center of your home (Brahmasthana).",
        "Hold phone flat pointing toward the master bedroom door/area.",
        "Best placed in South-West (225°) or South (180°) for restful stability and grounding.",
        "Nairritya (SW, Prithvi Tattva) provides stability and grounding; avoid ESE (churning) and SSW (depletion).",
        [{"step": 1, "action": "Use earthy warm curtains/bedding and anchor bed against the South/West wall.", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Unscreened mirror facing bed"], 20.0,
    ),
    "kids_bedroom": _item(
        "Bedroom, Sleep & Personal", "Children's Bedroom", "zone_location",
        ["E", "WSW", "W"], ["NW"], ["SSW", "SE"], [90.0, 247.5, 270.0], [202.5, 135.0],
        "Stand at the center of your home.",
        "Hold phone flat pointing toward the children's bedroom.",
        "Best in East (90°), WSW (247.5°), or West (270°) to support steady learning and rest.",
        "Combines Surya vitality (E) and Sugriva Vidya retention (WSW).",
        [{"step": 1, "action": "Ensure study desk faces East/NE and pillow points South or East.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 18.0,
    ),
    "guest_bedroom": _item(
        "Bedroom, Sleep & Personal", "Guest Bedroom", "zone_location",
        ["NW"], ["W", "N"], ["SW"], [315.0], [225.0],
        "Stand at the center of your home.",
        "Hold phone flat pointing toward the guest room.",
        "Best in North-West (315°) for pleasant, harmonious hospitality.",
        "Vayavya (NW, Chandra/Vayu) supports movement, alliances, and welcoming short stays.",
        [{"step": 1, "action": "Keep well-ventilated with light airy linen colors.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 20.0,
    ),
    "wardrobe": _item(
        "Bedroom, Sleep & Personal", "Heavy Wardrobe / Almirah", "zone_location",
        ["SW", "S", "W"], ["WSW"], ["NE"], [225.0, 180.0, 270.0], [45.0],
        "Stand in the center of the bedroom.",
        "Hold phone flat pointing toward the wardrobe wall.",
        "Anchor heavy wardrobes against South-West (225°), South (180°), or West (270°) walls, opening North or East.",
        "Prithvi Tattva sector holds weight so Ishanya (NE) and Brahmasthana remain light.",
        [{"step": 1, "action": "Move tall heavy almirahs off the NE corner to South or West walls.", "cost": "Free", "difficulty": "Medium", "renter_friendly": True, "reversible": True}],
        ["Blocking natural morning light"], 20.0,
    ),
    "mirror": _item(
        "Bedroom, Sleep & Personal", "Dressing Mirror", "facing_direction",
        ["N", "E"], [], ["S", "SE"], [0.0, 90.0], [180.0, 135.0],
        "Stand facing the mirror as you use it.",
        "Hold phone flat pointing toward the mirror wall.",
        "Mount mirrors on the North (0°) or East (90°) wall. Never face a mirror directly toward a sleeping bed.",
        "Prakasha and Jala reflections harmonize on Uttara (Budha) and Purva (Ravi) walls without disrupting Shayana-Shuddhi.",
        [{"step": 1, "action": "Cover a fixed bed-facing mirror with a light breathable curtain at night.", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Directly reflecting the bed"], 18.0,
    ),
    "wall_clock": _item(
        "Bedroom, Sleep & Personal", "Wall Clock", "zone_location",
        ["N", "NE", "E"], [], ["S"], [0.0, 45.0, 90.0], [180.0],
        "Stand in the center of the room.",
        "Hold phone flat pointing toward the wall holding the clock.",
        "Hang working clocks on the North (0°), NE (45°), or East (90°) wall. Replace stopped batteries promptly.",
        "Progressive solar and mercurial axes (Uttara to Purva) symbolize constructive flow of time.",
        [{"step": 1, "action": "Hang clock on N/E/NE wall and keep it running accurately.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Stopped clock", "Directly above door frame"], 18.0,
    ),

    # C. Kitchen, Dining & Water (16-23)
    "kitchen_stove": _item(
        "Kitchen, Dining & Water", "Kitchen Gas Stove / Hob", "both_location_and_facing",
        ["SE"], ["NW", "E"], ["NE", "SW"], [135.0, 90.0], [45.0, 225.0],
        "Stand at the kitchen center to check zone, then stand as cooking to check facing direction.",
        "Hold phone flat pointing toward the stove burner or straight ahead while cooking.",
        "Place stove in the South-East (135°) corner so you cook facing East (90°).",
        "Agneya (SE, Agni/Sukra) is the primary hearth zone; Purva facing aligns with Surya.",
        [{"step": 1, "action": "If sink and stove share a slab, place a wooden board or small green plant between them.", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Adjacent sink with no divider", "Under overhead water tank"], 18.0,
    ),
    "kitchen_sink": _item(
        "Kitchen, Dining & Water", "Kitchen Sink / Dishwashing Tap", "zone_location",
        ["NE", "N"], ["NNE"], ["SE", "S"], [45.0, 0.0], [135.0, 180.0],
        "Stand at the center of the kitchen.",
        "Hold phone flat pointing toward the sink tap.",
        "Place the kitchen sink toward NE (45°) or North (0°), separated from the gas stove.",
        "Jala Tattva occupies Ishanya/Uttara so Water and Agni remain balanced.",
        [{"step": 1, "action": "Insert a natural wooden or green stone divider between sink and burner.", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Directly touching stove burner"], 18.0,
    ),
    "drinking_water": _item(
        "Kitchen, Dining & Water", "Drinking Water Filter / Earthen Pitcher", "zone_location",
        ["NE", "NNE", "N"], [], ["SE", "SW"], [45.0, 22.5, 0.0], [135.0, 225.0],
        "Stand at the center of the kitchen or home.",
        "Hold phone flat pointing toward the water filter or pitcher.",
        "Keep drinking water in NE (45°), NNE (22.5°), or North (0°). Keep out of South-East fire zone.",
        "Ishanya and Apaha Padas form the pure Jala Tattva quadrant.",
        [{"step": 1, "action": "Shift countertop pitcher or purifier to the North/NE counter.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Next to stove flame"], 18.0,
    ),
    "refrigerator": _item(
        "Kitchen, Dining & Water", "Refrigerator", "zone_location",
        ["SE", "S", "W"], ["NW"], ["NE"], [135.0, 180.0, 270.0], [45.0],
        "Stand at the kitchen center.",
        "Hold phone flat pointing toward the refrigerator.",
        "Best in SE (135°), South (180°), West (270°), or NW (315°), with 3 inches wall clearance for airflow.",
        "Keeps heavy thermal appliances out of the light NE Ishanya quadrant.",
        [{"step": 1, "action": "Leave ventilation gap behind coils and avoid blocking the NE corner.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Flush against wall with zero ventilation"], 20.0,
    ),
    "microwave": _item(
        "Kitchen, Dining & Water", "Microwave / Oven / Air Fryer", "zone_location",
        ["SE", "S"], ["SSE"], ["NE", "N"], [135.0, 180.0], [45.0, 0.0],
        "Stand at the kitchen center.",
        "Hold phone flat pointing toward the oven counter.",
        "Keep thermal appliances on the South-East (135°) or South (180°) counter.",
        "Agneya/Dakshina thermal sector harmonizes heating appliances.",
        [{"step": 1, "action": "Move microwave off the North/NE counter onto the SE or South slab.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Beside open water pitcher"], 18.0,
    ),
    "pantry_grains": _item(
        "Kitchen, Dining & Water", "Grain, Pulse & Pantry Storage", "zone_location",
        ["SW", "SSE", "W"], ["S"], ["NE"], [225.0, 157.5, 270.0], [45.0],
        "Stand at the kitchen center.",
        "Hold phone flat pointing toward the grain storage cabinets.",
        "Store heavy grain bins in SW (225°), SSE (157.5°), or West (270°) cabinets.",
        "Prithvi sector anchors nourishment reserves and heavy jars.",
        [{"step": 1, "action": "Keep heaviest rice/flour jars on lower SW/West shelves.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 20.0,
    ),
    "dining_table": _item(
        "Kitchen, Dining & Water", "Dining Table", "both_location_and_facing",
        ["W", "E"], ["N"], ["SSW"], [270.0, 90.0], [202.5],
        "Stand at the home/room center to locate, then sit to measure facing direction.",
        "Hold phone flat pointing toward the table or straight ahead while seated.",
        "Best in West (270°) or East (90°). Face East, North, or West while eating.",
        "Varuna/Pushpadanta (West) supports nourishment; facing Purva (East) aids digestive Agni.",
        [{"step": 1, "action": "Prefer seats facing East or North during main meals.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Directly in front of open toilet door"], 18.0,
    ),
    "aquarium": _item(
        "Kitchen, Dining & Water", "Aquarium / Indoor Water Fountain", "zone_location",
        ["NE", "N", "ENE"], [], ["SE", "SW"], [45.0, 0.0, 67.5], [135.0, 225.0],
        "Stand at the living room or home center.",
        "Hold phone flat pointing toward the water feature.",
        "Keep aquariums/fountains in NE (45°), North (0°), or ENE (68°). Avoid bedrooms, SE, and SW.",
        "Pure moving Jala belongs strictly in the Ishanya/Uttara quadrant.",
        [{"step": 1, "action": "Keep water clean and aerated; shift out of SE or SW corners.", "cost": "Free", "difficulty": "Medium", "renter_friendly": True, "reversible": True}],
        ["Inside bedroom", "Directly opposing stove"], 18.0,
    ),

    # D. Sacred, Financial & Health (24-29)
    "meditation": _item(
        "Sacred, Financial & Health", "Meditation & Pooja Altar", "both_location_and_facing",
        ["NE", "E"], ["N"], ["SSW", "S"], [45.0, 90.0], [202.5, 180.0],
        "Stand at the center of the home to check altar zone, then sit facing it.",
        "Hold phone flat pointing straight toward the altar.",
        "Place altar in NE (45°) or East (90°), slightly elevated, clean, and face East or NE during prayer.",
        "Ishanya (NE, Guru/Ishana) is the sacred head of the Paramashayika Vastu Purusha Mandala.",
        [{"step": 1, "action": "Clear boxes/shoes from NE and keep a clean soft warm lamp there.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Sharing wall with toilet", "Under staircase"], 18.0,
    ),
    "locker": _item(
        "Sacred, Financial & Health", "Financial Safe / Cash Locker", "both_location_and_facing",
        ["N", "NE"], ["SW"], ["SSW", "WNW"], [0.0, 45.0], [202.5, 292.5],
        "Back the safe to SW/South wall, then stand facing its door.",
        "Hold phone flat pointing outward in the direction the locker door opens.",
        "Back safe against a solid SW/South wall so the door opens North (0°) or NE (45°).",
        "Uttara (Kubera/Budha, Bhallata/Soma Padas) governs treasury flow anchored by Prithvi in SW.",
        [{"step": 1, "action": "Keep interior tidy and orient door opening toward North or East.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Under overhead beam", "Facing toilet"], 18.0,
    ),
    "medicine_box": _item(
        "Sacred, Financial & Health", "Medicine Box / First-Aid Kit", "zone_location",
        ["NNE", "NE"], [], ["SE", "SSW"], [22.5, 45.0], [135.0, 202.5],
        "Stand at the center of your home.",
        "Hold phone flat pointing toward the medicine cabinet.",
        "Store medicines and first-aid in NNE (22.5°) away from kitchen heat and moisture.",
        "Apaha and Apavatsa preside over NNE (11.25°–33.75°), governing healing and immunity.",
        [{"step": 1, "action": "Move daily medicines out of SE/SSW to a cool dry NNE shelf (always discard expired items).", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Heat/humidity exposure"], 16.0,
    ),
    "yoga_exercise": _item(
        "Sacred, Financial & Health", "Yoga Mat / Exercise Space", "both_location_and_facing",
        ["NE", "E", "SSE"], [], ["SSW"], [45.0, 90.0, 157.5], [202.5],
        "Stand at your practice spot facing forward.",
        "Hold phone flat pointing where you look during pranayama/exercise.",
        "Use NE/East for pranayama & meditative yoga; SSE (157.5°) for strength training.",
        "Ishanya/Purva uplift sattvic breath; SSE (Savitra) supports physical stamina.",
        [{"step": 1, "action": "Unroll mat facing East/NE near a ventilated window.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 18.0,
    ),
    "family_photos": _item(
        "Sacred, Financial & Health", "Family Photographs", "zone_location",
        ["SW", "ENE"], ["E"], ["SSW"], [225.0, 67.5], [202.5],
        "Stand at the room center.",
        "Hold phone flat pointing toward the wall with family portraits.",
        "Display joyful family photos on the SW (225°) or ENE (68°) wall.",
        "Nairritya anchors family bonds; ENE lifts shared household joy.",
        [{"step": 1, "action": "Hang bright framed family photos together on SW or ENE walls.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 20.0,
    ),
    "ancestral_photos": _item(
        "Sacred, Financial & Health", "Ancestral / Late Forebears' Portraits", "zone_location",
        ["S", "SW"], [], ["NE"], [180.0, 225.0], [45.0],
        "Stand at the room center.",
        "Hold phone flat pointing toward the portrait wall.",
        "Honor departed elders on the South (180°) or SW (225°) wall, separate from the Pooja altar.",
        "Pitri Pada (SW) and Dakshina (S) respectfully honor lineage separately from Ishanya.",
        [{"step": 1, "action": "Keep ancestral frames respectfully on a dedicated South/SW wall.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Inside the Pooja altar"], 18.0,
    ),

    # E. Living Room, Threshold, Utility & Disposal (30-40)
    "main_door": _item(
        "Living, Threshold & Utility", "Main Entrance Door", "pada_position",
        ["N", "E", "W", "S"], [], ["SW", "SE", "NW"], [343.0, 354.0, 5.0, 73.0, 84.0, 174.0, 253.0, 264.0, 275.0], [320.0, 331.0, 50.0, 118.0, 129.0, 140.0, 185.0, 196.0, 208.0, 219.0, 230.0, 286.0, 298.0, 309.0],
        "Step 1 (Location): Stand at the CENTER of your home and point toward the main door to find the exact 32-Pada sector. Step 2 (Facing): Stand inside looking straight out to record facing direction separately.",
        "Hold phone flat level with the floor toward the doorway.",
        "Favorable Padas: N3-N5 (338°-11°), E3-E4 (68°-90°), S4 (169°-180°), W3-W5 (248°-281°). Keep well-lit and squeak-free.",
        "Brihat Samhita (53.70-75) and Mayamata (Ch. 9) classify all 32 outer Padas for Mukhya Dvara assessment.",
        [{"step": 1, "action": "Ensure smooth hinges, bright warm entrance lamp, clear threshold, and neat nameplate.", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Direct shoe rack blocking swing", "Broken bell or dim entry"], 6.0,
    ),
    "sofa_seating": _item(
        "Living, Threshold & Utility", "Living Room Sofa / Host Seating", "both_location_and_facing",
        ["S", "W"], ["SW"], ["NE"], [180.0, 270.0], [45.0],
        "Check sofa backing wall (S/W), then sit to measure facing direction (N/E).",
        "Hold phone flat pointing straight ahead from the main host seat.",
        "Anchor sofa against South (180°) or West (270°) wall so the host faces North (0°) or East (90°).",
        "Gives Earth support behind while opening gaze toward Budha and Surya.",
        [{"step": 1, "action": "Pull sofa flush to S/W wall where room layout safely permits.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 18.0,
    ),
    "shoe_rack": _item(
        "Living, Threshold & Utility", "Shoe Rack", "zone_location",
        ["W", "NW", "SW"], [], ["NE", "E"], [270.0, 315.0, 225.0], [45.0, 90.0],
        "Stand at the entry hall or home center.",
        "Hold phone flat pointing toward the shoe cabinet.",
        "Keep a closed shoe cabinet in West (270°), NW (315°), or SW (225°). Never in NE or blocking the door.",
        "Protects sacred Ishanya (NE) head and keeps Mukhya Dvara threshold unobstructed.",
        [{"step": 1, "action": "Switch open rack to a closed cabinet shifted slightly away from NE/doorway.", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Blocking main doorway", "Inside NE corner"], 18.0,
    ),
    "indoor_plants": _item(
        "Living, Threshold & Utility", "Indoor Living Plants", "zone_location",
        ["ENE", "E", "N", "NE"], [], ["SW"], [67.5, 90.0, 0.0, 45.0], [225.0],
        "Stand at the center of your home or living room.",
        "Hold phone flat pointing toward the plant area.",
        "Place Tulsi and lush green plants in ENE (68°), East (90°), North (0°), or NE (45°). Avoid thorny plants indoors.",
        "Apavatsa and Jayanta Padas (N to E) circulate living prana and natural daylight.",
        [{"step": 1, "action": "Move small potted greens near sunlit E/NE/N windows; prune dried leaves.", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Thorny cacti in living space"], 20.0,
    ),
    "washing_machine": _item(
        "Living, Threshold & Utility", "Washing Machine / Laundry", "zone_location",
        ["ESE", "WNW", "NW"], [], ["NE", "SW"], [112.5, 292.5, 315.0], [45.0, 225.0],
        "Stand at the center of your home.",
        "Hold phone flat pointing toward the washing machine.",
        "Best in ESE (112.5°), WNW (292.5°), or NW (315°).",
        "ESE (Bhrisha, churning) and WNW (Rudra/Shosha, cleansing & drainage) suit laundry.",
        [{"step": 1, "action": "Ensure neat drainage hoses, closed lid, and dry ventilated utility floor.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Damp leaks near electrical outlets"], 18.0,
    ),
    "toilet_seat": _item(
        "Living, Threshold & Utility", "Toilet / WC Seat", "both_location_and_facing",
        ["SSW", "WNW", "NW"], [], ["NE", "N", "E"], [202.5, 292.5, 315.0], [45.0, 0.0, 90.0],
        "Check room zone from home center; check seat axis separately (prefer N/S facing).",
        "Hold phone flat pointing toward the WC room or straight ahead when seated.",
        "Best located in SSW (202.5°), WNW (292.5°), or NW (315°). Prefer N/S facing axis and keep door shut.",
        "Elimination/detox sectors contain downward Apana Vayu currents.",
        [{"step": 1, "action": "Keep bathroom door closed, exhaust fan working, and place a small bowl of sea salt replaced weekly.", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Wet floor", "Poor ventilation"], 18.0,
    ),
    "dustbin": _item(
        "Living, Threshold & Utility", "Dustbin / Trash Can", "zone_location",
        ["SSW", "WNW", "NW"], [], ["NE", "N", "SE"], [202.5, 292.5, 315.0], [45.0, 0.0, 135.0],
        "Stand at the room or home center.",
        "Hold phone flat pointing toward the trash can.",
        "Place covered bins in SSW (202.5°), WNW (292.5°), or NW (315°). Never in NE, N, or SE.",
        "Keeps disposal aligned with elimination sectors rather than wisdom or hearth zones.",
        [{"step": 1, "action": "Use a lidded bin moved out of NE/N and empty daily.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Open uncovered bin in kitchen"], 18.0,
    ),
    "broom_mop": _item(
        "Living, Threshold & Utility", "Broom, Mop & Cleaning Tools", "zone_location",
        ["SSW", "WNW"], ["NW"], ["NE", "N"], [202.5, 292.5], [45.0, 0.0],
        "Stand at the room center.",
        "Hold phone flat pointing toward the utility closet.",
        "Store cleaning tools out of sight in SSW (202.5°) or WNW (292.5°) utility space.",
        "Keeps disposal tools discreet and clear of sacred/living sightlines.",
        [{"step": 1, "action": "Tuck horizontally inside a closed cabinet away from the main entry.", "cost": "Free", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        [], 18.0,
    ),
    "staircase": _item(
        "Living, Threshold & Utility", "Staircase", "zone_location",
        ["S", "W", "SW"], [], ["NE"], [180.0, 270.0, 225.0], [45.0],
        "Stand at the center of the building.",
        "Hold phone flat pointing toward the stairwell base.",
        "Heavy staircases belong in South (180°), West (270°), or SW (225°), never center or NE. Safety/code always comes first.",
        "Heavy structural mass anchors Nairritya/Dakshina/Paschima leaving Brahmasthana unburdened.",
        [{"step": 1, "action": "Keep stairs brightly lit with handrails and clear of storage underneath (never alter structure without an engineer).", "cost": "Low", "difficulty": "Easy", "renter_friendly": True, "reversible": True}],
        ["Clutter or Pooja altar under stairs"], 20.0,
    ),
    "overhead_tank": _item(
        "Living, Threshold & Utility", "Overhead Water Tank", "zone_location",
        ["W", "SW"], [], ["NE", "SE"], [270.0, 225.0], [45.0, 135.0],
        "Stand at the center of the roof/home.",
        "Hold phone flat pointing toward the overhead tank position.",
        "Elevate heavy roof water tanks in West (270°) or SW (225°), never in NE. Verify structural slab load with an engineer.",
        "Elevated water weight anchors Varuna/Nairritya without pressing down on Ishanya.",
        [{"step": 1, "action": "Keep tank insulated, clean, and leak-free (consult structural engineer before any relocation).", "cost": "High", "difficulty": "Hard", "renter_friendly": False, "reversible": False}],
        ["Over bedroom structural load limits"], 20.0,
    ),
    "underground_water": _item(
        "Living, Threshold & Utility", "Underground Water Sump / Borewell", "zone_location",
        ["NE", "NNE", "N"], [], ["SW", "SE"], [45.0, 22.5, 0.0], [225.0, 135.0],
        "Stand at the center of the plot.",
        "Hold phone flat pointing toward the sump/borewell.",
        "Place underground sumps/borewells in NE (45°), NNE (22.5°), or North (0°). Never excavate in SW or SE.",
        "Pure Jala quadrant in Ishanya/Uttara; SW excavation weakens Prithvi foundation.",
        [{"step": 1, "action": "Ensure safe sealed cover, waterproofing, and clean drainage away from foundations.", "cost": "High", "difficulty": "Hard", "renter_friendly": False, "reversible": False}],
        ["Seepage near foundation footings"], 18.0,
    ),
}

# ----------------------------- Circular Math & Lookups -----------------------------

def normalize_deg(deg):
    return float(deg) % 360.0


def angular_diff_signed(current, target):
    """Shortest signed turn in [-180, +180): positive = turn right (CW), negative = turn left (CCW)."""
    return ((float(target) - float(current) + 540.0) % 360.0) - 180.0


def get_zone_16(deg):
    d = normalize_deg(deg)
    best = None
    best_dist = 999.0
    for code, z in ZONES_16.items():
        dist = abs(angular_diff_signed(d, z["center_azimuth_deg"]))
        if dist < best_dist:
            best_dist = dist
            best = z
    return best


def get_pada_32(deg):
    d = normalize_deg(deg)
    for p in PADAS_32:
        if p["start_deg"] <= d < p["end_deg"]:
            return p
    return PADAS_32[0]


def _beep_profile(status, min_abs_delta):
    """7-tier precision homing beacon parameters for Web Audio scheduler."""
    if status == "avoid_warning":
        return {"tier": "avoid_warning", "freq_hz": 150, "interval_ms": 620, "label": "Avoid zone warning"}
    if status == "locked":
        return {"tier": "locked", "freq_hz": 528, "interval_ms": 0, "label": "Locked harmonic chime"}
    if min_abs_delta <= 10.0:
        return {"tier": "precision", "freq_hz": 680, "interval_ms": 130, "label": "Very close — hold steady"}
    if min_abs_delta <= 20.0:
        return {"tier": "close", "freq_hz": 540, "interval_ms": 220, "label": "Close — slow turn"}
    if min_abs_delta <= 45.0:
        return {"tier": "approaching", "freq_hz": 410, "interval_ms": 380, "label": "Approaching target"}
    if min_abs_delta <= 90.0:
        return {"tier": "mid", "freq_hz": 310, "interval_ms": 650, "label": "Turn toward target"}
    return {"tier": "far", "freq_hz": 260, "interval_ms": 1000, "label": "Far — rotate steadily"}


def _astro_vastu_overlay(chart_data, zone_code):
    """Synthesize Personal Astro-Vastu notes (D1 4th, D4, Dik-Bala, SAV) transparently."""
    if not isinstance(chart_data, dict) or not chart_data.get("planets"):
        return None
    vc = chart_data.get("vastu_compass") or {}
    dz = vc.get("directional_zones") or {}
    # Map 16-zone codes to nearest 8-direction key for SAV/Graha lookup
    map8 = {
        "N": "N", "NNE": "NE", "NE": "NE", "ENE": "NE",
        "E": "E", "ESE": "SE", "SE": "SE", "SSE": "S",
        "S": "S", "SSW": "SW", "SW": "SW", "WSW": "W",
        "W": "W", "WNW": "NW", "NW": "NW", "NNW": "N",
    }
    z8_key = map8.get(zone_code, "N")
    z8 = dz.get(z8_key) or {}
    d4_lagna = (chart_data.get("vargas") or {}).get("D4", {}).get("lagna", {}).get("sign")
    sav_houses = (chart_data.get("ashtakavarga") or {}).get("sarvashtakavarga_by_house") or {}
    h4_sav = (sav_houses.get("House_4") or {}).get("bindus")
    planets = chart_data.get("planets") or []
    p_h4 = [p.get("body") for p in planets if isinstance(p, dict) and p.get("house") == 4]

    sav_val = z8.get("directional_sav_bindus")
    is_siddha = bool(sav_val is not None and sav_val >= 30)
    return {
        "direction_8": z8_key,
        "ruling_graha": z8.get("ruling_graha"),
        "natal_house": z8.get("natal_graha_house"),
        "natal_dignity": z8.get("natal_dignity"),
        "directional_sav_bindus": sav_val,
        "personal_siddha": is_siddha,
        "d1_house4_occupants": p_h4,
        "d1_house4_sav": h4_sav,
        "d4_lagna": d4_lagna,
        "note": (
            f"Natal {z8.get('ruling_graha', '—')} sits in House {z8.get('natal_graha_house', '—')} "
            f"({z8.get('natal_dignity', '—')}), Directional SAV {sav_val if sav_val is not None else '—'} bindus"
            f"{' (Personal Siddha Direction)' if is_siddha else ''}. "
            f"D4 (Chaturthamsa) rises in {d4_lagna or '—'}."
        ),
        "priority_hierarchy": "Safety & structure -> Property geometry -> General Vastu -> Room/item rule -> Personal Astro-Vastu",
    }


# Separate facing vs location azimuth targets for dual-measurement items (P1-24)
# Keys strictly match ITEMS_40 keys.
MODE_TARGETS_SPLIT = {
    "sofa_seating": {"facing": [0.0, 90.0], "location": [180.0, 270.0, 225.0], "avoid_facing": [180.0], "avoid_location": [45.0]},
    "kitchen_stove": {"facing": [90.0], "location": [135.0], "avoid_facing": [180.0], "avoid_location": [45.0, 225.0]},
    "toilet_seat": {"facing": [0.0, 180.0], "location": [202.5, 292.5, 315.0], "avoid_facing": [90.0, 45.0], "avoid_location": [45.0, 0.0, 90.0]},
    "work_chair": {"facing": [0.0, 45.0, 90.0], "location": [225.0, 270.0, 180.0], "avoid_facing": [180.0], "avoid_location": [112.5]},
    "study_desk": {"facing": [45.0, 90.0, 0.0], "location": [247.5, 90.0, 45.0], "avoid_facing": [180.0], "avoid_location": [202.5]},
    "locker": {"facing": [0.0, 90.0], "location": [225.0, 180.0, 270.0], "avoid_facing": [180.0], "avoid_location": [45.0, 202.5]},
    "meditation": {"facing": [45.0, 90.0, 0.0], "location": [45.0, 22.5, 67.5], "avoid_facing": [180.0], "avoid_location": [225.0, 180.0]},
    "dining_table": {"facing": [90.0, 0.0, 270.0], "location": [270.0, 90.0], "avoid_facing": [180.0], "avoid_location": [225.0]},
    "yoga_exercise": {"facing": [45.0, 90.0, 0.0], "location": [45.0, 90.0, 0.0], "avoid_facing": [180.0], "avoid_location": [225.0]},
}


def evaluate_vastu_heading(item_key, heading_deg, chart_data=None, mode="facing"):
    """Evaluate a live compass heading against one of the 40 Vastu items + 16 zones + 32 Padas."""
    if item_key not in ITEMS_40:
        item_key = "work_chair"
    item = ITEMS_40[item_key]
    eff_mode = "location" if str(mode or "").strip().lower() == "location" else "facing"
    deg = normalize_deg(heading_deg)
    zone = get_zone_16(deg)
    pada = get_pada_32(deg)

    split_cfg = MODE_TARGETS_SPLIT.get(item_key)
    if split_cfg:
        active_targets = split_cfg[eff_mode]
        active_avoids = split_cfg.get(f"avoid_{eff_mode}", item["avoid_azimuths_deg"])
    else:
        active_targets = item["target_azimuths_deg"]
        active_avoids = item["avoid_azimuths_deg"]

    # Shortest signed delta to nearest target azimuth (taking sector tolerance into account)
    best_delta = 180.0
    best_target = active_targets[0]
    for t in active_targets:
        d = angular_diff_signed(deg, t)
        if abs(d) < abs(best_delta):
            best_delta = d
            best_target = t

    tol = float(item.get("lock_tolerance_deg", 16.0))
    # Distance to the nearest VALID boundary (0 when inside target sector!)
    dist_to_boundary = max(0.0, abs(best_delta) - tol)

    in_avoid = False
    if item_key == "main_door":
        in_avoid = pada["verdict"] == "avoid"
        locked = pada["verdict"] in ("highly_auspicious", "auspicious")
    elif split_cfg:
        in_avoid = any(abs(angular_diff_signed(deg, a)) <= 14.0 for a in active_avoids)
        locked = (abs(best_delta) <= tol) and not in_avoid
    else:
        in_avoid = zone["code"] in item["avoid_zones"] or any(abs(angular_diff_signed(deg, a)) <= 14.0 for a in active_avoids)
        locked = (abs(best_delta) <= tol) and not in_avoid

    if in_avoid:
        status = "avoid_warning"
    elif locked:
        status = "locked"
    elif dist_to_boundary <= 10.0:
        status = "precision"
    elif dist_to_boundary <= 20.0:
        status = "close"
    elif dist_to_boundary <= 45.0:
        status = "approaching"
    else:
        status = "far"

    proximity_score = 1.0 if locked else (0.0 if in_avoid else round(max(0.0, 1.0 - (dist_to_boundary / 135.0)), 3))
    turn_dir = "aligned" if locked else ("right" if best_delta > 0 else "left")

    return {
        "item_key": item_key,
        "item_label": item["label"],
        "category": item["category"],
        "mode": eff_mode,
        "measurement_type": item["measurement_type"],
        "heading_deg": round(deg, 1),
        "zone_16": zone,
        "pada_32": pada,
        "nearest_target_deg": best_target,
        "turn_delta_deg": round(best_delta, 1),
        "dist_to_boundary_deg": round(dist_to_boundary, 1),
        "turn_direction": turn_dir,
        "status": status,
        "in_avoid_zone": in_avoid,
        "proximity_score": proximity_score,
        "beep_profile": _beep_profile(status, dist_to_boundary),
        "stand_instruction": item["stand_instruction"],
        "hold_instruction": item["hold_instruction"],
        "saral_guidance": item["saral_guidance"],
        "shastra_guidance": item["shastra_guidance"],
        "conflicts_with": item["conflicts_with"],
        "remedies": item["remedies"],
        "ideal_zones": item["ideal_zones"],
        "avoid_zones": item["avoid_zones"],
        "target_azimuths_deg": active_targets,
        "avoid_azimuths_deg": active_avoids,
        "astro_vastu": _astro_vastu_overlay(chart_data, zone["code"]),
        "safety_note": "Structural, electrical, ventilation, and fire safety always take precedence over traditional placement preferences.",
        "source": item["source"],
    }


def evaluate_home_map(entries, chart_data=None):
    """
    Transparently score a saved My Home Vastu Map.
    Weights: locked/ideal=100, approaching/mixed=68, far/caution=45, avoid=25.
    """
    if not isinstance(entries, list) or not entries:
        return {
            "overall_score": None,
            "aligned_count": 0,
            "attention_count": 0,
            "total_items": 0,
            "items": [],
            "methodology": "Average of recorded items (Ideal=100, Secondary/Approaching=68, Neutral=45, Avoid=25). Reflects traditional alignment only, never scientific verdicts.",
        }

    score_map = {"locked": 100, "precision": 82, "close": 72, "approaching": 60, "far": 45, "avoid_warning": 25}
    assessed = []
    aligned = 0
    attention = 0
    total_score = 0
    for e in entries[:40]:
        if not isinstance(e, dict):
            continue
        k = str(e.get("item_key") or "work_chair")
        hd = float(e.get("heading_deg", 0.0))
        res = evaluate_vastu_heading(k, hd, chart_data=chart_data)
        sc = score_map.get(res["status"], 50)
        total_score += sc
        if res["status"] == "locked":
            aligned += 1
        elif res["status"] == "avoid_warning":
            attention += 1
        assessed.append({
            "id": e.get("id"),
            "room": e.get("room") or "Home",
            "item_key": k,
            "item_label": res["item_label"],
            "heading_deg": res["heading_deg"],
            "zone_code": res["zone_16"]["code"],
            "pada_code": res["pada_32"]["code"],
            "status": res["status"],
            "score": sc,
            "remedy": res["remedies"][0]["action"] if res["remedies"] else "",
        })

    n = len(assessed) or 1
    return {
        "overall_score": round(total_score / float(n)),
        "aligned_count": aligned,
        "attention_count": attention,
        "total_items": len(assessed),
        "items": assessed,
        "methodology": "Weighted mean of saved items (Ideal=100, Precision=82, Close=72, Approaching=60, Off=45, Avoid=25). Represents alignment with traditional rules only.",
    }


def get_vastu_catalog():
    """Return full 16 zones, 32 Padas, and 40 exact items for frontend & API."""
    return {
        "zones_16": ZONES_16,
        "padas_32": PADAS_32,
        "items_40": ITEMS_40,
        "counts": {"zones": len(ZONES_16), "padas": len(PADAS_32), "items": len(ITEMS_40)},
    }
