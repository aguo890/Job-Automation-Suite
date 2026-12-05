from __future__ import annotations

import json
import sys
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
APP = ROOT / "job-scraping-app"
for path in (str(SCRIPTS), str(APP)):
    if path not in sys.path:
        sys.path.insert(0, path)

import verify_live_scraping as audit  # noqa: E402

GH = audit.BoardSpec(
    "Anduril",
    "greenhouse",
    "andurilindustries",
    "https://boards-api.greenhouse.io/v1/boards/andurilindustries/jobs"
    "?content=true&pay_transparency=true",
)
ASHBY = audit.BoardSpec(
    "Vultr",
    "ashby",
    "vultr",
    "https://api.ashbyhq.com/posting-api/job-board/vultr?includeCompensation=true",
    "https://jobs.ashbyhq.com/vultr",
)
LEVER = audit.BoardSpec(
    "Shield AI",
    "lever",
    "shieldai",
    "https://api.lever.co/v0/postings/shieldai",
)

ANDURIL_JOB = {
    "id": 5135008007,
    "title": "Software Engineer",
    "absolute_url": "https://www.anduril.com/open-roles",
    "location": {"name": "Costa Mesa, CA"},
    "content": (
        "&lt;div class=&quot;title&quot;&gt;US Salary Range&lt;/div&gt;"
        "&lt;div class=&quot;pay-range&quot;&gt;&lt;span&gt;$146,000&lt;/span&gt;"
        "&lt;span class=&quot;divider&quot;&gt;&amp;mdash;&lt;/span&gt;"
        "&lt;span&gt;$194,000 USD&lt;/span&gt;&lt;/div&gt;"
    ),
    "first_published": "2026-01-15T12:00:00-08:00",
    "updated_at": "2026-09-06T20:46:09-04:00",
}
SENIOR_JOB = {
    **ANDURIL_JOB,
    "id": 1,
    "title": "Senior Recruiter",
    "first_published": "2026-09-05T00:00:00+00:00",
}
ANDURIL_TITLE_EXCLUDED = {
    **ANDURIL_JOB,
    "title": "Warfighter Systems - Senior Technical Writer",
}
VULTR_JOB = {
    "id": "403c9f22-6392-489a-b216-27a02c3863dc",
    "title": "Software Engineer, Core Cloud Engineering",
    "jobUrl": "https://jobs.ashbyhq.com/vultr/403c9f22-6392-489a-b216-27a02c3863dc",
    "location": "Remote",
    "publishedAt": "2026-04-20T22:16:37.112+00:00",
    "descriptionPlain": "Compensation $80,000 - $95,000",
    "compensation": {"compensationTiers": []},
}
LEVER_RANGE_JOB = {
    "id": "lever-range-1",
    "text": "Software Engineer",
    "hostedUrl": "https://jobs.lever.co/shieldai/lever-range-1",
    "categories": {"location": "Dallas, Texas"},
    "descriptionPlain": "Great team. No numbers here.",
    "createdAt": 1708336800000,
    "salaryRange": {
        "min": 120000,
        "max": 150000,
        "currency": "USD",
        "interval": "per-year-salary",
    },
}
LEVER_HOURLY_JOB = {
    **LEVER_RANGE_JOB,
    "id": "lever-hourly-1",
    "hostedUrl": "https://jobs.lever.co/shieldai/lever-hourly-1",
    "salaryRange": {
        "min": 40,
        "max": 63,
        "currency": "USD",
        "interval": "per-hour-wage",
    },
}
CAPTURE_DIR = Path("/tmp/live_scrape_verify_qv6l7bkz")
ANDURIL_ENGINEERING = (
    (5125189007, "C++ Mission Software Engineer, Mission Autonomy", 166000, 220000),
    (5038031007, "Controls Engineer, Manufacturing Automation", 129000, 171000),
    (5224716007, "Embedded Firmware Engineer", 166000, 220000),
)


def test_opt_in_without_flags_exits() -> None:
    assert audit.main([]) == 2


def test_protected_mapping_keeps_banned_title() -> None:
    payload = {"jobs": [ANDURIL_JOB, SENIOR_JOB]}
    ids = {audit.mapped_id(GH, job) for job in payload["jobs"]}
    mapped = audit.map_jobs_sync(GH, payload, ids)
    accepted = audit.map_jobs_sync(GH, payload, set())
    mapped_ids = {job["id"] for job in mapped}
    accepted_ids = {job["id"] for job in accepted}
    senior_id = audit.mapped_id(GH, SENIOR_JOB)
    assert senior_id in mapped_ids
    assert senior_id not in accepted_ids
    assert senior_id not in (ids - mapped_ids)


def test_filter_reasons_are_not_scraper_misses() -> None:
    old_open = {
        **ANDURIL_JOB,
        "id": 2,
        "title": "Software Engineer",
        "first_published": "2019-01-01T00:00:00+00:00",
    }
    foreign = {
        **ANDURIL_JOB,
        "id": 3,
        "title": "Software Engineer",
        "location": {"name": "Singapore"},
        "first_published": "2026-09-05T00:00:00+00:00",
    }
    payload = {"jobs": [old_open, foreign, SENIOR_JOB]}
    ids = {audit.mapped_id(GH, job) for job in payload["jobs"]}
    mapped = audit.map_jobs_sync(GH, payload, ids)
    live_mapped = audit.map_jobs_sync(GH, payload, set())
    live_ids = {job["id"] for job in live_mapped}
    misses = ids - {job["id"] for job in mapped}
    assert misses == set()
    old_id = audit.mapped_id(GH, old_open)
    foreign_id = audit.mapped_id(GH, foreign)
    senior_id = audit.mapped_id(GH, SENIOR_JOB)
    reasons_live = {job["id"]: audit.classify_exclusion(job, live=True) for job in mapped}
    reasons_cfg = {job["id"]: audit.classify_exclusion(job, live=False) for job in mapped}
    assert reasons_live[old_id] is None
    assert reasons_cfg[old_id] == "age"
    assert reasons_live[foreign_id] == "location"
    assert reasons_live[senior_id] == "title"
    assert old_id in live_ids
    assert foreign_id not in live_ids
    assert senior_id not in live_ids
    assert audit.count_exclusions(mapped, live=True) == {
        "age": 0,
        "title": 1,
        "location": 1,
    }


def test_anduril_5135008007_protected_despite_title_exclusion() -> None:
    payload = {"jobs": [ANDURIL_TITLE_EXCLUDED]}
    job_id = audit.mapped_id(GH, ANDURIL_TITLE_EXCLUDED)
    mapped = audit.map_jobs_sync(GH, payload, {job_id})
    live_mapped = audit.map_jobs_sync(GH, payload, set())
    assert [job["id"] for job in mapped] == [job_id]
    assert "5135008007" in mapped[0]["id"]
    assert audit.classify_exclusion(mapped[0], live=True) == "title"
    assert live_mapped == []
    assert audit.check_anduril_protected(mapped) == []


def test_non_live_caller_still_applies_max_days() -> None:
    old_open = {
        **ANDURIL_JOB,
        "title": "Software Engineer",
        "first_published": "2019-01-01T00:00:00+00:00",
    }
    mapped = audit.map_jobs_sync(GH, {"jobs": [old_open]}, {audit.mapped_id(GH, old_open)})
    assert audit.classify_exclusion(mapped[0], live=False) == "age"
    assert audit.classify_exclusion(mapped[0], live=True) is None


def test_anduril_url_is_job_specific_not_open_roles() -> None:
    mapped = audit.map_jobs_sync(GH, {"jobs": [ANDURIL_JOB]}, {audit.mapped_id(GH, ANDURIL_JOB)})
    url = mapped[0]["url"]
    assert audit.url_is_identity(url, "5135008007")
    assert "5135008007" in url
    assert not url.rstrip("/").endswith("open-roles")


def test_dates_use_first_published_not_updated_at() -> None:
    mapped = audit.map_jobs_sync(GH, {"jobs": [ANDURIL_JOB]}, {audit.mapped_id(GH, ANDURIL_JOB)})
    failures = audit.check_dates(GH, mapped)
    assert failures == []
    assert mapped[0]["date_posted_source"] == "first_published"
    assert "2026-09-06" not in (mapped[0]["date_posted"] or "")


def test_lever_extracts_yearly_and_hourly_ranges() -> None:
    yearly = audit.map_jobs_sync(
        LEVER, [LEVER_RANGE_JOB], {audit.mapped_id(LEVER, LEVER_RANGE_JOB)}
    )
    hourly = audit.map_jobs_sync(
        LEVER, [LEVER_HOURLY_JOB], {audit.mapped_id(LEVER, LEVER_HOURLY_JOB)}
    )
    yearly_pay = audit.extract_salary(yearly[0])
    hourly_pay = audit.extract_salary(hourly[0])
    assert audit.lever_range(yearly[0]["raw_data"]) == (120000, 150000)
    assert (yearly_pay["min"], yearly_pay["max"]) == (120000, 150000)
    assert audit.lever_range(hourly[0]["raw_data"]) == (83200, 131040)
    assert (hourly_pay["min"], hourly_pay["max"]) == (83200, 131040)
    assert audit.lever_range_mismatches(yearly + hourly) == []


def test_lever_salary_range_mismatch_detector_uses_monkeypatch(monkeypatch) -> None:
    mapped = audit.map_jobs_sync(
        LEVER, [LEVER_RANGE_JOB], {audit.mapped_id(LEVER, LEVER_RANGE_JOB)}
    )
    assert audit.lever_range(mapped[0]["raw_data"]) == (120000, 150000)
    monkeypatch.setattr(
        audit,
        "extract_salary",
        lambda _job: {"min": None, "max": None, "mid": None, "display": "N/A"},
    )
    mismatches = audit.lever_range_mismatches(mapped)
    assert mismatches
    assert mismatches[0]["salaryRange"] == {"min": 120000, "max": 150000}


def test_anduril_engineering_pay_and_canonical_url() -> None:
    payload = json.loads((CAPTURE_DIR / "anduril.json").read_text(encoding="utf-8"))
    by_id = {job["id"]: job for job in payload["jobs"]}
    for raw_id, title, low, high in ANDURIL_ENGINEERING:
        raw = by_id[raw_id]
        blob = unescape(str(raw.get("content") or ""))
        assert title.strip() == (raw.get("title") or "").strip()
        assert f"{low:,}" in blob
        assert f"{high:,}" in blob
        mapped = audit.map_jobs_sync(GH, {"jobs": [raw]}, {audit.mapped_id(GH, raw)})
        pay = audit.extract_salary(mapped[0])
        assert (pay["min"], pay["max"]) == (low, high)
        url = mapped[0]["url"]
        assert audit.url_is_identity(url, str(raw_id))
        assert str(raw_id) in url
        assert not url.rstrip("/").endswith("open-roles")


def test_required_vultr_pay_and_unknown_bedrock(tmp_path: Path) -> None:
    bedrock = {
        "id": "337d1dc5-dd23-4fe3-b38a-32349d654c31",
        "title": "Software Engineer",
        "jobUrl": "https://jobs.ashbyhq.com/bedrock-robotics/337d1dc5-dd23-4fe3-b38a-32349d654c31",
        "location": "Remote",
        "publishedAt": "2026-04-20T22:16:37.112+00:00",
        "descriptionPlain": (
            "In just two years, we've raised $350M and achieved the first "
            "fully autonomous excavator deployments in construction."
        ),
        "compensation": {"compensationTiers": []},
    }
    spec = audit.BoardSpec(
        "Bedrock Robotics",
        "ashby",
        "bedrock-robotics",
        "https://api.ashbyhq.com/posting-api/job-board/bedrock-robotics",
        "https://jobs.ashbyhq.com/bedrock-robotics",
    )
    vultr_mapped = audit.map_jobs_sync(
        ASHBY, {"jobs": [VULTR_JOB]}, {audit.mapped_id(ASHBY, VULTR_JOB)}
    )
    bedrock_mapped = audit.map_jobs_sync(spec, {"jobs": [bedrock]}, {audit.mapped_id(spec, bedrock)})
    captured = [
        audit.CapturedBoard(ASHBY, ASHBY.list_url, audit.utc_now(), 200, {"jobs": [VULTR_JOB]}),
        audit.CapturedBoard(spec, spec.list_url, audit.utc_now(), 200, {"jobs": [bedrock]}),
    ]
    failures = audit.check_required_pay(
        captured,
        {"Vultr": vultr_mapped, "Bedrock Robotics": bedrock_mapped},
    )
    salary_fails = [item for item in failures if item.code == "salary"]
    assert salary_fails == []


def test_persist_twice_keeps_pay_source_date(tmp_path: Path) -> None:
    mapped = audit.map_jobs_sync(GH, {"jobs": [ANDURIL_JOB]}, {audit.mapped_id(GH, ANDURIL_JOB)})
    first, second = audit.persist_twice(mapped, tmp_path)
    assert first and second
    assert audit.persist_failures(first, second) == []
    row = first[0]
    assert row["salary_min"] == 146000
    assert row["salary_max"] == 194000
    assert row["source"] == "greenhouse"
    assert row["date_posted_source"] == "first_published"
    assert row["date_posted"]
    assert (tmp_path / "run1" / "jobs_agg.json").exists()
    assert (tmp_path / "run2" / "jobs_agg.json").exists()
    production = APP / "data" / "jobs_agg.json"
    assert production != tmp_path / "run1" / "jobs_agg.json"
