# Scraper architecture assessment (v1)

Working tree, 2026-09-06. The path below is from source files. **Harvest wiring and live replay are not signed off here** — parent verification summary is pending; this file is not a test report.

Interactive review HTML is an OS-temp architecture-skill artifact (not in git). Durable copy is this document.

## Verdict

Keep the current pipeline. JSON at ~230 boards is not the problem. Do not migrate to a database. Do not add salary-range UI.

**In tree (not a claim that every historical lead was recovered, nor that the whole web is accurate):**

- Typed persist through `JobListing` / `reporter.save_jobs_json`: publication provenance, stable `first_seen`, salary context (min/max/display, units/currency when the ATS provides them), source liveness, tracking-safe identity.
- Token-aware title and geo include/exclude (not substring).
- Live listings skip the publication-age ingest gate; title/geo still apply. Recency score stays truthful (no 24h boost for old dates).
- Canonical direct job URLs (id on the link, not a generic careers page).
- Source liveness (`source_active` / `source_checked_at`) only from a **successful raw full-board** harvest. No close or purge on failed or partial harvests. Tracking `status` stays Applied/Saved.
- Tracked ids are retained across scrapes. Preexisting tracking orphans **cannot be reconstructed**.

**Harvest path (in source; verification pending parent summary):** per-board `BoardHarvest` (`ok` / empty / failed / partial, raw `listed_ids`). Fetchers write `last_harvests`; the manager concatenates `harvest_results`; `main.process_with_harvest` reconciles. Do not invent pass/fail.

**THEN:** filter **after** durable capture with stored reasons (decision helpers exist; production does **not** keep persistent raw archives); score breakdown, then salary retune **only after labels**; per-host throttle + jitter; weekly opt-in differential live replay.

**Never this round:** database rewrite, salary-range UI, raising `max_days_old` instead of the live skip.

## Current path

```
companies.yaml
    → job-scraping-app/main.py
    → fetchers.py   (ATS HTTP + hard filter in the same step; last_harvests[board])
    → FetcherManager.harvest_results
    → processor.py  (score, merge, tracking overlay, harvest reconcile)
    → reporter.py   (JobListing typed whitelist → jobs_agg.json)
    → web/server/routes/jobs.py  (JobDataService + tracking.json)
```

| Step | File | What it does |
|------|------|----------------|
| Orchestrate | `job-scraping-app/main.py` | `fetch_all_jobs`; read `harvest_results`; load `jobs_agg`; `process_with_harvest`; `save_jobs_json` |
| Fetch | `job-scraping-app/fetchers.py` | Greenhouse / Lever / Ashby / Workday / SmartRecruiters / Oracle Recruiting / Amazon / Microsoft / Phenom / Eightfold. Ids: `gh_{token}_{id}`, `lever_{token}_{id}`, `ashby_{slug}_{id}`, `wd_{tenant}_{slug}`, `sr_{company}_{id}`, `ora_{tenant}_{reqId}`, `amz_{id_icims}`, `msft_{id}`, `phn_{tenant}_{jobSeqNo}`, `8f_{tenant}_{id}`. Emits `BoardHarvest` per board into `last_harvests`. Workday (myworkdayjobs cxs): list `POST {base}/wday/cxs/{tenant}/{site}/jobs` paginated; detail `GET {base}/wday/cxs/{tenant}/{site}{externalPath}`; title/location hard-gate runs BEFORE detail calls (`MAX_DETAILS` 40/board, concurrency 3 + 0.5s pause for 429s); full list enumeration feeds `listed_ids` regardless of the gate so liveness stays truthful. SmartRecruiters: list `GET api.smartrecruiters.com/v1/companies/{co}/postings?limit=100&offset=n&country=us`, detail `.../postings/{id}` (`jobAd.sections`); same detail gate/cap. Oracle Recruiting: list `GET {origin}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?expand=requisitionList...&finder=findReqs;siteNumber={site},limit=200,offset=n` (the `expand=` param is mandatory), detail `recruitingCEJobRequisitionDetails?finder=ById;Id="{id}",siteNumber={site}`. Amazon: `GET amazon.jobs/en/search.json` over a fixed role-query set (JD is in the list payload, no detail calls). Microsoft (Eightfold PCSX): `GET apply.careers.microsoft.com/api/pcsx/search?sort_by=timestamp` (page size fixed at 10) + `position_details`. Phenom: `POST {portal}/widgets` (`ddoKey: refineSearch`, 50/page, portal-scoped not country-filtered) + detail page `phApp.ddo` embed (brace-matched; teaser fallback); same detail gate/cap. Eightfold (generic PCSX, e.g. Eaton): same contract as Microsoft, domain from the company row. Amazon/Microsoft-scan/Eightfold bounded slices record **partial** harvests, so absence from a slice never closes a row |
| Fetch (HN lane, opt-in) | `job-scraping-app/hn_hiring.py` | Algolia `search_by_date` finds the ≤2 latest monthly `whoishiring` threads; Firebase item calls read the story + top-level comments (0.5s between item fetches). Header parse: first `\|`/dash segment = company, first role-like segment = role (else first role keyword in the body), best location-like segment = location; comments with no usable company/role/location are skipped. Ids `hn_{thread_id}_{comment_id}`, source `hn`, `date_posted` = thread `created_at`. Rows then pass the same hard filters and processor merge. Default OFF (`HN_LANE=1` / `--hn-lane`); standalone `python hn_hiring.py --dry-run` never writes `jobs_agg` |
| HTTP | `job-scraping-app/utils/network.py` | `SafeSession.fetch_json_result`: 3 tries, `2**attempt` or `Retry-After` (cap 30s). `ok` = HTTP 200 + parsed JSON. Not per-host; no jitter. `post_json_result` mirrors it for the Workday cxs POST list calls |
| Harvest | `job-scraping-app/utils/harvest.py` | `BoardHarvest`: outcome + raw `listed_ids`. Liveness only when `ok` vs those ids |
| Hard filter | `smart_filter.py` + `location_filter.py` | Title/geo **token-aware**. Age (`max_days_old`, default 14) unless the live skip below |
| Live age skip | `fetchers._should_ingest` | `is_active=True` (GH/Lever by presence; Ashby unless `isListed` is false) skips age only. Title/geo still run. `is_active is False` is not ingested unless already tracked |
| Score + merge | `job-scraping-app/processor.py` | Tiers, YOE, salary bump (cap 400), recency +50 only if posted &lt; 24h. Over-bar YOE roles clamp to `yoe_overbar_ceiling` (150) after all additions so keyword-inflated senior JDs cannot outrank real fits. Merge on id. Overlay `tracking.json`. Reconcile `source_active` from successful harvests. Reposts: a newly ingested id fuzzy-matches dead (`source_active` false) same-company titles — normalized exact first, else `difflib` ratio ≥ 0.85 — recording `repost_of` on the new row and `reposted_as` on the old; capped at 200 dead rows/company |
| Persist | `reporter.py` + `utils/schemas.py` `JobListing` | Typed whitelist keeps `date_posted_source`, `first_seen`, `salary_min`/`max`/`display`, `source_active`/`source_checked_at`, identity/url |
| Read | `web/server/routes/jobs.py` | Submodule `data/jobs_agg.json` joined with `tracking.json` |

Boards in `companies.yaml`: **273 (personal config) / 220 (committed .example template)** across 10 ATS platforms (Ashby 125, Greenhouse 108, Lever 15, Workday 14 incl. GE Vernova, Rockwell, JCI, CyrusOne, Aligned, NVIDIA, Equinix, QTS, Vantage, SEL, Crusoe, Wayve, Hadrian, Relativity; SmartRecruiters 2 (AECOM, Bosch); Oracle Recruiting 4 (Vertiv, Honeywell, Digital Realty, Emerson); Amazon 1; Microsoft 1; Phenom 3 (ABB, Danaher, Trane); Eightfold 1 (Eaton)). Workday `board_url` carries tenant + site (`https://{tenant}.wd{N}.myworkdayjobs.com/{site}`); those names are per-company and must be discovered from the careers-site URL, never guessed. Oracle `board_url` likewise carries the CX origin + site (`https://{host}/hcmUI/CandidateExperience/en/sites/{site}`). Phenom `board_url` carries portal + locale (`https://{portal}/{country}/{lang}/search-results`); Eightfold `board_url` is the `{tenant}.eightfold.ai/careers` (or `apply.{tenant}.com`) origin with `domain` in the row. Reporter writes the submodule `jobs_agg.json`; root `data/` is a mirror, not a second design.

`job-scraping-app/ARCHITECTURE.md` is legacy (`keywords.yaml`, GitHub digest). Ignore it for v1.

## What is true vs not claimed

**From source (harvest + live replay still unverified here):**

- Persist no longer strips date provenance, `first_seen`, salary context, or source liveness.
- Hard filters are token-aware (`location_filter.token_in_text`; title bans use the same helper).
- Publication age ≠ closed for live rows.
- Gold tickets (applied / saved / CV) are not age-purged; a failed harvest does not rewrite tracking to Closed.
- Live sample: **7 boards, 3409 mapped listings**. Alias / hourly coverage pending a rerun. Not a whole-web audit.
- Workday cxs fetcher verified live 2026-12-05: 5 boards (NVIDIA 2000 listed / 38 qualified, QTS 249/40, SEL 309/40, Equinix 315/40, Vantage 143/15), 173 jobs ingested, `source_active` reconciliation fed by full list enumeration. Detail-endpoint 429s are absorbed by retry + lowered batch concurrency.
- SmartRecruiters fetcher verified live 2026-12-05: AECOM2 1889 US postings / 40 kept, TurnerTownsend 927 / 40, Ramboll3 272 / 24, CustomizedEnergySolutions 2 / 0; detail endpoint carries `jobAd.sections` (full JD). `country=us` keeps the scan at 19/10/3/1 pages, so these are complete US-scope harvests.
- Oracle Recruiting fetcher verified live 2026-12-05: Vertiv (`egup.fa.us2.oraclecloud.com`, site `CX`) 2381 listed / 40 kept (detail cap); `requisitionList` is only returned when the `expand=` param is present, and `siteNumber=CX` (not `CX_1`) is what this tenant answers to.
- Amazon fetcher verified live 2026-12-05: 7 role queries → 893 unique US listings → 466 kept; `posted_date` is month-name text ("December  4, 2026") parsed to UTC midnight. Harvest is partial by design (the board is ~10k US postings).
- Microsoft fetcher verified live 2026-12-05: the pre-2026 `gcsservices.careers.microsoft.com` endpoint is dead (TLS hostname mismatch), careers now runs Eightfold PCSX at `apply.careers.microsoft.com/api/pcsx/search`; 1247 US count, newest 300 scanned / 40 kept, page size fixed at 10, 429s absorbed by `fetch_json_result` retry. Harvest is partial by design.
- Phenom fetcher verified live 2026-12-05: ABB 2086 / Danaher 1510 / Trane 1303 portal rows fully enumerated (complete harvests), 40/board kept (detail cap); `country=us` in the widgets body is portal context, not a filter — the query is portal-scoped, so non-US rows rely on the title/geo gate. Detail `phApp.ddo` is parsed by brace-matching (a first-`};` regex truncates the blob); list `descriptionTeaser` is the fallback; detail embeds carry location *objects* (`cityState`), not strings.
- Eightfold fetcher verified live 2026-12-05 (Eaton, `eaton.eightfold.ai`, domain `eaton.com`): 1193 US count, newest 300 scanned / 40 kept, harvest partial by design — same contract as Microsoft, `MicrosoftFetcher` untouched.
- No SAP SuccessFactors fetcher: 18 OT/industrial vendors probed, zero on SuccessFactors with a verifiable JSON API (Siemens/Siemens Energy Avature, Schneider Taleo/custom, rest Workday/Oracle/Phenom/Eightfold/SmartRecruiters). Nothing guessed.
- YOE over-bar clamp verified live 2026-12-05: Anthropic "Data Center Controls Engineer" (7+ yrs in JD body) 2528 → 150; within-bar roles re-scored unchanged (Redwood SW Validation 533 → 533).

**Not claimed:**

- All historical leads recovered.
- Whole-web accuracy.
- Tracking orphans reconstructed (preexisting; cannot reconstruct).
- Tests passed or harvest signed off (parent summary pending).
- A company-specific salary writer as the design. Salary evidence exists on listings; persist context + units/currency. Do not treat one ATS page (including Anduril) as the writer target.

## Policy: publication age ≠ closed

Decided. A job still listed on a trusted board is open. Do not drop it for `max_days_old`.

`filtering.max_days_old: 14` remains for **non-live / generic** paths. Trusted fetchers skip that gate for live rows; the listing still stores the real ATS publication date. Recency scoring does not boost old dates.

| Live board row (`is_active=True`) | Not live / generic |
|-----------------------------------|--------------------|
| Skip `max_days_old` | Still obey `max_days_old: 14` |
| Title + geo filters still apply (token-aware) | Same |
| Score uses truthful age; no fake “new” boost | Same |
| Ashby `isListed: false` is not live (dropped unless already tracked) | — |

Do **not** raise `max_days_old` in `filtering.yaml` as a substitute. No salary-range widget.

## THEN (not now)

Filter still runs inside fetch (`_should_ingest` → `passes_hard_filters`). Decision-reason helpers exist; **production does not persist raw board archives**, so drops have no durable reason log. Moving filter after durable capture is THEN.

Score is one number. Salary is `+1` per $1k mid, **cap 400** — larger than title (+50) or recency (+50). Do not retune until a breakdown exists **and** labels exist.

Retry is 3 attempts + `Retry-After`, not per-host, no jitter. Live differential replay is not a weekly opt-in suite yet.

## Roadmap

| When | Change | Notes |
|------|--------|-------|
| **In tree** | Typed persist; token-aware include/exclude; truthful dates + `first_seen`; canonical URLs; live-board age skip; liveness from successful full-board harvest only; tracked retention | Harvest wiring: parent verification pending. No claim all leads recovered |
| **THEN** | Filter after durable capture; store drop reasons | Needs raw archives production does not keep today |
| **THEN** | Score breakdown; salary retune only after labels | No range UI |
| **THEN** | Per-host throttle + jitter; keep the semaphore; no queue product | `Retry-After` already honored |
| **THEN** | Weekly opt-in differential live replay vs frozen snapshots | Must stay opt-in or CI goes flaky. Alias/hourly rerun first |
| **Never this round** | Database, rewrite, salary-range UI, raise `max_days_old` | ~230 boards; JSON is not the failure mode |

## Acceptance (closed-set only)

Do not score “all jobs”. Use labeled fixtures in `tests/test_fetchers.py` plus a small hand list of still-open leads. Precision/recall only on that set.

| Metric | Pass when |
|--------|-----------|
| **Date fidelity** | Stored `date_posted` matches the named ATS publication field, not scrape time / `updated_at` |
| **Id stability** | Same ATS job → same `id` across two scrapes |
| **Link** | URL contains the job id (Greenhouse canonical host, not a generic `/open-roles` page) |
| **Persist** | `date_posted_source` and `first_seen` survive `save_jobs_json` + reload |
| **Harvest honesty** | Failed board ≠ empty board; no close/purge on failed/partial |
| **Filter** | Token-aware include/exclude; live old-open rows not dropped for age |

Until the parent records verification, treat harvest wiring and live replay as **unverified**.

## Out of scope

- CV / Master / tailor (`docs/cv/`)
- Reconstructing preexisting tracking orphans
- Salary min–max widgets, queue frameworks, new ATS plugins, async rewrite of the app
- Raising `max_days_old` instead of the live-board skip; dropping title/geo because a job is live
