---
name: application-answers
description: >-
  Drafts authentic answers to open-ended job application questions (proudest project,
  why this company, tell us something cool, working style, self-description) in Aaron
  Guo's real voice, fact-checked against the story bank and answer log. Use when an ATS
  form asks a free-text question that is not a standard screening field, or when the user
  asks to draft, review, or improve such an answer. Standard screening facts (EEO, work
  auth, comp, notice) come from ~/Github/apply-private/apply instead; cover letters use cover-letter-writer.
---

# Application Answers — Open-Ended Questions in Aaron's Voice

**Success test:** the reader learns something true about Aaron they could not get from
the resume, and does not once think "an AI wrote this".

**Evidence base:** rules trace to `~/Github/apply-private/apply/RESEARCH_EVIDENCE.md`. Readers skim in
1–2 minutes; the rejection trigger everywhere is generic could-go-anywhere text; only
details an AI could not fabricate still carry signal.

## 1. Classify Before Writing (route, never improvise)

| Question type | Examples | Route |
|---|---|---|
| Project / accomplishment | "Favorite project? Proudest accomplishment?" | This skill, story-led (step 2) |
| Company / motivation | "Why do you want to work at X?" | `cover-letter-writer` rules apply; same fact gate |
| Working style / behavioral | "How do you handle ambiguity / disagreements / pressure?" | This skill; ground in a scene, not a value statement |
| Self-description | "Tell us something cool, big or small" | This skill; any story-led answer, personal projects allowed |
| Logistics / legal / comp | Salary, notice, sponsorship, EEO | `APPLICANT_PROFILE.md` + `ANSWER_LOG.md` only. **Never invent. Ask Aaron if missing.** |

If the question is already answered in `ANSWER_LOG.md` (canonical answers), reuse or
tighten that answer. Do not regenerate from scratch.

## 2. Build the Answer (story-led)
1. Load `~/Github/apply-private/apply/STORY_BANK.md` + `~/Github/apply-private/apply/ANSWER_LOG.md` +
   `~/Github/apply-private/apply/VOICE_GUIDE.md`. Facts only from these, `Master_CV.yaml`, or Aaron.
2. **Answer the actual question in the first sentence.** No throat-clearing, no thesis
   about the industry, no restating the prompt.
3. **Lead with ONE scene** from the story bank, then what the scene shows about how he
   works, then the concrete outcome. Depth over breadth; a second scene only if the
   question explicitly asks for more.
4. **Reveal the person:** what got him hooked, what he refused to cut corners on, who
   depended on it. The resume carries the what; this answer carries the why and the how.
5. **Honest close.** No "I would be thrilled". End on what he wants next or a plain fact.
6. **Why-company questions specifically** (see `RESEARCH_EVIDENCE.md` §5): one real
   company detail (a product decision or their operating model, never a mission
   slogan), 1–2 priorities quoted from the posting in their words, one proof point.
   **Never** cite salary, benefits, remote policy, or commute as motivation. For
   reader-facing roles (FDE, product), mirror their delivery model: recruiters listen
   for intent consistent with how they actually deploy engineers.

## 3. Length Calibration (match the box, then cut 20%)
- Small input / one-line box: 1–3 sentences.
- Medium textarea: 100–180 words.
- Large textarea / "additional information": 200–350 words.
- Respect any stated word/character limit; trim the scene before trimming specifics.
- ~70% of readers skim in 1–2 minutes: the first sentence of each paragraph must
  stand alone (skim test).

## 4. Fact Gate (Hard)
- Every company, title, date, metric, hardware name traceable to `STORY_BANK.md`,
  `ANSWER_LOG.md`, `SPOKEN_ANSWERS.md`, or `Master_CV.yaml`.
- **Writing-safe numbers only:** ~30,000 mismatched settings, 1–2 primary campus sites,
  5–7x above design, ~50 kA vs ~7.5 kA design. Never write spoken-only roundings.
- Portable product names ("relay and breaker telemetry platform", not internal codenames).
- Full-time vs intern separation: FT = platform ownership, mentoring, SCADA-code reviews,
  MCP integrations; intern = 0→1 telemetry build. Never blur them.
- Zero em-dashes. Zero banned phrases (`VOICE_GUIDE.md`).

## 5. Self-Review Gate (fail = rewrite)
1. First sentence answers the question directly?
2. Exactly one or two scenes, each specific (place, person, time, or thing that broke)?
3. Is there at least one thing here that is NOT on the resume?
4. **Could-this-go-to-any-company test** (why-company answers): swap the company name
   for a competitor; if the answer still works, it is too generic.
5. **Every sentence adds something new**; cut any that restates the last.
6. Read aloud test: would Aaron say this in an interview? Any essay-prompt cadence gets cut.
7. Fact gate clean; skim test passes; length inside the band; ban-list scan passes.

## 6. Persist (Same Turn, Chat Is Not Memory)
1. Show Aaron the final text before it goes into any live form.
2. On sign-off, append it under `ANSWER_LOG.md` → Custom Q&A with the prompt, date, and
   the source scenes (e.g. "S3 + S7") so future runs reuse instead of re-deriving.
3. New facts or voice lessons → `STORY_BANK.md` / `VOICE_GUIDE.md`.

## Calibration
See [EXAMPLES.md](EXAMPLES.md): a slop answer next to the Aaron version of the same prompt.
