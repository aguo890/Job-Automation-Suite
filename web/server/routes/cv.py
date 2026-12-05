"""CV Editor API. Business rules mirror the Streamlit page job-scraping-app/pages/4_*_CV_Editor.py 1:1.

Master CV writes go ONLY through CVOrchestrator.save_master_cv() / set_master_theme()
(docs/cv/MASTER_CV_CONTRACT.md). RenderCV calls chdir(), so renders are serialized.
"""
import contextlib
import io
import json
import os
import queue
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Iterator, Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from utils.data_manager import JobDataService, JOB_DATA_FILE  # noqa: E402  (deps.py wires sys.path)
from cv_bridge import CVOrchestrator, person_name_from_yaml, resume_download_name  # noqa: E402

try:
    import ai_tailor  # noqa: E402
except Exception:  # noqa: BLE001  (missing openai/dotenv etc. only disables Auto-Tailor)
    ai_tailor = None

router = APIRouter(prefix="/api/cv", tags=["cv"])

RENDER_LOCK = threading.Lock()  # render_from_content() chdir()s; never run two at once
THEMES = ("classic", "sb2nov", "moderncv", "engineeringresumes", "engineeringclassic")
Theme = Literal["classic", "sb2nov", "moderncv", "engineeringresumes", "engineeringclassic"]

SPECIAL_JOBS = {
    "master_cv": {"id": "master_cv", "company": "[SYSTEM] MASTER RECORD", "title": "Base CV", "is_master": True},
    "playground": {"id": "playground", "company": "[SYSTEM] PLAYGROUND", "title": "Scratch Pad", "is_playground": True},
}

# Source of truth: AI_PROMPT_GUIDE_TEXT in job-scraping-app/pages/4_*_CV_Editor.py (copied verbatim;
# that module runs Streamlit at import time so it cannot be imported here). Keep both in sync.
AI_PROMPT_GUIDE_TEXT = """**Role:** Act as a ruthless Executive Recruiter and Resume Strategist who specializes in placing candidates in top-tier tech and business roles.

**Goal:** Rewrite my resume to ensure I get an interview. Optimize for both the ATS and the human recruiter who spends 6 seconds scanning.

**Philosophy:** Maximum Impact, Zero Fluff. Frame every experience in the most impressive light possible without fabricating facts that will fail a background check.

**CRITICAL INPUT RULES:**
- My **Master CV YAML** is a long multi-angle *capability inventory* — REFRAME + SELECT; do not dump every bullet.
- Master is the ONLY source of claims about *me* (companies, titles, work done, metrics).
- Use web search for company/role market truth. Never invent that I used a tool just because research found it.

**Instructions:**

**PHASE 0: INFORMATION GATHERING (DO THIS FIRST — USE WEB SEARCH)**
Do not draft the resume yet. Research *more than the JD*. JDs often omit real stack, tools, domain, and what the team actually needs.

Using web search, gather and write a short **Role Intelligence Brief**:
1. **Company context:** product domain, stage, engineering culture, relevant recent news.
2. **What they actually use:** tech stack, infra, tools, protocols, platforms (careers pages, engineering blogs, talks, GitHub, job postings for *similar* roles, levels.fyi/team posts, vendor case studies).
3. **What this role needs:** hard skills, domain knowledge, soft signals (ownership, on-call, OT/field, etc.) beyond keyword lists in the JD.
4. **JD gaps:** list skills/tools that appear in market signals but are *missing or vague* in the pasted JD.
5. **Priority keywords:** Top 8–12 hard skills/terms ranked by (a) explicit in JD, then (b) strongly supported by research.

Sources: prefer primary/recent signals. Note uncertainty. If search is unavailable, say so and proceed from JD only.

**PHASE 1: THE STRATEGY**
Combine the JD + Role Intelligence Brief. Identify the top 5 Hard Skills/Keywords that should *anchor* the resume (must be honest against Master).
Pick 1–2 **angles** from my Master (e.g. backend, OT/controls, infra, 0→1 product, cross-team speed) that best match this role. State what you will emphasize vs de-emphasize.

**PHASE 2: DRAFTING RULES**
1. **THE VISUAL ANCHORING RULE:**
   Apply bold formatting (`**like this**`) strictly to:
   - ALL Metrics & Numbers (e.g., **20%**, **$1.5M**, **50+ users**).
   - Hard Skills & Tech Stack matching the JD/research *when Master supports them*.
   - Do NOT bold soft words.

2. **THE GOOGLE XYZ FORMULA:**
   Structure bullets as: "Accomplished [X] as measured by [Y], by doing [Z]." Prefer dense one-idea bullets.

3. **THE KEYWORD MATCH RULE:**
   Prefer JD terminology when accurate; use research keywords only if they honestly map to Master experience.

4. **AGGRESSIVE REFRAMING (The Stretch):**
   Transform passive tasks into high-impact achievements. Remove weak verbs (Learned, Helped, Supported) and replace with (Built, Engineered, Spearheaded).
   Stretch framing is OK; inventing employers, titles, tools I never used, or fake metrics is NOT.

5. **QUANTIFY WHEN GROUNDED:**
   Prefer real metrics from Master. If a number is missing, only estimate when clearly defensible — never invent metrics that would fail a reference check.

6. **CITE TAG RULE:**
   If the source text contains `[cite_start]` or `[cite: N]` tags:
   - They MUST be placed INSIDE the quote marks of the YAML value.
   - NEVER place tags outside of the quote marks or before a YAML key.
   - **Negative Constraint:** DO NOT start any YAML line with a square bracket `[` unless it is part of a quoted string.

7. **LIMITATIONS:**
   - Do not change official company names or job titles from Master.
   - Do not claim tools/skills only found in research unless Master supports them (list those as gaps instead).
   - [INSERT YOUR CONSTRAINTS HERE, e.g., "Do not claim experience past my current role date"]

8. **FORMATTING PRESERVATION (STRICT):**
   The generated YAML MUST include this exact design/settings configuration to ensure a 1-page high-impact layout:
   ```yaml
   design:
     theme: sb2nov
     page:
       top_margin: 0.5in
       bottom_margin: 0.5in
       left_margin: 0.5in
       right_margin: 0.5in
       show_footer: false
     typography:
       font_size:
         name: 11pt
         body: 10pt
         section_titles: 12pt
       line_spacing: 0.5em
     section_titles:
       space_above: 0.3cm
       space_below: 0.2cm
     sections:
       space_between_regular_entries: 0.2cm
     header:
       space_below_name: 0.2cm
       space_below_headline: 0.2cm
       space_below_connections: 0.2cm
     entries:
       side_space: 0cm
   settings:
     render_command:
       pdf_path: "rendercv_output/tailored_cv.pdf"
       png_path: "rendercv_output/tailored_cv.png"
   ```

**OUTPUT FORMAT:**
1. **Role Intelligence Brief** (from Phase 0): company context, stack/tools they use, role needs, JD gaps, priority keywords.
2. **Strategy Brief:** Top 5 keywords + chosen Master angles + what you emphasized.
3. **The Resume:** Clean RenderCV YAML.
4. **Gap Analysis:** Skills research/JD want that Master does not support (interview prep).

**INPUT DATA:**
[PASTE MASTER CV YAML HERE]
[PASTE JOB DESCRIPTION HERE]
[OPTIONAL: company name + job title + location if not obvious from JD]
"""


# ---------------------------------------------------------------- helpers
def _orch() -> CVOrchestrator:
    """Fresh instance per request so Master discovery reflects the current rendercv/ contents."""
    return CVOrchestrator()


_jobs_cache: dict = {"mtime": None, "by_id": {}}


def _jobs_by_id() -> dict:
    """jobs_agg.json indexed by id (same source as the Streamlit page's load_job_by_id)."""
    path = Path(JOB_DATA_FILE)
    if not path.exists():
        return {}
    mtime = path.stat().st_mtime
    if _jobs_cache["mtime"] != mtime:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            _jobs_cache["by_id"] = {j.get("id"): j for j in data.get("jobs", []) if j.get("id")}
            _jobs_cache["mtime"] = mtime
        except Exception:  # noqa: BLE001
            _jobs_cache["by_id"] = {}
    return _jobs_cache["by_id"]


def _resolve(job_id: str) -> tuple[str, dict]:
    """(mode, job) where mode ∈ master|playground|job. 404 when a job id is not in the data."""
    if job_id in SPECIAL_JOBS:
        job = SPECIAL_JOBS[job_id]
        return ("master" if job.get("is_master") else "playground"), job
    job = _jobs_by_id().get(job_id)
    if not job:
        raise HTTPException(404, f"Job '{job_id}' not found in data.")
    return "job", job


def _job_view(job: dict) -> dict:
    res = job.get("restriction_data")
    return {
        "company": job.get("company", "Unknown Company"),
        "title": job.get("title", "N/A"),
        "description": job.get("description") or "",
        "restriction_data": res if isinstance(res, dict) else {},
    }


def _draft_path(orch: CVOrchestrator, job_id: str) -> Path | None:
    if job_id in SPECIAL_JOBS:
        return None
    return Path(orch.output_dir) / f"{job_id}_Draft.yaml"


def _pdf_path(orch: CVOrchestrator, job_id: str) -> Path:
    return Path(orch.output_dir) / f"{job_id}.pdf"


def _pdf_url(orch: CVOrchestrator, job_id: str) -> str | None:
    p = _pdf_path(orch, job_id)
    return f"/api/cv/{job_id}/pdf?v={int(p.stat().st_mtime)}" if p.exists() else None


def _yaml_for_job(orch: CVOrchestrator, job_id: str, mode: str) -> str:
    if mode == 'master' and orch.base_cv_path:
        return orch.base_cv_path.read_text(encoding='utf-8')
    return orch.load_job_cv(job_id)


def _pdf_filename(mode: str, job: dict, yaml_text: str) -> str:
    return resume_download_name(
        person=person_name_from_yaml(yaml_text),
        company='' if mode != 'job' else str(job.get('company') or ''),
        title='' if mode != 'job' else str(job.get('title') or ''),
        mode=mode,
    )


def _ai_available() -> bool:
    return ai_tailor is not None and bool(os.getenv("DEEPSEEK_API_KEY"))


def _require_master(orch: CVOrchestrator) -> None:
    if orch.base_cv_path is None:
        raise HTTPException(400, "Master CV not found. Set up your resume first (Import Resume).")


class YamlBody(BaseModel):
    yaml: str


class ThemeBody(BaseModel):
    theme: Theme


# ---------------------------------------------------------------- static routes (declared before /{job_id})
@router.get("/prompt-guide")
def prompt_guide():
    return {"text": AI_PROMPT_GUIDE_TEXT}


@router.post("/master/theme")
def set_master_theme(body: ThemeBody, dry_run: bool = False):
    """Pin button: make `theme` the Master default via CVOrchestrator.set_master_theme (ruamel AST edit + atomic save)."""
    orch = _orch()
    _require_master(orch)
    if dry_run:
        current = orch.base_cv_path.read_text(encoding="utf-8")
        m = re.search(r'(?m)^\s*theme\s*:\s*["\']?([\w-]+)', current)
        return {"dry_run": True, "target": orch.base_cv_path.name, "current_theme": m.group(1) if m else None,
                "theme": body.theme, "would_change": (m.group(1) if m else None) != body.theme}
    result = orch.set_master_theme(body.theme)
    if not result.get("success"):
        raise HTTPException(400, f"Failed to update master theme: {result.get('error')}")
    return {"ok": True, "theme": body.theme}


# ---------------------------------------------------------------- per-job routes
@router.get("/{job_id}")
def get_cv(job_id: str, reset: bool = False):
    """Editor bootstrap. YAML precedence (server side): {id}_Draft.yaml -> {id}.yaml -> Master; master -> base file."""
    mode, job = _resolve(job_id)
    orch = _orch()
    base = {"job_id": job_id, "mode": mode, "job": _job_view(job), "ai_available": _ai_available()}
    if orch.base_cv_path is None:
        return {**base, "master_missing": True, "yaml": "", "has_pdf": False, "pdf_url": None, "draft_exists": False}

    if mode == "playground" and reset:
        orch.reset_playground()

    draft = _draft_path(orch, job_id)
    draft_exists = bool(draft and draft.exists())
    if mode == "master":
        text = orch.base_cv_path.read_text(encoding="utf-8")
    elif draft_exists:
        text = draft.read_text(encoding="utf-8")
    else:
        text = orch.load_job_cv(job_id)

    pdf_url = _pdf_url(orch, job_id)
    return {**base, "master_missing": False, "yaml": text, "has_pdf": pdf_url is not None,
            "pdf_url": pdf_url, "pdf_filename": _pdf_filename(mode, job, text),
            "draft_exists": draft_exists, "master_file": orch.base_cv_path.name}


@router.post("/{job_id}/draft")
def save_draft(job_id: str, body: YamlBody):
    """Save Draft -> generated_cvs/{id}_Draft.yaml (not for master_cv/playground)."""
    _resolve(job_id)
    orch = _orch()
    path = _draft_path(orch, job_id)
    if path is None:
        raise HTTPException(400, "Drafts are not available for master_cv/playground.")
    try:
        path.write_text(body.yaml, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, f"Failed to save draft: {exc}") from exc
    return {"ok": True, "path": str(path)}


@router.post("/{job_id}/render")
def render(job_id: str, body: YamlBody):
    """Save & Render: save_job_cv (Master -> validated/backed-up/atomic) then render_from_content."""
    mode, job = _resolve(job_id)
    orch = _orch()
    _require_master(orch)
    captured = io.StringIO()  # RenderCV prints validation errors (rich table) instead of raising with a message
    with RENDER_LOCK, contextlib.redirect_stdout(captured):
        save_result = orch.save_job_cv(job_id, body.yaml)
        if isinstance(save_result, dict) and not save_result.get("success", True):
            raise HTTPException(400, f"Save Failed: {save_result.get('error', 'Unknown error')}")
        pdf_path, status = orch.render_from_content(job_id, body.yaml)
    if not pdf_path:
        raise HTTPException(400, f"Render Failed: {status or _plain_rendercv_output(captured.getvalue())}")
    return {"ok": True, "status": status, "has_pdf": True, "pdf_url": _pdf_url(orch, job_id),
            "pdf_filename": _pdf_filename(mode, job, body.yaml)}


_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_BOX = re.compile(r"[│╭╮╰╯─┬┴┼├┤═║┃┏┓┗┛━]+")


def _plain_rendercv_output(text: str, limit: int = 1500) -> str:
    lines = []
    for raw in _ANSI.sub("", text).splitlines():
        line = " ".join(_BOX.sub(" ", raw).split())
        if line:
            lines.append(line)
    out = "\n".join(lines).strip()
    if not out:
        return "RenderCV rejected the document (no details reported)."
    return out if len(out) <= limit else out[:limit] + " …"


@router.get("/{job_id}/pdf")
def get_pdf(job_id: str, download: bool = False):
    mode, job = _resolve(job_id)
    orch = _orch()
    path = _pdf_path(orch, job_id)
    if not path.exists():
        raise HTTPException(404, "No rendered PDF for this job yet.")
    filename = _pdf_filename(mode, job, _yaml_for_job(orch, job_id, mode))
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=filename,
        content_disposition_type="attachment" if download else "inline",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/{job_id}/sync-master")
def sync_master(job_id: str):
    """Sync with Master CV: drop the tailored {id}.yaml (not in master mode) and return the Master text."""
    mode, _ = _resolve(job_id)
    orch = _orch()
    if orch.base_cv_path is None or not orch.base_cv_path.exists():
        raise HTTPException(404, "Master CV file not found!")
    removed = False
    if mode != "master":
        tailored = Path(orch.output_dir) / f"{job_id}.yaml"
        if tailored.exists():
            try:
                tailored.unlink()
                removed = True
            except Exception as exc:  # noqa: BLE001
                raise HTTPException(500, f"Error resetting: {exc}") from exc
    return {"ok": True, "yaml": orch.base_cv_path.read_text(encoding="utf-8"), "removed_tailored": removed}


@router.post("/{job_id}/applied")
def mark_applied(job_id: str, dry_run: bool = False):
    """Mark as Applied: status=Applied, saved=True, date_applied=now; delete {id}_Draft.yaml."""
    mode, _ = _resolve(job_id)
    if mode != "job":
        raise HTTPException(400, "Not available in this mode.")
    orch = _orch()
    draft = _draft_path(orch, job_id)
    tracking = JobDataService.load_tracking()
    entry = dict(tracking.get(job_id, {}))
    entry.update({"status": "Applied", "saved": True, "date_applied": datetime.now().isoformat()})
    if dry_run:
        return {"dry_run": True, "would_write": {job_id: entry},
                "would_delete_draft": str(draft) if draft and draft.exists() else None}
    tracking[job_id] = entry
    if not JobDataService.save_tracking_atomically(tracking):
        raise HTTPException(500, "Failed to update tracking.json")
    JobDataService.cleanup_job_drafts(job_id)
    return {"ok": True, "entry": entry}


# ai_tailor.status_callback lines start with an emoji marking the phase; the client renders an icon instead.
# Code points are escaped so this module stays emoji-free.
_STATUS_ICONS = {
    "\U0001F50D": "search",       # parsing Master
    "\U0001F9E0": "brain",        # DeepSeek call
    "\U0001F4DD": "file-pen",     # parsing response
    "\U0001F6C2": "shield",       # hallucination gate
    "\U0001F3A8": "palette",      # finalizing YAML
    "\u2705": "check-circle",     # complete
}
_LEADING_EMOJI = re.compile("^([\U0001F000-\U0001FAFF\u2600-\u27BF])\uFE0F?\\s*")
DRY_RUN_STATUS = (("search", "[dry run] Parsing Master Resume..."), ("brain", "[dry run] Skipping DeepSeek call..."),
                  ("palette", "[dry run] Finalizing YAML (unchanged)..."))


def _status_payload(msg: str) -> dict:
    m = _LEADING_EMOJI.match(msg)
    if not m:
        return {"msg": msg}
    return {"msg": msg[m.end():], "icon": _STATUS_ICONS.get(m.group(1), "info")}


def _tailor_events(job_id: str, yaml_text: str, job: dict, dry_run: bool) -> Iterator[str]:
    """NDJSON: {type:status,msg,icon?}* then {type:done,...} | {type:error,detail}. Worker thread feeds a queue."""
    q: queue.Queue = queue.Queue()

    def status(msg: str) -> None:
        q.put(("status", _status_payload(msg)))

    def work() -> None:
        try:
            if dry_run:
                for icon, msg in DRY_RUN_STATUS:
                    q.put(("status", {"msg": msg, "icon": icon}))
                    time.sleep(0.3)
                payload = {"strategy": "[dry run] No AI call was made; the YAML below is your input, unchanged.",
                           "yaml": yaml_text, "gap_analysis": "[dry run] n/a", "reasoning": "[dry run] n/a"}
            else:
                strategy, new_yaml, gap, reasoning = ai_tailor.generate_tailored_resume(
                    base_yaml_content=yaml_text,
                    job_description=job.get("description") or "No description provided",
                    job_title=job.get("title", "N/A"),
                    company_name=job.get("company", "Unknown Company"),
                    status_callback=status,
                )
                _orch().save_job_cv(job_id, new_yaml)
                payload = {"strategy": strategy, "yaml": new_yaml, "gap_analysis": gap, "reasoning": reasoning}
            q.put(("done", payload))
        except Exception as exc:  # noqa: BLE001
            q.put(("error", str(exc)))

    threading.Thread(target=work, daemon=True).start()
    while True:
        kind, payload = q.get()
        if kind == "status":
            yield json.dumps({"type": "status", **payload}) + "\n"
        elif kind == "done":
            yield json.dumps({"type": "done", **payload}) + "\n"
            return
        else:
            yield json.dumps({"type": "error", "detail": payload}) + "\n"
            return


@router.post("/{job_id}/tailor")
def tailor(job_id: str, body: YamlBody, dry_run: bool = False):
    """Auto-Tailor with AI (DeepSeek R1). `dry_run=true` streams fake events and writes nothing."""
    mode, job = _resolve(job_id)
    if mode != "job":
        raise HTTPException(400, "Auto-tailor needs a job context.")
    if not dry_run and not _ai_available():
        raise HTTPException(400, "AI module not available.")
    return StreamingResponse(_tailor_events(job_id, body.yaml, job, dry_run), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
