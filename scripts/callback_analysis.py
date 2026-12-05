#!/usr/bin/env python3
"""Callback-rate feedback loop for the job-application suite.

The apply skill says: "Every ~10 responses: compute callback rate per angle and
promote winners in the angle matrix." Nobody does it by hand. This script does.

Inputs (read-only, never modified):
  ~/Github/apply-private/apply/APPLICATION_LOG.md    submissions, statuses, notes
  ~/Github/apply-private/apply/RESPONSE_TRACKER.md   outcomes + angle actually used
  ~/Github/apply-private/apply/APPLICANT_PROFILE.md  Tier A/B/C policy (presence check)
  job-scraping-app/data/jobs_agg.json                score / salary context
  job-scraping-app/data/tracking.json                applied overlay (sanity check)
  job-scraping-app/config/filtering.yaml             current titles.high_priority

Output (exactly one file):
  CALLBACK_ANALYSIS.md  (default ~/Github/apply-private/apply/CALLBACK_ANALYSIS.md)

Design rules
------------
- Never crash on a weird markdown row: skip it, count it, report it as a warning.
- Closed / parked / up-leveled rows are NOT applications and are excluded.
- Auto-acknowledgements are NOT responses. Only a human reply counts.
- "Response"  = any human reply (interview invite OR rejection).
  "Interview" = positive signal only; that ratio is the callback rate.
- Duplicate rows for the same company+role (parked -> submitted, recruiter
  follow-up) are merged so one application is counted once.
- Recommendations are printed, never applied. This script does not touch
  filtering.yaml, APPLICATION_LOG.md, or RESPONSE_TRACKER.md.

Usage
-----
    python scripts/callback_analysis.py
    python scripts/callback_analysis.py --out /tmp/CALLBACK_ANALYSIS.md
    python scripts/callback_analysis.py --today 2026-12-05
    python scripts/callback_analysis.py --apply-dir ~/Github/apply-private/apply

Exit codes: 0 = report written, 1 = no applications parsed (nothing useful to say).
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_APPLY_DIR = Path.home() / "Github" / "apply-private" / "apply"
LOG_NAME = "APPLICATION_LOG.md"
TRACKER_NAME = "RESPONSE_TRACKER.md"
PROFILE_NAME = "APPLICANT_PROFILE.md"

# First application in the log; rows before this are not this job search.
MIN_DATE = date(2026, 11, 24)
# Applications younger than this are still inside a normal human-reply window.
RESPONSE_WINDOW_DAYS = 14
# Minimum n before an angle is called a winner or a loser.
DEFAULT_MIN_N = 3

ANGLE_ORDER = [
    "datacenter-controls",
    "manufacturing-test",
    "fde",
    "ai-agent-platform",
    "infra-platform",
    "security",
    "fullstack-product",
    "other",
]

# Tie-break order for recommendations: the APPLICANT_PROFILE already ranks
# Tier A domain work above generic product/filler, so use that as the priority
# when two angles hold the same number of interviews.
ANGLE_PRIORITY = [
    "datacenter-controls",
    "manufacturing-test",
    "ai-agent-platform",
    "infra-platform",
    "fde",
    "security",
    "fullstack-product",
    "other",
]
ANGLE_RANK = {name: i for i, name in enumerate(ANGLE_PRIORITY)}

ANGLE_DESCRIPTIONS = {
    "datacenter-controls": "data-center / DCIM / BMS / EPMS, plant & I&C controls, "
    "SCADA / PLC / Modbus, power, commissioning",
    "manufacturing-test": "manufacturing, production test, validation, diagnostics, "
    "hardware+software integration",
    "fde": "forward-deployed, solutions, applied-AI customer-facing, deployment",
    "ai-agent-platform": "AI platform, agents/AgentOps, evals, inference product, LLM tooling",
    "infra-platform": "infrastructure / platform / production engineering, fleet, "
    "cluster, SRE",
    "security": "product or infrastructure security, IAM, zero-trust",
    "fullstack-product": "full-stack, front-end, product engineer, DB/API product, "
    "generic SaaS",
    "other": "no rule matched (founding-engineer / generalist seed roles)",
}

TIER_ORDER = ["A", "B", "C"]

TIER_DESCRIPTIONS = {
    "A": "demolish-it domain: datacenter/controls, manufacturing/test-infra, "
    "fleet/energy for physical systems",
    "B": "strong adjacent: FDE, AI/infra platform with a mapping angle, "
    "semiconductor/fab, hardware-adjacent product",
    "C": "generic SWE filler: product SaaS, fintech, CDN, DB product, "
    "product security",
}

# Baseline tier implied by the resume angle; A can be promoted by domain words,
# B can be promoted from C by a hardware/physical domain signal.
TIER_BY_ANGLE = {
    "datacenter-controls": "A",
    "manufacturing-test": "A",
    "fde": "B",
    "ai-agent-platform": "B",
    "infra-platform": "B",
    "security": "C",
    "fullstack-product": "C",
    "other": "C",
}

# ---------------------------------------------------------------------------
# Angle rules (ordered; first match on the ROLE TITLE wins).
# Notes are consulted only when the title is generic, and only for
# high-precision phrases. The tracker's human "Angle used" label beats both.
# ---------------------------------------------------------------------------
ANGLE_RULES = [
    ("security", re.compile(
        r"\bsecurity\b|\biam\b|identity\s*(?:&|and)\s*access|\bzero[- ]trust\b", re.I)),
    ("datacenter-controls", re.compile(
        r"data ?cent\w*|\bdcsc\b|\bdcim\b|\bbms\b|\bepms\b|controls?\s+engineer|"
        r"control systems|plant control|instrumentation|\bi&c\b|switchgear|scada|"
        r"\bplc\b|critical facilit|facility telemetry|commissioning|"
        r"power systems|energy[- ]infrastructure|operational technology", re.I)),
    ("manufacturing-test", re.compile(
        r"manufactur\w*|production test|test (?:engineer|software|infrastructure|"
        r"development|automation|plan)|validation engineer|system validation|"
        r"diagnostics|integration engineer|systems integration", re.I)),
    ("fde", re.compile(
        r"forward deployed|\bfde\b|solutions? engineer|customer facing|"
        r"applied ai engineer|deployment engineer|application engineer", re.I)),
    ("ai-agent-platform", re.compile(
        r"ai platform|agentops|\bagentic\b|\bagents?\b|agent platform|inference product|"
        r"eval(?:uation)? platform|\bllm\b|ai product engineer|"
        r"\bai engineer\b", re.I)),
    ("infra-platform", re.compile(
        r"infrastructure|platform engineer|cluster deployment|fleet software|"
        r"gpu infrastructure|production engineering|cloud platform|site reliability|"
        r"\bsre\b|supercomputing|\bfleet\b", re.I)),
    ("fullstack-product", re.compile(
        r"full[- ]?stack|front[- ]?end|product engineer|enterprise|\bcdn\b|postgres|"
        r"\bbci\b|software and ai", re.I)),
]

NOTES_ANGLE_RULES = [
    ("datacenter-controls", re.compile(
        r"data ?cent\w*|\bdcim\b|\bbms\b|\bepms\b|plant control|instrumentation|"
        r"commissioning|switchgear|scada|\bplc\b|energy[- ]infrastructure", re.I)),
    ("manufacturing-test", re.compile(
        r"manufactur\w*|production test|test infrastructure|validation engineer|"
        r"robot diagnostics|lab[- ]as[- ]a[- ]fab|lab automation|systems integration",
        re.I)),
    ("security", re.compile(
        r"zero[- ]trust|\biam\b|identity\s*(?:&|and)\s*access|authn|authz|access control",
        re.I)),
    ("ai-agent-platform", re.compile(
        r"agentic|\bmcp\b|agent platform|eval harness|ai platform", re.I)),
    ("infra-platform", re.compile(
        r"gpu[- ]fleet|fleet software|cluster deployment|infrastructure automation|"
        r"firmware rollout", re.I)),
    ("fullstack-product", re.compile(
        r"full[- ]?stack|front[- ]?end|operator ui|design system|product engineering",
        re.I)),
]

# Tracker "Angle used" -> category. Explicit human labels beat keyword guesses.
TRACKER_ANGLE_MAP = {
    "datacenter controls": "datacenter-controls",
    "product/fde": "fde",
    "fde": "fde",
    "early-career fde": "fde",
    "deployment/integration": "fde",
    "full-stack + ai": "fullstack-product",
    "product/0→1": "fullstack-product",
    "product/0->1": "fullstack-product",
    "full-stack/db ui": "fullstack-product",
    "product/api layer": "fullstack-product",
    "operator ui / design system / telemetry": "fullstack-product",
    "controls/robotics": "datacenter-controls",
    "epms controls": "datacenter-controls",
    "i&c / commissioning (epms-family)": "datacenter-controls",
    "mfg/fail-obvious": "manufacturing-test",
    "lab automation": "manufacturing-test",
    "perf/regression automation": "manufacturing-test",
    "infra automation": "infra-platform",
    "fleet telemetry": "infra-platform",
    "production/reliability": "infra-platform",
    "production/infra": "infra-platform",
    "gpu-fleet health automation (cerebras-class mapping)": "infra-platform",
    "infra/security": "security",
    "iam-for-agents (zero-trust rbac)": "security",
    "ai platform/agents": "ai-agent-platform",
    "evals/verification": "ai-agent-platform",
    "product/ai": "ai-agent-platform",
}

INTERVIEW_NOTE_PATTERNS = [
    re.compile(r"interview\s+(?:was\s+)?(?:invited|confirmed|completed?|scheduled|"
               r"scheduling)", re.I),
    re.compile(r"interview\s+scheduling\s+requested", re.I),
    re.compile(r"first[-\s]round\s+interview", re.I),
    re.compile(r"recruiter\s+(?:screen|call)[^.\n]{0,60}"
               r"(?:confirmed|scheduled|rescheduled|requested)", re.I),
]

REJECTION_NOTE_PATTERNS = [
    re.compile(r"\brejected\b", re.I),
    re.compile(r"\brejection\b", re.I),
    re.compile(r"not\s+moving\s+forward", re.I),
]

# Physical-world wording. Split in two so generic words ("test", "integration",
# "controls") only count when they appear in the ROLE TITLE, not in a note that
# happens to mention "integration angle" or "access control".
PHYSICAL_SPECIFIC_PAT = re.compile(
    r"manufactur\w*|data ?cent\w*|\bdcim\b|\bbms\b|\bepms\b|\brobot\w*|\bhardware\b|"
    r"\bdiagnostic\w*|\bbci\b|\bphysical\b|instrumentation|\bepc\b|"
    r"capital projects?|\bplc\b|\bscada\b|switchgear|\bfab\b|"
    r"\bcommissioning\b|energy[- ]infrastructure", re.I)
PHYSICAL_GENERIC_PAT = re.compile(
    r"\btest(?:ing|s)?\b|\bintegration\b|\bcontrols?\b|\bfleet\b|\bpower\b|"
    r"\bserver\w*\b", re.I)

# YC / high-growth startup lane: the profile puts these in Tier B
# ("high-growth startups where breadth is the pitch"), so a generic-looking
# angle there is adjacent, not filler.
STARTUP_PAT = re.compile(r"workatastartup|\bwaas\b|seed[-\s]lane", re.I)

# Company hints for the A tier: employers whose product IS the Tier A domain,
# where the title alone under-describes the role. Kept tiny and documented.
A_COMPANY_PAT = re.compile(
    r"hadrian|gecko robotics|anduril|cloudflare|oklo|pure storage|astranis|"
    r"agility robotics|fluidstack|lambda|openai", re.I)

# Keywords we would ADD to titles.high_priority if the data supports the angle.
PROMOTION_KEYWORDS = {
    "datacenter-controls": [
        "Data Center Tooling", "DCIM", "BMS", "EPMS", "Plant Control",
        "Facilities Telemetry", "Critical Facilities", "Commissioning",
        "Switchgear",
    ],
    "manufacturing-test": [
        "Test Engineer", "Validation Engineer", "Production Test",
        "Test Infrastructure", "Diagnostics", "Integration Engineer",
    ],
    "fde": ["Solutions Engineer", "Applied AI Engineer", "Deployment Engineer"],
    "ai-agent-platform": ["AI Platform", "AgentOps", "Evals"],
    "infra-platform": ["Fleet Software", "Cluster Deployment"],
    "security": ["Security Engineer", "IAM"],
    "fullstack-product": ["Product Engineer"],
    "other": [],
}

# Which existing high_priority entries already cover an angle. Shown so the
# report never implies a family is unboosted when it is not.
EXISTING_COVERAGE = {
    "datacenter-controls": [
        "Data Center Automation", "Automation", "Automation Engineer",
        "Controls", "Controls Engineer", "Controls Engineering",
    ],
    "manufacturing-test": ["Manufacturing", "MES", "Industry 4.0", "IIoT", "Automation"],
    "fde": ["Forward Deployed"],
    "ai-agent-platform": ["AI Infrastructure"],
    "infra-platform": ["AI Infrastructure"],
    "security": [],
    "fullstack-product": [],
    "other": [],
}

# Qualitative read per angle. No counts live here on purpose: numbers are always
# computed; this is only the interpretation sentence.
ANGLE_READ = {
    "datacenter-controls": "The core Tier A thesis: roles where the resume's "
    "controls/telemetry work is the day job. Watch absolute count, not just rate.",
    "manufacturing-test": "Hardware-adjacent test/integration work keeps producing "
    "human replies. Promote as a secondary family, not a replacement for DC.",
    "fde": "Every FDE reply so far is a rejection, including on physical-AI roles. "
    "FDE framing is the weakest-performing pitch; keep it only where the JD is "
    "genuinely field-facing.",
    "ai-agent-platform": "Small n. Its only callback came from a low-confidence "
    "seed-lane row (AI for physical infrastructure), so no generic AI-platform "
    "keyword boost is justified yet.",
    "infra-platform": "GPU-fleet/platform roles where the resume reads as "
    "one-of-a-thousand; replies so far are rejections and most rows are still "
    "recent.",
    "security": "Tier C product-security roles: replies are fast and negative. The "
    "profile already says filler only.",
    "fullstack-product": "The one confident callback is Neuralink BCI, a hardware "
    "role wearing a product label. Do not read this as validation of generic "
    "SaaS/fintech product roles.",
    "other": "Too few rows to judge; founding-engineer seed roles used one "
    "generalist resume.",
}

# Angles whose only callback is domain-driven, not keyword-driven. Never turn
# these into generic title boosts (e.g. do not add "Product Engineer" because a
# BCI hardware role replied).
NO_KEYWORD_PROMOTE = {"fullstack-product", "other"}


# ---------------------------------------------------------------------------
# Small parsing helpers
# ---------------------------------------------------------------------------
def split_row(line: str) -> list[str]:
    """Split a pipe-delimited markdown row, honouring escaped pipes (\\|)."""
    s = line.strip()
    if not s.startswith("|"):
        return []
    s = s.replace("\\|", "\x00")
    parts = s.strip("|").split("|")
    return [p.replace("\x00", "|").strip() for p in parts]


def clean_cell(text: str) -> str:
    """Strip markdown emphasis/backticks without eating meaningful characters."""
    s = text.strip()
    s = s.strip("`").strip()
    s = re.sub(r"\*{1,}", "", s)
    return " ".join(s.split())


def normalize_company(company: str) -> str:
    c = clean_cell(company).lower()
    c = re.sub(r"\([^)]*\)", " ", c)          # "Pure Storage (Everpure)" -> "pure storage"
    c = c.replace("&", " and ")
    c = re.sub(r"\([^)]*\)", " ", c)
    c = re.sub(r"[^a-z0-9]+", " ", c)
    c = re.sub(r"\b(labs?|ai|industries|robotics|space|systems|inc|corp|company)\b", " ", c)
    c = " ".join(c.split())
    aliases = {
        "lambda": "lambda labs",
        "vast": "vast.ai",
        "vast ai": "vast.ai",
        "purestorage": "pure storage",
        "everpure": "pure storage",
    }
    return aliases.get(c, c)


STOP_TOKENS = {
    "a", "an", "the", "of", "and", "for", "with", "all", "levels", "level",
    "i", "ii", "iii", "new", "grad", "associate", "senior", "junior", "recruiter",
    "rename",
}


def role_tokens(role: str) -> set[str]:
    r = role.lower()
    r = re.sub(r"\([^)]*\)", " ", r)
    r = re.sub(r"[^a-z0-9]+", " ", r)
    return {t for t in r.split() if t not in STOP_TOKENS}


def role_sim(a: str, b: str) -> float:
    ta, tb = role_tokens(a), role_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def dedupe_key(app: "Application") -> tuple[str, str]:
    role = app.role.lower()
    role = re.sub(r"\((?:recruiter\s+rename|recruiter|rename)[^)]*\)", " ", role)
    role = re.sub(r"[^a-z0-9]+", " ", role)
    return normalize_company(app.company), " ".join(role.split())


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------
@dataclass
class Application:
    date: str
    company: str
    role: str
    req: str = ""
    pdf: str = ""
    status: str = ""
    notes: str = ""
    submitted: bool = False
    response: str = ""              # "", "interview", "rejection"
    evidence: list[str] = field(default_factory=list)
    latency_days: int | None = None
    angle: str = "other"
    angle_source: str = "keyword"   # "tracker" | "title" | "notes"
    confidence: str = "high"        # "high" | "medium" | "low"
    tier: str = "C"
    physical: bool = False
    score: float | None = None
    salary: str = ""
    merged: int = 1


@dataclass
class TrackerRow:
    submitted: str
    company: str
    role: str
    angle: str
    status: str
    first_response: str
    notes: str


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
def classify_status(raw: str) -> tuple[bool | None, str]:
    """Return (submitted?, response-kind). None = unrecognised status."""
    s = raw.lower()
    if "interview" in s or "🟢" in s:
        return True, "interview"
    if "reject" in s or "declin" in s:
        return True, "rejection"
    if "submitted" in s:
        return True, ""
    if "parked" in s or "closed" in s or "up-level" in s or "up-levell" in s:
        return False, ""
    return None, ""


def detect_note_response(notes: str) -> str:
    for pat in INTERVIEW_NOTE_PATTERNS:
        if pat.search(notes):
            return "interview"
    for pat in REJECTION_NOTE_PATTERNS:
        if pat.search(notes):
            return "rejection"
    return ""


def first_dated_signal(app: Application) -> int | None:
    """Approximate days-to-first-human-reply.

    Priority: an explicit "(4d)" annotation, then the earliest ISO date that
    appears in the notes after the submit date (interview notes are written as
    "2026-12-03 UPDATE: interview ...").
    """
    blob = f"{app.status} {app.notes}"
    m = re.search(r"\((\d+)\s*d\)", blob)
    if m:
        return int(m.group(1))
    try:
        submitted = date.fromisoformat(app.date)
    except ValueError:
        return None
    dates: list[int] = []
    for iso in re.findall(r"\b(20\d{2}-\d{2}-\d{2})\b", blob):
        try:
            delta = (date.fromisoformat(iso) - submitted).days
        except ValueError:
            continue
        if 1 <= delta <= 45:
            dates.append(delta)
    return min(dates) if dates else None


def parse_log(path: Path, warnings: list[str], excluded: Counter) -> list[Application]:
    apps: list[Application] = []
    if not path.exists():
        warnings.append(f"missing file: {path}")
        return apps
    lines = path.read_text(encoding="utf-8").splitlines()
    for lineno, line in enumerate(lines, 1):
        if not line.lstrip().startswith("|"):
            continue
        cells = split_row(line)
        if not cells:
            continue
        first = clean_cell(cells[0])
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", first):
            continue  # header, separator, or a non-application table
        try:
            dt = date.fromisoformat(first)
        except ValueError:
            warnings.append(f"{LOG_NAME} line {lineno}: bad date {first!r}; skipped")
            excluded["bad date"] += 1
            continue
        if dt < MIN_DATE:
            excluded["before tracking window"] += 1
            continue
        if len(cells) < 8:
            warnings.append(f"{LOG_NAME} line {lineno}: only {len(cells)} cells; skipped")
            excluded["truncated row"] += 1
            continue
        if len(cells) > 8:
            # An unescaped pipe in the notes column: fold the extras back in.
            cells = cells[:7] + [" | ".join(cells[7:])]
            warnings.append(f"{LOG_NAME} line {lineno}: unescaped pipe in notes; folded back in")
        company = clean_cell(cells[1])
        role = clean_cell(cells[2])
        req = clean_cell(cells[3])
        pdf = clean_cell(cells[5])
        status_raw = cells[6]
        notes = cells[7]
        if not company or not role:
            warnings.append(f"{LOG_NAME} line {lineno}: empty company/role; skipped")
            excluded["missing company/role"] += 1
            continue
        submitted, status_kind = classify_status(status_raw)
        if submitted is None:
            warnings.append(
                f"{LOG_NAME} line {lineno}: unknown status {clean_cell(status_raw)!r}; skipped"
            )
            excluded["unknown status"] += 1
            continue
        if not submitted:
            excluded["closed / parked / up-leveled"] += 1
            continue
        response = status_kind or detect_note_response(notes)
        app = Application(
            date=first, company=company, role=role, req=req, pdf=pdf,
            status=clean_cell(status_raw), notes=notes,
            submitted=True, response=response,
        )
        if response:
            app.evidence.append(f"APPLICATION_LOG: {response}")
        if response:
            app.latency_days = first_dated_signal(app)
        apps.append(app)
    return apps


def merge_duplicates(apps: list[Application], warnings: list[str]) -> list[Application]:
    groups: dict[tuple[str, str], list[Application]] = defaultdict(list)
    for app in apps:
        groups[dedupe_key(app)].append(app)

    merged: list[Application] = []
    for items in groups.values():
        if len(items) == 1:
            merged.append(items[0])
            continue
        # Prefer the row that was actually submitted (parked -> submitted).
        base = sorted(items, key=lambda a: (not a.submitted, a.date))[0]
        out = replace(base)
        out.date = min(a.date for a in items)
        out.merged = len(items)
        out.notes = " || ".join(dict.fromkeys(a.notes for a in items if a.notes))
        if any(a.response == "interview" for a in items):
            out.response = "interview"
        elif any(a.response == "rejection" for a in items):
            out.response = "rejection"
        else:
            out.response = ""
        out.evidence = list(dict.fromkeys(e for a in items for e in a.evidence))
        latencies = [a.latency_days for a in items if a.latency_days is not None]
        out.latency_days = min(latencies) if latencies else None
        signal_rows = [a for a in items if a.response]
        if signal_rows:
            out.status = signal_rows[0].status
            out.evidence = list(dict.fromkeys(
                e for a in items for e in a.evidence
            )) or out.evidence
        elif len(items) > 1:
            out.status = base.status
        # Recompute against the merged notes: a follow-up row often carries the
        # real reply date ("inbound email ... on 2026-11-29") while the original
        # row only carries a later reschedule note.
        if out.response:
            recomputed = first_dated_signal(out)
            if recomputed is not None:
                out.latency_days = recomputed
        merged.append(out)
        warnings.append(
            f"merged {len(items)} rows for {out.company} / {out.role} "
            f"(submitted={out.submitted}, response={out.response or 'none'})"
        )
    return merged


def parse_tracker(path: Path, warnings: list[str]) -> list[TrackerRow]:
    rows: list[TrackerRow] = []
    if not path.exists():
        warnings.append(f"optional file not found: {path}")
        return rows
    lines = path.read_text(encoding="utf-8").splitlines()
    in_table = False
    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            if in_table:
                break  # markdown tables are contiguous; stop at the first gap
            continue
        cells = split_row(line)
        if any("Angle used" in c for c in cells):
            in_table = True
            continue
        if not in_table:
            continue
        if len(cells) < 9:
            warnings.append(f"{TRACKER_NAME} line {lineno}: only {len(cells)} cells; skipped")
            continue
        submitted = clean_cell(cells[0])
        if re.fullmatch(r"-{3,}", submitted):
            continue  # header separator
        if not re.fullmatch(r"\d{2}-\d{2}|—|-", submitted):
            warnings.append(
                f"{TRACKER_NAME} line {lineno}: unexpected date {submitted!r}; skipped"
            )
            continue
        rows.append(TrackerRow(
            submitted=submitted,
            company=clean_cell(cells[1]),
            role=clean_cell(cells[2]),
            angle=clean_cell(cells[3]),
            status=cells[6],
            first_response=cells[7],
            notes=cells[8],
        ))
    return rows


def tracker_angle_to_category(label: str) -> str | None:
    key = " ".join(label.strip().lower().split())
    if key in TRACKER_ANGLE_MAP:
        return TRACKER_ANGLE_MAP[key]
    for known, cat in sorted(TRACKER_ANGLE_MAP.items(), key=lambda kv: -len(kv[0])):
        if known in key:
            return cat
    return None


def tracker_response(t: TrackerRow) -> str:
    blob = f"{t.status} {t.first_response}".lower()
    if "🔴" in blob or re.search(r"\breject", blob):
        return "rejection"
    if "🟢" in blob or re.search(r"\binterview\b", blob):
        return "interview"
    if re.search(r"recruiter\s+(?:outreach|reached|replied)", blob):
        return "interview"
    return ""


def match_tracker_row(apps: list[Application], t: TrackerRow) -> Application | None:
    company = normalize_company(t.company)
    cands = [a for a in apps if normalize_company(a.company) == company]
    if not cands:
        return None
    if len(cands) == 1:
        return cands[0]
    scored = sorted(((role_sim(a.role, t.role), a) for a in cands), key=lambda x: -x[0])
    return scored[0][1] if scored[0][0] >= 0.30 else None


def apply_tracker(
    apps: list[Application], rows: list[TrackerRow], warnings: list[str]
) -> None:
    for t in rows:
        app = match_tracker_row(apps, t)
        if app is None:
            warnings.append(
                f"tracker row not matched to a submitted app: {t.company} / {t.role}"
            )
            continue
        cat = tracker_angle_to_category(t.angle)
        if cat:
            app.angle = cat
            app.angle_source = "tracker"
        resp = tracker_response(t)
        if resp:
            # A rejection must not overwrite a later interview on the same row.
            if app.response != "interview":
                app.response = resp
            app.evidence.append(
                f"RESPONSE_TRACKER: {clean_cell(t.status)} / {clean_cell(t.first_response)}"
            )
            m = re.search(r"\((\d+)\s*d\)", t.first_response)
            if m:
                app.latency_days = int(m.group(1))


def classify_angle(role: str, notes: str) -> tuple[str, str]:
    """Title first; notes only when the title is generic (MTS, founding engineer)."""
    for category, pattern in ANGLE_RULES:
        if pattern.search(role):
            return category, "title"
    for category, pattern in NOTES_ANGLE_RULES:
        if pattern.search(notes):
            return category, "notes"
    return "other", "title"


def classify_tier(angle: str, role: str, company: str, seed_lane: bool) -> str:
    if A_COMPANY_PAT.search(company) or A_COMPANY_PAT.search(role):
        return "A"
    tier = TIER_BY_ANGLE.get(angle, "C")
    if tier == "C":
        if (PHYSICAL_SPECIFIC_PAT.search(f"{role} {company}")
                or PHYSICAL_GENERIC_PAT.search(role)
                or seed_lane):
            return "B"
    return tier


def is_physical(role: str, notes: str) -> bool:
    return bool(
        PHYSICAL_SPECIFIC_PAT.search(f"{role} {notes[:400]}")
        or PHYSICAL_GENERIC_PAT.search(role)
    )


# ---------------------------------------------------------------------------
# Job-pool / tracking enrichment (context only, never required)
# ---------------------------------------------------------------------------
def normalize_title(title: str) -> str:
    t = title.lower()
    t = re.sub(r"[^\w\s+#]", " ", t)
    return " ".join(t.split())


def title_sim(a: str, b: str) -> float:
    ta, tb = set(normalize_title(a).split()), set(normalize_title(b).split())
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def load_jobs(path: Path, warnings: list[str]) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        jobs = data.get("jobs") if isinstance(data, dict) else data
        return jobs if isinstance(jobs, list) else []
    except FileNotFoundError:
        warnings.append(f"job pool not found: {path} (score context disabled)")
    except (json.JSONDecodeError, OSError) as exc:
        warnings.append(f"job pool unreadable ({exc}); score context disabled")
    return []


def enrich_scores(apps: list[Application], jobs: list[dict]) -> int:
    if not jobs:
        return 0
    by_company: dict[str, list[dict]] = defaultdict(list)
    for job in jobs:
        by_company[normalize_company(job.get("company") or "")].append(job)
    matched = 0
    for app in apps:
        best, best_sim = None, 0.0
        for job in by_company.get(normalize_company(app.company), []):
            sim = title_sim(app.role, job.get("title") or "")
            if sim > best_sim:
                best, best_sim = job, sim
        if best is not None and best_sim >= 0.6:
            app.score = best.get("score")
            app.salary = best.get("salary_display") or ""
            matched += 1
    return matched


def load_tracking(path: Path, warnings: list[str]) -> int:
    """Count jobs the scraper UI has marked Applied (sanity overlay only)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        warnings.append(f"optional file not found: {path}")
        return 0
    except (json.JSONDecodeError, OSError) as exc:
        warnings.append(f"tracking.json unreadable ({exc})")
        return 0
    if not isinstance(data, dict):
        return 0
    return sum(
        1 for v in data.values()
        if isinstance(v, dict) and str(v.get("status", "")).lower() == "applied"
    )


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------
def median_age(items: list[Application], today: date) -> float | None:
    ages = [(today - date.fromisoformat(a.date)).days for a in items]
    return statistics.median(ages) if ages else None


def aggregate(apps: list[Application], key: str, today: date) -> list[dict]:
    groups: dict[str, list[Application]] = defaultdict(list)
    for app in apps:
        groups[getattr(app, key)].append(app)
    rows = []
    for name, items in groups.items():
        n = len(items)
        responses = sum(1 for a in items if a.response)
        interviews = sum(1 for a in items if a.response == "interview")
        rejections = sum(1 for a in items if a.response == "rejection")
        scored = [a.score for a in items if a.score is not None]
        replies = [a.latency_days for a in items if a.latency_days is not None]
        confident = [a for a in items if a.confidence != "low"]
        conf_responses = sum(1 for a in confident if a.response)
        conf_interviews = sum(1 for a in confident if a.response == "interview")
        rows.append({
            "name": name,
            "n": n,
            "open": n - responses,
            "responses": responses,
            "interviews": interviews,
            "rejections": rejections,
            "response_rate": responses / n if n else 0.0,
            "interview_rate": interviews / n if n else 0.0,
            "median_age": median_age(items, today),
            "median_reply": statistics.median(replies) if replies else None,
            "avg_score": statistics.mean(scored) if scored else None,
            "scored": len(scored),
            "items": items,
            "low_conf": n - len(confident),
            "conf_n": len(confident),
            "conf_responses": conf_responses,
            "conf_interviews": conf_interviews,
            "conf_interview_rate": conf_interviews / len(confident) if confident else 0.0,
        })
    order = {name: i for i, name in enumerate(ANGLE_ORDER)}
    rows.sort(key=lambda r: (order.get(r["name"], 99), -r["n"]))
    return rows


def verdict(row: dict, min_n: int) -> str:
    """Verdict on confident rows only; low-confidence rows can't attribute an angle."""
    if row["conf_n"] < min_n:
        return f"insufficient (n<{min_n})"
    if row["conf_interviews"] > 0:
        return "leading"
    if row["conf_responses"] > 0:
        return "replies only (no interview)"
    if row["interviews"] > 0:
        return "low-confidence callback only"
    return "no responses yet"


def pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def pct1(value: float) -> str:
    return f"{value * 100:.1f}%"


def md_cell(text: str, limit: int = 0) -> str:
    s = " ".join(str(text).split())
    if limit and len(s) > limit:
        s = s[: limit - 1] + "…"
    return s.replace("|", "\\|")


def load_high_priority(path: Path, warnings: list[str]) -> set[str]:
    if not path.exists():
        warnings.append(f"filtering.yaml not found: {path} (keyword diff disabled)")
        return set()
    values: set[str] = set()
    in_block = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^\s*high_priority:\s*$", line):
            in_block = True
            continue
        if not in_block:
            continue
        m = re.match(r"^\s*-\s+(.*)$", line)
        if m:
            values.add(m.group(1).strip().strip("'\"").lower())
            continue
        if line.strip() and not line.lstrip().startswith("#"):
            break
    return values


def interview_labels(apps: list[Application]) -> str:
    named = [a for a in apps if a.response == "interview"]
    if not named:
        return "—"
    bits = []
    for a in named:
        mark = "*" if a.confidence == "low" else ""
        bits.append(f"{md_cell(a.company, 22)} ({a.tier}{mark})")
    return ", ".join(bits)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def build_report(
    apps: list[Application],
    angle_rows: list[dict],
    tier_rows: list[dict],
    tracker_rows: list[TrackerRow],
    warnings: list[str],
    excluded: Counter,
    high_priority: set[str],
    jobs_matched: int,
    tracking_applied: int,
    min_n: int,
    today: date,
) -> str:
    total = len(apps)
    responses = sum(1 for a in apps if a.response)
    interviews = sum(1 for a in apps if a.response == "interview")
    rejections = sum(1 for a in apps if a.response == "rejection")
    overall = responses / total if total else 0.0
    interview_rate = interviews / total if total else 0.0
    in_window = sum(
        1 for a in apps
        if (today - date.fromisoformat(a.date)).days <= RESPONSE_WINDOW_DAYS
    )
    latencies = sorted(a.latency_days for a in apps if a.latency_days is not None)

    eligible = [r for r in angle_rows if r["conf_n"] >= min_n]
    ranked = sorted(
        [r for r in eligible if r["conf_interviews"] > 0],
        key=lambda r: (ANGLE_RANK.get(r["name"], 99), -r["conf_interviews"],
                       -r["conf_n"]),
    )
    top = ranked[0] if ranked else None
    bottoms = sorted(
        [r for r in eligible
         if r["conf_responses"] == 0 and r["interviews"] == 0],
        key=lambda r: -r["conf_n"],
    )
    max_interviews = max((r["conf_interviews"] for r in angle_rows), default=0)

    physical = [a for a in apps if a.physical]
    pure = [a for a in apps if not a.physical]
    physical_resp = sum(1 for a in physical if a.response)
    pure_resp = sum(1 for a in pure if a.response)
    physical_int = sum(1 for a in physical if a.response == "interview")
    pure_int = sum(1 for a in pure if a.response == "interview")

    out: list[str] = []
    add = out.append

    add(f"# Callback analysis — {today.isoformat()}")
    add("")
    add("> Auto-generated by `python scripts/callback_analysis.py` from the apply-private")
    add("> logs. **Read-only analysis**: the script never edits `APPLICATION_LOG.md`,")
    add("> `RESPONSE_TRACKER.md`, `APPLICANT_PROFILE.md`, or `filtering.yaml`.")
    add("> Regenerate after each Gmail response sweep. Method + rule tables:")
    add("> `~/Github/Job-Automation-Suite/docs/scraping/CALLBACK_LOOP.md`.")
    add("")

    # ------------------------------------------------------------------ headline
    add("## Headline")
    add("")
    silent = total - responses
    add(f"- **{total} submitted application{'s' if total != 1 else ''}** analysed; "
        f"{silent} {'has' if silent == 1 else 'have'} no human reply yet.")
    add(f"- **{responses} human response{'s' if responses != 1 else ''}** "
        f"({interviews} interview{'s' if interviews != 1 else ''}, "
        f"{rejections} rejection{'s' if rejections != 1 else ''}) → "
        f"**{pct1(overall)} response rate**, **{pct1(interview_rate)} callback rate**.")
    if in_window == total and total:
        add(f"- **All {total} applications are ≤ {RESPONSE_WINDOW_DAYS} days old**, so "
            "the empty rows are mostly silence, not rejection.")
    else:
        add(f"- **{in_window}/{total} applications are ≤ {RESPONSE_WINDOW_DAYS} days "
            "old**, so most of the empty rows are still inside a normal reply window.")
    if latencies:
        add(f"- Dated first-reply latency: {', '.join(f'{d}d' for d in latencies)} "
            "(from tracker/status annotations; approximate).")
    add("")
    if max_interviews <= 1:
        add(f"- **No angle separates yet.** The best any single angle manages is "
            f"{max_interviews} interview, so ordering angles by callback rate is "
            "noise at this n. The stable split is tier/domain: see the next bullets.")
    elif top:
        add(f"- **Best angle at n≥{min_n}: `{top['name']}` — "
            f"{top['conf_interviews']} interviews in {top['conf_n']} "
            f"({pct(top['conf_interview_rate'])} callback).**")
    tops = [r for r in eligible if r["conf_interviews"] == max_interviews]
    if max_interviews > 0 and tops:
        detail = ", ".join(
            f"`{r['name']}` {r['conf_interviews']}/{r['conf_n']}" for r in tops
        )
        add(f"- **Top angle{'s' if len(tops) != 1 else ''} at n≥{min_n}:** {detail}.")
    worst = sorted(
        [r for r in eligible if r["conf_interviews"] == 0
         and r["conf_responses"] > 0],
        key=lambda r: -r["conf_n"],
    )
    if worst:
        detail = ", ".join(
            f"`{r['name']}` 0/{r['conf_n']} ({r['conf_responses']} rejection"
            f"{'s' if r['conf_responses'] != 1 else ''})"
            for r in worst
        )
        add(f"- **Bottom angles at n≥{min_n}:** {detail}.")
    if bottoms:
        detail = ", ".join(f"`{r['name']}` 0/{r['conf_n']}" for r in bottoms)
        add(f"- **No reply at all:** {detail}.")
    if pure:
        add(f"- **Domain split:** {physical_int}/{len(physical)} hardware-adjacent "
            f"applications produced an interview; {pure_int}/{len(pure)} "
            "pure-software applications did.")
    else:
        add(f"- **Domain split:** {physical_int}/{len(physical)} hardware-adjacent "
            "applications produced an interview (no pure-software rows in this set).")
    add("")
    sizes = [r["n"] for r in angle_rows]
    if not sizes:
        spread = "no angles"
    elif min(sizes) == max(sizes):
        spread = f"{min(sizes)} per angle"
    else:
        spread = f"{min(sizes)}–{max(sizes)} per angle"
    add(f"> **Small-sample warning.** {total} applications, {spread}. Treat the "
        "ordering as a hypothesis to keep testing, not proof.")
    add("")
    add("### Bottom line")
    add("")
    tier_map = {r["name"]: r for r in tier_rows}
    c = tier_map.get("C")
    ab_int = sum(r["interviews"] for r in tier_rows if r["name"] in {"A", "B"})
    ab_n = sum(r["n"] for r in tier_rows if r["name"] in {"A", "B"})
    if c and c["interviews"] == 0:
        add(f"- **{ab_int}/{ab_n} Tier A/B applications produced an interview; "
            f"Tier C is 0/{c['n']}.** Every positive reply has a hardware or "
            "physical-infrastructure component. That is the one finding strong "
            "enough to act on before the sample grows.")
    fast = [r for r in angle_rows if r["rejections"] >= 3 and r["interviews"] == 0]
    if fast:
        names = ", ".join(f"`{r['name']}`" for r in fast)
        add(f"- **Fast no's:** replies from {names} come back within about a week "
            "and so far only negative. Each of those slots is better spent on a "
            "Tier A role.")
    add(f"- **{total - responses} applications are still silent**, so this map will "
        "move. Re-run after the next ~10 responses (or any time the tracker is "
        "updated).")
    add("")

    # -------------------------------------------------------------- per angle
    add("## Per-angle scoreboard")
    add("")
    add("| Angle | n | Open | Responses | Interviews | Rejections | Response rate | "
        "Callback rate | Median reply (d) | Avg score | Verdict |")
    add("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in angle_rows:
        avg = f"{r['avg_score']:.0f} ({r['scored']})" if r["avg_score"] is not None else "—"
        reply = f"{r['median_reply']:.0f}" if r["median_reply"] is not None else "—"
        add(f"| `{r['name']}` | {r['n']} | {r['open']} | {r['responses']} | "
            f"{r['interviews']} | {r['rejections']} | {pct(r['response_rate'])} | "
            f"{pct(r['interview_rate'])} | {reply} | {avg} | "
            f"{verdict(r, min_n)} |")
    add("")
    add("`n` counts every submitted application. Verdict ignores low-confidence rows "
        "(seed-lane generalist resume, marked `*` below).")
    add("")
    add("Interview attribution (which roles produced the callback):")
    add("")
    for r in angle_rows:
        if r["interviews"]:
            add(f"- `{r['name']}` → {interview_labels(r['items'])}")
    add("")
    add(f"Avg score is the scraper's own ranking score for the matched posted role "
        f"(context only; {jobs_matched}/{total} matched a live listing).")
    add("")
    add("<details><summary>Angle definitions</summary>")
    add("")
    for name in ANGLE_ORDER:
        add(f"- `{name}` — {ANGLE_DESCRIPTIONS[name]}")
    add("")
    add("</details>")
    add("")

    # --------------------------------------------------------------- per tier
    add("## Per-tier scoreboard")
    add("")
    add("| Tier | n | Open | Responses | Interviews | Callback rate | Median reply (d) | "
        "Interviews from | What it means |")
    add("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for name in TIER_ORDER:
        rows = [r for r in tier_rows if r["name"] == name]
        if not rows:
            continue
        r = rows[0]
        reply = f"{r['median_reply']:.0f}" if r["median_reply"] is not None else "—"
        add(f"| **{name}** | {r['n']} | {r['open']} | {r['responses']} | "
            f"{r['interviews']} | {pct(r['interview_rate'])} | {reply} | "
            f"{interview_labels(r['items'])} | {TIER_DESCRIPTIONS[name]} |")
    add("")

    # ------------------------------------------------------- physical vs pure
    add("## Domain split — is the callback about fit or about the resume?")
    add("")
    add("| Domain (heuristic) | n | Responses | Interviews | Response rate |")
    add("|---|---:|---:|---:|---:|")
    for label, items, resp in (
        ("physical / hardware-adjacent", physical, physical_resp),
        ("pure software / product", pure, pure_resp),
    ):
        n = len(items)
        ints = sum(1 for a in items if a.response == "interview")
        add(f"| {label} | {n} | {resp} | {ints} | {pct(resp / n) if n else '—'} |")
    add("")
    add("`Physical` = the title or opening notes mention manufacturing, data center, "
        "controls, hardware, test/diagnostics, integration, robotics, fleet, power, "
        "BCI, or similar. It is a keyword flag, not a judgement about the work.")
    add("")
    if physical_int and not pure_int:
        add(f"**All {physical_int} interviews are on hardware-adjacent roles; "
            f"0/{len(pure)} pure-software applications produced one.** Rejections are "
            "spread across both sides, so this is not just 'the physical roles reply "
            "faster' — it is where the *positive* signal lives. The differentiator is "
            "domain fit, not company logo or comp band.")
        add("")

    # ---------------------------------------------------------------- cohort
    add("## Cohort by submit date")
    add("")
    add("| Submitted | n | Responses | Interviews | Response rate | Age |")
    add("|---|---:|---:|---:|---:|---:|")
    by_date: dict[str, list[Application]] = defaultdict(list)
    for app in apps:
        by_date[app.date].append(app)
    for day in sorted(by_date):
        items = by_date[day]
        resp = sum(1 for a in items if a.response)
        ints = sum(1 for a in items if a.response == "interview")
        age = (today - date.fromisoformat(day)).days
        add(f"| {day} | {len(items)} | {resp} | {ints} | "
            f"{pct(resp / len(items))} | {age}d |")
    add("")
    add("Age is confounded with angle: the oldest cohort (11-24) is also the most "
        "datacenter-heavy, so its higher rate is not clean evidence on its own.")
    add("")

    # ----------------------------------------------------- promotions section
    add("## Suggested `high_priority` promotions / demotions")
    add("")
    add("> **Suggestions only.** This script does not edit")
    add("> `job-scraping-app/config/filtering.yaml`; a human or agent applies the")
    add("> change later and re-runs the analysis. Keyword lists below are diffed")
    add("> against the file's current `titles.high_priority`.")
    add("")

    promoted = [r for r in ranked if r["conf_interviews"] > 0]
    # 3+ replies and none positive is a signal; 1-2 replies is just early.
    demoted = [r for r in eligible
               if r["conf_responses"] >= 3 and r["conf_interviews"] == 0]
    held = [r for r in eligible
            if 0 < r["conf_responses"] < 3 and r["conf_interviews"] == 0]
    silent = [r for r in eligible if r["conf_responses"] == 0]

    if promoted:
        add("### Promote")
        add("")
        for r in promoted:
            add(f"**`{r['name']}` — {r['conf_interviews']} interview"
                f"{'s' if r['conf_interviews'] != 1 else ''} in {r['conf_n']} "
                f"confident applications "
                f"({pct(r['conf_interview_rate'])} callback).**"
                f" {ANGLE_READ.get(r['name'], '')}")
            add("")
            add(f"Callbacks: {interview_labels(r['items'])}.")
            if r["conf_interviews"] <= 1:
                add("")
                add("Single data point: promote the keyword family, not the whole "
                    "angle narrative, and re-check after the next ~10 responses.")
            if r["name"] in NO_KEYWORD_PROMOTE:
                add("")
                add("No generic title keyword is suggested from this signal "
                    "(the callback role is domain-driven).")
            else:
                suggested = [
                    kw for kw in PROMOTION_KEYWORDS.get(r["name"], [])
                    if kw.lower() not in high_priority
                ]
                covered = [
                    kw for kw in EXISTING_COVERAGE.get(r["name"], [])
                    if kw.lower() in high_priority
                ]
                if covered:
                    add("")
                    add(f"Already boosted by existing entries: "
                        f"{', '.join(f'`{k}`' for k in covered)}.")
                if suggested:
                    add("")
                    add("Candidate additions (not in the file today):")
                    add("")
                    for kw in suggested:
                        add(f"- `{kw}`")
                else:
                    add("")
                    add("All mapped keywords are already in `titles.high_priority`.")
            add("")
    else:
        add("### Promote")
        add("")
        add(f"No angle clears the bar (n≥{min_n} confident applications with at "
            "least one interview).")
        add("")

    if held:
        add("### Hold / monitor")
        add("")
        add("One or two replies, none positive — not enough to condemn the angle.")
        add("")
        for r in held:
            add(f"**`{r['name']}` — {r['conf_responses']}/{r['conf_n']} replies, "
                f"0 interviews.** {ANGLE_READ.get(r['name'], '')}")
            add("")

    if demoted:
        add("### Demote / stop promoting")
        add("")
        add("Three or more replies and zero interviews: the angle is being answered "
            "and the answer is no.")
        add("")
        for r in demoted:
            reply = f"{r['median_reply']:.0f}d" if r["median_reply"] is not None else "—"
            add(f"**`{r['name']}` — {r['conf_responses']}/{r['conf_n']} replies "
                f"(median {reply}), 0 interviews.** {ANGLE_READ.get(r['name'], '')}")
            removable = [
                kw for kw in PROMOTION_KEYWORDS.get(r["name"], [])
                if kw.lower() in high_priority
            ]
            if removable:
                add("")
                add(f"Currently boosted and removable: "
                    f"{', '.join(f'`{k}`' for k in removable)}.")
            add("")
        add("Suggested handling: do **not** add the mapped keywords to")
        add("`titles.high_priority`, and leave generic `Infrastructure` / `Platform` /")
        add("`Security` / `IAM` out of the boost path. Keep physical-domain variants")
        add("that overlap a Tier A family (e.g. `Infrastructure Automation` for")
        add("datacenter/fleet roles is still in scope).")
        add("")

    if silent:
        add("### No signal yet (still open)")
        add("")
        detail = ", ".join(f"`{r['name']}` 0/{r['conf_n']}" for r in silent)
        add(f"No human reply on any confident row: {detail}. Too early to call; "
            "re-run after the next sweep.")
        add("")

    low_conf_angles = [r for r in angle_rows if r["low_conf"]]
    if low_conf_angles:
        add("### Excluded from the decisions above")
        add("")
        add("These rows used `seed_lane_generalist.pdf` (one generalist resume for "
            "the whole YC seed lane), so they cannot attribute a callback to an angle:")
        add("")
        for r in low_conf_angles:
            names = ", ".join(
                md_cell(a.company, 24) for a in r["items"] if a.confidence == "low"
            )
            add(f"- `{r['name']}`: {names}")
        add("")

    # ------------------------------------------------------- copy-paste yaml
    add("### Copy-paste candidate (suggestion, not applied)")
    add("")
    wanted: list[str] = []
    for r in promoted:
        if r["name"] in NO_KEYWORD_PROMOTE:
            continue
        for kw in PROMOTION_KEYWORDS.get(r["name"], []):
            if kw.lower() not in high_priority and kw not in wanted:
                wanted.append(kw)
    if wanted:
        add("```yaml")
        add("titles:")
        add("  high_priority:")
        for kw in wanted:
            add(f"  - {kw}")
        add("```")
    else:
        add("Nothing to add: every keyword suggested by a winning angle is already "
            "present.")
    add("")

    # ---------------------------------------------------------- data quality
    add("## Method & data quality")
    add("")
    add("| Fact | Value |")
    add("|---|---|")
    add(f"| Applications counted | **{total}** |")
    merged_rows = sum(a.merged - 1 for a in apps)
    add(f"| Duplicate row{'s' if merged_rows != 1 else ''} merged | {merged_rows} |")
    add(f"| Rows excluded | {sum(excluded.values())} "
        f"({', '.join(f'{k}: {v}' for k, v in sorted(excluded.items())) or 'none'}) |")
    add(f"| Tracker rows parsed | {len(tracker_rows)} |")
    add(f"| Score context matched | {jobs_matched}/{total} |")
    add(f"| `tracking.json` rows marked Applied | {tracking_applied} (overlay only; includes historical) |")
    add(f"| Parsing warnings | {len(warnings)} |")
    add("")
    add("- **Response** = any human reply (interview *or* rejection). "
        "**Callback** = interview only. Auto-acknowledgements are ignored.")
    add("- Closed / parked / up-leveled rows are not applications and are excluded.")
    add("- Angles come from the tracker's `Angle used` column when present; otherwise")
    add("  from the ordered keyword rules in the script (`ANGLE_RULES`).")
    add("- Tier is derived from the angle, promoted to A for strong domain words and")
    add("  to B for hardware-adjacent titles (see `CALLBACK_LOOP.md`).")
    add("- Rows whose tailored PDF is `seed_lane_generalist.pdf` are marked")
    add("  `low confidence`: one generalist resume was used for the whole seed lane,")
    add("  so those rows are shown but excluded from promote/demote decisions.")
    add("- Tier/angle labels are heuristics over a human-maintained log. The appendix")
    add("  lists every row so a mislabel is visible, not hidden inside an average.")
    add("")
    if warnings:
        add("<details><summary>Parsing warnings</summary>")
        add("")
        for warning in warnings:
            add(f"- {md_cell(warning)}")
        add("")
        add("</details>")
        add("")

    # -------------------------------------------------------------- appendix
    add("## Appendix — every analysed application")
    add("")
    add("| Date | Company | Role | Angle | Tier | Domain | Response | Evidence | "
        "Age (d) | Score |")
    add("|---|---|---|---|---|---|---|---|---:|---:|")
    for app in sorted(apps, key=lambda a: (a.date, a.company.lower()), reverse=True):
        days = (today - date.fromisoformat(app.date)).days
        score = f"{app.score:.0f}" if app.score is not None else "—"
        evidence = "; ".join(app.evidence) if app.evidence else "—"
        angle = app.angle
        if app.confidence == "low":
            angle += "*"
        elif app.confidence == "medium":
            angle += "†"
        domain = "physical" if app.physical else "software"
        add(f"| {app.date} | {md_cell(app.company, 24)} | {md_cell(app.role, 48)} | "
            f"`{angle}` | {app.tier} | {domain} | {app.response or '—'} | "
            f"{md_cell(evidence, 60)} | {days} | {score} |")
    add("")
    add("`*` = low confidence (seed-lane generalist resume, no tracker angle); "
        "`†` = angle inferred from notes because the title was generic.")
    add("")
    add("---")
    add("")
    add("Generated by `scripts/callback_analysis.py`. Interpretation guide:")
    add("`~/Github/Job-Automation-Suite/docs/scraping/CALLBACK_LOOP.md`.")
    add("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute callback rates per resume angle and tier from the "
                    "apply-private logs."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_APPLY_DIR / "CALLBACK_ANALYSIS.md",
        help="report path (default: ~/Github/apply-private/apply/CALLBACK_ANALYSIS.md)",
    )
    parser.add_argument(
        "--apply-dir",
        type=Path,
        default=DEFAULT_APPLY_DIR,
        help="directory holding APPLICATION_LOG.md / RESPONSE_TRACKER.md",
    )
    parser.add_argument(
        "--today",
        type=date.fromisoformat,
        default=date.today(),
        help="override today's date (YYYY-MM-DD) for reproducible runs",
    )
    parser.add_argument(
        "--min-n",
        type=int,
        default=DEFAULT_MIN_N,
        help=f"minimum applications before an angle is called winner/loser "
             f"(default: {DEFAULT_MIN_N})",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="only print the output path"
    )
    args = parser.parse_args(argv)

    warnings: list[str] = []
    excluded: Counter = Counter()

    apps = parse_log(args.apply_dir / LOG_NAME, warnings, excluded)
    apps = merge_duplicates(apps, warnings)
    tracker_rows = parse_tracker(args.apply_dir / TRACKER_NAME, warnings)
    apply_tracker(apps, tracker_rows, warnings)

    if not (args.apply_dir / PROFILE_NAME).exists():
        warnings.append(
            f"optional file not found: {args.apply_dir / PROFILE_NAME} "
            "(tier rules still apply)"
        )

    for app in apps:
        if app.angle_source != "tracker":
            app.angle, app.angle_source = classify_angle(app.role, app.notes)
            app.confidence = "medium" if app.angle_source == "notes" else "high"
        seed_lane = (
            "seed_lane_generalist" in app.pdf
            or "workatastartup" in app.notes.lower()
            or bool(STARTUP_PAT.search(app.notes))
        )
        if "seed_lane_generalist" in app.pdf:
            app.confidence = "low"
        app.tier = classify_tier(app.angle, app.role, app.company, seed_lane)
        app.physical = is_physical(app.role, app.notes)

    if not apps:
        print("No submitted applications parsed — nothing to analyse.", file=sys.stderr)
        return 1

    jobs = load_jobs(REPO_ROOT / "job-scraping-app/data/jobs_agg.json", warnings)
    jobs_matched = enrich_scores(apps, jobs)
    tracking_applied = load_tracking(
        REPO_ROOT / "job-scraping-app/data/tracking.json", warnings
    )
    high_priority = load_high_priority(
        REPO_ROOT / "job-scraping-app/config/filtering.yaml", warnings
    )
    if not high_priority:
        warnings.append("high_priority keyword list empty/unreadable; diff disabled")

    angle_rows = aggregate(apps, "angle", args.today)
    tier_rows = aggregate(apps, "tier", args.today)

    report = build_report(
        apps, angle_rows, tier_rows, tracker_rows, warnings, excluded,
        high_priority, jobs_matched, tracking_applied, args.min_n, args.today,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report, encoding="utf-8")

    if not args.quiet:
        responses = sum(1 for a in apps if a.response)
        interviews = sum(1 for a in apps if a.response == "interview")
        print(f"Parsed {len(apps)} submitted applications "
              f"({sum(a.merged - 1 for a in apps)} duplicate rows merged, "
              f"{sum(excluded.values())} rows excluded)")
        print(f"Responses: {responses} ({interviews} interviews) — "
              f"{pct1(responses / len(apps))}")
        eligible = [r for r in angle_rows if r["conf_n"] >= args.min_n]
        if eligible:
            with_interviews = [r for r in eligible if r["conf_interviews"]]
            if not with_interviews or max(r["conf_interviews"] for r in eligible) <= 1:
                detail = ", ".join(
                    f"{r['name']} {r['conf_interviews']}/{r['conf_n']}"
                    for r in with_interviews
                )
                print(f"Angles: no clear leader yet (max 1 interview). {detail}")
            else:
                top = max(eligible, key=lambda r: (r["conf_interviews"],
                                                   r["conf_interview_rate"],
                                                   r["conf_n"]))
                print(f"Best angle (n>={args.min_n}): {top['name']} "
                      f"{top['conf_interviews']}/{top['conf_n']} interviews")
            silent = [r["name"] for r in eligible if r["conf_responses"] == 0]
            if silent:
                print(f"No confident replies yet: {', '.join(silent)}")
        tiers = {r["name"]: r for r in tier_rows}
        print("Tier callbacks: " + ", ".join(
            f"{t} {tiers[t]['interviews']}/{tiers[t]['n']}"
            for t in TIER_ORDER if t in tiers
        ))
        if warnings:
            print(f"Warnings: {len(warnings)} (see report)")
        print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
