"""Offline jobs_agg repair from stored raw_data + JobProcessor rescore.

Default is dry-run. Apply snapshots jobs/tracking/applied, then hash-CAS writes
jobs_agg only. Never writes tracking/CV, never calls process_jobs (no retention),
never invents now() dates or Remote from empty location.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import shutil
import sys
import tempfile
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import yaml

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "job-scraping-app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from fetchers import (  # noqa: E402
    DATE_POSTED_SOURCE_TRUTHFUL,
    _ashby_job_url,
    _ashby_location,
    _greenhouse_job_url,
    _greenhouse_location,
    _lever_location,
    _plain_description,
    publication_from_fields,
)
from processor import JobProcessor, _parse_publication, _to_iso  # noqa: E402

PUB_FIELDS = {
    "greenhouse": ("first_published", "created_at"),
    "ashby": ("publishedAt", "publishedDate", "createdAt"),
    "lever": ("createdAt",),
}
SOURCE_BY_PREFIX = {"gh": "greenhouse", "ashby": "ashby", "lever": "lever"}
USER_KEYS = (
    "status", "is_applied", "applied_at", "is_ghost", "saved", "is_saved",
    "cv_status", "cv_yaml_path", "cv_pdf_path", "cv_path", "notes", "date_applied",
)
TITLE_MARKS = ("🔥 ", "✅ ", "🔥", "✅")
EXAMPLE_COMPANIES = ("vultr", "bedrock", "crusoe", "anduril")
DIFF_KEYS = (
    "source", "url", "location", "description", "date_posted", "date_posted_iso",
    "date_posted_source", "salary_min", "salary_max", "salary_display", "score",
    "title", "first_seen",
)
LOCK_MAX_AGE_SEC = 900
NOTES = (
    "generated_at preserved; fetch_date never rewritten",
    "tracking.json / applied_jobs.json are not written",
    "full JobProcessor._evaluate_and_score; no salary-delta on stale scores",
    "protect-all ids so restriction/strict drops cannot drop rows",
    "no process_jobs retention; original IDs kept even if raw is malformed",
    "missing raw pub dates: keep canonical ISO + truthful source only",
)


@dataclass(frozen=True)
class StorePaths:
    jobs: Path
    lock: Path
    tracking: Path
    applied: Path
    backup_dir: Path


@dataclass
class RepairReport:
    mode: str
    job_count: int = 0
    ids: list[str] = field(default_factory=list)
    changes: Counter = field(default_factory=Counter)
    samples: list[dict[str, Any]] = field(default_factory=list)
    score_samples: list[dict[str, Any]] = field(default_factory=list)
    examples: list[dict[str, Any]] = field(default_factory=list)
    backup: Optional[str] = None
    notes: list[str] = field(default_factory=list)

    def add_sample(self, row: dict[str, Any]) -> None:
        if len(self.samples) < 12:
            self.samples.append(row)

    def as_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "job_count": self.job_count,
            "unique_ids": len(self.ids),
            "ids_preserved": True,
            "changes": dict(self.changes),
            "samples": self.samples,
            "score_samples": self.score_samples,
            "examples": self.examples,
            "backup": self.backup,
            "notes": self.notes,
            "first_seen_policy": (
                "Keep stored first_seen if it parses, else fetch_date. Never now()."
            ),
            "salary_ui": "salary_display is extractor midpoint; min/max stay on the row.",
        }


def default_paths(root: Path = ROOT) -> StorePaths:
    data = root / "job-scraping-app" / "data"
    return StorePaths(
        jobs=data / "jobs_agg.json",
        lock=data / "scraper.lock",
        tracking=data / "tracking.json",
        applied=data / "applied_jobs.json",
        backup_dir=data / "backups",
    )


def infer_source(job: dict[str, Any]) -> str:
    return SOURCE_BY_PREFIX.get(str(job.get("id") or "").split("_", 1)[0], "")


def split_id(job_id: str) -> tuple[str, str, str]:
    parts = str(job_id).split("_", 2)
    if len(parts) < 3:
        return "", "", str(job_id)
    return parts[0], parts[1], parts[2]


def raw_of(job: dict[str, Any]) -> dict[str, Any]:
    raw = job.get("raw_data")
    return raw if isinstance(raw, dict) else {}


def strip_title_marks(title: str) -> str:
    text = str(title or "")
    for mark in TITLE_MARKS:
        text = text.replace(mark, "")
    return text.strip()


def raw_title(source: str, raw: dict[str, Any], stored: str) -> str:
    if source == "lever":
        value = raw.get("text") or raw.get("title")
    else:
        value = raw.get("title")
    cleaned = strip_title_marks(str(value or stored or ""))
    return cleaned or strip_title_marks(stored)


def raw_location(source: str, raw: dict[str, Any]) -> str:
    if source == "greenhouse":
        return _greenhouse_location(raw)
    if source == "lever":
        return _lever_location(raw)
    if source == "ashby":
        return _ashby_location(raw)
    return ""


def raw_description(source: str, raw: dict[str, Any]) -> str:
    if source == "greenhouse":
        return _plain_description(raw.get("content"))
    if source == "lever":
        return _plain_description(
            raw.get("descriptionPlain"), raw.get("descriptionBodyPlain"), raw.get("description")
        )
    return _plain_description(
        raw.get("descriptionPlain"), raw.get("descriptionHtml"), raw.get("description")
    )


def raw_url(job: dict[str, Any], source: str, raw: dict[str, Any]) -> str:
    _prefix, token, tail = split_id(str(job.get("id") or ""))
    if source == "greenhouse" and token:
        payload = dict(raw)
        payload.setdefault("id", raw.get("id") or tail)
        payload.setdefault("absolute_url", job.get("url") or raw.get("absolute_url"))
        return _greenhouse_job_url(token, payload)
    if source == "ashby" and token:
        board = f"https://jobs.ashbyhq.com/{token}"
        return _ashby_job_url(board, raw or {"id": tail})
    return str(job.get("url") or "")


def publication_for(source: str, raw: dict[str, Any]) -> tuple[Optional[str], Optional[str]]:
    fields = PUB_FIELDS.get(source) or ()
    if not fields or not raw:
        return None, None
    return publication_from_fields(raw, *fields)


def retain_truthful_stored(job: dict[str, Any]) -> tuple[Optional[str], Optional[str]]:
    source = job.get("date_posted_source")
    if source not in DATE_POSTED_SOURCE_TRUTHFUL:
        return None, None
    iso_val = job.get("date_posted_iso")
    if not iso_val or "T" not in str(iso_val):
        return None, None
    parsed = _parse_publication(iso_val)
    if parsed is None:
        return None, None
    return _to_iso(parsed), source


def resolve_dates(job: dict[str, Any], source: str) -> tuple[Optional[str], Optional[str]]:
    iso, field_name = publication_for(source, raw_of(job))
    if iso:
        return iso, field_name
    return retain_truthful_stored(job)


def resolve_first_seen(job: dict[str, Any]) -> Optional[str]:
    if _parse_publication(job.get("first_seen")) is not None:
        return job.get("first_seen")
    if _parse_publication(job.get("fetch_date")) is not None:
        return job.get("fetch_date")
    return None


def is_malformed(job: dict[str, Any]) -> bool:
    return not (
        job.get("id") and raw_of(job) and infer_source(job)
        and job.get("title") and job.get("company") and job.get("url")
    )


def reconstruct(job: dict[str, Any]) -> Optional[dict[str, Any]]:
    if is_malformed(job):
        return None
    source = infer_source(job)
    raw = raw_of(job)
    iso, field_name = resolve_dates(job, source)
    listing = {
        "id": job["id"],
        "title": raw_title(source, raw, str(job.get("title") or "")),
        "company": job.get("company"),
        "location": (raw_location(source, raw) or str(job.get("location") or "")).strip(),
        "url": raw_url(job, source, raw),
        "description": raw_description(source, raw) or job.get("description") or "",
        "date_posted": iso,
        "date_posted_iso": iso,
        "date_posted_source": field_name,
        "source": source,
        "raw_data": raw,
    }
    if not listing["title"] or not listing["url"] or not listing["company"]:
        return None
    return listing


def restore_immutable(original: dict[str, Any], scored: dict[str, Any]) -> dict[str, Any]:
    out = dict(scored)
    out["id"] = original["id"]
    out["raw_data"] = original.get("raw_data")
    out["fetch_date"] = original.get("fetch_date")
    first_seen = resolve_first_seen(original)
    if first_seen is not None:
        out["first_seen"] = first_seen
    else:
        out.pop("first_seen", None)
    for key in USER_KEYS:
        if key in original:
            out[key] = original[key]
        else:
            out.pop(key, None)
    return out


def example_company(job: dict[str, Any]) -> Optional[str]:
    blob = f"{job.get('company') or ''} {strip_title_marks(job.get('title') or '')}".lower()
    if "engineer" not in blob:
        return None
    for name in EXAMPLE_COMPANIES:
        if name in blob:
            return name
    return None


def pay_date_score_snapshot(job: dict[str, Any]) -> dict[str, Any]:
    return {
        "pay": job.get("salary_display"),
        "salary_min": job.get("salary_min"),
        "salary_max": job.get("salary_max"),
        "date": job.get("date_posted"),
        "date_iso": job.get("date_posted_iso"),
        "date_source": job.get("date_posted_source"),
        "score": job.get("score"),
        "fetch_date": job.get("fetch_date"),
    }


def field_diffs(original: dict[str, Any], repaired: dict[str, Any]) -> list[str]:
    return [key for key in DIFF_KEYS if original.get(key) != repaired.get(key)]


def make_processor(paths: StorePaths) -> JobProcessor:
    config = yaml.safe_load(
        (APP_DIR / "config" / "filtering.yaml").read_text(encoding="utf-8")
    ) or {}
    config["applied_jobs_path"] = str(paths.applied)
    config["tracking_path"] = str(paths.tracking)
    processor = JobProcessor(config)
    processor.strict_mode = False
    restrictions = processor.config.setdefault("restrictions", {})
    if isinstance(restrictions, dict):
        restrictions["drop_restricted"] = False
    return processor


def protect_all(processor: JobProcessor, job_ids: list[str]) -> None:
    inner = processor._identity_context
    extra = set(job_ids)

    def wrapped() -> dict[str, Any]:
        ctx = inner()
        ctx["protected_ids"] = set(ctx.get("protected_ids") or ()) | extra
        return ctx

    processor._identity_context = wrapped  # type: ignore[method-assign]


def load_envelope(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise ValueError(f"{path} is not a jobs_agg envelope")
    return payload


def repair_envelope(
    payload: dict[str, Any], processor: JobProcessor, mode: str
) -> tuple[dict[str, Any], RepairReport]:
    jobs = payload.get("jobs") or []
    report = RepairReport(mode=mode, job_count=len(jobs))
    listings: list[dict[str, Any]] = []
    malformed: dict[str, dict[str, Any]] = {}
    for job in jobs:
        if not isinstance(job, dict) or not job.get("id"):
            raise ValueError("job missing id")
        job_id = str(job["id"])
        if job_id in report.ids:
            raise ValueError(f"duplicate id {job_id}")
        report.ids.append(job_id)
        listing = reconstruct(job)
        if listing is None:
            malformed[job_id] = job
            report.changes["kept_malformed"] += 1
            report.add_sample({"id": job_id, "changes": ["kept_malformed"]})
            continue
        listings.append(listing)
    protect_all(processor, report.ids)
    scored_rows = processor._evaluate_and_score(listings) if listings else []
    scored = {row["id"]: row for row in scored_rows}
    repaired: list[dict[str, Any]] = []
    seen_examples: set[str] = set()
    for job in jobs:
        job_id = str(job["id"])
        if job_id in malformed:
            repaired.append(deepcopy(job))
            continue
        fresh = scored.get(job_id)
        if fresh is None:
            repaired.append(deepcopy(job))
            report.changes["kept_unscored"] += 1
            report.add_sample({"id": job_id, "changes": ["kept_unscored"]})
            continue
        row = restore_immutable(job, fresh)
        if row.get("fetch_date") != job.get("fetch_date"):
            raise RuntimeError(f"fetch_date mutated for {job_id}")
        tags = field_diffs(job, row)
        if tags:
            report.changes["jobs_touched"] += 1
            for tag in tags:
                report.changes[tag] += 1
            report.add_sample({"id": job_id, "changes": tags})
            if (
                len(report.score_samples) < 8
                and {"score", "salary_display", "date_posted"} & set(tags)
            ):
                report.score_samples.append({
                    "id": job_id,
                    "old_score": job.get("score"),
                    "new_score": row.get("score"),
                    "old_date": job.get("date_posted"),
                    "new_date": row.get("date_posted"),
                    "old_pay": job.get("salary_display") or "N/A",
                    "new_pay": row.get("salary_display"),
                    "date_posted_source": row.get("date_posted_source"),
                })
        company = example_company(job)
        if company and company not in seen_examples:
            seen_examples.add(company)
            report.examples.append({
                "company": company,
                "id": job_id,
                "title": strip_title_marks(str(job.get("title") or "")),
                "before": pay_date_score_snapshot(job),
                "after": pay_date_score_snapshot(row),
            })
        repaired.append(row)
    if [str(job["id"]) for job in jobs] != report.ids:
        raise RuntimeError("id identity changed")
    if [row["id"] for row in repaired] != report.ids:
        raise RuntimeError("repaired id set/order diverged")
    out_payload = dict(payload)
    out_payload["jobs"] = repaired
    out_payload["total_jobs"] = len(repaired)
    report.notes.extend(NOTES)
    return out_payload, report


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assert_source_hash(path: Path, expected: str, when: str) -> None:
    if sha256_file(path) != expected:
        raise RuntimeError(f"jobs_agg.json changed {when}; aborting")


def snapshot_datasets(paths: StorePaths, stamp: str) -> Path:
    paths.backup_dir.mkdir(parents=True, exist_ok=True)
    final = paths.backup_dir / f"repair_{stamp}"
    tmp = paths.backup_dir / f".repair_{stamp}.tmp"
    if final.exists() or tmp.exists():
        raise RuntimeError(f"backup path busy: {final}")
    tmp.mkdir(parents=True, exist_ok=False)
    try:
        for src, name in (
            (paths.jobs, "jobs_agg.json"),
            (paths.tracking, "tracking.json"),
            (paths.applied, "applied_jobs.json"),
        ):
            if src.exists():
                shutil.copy2(src, tmp / name)
        checksums = {item.name: sha256_file(item) for item in tmp.glob("*.json")}
        (tmp / "checksums.json").write_text(
            json.dumps(checksums, indent=2) + "\n", encoding="utf-8"
        )
        os.replace(tmp, final)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return final


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        "w", dir=str(path.parent), delete=False, encoding="utf-8", suffix=".tmp"
    )
    try:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.flush()
        os.fsync(handle.fileno())
        handle.close()
        os.replace(handle.name, path)
    except BaseException:
        handle.close()
        if os.path.exists(handle.name):
            os.unlink(handle.name)
        raise


def scraper_is_locked(lock: Path) -> bool:
    if not lock.exists():
        return False
    try:
        age = datetime.now().timestamp() - lock.stat().st_mtime
    except OSError:
        return True
    return age <= LOCK_MAX_AGE_SEC


def acquire_repair_lock(data_dir: Path) -> Path:
    lock = data_dir / "repair.lock"
    fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        os.write(fd, str(os.getpid()).encode())
    finally:
        os.close(fd)
    return lock


def run_dry_run(paths: StorePaths) -> tuple[dict[str, Any], RepairReport]:
    payload = load_envelope(paths.jobs)
    return repair_envelope(payload, make_processor(paths), "dry-run")


def run_apply(paths: StorePaths) -> tuple[Path, RepairReport]:
    if scraper_is_locked(paths.lock):
        raise RuntimeError(f"scraper lock present: {paths.lock}")
    lock = acquire_repair_lock(paths.jobs.parent)
    try:
        source_hash = sha256_file(paths.jobs)
        payload = load_envelope(paths.jobs)
        assert_source_hash(paths.jobs, source_hash, "during load")
        repaired, report = repair_envelope(payload, make_processor(paths), "apply")
        if scraper_is_locked(paths.lock):
            raise RuntimeError("scraper started during repair; aborting")
        assert_source_hash(paths.jobs, source_hash, "during repair")
        stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
        backup = snapshot_datasets(paths, stamp)
        report.backup = str(backup)
        assert_source_hash(paths.jobs, source_hash, "after backup")
        atomic_write_json(paths.jobs, repaired)
        (backup / "repair_report.json").write_text(
            json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8"
        )
        return backup, report
    finally:
        lock.unlink(missing_ok=True)


def restore_jobs(backup_jobs: Path, dest: Path) -> None:
    atomic_write_json(dest, load_envelope(backup_jobs))


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--rollback", metavar="BACKUP_JOBS_JSON")
    parser.add_argument("--confirm", choices=["apply"], default="")
    parser.add_argument("--jobs", type=Path)
    parser.add_argument("--report", type=Path)
    return parser.parse_args(argv)


def build_paths(args: argparse.Namespace) -> StorePaths:
    paths = default_paths()
    if not args.jobs:
        return paths
    data = args.jobs.parent
    return StorePaths(
        jobs=args.jobs,
        lock=data / "scraper.lock",
        tracking=data / "tracking.json",
        applied=data / "applied_jobs.json",
        backup_dir=data / "backups",
    )


def emit(report: dict[str, Any], path: Optional[Path]) -> None:
    text = json.dumps(report, indent=2) + "\n"
    if path:
        path.write_text(text, encoding="utf-8")
    sys.stdout.write(text)


def main(argv: Optional[list[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    paths = build_paths(args)
    if args.rollback:
        restore_jobs(Path(args.rollback), paths.jobs)
        emit({"mode": "rollback", "restored_from": args.rollback, "dest": str(paths.jobs)}, args.report)
        return 0
    if args.apply:
        if args.confirm != "apply":
            raise SystemExit("Refusing --apply without --confirm apply")
        backup, report = run_apply(paths)
        emit({**report.as_dict(), "backup": str(backup)}, args.report)
        return 0
    _payload, report = run_dry_run(paths)
    emit(report.as_dict(), args.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
