"""Rockwell sky plot: the engine's Windows and Tracks tables as one HTML page.

Paste into a brew Python Script after the engine. Any runtime with pandas.

Inputs
------
inputs.tables[0] : pandas.DataFrame   the engine's Windows table
inputs.tables[1] : pandas.DataFrame   the engine's Tracks table
inputs.string : str                   the engine's run summary (outputs.string)
inputs.list[0] : the workflow's request, if the node passes it; not read here (the
                 summary already holds the place and the satellites)

Outputs
-------
outputs.resource : str                the page, one self-contained HTML file
outputs.string : str                  the page's file name, as text (the same as outputs.resource)

The page's "Map View" draws the ground under each satellite on OpenStreetMap
tiles. They are the page's only request to another server, made when "Map View" is
first pressed.

The page's footer names the configuration's "Version" and "Version Date" when
the summary carries them.
"""
from brewlytics import *

import html
import json
import re
from datetime import datetime, timedelta

import pandas as pd


def seconds_from(start: datetime, stamp) -> float:
    """Seconds from start to a UTC time, given as ISO text or as a date."""
    t = pd.Timestamp(stamp)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return (t - pd.Timestamp(start)).total_seconds()


def passes_from_tables(windows: pd.DataFrame, tracks: pd.DataFrame, start: datetime) -> list:
    """One record per window: name, times (seconds from start), peak and track points."""
    typed = windows.assign(**{"NORAD ID": windows["NORAD ID"].astype(int)})     # tables may arrive as text
    ordered = typed.assign(_start=[seconds_from(start, s) for s in typed["Start (UTC)"]]).sort_values(
        ["NORAD ID", "_start"])
    labels = ["%d-%d" % (n, k + 1) for n, k in zip(ordered["NORAD ID"], ordered.groupby("NORAD ID").cumcount())]
    by_window = dict(tuple(tracks.groupby("Window")))
    out = []
    for label, (_, w) in zip(labels, ordered.iterrows()):
        t = by_window[label]
        ground = ([t["Latitude (Degrees)"], t["Longitude (Degrees)"]] if "Latitude (Degrees)" in t else [])
        out.append({
            "name": str(w["Name"]), "norad": int(w["NORAD ID"]),
            "start": seconds_from(start, w["Start (UTC)"]), "end": seconds_from(start, w["End (UTC)"]),
            "peak": float(w["Max Elevation (Degrees)"]),
            "points": [[round(seconds_from(start, s), 1), *map(float, rest)] for s, *rest in
                       zip(t["Time (UTC)"], t["Azimuth (Degrees)"], t["Elevation (Degrees)"], *ground)],
        })
    return sorted(out, key=lambda p: p["start"])


def left_out_notes(entries: list, start: datetime) -> list:
    """The summary's "Left Out" entries: a one-line form, the full sentences and the satellite names."""
    notes = []
    for e in entries:
        lead = "Not shown: %d of %d %s satellites" % (e["Count"], e["Of"], e["Group"])
        why = "below %s km" % e["Min Altitude (km)"] if e["Reason"] == "Below Min Altitude" else e["Reason"]
        short = "%d of %d satellites not shown (%s)" % (e["Count"], e["Of"], why)
        if e["Reason"] == "Below Min Altitude":
            launch = ""
            if "Newest Launch" in e:
                day = datetime.fromisoformat(e["Newest Launch"]["Date"])
                age = (start.date() - day.date()).days
                launch = "%d of them were launched on %d %s, %d days before this run, and may still be climbing." % (
                    e["Newest Launch"]["Count"], day.day, day.strftime("%B %Y"), age)
            text = ("%s, whose mean height (%s to %s km) is below this run's %s km minimum. %s %s They may still pass "
                    "overhead; they are not drawn or counted." % (lead, e["Lowest (km)"], e["Highest (km)"],
                                                                  e["Min Altitude (km)"], launch, e["Why"]))
        else:
            text = "%s, for which no orbit could be predicted (%s)." % (lead, e["Reason"])
        notes.append({"short": short, "more": "Why", "text": " ".join(text.split()), "names": e["Satellites"],
                      "source": e.get("Source")})
    return notes


def configuration_label(details: dict) -> str:
    """The footer's words for the configuration that made the run; "" if it names no version or date."""
    version, date = details.get("Version"), details.get("Version Date")
    if version and date:
        return " · Configuration %s (%s)" % (version, date)
    if version or date:
        return " · Configuration %s" % (version or date)
    return ""


def plain_strip(data: dict, start: datetime) -> str:
    """The number in view over the outlook as a drawing that needs no script; "" with no passes."""
    length = data["length"]
    if not data["passes"] or length <= 0:
        return ""
    steps = sorted([(max(0.0, p["start"]), 1) for p in data["passes"]] +
                   [(min(length, p["end"]), -1) for p in data["passes"]])
    count, shape = 0, []
    for t, change in steps:
        shape.append((t, count))
        count += change
        shape.append((t, count))
    peak = max(1, max(n for _, n in shape))
    def x(t: float) -> float:
        return 20 + 303 * t / length
    def y(n: int) -> float:
        return 66 - 56 * n / peak
    path = "M%.1f,66" % x(0) + "".join("L%.1f,%.1f" % (x(t), y(n)) for t, n in shape) + "L%.1f,66" % x(length)
    long = length > 36 * 3600                          # then fewer labels, each with its date
    hours = "".join('<text x="%.1f" y="84" text-anchor="%s">%s</text>'
                    % (x(h * 3600), "end" if long and x(h * 3600) > 283 else "middle",
                       (start + timedelta(hours=h)).strftime("%m-%d %H:%M" if long else "%H:%M"))
                    for h in range(0, int(length // 3600) + 1, 24 if long else 6))
    return ('<svg id="plain-strip" viewBox="0 0 343 90" role="img" aria-label="Number of satellites in view; '
            'flat stretches on the baseline are gaps"><path d="%s" fill="var(--hi)" fill-opacity=".35" '
            'stroke="var(--hi)"/><text x="14" y="14" text-anchor="end">%d</text>'
            '<text x="14" y="70" text-anchor="end">0</text>%s</svg>' % (path, peak, hours))


def plain_link(source: dict) -> str:
    """A link to a note's source, for http(s) addresses only; "" otherwise."""
    url = str((source or {}).get("URL", ""))
    if not re.match("https?://", url):
        return ""
    return ' <a href="%s">%s</a>' % (html.escape(url), html.escape(str(source.get("Title", url))))


def plain_html(data: dict) -> str:
    """The page's answer without scripts: the passes (UTC) and the notes, as ordinary HTML.

    A phone's mail preview shows an attached page without running it, so everything drawn by
    script is blank there. This block is what that reader sees; the script removes it.
    """
    start = datetime.fromisoformat(data["start"].replace("Z", "+00:00"))
    def when(seconds: float, form: str) -> str:
        return (start + timedelta(seconds=seconds)).strftime(form)
    def end_of(p: dict) -> str:
        """The end's time, with its date only when the pass crosses midnight."""
        other_day = when(p["end"], "%m-%d") != when(p["start"], "%m-%d")
        return when(p["end"], "%m-%d %H:%M" if other_day else "%H:%M")
    rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%.0f°</td></tr>"
                   % (html.escape(p["name"]), when(p["start"], "%m-%d %H:%M"), end_of(p), p["peak"])
                   for p in data["passes"])
    listing = ("<table><thead><tr><th>Satellite</th><th>Start</th><th>End</th><th>Max el.</th></tr></thead>"
               "<tbody>%s</tbody></table>" % rows) if rows else "<p>No individual passes are listed. See the notes.</p>"
    notes = ""
    for n in data["notes"]:
        for part in [n] + n.get("caveats", []):
            notes += "<p><b>%s.</b> %s%s</p>" % (html.escape(part["short"]), html.escape(part["text"]),
                                                 plain_link(part.get("source")))
    return ('<div id="plain"><h1>%s</h1><p class="soft">%.4g hour%s from %s UTC. All times are UTC.</p>'
            "<p><b>For the sky plot, save this file and open it in your browser.</b></p>"
            '%s%s<div class="soft">%s</div><p class="soft">%s</p></div>'
            % (html.escape(data["title"]), data["length"] / 3600, "" if data["length"] == 3600 else "s",
               when(0, "%Y-%m-%d %H:%M"), plain_strip(data, start), listing, notes,
               html.escape(data["source"])))


def sky_plot_html(windows: pd.DataFrame, tracks: pd.DataFrame, summary: dict) -> str:
    start = datetime.fromisoformat(summary["Start (UTC)"].replace("Z", "+00:00"))
    data = {
        "title": "%s over %s" % (", ".join(str(s) for s in summary["Provenance"]["Satellites"]),
                                 summary["Location"]["Name"]),
        "start": summary["Start (UTC)"],
        "zone": summary["Location"].get("Time Zone"),
        "length": seconds_from(start, summary["End (UTC)"]),
        "masks": summary["Mask Angles (Degrees)"],
        "place": [summary["Prediction Point"]["Lat"], summary["Prediction Point"]["Lon"]],
        "passes": passes_from_tables(windows, tracks, start),
        "satellites": summary.get("Satellites", {}),
        "notes": left_out_notes(summary["Left Out"], start) + [
            {"short": n.get("Short", "Note"), "more": "Details", "text": n["Text"], "names": [],
             "source": n.get("Source"),
             "caveats": [{"short": c.get("Short", "Note"), "text": c["Text"], "source": c.get("Source")}
                         for c in n.get("Caveats", [])]} for n in summary["Notes"]],
        "source": "Data: Celestrak orbits fetched %s · Engine: rockwell.py · Plot: sky_plot.py · %s%s"
                  % (summary["ICOD (UTC)"], summary["Prediction Point"]["Note"],
                     configuration_label(summary["Provenance"].get("Configuration Details", {}))),
    }
    parts = {"__PLAIN__": plain_html(data), "__DATA__": json.dumps(data).replace("<", "\\u003c")}
    return re.sub("__PLAIN__|__DATA__", lambda m: parts[m.group()], PAGE)     # one pass: neither can fill the other


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sky plot</title>
<style>
:root { color-scheme:light; --bg:#ffffff; --ink:#1a1a1a; --soft:#666666; --grid:#d9d9d9; --ghost:#bdbdbd; --hi:#08519c; --tip-bg:#ffffff; }
:root[data-theme="dark"] { color-scheme:dark; --bg:#141414; --ink:#f0f0f0; --soft:#a0a0a0; --grid:#3a3a3a; --ghost:#5a5a5a; --hi:#6baed6; --tip-bg:#262624; }
#theme { float:right; }
body { margin:0; padding:24px; background:var(--bg); color:var(--ink); font:14px/1.4 system-ui, sans-serif; }
main { max-width:960px; margin:0 auto; }
h1 { font-size:20px; margin:0; } .soft { color:var(--soft); }
.head { display:flex; gap:12px; align-items:center; } .logo { width:44px; height:44px; flex:none; }
.row { display:flex; flex-wrap:wrap; gap:32px; margin-top:16px; align-items:flex-start; }
/* short enough that the date, the plot and the timeline share the first screen */
#sky { width:min(100%, 480px, max(260px, 100vh - 392px)); height:auto; }
/* the notes sit at the foot of the column, level with the "S" under the sky plot */
#side { flex:1; min-width:280px; align-self:stretch; display:flex; flex-direction:column; }
#now-time { margin-top:12px; }
.count-row { display:flex; justify-content:space-between; align-items:center; gap:8px; min-height:30px; }
#map { width:min(100%, 480px, max(260px, 100vh - 392px)); height:auto; border-radius:6px; }
#map[hidden] { display:none; } #map .land { fill:var(--grid); }
/* the tiles are greyed to sit in the page's palette, and turned over for dark mode; the overlays use its colours */
#map image { filter:grayscale(1) contrast(.9) brightness(1.04); }
:root[data-theme="dark"] #map image { filter:grayscale(1) invert(1) contrast(.95) brightness(1.35); }
#map text, #map text.name { fill:var(--ink); stroke:var(--bg); stroke-width:3; paint-order:stroke; }
#clock { font-size:28px; font-variant-numeric:tabular-nums; }
table { border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums; }
th { text-align:left; font-weight:500; color:var(--soft); }
th, td { padding:3px 10px 3px 0; white-space:nowrap; }
#strip { width:100%; height:auto; cursor:pointer; touch-action:none; order:1; flex-basis:100%; }
.controls { display:flex; gap:8px; align-items:center; margin-top:8px; flex-wrap:wrap; }
button { font:inherit; color:var(--ink); background:none; border:1px solid var(--grid); border-radius:4px; padding:4px 12px; cursor:pointer; }
input[type=range] { flex:1; min-width:200px; accent-color:var(--hi); }
svg text { fill:var(--soft); font-size:11px; } svg text.name { fill:var(--ink); }
#sky text.key { font-size:10px; stroke:var(--bg); stroke-width:3; paint-order:stroke; pointer-events:none; }
#sky .band { cursor:pointer; }
#sky .trace { fill:none; stroke:transparent; stroke-width:9; pointer-events:stroke; cursor:pointer; }
#notes { margin-top:auto; padding-top:16px; margin-bottom:10px; font-size:11.5px; line-height:1.3; }
#notes p { margin:4px 0 0; }
.seg { display:inline-flex; } .seg[hidden] { display:none; } .seg button { min-width:60px; border-radius:0; padding:4px 10px; } .seg button + button { margin-left:-1px; }
.seg button:first-child { border-radius:4px 0 0 4px; } .seg button:last-child { border-radius:0 4px 4px 0; }
.seg button[aria-pressed="true"] { background:var(--ink); color:var(--bg); }
#notes button { border:0; padding:0 0 0 6px; color:var(--hi); text-decoration:underline; }
summary { cursor:pointer; } [hidden] { display:none !important; }
/* the same box as the cable map's: it floats above the line that opened it */
#notes { position:relative; }
#tip { position:absolute; right:0; bottom:100%; width:min(340px, 100%); max-height:380px; overflow:auto; z-index:2; text-align:left;
  background:var(--tip-bg); color:var(--ink); border:1px solid var(--grid); border-radius:6px; padding:8px 12px;
  font-size:12px; line-height:1.4; box-shadow:0 2px 8px rgba(0,0,0,0.08); }
#tip b { display:block; font-weight:600; font-size:13px; margin-right:24px; }
#tip div { color:var(--soft); margin-top:6px; }
#tip dl { display:grid; grid-template-columns:auto 1fr; gap:2px 12px; margin:6px 0 0; } #tip dt { color:var(--soft); } #tip dd { margin:0; }
#now button { border:0; padding:0; border-radius:0; text-align:left; } #now button:hover { color:var(--hi); text-decoration:underline; }
#sky .hit, #map .hit { fill:transparent; stroke:none; cursor:pointer; }
#tip .close { position:absolute; top:4px; right:6px; padding:0 4px; color:var(--soft); text-decoration:none; } #notes details { margin-top:4px; } #notes summary { cursor:pointer; }
a { color:var(--hi); }
details { margin-top:24px; } footer { margin-top:24px; font-size:12px; }
#plain th, #plain td { padding-right:8px; }
#plain-strip { display:block; width:100%; max-width:600px; height:auto; margin:8px 0 12px; }
#passes { overflow-x:auto; } #tip { box-sizing:border-box; }
/* on a narrow screen the notes can be below the fold, so the box is pinned to the foot of the screen instead */
@media (max-width:840px) { #tip { position:fixed; left:12px; right:12px; bottom:12px; width:auto; max-height:55vh; }
  #tip.top { top:12px; bottom:auto; } }
/* one column: the timeline sits right under the sky plot, ahead of the tables */
@media (max-width:840px) { .row { row-gap:8px; justify-content:center; } #strip { order:0; } #side { flex-basis:100%; } }
@media (max-width:600px) {
  body { padding:16px; }
  /* the theme button takes its own line, so the title has the full width */
  #theme { float:none; display:block; margin:0 0 8px auto; } .logo { width:32px; height:32px; }
  #passes table { font-size:12px; } #passes th, #passes td { padding-right:6px; }
  /* room for a finger on Why and Details */
  #notes p { margin:0; padding:6px 0; } #notes p button { padding:7px 10px; margin:-7px 0; }
}
</style></head><body><main>
__PLAIN__
<div id="app" hidden>
<button id="theme" type="button"></button>
<div class="head"><svg class="logo" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="24.5" fill="none" stroke="var(--soft)" stroke-width="2"/><g fill="none" stroke="var(--soft)" stroke-opacity=".45" stroke-width="1.6"><circle cx="32" cy="32" r="15.9"/><path d="M7.5 32H56.5M32 7.5V56.5"/></g><g fill="none" stroke="var(--hi)" stroke-opacity=".5" stroke-width="2.4" stroke-linecap="round"><path d="M11.5 41.25Q28.75 21.25 50 18.75"/><path d="M18.75 50Q33.75 37.5 47.5 48.75"/><path d="M15 21.25Q37.5 28.75 51.25 40"/></g><circle cx="17.8" cy="34.6" r="2.2" fill="var(--hi)" fill-opacity="0.35" stroke="var(--bg)" stroke-width="1"/><circle cx="23.7" cy="29.7" r="2.6" fill="var(--hi)" fill-opacity="0.5" stroke="var(--bg)" stroke-width="1"/><circle cx="29.8" cy="25.6" r="3" fill="var(--hi)" fill-opacity="0.7" stroke="var(--bg)" stroke-width="1"/><circle cx="36.0" cy="22.5" r="4" fill="var(--hi)" fill-opacity="1" stroke="var(--bg)" stroke-width="1"/></svg><div><h1 id="title"></h1><div class="soft" id="sub"></div></div></div>
<div id="now-time"><div class="soft"><span id="shows">Sky view shows</span><span id="why"></span></div><div id="clock"></div><div class="count-row"><div class="soft" id="count"></div><span id="view" class="seg" role="group" aria-label="View" hidden><button type="button" aria-pressed="true">Sky View</button><button type="button" aria-pressed="false">Map View</button></span></div></div>
<div class="row">
  <svg id="sky" viewBox="-190 -190 380 380" role="img" aria-label="Sky plot: north up, east right, zenith at centre"></svg>
  <svg id="map" viewBox="-190 -190 380 380" role="img" aria-label="Map: the ground under each satellite, north up" hidden></svg>
  <svg id="strip" viewBox="0 0 975 90" role="img" aria-label="Number of satellites in view over the outlook"></svg>
  <div id="side">
    <table><thead><tr><th>Satellite</th><th>Elevation</th><th>Azimuth</th><th>Leaves in</th></tr></thead><tbody id="now"></tbody></table>
    <div id="notes" class="soft"><div id="tip" role="dialog" aria-label="Note" hidden></div></div>
  </div>
</div>
<div class="controls">
  <button id="play">Play</button><button id="next">Next pass</button><span id="zone" class="seg" role="group" aria-label="Time shown" hidden><button type="button" data-local="0" aria-pressed="true">UTC</button><button type="button" data-local="1" aria-pressed="false">Local</button></span>
  <input id="time" type="range" min="0" step="10" aria-label="Time">
  <label><input id="all" type="checkbox"> Show all passes</label>
</div>
<details id="passes"><summary>All passes (table)</summary>
  <table><thead><tr><th>Satellite</th><th id="h-start">Start (UTC)</th><th id="h-end">End (UTC)</th><th>Min</th><th>Max el.</th></tr></thead><tbody id="list"></tbody></table>
</details>
<footer class="soft" id="source"></footer>
</div>
</main>
<script>
const D = __DATA__, NS = "http://www.w3.org/2000/svg", R = 160, $ = id => document.getElementById(id);
const T0 = Date.parse(D.start);
// time helpers begin
// Times are UTC. A place with a valid IANA "Time Zone" can also be read in its own local time (the button).
const ZONE = (() => { try { return D.zone ? (new Intl.DateTimeFormat("en-US", { timeZone: D.zone }), D.zone) : null; } catch (e) { return null; } })();
const LOCAL = ZONE && new Intl.DateTimeFormat("en-US", { timeZone: ZONE, month: "2-digit", day: "2-digit", hour: "2-digit",
  minute: "2-digit", second: "2-digit", hourCycle: "h23", timeZoneName: "short" });
let local = false;
const lp = s => Object.fromEntries(LOCAL.formatToParts(new Date(T0 + s * 1000)).map(p => [p.type, p.value]));
const stamp = s => local ? (q => `${q.month}-${q.day} ${q.hour}:${q.minute}:${q.second}`)(lp(s))
  : new Date(T0 + s * 1000).toISOString().slice(5, 19).replace("T", " ");
const hhmm = s => local ? (q => `${q.hour}:${q.minute}`)(lp(s)) : new Date(T0 + s * 1000).toISOString().slice(11, 16);
const zname = s => local ? lp(s).timeZoneName : "UTC";
// time helpers end
const xy = (az, el) => { const r = R * (90 - el) / 90, a = az * Math.PI / 180; return [r * Math.sin(a), -r * Math.cos(a)]; };
function el(parent, tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  return parent.appendChild(e);
}
const path = p => "M" + p.points.map(q => xy(q[1], q[2]).map(v => v.toFixed(1)).join(",")).join("L");
function position(p, t) {
  const q = p.points; let i = 1;
  while (i < q.length - 1 && q[i][0] < t) i++;
  const a = q[i - 1], b = q[i], f = Math.min(1, Math.max(0, (t - a[0]) / (b[0] - a[0] || 1)));
  const u = xy(a[1], a[2]), v = xy(b[1], b[2]);
  const x = u[0] + f * (v[0] - u[0]), y = u[1] + f * (v[1] - u[1]);
  return { x, y, el: 90 - 90 * Math.hypot(x, y) / R, az: (Math.atan2(x, -y) * 180 / Math.PI + 360) % 360 };
}
const up = t => D.passes.filter(p => p.start <= t && t <= p.end);

// Follows the system until the button is used; the choice is kept where the browser allows it.
function theme(mode) {
  document.documentElement.dataset.theme = mode;
  $("theme").textContent = mode === "dark" ? "Light mode" : "Dark mode";
}
let saved = null;
try { saved = localStorage.getItem("sky-plot-theme"); } catch (e) {}
theme(saved || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
$("theme").onclick = () => {
  theme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  try { localStorage.setItem("sky-plot-theme", document.documentElement.dataset.theme); } catch (e) {}
};

$("title").textContent = D.title;
$("sub").textContent = "Start " + D.start + " · " + +(D.length / 3600).toFixed(1) + " h · north up, east right · rings every 30°"
  + (D.masks.length ? " · dashed: " + D.masks.join("°, ") + "° mask" : "");
const [before, after] = D.source.split("Celestrak");

// Only web addresses become links; anything else stays plain text.
function link(url, text) {
  if (!/^https?:\\/\\//i.test(url)) return text;
  const a = document.createElement("a");
  a.href = url; a.textContent = text; a.target = "_blank"; a.rel = "noopener noreferrer";
  return a;
}
$("source").append(before, link("https://celestrak.org/NORAD/elements/", "Celestrak"), after);
let timer = null;
// One line per note beside the plot; the full wording opens in a box over the column.
const tip = $("tip");
const add = (parent, tag, text) => { const e = parent.appendChild(document.createElement(tag)); if (text) e.textContent = text; return e; };
let chosen = null;                        // the satellite in the box, so that it follows the clock
const closeTip = () => { tip.hidden = true; chosen = null; unpick(); };
function startTip(title) {
  unpick();
  tip.replaceChildren();
  add(tip, "b", title);
  const close = add(tip, "button", "\u00d7");
  close.type = "button"; close.className = "close"; close.setAttribute("aria-label", "Close"); close.onclick = closeTip;
  tip.hidden = false;
}
const span = s => Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");
function showSatellite(p, t) {
  const o = D.satellites[p.norad] || {}, mine = D.passes.filter(q => q.norad === p.norad);
  const current = mine.find(q => q.start <= t && t <= q.end), next = mine.find(q => q.start > t);
  const rows = [["NORAD ID", p.norad], ["Designator", o["Designator"]], ["Launched", o["Launch Date"]],
    ["Height", o["Mean Altitude (km)"] && "about " + o["Mean Altitude (km)"] + " km"],
    ["Inclination", o["Inclination (Degrees)"] && o["Inclination (Degrees)"] + "°"],
    ["One orbit", o["Period (Minutes)"] && o["Period (Minutes)"] + " min"],
    ["Orbit data", o["TLE Epoch (UTC)"] && o["TLE Epoch (UTC)"].slice(0, 16).replace("T", " ") + " UTC"]];
  if (current) {
    const q = position(current, t);
    rows.push(["Now", "elevation " + q.el.toFixed(0) + "°, azimuth " + q.az.toFixed(0) + "°"],
      ["This pass", hhmm(current.start) + " to " + hhmm(current.end) + " " + zname(current.end) + ", peak " + current.peak.toFixed(0) + "°"],
      ["Leaves in", span(current.end - t)]);
  }
  rows.push(["Next pass", next ? stamp(next.start).slice(0, 11) + " " + zname(next.start) : "none in this run"],
    ["Passes in this run", mine.length]);
  startTip(p.name);
  const list = add(tip, "dl");
  for (const [k, v] of rows) if (v !== undefined && v !== "") { add(list, "dt", k); add(list, "dd", String(v)); }
  add(tip, "div").append(link("https://www.n2yo.com/satellite/?s=" + p.norad, "N2YO page for this satellite"));
}
const pause = () => { if (timer) { clearInterval(timer); timer = null; $("play").textContent = "Play"; } };
// Pause on press: the clock redraws the dots, and a redrawn dot would lose the click.
function pick(element, p) {
  element.addEventListener("pointerdown", pause);
  element.addEventListener("click", e => { e.stopPropagation(); chosen = p; showSatellite(p, +slider.value); });
}
function openTip(n) {
  chosen = null;
  startTip(n.short);
  add(tip, "div", n.text);
  const sourced = s => { if (s) add(tip, "div", "Source: ").append(link(s.URL, s.Title)); };
  sourced(n.source);
  for (const c of n.caveats || []) { add(tip, "b", c.short); add(tip, "div", c.text); sourced(c.source); }
  if (n.names.length) add(tip, "div", n.names.join(", "));
}
for (const n of D.notes) {
  const line = add($("notes"), "p", n.short);
  const more = add(line, "button", n.more);
  more.type = "button";
  more.onclick = e => { e.stopPropagation(); openTip(n); };
}
tip.onclick = e => e.stopPropagation();
document.addEventListener("click", closeTip);
document.addEventListener("keydown", e => { if (e.key === "Escape") closeTip(); });

const sky = $("sky");
// Ground under the mask is shaded only when no pass dips into it: with mixed rules some passes may count there.
const low = D.masks.length ? Math.min(...D.masks) : 0;
if (low > 0 && D.passes.every(p => p.points.every(q => q[2] > low - 0.5))) {
  const ring = r => `M${-r},0a${r},${r} 0 1,0 ${2 * r},0a${r},${r} 0 1,0 ${-2 * r},0Z`;
  // It explains itself: on hover with a mouse, and in the note box on a tap, click or Enter.
  const band = el(sky, "path", { d: ring(R) + ring(R * (90 - low) / 90), "fill-rule": "evenodd", fill: "var(--ghost)",
    "fill-opacity": 0.3, class: "band", tabindex: 0, role: "button", "aria-label": `What the grey ring shows: below ${low}°` });
  el(band, "title", {}, `Below ${low}°: too low to count · click for details`);
  const explain = e => { e.stopPropagation(); openTip({ short: `Grey ring: below ${low}°`, names: [],
    text: `The outer edge is the horizon and the dashed line is ${low}° above it. A satellite between them is up, `
      + "but too low to count, so it is not shown." }); };
  band.addEventListener("click", explain);
  band.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); explain(e); } });
}
for (const e of [0, 30, 60]) el(sky, "circle", { r: R * (90 - e) / 90, fill: "none", stroke: "var(--grid)" });
for (const m of D.masks) el(sky, "circle", { r: R * (90 - m) / 90, fill: "none", stroke: "var(--soft)", "stroke-dasharray": "3 4" });
el(sky, "path", { d: `M-${R},0H${R}M0,-${R}V${R}`, stroke: "var(--grid)", fill: "none" });
for (const [t, x, y] of [["N", 0, -R - 8], ["E", R + 12, 4], ["S", 0, R + 18], ["W", -R - 12, 4]])
  el(sky, "text", { x, y, "text-anchor": "middle" }, t);
// What the centre, the edge and the rings are, written on the plot. The labels lie between the compass lines.
for (const [t, az, e] of [["60°", 135, 66], ["30°", 135, 37], ["horizon", 225, 6]]) {
  const [x, y] = xy(az, e);
  el(sky, "text", { x, y: y + 4, "text-anchor": "middle", class: "key" }, t);
}
el(sky, "circle", { r: 2, fill: "var(--soft)" });
el(sky, "text", { x: 0, y: 14, "text-anchor": "middle", class: "key" }, "overhead");
const ghost = el(sky, "g", {}), live = el(sky, "g", {});
// One pass picked out of "all passes": its track is darkened here and its time is marked on the timeline.
const selected = el(sky, "g", {});
sky.insertBefore(selected, live);
let picked = null, mark = null;
for (const p of D.passes) {
  el(ghost, "path", { d: path(p), fill: "none", stroke: "var(--ghost)", "stroke-width": 0.7 });
  const hit = el(ghost, "path", { d: path(p), class: "trace" });
  el(hit, "title", {}, `${p.name} · click to see when`);
  hit.addEventListener("click", e => { e.stopPropagation(); showPass(p); });
}
function markStrip() {
  if (mark) mark.remove();
  mark = null;
  if (!picked) return;
  const x = SX(picked.start), w = Math.max(3, SX(picked.end) - x), mid = x + w / 2;
  mark = el(strip, "g", {});
  el(mark, "rect", { x, y: 8, width: w, height: 58, fill: "var(--ink)", "fill-opacity": 0.55 });
  el(mark, "path", { d: `M${mid},10l-6,-9h12Z`, fill: "var(--ink)" });
}
function unpick() {
  picked = null;
  selected.replaceChildren();
  markStrip();
  tip.classList.remove("top");
}
function showPass(p) {
  chosen = null;
  startTip(p.name);
  picked = p;
  el(selected, "path", { d: path(p), fill: "none", stroke: "var(--ink)", "stroke-width": 2 });
  markStrip();
  tip.classList.add("top");                   // clear of the timeline on a narrow screen
  add(tip, "div", `${stamp(p.start).slice(0, 11)} to ${hhmm(p.end)} ${zname(p.end)} · peak ${p.peak.toFixed(0)}°`);
  const go = add(add(tip, "div"), "button", "Go to this pass");
  go.type = "button";
  go.onclick = () => { pause(); draw(Math.round(p.points.reduce((a, q) => q[2] > a[2] ? q : a)[0])); };
}

const counts = [];
for (let t = 0; t <= D.length; t += 30) counts.push(up(t).length);
const peak = Math.max(1, ...counts), strip = $("strip"), SY = n => 66 - 56 * n / peak;
// The strip is drawn one unit to the pixel, so its labels are the same size on a phone as on a desk.
let W = 975, ticks, cursor;
const SX = t => 30 + (W - 55) * t / D.length;
function drawTicks() {
  ticks.replaceChildren();
  // over a day or so, fewer labels, each with its date
  const hours = D.length / 3600, long = hours > 36;
  const step = long ? (hours > 48 && W < 600 ? 24 : 12 * (W < 600 || hours > 96 ? 2 : 1)) : W < 600 ? 6 : 3;
  for (let h = 0; h <= hours; h += step) {
    const x = SX(h * 3600), anchor = long && x > W - 60 ? "end" : "middle";
    el(ticks, "text", { x, y: 84, "text-anchor": anchor }, long ? stamp(h * 3600).slice(0, 11) : hhmm(h * 3600));
  }
}
function drawStrip() {
  W = Math.min(975, Math.max(260, document.querySelector("main").clientWidth));
  strip.setAttribute("viewBox", `0 0 ${W} 90`);
  strip.replaceChildren();
  el(strip, "path", { fill: "var(--hi)", "fill-opacity": 0.35, stroke: "var(--hi)",
    d: `M${SX(0)},${SY(0)}` + counts.map((n, i) => `L${SX(i * 30)},${SY(n)}`).join("") + `L${SX(D.length)},${SY(0)}Z` });
  el(strip, "text", { x: 22, y: SY(peak) + 4, "text-anchor": "end" }, peak);
  el(strip, "text", { x: 22, y: SY(0) + 4, "text-anchor": "end" }, 0);
  ticks = el(strip, "g", {});
  drawTicks();
  cursor = el(strip, "line", { y1: 4, y2: 68, stroke: "var(--ink)" });
  mark = null;                              // the strip was cleared, so mark the picked pass again
  markStrip();
}
drawStrip();

function fillList() {
  $("list").replaceChildren();
  for (const p of D.passes) {
    const tr = $("list").appendChild(document.createElement("tr"));
    const from = stamp(p.start), to = stamp(p.end);
    for (const v of [p.name, from, to.slice(0, 5) === from.slice(0, 5) ? to.slice(6) : to,
                     ((p.end - p.start) / 60).toFixed(1), p.peak.toFixed(0) + "°"])
      tr.appendChild(document.createElement("td")).textContent = v;
  }
  $("h-start").textContent = local ? "Start (local)" : "Start (UTC)";
  $("h-end").textContent = local ? "End (local)" : "End (UTC)";
}
fillList();

const slider = $("time"); slider.max = D.length;
// The page opens on the first moment with the most in view, not on the start or "now", and says so while there.
const opening = Math.max(0, counts.indexOf(peak)) * 30, busiest = counts.includes(peak);
function draw(t) {
  slider.value = t;
  $("why").textContent = busiest && t === opening ? " · busiest moment" : "";
  const now = up(t);
  live.replaceChildren(); $("now").replaceChildren();
  for (const p of now) {
    const q = position(p, t), left = p.end - t;
    el(live, "path", { d: path(p), fill: "none", stroke: "var(--hi)", "stroke-width": 1.5, "stroke-opacity": 0.45 });
    const dot = el(live, "circle", { cx: q.x, cy: q.y, r: 5, fill: "var(--hi)", stroke: "var(--bg)", "stroke-width": 2 });
    el(dot, "title", {}, `${p.name} · elevation ${q.el.toFixed(0)}° · azimuth ${q.az.toFixed(0)}°`);
    if (now.length <= 6) el(live, "text", { x: q.x + 8, y: q.y + 4, class: "name" }, p.name);
    const hit = el(live, "circle", { cx: q.x, cy: q.y, r: 12, class: "hit" });
    el(hit, "title", {}, p.name + " · click for details");
    pick(hit, p);
    const tr = $("now").appendChild(document.createElement("tr"));
    for (const v of [p.name, q.el.toFixed(0) + "°", q.az.toFixed(0) + "°",
                     Math.floor(left / 60) + ":" + String(Math.floor(left % 60)).padStart(2, "0")])
      tr.appendChild(document.createElement("td")).textContent = v;
    const name = tr.cells[0];
    name.textContent = "";
    const button = name.appendChild(document.createElement("button"));
    button.type = "button"; button.textContent = p.name; pick(button, p);
  }
  // the box belongs to a satellite in view: follow it, and close when it leaves
  if (chosen) { const p = now.find(q => q.norad === chosen.norad); if (p) showSatellite(chosen = p, t); else closeTip(); }
  $("clock").textContent = stamp(t) + " " + zname(t);
  const next = D.passes.find(p => p.start > t);
  $("count").textContent = now.length ? now.length + " in view"
    : next ? "None in view · next at " + (D.length > 86400 ? stamp(next.start).slice(0, 5) + " " : "") + hhmm(next.start) + " " + zname(next.start) : "None in view";
  cursor.setAttribute("x1", SX(t)); cursor.setAttribute("x2", SX(t));
  if (chart && !map.hidden) drawMap(now, t);
}
// The Map view: where each satellite is over the ground, on OpenStreetMap tiles. Nothing is asked of the
// tile server until Map is first pressed, so a reader who never presses it tells it nothing about the place.
const map = $("map"), RE = 6371, RAD = Math.PI / 180, [LAT, LON] = D.place;
let chart = null;                                   // built on first use
const apart = (la, lo) => 2 * RE * Math.asin(Math.sqrt(Math.sin((la - LAT) * RAD / 2) ** 2
  + Math.cos(LAT * RAD) * Math.cos(la * RAD) * Math.sin((lo - LON) * RAD / 2) ** 2));                  // km
function destination(bearing, km) {
  const p = LAT * RAD, b = bearing * RAD, d = km / RE;
  const q = Math.asin(Math.sin(p) * Math.cos(d) + Math.cos(p) * Math.sin(d) * Math.cos(b));
  return [q / RAD, LON + Math.atan2(Math.sin(b) * Math.sin(d) * Math.cos(p), Math.cos(d) - Math.sin(p) * Math.sin(q)) / RAD];
}
// How near a satellite must pass to reach the mask: drawn only for one mask and satellites at much the same height.
function reach() {
  const heights = [...new Set(D.passes.map(p => p.norad))].map(n => (D.satellites[n] || {})["Period (Minutes)"])
    .filter(Boolean).map(m => Math.cbrt(398600.4418 * (m * 60 / (2 * Math.PI)) ** 2) - 6378.137).sort((a, b) => a - b);
  if (D.masks.length !== 1 || !heights.length || heights[heights.length - 1] > 1.3 * heights[0]) return null;
  const h = heights[Math.floor(heights.length / 2)], e = D.masks[0] * RAD;
  return { km: (Math.acos(RE / (RE + h) * Math.cos(e)) - e) * RE, height: h };
}
function buildMap() {
  const circle = reach();
  const far = Math.max(100, circle ? circle.km : 0, ...D.passes.flatMap(p => p.points.map(q => apart(q[3], q[4]))));
  // The circle is the sky plot's mask ring seen on the ground, so it is drawn the same size and stays put
  // when the view is switched. With no circle, the scale fits the tracks.
  const perUnit = circle ? circle.km / (R * (90 - D.masks[0]) / 90) : far * 1.15 / 190;     // km per drawing unit
  const atZero = 156.54303 * Math.cos(LAT * RAD);                                         // km per tile pixel, zoom 0
  const z = Math.min(9, Math.max(0, Math.round(Math.log2(atZero / (1.1 * perUnit)))));
  const s = atZero / 2 ** z / perUnit, size = 256 * 2 ** z;
  const world = (la, lo) => { const y = Math.max(-85, Math.min(85, la)) * RAD / 2;
    return [size * (lo + 180) / 360, size * (1 - Math.log(Math.tan(Math.PI / 4 + y)) / Math.PI) / 2]; };
  const origin = world(LAT, LON);
  // longitudes are taken within half a turn of the place, so a track can cross the date line
  const at = (la, lo) => { const w = world(la, LON + ((lo - LON + 540) % 360 + 360) % 360 - 180);
    return [(w[0] - origin[0]) * s, (w[1] - origin[1]) * s]; };
  const line = pts => "M" + pts.map(q => at(q[0], q[1]).map(v => v.toFixed(1)).join(",")).join("L");
  el(map, "rect", { x: -190, y: -190, width: 380, height: 380, class: "land" });
  const half = 190 / s, n = 2 ** z;
  for (let x = Math.floor((origin[0] - half) / 256); x <= Math.floor((origin[0] + half) / 256); x++)
    for (let y = Math.max(0, Math.floor((origin[1] - half) / 256)); y <= Math.min(n - 1, Math.floor((origin[1] + half) / 256)); y++) {
      const tile = el(map, "image", { href: `https://tile.openstreetmap.org/${z}/${(x % n + n) % n}/${y}.png`,
        x: (x * 256 - origin[0]) * s, y: (y * 256 - origin[1]) * s, width: 256 * s + 0.3, height: 256 * s + 0.3 });
      tile.addEventListener("error", () => tile.remove());      // leaves plain ground, not a broken picture
    }
  if (circle) {
    const ring = el(map, "path", { d: line(Array.from({ length: 121 }, (_, i) => destination(i * 3, circle.km))) + "Z",
      fill: "var(--hi)", "fill-opacity": 0.07, stroke: "var(--hi)", "stroke-dasharray": "4 4" });
    el(ring, "title", {}, `About ${circle.km.toFixed(0)} km: where a satellite ${circle.height.toFixed(0)} km up rises above ${D.masks[0]}°`);
  }
  const ghosts = el(map, "g", {});
  for (const p of D.passes) el(ghosts, "path", { d: line(p.points.map(q => [q[3], q[4]])), fill: "none", stroke: "var(--soft)", "stroke-width": 0.6 });
  el(map, "circle", { r: 4, fill: "#b30000", stroke: "var(--bg)", "stroke-width": 1.5 });
  const moving = el(map, "g", {});
  const steps = [1, 2, 5].flatMap(k => [1, 10, 100, 1000].map(m => k * m)).sort((a, b) => a - b);
  const length = steps.filter(v => v / perUnit <= 120).pop() || 1, bar = length / perUnit;
  el(map, "path", { d: `M-180,172v6h${bar}v-6`, fill: "none", stroke: "var(--ink)", "stroke-width": 2 });
  el(map, "text", { x: -180 + bar / 2, y: 170, "text-anchor": "middle" }, length + " km");
  const credit = el(map, "a", { href: "https://www.openstreetmap.org/copyright", target: "_blank", rel: "noopener" });
  el(credit, "text", { x: 186, y: 184, "text-anchor": "end" }, "© OpenStreetMap contributors");
  return { at, line, ghosts, moving };
}
function under(p, t) {                              // the latitude and longitude below a satellite
  const q = p.points; let i = 1;
  while (i < q.length - 1 && q[i][0] < t) i++;
  const a = q[i - 1], b = q[i], f = Math.min(1, Math.max(0, (t - a[0]) / (b[0] - a[0] || 1)));
  const turn = ((b[4] - a[4] + 540) % 360) - 180;
  return [a[3] + f * (b[3] - a[3]), a[4] + f * turn];
}
function drawMap(now, t) {
  chart.moving.replaceChildren();
  for (const p of now) {
    const [x, y] = chart.at(...under(p, t));
    el(chart.moving, "path", { d: chart.line(p.points.map(q => [q[3], q[4]])), fill: "none", stroke: "var(--hi)", "stroke-width": 1.5, "stroke-opacity": 0.7 });
    el(chart.moving, "circle", { cx: x, cy: y, r: 5, fill: "var(--hi)", stroke: "var(--bg)", "stroke-width": 2 });
    if (now.length <= 6) el(chart.moving, "text", { x: x + 8, y: y + 4, class: "name" }, p.name);
    const hit = el(chart.moving, "circle", { cx: x, cy: y, r: 12, class: "hit" });
    el(hit, "title", {}, p.name + " · click for details");
    pick(hit, p);
  }
}
const showAll = () => {
  ghost.style.display = $("all").checked ? "" : "none";
  if (!$("all").checked && picked) closeTip();
  if (chart) chart.ghosts.style.display = ghost.style.display;
};
$("all").onchange = showAll; showAll();
slider.oninput = () => draw(+slider.value);
if (D.passes.length && D.passes[0].points[0].length > 4) {
  const view = $("view"), choices = view.querySelectorAll("button"); view.hidden = false;
  choices.forEach((b, i) => b.onclick = () => {
    const wanted = i === 1;
    if (wanted && !chart) { chart = buildMap(); showAll(); }
    sky.style.display = wanted ? "none" : ""; map.toggleAttribute("hidden", !wanted);
    choices.forEach((c, k) => c.setAttribute("aria-pressed", String(k === i)));
    $("shows").textContent = wanted ? "Map view shows" : "Sky view shows";
    draw(+slider.value);
  });
}
$("next").onclick = () => { const t = +slider.value, p = D.passes.find(p => p.start > t + 1); if (p) draw(Math.min(D.length, Math.ceil(p.start / 10) * 10 + 10)); };
const seek = e => { const b = strip.getBoundingClientRect(), x = (e.clientX - b.left) * W / b.width;
  draw(Math.round(Math.min(D.length, Math.max(0, (x - 30) / (W - 55) * D.length)) / 10) * 10); };
window.addEventListener("resize", () => { drawStrip(); draw(+slider.value); });
strip.onpointerdown = e => { strip.setPointerCapture(e.pointerId); seek(e); };
strip.onpointermove = e => { if (e.buttons) seek(e); };
$("play").onclick = () => {
  if (timer) { clearInterval(timer); timer = null; $("play").textContent = "Play"; return; }
  $("play").textContent = "Pause";
  timer = setInterval(() => draw((+slider.value + 10) % D.length), 100);
};
if (ZONE) {
  const zone = $("zone"), choices = zone.querySelectorAll("button"); zone.hidden = false;
  choices[1].title = "Local time at the place (" + ZONE.replace(/_/g, " ") + ")";
  const show = want => {
    local = want; choices.forEach(b => b.setAttribute("aria-pressed", String(!!+b.dataset.local === local)));
    drawTicks(); fillList(); draw(+slider.value);
  };
  choices.forEach(b => b.onclick = () => { if (!!+b.dataset.local !== local) show(!local); });
}
draw(opening);
// last, so that a page whose script did not run, or stopped early, keeps the plain version
$("plain").remove(); $("app").hidden = false;
</script></body></html>
"""


def page_name(summary: dict) -> str:
    """The page's file name: the place and the start date, with characters brew's file handling dislikes replaced."""
    name = "Sky Plot %s %s.html" % (summary["Location"]["Name"], summary["Start (UTC)"][:10])
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


# --------------------------------------------------------------------------
# brew body
# --------------------------------------------------------------------------

# Runs in brew. A local runner sets SKY_PLOT_LIBRARY = True to load only the functions.
if not globals().get("SKY_PLOT_LIBRARY"):
    _summary = json.loads(inputs.string)
    _page = sky_plot_html(inputs.tables[0], inputs.tables[1], _summary)
    _name = page_name(_summary)
    with open(_name, "w", encoding="utf-8") as _f:
        _f.write(_page)
    outputs.resource = _name
    outputs.string = _name
    print("Sky plot: %d passes -> %s" % (len(inputs.tables[0]), _name))
