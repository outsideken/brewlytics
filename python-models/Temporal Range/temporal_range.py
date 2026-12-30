"""Temporal Range: a word, a date or a span of dates -> "start|end" in UTC.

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
    For text that is none of the above, a date that does not exist, or a range
    that ends before it starts. Nothing is guessed.

Notes
-----
Days are UTC days, from 00:00:00 to 23:59:59. No limit is put on the length of
a range; a model that needs one applies its own.
"""
from brewlytics import *

from datetime import date, datetime, timedelta, timezone

ISO8601 = "%Y-%m-%dT%H:%M:%SZ"
WORDS = {"yesterday": -1, "today": 0, "tomorrow": 1}
ACCEPTED = ('yesterday, today, tomorrow, a date (2027-01-02), a span of days (2027-01-02 to 2027-01-04), '
            'or "start|end" (2027-01-02T06:00:00Z|2027-01-02T18:00:00Z)')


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


def bounds(text: str, today: date) -> tuple:
    """Lower-case, non-blank text -> (start, end)."""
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
    start, end = bounds(words, now.astimezone(timezone.utc).date())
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
