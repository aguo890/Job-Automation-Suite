# Company Discovery — finding new boards to scrape

`scripts/company_discovery.py` proposes **new** companies for
[`job-scraping-app/config/companies.yaml`](../../job-scraping-app/config/companies.yaml)
by mining Hacker News funding stories and pre-verifying each company's ATS board.
It is read-only: it never edits `companies.yaml`, never touches the scraper, and
never commits.

The scraper can only surface jobs from companies someone remembered to add. This
closes that gap on a weekly cadence: new AI-infrastructure, datacenter/colo,
energy/power, robotics/physical-AI, semiconductor-software and OT/controls
vendors entering the market show up in funding news months before they show up
in a manual list.

---

## Pipeline

```
HN Algolia (free, keyless)
  └─ 20 query patterns, last 30 days, 50 hits each
      └─ title → company-name regex ("Acme raises $40M Series A for ...")
          └─ industry gate (strong/weak domain keywords)
              └─ drop names already in companies.yaml
                  └─ ATS probe: Ashby → Greenhouse → Lever, slug guesses
                      └─ 200 + ≥1 live job  ⇒  verified
                          └─ rank titles vs titles.high_priority
                              └─ scripts/discovery_proposals/<date>.md
```

Nothing here needs an API key, a browser, or a login. Both data sources are
public JSON:

| Source | Endpoint | Notes |
|--------|----------|-------|
| HN stories | `https://hn.algolia.com/api/v1/search_by_date` | `tags=story`, `numericFilters=created_at_i><cutoff>` |
| Ashby board | `https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true` | same endpoint the scraper uses |
| Greenhouse board | `https://boards-api.greenhouse.io/v1/boards/{token}/jobs` | same endpoint the scraper uses |
| Lever board | `https://api.lever.co/v0/postings/{token}?mode=json` | same endpoint the scraper uses |

`0.5 s` between probes, no retries. A `403`, `404`, timeout or empty job list
means "skip this guess" — some boards block datacenter IPs and that is fine,
the next candidate gets its turn.

## Candidate extraction

Titles are parsed with a funding-verb rule, then cleaned of press-release noise:

| Title | Extracted |
|-------|-----------|
| `Acme raises $40M Series A for AI datacenter automation` | `Acme` |
| `Startup Lumilens Raises $700M to Replace Data-Center Wires with Light` | `Lumilens` |
| `French robot maker Genesis raises $500M at $3.5B valuation` | `Genesis` |
| `Canada's Kepler raises $430M for ...` | `Kepler` |
| `D-Robotics Closes $400M in Series C Funding` | `D-Robotics` |
| `Launch HN: Maritime (YC F26) – A managed cloud ...` | `Maritime` |
| `Show HN: ...`, `Ask HN: ...`, `Why it matters that ...` | rejected |

Funding verbs: `raises/raised/closes/lands/secures/nabs/scores/bags/hauls/pulls in`.
Product-announcement verbs (`announces`, `launches`) are intentionally excluded —
they produce big-tech product news, not new companies.

### Industry gate

A story must carry at least **one strong** domain keyword (data center, GPU,
energy storage, grid, semiconductor, chip, robotics, humanoid, PLC/SCADA,
industrial automation, manufacturing, physical AI, satellite, ...) or **two
weak** ones (AI, cloud, compute, infrastructure, ...). This keeps consumer
fintech and dev-tool rounds out of the proposal.

### Name → slug guesses

`Acme Robotics` produces, in order:
`acmerobotics`, `acme-robotics`, `acme`, plus suffix-stripped variants
(`robotics`, `labs`, `ai`, `systems`, ... removed). At most five guesses per
candidate, tried ATS-first: all guesses on Ashby, then Greenhouse, then Lever.

## Verification and confidence

A candidate is **verified** only when an ATS API answers `200` with at least one
job. Title ranking then uses `titles.high_priority` / `titles.exclude` from
[`filtering.yaml`](../../job-scraping-app/config/filtering.yaml); longer phrases
outrank generic ones, so `Data Center Automation` beats `Intern`.

Because slugs collide (`genesis`, `kepler`, `maritime` are common words), each
board gets a **confidence** flag:

- `high` — at least one high-priority title matched, or the board's titles /
  departments mention a strong industry keyword.
- `low` — neither. The slug may belong to a same-named company in an unrelated
  industry. Read the board before merging.

## Usage

```bash
# default: 30-day window, top 20 candidates probed, writes today's proposal
venv/bin/python scripts/company_discovery.py

# shorter window / custom queries / custom output
venv/bin/python scripts/company_discovery.py --days 14
venv/bin/python scripts/company_discovery.py --queries my_queries.txt
venv/bin/python scripts/company_discovery.py --out /tmp/discovery.md

# extraction only: no ATS probes, no file written
venv/bin/python scripts/company_discovery.py --dry-run
```

| Flag | Default | Meaning |
|------|---------|---------|
| `--days` | `30` | HN lookback window |
| `--queries` | built-in 20 | file with one query per line **or** a YAML list; `#` comments |
| `--dry-run` | off | print candidate names/slugs only, skip all probes, write nothing |
| `--max-candidates` | `20` | hard cap on candidates probed per run |
| `--out` | `scripts/discovery_proposals/<YYYY-MM-DD>.md` | proposal path |
| `--filtering` | `job-scraping-app/config/filtering.yaml` | source of `titles.high_priority` (read only) |
| `--companies` | `job-scraping-app/config/companies.yaml` | used to skip tracked companies (read only) |

A typical run scans ~450 unique stories, extracts 5–15 industry-fit candidates
and probes at most 20, finishing in about a minute.

## Merging proposals

The proposal file has a table first, then one section per verified company with
its HN signal, board evidence, best-matching titles, and a paste-ready YAML
block. To adopt:

1. Open the proposal for today's date.
2. Check the **Confidence** column; for `low` entries open the board URL and
   confirm it is the right company.
3. Append the YAML block under `companies:` in
   `job-scraping-app/config/companies.yaml`.
4. Optionally replace `careers_page` (it defaults to the ATS board) with the
   company's own careers URL.
5. Run the scraper; the new tokens are harvested with the normal pipeline.

The script does not dedupe against historical proposal files — if a company was
proposed last week and rejected, it can reappear while it is still in the news.
That is intentional: funding news is the trigger, rejection is a human decision.

## Scheduling

The script is standalone; schedule it however the rest of the suite is scheduled.
No repository files need to change to run it weekly.

**cron (macOS/Linux)** — Mondays 08:15, log to the proposals dir:

```cron
15 8 * * 1 cd /Users/aaronguo/Github/Job-Automation-Suite && \
  venv/bin/python scripts/company_discovery.py >> scripts/discovery_proposals/cron.log 2>&1
```

**macOS launchd** — wrap the same command in a `StartCalendarInterval` plist if
cron is disabled.

**GitHub Actions** — a separate weekly workflow can run the script and upload
`scripts/discovery_proposals/` as an artifact. Do not add it to
`daily_scrape.yml`: proposals are suggestions, not data the scraper consumes.

## Known limits

- **HN is a lagging, partial signal.** Some funding rounds never hit HN; the
  miner is a supplement to manual sourcing, not a replacement.
- **Slug guessing is name-collision prone.** The confidence flag catches most
  cases, not all; a `high` board can still be the wrong `Acme` if the wrong one
  happens to hire engineers with matching titles.
- **Workday / custom ATS boards are not probed.** They need browser-grade
  discovery; a candidate verified nowhere may still be scrapable via a Workday
  site (the suite's `workday_cxs_probe` handles those manually).
- **No careers-page discovery.** `careers_page` is the ATS board by design.
- **Rate limiting is polite but not idempotent.** Re-running the same day
  overwrites that day's proposal; it does not append.
