#!/usr/bin/env python3
"""Reconcile job-posting compensation against the curated comp-bands table.

WHY
---
jobs_agg.json is not a trustworthy comp source:
  * Workday postings carry no salary fields at all.
  * Many Greenhouse/Ashby boards omit the band from the API payload.
  * When a band exists, `salary_display` is the band MIDPOINT, not the posted
    range (Oklo: $115K-$190K rendered as "$152K").
  * Some bands only appear on the live posting page, not in the API
    (Snowflake: $160K-$230K absent from the Ashby description).

This script joins each job to job-scraping-app/config/comp_bands.yaml and emits
scripts/comp_report.md: coverage stats, the company band reference table, every
table-backed job whose comp is missing or collapsed to a single point, and a
curation backlog of companies with missing comp and no table entry.

LEVELS.FYI
----------
`--levels-fyi` probes the public endpoints once and reports what happened. As of
2026-12-05 levels.fyi is behind AWS WAF: /js/salaryData.json returns 403,
/api/salaries is gone (404), company pages and /t/* return 202/405 human-verification
challenges. The curated table is therefore the
fallback of record. The mode never overwrites the curated file; if an endpoint
ever becomes usable it prints a YAML snippet to stdout instead.

USAGE
-----
    venv/bin/python scripts/comp_reconcile.py
    venv/bin/python scripts/comp_reconcile.py --max-per-company 10
    venv/bin/python scripts/comp_reconcile.py --levels-fyi
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_JOBS = REPO / "job-scraping-app/data/jobs_agg.json"
DEFAULT_TABLE = REPO / "job-scraping-app/config/comp_bands.yaml"
DEFAULT_OUT = REPO / "scripts/comp_report.md"

LEVELS_FYI_ENDPOINTS = (
    "https://www.levels.fyi/js/salaryData.json",
    "https://www.levels.fyi/api/salaries",
    "https://www.levels.fyi/companies/anthropic/salaries/software-engineer",
    "https://www.levels.fyi/t/software-engineer",
)
BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
WAF_MARKERS = ("awswaf", "gokuprops", "checking your browser", "captcha")


# --------------------------------------------------------------------------- #
# loading
# --------------------------------------------------------------------------- #
def load_jobs(path: Path) -> tuple[list[dict], str | None]:
    data = json.loads(path.read_text())
    if isinstance(data, dict):
        return data.get("jobs", []), data.get("generated_at")
    return data, None


def load_table(path: Path) -> dict:
    import yaml  # PyYAML is in the venv

    return yaml.safe_load(path.read_text()) or {}


def build_index(table: dict) -> tuple[dict[str, dict], dict[str, dict]]:
    """Return (by_name, by_alias) lower-cased lookup maps."""
    by_name: dict[str, dict] = {}
    by_alias: dict[str, dict] = {}
    for entry in table.get("companies", []):
        name = str(entry.get("company", "")).strip()
        if not name:
            continue
        by_name[name.lower()] = entry
        for alias in entry.get("aliases", []) or []:
            by_alias[str(alias).strip().lower()] = entry
    return by_name, by_alias


# --------------------------------------------------------------------------- #
# classification
# --------------------------------------------------------------------------- #
def parse_money(text) -> float | None:
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    s = str(text).replace(",", "").strip()
    m = re.search(r"\$?\s*([0-9]+(?:\.[0-9]+)?)\s*([kKmM]?)", s)
    if not m:
        return None
    value = float(m.group(1))
    unit = m.group(2).lower()
    if unit == "k":
        value *= 1_000
    elif unit == "m":
        value *= 1_000_000
    return value


def classify(job: dict) -> str:
    """missing | single_point | midpoint_display | posted_range | unparsable."""
    lo = parse_money(job.get("salary_min"))
    hi = parse_money(job.get("salary_max"))
    if lo is None or hi is None or lo <= 0 or hi <= 0:
        return "missing"
    if lo == hi:
        return "single_point"
    disp = parse_money(job.get("salary_display"))
    if disp is None:
        return "unparsable"
    midpoint = (lo + hi) / 2
    tolerance = max(2_000.0, (hi - lo) * 0.02)
    if abs(disp - midpoint) <= tolerance:
        return "midpoint_display"
    return "posted_range"


STATUS_LABEL = {
    "missing": "no comp in feed",
    "single_point": "single point (min==max)",
    "midpoint_display": "display = midpoint",
    "posted_range": "posted range",
    "unparsable": "display unparsable",
}


# --------------------------------------------------------------------------- #
# formatting
# --------------------------------------------------------------------------- #
def fmt_money(value) -> str:
    if value is None:
        return "—"
    value = float(value)
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M".replace(".00M", "M")
    thousands = value / 1_000
    if abs(thousands - round(thousands)) < 0.05:
        return f"${thousands:,.0f}K"
    return f"${thousands:,.1f}K"


def fmt_band(band: dict) -> str:
    lo = band.get("base_min")
    hi = band.get("base_max")
    prefix = "CA$" if str(band.get("currency", "USD")).upper() == "CAD" else "$"
    if lo is None and hi is None:
        return "—"
    if lo == hi or hi is None:
        return f"{prefix}{fmt_money(lo).lstrip('$')}"
    if lo is None:
        return f"{prefix}{fmt_money(hi).lstrip('$')}"
    return f"{prefix}{fmt_money(lo).lstrip('$')}–{prefix}{fmt_money(hi).lstrip('$')}"


def fmt_range(job: dict) -> str:
    lo = parse_money(job.get("salary_min"))
    hi = parse_money(job.get("salary_max"))
    if lo is None or hi is None:
        return "—"
    if lo == hi:
        return fmt_money(lo)
    return f"{fmt_money(lo)}–{fmt_money(hi)}"


def fmt_locations(band: dict) -> str:
    locs = [str(x) for x in (band.get("locations") or []) if str(x).strip()]
    return ", ".join(locs) if locs else "any / not stated"


def esc(text) -> str:
    if text is None:
        return ""
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


# --------------------------------------------------------------------------- #
# band lookup
# --------------------------------------------------------------------------- #
def lookup_entry(company: str, by_name: dict, by_alias: dict) -> dict | None:
    key = (company or "").strip().lower()
    return by_name.get(key) or by_alias.get(key)


def _location_matches(token: str, location: str) -> bool:
    """Match a band location token against a job location string.

    Short tokens (state codes like CA/NY/WA) must match on word boundaries so
    "CA" does not match "Canada" and "WA" does not match "Iowa".
    """
    token = token.strip().lower()
    loc = (location or "").lower()
    if not token:
        return False
    if len(token) <= 3 and token.isalpha():
        return re.search(rf"(?<![a-z]){re.escape(token)}(?![a-z])", loc) is not None
    return token in loc


def matching_bands(entry: dict, location: str) -> list[dict]:
    """Return every band whose location matches, or [] if none do.

    A band with an empty `locations` list applies anywhere. Several bands can
    match one location (Astranis L1/L2, Cohere SWE/FDE): returning all of them
    is deliberate — the caller must not guess the level and show only the first.
    """
    hits = []
    for band in entry.get("bands") or []:
        locs = [str(x) for x in (band.get("locations") or []) if str(x).strip()]
        if not locs:
            hits.append(band)
        elif any(_location_matches(token, location) for token in locs):
            hits.append(band)
    return hits


def match_kind(entry: dict, location: str) -> str:
    """location | any | company-only — how the band was joined to the job."""
    hits = matching_bands(entry, location)
    if not hits:
        return "company-only"
    for band in hits:
        if [str(x) for x in (band.get("locations") or []) if str(x).strip()]:
            return "location"
    return "any"


def entry_band_text(entry: dict, location: str) -> str:
    matched = matching_bands(entry, location)
    if matched:
        cells = []
        for band in matched:
            note = band.get("role_note")
            text = fmt_band(band)
            if note:
                text += f" — {note}"
            cells.append(text)
        return "<br>".join(cells)
    # No location match: show every variant rather than guessing. Use <br> so
    # the value survives inside a Markdown table cell.
    variants = []
    for b in entry.get("bands") or []:
        locs = ", ".join(str(x) for x in (b.get("locations") or [])) or "any"
        variants.append(f"{fmt_band(b)} ({locs})")
    return "<br>".join(variants) if variants else "—"


# --------------------------------------------------------------------------- #
# report
# --------------------------------------------------------------------------- #
def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO))
    except ValueError:
        return str(path)


def build_report(jobs: list[dict], generated_at: str | None, table: dict,
                 table_path: Path, jobs_path: Path, max_per_company: int) -> str:
    by_name, by_alias = build_index(table)
    table_companies = len(by_name)

    counts = {"missing": 0, "single_point": 0, "midpoint_display": 0,
              "posted_range": 0, "unparsable": 0}
    status_by_job: dict[int, str] = {}
    for idx, job in enumerate(jobs):
        status = classify(job)
        status_by_job[idx] = status
        counts[status] += 1

    # table coverage
    backed_jobs = 0
    backed_missing = 0
    missing_by_company: dict[str, list[int]] = {}
    backed_missing_by_company: dict[str, list[int]] = {}
    single_by_company: dict[str, list[int]] = {}

    for idx, job in enumerate(jobs):
        company = job.get("company") or "Unknown"
        status = status_by_job[idx]
        entry = lookup_entry(company, by_name, by_alias)
        if entry:
            backed_jobs += 1
        if status == "missing":
            missing_by_company.setdefault(company, []).append(idx)
            if entry:
                backed_missing += 1
                backed_missing_by_company.setdefault(company, []).append(idx)
        elif status == "single_point":
            single_by_company.setdefault(company, []).append(idx)

    total = len(jobs)
    pct = lambda n: (100.0 * n / total) if total else 0.0
    backed_single = sum(len(v) for c, v in single_by_company.items()
                        if lookup_entry(c, by_name, by_alias))

    lines: list[str] = []
    add = lines.append

    add("# Compensation reconciliation report")
    add("")
    add(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}  ")
    add(f"Job data: `{rel(jobs_path)}`"
        + (f" (feed generated_at {generated_at})" if generated_at else ""))
    add(f"Band table: `{rel(table_path)}` — {table_companies} companies, "
        f"v{table.get('version', '?')}, updated {table.get('updated', '?')}")
    add("")
    add("**levels.fyi status:** blocked (AWS WAF Human Verification). "
        "`/js/salaryData.json` → 403, `/api/salaries` → 404, company pages and "
        "`/t/*` → 202/405 challenges. The curated table is the fallback of record. "
        "Run `--levels-fyi` for a fresh probe.")
    add("")

    # ---- coverage -------------------------------------------------------- #
    add("## 1. Coverage")
    add("")
    add(f"- Jobs in feed: **{total:,}** across "
        f"**{len({j.get('company') for j in jobs}):,}** companies")
    add(f"- Posted range (`min < max`): **{counts['posted_range'] + counts['midpoint_display'] + counts['unparsable']:,}** "
        f"({pct(counts['posted_range'] + counts['midpoint_display'] + counts['unparsable']):.1f}%)")
    add(f"- No comp in feed: **{counts['missing']:,}** ({pct(counts['missing']):.1f}%)")
    add(f"- Single point (`min == max`): **{counts['single_point']:,}** ({pct(counts['single_point']):.1f}%)")
    add(f"- `salary_display` is the band midpoint: **{counts['midpoint_display']:,}** "
        f"of {counts['posted_range'] + counts['midpoint_display'] + counts['unparsable']:,} ranged jobs "
        "(the Oklo lesson: display is lossy, use min/max)")
    add(f"- Jobs at table-backed companies: **{backed_jobs:,}** ({pct(backed_jobs):.1f}%)")
    add(f"- Missing comp at table-backed companies: **{backed_missing:,}** jobs across "
        f"**{len(backed_missing_by_company)}** companies — reconcilable today")
    add(f"- Jobs needing reconciliation at table-backed companies (missing or "
        f"single-point): **{backed_missing + backed_single:,}** "
        f"({backed_missing:,} missing + {backed_single:,} single-point)")
    add("")

    # ---- reference table ------------------------------------------------- #
    add("## 2. Company band reference")
    add("")
    add("| Company | Band | Locations | Equity | Source | Last verified |")
    add("|---|---|---|---|---|---|")
    for entry in table.get("companies", []):
        bands = entry.get("bands") or []
        band_cell = "<br>".join(
            f"{fmt_band(b)}" + (f" — {esc(b.get('role_note'))}" if b.get("role_note") else "")
            for b in bands
        ) or "—"
        loc_cell = "<br>".join(fmt_locations(b) for b in bands) or "—"
        equity = "; ".join(
            sorted({str(b.get("equity_note")) for b in bands if b.get("equity_note")})
        ) or "—"
        source = esc(entry.get("source", "—"))
        if entry.get("basis") == "observed_envelope":
            source += " (observed envelope)"
        add(f"| {esc(entry.get('company'))} | {band_cell} | {loc_cell} | "
            f"{esc(equity)} | {source} | {entry.get('last_verified', '—')} |")
    add("")
    add("_Five flat figures logged during 2026-11 applications (Thinking Machines, "
        "Modal, Sierra, Notion, SambaNova) were `salary_display` midpoints, not "
        "bands; they were re-read from the ATS range and are stored as ranges. See "
        "`docs/scraping/COMP.md` §3._")
    add("")

    # ---- reconciliation detail ------------------------------------------- #
    add("## 3. Jobs needing reconciliation (table-backed)")
    add("")
    add("Rows are jobs with no comp or a single-point band (`min == max`), at "
        "companies the table covers. Per-company headings give the full count; "
        "the table shows up to `--max-per-company` rows. `table_backed: true` means "
        "a curated band exists for the company; it does not mean the band matches "
        "this exact level/team. `match` says how the band joined to the job "
        "(`location`, `any` for an unscoped band, or `company-only`). Missing-comp "
        "jobs at companies with **no** table entry are summarized in §4 instead (a "
        "per-job row would have no band to show).")
    add("")

    detail_companies = sorted(
        set(backed_missing_by_company) | {c for c in single_by_company if lookup_entry(c, by_name, by_alias)},
        key=lambda c: (-len(backed_missing_by_company.get(c, [])) - len(single_by_company.get(c, [])), c.lower()),
    )
    if not detail_companies:
        add("_No table-backed jobs need reconciliation._")
        add("")
    for company in detail_companies:
        entry = lookup_entry(company, by_name, by_alias)
        idxs = sorted(set(backed_missing_by_company.get(company, [])) |
                      set(single_by_company.get(company, [])),
                      key=lambda i: -(jobs[i].get("score") or 0))
        shown = idxs[:max_per_company]
        add(f"### {company} — {len(idxs)} job(s)  ")
        add(f"Table band: {entry_band_text(entry, jobs[shown[0]].get('location', '') if shown else '')}  ")
        add(f"Source: {esc(entry.get('source'))} · verified {entry.get('last_verified', '—')}")
        add("")
        add("| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |")
        add("|---|---|---|---|---|---|---|---|---|")
        for i in shown:
            job = jobs[i]
            band_text = entry_band_text(entry, job.get("location", ""))
            add(f"| `{esc(job.get('id'))}` | {esc(company)} | {esc(job.get('title'))} | "
                f"{esc(job.get('location'))} | {esc(job.get('salary_display') or 'N/A')} | "
                f"{fmt_range(job)} | {esc(band_text)} | true | "
                f"{match_kind(entry, job.get('location', ''))} |")
        if len(idxs) > len(shown):
            add(f"| _… {len(idxs) - len(shown)} more_ | | | | | | | | |")
        add("")

    # ---- curation backlog ------------------------------------------------ #
    add("## 4. Curation backlog (missing comp, no table entry)")
    add("")
    add("Companies with the most missing-comp jobs that are NOT in `comp_bands.yaml`. "
        "Add a verified band here when a posting page is checked.")
    add("")
    backlog = []
    for company, idxs in missing_by_company.items():
        if lookup_entry(company, by_name, by_alias):
            continue
        backlog.append((len(idxs), company, idxs))
    backlog.sort(key=lambda x: (-x[0], x[1].lower()))
    add("| Company | Missing-comp jobs | Total jobs | Sample title |")
    add("|---|---|---|---|")
    for count, company, idxs in backlog[:25]:
        total_company = sum(1 for j in jobs if j.get("company") == company)
        sample = jobs[max(idxs, key=lambda i: jobs[i].get("score") or 0)]
        add(f"| {esc(company)} | {count} | {total_company} | {esc(sample.get('title'))} |")
    if len(backlog) > 25:
        add(f"| _… {len(backlog) - 25} more companies_ | | | |")
    add("")

    # ---- midpoint examples ----------------------------------------------- #
    add("## 5. Midpoint-display examples (why `salary_display` is not a range)")
    add("")
    add("| Company | Title | Posted min–max | Display |")
    add("|---|---|---|---|")
    mids = [i for i, s in status_by_job.items() if s == "midpoint_display"]
    mids.sort(key=lambda i: -(jobs[i].get("score") or 0))
    for i in mids[:10]:
        job = jobs[i]
        add(f"| {esc(job.get('company'))} | {esc(job.get('title'))} | "
            f"{fmt_range(job)} | {esc(job.get('salary_display'))} |")
    add("")

    add("---")
    add("")
    add("**Rules for readers:** use `salary_min`/`salary_max` from the feed when both "
        "are present; never quote `salary_display` as a posted band. When the feed has "
        "no comp, cite the table band as a reference, not as the posting's offer. "
        "Re-verify any band on the live posting page before a negotiation.")
    add("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# levels.fyi probe
# --------------------------------------------------------------------------- #
def _fetch(url: str, ua: str | None) -> tuple[int | None, bytes, str | None]:
    headers = {"Accept": "application/json,text/html;q=0.9,*/*;q=0.8"}
    if ua:
        headers["User-Agent"] = ua
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.read(), None
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read()
        except Exception:
            body = b""
        return exc.code, body, f"HTTP {exc.code} {exc.reason}"
    except Exception as exc:  # noqa: BLE001 - probe reports everything
        return None, b"", f"{type(exc).__name__}: {exc}"


def probe_levels_fyi() -> int:
    print("levels.fyi probe — plain HTTP, then one browser-like User-Agent\n")
    usable: list[tuple[str, bytes]] = []
    for url in LEVELS_FYI_ENDPOINTS:
        for label, ua in (("plain", None), ("browser-UA", BROWSER_UA)):
            status, body, err = _fetch(url, ua)
            text = body[:400].decode("utf-8", "ignore").lower()
            waf = any(marker in text for marker in WAF_MARKERS)
            print(f"  {url} [{label}] -> {status or 'ERR'} "
                  f"({len(body)} bytes){' WAF challenge' if waf else ''}"
                  + (f" — {err}" if err else ""))
            if status == 200 and not waf and body:
                usable.append((url, body))

    if not usable:
        print("\nRESULT: levels.fyi is NOT usable from a script "
              "(403/404/202/405 AWS WAF human-verification).")
        print("The curated fallback table is authoritative: "
              "job-scraping-app/config/comp_bands.yaml")
        print("Add verified bands there with source: \"live posting page\".")
        return 2

    # Best-effort parse of the historical salaryData.json shape. If the schema
    # differs, say so instead of guessing.
    url, body = usable[0]
    try:
        data = json.loads(body)
    except Exception:
        print(f"\nRESULT: {url} returned 200 but not JSON; cannot parse. Fallback stays authoritative.")
        return 2
    records = data if isinstance(data, list) else data.get("data") or data.get("salaries") or []
    if not isinstance(records, list) or not records:
        print(f"\nRESULT: {url} returned JSON but no recognizable salary records. Fallback stays authoritative.")
        return 2

    def pick(rec: dict, *keys):
        for key in keys:
            if key in rec and rec[key] not in (None, ""):
                return rec[key]
        return None

    by_company: dict[str, list[float]] = {}
    for rec in records:
        if not isinstance(rec, dict):
            continue
        company = pick(rec, "company", "companyName", "employer")
        title = str(pick(rec, "title", "jobTitle", "role") or "")
        base = parse_money(pick(rec, "baseSalary", "base", "base_salary"))
        if not company or base is None:
            continue
        if "software engineer" not in title.lower() and "swe" not in title.lower():
            continue
        by_company.setdefault(str(company), []).append(base)

    if not by_company:
        print("\nRESULT: records parsed but no SWE base salaries found. Fallback stays authoritative.")
        return 2

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    print(f"\nRESULT: usable ({len(records)} records). Top companies by record count:\n")
    print("companies:")
    for company, values in sorted(by_company.items(), key=lambda kv: -len(kv[1]))[:20]:
        lo, hi = min(values), max(values)
        median = statistics.median(values)
        print(f"  - company: {company!r}")
        print(f"    source: levels.fyi scrape")
        print(f"    source_ref: \"{url} — {len(values)} SWE base records; median {fmt_money(median)}\"")
        print(f"    last_verified: {today}")
        print("    bands:")
        print(f"      - base_min: {int(lo)}")
        print(f"        base_max: {int(hi)}")
        print("        locations: []")
        print("        role_note: \"SWE, all levels in public records\"")
        print("        equity_note: \"not captured\"")
    print("\nCopy verified entries into comp_bands.yaml; this mode never overwrites it.")
    return 0


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", type=Path, default=DEFAULT_JOBS)
    parser.add_argument("--table", type=Path, default=DEFAULT_TABLE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--max-per-company", type=int, default=6,
                        help="detail rows per company in the report (default 6)")
    parser.add_argument("--levels-fyi", action="store_true",
                        help="probe levels.fyi and print a YAML snippet if usable")
    args = parser.parse_args(argv)

    if args.levels_fyi:
        return probe_levels_fyi()

    if not args.jobs.exists():
        print(f"error: jobs file not found: {args.jobs}", file=sys.stderr)
        return 1
    if not args.table.exists():
        print(f"error: band table not found: {args.table}", file=sys.stderr)
        return 1

    jobs, generated_at = load_jobs(args.jobs)
    table = load_table(args.table)
    report = build_report(jobs, generated_at, table, args.table, args.jobs,
                          max(1, args.max_per_company))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report)
    try:
        shown_out = args.out.resolve().relative_to(REPO)
    except ValueError:
        shown_out = args.out
    print(f"wrote {shown_out} "
          f"({len(jobs):,} jobs, {len(table.get('companies', []))} table companies)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
