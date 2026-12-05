"""Import Resume wizard API. Business rules mirror utils/onboarding_ui.py (render_wizard_ui) 1:1.

One deliberate deviation: the Master CV is written through CVOrchestrator.save_master_cv()
(YAML validation + timestamped backup + atomic replace) instead of the wizard's raw
Path.write_text(), per docs/cv/MASTER_CV_CONTRACT.md.

Module is named import_ because `import` is a Python keyword; the URL prefix stays /api/import.
"""
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from onboarding_prompts import (  # noqa: E402  (deps.py wires sys.path; module is Streamlit-free)
    CV_GENERATION_PROMPT, CV_PROMPT_INSTRUCTIONS,
    FILTERING_GENERATION_PROMPT, FILTERING_PROMPT_INSTRUCTIONS,
)
from core.llm_sanitizer import (  # noqa: E402
    merge_filtering_with_defaults, sanitize_llm_payload, validate_cv_yaml, validate_filtering_yaml,
)
from config_utils import BASE_DIR as APP_DIR, FILTERING_PATH, load_user_prefs, save_user_pref, save_yaml_safely  # noqa: E402
from cv_bridge import CVOrchestrator  # noqa: E402  (repo root; deps.py puts it ahead of the app dir)

ROOT_DIR = Path(__file__).resolve().parents[3]

router = APIRouter(prefix="/api/import", tags=["import"])

MASTER_CV_NAME = "Master_CV.yaml"
DEFAULTS_PATH = os.path.join(APP_DIR, "config", "filtering.yaml.example")

EMPTY_CV_MSG = "Master CV field is empty. Paste the YAML from your AI."
EMPTY_FILTER_MSG = "Filtering Config field is empty. Paste the YAML from your AI."


def _master_orchestrator() -> CVOrchestrator:
    """Orchestrator pinned to rendercv/Master_CV.yaml — the wizard always (over)writes that file,
    even when discovery would have picked a differently named CV."""
    orchestrator = CVOrchestrator(base_cv_filename=MASTER_CV_NAME)
    target = orchestrator.root_dir / "rendercv" / MASTER_CV_NAME
    if orchestrator.base_cv_path is None or orchestrator.base_cv_path.name != MASTER_CV_NAME:
        target.parent.mkdir(parents=True, exist_ok=True)
        orchestrator.base_cv_path = target
    return orchestrator


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT_DIR))
    except ValueError:
        return str(path)


def _check(raw: str, validator, label: str, empty_msg: str) -> dict:
    """Per-field validation result. Messages are plain text; the client wraps them in a kind-iconed alert."""
    if not raw or not raw.strip():
        return {"valid": False, "empty": True, "error": empty_msg}
    valid, _data, err = validator(raw)
    if not valid:
        return {"valid": False, "empty": False, "error": f"{label} Error: {err}"}
    return {"valid": True, "empty": False, "error": ""}


# ---------------------------------------------------------------- read-only

@router.get("/prompts")
def prompts() -> dict:
    """The four BYOA wizard texts (source of truth: job-scraping-app/onboarding_prompts.py)."""
    return {
        "cv_instructions": CV_PROMPT_INSTRUCTIONS,
        "cv_prompt": CV_GENERATION_PROMPT,
        "filter_instructions": FILTERING_PROMPT_INSTRUCTIONS,
        "filter_prompt": FILTERING_GENERATION_PROMPT,
    }


@router.get("/status")
def status() -> dict:
    """Sidebar facts: which Master CV file is live, when it changed, and the onboarding flag."""
    orchestrator = _master_orchestrator()
    path = orchestrator.base_cv_path
    exists = bool(path and path.exists())
    mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat() if exists else None
    prefs = load_user_prefs()
    return {
        "master_path": _rel(path) if path else None,
        "master_name": path.name if path else None,
        "master_exists": exists,
        "master_mtime": mtime,
        "show_onboarding": bool(prefs.get("show_onboarding", True)),
    }


# ---------------------------------------------------------------- writes

class WizardPayload(BaseModel):
    cv_yaml: str = ""
    filter_yaml: str = ""


@router.post("/validate")
def validate(body: WizardPayload) -> dict:
    """Live validation for both paste boxes; never writes."""
    return {
        "cv": _check(body.cv_yaml, validate_cv_yaml, "Master CV", EMPTY_CV_MSG),
        "filter": _check(body.filter_yaml, validate_filtering_yaml, "Filtering Config", EMPTY_FILTER_MSG),
    }


@router.post("/save")
def save(body: WizardPayload) -> dict:
    """Validate & Save: sanitize -> save Master CV (validated/backed-up/atomic) -> merge + save
    filtering config -> clear the onboarding flag. Same order as the Streamlit wizard."""
    cv_check = _check(body.cv_yaml, validate_cv_yaml, "Master CV", EMPTY_CV_MSG)
    filter_check = _check(body.filter_yaml, validate_filtering_yaml, "Filtering Config", EMPTY_FILTER_MSG)
    problems = [c["error"] for c in (cv_check, filter_check) if not c["valid"]]
    if problems:
        raise HTTPException(400, " · ".join(problems))

    clean_cv = sanitize_llm_payload(body.cv_yaml)
    _valid, filter_data, _err = validate_filtering_yaml(body.filter_yaml)

    orchestrator = _master_orchestrator()
    before = {p.name for p in orchestrator.backups_dir.glob("*.bak")} if orchestrator.backups_dir.exists() else set()
    result = orchestrator.save_master_cv(clean_cv)
    if not result.get("success"):
        raise HTTPException(400, f"Failed to save Master CV: {result.get('error', 'unknown error')}")
    new_backups = sorted({p.name for p in orchestrator.backups_dir.glob("*.bak")} - before)

    try:
        merged = merge_filtering_with_defaults(filter_data, DEFAULTS_PATH)
        saved = save_yaml_safely(merged, FILTERING_PATH)
    except Exception as exc:  # noqa: BLE001  (surface the same message the wizard shows)
        raise HTTPException(500, f"Failed to save filtering config: {exc}") from exc
    if not saved:
        raise HTTPException(500, "Failed to save filtering config.")

    save_user_pref("show_onboarding", False)
    return {
        "ok": True,
        "master_path": _rel(orchestrator.base_cv_path),
        "master_name": orchestrator.base_cv_path.name,
        "backup_created": new_backups[-1] if new_backups else None,
        "filtering_path": _rel(Path(FILTERING_PATH)),
    }


class PrefsPatch(BaseModel):
    show_onboarding: bool


@router.post("/prefs")
def prefs(body: PrefsPatch) -> dict:
    """"Dismiss Forever" -> persist show_onboarding=false via config_utils.save_user_pref."""
    if not save_user_pref("show_onboarding", body.show_onboarding):
        raise HTTPException(500, "Failed to save preference")
    return {"ok": True, "prefs": load_user_prefs()}
