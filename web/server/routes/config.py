"""Configuration API. Mirrors the Streamlit Configuration page: every write goes through the same
helpers the Streamlit page uses (save_yaml_safely for filtering/companies, yaml.safe_dump for
ai_config.yaml) so both UIs stay consistent.

Deliberate fixes over the Streamlit page (documented in the web README):
- Companies: saving writes ALL companies, not just the status-filtered subset; each row's
  board_url / enrichment are carried over untouched by original index.
- Restrictions: `drop_restricted` survives a save (Streamlit replaced the whole dict).
- Reset data: jobs_agg.json is rewritten atomically (tempfile + os.replace).
"""
import json
import logging
import math
import os
import re
import tempfile
from typing import Any, Literal

import yaml
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from config_utils import (  # noqa: E402  (deps.py wires sys.path)
    COMPANIES_PATH,
    FILTERING_PATH,
    load_companies,
    load_config,
    save_yaml_safely,
)
from utils.smart_filter import RestrictionEngine  # noqa: E402

from ..deps import APP_DIR, ROOT

log = logging.getLogger("web.config")
router = APIRouter(prefix="/api/config", tags=["config"])

AI_CONFIG_PATH = str(APP_DIR / "config" / "ai_config.yaml")
AI_MODELS = ("deepseek-reasoner", "deepseek-chat", "gpt-4o", "gpt-4o-mini")
ATS_OPTIONS = ("greenhouse", "lever", "ashby")
DEFAULT_PROMPT = "You are an expert resume writer..."
_STATUS_RE = re.compile(r"'status':\s*'(\w+)'")


# ----------------------------------------------------------------------------- helpers
def _read_yaml(path: str, cached_loader) -> dict:
    """Fresh read from disk (the Streamlit loader is cached for an hour). Falls back to the
    suite loader so a missing file is still bootstrapped from its .example twin."""
    if not os.path.exists(path):
        return cached_loader() or {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as exc:
        raise HTTPException(500, f"Configuration syntax error in {os.path.basename(path)}: {exc}")
    return data if isinstance(data, dict) else {}


def _save_yaml(data: dict, path: str) -> None:
    if not save_yaml_safely(data, path):
        raise HTTPException(500, f"Failed to save {os.path.basename(path)}")


def _clean_list(values: list[Any] | None) -> list[str]:
    """Same scrub as config_utils.clean_df_list: str(), strip, drop blanks."""
    return [str(v).strip() for v in (values or []) if v is not None and str(v).strip() != ""]


def _jsonable(value: Any) -> Any:
    """NaN -> None, dates -> str; companies.yaml has `.nan` board_urls."""
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _enrichment_status(enrichment: Any) -> str:
    """enrichment is a dict when written by code, but a python-repr string in the shipped file."""
    if isinstance(enrichment, dict):
        return str(enrichment.get("status", "pending"))
    if isinstance(enrichment, str):
        m = _STATUS_RE.search(enrichment)
        if m:
            return m.group(1)
    return "pending"


def _has_env_key() -> bool:
    return bool(os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY"))


# ----------------------------------------------------------------------------- env
@router.get("/env")
def env_flags():
    """Server-side environment facts the page needs. Never returns the key itself."""
    ua = os.getenv("USER_AGENT")
    return {"has_env_key": _has_env_key(), "user_agent_env_override": bool(ua), "user_agent_env": ua or None}


# ----------------------------------------------------------------------------- filtering.yaml
class _Extra(BaseModel):
    model_config = ConfigDict(extra="allow")


class FilteringSection(_Extra):
    max_days_old: int | None = Field(None, ge=1, le=90)
    max_years_experience: int | None = Field(None, ge=0, le=20)
    is_enabled: bool | None = None


class SystemSection(_Extra):
    concurrency_limit: int | None = Field(None, ge=1, le=20)
    request_timeout: int | None = Field(None, ge=5, le=60)
    user_agent: str | None = None


class TitlesSection(_Extra):
    high_priority: list[str] | None = None
    exclude: list[str] | None = None


class LocationsSection(_Extra):
    include: list[str] | None = None
    exclude: list[str] | None = None


class TieredSkills(_Extra):
    tier1: list[str] | None = None
    tier2: list[str] | None = None
    tier3: list[str] | None = None


class RestrictionsSection(_Extra):
    enabled: bool | None = None
    needs_sponsorship: bool | None = None
    no_clearance: bool | None = None
    keywords: list[str] | None = None
    mobility_friendly: list[str] | None = None


class FilteringConfig(_Extra):
    """Full filtering.yaml. Unknown keys pass through untouched (extra='allow')."""
    filtering: FilteringSection | None = None
    system: SystemSection | None = None
    titles: TitlesSection | None = None
    locations: LocationsSection | None = None
    tiered_skills: TieredSkills | None = None
    restrictions: RestrictionsSection | None = None
    penalty_skills: list[str] | None = None
    title_blocklist: list[str] | None = None


_LIST_PATHS = (
    ("titles", "high_priority"), ("titles", "exclude"), ("locations", "include"), ("locations", "exclude"),
    ("tiered_skills", "tier1"), ("tiered_skills", "tier2"), ("tiered_skills", "tier3"),
    ("restrictions", "keywords"), ("restrictions", "mobility_friendly"),
    ("penalty_skills",), ("title_blocklist",),
)


def _scrub_lists(cfg: dict) -> dict:
    for path in _LIST_PATHS:
        node = cfg
        for key in path[:-1]:
            node = node.get(key) if isinstance(node, dict) else None
            if node is None:
                break
        if isinstance(node, dict) and isinstance(node.get(path[-1]), list):
            node[path[-1]] = _clean_list(node[path[-1]])
    return cfg


def _ordered_like(validated: Any, original: Any) -> Any:
    """Re-apply the caller's key order to a model dump so the YAML keeps the file's layout
    (pydantic emits declared fields first, which would reshuffle sections on every save)."""
    if isinstance(validated, dict) and isinstance(original, dict):
        out = {k: _ordered_like(validated[k], original[k]) for k in original if k in validated}
        out.update({k: v for k, v in validated.items() if k not in out})
        return out
    return validated


@router.get("/filtering")
def get_filtering():
    return _jsonable(_read_yaml(FILTERING_PATH, load_config))


@router.put("/filtering")
def put_filtering(raw: dict[str, Any]):
    """Replace filtering.yaml with the given dict (the page sends load -> mutate -> save, like
    the Streamlit forms). Numeric ranges are enforced by the model above."""
    try:
        body = FilteringConfig.model_validate(raw)
    except ValidationError as exc:
        raise HTTPException(422, json.loads(exc.json(include_url=False)))
    cfg = _scrub_lists(_ordered_like(body.model_dump(exclude_unset=True), raw))
    if "tiered_skills" in cfg:
        cfg.pop("preferred_skills", None)  # legacy key retired once tiers exist (Streamlit does the same)
    _save_yaml(cfg, FILTERING_PATH)
    return _jsonable(_read_yaml(FILTERING_PATH, load_config))


# ----------------------------------------------------------------------------- companies.yaml
class CompanyRow(BaseModel):
    idx: int | None = Field(None, alias="_idx", ge=0)
    name: str
    ats: Literal["greenhouse", "lever", "ashby"]
    board_token: str | None = None
    job_board_url: str | None = None
    careers_page: str | None = None
    model_config = ConfigDict(populate_by_name=True)


class CompaniesPayload(BaseModel):
    companies: list[CompanyRow]
    target_companies: list[str] = []
    exclude_companies: list[str] = []


def _company_view(idx: int, rec: dict) -> dict:
    return {
        "_idx": idx,
        "name": rec.get("name"),
        "ats": rec.get("ats"),
        "board_token": _jsonable(rec.get("board_token")),
        "job_board_url": _jsonable(rec.get("job_board_url")),
        "careers_page": _jsonable(rec.get("careers_page")),
        "status": _enrichment_status(rec.get("enrichment")),
    }


@router.get("/companies")
def get_companies():
    cfg = _read_yaml(COMPANIES_PATH, load_companies)
    companies = [c for c in (cfg.get("companies") or []) if isinstance(c, dict)]
    return {
        "companies": [_company_view(i, c) for i, c in enumerate(companies)],
        "target_companies": _jsonable(cfg.get("target_companies") or []),
        "exclude_companies": _jsonable(cfg.get("exclude_companies") or []),
        "ats_options": list(ATS_OPTIONS),
    }


@router.put("/companies")
def put_companies(body: CompaniesPayload):
    """Rows carry `_idx` (position in the file at load time); the original record is copied and
    only the editable columns are overlaid, so board_url / enrichment survive verbatim."""
    cfg = _read_yaml(COMPANIES_PATH, load_companies)
    originals = [c for c in (cfg.get("companies") or []) if isinstance(c, dict)]
    merged: list[dict] = []
    for row in body.companies:
        name = row.name.strip()
        if not name:
            continue  # Streamlit drops nameless rows too
        rec = dict(originals[row.idx]) if row.idx is not None and row.idx < len(originals) else {}
        rec["name"] = name
        rec["ats"] = row.ats
        for key in ("board_token", "job_board_url", "careers_page"):
            val = getattr(row, key)
            rec[key] = val.strip() if isinstance(val, str) and val.strip() else None
        merged.append(rec)
    cfg["companies"] = merged
    cfg["target_companies"] = _clean_list(body.target_companies)
    cfg["exclude_companies"] = _clean_list(body.exclude_companies)
    _save_yaml(cfg, COMPANIES_PATH)
    return get_companies()


# ----------------------------------------------------------------------------- ai_config.yaml
class AiConfig(BaseModel):
    model: Literal["deepseek-reasoner", "deepseek-chat", "gpt-4o", "gpt-4o-mini"]
    base_prompt: str = DEFAULT_PROMPT
    temperature: float = Field(0.7, ge=0.0, le=1.0)
    max_tokens: int = Field(2000, ge=100, le=4000)


def _load_ai_config() -> dict:
    if not os.path.exists(AI_CONFIG_PATH):
        return {}
    try:
        with open(AI_CONFIG_PATH, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception:  # noqa: BLE001  (Streamlit page swallows this too)
        return {}


@router.get("/ai")
def get_ai():
    """Non-sensitive AI settings + whether a key exists in the server environment.
    The key itself is never returned; the browser keeps its own copy in sessionStorage."""
    cfg = _load_ai_config()
    return {
        "model": cfg.get("model"),
        "models": list(AI_MODELS),
        "base_prompt": cfg.get("base_prompt", DEFAULT_PROMPT),
        "temperature": cfg.get("temperature", 0.7),
        "max_tokens": cfg.get("max_tokens", 2000),
        "has_env_key": _has_env_key(),
    }


@router.put("/ai")
def put_ai(body: AiConfig):
    # Same writer as the Streamlit page (yaml.safe_dump, default sort_keys) so the file layout is identical.
    data = {"model": body.model, "base_prompt": body.base_prompt, "temperature": body.temperature, "max_tokens": body.max_tokens}
    try:
        os.makedirs(os.path.dirname(AI_CONFIG_PATH), exist_ok=True)
        with open(AI_CONFIG_PATH, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, default_flow_style=False)
    except OSError as exc:
        raise HTTPException(500, f"Failed to save AI configuration: {exc}")
    return get_ai()


# ----------------------------------------------------------------------------- restrictions sandbox
class RestrictionTest(BaseModel):
    text: str
    restrictions: RestrictionsSection | None = None  # unsaved form values, like the Streamlit sandbox


# RestrictionEngine prefixes `reason` with a colored-circle marker; the client draws the icon from
# mobility_status instead. Code points are escaped so this module stays emoji-free.
_LEADING_EMOJI = re.compile("^[\U0001F000-\U0001FAFF\u2600-\u27BF]\uFE0F?\\s*")


def _plain_reason(reason: Any) -> str | None:
    if not isinstance(reason, str):
        return None
    return _LEADING_EMOJI.sub("", reason, count=1)


@router.post("/restrictions/test")
def test_restrictions(body: RestrictionTest):
    if not body.text.strip():
        raise HTTPException(400, "Please paste a description to test.")
    if body.restrictions is not None:
        re_cfg = body.restrictions.model_dump(exclude_unset=True)
    else:
        re_cfg = _read_yaml(FILTERING_PATH, load_config).get("restrictions") or {}
    re_cfg["keywords"] = _clean_list(re_cfg.get("keywords"))
    re_cfg["mobility_friendly"] = _clean_list(re_cfg.get("mobility_friendly"))
    res = RestrictionEngine(re_cfg).analyze(body.text)
    return {"mobility_status": res["mobility_status"], "reason": _plain_reason(res.get("reason")), "restricted": res["restricted"], "friendly": res["friendly"]}


# ----------------------------------------------------------------------------- reset data
def _atomic_json_write(path: str, payload: dict) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".jobs_agg.", suffix=".tmp", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


@router.post("/reset-data")
def reset_data(dry_run: bool = Query(False)):
    """Erase scraping history but keep jobs that tracking.json marks saved or non-New.
    Same rule/paths as the Streamlit Danger Zone; `dry_run=true` only reports the counts."""
    submodule_file = str(APP_DIR / "data" / "jobs_agg.json")
    root_file = str(ROOT / "data" / "jobs_agg.json")
    tracking_file = str(ROOT / "data" / "tracking.json")
    if not os.path.exists(tracking_file):
        tracking_file = str(APP_DIR / "data" / "tracking.json")

    tracked_ids: set[str] = set()
    if os.path.exists(tracking_file):
        try:
            with open(tracking_file, "r", encoding="utf-8") as f:
                for jid, tdata in (json.load(f) or {}).items():
                    if isinstance(tdata, dict) and (tdata.get("saved", False) or tdata.get("status", "New") != "New"):
                        tracked_ids.add(jid)
        except (json.JSONDecodeError, OSError) as exc:
            log.warning("tracking.json unreadable during reset: %s", exc)

    files = []
    for path in (submodule_file, root_file):
        if not os.path.exists(path):
            continue
        all_jobs: list = []
        try:
            with open(path, "r", encoding="utf-8") as f:
                all_jobs = (json.load(f) or {}).get("jobs", []) or []
        except (json.JSONDecodeError, OSError) as exc:
            log.warning("%s unreadable during reset (will be reset to preserved-only): %s", path, exc)
        preserved = [j for j in all_jobs if isinstance(j, dict) and j.get("id") in tracked_ids]
        if not dry_run:
            try:
                _atomic_json_write(path, {"jobs": preserved, "total_jobs": len(preserved), "generated_at": "Unknown"})
            except OSError as exc:
                raise HTTPException(500, f"Failed to clear data: {exc}")
        files.append({"path": os.path.relpath(path, ROOT), "before": len(all_jobs), "after": len(preserved)})

    if files and not dry_run:
        try:
            import streamlit as st
            st.cache_data.clear()
        except Exception:  # noqa: BLE001  (cache clear is best-effort outside a Streamlit session)
            pass
    return {"cleared": bool(files), "dry_run": dry_run, "preserved": len(tracked_ids), "files": files}
