# Application Answer Calibration — Slop vs. Aaron

Prompt: *"What has been your favorite project or proudest accomplishment? Why?"*

## ❌ AI Slop (fails every rule)

> I am proud of many accomplishments, but my favorite project was a cutting-edge
> telemetry platform at xAI. This mission-critical system leveraged state-of-the-art
> technologies to deliver game-changing insights across the organization. Not only did it
> showcase my technical prowess in full-stack development, but it also demonstrated my
> exceptional leadership and my unwavering passion for innovation. What made this
> project truly special was not just the technology — it was the people and the impact.
> I would be thrilled to bring this same passion and drive to your team.

Fails: does not answer "why", zero specifics, em-dash, "mission-critical", "leveraged",
"game-changing", "unwavering passion", "prowess", "thrilled", ends by pitching the
recruiter instead of answering the question.

## ✅ Aaron Version (submitted, approved 2026-11-26)

> My proudest accomplishment is the relay and breaker telemetry platform I built at
> xAI. When I started, there was no tooling for it. Electricians were reading settings
> off SEL relays by hand, and our team had no shared view of what was actually
> configured across the site. I scoped the hardware, worked with contractors to
> terminate RS-485 runs to main switchboards, and wrote the polling and decoding layer
> that turned those registers into a live topology, alerting, and audit system.
>
> The part I am proudest of is not the dashboard. It is that we used the data to find
> roughly 30,000 mismatched settings across our first two campus sites, including time
> delays and pickups set 5 to 7 times above design, and we caught live breaker trips
> before operators noticed them. The system is now a source of truth for our controls
> and electrical teams. I liked the work because every layer mattered: the physical
> wiring, the protocol edge cases, the database model, and the UI an operator uses at
> 2 a.m. during an incident.

Why it works: answers in the first sentence; one project; the scene includes who had
the problem before (electricians reading relays by hand); the "why" is the last sentence
and it is personal (every layer mattered, the 2 a.m. operator), not a leadership claim.

## Behavioral Variant — "Tell us how you handle making a mistake."

❌ *"I believe mistakes are valuable learning opportunities that fuel growth."*

✅ *"The honest version: at xAI a bad assumption in code becomes a bad night for an
operator. So I front-load the assumption-breaking instead: read-only allowlists so a bug
cannot trip a breaker, durable poll leases so a stuck job cannot flood a gateway, and
tests that try to break the system before a live site does. When I still get something
wrong, the first thing I check is what the field was seeing at the time."*

One grounded mechanism (S7), plain about imperfection, zero value-statement filler.

## Why-Company Variant — "Why do you want to work here?"

❌ *"Your company's mission of solving the world's hardest problems deeply resonates
with my passion for innovation, and your culture of excellence makes this an incredible
opportunity."* (fails the swap test: works for any company on earth)

✅ *"Your posting says customers' workflows never match the documentation, and your
engineers sit with them until the software fits how the work actually happens. That is
the job I already do: at xAI I sat with electricians and operators, decoded vendor
register maps that did not match live gear, and shipped the platform those teams now run
audits on. I want it at your scale, with harder customers."*

Passes the swap test: it names *their* operating model, one scene (S5), one plain close.
