#!/usr/bin/env python3
"""
Validate, render, page-check, and stage a tailored RenderCV YAML for Aaron Guo.

Usage:
  uv run --python 3.12 --no-project --with ruamel.yaml --with pyyaml --with pydantic --with openai --with python-dotenv --with "rendercv[full]" \
    python scripts/tailor_and_verify.py \
      --yaml generated_cvs/my_job.yaml \
      --pdf generated_cvs/my_job.pdf \
      --company "Company Name" \
      --title "Exact Role Title" \
      --max-pages 1
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ruamel.yaml import YAML

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import ai_tailor
import cv_bridge


def _iter_strings(obj, path: str = ""):
    """Yield (dotted_path, value) for all string values inside a nested dict/list."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            yield from _iter_strings(item, f"{path}[{idx}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            sub = f"{path}.{k}" if path else str(k)
            yield from _iter_strings(v, sub)


def check_contract(
    master_cv: dict,
    tailored_cv: dict,
    *,
    allow_multi_site: bool = False,
    allow_okta: bool = False,
) -> tuple[list[str], list[str]]:
    """
    Validate tailored CV YAML against Master_CV.yaml integrity + Aaron's CV contract.
    Returns (errors, warnings).
    """
    errors: list[str] = []
    warnings: list[str] = []

    sections = (tailored_cv.get("cv") or {}).get("sections") or {}
    if "summary" in sections and list(sections.keys())[0] != "summary":
        errors.append(f"SECTION_ORDER: 'summary' must be the first key in cv.sections, found order {list(sections.keys())}")
    ok, violations = ai_tailor.validate_integrity(master_cv, sections)
    if not ok:
        errors.extend(violations)

    # Check header anchors
    cv_node = tailored_cv.get("cv") or {}
    if (cv_node.get("location") or "").strip() != "Memphis, TN":
        warnings.append(f"Expected cv.location='Memphis, TN', found {cv_node.get('location')!r}")

    # Check zero em-dashes and banned anti-patterns in visible sections
    banned_patterns = [
        (r"3,?400\+", "Raw commit count '3,400+' is banned in tailored PDFs"),
        (r"3,?800\s+commits", "Raw commit count '3,800 commits' is banned"),
        (r"80\+\s*hr", "Hours worked ('80+ hr/week') is banned in tailored PDFs"),
        (r"\(~\d+\s*weeks?\)|in\s+\*{0,2}~\d+\s*weeks?\*{0,2}", "Avoid build-duration flex (~4 weeks); emphasize system durability & mechanics instead"),
    ]
    if not allow_multi_site:
        banned_patterns.append((r"(?:\*\*|\b)8\+(?:\*\*|\b)\s+(?:\w+\s+){0,2}(?:sites|facilities|campuses)", "Site scope should be calibrated to 1-2 primary sites unless --allow-multi-site"))
    if not allow_okta:
        banned_patterns.append((r"\bOkta\b|\bRBAC\b", "Okta/RBAC noise should be omitted unless JD specifically asks for IAM/SSO (--allow-okta)"))

    for sec_name in ("summary", "experience", "projects", "skills"):
        sec_val = sections.get(sec_name)
        if sec_val is None:
            continue
        for p, text in _iter_strings(sec_val, sec_name):
            if "\u2014" in text:
                errors.append(f"EM_DASH: Found em-dash (\u2014) at {p}: {text!r}")
            for pat, msg in banned_patterns:
                if re.search(pat, text, re.IGNORECASE):
                    errors.append(f"CONTRACT: {msg} (at {p})")

    # Verify SpaceXAI roles preserve expected FT & Intern timeline anchors if present
    exp = sections.get("experience") or []
    xai_titles = {(r.get("position") or "").strip(): (r.get("date") or "").strip() for r in exp if (r.get("company") or "").strip() == "SpaceXAI"}
    if "Software Automation Controls Engineer" in xai_titles:
        if "2026-09" not in xai_titles["Software Automation Controls Engineer"]:
            errors.append(f"DATE_DRIFT: FT date must start 2026-09, got {xai_titles['Software Automation Controls Engineer']!r}")
    if "Controls Engineering Intern" in xai_titles:
        if "2026-06" not in xai_titles["Controls Engineering Intern"] or "2026-08" not in xai_titles["Controls Engineering Intern"]:
            errors.append(f"DATE_DRIFT: Intern date must be 2026-06 – 2026-08, got {xai_titles['Controls Engineering Intern']!r}")

    return errors, warnings


def render_and_count_pages(yaml_path: Path, pdf_path: Path, png_dir: Path | None = None) -> tuple[Path, list[Path]]:
    """
    Render yaml_path using RenderCV inside a temp workspace next to rendercv/
    (or directly via rendercv CLI) and return (pdf_path, generated_png_paths).
    """
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rcv_") as tmpdir:
        tmp = Path(tmpdir)
        local_yaml = tmp / yaml_path.name
        shutil.copy2(yaml_path, local_yaml)
        out_dir = tmp / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        local_pdf_rel = Path("out") / pdf_path.name
        local_png_rel = Path("out") / f"{pdf_path.stem}.png"
        local_pdf = tmp / local_pdf_rel

        rendercv_bin = Path(sys.executable).with_name("rendercv")
        cmd = [
            str(rendercv_bin) if rendercv_bin.exists() else "rendercv",
            "render", local_yaml.name,
            "--pdf-path", str(local_pdf_rel),
            "--png-path", str(local_png_rel),
        ]
        proc = subprocess.run(cmd, cwd=str(tmp), capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"RenderCV failed (exit {proc.returncode}):\n{proc.stdout}\n{proc.stderr}")

        if not local_pdf.exists():
            raise FileNotFoundError(f"RenderCV exited 0 but {local_pdf} was not created")
        shutil.copy2(local_pdf, pdf_path)

        pngs = sorted(out_dir.glob(f"{pdf_path.stem}*.png"))
        copied_pngs: list[Path] = []
        if png_dir is not None:
            png_dir.mkdir(parents=True, exist_ok=True)
            for p in pngs:
                dest = png_dir / p.name
                shutil.copy2(p, dest)
                copied_pngs.append(dest)
            return pdf_path, copied_pngs
        return pdf_path, [Path(p.name) for p in pngs]


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate, render, and stage a tailored CV.")
    parser.add_argument("--yaml", required=True, help="Path to tailored RenderCV YAML")
    parser.add_argument("--pdf", help="Output PDF path (defaults to YAML stem + .pdf)")
    parser.add_argument("--company", default="", help="Target company name (for upload filename)")
    parser.add_argument("--title", default="", help="Target job title (for upload filename)")
    parser.add_argument("--max-pages", type=int, default=1, help="Fail if rendered PDF exceeds N pages (default: 1)")
    parser.add_argument("--png-dir", help="Optional directory to save rendered PNG previews (e.g. artifact scratch/)")
    parser.add_argument("--stage-uploads", help="Optional browser_sandbox/uploads dir to copy detailed download-name PDF")
    parser.add_argument("--allow-multi-site", action="store_true", help="Allow 8+ site claims (legacy overrides only)")
    parser.add_argument("--allow-okta", action="store_true", help="Allow Okta/RBAC bullets for IAM/Security JDs")
    args = parser.parse_args()

    yaml_path = Path(args.yaml).resolve()
    pdf_path = Path(args.pdf).resolve() if args.pdf else yaml_path.with_suffix(".pdf")
    master_path = REPO_ROOT / "rendercv" / "Master_CV.yaml"

    ry = YAML()
    ry.preserve_quotes = True
    master_cv = ry.load(master_path.read_text(encoding="utf-8"))
    tailored_cv = ry.load(yaml_path.read_text(encoding="utf-8"))

    errors, warnings = check_contract(
        master_cv,
        tailored_cv,
        allow_multi_site=args.allow_multi_site,
        allow_okta=args.allow_okta,
    )
    for w in warnings:
        print(f"WARN: {w}", file=sys.stderr)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 2

    png_dir = Path(args.png_dir).resolve() if args.png_dir else None
    rendered_pdf, pngs = render_and_count_pages(yaml_path, pdf_path, png_dir=png_dir)
    page_count = len(pngs)
    print(f"RENDER_OK: {rendered_pdf} ({rendered_pdf.stat().st_size} bytes, {page_count} page(s))")
    if page_count > args.max_pages:
        print(f"FAIL: Page count {page_count} exceeds --max-pages {args.max_pages}. Tighten bullets/spacing!", file=sys.stderr)
        return 3

    person = cv_bridge.person_name_from_yaml(yaml_path.read_text(encoding="utf-8"))
    dl_name = cv_bridge.resume_download_name(
        person=person,
        company=args.company,
        title=args.title,
        mode="job",
    )
    print(f"UPLOAD_FILENAME: {dl_name}")

    if args.stage_uploads:
        up_dir = Path(args.stage_uploads).resolve()
        up_dir.mkdir(parents=True, exist_ok=True)
        staged = up_dir / dl_name
        shutil.copy2(rendered_pdf, staged)
        print(f"STAGED_UPLOAD: {staged}")

    if png_dir:
        for p in pngs:
            print(f"PNG_PREVIEW: {p}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
