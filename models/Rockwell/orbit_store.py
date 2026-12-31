"""
Rockwell orbit store (Brewlytics Python Script functional).

Keeps one table of current orbits (Celestrak GP, with launch dates from SATCAT)
and hands the engine only the rows a run's Satellites need. A group or satellite
is fetched from Celestrak only when the store lacks it or holds it older than the
configured age; everything else is reused, so Celestrak is asked for little and
never for the same data twice within its two-hour update cycle.

Each entry of Satellites becomes one thing to fetch:
    a catalogue group with a Celestrak source -> that group's query
    a catalogue group with listed NORAD IDs   -> one query per ID
    a NORAD ID                                -> its own query
    any other name                            -> the Celestrak group of that name

Inputs
------
inputs.list : list of str
    [0] Request : the workflow's request, a JSON object. This script reads its
        "Satellites": a list of catalogue group names (case ignored), NORAD IDs
        and Celestrak group names, e.g. ``["Group A", 25544, "a-celestrak-group"]``.
        Every other key is left alone. The same request the engine gets.
inputs.string : str
    The configuration (JSON). Read here: "Catalogue" (to turn a group name into
    its Celestrak query) and "Orbits": "Max Age (Hours)" (at least 2),
    "Retention (Days)" (unused rows older than this are dropped), "Pause
    (Seconds)" between requests, "Timeout (Seconds)", "User Agent", "GP URL",
    "SATCAT URL".
inputs.resources[0] : str, optional
    The stored orbit file: this script's own outputs.resource, kept with Persist
    and brought back with Retrieve. Missing, empty or header-only on the first run.

Outputs
-------
outputs.tables : list of pandas.DataFrame
    [Orbits]: the rows the satellites need, freshest first. Celestrak GP (OMM)
    columns, plus "Group" (the Celestrak group a row was fetched for, empty for
    a single ID), "Fetched (UTC)" and "LAUNCH_DATE". The engine's inputs.tables[0].
outputs.table : pandas.DataFrame
    The same table, for a quick look.
outputs.resource : str
    orbit_store.csv: the whole store, to Persist.
outputs.string : str
    Run summary (JSON): what was reused, fetched, failed or skipped, per query.

Notes
-----
- A failed query never stops the run: the rows already stored are kept and used,
  and the summary says what Celestrak answered. After an error that suggests a
  block (any HTTP error but 404, or no connection) no further request is sent.
  Nothing is retried: Celestrak blocks clients that keep asking after an error.
- Group names typed by users go into a web address, so they may only hold
  letters, digits, dot, dash and underscore.
- Two runs at the same moment can overwrite each other's update to the store;
  the next run fetches whatever is missing again.
"""
from brewlytics import *

import io
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import pandas as pd

SCHEMA_VERSION = "0.1.0"
STORE_NAME = "orbit_store.csv"
MIN_AGE_HOURS = 2                 # Celestrak's data changes at most every two hours
KEY_COLUMNS = ["NORAD_CAT_ID", "Group", "Fetched (UTC)"]
EXTRA_COLUMNS = ["Group", "Fetched (UTC)", "LAUNCH_DATE"]
GROUP_NAME = re.compile(r"[A-Za-z0-9._-]{1,40}")
REQUIRED_ORBITS = ("Max Age (Hours)", "Retention (Days)", "Pause (Seconds)", "Timeout (Seconds)",
                   "User Agent", "GP URL", "SATCAT URL")


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

class FetchError(Exception):
    """Celestrak did not give the data. `stop` is True when asking again could do harm."""

    def __init__(self, message: str, stop: bool = False):
        super().__init__(message)
        self.stop = stop


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def check_rules(config: dict) -> dict:
    rules = config.get("Orbits")
    if not isinstance(rules, dict):
        raise ValueError("The configuration has no 'Orbits' section")
    missing = [k for k in REQUIRED_ORBITS if k not in rules]
    if missing:
        raise ValueError("Configuration section 'Orbits' is missing: %s" % ", ".join(missing))
    if rules["Max Age (Hours)"] < MIN_AGE_HOURS:
        raise ValueError("Orbits 'Max Age (Hours)' must be at least %d: Celestrak asks that the same data "
                         "is not fetched again within two hours" % MIN_AGE_HOURS)
    return rules


# --------------------------------------------------------------------------
# The store
# --------------------------------------------------------------------------

def read_store(path) -> pd.DataFrame:
    """The stored orbits as text columns; an empty store if there is no usable file."""
    if not path or not os.path.isfile(path) or os.path.getsize(path) == 0:
        return pd.DataFrame(columns=KEY_COLUMNS)
    store = pd.read_csv(path, dtype=str, keep_default_na=False)
    # A table that brew saved as CSV has its type on each name, as in "NORAD_CAT_ID{string}".
    store.columns = [column_name.split("{")[0] for column_name in store.columns]
    missing = [c for c in KEY_COLUMNS if c not in store.columns]
    if missing:
        raise ValueError("The stored orbit file is missing columns: %s" % ", ".join(missing))
    return store


def ordered(table: pd.DataFrame) -> pd.DataFrame:
    """Celestrak's columns first, then Group, Fetched (UTC), LAUNCH_DATE."""
    table = table.fillna("")
    extras = [c for c in EXTRA_COLUMNS if c in table.columns]
    return table[[c for c in table.columns if c not in extras] + extras].reset_index(drop=True)


def prune(store: pd.DataFrame, now: datetime, days: float) -> pd.DataFrame:
    """Drop rows last fetched before the retention limit."""
    return store[store["Fetched (UTC)"] >= iso(now - timedelta(days=float(days)))]


# --------------------------------------------------------------------------
# Satellites -> what to fetch
# --------------------------------------------------------------------------

def id_unit(norad: int) -> dict:
    return {"Kind": "id", "NORAD": int(norad)}


def group_unit(tag: str, query: str) -> dict:
    return {"Kind": "group", "Group": tag, "Query": query}


def catalogue_units(group: dict) -> list:
    """A catalogue group's source: its Celestrak query, or one query per listed NORAD ID."""
    if "Source" in group:
        tag = group["Source"]["Celestrak Group"]
        return [group_unit(tag, group["Source"].get("Query", "GROUP=" + tag))]
    return [id_unit(n) for n in group["NORAD"]]


def satellite_units(satellites: list, catalogue: dict) -> list:
    """Satellites -> units to keep fresh, each once, in order."""
    groups = {g["Name"].lower(): g for g in catalogue.get("Groups", [])}
    units = []
    for item in satellites:
        text = str(item).strip()
        if text.isdigit():
            found = [id_unit(int(text))]
        elif text.lower() in groups:
            found = catalogue_units(groups[text.lower()])
        elif GROUP_NAME.fullmatch(text):
            found = [group_unit(text.lower(), "GROUP=" + text.lower())]
        else:
            raise ValueError("%r is not a catalogue group, a NORAD ID or a Celestrak group name "
                             "(letters, digits, dot, dash and underscore only)" % (item,))
        units.extend(u for u in found if u not in units)
    return units


def unit_query(unit: dict) -> str:
    return unit["Query"] if unit["Kind"] == "group" else "CATNR=%d" % unit["NORAD"]


def stored_rows(store: pd.DataFrame, unit: dict) -> pd.DataFrame:
    if unit["Kind"] == "group":
        return store[store["Group"] == unit["Group"]]
    return store[store["NORAD_CAT_ID"] == str(unit["NORAD"])]


def is_fresh(rows: pd.DataFrame, now: datetime, max_age: timedelta) -> bool:
    return len(rows) > 0 and parse_time(rows["Fetched (UTC)"].max()) >= now - max_age


# --------------------------------------------------------------------------
# Celestrak
# --------------------------------------------------------------------------

def http_get(url: str, agent: str, timeout: float) -> str:
    """One GET. Raises FetchError; a 404 is that query's answer, anything else stops the run's requests."""
    request = urllib.request.Request(url, headers={"User-Agent": agent})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        if err.code == 404:
            raise FetchError("Celestrak has no current data for this query (HTTP 404)")
        raise FetchError("Celestrak answered HTTP %d; not retried. Wait at least two hours." % err.code, stop=True)
    except OSError as err:
        raise FetchError("could not reach Celestrak: %s" % err, stop=True)


def paced(get, pause: float, sleep=time.sleep):
    """`get` with a pause before every request but the first, counting the requests."""
    def one(url: str, agent: str, timeout: float) -> str:
        if one.calls:
            sleep(pause)
        one.calls += 1
        return get(url, agent, timeout)
    one.calls = 0
    return one


def fetch_table(base_url: str, query: str, rules: dict, get) -> pd.DataFrame:
    """One Celestrak CSV query as a text table; Celestrak's message if it is not a table."""
    text = get("%s?%s&FORMAT=csv" % (base_url, query), rules["User Agent"], rules["Timeout (Seconds)"])
    if not text.startswith("OBJECT_NAME"):
        raise FetchError("Celestrak replied: %s" % text.strip()[:160])
    return pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)


def launch_dates(query: str, rules: dict, get) -> tuple:
    """({NORAD ID: launch date}, problem or None, stop). The orbits are used even if SATCAT fails."""
    try:
        table = fetch_table(rules["SATCAT URL"], query, rules, get)
    except FetchError as err:
        return {}, "launch dates unavailable: %s" % err, err.stop
    return dict(zip(table["NORAD_CAT_ID"], table["LAUNCH_DATE"])), None, False


def fetch_unit(unit: dict, now: datetime, rules: dict, get) -> tuple:
    """(orbit rows, launch-date problem or None, stop) for one unit."""
    query = unit_query(unit)
    rows = fetch_table(rules["GP URL"], query, rules, get)
    dates, problem, stop = launch_dates(query, rules, get)
    rows["Group"] = unit["Group"] if unit["Kind"] == "group" else ""
    rows["Fetched (UTC)"] = iso(now)
    rows["LAUNCH_DATE"] = rows["NORAD_CAT_ID"].map(dates).fillna("")
    return rows, problem, stop


def replace_rows(store: pd.DataFrame, unit: dict, fresh: pd.DataFrame) -> pd.DataFrame:
    """The store with the unit's old rows swapped for the fresh ones."""
    if unit["Kind"] == "group":
        keep = store["Group"] != unit["Group"]
    else:
        keep = ~((store["NORAD_CAT_ID"] == str(unit["NORAD"])) & (store["Group"] == ""))
    return pd.concat([store[keep], fresh], ignore_index=True).fillna("")


def selected_rows(store: pd.DataFrame, units: list) -> pd.DataFrame:
    """The store's rows for the satellites, freshest first, one per group and satellite."""
    groups = {u["Group"] for u in units if u["Kind"] == "group"}
    ids = {str(u["NORAD"]) for u in units if u["Kind"] == "id"}
    rows = store[store["Group"].isin(groups) | store["NORAD_CAT_ID"].isin(ids)]
    rows = rows.sort_values("Fetched (UTC)", ascending=False, kind="stable")
    return rows.drop_duplicates(["Group", "NORAD_CAT_ID"])


# --------------------------------------------------------------------------
# One run
# --------------------------------------------------------------------------

def orbit_store(satellites: list, config: dict, store: pd.DataFrame, now: datetime,
                get=http_get, sleep=time.sleep) -> dict:
    """Bring the store up to date for the satellites. Returns {"Selected", "Store", "Summary"}."""
    rules = check_rules(config)
    units = satellite_units(satellites, config.get("Catalogue", {}))
    max_age = timedelta(hours=float(rules["Max Age (Hours)"]))
    request = paced(get, float(rules["Pause (Seconds)"]), sleep)
    log, halted = [], False
    for unit in units:
        rows = stored_rows(store, unit)
        entry = {"Query": unit_query(unit), "Rows": len(rows)}
        newest = rows["Fetched (UTC)"].max() if len(rows) else None
        if is_fresh(rows, now, max_age):
            log.append(dict(entry, Action="Reused", **{"Fetched (UTC)": newest}))
            continue
        if halted:
            log.append(dict(entry, Action="Skipped", Message="an earlier request failed; no more requests were sent",
                            **{"Fetched (UTC)": newest}))
            continue
        try:
            fresh, problem, halted = fetch_unit(unit, now, rules, request)
        except FetchError as err:
            halted = err.stop
            log.append(dict(entry, Action="Failed", Message=str(err), **{"Fetched (UTC)": newest}))
            continue
        store = replace_rows(store, unit, fresh)
        entry.update(Action="Fetched", Rows=len(fresh), **{"Fetched (UTC)": iso(now)})
        if problem:
            entry["Message"] = problem
        log.append(entry)
    before = len(store)
    store = prune(store, now, rules["Retention (Days)"])
    chosen = selected_rows(store, units)
    summary = {"Schema Version": SCHEMA_VERSION, "Start (UTC)": iso(now), "Max Age (Hours)": rules["Max Age (Hours)"],
               "Requests": request.calls, "Queries": log, "Selected Rows": len(chosen),
               "Store Rows": len(store), "Pruned Rows": before - len(store)}
    return {"Selected": ordered(chosen), "Store": ordered(store), "Summary": summary}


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


def problems(summary: dict) -> list:
    """One line for every query that did not come back clean, for the run's print output."""
    return ["%s: %s %s" % (q["Query"], q["Action"].lower(), q["Message"])
            for q in summary["Queries"] if q.get("Message")]


# --------------------------------------------------------------------------
# brew body
# --------------------------------------------------------------------------

# Runs in brew. A local test sets ORBIT_STORE_LIBRARY = True to load only the functions.
if not globals().get("ORBIT_STORE_LIBRARY"):
    _stored = (getattr(inputs, "resources", None) or [None])[0]
    _request = read_request(inputs.list[0], ["Satellites"])
    _result = orbit_store(_request["Satellites"], json.loads(inputs.string), read_store(_stored),
                          datetime.now(timezone.utc))
    with open(STORE_NAME, "w", newline="", encoding="utf-8") as _f:
        _result["Store"].to_csv(_f, index=False)
    outputs.resource = STORE_NAME
    outputs.tables = [_result["Selected"].astype(str)]
    outputs.table = _result["Selected"].astype(str)
    outputs.string = json.dumps(_result["Summary"], indent=2, default=str)
    for _line in problems(_result["Summary"]):
        print(_line)
    print("Orbit store: %d requests, %d rows for this run, %d stored"
          % (_result["Summary"]["Requests"], _result["Summary"]["Selected Rows"], _result["Summary"]["Store Rows"]))
