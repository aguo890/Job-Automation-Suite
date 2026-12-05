# CV / Resume — Documentation Map

> **Pattern source:** modeled on the **sel_751_dashboard_db agentic documentation framework**
> (`AGENTS.md` entry + single-authority docs + same-change rule + decision log +
> “fast-moving fact lives in exactly one place”).
>
> Private product truth for the xAI internship platform lives outside this repo at
> `~/xAI_Internship/sel_751_dashboard_db/` (`AGENTS.md`, `CONTEXT.md`, `DESIGN_PRINCIPLES.md`,
> `INFRASTRUCTURE.md`, `FLEET_POLLING_FINDINGS.md`, …). **Do not paste secrets, IPs,
> hostnames, or live fleet counts into this repo.** Reference that tree when you need
> product depth; keep **resume-facing** truth here in portable language.

## Fresh agent: read order

| Order | Doc | Authority for |
|------:|-----|----------------|
| 1 | [CONTEXT.md](CONTEXT.md) | Domain language (Master vs tailored, angles, portable vs internal names) |
| 2 | [MASTER_CV_CONTRACT.md](MASTER_CV_CONTRACT.md) | How to edit Master CV, density rules, sync/render, file locations |
| 3 | [XAI_CAPABILITY_INVENTORY.md](XAI_CAPABILITY_INVENTORY.md) | Full xAI internship capability inventory + angle map + private→portable mapping |
| 4 | [DECISION_LOG.md](DECISION_LOG.md) | Why we chose current style (not re-derived each session) |
| 5 | [learned_lessons.md](learned_lessons.md) | Agent failure modes (stale PDF, wordiness, over-specificity) |
| 6 | [SPOKEN_ANSWERS.md](SPOKEN_ANSWERS.md) | Interview / “what did you build” talk tracks (not Master bullets) |

Root [AGENTS.md](../../AGENTS.md) points here for all Master CV / tailor work.

## Single-source rule (non-negotiable)

| Fact | Authoritative file | Everywhere else |
|------|--------------------|-----------------|
| What the Master CV *contains* (bullets on disk) | `rendercv/Master_CV.yaml` | Do not invent parallel “final” YAML copies |
| *How* Master CV is written / tailored | `docs/cv/MASTER_CV_CONTRACT.md` | AGENTS.md only links |
| *What Aaron did at xAI* (inventory, angles, private names) | `docs/cv/XAI_CAPABILITY_INVENTORY.md` | Master holds **dense portable subset** only |
| Domain terms | `docs/cv/CONTEXT.md` | Prefer these words in new prose |
| Spoken / interview answers | `docs/cv/SPOKEN_ANSWERS.md` | Use for similar oral questions; do not dump onto Master |
| Decisions | `docs/cv/DECISION_LOG.md` | Append; don’t rewrite history quietly |
| Private OT product architecture / fleet posture | `~/xAI_Internship/sel_751_dashboard_db/*` | Link; don’t copy live IPs/cadence into this repo |

## Same-change rule

When you change Master CV content, tailor behavior, or xAI resume facts:

1. Update the **authoritative** doc in the same change.
2. Append one line to `DECISION_LOG.md` if the choice is non-trivial.
3. If you re-render: write `generated_cvs/master_cv.pdf` and note that Streamlit may cache old previews.

## Code entry points

| Concern | Path |
|---------|------|
| Master YAML | `rendercv/Master_CV.yaml` |
| Mirror (keep in sync with Master) | `rendercv/Aaron_Guo_CV.yaml` |
| Orchestrator | `cv_bridge.py` → `CVOrchestrator` |
| AI tailor prompt + hallucination gate | `ai_tailor.py` |
| LLM output cleanup | `core/llm_sanitizer.py` |
| Rendered master PDF | `generated_cvs/master_cv.pdf` |
| Job-specific outputs | `generated_cvs/<job>.*` |
| Backups | `rendercv/backups/` |
