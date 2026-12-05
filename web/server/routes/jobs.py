"""Jobs + tracking API. Business rules for Save/Hide/Status mirror dashboard.py exactly."""
import os
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from utils.data_manager import JobDataService, JOB_DATA_FILE  # noqa: E402  (deps.py wires sys.path)
from config_utils import load_config as load_filtering_config  # noqa: E402

router = APIRouter(prefix="/api", tags=["jobs"])

STATUSES = ("New", "Applied", "Interviewing", "Offer", "Rejected", "Hidden")
Status = Literal["New", "Applied", "Interviewing", "Offer", "Rejected", "Hidden"]
JOB_LIST_FIELDS = [
    "id", "title", "company", "location", "url",
    "date_posted", "date_posted_iso", "score",
    "matched_tiers", "matched_projects", "restriction_data",
    "Season_Display", "description",
    "job_board_url", "careers_page", "enrichment",
    "salary_min", "salary_max", "salary_display",
    "source_active", "source_checked_at",
]


def _optional_bool(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    if isinstance(value, float) and value != value:
        return None
    item = getattr(value, "item", None)
    if not callable(item):
        return None
    try:
        value = item()
    except Exception:
        return None
    return value if isinstance(value, bool) else None


def _payload():
    mtime = os.path.getmtime(JOB_DATA_FILE) if os.path.exists(JOB_DATA_FILE) else None
    return JobDataService.fetch_dashboard_payload(file_mtime=mtime)


@router.get("/jobs")
def list_jobs():
    """All jobs merged with tracking (status/saved/cv), same derivation as dashboard.py."""
    payload = _payload()
    df = payload.get("data")
    tracking = JobDataService.load_tracking()
    jobs = []
    if df is not None and not df.empty:
        cols = [c for c in JOB_LIST_FIELDS if c in df.columns]
        for rec in df[cols].to_dict("records"):
            t = tracking.get(rec["id"], {})
            rec["status"] = t.get("status") or "New"
            rec["saved"] = bool(t.get("saved", False))
            rec["cv_status"] = t.get("cv_status", "Generic")
            rec["resume"] = os.path.basename(t["cv_pdf_path"]) if t.get("cv_pdf_path") else ""
            for k, v in list(rec.items()):
                if isinstance(v, float) and v != v:
                    rec[k] = None
                elif str(v) == "NaT":
                    rec[k] = None
            if "source_active" in rec:
                rec["source_active"] = _optional_bool(rec.get("source_active"))
            jobs.append(rec)
    return {
        "jobs": jobs,
        "total": len(jobs),
        "is_mock": bool(payload.get("is_mock", False)),
        "source": payload.get("source", "Local Disk"),
        "generated_at": payload.get("last_updated"),
    }


@router.get("/meta")
def meta():
    """Sidebar/system-health facts + config flags the dashboard needs."""
    cfg = load_filtering_config() or {}
    restrictions = cfg.get("restrictions", {}) or {}
    return {
        "scraper_running": JobDataService.is_scraper_running(),
        "backup": JobDataService.get_backup_status(),
        "drop_restricted": bool(restrictions.get("drop_restricted", False)),
        "mobility_enabled": bool(restrictions.get("enabled", False)),
    }


class TrackingPatch(BaseModel):
    ids: list[str]
    action: Literal["toggle_save", "hide", "set_status"]
    status: Status | None = None


@router.patch("/tracking")
def patch_tracking(body: TrackingPatch):
    """Apply the same mutations as the dashboard toolbar (toggle save / hide / set status)."""
    if not body.ids:
        raise HTTPException(400, "ids required")
    tracking = JobDataService.load_tracking()
    for job_id in body.ids:
        entry = tracking.setdefault(job_id, {})
        if body.action == "toggle_save":
            entry["saved"] = not entry.get("saved", False)
        elif body.action == "hide":
            entry["status"] = "Hidden"
            entry["saved"] = False
        elif body.action == "set_status":
            if body.status is None:
                raise HTTPException(400, "status required for set_status")
            entry["status"] = body.status
            if body.status in ("Applied", "Interviewing", "Offer"):
                entry["saved"] = True
            if body.status in ("Applied", "Rejected", "Hidden"):
                JobDataService.cleanup_job_drafts(job_id)
    JobDataService.save_tracking_atomically(tracking)
    return {"ok": True, "updated": {i: tracking.get(i, {}) for i in body.ids}}
