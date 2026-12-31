"""Mutation-proof unit, Charak textbook golden, bug-regression, API, and MCP tests for Kundali Milan."""

from fastapi.testclient import TestClient

import app as app_mod
import mcp_server
from scripts.matchmaking_engine import (
    VASHYA_MATRIX,
    _YONI_ROWS,
    compute_matchmaking,
    compute_matchmaking_from_charts,
)


def _mock_chart(
    lagna_idx: int,
    moon_idx: int,
    moon_nak: str,
    moon_pada: int,
    mars_idx: int,
    *,
    moon_deg: str = "10:00:00",
    jup_idx: int = 11,
    venus_idx: int = 1,
    sun_idx: int = 2,
    saturn_idx: int = 5,
    rahu_idx: int = 2,
    ketu_idx: int = 8,
    d9_lagna_idx: int | None = None,
    d9_planets: dict | None = None,
    dasa_lord: str = "Jupiter",
    dasa_end: str = "2034-05-15",
):
    from scripts.cast_chart import SIGNS, SIGNS_EN

    def _p(body, s_idx, nak="Ashwini", pada=1, deg="10:00:00"):
        return {
            "body": body,
            "sign": SIGNS[s_idx],
            "sign_en": SIGNS_EN[s_idx],
            "sign_idx": s_idx,
            "deg": deg,
            "nakshatra": nak,
            "pada": pada,
            "house": ((s_idx - lagna_idx) % 12) + 1,
            "navamsa": SIGNS[s_idx],
        }

    v_d9 = {"lagna": {"sign_idx": lagna_idx if d9_lagna_idx is None else d9_lagna_idx}}
    if d9_planets is not None:
        v_d9["planets"] = d9_planets

    return {
        "lagna": {
            "sign": SIGNS[lagna_idx],
            "sign_en": SIGNS_EN[lagna_idx],
            "sign_idx": lagna_idx,
            "deg": "10:00:00",
        },
        "planets": [
            _p("Moon", moon_idx, moon_nak, moon_pada, deg=moon_deg),
            _p("Mars", mars_idx),
            _p("Jupiter", jup_idx),
            _p("Venus", venus_idx),
            _p("Sun", sun_idx),
            _p("Mercury", 2),
            _p("Saturn", saturn_idx),
            _p("Rahu", rahu_idx),
            _p("Ketu", ketu_idx),
        ],
        "vargas": {"D9": v_d9},
        # Match real cast_chart.py flat active_dasa schema
        "active_dasa": {
            "mahadasa": dasa_lord,
            "mahadasa_end": dasa_end,
            "antardasa": "Venus",
            "antardasa_end": "2028-02-01",
        },
    }


def _koota_map(res: dict) -> dict[str, dict]:
    return {k["key"]: k for k in res["ashtakoota"]["kootas"]}


def test_charak_ch27_worked_couple_exact_24_out_of_36():
    """Verify exact cell-for-cell parity with Dr. K.S. Charak's worked example (Ch. XXVII, pp. 460-462)."""
    # Groom: Dhanu (Sagittarius, sign_idx=8) < 15 deg (Manava), Moola (Shwana, Rakshasa, Adi), Mars in H12 from Lagna
    groom = _mock_chart(
        lagna_idx=3,  # Cancer Lagna -> Gemini (2) is H12
        moon_idx=8,
        moon_nak="Moola",
        moon_pada=2,
        moon_deg="05:00:00",
        mars_idx=2,   # H12 from Lagna (Manglik), H7 from Moon (Manglik)
        jup_idx=4,    # Leo (does not aspect Gemini)
        sun_idx=5,
        saturn_idx=5,
        rahu_idx=5,
        ketu_idx=11,
    )
    # Bride: Meena (Pisces, sign_idx=11, Jalachara), U.Bhadra (Gau, Manushya, Madhya), Rahu in H8 from Lagna
    bride = _mock_chart(
        lagna_idx=0,  # Aries Lagna -> Scorpio (7) is H8
        moon_idx=11,
        moon_nak="Uttara Bhadrapada",
        moon_pada=2,
        moon_deg="08:00:00",
        mars_idx=2,   # H3 from Lagna, H4? Wait: Meena(11) to Mithuna(2) is H4! Put Mars in Taurus (1) -> H2 Lagna, H3 Moon (non-Manglik)
        jup_idx=10,
        sun_idx=1,
        saturn_idx=1,
        rahu_idx=7,   # H8 from Lagna -> counterbalances Groom's Mars in H12 per Charak p. 451 rule (b)!
        ketu_idx=1,
    )
    # Ensure Bride Mars is in H2 from Lagna (1) & H3 from Moon (1) -> Bride non-Manglik
    bride["planets"][1]["sign_idx"] = 1
    bride["planets"][1]["house"] = 2

    res = compute_matchmaking_from_charts(bride, groom, "Charak Bride", "Charak Groom")
    km = _koota_map(res)

    assert res["ashtakoota"]["total"] == 24.0
    assert km["varna"]["score"] == 0.0
    assert km["vashya"]["score"] == 0.5
    assert km["tara"]["score"] == 1.5
    assert km["yoni"]["score"] == 2.0
    assert km["graha_maitri"]["score"] == 5.0
    assert km["gana"]["score"] == 0.0
    assert km["bhakoot"]["score"] == 7.0
    assert km["nadi"]["score"] == 8.0

    # Charak p. 462: Groom's H12 Mars is cancelled by Bride's H8 Rahu
    assert res["bride"]["manglik"]["present"] is False
    assert res["groom"]["manglik"]["present"] is True
    assert res["groom"]["manglik"]["level"] == "cancelled"
    assert "Charak" in res["ashtakoota"]["source_text"]
    assert "BPHS" not in res["ashtakoota"]["source_text"]


def test_all_eight_kootas_mutation_proof():
    """Individually prove all 8 Koota tables so mutating any single Koota fails tests."""
    # 1. Exact Charak Vashya table checks (Simha/Vanachara bride vs Chatushpada & Jalachara MUST be 0.0!)
    assert VASHYA_MATRIX["Vanachara"]["Chatushpada"] == 0.0
    assert VASHYA_MATRIX["Vanachara"]["Jalachara"] == 0.0
    assert VASHYA_MATRIX["Manava"]["Jalachara"] == 0.5
    assert VASHYA_MATRIX["Jalachara"]["Manava"] == 0.5

    # 2. Exact Charak 14x14 Yoni table symmetry & key cells (Table XXVII-4)
    assert len(_YONI_ROWS) == 14 and all(len(r) == 14 for r in _YONI_ROWS)
    for i in range(14):
        assert _YONI_ROWS[i][i] == 4
        for j in range(14):
            assert _YONI_ROWS[i][j] == _YONI_ROWS[j][i], f"Asymmetric Yoni cell ({i},{j})"
    # Ashwa(0)-Mesha(2)=3, Ashwa(0)-Sarpa(3)=2, Gaja(1)-Gau(7)=3, Ashwa(0)-Mahisha(8)=0
    assert _YONI_ROWS[0][2] == 3
    assert _YONI_ROWS[0][3] == 2
    assert _YONI_ROWS[1][7] == 3
    assert _YONI_ROWS[0][8] == 0

    # 3. Varna (1 vs 0), Vashya (Simha bride vs Taurus groom = 0.0), Tara (3.0 vs 1.5), Yoni, Graha Maitri, Gana, Bhakoot, Nadi
    # Case A: Bride Simha (4, Kshatriya, Magha=Mushaka/Rakshasa/Antya) vs Groom Vrishabha (1, Vaishya, Rohini=Sarpa/Manushya/Antya)
    c_b1 = _mock_chart(0, 4, "Magha", 1, mars_idx=2)
    c_g1 = _mock_chart(0, 1, "Rohini", 1, mars_idx=2)
    km1 = _koota_map(compute_matchmaking_from_charts(c_b1, c_g1, "B", "G"))
    assert km1["varna"]["score"] == 0.0        # Vaishya (1) < Kshatriya (2)
    assert km1["vashya"]["score"] == 0.0       # Vanachara bride vs Chatushpada groom = 0.0 (Charak!)
    assert km1["tara"]["score"] == 1.5         # Magha(9)->Rohini(3): d_bg=22 (R=4 ok), d_gb=7 (R=7 bad) -> 1.5
    assert km1["graha_maitri"]["score"] == 0.0 # Sun & Venus are mutual natural enemies!
    assert km1["gana"]["score"] == 0.0         # Rakshasa vs Manushya = 0
    assert km1["bhakoot"]["score"] == 7.0      # 4/10 axis -> 7/7
    assert km1["nadi"]["score"] == 0.0         # Both Antya Nadi -> 0/8

    # Wait: check Tara exact values explicitly with Ashwini(0)->Bharani(1) (3.0) vs Ashwini(0)->Krittika(2) (1.5)
    c_ash = _mock_chart(0, 0, "Ashwini", 1, mars_idx=2)
    c_bha = _mock_chart(0, 0, "Bharani", 1, mars_idx=2)
    c_kri = _mock_chart(0, 0, "Krittika", 1, mars_idx=2)
    km_ab = _koota_map(compute_matchmaking_from_charts(c_ash, c_bha, "B", "G"))
    km_ak = _koota_map(compute_matchmaking_from_charts(c_ash, c_kri, "B", "G"))
    assert km_ab["tara"]["score"] == 3.0
    assert km_ak["tara"]["score"] == 1.5
    assert km_ab["varna"]["score"] == 1.0
    assert km_ab["vashya"]["score"] == 2.0
    assert km_ab["graha_maitri"]["score"] == 5.0
    assert km_ab["bhakoot"]["score"] == 7.0
    assert km_ab["bhakoot"]["axis"] == "1/1 (Ekarashi Same Sign)"  # Never "Samasaptama Same Sign"!
    assert km_ab["nadi"]["score"] == 8.0       # Ashwini (Adi) vs Bharani (Madhya)


def test_nadi_and_bhakoot_parihara_vs_active_notes():
    """Active uncancelled doshas MUST NEVER display green Parihara cancellations."""
    # 1. Same Nakshatra, DIFFERENT Padas (Ashwini P1 vs Ashwini P3) -> active Nadi Dosha, cancellations=[], notes non-empty!
    c_p1 = _mock_chart(0, 0, "Ashwini", 1, mars_idx=2)
    c_p3 = _mock_chart(1, 0, "Ashwini", 3, mars_idx=3)
    res_pada = compute_matchmaking_from_charts(c_p1, c_p3, "A", "B")
    nadi_alert = next(a for a in res_pada["dosha_alerts"] if a["key"] == "nadi")
    assert nadi_alert["severity"] == "high"
    assert nadi_alert["cancellations"] == []
    assert len(nadi_alert["notes"]) == 1

    # 2. Same Sign (Gemini) with DIFFERENT Adi Nakshatras (Ardra & Punarvasu) -> true Charak Parihara!
    c_par_a = _mock_chart(0, 2, "Aardra", 2, mars_idx=2)
    c_par_b = _mock_chart(1, 2, "Punarvasu", 1, mars_idx=3)
    res_par = compute_matchmaking_from_charts(c_par_a, c_par_b, "A", "B")
    nadi_par = next(a for a in res_par["dosha_alerts"] if a["key"] == "nadi")
    assert nadi_par["severity"] == "cancelled"
    assert len(nadi_par["cancellations"]) == 1

    # 3. Active 5/9 Bhakoot with non-mutual-friendly lords:
    # Karkata (Moon, 3) & Vrischika (Mars, 7): Moon->Mars neutral, Mars->Moon friend (4/5 -> does NOT cancel 5/9!).
    c_can = _mock_chart(0, 3, "Pushya", 1, mars_idx=2)
    c_sco = _mock_chart(1, 7, "Anuradha", 1, mars_idx=3)
    res_59 = compute_matchmaking_from_charts(c_can, c_sco, "A", "B")
    bh_alert = next(a for a in res_59["dosha_alerts"] if a["key"] == "bhakoot")
    assert bh_alert["severity"] == "high"
    assert bh_alert["cancellations"] == []
    assert len(bh_alert["notes"]) == 1


def test_world_timezones_city_normalization_and_visible_warnings():
    """Verify non-India cities auto-detect exact UTC/DST offsets, normalize aliases, and flag unknown cities visibly."""
    res_ny = compute_matchmaking(
        {"name": "Ananya", "date": "1994-05-15", "time": "09:30", "city": "New York, USA"},
        {"name": "Rohan", "date": "1992-08-18", "time": "14:15", "city": "Houston"},
    )
    assert res_ny["bride"]["tz_label"] == "UTC-04:00"
    assert res_ny["groom"]["tz_label"] == "UTC-05:00"
    assert not res_ny.get("city_warnings")

    # Compare NY auto-TZ against wrong IST 5.5 -> Lagna MUST differ!
    res_ny_ist = compute_matchmaking(
        {"name": "Ananya", "date": "1994-05-15", "time": "09:30", "city": "New York", "tz": 5.5},
        {"name": "Rohan", "date": "1992-08-18", "time": "14:15", "city": "Houston"},
    )
    assert res_ny["bride"]["lagna"] != res_ny_ist["bride"]["lagna"]

    # Country suffix & common typo ("Mumbai, India", "Dehli") resolve cleanly without warnings
    res_norm = compute_matchmaking(
        {"name": "Ananya", "date": "1994-05-15", "time": "09:30", "city": "Mumbai, India"},
        {"name": "Rohan", "date": "1992-08-18", "time": "14:15", "city": "Dehli"},
    )
    assert not res_norm.get("city_warnings")

    # Unknown city MUST emit a visible warning (never silent Delhi fallback)
    res_unk = compute_matchmaking(
        {"name": "Ananya", "date": "1994-05-15", "time": "09:30", "city": "AtlantisCity"},
        {"name": "Rohan", "date": "1992-08-18", "time": "14:15", "city": "Mumbai"},
    )
    assert res_unk.get("city_warnings") and "AtlantisCity" in res_unk["city_warnings"][0]


def test_manglik_charak_rules_and_single_partner_copy():
    """Verify Mars H2 is non-Manglik, single-partner text never leaks the other partner's Mars house, and Cancer Lagna does not cancel."""
    # Bride: Cancer Lagna (3), Moon in Gemini (2), Mars in Leo (4 -> H2 from Lagna, H3 from Moon) -> NOT Manglik!
    # Bride has no malefic in {1,4,7,8,12} from Lagna(3)={3,6,9,10,2} or Moon(2)={2,5,8,9,1}:
    # Put Bride Sun/Saturn/Rahu in Leo (4 -> H2 Lagna, H3 Moon) & Ketu in Aquarius (10? Wait 10 is H8 from Lagna!) -> Put Rahu in Aries (0 -> H10 Lagna, H11 Moon) & Ketu in Libra? Libra is H4 Lagna!
    # Put Sun/Saturn/Rahu/Ketu in Leo (4 -> H2 Lagna, H3 Moon) and Aries (0 -> H10 Lagna, H11 Moon)!
    c_bride = _mock_chart(
        lagna_idx=3, moon_idx=2, moon_nak="Punarvasu", moon_pada=1,
        mars_idx=4, jup_idx=1, sun_idx=4, saturn_idx=4, rahu_idx=0, ketu_idx=4,
    )
    # Groom: Cancer Lagna (3), Mars in Gemini (2 -> H12 from Lagna, H4 from Moon Pisces=11), Jupiter in Taurus (1 -> no aspect on Gemini)
    c_groom = _mock_chart(
        lagna_idx=3, moon_idx=11, moon_nak="Revati", moon_pada=1,
        mars_idx=2, jup_idx=1, sun_idx=4, saturn_idx=4, rahu_idx=0, ketu_idx=4,
    )
    res = compute_matchmaking_from_charts(c_bride, c_groom, "Ananya", "Rohan")
    assert res["bride"]["manglik"]["present"] is False
    assert res["groom"]["manglik"]["present"] is True
    assert res["groom"]["manglik"]["level"] == "moderate"  # Cancer Lagna does NOT cancel!

    m_alert = next(a for a in res["dosha_alerts"] if a["key"] == "manglik")
    assert "Rohan" in m_alert["detail_saral"]
    assert "House 12 from Lagna" in m_alert["detail_saral"]
    assert "Ananya" not in m_alert["detail_saral"]
    assert "House 2" not in m_alert["detail_saral"]


def test_real_dasa_end_dates_and_swap_symmetry():
    """Verify real charts populate Dasha end dates and Dasha Sync is 100% invariant under Bride/Groom swap."""
    res = compute_matchmaking(
        {"name": "Ananya", "date": "1994-05-15", "time": "09:30", "city": "Delhi"},
        {"name": "Rohan", "date": "1992-08-18", "time": "14:15", "city": "Mumbai"},
    )
    assert res["bride"]["active_dasa"]["mahadasa_end"]
    assert res["groom"]["active_dasa"]["mahadasa_end"]

    # Check asymmetric planet pairs (Sun-Mercury, Moon-Mars, Venus-Saturn, Jupiter-Mercury) under swap
    for p1, p2 in [("Sun", "Mercury"), ("Moon", "Mars"), ("Venus", "Saturn"), ("Jupiter", "Mercury")]:
        c1 = _mock_chart(0, 0, "Ashwini", 1, mars_idx=2, dasa_lord=p1)
        c2 = _mock_chart(1, 3, "Pushya", 1, mars_idx=3, dasa_lord=p2)
        r_ab = compute_matchmaking_from_charts(c1, c2, "A", "B")
        r_ba = compute_matchmaking_from_charts(c2, c1, "B", "A")
        d_ab = next(p for p in r_ab["life_together"] if p["key"] == "dasa_sync")
        d_ba = next(p for p in r_ba["life_together"] if p["key"] == "dasa_sync")
        assert d_ab["band"] == d_ba["band"] and d_ab["status"] == d_ba["status"]


def test_d9_seventh_lord_dignity_and_tiered_solutions():
    """Verify D9 7th lord dignity inspects D9 7th lord (not D1) and tiered solutions route active Doshas to Acharya."""
    # D1 Lagna = Aries (0, D1 7th lord Venus in Pisces=11 Exalted)
    # D9 Lagna = Gemini (2, D9 7th lord Jupiter in Capricorn=9 Debilitated in D9!)
    c_a = _mock_chart(
        lagna_idx=0, moon_idx=0, moon_nak="Ashwini", moon_pada=1,
        mars_idx=2, venus_idx=11, jup_idx=11,
        d9_lagna_idx=2,
        d9_planets={"Jupiter": {"sign_idx": 9}, "Venus": {"sign_idx": 11}},
        sun_idx=2, saturn_idx=2, rahu_idx=2, ketu_idx=8,
    )
    # Partner B: clean high-Guna non-dosha match (Moon in Leo/Purva Phalguni? Check: Aries(0) to Leo(4) is 5/9 Bhakoot!
    # Pick Libra(6) Swati (Vayu/Antya Nadi, Deva, Mahisha) -> 7/7 Bhakoot! Same Aries(0) Bharani (Madhya Nadi, Manushya, Gaja) -> 1/1 Bhakoot, 8/8 Nadi!)
    c_clean = _mock_chart(
        lagna_idx=0, moon_idx=0, moon_nak="Bharani", moon_pada=1,
        mars_idx=2, venus_idx=1, jup_idx=11,
        sun_idx=2, saturn_idx=2, rahu_idx=2, ketu_idx=8,
    )
    res_clean = compute_matchmaking_from_charts(c_a, c_clean, "Ananya", "Rohan")
    assert res_clean["bride"]["d1_d9"]["seventh_lord"] == "Venus"
    assert res_clean["bride"]["d1_d9"]["d9_seventh_lord"] == "Jupiter"
    assert "Debilitated" in res_clean["bride"]["d1_d9"]["d9_seventh_lord_dignity"]
    assert res_clean["solutions_plan"]["tier"] == "self_guided"
    assert len(res_clean["solutions_plan"]["easy_solutions"]) >= 1
    assert res_clean["cross_synastry"]["lagna_axis"] == "1/1"

    # Active Nadi Dosha with >= 18 Gunas MUST NOT hide behind a clean green tier & MUST recommend Acharya!
    c_nadi = _mock_chart(
        lagna_idx=0, moon_idx=0, moon_nak="Ashwini", moon_pada=1,
        mars_idx=2, sun_idx=2, saturn_idx=2, rahu_idx=2, ketu_idx=8,
    )
    res_dosha = compute_matchmaking_from_charts(c_a, c_nadi, "Ananya", "Rohan")
    assert res_dosha["ashtakoota"]["total"] >= 18.0
    assert "Active Dosha" in res_dosha["ashtakoota"]["tier"]
    assert res_dosha["solutions_plan"]["tier"] == "acharya_recommended"
    assert "Nadi Dosha" in res_dosha["solutions_plan"]["difficult_factors"]
    assert len(res_dosha["solutions_plan"]["easy_solutions"]) >= 1


def test_zero_fear_http_api_and_mcp_parity():
    """Verify Zero-Fear language, HTTP API validation, and exact MCP tool parity."""
    client = TestClient(app_mod.api)
    assert client.post("/api/matchmaking", json={"bride": {"date": "1994-05-15"}}).status_code == 400
    assert client.post(
        "/api/matchmaking",
        json={
            "bride": {"name": "A", "date": "1994-05-15", "time": "09:30", "city": "Delhi", "tz": 99},
            "groom": {"name": "B", "date": "1992-08-18", "time": "14:15", "city": "Mumbai"},
        },
    ).status_code == 400

    req = {
        "bride": {"name": "Ananya", "date": "1994-05-15", "time": "09:30", "city": "New York"},
        "groom": {"name": "Rohan", "date": "1992-08-18", "time": "14:15", "city": "Mumbai, India"},
    }
    ok = client.post("/api/matchmaking", json=req)
    assert ok.status_code == 200
    data = ok.json()
    assert data["status"] == "ok"
    assert data["bride"]["tz_label"] == "UTC-04:00"
    assert data["groom"]["tz_label"] == "UTC+05:30"
    assert len(data["life_together"]) == 5
    assert all("band" in p and "status" in p for p in data["life_together"])

    blob = str(data).lower()
    for forbidden in ("widow", "death", "die ", "infert", "cursed", "buy gemstone", "pooja package"):
        assert forbidden not in blob, f"Forbidden fear/remedy term found: {forbidden}"

    mcp_out = mcp_server.call_tool("compute_matchmaking", req)
    assert mcp_out["ashtakoota"]["total"] == data["ashtakoota"]["total"]
    assert mcp_out["solutions_plan"]["tier"] == data["solutions_plan"]["tier"]
