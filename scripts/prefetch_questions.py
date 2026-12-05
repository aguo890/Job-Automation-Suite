#!/usr/bin/env python3
"""Prefetch ATS application-form questions for top-ranked jobs.

Reads ``job-scraping-app/data/jobs_agg.json`` (read-only), selects live
(``source_active``) jobs above a score floor, fetches each job's application
question schema from the ATS public API, and writes a compact JSON cache.

Supported ATS:
  * Greenhouse - ``boards-api.greenhouse.io/v1/boards/{board}/jobs/{id}?questions=true``
  * Ashby      - public job-board GraphQL (``jobs.ashbyhq.com/api/non-user-graphql``)
  * Lever      - not supported (no public questions endpoint)

This script never writes ``jobs_agg.json`` or ``tracking.json``. The only file
it writes is ``--out`` (default ``data/question_cache.json``).

Usage:
    python scripts/prefetch_questions.py --top 10
    python scripts/prefetch_questions.py --top 25 --min-score 500 --ats greenhouse
    python scripts/prefetch_questions.py --top 5 --out /tmp/question_cache.json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JOBS_FILE = REPO_ROOT / "job-scraping-app" / "data" / "jobs_agg.json"
DEFAULT_OUT = REPO_ROOT / "data" / "question_cache.json"

SUPPORTED_ATS = ("greenhouse", "ashby")
KNOWN_UNSUPPORTED = ("lever", "workday")

MAX_JOBS = 50
REQUEST_TIMEOUT = 25
DEFAULT_SLEEP = 0.5

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# Public Ashby job-board GraphQL query. `field` is a JSON scalar: requesting
# subfields is a GraphQL validation error, so it must stay bare.
ASHBY_QUERY = """query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) {
  jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, jobPostingId: $jobPostingId) {
    id
    title
    applicationForm {
      sections {
        title
        descriptionHtml
        fieldEntries { isRequired descriptionHtml isHidden field }
      }
    }
  }
}"""

# ---------------------------------------------------------------------------
# Canonical screening facts (source: apply-private/apply/APPLICANT_PROFILE.md)
# ---------------------------------------------------------------------------
# Only these exact facts may produce a suggested answer. Anything else stays
# null so the agent asks the human instead of inventing an answer.
CANONICAL = {
    "work_auth": "Yes",
    "sponsorship": "No",
    "veteran": "I am not a protected veteran",
    "gender": "Male",
    "race": "Asian",
    "hispanic": "No",
    "citizenship": "U.S. citizen",
}

_SPONSOR_RE = re.compile(r"sponsor|immigration|visa|h-?1b|stem opt|\bopt\b|tn visa", re.I)
_WORK_AUTH_RE = re.compile(
    r"(authoriz\w*|eligible|permitted|legally able)\s+to\s+work|right\s+to\s+work", re.I
)
_VETERAN_RE = re.compile(r"\bveteran\b", re.I)
_HISPANIC_RE = re.compile(r"\bhispanic\b|\blatino\b|\blatina\b", re.I)
_GENDER_RE = re.compile(r"\bgender\b|\bsex\b", re.I)
_RACE_RE = re.compile(r"\brace\b|\bracial\b", re.I)
_CITIZEN_RE = re.compile(r"\bcitizen", re.I)

_DISQUALIFY_WORK_AUTH = (
    "not authorized",
    "present employer",
    "require sponsor",
    "requires sponsor",
    "unknown",
)
_DISQUALIFY_CITIZEN = ("not a citizen", "non-citizen", "noncitizen", "not a u.s. citizen")

# Locations that are clearly outside the U.S. Used only to suppress U.S.-specific
# work-auth/sponsorship/citizenship hints on postings that phrase the question
# generically ("...in the country where the job is located?").
_NON_US_LOCATION_RE = re.compile(
    r"\b(?:"
    r"canada|mexico|united kingdom|uk|ireland|germany|france|india|singapore|"
    r"australia|japan|china|saudi arabia|saudi|uae|united arab emirates|israel|"
    r"brazil|netherlands|switzerland|spain|italy|poland|sweden|norway|denmark|"
    r"tokyo|london|berlin|paris|bangalore|bengaluru|toronto|vancouver|"
    r"tel aviv|dubai|riyadh|zurich|amsterdam|dublin|sydney|melbourne|seoul|"
    r"beijing|shanghai|munich|madrid|barcelona|stockholm|hyderabad|pune"
    r")\b",
    re.I,
)

# The canonical facts only describe U.S. authorization/citizenship. Refuse to
# answer when the question names a different country.
_NON_US_COUNTRIES = (
    "canada",
    "mexico",
    "united kingdom",
    # Bare "uk" is matched with padding in _mentions_non_us so "UK-based"
    # (normalized to "uk based") still counts.
    "uk",
    "ireland",
    "germany",
    "france",
    "india",
    "singapore",
    "australia",
    "japan",
    "china",
    "saudi",
    "uae",
    "united arab emirates",
    "israel",
    "brazil",
    "netherlands",
    "switzerland",
)
_US_RE = re.compile(
    r"(?<!\w)(?:united states|u\.s\.a?\.?|usa|america)(?!\w)", re.I
)
# Bare "US" only counts uppercase: lowercase "us" is almost always the pronoun
# ("tell us", "join us"), which used to satisfy the U.S. question-text guard on
# clearly non-U.S. postings. Dotted forms (U.S./U.S.A.) match _US_RE instead.
_US_BARE_RE = re.compile(r"(?<![A-Za-z])US(?![A-Za-z])")


def _mentions_non_us(text: str) -> bool:
    # Normalize separators so hyphenated forms ("UK-based") read as mentions.
    cleaned = re.sub(r"[^a-z0-9]+", " ", _norm(text or ""))
    padded = f" {cleaned} "
    return any(f" {country} " in padded for country in _NON_US_COUNTRIES)


def _mentions_us(text: str) -> bool:
    if not text:
        return False
    return bool(_US_RE.search(text)) or bool(_US_BARE_RE.search(text))


def _job_location_is_us(location: str | None) -> bool | None:
    """True/False when the job location is clearly U.S./non-U.S., else None."""
    if not location:
        return None
    if _mentions_us(location):
        return True
    if _NON_US_LOCATION_RE.search(location):
        return False
    return None


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip().lower()


def _clean_text(value: str | None, limit: int = 400) -> str | None:
    """Strip HTML tags/entities from a description and clamp its length."""
    if not value:
        return None
    text = re.sub(r"<[^>]+>", " ", value)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def classify_question(text: str) -> str | None:
    """Map a question label to a canonical-fact category, or None."""
    t = _norm(text)
    if not t:
        return None
    # Active-clearance status is not a canonical yes/no fact (Aaron is
    # clearance-eligible, not cleared), so never auto-answer it.
    if "clearance" in t:
        return None
    if "sexual orientation" in t:
        return None
    if _mentions_non_us(t) and (
        _WORK_AUTH_RE.search(t) or _SPONSOR_RE.search(t) or _CITIZEN_RE.search(t)
    ):
        return None
    # Work-auth first: "authorized to work without sponsorship?" is work auth.
    if _WORK_AUTH_RE.search(t):
        return "work_auth"
    if _SPONSOR_RE.search(t):
        return "sponsorship"
    if _VETERAN_RE.search(t):
        return "veteran"
    if _HISPANIC_RE.search(t):
        return "hispanic"
    if _GENDER_RE.search(t):
        return "gender"
    if _RACE_RE.search(t):
        return "race"
    if _CITIZEN_RE.search(t):
        # Only answer when the question is about U.S. citizenship.
        if _mentions_us(t) or t in ("citizenship", "citizenship status"):
            return "citizenship"
        return None
    return None


def _pick(category: str, options: list[str]) -> str | None:
    """Choose the option label that matches the canonical fact, else None."""
    if not options:
        return None
    normed = [(_norm(o), o) for o in options if o]

    def exact(target: str) -> str | None:
        for n, raw in normed:
            if n == target:
                return raw
        return None

    def first_contains(*needles: str, exclude: Iterable[str] = ()) -> str | None:
        excl = tuple(exclude)
        for n, raw in normed:
            if any(x in n for x in needles) and not any(x in n for x in excl):
                return raw
        return None

    if category == "sponsorship":
        return (
            exact("no")
            or first_contains("do not", "will not require", "no sponsorship", "not require")
            or first_contains("no -")
        )

    if category == "work_auth":
        return (
            exact("yes")
            or first_contains(
                "authorized to work",
                "eligible to work",
                "right to work",
                exclude=_DISQUALIFY_WORK_AUTH,
            )
        )

    if category == "veteran":
        return (
            first_contains("not a protected veteran")
            or exact("no")
            or first_contains("i am not a veteran")
        )

    if category == "gender":
        return (
            exact("male")
            or exact("man")
            or next((raw for n, raw in normed if n.startswith("male")), None)
        )

    if category == "race":
        return exact("asian") or first_contains("asian", exclude=("caucasian", "white"))

    if category == "hispanic":
        return exact("no") or next((raw for n, raw in normed if n.startswith("no")), None)

    if category == "citizenship":
        return (
            exact("yes")
            or first_contains("u.s. citizen", "us citizen", "citizen or national")
            or first_contains("citizen", exclude=_DISQUALIFY_CITIZEN)
        )

    return None


def suggest_answer(
    text: str, options: list[str], qtype: str, location: str | None = None
) -> str | None:
    """Return a canonical answer only for exact fact matches with a real option."""
    category = classify_question(text)
    if category in ("work_auth", "sponsorship", "citizenship"):
        # The canonical facts are U.S.-specific. If the posting is clearly
        # outside the U.S. and the question itself does not say "U.S.", do not
        # answer ("authorized to work in the country where the job is located?").
        if _job_location_is_us(location) is False and not _mentions_us(text):
            return None
    if not options:
        # Ashby renders Boolean fields as a Yes/No control with no options list.
        if (qtype or "").lower() in ("boolean", "bool"):
            if category in ("work_auth", "citizenship"):
                return "Yes"
            if category == "sponsorship":
                return "No"
        # Do not answer free-text fields, and never guess an option that the
        # form does not offer (e.g. a Yes/No question rendered as a text box).
        return None
    if category is None:
        return None
    return _pick(category, options)


# ---------------------------------------------------------------------------
# ATS detection / identifiers
# ---------------------------------------------------------------------------

def detect_ats(job: dict[str, Any]) -> str | None:
    source = (job.get("source") or "").lower()
    if source in SUPPORTED_ATS or source in KNOWN_UNSUPPORTED:
        return source
    url = (job.get("url") or "").lower()
    if "greenhouse.io" in url:
        return "greenhouse"
    if "ashbyhq.com" in url:
        return "ashby"
    if "lever.co" in url:
        return "lever"
    if "myworkdayjobs.com" in url or "workday" in url:
        return "workday"
    return None


def greenhouse_ids(job: dict[str, Any]) -> tuple[str | None, str | None]:
    """Return (board_slug, job_id) for a Greenhouse job, else (None, None)."""
    raw = job.get("raw_data") or {}
    jid = str(raw.get("id") or "").strip() or None
    url = job.get("url") or ""
    parts = [p for p in urllib.parse.urlparse(url).path.split("/") if p]
    board = None
    if len(parts) >= 2 and parts[1] == "jobs":
        board = parts[0]
    if not jid and len(parts) >= 3 and parts[1] == "jobs":
        jid = parts[2]
    if not jid:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        jid = (qs.get("gh_jid") or [None])[0]
    return board, jid


def ashby_ids(job: dict[str, Any]) -> tuple[str | None, str | None]:
    """Return (board_slug, job_uuid) for an Ashby job, else (None, None)."""
    raw = job.get("raw_data") or {}
    jid = str(raw.get("id") or "").strip() or None
    parts = [p for p in urllib.parse.urlparse(job.get("url") or "").path.split("/") if p]
    board = parts[0] if parts else None
    if not jid and len(parts) >= 2:
        jid = parts[1]
    return board, jid


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def _request(url: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    headers = {
        "User-Agent": UA,
        "Accept": "application/json",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
        headers["Origin"] = "https://jobs.ashbyhq.com"
        headers["Referer"] = "https://jobs.ashbyhq.com/"
    body = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _request_with_retry(url: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    try:
        return _request(url, data)
    except urllib.error.HTTPError as exc:
        if exc.code in (429, 500, 502, 503, 504):
            time.sleep(2.0)
            return _request(url, data)
        raise
    except urllib.error.URLError:
        time.sleep(1.0)
        return _request(url, data)


# ---------------------------------------------------------------------------
# Per-ATS normalization -> [{text, type, required, options, suggested_answer}]
# ---------------------------------------------------------------------------

def _question(
    text: str,
    qtype: str,
    required: bool,
    options: list[str],
    name: str | None = None,
    section: str | None = None,
    description: str | None = None,
    location: str | None = None,
) -> dict[str, Any]:
    opts = [o for o in options if o]
    return {
        "text": (text or "").strip(),
        "type": qtype or "unknown",
        "required": bool(required),
        "options": opts,
        "suggested_answer": suggest_answer(text, opts, qtype, location),
        "name": name,
        "section": section,
        "description": description,
    }


def fetch_greenhouse(
    board: str, jid: str, location: str | None = None
) -> tuple[str, list[dict[str, Any]]]:
    url = (
        "https://boards-api.greenhouse.io/v1/boards/"
        f"{urllib.parse.quote(board)}/jobs/{urllib.parse.quote(jid)}?questions=true"
    )
    payload = _request_with_retry(url)
    title = payload.get("title") or ""

    questions: list[dict[str, Any]] = []
    for q in payload.get("questions") or []:
        fields = [f for f in (q.get("fields") or []) if f.get("type") != "input_hidden"]
        if not fields:
            continue
        types = []
        for f in fields:
            t = f.get("type") or "unknown"
            if t not in types:
                types.append(t)
        options: list[str] = []
        for f in fields:
            for v in f.get("values") or []:
                label = v.get("label") if isinstance(v, dict) else str(v)
                if label:
                    options.append(label)
        questions.append(
            _question(
                text=q.get("label") or "",
                qtype="+".join(types),
                required=bool(q.get("required")),
                options=options,
                name=fields[0].get("name"),
                section=None,
                description=_clean_text(q.get("description")),
                location=location,
            )
        )

    # Optional EEO block (only present for some boards).
    demo = payload.get("demographic_questions")
    if isinstance(demo, dict):
        for q in demo.get("questions") or []:
            fields = [f for f in (q.get("fields") or []) if f.get("type") != "input_hidden"]
            options: list[str] = []
            if fields:
                for f in fields:
                    for v in f.get("values") or []:
                        label = v.get("label") if isinstance(v, dict) else str(v)
                        if label:
                            options.append(label)
                qtype = fields[0].get("type") or "unknown"
                name = fields[0].get("name")
            else:
                # Older/alternate shape: {type, answer_options: [{label}]}
                for v in q.get("answer_options") or []:
                    label = v.get("label") if isinstance(v, dict) else str(v)
                    if label:
                        options.append(label)
                qtype = q.get("type") or "unknown"
                name = str(q.get("id")) if q.get("id") is not None else None
            if not options and qtype == "input_hidden":
                continue
            questions.append(
                _question(
                    text=q.get("label") or "",
                    qtype=qtype,
                    required=bool(q.get("required")),
                    options=options,
                    name=name,
                    section="demographic",
                    description=_clean_text(q.get("description")),
                    location=location,
                )
            )

    return title, questions


def fetch_ashby(
    board: str, jid: str, location: str | None = None
) -> tuple[str, list[dict[str, Any]]]:
    payload = {
        "operationName": "ApiJobPosting",
        "query": ASHBY_QUERY,
        "variables": {
            "organizationHostedJobsPageName": board,
            "jobPostingId": jid,
        },
    }
    data = _request_with_retry(
        "https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting", data=payload
    )
    if data.get("errors"):
        raise RuntimeError(f"Ashby GraphQL error: {data['errors'][0].get('message', 'unknown')}")
    posting = (data.get("data") or {}).get("jobPosting")
    if not posting:
        raise RuntimeError("Ashby jobPosting missing from response")
    title = posting.get("title") or ""

    questions: list[dict[str, Any]] = []
    for section in (posting.get("applicationForm") or {}).get("sections") or []:
        section_title = (section.get("title") or "").strip() or None
        for entry in section.get("fieldEntries") or []:
            if entry.get("isHidden"):
                continue
            field = entry.get("field") or {}
            if not isinstance(field, dict):
                continue
            options = []
            for v in field.get("selectableValues") or []:
                label = v.get("label") if isinstance(v, dict) else str(v)
                if label:
                    options.append(label)
            questions.append(
                _question(
                    text=field.get("title") or "",
                    qtype=field.get("type") or "unknown",
                    required=bool(entry.get("isRequired")),
                    options=options,
                    name=field.get("path"),
                    section=section_title,
                    description=_clean_text(entry.get("descriptionHtml")),
                    location=location,
                )
            )
    return title, questions


FETCHERS = {
    "greenhouse": fetch_greenhouse,
    "ashby": fetch_ashby,
}


# ---------------------------------------------------------------------------
# Selection + orchestration
# ---------------------------------------------------------------------------

def load_jobs(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        payload = json.load(fh)
    jobs = payload.get("jobs") if isinstance(payload, dict) else payload
    if not isinstance(jobs, list):
        raise SystemExit(f"Unexpected jobs file shape: {path}")
    return jobs


def select_jobs(
    jobs: list[dict[str, Any]],
    ats_list: list[str],
    top: int,
    min_score: float,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Top-scored live jobs per ATS, capped at MAX_JOBS overall."""
    skipped: dict[str, int] = {}
    buckets: dict[str, list[dict[str, Any]]] = {a: [] for a in ats_list}

    for job in jobs:
        if job.get("source_active") is not True:
            continue
        try:
            score = float(job.get("score") or 0)
        except (TypeError, ValueError):
            score = 0.0
        if score < min_score:
            continue
        ats = detect_ats(job)
        if ats is None:
            continue
        if ats not in buckets:
            if ats in KNOWN_UNSUPPORTED:
                skipped[ats] = skipped.get(ats, 0) + 1
            continue
        buckets[ats].append(job)

    selected: list[dict[str, Any]] = []
    for ats in ats_list:
        bucket = sorted(buckets[ats], key=lambda j: float(j.get("score") or 0), reverse=True)
        selected.extend(bucket[:top])

    selected.sort(key=lambda j: float(j.get("score") or 0), reverse=True)
    return selected[:MAX_JOBS], skipped


def prefetch(
    jobs: list[dict[str, Any]],
    sleep_s: float = DEFAULT_SLEEP,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    total = len(jobs)
    for idx, job in enumerate(jobs, 1):
        ats = detect_ats(job) or "unknown"
        entry: dict[str, Any] = {
            "job_id": job.get("id"),
            "ats": ats,
            "company": job.get("company"),
            "title": job.get("title"),
            "location": job.get("location"),
            "url": job.get("url"),
            "score": job.get("score"),
            "board": None,
            "external_id": None,
            "questions": [],
            "error": None,
        }
        try:
            if ats == "greenhouse":
                board, jid = greenhouse_ids(job)
                entry["board"], entry["external_id"] = board, jid
                if not board or not jid:
                    raise ValueError("could not derive Greenhouse board/job id from URL")
                _, questions = FETCHERS[ats](board, jid, job.get("location"))
            elif ats == "ashby":
                board, jid = ashby_ids(job)
                entry["board"], entry["external_id"] = board, jid
                if not board or not jid:
                    raise ValueError("could not derive Ashby board/job id from URL")
                _, questions = FETCHERS[ats](board, jid, job.get("location"))
            else:
                raise ValueError(f"unsupported ATS: {ats}")
            entry["questions"] = questions
        except urllib.error.HTTPError as exc:
            entry["error"] = f"HTTP {exc.code}"
        except Exception as exc:  # noqa: BLE001 - one bad job must not kill the run
            entry["error"] = f"{type(exc).__name__}: {exc}"

        entry["question_count"] = len(entry["questions"])
        entry["suggested_count"] = sum(1 for q in entry["questions"] if q.get("suggested_answer"))
        status = entry["error"] or f"{entry['question_count']} questions"
        print(f"[{idx}/{total}] {ats:10s} {entry['company']} - {status}", file=sys.stderr)
        results.append(entry)

        if idx < total:
            time.sleep(max(0.0, sleep_s))
    return results


def write_cache(path: Path, cache: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(cache, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prefetch ATS application questions for top-scored live jobs."
    )
    parser.add_argument("--top", type=int, default=10, help="jobs per ATS (default: 10)")
    parser.add_argument("--min-score", type=float, default=400.0, help="minimum job score (default: 400)")
    parser.add_argument(
        "--ats",
        default="greenhouse,ashby",
        help="comma-separated ATS list (supported: greenhouse,ashby; default: both)",
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="cache output path")
    parser.add_argument("--jobs-file", type=Path, default=DEFAULT_JOBS_FILE, help="jobs_agg.json path")
    parser.add_argument("--sleep", type=float, default=DEFAULT_SLEEP, help="seconds between requests (default: 0.5)")
    parser.add_argument("--dry-run", action="store_true", help="print selection without fetching")
    args = parser.parse_args(argv)

    ats_list = [a.strip().lower() for a in args.ats.split(",") if a.strip()]
    unsupported = [a for a in ats_list if a not in SUPPORTED_ATS]
    if unsupported:
        print(
            f"warning: unsupported ATS skipped: {', '.join(unsupported)} "
            f"(supported: {', '.join(SUPPORTED_ATS)})",
            file=sys.stderr,
        )
    ats_list = [a for a in ats_list if a in SUPPORTED_ATS]
    if not ats_list:
        raise SystemExit("No supported ATS requested.")

    jobs_file = args.jobs_file if args.jobs_file.is_absolute() else (REPO_ROOT / args.jobs_file)
    if not jobs_file.exists():
        raise SystemExit(f"jobs file not found: {jobs_file}")

    all_jobs = load_jobs(jobs_file)
    selected, skipped = select_jobs(all_jobs, ats_list, max(0, args.top), args.min_score)

    print(
        f"selected {len(selected)} live jobs (score >= {args.min_score:g}, "
        f"top {args.top}/ATS, cap {MAX_JOBS})",
        file=sys.stderr,
    )
    for ats in ats_list:
        print(f"  {ats}: {sum(1 for j in selected if detect_ats(j) == ats)}", file=sys.stderr)
    if skipped:
        print(f"  skipped unsupported: {skipped}", file=sys.stderr)

    if args.dry_run:
        for job in selected:
            print(f"{job.get('score'):>7} {detect_ats(job):10s} {job.get('company')} - {job.get('title')}")
        return 0

    results = prefetch(selected, sleep_s=args.sleep)

    ok = sum(1 for r in results if not r.get("error"))
    failed = len(results) - ok
    by_ats: dict[str, int] = {}
    for r in results:
        by_ats[r["ats"]] = by_ats.get(r["ats"], 0) + 1

    cache = {
        "prefetched_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "source_jobs_file": str(jobs_file.relative_to(REPO_ROOT))
        if jobs_file.is_relative_to(REPO_ROOT)
        else str(jobs_file),
        "filters": {
            "ats": ats_list,
            "top_per_ats": args.top,
            "min_score": args.min_score,
            "max_jobs": MAX_JOBS,
        },
        "counts": {
            "selected": len(selected),
            "ok": ok,
            "failed": failed,
            "by_ats": by_ats,
            "questions": sum(r.get("question_count", 0) for r in results),
            "suggested": sum(r.get("suggested_count", 0) for r in results),
        },
        "jobs": results,
    }

    out_path = args.out if args.out.is_absolute() else (REPO_ROOT / args.out)
    write_cache(out_path, cache)
    print(
        f"wrote {out_path} ({ok} ok, {failed} failed, "
        f"{cache['counts']['questions']} questions, "
        f"{cache['counts']['suggested']} suggested)"
    )
    # A closed/dead posting is normal; only fail when nothing could be fetched.
    return 0 if ok > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
