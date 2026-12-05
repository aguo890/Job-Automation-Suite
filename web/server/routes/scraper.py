"""Scraper API. Mirrors the legacy Streamlit Scraper page (pages/2_*_Scraper.py): spawn main.py as a
subprocess, stream its stdout, read the --output JSON, log the run through JobDataService.log_scrape_run.

Stream protocol (newline-delimited JSON, one object per line):
  {"type": "log",  "line": "<one stdout line>"}
  {"type": "done", "result": {"status", "ingested", "processed", "jobs_found", "duration_seconds"}}
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from utils.data_manager import JobDataService, LOCK_FILE  # noqa: E402  (deps.py wires sys.path)

from ..deps import APP_DIR

router = APIRouter(prefix="/api/scraper", tags=["scraper"])

BUSY_DETAIL = "A scraping run is currently in progress (Global Lock active)."
FINISHED_RUN_TTL = 600  # seconds a completed run stays streamable after it finishes


@dataclass
class Run:
    id: str
    process: subprocess.Popen
    output_file: str
    started_at: float = field(default_factory=time.time)
    lines: list[str] = field(default_factory=list)
    result: dict | None = None
    finished_at: float | None = None
    done: threading.Event = field(default_factory=threading.Event)

    @property
    def active(self) -> bool:
        return not self.done.is_set()


RUNS: dict[str, Run] = {}
_RUNS_LOCK = threading.Lock()


def _active_run() -> Run | None:
    with _RUNS_LOCK:
        return next((r for r in RUNS.values() if r.active), None)


def _prune_finished() -> None:
    now = time.time()
    with _RUNS_LOCK:
        for rid in [r.id for r in RUNS.values() if r.finished_at and now - r.finished_at > FINISHED_RUN_TTL]:
            RUNS.pop(rid, None)


def _pump(run: Run) -> None:
    """Reader thread: drain stdout line by line, then finalize exactly once (parse result, log history)."""
    try:
        for line in iter(run.process.stdout.readline, ""):
            run.lines.append(line.rstrip("\n"))
        run.process.stdout.close()
        run.process.wait()
        try:
            with open(run.output_file, "r", encoding="utf-8") as f:
                result = json.load(f)
        except Exception:  # noqa: BLE001  (same fallback as the Streamlit page)
            result = {"status": "Failed to parse CLI output", "jobs_found": 0, "duration_seconds": 0}
        if os.path.exists(run.output_file):
            os.remove(run.output_file)
        JobDataService.log_scrape_run(
            jobs_found=result.get("processed", 0),
            duration_seconds=result.get("duration_seconds", 0),
            status=result.get("status", "Unknown"),
        )
        run.result = {
            "status": str(result.get("status", "Unknown")),
            "ingested": int(result.get("ingested", 0) or 0),
            "processed": int(result.get("processed", 0) or 0),
            "jobs_found": int(result.get("jobs_found", 0) or 0),
            "duration_seconds": float(result.get("duration_seconds", 0) or 0),
        }
    except Exception as exc:  # noqa: BLE001
        run.result = {"status": f"Failed: {exc}", "ingested": 0, "processed": 0, "jobs_found": 0, "duration_seconds": 0.0}
    finally:
        run.finished_at = time.time()
        run.done.set()


def _lock_since() -> str | None:
    """ISO timestamp the global lock was taken (main.py writes 'locked at <iso>'); mtime fallback."""
    if not LOCK_FILE.exists():
        return None
    try:
        content = LOCK_FILE.read_text().strip()
        if content.startswith("locked at "):
            return content.removeprefix("locked at ")
        return datetime.fromtimestamp(os.path.getmtime(LOCK_FILE)).isoformat()
    except OSError:
        return None


class RunRequest(BaseModel):
    companies: str | None = Field(default=None, max_length=2000, description="Comma-separated subset; omit for all")


@router.get("/status")
def status():
    """Global lock state (same 15-min zombie rule as the page) + the in-process run, if any."""
    _prune_finished()
    active = _active_run()
    return {
        "running": JobDataService.is_scraper_running() or active is not None,
        "lock_since": _lock_since(),
        "active_run_id": active.id if active else None,
    }


@router.get("/history")
def history():
    """Scrape history newest-first, from JobDataService.get_scrape_history_df."""
    df = JobDataService.get_scrape_history_df()
    runs = [] if df.empty else df.to_dict("records")
    for r in runs:
        r["duration_seconds"] = float(r.get("duration_seconds") or 0)
        r["jobs_found"] = int(r.get("jobs_found") or 0)
    return {"runs": runs, "total": len(runs)}


@router.post("/run", status_code=202)
def start_run(body: RunRequest):
    """Spawn `python -u main.py --output <tmp>.json` in job-scraping-app. One run at a time."""
    _prune_finished()
    if _active_run() is not None or JobDataService.is_scraper_running():
        raise HTTPException(409, BUSY_DETAIL)
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        output_file = tmp.name
    cmd = [sys.executable, "-u", "main.py", "--output", output_file]
    companies = (body.companies or "").strip()
    if companies:
        cmd += ["--companies", companies]
    process = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
        encoding="utf-8", errors="replace", cwd=str(APP_DIR),
    )
    run = Run(id=uuid.uuid4().hex, process=process, output_file=output_file)
    with _RUNS_LOCK:
        RUNS[run.id] = run
    threading.Thread(target=_pump, args=(run,), name=f"scrape-{run.id[:8]}", daemon=True).start()
    return {"run_id": run.id, "companies": companies or None}


@router.get("/run/{run_id}/stream")
async def stream_run(run_id: str):
    """NDJSON stream: replays buffered lines, follows live output, ends with a single `done` event."""
    run = RUNS.get(run_id)
    if run is None:
        raise HTTPException(404, "Unknown run id")

    async def gen():
        i = 0
        while True:
            while i < len(run.lines):
                yield json.dumps({"type": "log", "line": run.lines[i]}) + "\n"
                i += 1
            if run.done.is_set() and i >= len(run.lines):
                yield json.dumps({"type": "done", "result": run.result}) + "\n"
                return
            await asyncio.sleep(0.1)

    return StreamingResponse(gen(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
