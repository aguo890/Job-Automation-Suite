# Scraper — documentation map

Suite-level truth for ingest, filter, score, and persist. CV work stays in [`docs/cv/`](../cv/README.md). Do not edit this tree for resume tasks.

The submodule file `job-scraping-app/ARCHITECTURE.md` is **legacy internals** (old config names, GitHub-issue flow). Do not treat it as current v1.

## Fresh agent: read order

| Order | Doc | Authority for |
|------:|-----|----------------|
| 1 | [CONTEXT.md](CONTEXT.md) | Domain words (board, harvest, listing, ingest, filter, score) |
| 2 | [ARCHITECTURE.md](ARCHITECTURE.md) | Current pipeline, policy, roadmap, what is not claimed |
| 3 | [DECISION_LOG.md](DECISION_LOG.md) | Why these choices; append standing decisions, do not reintroduce superseded WIP |

Interactive architecture-review HTML is written to OS temp by the architecture skill. It is not in git. The durable copy is [ARCHITECTURE.md](ARCHITECTURE.md).

## Single-source rule

| Fact | Authoritative file | Everywhere else |
|------|--------------------|-----------------|
| How the live scrape is supposed to work | `docs/scraping/ARCHITECTURE.md` | Submodule `ARCHITECTURE.md` is stale |
| Domain terms | `docs/scraping/CONTEXT.md` | Prefer these words in new scraper prose |
| Decisions | `docs/scraping/DECISION_LOG.md` | Standing decisions only; no WIP contradictions |
| Board list | `job-scraping-app/config/companies.yaml` | Do not copy into docs |
| Filter / score knobs | `job-scraping-app/config/filtering.yaml` | Do not silently retune from chat |
| Publication age ≠ closed | `docs/scraping/ARCHITECTURE.md` (policy) + `fetchers._should_ingest` | Live rows skip `max_days_old`; do not raise the YAML number as a substitute |
| Stored listings | `job-scraping-app/data/jobs_agg.json` | Root `data/` is a mirror, not a second design |
| User status / saved / CV paths | `job-scraping-app/data/tracking.json` | `applied_jobs.json` is legacy; preexisting orphans cannot be reconstructed |
| Persist whitelist | `job-scraping-app/utils/schemas.py` `JobListing` | Reporter is the write path; date/`first_seen`/salary/liveness fields are in-schema |
| Harvest contract | `job-scraping-app/utils/harvest.py` | Verification of wiring pending parent summary |

## Same-change rule

When you change ingest, filter, score, persist, or harvest behaviour: update [ARCHITECTURE.md](ARCHITECTURE.md) in the same change, and append one line to [DECISION_LOG.md](DECISION_LOG.md) if the choice is non-trivial.

## Code entry points (current v1)

| Concern | Path |
|---------|------|
| Run | `job-scraping-app/main.py` (`process_with_harvest`) |
| Fetch + hard filter | `job-scraping-app/fetchers.py` (`last_harvests`, `_should_ingest`) |
| Network retry | `job-scraping-app/utils/network.py` (`SafeSession.fetch_json_result`) |
| Harvest contract | `job-scraping-app/utils/harvest.py` (`BoardHarvest.ok` + `listed_ids`) |
| Live-board age skip (`is_active`) | `job-scraping-app/fetchers.py` `_should_ingest` |
| Hard title/date/location gate | `job-scraping-app/utils/smart_filter.py` (token-aware title; `max_days_old` still for non-live) |
| Token-aware include/exclude | `job-scraping-app/utils/location_filter.py` (`token_in_text`) |
| Score, merge, tracking overlay, liveness | `job-scraping-app/processor.py` |
| Save whitelist | `job-scraping-app/reporter.py` → `utils/schemas.py` `JobListing` |
| Dashboard read | `web/server/routes/jobs.py` → `JobDataService` |
| Offline repair | `scripts/repair_job_store.py` |
| Comp bands + reconciliation | `job-scraping-app/config/comp_bands.yaml` + `scripts/comp_reconcile.py` (see [COMP.md](COMP.md)) |
| Callback-rate feedback loop | `scripts/callback_analysis.py` (see [CALLBACK_LOOP.md](CALLBACK_LOOP.md)) |
| Company discovery miner | `scripts/company_discovery.py` (see [DISCOVERY.md](DISCOVERY.md)) |
| Screening-question prefetch | `scripts/prefetch_questions.py` (see [PREFETCH.md](PREFETCH.md)) |
