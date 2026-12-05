#!/usr/bin/env python3
"""Opt-in live ATS differential audit.

Does not scrape via the app, does not write production datasets, and does
not call paid AI. Network runs only with --live or VERIFY_LIVE_SCRAPING=1.
Replay a captured /tmp dir with --replay. Repair of jobs_agg is owned by
scripts/repair_job_store.py — this file only compares.

Live ingest: fetcher is_active=True skips max_days_old only. Title/geo still
apply and are not scraper misses. Completeness maps every raw id as protected.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import aiohttp
import yaml

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "job-scraping-app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from fetchers import (  # noqa: E402
    DATE_POSTED_SOURCE_TRUTHFUL,
    AshbyFetcher,
    GreenhouseFetcher,
    LeverFetcher,
    _is_generic_careers_url,
    _url_has_job_id,
    publication_from_fields,
)
from processor import JobProcessor  # noqa: E402
from reporter import JobReporter  # noqa: E402
from utils.salary import extract_salary  # noqa: E402
from utils.smart_filter import job_filter  # noqa: E402

MAX_CONCURRENCY = 3
DEFAULT_RETRIES = 2
DEFAULT_TIMEOUT_S = 15
PERSIST_PER_BOARD = 8
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
DATE_FIELDS = {
    "greenhouse": ("first_published", "created_at"),
    "ashby": ("publishedAt", "publishedDate", "createdAt"),
    "lever": ("createdAt",),
}
FORBIDDEN_DATE_SOURCES = frozenset(
    {"updated_at", "updatedAt", "unknown", "Unknown", "now"}
)
PERSIST_FIELDS = (
    "salary_min",
    "salary_max",
    "salary_display",
    "source",
    "date_posted",
    "date_posted_iso",
    "date_posted_source",
)
ANDURIL_RAW_ID = "5135008007"
ANDURIL_MIN = 146000
ANDURIL_MAX = 194000


@dataclass(frozen=True)
class BoardSpec:
    name: str
    ats: str
    token: str
    list_url: str
    board_url: str = ""


@dataclass(frozen=True)
class PayExpect:
    company: str
    raw_id: str
    salary_min: Optional[int]
    salary_max: Optional[int]


@dataclass
class Failure:
    code: str
    detail: str
    job_id: Optional[str] = None


@dataclass
class CapturedBoard:
    spec: BoardSpec
    request_url: str
    fetched_at: str
    status: Optional[int]
    payload: Any
    error: Optional[str] = None


@dataclass
class BoardAudit:
    name: str
    ats: str
    request_url: str
    fetched_at: str
    status: Optional[int]
    raw_count: int
    mapped_count: int
    accepted_count: int
    miss_ids: list[str]
    excluded: dict[str, int]
    error: Optional[str] = None
    live_count: int = 0
    old_open_kept: int = 0
    configured_age: int = 0


@dataclass
class AuditReport:
    capture_dir: str
    fetched_at: str
    boards: list[BoardAudit] = field(default_factory=list)
    failures: list[Failure] = field(default_factory=list)
    lever_mismatches: list[dict[str, Any]] = field(default_factory=list)
    persist: dict[str, Any] = field(default_factory=dict)
    url_probes: list[dict[str, Any]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures


BOARDS = (
    BoardSpec(
        "Vultr",
        "ashby",
        "vultr",
        "https://api.ashbyhq.com/posting-api/job-board/vultr?includeCompensation=true",
        "https://jobs.ashbyhq.com/vultr",
    ),
    BoardSpec(
        "Bedrock Robotics",
        "ashby",
        "bedrock-robotics",
        "https://api.ashbyhq.com/posting-api/job-board/bedrock-robotics"
        "?includeCompensation=true",
        "https://jobs.ashbyhq.com/bedrock-robotics",
    ),
    BoardSpec(
        "Crusoe",
        "ashby",
        "Crusoe",
        "https://api.ashbyhq.com/posting-api/job-board/Crusoe?includeCompensation=true",
        "https://jobs.ashbyhq.com/Crusoe",
    ),
    BoardSpec(
        "Anduril",
        "greenhouse",
        "andurilindustries",
        "https://boards-api.greenhouse.io/v1/boards/andurilindustries/jobs"
        "?content=true&pay_transparency=true",
    ),
    BoardSpec(
        "Lightmatter",
        "greenhouse",
        "lightmatter",
        "https://boards-api.greenhouse.io/v1/boards/lightmatter/jobs"
        "?content=true&pay_transparency=true",
    ),
    BoardSpec(
        "Zoox",
        "lever",
        "zoox",
        "https://api.lever.co/v0/postings/zoox",
    ),
    BoardSpec(
        "Shield AI",
        "lever",
        "shieldai",
        "https://api.lever.co/v0/postings/shieldai",
    ),
)
REQUIRED_PAY = (
    PayExpect("Vultr", "403c9f22-6392-489a-b216-27a02c3863dc", 80000, 95000),
    PayExpect("Bedrock Robotics", "337d1dc5-dd23-4fe3-b38a-32349d654c31", None, None),
    PayExpect("Bedrock Robotics", "97d8761f-3238-4f1d-8893-cdff3d1cc954", None, None),
    PayExpect("Crusoe", "00fb8ce3-aaee-41c3-8016-18829f6b80ff", 136000, 160500),
    PayExpect("Anduril", ANDURIL_RAW_ID, ANDURIL_MIN, ANDURIL_MAX),
)


class ReplayClient:
    def __init__(self, payload: Any) -> None:
        self.payload = payload
        self.urls: list[str] = []

    async def fetch_json(self, url: str, max_retries: int = 3) -> Any:
        self.urls.append(url)
        return self.payload


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def board_slug(name: str) -> str:
    return name.lower().replace(" ", "_")


def new_capture_dir() -> Path:
    return Path(tempfile.mkdtemp(prefix="live_scrape_verify_", dir="/tmp"))


def raw_jobs(ats: str, payload: Any) -> list[dict[str, Any]]:
    if ats == "lever":
        rows = payload if isinstance(payload, list) else []
    elif isinstance(payload, dict):
        rows = payload.get("jobs") or []
    else:
        rows = []
    return [row for row in rows if isinstance(row, dict)]


def raw_job_key(job: dict[str, Any]) -> str:
    return str(job.get("id") or job.get("jobId") or "")


def mapped_id(spec: BoardSpec, job: dict[str, Any]) -> str:
    key = raw_job_key(job)
    if spec.ats == "greenhouse":
        return f"gh_{spec.token}_{key}"
    if spec.ats == "lever":
        return f"lever_{spec.token}_{key}"
    slug = spec.board_url.rstrip("/").split("/")[-1] if spec.board_url else spec.token
    return f"ashby_{slug}_{key}"


def find_raw(jobs: list[dict[str, Any]], raw_id: str) -> Optional[dict[str, Any]]:
    want = str(raw_id)
    for job in jobs:
        if raw_job_key(job) == want:
            return job
    return None


def find_mapped(jobs: list[dict[str, Any]], raw_id: str) -> Optional[dict[str, Any]]:
    suffix = f"_{raw_id}"
    for job in jobs:
        if str(job.get("id") or "").endswith(suffix):
            return job
    return None


async def map_jobs(
    spec: BoardSpec, payload: Any, applied_ids: set[str]
) -> list[dict[str, Any]]:
    client = ReplayClient(payload)
    if spec.ats == "greenhouse":
        return await GreenhouseFetcher(client).fetch_jobs(
            spec.token, spec.name, applied_ids
        )
    if spec.ats == "lever":
        return await LeverFetcher(client).fetch_jobs(spec.token, spec.name, applied_ids)
    board = spec.board_url or spec.token
    return await AshbyFetcher(client).fetch_jobs(board, spec.name, applied_ids)


def map_jobs_sync(
    spec: BoardSpec, payload: Any, applied_ids: set[str]
) -> list[dict[str, Any]]:
    return asyncio.run(map_jobs(spec, payload, applied_ids))


def listing_is_active(job: dict[str, Any]) -> bool:
    if job.get("is_active") is True:
        return True
    raw = job.get("raw_data") if isinstance(job.get("raw_data"), dict) else {}
    if "isListed" in raw:
        return raw.get("isListed") is not False
    return job.get("source") in {"greenhouse", "lever"}


def _filter_gate(job: dict[str, Any], live: bool) -> dict[str, Any]:
    gate = {
        "title": str(job.get("title") or ""),
        "location": job.get("location") or "",
        "date_posted": job.get("date_posted"),
    }
    if live:
        gate["is_active"] = listing_is_active(job)
    return gate


def classify_exclusion(job: dict[str, Any], live: bool = False) -> Optional[str]:
    title = str(job.get("title") or "")
    if not title:
        return "title"
    decision = job_filter.ingest_decision(_filter_gate(job, live))
    if decision["ingest"]:
        return None
    if not decision["title_ok"]:
        return "title"
    if not decision["location_ok"]:
        return "location"
    if not decision["date_ok"]:
        return "age"
    return "title"


def count_exclusions(jobs: list[dict[str, Any]], live: bool = False) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for job in jobs:
        reason = classify_exclusion(job, live)
        if reason:
            counts[reason] += 1
    return {"age": counts["age"], "title": counts["title"], "location": counts["location"]}


def _headers() -> dict[str, str]:
    return {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
    }


async def fetch_json(
    session: aiohttp.ClientSession, url: str, retries: int, timeout_s: int
) -> tuple[Optional[int], Any, Optional[str]]:
    timeout = aiohttp.ClientTimeout(total=timeout_s, connect=min(10, timeout_s))
    last_error: Optional[str] = None
    for attempt in range(retries):
        try:
            async with session.get(url, headers=_headers(), timeout=timeout) as resp:
                if resp.status in (429, 500, 502, 503, 504) and attempt + 1 < retries:
                    await asyncio.sleep(2 ** attempt)
                    last_error = f"HTTP {resp.status}"
                    continue
                if resp.status != 200:
                    return resp.status, None, f"HTTP {resp.status}"
                return resp.status, await resp.json(content_type=None), None
        except Exception as exc:
            last_error = str(exc)
            if attempt + 1 < retries:
                await asyncio.sleep(2 ** attempt)
    return None, None, last_error


async def capture_board(
    session: aiohttp.ClientSession,
    spec: BoardSpec,
    retries: int,
    timeout_s: int,
) -> CapturedBoard:
    status, payload, error = await fetch_json(session, spec.list_url, retries, timeout_s)
    return CapturedBoard(spec, spec.list_url, utc_now(), status, payload, error)


async def capture_boards(
    dest: Path, retries: int, timeout_s: int, concurrency: int
) -> list[CapturedBoard]:
    dest.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(concurrency)
    timeout = aiohttp.ClientTimeout(total=timeout_s)

    async def bounded(spec: BoardSpec) -> CapturedBoard:
        async with sem:
            log(f"fetch {spec.name} {spec.list_url}")
            item = await capture_board(session, spec, retries, timeout_s)
            count = len(raw_jobs(spec.ats, item.payload))
            log(f"fetched {spec.name} status={item.status} raw={count} err={item.error}")
            return item

    async with aiohttp.ClientSession(timeout=timeout) as session:
        captured = await asyncio.gather(*[bounded(spec) for spec in BOARDS])
    write_capture(dest, list(captured))
    log(f"capture written {dest}")
    return list(captured)


def write_capture(dest: Path, captured: list[CapturedBoard]) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    manifest = {
        "fetched_at": utc_now(),
        "boards": [board_manifest_row(item, dest) for item in captured],
    }
    (dest / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )


def board_manifest_row(item: CapturedBoard, dest: Path) -> dict[str, Any]:
    path = dest / f"{board_slug(item.spec.name)}.json"
    path.write_text(
        json.dumps(item.payload, ensure_ascii=False), encoding="utf-8"
    )
    jobs = raw_jobs(item.spec.ats, item.payload)
    return {
        "name": item.spec.name,
        "ats": item.spec.ats,
        "token": item.spec.token,
        "board_url": item.spec.board_url,
        "request_url": item.request_url,
        "fetched_at": item.fetched_at,
        "status": item.status,
        "raw_count": len(jobs),
        "error": item.error,
        "payload_file": path.name,
    }


def load_capture(dest: Path) -> list[CapturedBoard]:
    manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
    by_name = {spec.name: spec for spec in BOARDS}
    captured: list[CapturedBoard] = []
    for row in manifest["boards"]:
        spec = by_name[row["name"]]
        payload = json.loads((dest / row["payload_file"]).read_text(encoding="utf-8"))
        captured.append(
            CapturedBoard(
                spec,
                row["request_url"],
                row["fetched_at"],
                row.get("status"),
                payload,
                row.get("error"),
            )
        )
    return captured


async def audit_board(
    item: CapturedBoard,
) -> tuple[BoardAudit, list[dict[str, Any]], list[Failure]]:
    failures: list[Failure] = []
    jobs = raw_jobs(item.spec.ats, item.payload)
    if item.error or item.status != 200:
        failures.append(
            Failure("board_fetch", f"{item.spec.name}: {item.error or item.status}")
        )
        return (
            BoardAudit(
                item.spec.name,
                item.spec.ats,
                item.request_url,
                item.fetched_at,
                item.status,
                len(jobs),
                0,
                0,
                [],
                {"age": 0, "title": 0, "location": 0},
                item.error,
            ),
            [],
            failures,
        )
    ids = {mapped_id(item.spec, job) for job in jobs if raw_job_key(job)}
    log(f"map {item.spec.name} raw={len(jobs)} protected={len(ids)}")
    mapped = await map_jobs(item.spec, item.payload, ids)
    live_mapped = await map_jobs(item.spec, item.payload, set())
    mapped_ids = {str(job.get("id")) for job in mapped}
    live_ids = {str(job.get("id")) for job in live_mapped}
    misses = sorted(ids - mapped_ids)
    if misses:
        failures.append(
            Failure(
                "completeness",
                f"{item.spec.name}: {len(misses)} raw ids dropped while protected",
            )
        )
    failures.extend(_age_lost_failures(item.spec.name, mapped, live_ids))
    excluded = count_exclusions(mapped, live=True)
    configured_age = count_exclusions(mapped, live=False)["age"]
    old_open_kept = sum(
        1 for job in live_mapped if classify_exclusion(job, live=False) == "age"
    )
    log(
        f"mapped {item.spec.name} protected={len(mapped)} live={len(live_mapped)} "
        f"old_open_kept={old_open_kept} misses={len(misses)} live_excl={excluded}"
    )
    audit = BoardAudit(
        item.spec.name,
        item.spec.ats,
        item.request_url,
        item.fetched_at,
        item.status,
        len(jobs),
        len(mapped),
        len(live_mapped),
        misses,
        excluded,
        item.error,
        len(live_mapped),
        old_open_kept,
        configured_age,
    )
    return audit, mapped, failures


def _age_lost_failures(
    board: str, mapped: list[dict[str, Any]], live_ids: set[str]
) -> list[Failure]:
    lost = []
    for job in mapped:
        job_id = str(job.get("id") or "")
        if job_id in live_ids or not listing_is_active(job):
            continue
        reason = classify_exclusion(job, live=True)
        if reason is None or reason == "age":
            lost.append(job_id)
    if not lost:
        return []
    return [
        Failure(
            "age_lost",
            f"{board}: {len(lost)} still-open jobs dropped by live age filter",
            lost[0],
        )
    ]


def check_dates(spec: BoardSpec, mapped: list[dict[str, Any]]) -> list[Failure]:
    failures: list[Failure] = []
    fields = DATE_FIELDS[spec.ats]
    for job in mapped:
        raw = job.get("raw_data") if isinstance(job.get("raw_data"), dict) else {}
        expected_iso, expected_src = publication_from_fields(raw, *fields)
        got_src = job.get("date_posted_source")
        got_date = job.get("date_posted")
        job_id = str(job.get("id"))
        if got_src in FORBIDDEN_DATE_SOURCES:
            failures.append(
                Failure("date_source", f"{spec.name} used {got_src}", job_id)
            )
        if expected_src != got_src:
            failures.append(
                Failure(
                    "date_source",
                    f"{spec.name} source {got_src!r} != ATS {expected_src!r}",
                    job_id,
                )
            )
        if (got_date in (None, "")) != (expected_iso in (None, "")):
            failures.append(
                Failure("date_value", f"{spec.name} date presence mismatch", job_id)
            )
        if got_date and expected_iso and not _same_instant(got_date, expected_iso):
            failures.append(
                Failure("date_value", f"{spec.name} {got_date} != {expected_iso}", job_id)
            )
    return failures


def _same_instant(left: str, right: str) -> bool:
    try:
        a = datetime.fromisoformat(left.replace("Z", "+00:00"))
        b = datetime.fromisoformat(right.replace("Z", "+00:00"))
    except ValueError:
        return left == right
    if a.tzinfo is None or b.tzinfo is None:
        return left == right
    return a.astimezone(timezone.utc) == b.astimezone(timezone.utc)


def url_is_identity(url: str, raw_id: str) -> bool:
    if not url or not raw_id:
        return False
    if not _url_has_job_id(url, raw_id):
        return False
    return not _is_generic_careers_url(url) or "gh_jid=" in url


def check_required_pay(
    captured: list[CapturedBoard], mapped_by_company: dict[str, list[dict[str, Any]]]
) -> list[Failure]:
    failures: list[Failure] = []
    raw_by_company = {
        item.spec.name: raw_jobs(item.spec.ats, item.payload) for item in captured
    }
    for expect in REQUIRED_PAY:
        raw = find_raw(raw_by_company.get(expect.company, []), expect.raw_id)
        if raw is None:
            failures.append(
                Failure(
                    "missing_required",
                    f"{expect.company} {expect.raw_id} not on live board; not substituted",
                    expect.raw_id,
                )
            )
            continue
        mapped = find_mapped(mapped_by_company.get(expect.company, []), expect.raw_id)
        if mapped is None:
            failures.append(
                Failure(
                    "completeness",
                    f"{expect.company} {expect.raw_id} missing from protected map",
                    expect.raw_id,
                )
            )
            continue
        failures.extend(_pay_failures(expect, raw, mapped))
        if not url_is_identity(str(mapped.get("url") or ""), expect.raw_id):
            failures.append(
                Failure(
                    "url_identity",
                    f"{expect.company} url is not job-specific: {mapped.get('url')}",
                    expect.raw_id,
                )
            )
    return failures


def check_anduril_protected(mapped: list[dict[str, Any]]) -> list[Failure]:
    row = find_mapped(mapped, ANDURIL_RAW_ID)
    if row is None:
        return [
            Failure(
                "anduril_protected",
                "5135008007 missing from protected map; not substituted",
                ANDURIL_RAW_ID,
            )
        ]
    if classify_exclusion(row, live=True) == "age":
        return [
            Failure(
                "age_lost",
                "5135008007 still-open listing dropped by live age filter",
                ANDURIL_RAW_ID,
            )
        ]
    return []


def _pay_failures(
    expect: PayExpect, raw: dict[str, Any], mapped: dict[str, Any]
) -> list[Failure]:
    failures: list[Failure] = []
    pay = extract_salary(mapped)
    if pay.get("min") != expect.salary_min or pay.get("max") != expect.salary_max:
        failures.append(
            Failure(
                "salary",
                (
                    f"{expect.company} {expect.raw_id} pay "
                    f"{pay.get('min')}-{pay.get('max')} "
                    f"!= {expect.salary_min}-{expect.salary_max}"
                ),
                expect.raw_id,
            )
        )
    if expect.raw_id == ANDURIL_RAW_ID:
        blob = json.dumps(raw)
        if "146,000" not in blob and "146000" not in blob:
            failures.append(
                Failure(
                    "anduril_live_pay",
                    "Anduril 5135008007 board payload missing $146,000",
                    ANDURIL_RAW_ID,
                )
            )
        if "194,000" not in blob and "194000" not in blob:
            failures.append(
                Failure(
                    "anduril_live_pay",
                    "Anduril 5135008007 board payload missing $194,000",
                    ANDURIL_RAW_ID,
                )
            )
    if expect.salary_min is None and pay.get("display") not in (None, "N/A"):
        failures.append(
            Failure(
                "salary",
                f"{expect.company} {expect.raw_id} should be unknown, got {pay}",
                expect.raw_id,
            )
        )
    return failures


def lever_range(raw: dict[str, Any]) -> Optional[tuple[Optional[int], Optional[int]]]:
    rng = raw.get("salaryRange")
    if not isinstance(rng, dict):
        return None
    currency = str(rng.get("currency") or rng.get("currencyCode") or "USD").upper()
    currency = currency.replace("$", "")
    if currency not in {"", "USD", "US"}:
        return None
    interval = str(rng.get("interval") or rng.get("period") or "")
    low = _annualize_lever(rng.get("min", rng.get("minValue")), interval)
    high = _annualize_lever(rng.get("max", rng.get("maxValue")), interval)
    if low is None and high is None:
        return None
    return low, high


def _annualize_lever(amount: Any, interval: str) -> Optional[int]:
    if amount in (None, ""):
        return None
    try:
        value = float(amount)
    except (TypeError, ValueError):
        return None
    token = interval.lower()
    if "hour" in token:
        value *= 2080
    elif "day" in token:
        value *= 260
    elif "week" in token:
        value *= 52
    elif "month" in token:
        value *= 12
    annual = int(round(value))
    if annual < 20_000 or annual > 1_000_000:
        return None
    return annual


def lever_range_mismatches(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    mismatches: list[dict[str, Any]] = []
    for job in jobs:
        if job.get("source") != "lever":
            continue
        raw = job.get("raw_data") if isinstance(job.get("raw_data"), dict) else {}
        expected = lever_range(raw)
        if expected is None:
            continue
        pay = extract_salary(job)
        if pay.get("min") != expected[0] or pay.get("max") != expected[1]:
            mismatches.append(
                {
                    "id": job.get("id"),
                    "company": job.get("company"),
                    "salaryRange": {"min": expected[0], "max": expected[1]},
                    "extracted": {"min": pay.get("min"), "max": pay.get("max")},
                }
            )
    return mismatches


def isolated_processor(tmp: Path, protected_ids: list[str]) -> JobProcessor:
    cfg_path = APP / "config" / "filtering.yaml"
    with cfg_path.open(encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle) or {}
    applied = tmp / "applied_jobs.json"
    tracking = tmp / "tracking.json"
    applied.write_text("[]", encoding="utf-8")
    tracking.write_text(
        json.dumps({job_id: {"saved": True, "status": "Saved"} for job_id in protected_ids}),
        encoding="utf-8",
    )
    cfg["applied_jobs_path"] = str(applied)
    cfg["tracking_path"] = str(tracking)
    processor = JobProcessor(cfg)
    if Path(processor.applied_jobs_path) != applied:
        raise RuntimeError("refusing processor that would read production applied_jobs")
    if Path(processor.tracking_path) != tracking:
        raise RuntimeError("refusing processor that would read production tracking")
    return processor


def load_jobs_agg(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    jobs = payload.get("jobs") if isinstance(payload, dict) else payload
    return jobs if isinstance(jobs, list) else []


def persist_sample(
    mapped_by_company: dict[str, list[dict[str, Any]]], limit: int = PERSIST_PER_BOARD
) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for expect in REQUIRED_PAY:
        job = find_mapped(mapped_by_company.get(expect.company, []), expect.raw_id)
        if job is None:
            continue
        job_id = str(job["id"])
        if job_id in seen:
            continue
        selected.append(job)
        seen.add(job_id)
    for jobs in mapped_by_company.values():
        added = 0
        for job in jobs:
            job_id = str(job.get("id") or "")
            if not job_id or job_id in seen:
                continue
            selected.append(job)
            seen.add(job_id)
            added += 1
            if added >= limit:
                break
    return selected


def persist_twice(
    jobs: list[dict[str, Any]], tmp: Path
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    processor = isolated_processor(tmp, [str(job["id"]) for job in jobs])
    first = processor.process_jobs(jobs)
    run1 = tmp / "run1"
    JobReporter(output_dir=str(run1), report_dir=str(tmp / "rep1")).save_jobs_json(first)
    loaded1 = load_jobs_agg(run1 / "jobs_agg.json")
    second = processor.process_jobs(jobs, existing_jobs=loaded1)
    run2 = tmp / "run2"
    JobReporter(output_dir=str(run2), report_dir=str(tmp / "rep2")).save_jobs_json(second)
    loaded2 = load_jobs_agg(run2 / "jobs_agg.json")
    return loaded1, loaded2


def persist_failures(
    first: list[dict[str, Any]], second: list[dict[str, Any]]
) -> list[Failure]:
    failures: list[Failure] = []
    first_map = {str(job.get("id")): job for job in first}
    second_map = {str(job.get("id")): job for job in second}
    if first_map.keys() != second_map.keys():
        failures.append(Failure("persist", "save/load id set changed between runs"))
    for job_id, row in first_map.items():
        other = second_map.get(job_id)
        if other is None:
            continue
        for key in PERSIST_FIELDS:
            if row.get(key) != other.get(key):
                failures.append(
                    Failure(
                        "persist",
                        f"{job_id} {key} {row.get(key)!r} -> {other.get(key)!r}",
                        job_id,
                    )
                )
                break
    return failures


def check_persist_required(
    processed: list[dict[str, Any]], mapped: list[dict[str, Any]]
) -> list[Failure]:
    failures: list[Failure] = []
    by_id = {str(job.get("id")): job for job in processed}
    for job in mapped:
        job_id = str(job.get("id"))
        raw_id = job_id.rsplit("_", 1)[-1]
        if not any(expect.raw_id == raw_id for expect in REQUIRED_PAY):
            continue
        row = by_id.get(job_id)
        if row is None:
            failures.append(Failure("persist", f"{job_id} missing after processor", job_id))
            continue
        pay = extract_salary(job)
        if row.get("salary_min") != pay.get("min") or row.get("salary_max") != pay.get("max"):
            failures.append(
                Failure("persist", f"{job_id} processor pay != extract_salary", job_id)
            )
        if not row.get("source") or row.get("source") == "Unknown":
            failures.append(Failure("persist", f"{job_id} source lost", job_id))
        if job.get("date_posted") and not row.get("date_posted"):
            failures.append(Failure("persist", f"{job_id} date_posted lost", job_id))
        if job.get("date_posted_source") and not row.get("date_posted_source"):
            failures.append(
                Failure("persist", f"{job_id} date_posted_source lost", job_id)
            )
    return failures


async def probe_urls(
    jobs: list[dict[str, Any]], timeout_s: int, concurrency: int
) -> tuple[list[dict[str, Any]], list[Failure]]:
    targets = []
    for job in jobs:
        raw_id = str(job.get("id") or "").rsplit("_", 1)[-1]
        if any(expect.raw_id == raw_id for expect in REQUIRED_PAY):
            targets.append(job)
    if not targets:
        return [], []
    sem = asyncio.Semaphore(concurrency)
    timeout = aiohttp.ClientTimeout(total=timeout_s)
    results: list[dict[str, Any]] = []
    failures: list[Failure] = []

    async def one(session: aiohttp.ClientSession, job: dict[str, Any]) -> None:
        async with sem:
            results.append(await _probe_one(session, job, timeout_s))

    async with aiohttp.ClientSession(timeout=timeout) as session:
        await asyncio.gather(*[one(session, job) for job in targets])
    for row in results:
        raw_id = str(row.get("raw_id") or "")
        if row.get("error"):
            failures.append(
                Failure("url_probe", f"{raw_id}: {row['error']}", raw_id)
            )
            continue
        final = str(row.get("final_url") or "")
        if not url_is_identity(final, raw_id) and not url_is_identity(
            str(row.get("url") or ""), raw_id
        ):
            failures.append(
                Failure("url_redirect", f"{raw_id} redirected to {final}", raw_id)
            )
        elif not url_is_identity(final, raw_id):
            failures.append(
                Failure(
                    "url_redirect",
                    f"{raw_id} mapped ok but redirect lost id -> {final}",
                    raw_id,
                )
            )
    return results, failures


async def _probe_one(
    session: aiohttp.ClientSession, job: dict[str, Any], timeout_s: int
) -> dict[str, Any]:
    url = str(job.get("url") or "")
    raw_id = str(job.get("id") or "").rsplit("_", 1)[-1]
    timeout = aiohttp.ClientTimeout(total=timeout_s)
    try:
        async with session.get(
            url, headers=_headers(), timeout=timeout, allow_redirects=True
        ) as resp:
            history = [str(item.url) for item in resp.history]
            return {
                "id": job.get("id"),
                "raw_id": raw_id,
                "url": url,
                "status": resp.status,
                "final_url": str(resp.url),
                "redirects": history,
                "redirected": bool(history) or str(resp.url) != url,
            }
    except Exception as exc:
        return {
            "id": job.get("id"),
            "raw_id": raw_id,
            "url": url,
            "error": str(exc),
        }


async def audit_captured(
    captured: list[CapturedBoard], capture_dir: Path
) -> tuple[AuditReport, list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    report = AuditReport(str(capture_dir), utc_now())
    mapped_all: list[dict[str, Any]] = []
    mapped_by_company: dict[str, list[dict[str, Any]]] = {}
    for item in captured:
        board, mapped, failures = await audit_board(item)
        report.boards.append(board)
        report.failures.extend(failures)
        mapped_all.extend(mapped)
        mapped_by_company[item.spec.name] = mapped
        date_fails = check_dates(item.spec, mapped)
        if len(date_fails) > 25:
            report.failures.extend(date_fails[:25])
            report.failures.append(
                Failure(
                    "date_source",
                    f"{item.spec.name}: {len(date_fails)} date mismatches (showing 25)",
                )
            )
        else:
            report.failures.extend(date_fails)
    report.failures.extend(check_required_pay(captured, mapped_by_company))
    report.failures.extend(
        check_anduril_protected(mapped_by_company.get("Anduril") or [])
    )
    report.lever_mismatches = lever_range_mismatches(mapped_all)
    if report.lever_mismatches:
        report.failures.append(
            Failure(
                "lever_salaryRange",
                f"{len(report.lever_mismatches)} Lever salaryRange mismatches",
            )
        )
        for row in report.lever_mismatches[:15]:
            report.failures.append(
                Failure(
                    "lever_salaryRange",
                    (
                        f"{row['company']} {row['id']} salaryRange "
                        f"{row['salaryRange']} != extracted {row['extracted']}"
                    ),
                    str(row.get("id")),
                )
            )
    return report, mapped_all, mapped_by_company


def run_persist(
    report: AuditReport,
    mapped_by_company: dict[str, list[dict[str, Any]]],
    dest: Path,
) -> None:
    persist_dir = dest / "persist"
    persist_dir.mkdir(parents=True, exist_ok=True)
    sample = persist_sample(mapped_by_company)
    log(f"persist sample {len(sample)} jobs -> {persist_dir}")
    first, second = persist_twice(sample, persist_dir)
    report.persist = {
        "run1": len(first),
        "run2": len(second),
        "dataset": str(persist_dir),
        "sample_size": len(sample),
    }
    report.failures.extend(persist_failures(first, second))
    report.failures.extend(check_persist_required(first, sample))


def report_to_dict(report: AuditReport) -> dict[str, Any]:
    return {
        "ok": report.ok,
        "capture_dir": report.capture_dir,
        "fetched_at": report.fetched_at,
        "boards": [
            {
                "name": board.name,
                "ats": board.ats,
                "request_url": board.request_url,
                "fetched_at": board.fetched_at,
                "status": board.status,
                "raw_count": board.raw_count,
                "mapped_count": board.mapped_count,
                "accepted_count": board.accepted_count,
                "live_count": board.live_count,
                "old_open_kept": board.old_open_kept,
                "configured_age": board.configured_age,
                "miss_count": len(board.miss_ids),
                "miss_ids": board.miss_ids[:20],
                "excluded": board.excluded,
                "error": board.error,
            }
            for board in report.boards
        ],
        "failures": [
            {"code": item.code, "detail": item.detail, "job_id": item.job_id}
            for item in report.failures
        ],
        "lever_mismatches": report.lever_mismatches,
        "persist": report.persist,
        "url_probes": report.url_probes,
    }


def print_summary(report: AuditReport) -> None:
    raw_total = sum(board.raw_count for board in report.boards)
    mapped_total = sum(board.mapped_count for board in report.boards)
    live_total = sum(board.live_count for board in report.boards)
    kept_total = sum(board.old_open_kept for board in report.boards)
    age_cfg = sum(board.configured_age for board in report.boards)
    miss_total = sum(len(board.miss_ids) for board in report.boards)
    excluded = Counter()
    for board in report.boards:
        excluded.update(board.excluded)
    print(f"LIVE SCRAPE AUDIT {'PASS' if report.ok else 'FAIL'}")
    print(f"capture: {report.capture_dir}")
    print(
        f"boards: {len(report.boards)}  raw: {raw_total}  "
        f"mapped(protected): {mapped_total}  misses: {miss_total}  "
        f"live ingest: {live_total}  old-open kept: {kept_total}  "
        f"configured age would drop: {age_cfg}  "
        f"title/geo excl (not misses): {excluded['title']}/{excluded['location']}  "
        f"live age excl: {excluded['age']}"
    )
    for board in report.boards:
        print(
            f"  {board.name} ({board.ats}) {board.status} "
            f"raw={board.raw_count} protected={board.mapped_count} "
            f"live={board.live_count} old_open={board.old_open_kept} "
            f"cfg_age={board.configured_age} misses={len(board.miss_ids)} "
            f"title/geo={board.excluded.get('title', 0)}/"
            f"{board.excluded.get('location', 0)}"
        )
    if report.lever_mismatches:
        print(f"LEVER salaryRange mismatches: {len(report.lever_mismatches)}")
        for row in report.lever_mismatches[:8]:
            print(f"  {row}")
    if report.persist:
        print(f"persist: {report.persist}")
    if report.failures:
        print(f"failures ({len(report.failures)}):")
        for item in report.failures[:30]:
            print(f"  [{item.code}] {item.detail}")


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Opt-in live ATS scrape auditor")
    parser.add_argument("--live", action="store_true", help="Fetch public ATS boards")
    parser.add_argument("--replay", type=Path, help="Replay a capture directory")
    parser.add_argument("--capture-dir", type=Path, help="Capture output directory")
    parser.add_argument("--concurrency", type=int, default=MAX_CONCURRENCY)
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_S)
    parser.add_argument("--skip-persist", action="store_true")
    parser.add_argument("--skip-url-probe", action="store_true")
    return parser.parse_args(argv)


async def async_main(args: argparse.Namespace) -> int:
    live = args.live or os.environ.get("VERIFY_LIVE_SCRAPING") == "1"
    if not live and args.replay is None:
        print("opt-in required: pass --live or --replay DIR", file=sys.stderr)
        return 2
    concurrency = min(max(args.concurrency, 1), MAX_CONCURRENCY)
    retries = min(max(args.retries, 1), DEFAULT_RETRIES)
    if live:
        dest = args.capture_dir or new_capture_dir()
        captured = await capture_boards(dest, retries, args.timeout, concurrency)
    else:
        dest = args.replay
        captured = load_capture(dest)
    log(f"audit {len(captured)} boards from {dest}")
    report, mapped, mapped_by_company = await audit_captured(captured, dest)
    if not args.skip_persist and mapped:
        run_persist(report, mapped_by_company, dest)
    if not args.skip_url_probe:
        log("url probe required jobs")
        probes, url_failures = await probe_urls(mapped, args.timeout, concurrency)
        report.url_probes = probes
        report.failures.extend(url_failures)
    payload = report_to_dict(report)
    (dest / "report.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print_summary(report)
    return 0 if report.ok else 1


def main(argv: Optional[list[str]] = None) -> int:
    return asyncio.run(async_main(parse_args(argv)))


if __name__ == "__main__":
    raise SystemExit(main())
