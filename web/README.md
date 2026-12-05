# Job Suite Web — vanilla HTML/CSS/JS frontend

The suite's **primary UI**: a framework-free frontend served by a small FastAPI app on
**http://localhost:8501** (locally via `make run`, in Docker as the `job_suite` service). The original
Streamlit UI is kept as a legacy fallback (`make run-streamlit`, :8503); both read and write the same
data files under `job-scraping-app/data/`, so they stay in sync.

```
make run        # start :8501 (auto-reload)
```

## Why

Editing the Streamlit UI means fighting generated DOM (emotion-cache classes, `-16px` markdown
margins, canvas grids, widget-identity resets). Here every pixel is in a file you own:

| Want to change… | Edit |
|---|---|
| Colors, radii, spacing, fonts | `static/css/tokens.css` (CSS custom properties, one place) |
| A component's look (button, table, metric…) | `static/css/components.css` |
| Page layout / shell (sidebar + header + main) | `static/css/layout.css`, `static/js/shell.js` |
| A page's behaviour | `static/js/pages/<page>.js` |
| Data it reads/writes | `server/routes/<page>.py` |

## Layout

```
web/
├── server/
│   ├── main.py            FastAPI app: mounts /static, serves index.html, includes routers
│   ├── deps.py            sys.path wiring so we can import job-scraping-app + root modules
│   └── routes/
│       ├── jobs.py        GET /api/jobs, /api/meta  · PATCH /api/tracking
│       ├── analytics.py   GET /api/analytics
│       ├── config.py      GET/PUT /api/config/{filtering,companies}
│       ├── scraper.py     GET /api/scraper/status,history · POST /api/scraper/run
│       └── cv.py          GET/PUT /api/cv/{job_id} · POST render · POST tailor · GET pdf
└── static/
    ├── index.html         single shell; pages render into <main>
    ├── css/
    │   ├── tokens.css     design tokens (colors, type, space, radius, shadow)
    │   ├── base.css       reset + typography + scrollbars
    │   ├── layout.css     app grid: sidebar / header / main
    │   └── components.css buttons, segmented control, inputs, metrics, table, toolbar, cards, toast, dialog
    └── js/
        ├── app.js         boot + hash router (#/dashboard, #/analytics, …)
        ├── api.js         fetch wrapper (JSON, errors, toast on failure)
        ├── shell.js       sidebar nav + per-page sidebar slot + header slot
        ├── ui.js          tiny DOM helpers: h(), el(), toast(), dialog(), segmented(), metricGrid()
        ├── state.js       URL-persisted state (view, filters) + localStorage prefs
        └── pages/
            ├── dashboard.js
            ├── analytics.js
            ├── config.js
            ├── scraper.js
            ├── cv.js
            └── import.js
```

## Conventions

- **No build step, no dependencies.** ES modules (`<script type="module">`), CSS custom properties.
  The only third-party code is loaded from CDN per page where unavoidable (CodeMirror for the
  YAML editor, Chart.js/Plotly-free SVG for charts — pages document their choice).
- **Router:** hash-based (`#/dashboard?view=Feed`). `app.js` maps route to page module; each page
  module exports `mount(root, ctx)` and optional `unmount()`. `ctx` = `{ api, shell, state, ui }`.
- **Page contract:** a page renders into `<main>`, may fill `shell.sidebar(el)` (status/settings
  only — actions belong in the page header) and `shell.header(el)`.
- **Icons, not emoji.** All glyphs come from `static/js/icons.js` (a vendored subset of Lucide, ISC). Use
  `icon('name')` / `iconText('name', 'Label')`; `alert()` and `toast()` add their kind icon automatically;
  `statusLabel()` maps job statuses to icons (`STATUS_ICON`). To change an icon app-wide, edit that one file.
- **Business rules live in the API, not the browser** where they touch files: view filters are
  computed client-side from the same rules as `dashboard.py`; writes (Save/Hide/Status, config,
  CV) go through `/api/*` which reuses `JobDataService`, `config_utils`, `CVOrchestrator`,
  `ai_tailor` — so both UIs share one implementation.
- **Sidebar must never scroll; main may scroll only inside the table/editor.** The table height is
  `calc()`-driven in CSS (`layout.css`), no probes needed.

## Status

| Page | Status | Notes |
|---|---|---|
| Dashboard | done | Save/Hide/Status write to the shared `tracking.json` |
| Analytics | done | Charts are inline SVG (no lib). Timeline also parses the scraper's `"YYYY-MM-DD hh:mm AM"` dates, which Streamlit's ISO-only parse rejects |
| Configuration | done | Fixes vs Streamlit: saving Companies writes all 225 rows (not the filtered view); `drop_restricted` survives a Restrictions save |
| Scraper | done | Live NDJSON log stream; `POST /api/scraper/run {companies?}` |
| CV Editor | done | CodeMirror 6 via CDN; Master writes only through `save_master_cv`/`set_master_theme`; `?dry_run=1` in the hash switches AI/Applied/pin-theme to dry-run endpoints |
| Import Resume | done | Fix vs Streamlit: Master written via `save_master_cv` (validate + backup + atomic) instead of raw `write_text` |

## Known consolidation candidates

Pages defined these locally because no shared version existed yet; promote when a second page needs them:
`tagList` + `.switch` toggle + `rangeField` (config.js) · SVG `chart()/axes()/niceTicks()/legend()` (analytics.js) ·
`readNdjson()` stream reader (scraper.js, cv.js) · busy overlay (cv.js) · tiny markdown-to-HTML (import.js).

## Gotchas

- `job-scraping-app/` contains **0-byte `cv_bridge.py` / `ai_tailor.py`** stubs. `server/deps.py` puts the repo
  root ahead of it on `sys.path` so the real modules win — keep that order.
- `venv/bin/python` is 3.12 but `venv/bin/pip` installs into a stray 3.14 tree; use `venv/bin/python -m pip`.
- FastAPI ≥ 0.141 wraps included routers, so `app.routes` has no `.path`; `/healthz` reads the OpenAPI schema.
- A page's async load must check a mount generation before touching the DOM (see `dashboard.js`), or a slow
  response can paint over the page the user navigated to.
