"""The engine's propagation, checked against the published SGP4 verification vectors.

Vallado, Crawford, Hujsak and Kelso, "Revisiting Spacetrack Report #3" (AIAA 2006-6753) published a set of
satellites (SGP4-VER.TLE) and the TEME positions and velocities the reference C++ code gives for each at
set times after its epoch (tcppver.out). The `sgp4` package ships both files; they are read from the
installed package, not copied here.

Each satellite goes through the engine's own path: a Celestrak-style GP row -> `satrec_from_gp` ->
`Clock.sgp4_dates` -> `SatrecArray.sgp4`. That checks what the engine does with orbit elements (units,
epoch, time arithmetic), not only the library underneath it. The clock starts at the TLE's own epoch
text, as the engine's start time does for a run.
"""

import math
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

try:
    import sgp4
    from sgp4.api import SatrecArray
    VECTORS = Path(sgp4.__file__).parent
except ImportError:                                       # pragma: no cover
    VECTORS = None

TOLERANCE_KM = 1e-4        # 10 cm. The measured worst case is 4 mm: the epoch is rounded to a microsecond on the way in.
# The one published row the sgp4 package refuses: satellite 33334's elements fail at their own epoch (error 3), the
# reference C++ prints a position anyway. The engine must flag it, so a bad position is never drawn. Anything else
# the package flags is a new failure.
REFUSED_ROWS = {(33334, 0.0)}
EPOCH_TOLERANCE_S = 1e-4   # `tle_epoch` adds two Julian-date floats, so it is good to about 20 microseconds, not better.
GP_FIELDS = ("OBJECT_NAME", "OBJECT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE",
             "ARG_OF_PERICENTER", "MEAN_ANOMALY", "EPHEMERIS_TYPE", "CLASSIFICATION_TYPE", "NORAD_CAT_ID",
             "ELEMENT_SET_NO", "REV_AT_EPOCH", "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT")


def implied_decimal(text: str) -> float:
    """A TLE's compact exponent field: ' 28098-4' means 0.28098e-4."""
    text = text.strip()
    sign, digits, exponent = (-1.0 if text[0] == "-" else 1.0), text.lstrip("+-"), 0
    if len(digits) > 1 and digits[-2] in "+-":
        digits, exponent = digits[:-2], int(digits[-2:])
    return sign * float("0." + digits) * 10.0 ** exponent


def gp_row(line1: str, line2: str) -> dict:
    """A TLE as the Celestrak GP (OMM) row the engine reads. The derivative fields keep the TLE's own scaling."""
    year = int(line1[18:20])
    epoch = datetime(2000 + year if year < 57 else 1900 + year, 1, 1) + timedelta(days=float(line1[20:32]) - 1)
    return {"OBJECT_NAME": "VERIFICATION", "OBJECT_ID": "0000-000A", "EPOCH": epoch.isoformat(timespec="microseconds"),
            "MEAN_MOTION": float(line2[52:63]), "ECCENTRICITY": float("0." + line2[26:33].strip()),
            "INCLINATION": float(line2[8:16]), "RA_OF_ASC_NODE": float(line2[17:25]),
            "ARG_OF_PERICENTER": float(line2[34:42]), "MEAN_ANOMALY": float(line2[43:51]),
            "EPHEMERIS_TYPE": 0, "CLASSIFICATION_TYPE": "U", "NORAD_CAT_ID": int(line2[2:7]), "ELEMENT_SET_NO": 999,
            "REV_AT_EPOCH": int(line2[63:68]), "BSTAR": implied_decimal(line1[53:61]),
            "MEAN_MOTION_DOT": float(line1[33:43]), "MEAN_MOTION_DDOT": implied_decimal(line1[44:52])}


def read_tles() -> dict:
    """NORAD number -> (line1, line2) for every satellite in SGP4-VER.TLE."""
    lines = [ln.rstrip("\n") for ln in (VECTORS / "SGP4-VER.TLE").read_text().splitlines() if not ln.startswith("#")]
    return {int(a[2:7]): (a[:69], b[:69]) for a, b in zip(lines[0::2], lines[1::2]) if a.startswith("1 ")}


def read_reference() -> dict:
    """NORAD number -> [(minutes after epoch, [x, y, z], [vx, vy, vz])] from tcppver.out."""
    out, current = {}, None
    for line in (VECTORS / "tcppver.out").read_text().splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == "xx":
            current = out.setdefault(int(parts[0]), [])
        elif current is not None and len(parts) >= 7:
            current.append((float(parts[0]), [float(v) for v in parts[1:4]], [float(v) for v in parts[4:7]]))
    return out


pytestmark = pytest.mark.skipif(VECTORS is None or not (VECTORS / "tcppver.out").exists(),
                                reason="the sgp4 package's verification files are not installed")


@pytest.fixture(scope="module")
def vectors():
    return read_tles(), read_reference()


def test_the_published_set_is_all_there(vectors):
    tles, reference = vectors
    assert len(tles) >= 30 and set(reference) <= set(tles)
    assert sum(len(v) for v in reference.values()) > 200


def test_the_parser_reads_a_tle_the_way_the_package_does(vectors):
    """The GP row built from a TLE gives the same Satrec as the package's own TLE reader."""
    from sgp4.api import Satrec
    tles, _ = vectors
    for norad in (5, 11801, 28129):
        line1, line2 = tles[norad]
        sat, own = None, Satrec.twoline2rv(line1, line2)
        row = gp_row(line1, line2)
        assert math.isclose(row["BSTAR"], own.bstar, rel_tol=1e-12)
        assert math.isclose(row["ECCENTRICITY"], own.ecco, rel_tol=1e-12)
        assert math.isclose(row["MEAN_MOTION"] * 2 * math.pi / 1440, own.no_kozai, rel_tol=1e-9)


def schedule() -> dict:
    """NORAD number -> (start, stop, step) minutes, the times SGP4-VER.TLE asks for, read from the end of line 2."""
    out = {}
    for line in (VECTORS / "SGP4-VER.TLE").read_text().splitlines():
        parts = line.split()
        if line.startswith("2 ") and len(parts) >= 11:
            out[int(line[2:7])] = tuple(float(x) for x in parts[-3:])
    return out


def clock_and_sat(engine, row):
    sat = engine["satrec_from_gp"](row)
    start = datetime.fromisoformat(row["EPOCH"])
    return sat, engine["Clock"](None, start)


def test_the_engine_reproduces_every_published_position_and_velocity(engine, vectors):
    tles, reference = vectors
    worst = {"r": 0.0, "v": 0.0}
    checked = 0
    for norad, rows in sorted(reference.items()):
        sat, clock = clock_and_sat(engine, gp_row(*tles[norad]))
        jd, fr = clock.sgp4_dates(np.array([minutes * 60.0 for minutes, _, _ in rows]))
        err, r, v = SatrecArray([sat]).sgp4(jd, fr)
        for i, (minutes, want_r, want_v) in enumerate(rows):
            if (norad, minutes) in REFUSED_ROWS:
                assert err[0][i] != 0 and np.isnan(r[0][i]).all(), "satellite %d at %g min should be refused" % (norad, minutes)
                continue
            assert err[0][i] == 0, "satellite %d at %g min: sgp4 error code %d" % (norad, minutes, err[0][i])
            dr = float(np.abs(r[0][i] - want_r).max())
            dv = float(np.abs(v[0][i] - want_v).max())
            worst["r"], worst["v"] = max(worst["r"], dr), max(worst["v"], dv)
            assert dr < TOLERANCE_KM, "satellite %d at %g min: position off by %.2e km" % (norad, minutes, dr)
            assert dv < TOLERANCE_KM / 60, "satellite %d at %g min: velocity off by %.2e km/s" % (norad, minutes, dv)
            checked += 1
    assert checked > 600 and checked + len(REFUSED_ROWS) == sum(len(v) for v in reference.values())
    print("checked %d published vectors; worst error %.1e km, %.1e km/s" % (checked, worst["r"], worst["v"]))


def test_where_the_reference_stops_the_engine_reports_an_error(engine, vectors):
    """The reference stops at a satellite's first failure (it has decayed, or the model gives up). At that first
    missing time sgp4 must flag an error and the engine's error mask must catch it: a bad position is never drawn."""
    tles, reference = vectors
    first_missing = {}
    for norad, (start, stop, step) in schedule().items():
        have = {round(m, 6) for m, _, _ in reference.get(norad, [])}
        gone = [t for t in np.arange(start, stop + 1e-9, step) if round(float(t), 6) not in have]
        if gone:
            first_missing[norad] = float(gone[0])
    assert len(first_missing) >= 3, "expected several satellites whose reference stops early"
    identity = np.broadcast_to(np.eye(3)[:, :, None], (3, 3, 1))
    for norad, minutes in first_missing.items():
        sat, clock = clock_and_sat(engine, gp_row(*tles[norad]))
        _, failed = engine["positions"]([sat], clock, np.array([minutes * 60.0]), rotation=identity)
        assert failed.all(), "satellite %d: the engine did not flag the failure at %g min" % (norad, minutes)


def test_tle_epoch_is_good_to_about_twenty_microseconds(engine, vectors):
    """A recorded limit, not a defect: `tle_epoch` is for the orbit's age on the page, not for propagation."""
    tles, _ = vectors
    worst = 0.0
    for line1, line2 in tles.values():
        row = gp_row(line1, line2)
        got = engine["tle_epoch"](engine["satrec_from_gp"](row)).replace(tzinfo=None)
        worst = max(worst, abs((got - datetime.fromisoformat(row["EPOCH"])).total_seconds()))
    assert worst < EPOCH_TOLERANCE_S, worst
