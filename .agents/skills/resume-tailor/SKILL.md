---
name: resume-tailor
description: >-
  High-precision resume and cover letter tailoring workflow for Aaron Guo. Use when
  tailoring a 1-page RenderCV PDF for a target role/JD, auditing or upgrading
  Master_CV.yaml framing, generating authentic non-cringe cover letters, or running
  integrity/page-count verification before submitting an application.
---

# Resume Tailor — 1-Page High-Signal Synthesis

Tailor **angle-first** (`REFRAME + SELECT`), never paste the full `Master_CV.yaml` inventory onto a 1-page application PDF.

## 1. Load Canonical Rules Before Drafting
1. `rendercv/Master_CV.yaml` — only source of candidate claims (companies, titles, dates, metrics, stack).
2. `docs/cv/MASTER_CV_CONTRACT.md` — YAML syntax, colon quoting, sync rules (`Master_CV.yaml` -> `Aaron_Guo_CV.yaml` -> `generated_cvs/master_cv.pdf`).
3. `docs/cv/DECISION_LOG.md` + `docs/cv/learned_lessons.md` — hard positioning policies.
4. `~/Github/apply-private/apply/VOICE_GUIDE.md` — authentic human cover-letter and open-ended voice rules.

## 2. Phase 0: Company Intelligence & Hiring Signal Research
**Do NOT tailor blindly from a short JD snippet.** Before writing YAML:
1. Pull the **complete live JD** (text, required/preferred stacks, YOE calibration, location, compensation).
2. Run **external web research** (`search_web`) on the target company/product's engineering stack, architecture, and what their teams actually reward (e.g., Palantir *Warp Speed* uses TypeScript/React + Rust DataFusion + Python OSDK/AIP; Hadrian *Opus* uses TypeScript/Next.js/WebGL + Python HIL/AI agents + Go/Rust; ClickHouse *ClickStack* spans OpenTelemetry + Managed Postgres + Langfuse AI gateway; Gecko *Cantilever* bridges robotics sensors + asset data taxonomy).
3. Surface only keywords that are **100% grounded in `Master_CV.yaml`** — never invent tools Aaron hasn't used.
4. Apply the **Startup / Top-Tech Early-Career Litmus Test** (what cuts through AI-generated resume spam):
   - **Vertical end-to-end ownership over "duties":** Show complete slices (`hardware/schema -> FastAPI/async pipelines -> UI -> CI/safety`), never passive *"Helped with / Worked on"*.
   - **AI fluency beyond wrappers:** Show concrete system reliability, failure modes, `AGENTS.md` invariants, `read-only` safety guardrails, deterministic verification, and adversarial review agents.
   - **Builders' judgment & measurable constraints:** Frame system tradeoffs (wrong time delays/pickups caught across thousands of SEL relays, durable poll leases, isolated per-site stacks, `1-2` primary campus sites, live factory tablets in Arabic RTL + offline/andon displays) rather than generic CRUD features.
   - **Link live verifiable work:** Keep GitHub + `Fabrik` live showcase URL (`https://aguo890.github.io/#/projects/fabrik`) visible.

## 3. Angle Selection Matrix (Pick Primary Angle Before Writing)

Read the full JD first (fetch live ATS payload if truncated in `jobs_agg.json`) and select the primary angle:

| JD Archetype | Lead Hook / Summary Framing | Experience Priority (`xAI FT` vs `Intern`) | Key Tech to Surface |
|---|---|---|---|
| **Forward Deployed / Physical AI** | Forward-Deployed Software & Physical AI Infrastructure Engineer bridging field hardware and AI agents | **FT:** Ignition SCADA/HMI, company-wide AI agents/MCP, vendor/POs/commissioning, Siemens PLC diagnostics. **Intern:** 0->1 ~4wk telemetry platform, SEL relays/breakers (~30k fixes), field Modbus/serial gateways, 463-node topology | Python, TypeScript, Rust, FastAPI, Next.js, Modbus TCP/RTU, SEL relays, Siemens PLCs, Ignition, MCP |
| **Datacenter Automation / Controls SWE** | Software Automation & Controls Engineer shipping live telemetry, protection-relay audits, and Ignition SCADA | Lead with SEL relays & ~30,000 mismatched settings (5-7x design errors), read-only safety guardrails, de-energized field Modbus RTU poller verification, Ignition 8.3/Playwright sandbox | Python, Rust, TypeScript, FastAPI, MySQL, TimescaleDB, Ignition SCADA/HMI, Siemens PLCs, Modbus, BACnet, OPC-UA |
| **Full-Stack / Internal AI / ERP-DCIM** | Full-Stack Software & AI Engineer building production TypeScript/Next.js/Python platforms, ERP/MES, and MCP copilots | **FT:** Company-wide MCP servers + REST API over fleet telemetry, POs/vendor execution. **Intern:** 0->1 web app, 5 same-day internal tools, 463-node topology. **Project (`Fabrik`):** live ERP/MES + 3D/andon | TypeScript, React, Next.js, Node.js, Python, Rust, FastAPI, Prisma, PostgreSQL, MySQL, Redis, MCP |
| **Applied AI / Agent Harnesses / Evals** | Applied AI & Software Engineer shipping production MCP servers, coding-agent harnesses, and multi-agent verification | **FT:** Company-wide MCP integrations over live REST APIs/DBs. **Intern:** `AGENTS.md` framework (20 repos), AI-assisted Ignition 8.3/Playwright sandbox with adversarial review agents, 5 same-day apps | MCP Servers, Agentic Workflows, LLM APIs, Adversarial Verification, Tool Calling & Retries, Playwright, Python, TypeScript, Rust |
| **Robotics / Industrial Automation / Manufacturing** | Controls & Software Engineer integrating live hardware telemetry, PLCs, ERP/MES, and fault diagnostics | Combine xAI physical commissioning (Siemens PLCs, SEL relays, field instrumentation, read-only guardrails) with **Fabrik** live factory ERP/MES (`three.js` floor view, RTL tablets, andon displays) | Python, Rust, C++/systems awareness, Modbus, OPC-UA, Siemens PLCs, Ignition SCADA, Next.js, PostgreSQL, three.js |

## 3. Non-Negotiable Copy Rules
1. **Exact company & title lock (`validate_integrity`):**
   - Company: `SpaceXAI` (exact Master anchor; keep both FT and Intern roles separate).
   - FT: `Software Automation Controls Engineer` (`2026-09 – Present`, `Memphis, TN`).
   - Intern: `Controls Engineering Intern` (`2026-06 – 2026-08`, `Memphis, TN`).
   - Education: `The George Washington University`, `Bachelor of Science in Computer Science`, `2026-05`.
   - Project showcase link on Fabrik: `https://aguo890.github.io/#/projects/fabrik`.
2. **Calibrated physical scale (`1-2` primary sites):**
   - Never claim `8+` datacenter sites in `<2-3` months FT (use `1-2` primary datacenter campus sites, matching day-24 / day-30 rollout).
3. **Clear FT vs Intern separation:**
   - **FT** = major ownership on SpaceXAI's SRE-focused **AI Agent & read-only MCP platform** (scales across deployments, servers, databases, VMs, and hypervisors; enforces safety, SCADA codes, and reliability while triaging DBs and assisting fixes 0->1 across sites; keep `Kubernetes` in `Skills` only), **maintainer of the telemetry platform** (mentoring interns & reviewing new changes/integrations against architecture & **SCADA codes**), multi-cluster Ignition SCADA/HMI + panel/industrial-logic integration, POs, contractors, commissioning, Siemens PLC diagnostics.
   - **Intern** = 0->1 SEL relay & breaker telemetry project (~4 weeks), ~30,000 mismatched settings fixed, field Modbus poller verification, MCP/sandbox tooling, 463-node topology.
4. **Recruiter & Staff-Engineer Readability (Bullets = Real Systems & Outcomes, Skills = Stack):**
   - **Never stuff tech-stack lists inside bullets:** Do NOT drop parenthetical stack lists (`(FastAPI/MySQL)`, `(Next.js, TypeScript, Prisma, PostgreSQL)`) inside `experience` or `projects` bullets — keep the full stack cleanly scannable in **`Skills`** (and at most 1–2 headline languages in `Summary`). Only name a specific tool inline when it IS the technical subject (e.g., `ETAP`, `Ignition`, `Siemens PLC`, `Modbus`).
   - **Focus every bullet on what the system actually DOES and its operational outcome:** Make clear SpaceXAI's telemetry/audit dashboard was the **sole solution where zero prior tooling existed**, detail what data/ports it polls, how it validates against engineering design, how you **co-designed the tool closely with operators, electrical, controls, and mechanical engineers across all scopes** (vital for Product Engineering / FDE roles) plus leadership UI/UX, safety-by-design boundaries, and real wins like **cutting breaker-trip RCA to `<1 minute`** via sub-minute fresh telemetry or catching **~30,000** misconfigured settings.
   - **Ban speed-flex / hackathon-sounding timeframes:** Drop `(~4 Weeks)`, `in ~4 weeks`, and `"same-day"` timing boasts from resumes — strong engineering reviewers value system rigor, durability, and real failure-mode handling over speed hype.
   - Lead each bullet with a **bold impact/topic hook** + plain English outcome (`1–2` concrete metrics max per bullet — never cram `456 ms -> 4.6 ms`, table counts, etc.).
   - Emphasize `team code reviews` and safety/reliability by design (monitoring + bounded control + scoped non-critical writes while locking critical paths).
5. **Strict negative filters:**
   - **ZERO em-dashes (`—`)** anywhere in YAML, summary, bullets, skills, or cover letters! Use commas, colons, parentheses, or separate sentences.
   - **ZERO raw commit counts** (`3,400+`, `3,800`) and **ZERO hours worked** (`80+ hr/week`).
   - **Drop** `Okta SSO/RBAC` unless the target JD explicitly emphasizes IAM/SSO/RBAC.
   - **Strict Know-Your-Customer Filter (NEVER bleed domain artifacts into uninterested JDs):**
     - **Hardware checkouts & firmware (`CDUs, chillers, panels`)**: Include ONLY when the JD focuses on datacenter, physical hardware test/verification, manufacturing floor, or field controls; omit on pure cloud/SaaS/product SWE roles.
     - **`Bluebeam` CAD drawings & `drone footage`:** Include ONLY when the JD values plant documentation validation, physical infrastructure digital twins, aerial/robotic inspection, or unstructured industrial document ingestion (e.g., **Gecko Robotics**, **Palantir Warp Speed** — skip drone footage if unnecessary). **Omit completely** from cloud SaaS (**ClickHouse**), 0-to-1 product SaaS (**Hadrian Product Eng**), and non-site manufacturing test benches (**Anduril Sentry**).
     - **Match the Hiring Manager's exact vocabulary (`L19`):** Speak in the target JD's outcomes (e.g., for **ClickHouse Full Stack Postgres**: database metrics, diagnostics UI, REST API integration, design system/WCAG accessibility, E2E quality; for **Anduril Manufacturing**: fail-obvious floor diagnostics for technicians, strict automated pass/fail verification before ship; for **Hadrian Product**: zero-PM discovery, documented technical calls/tradeoffs, 0-to-1 ownership).
   - **Drop** low-signal older items (`Tech Support Assistant`, `Data Engineer Intern`, `LineSight`, `JEGA`) so `SpaceXAI` (FT + Intern) + `Fabrik` + `GWU` + `Skills` fill 1 ultra-clean page.
   - Quote YAML strings containing `:` so RenderCV parses cleanly.

## 4. Build, Validate, Render & Visually Inspect (Every Time)
Save tailored YAML as `generated_cvs/<job_id>.yaml` (preserving `Master_CV.yaml` comments/structure via `ruamel.yaml`), then run the mandatory verification script:

```bash
uv run --python 3.12 --no-project \
  --with ruamel.yaml --with pyyaml --with pydantic --with openai --with python-dotenv --with "rendercv[full]" \
  python scripts/tailor_and_verify.py \
    --yaml generated_cvs/<job_id>.yaml \
    --pdf generated_cvs/<job_id>.pdf \
    --company "<Company>" \
    --title "<Exact Role Title>" \
    --max-pages 1 \
    --png-dir "<Artifact Directory Path>/scratch"
```

1. Script **must exit `0`** (`validate_integrity` passed, zero em-dashes, banned metrics absent, date anchors intact, `page_count == 1`).
2. If page count `> 1`, apply compact 1-page `design` tuning (`top/bottom_margin: 0.4in`, `left/right_margin: 0.45in`, `typography.font_size.body: 9.5pt`, `entries.allow_page_break: false`) and/or tighten bullet phrasing (~110–145 chars) until exact `1` page.
3. Inspect the generated `<Artifact Directory Path>/scratch/<job_id>*.png` (or PDF) with `read_file` to verify balanced whitespace, bolding, clean wrapping, and zero clipping before uploading.

## 5. Companion Authentic Cover Letter Rules
Whenever the ATS offers an optional or required Cover Letter / Why-Company field, follow `.agents/skills/cover-letter-writer/SKILL.md` (single authority): research the team first, pick ONE scene from `~/Github/apply-private/apply/STORY_BANK.md`, never summarize the resume, ban AI-essay aphorisms (`"not X, it is Y"`, `"What drives me is..."`, `"That same instinct..."`, `"would be thrilled to"`), 3 short plain-spoken paragraphs in Aaron's voice, and verify zero em-dashes (`—`)!

## 6. Off-Session Delta Drafting (2026-12-05)

When `ai_tailor.py`'s API path is unavailable (e.g. dead `DEEPSEEK_API_KEY`, observed 401 since 2026-11-28) or expensive, delegate YAML drafting to a reasoning-model subagent instead of hand-authoring in the main session:
1. Main session passes the subagent: the JD text, the chosen angle (per section 3), the honest-gaps list (never claim, named in the cover letter instead), and pointers to these contract docs (`Master_CV.yaml`, `MASTER_CV_CONTRACT.md`, `CONTEXT.md`, this skill, plus one structurally-correct `generated_cvs/<job_id>.yaml` as the format model).
2. The subagent writes `generated_cvs/<job_id>.yaml` (REFRAME + SELECT, Master-only claims, all copy rules in sections 3.4-3.5) but never commits, never touches `Master_CV.yaml` or other `generated_cvs/` files.
3. The subagent does NOT verify. The main session ALWAYS runs the section 4 `tailor_and_verify.py` gate before the YAML touches a browser upload.
4. Note: Aaron approved contributor-logged models for CV drafting on 2026-12-05 (Master CV is employment-facing personal data, not credentials). Provenance: first dry-run was `generated_cvs/gh_redwoodmaterials_6238341004.yaml` (Redwood Materials, Software Validation Engineer), which passed `validate_integrity` + zero em-dashes + `page_count == 1` on the first verify run.
5. If the verify loop cannot reach 1 page, tighten bullets (never invent or inflate claims).
