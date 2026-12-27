#!/usr/bin/env python3
"""
hastarekha_rules.py - Versioned Executable Hastarekha & Western Palmistry Rule Engine

Grounds interpretations strictly in `references/hastarekha-samudrika.md` and the
classic palmistry texts in `Astrology/Palmistry/` (Cheiro, Benham, Dale, K. C. Sen).
Produces distinct Saral (warm, plain) and Shastra (scholarly, cited) outputs,
side-by-side Indian vs Western comparisons, and dual-hand comparisons.
"""

RULE_VERSION = "2.0.0"

HASTAREKHA_RULES = [
    {
        "rule_id": "W1",
        "tradition": "western",
        "name": "Straight Head Line",
        "feature": "head",
        "tag": "straight_across",
        "saral": "Your central palm line runs relatively straight across, which traditional Western palmistry links with a practical, step-by-step mindset and grounded planning.",
        "shastra": "Cheiro (*Palmistry for All*, Part I Ch. II) associates a straight transverse Head Line (*Matri/Budhi Rekha*) with practical reasoning, factual judgment, and structured execution.",
        "source_doc": "Cheiro — Palmistry for All",
        "chapter_ref": "Part I, Ch. II",
    },
    {
        "rule_id": "W2",
        "tradition": "western",
        "name": "Sloping Head Line toward Moon",
        "feature": "head",
        "tag": "descends_moon",
        "saral": "Your central line slopes gently downward toward the outer base of the palm, classically linked with vivid imagination, creative problem-solving, and intuitive reflection.",
        "shastra": "Cheiro (Part I, Ch. II) links a Head Line curving down toward the Mount of Moon (*Chandra Parvata*) with imaginative faculty, artistic sympathy, and associative thinking.",
        "source_doc": "Cheiro — Palmistry for All",
        "chapter_ref": "Part I, Ch. II",
    },
    {
        "rule_id": "W3",
        "tradition": "western",
        "name": "Joined Head and Life Origin",
        "feature": "head",
        "tag": "joined_life",
        "saral": "Your Head and Life creases start close together near the thumb web, traditionally symbolizing thoughtful caution and weighing risks before taking big steps.",
        "shastra": "Cheiro (Part I, Ch. II) records that a shared initial segment between Head and Life lines signifies circumspection, restraint, and sensitivity to early surroundings.",
        "source_doc": "Cheiro — Palmistry for All",
        "chapter_ref": "Part I, Ch. II",
    },
    {
        "rule_id": "W4",
        "tradition": "western",
        "name": "Separated Head and Life Origin",
        "feature": "head",
        "tag": "separated_life",
        "saral": "A noticeable gap separates the start of your Head and Life creases, traditionally linked with independent initiative and comfort making your own decisions.",
        "shastra": "Cheiro (Part I, Ch. II) reads a clear initial separation between Head and Life lines as self-reliance, quick decision-making, and readiness to act independently.",
        "source_doc": "Cheiro — Palmistry for All",
        "chapter_ref": "Part I, Ch. II",
    },
    {
        "rule_id": "W5",
        "tradition": "western",
        "name": "Inner Mars Supporting Arc",
        "feature": "mars",
        "tag": "inner_arc",
        "saral": "An inner arc running beside the Life crease is traditionally read as a quiet sign of resilience, steady inner energy, and supportive backing.",
        "shastra": "Cheiro (Part I, Ch. IV) notes an inner Mars line (*Mangala Rekha*) paralleling the Life Line as a classical indicator of vitality reserves and protective steadiness.",
        "source_doc": "Cheiro — Palmistry for All",
        "chapter_ref": "Part I, Ch. IV",
    },
    {
        "rule_id": "W6",
        "tradition": "western",
        "name": "Fate Line from Moon Region",
        "feature": "fate",
        "tag": "rises_moon",
        "saral": "A vertical center line rising from the outer lower palm suggests that collaborations, mentors, travel, or public interaction strongly shape your path.",
        "shastra": "Cheiro (Part I, Ch. V) associates a Saturn/Fate Line originating on the Mount of Moon (*Chandra*) with career evolution influenced by peers, audiences, and external partnerships.",
        "source_doc": "Cheiro — Palmistry for All",
        "chapter_ref": "Part I, Ch. V",
    },
    {
        "rule_id": "W7",
        "tradition": "western",
        "name": "Fate Line from Life Arc",
        "feature": "fate",
        "tag": "rises_life",
        "saral": "A central vertical line beginning close to the Life arc is traditionally associated with personal effort, family grounding, and steady self-built progress.",
        "shastra": "Cheiro (Part I, Ch. V) links a Fate Line rising from the Life arc with early responsibility and career direction shaped through family ties and sustained effort.",
        "source_doc": "Cheiro — Palmistry for All",
        "chapter_ref": "Part I, Ch. V",
    },
    {
        "rule_id": "W8",
        "tradition": "western",
        "name": "Sun Line beneath Ring Finger",
        "feature": "sun",
        "tag": "clear_ring",
        "saral": "A clear vertical track below the ring finger is classically linked with creative satisfaction, clear self-expression, and appreciation for your craft.",
        "shastra": "Cheiro (Part I, Ch. VI) and Benham associate a clear Apollo/Sun Line (*Surya Rekha*) beneath the ring finger with creative distinction, refinement, and public recognition.",
        "source_doc": "Cheiro / Benham",
        "chapter_ref": "Cheiro Part I, Ch. VI",
    },
    {
        "rule_id": "W9",
        "tradition": "western",
        "name": "Heart Line Reaching Index Region",
        "feature": "heart",
        "tag": "reaches_index",
        "saral": "Your upper crease reaches toward the area beneath the index finger, traditionally linked with loyalty, high ideals, and heartfelt commitment in relationships.",
        "shastra": "Cheiro (Part I, Ch. VII) reads a Heart Line (*Hridaya Rekha*) terminating beneath the Mount of Jupiter as idealism, warmth, and strong ethical expectation in affection.",
        "source_doc": "Cheiro — Palmistry for All",
        "chapter_ref": "Part I, Ch. VII",
    },
    {
        "rule_id": "I1",
        "tradition": "indian",
        "name": "Matsya (Fish) Emblem",
        "feature": "sign",
        "tag": "fish_closed",
        "saral": "An unambiguous closed fish-like emblem is traditionally honored in Indian palmistry as a symbol of abundance, grace, and fortunate flow.",
        "shastra": "K. C. Sen (*Hast Samudrika Shastra*, The Fish) records a complete closed *Matsya* sign (body and distinct tail) as a classical emblem of prosperity; fragmented creases must not be forced into this sign.",
        "source_doc": "K. C. Sen — Hast Samudrika Shastra",
        "chapter_ref": "The Fish",
    },
    {
        "rule_id": "I2",
        "tradition": "indian",
        "name": "Matri Rekha (Central Head Crease)",
        "feature": "head",
        "tag": "clear_central",
        "saral": "In traditional Indian palmistry naming, a clear central horizontal line is called Matri Rekha, reflecting mental steadiness and thoughtful poise.",
        "shastra": "K. C. Sen (Introductory Terminology) notes *Matri Rekha* as a classical Indian designation for the central transverse crease, without inferring any event about a relative.",
        "source_doc": "K. C. Sen — Hast Samudrika Shastra",
        "chapter_ref": "Introductory Terminology",
    },
    {
        "rule_id": "I2b",
        "tradition": "indian",
        "name": "Matri Rekha (Straight Central Variant)",
        "feature": "head",
        "tag": "straight_across",
        "saral": "Indian Hastarekha tradition also reads a clear, balanced central line as a sign of calm practical judgment and disciplined thought.",
        "shastra": "Cross-mapped with K. C. Sen's *Matri Rekha* terminology (central transverse line) emphasizing clear, level analytical flow.",
        "source_doc": "K. C. Sen — Hast Samudrika Shastra",
        "chapter_ref": "Introductory Terminology",
    },
    {
        "rule_id": "I3",
        "tradition": "indian",
        "name": "Hridaya / Upper Crease Note",
        "feature": "heart",
        "tag": "clear_upper",
        "saral": "A clear upper crease represents emotional expression and steadiness of care toward family and close companions.",
        "shastra": "K. C. Sen notes that one classical naming scheme uses *Ayu Rekha* for this upper crease; per Gajkesari's Honesty Charter, it is never remapped onto the thumb arc or used to estimate lifespan.",
        "source_doc": "K. C. Sen — Hast Samudrika Shastra",
        "chapter_ref": "Introductory Terminology",
    },
    {
        "rule_id": "I4",
        "tradition": "indian",
        "name": "Central Triangle on Plain of Mars",
        "feature": "sign",
        "tag": "central_triangle",
        "saral": "When the central palm lines frame a closed triangle, Indian palmistry traditionally associates it with quick wit, composure, and steady courage.",
        "shastra": "Mrs J. B. Dale (*Indian Palmistry*, Plain of Mars) associates a closed central triangle bounded by Life, Head, and a rising Mercury track with wit and courage.",
        "source_doc": "Dale — Indian Palmistry",
        "chapter_ref": "Plain of Mars",
    },
    {
        "rule_id": "I5",
        "tradition": "indian",
        "name": "Pitri / Jeevan Rekha (Life Arc)",
        "feature": "life",
        "tag": "clear_arc",
        "saral": "A clear, curving arc around the base of the thumb traditionally symbolizes vitality, grounded routines, and resilience in daily life.",
        "shastra": "In Samudrika Shastra (*Hast Samudrika Shastra*), the arc encircling *Shukra Parvata* (Venus pad) reflects stamina and grounding; strictly never used for lifespan prediction.",
        "source_doc": "K. C. Sen — Hast Samudrika Shastra",
        "chapter_ref": "Major Lines",
    },
]

# Also provide parallel traditional notes for Compare mode even when a single tradition rule matches
TRADITION_BRIDGE = {
    "heart": ("Western (Cheiro)", "Focuses on affection ideals & emotional boundaries", "Indian (Samudrika)", "Names this upper crease for emotional poise & ethical care"),
    "head": ("Western (Cheiro)", "Focuses on practical vs imaginative thinking style", "Indian (Samudrika)", "Names the central crease Matri Rekha for balanced steadiness"),
    "life": ("Western (Cheiro)", "Links thumb-pad arc width with energy reserves", "Indian (Samudrika)", "Reads the Shukra-bordering arc strictly as daily vitality & grounding"),
    "fate": ("Western (Cheiro)", "Distinguishes peer-shaped vs self-directed career path", "Indian (Samudrika)", "Treats the vertical central line (*Bhagya/Shani Rekha*) as duty & steady karma"),
    "sun": ("Western (Cheiro/Benham)", "Links ring-finger line with creative expression", "Indian (Samudrika)", "Calls this *Surya Rekha*, noting clarity of expression & honor"),
}


def evaluate_findings_rules(findings, mode="compare", register="saral", side="unknown"):
    """Apply versioned Hastarekha rules strictly to high-confidence visible findings."""
    readings = []
    comparison = []
    seen_rules = set()
    seen_compare_feats = set()

    for rule in HASTAREKHA_RULES:
        if len(readings) >= 5:
            break
        if mode == "western" and rule["tradition"] != "western":
            continue
        if mode == "indian" and rule["tradition"] != "indian":
            continue
        if rule["rule_id"] in seen_rules:
            continue

        matched = [
            f for f in findings
            if f.get("confidence") == "high"
            and f.get("state") == "visible"
            and f.get("feature") == rule["feature"]
            and f.get("tag") == rule["tag"]
        ]
        if matched:
            seen_rules.add(rule["rule_id"])
            text = rule["saral"] if register == "saral" else rule["shastra"]
            readings.append({
                "rule": rule["rule_id"],
                "name": rule["name"],
                "tradition": rule["tradition"],
                "finding_ids": [m["id"] for m in matched],
                "text": text,
                "source": f"{rule['source_doc']} ({rule['chapter_ref']})" if register == "shastra" else "",
                "version": RULE_VERSION,
                "user_corrected": any(m.get("source") == "user_correction" for m in matched),
            })

            feat = rule["feature"]
            if mode == "compare" and feat in TRADITION_BRIDGE and feat not in seen_compare_feats:
                seen_compare_feats.add(feat)
                w_lbl, w_note, i_lbl, i_note = TRADITION_BRIDGE[feat]
                comparison.append({
                    "feature": feat.title(),
                    "western_label": w_lbl,
                    "western_view": w_note,
                    "indian_label": i_lbl,
                    "indian_view": i_note,
                })

    return readings, comparison


def compare_dual_hands(left_entry, right_entry, dominant="right"):
    """Compare clearly visible findings across Left vs Right hands transparently."""
    if not left_entry or not right_entry:
        return None
    l_map = {f.get("feature"): f for f in (left_entry.get("findings") or []) if f.get("state") == "visible"}
    r_map = {f.get("feature"): f for f in (right_entry.get("findings") or []) if f.get("state") == "visible"}
    notes = []
    for feat in sorted(set(l_map.keys()) | set(r_map.keys())):
        lf, rf = l_map.get(feat), r_map.get(feat)
        if lf and rf:
            if lf.get("tag") == rf.get("tag"):
                notes.append(f"{feat.title()}: Consistent across both Left and Right palms ({rf.get('tag')}).")
            else:
                notes.append(f"{feat.title()}: Differs — Left shows '{lf.get('tag')}', Right shows '{rf.get('tag')}'. Dominant hand ({dominant}) is traditionally read alongside the non-dominant hand without assuming fixed inheritance.")
        else:
            side_only = "Left" if lf else "Right"
            notes.append(f"{feat.title()}: Clearly detected only on the {side_only} palm (check lighting or angle on the other hand).")
    return notes
