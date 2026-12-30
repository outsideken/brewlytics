"""Temporal Range: a word, a date, a span or a duration -> "start|end" in UTC.

What it does
------------
Many models need to know what period to work on. This one lets a user say it
simply, such as ``tomorrow`` or ``2027-01-02``, and writes it out as an exact
start and end time that the rest of a model can read. One text field takes the
place of a list of choices and a separate field for custom dates.

Paste into a brewlytics Python Script functional, or load it by URL.

Source
------
https://raw.githubusercontent.com/outsideken/brewlytics/refs/heads/main/python-models/Temporal%20Range/temporal_range.py

Inputs
------
inputs.string : str, optional
    One of:

    - ``yesterday``, ``today`` or ``tomorrow``: that UTC day.
    - A date, ``2027-01-02``: that UTC day.
    - A span of days, ``2027-01-02 to 2027-01-04``: the start of the first to
      the end of the last. Either end may also be one of the words.
    - A full range, ``start|end``, each time with a "Z" or an offset.
    - A duration from now: ``PT6H`` (hours), ``PT30M`` (minutes) or ``P3D``
      (days). With a minus sign, ``-PT30M``, it is that long up to now.
    - Blank: the output is blank too, so the model that follows uses its own
      default.

    Capitals and spaces around the text do not matter.

Outputs
-------
outputs.string : str
    ``YYYY-MM-DDTHH:MM:SSZ|YYYY-MM-DDTHH:MM:SSZ``, or ``""`` for a blank input.

Raises
------
ValueError
    For text that is none of the above, a date that does not exist, a range
    that ends before it starts, or a duration of no time. Nothing is guessed.

Notes
-----
Days are UTC days, from 00:00:00 to 23:59:59. A duration is ISO 8601 with one
number and one unit: days, hours or minutes. Other combinations are left to
``start|end``.

No limit is put on the length of a range; a model that needs one applies its
own.
"""
from brewlytics import *

import re
from datetime import date, datetime, timedelta, timezone

ISO8601 = "%Y-%m-%dT%H:%M:%SZ"
WORDS = {"yesterday": -1, "today": 0, "tomorrow": 1}
# The ISO 8601 durations taken, in lower case: days, hours or minutes.
DURATION = re.compile(r"(-?)p(?:(\d+)d|t(\d+)h|t(\d+)m)")
ACCEPTED = ('yesterday, today, tomorrow, a date (2027-01-02), a span of days (2027-01-02 to 2027-01-04), '
            '"start|end" (2027-01-02T06:00:00Z|2027-01-02T18:00:00Z), or a duration from now (PT6H, PT30M or P3D; '
            'with a minus sign, the time up to now)')


def refuse(text: str) -> ValueError:
    return ValueError("%r is not a temporal range. Give %s; or leave it blank." % (text, ACCEPTED))


def parse_day(text: str, today: date) -> date:
    """A word or a YYYY-MM-DD date -> that day."""
    word = text.strip()
    if word in WORDS:
        return today + timedelta(days=WORDS[word])
    try:
        return datetime.strptime(word, "%Y-%m-%d").date()
    except ValueError:
        raise refuse(text) from None


def parse_time(text: str) -> datetime:
    """A time with a "Z" or an offset -> a UTC datetime."""
    try:
        when = datetime.fromisoformat(text.strip().upper().replace("Z", "+00:00"))
    except ValueError:
        raise refuse(text) from None
    if when.tzinfo is None:
        raise refuse(text)
    return when.astimezone(timezone.utc)


def day_start(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc)


def day_end(day: date) -> datetime:
    return day_start(day).replace(hour=23, minute=59, second=59)


def parse_duration(text: str) -> timedelta:
    """"pt6h", "pt30m" or "p3d", perhaps with a minus sign -> a timedelta."""
    match = DURATION.fullmatch(text)
    if not match:
        raise refuse(text)
    sign, days, hours, minutes = match.groups()
    try:
        length = timedelta(days=int(days or 0), hours=int(hours or 0), minutes=int(minutes or 0))
    except OverflowError:
        raise refuse(text) from None
    if not length:
        raise ValueError("A duration of no time is not a temporal range: %r" % text)
    return -length if sign else length


def from_now(now: datetime, length: timedelta) -> tuple:
    """(start, end) of a length counted from now; a negative length ends now."""
    try:
        other = now + length
    except OverflowError:
        raise ValueError("The duration runs past the calendar: %s" % length) from None
    return min(now, other), max(now, other)


def bounds(text: str, now: datetime) -> tuple:
    """Lower-case, non-blank text and the time in UTC -> (start, end)."""
    today = now.date()
    if text.startswith(("p", "-p")):
        return from_now(now, parse_duration(text))
    if "|" in text:
        parts = text.split("|")
        if len(parts) != 2:
            raise refuse(text)
        return parse_time(parts[0]), parse_time(parts[1])
    days = text.split(" to ")
    if len(days) > 2:
        raise refuse(text)
    return day_start(parse_day(days[0], today)), day_end(parse_day(days[-1], today))


def temporal_range(text, now: datetime) -> str:
    """The input text -> "start|end", or "" for a blank input."""
    words = " ".join(str(text or "").lower().split())
    if not words:
        return ""
    start, end = bounds(words, now.astimezone(timezone.utc).replace(microsecond=0))
    if end <= start:
        raise ValueError("The temporal range ends before it starts: %r" % text)
    return "%s|%s" % (start.strftime(ISO8601), end.strftime(ISO8601))


################################################################################
## MAIN
################################################################################

_text = getattr(inputs, "string", None)
outputs.string = temporal_range(_text, datetime.now(timezone.utc))

print(f"Inputs.String: {_text!r}")
print(f"Temporal Range: {outputs.string or '(blank: no range set)'}")
