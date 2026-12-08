"""No personal information in the repository: it is public, and git keeps history forever.

Scans every tracked text file for email addresses and home-folder paths.
Allowed: no-reply addresses (commit attribution) and the reserved example
domains (example.com, .org, .net) used as placeholders. Things a scan cannot
recognise (names, phone numbers, street addresses) are covered by the rule in
AGENTS.md, not by this test.
"""

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
THIS_FILE = "tests/test_no_personal_information.py"  # its examples below are what the scan must catch

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
ALLOWED_EMAIL = re.compile(
    r"(^|[.@])noreply\b|@users\.noreply\.github\.com$|@example\.(com|org|net)$", re.IGNORECASE)
# A home folder starts a path: not preceded by a letter, digit, dot or dash, so
# a URL such as https://host/news/home/123/ is not one.
HOME_PATH = re.compile(r"(?<![\w.-])(?:/Users/[^/\s\"']+/|/home/[^/\s\"']+/|[A-Za-z]:\\Users\\[^\\\s\"']+)",
                       re.IGNORECASE)


def tracked_text_files():
    names = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True,
                           text=True).stdout.split("\0")
    for name in filter(None, names):
        if name == THIS_FILE:
            continue
        path = REPO / name
        if not path.is_file():
            continue
        try:
            yield name, path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # binary


def test_no_email_addresses_or_home_paths_are_committed():
    found, scanned = [], 0
    for name, text in tracked_text_files():
        scanned += 1
        found += ["%s: email %s" % (name, m.group()) for m in EMAIL.finditer(text)
                  if not ALLOWED_EMAIL.search(m.group())]
        found += ["%s: home folder %s" % (name, m.group()) for m in HOME_PATH.finditer(text)]
    assert scanned > 10, "git ls-files found almost nothing to scan"
    assert found == [], "personal information in tracked files (see AGENTS.md):\n" + "\n".join(found)


def test_the_scan_catches_what_it_should():
    assert EMAIL.search("contact someone@gmail.com today")
    assert not ALLOWED_EMAIL.search("someone@gmail.com")
    assert ALLOWED_EMAIL.search("noreply@anthropic.com")
    assert ALLOWED_EMAIL.search("12345+name@users.noreply.github.com")
    assert ALLOWED_EMAIL.search("admin@example.com")
    assert not ALLOWED_EMAIL.search("admin@example.com.evil.net")
    assert HOME_PATH.search("open /Users/someone/Desktop/file")
    assert HOME_PATH.search("file:///Users/someone/file")
    assert HOME_PATH.search('path = "/home/someone/data"')
    assert HOME_PATH.search(r"C:\Users\someone\file")
    assert not HOME_PATH.search("https://www.example.com/news/home/20150924005286/en/")
    assert not EMAIL.search("d3@7.9.0 and @media print")
