# Angle matrix proposal — 2026-12-05

> **Proposal only.** This document does **not** change `filtering.yaml`. A human pastes
> the block in §4 and re-runs the analysis. Nothing here is auto-applied.
>
> Evidence: `~/Github/apply-private/apply/CALLBACK_ANALYSIS.md` (generated 2026-12-05
> from 57 applications) + `APPLICANT_PROFILE.md` (Tier A/B/C + fit-first directive,
> 2026-11-27). Method and thresholds: [CALLBACK_LOOP.md](CALLBACK_LOOP.md).
> Current list: `job-scraping-app/config/filtering.yaml` lines 15–52.

**Inputs at a glance:** 57 applications, 13 human replies (4 interviews, 9 rejections),
44 still silent, all rows ≤14 days old. 4/29 hardware-adjacent applications produced an
interview, 0/28 pure-software. Every confident interview is on a Tier A/B physical role.

---

## 1. Current `titles.high_priority`, annotated

One row per keyword, in file order. *Angle* is the callback-report bucket the keyword can
feed (per `ANGLE_RULES` in `scripts/callback_analysis.py`). *Evidence* is the strongest
thing actually observed for that family; `1/10 (1/9 confident)` is the report's own n and
callback rate. **`unevaluated` = no application in the 57 ever carried this keyword**, so
the list entry is a strategy bet, not an evidence claim.

| # | Keyword | Feeds | Evidence | Read |
|---:|---|---|---|---|
| 1 | `Forward Deployed` | `fde` | 1/10 apps, **0/9 confident**, 2 replies (both rejections), 6d median | 0-callback, but only 2 replies ⇒ **hold** (§2c), not a rule-legal demotion |
| 2 | `Physical AI` | `fde` | Nebius "FDE, Physical AI Infrastructure" → rejection 4d; no literal `Physical AI` title interviewed | one negative row; also over-covers physical roles that are not FDE |
| 3 | `AI Infrastructure` | `ai-agent-platform` + `infra-platform` | 0/3 confident (agent) / 0/6 (infra, 1 rejection) | no positive signal; shared by two unproven angles |
| 4 | `Data Center Automation` | `datacenter-controls` | 1/10 (1/9 confident, 10%) — Fluidstack ×2 open, Cloudflare DCSC rejection | **family leading**; Lambda's winning title was *Data Center Tooling*, which this does **not** match |
| 5 | `Intern` | entry gate | all 57 rows are new-grad/intern-class | structural, **unevaluated as an angle signal** |
| 6 | `Internship` | entry gate | — | same |
| 7 | `New Grad` | entry gate | Palantir "New Grad", SambaNova "New Grad" | same |
| 8 | `University Grad` | entry gate | — | same |
| 9 | `Entry Level` | entry gate | — | same |
| 10 | `Junior` | entry gate | — | same |
| 11 | `Associate` | entry gate | Databricks Associate FDE (score 120, silent) | same; note the 120 score — the gate is not a quality signal |
| 12 | `'2026'` | entry gate | — | year filter, **unevaluated** |
| 13 | `Early Career` | entry gate | — | same |
| 14 | `Rotation` | entry gate | no rotated rows in the appendix | **unevaluated** |
| 15 | `Rotational` | entry gate | — | same |
| 16 | `Linesight` | none | no Linesight application; also duplicated in `tiered_skills.tier3` | **unevaluated**, and a *company* name in a title keyword list — suspect |
| 17 | `ERP` | `manufacturing-test` | no ERP-titled application | **unevaluated** (angle leading 1/11) |
| 18 | `PLC` | `datacenter-controls` | no PLC-titled application; SEL "SCADA Automation Engineer" ingested, never applied | family-level only |
| 19 | `MES` | `manufacturing-test` | no MES-titled application | **unevaluated** |
| 20 | `Manufacturing` | `manufacturing-test` | 1/11 (9%) — Astranis interview; Anduril manufacturing role open | **family leading** |
| 21 | `Industry 4.0` | `manufacturing-test` | no matching title | **unevaluated** |
| 22 | `IIoT` | `manufacturing-test` | no matching title | **unevaluated** |
| 23 | `SCADA` | `datacenter-controls` | no SCADA-titled application (supply only, via Workday/SEL) | family-level only |
| 24 | `Automation` | DC + manufacturing | Fluidstack DC Automation (open), Zoox Automation Engineer (open), Cloudflare DCSC (rejection) | **family leading**; also substring-covers `Test Automation` (§2a note) |
| 25 | `Digital Twin` | none | no matching title | **unevaluated** |
| 26 | `Supply Chain` | none | no matching title; no angle rule matches it | **unevaluated**, plausibly noise |
| 27 | `Controls` | `datacenter-controls` | 1/10 (1/9 confident) — Reflex, Physical Intelligence, OpenAI BMS & EPMS all open | **family leading**; broadest boost in the file |
| 28 | `Controls Engineering` | `datacenter-controls` | no exact title; redundant with 27/29 | **unevaluated**, redundant |
| 29 | `Controls Engineer` | `datacenter-controls` | OpenAI "Controls Engineer, BMS & EPMS" (open 9d), Reflex, Physical Intelligence | **family leading**; this is what carried the OpenAI Tier A row |
| 30 | `Automation Engineer` | DC + manufacturing | Cloudflare DCSC, Zoox, Fluidstack | **family leading** |
| 31 | `Electrical Engineer` | DC / power | no matching application | **unevaluated**; profile deprioritises pure-electrical |
| 32 | `Instrumentation & Controls (I&C) Engineer` | `datacenter-controls` | **dead literal**: the boost is plain substring `good_word in title_lower` (`processor.py:723`), so it needs the exact `&` + `(I&C)` spelling; no real title uses it. Oklo's "Instrumentation **and** Controls Engineer" matched via #29 instead | redundant; **safe to delete** (not in this diff — see §3) |
| 33 | `PLC Programmer` | `datacenter-controls` | no matching application | **unevaluated** |

**Scoring mechanics that bound every effect below** (checked in code, not assumed):

- `high_priority` is a **flat +50 once per posting**, not +50 per keyword — `processor.py:723`
  (`if any(...): score += 50`). Adding ten keywords does not compound; it only widens the
  set of titles that get the same +50.
- The same list is also the **hard-gate title allowlist** — `utils/smart_filter.py:150-155`
  (`title_is_relevant`), applied in `fetchers.py:223` before scoring. So a promotion can
  also make a title *ingestable* that today is dropped as "not tech".
- `titles.neutral` is **not** "unboosted, still ingested". It is only a YOE-penalty bypass
  list (`processor.py:734`). See §2c — this is why demotion is a *deletion*, not a move.
- `tiered_skills.tier3` adds **+50 per matched skill** anywhere in title+description, so a
  few proposed words stack: `Commissioning` is already tier3, and `Data Center Tooling`
  already collects "Data center" tier3. Those hit **+100 total** after promotion.

---

## 2. PROPOSED DIFF

All changes are inside `titles.high_priority`. No other key changes. Eleven additions,
**zero deletions**, one pre-written deletion held for the next sweep.

### 2a. Core promotions — apply now (6)

Each is a title observed on a real row in the leading physical-world families.

| Keyword | Feeds | Evidence grade | Why now | Expected score effect |
|---|---|---|---|---|
| `Data Center Tooling` | `datacenter-controls` | **E1** — exact title of the **only Tier A interview** (Lambda Labs, 1 of 1 confident DC callbacks) | the winning title scored 609 with **no** title boost; it is the family's proof case and is not matched by any current entry | +50, and stacks with the existing "Data center" tier3 → +100 on such titles |
| `Production Test` | `manufacturing-test` | **E1** — exact title of the **only manufacturing interview** (Astranis "Hardware/Production Test Software Engineer", 342) | family's proof case, currently unboosted; no existing entry contains "test" | +50 (+10 standard engineering already present) |
| `Test Engineer` | `manufacturing-test` | **E2** — Pure Storage "Server Test Engineer" (Tier A, open 7d) | the literal title form of the one manufacturing keyword family that is replying | +50 |
| `Validation Engineer` | `manufacturing-test` | **E2** — Astera Labs "System Validation Engineer" (Tier A, open 7d); `Validation Engineer` is also an `ANGLE_RULES` term | family-defining title, zero current coverage; ingestable today only because it contains "engineer" | +50 |
| `BMS` | `datacenter-controls` | **E2** — OpenAI "Controls Engineer, **BMS** & EPMS" (Tier A, open 9d) | named in the Tier A rubric *and* in the interview-family role; no current coverage | +50; also widens the hard gate to "BMS Specialist"-class titles (see risk note) |
| `EPMS` | `datacenter-controls` | **E2** — same OpenAI row | same | +50 |

### 2b. Definitional promotions — apply in the same paste (5)

No per-keyword callback exists (grade **E3**: angle definition / profile Tier A). They are
cheap, reversible, and each closes a real title-phrasing gap in a family that *is* producing
interviews. Kept separate so the weaker basis is visible, not buried.

| Keyword | Feeds | Basis | Expected score effect |
|---|---|---|---|
| `DCIM` | `datacenter-controls` (angle definition, literal) | profile Tier A list, first item after BMS/EPMS; zero coverage today | +50 (no tier3 token exists — see follow-up in §3) |
| `Commissioning` | `datacenter-controls` | profile Tier A "fleet / commissioning / telemetry software"; already a tier3 skill | **+50 more** (titles already get tier3 +50) |
| `Critical Facilities` | `datacenter-controls` | profile Tier A "data hall / critical facilities software"; supply grew on 2026-12-05 when QTS/Equinix/Vantage Workday boards went live | +50 |
| `Facilities Telemetry` | `datacenter-controls` | profile Tier A telemetry line; two-word phrase per the CALLBACK_LOOP guard rail (avoids boosting every observability product) | +50 |
| `Instrumentation Engineer` | `datacenter-controls` | `instrumentation` is an `ANGLE_RULES` term and profile Tier A word; the only current entry is the dead literal #32 | +50 |

**Explicitly *not* added, with reasons:**

- `Test Automation` (named in the brief) — **already covered**: `Automation` is a high_priority
  substring, so "Software Test Automation Engineer" already receives the +50. Adding it would
  be a no-op line in the file.
- `Plant Control`, `Switchgear` — profile words, but rare as *titles*; `Switchgear` is already
  tier3 (+50) and mostly appears in descriptions. Revisit only if a title shows up.
- `Diagnostics` — the one diagnostics row (Agility Robotics) was a rejection, and as a single
  broad word it also pulls observability/diagnostics products (guard-rail violation).
- `Integration Engineer` / `Test Infrastructure` — 4 integration-titled Tier A rows
  (Zoox, Sunday Robotics, Relativity, Figure) are **all still silent**; no reply to attribute.
  Pre-written in §3 as the next promotion.
- `Solutions Engineer` / `Deployment Engineer` / `Applied AI Engineer` — these are `fde`
  keywords; the angle is 0/9 confident. Adding them now would inflate the worst family.
- `Security Engineer` / `IAM` — angle is 0/5 with 3 replies; see §2c.
- `Product Engineer` — blocked by `NO_KEYWORD_PROMOTE` (Neuralink's callback is a BCI
  hardware role, not evidence for generic product SWE), and would match Hadrian/Baseten-class
  Tier C rows.

### 2c. Demotions — **no deletions proposed this sweep** (and why the brief's two candidates don't qualify)

The demotion rule (CALLBACK_LOOP §7) is **≥3 human replies and zero interviews**. Applying it
literally:

| Angle | n | Replies | Interviews | Rule result | YAML action |
|---|---:|---:|---:|---|---|
| `security` | 5 | **3** (median 6d, all rejections) | 0 | **qualifies for demotion** | **none possible — no security keyword is in `high_priority` today** (`EXISTING_COVERAGE["security"] = []`) |
| `fde` | 10 | **2** | 0 | **does not qualify — hold** | none this sweep; deletion pre-written in §3 |
| `infra-platform` | 6 | **1** | 0 | does not qualify — hold | none (`AI Infrastructure` also feeds the unproven agent angle) |
| `fullstack-product` | 8 | 1 | **1** | leading, but `NO_KEYWORD_PROMOTE` | none possible — no generic product keyword present |

**Security — the demotion is already in force.** There is nothing to move: the boost path
never contained `Security`, `IAM`, `Infrastructure`, or `Platform`. Do **not** add them to
`titles.exclude`: exclusion is a hard ingest gate (`smart_filter.py:347-354`), the profile keeps
Tier C at a ~2/day cap, and security JDs are cheap to score. Residual inflation of these rows
comes from `tiered_skills.tier2` auth words (`SSO`, `RBAC`, `Okta`, `OIDC`, `JWT`, `OAuth`,
`LDAP` — +20/hit in description text), **not** from titles. Removing those would also tax Tier A
JDs that mention SSO/RBAC for their own admin consoles — not worth it, so no tier2 change.

**FDE — deliberately held, not demoted.** 0/10 looks damning, but 8 of 10 are silent and only
**2** are human replies; the documented threshold is 3. Demoting a 10-application pipeline on
one extra rejection is exactly the noise the rule exists to prevent.

If the next sweep returns **one more** FDE rejection, this is the block to run — and note it is
a **deletion, not a move to `neutral`**:

```yaml
# FDE demotion — ONLY once fde has >=3 human replies and still 0 interviews.
# DELETE this line from titles.high_priority:
#   - Forward Deployed
```

Why not `neutral`: `neutral` entries are injected into the YOE `bypass_keywords`
(`processor.py:734`), so moving `Forward Deployed` there would make FDE postings **skip** the
over-bar YOE penalty — the opposite of deprioritising them, and it would let 7+yr FDE roles
escape the `yoe_overbar_ceiling`. Deletion is the correct demotion primitive.

Two corrections to the brief's premise, for the record:

1. **"Demotion changes ranking, not ingestion" is only true when the title carries a tech
   indicator.** `title_is_relevant` uses `high_priority` OR `DEFAULT_TECH_INDICATORS`
   (`engineer`, `developer`, `data`, `scientist`, `analyst`, `intern`, `researcher`,
   `technical`, `software`, `machine learning`). Deleting `Forward Deployed` keeps
   "Forward Deployed **Engineer**" ingestable (via "engineer") but would drop a bare
   "Forward Deployed — Applied AI" title before it is ever scored. Acceptable here; it is a
   real effect, not a ranking-only one.
2. **Promotions also widen the hard gate.** `DCIM` / `BMS` / `EPMS` are single tokens, so
   `BMS Technician` and `DCIM Specialist` become ingestable where today they are dropped.
   That is mostly good (QTS/Equinix/Vantage now publish on Workday as of 2026-12-05), but the
   profile deprioritises field/hardware roles. **Watch the next scraped batch**: if
   technician-class rows appear in the feed, add `Technician` to `titles.exclude` rather than
   reverting the promotions.

---

## 3. HOLD — evidence too thin to act on

| Item | Why held | Revisit trigger |
|---|---|---|
| `fde` demotion (10 apps, 2 replies) | one reply short of the ≥3 rule; 8 silent | **≥3 replies** on fde, still 0 interviews |
| `ai-agent-platform` (confident 0/3, 0 replies) | zero human reply on any confident row; its only interview was the seed-lane Torus row (`*`, excluded) | first confident reply, or n ≥ 5 |
| `infra-platform` (6 apps, 1 reply) | one rejection; `AI Infrastructure` is shared with the agent angle so a demotion would hit both | ≥3 replies |
| `other` (n = 2) | below `--min-n 3` | n ≥ 3 |
| All 4 interview "winners" | each family has exactly **one** interview — Lambda, Astranis, Neuralink, Torus (seed-lane). Ordering by rate is noise until **~15–20 applications per angle** (CALLBACK_LOOP §8) | next **~10 responses** (CALLBACK_LOOP §7 cadence), or an angle reaching n ≥ 15 |
| `Integration Engineer`, `Test Infrastructure` | 4 Tier A integration rows, **0 replies** | first human reply in that cohort → promote immediately |
| `Instrumentation & Controls (I&C) Engineer` (#32) deletion | dead literal, but deleting costs nothing and gains nothing measurable — kept out of this diff to keep it minimal | batch with any future cleanup; no urgency |
| `Linesight` (#16), `Supply Chain` (#26), `Digital Twin` (#25) | never tested; `Linesight` is a company name, `Supply Chain` matches no angle | delete on the next cleanup pass if still at zero rows |
| **tier3 gap**: `BMS`, `EPMS`, `DCIM`, `telemetry`, `instrumentation` are absent from `tiered_skills.tier3` | a pure BMS/EPMS JD earns **no domain skills bonus at all** today; out of scope for a title-list proposal | separate tier3 proposal, after the title diff settles |
| 44 still-silent applications | the per-angle table will move on its own; half the sample has not spoken | re-run `python scripts/callback_analysis.py` after every Gmail sweep |

**Do not read this proposal as "the data proves the thesis."** It does not. It says: two
physical-world families produced every confident interview, the pure-software side produced
none in 28 tries, and the winning titles were mostly *unboosted* — so the cheap, reversible
move is to make those exact phrasings boostable while the sample grows. That is a ranking
bet worth $0 to place, not a validated winner.

---

## 4. Paste-ready YAML + rollback

### Apply

`filtering.yaml` is **gitignored** (`job-scraping-app/.gitignore:56` → `config/*.yaml`) and
untracked inside the submodule, so **`git revert` / `git checkout` cannot roll it back** —
they will error with "did not match any file(s) known to git". Back up first:

```bash
cd /Users/aaronguo/Github/Job-Automation-Suite
cp job-scraping-app/config/filtering.yaml job-scraping-app/config/filtering.yaml.bak-2026-12-05
```

Then replace the whole `titles:` block (lines 15–52) with this. Only `high_priority` changed;
`neutral` and `exclude` are byte-identical to today. The 11 new lines are marked `# NEW`.

```yaml
titles:
  high_priority:
  - Forward Deployed
  - Physical AI
  - AI Infrastructure
  - Data Center Automation
  - Intern
  - Internship
  - New Grad
  - University Grad
  - Entry Level
  - Junior
  - Associate
  - '2026'
  - Early Career
  - Rotation
  - Rotational
  - Linesight
  - ERP
  - PLC
  - MES
  - Manufacturing
  - Industry 4.0
  - IIoT
  - SCADA
  - Automation
  - Digital Twin
  - Supply Chain
  - Controls
  - Controls Engineering
  - Controls Engineer
  - Automation Engineer
  - Electrical Engineer
  - Instrumentation & Controls (I&C) Engineer
  - PLC Programmer
  # NEW 2026-12-05 — datacenter-controls (see docs/scraping/ANGLE_MATRIX_PROPOSAL.md)
  - Data Center Tooling
  - BMS
  - EPMS
  - DCIM
  - Commissioning
  - Critical Facilities
  - Facilities Telemetry
  - Instrumentation Engineer
  # NEW 2026-12-05 — manufacturing-test
  - Production Test
  - Test Engineer
  - Validation Engineer
  neutral:
  - II
  - III
  exclude:
  - Senior
  - Sr
  - Sr.
  - Staff
  - Principal
  - Lead
  - Director
  - Manager
  - VP
  - PhD
  - Ph.D
  - Doctorate
  - MBA
  - Postdoc
  - Masters
  - Master's
  - Hardware
  - Firmware
  - Perception
  - Mechanical
  - iOS
  - Android
  - FPGA
  - ASIC
  - Account Executive
  - Sales
  - Recruiter
  - Sourcer
  - Talent
  - HR
  - People
  - Legal
  - Counsel
  - Policy
  - Finance
  - Accounting
  - Marketing
  - Producer
  - Creative
  - Support
  - Success
  - Operations
  - Executive Assistant
  - Mechanical
```

### Verify, then re-run the loop

```bash
cd /Users/aaronguo/Github/Job-Automation-Suite
venv/bin/python -c "import yaml;d=yaml.safe_load(open('job-scraping-app/config/filtering.yaml'));print(len(d['titles']['high_priority']))"
# expect 44 (33 + 11)
venv/bin/python scripts/callback_analysis.py --today 2026-12-05
```

### Rollback — one line

```bash
cp job-scraping-app/config/filtering.yaml.bak-2026-12-05 job-scraping-app/config/filtering.yaml
```

There is no git-based rollback for this file. If the backup is missing, delete the 11 lines
marked `# NEW` plus their two comment lines — that restores the list exactly.

**Expected aggregate effect:** up to 11 additional title phrasings earn +50 once (not
+110), a handful of such titles (Data Center Tooling, Commissioning) reach +100 via existing
tier3 overlap, and the hard gate admits BMS/DCIM-specialist phrasings it currently drops.
Ranking order inside the already-ingested set is otherwise unchanged; nothing is removed, so
no existing feed row can disappear from this diff.

---

## 5. Recommendation

**Apply the 11 additions. Apply no deletions.** Basis, in order of strength:

1. Domain, not logo, is the only signal that survives the sample: 4/29 physical vs 0/28
   software. Every promotion above is a physical-world title phrasing.
2. Both leading families' winning titles (`Data Center Tooling`, `Production Test`) were
   **unboosted** when they converted — the keywords are literally missing, which is a
   coverage bug regardless of the sample size.
3. The two "demote" candidates are already demoted (`security`, no keyword present) or below
   the documented reply threshold (`fde`, 2 of 3 replies). Acting on FDE now would be the
   first violation of the loop's own guard rail.
4. Cost of being wrong is one +50 on a handful of rows, reversible with one `cp`. Cost of
   waiting is missing the next colo/fab posting under the new Workday boards.

Re-run after each Gmail sweep; the fde deletion and the `Integration Engineer` promotion are
both pre-written above and should be applied the moment their thresholds trip.
