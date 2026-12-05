# Compensation — reconciliation and band reference

Status: **shipped 2026-12-05**. Curated fallback is authoritative; levels.fyi is
not script-usable.

This doc covers the comp side of a listing: what `jobs_agg.json` actually stores,
why it cannot be quoted as a posted band, the curated table that fills the gaps,
and the reconciliation report the ranking + application sessions should read.

## TL;DR

| Question | Answer |
|---|---|
| Is `salary_display` a posted band? | **No.** It is the midpoint. Oklo's live JD `$115K–$190K` is stored as `$152K`. |
| Are `salary_min`/`salary_max` trustworthy? | Yes when both are present — they come from the ATS payload. Quote these. |
| What about jobs with no comp? | 2,789 of 8,089 (34.5%). Workday has no salary fields at all; many Greenhouse/Ashby boards omit the band. |
| Did the application log record bands? | Mostly — but **five "flat" figures were midpoints**, not bands. They are corrected in the table (see §3). |
| Does levels.fyi fill the gap? | **No, not from a script.** AWS WAF blocks it (403 / 202–405 human-verification). The curated table is the fallback. |
| Where is the trusted table? | [`job-scraping-app/config/comp_bands.yaml`](../../job-scraping-app/config/comp_bands.yaml) (+ `.example` for CI) |
| Where is the report? | [`scripts/comp_report.md`](../../scripts/comp_report.md) |
| How do I regenerate it? | `venv/bin/python scripts/comp_reconcile.py` |

## 1. What the feed actually stores

`jobs_agg.json` has three comp fields per job: `salary_min`, `salary_max`,
`salary_display`. Their behaviour is not uniform across ATSes:

| ATS | Comp in payload | Notes |
|---|---|---|
| Greenhouse | Usually a band | Some boards omit it; internships often post a flat rate. |
| Ashby | Often absent | Snowflake's `$160K–$230K` existed **only on the live page**, not in the API description. |
| Lever | Sometimes | Range or flat. |
| Workday (cxs) | **Never** | `raw_data` carries `jobReqId`/`postedOn`/`bulletFields` only. |

Two separate defects:

1. **Missing comp.** 2,789 jobs have `salary_min = salary_max = null`.
2. **Lossy display.** Every one of the 5,044 ranged jobs has
   `salary_display == midpoint(salary_min, salary_max)`. The range survives in
   min/max; the display does not. Do not quote the display as the posting's band.

A third, smaller case: 256 jobs have `salary_min == salary_max`. Some are genuine
flat posted rates (interns and co-ops); others may be a collapsed band. Treat a
single point as "one number was posted", not as a range.

**A related trap, found while building this table:** the application log stored
`salary_display` for several roles as though it were the band. Reading the ATS
range back out of `jobs_agg.json` showed five of those "flat" figures were
midpoints. They are corrected in the table (see §3) — do not trust a single
logged number without checking the feed.

## 2. levels.fyi probe — result: blocked

Probed 2026-12-05 with plain `urllib`, then once with a browser-like
`User-Agent`:

| Endpoint | Plain | Browser UA | Verdict |
|---|---|---|---|
| `https://www.levels.fyi/js/salaryData.json` | 403 | 403 | WAF body (~49 KB), no JSON |
| `https://www.levels.fyi/api/salaries` | 404 | 404 | endpoint gone |
| `https://www.levels.fyi/companies/<co>/salaries/software-engineer` | 202 | 405 | AWS WAF `Human Verification` (`gokuProps`) |
| `https://www.levels.fyi/t/software-engineer` | 202 | 405 | same WAF challenge |

The 202/405 bodies are the AWS WAF challenge page (`window.gokuProps`,
`awswafCookieDomainList`), i.e. the site expects a JS-capable browser. An
earlier probe of `/t/*` returned one 200 with aggregate job-family percentiles
and 1,433 company names, but **no per-company salary rows**; every subsequent
request hit the WAF. A headless/scripted consumer cannot rely on it.

**Decision:** ship the curated table as the fallback of record. `--levels-fyi`
remains as a probe: it reports the current block honestly, and if an endpoint
ever returns usable JSON it prints a YAML snippet to stdout (it never overwrites
the curated file).

## 3. The curated table

File: `job-scraping-app/config/comp_bands.yaml` (40 companies, v1). The
`.example` twin is byte-identical and is the copy CI can commit — the
submodule's `.gitignore` ignores `config/*.yaml` but already allowlists
`config/*.yaml.example`.

Each company entry records provenance, not just a number:

```yaml
- company: Oklo
  source: live posting page
  source_ref: "APPLICATION_LOG.md 2026-11-27 — Instrumentation and Controls Engineer; scrape display $152K was the midpoint"
  last_verified: 2026-11-27
  bands:
    - base_min: 115000
      base_max: 190000
      locations: [Santa Clara, Remote]
      role_note: "Instrumentation and Controls Engineer"
      equity_note: "not stated"
```

Fields:

| Field | Meaning |
|---|---|
| `company` / `aliases` | Canonical name as it appears in `jobs_agg.json`, plus alternates (`Pure Storage` / `Everpure`, `Skild AI` / `Skild`). |
| `source` | `live posting page`, `levels.fyi scrape`, `manual`, or `jobs_agg posted band` (API range, **not** page-verified). |
| `source_ref` | Exact log row or posting the number came from. |
| `last_verified` | Date the number was last checked. Stale dates are a signal, not a guarantee. |
| `basis` | `posted_role_band` (default) or `observed_envelope` (Cerebras only: a spread across postings, **not** a company band). |
| `bands[]` | One or more location/role variants. `base_min == base_max` would mean a flat posted figure; no current entry is flat (the five logged flats were corrected to ranges). |
| `locations` | Tokens matched against the job location. Empty list = applies anywhere. Short state codes match on word boundaries so `CA` does not match `Canada`. |
| `role_note` / `equity_note` | Scope and equity language from the posting. |

Seeding rules:

- Numbers come from `~/Github/apply-private/apply/APPLICATION_LOG.md` notes
  (live-page verified during an application), or from `jobs_agg.json` posted
  bands where the log has no number (marked `jobs_agg posted band`).
- Never invent a band for a company with no source. The report lists those as
  curation backlog instead.
- A band is role- and location-specific. Cohere has four US variants plus Canada;
  Lambda has SF/SJ and Bellevue; Astranis has Level I and Level II.
- `Figure AI` is recorded as `$130K–$250K` from the 2026-11-26 log row. An
  earlier brief cited `$200K–$400K`; that figure is unverified — recheck the live
  page before using it.

### Log midpoints corrected on 2026-12-05

The log sometimes captured `salary_display` (the midpoint) as if it were the
band. Each of these was re-read from the ATS payload in `jobs_agg.json`:

| Company | Logged | Actual posted range | Feed job |
|---|---|---|---|
| Thinking Machines Lab | `$325K` | `$300K–$350K` | `ashby_thinkingmachines_9d863c78…` |
| Modal | `$250K` | `$200K–$300K` | `ashby_modal_8de60620…` |
| Sierra | `$310K` | `$230K–$390K` | `ashby_sierra_201c6046…` |
| Notion | `$255K` | `$230K–$280K` | `ashby_notion_e3d8dc06…` |
| SambaNova | `$164K` | `$131.2K–$196.8K` | `gh_sambanovasystems_6224940004` |

In every case the logged number is exactly `(min + max) / 2`. This is the same
defect as Oklo, one layer up: the log is a record of what the UI showed, not of
what the posting said. The table now stores ranges with `source: jobs_agg posted
band` for these entries.

### Coverage of the current table

40 companies, covering 2,215 jobs (27.4% of the feed). Of the 2,789 missing-comp
jobs, 507 sit at a table-backed company and are reconcilable today. The rest are
concentrated in companies with no verified band (SpaceX 590 missing, Anduril 209,
Palantir 168, Stripe 89, xAI 62).

## 4. The reconciliation report

Run:

```bash
venv/bin/python scripts/comp_reconcile.py
# optional: --max-per-company 10   --jobs PATH   --table PATH   --out PATH
venv/bin/python scripts/comp_reconcile.py --levels-fyi   # probe only, exit 2 if blocked
```

Output: `scripts/comp_report.md`. Sections:

1. **Coverage** — how many jobs have a range, missing comp, single-point bands,
   and how many missing-comp jobs are table-backed.
2. **Company band reference** — the table rendered for humans, with source and
   verification date.
3. **Jobs needing reconciliation** — for every table-backed company, jobs with
   missing comp or `min == max`. Columns: job id, company, title, location,
   current `salary_display`, posted min–max, table band, `table_backed: true`,
   and `match` (`location` if a location-specific band matched, `any` if the
   only match was a band with no location restriction, `company-only` otherwise).
4. **Curation backlog** — companies with the most missing-comp jobs and no table
   entry. This is the work queue for adding bands.
5. **Midpoint-display examples** — concrete proof that `salary_display` is a
   midpoint, not a posted range.

`table_backed: true` means a curated band exists for the company. It does **not**
mean the band is this exact level/team. `match: company-only` means the location
did not match any band variant; the cell shows every variant with its location
qualifier instead of guessing. `match: any` means the company band is not
location-scoped (e.g. Ramp).

### Run of record — 2026-12-05

```
wrote scripts/comp_report.md (8,089 jobs, 40 table companies)
```

| Metric | Value |
|---|---|
| Jobs / companies | 8,089 / 215 |
| Posted range (`min < max`) | 5,044 (62.4%) |
| No comp in feed | 2,789 (34.5%) |
| Single point (`min == max`) | 256 (3.2%) |
| `salary_display` = midpoint | 5,044 of 5,044 ranged jobs |
| Jobs at table-backed companies | 2,215 (27.4%) |
| Missing comp, table-backed | 507 jobs across 29 companies |
| Reconcilable (missing or single-point, table-backed) | 619 jobs (507 + 112 single-point) |

## 5. Rules for ranking and application sessions

1. **When min/max are present**, use them. Quote `$115K–$190K`, never `$152K`.
   If a UI needs one number, label it "midpoint", not "band".
2. **When comp is missing**, cite the table band as a *reference band for the
   company/role*, not as the posting's offer. Say "table reference" or "company
   band", never "the posting pays".
3. **Check `source` and `last_verified`.** A `jobs_agg posted band` is an API
   range that has not been checked against the live page. Anything older than
   ~30 days should be re-verified before a negotiation.
4. **`match: company-only` is a warning.** A US band does not price a Singapore
   or Thailand req; a San Francisco band does not price Ridgeville, SC.
5. **Never overwrite the table from a script.** New bands go in by hand, with a
   `source_ref` and `last_verified`. `--levels-fyi` prints; it does not write.
6. **A single number is a red flag.** If `base_min == base_max`, check the ATS
   range before citing it — five such entries in this table turned out to be
   midpoints.
7. **The report is read-only.** `jobs_agg.json` is never modified.

## 6. Known gaps

- levels.fyi is blocked; no automated cross-check exists. The table grows only
  when a live posting page is checked during an application.
- Role/level variance is real: Anthropic's posted SWE bands run `$280K–$850K`
  depending on level and team (all roles, including research staff, run
  `$95K–$850K`). The table records the modal `$320K–$405K` band and says so.
- Workday-sourced companies (and 854 `Unknown`-source listings) have no comp at
  all; only a live-page check or a curated entry can fix that.
- Seed-lane (Work at a Startup) companies are in the table but not in
  `jobs_agg.json`, because that source is login-walled and not scraped.
- `job-scraping-app/.gitignore` ignores `config/*.yaml`, so `comp_bands.yaml` is
  untracked by default (same as `companies.yaml`). The existing allowlist rule
  `!config/*.yaml.example` means `comp_bands.yaml.example` **is** tracked — keep
  it byte-identical when the table changes, or CI sees a stale copy.
- `docs/scraping/README.md` does not link this page yet (owned elsewhere; adding
  the link is a one-line follow-up).

## 7. Files

| File | Role |
|---|---|
| `job-scraping-app/config/comp_bands.yaml` | Curated bands + provenance. Edit by hand. |
| `job-scraping-app/config/comp_bands.yaml.example` | CI-committable twin of the table (same content). |
| `scripts/comp_reconcile.py` | Join, classify, emit report, probe levels.fyi. |
| `scripts/comp_report.md` | Generated report of record. |
| `docs/scraping/COMP.md` | This document. |
