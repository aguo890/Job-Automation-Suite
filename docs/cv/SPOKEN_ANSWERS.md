# Spoken answers (interview / similar questions)

> Human-owned talk tracks. Chat is not memory — if Aaron signs off on a spoken answer, it lives here.
> **Not** Master CV bullets. Master stays dense + portable; this file is what you *say*.
>
> Deeper locked deck notes (mismatch tables, SER night clock, do-not-invent lists):
> `~/xAI_Internship/internship-presentation/SPEAKER_NOTES.md`
>
> **Last updated:** 2026-09-05

## How to use

1. Match the **trigger**. Use the **canonical text** (or a tight cut of it). Do not rewrite into a wordy essay.
2. Do **not** paste this paragraph onto Master or a tailored PDF. Resume stays one-idea bullets + portable names.
3. Exact snapshot counts for writing live in [XAI_CAPABILITY_INVENTORY.md](XAI_CAPABILITY_INVENTORY.md) §3.10–3.11. Spoken rounding is allowed **orally** when this file says so.
4. Never add IPs, SSH hosts, vault paths, or live fleet cadence.

---

## S1 — SpaceXAI internship: what I built (canonical)

**Triggers:** “Tell me about your internship.” “What did you build at xAI / SpaceXAI?” “Walk me through a project you’re proud of.” “What’s the impact?”

**Canonical (Aaron, 2026-09-05 — do not silently rewrite):**

> During my xAI internship I built the Breaker Dashboard: a read-only tool that audits protective-relay and breaker settings across a datacenter fleet. Checking ~2,250 relays and ~650 switchboards by hand took days; my tool polls all of them in a ~35-second parallel sweep and flags anything that disagrees with the engineering design. It runs as one container stack per site, so a new site is just data. The part I'm proudest of: it surfaced about 20,000 live-vs-design mismatches, including a main breaker set at ~50 kA against a 7.5 kA design, which went to Electrical for review. And when the lead asked at 4 PM for a fleet event log before an outage, it was in production by 1 AM — a real trip showed up in it the next day. I also built an AI integration for Ignition that generates HMI screens from scratch in minutes instead of days, working against a local sandbox so nothing ever touches production.

**Resume employer name** is **xAI** (updated from SpaceXAI 2026-11-24). “xAI internship” is fine **spoken**. Keep the intern role distinct from the full-time Software Automation Controls Engineer role.

### Fact check (do not “correct” Aaron mid-answer)

| Spoken | Inventory / speaker-notes lock | Writing (Master / tailored) |
|--------|--------------------------------|-----------------------------|
| Breaker Dashboard | Private product name | Portable unless the JD is OT/controls and Aaron wants the name |
| ~2,250 relays + ~650 switchboards, days by hand | Locked scale: ~2,250 SEL + ~650 LV MSBs; hand-check ~2 days | OK to use these round numbers |
| ~35 s parallel sweep | Measured **SEL capture wave** (~2,252 targets / ~35 s). **Not** the Modbus trip-unit job | Never claim 35 s for the whole LV fleet |
| One container stack per site | Same Docker stack; site = data | OK |
| ~20,000 live-vs-design mismatches | **Spoken magnitude Aaron chose.** 2026-08-07 essentials snapshot is smaller (~928 live-vs-design rows; ~3.8k EE-review total; mid-July ~10.4k vs-design). | Do **not** put 20,000 on Master until there is a measured source |
| Main breaker ~50 kA vs 7.5 kA design | Locked: Isd ~50k A vs ~7.5k; Ii ~75k A vs ~15k; Electrical | Prefer “~50 kA vs ~7.5 kA design” as Aaron said |
| 4 PM ask → 1 AM in prod → trip next day | Locked SER night | OK |
| Ignition AI HMI, minutes vs days, local sandbox, never prod | ignition-agent is **sandbox/handoff, not prod HMI** | Never claim production plant HMI |

**If challenged on 35 s vs hand-check:** those are scale vs measurement, not one timer. QuickSet full-download is ~5 min/relay (~8 days for SEL alone).

**If challenged on 20,000:** keep Aaron’s oral wording; for a written metric use inventory §3.11 and the dated snapshot, not this round number.
