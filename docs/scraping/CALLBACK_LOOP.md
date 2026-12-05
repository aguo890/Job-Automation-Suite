# Callback loop — turning application outcomes into targeting decisions

The apply skill says: *"Every ~10 responses: compute callback rate per angle and
promote winners in the angle matrix."* This doc is the operating manual for that
loop. The work is done by [`scripts/callback_analysis.py`](../../scripts/callback_analysis.py);
its output is `~/Github/apply-private/apply/CALLBACK_ANALYSIS.md`.

Two questions, one script:

1. Which **resume angle** is producing interviews, and which is producing only
   rejections or silence?
2. Which **tier** (Aaron's A/B/C rubric) and which **domain** is producing them?

Everything is local markdown/JSON analysis. No network, no browser, no LLM, no
writes to the logs.

---

## 1. Run it

```bash
# default: read ~/Github/apply-private/apply, write CALLBACK_ANALYSIS.md there
python scripts/callback_analysis.py

# explicit output path (the --out contract)
python scripts/callback_analysis.py --out /tmp/CALLBACK_ANALYSIS.md

# reproducible date + a different log directory
python scripts/callback_analysis.py --today 2026-12-05 --apply-dir ~/Github/apply-private/apply

# less noisy stdout
python scripts/callback_analysis.py --quiet
```

Optional flags: `--min-n` (default 3) sets how many applications an angle needs
before it can be called a winner or loser.

Exit code `0` = report written. `1` = no submitted applications parsed (the
report is not written, stdout says why). Parsing problems never abort the run;
they are counted and listed under *Method & data quality → Parsing warnings*.

### When to run

- After every Gmail response sweep (`job-apply` step 7), i.e. whenever
  `RESPONSE_TRACKER.md` gains a row or changes a status.
- When ~10 new responses have accumulated.
- Before a big batch, to re-rank which families deserve the slots.

Cheap enough to run on every sweep; takes about a second.

---

## 2. What it reads (all read-only)

| File | Used for | If missing |
|---|---|---|
| `apply-private/apply/APPLICATION_LOG.md` | the application list: date, company, role, req, tailored PDF, status, notes | fatal (exit 1) |
| `apply-private/apply/RESPONSE_TRACKER.md` | human-maintained angle label, status, first-response latency | warns and continues with log-only signals |
| `apply-private/apply/APPLICANT_PROFILE.md` | presence check; the A/B/C rubric lives in this doc | warns, rules still apply |
| `job-scraping-app/data/jobs_agg.json` | scraper score / salary for the matched posted role | warns, score column becomes `—` |
| `job-scraping-app/data/tracking.json` | overlay only: how many rows the dashboard has marked Applied | warns, count is 0 |
| `job-scraping-app/config/filtering.yaml` | current `titles.high_priority`, to diff suggested keywords | warns, keyword diff disabled |

The script never writes any of these. The only file it writes is `--out`.

---

## 3. Counting rules

| Term | Definition |
|---|---|
| **Application** | A log row whose status is Submitted / Interview / Rejected. One per company+role, duplicates merged. |
| **Response** | Any **human** reply: interview invite *or* rejection. |
| **Callback** | **Interview only** (invite, scheduling, screen, completed). This is the rate that matters. |
| **Open** | No human reply yet. |
| **Not an application** | `Closed (404)`, `Closed (up-leveled)`, `Parked (login-walled)`. Excluded, counted separately. |
| **Not a response** | Auto-acknowledgements ("we received your application"), portal banners, the email-verification code email. |

Why split response from callback: a rejection is information (the resume cleared
whatever screen), but it is not demand. Reporting both stops a fast-rejection
family from looking "engaged".

### Dedupe

Rows are merged on `company + role` (parenthetical recruiter/rename suffixes
stripped). This catches:

- two `Submitted` rows for the same company+role (rare, e.g. a re-logged submit);
- a recruiter follow-up row (`2026-11-29 | Lambda | … (recruiter rename)`) merged
  into the original submission (earliest date wins, interview signal preserved).

`Parked` / `Closed` rows are dropped before the merge, so a role that was parked
and later submitted is counted once — as the submission.

The merge count appears in the data-quality table, and every merge is listed in
the warnings block so it is auditable.

### Latency

`Median reply (d)` is days from submission to first human reply. Source order:

1. an explicit `(4d)` annotation in the tracker/log;
2. else the earliest ISO date in the merged notes that is at least 1 day after
   submission (interview notes are written as `2026-12-03 UPDATE: interview …`).

It is approximate and labelled as such. Do not build decisions on it beyond
"this family answers in about a week".

---

## 4. Angle classification

Priority: **tracker label → role title → notes**.

1. If `RESPONSE_TRACKER.md` has an `Angle used` value mapped in
   `TRACKER_ANGLE_MAP`, that wins (a human already decided). Confidence: high.
2. Otherwise the ordered regex table `ANGLE_RULES` is applied to the **role
   title**, first match wins. Confidence: high.
3. Only if the title is generic (`Member of Technical Staff`, `Founding
   Engineer`, `Software Engineer`) are the `NOTES_ANGLE_RULES` applied.
   Confidence: medium, shown as `†` in the appendix.

The eight angles and what they capture:

| Angle | Captures |
|---|---|
| `datacenter-controls` | data center / DCIM / BMS / EPMS, plant & I&C controls, SCADA/PLC/Modbus, commissioning, power |
| `manufacturing-test` | manufacturing, production test, validation, diagnostics, hardware+software integration |
| `fde` | forward-deployed, solutions, applied-AI customer-facing, deployment |
| `ai-agent-platform` | AI platform, agents/AgentOps, evals, inference product, LLM tooling |
| `infra-platform` | infrastructure/platform/production engineering, fleet, cluster, SRE |
| `security` | product or infrastructure security, IAM, zero-trust |
| `fullstack-product` | full-stack, front-end, product engineer, DB/API product, generic SaaS |
| `other` | nothing matched (seed-lane founding-engineer roles) |

Order matters. Specific examples of why:

- `security` is checked before `infra` so *Infrastructure Security Engineer* is
  security, not infra.
- `datacenter-controls` before `manufacturing` so *Data Center Test Engineer*
  stays DC.
- `fde` before `ai-agent-platform` so *Applied AI Engineer (Customer Facing)* is
  FDE. *AI Engineer (physical infrastructure)* is intentionally
  `ai-agent-platform` — the title says AI engineer, and the physical-infrastructure
  framing is handled by the domain flag instead.
- `fullstack-product` matches `BCI` and `Software and AI`, which is how
  *Software Engineer, BCI Applications* lands in the product bucket while the
  domain flag keeps it marked hardware.

To add or change a rule, edit `ANGLE_RULES` / `NOTES_ANGLE_RULES` in the script
and say why here. The appendix lists every row, so a bad rule is visible.

### Low-confidence rows (seed lane)

The six YC `workatastartup.com` applications used **one** generalist resume
(`seed_lane_generalist.pdf`). A callback there cannot be attributed to a resume
angle, only to the founder letter / role. Those rows are:

- still counted in the per-angle tables (so the denominators stay honest),
- marked `*` in the appendix,
- **excluded from promote/demote decisions** and listed under
  *Excluded from the decisions above*.

Without this, a single seed-lane reply would "promote" an angle that was never
actually used.

---

## 5. Tier classification

Tier comes from the angle, then two promotions, matching the rubric in
`APPLICANT_PROFILE.md`:

| Angle | Base tier |
|---|---|
| datacenter-controls, manufacturing-test | **A** |
| fde, ai-agent-platform, infra-platform | **B** |
| security, fullstack-product, other | **C** |

Promotions:

- **→ A** if the company or role matches `A_COMPANY_PAT` (Hadrian, Gecko,
  Anduril, Cloudflare, Oklo, Pure Storage, Astranis, Agility, Fluidstack, Lambda,
  OpenAI) — employers whose product *is* the Tier A domain, where the title
  under-describes the job.
- **→ B** from C when the role is hardware/physical, or when the row is a
  seed-lane high-growth startup (the profile's "high-growth startups where
  breadth is the pitch" bucket).

`other` stays C unless one of those applies, so founding-engineer rows at YC
startups are B (adjacent bet) rather than C (filler).

### Domain flag

Independent of tier: `physical/hardware-adjacent` vs `pure software/product`.
It is a keyword flag with two levels of strictness — generic words (`test`,
`integration`, `controls`, `fleet`, `power`, `server`) only count in the **role
title**, while specific words (manufacturing, data center, DCIM, BMS, EPMS,
robot, hardware, BCI, PLC, SCADA, switchgear, instrumentation, commissioning)
also count in the opening notes. That stops *"integration angle"* or *"access
control"* in a note from mislabelling a software role as hardware.

The split exists because the tier table and the angle table can both be right
while the real driver is domain. It is the first thing to check when the
per-angle table looks flat.

---

## 6. Reading the report

Sections, in order:

1. **Headline** — totals, response vs callback rate, whether any angle actually
   separates, and the domain split. If the best angle has one interview, it says
   so instead of crowning a winner.
2. **Bottom line** — the two or three claims strong enough to act on, with the
   Tier C comparison and the fast-rejection families.
3. **Per-angle scoreboard** — n, open, responses, interviews, rejections, rates,
   median reply, avg score, verdict. *Verdict ignores low-confidence rows.*
4. **Per-tier scoreboard** and **domain split**.
5. **Cohort by submit date** — the confound to keep in mind: older cohorts have
   had more time to reply.
6. **Promotions / demotions** — see below.
7. **Method & data quality** — counts, excluded rows, warnings.
8. **Appendix** — every row with angle, tier, domain, response, age, score.

Verdict vocabulary:

| Verdict | Meaning |
|---|---|
| `leading` | ≥1 confident interview at n ≥ 3 |
| `replies only (no interview)` | human replies, none positive |
| `low-confidence callback only` | the only interview is a seed-lane row |
| `no responses yet` | nothing human back |
| `insufficient (n<3)` | below the minimum sample |

---

## 7. Acting on it (the promotion rules)

The script proposes; a human applies. It **never** edits `filtering.yaml`.

- **Promote** = angle has ≥1 confident interview at n ≥ `--min-n`.
  Suggests concrete `titles.high_priority` additions from `PROMOTION_KEYWORDS`,
  diffed against the file, and lists which existing entries already cover the
  family (so you do not double-add `Controls` when `Controls Engineer` is there).
- **Hold** = 1–2 replies, none positive. Not enough to condemn; do not add
  keywords yet.
- **Demote** = ≥3 replies, zero interviews. Do not add the mapped keywords; drop
  generic `Infrastructure` / `Platform` / `Security` / `IAM` from any boost.
  Nothing is removed from the file automatically — the YAML is a suggestion.
- **No signal yet** = zero replies on confident rows. Wait.

Two guard rails:

- Angles in `NO_KEYWORD_PROMOTE` (`fullstack-product`, `other`) never generate a
  generic keyword suggestion. Neuralink's callback was a BCI hardware role; that
  is not evidence for boosting `Product Engineer`.
- Prefer **two-word phrases** when applying suggestions (`Data Center Tooling`,
  `Production Test`) over single broad words (`Telemetry`), to avoid promoting
  every observability product on the board.

After applying a change: re-run the script and note the date. The next report
will show the new state; do not edit old reports.

### What "promote winners in the angle matrix" means in practice

The angle matrix lives in `.agents/skills/resume-tailor/` (see its SKILL.md).
Promotion there means: the winning angle's bullets/scene get first pick when
tailoring a role in that family, and the losing angle's framing is only used
when the JD genuinely demands it. The callback report is the evidence you cite
when changing that matrix.

---

## 8. Limits (state these, do not paper over them)

- **n is tiny.** 3–11 per angle, 11 days of history. Ordering angles by rate is
  noise until an angle has ~15–20 applications; the tier/domain split is more
  stable because the buckets are bigger.
- **Survivorship/age confound.** Oldest cohort (11-24) is the most
  datacenter-heavy and has had the most time to reply.
- **Attribution is not causality.** A callback means the resume cleared a screen;
  it does not prove the angle caused it (referral, timing, req volume, recruiter
  initiative all matter — the Lambda screen came from a recruiter reaching out).
- **Heuristics over a human log.** Angles, tiers and the domain flag are keyword
  rules. Misreads are visible in the appendix by design; fix the rule, re-run.
- **Ghosting looks like silence.** `🕳` is not distinguished from "still open"
  until someone marks it in the tracker.
- **Rejections are information but not demand.** A family with fast rejections
  may still be a good family with a bad resume version; the report cannot tell
  those apart.

---

## 9. Extending it

- **New ATS / new log table**: if rows stay pipe-delimited with a leading ISO
  date and 8 columns, no change is needed. Otherwise extend `parse_log` and add
  the failure to the warnings list.
- **New angle**: add to `ANGLE_ORDER`, `ANGLE_PRIORITY`, `ANGLE_DESCRIPTIONS`,
  `TIER_BY_ANGLE`, `ANGLE_RULES` (and `TRACKER_ANGLE_MAP` for any tracker
  labels), `PROMOTION_KEYWORDS`, `ANGLE_READ`.
- **New tier rule**: `classify_tier` + `A_COMPANY_PAT` / `STARTUP_PAT`.
- **New report section**: `build_report`; keep every number computed, never
  hardcoded, or the report goes stale between runs.

## 10. Related docs

- `docs/scraping/ARCHITECTURE.md` — where scores and tiers come from.
- `docs/scraping/DECISION_LOG.md` — log a decision here when the promotion rules
  themselves change (not when the numbers move).
- `~/Github/apply-private/apply/RESPONSE_TRACKER.md` — the human-maintained
  scoreboard this script reads.
- `~/Github/apply-private/apply/CALLBACK_ANALYSIS.md` — the latest generated
  report.
