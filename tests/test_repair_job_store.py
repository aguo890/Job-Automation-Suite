from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
APP = ROOT / "job-scraping-app"
for path in (str(SCRIPTS), str(APP)):
    if path not in sys.path:
        sys.path.insert(0, path)

import repair_job_store as repair  # noqa: E402

ANDURIL_RAW = {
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

ASHBY_RAW = {
    "id": "403c9f22-6392-489a-b216-27a02c3863dc",
    "title": "Software Engineer, Core Cloud Engineering",
    "jobUrl": "https://jobs.ashbyhq.com/vultr/403c9f22-6392-489a-b216-27a02c3863dc",
    "location": "Remote",
    "publishedAt": "2026-04-20T22:16:37.112+00:00",
    "descriptionPlain": "Compensation $80,000 - $95,000",
    "compensation": {"compensationTiers": []},
}

PAID_RAW = {
    "id": 99,
    "title": "Dev",
    "absolute_url": "https://job-boards.greenhouse.io/testco/jobs/99?gh_jid=99",
    "location": {"name": "Austin, TX"},
    "content": "Compensation $200,000 per year",
    "first_published": "2026-01-02T00:00:00+00:00",
}


def _job(job_id: str, **overrides) -> dict:
    row = {
        "id": job_id,
        "title": "🔥 Software Engineer",
        "company": "TestCo",
        "location": "Costa Mesa, CA",
        "url": "https://example.com/job",
        "description": "",
        "date_posted": "2026-09-06 07:32 PM",
        "source": "Unknown",
        "score": 100,
        "fetch_date": "2026-09-06T23:32:02.303744+00:00",
        "raw_data": {},
        "status": "Active",
    }
    row.update(overrides)
    return row


def _envelope(jobs: list[dict]) -> dict:
    return {
        "generated_at": "2026-09-06T23:32:04.361715",
        "total_jobs": len(jobs),
        "jobs": jobs,
    }


def _write_store(tmp_path: Path, jobs: list[dict]) -> repair.StorePaths:
    data = tmp_path / "data"
    data.mkdir()
    jobs_path = data / "jobs_agg.json"
    jobs_path.write_text(json.dumps(_envelope(jobs)), encoding="utf-8")
    (data / "tracking.json").write_text("{}", encoding="utf-8")
    (data / "applied_jobs.json").write_text("[]", encoding="utf-8")
    return repair.StorePaths(
        jobs=jobs_path,
        lock=data / "scraper.lock",
        tracking=data / "tracking.json",
        applied=data / "applied_jobs.json",
        backup_dir=data / "backups",
    )


def _repaired_row(tmp_path: Path, job: dict) -> dict:
    paths = _write_store(tmp_path, [job])
    payload, _report = repair.run_dry_run(paths)
    return payload["jobs"][0]


def test_gh_uses_first_published_not_updated_or_crawl(tmp_path: Path):
    job = _job(
        "gh_andurilindustries_5135008007",
        url="https://www.anduril.com/open-roles",
        location="Remote",
        raw_data=ANDURIL_RAW,
        score=150,
    )
    out = _repaired_row(tmp_path, job)
    assert out["id"] == job["id"]
    assert out["fetch_date"] == job["fetch_date"]
    assert out["first_seen"] == job["fetch_date"]
    assert out["date_posted_source"] == "first_published"
    assert out["date_posted"] == out["date_posted_iso"]
    assert str(out["date_posted"]).startswith("2026-01-15")
    assert "2026-09-06" not in str(out["date_posted"])
    assert out["url"].endswith("5135008007?gh_jid=5135008007")
    assert out["location"] == "Costa Mesa, CA"
    assert out["source"] == "greenhouse"
    assert out["salary_min"] == 146000
    assert out["salary_max"] == 194000
    assert out["salary_display"] == "$170k"
    assert "–" not in str(out["salary_display"])
    assert not str(out["title"]).startswith("🔥")
    assert out["status"] == "Active"


def test_ashby_published_at_not_fetch_date(tmp_path: Path):
    job = _job(
        "ashby_vultr_403c9f22-6392-489a-b216-27a02c3863dc",
        raw_data=ASHBY_RAW,
        url="https://jobs.ashbyhq.com/vultr",
    )
    out = _repaired_row(tmp_path, job)
    assert out["date_posted_source"] == "publishedAt"
    assert str(out["date_posted"]).startswith("2026-04-20")
    assert out["fetch_date"] == job["fetch_date"]
    assert out["salary_min"] == 80000
    assert out["source"] == "ashby"


def test_poisoned_date_cleared_without_truthful_source(tmp_path: Path):
    job = _job(
        "gh_testco_1",
        date_posted="2026-09-06 07:32 PM",
        date_posted_source="updated_at",
        raw_data={
            "id": 1,
            "title": "Software Engineer",
            "absolute_url": "https://job-boards.greenhouse.io/testco/jobs/1?gh_jid=1",
            "location": {"name": "Austin, TX"},
            "updated_at": "2026-09-06T20:46:09-04:00",
        },
    )
    out = _repaired_row(tmp_path, job)
    assert out["date_posted"] is None
    assert out["date_posted_iso"] is None
    assert out["date_posted_source"] is None
    assert out["fetch_date"] == job["fetch_date"]


def test_truthful_stored_date_kept_when_raw_has_no_pub(tmp_path: Path):
    iso = "2026-03-01T12:00:00+00:00"
    job = _job(
        "gh_testco_2",
        date_posted=iso,
        date_posted_iso=iso,
        date_posted_source="first_published",
        raw_data={
            "id": 2,
            "title": "Software Engineer",
            "absolute_url": "https://job-boards.greenhouse.io/testco/jobs/2?gh_jid=2",
            "location": {"name": "Austin, TX"},
        },
    )
    out = _repaired_row(tmp_path, job)
    assert str(out["date_posted"]).startswith("2026-03-01")
    assert out["date_posted_source"] == "first_published"


def test_full_rescore_does_not_double_stale_salary_score(tmp_path: Path):
    job = _job(
        "gh_testco_99",
        title="Dev",
        score=2500,
        salary_min=None,
        salary_display="N/A",
        raw_data=PAID_RAW,
        url=PAID_RAW["absolute_url"],
        location="Austin, TX",
    )
    out = _repaired_row(tmp_path, job)
    assert out["salary_display"] == "$200k"
    assert out["salary_min"] == 200000
    assert out["score"] != 2500
    assert out["score"] != 2500 + 200


def test_malformed_raw_kept_unchanged(tmp_path: Path):
    job = _job("gh_broken_1", raw_data={})
    paths = _write_store(tmp_path, [job])
    payload, report = repair.run_dry_run(paths)
    assert payload["jobs"][0]["date_posted"] == job["date_posted"]
    assert payload["jobs"][0]["score"] == 100
    assert report.changes["kept_malformed"] == 1


def test_all_ids_kept_in_original_order(tmp_path: Path):
    jobs = [
        _job("gh_testco_a", raw_data=PAID_RAW, url=PAID_RAW["absolute_url"]),
        _job("missing_prefix_z", raw_data={}),
        _job(
            "ashby_vultr_403c9f22-6392-489a-b216-27a02c3863dc",
            raw_data=ASHBY_RAW,
        ),
    ]
    paths = _write_store(tmp_path, jobs)
    payload, report = repair.run_dry_run(paths)
    assert [row["id"] for row in payload["jobs"]] == [job["id"] for job in jobs]
    assert report.ids == [job["id"] for job in jobs]


def test_missing_raw_date_clears_display_even_if_source_named_truthful(tmp_path: Path):
    job = _job(
        "gh_testco_3",
        date_posted="2026-09-06 07:32 PM",
        date_posted_source="first_published",
        raw_data={
            "id": 3,
            "title": "Software Engineer",
            "absolute_url": "https://job-boards.greenhouse.io/testco/jobs/3?gh_jid=3",
            "location": {"name": "Austin, TX"},
        },
    )
    out = _repaired_row(tmp_path, job)
    assert out["date_posted"] is None
    assert out["date_posted_iso"] is None
    assert out["date_posted_source"] is None


def test_protect_all_unions_listing_ids():
    class Fake:
        def _identity_context(self):
            return {"protected_ids": {"kept"}}

    fake = Fake()
    repair.protect_all(fake, ["a", "b"])
    assert fake._identity_context()["protected_ids"] == {"kept", "a", "b"}


def test_dry_run_does_not_write(tmp_path: Path):
    paths = _write_store(
        tmp_path,
        [_job("gh_andurilindustries_5135008007", raw_data=ANDURIL_RAW)],
    )
    before = paths.jobs.read_text(encoding="utf-8")
    tracking_before = paths.tracking.read_text(encoding="utf-8")
    repair.run_dry_run(paths)
    assert paths.jobs.read_text(encoding="utf-8") == before
    assert paths.tracking.read_text(encoding="utf-8") == tracking_before
    assert not paths.backup_dir.exists()


def test_apply_backups_and_rollback(tmp_path: Path):
    original = [_job("gh_andurilindustries_5135008007", raw_data=ANDURIL_RAW, score=10)]
    paths = _write_store(tmp_path, original)
    tracking_before = paths.tracking.read_bytes()
    applied_before = paths.applied.read_bytes()
    backup, report = repair.run_apply(paths)
    assert report.mode == "apply"
    assert (backup / "jobs_agg.json").exists()
    assert (backup / "tracking.json").exists()
    repaired = json.loads(paths.jobs.read_text(encoding="utf-8"))
    assert repaired["generated_at"] == "2026-09-06T23:32:04.361715"
    assert repaired["jobs"][0]["source"] == "greenhouse"
    assert repaired["jobs"][0]["fetch_date"] == original[0]["fetch_date"]
    assert paths.tracking.read_bytes() == tracking_before
    assert paths.applied.read_bytes() == applied_before
    repair.restore_jobs(backup / "jobs_agg.json", paths.jobs)
    restored = json.loads(paths.jobs.read_text(encoding="utf-8"))
    assert restored["jobs"][0]["source"] == "Unknown"
    assert restored["jobs"][0]["date_posted"] == original[0]["date_posted"]


def test_apply_refuses_lock(tmp_path: Path):
    paths = _write_store(tmp_path, [_job("gh_andurilindustries_1", raw_data=ANDURIL_RAW)])
    paths.lock.write_text("locked at 2099-01-01T00:00:00", encoding="utf-8")
    with pytest.raises(RuntimeError, match="scraper lock"):
        repair.run_apply(paths)
    assert json.loads(paths.jobs.read_text(encoding="utf-8"))["jobs"][0]["source"] == "Unknown"


def test_cli_apply_requires_confirm(tmp_path: Path, capsys):
    paths = _write_store(
        tmp_path, [_job("gh_andurilindustries_5135008007", raw_data=ANDURIL_RAW)]
    )
    with pytest.raises(SystemExit):
        repair.main(["--apply", "--jobs", str(paths.jobs)])
    assert repair.main(["--dry-run", "--jobs", str(paths.jobs)]) == 0
    printed = capsys.readouterr().out
    assert "dry-run" in printed


def test_apply_aborts_on_source_hash_change(tmp_path: Path, monkeypatch):
    original = [_job("gh_andurilindustries_5135008007", raw_data=ANDURIL_RAW, score=10)]
    paths = _write_store(tmp_path, original)
    real = repair.repair_envelope

    def mutated(payload, processor, mode):
        text = json.loads(paths.jobs.read_text(encoding="utf-8"))
        text["jobs"][0]["title"] = "MUTATED"
        paths.jobs.write_text(json.dumps(text), encoding="utf-8")
        return real(payload, processor, mode)

    monkeypatch.setattr(repair, "repair_envelope", mutated)
    with pytest.raises(RuntimeError, match="changed"):
        repair.run_apply(paths)
    assert json.loads(paths.jobs.read_text(encoding="utf-8"))["jobs"][0]["title"] == "MUTATED"
    assert not paths.backup_dir.exists()
