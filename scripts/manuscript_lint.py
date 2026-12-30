#!/usr/bin/env python3
"""Read-only manuscript hygiene scanner, AI-style auditor, and post-edit fidelity gate.

Supported manuscript carriers:
  - Markdown / Quarto / R Markdown / plain text / tabular text:
      .md, .qmd, .rmd, .txt, .rst, .csv, .tsv
  - LaTeX (.tex): masks preamble, % comments, math environments, tabular/bib blocks,
      and citation/cross-reference commands; checks \\cite vs \\bibitem when an
      inline thebibliography environment is present.
  - Word (.docx): read-only stdlib XML extraction of body paragraphs, tables,
      footnotes, and endnotes (skips <w:del> tracked deletions, raw field codes,
      and reviewer comments; masks OMML equations).
  - PDF (.pdf): read-only layout-aware extraction (via pymupdf or pypdf fallback)
      supporting two-column reading order, header/footer & page-number removal,
      paragraph reconstruction, hyphen repair, and section-heading detection
      for --ref, profile, compare, and explicit file checks.

Modes:
  1. Default universal checks (low false-positive across disciplines):
     encoding/U+FFFD, local filesystem paths, raw equation blockquote residue,
     unresolved placeholders & chat residue, mixed CJK/ASCII punctuation,
     micro-prefix symbol splits (ug/µg/μg), US/UK spelling mixes, section
     numbering order & broken section cross-refs, heading/keywords trailing
     punctuation, Markdown table column & superscript footnote pairing,
     bidirectional Figure/Table/Equation/Supplementary numbering, subpanel
     coverage, and prefix-mix checks (plus --supplement cross-file .md/.docx/
     .tex/.pdf/.xlsx verification and DOCX generator metadata checks),
     bidirectional author-year and numeric citation checks (including order,
     gaps, duplicates, and Abstract citation warnings), Latin abbrev & range-
     overlap/unit-spacing/minus-sign checks, unbalanced parens & duplicate
     words, acronym lifecycle checks, parenthetical data and overloaded asides.
  2. Opt-in journal / author style flags (CLI or --config JSON):
     --strict-parens, --allow-paren, --no-em-dash, --no-tilde,
     --max-abstract-words N, --max-sentence-words N, --forbid TEXT,
     --count-dashes, --unit-variants A|B, --fail-on-placeholders, --strict.
  3. --style-audit (with optional --ref, --ref-section, --watch, --ignore):
     Advisory scan on masked prose for dash clusters, paragraph parenthetical
     clusters, symbol/arrow/slash chains, Tier-1/Tier-2 style markers,
     trailing participle commentary, rhetorical scaffolds, bilingual
     cross-paragraph N-gram recurrence, and normalized lexical/syntactic
     baseline drift against reference texts (reports locations/rates only).
  4. profile <refs...> [--section NAME] [--target DRAFT]
     [--target-section NAME] [--target-role content-only|approved-anchor]
     [--guide GUIDE] [--venue NAME] [--article-type TYPE]
     [--out VENUE-PROFILE.md] [--write-config .manuscript_lint.json]
     [--write-baseline .manuscript_lint.baseline.json] [--force]:
     Extract a reusable per-section writing profile (per-paper and pooled
     sentence length, paragraph pacing, dash/paren/semicolon density,
     informational hedging/reporting rates, top connectors), full-paper venue
     format & submission snapshot (headings, captions, table notes, display/
     citation conventions, declarations), optional Target-vs-Benchmark
     contrastive deltas, fast mechanical .manuscript_lint.json, and optional
     cached baseline JSON. Re-running on an existing VENUE-PROFILE.md updates
     only the targeted section and format block while preserving other sections
     and manual qualitative notes unless --force is passed.
  5. compare <before> <after> [--citation-section NAME]:
     Deterministic post-edit fidelity gate across any supported carriers
     (including .docx <-> .md/.tex), checking numbers, citations, display refs,
     advisory shifts in negation/direction/modality, and candidate author style
     preferences from revision diffs.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import re
import sys

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from lint_lib import (  # noqa: E402
    carriers as _carriers,
    checks as _checks,
    compare as _compare,
    layout as _layout,
    patterns as _patterns,
    profile_report as _profile_report,
    style_audit as _style_audit,
    submission_hygiene as _submission_hygiene,
    text_utils as _text_utils,
)

for _mod in (_patterns, _carriers, _text_utils, _checks, _submission_hygiene, _style_audit, _profile_report, _compare):
    for _name, _val in vars(_mod).items():
        if not (_name.startswith("__") and _name.endswith("__")):
            globals().setdefault(_name, _val)

# Explicit bindings for type-checkers and direct CLI calls
Finding = _patterns.Finding
iter_paths = _carriers.iter_paths
read_text = _carriers.read_text
parse_unit_groups = _text_utils.parse_unit_groups
check_supplement_files = _checks.check_supplement_files
check_highlights_file = _checks.check_highlights_file
check_carrier_hygiene = _submission_hygiene.check_carrier_hygiene
check_invisible_and_typography = _submission_hygiene.check_invisible_and_typography
check_submission_pack = _submission_hygiene.check_submission_pack
build_ref_baseline = _style_audit.build_ref_baseline
_load_cached_ref_baseline = _style_audit._load_cached_ref_baseline
write_baseline_cache = _style_audit.write_baseline_cache
scan_file = _style_audit.scan_file
load_config = _profile_report.load_config
write_lint_config = _profile_report.write_lint_config
build_style_profile_report = _profile_report.build_style_profile_report
format_style_profile_markdown = _profile_report.format_style_profile_markdown
merge_venue_profile_markdown = _profile_report.merge_venue_profile_markdown
run_compare = _compare.run_compare
format_compare_markdown = _compare.format_compare_markdown


def _layout_only(args: argparse.Namespace) -> int:
    sources = [(Path(p), "Example") for p in args.refs]
    if args.guide:
        sources.append((Path(args.guide), "Guide"))
    if args.template:
        sources.append((Path(args.template), "Template"))
    if args.target:
        sources.append((Path(args.target), "Output"))
    if not sources:
        raise ValueError("supply a PDF, DOCX or DOTX")
    items = [_layout.inspect_layout(p, role) for p, role in sources]
    diffs = (_layout.compare_template(items[-2], items[-1])
             if args.template and args.target else [])
    rendered = _layout.render_layout(items)
    if args.out:
        if args.target:
            raise ValueError("inspect --target separately, outside the reusable venue profile")
        if any("unavailable" in item for item in items):
            raise ValueError("layout unavailable, no update: " + str(
                [(item["source"], item["unavailable"]) for item in items if "unavailable" in item]))
        dest = Path(args.out)
        if dest.suffix.lower() != ".md" or any(p.resolve() == dest.resolve() for p, _ in sources):
            raise ValueError("choose a separate Markdown layout profile")
        if dest.is_file():
            existing = dest.read_text(encoding="utf-8-sig")
            venue = re.search(r"(?m)^- Target venue:\s*(.+)$", existing)
            if args.venue and (not venue or args.venue.casefold() != venue[1].strip().casefold()):
                raise ValueError("unmatched venue, use a separate layout profile")
            rendered = _layout.merge_layout(existing, items)
        elif args.venue:
            rendered = f"# Layout evidence\n\n- Target venue: {args.venue}\n\n" + rendered
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(rendered.rstrip() + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps({"layout": items, "review": diffs}, ensure_ascii=False, indent=2))
    else:
        print(rendered)
        if args.template and args.target:
            print("\nDirect settings to review (inheritance and rendered pages still need inspection):")
            print("\n".join("- " + d for d in diffs) or "No explicit differences detected.")
    return int(any("unavailable" in item for item in items))


def _main_profile(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="manuscript_lint.py profile",
        description="Extract a reusable venue format snapshot, per-section writing profile, and optional target delta",
    )
    parser.add_argument("refs", nargs="*", help="Reference files or directories (individual files for --layout-only)")
    parser.add_argument("--template", help="Local submission template (.docx, .dotx or .pdf), kept separate from prose")
    parser.add_argument("--layout-only", action="store_true", help="Inspect layout without requiring prose. Compare Word settings with --template and --target")
    parser.add_argument("--section", default=None, help="Extract only matching section (e.g. Discussion, Introduction)")
    parser.add_argument("--target", default=None, help="Optional target draft file for contrastive delta")
    parser.add_argument("--target-section", default=None, help="Section to extract from --target (defaults to --section)")
    parser.add_argument(
        "--target-role",
        choices=("content-only", "approved-anchor", "anchor"),
        default=None,
        help="Whether --target is a content-only AI/rough draft or an approved-anchor voice ('anchor' accepted as alias)",
    )
    parser.add_argument("--guide", default=None, help="Optional local Guide for Authors file (.md/.txt/.docx/.pdf)")
    parser.add_argument("--venue", default=None, help="Optional target journal or conference name")
    parser.add_argument("--article-type", default=None, help="Optional article type (e.g. Research Article, Letter, Review)")
    parser.add_argument("--out", default=None, help="Optional path to write/merge Markdown profile (e.g. VENUE-PROFILE.md)")
    parser.add_argument("--write-config", default=None, help="Optional path to write/merge fast mechanical .manuscript_lint.json")
    parser.add_argument("--write-baseline", default=None, help="Optional path to write/merge cached section baseline JSON (e.g. .manuscript_lint.baseline.json)")
    parser.add_argument("--force", action="store_true", help="Overwrite --out, --write-config, and --write-baseline from scratch instead of merging")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)

    if args.layout_only:
        if args.write_config or args.write_baseline or args.section or args.force:
            parser.error("--layout-only updates layout evidence only, without --force or prose options")
        try:
            return _layout_only(args)
        except (OSError, ValueError) as exc:
            print(f"layout error: {exc}", file=sys.stderr)
            return 1
    if not args.refs:
        parser.error("supply references or use --layout-only")
    if args.template and not Path(args.template).is_file():
        parser.error("template not found")
    baseline_config_ref = None
    if args.write_baseline:
        base_resolved = Path(args.write_baseline).resolve()
        anchor_file = args.write_config or args.out
        if anchor_file:
            anchor_parent = Path(anchor_file).resolve().parent
            try:
                baseline_config_ref = Path(os.path.relpath(base_resolved, anchor_parent)).as_posix()
            except ValueError:
                baseline_config_ref = base_resolved.name
        else:
            baseline_config_ref = Path(args.write_baseline).name

    try:
        report = build_style_profile_report(
            args.refs,
            template_path=Path(args.template) if args.template else None,
            section_query=args.section,
            target_path=Path(args.target) if args.target else None,
            target_section=args.target_section,
            target_role=args.target_role,
            guide_path=Path(args.guide) if args.guide else None,
            venue=args.venue,
            article_type=args.article_type,
            baseline_config_ref=baseline_config_ref,
        )
    except (OSError, ValueError) as exc:
        print(f"profile error: {exc}", file=sys.stderr)
        return 1

    if not report:
        detail = f" matching section {args.section!r}" if args.section else ""
        print(f"profile error: no readable reference prose found{detail}", file=sys.stderr)
        return 1

    rendered_md = format_style_profile_markdown(report)
    output_md = rendered_md
    try:
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            if out_path.is_file() and not args.force:
                if report.get("profile") is None:
                    print(
                        f"profile warning: skipped updating existing {out_path} because no usable benchmark prose was extracted (pass --force to overwrite)",
                        file=sys.stderr,
                    )
                else:
                    output_md = merge_venue_profile_markdown(out_path.read_text(encoding="utf-8"), report)
                    out_path.write_text(output_md.rstrip() + "\n", encoding="utf-8")
            else:
                out_path.write_text(rendered_md.rstrip() + "\n", encoding="utf-8")
        if args.write_baseline and report.get("baseline") and report["baseline"].get("profile"):
            write_baseline_cache(
                Path(args.write_baseline),
                report["baseline"],
                force=args.force,
                venue=args.venue,
            )
        if args.write_config and isinstance(report.get("format_snapshot"), dict):
            write_lint_config(
                Path(args.write_config),
                report["format_snapshot"]["suggested_config"],
                force=args.force,
                venue=args.venue,
                guide_path=args.guide,
            )
    except (OSError, ValueError) as exc:
        print(f"profile error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        json_out = {k: v for k, v in report.items() if k != "baseline"}
        print(json.dumps(json_out, ensure_ascii=False, indent=2))
    else:
        print(output_md)
    return int(bool(report["comparison_blocked"]))


def _main_compare(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="manuscript_lint.py compare", description="Post-edit fidelity gate")
    parser.add_argument("before", help="Path to original manuscript file")
    parser.add_argument("after", help="Path to revised manuscript file")
    parser.add_argument("--citation-section", metavar="NAME",
                        help="Also compare distinct citation labels in one section (advisory only)")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)

    before_path = Path(args.before)
    after_path = Path(args.after)
    before_text, b_err = read_text(before_path)
    after_text, a_err = read_text(after_path)
    if (b_err and not before_text) or (a_err and not after_text):
        msg = b_err or a_err or "unable to read file"
        print(f"compare error: {msg}", file=sys.stderr)
        return 1

    report = run_compare(
        before_text,
        after_text,
        before_is_tex=before_path.suffix.lower() == ".tex",
        after_is_tex=after_path.suffix.lower() == ".tex",
        citation_section=args.citation_section,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_compare_markdown(report, args.before, args.after))
    return 0 if report["hard_gate_passed"] else 2


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args_list = sys.argv[1:] if argv is None else argv
    if args_list[:1] == ["compare"]:
        return _main_compare(args_list[1:])
    if args_list[:1] == ["profile"]:
        return _main_profile(args_list[1:])

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="text files or directories to scan, default: current directory")
    parser.add_argument("--config", help="optional JSON config file supplying project-specific lint options")
    parser.add_argument("--count-dashes", action="store_true", help="report em-dash and double-hyphen runs")
    parser.add_argument("--no-em-dash", action="store_true", help="flag any em-dash (—) as error")
    parser.add_argument("--no-tilde", action="store_true", help="flag informal numeric tilde (~80) as error")
    parser.add_argument("--strict-parens", action="store_true", help="also disallow other non-standard parentheticals in prose")
    parser.add_argument("--allow-paren", action="append", default=[], metavar="TEXT", help="allow this exact parenthetical content in default or strict checks, repeatable")
    parser.add_argument("--max-abstract-words", type=int, default=None, help="fail if Abstract exceeds N English words or N Chinese chars")
    parser.add_argument("--max-sentence-words", type=int, default=None, help="warn on English prose sentences with >= N words")
    parser.add_argument("--forbid", action="append", default=[], metavar="TEXT", help="project-specific forbidden literal text, repeatable")
    parser.add_argument("--fail-on-placeholders", action="store_true", help="treat unresolved placeholders as errors (submission gate)")
    parser.add_argument("--strict", action="store_true", help="treat all warnings as errors")
    parser.add_argument(
        "--style-audit",
        action="store_true",
        help="report AI-style structural signals (dash clusters, parenthetical clusters, symbol chains, Tier-1/2 markers, scaffolds, and cross-paragraph N-grams)",
    )
    parser.add_argument("--watch", action="append", default=[], help="extra custom term to track under --style-audit")
    parser.add_argument("--ignore", action="append", default=[], help="protected term to exempt under --style-audit")
    parser.add_argument(
        "--ref",
        action="append",
        default=[],
        help="benchmark paper files/directories or a cached baseline .json (from profile --write-baseline) for normalized comparison",
    )
    parser.add_argument(
        "--ref-section",
        default=None,
        help="extract only matching section from --ref papers or cached baseline JSON (e.g. Discussion, Introduction)",
    )
    parser.add_argument(
        "--unit-variants",
        action="append",
        default=[],
        metavar="A|B|C",
        help="report a group when two or more supplied unit spellings occur, repeatable",
    )
    parser.add_argument(
        "--supplement",
        action="append",
        default=[],
        metavar="PATH",
        help="supplementary/appendix file or directory (.md/.docx/.tex/.pdf/.xlsx) for cross-file coverage & hygiene checks, repeatable",
    )
    parser.add_argument(
        "--highlights",
        default=None,
        metavar="PATH",
        help="optional Highlights file (.md/.txt/.docx) to verify bullet count and max characters per bullet",
    )
    parser.add_argument(
        "--max-highlight-chars",
        type=int,
        default=None,
        help="maximum characters per Highlight bullet including spaces (default: 85)",
    )
    parser.add_argument("--min-highlights", type=int, default=None, help="minimum Highlight bullets (default: 3)")
    parser.add_argument("--max-highlights", type=int, default=None, help="maximum Highlight bullets (default: 5)")
    parser.add_argument(
        "--require-section",
        action="append",
        default=[],
        metavar="NAME",
        help="required section or declaration (e.g. 'Data availability', 'CRediT'), repeatable",
    )
    parser.add_argument(
        "--double-blind",
        action="store_true",
        help="scan manuscript and --supplement files for identity leaks under double-blind review",
    )
    parser.add_argument(
        "--submission-pack",
        default=None,
        metavar="PATH",
        help="run holistic pre-submission checks (Word/LaTeX/PDF/figures/XLSX/archives/ODT/RTF metadata, assets, cross-file consistency, placeholders) on a submission folder or archive",
    )
    parser.add_argument(
        "--tex-strict-cite-tilde",
        action="store_true",
        help="warn when a LaTeX \\cite command lacks a preceding non-breaking space '~'",
    )
    parser.add_argument("--json", action="store_true", help="write findings and metrics as JSON")
    args = parser.parse_args(args_list)

    missing_inputs = [p for p in args.paths if not Path(p).exists()]
    if missing_inputs:
        print(f"lint error: path not found: {', '.join(missing_inputs)}", file=sys.stderr)
        return 1

    cfg = load_config(args.config)
    cfg_supps: list[str] = []
    for raw_s in cfg.get("supplement", []):
        if isinstance(raw_s, str) and raw_s.strip():
            sp = Path(raw_s)
            if not sp.is_absolute() and args.config:
                sp = Path(args.config).resolve().parent / sp
            cfg_supps.append(str(sp))
    supp_inputs = cfg_supps + list(args.supplement)
    missing_supps = [p for p in supp_inputs if not Path(p).exists()]
    if missing_supps:
        print(f"lint error: supplement path not found: {', '.join(missing_supps)}", file=sys.stderr)
        return 1

    highlights_path: Path | None = None
    raw_hl = args.highlights or cfg.get("highlights")
    if isinstance(raw_hl, str) and raw_hl.strip():
        hp = Path(raw_hl)
        if not args.highlights and not hp.is_absolute() and args.config:
            hp = Path(args.config).resolve().parent / hp
        if not hp.is_file():
            print(f"lint error: highlights path not found: {hp}", file=sys.stderr)
            return 1
        highlights_path = hp
    max_highlight_chars = (
        args.max_highlight_chars if args.max_highlight_chars is not None else int(cfg.get("max_highlight_chars", 85))
    )
    min_highlights = args.min_highlights if args.min_highlights is not None else int(cfg.get("min_highlights", 3))
    max_highlights = args.max_highlights if args.max_highlights is not None else int(cfg.get("max_highlights", 5))
    required_sections = list(cfg.get("required_sections", [])) + list(args.require_section)
    double_blind = args.double_blind or bool(cfg.get("double_blind", False))
    tex_strict_cite_tilde = args.tex_strict_cite_tilde or bool(cfg.get("tex_strict_cite_tilde", False))
    count_dashes = args.count_dashes or bool(cfg.get("count_dashes", False))
    no_em_dash = args.no_em_dash or bool(cfg.get("no_em_dash", False))
    no_tilde = args.no_tilde or bool(cfg.get("no_tilde", False))
    strict_parens = args.strict_parens or bool(cfg.get("strict_parens", False))
    fail_on_placeholders = args.fail_on_placeholders or bool(cfg.get("fail_on_placeholders", False))
    strict = args.strict or bool(cfg.get("strict", False))
    ref_paths = list(cfg.get("ref", [])) + list(args.ref)
    ref_section = args.ref_section if args.ref_section is not None else cfg.get("ref_section")
    cfg_baseline = cfg.get("ref_baseline")
    style_audit = (
        args.style_audit
        or bool(cfg.get("style_audit", False))
        or bool(args.ref)
        or bool(args.ref_section and (ref_paths or cfg_baseline))
    )
    max_abstract_words = args.max_abstract_words if args.max_abstract_words is not None else cfg.get("max_abstract_words")
    max_sentence_words = args.max_sentence_words if args.max_sentence_words is not None else cfg.get("max_sentence_words")
    forbid_patterns = list(cfg.get("forbid", [])) + list(args.forbid)
    allowed_parens = set(cfg.get("allowed_parens", [])) | set(args.allow_paren)
    watch_terms = list(cfg.get("watch", [])) + list(args.watch)
    ignore_terms = list(cfg.get("ignore", [])) + list(args.ignore)
    unit_groups = parse_unit_groups(list(cfg.get("unit_variants", [])) + list(args.unit_variants))

    pack_path: Path | None = None
    if args.submission_pack:
        pack_path = Path(args.submission_pack)
        if not pack_path.exists():
            print(f"lint error: submission pack path not found: {pack_path}", file=sys.stderr)
            return 1

    target_paths = iter_paths(args.paths) if (args.paths or pack_path is None) else []
    supp_paths = iter_paths(supp_inputs, include_spreadsheets=True) if supp_inputs else []
    supp_path_set = {p.resolve() for p in supp_paths}
    if supp_path_set:
        target_paths = [p for p in target_paths if p.resolve() not in supp_path_set]
    if highlights_path is not None:
        hl_resolved = highlights_path.resolve()
        target_paths = [p for p in target_paths if p.resolve() != hl_resolved]
    ref_baseline = None
    ref_notices: list[str] = []
    ref_requested = bool(style_audit and (ref_paths or (isinstance(cfg_baseline, str) and cfg_baseline.strip())))
    ref_missing_input = False
    ref_skipped_no_section_arg = False
    if style_audit:
        if ref_paths:
            ref_baseline = build_ref_baseline(ref_paths, section_query=ref_section, allowed_parens=allowed_parens or None)
            if ref_baseline.get("success_count", 0) == 0:
                ref_missing_input = True
                ref_notices.append(
                    f"[GAP] Reference comparison blocked: 0/{ref_baseline.get('requested_count', 0)} reference source(s) usable"
                    + (f" for section {ref_section!r}." if ref_section else ".")
                )
        elif isinstance(cfg_baseline, str) and cfg_baseline.strip():
            base_p = Path(cfg_baseline)
            if not base_p.is_absolute() and args.config:
                base_p = Path(args.config).resolve().parent / base_p
            if not base_p.is_file():
                ref_missing_input = True
                ref_notices.append(
                    f"[GAP] Configured ref_baseline not found: {base_p}; reference comparison could not run."
                )
            elif ref_section:
                ref_baseline = _load_cached_ref_baseline(base_p, section_query=ref_section)
                if ref_baseline is None:
                    ref_missing_input = True
                    ref_notices.append(f"[GAP] Configured ref_baseline is invalid JSON or schema: {base_p}.")
                elif ref_baseline.get("success_count", 0) == 0:
                    ref_missing_input = True
                    ref_notices.append(
                        f"[GAP] {base_p.name}: {ref_baseline['skipped_sources'][0]['reason']}."
                    )
            else:
                loaded_all = _load_cached_ref_baseline(base_p, section_query=None)
                if loaded_all is None:
                    ref_missing_input = True
                    ref_notices.append(f"[GAP] Configured ref_baseline is invalid JSON or schema: {base_p}.")
                elif loaded_all.get("success_count"):
                    ref_baseline = loaded_all
                elif loaded_all.get("skipped_sources"):
                    reason = loaded_all["skipped_sources"][0].get("reason", "")
                    if "rebuild" in reason:
                        ref_notices.append(f"[GAP] {base_p.name}: {reason}.")
                    avail = loaded_all["skipped_sources"][0].get("all_headings") or []
                    if avail:
                        ref_skipped_no_section_arg = True
                        ref_notices.append(
                            f"[INFO] Cached ref_baseline ({base_p.name}) has section baselines [{', '.join(avail)}]; pass --ref-section <Section> to run section drift."
                        )
    if ref_baseline and ref_baseline.get("offline_sources"):
        ref_notices.append("[INFO] Offline references, using saved snapshot: " +
                           ", ".join(ref_baseline["offline_sources"]))
    all_findings: list[Finding] = []
    all_metrics: list[dict] = []
    for path in target_paths:
        f_list, metrics = scan_file(
            path,
            unit_groups,
            count_dashes=count_dashes,
            no_em_dash=no_em_dash,
            no_tilde=no_tilde,
            strict_parens=strict_parens,
            max_abstract_words=max_abstract_words,
            max_sentence_words=max_sentence_words,
            forbid_patterns=forbid_patterns,
            fail_on_placeholders=fail_on_placeholders,
            allowed_parens=allowed_parens or None,
            style_audit=style_audit,
            extra_terms=watch_terms,
            ignore_terms=ignore_terms,
            ref_baseline=ref_baseline,
            has_external_supplements=bool(supp_paths),
            required_sections=required_sections or None,
            double_blind=double_blind,
            tex_strict_cite_tilde=tex_strict_cite_tilde,
        )
        all_findings.extend(f_list)
        all_metrics.append(metrics)

    supp_summary: dict | None = None
    if supp_paths:
        supp_findings, supp_summary = check_supplement_files(
            target_paths,
            supp_paths,
            fail_on_placeholders=fail_on_placeholders,
            double_blind=double_blind,
        )
        all_findings.extend(supp_findings)

    hl_summary: dict | None = None
    if highlights_path is not None:
        hl_findings, hl_summary = check_highlights_file(
            highlights_path,
            max_chars=max_highlight_chars,
            min_items=min_highlights,
            max_items=max_highlights,
            fail_on_placeholders=fail_on_placeholders,
        )
        all_findings.extend(hl_findings)

    pack_summary: dict | None = None
    if pack_path is not None:
        pack_findings, pack_summary = check_submission_pack(
            pack_path,
            double_blind=double_blind,
            fail_on_placeholders=fail_on_placeholders,
            required_sections=required_sections or None,
            max_highlight_chars=max_highlight_chars,
            min_highlights=min_highlights,
            max_highlights=max_highlights,
        )
        all_findings.extend(pack_findings)
        ref_notices.extend(pack_summary.get("notices", []))

    style_kinds = {
        "dash-cluster", "paren-cluster", "symbol-chain", "tier1-style", "tier2-cluster",
        "trailing-participle", "empty-preface", "rhetorical-scaffold", "opener-recurrence",
        "reporting-recurrence", "ordinal-scaffold", "phrase-recurrence", "ref-excess", "ref-style-drift",
    }
    ref_kinds = {"ref-excess", "ref-style-drift"}
    supp_kinds = {"supp-missing", "supp-uncited", "supp-prefix-mix"}
    hl_kinds = {"highlight-count", "highlight-length"}
    pack_kinds = {
        "pack-missing", "pack-title-mismatch", "pack-email-mismatch", "duplicate-affiliation",
        "pack-junk-file", "pack-empty-file", "pack-oversize", "pack-filename",
        "pack-source-file", "pack-figure-missing", "legacy-format", "carrier-read-error",
        "docx-meta", "docx-custom-meta", "docx-tracked-changes", "docx-track-revisions-on",
        "docx-comments", "docx-protected", "docx-macro-enabled", "docx-external-image", "docx-broken-media",
        "pdf-corrupt", "pdf-encrypted", "pdf-unembedded-font", "pdf-blank-page",
        "xlsx-hidden-sheet", "xlsx-external-link", "xlsx-formula-error", "xlsx-comments",
        "odt-tracked-changes", "odt-comments",
        "figure-corrupt", "figure-low-dpi", "figure-low-res", "figure-tiff-alpha",
        "figure-svg-bounds", "figure-eps-bbox",
        "tex-build-artifact", "tex-label-space", "tex-label-dup", "tex-ref-missing",
        "tex-case-mismatch", "tex-missing-asset", "tex-bib-missing",
        "invisible-char", "word-dash-mix", "quote-style-mix",
    }
    special_kinds = style_kinds | supp_kinds | hl_kinds | {"blind-leak", "missing-section"}

    has_mech_findings = any(f.kind not in special_kinds for f in all_findings)
    has_style_findings = any(f.kind in style_kinds for f in all_findings)
    has_ref_findings = any(f.kind in ref_kinds for f in all_findings)

    if not ref_requested:
        ref_status = "not_requested"
    elif ref_missing_input:
        ref_status = "missing_input"
    elif ref_skipped_no_section_arg or (all_metrics and all(m.get("ref_skip_reason") for m in all_metrics)):
        ref_status = "skipped"
    elif has_ref_findings:
        ref_status = "findings"
    else:
        ref_status = "completed"

    checks_status = {
        "mechanical": "findings" if has_mech_findings else "completed",
        "style_audit": (
            "not_requested" if not style_audit else ("findings" if has_style_findings else "completed")
        ),
        "reference_comparison": ref_status,
        "required_sections": (
            "not_requested"
            if not required_sections
            else ("findings" if any(f.kind == "missing-section" for f in all_findings) else "completed")
        ),
        "double_blind": (
            "not_requested"
            if not double_blind
            else ("findings" if any(f.kind == "blind-leak" for f in all_findings) else "completed")
        ),
        "supplement": (
            "not_requested"
            if supp_summary is None
            else ("findings" if any(f.kind in supp_kinds for f in all_findings) else "completed")
        ),
        "highlights": (
            "not_requested"
            if hl_summary is None
            else ("findings" if any(f.kind in hl_kinds for f in all_findings) else "completed")
        ),
        "submission_pack": (
            "not_requested"
            if pack_summary is None
            else ("findings" if any(f.kind in (pack_kinds | {"placeholder", "local-path", "blind-leak", "missing-section"} | hl_kinds) for f in all_findings) else "completed")
        ),
    }
    if not target_paths and pack_summary is None:
        checks_status["mechanical"] = "missing_input"
    elif not target_paths and pack_summary is not None:
        checks_status["mechanical"] = "not_requested"

    if args.json:
        print(
            json.dumps(
                {
                    "checks": checks_status,
                    "notices": ref_notices,
                    "metrics": all_metrics,
                    "findings": [asdict(item) for item in all_findings],
                    **({"ref_baseline": ref_baseline} if ref_baseline is not None else {}),
                    **({"supplement_summary": supp_summary} if supp_summary is not None else {}),
                    **({"highlights_summary": hl_summary} if hl_summary is not None else {}),
                    **({"submission_pack_summary": pack_summary} if pack_summary is not None else {}),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print("CHECKS: " + ", ".join(f"{k}={v}" for k, v in checks_status.items()))
        for notice in ref_notices:
            print(notice)
        if ref_baseline is not None:
            print(f"References used: {ref_baseline['success_count']} / {ref_baseline['requested_count']} requested")
            for source in ref_baseline["sources"] + ref_baseline["skipped_sources"]:
                detail = source.get("reason") or ", ".join(source["matched_headings"]) or "full body"
                print(f"  {source['path']} ({source['backend'] or 'no backend'}): {detail}")
            if not ref_baseline["sources"]:
                print("Reference comparison blocked: no usable reference prose")
        for m in all_metrics:
            if m.get("ref_skip_reason"):
                print(f"[INFO] {m['path']}: {m['ref_skip_reason']}")
        for item in all_findings:
            print(f"[{item.severity.upper()}] {item.path}:{item.line}:{item.column}: {item.kind}: {item.detail}")
        for m in all_metrics:
            abs_u = m.get("abstract_unit") or ("c" if m["language"] == "zh" else "w")
            abs_str = f"abstract={m['abstract_words']}{abs_u}, " if m["abstract_words"] is not None else ""
            print(
                f"SUMMARY {m['path']} ({m['carrier']}/{m['language']}): {abs_str}parens={m['total_parens']}, "
                f"refs={m['references_count']}, errors={m['errors']}, warnings={m['warnings']}"
            )
        if supp_summary is not None:
            print(
                f"SUPPLEMENT CHECK ({len(supp_summary['supplement_files'])} file(s)): "
                f"cited={supp_summary['cited_count']}, defined={supp_summary['defined_count']}, "
                f"errors={supp_summary['errors']}, warnings={supp_summary['warnings']}"
            )
        if hl_summary is not None:
            print(
                f"HIGHLIGHTS CHECK ({hl_summary['path']}): "
                f"bullets={hl_summary['bullets']}, max_len={hl_summary['max_len']}/{hl_summary['limit']}c, "
                f"errors={hl_summary['errors']}, warnings={hl_summary['warnings']}"
            )
        if pack_summary is not None:
            print(
                f"SUBMISSION PACK CHECK ({pack_summary['dir']}): "
                f"files={len(pack_summary['files'])}, errors={pack_summary['errors']}, warnings={pack_summary['warnings']}"
            )

    has_error = any(f.severity == "error" for f in all_findings)
    has_warn = any(f.severity == "warn" for f in all_findings)
    return 1 if (has_error or ref_missing_input or (strict and has_warn)) else 0


if __name__ == "__main__":
    sys.exit(main())
