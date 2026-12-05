# Master CV Contract

> How agents must write, sync, and render the Master resume.
> Pattern: sel_751 “docs are code” + single authority + never restate live state wrongly.

**Last updated:** 2026-08-01

## Authority

| Concern | File |
|---------|------|
| On-disk Master content | `rendercv/Master_CV.yaml` |
| Sync mirror (same bytes as Master when possible) | `rendercv/Aaron_Guo_CV.yaml` |
| xAI facts / private→portable map | [XAI_CAPABILITY_INVENTORY.md](XAI_CAPABILITY_INVENTORY.md) |
| Terms | [CONTEXT.md](CONTEXT.md) |
| Tailor prompt | `ai_tailor.py` (`system_prompt`) |
| Safe save API | `CVOrchestrator.save_master_cv()` |

## Writing rules (density)

1. **One idea per bullet.** Target ~100–160 characters of substance (excluding markdown bold markers).
2. **Dense > wordy.** Ban filler: “demonstrated”, “proactively”, “extreme ownership” essays without a concrete ship.
3. **Portable by default.** Prefer “multi-site platform”, “industrial devices”, “hyperscale AI sites” over product/site codenames.
4. **Angles as comments only.** `# [backend]`, `# [OT / electrical]` — hints for the tailor, not printed on PDF.
5. **Quote strings that contain `:`** so RenderCV/YAML does not parse them as nested maps.
6. **Do not invent metrics.** Use only numbers the human has asserted (e.g. 200k+ GPUs, 80+ hr/week, ~10k+ device design target).
7. **Long inventory is OK.** Master may be multi-page; tailored output must not paste the whole role.

## What NOT to put on Master

- Live collector IPs, SSH aliases, vault paths, Okta deep links
- Internal role enum dumps (`viewer`/`engineer`/…) unless JD is security-admin
- Full product roadmaps, issue numbers, commit SHAs
- Soft personality paragraphs that aren’t selectable facts

## Edit workflow (agents)

```text
1. Read docs/cv/CONTEXT.md + XAI_CAPABILITY_INVENTORY.md (if touching xAI)
2. Edit rendercv/Master_CV.yaml (prefer ruamel / surgical search-replace; preserve comments)
3. cp Master_CV.yaml → Aaron_Guo_CV.yaml  (keep mirror in sync)
4. Re-render PDF so humans don’t stare at stale output:
     docker exec job_suite bash -c \
       'cd /app/rendercv && rendercv render Master_CV.yaml --pdf-path /app/generated_cvs/master_cv.pdf'
   or equivalent local rendercv
5. Append DECISION_LOG.md if non-trivial style/fact change
6. Tell user: open generated_cvs/master_cv.pdf (hard-refresh Streamlit if needed)
```

**Never** claim “CV updated” if only chat text changed. On-disk YAML + re-render is the bar.

## YAML / RenderCV gotchas

- Unquoted `key: value`-looking bullets fail validation (`Input should be a valid string`).
- `cv_bridge.generate_tailored_cv(..., use_ai=False)` injects `cv.sections.summary.0` — Master may not have a `summary` section; prefer direct `rendercv render` for master PDF, or pass empty overrides carefully.
- Discovery order: `Master_CV.yaml` preferred; orchestrator may also find `Aaron_Guo_CV.yaml` / examples — keep Master canonical.

## AI tailor contract (summary)

Full prompt lives in `ai_tailor.py`.

### Input layers

1. **JD text**  
2. **External role intelligence** (via AI Prompt Guide Phase 0 + web search — not in-suite)  
3. **Master CV** — only source of *candidate* claims  

### Manual external prompt (Streamlit)

**UI:** CV Editor → **📘 AI Prompt Guide** (`job-scraping-app/pages/4_📝_CV_Editor.py` → `show_ai_prompt_guide`).

Phase 0 requires the external model to **web-search beyond the JD** (company stack, similar roles, tools they use/need) before drafting. Research keywords may only land on the resume if Master supports them.

### Behavioral contract

1. Master = **capability inventory** → REFRAME + SELECT, don’t paste all bullets.
2. Infer JD **angle(s)** first; state them in `strategy_brief`.
3. Drop codenames unless JD is domain-specific.
4. Merge inventory lines into 3–6 high-signal bullets for the top role.
5. Exact company + title; no invented stack for JD keyword stuffing.
6. Target ~1.0–1.25 pages tailored.
7. Skills the JD/research want that Master lacks → `gap_analysis` only (never fabricate).

## Sync matrix after xAI edits

| File | Action |
|------|--------|
| `rendercv/Master_CV.yaml` | Edit |
| `rendercv/Aaron_Guo_CV.yaml` | Copy from Master |
| `generated_cvs/master_cv.pdf` | Re-render |
| `docs/cv/XAI_CAPABILITY_INVENTORY.md` | Update if new capabilities/facts |
| `docs/cv/DECISION_LOG.md` | Append if style/policy change |
