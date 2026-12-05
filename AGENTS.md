# AGENTS.md — Job Automation Suite

This repository is a **job search automation meta-suite** that combines intelligent multi-ATS scraping, smart ranking, and AI-powered tailored resume generation into a single workflow.

**Core value proposition**: Scrape high-signal jobs → rank them against your criteria → one-click (or fully automatic) generation of a *perfectly tailored* PDF resume for any target role.

---

## Agent Model Selection (policy, 2026-12-05)

Pin both; toggle by task class (confirmed live in the model list 2026-12-05):

- **Default Build model for open-source/personal code: Muse Spark 1.3 Contributor**
  (`opencode-go/muse-spark-1.3-contributor`, variants `minimal`..`xhigh`; use `high` for
  hard multi-file work). Flagship-tier reasoning at Flash-sized request limits and
  $0.10/M input. Better multi-file bug-solving in fewer turns than the Flash tier.
- **Switch to DeepSeek V4.1 Flash 1017 for privacy, speed, or stability:**
  `opencode-go/deepseek-v4.1-flash` (paid; the free route
  `opencode/deepseek-v4.1-flash-free` caps out quickly — respawn on the paid route of
  the same model). Use it whenever a task touches **proprietary code,
  credentials/env setups, or high-frequency Playwright/browse loops** where prompts
  must not be logged under a Contributor agreement, and as the fallback when the Muse
  contributor pool hits peak-hour congestion.
- Subagent fleets inherit this rule: code-implementation subagents default to Muse
  Spark 1.3 unless the task is privacy-sensitive, then DeepSeek V4.1 Flash.
- **Known limitation (2026-12-05):** scheduled automations (`tools.automation.create`)
  spawn subagents by agent name only — model pins are rejected (`to.subagent` accepts
  agent names, not model IDs). Browser/mailbox automations therefore run on the
  session default model; the privacy rule applies at manual spawn time instead.

---

## ★ Master CV / Resume work — read this first

> **Doc pattern** mirrors the **sel_751_dashboard_db agentic framework**
> (`AGENTS.md` entrypoint + single-authority docs + same-change rule + decision log).
> Private product depth for the xAI internship platform: `~/xAI_Internship/sel_751_dashboard_db/`
> (do **not** paste IPs/secrets/live fleet cadence into this repo).

**Any task that edits resume content, xAI experience, or AI tailoring must open:**

| Order | Doc |
|------:|-----|
| 1 | [`docs/cv/README.md`](docs/cv/README.md) — map |
| 2 | [`docs/cv/CONTEXT.md`](docs/cv/CONTEXT.md) — terms |
| 3 | [`docs/cv/MASTER_CV_CONTRACT.md`](docs/cv/MASTER_CV_CONTRACT.md) — edit/sync/render rules |
| 4 | [`docs/cv/XAI_CAPABILITY_INVENTORY.md`](docs/cv/XAI_CAPABILITY_INVENTORY.md) — full xAI inventory + portable language |
| 5 | [`docs/cv/DECISION_LOG.md`](docs/cv/DECISION_LOG.md) + [`docs/cv/learned_lessons.md`](docs/cv/learned_lessons.md) |
| 6 | [`docs/cv/SPOKEN_ANSWERS.md`](docs/cv/SPOKEN_ANSWERS.md) — when the task is an interview / “what did you build” question |

**Hard rules (resume):**
1. Master (`rendercv/Master_CV.yaml`) = **dense multi-angle capability inventory**, not a 1-page final resume.
2. **Portable language by default** (no internal site/product codename spam). Private names live in the inventory doc + sel_751 tree.
3. **One idea per bullet** — dense, not wordy essays.
4. After Master edits: sync `Aaron_Guo_CV.yaml`, re-render `generated_cvs/master_cv.pdf`, update inventory/decision log if facts/policy changed.
5. Tailor (`ai_tailor.py`) = **angle-first REFRAME + SELECT**; never paste the full Master role into a tailored PDF.
6. Chat is not memory — if you learn something durable about the CV, write it under `docs/cv/`.

## High-Level Architecture

This is **not** a monolith. It is a **glue + orchestration layer** over two maintained git submodules (forks):

```
Job-Automation-Suite (root)
├── web/                       # ★ PRIMARY UI: vanilla HTML/CSS/JS + FastAPI JSON API (:8501, `make run`)
│   ├── server/routes/*.py     # one router per page; reuse JobDataService / config_utils / CVOrchestrator
│   ├── static/css/tokens.css  # ALL coloring/spacing/type in one file (CSS variables)
│   └── static/js/pages/*.js   # one module per page; see web/README.md for the contract
│
├── job-scraping-app/          # Submodule (fork of billyweinberger/job-scraping-app)
│   ├── fetchers.py            # Greenhouse + Lever + Ashby scrapers
│   ├── processor.py           # Normalization, dedup, custom scoring/ranking
│   ├── dashboard.py + pages/  # LEGACY Streamlit UI (`make run-streamlit`, :8503) — kept as reference
│   └── data/                  # jobs_agg.json, tracking.json, applied_jobs.json, etc.
│
├── rendercv/                  # Submodule (fork of sinaatalay/rendercv)
│   ├── Master_CV.yaml         # ← Your source-of-truth resume (RenderCV YAML schema)
│   └── src/rendercv/...       # The actual LaTeX/PDF rendering engine
│
├── cv_bridge.py               # ★ THE KEY INTEGRATION LAYER
│   └── CVOrchestrator         # Loads Master CV, calls AI tailor, invokes RenderCV, manages generated_cvs/
│
├── ai_tailor.py               # "The Ghostwriter" — Delta-optimization + strict hallucination gate
├── core/llm_sanitizer.py      # Strips <think> blocks, citations, code fences from LLM output
├── generated_cvs/             # All historically generated (job-specific) .pdf + .yaml pairs
├── scripts/                   # Deployment, backup, orchestration helpers
└── .github/workflows/         # daily_scrape.yml (cron + data-state branch persistence)
```

**Data flow**:
1. GitHub Actions (or local `make scrape`) runs `job-scraping-app/main.py`.
2. Jobs land in `job-scraping-app/data/jobs_agg.json` + are mirrored to root `data/`.
3. The web dashboard (`web/`, http://localhost:8501) lets you browse + filter ranked jobs. (Legacy Streamlit: `make run-streamlit`.)
4. CV Editor page (`web/static/js/pages/cv.js` → `web/server/routes/cv.py`) → `CVOrchestrator` render / `ai_tailor` tailor.
5. `ai_tailor.generate_tailored_resume(...)` (DeepSeek R1 reasoner by default) produces delta patches.
6. `cv_bridge` performs **selective patching** (preserves your comments/formatting via ruamel.yaml), renders via RenderCV → outputs to `generated_cvs/`.

## Critical Rules for AI Agents (Do Not Violate)

### 1. Master CV Location & Handling
- Full contract: [`docs/cv/MASTER_CV_CONTRACT.md`](docs/cv/MASTER_CV_CONTRACT.md).
- The canonical Master CV **must** live inside `rendercv/` (typically `rendercv/Master_CV.yaml` or `rendercv/master_cv.yaml`).
- Keep `rendercv/Aaron_Guo_CV.yaml` in sync with Master after content edits (discovery/mirror).
- `CVOrchestrator` has sophisticated auto-discovery + example bootstrapping — respect it.
- **Never** mutate the Master CV with plain `open(..., 'w')` + `yaml.dump`. Always go through:
  - `orchestrator.save_master_cv(content)` (atomic + timestamped backup rotation), or
  - `set_master_theme(...)` when only changing design theme, or
  - surgical edit that preserves comments (then still re-render PDF).
- Use `ruamel.yaml` (with `preserve_quotes=True`) when you need to do structural edits while keeping comments.
- Quote highlight strings containing `:` or RenderCV validation fails.

### 2. AI Tailoring Safety (The "Ghostwriter" Contract)
- Prompt + angle-first inventory rules: `ai_tailor.py` system prompt; xAI facet map: [`docs/cv/XAI_CAPABILITY_INVENTORY.md`](docs/cv/XAI_CAPABILITY_INVENTORY.md).
- No in-suite web research — if the JD is thin, enrich it with an **external** web-search model before calling the tailor. Master remains the only source of candidate claims.
- `ai_tailor.py` implements a **strict hallucination gate** (`validate_integrity`):
  - AI is **forbidden** from inventing companies or changing official job titles from the Master CV.
  - Violations are logged; low-signal roles get their bullets truncated rather than dropped (preserves career history continuity).
- Master is a **capability inventory**: tailor must **select angles**, reframe, and merge — not dump all Master bullets.
- Selective patching is intentional: only high-signal experience/projects get rewritten bullets; the rest of the document (header, education, comments, structure) stays 100% human-authored.
- The primary model is **DeepSeek-R1** (`deepseek-reasoner`) via OpenAI-compatible endpoint. `OPENAI_API_KEY` is a fallback.
- `core/llm_sanitizer.py` is the first line of defense against malformed LLM output (`<think>` blocks, citations, bare code fences).

### 3. Submodules Are Forks — Treat Them With Care
- `job-scraping-app` and `rendercv` are **personal forks** with local enhancements (Streamlit dashboard/editor, Docker dev UX, etc.).
- Upstream remotes are configured for periodic syncing (see CONFIGURATION_GUIDE.md).
- When editing inside submodules, remember to `git add <submodule-path>` from the **root** after committing inside the submodule.

### 4. Docker Hot-Reload & Volume Mounts
- `docker-compose.yml` deliberately mounts source files from the host for zero-rebuild iteration.
- Key mounts include `web/`, `cv_bridge.py`, `ai_tailor.py`, `core/`, specific job-scraping-app modules, and `rendercv/`.
- The `scraper` service runs `scheduler.py` (headless); the main service runs the web frontend + API (uvicorn) on 8501.
- **Both UIs share the same data files and the same Python helpers**; a business rule changed in one must be changed in the other (or, better, in the shared helper).
- Healthchecks exist for both services — respect the design when modifying compose.

### 5. State Persistence Model
- **Local mode** (`USE_GITHUB_DATA=false`): reads from disk (`job-scraping-app/data/` + root mirrors).
- **GitHub mode**: daily scrape workflow checks out the `data-state` branch, runs the scraper, commits results back to `data-state` via `git-auto-commit-action`, and triggers disaster-recovery tarballs.
- `tracking.json` is the source of truth that links jobs → their generated CV YAML/PDF artifacts.

## Common Development Commands

```bash
# One-command local setup (recommended for humans)
make install          # creates venv, installs root + editable submodules
make run              # launches the web frontend + API at http://localhost:8501
make run-streamlit    # legacy Streamlit UI at http://localhost:8503

# Scrape
make scrape

# Full suite in Docker (easiest for new users)
make docker-up        # http://localhost:8501 + background scraper

# Testing the bridge/orchestrator
make test             # runs test_bridge.py
python -m pytest tests/

# Dependency management (pip-tools discipline)
# Edit pyproject.toml → then:
pip-compile pyproject.toml -o requirements.txt
```

**Web pages** (in `web/static/js/pages/` + `web/server/routes/`): `dashboard`, `config`, `scraper`, `analytics`, `cv`, `import`.

**Legacy Streamlit tabs** (in `job-scraping-app/pages/`):
- `1_⚙️_Configuration.py`
- `2_🚀_Scraper.py`
- `3_📊_Analytics.py`
- `4_📝_CV_Editor.py`  (most important integration surface — imports from root via sys.path hack)
- `5_📥_Import_Resume.py`

## Important File Locations (for Agents)

| Concern                        | File(s)                                      |
|--------------------------------|----------------------------------------------|
| **CV agent docs (start here)** | `docs/cv/README.md` + siblings              |
| **Scraper architecture (start here)** | `docs/scraping/README.md` + siblings   |
| **Apply memory & self-evolving skill** | `~/Github/apply-private/apply/README.md`, `.agents/skills/job-apply/SKILL.md` |
| **Resume creation & verification skill** | `.agents/skills/resume-tailor/SKILL.md`, `scripts/tailor_and_verify.py` |
| **Web frontend (primary UI)**  | `web/` — `web/README.md` is the contract    |
| CV generation orchestration    | `cv_bridge.py` (CVOrchestrator)             |
| AI tailoring + hallucination gate | `ai_tailor.py`, `core/llm_sanitizer.py`   |
| Master resume (user data)      | `rendercv/Master_CV.yaml` (or variant)      |
| Master mirror                  | `rendercv/Aaron_Guo_CV.yaml`                |
| Rendered master PDF            | `generated_cvs/master_cv.pdf`               |
| xAI private product depth      | `~/xAI_Internship/sel_751_dashboard_db/` (outside repo) |
| Job data + ranking             | `job-scraping-app/data/jobs_agg.json`       |
| Applied / status tracking      | `job-scraping-app/data/tracking.json`       |
| Company targets & filters      | `job-scraping-app/config/{companies,filtering}.yaml` |
| Daily automation               | `.github/workflows/daily_scrape.yml`        |
| Docker composition             | `docker-compose.yml`, `Dockerfile*`         |
| New-user onboarding            | `CONFIGURATION_GUIDE.md`, `QUICKSTART.md`   |

## Testing & Verification Expectations

- The root `test_bridge.py` exercises the full `CVOrchestrator` path (Master CV discovery → optional AI → RenderCV render).
- Submodule tests live under `job-scraping-app/tests/` and `rendercv/tests/`.
- When touching AI output paths, always run through the sanitizer + hallucination gate.
- Generated artifacts should land cleanly in `generated_cvs/` with both `.pdf` and `.yaml` companions (for reproducibility).

## Gotchas (AI Agents Frequently Trip On)

- **CV lessons (full list):** [`docs/cv/learned_lessons.md`](docs/cv/learned_lessons.md) — stale PDF, dual YAML, wordiness, unquoted `:`, summary override, etc.
- Pages inside `job-scraping-app/pages/` must do a two-level `sys.path` dance to import `cv_bridge` from root; `web/server/deps.py` does the same for the API. **The repo root must come before `job-scraping-app/` on `sys.path`** — the submodule ships 0-byte `cv_bridge.py`/`ai_tailor.py` stubs that shadow the real modules otherwise.
- The venv's `pip` targets a stray Python 3.14 tree; always use `venv/bin/python -m pip`.
- `ruamel.yaml` vs `PyYAML`: the suite deliberately uses `ruamel` for Master CV mutation to preserve comments/whitespace. Do not regress to plain PyYAML for CV writes.
- Never assume a specific Master CV filename. Use the discovery logic or `CVOrchestrator(base_cv_filename=...)`.
- The scraper workflow hard-codes some company lists in CI for "proactive" runs — do not treat that as the only source of truth (users configure via dashboard / YAML).
- Backups for Master CV live in `rendercv/backups/`.
- `.env` is required for any AI features (DeepSeek recommended for cost/performance).
- Docker rebuild does **not** rewrite Master CV content (bind-mounted `rendercv/`).

## Philosophy

This suite was built out of extreme personal frustration with job search friction. The engineering priorities are:
- **Zero hallucination / fidelity to user's actual experience**
- **Preservation of human-authored formatting and intent**
- **"Set it and forget it" reliability** (daily Actions + data-state branch + DR backups)
- **Beautiful, professional output** (RenderCV + careful LaTeX typography)

When making changes, optimize for the user who wants to spend minutes, not hours, producing applications that actually get read.

## Further Reading (in-repo)

- **`docs/cv/`** — Master CV contract, xAI inventory, decision log (start for resume work)
- **`docs/scraping/`** — ingest / filter / score / persist assessment (start for scraper work)
- `README.md` — high-level story and quickstart
- `CONFIGURATION_GUIDE.md` — required 5-minute new-user setup
- `job-scraping-app/ARCHITECTURE.md` — legacy submodule internals (stale vs current v1; defer to `docs/scraping/`)
- `rendercv/README.md` — RenderCV fork details
- `CONTRIBUTING.md`, `SECURITY.md`, `SUPPORT.md`

## Further Reading (outside repo — xAI product)

- `~/xAI_Internship/sel_751_dashboard_db/AGENTS.md` — Breaker Dashboard agent entry (safety + code map)
- `~/xAI_Internship/sel_751_dashboard_db/CONTEXT.md` — OT domain glossary
- `~/xAI_Internship/sel_751_dashboard_db/DESIGN_PRINCIPLES.md` — docs-as-code / ISA-101 craft
- `~/xAI_Internship/sel_751_dashboard_db/INFRASTRUCTURE.md` + `FLEET_POLLING_FINDINGS.md` — deploy/fleet (verify live; don’t copy secrets here)

Happy hunting. If you're an agent working in this codebase, treat the Master CV and the hallucination gate as sacred — and treat **`docs/cv/`** as the memory layer so you do not re-derive resume policy from chat.