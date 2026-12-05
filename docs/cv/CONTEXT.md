# CV Domain Context

> Canonical glossary for Master CV + AI tailoring. Root `AGENTS.md` and other docs **defer** to this file for terms.
>
> **_Avoid_** = prefer the canonical term in new prose — not a hard ban on code identifiers.

## Language

**Master CV**:
The long-form, human-owned source YAML (`rendercv/Master_CV.yaml`). It is a **capability inventory**, not a job-specific resume. It is intentionally longer than a 1-page application CV.
_Avoid_: treating Master as the final PDF copy-paste; “the resume” when you mean a tailored output.

**Tailored CV**:
A job-specific render produced by `ai_tailor` + `cv_bridge` (or manual edit), written under `generated_cvs/`. Company names and official titles must match Master (hallucination gate).
_Avoid_: overwriting Master with a tailored version.

**Angle**:
A JD-facing facet used to *select* Master bullets (e.g. `backend`, `OT`, `infra`, `product`, `cross-team`, `pace`). Encoded as YAML comments like `# [OT / electrical]` above Master bullets. The tailor **picks angles first**, then reframes.
_Avoid_: dumping all angles into every tailored PDF.

**Portable language**:
Resume-safe wording that generalizes (e.g. “multi-site industrial config platform”, “hyperscale AI sites”) so one inventory can serve SWE, controls, infra, and product JDs.
_Avoid_: leading with internal product codenames or site nicknames on a general SWE resume.

**Internal / private name**:
Product or site names used on the job (e.g. Breaker Dashboard, Colossus, Power Path). Documented in `XAI_CAPABILITY_INVENTORY.md` and in `~/xAI_Internship/sel_751_dashboard_db/`. Allowed on Master only when portable phrasing is insufficient *and* the JD is domain-specific; default is portable.
_Avoid_: pasting private IPs, SSH hosts, org secrets, or live fleet cadence into this repo.

**Dense bullet**:
One idea, ~1 line, Action + tech/capability + metric/outcome when known. Prefer many short inventory lines over few essay paragraphs.
_Avoid_: “wordy ownership essays”, soft filler (“demonstrated strong self-direction…”).

**Capability inventory**:
The Master’s job: store *everything true* the tailor might need later. Completeness lives in inventory docs + Master; *brevity* lives in tailored output.
_Avoid_: deleting Master bullets just to make the raw Master PDF pretty (use tailor for length).

**Hallucination gate**:
`ai_tailor.validate_integrity` — blocks invented companies and changed official titles. Does **not** by itself prevent wordy or off-angle bullets; angle selection is the prompt’s job.
_Avoid_: assuming the gate guarantees a good resume.

**Selective patching**:
`cv_bridge` / tailor apply AI deltas only to high-signal experience/projects; header, education, structure, and comments stay human-authored (`ruamel.yaml`).
_Avoid_: full-file `yaml.dump` of Master (destroys comments).

**Spoken answer**:
A human-owned interview talk track in `docs/cv/SPOKEN_ANSWERS.md`. Use it when the question matches a listed trigger (“what did you build,” impact, proudest project). It may use private names (e.g. Breaker Dashboard) because it is *said*, not printed.
_Avoid_: pasting spoken paragraphs onto Master or a tailored PDF; silently rewriting Aaron’s canonical wording.

**Render vs source**:
Editing `Master_CV.yaml` does **not** update an already-open PDF or Streamlit session by magic. Authoritative preview after edit: re-render → `generated_cvs/master_cv.pdf` (and/or hard-refresh CV Editor).
_Avoid_: “the CV wasn’t updated” when only the YAML changed and the PDF is stale.

## Roles (auth n/a)

This suite has no plant RBAC. “Operator” in other repos means HMI persona — not used here.

## External systems (resume-relevant)

| System | Role |
|--------|------|
| RenderCV | YAML → Typst/PDF |
| DeepSeek reasoner (default) | Delta-optimization tailor |
| Streamlit CV Editor | Human edit + one-click tailor |
| `~/xAI_Internship/sel_751_dashboard_db` | Private source of product depth for xAI work (agent framework reference) |
