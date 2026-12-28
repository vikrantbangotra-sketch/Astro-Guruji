import argparse
import concurrent.futures
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from scripts import cast_chart as cc  # noqa: E402


def _make_args(**overrides):
    base = dict(
        date="1992-10-13",
        time="00:00",
        tz=0.0,
        lat=28.6139,
        lon=77.2090,
        city="Delhi",
        name="Golden",
        ayanamsa="lahiri",
        node="mean",
        query_date="2026-12-28",
        prashna=False,
        pdf=None,
        style="north",
    )
    base.update(overrides)
    return argparse.Namespace(**base)


def test_p0_10_fallback_ephemeris_meeus_1992_and_1947_accuracy():
    # Meeus Astronomical Algorithms Ch. 25 / 32 benchmark: 1992-10-13 00:00 UT
    # Tropical apparent Sun longitude ~= 199.909 deg; Lahiri ayanamsa (1992.78) ~= 23.758 deg -> Sidereal Sun ~= 176.15 deg
    jd_1992 = cc._julday_fallback(1992, 10, 13, 0.0)
    bodies_1992, _, ayan_1992 = cc._compute_bodies_fallback(jd_1992, 28.6139, 77.2090, "lahiri", "mean")
    trop_sun_1992 = (bodies_1992["Sun"][0] + ayan_1992) % 360.0
    assert abs(trop_sun_1992 - 199.909) < 0.05, f"1992 Tropical Sun drift: {trop_sun_1992}"

    # 1947-08-15 00:00 IST (= 1947-08-14 18:30 UT, India Independence):
    # Exact tropical Sun ~= 141.12 deg (Sidereal Sun ~= 118.00 deg = 28°00' Cancer)
    jd_1947 = cc._julday_fallback(1947, 8, 14, 18.5)
    bodies_1947, _, ayan_1947 = cc._compute_bodies_fallback(jd_1947, 28.6139, 77.2090, "lahiri", "mean")
    trop_sun_1947 = (bodies_1947["Sun"][0] + ayan_1947) % 360.0
    assert abs(trop_sun_1947 - 141.12) < 0.05, f"1947 Tropical Sun drift: {trop_sun_1947}"
    assert abs(bodies_1947["Sun"][0] - 118.00) < 0.10, f"1947 Sidereal Sun drift: {bodies_1947['Sun'][0]}"


def test_p1_26_invalid_inputs_raise_value_error_not_sysexit():
    with pytest.raises(ValueError):
        cc.compute(_make_args(time="25:99"))
    with pytest.raises(ValueError):
        cc.compute(_make_args(date="1990-02-31"))
    with pytest.raises(ValueError):
        cc.compute(_make_args(lat=95.0, lon=77.0))
    with pytest.raises(ValueError):
        cc.compute(_make_args(lat=None, lon=None, city="AtlantisUnknownCity"))


def test_p1_27_muhurta_medical_and_financial_disclaimers():
    med = cc.compute_muhurta("2026-12-28", "10:00", 5.5, city="Delhi", activity="medical")
    assert "Surgery" not in med["activity_label"]
    assert "doctor" in med["disclaimer"].lower()

    fin = cc.compute_muhurta("2026-12-28", "10:00", 5.5, city="Delhi", activity="financial")
    assert "financial" in fin["disclaimer"].lower()


def test_concurrent_mixed_ayanamsa_thread_isolation():
    serial_lahiri = cc.compute(_make_args(date="1990-01-01", time="12:00", ayanamsa="lahiri"))
    serial_kp = cc.compute(_make_args(date="1990-01-01", time="12:00", ayanamsa="kp"))

    def worker(ay):
        return cc.compute(_make_args(date="1990-01-01", time="12:00", ayanamsa=ay))

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(worker, "lahiri" if i % 2 == 0 else "kp") for i in range(12)]
        results = [f.result() for f in futs]

    for idx, res in enumerate(results):
        ref = serial_lahiri if idx % 2 == 0 else serial_kp
        assert res["lagna"]["deg"] == ref["lagna"]["deg"]
        assert res["planets"][0]["lon"] == ref["planets"][0]["lon"]
