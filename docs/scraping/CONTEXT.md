# Scraper domain context

Canonical words for ingest / filter / score / persist. Root `AGENTS.md` and other scraper docs defer here.

**_Avoid_** = prefer the canonical term in new prose — not a hard ban on code identifiers.

## Language

**Board**:
One company ATS target in `companies.yaml` (Greenhouse token, Lever token, or Ashby URL). About 230 today.
_Avoid_: “source” when you mean the company board (source is the ATS name on the listing).

**Harvest**:
One attempt to list a board. Outcomes distinguish **ok** (got a full list, maybe empty) from **failed** (timeout, 429, 5xx, bad payload) from **partial**. Contract: `utils/harvest.py` `BoardHarvest` (`ok` + raw `listed_ids`). Fetchers write `last_harvests`; the manager exposes `harvest_results`.
_Avoid_: returning `[]` for both “no jobs” and “the request died”; treating harvest as unsigned-off without the parent verification summary.

**source_active**:
Whether the ATS still lists this id. Set only from a **successful raw full-board** harvest (`ok=True`) vs raw listed ids. Missing means live. Unchanged on failed/partial harvests.
_Avoid_: overwriting tracking `status` (Applied / Saved) with source closure.

**source_checked_at**:
When a complete board harvest last verified this id. Unchanged on failed/partial harvests.
_Avoid_: treating a missing check time as closed.

**Listing**:
One public job on a board, identified by a stable id (`gh_{token}_{id}`, `lever_{token}_{id}`, `ashby_{slug}_{id}`).
_Avoid_: treating URL or title as the id.

**Ingest**:
Keep a listing in the pipeline so later steps can score, merge, and persist it. Ingest is not “this is a good job”.
_Avoid_: dropping a **live listing** because its publication date is old.

**Live listing** (`is_active`):
A job the trusted ATS board is listing right now. Greenhouse and Lever rows on the board payload are live by presence. Ashby is live unless `isListed` is false.
_Avoid_: treating “posted months ago” as closed; skipping title/geo because the job is live.

**Publication age ≠ closed** *(policy)*:
How long ago the ATS first posted the job is not whether it is still open. Live listings skip the `max_days_old` ingest gate. Generic / non-live paths still obey `max_days_old`. Recency score may withhold the 24h boost for old dates; it must not invent freshness.
_Avoid_: raising `max_days_old` as a substitute; silent YAML edits; boosting old dates so they look new.

**Hard filter**:
A yes/no drop. Title and geo bans are **token-aware** (whole token, not substring) and still apply to live rows. Age gate applies only when the row is **not** a live listing. Runs *inside* fetch today. THEN: run after durable capture and store the reason. Decision helpers exist; production does **not** keep persistent raw archives.
_Avoid_: silent drops with no reason; using age as a closed-job signal; substring bans (`Lead` inside another word).

**Score**:
A ranking number. Soft penalties (YOE, salary bump, skill tiers) belong here, not in the ingest gate.
_Avoid_: retuning salary weight before a score breakdown **and** labels exist.

**Salary context**:
Persist min/max/display, including units/currency when the ATS provides them. Evidence that pay language exists on listings is enough; there is no company-specific salary writer target.
_Avoid_: salary-range UI; treating one board’s HTML as the extraction design.

**Publication date**:
When the ATS says the job was first posted. Truthful ATS fields only. Never `now()`, never `updated_at`, never an empty string.
_Avoid_: using scrape time as posted date.

**First seen**:
When *we* first stored the listing. Immutable after the first good write.
_Avoid_: resetting it on every scrape.

**Fetch date**:
When this scrape last saw the listing. Always refreshes on a successful board harvest.
_Avoid_: using it as the posted date.

**Canonical URL**:
A link that still contains the job id (Greenhouse: `job-boards.greenhouse.io/{token}/jobs/{id}?gh_jid={id}`). Company career-page URLs that drop the id are not canonical.
_Avoid_: storing `/open-roles` as the job link.

**jobs_agg**:
The JSON listing store (`job-scraping-app/data/jobs_agg.json`). Fine at ~230 boards. Typed persist is `JobListing` in `utils/schemas.py` via `reporter.save_jobs_json`. Not a reason to add a database.
_Avoid_: proposing a database because JSON “won’t scale”.

**Tracking**:
User state keyed by listing id (`tracking.json`): saved, status, CV paths, notes. Production web writes here. `applied_jobs.json` is leftover. Preexisting orphans cannot be reconstructed.
_Avoid_: closing or purging a tracked id because a harvest failed; claiming all historical leads were recovered.

**Gold ticket**:
A listing the user has claimed (applied / saved / interviewing / offer, or a generated CV). Merge may refresh scrape fields; it must not erase user state; it must not age-purge.
_Avoid_: “ghost close” on a failed or partial harvest.

**Closed-set**:
A labeled sample of known listings used to measure the pipeline. Not “every job on the internet”. Live sample size is recorded in [ARCHITECTURE.md](ARCHITECTURE.md); it is not whole-web recall.
_Avoid_: recall claims over an unbounded market.

**Precision**:
Of listings we *kept* (or ranked as a hit) in the closed-set, the fraction that are true targets.

**Recall**:
Of labeled true targets in the closed-set, the fraction we kept.
