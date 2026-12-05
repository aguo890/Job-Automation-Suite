"""Analytics API — the funnel payload behind the Streamlit analytics tab (pages/3_*_Analytics.py).

GET /api/analytics returns ``JobDataService.get_analytics_summary()`` verbatim (memoized on the
combined mtime of jobs_agg.json + tracking.json, exactly like the Streamlit page), coerced to
plain JSON types. Shape:

    {
      "total_scraped": int, "num_saved": int, "num_applied": int,
      "num_interviewing": int, "num_offer": int, "num_rejected": int,
      "sankey_nodes":   [str] * 9,   # fixed order: Total Scraped, Saved, Applied, Interviewing,
                                     # Offer, Unsaved, Not Applied, Rejected, No Response
      "sankey_sources": [int],       # node indices; zero-value links already dropped, so the
      "sankey_targets": [int],       # three lists are parallel and may be empty
      "sankey_values":  [int],
      "company_status": {company: {status: count}},   # tracked (saved or non-New/Hidden) jobs only
      "scores":         [number],    # every job with a non-null score
      "saved_scores":   [number],    # scores of saved jobs still present in jobs_agg.json
      "timeline_data":  [{"date": str, "status": str}],  # date_posted_iso, else date_posted
                                                          # Applied/Interviewing/Offer/Rejected
      "generated_at":   str,         # ISO timestamp of this response (not part of the summary)
    }

Week bucketing, top-15 selection and rate maths stay client-side to mirror the Streamlit page.
"""
import os
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException

from utils.data_manager import JobDataService, JOB_DATA_FILE, TRACKING_FILE  # noqa: E402  (deps.py wires sys.path)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _combined_mtime() -> tuple[float, float]:
    """Cache-busting key: same (jobs, tracking) mtime tuple the Streamlit page passes."""
    t1 = os.path.getmtime(JOB_DATA_FILE) if os.path.exists(JOB_DATA_FILE) else 0
    t2 = os.path.getmtime(TRACKING_FILE) if os.path.exists(TRACKING_FILE) else 0
    return (t1, t2)


def _jsonable(value: Any) -> Any:
    """Recursively coerce numpy/pandas scalars and NaN to plain JSON types."""
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v) for v in value]
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return None if value != value else value
    item = getattr(value, "item", None)  # numpy scalar -> Python scalar
    if callable(item):
        return _jsonable(item())
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


@router.get("")
def analytics_summary() -> dict[str, Any]:
    """Funnel/KPI/chart payload; see module docstring for the exact shape."""
    try:
        summary = JobDataService.get_analytics_summary(file_mtime=_combined_mtime())
    except Exception as exc:  # noqa: BLE001  (st.error/st.stop inside the helper surface here)
        raise HTTPException(500, f"analytics summary failed: {exc}") from exc
    payload = _jsonable(summary)
    payload["generated_at"] = datetime.now(timezone.utc).isoformat()
    return payload
