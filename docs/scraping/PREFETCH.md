# Prefetching ATS Application Questions

`scripts/prefetch_questions.py` pulls the **application-form question schema** for
top-ranked live jobs at scrape time, so an application session can start with the
questions already known instead of discovering them field-by-field in the browser.

It is read-only with respect to the job store: it reads
`job-scraping-app/data/jobs_agg.json` and writes **only** the `--out` cache
(default `data/question_cache.json`). It never writes `jobs_agg.json` or
`tracking.json`.

---

## Quick start

```bash
# Default: 10 jobs per ATS, score >= 400, Greenhouse + Ashby
venv/bin/python scripts/prefetch_questions.py --top 10

# Only Greenhouse, higher score floor, custom output
venv/bin/python scripts/prefetch_questions.py --top 25 --min-score 500 --ats greenhouse --out /tmp/questions.json

# See what would be fetched without any HTTP calls
venv/bin/python scripts/prefetch_questions.py --top 10 --dry-run
```

| Flag | Default | Meaning |
|------|---------|---------|
| `--top N` | `10` | Max jobs **per ATS** |
| `--min-score` | `400` | Minimum `score` in `jobs_agg.json` |
| `--ats` | `greenhouse,ashby` | Comma-separated ATS list |
| `--out` | `data/question_cache.json` | Cache path (parents created) |
| `--jobs-file` | `job-scraping-app/data/jobs_agg.json` | Input job store |
| `--sleep` | `0.5` | Seconds between HTTP requests |
| `--dry-run` | off | Print the selection, fetch nothing |

Selection rules:

1. `source_active is True` (strict; missing/null is not live).
2. `score >= --min-score`.
3. ATS is detected from `source`, falling back to the URL host (`greenhouse.io`,
   `ashbyhq.com`, `lever.co`, `myworkdayjobs.com`).
4. Top `--top` by score per ATS, then the combined list is sorted by score and
   capped at **50 jobs**.
5. Unsupported ATS jobs are counted and reported, not fetched.

Exit code is `0` if at least one job succeeded (a closed posting returning 404 is
normal), `1` only if every fetch failed.

---

## Verified endpoint contracts (2026-12-05)

### Greenhouse — works, no auth

```
GET https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}?questions=true
```

* The `?questions=true` parameter is required. Without it the response has no
  `questions` key at all.
* `{board}` is the first path segment of the public URL
  (`job-boards.greenhouse.io/spacex/jobs/8727906002` → `spacex`).
* `{job_id}` is the numeric id (`raw_data.id`, URL path, or `?gh_jid=`).
* A closed job or wrong board returns **HTTP 404** (verified with xAI job
  `5243286007`, whose board and job URLs are both gone). The script records the
  error and continues.

Response additions:

```json
{
  "title": "Automation & Controls Engineer, Infrastructure & Utility (Starship)",
  "questions": [
    {
      "label": "Are you legally authorized to work in the United States?",
      "required": true,
      "description": null,
      "fields": [
        {
          "name": "question_37867001002",
          "type": "multi_value_single_select",
          "values": [
            {"label": "I am authorized to work in the United States for any employer", "value": 251764244002},
            {"label": "I require sponsorship to work in the United States", "value": 251764246002}
          ]
        }
      ]
    }
  ],
  "demographic_questions": null,
  "location_questions": []
}
```

Observed field types: `input_text`, `textarea`, `input_file`,
`multi_value_single_select`, `multi_value_multi_select`, `input_hidden`.

* `location_questions` (latitude/longitude/location) and `input_hidden` fields are
  skipped — they are not screening questions.
* A question can have multiple fields (e.g. Resume = `input_file` + `textarea`).
  The cache collapses it into one entry whose `type` is the joined types
  (`input_file+textarea`) and whose `options` are the union of field values.
* Some boards add a `demographic_questions` block (EEO-1). Two shapes exist:
  * `{header, description, questions: [{label, required, fields: [...]}]}`
  * `{header, description, questions: [{id, label, required, type, answer_options: [{label}]}]}`
  Both are normalized into the same question list with `"section": "demographic"`.

Verified boards/jobs:

| Job | Result |
|-----|--------|
| `redwoodmaterials` / `6238341004` (Software Validation Engineer, Energy Storage) | 10 questions |
| `spacex` / `8727906002` (Automation & Controls Engineer) | 22 questions |
| `discord` / `8945798002` (Account Executive) | 13 questions + 7 demographic/EEO questions |
| `xai` / `5243286007` | HTTP 404 (posting closed) |

### Ashby — works via the public job-board GraphQL endpoint

Two obvious endpoints do **not** work:

| Endpoint | Result |
|----------|--------|
| `GET https://api.ashbyhq.com/posting-api/job/{jobId}` | **401 Unauthorized** (needs an Ashby API key) |
| `GET https://api.ashbyhq.com/posting-api/job-board/{board}` | 200, but `jobs[]` contains **no questions/form fields** |

The public job-board app itself uses an unauthenticated GraphQL endpoint:

```
POST https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting
Content-Type: application/json
Origin: https://jobs.ashbyhq.com
Referer: https://jobs.ashbyhq.com/

{
  "operationName": "ApiJobPosting",
  "query": "query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) { ... }",
  "variables": {
    "organizationHostedJobsPageName": "hadrian-automation",
    "jobPostingId": "8903200e-c730-4b0c-b1ce-2e6ba6be5191"
  }
}
```

Important shape details:

* `applicationForm.sections[].fieldEntries[]` carries the form.
* `field` is a **JSON scalar** containing
  `{path, title, type, isMany, selectableValues: [{label, value}]}`.
  Selecting subfields of `field` is a GraphQL validation error — keep it bare.
* `isRequired`, `descriptionHtml`, `isHidden` live on the entry, not the field.
* Observed field types: `String`, `Email`, `File`, `ValueSelect`, `LongText`,
  `Boolean`.
* `Boolean` fields have **no** `selectableValues`; the form renders a Yes/No
  control.
* A browser-like `User-Agent` is required. Default Python-urllib UA gets
  **HTTP 403 / Cloudflare error 1010**.
* An unpublished/closed posting returns `data.jobPosting: null`; the script
  records an error.

Verified jobs:

| Job | Result |
|-----|--------|
| `hadrian-automation` / `8903200e-c730-4b0c-b1ce-2e6ba6be5191` | 16 fields in 3 sections |
| `1x` / `92c0888d-1b49-4817-9093-8945a5e9d451` | 9 fields, including Boolean work-auth/sponsorship |
| `openai` / `a46ffc60-39c6-4b1e-bd0f-9c33a8b06703` | 13 fields |

### Lever — unsupported

* `GET https://api.lever.co/v0/postings/{company}/{id}` returns the posting
  (description, lists, categories) but **no application questions**.
* The public apply page (`https://jobs.lever.co/{company}/{id}/apply`) embeds the
  custom-question JSON inside HTML hidden inputs. That is scraped HTML, not a
  stable JSON contract, so the script does **not** support Lever.
* Workday has no public application-form endpoint either.

`--ats lever` prints a warning and skips those jobs.

---

## Cache schema

```json
{
  "prefetched_at": "2026-12-05T23:00:43+00:00",
  "source_jobs_file": "job-scraping-app/data/jobs_agg.json",
  "filters": {"ats": ["greenhouse", "ashby"], "top_per_ats": 3, "min_score": 400.0, "max_jobs": 50},
  "counts": {"selected": 6, "ok": 5, "failed": 1, "by_ats": {"ashby": 3, "greenhouse": 3}, "questions": 82, "suggested": 10},
  "jobs": [
    {
      "job_id": "ashby_hadrian-automation_8903200e-c730-4b0c-b1ce-2e6ba6be5191",
      "ats": "ashby",
      "company": "Hadrian",
      "title": "Machine Controls & Data Integration System Engineer, Additive Manufacturing",
      "location": "Los Angeles, CA",
      "url": "https://jobs.ashbyhq.com/hadrian-automation/8903200e-c730-4b0c-b1ce-2e6ba6be5191",
      "score": 2166.0,
      "board": "hadrian-automation",
      "external_id": "8903200e-c730-4b0c-b1ce-2e6ba6be5191",
      "questions": [
        {
          "text": "Are you legally authorized to work in the United States?",
          "type": "ValueSelect",
          "required": true,
          "options": [
            "I am authorized to work in the United States for any employer",
            "I am authorized to work in the United States for my present employer only",
            "I require sponsorship to work in the United States",
            "I am not authorized to work in the United States",
            "My status to work in the United States is unknown"
          ],
          "suggested_answer": "I am authorized to work in the United States for any employer",
          "name": "f72cfdfa-5a2a-4e58-a9bc-90a4e9210d5f",
          "section": null,
          "description": null
        }
      ],
      "error": null,
      "question_count": 16,
      "suggested_count": 2
    }
  ]
}
```

Per-job fields: `job_id`, `ats`, `company`, `title`, `location`, `url`,
`score`, `board`, `external_id`, `questions`, `error`, `question_count`,
`suggested_count`.

Per-question fields:

| Key | Notes |
|-----|-------|
| `text` | Question label / field title |
| `type` | ATS-native type (Greenhouse `input_text`, `multi_value_single_select`, …; Ashby `String`, `ValueSelect`, `Boolean`, …) |
| `required` | Boolean |
| `options` | List of option **labels** (empty for free text and Ashby Boolean) |
| `suggested_answer` | Canonical-answer hint, or `null` |
| `name` | ATS field name/path (useful for direct form fill) |
| `section` | Ashby section title, or `"demographic"` for Greenhouse EEO; `null` otherwise |
| `description` | Cleaned help text (HTML stripped, ≤400 chars), or `null` |

Real cached samples (score ≥ 400, 2026-12-05):

* Greenhouse `gh_spacex_8727906002` — 22 questions, 2 suggested
  (`Are you legally authorized…` → `I am authorized… for any employer`;
  `Citizenship Status` → `(a) U.S. citizen or national of the United States`).
* Ashby `ashby_hadrian-automation_8903200e-…` — 16 questions, 2 suggested
  (work auth; ITAR `U.S. person`).
* Ashby `ashby_1x_92c0888d-…` — 9 questions, 2 suggested Boolean
  (`…authorized to work…` → `Yes`; `…visa sponsorship…` → `No`).

---

## Canonical answer hints

Source: `~/Github/apply-private/apply/APPLICANT_PROFILE.md` (last updated
2026-11-27). Hints are emitted **only** when the question text matches one of
these facts **and** the form actually offers a matching option label. Everything
else is `null`; the script never invents an answer.

| Category | Question match | Canonical fact | Option chosen |
|----------|----------------|----------------|---------------|
| Work authorization | `authorized/eligible to work`, `right to work` | Yes | exact `Yes`, else an option containing “authorized to work” (excluding “not authorized”, “present employer only”, “require sponsorship”, “unknown”) |
| Sponsorship | `sponsor`, `immigration`, `visa`, `H-1B`, `OPT`, `TN` | No | exact `No`, else “do not / will not require”, “no sponsorship” |
| Veteran | `veteran` | I am not a protected veteran | option containing “not a protected veteran”, else `No` |
| Gender | `gender`, `sex` | Male | exact `Male`/`Man`, else a label starting with `Male` |
| Race | `race`, `racial` | Asian | exact `Asian`, else a label containing `Asian` (never “Caucasian”) |
| Hispanic / Latino | `hispanic`, `latino/latina` | No | exact `No`, else a label starting with `No` |
| Citizenship | `citizen` + a U.S. marker | U.S. citizen | exact `Yes`, else “U.S. citizen / citizen or national”, else “citizen” (excluding non-citizen) |
| Ashby `Boolean` | any of the above, no options | Yes/No | `Yes` for work auth/citizenship, `No` for sponsorship |

Safety guards:

* **Free-text fields are never answered** (including “If yes, explain”).
* **Active security clearance** questions are always `null` — Aaron is
  clearance-*eligible*, not cleared.
* **Non-U.S. country** mentioned in the question → `null` for work-auth /
  sponsorship / citizenship (the canonical facts are U.S.-specific).
* **Clearly non-U.S. job location** (e.g. `Tokyo`, `London, UK`, `Remote - Canada`)
  → `null` for work-auth / sponsorship / citizenship even when the question
  phrases it generically (“Are you authorized to work in the country where the
  job is located?”), unless the question itself says “U.S.” The job's `location`
  from `jobs_agg.json` is used for this check and is stored in the cache.
* **No matching option** → `null` (never invent a label the form does not offer).
* EEO gender identity `Man` is mapped from canonical `Male`; disability,
  LGBTQ+, pronouns and other unlisted facts stay `null`.

---

## Operational notes

* Gentle by default: one request at a time, `0.5 s` sleep, 25 s timeout, one
  retry on 429/5xx. `--sleep 0` is possible but not recommended.
* The cache is written atomically (`.tmp` + `os.replace`), so a crashed run never
  leaves a truncated JSON file.
* A per-job failure (closed posting, 404, GraphQL error) is stored in that job's
  `"error"` and does not abort the run.
* The output is intentionally compact: no job descriptions, no HTML, no hidden
  latitude/longitude fields, descriptions clamped to 400 chars.
* The cache is a **hint**, not an authority: re-validate option labels before
  submitting, and never auto-submit a legal/EEO answer without the human’s
  configured policy.

## Limitations

* No Lever or Workday question schemas (no public endpoint).
* Ashby `surveyForms` (post-application surveys) are not fetched.
* Greenhouse multi-field questions are collapsed into one entry with joined
  types; if the application agent needs per-field names it must re-read the
  form (or the script can be extended later).
* Ashby field ids are UUIDs; they are stable per form but not human-readable.
* Suggested answers cover only the canonical facts listed above. Everything
  else (salary, notice period, location, clearance, “why this company”) is left
  for the application session.
