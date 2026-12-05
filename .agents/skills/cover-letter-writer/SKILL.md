---
name: cover-letter-writer
description: >-
  Drafts authentic, non-cringe cover letters and "why this company" notes in Aaron Guo's
  real voice, grounded in the fact-checked story bank, the target team's actual work,
  and cited research on what hiring managers reward. Use when an application has a Cover
  Letter, "Additional information", "Why do you want to work here?", or recruiter outreach
  field, or when the user asks to draft, review, or improve a cover letter. Not for
  resumes (use resume-tailor) or open-ended project questions (use application-answers).
---

# Cover Letter Writer — One Real Person, Not a Resume Summary

**Success test:** a hiring manager reads it and thinks "this is a real engineer I want to
talk to", not "an AI summarized a resume next to me".

**Evidence base:** every rule traces to `~/Github/apply-private/apply/RESEARCH_EVIDENCE.md` or Aaron's
approved material. Field experiment: tailored letters lift callbacks ~53%; 26% of hiring
managers penalize a blank optional box; ~70% skim in 1–2 minutes; the intro carries the
biggest impression (41%).

## 1. Load Before Writing
1. `~/Github/apply-private/apply/RESEARCH_EVIDENCE.md` — cited findings behind the rules below.
2. `~/Github/apply-private/apply/VOICE_GUIDE.md` — tone rules and banned AI-essay cadence (authoritative).
3. `~/Github/apply-private/apply/STORY_BANK.md` — fact-checked personal scenes (the depth source).
4. `rendercv/Master_CV.yaml` — the only source of employer, title, and date claims.
5. `~/Github/apply-private/apply/APPLICANT_PROFILE.md` — logistics only (never quote comp in a letter).

**Always fill optional free-text boxes** ("anything else?", "additional information"):
blank reads as low interest and a quarter of readers penalize it.

## 2. Research the Audience (Do Not Skip)
1. Read the full live JD: what the team actually builds, its stack, its users, its
   hardest problem.
2. External web research on their engineering reality (what they ship, what they
   publicly struggle with, their operating model).
3. Write the spine sentence: *what problem does this team have that Aaron has already
   lived through a version of?* If you cannot write it, tell Aaron instead of faking it.
4. Mirror their operating model: reader-facing roles (FDE, product, production eng)
   listen for intent consistent with how the company deploys engineers; say why that
   model fits how Aaron already works.

## 3. Build the Letter
0. **Confirm the field exists BEFORE writing anything.** Open the application form first and check whether it has a cover-letter or additional-information control. Three letters written on 2026-11-28 (Astranis, Sunday Robotics, HUMAIN) never reached a human because nobody checked. If there is no field, do not write a letter; paste a short-field variant into any "anything else?" box instead, and only if one exists.
1. **Pick ONE scene from `STORY_BANK.md`** (never two). It must not be a resume bullet. If another letter this run already used this scene as its lead, pick a different one.
2. **Pick the why-them content:** 2–3 concrete things Aaron would be excited to work on
   there, in their vocabulary, plus the spine sentence connection.
3. Structure (3–4 short paragraphs, first person):
   - **The opener does real work** (biggest-impression line). Two valid patterns:
     (a) *their-problem-first*: a specific thing they launched/struggle with and why it
     is the kind of problem Aaron likes; (b) *scene-first*: one concrete personal
     moment. Never "I am writing to express my interest".
   - The scene + what it taught him + the bridge to their problem.
   - Why-them: the 2–3 concrete things, phrased as what he would own or learn.
   - A plain close. No "I would be thrilled". If format allows, one live artifact link
     (GitHub / Fabrik showcase) as proof beats adjectives.
4. **Name the elephant** if the reader will have a question mark (why leave the current
   role, controls-to-SWE transition, new-grad scale). Answer it plainly in ONE sentence,
   phrased as what he'd learn, never a list of disqualifiers. Use only canonical reasons
   from `ANSWER_LOG.md`; if none exists yet, ask Aaron once, then persist it (chat is not
   memory).
5. **Length:** founder-facing (startup, founder reads apps) 100–200 words;
   recruiter/corporate ATS 170–220 words, hard cap 250; small form field 80–150; tiny
   field 1–3 sentences. **Founder emails:** the note is the email body, never a PDF.

## 4. Hard Draft Rules
- **Write with contractions.** "I haven't", "that's", "I'd". Zero-contraction prose is the
  loudest single LLM tell. A letter with fewer than two contractions fails on sight.
- **Never summarize the resume.** At most ONE number, only if the scene needs it; two is
  the absolute cap. The 1,800-tests / 87%-gate / 30,000-mismatch cluster NEVER appears in
  a letter. Pick the one number that means the most to this specific reader.
- **No shared scaffolding across letters.** No formula sentence ("I want to be direct
  about the gap") may appear twice, and two letters to the SAME company must differ in
  skeleton, opener pattern, and scene. Recruiters at one company compare notes; the
  2026-11-28 Cloudflare pair matched and it was visible.
- **One company-specific hook from outside the JD:** something they published, shipped,
  or publicly struggled with. If nothing can be found, say so to Aaron rather than
  padding with JD paraphrase.
- **Vary paragraph length on purpose.** A perfectly balanced 3-paragraph letter with
  parallel grammar is a machine tell. Real letters are lopsided.
- **Reveal the person:** one moment that shows how he thinks. The letter's job is the
  "about me" the resume cannot carry.
- **Ban list** (see `VOICE_GUIDE.md`): zero em-dashes; no "not X, it is Y" aphorisms; no
  "What drives me is...", "That same instinct...", "I am passionate about...",
  "thrilled to", "resonates with", "spearheaded", "mission-critical". No sentence Aaron
  would not say out loud.
- **Fact gate:** every company, title, metric, hardware name traceable to
  `Master_CV.yaml` or `STORY_BANK.md`. Only details an AI could not fabricate still
  carry signal (see RESEARCH_EVIDENCE §4). Portable product names only. New personal
  detail → ask Aaron → on sign-off add to `STORY_BANK.md`.

## 5. Self-Review Gate (fail = rewrite before showing Aaron)
1. **Skim test:** read only the first sentence of each paragraph. If that does not make
   the case in a 30-second skim, rewrite.
2. **Contraction scan:** at least 2-3 contractions present; zero-contraction letters
   fail on sight.
3. **Slop-structure scan:** no "First... Second..." enumeration, no identical gap
   formula as any other letter this run, no paragraph ending in a stat cluster.
4. **Same-company check:** if this company already received a letter, read both side by
   side; if skeletons or scenes match, rewrite one.
5. **Every sentence adds something new** to who Aaron is; cut any that restates the last.
6. Read it aloud in Aaron's voice; essay-prompt cadence gets rewritten.
7. Ban-list scan clean; zero em-dashes; ONE number (two at the cap).
8. Exactly one scene, specific (a place, a person, a time, a thing that broke or almost did).
9. Does the why-them paragraph name THEIR work in their words, with one hook from
   outside the JD?
10. Any reader question mark answered in one confident sentence, not a disclaimer list?
11. Word count inside the band.

## 6. Sign-Off & Persistence (Same Turn)
1. Show Aaron the final text; never auto-fill a letter into a live form unseen.
2. On sign-off: file the approved letter under `~/Github/apply-private/apply/ANSWER_LOG.md` (or the
   `APPLICATION_LOG.md` entry for that application).
3. Fold new facts into `STORY_BANK.md`, new voice rules into `VOICE_GUIDE.md`.

## Calibration
See [EXAMPLES.md](EXAMPLES.md): an AI-slop letter next to the same letter done right, a
short-field variant, and the 2026-11-28 "grounded but obviously templated" Cloudflare
pair (the failure mode where every fact is real and the letter still reads generated).
