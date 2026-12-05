"""Read-model parity for scrape date/url/salary fields (web jobs payload + JS parsers)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "job-scraping-app"))
sys.path.insert(0, str(ROOT))

from web.server.routes.jobs import JOB_LIST_FIELDS, _optional_bool  # noqa: E402

DASH_JS = ROOT / "web" / "static" / "js" / "pages" / "dashboard.js"
ANALYTICS_JS = ROOT / "web" / "static" / "js" / "pages" / "analytics.js"


def test_jobs_payload_exposes_iso_url_and_single_salary_fields():
    assert "date_posted" in JOB_LIST_FIELDS
    assert "date_posted_iso" in JOB_LIST_FIELDS
    assert "url" in JOB_LIST_FIELDS
    assert "salary_min" in JOB_LIST_FIELDS
    assert "salary_max" in JOB_LIST_FIELDS
    assert "salary_display" in JOB_LIST_FIELDS
    assert "salary_range" not in JOB_LIST_FIELDS
    assert "source_active" in JOB_LIST_FIELDS
    assert "source_checked_at" in JOB_LIST_FIELDS
    assert _optional_bool(False) is False
    assert _optional_bool(True) is True
    assert _optional_bool(None) is None


def test_dashboard_js_does_not_coerces_null_posted_via_date_constructor():
    src = DASH_JS.read_text(encoding="utf-8")
    assert "new Date(j.date_posted)" not in src
    assert "fmtPosted" in src
    assert "UNKNOWN_POSTED" in src
    assert "isSourceClosed" in src
    assert "CLOSED_LISTING" in src
    assert "salary_min" in src
    assert "salary_max" in src
    assert "payMidpoint" in src


def test_analytics_parse_date_accepts_iso_and_legacy_rejects_unknown():
    src = ANALYTICS_JS.read_text(encoding="utf-8")
    match = re.search(r"const m = (/[^/]+/[i]*).exec", src)
    assert match, "parseDate regex not found"
    pattern = match.group(1)
    body, flags_s = pattern.rsplit("/", 1)
    body = body[1:]
    flags = re.I if "i" in flags_s else 0
    rx = re.compile(body, flags)
    assert rx.match("2026-01-15T20:00:00+00:00")
    assert rx.match("2026-01-15 03:00 PM")
    assert rx.match("2026-04-01")
    assert rx.match("") is None
    assert rx.match("not-a-date") is None
    assert rx.match("null") is None


def test_dashboard_js_posted_parse_null_iso_legacy():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available for dashboard.js parse check")
    src = DASH_JS.read_text(encoding="utf-8")
    start = src.index("const UNKNOWN_POSTED")
    end = src.index("const SCORE_FLOOR")
    harness = src[start:end] + """
const out = {
  none: parsePostedValue(null),
  empty: parsePostedValue(''),
  bad: parsePostedValue('not-a-date'),
  iso: postedRaw({date_posted_iso: '2026-01-15T20:00:00+00:00', date_posted: '2026-01-15 03:00 PM'}),
  legacy: postedRaw({date_posted: '2026-01-15 03:00 PM'}),
  unknownLabel: fmtPosted({date_posted: null, date_posted_iso: null}),
  isoMs: postedDate({date_posted_iso: '2026-01-15T20:00:00+00:00'})?.getTime() ?? null,
  legacyDay: postedDate({date_posted: '2026-01-15 03:00 PM'})?.getDate() ?? null,
};
if (out.none !== null || out.empty !== null || out.bad !== null) process.exit(2);
if (out.iso !== '2026-01-15T20:00:00+00:00') process.exit(3);
if (out.legacy !== '2026-01-15 03:00 PM') process.exit(4);
if (out.unknownLabel !== 'unknown') process.exit(5);
if (out.isoMs === null || new Date(out.isoMs).getUTCFullYear() === 1970 && out.isoMs === 0) process.exit(6);
if (out.legacyDay !== 15) process.exit(7);
if (isSourceClosed({source_active: false}) !== true) process.exit(8);
if (isSourceClosed({source_active: true}) !== false) process.exit(9);
if (isSourceClosed({source_active: null}) !== false) process.exit(10);
if (isSourceClosed({}) !== false) process.exit(11);
const unk = {}, early = {date_posted_iso: '2026-01-01T00:00:00Z'}, late = {date_posted_iso: '2026-02-01T00:00:00Z'};
const lastAsc = [late, unk, early].sort((a, b) => comparePosted(a, b, 1)).pop();
const lastDesc = [early, unk, late].sort((a, b) => comparePosted(a, b, -1)).pop();
if (lastAsc !== unk || lastDesc !== unk) process.exit(12);
console.log(JSON.stringify(out));
"""
    result = subprocess.run(
        [node, "-e", harness],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr or result.stdout
    payload = json.loads(result.stdout)
    assert payload["unknownLabel"] == "unknown"
    assert payload["isoMs"] != 0
