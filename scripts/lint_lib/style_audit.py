"""Prose profiling, cached reference baselines, style-audit scanner, and file scan orchestration."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import statistics

from .carriers import _read_carrier, iter_paths, read_text
from .benchmark_scope import EXTRACTOR, prepare, separated_query
from .checks import (
    _count_substantive_parens,
    _find_body_start_for_acronyms,
    _strip_standard_parens,
    check_abstract_citations,
    check_acronyms,
    check_citations_and_refs,
    check_decorative_bold,
    check_displays,
    check_docx_metadata,
    check_double_blind,
    check_latex_hygiene,
    check_micro_and_spelling,
    check_numbers_units_and_ranges,
    check_parentheses,
    check_punctuation_and_typos,
    check_required_sections,
    check_sections_and_headings,
    check_table_footnotes,
    check_tables,
)
from .patterns import (
    ARROW_CHAIN,
    ASSERTIVE_RE,
    DASH_RUN,
    EM_DASH,
    EMPTY_PREFACE_PATTERNS,
    EN_STOPWORDS,
    EN_TIER1_STYLE,
    EN_TIER2_STYLE,
    EN_WORD,
    EQ_RESIDUE,
    FUNC_NOTATION,
    HEDGE_RE,
    INFORMAL_TILDE,
    LOCAL_PATH,
    ORDINAL_SCAFFOLD,
    PLACEHOLDER_PATTERNS,
    REPORTING_VERBS,
    RHETORICAL_SCAFFOLDS,
    SKILL_ARTIFACT_NAMES,
    SLASH_CHAIN,
    STOCK_CONNECTORS,
    TEX_DASH_RUN,
    TRAILING_PARTICIPLE_RE,
    WORD_EXTENSIONS,
    ZH_BOUNDARY_STOP,
    ZH_CONNECTORS,
    ZH_TIER1_STYLE,
    ZH_TIER2_STYLE,
    Finding,
    add_line_finding,
)
from .text_utils import (
    _extract_section_text,
    _extract_section_with_lines,
    _is_declaration_heading,
    _mask_non_prose_sections,
    _normalize_plain_headings,
    _offset_to_line_col,
    _percentile,
    _prose_scale,
    _split_paragraphs_with_offsets,
    _split_sentences,
    extract_abstract,
    is_cjk_dominant,
    mask_code_and_math,
    mask_prose,
    split_sections,
)


def _mask_for_style(raw_text: str, is_tex: bool = False) -> tuple[str, bool]:
    raw_lines = raw_text.splitlines()
    ref_idx, cap_idx = split_sections(raw_lines)
    prose_masked = mask_prose(raw_text, mask_headings_and_quotes=True, is_tex=is_tex)
    style_masked = _mask_non_prose_sections(prose_masked, raw_lines, ref_idx, cap_idx=cap_idx)
    cjk_doc = is_cjk_dominant(style_masked or raw_text)
    return style_masked, cjk_doc


def compute_prose_profile(
    masked_prose: str,
    cjk_doc: bool | None = None,
    is_tex: bool = False,
    allowed_parens: set[str] | None = None,
) -> dict:
    """Compute quantitative syntactic and rhetorical profile on masked prose."""
    if cjk_doc is None:
        cjk_doc = is_cjk_dominant(masked_prose)
    paragraphs = _split_paragraphs_with_offsets(masked_prose)
    dash_pat = TEX_DASH_RUN if is_tex else DASH_RUN

    sent_lengths: list[int] = []
    sents_per_para: list[int] = []
    dash_count = 0
    paren_count = 0
    semicolon_count = 0

    for _, para in paragraphs:
        dash_count += len(dash_pat.findall(para))
        paren_count += _count_substantive_parens(para, cjk_doc, allowed_parens)
        para_no_std_parens = _strip_standard_parens(para, cjk_doc, allowed_parens)
        semicolon_count += len(re.findall(r"[;；]", para_no_std_parens))
        sents = _split_sentences(para)
        valid_in_para = 0
        for sent in sents:
            if cjk_doc:
                slen = len(re.findall(r"[\u4e00-\u9fff]", sent))
            else:
                slen = len(EN_WORD.findall(sent))
            if slen > 0:
                sent_lengths.append(slen)
                valid_in_para += 1
        if valid_in_para > 0:
            sents_per_para.append(valid_in_para)

    en_words, zh_chars = _prose_scale(masked_prose)
    unit_scale = zh_chars if cjk_doc else en_words
    lower_masked = masked_prose.lower()

    hedge_count = len(HEDGE_RE.findall(masked_prose))
    assertive_count = len(ASSERTIVE_RE.findall(masked_prose))

    conn_counts: Counter[str] = Counter()
    for conn in STOCK_CONNECTORS:
        c = len(re.findall(rf"\b{re.escape(conn)}\b", lower_masked))
        if c:
            conn_counts[conn] = c
    for conn in ZH_CONNECTORS:
        c = len(re.findall(re.escape(conn), masked_prose))
        if c:
            conn_counts[conn] = c

    tier1_counts: Counter[str] = Counter()
    for label, pat in EN_TIER1_STYLE:
        c = len(re.findall(pat, lower_masked))
        if c:
            tier1_counts[label] = c
    for label, pat in ZH_TIER1_STYLE:
        c = len(re.findall(pat, masked_prose))
        if c:
            tier1_counts[label] = c

    tier2_counts: Counter[str] = Counter()
    for label, pat in EN_TIER2_STYLE:
        c = len(re.findall(pat, lower_masked))
        if c:
            tier2_counts[label] = c
    for label, pat in ZH_TIER2_STYLE:
        c = len(re.findall(pat, masked_prose))
        if c:
            tier2_counts[label] = c

    verb_counts: Counter[str] = Counter()
    for label, pat_v in REPORTING_VERBS:
        c = len(re.findall(pat_v, lower_masked if label.isascii() else masked_prose))
        if c:
            verb_counts[label] = c
    total_verbs = sum(verb_counts.values())

    def _per_1k(val: int) -> float:
        return round((val / unit_scale) * 1000.0, 2) if unit_scale > 0 else 0.0

    sorted_lens = sorted(sent_lengths)
    mean_len = round(statistics.mean(sent_lengths), 2) if sent_lengths else 0.0
    stdev_len = round(statistics.stdev(sent_lengths), 2) if len(sent_lengths) >= 2 else 0.0
    paragraph_issue = None
    if sents_per_para and (statistics.median(sents_per_para) >= 12 or
                           (len(sents_per_para) <= 3 and unit_scale >= 350 * len(sents_per_para))):
        paragraph_issue = "few breaks between long runs of sentences"
    elif len(paragraphs) >= 5 and sum(
        not re.search(r'[.!?。！？]["”)]?\s*$', para) for _, para in paragraphs
    ) >= .6 * len(paragraphs):
        paragraph_issue = "frequent fragments without sentence endings"
    if not sents_per_para:
        paragraph_issue = "no body sentences"

    return {
        "language": "zh" if cjk_doc else "en",
        "en_words": en_words,
        "zh_chars": zh_chars,
        "unit_scale": unit_scale,
        "paragraphs": len(sents_per_para),
        "sentences": len(sent_lengths),
        "sentence_length": {
            "mean": mean_len,
            "stdev": stdev_len,
            "min": sorted_lens[0] if sorted_lens else 0,
            "p25": _percentile(sorted_lens, 0.25),
            "p75": _percentile(sorted_lens, 0.75),
            "max": sorted_lens[-1] if sorted_lens else 0,
        },
        "paragraph_issue": paragraph_issue,
        "mean_sents_per_para": None if paragraph_issue else round(statistics.mean(sents_per_para), 2),
        "counts": {
            "dashes": dash_count,
            "parens": paren_count,
            "semicolons": semicolon_count,
            "hedges": hedge_count,
            "assertives": assertive_count,
            "reporting_verbs": total_verbs,
        },
        "rates_per_1k": {
            "dashes": _per_1k(dash_count),
            "parens": _per_1k(paren_count),
            "semicolons": _per_1k(semicolon_count),
            "hedges": _per_1k(hedge_count),
            "assertives": _per_1k(assertive_count),
            "reporting_verbs": _per_1k(total_verbs),
        },
        "markers": {
            "connectors": dict(conn_counts.most_common()),
            "tier2": dict(tier2_counts.most_common()),
            "tier1": dict(tier1_counts.most_common()),
            "reporting_verbs": dict(verb_counts.most_common()),
        },
        "connector_rates_per_1k": {k: _per_1k(v) for k, v in conn_counts.most_common()},
        "tier2_rates_per_1k": {k: _per_1k(v) for k, v in tier2_counts.most_common()},
    }


def _profile_source(
    path: Path,
    section: str | None,
    allowed_parens: set[str] | None = None,
    raw_cache: dict[str, tuple[Path, str, bool]] | None = None,
) -> tuple[dict, str, dict | None]:
    source = {"path": str(path), "backend": None, "matched_headings": [], "all_headings": [], "section": section}
    if not path.is_file():
        source["reason"] = "directory contains no supported references" if path.is_dir() else "file not found"
        return source, "", None
    if path.name.lower() in SKILL_ARTIFACT_NAMES:
        source["reason"] = (
            "skill profile/context artifact (pass benchmark papers or a cached baseline .json to --ref)"
        )
        return source, "", None
    if path.suffix.lower() == ".json":
        source["reason"] = (
            "non-baseline JSON file (pass benchmark papers or a cached baseline .json from profile --write-baseline)"
        )
        return source, "", None
    text, error, source["backend"] = _read_carrier(path)
    if error or not text.strip():
        source["reason"] = error or "no extractable text"
        return source, "", None
    is_tex = path.suffix.lower() == ".tex"
    if raw_cache is not None:
        raw_cache[str(path)] = (path, text, is_tex)
    source["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    if not is_tex:
        text = prepare(text, pdf=path.suffix.lower() == ".pdf")
    text = _normalize_plain_headings(text, is_tex=is_tex)
    if is_tex:
        source["all_headings"] = [
            m.group(1).strip()
            for ln in text.splitlines()
            for m in [re.match(r"^\s*\\section\*?(?:\[[^\]]*\])?\{([^}]*)\}", ln)]
            if m
        ][:10]
    else:
        source["all_headings"] = [
            m.group(1).strip()
            for ln in text.splitlines()
            for m in [re.match(r"^##\s+(.+?)\s*$", ln)]
            if m and not _is_declaration_heading(m.group(1)) and not m.group(1).lower().startswith(("references", "参考文献", "figure captions", "图题"))
        ][:10]
    if section:
        text, source["matched_headings"], lines, _ = _extract_section_with_lines(text, section, is_tex)
        if not source["matched_headings"]:
            source["reason"] = f"no section matching {section!r}"
            return source, "", None
        source["normalized_lines"] = [min(lines), max(lines)]
        if separated_query(section, source["matched_headings"]):
            source["reason"] = "combined Results and Discussion; request the joint heading separately"
            return source, "", None
        if len(source["matched_headings"]) > 1:
            source["reason"] = "ambiguous section boundaries; select a single heading"
            return source, "", None
        if path.suffix.lower() == ".pdf" and section.casefold() in {"abstract", "摘要"}:
            if re.search(r"[a-zA-Z]{45,}", text):
                source["reason"] = "unreliable PDF word spacing; verify extracted text before profiling"
                return source, "", None
            if (re.search(r"@|(?:第一|通讯)作者简介|About the (?:first|corresponding) author", text, re.I)
                    or (section.lower() == "abstract" and len(re.findall(r"[\u4e00-\u9fff]", text)) > 30)):
                source["reason"] = "abstract contains author or body text; inspect original pages"
                return source, "", None
    masked, cjk = _mask_for_style(text, is_tex)
    profile = compute_prose_profile(masked, cjk, is_tex, allowed_parens)
    if not profile["sentences"]:
        source["reason"] = "no prose after masking"
        return source, "", None
    if source["backend"] == "pypdf":
        profile["paragraph_issue"] = "pypdf plain text lacks verified paragraph geometry"
        profile["mean_sents_per_para"] = None
    for key in ("en_words", "zh_chars", "paragraphs", "sentences", "paragraph_issue"):
        source[key] = profile[key]
    return source, masked, profile


def _load_cached_ref_baseline(cache_path: Path, section_query: str | None = None) -> dict | None:
    """Load a cached baseline JSON created by `profile --write-baseline`."""
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or "sections" not in data or not isinstance(data["sections"], dict):
        return None
    sections: dict = data["sections"]
    target_key = (section_query or "__all__").strip()
    matched_entry = None
    for k, v in sections.items():
        if isinstance(k, str) and k.strip().lower() == target_key.lower() and isinstance(v, dict):
            matched_entry = v
            break
    stale = ""
    offline = []
    if matched_entry is not None:
        if matched_entry.get("extractor") != EXTRACTOR:
            stale = "obsolete extractor"
        else:
            for src in matched_entry.get("sources", []):
                p = cache_path.parent / src["path"]
                if not p.is_file():
                    offline.append(p.name)
                elif hashlib.sha256(p.read_bytes()).hexdigest() != src.get("sha256"):
                    stale = f"changed benchmark {p.name}"
                    break
    if matched_entry is None or stale:
        avail = [k for k in sections if k != "__all__"]
        avail_str = ", ".join(avail) if avail else "full-body only"
        return {
            "en_words": 0,
            "zh_chars": 0,
            "counts": Counter(),
            "requested_count": 1,
            "success_count": 0,
            "section_query": section_query,
            "sources": [],
            "skipped_sources": [{
                "path": str(cache_path),
                "backend": "baseline-json",
                "matched_headings": [],
                "all_headings": avail,
                "section": section_query,
                "reason": (f"{stale}; rebuild the affected section from references" if stale else
                           f"cached baseline has no section matching {target_key!r} (available: {avail_str})"),
            }],
            "profile": None,
        }
    restored = dict(matched_entry)
    if offline:
        restored["offline_sources"] = offline
    restored["counts"] = Counter(matched_entry.get("counts", {}))
    return restored


def write_baseline_cache(
    cache_path: Path,
    baseline: dict,
    *,
    force: bool = False,
    venue: str | None = None,
) -> None:
    """Merge a section baseline into a reusable JSON cache without dropping other sections of the same venue."""
    sec_key = (baseline.get("section_query") or "__all__").strip()
    cur_venue = (venue or "").strip()
    payload: dict[str, object] = {"format_version": 1, "sections": {}}
    if cur_venue:
        payload["venue"] = cur_venue
    if cache_path.is_file() and not force:
        try:
            existing = json.loads(cache_path.read_text(encoding="utf-8-sig"))
        except ValueError as exc:
            raise ValueError(
                f"existing baseline cache {cache_path} is not valid JSON ({exc}); fix it or pass --force to overwrite"
            ) from exc
        if not isinstance(existing, dict) or not isinstance(existing.get("sections"), dict):
            raise ValueError(
                f"existing baseline cache {cache_path} has an unexpected schema; fix it or pass --force to overwrite"
            )
        prev_venue = str(existing.get("venue") or "").strip()
        if cur_venue and prev_venue and cur_venue.lower() != prev_venue.lower():
            payload = {"format_version": 1, "venue": cur_venue, "sections": {}}
        else:
            payload = existing
            if cur_venue:
                payload["venue"] = cur_venue
    sections: dict = payload.setdefault("sections", {})  # type: ignore[assignment]
    for old_key in [k for k in sections if isinstance(k, str) and k.strip().lower() == sec_key.lower()]:
        del sections[old_key]
    entry = dict(baseline)
    def stored_path(src):
        path = Path(src["path"]).resolve()
        folder = cache_path.parent.resolve()
        return str(path.relative_to(folder) if path.is_relative_to(folder) else path)
    entry["sources"] = [dict(src, path=stored_path(src)) for src in baseline.get("sources", [])]
    entry["counts"] = dict(baseline.get("counts", {}))
    sections[sec_key] = entry
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_ref_baseline(
    ref_inputs: list[str],
    section_query: str | None = None,
    allowed_parens: set[str] | None = None,
    raw_cache: dict[str, tuple[Path, str, bool]] | None = None,
    exclude_sources: tuple[Path, ...] = (),
) -> dict:
    """Compute normalized per-1000-unit rates and prose profile across reference texts or cached JSON."""
    if len(ref_inputs) == 1:
        p0 = Path(ref_inputs[0])
        if p0.is_file() and p0.suffix.lower() == ".json":
            cached = _load_cached_ref_baseline(p0, section_query=section_query)
            if cached is not None:
                return cached
    ref_paths = set()
    for value in ref_inputs:
        ref_paths.update(iter_paths([value], include_pdf=True) or [Path(value)])
    if exclude_sources:
        excluded = {path.resolve() for path in exclude_sources}
        ref_paths = {path for path in ref_paths if path.resolve() not in excluded}
    total_en = 0
    total_zh = 0
    counts: Counter[str] = Counter()
    masked_chunks: list[str] = []
    sources: list[dict[str, object]] = []
    skipped_sources: list[dict] = []
    tex_chunks = 0

    for rpath in sorted(ref_paths):
        source, masked, source_profile = _profile_source(
            rpath, section_query, allowed_parens, raw_cache=raw_cache
        )
        if source_profile is None:
            skipped_sources.append(source)
            continue
        is_tex = rpath.suffix.lower() == ".tex"
        masked_chunks.append(masked)
        if is_tex:
            tex_chunks += 1
        total_en += source["en_words"]
        total_zh += source["zh_chars"]
        source["metrics"] = {
            "sentence_mean": source_profile["sentence_length"]["mean"],
            "sentence_stdev": source_profile["sentence_length"]["stdev"],
            "mean_sents_per_para": source_profile["mean_sents_per_para"],
            "parens_per_1k": source_profile["rates_per_1k"]["parens"],
            "dashes_per_1k": source_profile["rates_per_1k"]["dashes"],
            "semicolons_per_1k": source_profile["rates_per_1k"]["semicolons"],
            "hedges_per_1k": source_profile["rates_per_1k"]["hedges"],
            "assertives_per_1k": source_profile["rates_per_1k"]["assertives"],
            "reporting_per_1k": source_profile["rates_per_1k"]["reporting_verbs"],
        }
        sources.append(source)
        for name, count in source_profile["markers"]["tier2"].items():
            counts[f"tier2:{name}"] += count
        for name, count in source_profile["markers"]["connectors"].items():
            counts[f"conn:{name}"] += count

    combined_masked = "\n\n".join(masked_chunks)
    profile = compute_prose_profile(
        combined_masked,
        cjk_doc=is_cjk_dominant(combined_masked),
        is_tex=(tex_chunks == len(masked_chunks)),
        allowed_parens=allowed_parens,
    ) if masked_chunks else None
    if profile and any(src["paragraph_issue"] for src in sources):
        profile["mean_sents_per_para"] = None
        profile["paragraph_issue"] = "unreliable boundaries in reference source(s)"
    for src in sources:
        size = src["en_words"] + src["zh_chars"]
        src["share_percent"] = round(100 * size / max(1, total_en + total_zh), 1)
    return {
        "extractor": EXTRACTOR,
        "en_words": total_en,
        "zh_chars": total_zh,
        "counts": counts,
        "requested_count": len(ref_paths),
        "success_count": len(sources),
        "section_query": section_query,
        "sources": sources,
        "skipped_sources": skipped_sources,
        "profile": profile,
    }


def _norm_rate(count: int, en_words: int, zh_chars: int, is_ascii: bool) -> float:
    denom = en_words if is_ascii else zh_chars
    if denom <= 0:
        return 0.0
    return (count / denom) * 1000.0


def run_style_audit(
    path: Path,
    masked: str,
    cjk_doc: bool,
    allowed_parens: set[str] | None = None,
    extra_terms: list[str] | None = None,
    ignore_terms: list[str] | None = None,
    ref_baseline: dict[str, object] | None = None,
    is_tex: bool = False,
    section_masked: str | None = None,
    section_lines: set[int] | None = None,
    section_mismatch: bool = False,
) -> list[Finding]:
    """Advisory scan for AI-style structural signals on masked prose."""
    findings: list[Finding] = []
    if section_mismatch or (ref_baseline is not None and ref_baseline.get("success_count") == 0):
        ref_baseline = None
    ignored = {t.strip().lower() for t in (ignore_terms or []) if t.strip()}
    paragraphs = _split_paragraphs_with_offsets(masked)
    dash_pat = TEX_DASH_RUN if is_tex else DASH_RUN

    connector_hits: dict[str, list[tuple[int, int]]] = defaultdict(list)
    verb_hits: dict[str, list[tuple[int, int]]] = defaultdict(list)
    tier2_hits: dict[str, list[tuple[int, int]]] = defaultdict(list)
    scaffold_hits: dict[str, list[tuple[int, int]]] = defaultdict(list)
    en_ngram_paras: dict[str, list[tuple[int, int]]] = defaultdict(list)
    zh_ngram_paras: dict[str, list[tuple[int, int]]] = defaultdict(list)

    tier1_compiled = [
        (label, re.compile(pat, re.IGNORECASE if label.isascii() else 0))
        for label, pat in EN_TIER1_STYLE + ZH_TIER1_STYLE
        if label.lower() not in ignored
    ]
    tier2_compiled = [
        (label, re.compile(pat, re.IGNORECASE if label.isascii() else 0))
        for label, pat in EN_TIER2_STYLE + ZH_TIER2_STYLE
        if label.lower() not in ignored
    ]
    preface_compiled = [
        (label, re.compile(pat, re.IGNORECASE))
        for label, pat in EMPTY_PREFACE_PATTERNS
        if label.lower() not in ignored
    ]
    scaffold_compiled = [
        (label, re.compile(pat, re.IGNORECASE if label.isascii() else 0))
        for label, pat in RHETORICAL_SCAFFOLDS
        if label.lower() not in ignored
    ]
    watch_compiled = [
        (t.strip(), re.compile(re.escape(t.strip()), re.IGNORECASE))
        for t in (extra_terms or [])
        if t.strip() and t.strip().lower() not in ignored
    ]

    for p_idx, (p_start, para) in enumerate(paragraphs):
        p_line, _ = _offset_to_line_col(masked, p_start)
        para_style_markers: list[str] = []

        # 1. Dash clustering per paragraph
        dash_matches = list(dash_pat.finditer(para))
        if len(dash_matches) >= 2:
            line, col = _offset_to_line_col(masked, p_start + dash_matches[0].start())
            add_line_finding(
                findings, path, line, "dash-cluster",
                f"{len(dash_matches)} dash runs in paragraph (lines starting at L{p_line})",
                col, "warn",
            )

        # 2. Paragraph-level parenthetical clustering
        substantive_parens = _count_substantive_parens(para, cjk_doc, allowed_parens)
        if substantive_parens >= 3:
            add_line_finding(
                findings, path, p_line, "parenthetical-cluster",
                f"{substantive_parens} substantive parentheticals in one paragraph",
                1, "warn",
            )

        # 3. Code-like symbol / arrow / slash chains in prose
        for kind, pat in (
            ("symbol-chain", ARROW_CHAIN),
            ("symbol-notation", FUNC_NOTATION),
            ("slash-chain", SLASH_CHAIN),
        ):
            for m in pat.finditer(para):
                line, col = _offset_to_line_col(masked, p_start + m.start())
                add_line_finding(findings, path, line, kind, m.group(0), col, "warn")

        # 4. Tier-1 style words, empty prefaces, trailing participle commentary, author watch
        for label, regex in tier1_compiled:
            for m in regex.finditer(para):
                if m.group(0).lower() in ignored:
                    continue
                line, col = _offset_to_line_col(masked, p_start + m.start())
                add_line_finding(findings, path, line, "tier1-style-word", f"{label}: {m.group(0)!r}", col, "warn")
                para_style_markers.append(label)

        for label, regex in preface_compiled:
            for m in regex.finditer(para):
                line, col = _offset_to_line_col(masked, p_start + m.start())
                add_line_finding(findings, path, line, "empty-preface-or-closer", f"{label}: {m.group(0)!r}", col, "warn")

        for m in TRAILING_PARTICIPLE_RE.finditer(para):
            line, col = _offset_to_line_col(masked, p_start + m.start())
            add_line_finding(findings, path, line, "trailing-participle-commentary", m.group(0).strip(), col, "warn")
            para_style_markers.append("trailing-participle")

        for label, regex in watch_compiled:
            for m in regex.finditer(para):
                line, col = _offset_to_line_col(masked, p_start + m.start())
                add_line_finding(findings, path, line, "author-watch", m.group(0), col, "warn")

        for label, regex in tier2_compiled:
            for m in regex.finditer(para):
                if m.group(0).lower() in ignored:
                    continue
                tier2_hits[label].append(_offset_to_line_col(masked, p_start + m.start()))
                para_style_markers.append(label)

        distinct_markers = sorted(set(para_style_markers))
        if len(distinct_markers) >= 2:
            add_line_finding(
                findings, path, p_line, "style-cluster",
                f"{len(distinct_markers)} distinct style markers in paragraph: {', '.join(distinct_markers)}",
                1, "warn",
            )

        for label, regex in scaffold_compiled:
            for m in regex.finditer(para):
                scaffold_hits[label].append(_offset_to_line_col(masked, p_start + m.start()))

        # 5. Repeated sentence openers & ordinal scaffolds within paragraph
        sentences = _split_sentences(para)
        openers: list[str] = []
        for sent in sentences:
            m_open = re.match(r"^\s*([A-Za-z][A-Za-z'-]*)\b", sent)
            if m_open:
                openers.append(m_open.group(1).lower())
        for i in range(len(openers) - 1):
            if openers[i] == openers[i + 1] and openers[i] not in {"the", "a", "an", "in", "on", "at"}:
                add_line_finding(
                    findings, path, p_line, "repeated-opener",
                    f"consecutive sentences open with {openers[i]!r}", 1, "warn",
                )
                break

        ordinals = ORDINAL_SCAFFOLD.findall(para)
        if len(ordinals) >= 3:
            add_line_finding(
                findings, path, p_line, "ordinal-scaffold",
                f"{len(ordinals)} enumerative markers in paragraph: {', '.join(ordinals[:4])}", 1, "warn",
            )

        lower_para = para.lower()
        for conn in STOCK_CONNECTORS:
            for m in re.finditer(rf"\b{re.escape(conn)}\b", lower_para):
                connector_hits[conn].append(_offset_to_line_col(masked, p_start + m.start()))
        for conn in ZH_CONNECTORS:
            for m in re.finditer(re.escape(conn), para):
                connector_hits[conn].append(_offset_to_line_col(masked, p_start + m.start()))
        for label, pat_v in REPORTING_VERBS:
            for m in re.finditer(pat_v, lower_para if label.isascii() else para):
                verb_hits[label].append(_offset_to_line_col(masked, p_start + m.start()))

        ignored_en = {t for t in ignored if t.isascii()}
        ignored_zh = {t for t in ignored if not t.isascii()}

        def _en_gram_ignored(gram_tokens: list[str], phrase_txt: str) -> bool:
            if not ignored_en:
                return False
            if phrase_txt in ignored_en:
                return True
            for term in ignored_en:
                if " " in term:
                    if term in phrase_txt:
                        return True
                else:
                    stem = term[:-1] if len(term) > 3 and term.endswith("s") else term
                    for tok in gram_tokens:
                        parts = tok.split("-") if "-" in tok else [tok]
                        if tok in {term, stem, f"{stem}s"} or any(p in {term, stem, f"{stem}s"} for p in parts):
                            return True
            return False

        if cjk_doc:
            en_spans = re.findall(
                r"(?:[A-Za-z0-9]+-)*[A-Za-z][A-Za-z0-9\-']*(?:[ \t]+(?:[A-Za-z0-9]+-)*[A-Za-z][A-Za-z0-9\-']*)+",
                para,
            )
        else:
            en_spans = [para]

        for span in en_spans:
            en_tokens = [
                w.lower()
                for w in re.findall(r"(?:[A-Za-z0-9]+-)*[A-Za-z][A-Za-z0-9\-']+", span)
                if w.lower() not in {"ref", "math"}
            ]
            for n in (2, 3, 4):
                for i in range(len(en_tokens) - n + 1):
                    gram = en_tokens[i : i + n]
                    if all(w in EN_STOPWORDS for w in gram):
                        continue
                    if n == 2 and gram[0] in EN_STOPWORDS and gram[-1] in EN_STOPWORDS:
                        continue
                    phrase = " ".join(gram)
                    if not _en_gram_ignored(gram, phrase):
                        en_ngram_paras[phrase].append((p_idx, p_line))

        para_zh_clean = para
        if ignored_zh:
            for term in sorted(ignored_zh, key=len, reverse=True):
                para_zh_clean = para_zh_clean.replace(term, " ")
        for span in re.findall(r"[\u4e00-\u9fff]{3,}", para_zh_clean):
            for n in (3, 4, 5, 6, 7, 8):
                for i in range(len(span) - n + 1):
                    gram_zh = span[i : i + n]
                    if gram_zh[0] in ZH_BOUNDARY_STOP or gram_zh[-1] in ZH_BOUNDARY_STOP:
                        continue
                    zh_ngram_paras[gram_zh].append((p_idx, p_line))

    ref_scope_text = section_masked if section_masked else masked
    target_en, target_zh = _prose_scale(ref_scope_text)
    ref_counts: Counter[str] = ref_baseline["counts"] if ref_baseline else Counter()  # type: ignore[assignment]
    ref_en = int(ref_baseline["en_words"]) if ref_baseline else 0
    ref_zh = int(ref_baseline["zh_chars"]) if ref_baseline else 0
    sec_tag = (
        f" [section {ref_baseline.get('section_query')!r}]"
        if (ref_baseline and section_masked and ref_baseline.get("section_query"))
        else ""
    )

    def _is_ref_excess(key: str, target_count: int, is_ascii: bool) -> tuple[bool, float, float]:
        t_rate = _norm_rate(target_count, target_en, target_zh, is_ascii)
        r_rate = _norm_rate(ref_counts.get(key, 0), ref_en, ref_zh, is_ascii)
        if r_rate == 0.0:
            return target_count >= 3, t_rate, r_rate
        return (target_count >= 3 and t_rate >= 2.0 * r_rate), t_rate, r_rate

    for label, locs in sorted(tier2_hits.items()):
        if ref_baseline is not None:
            scoped_locs = [loc for loc in locs if loc[0] in section_lines] if section_lines is not None else locs
            if not scoped_locs:
                continue
            is_excess, t_rate, r_rate = _is_ref_excess(f"tier2:{label}", len(scoped_locs), label.isascii())
            if is_excess:
                line, col = scoped_locs[0]
                lines_str = ", ".join(f"L{l}" for l, _ in scoped_locs[:5])
                add_line_finding(
                    findings, path, line, "ref-excess",
                    f"Tier-2 {label!r}: {len(scoped_locs)}x ({t_rate:.2f}/1k vs ref {r_rate:.2f}/1k; {lines_str}){sec_tag}",
                    col, "warn",
                )

    for label, locs in sorted(scaffold_hits.items()):
        if len(locs) >= 2:
            line, col = locs[0]
            lines_str = ", ".join(f"L{l}" for l, _ in locs[:5])
            add_line_finding(
                findings, path, line, "rhetorical-scaffold",
                f"{label!r} recurs {len(locs)} times ({lines_str})", col, "warn",
            )

    for conn, locs in sorted(connector_hits.items()):
        if ref_baseline is not None:
            scoped_locs = [loc for loc in locs if loc[0] in section_lines] if section_lines is not None else locs
            if not scoped_locs:
                continue
            is_excess, t_rate, r_rate = _is_ref_excess(f"conn:{conn}", len(scoped_locs), conn.isascii())
            if is_excess:
                line, col = scoped_locs[0]
                lines_str = ", ".join(f"L{l}" for l, _ in scoped_locs[:5])
                add_line_finding(
                    findings, path, line, "ref-excess",
                    f"connector {conn!r}: {len(scoped_locs)}x ({t_rate:.2f}/1k vs ref {r_rate:.2f}/1k; {lines_str}){sec_tag}",
                    col, "warn",
                )
        elif len(locs) >= 3:
            line, col = locs[0]
            lines_str = ", ".join(f"L{l}" for l, _ in locs[:5])
            add_line_finding(
                findings, path, line, "connector-cluster",
                f"{conn!r} appears {len(locs)} times ({lines_str})", col, "warn",
            )

    for verb, locs in sorted(verb_hits.items()):
        if len(locs) >= 3:
            line, col = locs[0]
            lines_str = ", ".join(f"L{l}" for l, _ in locs[:5])
            add_line_finding(
                findings, path, line, "reporting-verb-cluster",
                f"{verb!r} appears {len(locs)} times ({lines_str})", col, "warn",
            )

    def emit_pruned_ngrams(ngram_map: dict[str, list[tuple[int, int]]], lang_tag: str) -> None:
        candidates: list[tuple[str, int, list[tuple[int, int]]]] = []
        for phrase, occs in ngram_map.items():
            distinct_paras = {p for p, _ in occs}
            if len(occs) >= 3 and len(distinct_paras) >= 2:
                candidates.append((phrase, len(occs), occs))
        candidates.sort(key=lambda x: (-len(x[0]), -x[1], x[0]))
        kept: list[tuple[str, int, list[tuple[int, int]]]] = []
        for phrase, cnt, occs in candidates:
            if any(phrase in k_phrase and k_cnt >= cnt for k_phrase, k_cnt, _ in kept):
                continue
            kept.append((phrase, cnt, occs))
        for phrase, cnt, occs in kept[:12]:
            unique_lines = list(dict.fromkeys(l for _, l in occs))
            lines_str = ", ".join(f"L{l}" for l in unique_lines[:5])
            add_line_finding(
                findings, path, unique_lines[0], "phrase-recurrence",
                f"[{lang_tag}] {phrase!r} appears {cnt} times across paragraphs ({lines_str})",
                1, "warn",
            )

    emit_pruned_ngrams(en_ngram_paras, "en")
    emit_pruned_ngrams(zh_ngram_paras, "zh")

    ref_prof = ref_baseline.get("profile") if isinstance(ref_baseline, dict) else None
    if isinstance(ref_prof, dict):
        drift_text = section_masked if section_masked else masked
        drift_en, drift_zh = _prose_scale(drift_text)
        has_enough_target = (not cjk_doc and drift_en >= 120) or (cjk_doc and drift_zh >= 200)
        if has_enough_target and ref_prof.get("language") == ("zh" if cjk_doc else "en"):
            t_prof = compute_prose_profile(
                drift_text, cjk_doc=cjk_doc, is_tex=is_tex, allowed_parens=allowed_parens
            )
            r_sent = ref_prof["sentence_length"]["mean"]
            t_sent = t_prof["sentence_length"]["mean"]
            if ref_prof["sentences"] >= 5 and t_prof["sentences"] >= 3 and r_sent > 0:
                if t_sent >= 1.45 * r_sent or t_sent <= 0.60 * r_sent:
                    unit_lbl = "chars" if cjk_doc else "words"
                    add_line_finding(
                        findings, path, 1, "ref-style-drift",
                        f"mean sentence length {t_sent:.1f} {unit_lbl} vs ref {r_sent:.1f} {unit_lbl}{sec_tag}",
                        1, "warn",
                    )
            for metric_key, label_name, min_zero_rate in (
                ("parens", "substantive parentheticals", 5.0),
                ("dashes", "em/double dashes", 4.0),
            ):
                t_cnt = t_prof["counts"][metric_key]
                t_rate = t_prof["rates_per_1k"][metric_key]
                r_rate = ref_prof["rates_per_1k"][metric_key]
                if t_cnt >= 3 and ((r_rate == 0.0 and t_rate >= min_zero_rate) or (r_rate > 0.0 and t_rate >= 2.5 * r_rate)):
                    add_line_finding(
                        findings, path, 1, "ref-style-drift",
                        f"{label_name} rate {t_rate:.2f}/1k ({t_cnt}x) vs ref {r_rate:.2f}/1k{sec_tag}",
                        1, "warn",
                    )

    return findings


def scan_file(
    path: Path,
    unit_groups: list[tuple[str, tuple[str, ...]]],
    *,
    count_dashes: bool = False,
    no_em_dash: bool = False,
    no_tilde: bool = False,
    strict_parens: bool = False,
    max_abstract_words: int | None = None,
    max_sentence_words: int | None = None,
    forbid_patterns: list[str] | None = None,
    fail_on_placeholders: bool = False,
    allowed_parens: set[str] | None = None,
    style_audit: bool = False,
    extra_terms: list[str] | None = None,
    ignore_terms: list[str] | None = None,
    ref_baseline: dict[str, object] | None = None,
    has_external_supplements: bool = False,
    required_sections: list[str] | None = None,
    double_blind: bool = False,
    tex_strict_cite_tilde: bool = False,
) -> tuple[list[Finding], dict]:
    suffix = path.suffix.lower()
    is_docx = suffix in WORD_EXTENSIONS
    is_tex = suffix == ".tex"

    text, read_error = read_text(path)
    findings: list[Finding] = []
    if read_error:
        kind = "encoding" if read_error.startswith("encoding:") else "carrier-read-error"
        add_line_finding(findings, path, 1, kind, read_error, 1, "error")
        if not text:
            metrics = {
                "path": str(path),
                "carrier": suffix.lstrip(".") or "text",
                "language": "unknown",
                "abstract_words": None,
                "total_parens": 0,
                "references_count": 0,
                "errors": 1,
                "warnings": 0,
            }
            return findings, metrics

    raw_lines = text.splitlines()
    code_math_masked = mask_code_and_math(text, is_tex=is_tex)
    cm_lines = code_math_masked.splitlines()
    prose_masked = mask_prose(text, mask_headings_and_quotes=style_audit, is_tex=is_tex)
    pm_lines = prose_masked.splitlines()

    cjk_doc = is_cjk_dominant(prose_masked or text)
    ref_idx, cap_idx = split_sections(raw_lines)
    body_end = min(ref_idx, cap_idx)

    for line_number, line in enumerate(raw_lines, start=1):
        for match in LOCAL_PATH.finditer(line):
            add_line_finding(
                findings, path, line_number, "local-path",
                match.group(0), match.start() + 1, "error",
            )
        replacement = line.find("\ufffd")
        if replacement >= 0:
            add_line_finding(
                findings, path, line_number, "encoding",
                "replacement character U+FFFD", replacement + 1, "error",
            )
        equation = EQ_RESIDUE.search(line)
        if equation:
            add_line_finding(
                findings, path, line_number, "equation-residue",
                equation.group(0).strip(), equation.start() + 1, "error",
            )
        for pat in PLACEHOLDER_PATTERNS:
            m = pat.search(line)
            if m:
                sev = "error" if fail_on_placeholders else "warn"
                add_line_finding(
                    findings, path, line_number, "placeholder",
                    m.group(0), m.start() + 1, sev,
                )
        for raw_pat in forbid_patterns or []:
            if raw_pat and raw_pat in line:
                add_line_finding(
                    findings, path, line_number, "forbidden-term",
                    f"matched '{raw_pat}'", line.find(raw_pat) + 1, "error",
                )

    for line_number, cm_line in enumerate(cm_lines, start=1):
        if no_em_dash:
            m = EM_DASH.search(cm_line)
            if m:
                add_line_finding(
                    findings, path, line_number, "em-dash",
                    "em-dash (—) disallowed", m.start() + 1, "error",
                )
        if no_tilde and line_number <= body_end and not cm_line.strip().startswith(("#", "|")):
            m = INFORMAL_TILDE.search(cm_line)
            if m:
                add_line_finding(
                    findings, path, line_number, "informal-tilde",
                    f"informal tilde: {m.group(0)}", m.start() + 1, "error",
                )
        if not cjk_doc and line_number <= cap_idx:
            m = re.search(r"[，。；：（）【】]", cm_line)
            if m:
                add_line_finding(
                    findings, path, line_number, "mixed-punctuation",
                    f"CJK punctuation '{m.group(0)}' in English text", m.start() + 1, "error",
                )

    if count_dashes:
        dash_pat = TEX_DASH_RUN if is_tex else DASH_RUN
        for line_number, pm_line in enumerate(pm_lines, start=1):
            runs = dash_pat.findall(pm_line)
            if runs:
                add_line_finding(
                    findings, path, line_number, "dash-count",
                    f"{len(runs)} run(s), {sum(len(run) for run in runs)} character(s)",
                    pm_line.find(runs[0]) + 1, "warn",
                )

    for label, variants in unit_groups:
        matches = []
        for variant in variants:
            pattern = re.compile(re.escape(variant))
            matches.extend((match, variant) for match in pattern.finditer(prose_masked))
        present = {variant for _, variant in matches}
        if len(present) < 2:
            continue
        for match, variant in sorted(matches, key=lambda item: item[0].start()):
            line_number, col = _offset_to_line_col(prose_masked, match.start())
            add_line_finding(
                findings, path, line_number, f"unit-variant:{label}",
                f"{variant!r}; variants present: {', '.join(sorted(present))}",
                col, "error",
            )

    if not is_docx and not is_tex:
        check_tables(path, cm_lines, findings)
        check_table_footnotes(path, cm_lines, findings)
    if suffix in {".docx", ".docm", ".doc", ".pdf", ".xlsx", ".xls", ".odt", ".rtf"}:
        from .submission_hygiene import check_carrier_hygiene

        check_carrier_hygiene(path, findings, double_blind=double_blind)
    if is_tex:
        check_latex_hygiene(path, text, cm_lines, findings, strict_cite_tilde=tex_strict_cite_tilde)
    if required_sections:
        check_required_sections(path, cm_lines, required_sections, findings)
    if double_blind:
        check_double_blind(path, text, cm_lines, findings)
    check_sections_and_headings(path, cm_lines, ref_idx, cap_idx, cjk_doc, findings, is_tex=is_tex)
    check_micro_and_spelling(path, code_math_masked, cjk_doc, findings)
    check_numbers_units_and_ranges(path, cm_lines, ref_idx, cap_idx, cjk_doc, findings)
    check_punctuation_and_typos(path, cm_lines, ref_idx, cap_idx, cjk_doc, findings, is_tex=is_tex)
    from .submission_hygiene import check_invisible_and_typography

    check_invisible_and_typography(path, cm_lines, ref_idx, cap_idx, cjk_doc, findings, is_tex=is_tex)
    check_decorative_bold(path, cm_lines, body_end, findings)
    total_parens = check_parentheses(
        path, cm_lines, ref_idx, cap_idx, cjk_doc, strict_parens, allowed_parens, findings
    )
    check_displays(
        path,
        cm_lines,
        ref_idx,
        cap_idx,
        cjk_doc,
        findings,
        has_external_supplements=has_external_supplements,
    )
    ref_count = check_citations_and_refs(path, cm_lines, ref_idx, findings, is_tex=is_tex)
    if not cjk_doc:
        check_acronyms(path, cm_lines, ref_idx, cap_idx, findings)

    abstract_text, abs_line = extract_abstract(code_math_masked)
    body_start_for_abs = _find_body_start_for_acronyms(cm_lines, body_end)
    has_num_refs = bool(
        ref_idx < len(cm_lines)
        and any(re.match(r"^\s*(?:\[\d+\]|\d+\.)\s+\S", ln.strip()) for ln in cm_lines[ref_idx + 1 : min(len(cm_lines), ref_idx + 10)])
    )
    if body_start_for_abs > 0 and body_start_for_abs < body_end:
        check_abstract_citations(path, abstract_text, abs_line, has_num_refs, findings)
    if abstract_text:
        abs_en, abs_zh = _prose_scale(abstract_text)
        abstract_is_cjk = is_cjk_dominant(abstract_text)
        abstract_words = abs_zh if abstract_is_cjk else len(abstract_text.split())
    else:
        abstract_is_cjk = cjk_doc
        abstract_words = None
    if abstract_words is not None and max_abstract_words is not None and abstract_words > max_abstract_words:
        abs_unit = "chars" if abstract_is_cjk else "words"
        add_line_finding(
            findings, path, abs_line, "abstract-length",
            f"Abstract has {abstract_words} {abs_unit} (limit: {max_abstract_words})", 1, "error",
        )

    if not cjk_doc and max_sentence_words is not None:
        for i in range(body_end):
            stripped = cm_lines[i].strip()
            if (
                not stripped
                or stripped.startswith(("#", "|", ">", "**Fig", "**Table", "*", "Supplementary data", "\\"))
            ):
                continue
            for sent in _split_sentences(stripped):
                wc = len(sent.split())
                if wc >= max_sentence_words:
                    add_line_finding(
                        findings, path, i + 1, "long-sentence",
                        f"{wc} words (>= {max_sentence_words}): {sent[:75]}...", 1, "warn",
                    )

    ref_skip_reason: str | None = None
    if style_audit:
        style_masked = _mask_non_prose_sections(prose_masked, raw_lines, ref_idx, cap_idx=cap_idx)
        section_masked = None
        section_lines: set[int] | None = None
        section_mismatch = False
        if isinstance(ref_baseline, dict) and ref_baseline.get("section_query"):
            sec_raw, sec_matched, sec_line_set, has_competing_top = _extract_section_with_lines(
                text, str(ref_baseline["section_query"]), is_tex=is_tex
            )
            if sec_matched and sec_raw.strip():
                section_masked, _ = _mask_for_style(sec_raw, is_tex=is_tex)
                section_lines = sec_line_set
            elif has_competing_top:
                section_mismatch = True
                ref_skip_reason = (
                    f"target file lacks section {ref_baseline['section_query']!r}; skipped ref-baseline drift"
                )
        if (
            ref_skip_reason is None
            and isinstance(ref_baseline, dict)
            and isinstance(ref_baseline.get("profile"), dict)
            and ref_baseline["profile"].get("language") != ("zh" if cjk_doc else "en")
        ):
            ref_skip_reason = (
                f"language mismatch (ref={ref_baseline['profile'].get('language')}, "
                f"target={'zh' if cjk_doc else 'en'}); skipped ref-style-drift"
            )
        findings.extend(
            run_style_audit(
                path,
                style_masked,
                cjk_doc=cjk_doc,
                allowed_parens=allowed_parens,
                extra_terms=extra_terms,
                ignore_terms=ignore_terms,
                ref_baseline=ref_baseline,
                is_tex=is_tex,
                section_masked=section_masked,
                section_lines=section_lines,
                section_mismatch=section_mismatch,
            )
        )

    metrics = {
        "path": str(path),
        "carrier": suffix.lstrip(".") or "text",
        "language": "zh" if cjk_doc else "en",
        "abstract_words": abstract_words,
        "abstract_unit": "c" if abstract_is_cjk else "w",
        "total_parens": total_parens,
        "references_count": ref_count,
        "ref_skip_reason": ref_skip_reason,
        "errors": sum(1 for f in findings if f.severity == "error"),
        "warnings": sum(1 for f in findings if f.severity == "warn"),
    }
    return findings, metrics
