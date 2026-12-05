#!/usr/bin/env python3
"""Rank the scraped job pool for Aaron Guo's strategy (improvement-loop D).

Replaces the ad-hoc queries from the 2026-11-26 overnight run. Every session should
run this (venv/bin/python scripts/rank_candidates.py) instead of re-deriving filters.

FIT-FIRST (Aaron directive 2026-11-27): sort by domain fit tier FIRST, scraper score
second. Evidence: the batch audit graded every domain-fit role A- and every
generic-SWE stretch B or worse. Callback probability follows fit, not brand.

Rules encoded from APPLICANT_PROFILE.md + job-apply SKILL.md + OVERNIGHT lessons:
  - exclude applied companies, xAI/SpaceX (leaving), Fluidstack (3/3 rate limit)
  - no Senior/Staff/Principal/Lead/Manager/Technician titles
  - Tier A (demolish-it): datacenter controls/BMS/EPMS/DCIM, OT/SCADA/Ignition,
    manufacturing/test-infra/MES software, fleet/commissioning telemetry,
    power/energy systems software. Comp bar flexes for these.
  - Tier B (strong adjacent): semiconductor/fab software (Fab2-class — but Fab2
    itself is interviewed/do-not-apply), high-growth startups, other SWE-bridge.
  - Tier C (filler, cap ~2/day): generic SWE where his background is one-of-1000.
  - comp bar: Tier A min >= $140k base / $185k TC (flex, may be unknown);
    Tier C min >= $150k base or max >= $190k TC (no flex)
  - hidden YOE bar: parses "N+ years" from the JD description; drops >= 4 by default
  - output: tiered shortlist with ATS IDs, Tier A first, ready for live-check
  - usage: rank_candidates.py [max_yoe] [tier_filter e.g. A or AB]
"""
import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
JOBS = REPO / "job-scraping-app/data/jobs_agg.json"

APPLIED_COMPANIES = {
    "Fluidstack", "Lambda Labs", "Nebius", "CoreWeave", "Together AI", "Hadrian",
    "ClickHouse", "Gecko Robotics", "Palantir", "Anduril Industries", "Anduril",
    "Crusoe", "Periodic Labs", "Supabase", "Tenstorrent", "Modal", "E2B",
    "xAI", "SpaceX", "OpenAI", "Etched", "Ramp", "Varda Space", "Helion Energy",
    "MatX", "Redwood Materials", "SambaNova", "Baseten", "Fireworks AI",
    "Thinking Machines Lab", "Cerebras", "Neuralink", "Sierra", "Figure AI",
    "Replit", "Scale AI", "Retell AI", "Notion", "Vercel",
    "Zoox", "Skild AI", "Databricks",
    # Day-2-late submits that were missing from this list (found 2026-11-28:
    # their postings kept ranking as fresh candidates).
    "Oklo", "Relativity Space", "Snowflake",
    # Day-4 submits (2026-11-28): Cohere (2 roles), Vast.ai, Pure Storage/
    # Everpure (both board tokens), Agility Robotics.
    "Cohere", "Vast.ai", "Vast", "Pure Storage", "PureStorage", "Everpure",
    "Agility Robotics",
    # Token-budget pilot submit (2026-11-28 19:35).
    "Physical Intelligence",
    # Free-seat subagent submit (2026-11-28 ~19:40).
    "Reflex Robotics",
    # Paid-seat completion of the capped free-seat run (2026-11-28 ~20:00).
    "Astera Labs",
    # Fab2/Atomic Semi: Aaron already interviewed — never re-apply.
    "Fab2", "fab2", "Atomic Semi", "Atomic-Semi", "AtomicSemi",
}
SENIOR_PAT = re.compile(r"\b(senior|staff|principal|lead|manager|director|head of|architect|sme|technician|vice president|president)\b", re.I)
INTERN_PAT = re.compile(r"\b(intern(ship)?|co[- ]?op)\b", re.I)
SWE_PAT = re.compile(r"\b(software|product|production|platform|forward deployed|fde|infrastructure|full[- ]stack|backend|sre|automation engineer|tools|developer)\b", re.I)
BRIDGE_PAT = re.compile(r"\b(data ?cent|dcim|bms|epms|scada|ot |operational technology|facilit|telemetry|power|energy|industrial|controls|hardware|robot|fleet|manufactur)\b", re.I)
# Embedded/flight/vehicle domains = a DIFFERENT discipline from industrial OT controls.
# Day-1/2 lessons: Zoox BMS (battery), Waymo onboard C++, Relativity flight software,
# chassis/brake controls, GN&C all skipped as mismatch families. Never Tier A.
EMBEDDED_PAT = re.compile(
    r"\b(flight software|embedded|onboard|battery|autonomy|perception|kernel|firmware|"
    r"driver|chassis|brake|steering|vehicle|driving|motion|guidance|navigation)\b", re.I)
# Software-ish titles that include controls engineering (PLC/SCADA work IS software).
SW_CONTROLS_PAT = re.compile(
    r"\b(software|product|production|platform|forward deployed|fde|infrastructure|"
    r"full[- ]?stack|backend|sre|automation engineer|tools|developer|"
    r"controls? eng\w*|control systems|plc programmer)\b", re.I)
# Tier A: the "demolish it" domains — Aaron does this exact job today.
CORE_TITLE_PAT = re.compile(
    r"\b(data ?cent\w*|dcim|bms|epms|scada|ot\b|operational technology|plc|ignition|"
    r"modbus|relay|switchgear|controls? eng\w*|control systems|telemetry|commissioning|"
    r"facilit(?:y|ies)|instrumentation|industrial automation|manufactur\w*|factory|"
    r"mes\b|erp\b|industry 4\.0|iiot|historian|fleet)\b", re.I)
CORE_DESC_PAT = re.compile(
    r"\b(data ?cent\w*|dcim|bms\b|epms|scada|ot\b|operational technology|plc\b|"
    r"ignition|modbus|relay|switchgear|power (?:systems|distribution)|control systems|"
    r"telemetry|commissioning|facilit(?:y|ies)|instrumentation|industrial automation|"
    r"manufactur\w*|factory|mes\b|erp\b|industry 4\.0|iiot|historian|fleet management|"
    r"test infrastructure|hmi\b|opc[- ]?ua)\b", re.I)
# Semiconductor/fab software = Tier B (Aaron directive 2026-11-27): adjacent combo,
# not demolish-it. Checked BEFORE the generic core-desc hits so fab JDs (which say
# "manufacturing", "test infrastructure") don't sneak into Tier A.
SEMI_PAT = re.compile(
    r"\b(semiconductor|\bfab\b|fab2|wafer|litho\w*|chip[- ]?making|chip manufacturing|"
    r"\beda\b|atomic semi)\b", re.I)
MIN_SCORE = 250
MAX_YOE = int(sys.argv[1]) if len(sys.argv) > 1 else 3
TIER_FILTER = sys.argv[2].upper() if len(sys.argv) > 2 else ""


def fit_tier(title: str, desc: str) -> str:
    """A = demolish-it domain fit, B = strong adjacent bridge, C = generic filler."""
    if EMBEDDED_PAT.search(title):
        return "C"
    if SW_CONTROLS_PAT.search(title):
        # Semiconductor/fab software is Tier B by definition (Aaron 2026-11-27),
        # even when the title also says manufacturing/test/controls.
        if SEMI_PAT.search(title) or SEMI_PAT.search(desc):
            return "B"
        if CORE_TITLE_PAT.search(title):
            return "A"
        core_hits = set(m.group(0).lower() for m in CORE_DESC_PAT.finditer(desc))
        if len(core_hits) >= 2:
            return "A"
        if BRIDGE_PAT.search(title) or BRIDGE_PAT.search(desc):
            return "B"
        return "C"
    # Non-software core-domain title (Field/Electrical/Manufacturing Engineer):
    # genuinely his domain but a field/hardware seat — Tier B per the profile's
    # "deprioritize pure field/hardware when software roles exist" rule.
    if CORE_TITLE_PAT.search(title) or CORE_DESC_PAT.search(desc):
        return "B"
    return "C"


def main() -> None:
    with JOBS.open() as f:
        jobs = json.load(f)["jobs"]
    cands = []
    for j in jobs:
        if j.get("is_applied"):
            continue
        comp = (j.get("company") or "").strip()
        if comp in APPLIED_COMPANIES:
            continue
        title = j.get("title") or ""
        if SENIOR_PAT.search(title):
            continue
        if INTERN_PAT.search(title):
            continue
        score = j.get("score") or 0
        if score < MIN_SCORE:
            continue
        desc = j.get("description") or ""
        tier = fit_tier(title, desc)
        smin = j.get("salary_min") or 0
        smax = j.get("salary_max") or 0
        if tier == "A":
            # Comp bar flexes for demolish-it roles; unknown comp allowed but flagged.
            comp_ok = (smin and smin >= 140_000) or (smax and smax >= 185_000) or not (smin or smax)
        else:
            comp_ok = (smin and smin >= 150_000) or (smax and smax >= 190_000)
        if not comp_ok:
            continue
        yoe_nums = [int(y) for y in re.findall(r"\b(\d)\+?\s*years?\b", desc, re.I)]
        max_yoe = max(yoe_nums, default=0)
        if max_yoe > MAX_YOE:
            continue
        cands.append((tier, score, comp, title, j.get("salary_display") or "", (j.get("location") or "")[:32], j.get("id"), max_yoe))
    cands.sort(key=lambda c: ({"A": 0, "B": 1, "C": 2}[c[0]], -c[1]))

    rows = [c for c in cands if not TIER_FILTER or c[0] in TIER_FILTER]
    print(f"{'tier':<4} {'score':>6} {'yoe':>3} {'company':<22} {'title':<58} {'salary':<15} id")
    for tier, score, comp, title, sal, loc, jid, yoe in rows[: int(os.environ.get("RANK_LIMIT", "40"))]:
        print(f"{tier:<4} {score:>6.0f} {yoe:>3} {comp[:22]:<22} {title[:58]:<58} {sal[:15]:<15} {jid}")
    n_a = sum(1 for c in rows if c[0] == "A")
    n_b = sum(1 for c in rows if c[0] == "B")
    n_c = sum(1 for c in rows if c[0] == "C")
    print(f"\ntotal: {len(rows)} (tier A: {n_a}, B: {n_b}, C: {n_c}) | "
          f"score>={MIN_SCORE}, yoe<={MAX_YOE}{', filter=' + TIER_FILTER if TIER_FILTER else ''}")
    print("POLICY (APPLICANT_PROFILE.md): apply Tier A first (comp flex OK). Tier C is")
    print("filler only — max ~2/day and never ahead of an A/B role. Live-check each")
    print("posting (Ashby isListed / Greenhouse boards-api) before tailoring.")


if __name__ == "__main__":
    main()
