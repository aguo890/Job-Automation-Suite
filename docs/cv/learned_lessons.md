# CV — Learned Lessons (Agent Failure Modes)

> Living list of mistakes agents keep making. Update when you burn time.  
> Pattern: sel_751 “surface drift / don’t restate stale facts”.

## L1 — “Updated” only in chat

**Symptom:** User says resume still looks old.  
**Cause:** Edited nothing on disk, or edited YAML but not re-rendered PDF / Streamlit still showing cache.  
**Fix:** Edit `Master_CV.yaml` → sync `Aaron_Guo_CV.yaml` → re-render `generated_cvs/master_cv.pdf` → tell user that path. Verify with `grep` / MD5 host vs `docker exec`.

## L1b — CV Editor session buffer masks Master

**Symptom:** YAML/PDF on disk has the new title; `http://localhost:8501/#/cv?job_id=master_cv` still shows the old intern title.  
**Cause:** `sessionStorage['cv.buffer.master_cv']` wins over `GET /api/cv/master_cv`. Save & Render then overwrites Master with the stale buffer.  
**Fix:** Master mount always loads server YAML. Hard-refresh the CV Editor after disk edits.

## L2 — Dual Master sources

**Symptom:** Grep finds new bullets in `Master_CV.yaml` but UI/PDF shows old “Led design and delivery…” text.  
**Cause:** `Aaron_Guo_CV.yaml` or stale `generated_cvs/master_cv.pdf` still old.  
**Fix:** Treat Master as canonical; always sync mirror; re-render PDF.

## L3 — Over-specific internal codenames

**Symptom:** Resume hard to tailor; looks like one product brochure.  
**Cause:** Pasting Breaker Dashboard / site nicknames / SEL model laundry lists into every bullet.  
**Fix:** Portable language on Master; private map in `XAI_CAPABILITY_INVENTORY.md`; angle-select at tailor time.

## L4 — Wordy soft bullets

**Symptom:** User: “just wordy.”  
**Cause:** Essay bullets about ownership/pace without concrete ships.  
**Fix:** One idea per line; Action + system + metric; see MASTER_CV_CONTRACT density rules.

## L5 — Unquoted YAML colons

**Symptom:** `rendercv render` → `highlights.N` “Input should be a valid string.”  
**Cause:** Bullets with `field work: …` or `compliance: capture…` unquoted.  
**Fix:** Quote all highlight strings containing `:`.

## L6 — `generate_tailored_cv` summary override on Master

**Symptom:** KeyError `summary` when rendering Master via `CVOrchestrator.generate_tailored_cv(use_ai=False)`.  
**Cause:** Injects `cv.sections.summary.0` when Master has no summary section.  
**Fix:** Use `rendercv render Master_CV.yaml --pdf-path …` for master PDF; or only use orchestrator for job tailor paths that tolerate summary injection / have summary.

## L7 — Forgetting private product depth exists

**Symptom:** Agent re-asks “what did you build?” or invents wrong stack.  
**Cause:** No read of `docs/cv/` or `~/xAI_Internship/sel_751_dashboard_db/AGENTS.md`.  
**Fix:** Fresh CV work → `docs/cv/README.md` read order. Product architecture → private sel_751 docs, not guesswork.

## L8 — Inventing metrics for the JD

**Symptom:** Tailored resume claims K8s/Kafka/etc. or fake fleet counts.  
**Cause:** Keyword stuffing.  
**Fix:** Hallucination gate covers companies/titles only; prompt must refuse unsupported stack; inventory is allowlist for claims.

## L9 — Docker rebuild ≠ Master rewrite

**Symptom:** User rebuilds containers expecting resume text to change.  
**Cause:** Master is bind-mounted; rebuild refreshes image, not YAML content.  
**Fix:** Edit Master on host; mount already serves it; re-render PDF for artifact.

## L10 — Chat transcript is not documentation

**Symptom:** Next agent “forgets” xAI scope, density rules, portable language.  
**Cause:** Decisions only lived in conversation.  
**Fix:** Same-change rule: update `docs/cv/*` + DECISION_LOG when policy changes.

## L11 — Streamlit CV Editor can overwrite Master on disk

**Symptom:** Agent edits `Master_CV.yaml` (e.g. move LineSight to projects); later Master looks “still the same” with old Co-founder experience.  
**Cause:** Open CV Editor session with stale buffer **Save** write-backs old YAML over host bind-mount; or edit never re-rendered PDF so user only saw old PDF.  
**Fix:** After agent edits, verify with `grep company: Master_CV.yaml`; re-render `generated_cvs/master_cv.pdf`; hard-refresh Streamlit / don’t Save an old editor buffer. Keep `Aaron_Guo_CV.yaml` in sync.

## L12 — Inventory only covered the flagship product

**Symptom:** User: "make sure it doesn't forget anything." Master had 25 xAI bullets, all about one product, plus one vague "small internal apps" line.  
**Cause:** Inventory was derived from chat + one repo's docs; 19 other repos under `~/xAI_Internship/` were never swept.  
**Fix:** Sweep the whole workspace (`ls ~/xAI_Internship/`), read each repo's README/AGENTS.md, and reuse `internship-dashboard/data/content.json` (already privacy-scrubbed) + `internship-presentation/_research/*.md` ("safe numbers" tables). Record results in inventory §3.12.

## L13 — Demoting an entry silently dropped facts

**Symptom:** LineSight moved from `experience` → `projects`; ERP/MES, $50M+ ARR, 6,000+ employees, 60 FPS, OWASP lines vanished.  
**Cause:** Rewrite-on-move instead of carry-over; backups in `rendercv/backups/` still had them.  
**Fix:** When re-filing an entry, diff against the newest backup and carry every fact over (dense form). Only titles/positions change on a move.

## L14 — Long Master entry rendered blank pages

**Symptom:** PDF page 1 = header only, page 2 = "Experience" title only, content starts page 3.  
**Cause:** RenderCV `design.entries.allow_page_break` defaults to `false`; a 61-bullet entry cannot fit a page so Typst pushed it whole.  
**Fix:** Master sets `allow_page_break: true`. Also: `⌘` has no glyph in the PDF font — write "Cmd-K".

## L15 — Stale private-depth path

**Symptom:** `~/xAI/sel_751_dashboard_db/` has only `backups/ captures/ mvp_core/`; none of the AGENTS/FLEET docs the CV docs promise.  
**Cause:** Repo was re-cloned to `~/xAI_Internship/`; docs never updated.  
**Fix:** All references now point at `~/xAI_Internship/`. If a referenced doc is missing, `mdfind -name <file>` before concluding it does not exist.

## L16 — Winning Tailored Resume Blueprint (2026-11-24)

**Symptom:** Early tailored CVs crammed micro-timings (`456 ms → 4.6 ms`), commit counts (`3,400+`), irrelevant enterprise-IT details (`Okta SSO/RBAC`), and academic/older internships onto 1 page—making FT look like a repeat of the intern project and burying the impact for recruiters.  
**Fix (canonical pattern validated on Fluidstack SWE Data Center Automation):**
1. **1 dense, balanced page** (`Summary` + `Experience [xAI FT + Intern only]` + `Projects [Fabrik only]` + `Education` + `Skills [3 scannable lines]`).
2. **Clear FT vs. Intern separation:** FT = wider campus & leadership scope (deploying Ignition clusters across 1–2 datacenter sites, pioneering AI agents/MCP, POs, construction, contractors, Siemens PLCs); Intern = the 0→1 SEL relay & breaker telemetry project.
3. **JD-priority bullet order + bold 6-second recruiter hooks:** Project/guardrails + team reviews → Fleet impact (`~30,000` mismatched settings fixed, live trip caught) → Agentic/MCP force multiplier → Field-to-cloud hardware (`de-energized Modbus poller`) → Topology & analytics.
4. **Hard skills & impact > commit counts / hours:** Include `Rust`, `Python`, `TypeScript`, `FastAPI`, `Next.js`, `PostgreSQL`, `MySQL`, `Ignition`, `MCP` without raw commit counts or GPU-only framing when relay/breaker scale lands harder.



## L17 — Concrete Engineering Flesh Over Keyword Salad (2026-11-26)

**Symptom:** Trying to hit every JD keyword inside `experience` bullets produced empty-sounding lists like *"built xAI's primary Python, TypeScript, Rust, FastAPI, and MySQL platform"* that told sharp engineering reviewers (e.g., Palantir) *what* tech was used without explaining *what the software actually does or why it was hard*.  
**Fix:**
1. **Max 2–3 bold tools per bullet**; reserve full language/tool lists for `Skills`.
2. Every bullet must state the **concrete mechanism** (data ingested -> transformation/constraint -> verifiable outcome): e.g. *"Built a **FastAPI**/**MySQL** telemetry and settings-diff platform ingesting live **SEL relay** configs, auditing them against electrical design baselines, and enforcing read-only wire allowlists."*
3. **Drop arbitrary build durations (`~4 weeks`, `same-day`)** unless a specific outage/milestone demands it; strong engineering screens (Palantir, Hadrian, Anduril) reward durability, correctness, and architecture rather than how fast v1 was hacked together.
4. Cut filler adjectives (`pioneered`, `hardened`, `focusing`) when a sharper verb and concrete detail (`exposed live telemetry over REST & MCP`, `decoded firmware register offsets on de-energized breakers`) fits in fewer words.

## L18 — Put Real Systems & Outcomes in Bullets, Put the Stack in Skills (2026-11-26)

**Symptom:** Even after shortening tech lists to 2–3 tools per bullet (`FastAPI/MySQL`, `Next.js, TypeScript, Prisma, PostgreSQL`), parenthetical stack labels still read repetitively and crowded out what the product actually delivered.  
**Fix:**
1. **Reserve `Skills` for the language/framework inventory** (keep bullets clean of generic parenthetical stacks; only name a tool inline when it IS the technical subject, like `ETAP`, `Ignition SCADA`, `Siemens PLC`, `Modbus`, or `Playwright`).
2. **Center bullets on what the product actually was:** multi-port/multi-protocol polling for fresh telemetry, automated comparison against EE design + **ETAP** coordination baselines, tailored UI/UX across **operators, controls, EEs, and leadership**, bounded non-critical writes with critical paths locked for reliability, and concrete operational outcomes (**breaker-trip RCA cut to `<1 minute`** + **~30,000** mismatched settings fixed).

## L19 — Know Your Customer: Strict Role Relevance & HM Vocabulary (2026-11-26)

**Symptom:** Once rich domain details exist in Master (`Bluebeam` drawings, `drone footage`, `CDU/chiller/panel checkouts`, `ETAP`), blindly echoing every cool artifact into all tailored resumes dilutes relevance for hiring managers who do not care about construction drawings or chillers (e.g., Cloud Managed Postgres or SaaS 0-to-1 Product Eng).  
**Fix:**
1. Gate niche artifacts strictly to matching buyers:
   - `CDU/chiller/panel checkouts + firmware` → hardware/manufacturing/datacenter/field roles only (`Anduril`, `Gecko`).
   - `Bluebeam drawings + drone footage` → plant asset/digital-twin/field-deployment roles (`Gecko`, and lightly `Bluebeam`/engineering docs on `Palantir Warp Speed`); omit from cloud database UI (`ClickHouse`), software product eng (`Hadrian`), and tower test-bench (`Anduril`).
2. Read the JD's exact hiring-manager criteria ("data-dense UIs for metrics/diagnostics/backups + design system + accessibility", "fail-obvious diagnostics a technician can run at 6am", "no PM, document technical calls") and frame real verified work in the customer's exact mental model.
