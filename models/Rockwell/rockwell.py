"""
Rockwell (Brewlytics Python Script functional): engine prototype.

For one place and a set of satellites (catalogue groups, NORAD IDs or
Celestrak groups), finds
when each satellite can serve that place over the next hours, by the rules of
its group's class, and returns the results as tables. The rules are data
(the configuration's Model and Catalogue): every class rule reduces to an elevation band seen from
the ground, plus optional sun and naked-eye filters.

Runtime: brew "Geometry and Geography Processing" (skyfield, sgp4, numpy,
pandas). h3 is optional: with it the prediction runs at the centre of the
point's H3 cell (cacheable); without it, at the point itself.

Inputs
------
inputs.list : list of str
    [0] Request : the workflow's request, a JSON object. This script reads two keys
        and leaves the rest alone:
        "Location" : an object, ``{"Name": "...", "Point": "POINT(lon lat)"}``, with
            optional ``"CC"``, ``"Elevation (m)"`` and ``"Time Zone"`` (an IANA name such as
            ``"America/New_York"``, which lets the page show the place's local time beside
            UTC; the predictions are always UTC).
        "Satellites" : a list of catalogue group names (case ignored), NORAD IDs
            and Celestrak group names, e.g. ``["Group A", 25544, "a-celestrak-group"]``.
        "Time Range" : optional ``"start|end"``, each with a "Z" or an offset,
            e.g. ``"2027-01-02T00:00:00Z|2027-01-02T23:59:59Z"``. Without one the
            run covers the execution day from 00:00Z to "Outlook (Hours)" after
            execution. A longer range than allowed is replaced by that default,
            and a note says so.
        "Max Outlook (Hours)" : optional; the longest "Time Range" this request
            accepts, never above the configuration's "Max Outlook (Hours)".
inputs.string : str
    The configuration (JSON). Read here:
    "Model" : every rule default and the class table. Nothing is defaulted in
        code: a missing key stops the run and names it. Keys: "Default Min
        Elevation (Degrees)", "Max Observer Sun Elevation (Degrees)", "Max TLE
        Age (Days)", "Step (Seconds)", "Track Step (Seconds)", "H3 Resolution",
        "Fallback Class" (the class of a NORAD ID outside the catalogue and of a
        Celestrak group outside it) and "Classes".
    "Admin" : "Outlook (Hours)", "Max Outlook (Hours)" (its limit), "Max
        Satellites For Windows" (largest group that may get per-satellite
        windows), "SECLAB Levels" (lowest first) and "Max SECLAB". Users never
        set these.
    "Catalogue" : {"Groups": [...]}; each group has "Name", "Class",
        "SECLAB", its members ("NORAD": [...] or "Source": {"Celestrak
        Group": "..."}) and its rules in the provider's terms. Optional
        "Min Altitude (km)": members whose mean altitude is below it are left
        out and reported as "Below Min Altitude". Optional "Min Altitude
        Reason": why, in words, for the run summary and the plot, and "Min
        Altitude Source": {"Title": "...", "URL": "..."} for where that comes from.
        Optional "Limits Source": {"Title": "...", "URL": "..."}: where the
        group's elevation, off-nadir, incidence and sun limits come from. Every
        run shows a note on those limits: with the source when there is one,
        otherwise saying they are the workflow author's settings and have not
        been checked. Optional "Notes": [{"Text": "...", "Source": {...}}],
        caveats shown with every run of the group, under its limits note, each
        with its "Short" title and source.
    "Configuration Details" : optional object saying which configuration this
        is ("Version", "Version Date", "Change Note", "Maintainer", "Git
        Repository", "Config File", "Review By"). No rule depends on it; it is
        copied into the run summary.
inputs.tables[0] : pandas.DataFrame
    Current orbits for the run's satellites: the orbit store script's outputs.tables[0].
    Celestrak GP (OMM) CSV columns, plus "Group" (the
    Celestrak group a row was fetched for) and "Fetched (UTC)". An optional
    "LAUNCH_DATE" column (from Celestrak's SATCAT) is passed on to the plot.
inputs.resources[0] : str
    Path to the JPL ephemeris (de440s.bsp, or a zip holding it). brew renames
    resources, so the file extension is never relied on.

Outputs
-------
outputs.tables : list of pandas.DataFrame
    [Windows, Tracks, Status, Gaps, Counts] (all times UTC, ISO 8601 "Z"). The
    first two are the sky plot script's inputs.tables[0] and [1], in that order.
outputs.table : pandas.DataFrame
    The Windows table again, for a quick look.
outputs.string : str
    Run summary (JSON): location, prediction point, start and end, ICOD,
    highest SECLAB, row counts, mask angles, satellites left out, notes,
    satellite details and provenance (including the "Configuration Details").
"""
from brewlytics import *

import difflib
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import hashlib
import json
import math
import os
import re
import tempfile
import zipfile
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from sgp4 import omm
from sgp4.api import Satrec, SatrecArray, jday
from skyfield.api import load, wgs84
from skyfield.framelib import itrs
from skyfield.jpllib import SpiceKernel
from skyfield.sgp4lib import TEME

SCHEMA_VERSION = "0.1.0"
EARTH_RADIUS_KM = 6378.137
BISECTION_STEPS = 14          # 30 s step / 2**14 = about 2 ms
CHUNK_SATELLITES = 400        # satellites propagated together (memory bound)

# The rules live in the configuration, not here: these are the keys the engine reads from it.
REQUIRED_MODEL = ("Default Min Elevation (Degrees)", "Max Observer Sun Elevation (Degrees)", "Max TLE Age (Days)",
                  "Step (Seconds)", "Track Step (Seconds)", "H3 Resolution", "Fallback Class", "Classes")
REQUIRED_ADMIN = ("Outlook (Hours)", "Max Outlook (Hours)", "Max Satellites For Windows", "SECLAB Levels")


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def iso(dt: datetime) -> str:
    """UTC datetime -> ISO 8601 text with a Z, rounded to the nearest second."""
    return (dt.astimezone(timezone.utc) + timedelta(microseconds=500000)).strftime("%Y-%m-%dT%H:%M:%SZ")


def jd_to_datetime(jd: float) -> datetime:
    """Julian date (UTC) -> timezone-aware datetime."""
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(days=jd - 2440587.5)


def text_hash(text: str) -> str:
    """Short SHA-256 of a text, for provenance."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def configuration_details(config: dict) -> dict:
    """The optional "Configuration Details" (version, date, maintainer and so on), carried into the run summary."""
    details = config.get("Configuration Details", {})
    if not isinstance(details, dict):
        raise ValueError("'Configuration Details' must be a JSON object, got %r" % (details,))
    return details


def check_time_zone(location: dict) -> None:
    """The optional ``Time Zone`` must be an IANA name this runtime knows (it is only shown on the page)."""
    name = location.get("Time Zone")
    if name is None:
        return
    try:
        ZoneInfo(name) if isinstance(name, str) and name.strip() else (_ for _ in ()).throw(ValueError)
    except (ValueError, ZoneInfoNotFoundError, OSError):
        raise ValueError("Location 'Time Zone' %r is not an IANA time zone name this runtime knows (for example "
                         "'America/New_York'); remove it to show UTC only" % (name,)) from None


def parse_point(wkt: str) -> tuple:
    """``POINT(lon lat)`` -> (lat, lon) in degrees."""
    match = re.fullmatch(r"\s*POINT\s*\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s*\)\s*", wkt, re.IGNORECASE)
    if not match:
        raise ValueError("Point must be WKT 'POINT(lon lat)', got %r" % wkt)
    lon, lat = float(match.group(1)), float(match.group(2))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Point out of range: %r" % wkt)
    return lat, lon


# --------------------------------------------------------------------------
# Time: seconds after the run start are the engine's clock
# --------------------------------------------------------------------------

class Clock:
    """Turns seconds after `start` (UTC) into sgp4 dates, skyfield times and datetimes."""

    def __init__(self, ts, start: datetime):
        self.ts = ts
        self.start = start
        jd, fr = jday(start.year, start.month, start.day, start.hour, start.minute,
                      start.second + start.microsecond / 1e6)
        self.jd, self.fr = jd, fr

    def sgp4_dates(self, secs: np.ndarray) -> tuple:
        secs = np.asarray(secs, dtype=float)
        return np.full(secs.shape, self.jd), self.fr + secs / 86400.0

    def time(self, secs: np.ndarray):
        s = self.start
        return self.ts.utc(s.year, s.month, s.day, s.hour, s.minute,
                           s.second + s.microsecond / 1e6 + np.asarray(secs, dtype=float))

    def datetime(self, sec: float) -> datetime:
        return self.start + timedelta(seconds=float(sec))

    def teme_to_itrs(self, secs: np.ndarray) -> np.ndarray:
        """Rotation matrices TEME -> ITRS, shape (3, 3, n)."""
        t = self.time(secs)
        a = itrs.rotation_at(t)
        b = TEME.rotation_at(t)
        if a.ndim == 2:
            a, b = a[:, :, None], b[:, :, None]
        return np.einsum("ijn,kjn->ikn", a, b)


# --------------------------------------------------------------------------
# Orbits
# --------------------------------------------------------------------------

def satrec_from_gp(row: dict) -> Satrec:
    """One Celestrak GP (OMM) row -> sgp4 Satrec."""
    fields = {k: str(v) for k, v in row.items()}
    epoch = pd.Timestamp(row["EPOCH"])        # text from the CSV, or a date if the table arrived typed
    if epoch.tzinfo is not None:
        epoch = epoch.tz_convert("UTC").tz_localize(None)
    fields["EPOCH"] = epoch.strftime("%Y-%m-%dT%H:%M:%S.%f")
    sat = Satrec()
    omm.initialize(sat, fields)
    return sat


def tle_epoch(sat: Satrec) -> datetime:
    return jd_to_datetime(sat.jdsatepoch + sat.jdsatepochF)


def mean_altitude_km(sat: Satrec) -> float:
    """Height of the orbit's semi-major axis above the Earth's equatorial radius."""
    return (sat.a - 1.0) * sat.radiusearthkm


def regime(sat: Satrec) -> str:
    """LEO / MEO / GEO / HEO / Unclassified from mean motion and eccentricity."""
    revs_per_day = sat.no_kozai * 1440.0 / (2 * math.pi)
    e = sat.ecco
    if e >= 0.25:
        return "HEO"
    if 0.9 <= revs_per_day <= 1.1 and e < 0.01:
        return "GEO"
    if revs_per_day > 11.25:
        return "LEO"
    if 1.1 < revs_per_day <= 11.25:
        return "MEO"
    return "Unclassified"


def positions(sats: list, clock: Clock, secs: np.ndarray, rotation: np.ndarray = None) -> tuple:
    """ITRS positions (km) of satellites at times: (S, n, 3) and an error mask (S, n)."""
    jd, fr = clock.sgp4_dates(secs)
    err, r, _ = SatrecArray(sats).sgp4(jd, fr)
    rot = clock.teme_to_itrs(secs) if rotation is None else rotation
    return np.einsum("ikn,snk->sni", rot, r), err != 0


def observer(lat: float, lon: float, elevation_m: float = 0.0) -> dict:
    """Observer position (ITRS km) and its local east/north/up unit vectors."""
    la, lo = math.radians(lat), math.radians(lon)
    return {
        "Lat": lat, "Lon": lon,
        "Position": np.array(wgs84.latlon(lat, lon, elevation_m).itrs_xyz.km),
        "Up": np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)]),
        "East": np.array([-math.sin(lo), math.cos(lo), 0.0]),
        "North": np.array([-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)]),
    }


def look_angles(r: np.ndarray, obs: dict) -> tuple:
    """Elevation and azimuth (degrees) of ITRS positions `r` (..., 3) seen by `obs`."""
    d = r - obs["Position"]
    rng = np.linalg.norm(d, axis=-1)
    el = np.degrees(np.arcsin(np.clip((d @ obs["Up"]) / rng, -1, 1)))
    az = np.degrees(np.arctan2(d @ obs["East"], d @ obs["North"])) % 360
    return el, az


def geocentric_elevation(r: np.ndarray, obs: dict) -> np.ndarray:
    """Elevation (degrees) above the plane square to the line from Earth's centre to the observer."""
    d = r - obs["Position"]
    vertical = obs["Position"] / np.linalg.norm(obs["Position"])
    return np.degrees(np.arcsin(np.clip((d @ vertical) / np.linalg.norm(d, axis=-1), -1, 1)))


# --------------------------------------------------------------------------
# Rules -> elevation band
# --------------------------------------------------------------------------

def look_to_elevation(off_nadir: float, altitude_km, earth_radius_km: float = EARTH_RADIUS_KM):
    """Lowest elevation at which a satellite at `altitude_km` sees the place within `off_nadir`.

    sin(off-nadir) = R / (R + h) * cos(elevation). Vectorised over altitude.
    """
    ratio = np.sin(np.radians(off_nadir)) * (earth_radius_km + np.asarray(altitude_km)) / earth_radius_km
    return np.degrees(np.arccos(np.clip(ratio, -1, 1)))


def incidence_to_elevation(incidence: float) -> float:
    """Incidence angle at the ground -> elevation (spherical Earth)."""
    return 90.0 - incidence


def elevation_band(rules: dict, default_min: float) -> dict:
    """A group's rules -> {"Min", "Max", "Max Off-Nadir"} (degrees; None = no limit)."""
    band = {"Min": None, "Max": None, "Max Off-Nadir": rules.get("Max Off-Nadir (Degrees)")}
    if "Incidence Range (Degrees)" in rules:
        low, high = rules["Incidence Range (Degrees)"]
        band["Min"], band["Max"] = incidence_to_elevation(high), incidence_to_elevation(low)
    if "Min Elevation (Degrees)" in rules:
        band["Min"] = rules["Min Elevation (Degrees)"]
    if band["Min"] is None and band["Max Off-Nadir"] is None:
        band["Min"] = default_min
    return band


def in_band(el: np.ndarray, r: np.ndarray, obs: dict, band: dict) -> np.ndarray:
    """True where the elevation is inside the band (the off-nadir limit is per time step)."""
    ok = np.ones(el.shape, dtype=bool)
    if band["Min"] is not None:
        ok &= el >= band["Min"]
    if band["Max"] is not None:
        ok &= el <= band["Max"]
    if band["Max Off-Nadir"] is not None:
        # The off-nadir formula is exact in the triangle Earth's centre, place, satellite,
        # so it is compared with the elevation measured from the geocentric vertical.
        earth_r = float(np.linalg.norm(obs["Position"]))
        altitude = np.linalg.norm(r, axis=-1) - earth_r
        ok &= geocentric_elevation(r, obs) >= look_to_elevation(band["Max Off-Nadir"], altitude, earth_r)
    return ok


# --------------------------------------------------------------------------
# Intervals: [start, end] in seconds after the run start
# --------------------------------------------------------------------------

def runs(mask: np.ndarray) -> list:
    """Index runs of True in a 1-D mask: [(first, last), ...]."""
    m = np.concatenate([[False], mask, [False]]).astype(np.int8)
    d = np.diff(m)
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1) - 1))


def bisect(test, lo: np.ndarray, hi: np.ndarray, steps: int = BISECTION_STEPS) -> np.ndarray:
    """Where `test` changes between lo and hi (test(lo) != test(hi)); vectorised."""
    lo, hi = np.array(lo, dtype=float), np.array(hi, dtype=float)
    if lo.size == 0:
        return lo
    at_lo = test(lo)
    for _ in range(steps):
        mid = (lo + hi) / 2
        same = test(mid) == at_lo
        lo, hi = np.where(same, mid, lo), np.where(same, hi, mid)
    return (lo + hi) / 2


def intervals(secs: np.ndarray, mask: np.ndarray, test) -> list:
    """Intervals where `test` holds: runs of the sampled mask, edges refined with `test`.

    Runs touching the first or last sample keep the run's start or end (clipped).
    """
    found = runs(mask)
    if not found:
        return []
    last = len(secs) - 1
    starts = [i for i, _ in found if i > 0]
    ends = [j for _, j in found if j < last]
    s_edge = dict(zip(starts, bisect(test, secs[np.array(starts, int) - 1], secs[np.array(starts, int)])))
    e_edge = dict(zip(ends, bisect(test, secs[np.array(ends, int)], secs[np.array(ends, int) + 1])))
    return [(float(s_edge.get(i, secs[0])), float(e_edge.get(j, secs[last]))) for i, j in found]


def intersect(a: list, b: list) -> list:
    """Overlaps of two sorted interval lists."""
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if lo < hi:
            out.append((lo, hi))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return out


def union(lists: list) -> list:
    """Merge any number of interval lists into one sorted, non-overlapping list."""
    merged = []
    for lo, hi in sorted(iv for one in lists for iv in one):
        if merged and lo <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged


def gaps(interval_lists: list, start: float, end: float) -> list:
    """Intervals inside [start, end] covered by none of the given intervals."""
    out, cursor = [], start
    for lo, hi in union(interval_lists):
        if lo > cursor:
            out.append((cursor, min(lo, end)))
        cursor = max(cursor, hi)
    if cursor < end:
        out.append((cursor, end))
    return out


# --------------------------------------------------------------------------
# Tests that intervals are built from (each: seconds array -> bool array)
# --------------------------------------------------------------------------

def band_test(sat: Satrec, clock: Clock, obs: dict, band: dict):
    def test(secs):
        r, err = positions([sat], clock, secs)
        el, _ = look_angles(r[0], obs)
        return in_band(el, r[0], obs, band) & ~err[0]
    return test


def sun_vectors(eph, clock: Clock, secs: np.ndarray) -> np.ndarray:
    """Sun position (ITRS km, from Earth's centre) at each time, shape (n, 3)."""
    xyz = (eph["sun"] - eph["earth"]).at(clock.time(secs)).frame_xyz(itrs).km
    return np.atleast_2d(np.asarray(xyz).T)


def sun_elevation(eph, clock: Clock, obs: dict, secs: np.ndarray) -> np.ndarray:
    """The sun's elevation (degrees, no refraction) at the observer."""
    el, _ = look_angles(sun_vectors(eph, clock, secs), obs)
    return el


def sun_test(eph, clock: Clock, obs: dict, minimum: float = None, maximum: float = None):
    def test(secs):
        el = sun_elevation(eph, clock, obs, secs)
        ok = np.ones(el.shape, dtype=bool)
        if minimum is not None:
            ok &= el >= minimum
        if maximum is not None:
            ok &= el <= maximum
        return ok
    return test


def sunlit(r: np.ndarray, sun: np.ndarray) -> np.ndarray:
    """True where a satellite at `r` is outside Earth's (cylindrical) shadow."""
    s_hat = sun / np.linalg.norm(sun, axis=-1, keepdims=True)
    along = np.sum(r * s_hat, axis=-1)
    across = np.linalg.norm(r - along[..., None] * s_hat, axis=-1)
    return (along > 0) | (across > EARTH_RADIUS_KM)


def sunlit_test(sat: Satrec, eph, clock: Clock):
    def test(secs):
        r, _ = positions([sat], clock, secs)
        return sunlit(r[0], sun_vectors(eph, clock, secs))
    return test


# --------------------------------------------------------------------------
# The engine functions named in the rules ontology
# --------------------------------------------------------------------------

def elevation_windows(sat: Satrec, clock: Clock, obs: dict, secs: np.ndarray, band: dict,
                      r: np.ndarray = None, err: np.ndarray = None) -> list:
    """Intervals where the satellite's elevation is inside the band."""
    if r is None:
        r, err = positions([sat], clock, secs)
        r, err = r[0], err[0]
    el, _ = look_angles(r, obs)
    return intervals(secs, in_band(el, r, obs, band) & ~err, band_test(sat, clock, obs, band))


def sun_filter(windows: list, sun_intervals: list) -> list:
    """Keep only the parts of windows where the sun condition holds."""
    return intersect(windows, sun_intervals)


def eye_visible_filter(windows: list, sat_sunlit: list, observer_dark: list) -> list:
    """Keep only the parts of windows where the satellite is sunlit and the observer is dark."""
    return intersect(intersect(windows, sat_sunlit), observer_dark)


def in_view_count(sats: list, clock: Clock, obs: dict, secs: np.ndarray, band: dict,
                  rotation: np.ndarray) -> np.ndarray:
    """How many satellites are inside the band at each time step."""
    count = np.zeros(len(secs), dtype=int)
    for k in range(0, len(sats), CHUNK_SATELLITES):
        r, err = positions(sats[k:k + CHUNK_SATELLITES], clock, secs, rotation)
        el, _ = look_angles(r, obs)
        count += np.sum(in_band(el, r, obs, band) & ~err, axis=0)
    return count


def peak(sat: Satrec, clock: Clock, obs: dict, lo: float, hi: float) -> float:
    """Time of highest elevation inside [lo, hi] (sampled, then golden-section refined)."""
    secs = np.linspace(lo, hi, int(min(200, max(3, (hi - lo) / 5))) + 1)
    r, _ = positions([sat], clock, secs)
    el, _ = look_angles(r[0], obs)
    k = int(np.argmax(el))
    a, b = secs[max(k - 1, 0)], secs[min(k + 1, len(secs) - 1)]
    g = (math.sqrt(5) - 1) / 2

    def elev(t):
        rr, _ = positions([sat], clock, np.array([t]))
        return look_angles(rr[0], obs)[0][0]
    for _ in range(30):
        c, d = b - g * (b - a), a + g * (b - a)
        if elev(c) > elev(d):
            b = d
        else:
            a = c
    return (a + b) / 2


def track(sat: Satrec, clock: Clock, obs: dict, lo: float, hi: float, step: float) -> tuple:
    """Times, azimuths and elevations through a window (both ends included)."""
    secs = np.unique(np.concatenate([np.arange(lo, hi, step), [hi]]))
    r, _ = positions([sat], clock, secs)
    el, az = look_angles(r[0], obs)
    return secs, az, el


# --------------------------------------------------------------------------
# Configuration, satellites and the catalogue
# --------------------------------------------------------------------------

def require(section, keys: tuple, name: str) -> dict:
    """A copy of a configuration section, checked to hold every key the engine reads."""
    if not isinstance(section, dict):
        raise ValueError("The configuration has no %r section" % name)
    missing = [k for k in keys if k not in section]
    if missing:
        raise ValueError("Configuration section %r is missing: %s" % (name, ", ".join(missing)))
    return dict(section)


def check_model(model) -> dict:
    model = require(model, REQUIRED_MODEL, "Model")
    if model["Fallback Class"] not in model["Classes"]:
        raise ValueError("Model 'Fallback Class' %r is not one of %s" % (model["Fallback Class"], sorted(model["Classes"])))
    return model


def check_admin(admin) -> dict:
    admin = require(admin, REQUIRED_ADMIN, "Admin")
    hours, limit = admin["Outlook (Hours)"], admin["Max Outlook (Hours)"]
    if not isinstance(hours, (int, float)) or not 0 < hours <= limit:
        raise ValueError("Admin 'Outlook (Hours)' must be more than 0 and at most %s, got %r" % (limit, hours))
    levels = admin["SECLAB Levels"]
    if admin.get("Max SECLAB") is None:
        admin["Max SECLAB"] = levels[0]
    if admin["Max SECLAB"] not in levels:
        raise ValueError("Admin 'Max SECLAB' %r is not in 'SECLAB Levels' %r" % (admin["Max SECLAB"], levels))
    return admin


def check_limits_source(group: dict) -> None:
    """A group's optional "Limits Source" must name its Title and a web address."""
    if "Limits Source" not in group:
        return
    source = group["Limits Source"]
    if not (isinstance(source, dict) and isinstance(source.get("Title"), str) and isinstance(source.get("URL"), str)
            and source["URL"].lower().startswith(("http://", "https://"))):
        raise ValueError("Group %r: 'Limits Source' needs a 'Title' and an http(s) 'URL', got %r"
                         % (group.get("Name"), source))


def check_catalogue(catalogue: dict, model: dict, admin: dict) -> dict:
    """Group name (lower case) -> group; every group needs a known Class and SECLAB."""
    groups = {}
    for g in catalogue.get("Groups", []):
        name = g.get("Name")
        if not name:
            raise ValueError("A catalogue group has no Name: %r" % g)
        if g.get("Class") not in model["Classes"]:
            raise ValueError("Group %r: Class %r is not one of %s" % (name, g.get("Class"), sorted(model["Classes"])))
        if g.get("SECLAB") not in admin["SECLAB Levels"]:
            raise ValueError("Group %r: SECLAB %r is not one of %s" % (name, g.get("SECLAB"), admin["SECLAB Levels"]))
        if ("NORAD" in g) == ("Source" in g):
            raise ValueError("Group %r needs exactly one of 'NORAD' or 'Source'" % name)
        check_limits_source(g)
        groups[name.lower()] = g
    return groups


def group_members(group: dict, gp: pd.DataFrame) -> list:
    """NORAD IDs of a group: listed directly, or every GP row fetched for its Celestrak group."""
    if "NORAD" in group:
        return [int(n) for n in group["NORAD"]]
    source = group["Source"]["Celestrak Group"]
    return sorted(int(n) for n in gp.loc[gp["Group"] == source, "NORAD_CAT_ID"].unique())


def fetched_group_members(name: str, gp: pd.DataFrame) -> list:
    """NORAD IDs of a Celestrak group the catalogue doesn't know: rows fetched under that name."""
    rows = gp.loc[gp["Group"].astype(str).str.lower() == name.strip().lower(), "NORAD_CAT_ID"]
    return sorted(int(n) for n in rows.unique())


def check_size(run_groups: list, model: dict, admin: dict) -> None:
    """Stop a request too large for per-satellite windows (the time grows with the satellites)."""
    limit = admin["Max Satellites For Windows"]
    for rg in run_groups:
        if "Windows" in model["Classes"][rg["Group"]["Class"]]["Outputs"] and len(rg["NORAD"]) > limit:
            raise ValueError("%s has %d satellites; per-satellite windows are limited to %d. Choose a smaller "
                             "group, or give the group a class that counts instead (Dense Comms)."
                             % (rg["Group"]["Name"], len(rg["NORAD"]), limit))


def resolve_satellites(satellites: list, groups: dict, gp: pd.DataFrame, model: dict, admin: dict) -> list:
    """Satellites -> run groups: [{"Group": catalogue group, "NORAD": [...]}].

    A NORAD ID that belongs to a catalogue group uses that group's rules; any
    other runs as Generic at the lowest SECLAB. An unknown name stops the run.
    """
    owner = {}
    for g in groups.values():
        for n in group_members(g, gp):
            owner.setdefault(n, g)
    out = []
    for item in satellites:
        text = str(item).strip()
        if text.isdigit():
            n = int(text)
            g = owner.get(n) or {"Name": "NORAD %d" % n, "Class": model["Fallback Class"],
                                 "SECLAB": admin["SECLAB Levels"][0]}
            out.append({"Group": g, "NORAD": [n]})
        elif text.lower() in groups:
            g = groups[text.lower()]
            members = group_members(g, gp)
            if not members:
                raise ValueError("Group %r has no orbits in the orbit table; the orbit store's run summary "
                                 "shows what Celestrak answered." % g["Name"])
            out.append({"Group": g, "NORAD": members})
        else:
            members = fetched_group_members(text, gp)
            if not members:
                close = difflib.get_close_matches(text.lower(), [g["Name"].lower() for g in groups.values()], n=1)
                raise ValueError("Unknown entry %r in Satellites.%s Catalogue groups: %s; or give a NORAD ID, or a "
                                 "Celestrak group name whose orbits are in the orbit table."
                                 % (item, " Did you mean %r?" % groups[close[0]]["Name"] if close else "",
                                    ", ".join(g["Name"] for g in groups.values())))
            out.append({"Group": {"Name": text, "Class": model["Fallback Class"],
                                  "SECLAB": admin["SECLAB Levels"][0]}, "NORAD": members})
    rank = {name: i for i, name in enumerate(admin["SECLAB Levels"])}
    too_high = [r["Group"]["Name"] for r in out if rank[r["Group"]["SECLAB"]] > rank[admin["Max SECLAB"]]]
    if too_high:
        raise ValueError("Above this run's Max SECLAB (%s): %s" % (admin["Max SECLAB"], ", ".join(too_high)))
    return out


def window_meaning_note() -> dict:
    """The note every run carries last: what a window is, and what it is not."""
    return {"Short": "What a window means",
            "Text": "A window is the time a satellite meets its group's in-view rules at this place: an elevation "
                    "or viewing-angle limit and, where the group has them, sun conditions, worked out from its "
                    "orbit and, for the sun rules, the sun's position. It does not show beam, swath or imaging "
                    "coverage, or that the satellite can serve or see the place."}


def read_request(raw, keys: list) -> dict:
    """The workflow's request: a JSON object (text, or already parsed) that holds every key in `keys`.

    The request is inputs.list[0] of every script. A script takes only the parts it needs,
    "Location" and "Satellites"; the other keys (a distribution list, say) are left alone.
    """
    try:
        request = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except json.JSONDecodeError as err:
        raise ValueError("inputs.list[0], the request, is not valid JSON: %s" % err) from None
    if not isinstance(request, dict):
        raise ValueError('inputs.list[0] must be a JSON object, the request, with "%s"' % '" and "'.join(keys))
    for key in keys:
        if key not in request:
            raise ValueError('The request (inputs.list[0]) has no "%s"' % key)
    if "Location" in keys and not isinstance(request["Location"], dict):
        raise ValueError('The request\'s "Location" must be an object with "Name" and "Point"')
    if "Satellites" in keys and not isinstance(request["Satellites"], list):
        raise ValueError('The request\'s "Satellites" must be a list of group names, NORAD IDs or Celestrak groups')
    return request


def parse_time_range(text: str) -> tuple:
    """``"2027-01-02T00:00:00Z|2027-01-02T23:59:59Z"`` -> (start, end) as UTC datetimes."""
    example = 'two times with a "Z" or an offset, "start|end", e.g. "2027-01-02T00:00:00Z|2027-01-02T23:59:59Z"'
    try:
        start, end = (datetime.fromisoformat(part.strip().replace("Z", "+00:00")) for part in text.split("|"))
    except (AttributeError, ValueError):
        raise ValueError('The request\'s "Time Range" must be %s, got %r' % (example, text)) from None
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError('The request\'s "Time Range" must be %s, got %r' % (example, text))
    if end <= start:
        raise ValueError('The request\'s "Time Range" ends before it starts: %r' % text)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def range_limit(admin: dict, max_outlook=None) -> float:
    """The longest "Time Range" (hours) accepted: the request's own limit, never above Admin's."""
    ceiling = float(admin["Max Outlook (Hours)"])
    if max_outlook is None:
        return ceiling
    if isinstance(max_outlook, bool) or not isinstance(max_outlook, (int, float)) or not max_outlook > 0:
        raise ValueError('The request\'s "Max Outlook (Hours)" must be a number above 0, got %r' % (max_outlook,))
    return min(float(max_outlook), ceiling)


def run_period(now: datetime, admin: dict, time_range: str = None, max_outlook=None) -> tuple:
    """(start, end, note) for a run.

    A "Time Range" no longer than the limit is used as given. With none, or a longer one, the run covers
    the execution day from 00:00Z to "Outlook (Hours)" after execution; a longer one is reported in `note`.
    """
    now = now.astimezone(timezone.utc).replace(second=0, microsecond=0)
    default = (now.replace(hour=0, minute=0), now + timedelta(hours=float(admin["Outlook (Hours)"])))
    limit = range_limit(admin, max_outlook)
    if not time_range:
        return default + (None,)
    start, end = parse_time_range(time_range)
    hours = (end - start).total_seconds() / 3600
    if hours <= limit:
        return start, end, None
    note = {"Short": "Requested time range not used",
            "Text": "The request asked for %s to %s, %.1f hours. The most accepted here is %g hours, so this run "
                    "shows the default period instead: from the start of the execution day to %g hours after "
                    "execution." % (iso(start), iso(end), hours, limit, admin["Outlook (Hours)"])}
    return default + (note,)


def orbit_age_note(start: datetime, end: datetime, epochs: list, max_days: float) -> dict:
    """A note when part of the run is further than "Max TLE Age (Days)" from an orbit it uses; else None."""
    if not epochs:
        return None
    days = max(max((end - e).total_seconds(), (e - start).total_seconds()) for e in epochs) / 86400
    if days <= max_days:
        return None
    return {"Short": "Far from the orbit data",
            "Text": "Part of this period is %.1f days from the date of an orbit used for it, beyond the %g-day "
                    "limit. Predictions get less reliable with that distance, so treat the times as provisional."
                    % (days, max_days)}


def prediction_point(lat: float, lon: float, resolution: int) -> dict:
    """The H3 cell centre the prediction runs at; the point itself if h3 is missing."""
    try:
        import h3
    except ImportError:
        return {"Lat": lat, "Lon": lon, "H3 Cell": None, "Note": "predicted at the point itself"}
    cell = h3.latlng_to_cell(lat, lon, resolution)
    clat, clon = h3.cell_to_latlng(cell)
    return {"Lat": clat, "Lon": clon, "H3 Cell": cell, "Note": "predicted at the H3 cell centre"}


def load_ephemeris(path: str):
    """The JPL ephemeris from a brew resource: the .bsp under any name, or a zip holding it."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith(".bsp")]
            if len(names) != 1:
                raise ValueError("Expected one .bsp in the ephemeris zip, found %d" % len(names))
            path = archive.extract(names[0], tempfile.mkdtemp())
    return SpiceKernel(path)


# --------------------------------------------------------------------------
# One run
# --------------------------------------------------------------------------

WINDOW_COLUMNS = ["NORAD ID", "Name", "Group", "Class", "Regime", "Start (UTC)", "Peak (UTC)", "End (UTC)",
                  "Duration (Seconds)", "Max Elevation (Degrees)", "Azimuth Start (Degrees)",
                  "Azimuth Peak (Degrees)", "Azimuth End (Degrees)", "Sun Elevation At Peak (Degrees)",
                  "Clipped Start?", "Clipped End?", "TLE Epoch (UTC)", "TLE Age (Hours)", "H3 Cell", "SECLAB"]
STATUS_COLUMNS = ["NORAD ID", "Name", "Group", "Class", "Regime", "Status", "Windows", "TLE Epoch (UTC)",
                  "TLE Age (Hours)", "Note", "SECLAB"]
GAP_COLUMNS = ["Group", "Start (UTC)", "End (UTC)", "Duration (Seconds)", "Clipped Start?", "Clipped End?", "SECLAB"]
COUNT_COLUMNS = ["Group", "Time (UTC)", "In View", "SECLAB"]
TRACK_COLUMNS = ["NORAD ID", "Window", "Time (UTC)", "Azimuth (Degrees)", "Elevation (Degrees)"]


def mask_angles(groups: list, model: dict) -> list:
    """The elevation masks in force: groups ruled by off-nadir or incidence have none."""
    default = model["Default Min Elevation (Degrees)"]
    return sorted({g.get("Min Elevation (Degrees)", default) for g in groups
                   if "Max Off-Nadir (Degrees)" not in g and "Incidence Range (Degrees)" not in g})


def limits_text(group: dict, model: dict) -> str:
    """The limits that decide when a group's satellites count as in view, in words."""
    default = model["Default Min Elevation (Degrees)"]
    band = elevation_band(group, default)
    # Sun and naked-eye rules filter windows only, so a class that is only counted does not apply them.
    windows = "Windows" in model["Classes"][group["Class"]]["Outputs"]
    parts = []
    if "Min Elevation (Degrees)" in group:
        parts.append("a minimum elevation of %g°" % group["Min Elevation (Degrees)"])
    elif band["Min"] is not None and "Incidence Range (Degrees)" not in group:
        parts.append("the model's default minimum elevation of %g°" % default)
    if "Incidence Range (Degrees)" in group:
        low, high = group["Incidence Range (Degrees)"]
        # An explicit minimum elevation replaces the one the upper incidence angle gives.
        parts.append("an incidence angle of at least %g°" % low if "Min Elevation (Degrees)" in group
                     else "an incidence angle of %g° to %g°" % (low, high))
    if "Max Off-Nadir (Degrees)" in group:
        parts.append("a viewing angle of at most %g° off-nadir" % group["Max Off-Nadir (Degrees)"])
    if windows and "Min Sun Elevation (Degrees)" in group:
        parts.append("the sun at least %g° above the horizon" % group["Min Sun Elevation (Degrees)"])
    if windows and group.get("Visible To Eye?"):
        parts.append("a sunlit satellite")
        parts.append("the sun no higher than %g° at the place" % model["Max Observer Sun Elevation (Degrees)"])
    return ", ".join(parts[:-1]) + (" and " if len(parts) > 1 else "") + parts[-1]


def limits_note(group: dict, model: dict) -> dict:
    """The note every run shows for a group's limits: the source if given, else that they are unchecked."""
    text = "%s uses %s." % (group["Name"], limits_text(group, model))
    if "Limits Source" in group:
        return {"Short": "%s: limits" % group["Name"], "Text": text, "Source": group["Limits Source"]}
    return {"Short": "%s: limits not checked" % group["Name"],
            "Text": text + " These are the workflow author's settings and have not been checked against a source,"
                    " so treat the windows as provisional."}


def group_note(group: dict, model: dict) -> dict:
    """One note per group: its limits note, carrying the group's own "Notes" as "Caveats".

    Each caveat keeps its own title and source: a caveat's source says nothing about the limits.
    """
    note = limits_note(group, model)
    if group.get("Notes"):
        note["Caveats"] = group["Notes"]
    return note


LEFT_OUT_STATUSES = ("Below Min Altitude", "Unknown", "No Orbit")


def left_out(status: list, groups: list) -> list:
    """The requested satellites with no prediction, one entry per group and reason."""
    rules = {g["Name"]: g for g in groups}
    out = []
    for name, rule in rules.items():
        members = [s for s in status if s["Group"] == name]
        for reason in LEFT_OUT_STATUSES:
            dropped = [s for s in members if s["Status"] == reason]
            if not dropped:
                continue
            entry = {"Group": name, "Reason": reason, "Count": len(dropped), "Of": len(members),
                     "Satellites": [str(s.get("Name") or s["NORAD ID"]) for s in dropped]}
            if reason == "Below Min Altitude":
                heights = [s["Altitude"] for s in dropped]
                entry.update({"Min Altitude (km)": rule["Min Altitude (km)"], "Lowest (km)": round(min(heights)),
                              "Highest (km)": round(max(heights)), "Why": rule.get("Min Altitude Reason", ""),
                              "Source": rule.get("Min Altitude Source")})
                newest = max(s["Launched"] for s in dropped)
                if newest:
                    entry["Newest Launch"] = {"Date": newest, "Count": sum(s["Launched"] == newest for s in dropped)}
            out.append(entry)
    return out


def launch_date(row: dict) -> str:
    """"YYYY-MM-DD", or "" if the table doesn't carry it (it isn't part of an orbit record)."""
    launched = row.get("LAUNCH_DATE")
    return "" if launched is None or pd.isna(launched) else str(launched)[:10]


def orbit_details(sat: Satrec, row: dict) -> dict:
    """What a viewer may ask about one satellite, from its current orbit."""
    return {"Launch Date": launch_date(row),
            "Designator": str(row.get("OBJECT_ID") or ""), "Mean Altitude (km)": round(mean_altitude_km(sat)),
            "Inclination (Degrees)": round(math.degrees(sat.inclo), 1),
            "Period (Minutes)": round(2 * math.pi / sat.no_kozai, 1), "TLE Epoch (UTC)": iso(tle_epoch(sat))}


def rockwell(location: dict, satellites: list, config: dict, gp: pd.DataFrame, eph,
                  now: datetime, time_range: str = None, max_outlook: float = None) -> dict:
    """Run the engine. Returns {"Tables": {...}, "Summary": {...}}."""
    model = check_model(config.get("Model"))
    admin = check_admin(config.get("Admin"))
    groups = check_catalogue(config.get("Catalogue", {}), model, admin)
    run_groups = resolve_satellites(satellites, groups, gp, model, admin)
    check_size(run_groups, model, admin)

    check_time_zone(location)
    lat, lon = parse_point(location["Point"])
    where = prediction_point(lat, lon, int(model["H3 Resolution"]))
    obs = observer(where["Lat"], where["Lon"], float(location.get("Elevation (m)", 0.0)))

    start, end, period_note = run_period(now, admin, time_range, max_outlook)
    end_s = (end - start).total_seconds()
    ts = load.timescale(builtin=True)
    clock = Clock(ts, start)
    step = float(model["Step (Seconds)"])
    secs = np.unique(np.concatenate([np.arange(0, end_s, step), [end_s]]))
    rotation = clock.teme_to_itrs(secs)
    max_age_h = float(model["Max TLE Age (Days)"]) * 24

    sun_el_grid = sun_elevation(eph, clock, obs, secs)
    dark = intervals(secs, sun_el_grid <= model["Max Observer Sun Elevation (Degrees)"],
                     sun_test(eph, clock, obs, maximum=model["Max Observer Sun Elevation (Degrees)"]))
    sun_grid = sun_vectors(eph, clock, secs)

    gp_rows = {int(r["NORAD_CAT_ID"]): r for r in gp.drop_duplicates("NORAD_CAT_ID").to_dict("records")}
    windows, status, gap_rows, count_rows, track_rows = [], [], [], [], []
    when = lambda s: iso(clock.datetime(s))

    for rg in run_groups:
        g, norads = rg["Group"], rg["NORAD"]
        outputs_wanted = model["Classes"][g["Class"]]["Outputs"]
        band = elevation_band(g, model["Default Min Elevation (Degrees)"])
        sun_ok = None
        if "Min Sun Elevation (Degrees)" in g:
            m = g["Min Sun Elevation (Degrees)"]
            sun_ok = intervals(secs, sun_el_grid >= m, sun_test(eph, clock, obs, minimum=m))
        base = {"Group": g["Name"], "Class": g["Class"], "SECLAB": g["SECLAB"]}

        sats, info = [], []
        for n in norads:
            row = gp_rows.get(n)
            if row is None:
                status.append(dict(base, **{"NORAD ID": n, "Status": "Unknown", "Windows": 0,
                                            "Note": "no current orbit in the GP table (not in the catalogue, or decayed)"}))
                continue
            sat = satrec_from_gp(row)
            epoch = tle_epoch(sat)
            age_h = (start - epoch).total_seconds() / 3600
            meta = {"NORAD ID": n, "Name": row.get("OBJECT_NAME"), "Regime": regime(sat),
                    "TLE Epoch (UTC)": iso(epoch), "TLE Age (Hours)": round(age_h, 1),
                    "Stale": age_h > max_age_h}
            floor = g.get("Min Altitude (km)")
            if floor is not None and mean_altitude_km(sat) < floor:
                status.append(dict(base, **meta, Status="Below Min Altitude", Windows=0,
                                   Altitude=mean_altitude_km(sat), Launched=launch_date(row),
                                   Note="mean altitude %.0f km is below the group's %s km"
                                   % (mean_altitude_km(sat), floor)))
                continue
            sats.append(sat)
            info.append(meta)

        group_windows = []
        if "Windows" in outputs_wanted:
            for k in range(0, len(sats), CHUNK_SATELLITES):
                chunk, chunk_info = sats[k:k + CHUNK_SATELLITES], info[k:k + CHUNK_SATELLITES]
                r_all, err_all = positions(chunk, clock, secs, rotation)
                for sat, meta, r, err in zip(chunk, chunk_info, r_all, err_all):
                    if err.all():
                        status.append(dict(base, **meta, Status="No Orbit", Windows=0,
                                           Note="sgp4 could not propagate this orbit over the outlook"))
                        continue
                    found = elevation_windows(sat, clock, obs, secs, band, r, err)
                    if sun_ok is not None:
                        found = sun_filter(found, sun_ok)
                    if g.get("Visible To Eye?"):
                        lit = intervals(secs, sunlit(r, sun_grid), sunlit_test(sat, eph, clock))
                        found = eye_visible_filter(found, lit, dark)
                    group_windows.append(found)
                    for number, (lo, hi) in enumerate(found, 1):
                        p = peak(sat, clock, obs, lo, hi)
                        t3 = np.array([lo, p, hi])
                        rr, _ = positions([sat], clock, t3)
                        el3, az3 = look_angles(rr[0], obs)
                        windows.append(dict(base, **{k2: meta[k2] for k2 in ("NORAD ID", "Name", "Regime",
                                                                              "TLE Epoch (UTC)", "TLE Age (Hours)")},
                                            **{"Start (UTC)": when(lo), "Peak (UTC)": when(p), "End (UTC)": when(hi),
                                               "Duration (Seconds)": round(hi - lo, 1),
                                               "Max Elevation (Degrees)": round(float(el3[1]), 2),
                                               "Azimuth Start (Degrees)": round(float(az3[0]), 1),
                                               "Azimuth Peak (Degrees)": round(float(az3[1]), 1),
                                               "Azimuth End (Degrees)": round(float(az3[2]), 1),
                                               "Sun Elevation At Peak (Degrees)":
                                                   round(float(sun_elevation(eph, clock, obs, np.array([p]))[0]), 1),
                                               "Clipped Start?": lo <= 0, "Clipped End?": hi >= end_s,
                                               "H3 Cell": where["H3 Cell"]}))
                        t_s, t_az, t_el = track(sat, clock, obs, lo, hi, float(model["Track Step (Seconds)"]))
                        label = "%d-%d" % (meta["NORAD ID"], number)
                        track_rows.extend({"NORAD ID": meta["NORAD ID"], "Window": label, "Time (UTC)": when(s),
                                           "Azimuth (Degrees)": round(float(a), 2),
                                           "Elevation (Degrees)": round(float(e), 2)}
                                          for s, a, e in zip(t_s, t_az, t_el))
                    status.append(dict(base, **meta, Status="Stale TLE" if meta["Stale"] else
                                       ("Windows" if found else "No Windows"), Windows=len(found),
                                       Note="TLE older than %s days; windows still computed" % model["Max TLE Age (Days)"]
                                       if meta["Stale"] else ""))

        if "Counts" in outputs_wanted:
            counts = in_view_count(sats, clock, obs, secs, band, rotation)
            count_rows.extend({"Group": g["Name"], "Time (UTC)": when(s), "In View": int(c), "SECLAB": g["SECLAB"]}
                              for s, c in zip(secs, counts))
            group_windows = [[(float(secs[i]), float(secs[j])) for i, j in runs(counts > 0)]]
            for meta in info:
                status.append(dict(base, **meta, Status="Stale TLE" if meta["Stale"] else "Counted", Windows=0,
                                   Note="Dense class: counted in view per step, no per-satellite windows"))

        if "Gaps" in outputs_wanted:
            for lo, hi in gaps(group_windows, 0.0, end_s):
                gap_rows.append({"Group": g["Name"], "Start (UTC)": when(lo), "End (UTC)": when(hi),
                                 "Duration (Seconds)": round(hi - lo, 1), "Clipped Start?": lo <= 0,
                                 "Clipped End?": hi >= end_s, "SECLAB": g["SECLAB"]})

    tables = {
        "Windows": pd.DataFrame(windows, columns=WINDOW_COLUMNS).sort_values(["Start (UTC)", "NORAD ID"]),
        "Status": pd.DataFrame(status, columns=STATUS_COLUMNS),
        "Gaps": pd.DataFrame(gap_rows, columns=GAP_COLUMNS),
        "Counts": pd.DataFrame(count_rows, columns=COUNT_COLUMNS),
        "Tracks": pd.DataFrame(track_rows, columns=TRACK_COLUMNS),
    }
    used = gp[gp["NORAD_CAT_ID"].astype(int).isin([n for rg in run_groups for n in rg["NORAD"]])]
    rank = {name: i for i, name in enumerate(admin["SECLAB Levels"])}
    summary = {
        "Schema Version": SCHEMA_VERSION,
        "Location": location,
        "Prediction Point": where,
        "Start (UTC)": iso(start), "End (UTC)": when(end_s), "Outlook (Hours)": round(end_s / 3600, 2),
        "ICOD (UTC)": min(used["Fetched (UTC)"]) if len(used) and "Fetched (UTC)" in used else None,
        "Highest SECLAB": max((rg["Group"]["SECLAB"] for rg in run_groups), key=rank.get),
        "Rows": {name: len(t) for name, t in tables.items()},
        "Mask Angles (Degrees)": mask_angles([rg["Group"] for rg in run_groups], model),
        "Left Out": left_out(status, [rg["Group"] for rg in run_groups]),
        "Notes": [group_note(rg["Group"], model) for rg in run_groups]
                 + [n for n in (period_note, orbit_age_note(
                     start, end, [datetime.fromisoformat(x["TLE Epoch (UTC)"].replace("Z", "+00:00"))
                                  for x in status if x.get("TLE Epoch (UTC)") and x["Status"] not in LEFT_OUT_STATUSES],
                     float(model["Max TLE Age (Days)"]))) if n]
                 + [window_meaning_note()],
        "Satellites": {str(n): orbit_details(satrec_from_gp(gp_rows[n]), gp_rows[n])
                       for n in sorted({w["NORAD ID"] for w in windows})},
        "Provenance": {"Orbits Hash": text_hash(used.to_csv(index=False)),
                       "Config Hash": text_hash(json.dumps(config, sort_keys=True)),
                       "Configuration Details": configuration_details(config),
                       "Satellites": satellites},
    }
    return {"Tables": tables, "Summary": summary}


# --------------------------------------------------------------------------
# brew body
# --------------------------------------------------------------------------

# Runs in brew. A local runner sets ROCKWELL_LIBRARY = True to load only the functions.
if not globals().get("ROCKWELL_LIBRARY"):
    _request = read_request(inputs.list[0], ["Location", "Satellites"])
    _result = rockwell(_request["Location"], _request["Satellites"], json.loads(inputs.string), inputs.tables[0],
                            load_ephemeris(inputs.resources[0]), datetime.now(timezone.utc),
                            _request.get("Time Range"), _request.get("Max Outlook (Hours)"))
    _t = _result["Tables"]
    outputs.tables = [_t[k].astype(str) for k in ("Windows", "Tracks", "Status", "Gaps", "Counts")]
    outputs.table = _t["Windows"].astype(str)
    outputs.string = json.dumps(_result["Summary"], indent=2, default=str)
