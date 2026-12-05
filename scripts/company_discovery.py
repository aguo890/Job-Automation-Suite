#!/usr/bin/env python3
"""Weekly company-discovery miner for the job scraper.

Finds *new* high-fit companies from HN funding news and pre-verifies that they
run a live Ashby / Greenhouse / Lever job board before proposing them for
``job-scraping-app/config/companies.yaml``.

Pipeline
--------
1. Query the Hacker News Algolia API (free, keyless) with funding + industry
   query patterns, restricted to the last ``--days`` days.
2. Extract candidate company names from story titles with regex rules.
3. Gate candidates on industry fit (AI infra, datacenter, energy, robotics,
   semiconductors, OT/controls, ...) and drop companies already configured.
4. Probe ATS boards directly, no browser:

   * ``https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true``
   * ``https://boards-api.greenhouse.io/v1/boards/{token}/jobs``
   * ``https://api.lever.co/v0/postings/{token}?mode=json``

   A board only counts as verified when it answers HTTP 200 **with at least one
   live job**. 0.5 s between probes, at most ``--max-candidates`` candidates
   probed per run.
5. Rank each board's titles against ``titles.high_priority`` from
   ``job-scraping-app/config/filtering.yaml`` and write a dated markdown
   proposal with paste-ready YAML blocks.

This script is read-only with respect to the repo: it never edits
``companies.yaml`` and never commits anything.

Usage
-----
    python scripts/company_discovery.py                 # 30 days, write proposal
    python scripts/company_discovery.py --days 14
    python scripts/company_discovery.py --queries my_queries.txt
    python scripts/company_discovery.py --dry-run       # extract only, no probes
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILTERING = REPO_ROOT / "job-scraping-app" / "config" / "filtering.yaml"
DEFAULT_COMPANIES = REPO_ROOT / "job-scraping-app" / "config" / "companies.yaml"
DEFAULT_OUT_DIR = REPO_ROOT / "scripts" / "discovery_proposals"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 company-discovery/1.0"
)
PROBE_DELAY_SECONDS = 0.5
HN_PAGE_SIZE = 50

DEFAULT_QUERIES = [
    # Funding-verb queries: broad on purpose; extract_company() requires a
    # funding verb in the title, so these feed the pipeline directly.
    "raises funding",
    "raise funding",
    "funding round",
    "Series A",
    "Series B",
    "seed round",
    "closes funding",
    "valuation",
    # Industry queries: catch rounds phrased without the word "Series".
    "data center",
    "datacenter",
    "AI infrastructure",
    "cloud GPU",
    "robotics",
    "humanoid robot",
    "energy storage",
    "power grid",
    "semiconductor",
    "chip startup",
    "industrial automation",
    "physical AI",
]

# ---------------------------------------------------------------------------
# Industry relevance gate
# ---------------------------------------------------------------------------

# Strong domain signal: a single hit is enough to consider a story on-topic.
STRONG_KEYWORDS = [
    "data center", "data centre", "datacenter", "data-center", "hyperscale",
    "colocation", "colo ", "gpu", "ai infrastructure", "ai infra",
    "inference", "training cluster", "neocloud", "supercomputer",
    "power grid", "grid-scale", "grid storage", "energy storage",
    "long-duration storage", "battery", "nuclear", "smr", "fusion", "solar",
    "wind farm", "utility", "substation", "transformer", "switchgear",
    "semiconductor", "wafer", "foundry", "chip", "asic", "fpga", "eda",
    "photonic", "optical interconnect", "interconnect", "robotics", "robot",
    "humanoid", "autonomous", "embodied", "physical ai", "manufacturing",
    "industrial", "automation", "controls", "plc", "scada",
    "operational technology", "cyber-physical", "sensor", "lidar", "drone",
    "defense", "space", "satellite", "rocket", "launch vehicle", "telemetry",
    "cooling", "immersion cooling", "power distribution", "electrical",
]

# Weak signal: needs two hits, or one strong hit, to pass the gate.
WEAK_KEYWORDS = [
    "ai", "artificial intelligence", "machine learning", "ml", "model",
    "cloud", "compute", "hardware", "infrastructure", "devtools", "data",
    "software", "platform", "storage", "networking", "edge",
]

# Funding verbs that mark a story as a funding announcement.
FUNDING_VERB = (
    r"(?:raises?|raised|raising|closes?|closed|lands?|landed|secures?|secured|"
    r"nabs?|nabbed|scores?|scored|bags?|bagged|hauls?|hauled|pulls?\s+in)"
)

# Leading noise we strip from a matched name before validating it.
NAME_LEAD_INS = [
    r"^(?:the\s+)?(?:ai|photonic|quantum|robotics|energy|climate|fintech|"
    r"biotech|health|defense|space)\s+(?:startup|company|firm|maker|developer)\s+",
    r"^(?:[A-Za-z][\w\-\.]*\s+){1,3}(?:startup|company|firm|maker|developer|lab|group)s?\s+(?=[A-Z0-9])",
    r"^(?:y\s*combinator|yc|a16z|sequoia)[-\s]backed\s+(?:startup|company)\s+",
    r"^(?:[\w\-\.]+\s+){1,3}based\s+(?:startup|company|firm|maker)\s+",
    r"^(?:startup|company|firm|maker|developer)\s+",
    r"^[\w\s\-\.']{1,40}?'s\s+",  # "Canada's Kepler", "Berlin's ..."
]

NAME_STOPWORDS = {
    "this", "that", "these", "those", "it", "they", "we", "you", "why", "how",
    "what", "when", "where", "here", "there", "new", "one", "two", "three",
    "four", "researchers", "scientists", "engineers", "everyone", "nobody",
    "report", "reports", "sources", "exclusive", "startup", "company", "firm",
    "ai", "the",
}

# Suffixes used to derive shorter ATS slug guesses ("Acme Robotics" -> "acme").
NAME_SUFFIX_WORDS = {
    "inc", "inc.", "corp", "corp.", "corporation", "co", "co.", "labs", "lab",
    "ai", "technologies", "technology", "systems", "system", "solutions",
    "robotics", "energy", "therapeutics", "group", "holdings", "company",
}

ATS_ORDER = ("ashby", "greenhouse", "lever")


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Story:
    title: str
    url: str
    created_at: datetime
    points: int
    query: str


@dataclass
class Candidate:
    name: str
    stories: list[Story] = field(default_factory=list)
    strong_hits: set[str] = field(default_factory=set)
    weak_hits: set[str] = field(default_factory=set)

    @property
    def score(self) -> float:
        """Discovery rank: domain strength + corroboration + recency."""
        newest = max((s.created_at for s in self.stories), default=None)
        recency = 0.0
        if newest is not None:
            age_days = max((datetime.now(timezone.utc) - newest).days, 0)
            recency = max(0.0, 3.0 - age_days / 10.0)
        return (
            10.0 * min(len(self.strong_hits), 3)
            + 2.0 * min(len(self.weak_hits), 3)
            + 3.0 * min(len(self.stories), 3)
            + recency
        )


@dataclass
class VerifiedBoard:
    candidate: Candidate
    ats: str
    token: str
    board_url: str
    job_count: int
    job_titles: list[str]
    job_departments: list[str]
    top_titles: list[tuple[str, float]]
    priority_job_count: int
    industry_hints: set[str] = field(default_factory=set)

    @property
    def confidence(self) -> str:
        """Cheap name-collision guard: does the board look like this industry?"""
        if self.industry_hints or self.priority_job_count:
            return "high"
        return "low"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def word_pattern(term: str) -> re.Pattern[str]:
    """Word-ish boundary matcher so 'Intern' does not hit 'International'."""
    return re.compile(
        r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])",
        re.IGNORECASE,
    )


def compile_terms(terms: Iterable[str]) -> list[tuple[str, re.Pattern[str]]]:
    return [(term, word_pattern(term)) for term in terms if term.strip()]


def http_json(url: str, timeout: int = 20) -> tuple[int, Any] | None:
    """Single GET, JSON decoded. No retries: a 403/404 means 'skip'."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        log(f"  ! request failed: {url} ({exc})")
        return None
    try:
        return status, json.loads(raw.decode("utf-8", "replace"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return status, None


def load_queries(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    try:
        loaded = yaml.safe_load(text)
    except yaml.YAMLError:
        loaded = None
    if isinstance(loaded, list) and all(isinstance(q, str) for q in loaded):
        return [q.strip() for q in loaded if q.strip()]
    queries = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            queries.append(line)
    return queries


def load_high_priority_titles(path: Path) -> tuple[list[str], list[str]]:
    with path.open(encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh) or {}
    titles = cfg.get("titles") or {}
    high = [str(t) for t in (titles.get("high_priority") or [])]
    exclude = [str(t) for t in (titles.get("exclude") or [])]
    return high, exclude


def normalize_company_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def load_known_companies(path: Path) -> tuple[set[str], set[str]]:
    """(normalized names, board tokens) already configured — read only."""
    if not path.exists():
        return set(), set()
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    names: set[str] = set()
    tokens: set[str] = set()
    for company in data.get("companies") or []:
        if not isinstance(company, dict):
            continue
        if company.get("name"):
            names.add(normalize_company_key(str(company["name"])))
        if company.get("board_token"):
            tokens.add(str(company["board_token"]).lower())
    return names, tokens


def slug_variants(name: str) -> list[str]:
    """Ordered, deduped ATS slug guesses derived from a company name."""
    cleaned = name.lower()
    cleaned = cleaned.replace("&", " and ")
    cleaned = cleaned.replace("'", "").replace("’", "")
    words = [w for w in re.split(r"[^a-z0-9]+", cleaned) if w]
    if not words:
        return []
    variants: list[str] = []

    def add(value: str) -> None:
        value = value.strip("-")
        if 2 <= len(value) <= 40 and re.fullmatch(r"[a-z0-9][a-z0-9-]*", value):
            if value not in variants:
                variants.append(value)

    add("".join(words))
    add("-".join(words))
    add(words[0])
    stripped = [w for w in words if w not in NAME_SUFFIX_WORDS] or words
    add("".join(stripped))
    add("-".join(stripped))
    if len(words) > 2:
        add("".join(words[:2]))
    return variants[:5]


# ---------------------------------------------------------------------------
# 1-2. HN fetch + candidate extraction
# ---------------------------------------------------------------------------


def fetch_stories(queries: list[str], days: int, per_query: int = HN_PAGE_SIZE) -> list[Story]:
    cutoff = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    seen: set[str] = set()
    stories: list[Story] = []
    for query in queries:
        params = {
            "query": query,
            "tags": "story",
            "hitsPerPage": str(per_query),
            "numericFilters": f"created_at_i>{cutoff}",
        }
        url = "https://hn.algolia.com/api/v1/search_by_date?" + urllib.parse.urlencode(params)
        result = http_json(url)
        if result is None:
            log(f"  ! HN query failed: {query}")
            continue
        status, payload = result
        if status != 200 or not isinstance(payload, dict):
            log(f"  ! HN query HTTP {status}: {query}")
            continue
        hits = payload.get("hits") or []
        added = 0
        for hit in hits:
            title = str(hit.get("title") or "").strip()
            if not title or title.lower() in seen:
                continue
            seen.add(title.lower())
            created = hit.get("created_at_i") or 0
            stories.append(
                Story(
                    title=title,
                    url=str(hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"),
                    created_at=datetime.fromtimestamp(int(created), tz=timezone.utc),
                    points=int(hit.get("points") or 0),
                    query=query,
                )
            )
            added += 1
        log(f"  HN '{query}': {len(hits)} hits, {added} new (of last {days}d)")
        time.sleep(0.3)
    return stories


def _clean_name(raw: str) -> str:
    name = raw.strip().strip("\"'“”‘’")
    name = re.sub(r"\s+", " ", name)
    for pattern in NAME_LEAD_INS:
        name = re.sub(pattern, "", name, flags=re.IGNORECASE).strip()
    name = re.sub(r"[,\-–—:]\s*$", "", name).strip()
    return name


LEADING_REJECT_WORDS = {
    "why", "how", "what", "when", "where", "who", "this", "that", "these",
    "those", "it", "they", "we", "you", "here", "there", "inside", "behind",
}


def _name_is_plausible(name: str) -> bool:
    if not (2 <= len(name) <= 45):
        return False
    words = name.split()
    if not 1 <= len(words) <= 5:
        return False
    if name.lower() in NAME_STOPWORDS:
        return False
    if words[0].lower() in LEADING_REJECT_WORDS:
        return False
    if all(w.lower() in NAME_STOPWORDS for w in words):
        return False
    if not re.match(r"^[A-Z0-9]", name):
        return False
    # Require at least one letter (rejects "$40M", "2026").
    if not re.search(r"[A-Za-z]{2}", name):
        return False
    return True


def extract_company(title: str) -> str | None:
    """Pull a likely company name out of a funding-news headline."""
    text = title.strip()
    text = re.sub(r"^(?:show|ask)\s+hn\s*:\s*", "", text, flags=re.IGNORECASE)
    launch = re.match(
        r"^launch\s+hn\s*:\s*(?P<name>[^–—\-|:]{2,45}?)\s*(?:\((?:yc|y combinator)[^)]*\))?\s*(?:[–—]|$)",
        text,
        flags=re.IGNORECASE,
    )
    if launch:
        name = _clean_name(launch.group("name"))
        return name if _name_is_plausible(name) else None

    # Drop trailing qualifier so "Acme raises $40M – The Verge" still parses.
    head = re.split(r"\s+[–—|]\s+|\s+-\s+", text, maxsplit=1)[0].strip()

    pattern = re.compile(
        r"^(?P<name>[A-Z0-9][^,.;:!?()\[\]|/]{1,44}?)\s+" + FUNDING_VERB + r"\b",
        re.IGNORECASE,
    )
    match = pattern.match(head)
    if not match:
        return None
    name = _clean_name(match.group("name"))
    return name if _name_is_plausible(name) else None


def industry_hits(text: str) -> tuple[set[str], set[str]]:
    lowered = text.lower()
    strong = {term for term in STRONG_KEYWORDS if term in lowered}
    weak = {term for term in WEAK_KEYWORDS if term in lowered}
    return strong, weak


def build_candidates(stories: list[Story], known_names: set[str]) -> list[Candidate]:
    candidates: dict[str, Candidate] = {}
    for story in stories:
        name = extract_company(story.title)
        if not name:
            continue
        key = normalize_company_key(name)
        if not key or key in known_names:
            continue
        strong, weak = industry_hits(story.title)
        if not strong and len(weak) < 2:
            continue
        cand = candidates.setdefault(key, Candidate(name=name))
        # Prefer the longest observed spelling ("LanceDB" over "Lance").
        if len(name) > len(cand.name):
            cand.name = name
        cand.stories.append(story)
        cand.strong_hits |= strong
        cand.weak_hits |= weak
    return sorted(candidates.values(), key=lambda c: c.score, reverse=True)


# ---------------------------------------------------------------------------
# 3. ATS probing
# ---------------------------------------------------------------------------


def _probe_ashby(slug: str) -> tuple[str, int, list[str], list[str]] | None:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"
    result = http_json(url)
    if result is None:
        return None
    status, payload = result
    if status != 200 or not isinstance(payload, dict):
        return None
    jobs = payload.get("jobs") or []
    titles, departments = _job_fields(jobs, "title", "department")
    if not titles:
        return None
    return "ashby", len(titles), titles, departments


def _probe_greenhouse(token: str) -> tuple[str, int, list[str], list[str]] | None:
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
    result = http_json(url)
    if result is None:
        return None
    status, payload = result
    if status != 200 or not isinstance(payload, dict):
        return None
    jobs = payload.get("jobs") or []
    titles = [str(j.get("title") or "").strip() for j in jobs if isinstance(j, dict)]
    titles = [t for t in titles if t]
    departments: list[str] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        for dept in job.get("departments") or []:
            if isinstance(dept, dict) and dept.get("name"):
                departments.append(str(dept["name"]))
    if not titles:
        return None
    return "greenhouse", len(titles), titles, departments


def _probe_lever(token: str) -> tuple[str, int, list[str], list[str]] | None:
    url = f"https://api.lever.co/v0/postings/{token}?mode=json"
    result = http_json(url)
    if result is None:
        return None
    status, payload = result
    if status != 200 or not isinstance(payload, list):
        return None
    titles, departments = [], []
    for job in payload:
        if not isinstance(job, dict):
            continue
        if job.get("text"):
            titles.append(str(job["text"]).strip())
        team = (job.get("categories") or {}).get("team")
        if team:
            departments.append(str(team))
    if not titles:
        return None
    return "lever", len(titles), titles, departments


def _job_fields(jobs: list[Any], title_key: str, dept_key: str) -> tuple[list[str], list[str]]:
    titles, departments = [], []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        if job.get(title_key):
            titles.append(str(job[title_key]).strip())
        if job.get(dept_key):
            departments.append(str(job[dept_key]).strip())
    return [t for t in titles if t], [d for d in departments if d]


PROBES = {
    "ashby": _probe_ashby,
    "greenhouse": _probe_greenhouse,
    "lever": _probe_lever,
}


def board_url_for(ats: str, token: str) -> str:
    if ats == "ashby":
        return f"https://jobs.ashbyhq.com/{token}"
    if ats == "greenhouse":
        return f"https://job-boards.greenhouse.io/{token}"
    return f"https://jobs.lever.co/{token}"


def verify_candidate(candidate: Candidate) -> VerifiedBoard | None:
    slugs = slug_variants(candidate.name)
    for ats in ATS_ORDER:
        probe = PROBES[ats]
        for slug in slugs:
            log(f"  probe {ats}: {slug}")
            try:
                hit = probe(slug)
            finally:
                time.sleep(PROBE_DELAY_SECONDS)
            if hit is None:
                continue
            matched_ats, count, titles, departments = hit
            return VerifiedBoard(
                candidate=candidate,
                ats=matched_ats,
                token=slug,
                board_url=board_url_for(matched_ats, slug),
                job_count=count,
                job_titles=titles,
                job_departments=departments,
                top_titles=[],
                priority_job_count=0,
            )
    return None


# ---------------------------------------------------------------------------
# 4. Title ranking
# ---------------------------------------------------------------------------


def rank_titles(
    board: VerifiedBoard, high_terms: list[tuple[str, re.Pattern[str]]],
    exclude_terms: list[tuple[str, re.Pattern[str]]],
) -> None:
    scored: list[tuple[str, float]] = []
    priority = 0
    seen_titles: set[str] = set()
    for title in board.job_titles:
        key = title.lower()
        if key in seen_titles:
            continue
        seen_titles.add(key)
        if any(p.search(title) for _, p in exclude_terms):
            continue
        hits = [term for term, p in high_terms if p.search(title)]
        if hits:
            priority += 1
        # Longer phrases ("Data Center Automation") outrank generic ones ("Intern").
        score = sum(1.0 + 0.15 * len(h) for h in hits)
        if score:
            scored.append((title, score))
    scored.sort(key=lambda item: item[1], reverse=True)
    board.top_titles = scored[:3]
    board.priority_job_count = priority

    evidence = " ".join(board.job_titles + board.job_departments).lower()
    board.industry_hints = {term for term in STRONG_KEYWORDS if term in evidence}


# ---------------------------------------------------------------------------
# 5. Output
# ---------------------------------------------------------------------------


def yaml_quote(value: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .&'\-]*", value) and ": " not in value:
        return value
    return "'" + value.replace("'", "''") + "'"


def companies_yaml_block(board: VerifiedBoard, today: date) -> str:
    company = board.candidate.name
    enrichment = (
        "{'status': 'verified', 'source': 'hn_discovery', 'last_verified': "
        f"datetime.date({today.year}, {today.month}, {today.day})}}"
    )
    quoted = "'" + enrichment.replace("'", "''") + "'"
    lines = [
        f"- name: {yaml_quote(company)}",
        f"  ats: {board.ats}",
        f"  board_url: {board.board_url}",
        f"  board_token: {board.token}",
        f"  job_board_url: {board.board_url}",
        f"  careers_page: {board.board_url}",
        f"  enrichment: {quoted}",
    ]
    return "\n".join(lines)


def render_markdown(
    boards: list[VerifiedBoard],
    unverified: list[Candidate],
    stories: list[Story],
    days: int,
    probed: int,
    today: date,
) -> str:
    since = today - timedelta(days=days)
    out: list[str] = []
    out.append(f"# Company Discovery — {today.isoformat()}")
    out.append("")
    out.append(
        "Generated by `scripts/company_discovery.py` from Hacker News funding "
        f"stories in the last **{days} days** ({since.isoformat()} → {today.isoformat()})."
    )
    out.append("")
    out.append(
        f"- Stories scanned: **{len(stories)}** (deduped HN titles)  \n"
        f"- Candidates probed: **{probed}**  \n"
        f"- Boards verified live: **{len(boards)}**"
    )
    out.append("")
    out.append(
        "A board is listed only when its ATS API answered HTTP 200 with at least "
        "one live job. `careers_page` defaults to the ATS board — replace it with "
        "the company's own careers URL before merging if you know it."
    )
    out.append("")

    if boards:
        out.append("## Verified boards")
        out.append("")
        out.append("| # | Company | ATS | Token | Jobs | Priority jobs | Confidence | Best match |")
        out.append("|--:|---------|-----|-------|-----:|--------------:|:----------:|------------|")
        for i, board in enumerate(boards, 1):
            best = board.top_titles[0][0] if board.top_titles else "—"
            best = best.replace("|", "\\|")
            out.append(
                f"| {i} | {board.candidate.name.replace('|', '/')} | {board.ats} | "
                f"`{board.token}` | {board.job_count} | {board.priority_job_count} | "
                f"{board.confidence} | {best} |"
            )
        out.append("")
        low = [b for b in boards if b.confidence == "low"]
        if low:
            out.append(
                "**Low confidence** means no title or department on the board matched the "
                "industry keyword list — the slug may belong to a same-named company. "
                "Check the board before merging: "
                + ", ".join(f"{b.candidate.name} (`{b.token}`)" for b in low)
                + "."
            )
            out.append("")
        out.append("## Details & paste-ready entries")
        out.append("")
        for i, board in enumerate(boards, 1):
            cand = board.candidate
            out.append(f"### {i}. {cand.name} — {board.ats}, {board.job_count} live jobs")
            out.append("")
            out.append(f"- **Board:** {board.board_url}")
            out.append(
                f"- **Signal:** {len(cand.stories)} HN story/stories, "
                f"strong=({', '.join(sorted(cand.strong_hits)) or 'none'}), "
                f"weak=({', '.join(sorted(cand.weak_hits)) or 'none'})"
            )
            if board.industry_hints:
                out.append(
                    "- **Board evidence:** "
                    + ", ".join(sorted(board.industry_hints)[:8])
                )
            for story in cand.stories[:3]:
                stamp = story.created_at.date().isoformat()
                out.append(
                    f"  - [{story.title}]({story.url}) — {stamp}, {story.points} points"
                )
            if board.top_titles:
                titles = "; ".join(
                    f"{title} ({score:.1f})" for title, score in board.top_titles
                )
                out.append(f"- **Top titles:** {titles}")
            else:
                fallback = "; ".join(board.job_titles[:3])
                out.append(f"- **Top titles:** no high-priority match; live titles: {fallback}")
            out.append("")
            out.append("```yaml")
            out.append(companies_yaml_block(board, today))
            out.append("```")
            out.append("")
    else:
        out.append("## No boards verified this run")
        out.append("")

    if unverified:
        out.append("## Probed but unverified")
        out.append("")
        out.append("| Company | Reason |")
        out.append("|---------|--------|")
        for cand in unverified:
            out.append(
                f"| {cand.name.replace('|', '/')} | no live Ashby/Greenhouse/Lever "
                "board matched the slug guesses |"
            )
        out.append("")

    out.append("## Notes")
    out.append("")
    out.append(
        "- Proposals are candidates only: confirm the company is a real fit and "
        "not already tracked before appending to `job-scraping-app/config/companies.yaml`."
    )
    out.append(
        "- This script never edits `companies.yaml`; paste the YAML blocks by hand."
    )
    out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mine HN funding news for new companies and verify their ATS boards.",
    )
    parser.add_argument("--days", type=int, default=30, help="lookback window (default 30)")
    parser.add_argument(
        "--queries",
        type=Path,
        help="file of HN queries (one per line, or a YAML list); defaults to built-ins",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="extract candidates and print them; no ATS probes, no file written",
    )
    parser.add_argument(
        "--max-candidates",
        type=int,
        default=20,
        help="max candidates probed per run (default 20)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        help="output markdown path (default scripts/discovery_proposals/<date>.md)",
    )
    parser.add_argument(
        "--filtering",
        type=Path,
        default=DEFAULT_FILTERING,
        help="filtering.yaml providing titles.high_priority (read only)",
    )
    parser.add_argument(
        "--companies",
        type=Path,
        default=DEFAULT_COMPANIES,
        help="companies.yaml used to skip already-tracked companies (read only)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    today = date.today()

    queries = load_queries(args.queries) if args.queries else list(DEFAULT_QUERIES)
    if not queries:
        log("No queries configured.")
        return 2

    log(f"Scanning HN funding stories: {len(queries)} queries, last {args.days} days")
    stories = fetch_stories(queries, args.days)
    log(f"Collected {len(stories)} unique stories")

    known_names, known_tokens = load_known_companies(args.companies)
    candidates = build_candidates(stories, known_names)
    log(f"Extracted {len(candidates)} industry-fit candidates")

    if args.dry_run:
        print(f"{len(candidates)} candidates (dry run, no probes):")
        for cand in candidates:
            print(f"  - {cand.name:<30} score={cand.score:5.1f} slugs={','.join(slug_variants(cand.name))}")
        return 0

    if not args.filtering.exists():
        log(f"Missing filtering config: {args.filtering}")
        return 2
    high, exclude = load_high_priority_titles(args.filtering)
    high_terms = compile_terms(high)
    exclude_terms = compile_terms(exclude)

    to_probe = candidates[: args.max_candidates]
    boards: list[VerifiedBoard] = []
    unverified: list[Candidate] = []
    for cand in to_probe:
        log(f"Verifying {cand.name} (score {cand.score:.1f})")
        board = verify_candidate(cand)
        if board is None:
            unverified.append(cand)
            continue
        if board.token in known_tokens or normalize_company_key(board.token) in known_names:
            log(f"  skip {board.token}: already configured")
            continue
        rank_titles(board, high_terms, exclude_terms)
        boards.append(board)
        log(f"  ✓ {board.ats}/{board.token}: {board.job_count} jobs, "
            f"{board.priority_job_count} priority")

    boards.sort(
        key=lambda b: (b.confidence == "high", b.priority_job_count, b.job_count),
        reverse=True,
    )

    out_path = args.out or DEFAULT_OUT_DIR / f"{today.isoformat()}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        render_markdown(boards, unverified, stories, args.days, len(to_probe), today),
        encoding="utf-8",
    )
    log(f"Wrote {out_path.relative_to(REPO_ROOT) if out_path.is_relative_to(REPO_ROOT) else out_path}")
    print(f"Verified {len(boards)}/{len(to_probe)} probed boards -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
