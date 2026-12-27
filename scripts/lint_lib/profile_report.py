"""Venue format snapshot, guide pre-scan, VENUE-PROFILE.md rendering/merging, and lint config I/O."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re

from .carriers import _normalize_heading_spaces, _read_carrier
from .compare import _extract_citations
from .layout import inspect_layout, merge_layout, plausible_note_marker, render_layout
from .patterns import (
    SKILL_ARTIFACT_NAMES,
    US_UK_PAIRS,
    _CAPTION_SAMPLE_RE,
    _NUMERIC_BRACKET_CITE_RE,
    _PDF_SUPERSCRIPT_NOTE_RE,
    _POST_REF_METHOD_RE,
    _TABLE_NOTE_LINE_RE,
)
from .style_audit import _profile_source, build_ref_baseline
from .text_utils import (
    _is_declaration_heading,
    _normalize_plain_headings,
    _prose_scale,
    _split_paragraphs_with_offsets,
    _strip_section_number,
    extract_abstract,
    is_cjk_dominant,
    mask_code_and_math,
    mask_prose,
    split_sections,
)


_NEGATED_DOUBLE_BLIND_RE = re.compile(
    r"(?:"
    r"\b(?:do\s+not|does\s+not|don't|not|no|never|neither|without)\b[^.\n]{0,40}\b(?:offer|provide|use|support|require|allow|accept)?\s*double[- ]?(?:blind(?:ed)?|anonymi[sz]ed)\b"
    r"|\bdouble[- ]?(?:blind(?:ed)?|anonymi[sz]ed)\b[^.\n]{0,30}\b(?:not\s+(?:offered|used|supported|required|available)|optional|unavailable)\b"
    r"|不(?:提供|采用|实行|支持|要求)双盲|非双盲"
    r")",
    re.IGNORECASE,
)
_POSITIVE_DOUBLE_BLIND_RE = re.compile(
    r"\bdouble[- ]?(?:blind(?:ed)?|anonymi[sz]ed)\b|双盲|匿名审稿",
    re.IGNORECASE,
)
_POSITIVE_SINGLE_BLIND_RE = re.compile(
    r"\bsingle[- ]?(?:blind(?:ed)?|anonymi[sz]ed)\b|单盲",
    re.IGNORECASE,
)
_NON_MANDATORY_DECL_RE = re.compile(
    r"\b(?:optional|not\s+required|not\s+needed|not\s+mandatory|unnecessary|exempt|waived|"
    r"if\s+applicable|when\s+applicable|where\s+applicable|voluntary|encouraged\s+but\s+not)\b|"
    r"\bno\s+[A-Za-z ]{1,30}\b(?:statement|approval|declaration)?\s*required\b|"
    r"(?:可选|非必需|不要求|不需要|无需|免除|如适用|视情况)",
    re.IGNORECASE,
)


def _guide_clauses(plain_text: str) -> list[str]:
    return [c.strip() for c in re.split(r"[.!?\n。！？;；]+|,\s*(?=(?:whereas|while|however|but)\b)", plain_text) if c.strip()]


def _guide_window(plain_text: str, keyword_pat: str, span: int = 420) -> str:
    m = re.search(keyword_pat, plain_text, re.IGNORECASE)
    if not m:
        return ""
    tail = plain_text[m.start() : m.start() + span]
    stop = re.search(r"\n#{1,4}\s|\n[-*]\s+[A-Z][^\n]{1,40}:", tail[len(m.group(0)) :])
    if stop:
        return tail[: len(m.group(0)) + stop.start()]
    return tail


def _parse_guide_constraints(guide_path: Path) -> dict:
    """Extract explicit submission rules from a local Guide for Authors document."""
    text, err, backend = _read_carrier(guide_path)
    if err and not text:
        raise ValueError(f"cannot read guide {guide_path}: {err}")
    plain = re.sub(r"[*_`]+", "", text)
    collapsed = re.sub(r"\s+", " ", plain)
    rules: dict[str, object] = {"path": str(guide_path), "backend": backend}
    notes: list[str] = []

    abs_win = re.sub(r"\s+", " ", _guide_window(plain, r"(?:^|\n)\s*(?:#{1,4}\s+|[-*]\s+)?(?:abstract|摘要)\b"))
    m_abs = re.search(
        r"(?:maximum|max(?:imum)?(?:\s+of)?|up\s+to|limit(?:ed)?\s+to|no\s+more\s+than|exceed|under|<=|≤|:)\s*(\d{2,4})\s*words\b",
        abs_win,
        re.IGNORECASE,
    ) or re.search(r"摘要[^。\n]{0,60}?(\d{2,4})\s*(?:个)?(?:汉字|字|词|words)", collapsed, re.IGNORECASE)
    if m_abs:
        limit = int(m_abs.group(1))
        rules["abstract_word_limit"] = limit
        notes.append(f"Abstract limit: <= {limit} words/chars")

    main_win = re.sub(
        r"\s+",
        " ",
        _guide_window(
            plain,
            r"(?:^|\n)\s*(?:#{1,4}\s+|[-*]\s+)?(?:main\s+text|body\s+text|manuscript\s+length|word\s+limit|article\s+length|正文|全文字数)\b",
        ),
    )
    m_main = re.search(
        r"(?:maximum|max(?:imum)?(?:\s+of)?|up\s+to|limit(?:ed)?\s+to|no\s+more\s+than|exceed|under|<=|≤|:)\s*(\d[\d,]{2,5})\s*words\b",
        main_win,
        re.IGNORECASE,
    ) or re.search(r"(?:正文|全文)[^。\n]{0,40}?(?:不超过|控制在|限|<=|≤)\s*(\d[\d,]{2,5})\s*(?:个)?(?:汉字|字|words)", collapsed, re.IGNORECASE)
    if m_main:
        main_limit = int(m_main.group(1).replace(",", ""))
        if 500 <= main_limit <= 30000:
            rules["main_text_word_limit"] = main_limit
            notes.append(f"Main text limit: <= {main_limit} words/chars")

    hl_win = re.sub(r"\s+", " ", _guide_window(plain, r"(?:^|\n)\s*(?:#{1,4}\s+|[-*]\s+)?highlights?\b"))
    m_hl = re.search(
        r"(\d+(?:\s*[-–to]+\s*\d+)?)\s*(?:bullet|points?|lines?|items?)",
        hl_win,
        re.IGNORECASE,
    )
    m_hl_ch = re.search(r"(\d{2,3})\s*characters", hl_win, re.IGNORECASE)
    if m_hl or m_hl_ch:
        hl_parts = []
        if m_hl:
            hl_parts.append(f"{m_hl.group(1)} bullets")
            m_rng = re.match(r"(\d+)\s*[-–to]+\s*(\d+)", m_hl.group(1), re.IGNORECASE)
            if m_rng:
                rules["highlights_min_bullets"] = int(m_rng.group(1))
                rules["highlights_max_bullets"] = int(m_rng.group(2))
        if m_hl_ch:
            hl_parts.append(f"<= {m_hl_ch.group(1)} chars/bullet")
            rules["highlights_max_chars"] = int(m_hl_ch.group(1))
        rules["highlights"] = ", ".join(hl_parts)
        notes.append(f"Highlights: {rules['highlights']}")

    clauses = _guide_clauses(plain)
    has_pos_double = False
    has_neg_double = False
    has_pos_single = False
    for clause in clauses:
        if _NEGATED_DOUBLE_BLIND_RE.search(clause):
            has_neg_double = True
            if _POSITIVE_SINGLE_BLIND_RE.search(clause):
                has_pos_single = True
            continue
        if _POSITIVE_DOUBLE_BLIND_RE.search(clause):
            has_pos_double = True
        if _POSITIVE_SINGLE_BLIND_RE.search(clause):
            has_pos_single = True

    if has_pos_double:
        rules["blinding"] = "double-blind"
        notes.append("Review model: double-blind / double-anonymized")
    elif has_pos_single:
        rules["blinding"] = "single-blind"
        notes.append("Review model: single-blind / single-anonymized" + (" (double-blind not offered)" if has_neg_double else ""))
    elif has_neg_double:
        rules["blinding"] = "not-double-blind"
        notes.append("Review model: double-blind not offered/required")

    if re.search(r"(?:no|avoid|disallow(?:ed)?|do\s+not\s+use)\s+em[- ]?dash|禁用长破折号", collapsed, re.IGNORECASE):
        rules["no_em_dash"] = True
        notes.append("Punctuation: avoid em-dashes")

    has_us = bool(re.search(r"\b(?:American\s+English|US\s+(?:English|spelling))\b", collapsed, re.IGNORECASE))
    has_uk = bool(re.search(r"\b(?:British\s+English|UK\s+(?:English|spelling))\b", collapsed, re.IGNORECASE))
    if has_us and has_uk:
        rules["spelling"] = "US or UK (consistent)"
        notes.append("Spelling: US or UK English (must be consistent)")
    elif has_us:
        rules["spelling"] = "US"
        notes.append("Spelling: US English")
    elif has_uk:
        rules["spelling"] = "UK"
        notes.append("Spelling: UK English")

    if re.search(r"\b(?:author[- ]year|Harvard|APA)\b|著者[-—–]?出版年制", collapsed, re.IGNORECASE):
        rules["citation_style"] = "author-year"
        notes.append("Citations: author-year")
    elif re.search(r"\b(?:numbered\s+(?:reference|citation)|Vancouver|IEEE)\b|顺序编码制|GB/T\s*7714", collapsed, re.IGNORECASE):
        rules["citation_style"] = "numeric"
        notes.append("Citations: numeric")

    decl_patterns = (
        ("CRediT", r"\bCRediT\b|author\s+contributions?|作者贡献"),
        ("Competing interest", r"competing\s+interests?|conflict\s+of\s+interest|利益冲突"),
        ("Data availability", r"data\s+availability|数据可用性?"),
        ("Generative AI declaration", r"generative\s+ai|ai[- ]assisted\s+technologies|生成式\s*AI|人工智能辅助"),
        ("Ethics statement", r"\bethics\s+(?:statement|approval|declaration)\b|ethical\s+approval|伦理审批|伦理声明"),
        ("TOC Graphic / Graphical Abstract", r"\bTOC\s+graphic\b|\btable\s+of\s+contents\s+graphic\b|\bgraphical\s+abstract\b|图文摘要"),
        ("Acknowledgements", r"acknowledgements?|致谢"),
        ("Funding", r"\bfunding\b|基金资助|资助项目"),
    )
    decl_required: list[str] = []
    decl_optional: list[str] = []
    for clause in clauses:
        is_non_mandatory = bool(_NON_MANDATORY_DECL_RE.search(clause))
        for label, pat in decl_patterns:
            if re.search(pat, clause, re.IGNORECASE):
                target_list = decl_optional if is_non_mandatory else decl_required
                if label not in target_list:
                    target_list.append(label)
    if decl_required:
        rules["required_declarations"] = decl_required
        notes.append(f"Declarations required: {', '.join(decl_required)}")
    if decl_optional:
        rules["optional_declarations"] = decl_optional
        notes.append(f"Declarations optional/not required: {', '.join(decl_optional)}")

    supp_chunks: list[str] = []
    for m_s in re.finditer(
        r"(?:^|\n)\s*(?:#{1,4}\s+|[-*]\s+)?(?:supplementary\s+(?:information|materials?|data|files?)|supporting\s+information|extended\s+data|electronic\s+supplementary|appendi(?:x|ces)|补充材料|附表|附图|电子附件)\b",
        plain,
        re.IGNORECASE,
    ):
        tail = plain[m_s.start() : m_s.start() + 650]
        stop = re.search(r"\n#{1,4}\s|\n[-*]\s+[A-Z][^\n]{1,40}:", tail[len(m_s.group(0)) :])
        supp_chunks.append(tail[: len(m_s.group(0)) + stop.start()] if stop else tail)
    supp_scope = re.sub(r"\s+", " ", " ".join(supp_chunks))

    supp_notes: list[str] = []
    if re.search(r"\bextended\s+data\b", collapsed, re.IGNORECASE):
        m_ed = re.search(
            r"extended\s+data[^.\n]{0,90}?(?:up\s+to|maximum\s+(?:of\s+)?|no\s+more\s+than|max(?:imum)?|<=|≤)\s*(\d{1,2})\b",
            collapsed,
            re.IGNORECASE,
        )
        supp_notes.append(f"Extended Data (<= {m_ed.group(1)} items)" if m_ed else "Extended Data")
    for label, pat in (
        ("Supplementary Information", r"\bsupplementary\s+information\b"),
        ("Supporting Information", r"\bsupporting\s+information\b"),
        ("Supplementary Materials", r"\bsupplementary\s+materials?\b"),
        ("Supplementary Data", r"\bsupplementary\s+data\b"),
        ("Electronic Supplementary Material", r"\belectronic\s+supplementary\s+materials?\b|\bESM\b"),
        ("Appendix", r"\bappendi(?:x|ces)\b|附录"),
        ("补充材料/电子附件", r"补充材料|电子附件"),
    ):
        if re.search(pat, collapsed, re.IGNORECASE):
            supp_notes.append(label)
    if supp_scope:
        if re.search(r"\b(?:single|one)\s+PDF\b|合并为一个\s*PDF|单一\s*PDF", supp_scope, re.IGNORECASE):
            supp_notes.append("single PDF")
        if re.search(r"\b(?:excel|\.xlsx?|\.csv|spreadsheet)s?\b", supp_scope, re.IGNORECASE):
            supp_notes.append("Excel/CSV datasets")
        if re.search(r"\b(?:double[- ]?blind|anonymi[sz]ed?|blind(?:ed)?)\b|双盲|匿名", supp_scope, re.IGNORECASE):
            supp_notes.append("anonymized/double-blind")
        if re.search(r"\bpages?\s+S1\b|\bnumbered\s+S1\b|\bS1,\s*S2\b", supp_scope, re.IGNORECASE):
            supp_notes.append("S-numbered pages")
    if supp_notes:
        rules["supplementary"] = supp_notes
        notes.append(f"Supplementary: {', '.join(supp_notes)}")

    rules["notes"] = notes
    return rules


def _inspect_paper_format(path: Path, raw_text: str, is_tex: bool) -> dict:
    """Inspect structural, caption, table-note, display, citation, and spelling conventions."""
    raw_text = _normalize_plain_headings(raw_text, is_tex=is_tex)
    lines = raw_text.splitlines()
    ref_idx, cap_idx = split_sections(lines)
    body_end = min(ref_idx, cap_idx)
    body_raw = "\n".join(lines[:body_end])

    cm_body = mask_code_and_math(body_raw, is_tex=is_tex)
    abs_text, _ = extract_abstract(mask_code_and_math(raw_text, is_tex=is_tex))
    if abs_text:
        _, abs_zh = _prose_scale(abs_text)
        abs_words = abs_zh if is_cjk_dominant(abs_text) else len(abs_text.split())
    else:
        abs_words = None
    body_en, body_zh = _prose_scale(mask_prose(body_raw, mask_headings_and_quotes=True, is_tex=is_tex))
    paper_is_cjk = is_cjk_dominant(body_raw)

    top_headings: list[str] = []
    max_depth = 0
    if is_tex:
        for ln in lines[:body_end]:
            m = re.match(r"^\s*\\((?:sub)*section)\*?(?:\[[^\]]*\])?\{([^}]*)\}", ln)
            if m:
                depth = 1 + m.group(1).count("sub")
                max_depth = max(max_depth, depth)
                if depth == 1:
                    top_headings.append(m.group(2).strip())
        if ref_idx < len(lines):
            post_end = cap_idx if cap_idx > ref_idx else len(lines)
            for ln in lines[ref_idx + 1 : post_end]:
                m = re.match(r"^\s*\\section\*?(?:\[[^\]]*\])?\{([^}]*)\}", ln)
                if m and _POST_REF_METHOD_RE.match(_strip_section_number(m.group(1))):
                    top_headings.append(f"{m.group(1).strip()} (post-ref)")
    else:
        for ln in lines[:body_end]:
            m = re.match(r"^(#{1,6})\s+(.+?)\s*$", ln)
            if m:
                lvl = len(m.group(1))
                title = _normalize_heading_spaces(m.group(2))
                if title.lower().startswith(("references", "参考文献", "figure captions", "figure legends", "图题")) or _is_declaration_heading(title):
                    continue
                if lvl >= 2:
                    max_depth = max(max_depth, lvl - 1)
                if lvl == 2:
                    top_headings.append(title)
        if ref_idx < len(lines):
            post_end = cap_idx if cap_idx > ref_idx else len(lines)
            for ln in lines[ref_idx + 1 : post_end]:
                m = re.match(r"^##\s+(.+?)\s*$", ln)
                if m:
                    title = _normalize_heading_spaces(m.group(1))
                    if _POST_REF_METHOD_RE.match(_strip_section_number(title)):
                        top_headings.append(f"{title} (post-ref)")

    merged_rd = any(
        ("result" in h.lower() and "discussion" in h.lower()) or ("结果" in h and ("讨论" in h or "分析" in h))
        for h in top_headings
    )
    standalone_conc = any(
        any(tok in h.lower() for tok in ("conclus", "结论", "结语"))
        for h in top_headings
    )

    fig_abbr = len(re.findall(r"\bFigs?\.\s*S?\d+", cm_body))
    fig_full = len(re.findall(r"\bFigures?\s*S?\d+", cm_body))
    fig_zh = len(re.findall(r"图\s*\d+", cm_body))
    sub_lower = len(re.findall(r"\bFigs?\.?\s*S?\d+[a-z]\b|图\s*\d+[a-z]|\([a-z]\)", cm_body))
    sub_upper = len(re.findall(r"\bFigures?\s*S?\d+[A-Z]\b|图\s*\d+[A-Z]|\([A-Z]\)", cm_body))
    eq_abbr = len(re.findall(r"\bEqs?\.\s*\(?\d+\)?", cm_body))
    eq_full = len(re.findall(r"\bEquations?\s*\(?\d+\)?", cm_body))
    eq_zh = len(re.findall(r"(?:公式|式)\s*[（(]?\d+[)）]?", cm_body))

    supp_callouts: Counter[str] = Counter()
    supp_callout_re = re.compile(
        r"(?P<ed_fig_abbr>\bExtended\s+Data\s+Figs?\.\s*\d+)"
        r"|(?P<ed_fig_full>\bExtended\s+Data\s+Figures?\s*\d+)"
        r"|(?P<ed_table>\bExtended\s+Data\s+Tables?\s*\d+)"
        r"|(?P<s_fig_abbr_s>\bSupplementary\s+Figs?\.\s*S\d+)"
        r"|(?P<s_fig_abbr_n>\bSupplementary\s+Figs?\.\s*\d+)"
        r"|(?P<s_fig_full_s>\bSupplementary\s+Figures?\s*S\d+)"
        r"|(?P<s_fig_full_n>\bSupplementary\s+Figures?\s*\d+)"
        r"|(?P<s_tab_s>\bSupplementary\s+Tables?\s*S\d+)"
        r"|(?P<s_tab_n>\bSupplementary\s+Tables?\s*\d+)"
        r"|(?P<s_text>\bSupplementary\s+(?:Text|Notes?|Methods?|Data|Datasets?|Files?)\s*S?\d+)"
        r"|(?P<fig_s_upper>\bFigs?\.\s*S\d+)"
        r"|(?P<fig_s_lower>\bfigs?\.\s*S\d+)"
        r"|(?P<figure_s>\bFigures?\s*S\d+)"
        r"|(?P<tab_s_upper>\bTables?\s*S\d+)"
        r"|(?P<tab_s_lower>\btables?\s*S\d+)"
        r"|(?P<other_s>\b(?:Text|Data|data|Scheme)\s*S\d+)"
        r"|(?P<app_disp>\b(?:Figs?\.|Figure|Table)\s+[A-Z]\.?\d+\b)"
        r"|(?P<app_sec>\bAppendix\s+(?:[A-Z](?:\.\d+)?|\d+)\b)"
        r"|(?P<zh_fig_s>附图\s*[Ss]\d+)"
        r"|(?P<zh_fig_n>附图\s*\d+)"
        r"|(?P<zh_tab_s>附表\s*[Ss]\d+)"
        r"|(?P<zh_tab_n>附表\s*\d+)"
        r"|(?P<zh_app>附录\s*(?:[A-Z](?:\.\d+)?|\d+|[一二三四五六七八九十]+))"
    )
    supp_labels = {
        "ed_fig_abbr": "Extended Data Fig. N",
        "ed_fig_full": "Extended Data Figure N",
        "ed_table": "Extended Data Table N",
        "s_fig_abbr_s": "Supplementary Fig. SN",
        "s_fig_abbr_n": "Supplementary Fig. N",
        "s_fig_full_s": "Supplementary Figure SN",
        "s_fig_full_n": "Supplementary Figure N",
        "s_tab_s": "Supplementary Table SN",
        "s_tab_n": "Supplementary Table N",
        "s_text": "Supplementary Text/Note/Data",
        "fig_s_upper": "Fig. SN",
        "fig_s_lower": "fig. SN",
        "figure_s": "Figure SN",
        "tab_s_upper": "Table SN",
        "tab_s_lower": "table SN",
        "other_s": "Text/Data/Scheme SN",
        "app_disp": "Appendix Fig./Table A.N",
        "app_sec": "Appendix A/N",
        "zh_fig_s": "附图 SN",
        "zh_fig_n": "附图 N",
        "zh_tab_s": "附表 SN",
        "zh_tab_n": "附表 N",
        "zh_app": "附录 A/N",
    }
    for m_sc in supp_callout_re.finditer(cm_body):
        grp = m_sc.lastgroup
        if grp:
            supp_callouts[supp_labels[grp]] += 1

    author_year_cites = sum(_extract_citations(cm_body, include_numeric=False, is_tex=is_tex).values())
    numeric_cites = len(_NUMERIC_BRACKET_CITE_RE.findall(cm_body))
    cite_and = len(re.findall(r"[（(][^()（）\n]{0,80}\band\b[^()（）\n]{0,40}(?:18|19|20)\d{2}", cm_body))
    cite_amp = len(re.findall(r"[（(][^()（）\n]{0,80}&[^()（）\n]{0,40}(?:18|19|20)\d{2}", cm_body))

    us_hits = 0
    uk_hits = 0
    for us, uk in US_UK_PAIRS:
        us_hits += len(re.findall(rf"\b{us}\b", cm_body, re.IGNORECASE))
        uk_hits += len(re.findall(rf"\b{uk}\b", cm_body, re.IGNORECASE))

    decl_found: list[str] = []
    full_lower = raw_text.lower()
    for label, pat in (
        ("CRediT", r"\bcredit\b|author\s+contribution|作者贡献"),
        ("Competing interest", r"competing\s+interest|conflict\s+of\s+interest|利益冲突"),
        ("Data availability", r"data\s+availability|数据可用性?"),
        ("Generative AI declaration", r"generative\s+ai|ai[- ]assisted\s+technologies|生成式\s*ai"),
        ("Ethics statement", r"\bethics\s+(?:statement|approval|declaration)\b|ethical\s+approval|伦理审批|伦理声明"),
        ("Acknowledgements", r"acknowledg(?:e)?ment|致谢"),
        ("Funding", r"\bfunding\b|基金资助|基金项目"),
    ):
        if re.search(pat, full_lower):
            decl_found.append(label)

    caption_samples: list[str] = []
    caption_prefixes: Counter[str] = Counter()
    has_inline_abbrev = False
    paras = _split_paragraphs_with_offsets(raw_text)
    # A sentence can begin with the same reference as the actual caption.
    # Keep both page locations for review instead of choosing the first.
    label = re.compile(r"^\**(Fig(?:ure)?\.?|Table|图|表)\s*(S?\d+)(?=[.:：|\s*]|$)", re.I)
    labels = Counter(m.groups() for line in lines if (m := label.match(line.strip())))
    for _, pchunk in paras:
        body_lines = [ln for ln in pchunk.splitlines() if not ln.lstrip().startswith("#")]
        p_flat = re.sub(r"\s+", " ", " ".join(body_lines)).strip()
        m_cap = _CAPTION_SAMPLE_RE.match(p_flat)
        ident = label.match(p_flat)
        if ident and labels[ident.groups()] > 1:
            continue
        is_zh_space_cap = bool(
            m_cap
            and m_cap.group(1) in {"图", "表"}
            and not m_cap.group(2)
            and len(p_flat) <= 140
            and not re.search(r"[。！？]$", p_flat)
            and bool(re.search(r"[\u4e00-\u9fff]", m_cap.group(3)))
        )
        if m_cap and (m_cap.group(2) or p_flat.startswith("**") or is_zh_space_cap):
            sep = m_cap.group(2) or ""
            prefix = f"{m_cap.group(1)} N{sep}"
            caption_prefixes[prefix] += 1
            if re.search(r"\b[A-Z][A-Za-z0-9]{0,5}\s*=\s*[a-z]|Abbreviations?\s*:|注[:：].*=", p_flat):
                has_inline_abbrev = True
            if len(caption_samples) < 2:
                caption_samples.append(p_flat[:210] + ("..." if len(p_flat) > 210 else ""))

    table_note_samples: list[str] = []
    table_note_styles: Counter[str] = Counter()
    for ln in lines:
        s = ln.strip()
        if _TABLE_NOTE_LINE_RE.match(s) or _PDF_SUPERSCRIPT_NOTE_RE.match(s):
            # Extracted axis glyphs often become "^t oo o o". A marker alone
            # does not identify a footnote, especially away from a table.
            if not plausible_note_marker(s):
                continue
            if path.suffix.lower() == ".pdf":
                # Flattened PDF text cannot establish association with a table.
                # Keep page-level candidates for inspection, never vote on these.
                continue
            s_plain = s.lstrip("*")
            if s.startswith("^") or _PDF_SUPERSCRIPT_NOTE_RE.match(s):
                table_note_styles["superscript-letter"] += 1
            elif s_plain.lower().startswith("abbreviations") or s_plain.startswith(("缩略语", "缩写")):
                table_note_styles["Abbreviations:"] += 1
            elif s_plain.startswith(("注", "表注", "说明")):
                table_note_styles["注："] += 1
            else:
                table_note_styles["Note:"] += 1
            if len(table_note_samples) < 2:
                table_note_samples.append(s[:180] + ("..." if len(s) > 180 else ""))

    return {
        "path": str(path),
        "name": path.name,
        "is_cjk": paper_is_cjk,
        "abstract_words": abs_words,
        "body_words": body_zh if paper_is_cjk else body_en,
        "top_headings": top_headings[:10],
        "max_heading_depth": max_depth,
        "merged_results_discussion": merged_rd,
        "standalone_conclusion": standalone_conc,
        "fig_abbr": fig_abbr,
        "fig_full": fig_full,
        "fig_zh": fig_zh,
        "sub_lower": sub_lower,
        "sub_upper": sub_upper,
        "eq_abbr": eq_abbr,
        "eq_full": eq_full,
        "eq_zh": eq_zh,
        "supp_callouts": dict(supp_callouts),
        "author_year_cites": author_year_cites,
        "numeric_cites": numeric_cites,
        "cite_and": cite_and,
        "cite_amp": cite_amp,
        "us_hits": us_hits,
        "uk_hits": uk_hits,
        "declarations": decl_found,
        "caption_prefixes": dict(caption_prefixes),
        "has_inline_abbrev": has_inline_abbrev,
        "caption_samples": caption_samples,
        "table_note_styles": dict(table_note_styles),
        "table_note_samples": table_note_samples,
    }


def extract_format_snapshot(
    raw_docs: list[tuple[Path, str, bool]],
    *,
    guide_path: Path | None = None,
    prose_profile: dict | None = None,
    baseline_config_ref: str | None = None,
) -> dict:
    """Aggregate structural/format conventions across reference papers and optional Guide."""
    papers = [_inspect_paper_format(p, txt, is_tex) for p, txt, is_tex in raw_docs]
    guide = _parse_guide_constraints(guide_path) if guide_path is not None else None

    tot_fig_abbr = sum(p["fig_abbr"] for p in papers)
    tot_fig_full = sum(p["fig_full"] for p in papers)
    tot_fig_zh = sum(p.get("fig_zh", 0) for p in papers)
    tot_sub_lo = sum(p["sub_lower"] for p in papers)
    tot_sub_hi = sum(p["sub_upper"] for p in papers)
    tot_eq_abbr = sum(p["eq_abbr"] for p in papers)
    tot_eq_full = sum(p["eq_full"] for p in papers)
    tot_eq_zh = sum(p.get("eq_zh", 0) for p in papers)
    tot_ay = sum(p["author_year_cites"] for p in papers)
    tot_num = sum(p["numeric_cites"] for p in papers)
    tot_and = sum(p["cite_and"] for p in papers)
    tot_amp = sum(p["cite_amp"] for p in papers)
    tot_us = sum(p["us_hits"] for p in papers)
    tot_uk = sum(p["uk_hits"] for p in papers)

    cap_prefix_counts: Counter[str] = Counter()
    note_style_counts: Counter[str] = Counter()
    decl_counts: Counter[str] = Counter()
    supp_callout_counts: Counter[str] = Counter()
    cap_samples: list[dict[str, str]] = []
    note_samples: list[dict[str, str]] = []

    for p in papers:
        cap_prefix_counts.update(p["caption_prefixes"])
        note_style_counts.update(p["table_note_styles"])
        decl_counts.update(p["declarations"])
        supp_callout_counts.update(p.get("supp_callouts", {}))
        for smp in p["caption_samples"]:
            if len(cap_samples) < 3:
                cap_samples.append({"source": p["name"], "text": smp})
        for smp in p["table_note_samples"]:
            if len(note_samples) < 3:
                note_samples.append({"source": p["name"], "text": smp})

    if tot_fig_zh > (tot_fig_abbr + tot_fig_full):
        fig_style = "图 N"
    elif tot_fig_abbr == 0 and tot_fig_full == 0:
        fig_style = "图 N" if tot_fig_zh > 0 else "unobserved"
    elif tot_fig_abbr > 0 and tot_fig_full > 0:
        fig_style = f"mixed: Fig. N ({tot_fig_abbr}) / Figure N ({tot_fig_full})"
    elif tot_fig_abbr >= tot_fig_full:
        fig_style = "Fig. N"
    else:
        fig_style = "Figure N"
    subpanel_style = "(a)" if tot_sub_lo >= tot_sub_hi else "(A)"
    if tot_sub_lo == 0 and tot_sub_hi == 0:
        subpanel_style = "unobserved"
    if tot_eq_zh > (tot_eq_abbr + tot_eq_full):
        eq_style = "式 (N)"
    elif tot_eq_abbr == 0 and tot_eq_full == 0:
        eq_style = "式 (N)" if tot_eq_zh > 0 else "unobserved"
    else:
        eq_style = "Eq. (N)" if tot_eq_abbr >= tot_eq_full else "Equation (N)"

    if guide and guide.get("citation_style"):
        cite_style = f"{guide['citation_style']} (guide)"
    elif tot_ay == 0 and tot_num == 0:
        cite_style = "unobserved"
    elif tot_ay >= tot_num:
        conn_word = "&" if tot_amp > tot_and else "and"
        cite_style = f"author-year ({conn_word})"
    else:
        cite_style = "numeric [N]"

    if guide and guide.get("spelling"):
        spelling_style = f"{guide['spelling']} (guide)"
    elif (tot_us == 0 and tot_uk == 0) or (papers and all(p.get("is_cjk") for p in papers) and (tot_us + tot_uk) < 5):
        spelling_style = "unobserved"
    elif tot_us >= tot_uk:
        spelling_style = f"US English ({tot_us} vs {tot_uk} UK)"
    else:
        spelling_style = f"UK English ({tot_uk} vs {tot_us} US)"

    suggested_config: dict[str, object] = {}
    if baseline_config_ref and prose_profile is not None:
        suggested_config["ref_baseline"] = baseline_config_ref
    if guide and guide.get("no_em_dash"):
        suggested_config["no_em_dash"] = True
    elif (
        prose_profile
        and prose_profile.get("unit_scale", 0) >= 1000
        and prose_profile["rates_per_1k"]["dashes"] == 0.0
    ):
        suggested_config["count_dashes"] = True
    if guide and guide.get("abstract_word_limit"):
        suggested_config["max_abstract_words"] = guide["abstract_word_limit"]
    if guide and guide.get("highlights_max_chars"):
        suggested_config["max_highlight_chars"] = guide["highlights_max_chars"]
    if guide and guide.get("highlights_min_bullets") and guide.get("highlights_max_bullets"):
        suggested_config["min_highlights"] = guide["highlights_min_bullets"]
        suggested_config["max_highlights"] = guide["highlights_max_bullets"]
    if guide and guide.get("blinding") == "double-blind":
        suggested_config["double_blind"] = True
    if guide and guide.get("required_declarations"):
        req_secs = [
            d for d in guide["required_declarations"]
            if d != "TOC Graphic / Graphical Abstract"
        ]
        if req_secs:
            suggested_config["required_sections"] = req_secs

    return {
        "guide": guide,
        "papers": papers,
        "conventions": {
            "figure_callout": fig_style,
            "subpanel_label": subpanel_style,
            "equation_callout": eq_style,
            "supplementary_callout": (
                ", ".join(f"{k} ({v})" for k, v in supp_callout_counts.most_common(6))
                if supp_callout_counts
                else "unobserved"
            ),
            "citation_style": cite_style,
            "spelling": spelling_style,
            "caption_prefix": cap_prefix_counts.most_common(1)[0][0] if cap_prefix_counts else "unobserved",
            "inline_caption_abbrev": any(p["has_inline_abbrev"] for p in papers),
            "table_note_style": note_style_counts.most_common(1)[0][0] if note_style_counts else "unobserved",
            "declarations_seen": [k for k, _ in decl_counts.most_common()],
        },
        "caption_samples": cap_samples,
        "table_note_samples": note_samples,
        "suggested_config": suggested_config,
    }


def load_config(config_path: str | None) -> dict:
    if not config_path:
        return {}
    data = json.loads(Path(config_path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("Config file must be a JSON object")
    return data


def write_lint_config(
    config_path: Path,
    suggested_config: dict,
    *,
    force: bool = False,
    venue: str | None = None,
    guide_path: str | None = None,
) -> dict:
    """Merge suggested venue lint rules into .manuscript_lint.json while isolating venue switches."""
    merged: dict[str, object] = {}
    prev_meta: dict[str, object] = {}
    if config_path.is_file() and not force:
        try:
            existing = json.loads(config_path.read_text(encoding="utf-8-sig"))
        except ValueError as exc:
            raise ValueError(
                f"existing config {config_path} is not valid JSON ({exc}); fix it or pass --force to overwrite"
            ) from exc
        if not isinstance(existing, dict):
            raise ValueError(
                f"existing config {config_path} must be a JSON object; fix it or pass --force to overwrite"
            )
        merged.update(existing)
        raw_meta = merged.get("_profile_meta")
        if isinstance(raw_meta, dict):
            prev_meta = raw_meta

    prev_venue = str(prev_meta.get("venue") or "").strip()
    prev_guide = str(prev_meta.get("guide") or "").strip()
    cur_venue = (venue or "").strip()
    cur_guide = (guide_path or "").strip()
    venue_switched = bool(cur_venue and prev_venue and cur_venue.lower() != prev_venue.lower())
    guide_replaced = bool(cur_guide and prev_guide and cur_guide != prev_guide)
    # Also clear prior profile-managed keys when switching venue/guide even if no _profile_meta key existed yet?
    # Keep manual configs untouched when prev_meta is absent; only clear keys recorded as profile-managed.
    prev_managed = [k for k in (prev_meta.get("managed_keys") or []) if isinstance(k, str)]
    if (venue_switched or guide_replaced) and prev_managed:
        for stale_key in prev_managed:
            if stale_key != "ref_baseline":
                merged.pop(stale_key, None)

    if "ref_baseline" in suggested_config:
        # Drop legacy raw-PDF ref keys so they do not silently shadow the cached ref_baseline
        merged.pop("ref", None)
        merged.pop("ref_section", None)

    written_keys: list[str] = []
    for key, value in suggested_config.items():
        if key == "count_dashes" and merged.get("no_em_dash"):
            continue
        if key == "style_audit" and key in merged:
            continue
        merged[key] = value
        written_keys.append(key)

    next_managed = set(written_keys) if (venue_switched or guide_replaced) else (set(prev_managed) | set(written_keys))
    merged["_profile_meta"] = {
        "venue": cur_venue or prev_venue or None,
        "guide": cur_guide or (None if venue_switched else prev_guide or None),
        "managed_keys": sorted(next_managed),
    }

    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return merged


def build_style_profile_report(
    ref_inputs: list[str],
    *,
    template_path: Path | None = None,
    section_query: str | None = None,
    target_path: Path | None = None,
    target_section: str | None = None,
    target_role: str | None = None,
    guide_path: Path | None = None,
    venue: str | None = None,
    article_type: str | None = None,
    baseline_config_ref: str | None = None,
) -> dict | None:
    """Build a quantitative venue/section benchmark report, format snapshot, and optional target delta."""
    raw_cache: dict[str, tuple[Path, str, bool]] = {}
    excluded = tuple(p for p in (template_path, guide_path) if p)
    baseline = build_ref_baseline(ref_inputs, section_query=section_query, raw_cache=raw_cache,
                                  exclude_sources=excluded)
    if not baseline:
        return None

    effective_role = "approved-anchor" if target_role == "anchor" else (target_role or "unset")
    target_profile: dict | None = None
    target_info = None
    blocked = None if baseline["profile"] else "no usable benchmark prose for the requested scope"
    contrastive_deltas: list[dict[str, object]] = []

    raw_docs: list[tuple[Path, str, bool]] = []
    seen_doc_paths: set[str] = set()
    for src in list(baseline["sources"]) + list(baseline.get("skipped_sources", [])):
        spath = str(src["path"])
        if spath in seen_doc_paths:
            continue
        cached_doc = raw_cache.get(spath)
        if cached_doc is not None:
            seen_doc_paths.add(spath)
            raw_docs.append(cached_doc)
            continue
        sp = Path(spath)
        if not sp.is_file() or sp.name.lower() in SKILL_ARTIFACT_NAMES or sp.suffix.lower() == ".json":
            continue
        txt, err, _ = _read_carrier(sp)
        if txt and not err:
            seen_doc_paths.add(spath)
            raw_docs.append((sp, txt, sp.suffix.lower() == ".tex"))
    format_snapshot = extract_format_snapshot(
        raw_docs,
        guide_path=guide_path,
        prose_profile=baseline["profile"],  # type: ignore[arg-type]
        baseline_config_ref=baseline_config_ref,
    )
    layout = [inspect_layout(p, "Example") for p, _, _ in raw_docs
              if p.suffix.lower() in {".pdf", ".docx"}]
    if guide_path and guide_path.suffix.lower() in {".pdf", ".docx"}:
        layout.append(inspect_layout(guide_path, "Guide"))
    if template_path:
        template = inspect_layout(template_path, "Template")
        if "unavailable" in template:
            raise ValueError(f"cannot inspect template {template_path}: {template['unavailable']}")
        layout.append(template)

    if target_path is not None:
        effective_sec = target_section if target_section is not None else section_query
        target_info, _, target_profile = _profile_source(target_path, effective_sec)
        target_info.update(role=effective_role, profile=target_profile)
        if target_info.get("reason"):
            blocked = target_info["reason"]

    if target_profile and not blocked:
        ref_prof: dict = baseline["profile"]  # type: ignore[assignment]
        metrics_to_compare = [
            ("Sentence length mean", ref_prof["sentence_length"]["mean"], target_profile["sentence_length"]["mean"]),
            ("Sentences per paragraph", ref_prof["mean_sents_per_para"], target_profile["mean_sents_per_para"]),
            ("Substantive parens / 1k", ref_prof["rates_per_1k"]["parens"], target_profile["rates_per_1k"]["parens"]),
            ("Dashes / 1k", ref_prof["rates_per_1k"]["dashes"], target_profile["rates_per_1k"]["dashes"]),
            ("Semicolons / 1k", ref_prof["rates_per_1k"]["semicolons"], target_profile["rates_per_1k"]["semicolons"]),
            ("Hedging cues / 1k (info only)", ref_prof["rates_per_1k"]["hedges"], target_profile["rates_per_1k"]["hedges"]),
            ("Assertive verbs / 1k (info only)", ref_prof["rates_per_1k"]["assertives"], target_profile["rates_per_1k"]["assertives"]),
            ("Reporting verbs / 1k", ref_prof["rates_per_1k"]["reporting_verbs"], target_profile["rates_per_1k"]["reporting_verbs"]),
        ]
        for label, r_val, t_val in metrics_to_compare:
            if r_val is None or t_val is None:
                continue
            contrastive_deltas.append({
                "metric": label,
                "benchmark": r_val,
                "target": t_val,
                "delta": round(float(t_val) - float(r_val), 2),
            })

    return {
        "mode": "profile",
        "venue": venue,
        "article_type": article_type,
        "section_query": section_query,
        "draft_style_role": effective_role,
        "requested_count": baseline["requested_count"],
        "success_count": baseline["success_count"],
        "comparison_blocked": blocked,
        "sources": baseline["sources"],
        "skipped_sources": baseline.get("skipped_sources", []),
        "baseline": baseline,
        "profile": baseline["profile"],
        "format_snapshot": format_snapshot,
        "layout": layout,
        "target": target_info,
        "contrastive_deltas": contrastive_deltas,
    }


def _render_venue_format_block(report: dict, *, preserved_meta: dict[str, str] | None = None) -> str:
    fmt = report.get("format_snapshot")
    meta = preserved_meta or {}
    lines = [
        "<!-- VENUE-FORMAT:START -->",
        "## 1. Venue Format & Submission Contract",
        "> **Priority:** Verified submission instructions control delivery. Inspect original pages for layout. Counts and text matches are candidates, not verified rules.",
    ]
    if report.get("venue"):
        lines.append(f"- Target venue: {report['venue']}")
    elif meta.get("venue_line"):
        lines.append(meta["venue_line"])
    if report.get("article_type"):
        lines.append(f"- Article type: {report['article_type']}")
    elif meta.get("article_type_line"):
        lines.append(meta["article_type_line"])
    if isinstance(fmt, dict):
        conv = fmt["conventions"]
        guide = fmt.get("guide")
        if guide:
            g_notes = "; ".join(guide.get("notes") or ["no explicit numeric/format constraints matched"])
            lines.append(f"- Official guide (`{guide['path']}`): {g_notes}")
        elif meta.get("guide_line"):
            lines.append(meta["guide_line"])
        else:
            lines.append("- Official guide: none supplied (inferred from benchmark papers; verify submission layout against target journal's Guide for Authors).")

        if fmt.get("papers"):
            lines.extend([
                "",
                "| Benchmark Paper | Abstract (w/c) | Body Scale | Merged R&D? | Standalone Conc? | Top-level Headings |",
                "| --- | ---: | ---: | :---: | :---: | --- |",
            ])
            for pinfo in fmt["papers"]:
                abs_str = str(pinfo["abstract_words"]) if pinfo["abstract_words"] is not None else "—"
                rd_str = "Yes" if pinfo["merged_results_discussion"] else "No"
                conc_str = "Yes" if pinfo["standalone_conclusion"] else "No"
                top_h = pinfo["top_headings"]
                hd_str = " / ".join(top_h[:8]) + (" / …" if len(top_h) > 8 else "") if top_h else "—"
                lines.append(
                    f"| `{pinfo['name']}` | {abs_str} | {pinfo['body_words']} | {rd_str} | {conc_str} | {hd_str} |"
                )

        decl_str = ", ".join(conv["declarations_seen"]) or "unobserved"
        lines.extend([
            "",
            f"- Text matches (not artwork labels): figures `{conv['figure_callout']}`, panel letter case e.g. `{conv['subpanel_label']}`, equations `{conv['equation_callout']}`",
            f"- Supplementary / Appendix callouts: `{conv.get('supplementary_callout', 'unobserved')}`",
            f"- Caption text candidates: prefix `{conv['caption_prefix']}`, inline abbreviation match `{conv['inline_caption_abbrev']}`, non-PDF note marker `{conv['table_note_style']}`. Verify PDF table notes on the page.",
            f"- Citations & spelling: `{conv['citation_style']}`, spelling `{conv['spelling']}`",
            f"- Back-matter declarations seen: {decl_str}",
        ])
        if fmt.get("caption_samples"):
            lines.append("- Observed caption samples:")
            for smp in fmt["caption_samples"]:
                lines.append(f"  - `{smp['source']}`: {smp['text']}")
        if fmt.get("table_note_samples"):
            lines.append("- Observed table-footnote samples:")
            for smp in fmt["table_note_samples"]:
                lines.append(f"  - `{smp['source']}`: {smp['text']}")
        lines.extend([
            "- Suggested fast `.manuscript_lint.json` baseline (mechanical checks only; pass `--ref-section` with a cached baseline JSON when running section drift):",
            "```json",
            json.dumps(fmt["suggested_config"], ensure_ascii=False, indent=2),
            "```",
        ])
    lines.append("<!-- VENUE-FORMAT:END -->")
    return "\n".join(lines)


def _render_default_section_notes(sec_label: str) -> str:
    return "\n".join([
        f"<!-- SECTION-NOTES:START {sec_label} -->",
        f"#### Qualitative Transferable Tendencies ({sec_label})",
        "- **Paragraph opening & hook**: <!-- How fast this section reaches the observation/question -->",
        "- **Evidence-to-claim stride**: <!-- Granularity of inference; when independent lines of evidence combine -->",
        "- **Literature & comparison timing**: <!-- Where prior work enters relative to author findings -->",
        "- **Causal & hedging threshold**: <!-- Conditions under which stronger vs. hedged verbs appear -->",
        "- **Paragraph closure**: <!-- Local synthesis, boundary, or transition to the next question -->",
        "",
        f"#### Function-paired comparison ({sec_label})",
        "Pair passages that perform the same argumentative task. Record locations and reasoning in your own words.",
        "| Shared function | Benchmark passage | Draft passage | Split or keep together, and why |",
        "| --- | --- | --- | --- |",
        "| | | | |",
        "Split where a change of evidence or scope needs a separate inference. Keep both sides of a comparison together when they share a condition or denominator.",
        f"<!-- SECTION-NOTES:END {sec_label} -->",
    ])


def _render_section_profile_block(report: dict, *, preserved_notes: str | None = None) -> str:
    prof: dict | None = report["profile"]
    sec_label = (report.get("section_query") or "All body prose").strip()
    role_val = report.get("draft_style_role", "unset")
    role_note = {
        "content-only": "`content-only` (keep draft facts/terms only; replace AI/rough phrasing with benchmark or neutral style)",
        "approved-anchor": "`approved-anchor` (preserve approved draft voice; apply benchmark only for targeted calibration)",
    }.get(role_val, "`unset` (ask author before treating current draft prose as a style anchor)")

    lines = [
        f"<!-- SECTION-PROFILE:START {sec_label} -->",
        f"### Section: {sec_label}",
        f"- Section scope: `{sec_label}`",
    ]
    if report.get("target") or role_val != "unset":
        lines.append(f"- Target draft style role (local diagnostic — record in `MANUSCRIPT-CONTEXT.md`, omit when reusing across papers): {role_note}")
    lines.append(f"- References used: {report['success_count']} / {report['requested_count']} requested")
    for src in report.get("sources", []):
        hd = ", ".join(src["matched_headings"]) if src["matched_headings"] else "full body"
        lines.append(f"- `{src['path']}` ({src['backend']}, {hd})")
        if "share_percent" in src:
            lines.append(f"  - {src['en_words']} words / {src['zh_chars']} Han characters. "
                         f"Share by combined count {src['share_percent']}%.")
        if src["paragraph_issue"]:
            lines.append(f"  - Paragraph boundaries uncertain: {src['paragraph_issue']}")
    for sk in report.get("skipped_sources", []):
        avail = sk.get("all_headings") or sk.get("matched_headings") or []
        hd = " / ".join(avail[:6]) if avail else "—"
        lines.append(f"- Skipped `{sk['path']}` ({sk['backend'] or 'no backend'}, available headings: {hd}, {sk['reason']})")

    if report["target"]:
        target = report["target"]
        scope = ", ".join(target["matched_headings"]) or target["section"] or "full body"
        lines.append(f"- Target `{target['path']}` ({target['backend'] or 'no backend'}, {scope})")
        if target.get("paragraph_issue"):
            lines.append(f"  - Sentences per paragraph unavailable: {target['paragraph_issue']}")
    if report["comparison_blocked"]:
        lines.append(f"- Comparison blocked: {report['comparison_blocked']}")

    if prof is not None:
        unit_lbl = "chars" if prof["language"] == "zh" else "words"
        lines.append(f"- Corpus scale: {prof['unit_scale']} {unit_lbl}, {prof['sentences']} sentences")
        para_mean = prof["mean_sents_per_para"]
        para_label = f"{para_mean:.1f}" if para_mean is not None else f"Unavailable ({prof['paragraph_issue']})"
        sl = prof["sentence_length"]
        rates = prof["rates_per_1k"]

        src_with_metrics = [s for s in report.get("sources", []) if isinstance(s.get("metrics"), dict)]
        if src_with_metrics:
            lines.extend([
                "",
                "#### Per-Paper Dispersion & Pooled Baseline",
                f"| Source | Sent Len ({unit_lbl}) | Parens/1k | Dashes/1k | Semicolons/1k | Hedges/1k (info) | Assertives/1k (info) |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ])
            for src in src_with_metrics:
                m = src["metrics"]
                lines.append(
                    f"| `{Path(str(src['path'])).name}` | {m['sentence_mean']:.1f} ± {m['sentence_stdev']:.1f} | "
                    f"{m['parens_per_1k']:.2f} | {m['dashes_per_1k']:.2f} | {m['semicolons_per_1k']:.2f} | "
                    f"{m['hedges_per_1k']:.2f} | {m['assertives_per_1k']:.2f} |"
                )
            if len(src_with_metrics) >= 2:
                def _rng(key: str, fmt_spec: str = ".2f") -> str:
                    vals = [s["metrics"][key] for s in src_with_metrics]
                    return f"{min(vals):{fmt_spec}}–{max(vals):{fmt_spec}}"
                lines.append(
                    f"| **Range (min–max)** | {_rng('sentence_mean', '.1f')} | {_rng('parens_per_1k')} | "
                    f"{_rng('dashes_per_1k')} | {_rng('semicolons_per_1k')} | {_rng('hedges_per_1k')} | {_rng('assertives_per_1k')} |"
                )

        lines.extend([
            "",
            "#### Pooled Quantitative Baseline",
            "> **Note:** Use dispersion and rates as orientation aids, not quotas. Hedging and assertive rates reflect evidence strength, not style targets.",
            "| Metric | Benchmark |",
            "| --- | ---: |",
            f"| Sentence length ({unit_lbl}, mean ± SD) | {sl['mean']:.1f} ± {sl['stdev']:.1f} |",
            f"| Sentence length (p25 / p75 / max) | {sl['p25']:.1f} / {sl['p75']:.1f} / {sl['max']} |",
            f"| Sentences per paragraph (mean) | {para_label} |",
            f"| Substantive parens / 1k {unit_lbl} | {rates['parens']:.2f} |",
            f"| Dashes / 1k {unit_lbl} | {rates['dashes']:.2f} |",
            f"| Semicolons / 1k {unit_lbl} | {rates['semicolons']:.2f} |",
            f"| Hedging cues / 1k {unit_lbl} (info only) | {rates['hedges']:.2f} |",
            f"| Assertive verbs / 1k {unit_lbl} (info only) | {rates['assertives']:.2f} |",
            f"| Reporting verbs / 1k {unit_lbl} | {rates['reporting_verbs']:.2f} |",
        ])

        conn_rates = prof.get("connector_rates_per_1k", {})
        tier2_rates = prof.get("tier2_rates_per_1k", {})
        if conn_rates or tier2_rates:
            lines.extend(["", "#### Connector & Lexical Baselines (per 1k)"])
            if conn_rates:
                top_c = ", ".join(f"`{k}` ({v:.2f})" for k, v in list(conn_rates.items())[:8])
                lines.append(f"- Stock connectors: {top_c}")
            if tier2_rates:
                top_t = ", ".join(f"`{k}` ({v:.2f})" for k, v in list(tier2_rates.items())[:8])
                lines.append(f"- Tier-2 academic markers: {top_t}")

        target_info = report.get("target")
        deltas = report.get("contrastive_deltas", [])
        if target_info and deltas:
            lines.extend([
                "",
                f"#### Target vs. Benchmark Contrastive Delta (`{Path(str(target_info['path'])).name}` — local diagnostic)",
                "| Metric | Benchmark | Target Draft | Delta |",
                "| --- | ---: | ---: | ---: |",
            ])
            for row in deltas:
                lines.append(
                    f"| {row['metric']} | {row['benchmark']:.2f} | {row['target']:.2f} | {row['delta']:+.2f} |"
                )

    lines.append("")
    lines.append(preserved_notes if preserved_notes is not None else _render_default_section_notes(sec_label))
    lines.append(f"<!-- SECTION-PROFILE:END {sec_label} -->")
    return "\n".join(lines)


def format_style_profile_markdown(report: dict) -> str:
    lines = [
        "# Venue Profile (VENUE-PROFILE)",
        "",
        "> **Scope & boundary:** Venue submission contract, section-level writing baselines, and evidence expectations only. Adopting this profile does **not** authorize citing the benchmark papers or importing their facts, mechanisms, limitations, or distinctive wording. Cross-paper personal preferences belong in an optional `AUTHOR-VOICE.md`, not here.",
        "",
        _render_venue_format_block(report),
        "",
        render_layout(report.get("layout", [])),
        "",
        "## 2. Evidence Threshold & Venue Expectations (Author/LLM-Verified)",
        "- **Aims & Scope fit**: <!-- Contribution types and audience prioritized by this venue -->",
        "- **Evidence-to-claim threshold**: <!-- What orthogonal evidence or conditions license causal/mechanistic claims here -->",
        "- **Delivery & blinding checklist**: <!-- Verified from official guide: column layout, line numbers, blinding, required files -->",
        "",
        "## 3. Section-Specific Writing Baselines",
        "",
        _render_section_profile_block(report),
        "",
        "## 4. Project Revision Provenance (Local Observations)",
        "Record AI-assisted or unknown-origin `compare` diffs as local observations for this manuscript. Promote durable cross-paper preferences (with scope tags such as `[EN/Research]` or `[ZH/Thesis]`) to optional `AUTHOR-VOICE.md` only after explicit author confirmation of future use.",
    ]
    return "\n".join(lines)


def merge_venue_profile_markdown(existing: str, report: dict) -> str:
    """Update only the venue format block and active section block, preserving other sections, metadata, and manual notes."""
    updated = existing
    new_venue = str(report.get("venue") or "").strip()
    m_old_venue = re.search(r"(?m)^- Target venue:\s*(.+)$", updated)
    old_venue = m_old_venue.group(1).strip() if m_old_venue else ""
    if new_venue and old_venue and new_venue.lower() != old_venue.lower():
        # Venue transfer: do not carry over old venue guide rules or old venue section baselines.
        fresh = format_style_profile_markdown(report)
        m_prov = re.search(r"(?ms)^## 4\. Project Revision Provenance.*$", updated)
        default_prov_prefix = (
            "Record AI-assisted or unknown-origin `compare` diffs as local observations for this manuscript."
        )
        if m_prov and default_prov_prefix not in m_prov.group(0):
            fresh = re.sub(
                r"(?ms)^## 4\. Project Revision Provenance.*$",
                m_prov.group(0).rstrip(),
                fresh,
            )
        return fresh

    fmt = report.get("format_snapshot")
    has_fmt_data = isinstance(fmt, dict) and (bool(fmt.get("papers")) or bool(fmt.get("guide")))
    fmt_pat = re.compile(r"<!-- VENUE-FORMAT:START -->.*?<!-- VENUE-FORMAT:END -->", re.DOTALL)
    if has_fmt_data:
        existing_fmt = fmt_pat.search(updated)
        if existing_fmt:
            prev_block = existing_fmt.group(0)
            preserved_meta: dict[str, str] = {}
            for key, prefix in (
                ("venue_line", "- Target venue:"),
                ("article_type_line", "- Article type:"),
                ("guide_line", "- Official guide (`"),
            ):
                m_meta = re.search(rf"(?m)^{re.escape(prefix)}[^\n]*$", prev_block)
                if m_meta:
                    preserved_meta[key] = m_meta.group(0)
            new_fmt = _render_venue_format_block(report, preserved_meta=preserved_meta)
            updated = fmt_pat.sub(lambda _: new_fmt, updated, count=1)
        else:
            # Migrating a legacy STYLE-PROFILE.md that lacked VENUE-FORMAT markers
            new_fmt = _render_venue_format_block(report)
            updated = updated.rstrip() + "\n\n" + new_fmt

    updated = merge_layout(updated, report.get("layout", []))
    sec_label = (report.get("section_query") or "All body prose").strip()
    sec_pat = re.compile(
        rf"<!-- SECTION-PROFILE:START {re.escape(sec_label)} -->.*?<!-- SECTION-PROFILE:END {re.escape(sec_label)} -->",
        re.DOTALL | re.IGNORECASE,
    )
    existing_sec = sec_pat.search(updated)
    if existing_sec:
        notes_pat = re.compile(
            rf"<!-- SECTION-NOTES:START {re.escape(sec_label)} -->.*?<!-- SECTION-NOTES:END {re.escape(sec_label)} -->",
            re.DOTALL | re.IGNORECASE,
        )
        m_notes = notes_pat.search(existing_sec.group(0))
        preserved_notes = m_notes.group(0) if m_notes else None
        new_sec = _render_section_profile_block(report, preserved_notes=preserved_notes)
        updated = sec_pat.sub(lambda _: new_sec, updated, count=1)
        return updated

    new_sec = _render_section_profile_block(report)
    # Also avoid duplicating a hand-edited markerless '### Section: <Name>' block
    bare_sec_pat = re.compile(
        rf"(?ms)^### Section:\s*{re.escape(sec_label)}\s*\n.*?(?=^##\s|^### Section:|^<!-- SECTION-PROFILE:START\b|\Z)",
        re.IGNORECASE,
    )
    if bare_sec_pat.search(updated):
        return bare_sec_pat.sub(lambda _: new_sec + "\n\n", updated, count=1).rstrip()

    prov_match = re.search(r"(?m)^## 4\. Project Revision Provenance\b", updated)
    if prov_match:
        return updated[: prov_match.start()].rstrip() + "\n\n" + new_sec + "\n\n" + updated[prov_match.start() :]
    return updated.rstrip() + "\n\n" + new_sec
