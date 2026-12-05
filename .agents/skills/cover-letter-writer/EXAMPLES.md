# Cover Letter Calibration — Slop vs. Aaron

Read both versions of the same Palantir letter before drafting anything. The bad one is
what a default LLM produces; the good one is what this skill must produce.

## ❌ AI Slop (fails every rule)

> Dear Palantir team,
>
> I am writing to express my passionate interest in the Forward Deployed Software
> Engineer role. The hardest part of software is rarely the code — it is the last mile:
> understanding workflows and stakeholders. What drives me as an engineer is building
> impactful solutions that leverage cutting-edge technology. At xAI, I spearheaded a
> mission-critical telemetry platform that identified 30,000+ misconfigurations,
> demonstrating my proven ability to deliver results in fast-paced environments. Palantir's
> mission of solving the world's hardest problems deeply resonates with my own values of
> excellence and innovation. I would be thrilled to bring my unique blend of technical
> prowess and passion to your team and contribute to your continued success.

Fails: em-dash, thesis opener, "What drives me", "spearheaded", "mission-critical",
"proven ability", "resonates", "thrilled", resume-metric dump, zero scenes, zero things
about Palantir, no person visible anywhere.

## ✅ Same Letter, Done Right (Aaron-approved, submitted 2026-11-26)

> Dear Palantir team,
>
> I did not start my career planning to work on industrial infrastructure. I started as a
> computer science student who liked building things, and I took a controls internship at
> xAI because it was the closest thing to working on real systems with real consequences.
> The first time I stood at a de-energized switchboard with an electrician, trying to
> reconcile a vendor register map against the physical breaker in front of me, I realized
> how much of engineering happens outside the editor. That project became the telemetry
> platform our sites use today, and it changed how I think about software: the interface,
> the protocol, and the safety boundary all have to be correct, or the person in the field
> cannot trust it.
>
> What keeps me in this work is the people. At xAI I have mentored interns, reviewed
> integrations against SCADA codes, and sat with operators during incidents. I have seen
> how quickly a bad assumption in code becomes a bad night for someone else. That is why I
> care about read-only allowlists, durable leases, and tests that try to break the system
> before a live site does. It is also why I try to learn unfamiliar stacks down to the
> wire level instead of stopping at the framework.
>
> Palantir's forward deployed work is the closest version of that job I have found at a
> larger scale. I want to embed with the people using the software, learn their workflows,
> and ship the thing that actually solves their problem. I would like to talk about where
> I can help.
>
> Sincerely,
> Aaron Guo

Why it works: opens with an origin story (S1) not a thesis; one concrete scene (S2,
de-energized switchboard); reveals how he thinks (bad assumption → bad night for someone
else); the close names their actual work model (forward deployed) and stays plain.

## Short-Field Variant (80–150 words, small textarea)

> I build software for infrastructure I have stood next to while it was being wired. At
> xAI that meant a relay and breaker telemetry platform: contractors terminating RS-485
> runs, me decoding Modbus registers at de-energized gear until the dashboard matched
> reality, and read-only allowlists so a bug can never trip a breaker. Teams used it to
> fix about 30,000 mismatched settings and catch live trips before operators did. I want
> to keep doing that kind of work, closer to the people using it, which is what drew me
> to this role.

One scene (S5), one number, no close-formality because the field is tiny.

## ⚠️ New Failure Mode (2026-11-28): Grounded but Obviously Templated

The Cloudflare DCSC letter submitted 2026-11-28 passed the old ban list and still failed
the human-read test. A second Cloudflare letter went out the same afternoon with the
same skeleton, so a recruiter comparing notes sees one template twice. Excerpt:

> The DCSC posting describes a problem I have already solved once, on a different fleet:
> a manual, portal-by-portal operating model where the data exists but nobody can see it
> without pulling it by hand. At xAI I built the automation layer over thousands of
> protective relays and breakers... 1,800-plus automated tests and an 87 percent
> critical-path coverage gate... I want to be direct about the gap. I have not owned SOC 2...

Tells, even though every fact is real: zero contractions; "I want to be direct about the
gap" reused in five letters that day; every paragraph ends in a stat cluster (1,800+ /
87% / 30,000 in one letter); perfectly balanced paragraphs; nothing from outside the JD.

## ✅ Same Letter, Rewritten Under the 2026-11-28 Rules

> Dear Cloudflare team,
>
> Most of this year I automated a portal that didn't want to be automated: a vendor
> gateway with no usable API, where the only way to know our changes had landed was a
> headless Playwright loop that clicked through the views and flagged whichever one
> failed to render. Slow, unglamorous, and it held up in production because it checked
> itself on every run. That's the DCSC job as I read it, with internal portals and real
> auditors instead of one stubborn vendor.
>
> The part that got me is that at Cloudflare the evidence isn't just for auditors, it's
> part of what you sell. Customers buy your compliance posture along with the bandwidth.
> My data layer was built the same way out of necessity: ledgered, idempotent, bounded
> writes, every change timestamped and reconstructable. When we swept live device
> settings against design baselines, it turned up about 30,000 mismatches nobody had
> caught by hand.
>
> I haven't owned a SOC 2 cycle. I've built the kind of systems those cycles audit, and
> I'd learn the frameworks the way I learned relay testing, from the gear out.
>
> Sincerely,
> Aaron Guo

Why it passes now: contractions throughout; ONE number; gap in one confident sentence
phrased as learning; a hook from outside the JD (compliance as part of the product,
true of Cloudflare's public posture); uneven paragraphs; 185 words; skeleton shared
with no other letter that day.
