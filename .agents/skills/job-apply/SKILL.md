---
name: job-apply
description: >-
  Self-evolving job application workflow. Use when the user asks to apply to a job,
  scout open roles on a company's ATS or the wider web, fill out an online application,
  or update applicant screening answers. Delegates CV tailoring to resume-tailor,
  verifies 1-page PDFs via scripts/tailor_and_verify.py, fills forms across Ashby,
  Greenhouse, Lever, Workday, and custom portals via the browser subagent, pauses at
  CAPTCHA/verification gates, and logs all Q&As, requisition IDs, and portal lessons
  back to ~/Github/apply-private/apply/.
---

# Job Apply — Self-Evolving Loop

Follow this loop on every job application or scouting run so each cycle upgrades the repo's memory, target coverage, and hit rate.

## 1. Load Canonical Memory
Read before touching forms or writing copy:
- `~/Github/apply-private/apply/APPLICANT_PROFILE.md` (contact, `812 West Drive, Memphis, TN`, US citizen, no sponsorship, no restrictive agreement, travel/relocation defaults, comp floor `>$140k base / ~$195k TC`, EEO)
- `~/Github/apply-private/apply/ANSWER_LOG.md` (canonical screening answers & technical stories)
- `~/Github/apply-private/apply/STORY_BANK.md` (fact-checked personal scenes for letters & open-ended answers)
- `~/Github/apply-private/apply/VOICE_GUIDE.md` (authentic non-cringe voice + banned AI-essay cadence)
- `~/Github/apply-private/apply/APPLICATION_LOG.md` (already submitted/paused applications, requisition IDs, **Referrals & Network Contacts**: **Prithvi** @ Fluidstack, **Esther Kim** @ Lambda Labs, **Imani** @ TBD)
- `.agents/skills/resume-tailor/SKILL.md` (tailoring & verification workflow)

## 2. Scout & Rank Across Dashboard + Wider Web
1. **Suite ATS scraper (`Ashby`, `Greenhouse`, `Lever`, `Workday`):**
   - Add missing high-comp target companies (AI cloud/infra, Physical AI, Robotics, Controls, Applied AI) to `job-scraping-app/config/companies.yaml`. Workday companies need the real careers-site URL (`https://{tenant}.wd{N}.myworkdayjobs.com/{site}`): discover tenant/site from the live careers page, never guess (see `docs/scraping/DECISION_LOG.md` 2026-12-05).
   - Run `python job-scraping-app/main.py --companies "<Company1,Company2>"` (or full `make scrape`) so `jobs_agg.json` stays fresh.
   - **Ghost-job gating (2026-12-05):** the state-merge keeps dead postings forever. When ranking candidates from `jobs_agg.json`, ALWAYS gate on `source_active == True` AND recent `fetch_date` (today's run), never on `is_applied` alone. Feed/Shortlist dashboard views now exclude `source_active=false` rows automatically. Normal FDE and Luma FDE both surfaced as top candidates on 2026-12-04 while dead since September.
   - Always cross-check raw ATS endpoints too when evaluating senior/FDE/robotics roles (`filtering.yaml` may suppress titles with `3+` YOE wording even when scope/stack is a strong fit for Aaron). Extracted-YOE roles now clamp to score 150 (`yoe_overbar_ceiling`), but that only catches explicit `N+ years` phrasing: still read the JD body for hidden `"As a Senior..."` or seniority bars before tailoring.
2. **Clearance rules (2026-11-27):** Aaron is **eligible to obtain a U.S. Secret clearance** (U.S. citizen, clearable, willing to pursue TS/SCI if sponsored) but does **not hold an active clearance**. So: apply to roles asking "eligible for clearance", "ability to obtain", or ITAR U.S.-person status; skip only roles that demand an **active** clearance on day one with explicit no-exceptions language (e.g. Scale AI Frontier AI Infra: "candidates will not be considered" without one). Defense-tech boards (Epirus, Vannevar, Shift5, Scout, etc.) are in scope.
2. **Beyond Greenhouse & Ashby (`search_web` + `browser` scout):**
   - Cover **Lever** (`jobs.lever.co`), **Workday** (`myworkdayjobs.com` — e.g. NVIDIA, Applied Digital), **Rippling / ADP / SmartRecruiters / Custom portals**, and niche FDE/AI boards (`fdehub.dev`, `fdepulse.com`) so high-comp seats aren't missed just because a company isn't on Greenhouse/Ashby.
   - Prioritize **`0–3 YOE` / `Early Career` / `New Grad` / `All Levels`** roles clearing Aaron's comp bar (`$165k–$300k+` base/TC or top equity upside) in AI infrastructure, Datacenter Automation, Controls/SCADA Software, Forward Deployed Engineering, Physical AI/Robotics, and Internal AI Platforms. **Skip `Senior` / `Staff` / `Principal` / `SME` / `Lead` / `4+ YOE` roles** (even if title omits `Senior`, check JD body for hidden `"As a Senior..."` or `4+ years` minimums).

## 3. Diff Form Fields Against Memory (Ask Once, Persist Immediately)
Inspect live application questions via API (`boards-api.greenhouse.io/...?questions=true` or Ashby/Lever payload) or `browser` subagent (`Model: "flash"`):
- Check every required/important question against `APPLICANT_PROFILE.md` and `ANSWER_LOG.md` (use `xAI (SpaceX Super Intelligence)` when asked "Most Recent/Current Company" on ATS forms).
- Route free-text questions to the dedicated skills: open-ended project/motivation/behavioral questions via `.agents/skills/application-answers/SKILL.md`; cover letters / why-company / additional-information fields via `.agents/skills/cover-letter-writer/SKILL.md`. Both are grounded in `VOICE_GUIDE.md` + `STORY_BANK.md` + `RESEARCH_EVIDENCE.md` and require showing Aaron the final text before it enters a live form.
- **Always fill optional free-text boxes** ("cover letter optional", "anything else?"): 26% of hiring managers penalize a blank optional box and 72% expect one (see `RESEARCH_EVIDENCE.md`).
- Only ask Aaron for genuinely unseen required inputs (or CAPTCHA / email verification code gates).
- Immediately persist new answers in `~/Github/apply-private/apply/APPLICANT_PROFILE.md` or `~/Github/apply-private/apply/ANSWER_LOG.md` so they are never asked again.

## 4. Tailor, Verify & Stage a Fresh 1-Page CV (`resume-tailor`)
Follow `.agents/skills/resume-tailor/SKILL.md` end-to-end:
1. Never reuse pre-existing PDFs generated before the latest `Master_CV.yaml` edit.
2. Create `generated_cvs/<job_id>.yaml` tailored to this exact JD + primary angle (and calibrated to `1–2` primary datacenter sites, zero em-dashes).
3. Run `scripts/tailor_and_verify.py` (`--max-pages 1 --png-dir ...`) and visually inspect the PNG/PDF with `read_file`.
4. Draft a short, authentic 3-paragraph cover letter via `.agents/skills/cover-letter-writer/SKILL.md` if Cover Letter is supported (one story-bank scene, zero em-dashes, Aaron reviews before it enters the form).
5. **Upload staging rule:** `browser_sandbox/uploads/` is automatically wiped on cross-domain navigation AND every browser subagent turn exit!
   - Wait until right before calling `invoke_subagent`/`send_message` to copy the verified PDF to `<Artifact Directory Path>/browser_sandbox/uploads/<Person> - <Company> - <Role>.pdf` (generated via `cv_bridge.resume_download_name(person='Aaron Guo', company=..., title=..., mode='job')`).
   - **Never run two browser subagents concurrently when either uses `uploads/`**, or one's exit will wipe the other's staged upload.

## 5. Fill & Submit in Browser (Hardened Portal Rules)
1. **Fresh browser subagent per company/origin (`Model: "flash"`):** Avoid reusing an older 100+ step subagent or overwriting an active foreground tab while Aaron is solving a CAPTCHA or entering an email security code.
2. **Avoid cross-domain upload wipes on Greenhouse embeds:** If a career page (e.g., CoreWeave, Nebius) embeds a `job-boards.greenhouse.io` iframe, navigate directly to the single-origin `job-boards.greenhouse.io` URL before staging/uploading, or stage the file only after landing on the form origin.
3. **Upload Resume/CV FIRST before typing fields:** Prevents Greenhouse's resume parser from overwriting manually typed fields and ensures the PDF is attached cleanly even if an invisible reCAPTCHA triggers near the bottom `Submit` button.
4. **Human gates (Never Bypass):**
   - Stop immediately on `BOT_CHECK_DETECTED` (Cloudflare Turnstile, hCaptcha, reCAPTCHA, `"confirm you're a human"` verification code) and let Aaron complete it directly in the visible foreground tab.
   - Respect per-company application rate limits (e.g., **Fluidstack max 3 apps / 100 days**, **Together AI max 6 apps / 90 days**).

## 6. Usage Discipline (subscription economics — added 2026-11-27)

Every turn re-sends the entire conversation, so **long sessions are the #1 usage killer**. Rules:
1. **One job = one fresh session.** Apply to a single URL per session (`opencode run "Apply to <URL> using <PDF>"`). Read `OVERNIGHT_RUN.md` + `ANSWER_LOG.md` at start, update them at end, then STOP. Hard cap ~30-40 turns; if a session is going long, finish the current job and hand off via the run doc.
2. **Pre-process JDs on the cheap model** (`jd-preprocess` subagent / GLM-5.3-Flash) into a compact answer sheet before the main session touches a JD; never paste a full 15K+ char JD into a main session when a 400-word sheet will do.
3. **Prefer `ai_tailor.py`'s DeepSeek path** (`.env` `DEEPSEEK_API_KEY`) for drafting deltas — it runs off-subscription; in-context manual drafting is the expensive fallback.
4. **Compact browser reads:** `interactive: true`, `find:`/`within:` scoping, `eval` JSON dumps for verification; never fetch a full ATS board into context.
5. **Pre-flight YAML lint** before any RenderCV run: `python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" <file>.yaml` — catches the apostrophe/colon bugs that cost failed render cycles.
6. Scrapes run outside sessions (GitHub Actions cron or `automation.create` shell trigger), never as foreground chat turns.

## 7. Evolve & Log (Post-Run)
After each submission (or verified pause):
- Record Company, exact Role Title, **Requisition / Job ID**, URL, tailored PDF path, and status in `~/Github/apply-private/apply/APPLICATION_LOG.md`.
- Flag matching referral contacts (`Prithvi` @ Fluidstack, `Esther Kim` @ Lambda Labs, `Imani` @ TBD) with exact req IDs.
- Update `job-scraping-app/data/tracking.json` (`status: "Applied"`, `cv_path`, `applied_at`).
- Fold any new ATS quirk or positioning lesson back into `~/Github/apply-private/apply/APPLICATION_LOG.md`, `VOICE_GUIDE.md`, `resume-tailor/SKILL.md`, or this `SKILL.md`.

## 8. Post-Batch Audit (mandatory, same session as the batch)
Every batch ends with a self-audit, not a victory lap:
1. Produce the review artifact (`OVERNIGHT_REVIEW.md` format): per app — PDF path, JD link, verbatim submitted answers, honest grade, flags.
2. Every finding MUST become a durable edit in the same turn: story-bank constraints, `ANSWER_LOG.md` canonical answers, skills rules, or ATS lessons. Date-stamp each change. Findings that do not produce an edit are lost; do not let that happen.
3. Flags that need Aaron personally (channel guesses, consent toggles, EEO corrections) are listed in one place for his review.

## 9. Response Sweep (every resume run + at least daily)
Applications are only half the loop; responses are the feedback signal:
1. Gmail sweep per `~/Github/apply-private/apply/RESPONSE_TRACKER.md` sweep protocol (browse, `from:<domain>` searches).
2. Update the tracker's Status / First response / Notes columns; name any human recruiter who replied.
3. 🟢 responses → prep in `ANSWER_LOG.md`; 🔴 → one-line lesson.
4. Every ~10 responses: compute callback rate per angle and promote winners in `resume-tailor`'s angle matrix.
