"""
tests/test_kundali_glossary_and_yogas.py

Verifies the canonical Kundali beginner glossary, all 10 classical yoga & dignity
corrections against references/, zero unverified citations, and PDF glossary output.
"""

from __future__ import annotations

import types

from scripts import cast_chart, kundali_glossary


def _make_planet(
    body: str,
    sign_idx: int,
    lagna_sign: int,
    *,
    deg_in_sign: float = 10.0,
    navamsa_sign_idx: int | None = None,
    combust: bool = False,
    retro: bool = False,
    solar_elongation: float = 60.0,
) -> dict:
    lon = (sign_idx * 30.0 + deg_in_sign) % 360.0
    h = ((sign_idx - lagna_sign) % 12) + 1
    d9_idx = sign_idx if navamsa_sign_idx is None else navamsa_sign_idx
    dig_short = cast_chart.dignity(body, sign_idx, lon)
    return {
        "body": body,
        "lon": round(lon, 4),
        "sign": cast_chart.SIGNS[sign_idx],
        "sign_en": cast_chart.SIGNS_EN[sign_idx],
        "sign_idx": sign_idx,
        "deg": cast_chart.dms(lon),
        "nakshatra": "Rohini",
        "pada": 1,
        "house": h,
        "retro": retro,
        "navamsa": cast_chart.SIGNS[d9_idx],
        "dignity": dig_short,
        "dignity_detail": dig_short or "Friend's sign",
        "combust": combust,
        "solar_elongation": solar_elongation,
    }


def _run_synthetic_yogas(lagna_sign: int, placements: dict[str, tuple]) -> list[dict]:
    """
    placements: body -> (sign_idx, kwargs_dict)
    Missing bodies get neutral non-interfering defaults.
    """
    defaults = {
        "Sun": (0, {"deg_in_sign": 10.0}),
        "Moon": (3, {"deg_in_sign": 15.0}),
        "Mars": (7, {"deg_in_sign": 12.0}),
        "Mercury": (2, {"deg_in_sign": 12.0}),
        "Jupiter": (8, {"deg_in_sign": 12.0}),
        "Venus": (6, {"deg_in_sign": 12.0}),
        "Saturn": (10, {"deg_in_sign": 12.0}),
        "Rahu": (4, {"deg_in_sign": 12.0}),
        "Ketu": (10, {"deg_in_sign": 12.0}),
    }
    defaults.update(placements)
    sign_map = {b: v[0] for b, v in defaults.items()}
    by_sign: dict[int, list[str]] = {s: [] for s in range(12)}
    by_house: dict[int, list[str]] = {h: [] for h in range(1, 13)}
    recs = []
    for body, (s_idx, kw) in defaults.items():
        p = _make_planet(body, s_idx, lagna_sign, **kw)
        p["dignity_detail"] = cast_chart.detailed_dignity(body, s_idx, p["lon"], sign_map)
        recs.append(p)
        by_sign[s_idx].append(body)
        by_house[p["house"]].append(body)
    aspects = cast_chart.compute_aspects_and_argala(recs, lagna_sign, by_house, by_sign)
    return cast_chart.detect_yogas(recs, lagna_sign, sign_map, by_house, by_sign, aspects["house_aspected_by"])


def test_canonical_glossary_structure_and_zero_fear_houses():
    g = kundali_glossary.build_chart_glossary()
    assert len(g["planets"]) == 9
    assert len(g["signs"]) == 12
    assert len(g["houses"]) == 12
    assert "Purushartha" in g["notice_full"]
    assert "not guaranteed" in g["notice_short"].lower()
    # Live chart house descriptions must not carry alarming raw 'Maraka' labels
    for h_data in g["houses"].values():
        assert "maraka" not in h_data["saral"].lower()
        assert "maraka" not in h_data["shastra"].lower()
    # Rahu and Ketu clearly explained as lunar orbital shadow points
    rahu = next(p for p in g["planets"] if p["body"] == "Rahu")
    assert "shadow" in rahu["plain"].lower()


def test_moolatrikona_degree_bands_for_moon_and_mercury():
    sign_map = {"Sun": 0, "Moon": 1, "Mars": 0, "Mercury": 5, "Jupiter": 8, "Venus": 6, "Saturn": 10, "Rahu": 4, "Ketu": 10}
    # Moon in Taurus (1): 0-3 Exalted, 3-30 Moolatrikona
    assert cast_chart.detailed_dignity("Moon", 1, 30.0 + 1.5, sign_map) == "Exalted"
    assert cast_chart.detailed_dignity("Moon", 1, 30.0 + 12.0, sign_map) == "Moolatrikona"
    # Mercury in Virgo (5): 0-15 Exalted, 15-20 Moolatrikona, 20-30 Own sign
    assert cast_chart.detailed_dignity("Mercury", 5, 150.0 + 10.0, sign_map) == "Exalted"
    assert cast_chart.detailed_dignity("Mercury", 5, 150.0 + 17.5, sign_map) == "Moolatrikona"
    assert cast_chart.detailed_dignity("Mercury", 5, 150.0 + 25.0, sign_map) == "Own sign"


def test_vesi_yoga_distinguishes_subha_vs_papa_polarity():
    # Sun in Aries (0), Mars alone in Taurus (1) -> Papa Vesi Yoga
    yogas_papa = _run_synthetic_yogas(0, {
        "Sun": (0, {}),
        "Mars": (1, {}),
        "Moon": (4, {}),
        "Mercury": (0, {}),
        "Jupiter": (5, {}),
        "Venus": (5, {}),
        "Saturn": (7, {}),
    })
    vesi_papa = [y for y in yogas_papa if "Vesi" in y["name"]]
    assert vesi_papa and "Papa" in vesi_papa[0]["name"]
    assert vesi_papa[0]["strength_status"] == "Moderated"

    # Sun in Aries (0), Jupiter alone in Taurus (1) -> Subha Vesi Yoga
    yogas_subha = _run_synthetic_yogas(0, {
        "Sun": (0, {}),
        "Jupiter": (1, {}),
        "Moon": (4, {}),
        "Mercury": (0, {}),
        "Mars": (5, {}),
        "Venus": (5, {}),
        "Saturn": (7, {}),
    })
    vesi_subha = [y for y in yogas_subha if "Vesi" in y["name"]]
    assert vesi_subha and "Subha" in vesi_subha[0]["name"]
    assert vesi_subha[0]["strength_status"] == "Full Classical Strength"


def test_lakshmi_yoga_requires_strong_lagna_lord():
    # Aries Lagna (0): Lagna lord Mars debilitated in Cancer (3, house 4), 9th lord Jupiter in Sagittarius (8, house 9)
    yogas_weak = _run_synthetic_yogas(0, {
        "Mars": (3, {}),
        "Jupiter": (8, {}),
    })
    assert not any(y["name"] == "Lakshmi Yoga" for y in yogas_weak)

    # Mars in Aries (0, Own, house 1) + Jupiter in Sagittarius (8, Own, house 9) -> Lakshmi Yoga fires
    yogas_strong = _run_synthetic_yogas(0, {
        "Mars": (0, {}),
        "Jupiter": (8, {}),
    })
    assert any(y["name"] == "Lakshmi Yoga" for y in yogas_strong)


def test_aries_lagna_jupiter_saturn_discloses_school_debate():
    # Aries Lagna (0): Jupiter (9/12) + Saturn (10/11) conjoined in House 10 (Capricorn 9)
    yogas = _run_synthetic_yogas(0, {
        "Jupiter": (9, {}),
        "Saturn": (9, {}),
    })
    rj = [y for y in yogas if "Kendra-Trikona Raja Yoga" in y["name"] and "Jupiter" in y["planets"] and "Saturn" in y["planets"]]
    assert rj
    assert rj[0]["strength_status"] == "Debated Across Schools"
    assert "Bhavartha Ratnakara" in rj[0]["school_note"]


def test_amala_yoga_detected_from_moon_10th_and_6_8_12_parivartana_discloses_debate():
    # Aries Lagna (0): Moon in Cancer (3) -> 10th from Moon is Aries (0); Jupiter in Aries (0) gives Amala from Moon!
    # Also 6th lord Mercury (Virgo 5) in Pisces (11, house 12) and 12th lord Jupiter? Let's test 6/8 exchange:
    # Aries Lagna: 6th lord Mercury in Scorpio (7, house 8), 8th lord Mars in Virgo (5, house 6)
    yogas = _run_synthetic_yogas(0, {
        "Moon": (3, {}),
        "Jupiter": (0, {}),
        "Mercury": (7, {}),
        "Mars": (5, {}),
    })
    amala = [y for y in yogas if y["name"] == "Amala Yoga"]
    assert amala and "Moon" in amala[0]["why_in_your_chart"]
    vry = [y for y in yogas if "Vipareeta Raja" in y["name"]]
    assert vry and vry[0]["strength_status"] == "Debated Across Schools"
    assert "Dainya" in vry[0]["school_note"]


def test_neecha_bhanga_condition_5_requires_kendra_and_condition_6_mutual_aspect():
    # Condition 5: Saturn debilitated in Aries (0). Lagna = Pisces (11) -> Aries is House 2 (NOT Kendra);
    # Moon in Taurus (1) -> Aries is 12th from Moon (NOT Kendra).
    # Put Mars (dispositor of Aries), Venus (lord of Libra exaltation), and Sun (exalted in Aries)
    # in Gemini (2 = H4? No, use Leo (4) = H6 from Pisces, 4th from Moon? Use Virgo (5) = H7? Use Cancer (3) = H5 from Pisces, 3rd from Moon!)
    yogas_no_kendra = _run_synthetic_yogas(11, {
        "Saturn": (0, {"navamsa_sign_idx": 6}),  # House 2 (not Kendra), 12th from Moon (not Kendra), D9 exalted in Libra
        "Moon": (1, {}),     # H3 from Lagna
        "Mars": (3, {}),     # H5 from Lagna, 3rd from Moon (not Kendra)
        "Venus": (3, {}),    # H5 from Lagna, 3rd from Moon (not Kendra)
        "Sun": (3, {}),      # H5 from Lagna, 3rd from Moon (not Kendra)
        "Mercury": (6, {}),  # H8 from Lagna, 6th from Moon
        "Jupiter": (6, {}),  # H8 from Lagna, 6th from Moon
    })
    assert not any("Neecha-Bhanga" in y["name"] and "Saturn" in y["planets"] for y in yogas_no_kendra)

    # Condition 6: Sun debilitated in Libra (6) & Saturn debilitated in Aries (0) mutually aspecting (7th from each other)
    yogas_c6 = _run_synthetic_yogas(1, {  # Taurus Lagna -> Aries=H12, Libra=H6 (not Kendras)
        "Sun": (6, {}),
        "Saturn": (0, {}),
        "Venus": (2, {}),   # H2 (not Kendra)
        "Mars": (2, {}),    # H2 (not Kendra)
        "Moon": (3, {}),    # H3 (not Kendra)
        "Mercury": (2, {}),
        "Jupiter": (2, {}),
    })
    nb_sun = [y for y in yogas_c6 if "Neecha-Bhanga" in y["name"] and "Sun" in y["planets"]]
    assert nb_sun and any("Mutually aspects" in m for m in nb_sun[0]["modifiers"])


def test_nabhasha_aakriti_suppresses_sankhya_and_real_chart_has_verified_citations(tmp_path):
    # All 7 physical planets in non-Kendra houses 2, 3, 5, 6 (mixed modalities) -> Vapi (Aakriti), MUST NOT emit Kedara (Sankhya)
    yogas_vapi = _run_synthetic_yogas(0, {
        "Sun": (1, {}),
        "Moon": (2, {}),
        "Mars": (4, {}),
        "Mercury": (5, {}),
        "Jupiter": (1, {}),
        "Venus": (2, {}),
        "Saturn": (4, {}),
    })
    assert any("Vapi" in y["name"] for y in yogas_vapi)
    assert not any("Sankhya" in y["name"] for y in yogas_vapi)

    # Cast a real chart and verify every yoga has enriched schema + verified citations + PDF generation
    args = types.SimpleNamespace(
        date="1988-05-15", time="09:30", tz=5.5, lat=None, lon=None, city="Delhi",
        name="Audit Seeker", ayanamsa="lahiri", node="mean", query_date="2026-12-30", prashna=False,
    )
    chart = cast_chart.compute(args)
    assert "glossary" in chart
    assert chart["yogas"]
    forbidden_unverified = ("Uttara Kalamrita", "BPHS Ch. 75", "BPHS Ch. 37", "BPHS Ch. 38", "BPHS Ch. 39", "BPHS Ch. 34", "BPHS Ch. 36")
    for y in chart["yogas"]:
        assert y.get("subtitle")
        assert y.get("group") in ("core_pillars", "supporting", "resilience")
        assert y.get("why_in_your_chart")
        assert y.get("strength_status")
        assert y.get("disclaimer_short")
        for bad in forbidden_unverified:
            assert bad not in y.get("source", ""), f"Unverified citation {bad} found in {y['name']}"

    pdf_path = tmp_path / "kundali_verified.pdf"
    cast_chart.make_pdf(chart, str(pdf_path), style="north")
    raw = pdf_path.read_bytes()
    assert raw.startswith(b"%PDF") and len(raw) > 2000

    fb_path = tmp_path / "kundali_fallback.pdf"
    cast_chart._make_pdf_fallback(chart, str(fb_path), style="north")
    fb_raw = fb_path.read_bytes()
    assert fb_raw.startswith(b"%PDF")
    assert b"Classical Jyotisha symbolism" in fb_raw
