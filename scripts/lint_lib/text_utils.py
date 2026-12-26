"""Text masking, section extraction, sentence splitting, and prose-scale utilities."""

from __future__ import annotations

import re
from typing import Iterable

from .carriers import _format_pdf_heading, _normalize_heading_spaces
from .patterns import (
    ABBREV_DOT,
    BARE_CITE_RE,
    BODY_DISPLAY_RE,
    CAPTION_RE,
    DISPLAY_BRACKET,
    DISPLAY_DOLLAR,
    EN_WORD,
    FENCE_BLOCK,
    INLINE_CODE,
    INLINE_DOLLAR,
    INLINE_PAREN_MATH,
    LATEX_COMMENT,
    LATEX_MATH_ENV,
    LATEX_META_CMD,
    LATEX_REF_CMD,
    LATEX_TABLE_BIB_ENV,
    LATEX_VERBATIM_ENV,
    NON_AUTHOR_CAPS,
    NUMERIC_CITE_RE,
    PAREN_CITE_RE,
    PDF_KNOWN_SECTION_RE,
    SENT_SPLIT,
    TABLE_NOTE_RE,
    URL_TOKEN,
    ZH_NARR_CITE_RE,
    _ROMAN_NUM_PAT,
    _ZH_NUM_PAT,
    is_citation_paren_content,
    is_plausible_zh_author,
)


def _blank_preserving_newlines(match: re.Match[str]) -> str:
    return "".join("\n" if ch == "\n" else " " for ch in match.group(0))


def _mask_bare_citation(match: re.Match[str]) -> str:
    if match[1].lower() in NON_AUTHOR_CAPS:
        return match[0]
    return _blank_preserving_newlines(match)


def mask_code_and_math(text: str, is_tex: bool = False) -> str:
    """Replace frontmatter, fenced code, math, comments/preamble (TeX), inline code, and URLs."""
    masked = text
    if masked.startswith("---\n") or masked.startswith("---\r\n"):
        end_fm = re.search(r"(?m)^---\s*$", masked[3:])
        if end_fm:
            end_idx = 3 + end_fm.end()
            masked = "".join("\n" if ch == "\n" else " " for ch in masked[:end_idx]) + masked[end_idx:]

    if is_tex:
        begin_doc = re.search(r"\\begin\{document\}", masked)
        if begin_doc:
            pre_end = begin_doc.end()
            masked = "".join("\n" if ch == "\n" else " " for ch in masked[:pre_end]) + masked[pre_end:]
        for pattern in (LATEX_VERBATIM_ENV, LATEX_COMMENT, LATEX_META_CMD):
            masked = pattern.sub(_blank_preserving_newlines, masked)

    for pattern in (
        FENCE_BLOCK,
        LATEX_MATH_ENV,
        DISPLAY_DOLLAR,
        DISPLAY_BRACKET,
        INLINE_CODE,
        INLINE_DOLLAR,
        INLINE_PAREN_MATH,
        URL_TOKEN,
    ):
        masked = pattern.sub(_blank_preserving_newlines, masked)
    return masked


def mask_prose(text: str, mask_headings_and_quotes: bool = False, is_tex: bool = False) -> str:
    """Replace non-prose regions with spaces while keeping line/column offsets exact."""
    masked = mask_code_and_math(text, is_tex=is_tex)
    if is_tex:
        masked = LATEX_TABLE_BIB_ENV.sub(_blank_preserving_newlines, masked)

    lines = masked.splitlines(keepends=True)
    table_rows = set()
    for i, line in enumerate(lines):
        if "|" in line and re.fullmatch(r"\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*", line):
            if i and "|" in lines[i - 1]:
                table_rows.add(i - 1)
            j = i
            while j < len(lines) and "|" in lines[j]:
                table_rows.add(j)
                j += 1
    for idx, line in enumerate(lines):
        stripped = line.lstrip()
        is_non_prose_line = idx in table_rows or stripped.startswith(("|", "<!--"))
        if mask_headings_and_quotes and not is_non_prose_line:
            is_non_prose_line = (
                stripped.startswith("#")
                or stripped.startswith(">")
                or bool(re.fullmatch(r"[-*_]{3,}\s*", stripped))
            )
            if is_tex and stripped.startswith("\\") and re.match(
                r"^\\(?:section|subsection|subsubsection|chapter|paragraph|begin\{|end\{)",
                stripped,
            ):
                is_non_prose_line = True
        if is_non_prose_line:
            lines[idx] = re.sub(r"[^\r\n]", " ", line)
    masked = "".join(lines)

    def _mask_paren_citation(match: re.Match[str]) -> str:
        inner = match.group(0)[1:-1].strip()
        if is_citation_paren_content(inner):
            return _blank_preserving_newlines(match)
        return match.group(0)

    def _mask_zh_narr_citation(match: re.Match[str]) -> str:
        if is_plausible_zh_author(match.group(1)):
            return _blank_preserving_newlines(match)
        return match.group(0)

    masked = LATEX_REF_CMD.sub(_blank_preserving_newlines, masked)
    masked = PAREN_CITE_RE.sub(_mask_paren_citation, masked)
    for pattern in (NUMERIC_CITE_RE, BODY_DISPLAY_RE):
        masked = pattern.sub(_blank_preserving_newlines, masked)
    masked = BARE_CITE_RE.sub(_mask_bare_citation, masked)
    masked = ZH_NARR_CITE_RE.sub(_mask_zh_narr_citation, masked)
    return masked


def _offset_to_line_col(text: str, offset: int) -> tuple[int, int]:
    line = text.count("\n", 0, offset) + 1
    line_start = text.rfind("\n", 0, offset) + 1
    return line, offset - line_start + 1


def is_cjk_dominant(text: str) -> bool:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    return cjk > 0 and cjk / max(cjk + latin, 1) >= 0.15


def split_sections(lines: list[str]) -> tuple[int, int]:
    """Return (ref_start_idx, caption_start_idx) 0-based line indices (len if absent)."""
    ref_idx = len(lines)
    cap_idx = len(lines)
    for i, line in enumerate(lines):
        stripped = _normalize_heading_spaces(line)
        if ref_idx == len(lines) and (
            re.match(
                rf"^#{{1,6}}\s+(?:(?:\d+[.)]?|{_ROMAN_NUM_PAT}\.|{_ZH_NUM_PAT}[、.．])\s+)?(?:References|Bibliography|参考文献)[:：]?$",
                stripped,
                re.IGNORECASE,
            )
            or re.match(r"^\\(?:section|chapter)\*?\{(?:References|Bibliography|参考文献)\}", stripped, re.IGNORECASE)
            or re.match(r"^\\begin\{thebibliography\}", stripped)
        ):
            ref_idx = i
        if cap_idx == len(lines) and re.match(
            r"^#{1,6}\s+(?:FIGURE CAPTIONS|FIGURE LEGENDS|TABLES|图题|图表说明|表格)[:：]?$", stripped, re.IGNORECASE
        ):
            cap_idx = i
    return ref_idx, cap_idx


def extract_abstract(text: str) -> tuple[str | None, int]:
    """Return (abstract_text, start_line_1based)."""
    stop_pat = (
        r"(?=(?:\r?\n)+(?:\*{0,2})(?:Keywords|Key\s*words|关[ \t\u3000]*键[ \t\u3000]*词|【关键词】|中图分类号)"
        r"|(?:\r?\n)+#{1,3}\s|(?:\r?\n)+(?:©|\(c\)|Copyright\b|All rights reserved|This is an open access)|\Z)"
    )
    m = re.search(
        rf"^#{{1,3}}\s+(?:Abstract|摘[ \t\u3000]*要)[:：]?[ \t]*(?:\r?\n)+(.+?){stop_pat}",
        text,
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    if not m:
        m = re.search(
            r"\\begin\{abstract\}\s*\r?\n?(.+?)\\end\{abstract\}",
            text,
            re.DOTALL,
        )
    if not m:
        m = re.search(
            rf"^(?:\*\*|【)?(?:Abstract|摘[ \t\u3000]*要)(?:\*\*|】)?\s*[:：][ \t]*(.+?){stop_pat}",
            text,
            re.MULTILINE | re.DOTALL | re.IGNORECASE,
        )
    if not m:
        return None, 1
    body = re.sub(
        r"^(?:\*\*|【)?(?:Keywords|Key\s*words|关[ \t\u3000]*键[ \t\u3000]*词)(?:\*\*|】)?[:：]?[^\n]*(?:\n|$)",
        "",
        m.group(1).strip(),
        flags=re.IGNORECASE | re.MULTILINE,
    )
    body = re.sub(
        r"\n+(?:©|\(c\)|Copyright\b|All rights reserved|This is an open access)[^\n]*.*$",
        "",
        body,
        flags=re.IGNORECASE | re.DOTALL,
    ).strip()
    if not body:
        return None, 1
    line_no = text.count("\n", 0, m.start(1)) + 1
    return body, line_no


def _is_header_or_meta_line(line: str) -> bool:
    stripped = line.lstrip()
    return (
        stripped.startswith(
            (
                "**Authors:**", "*Affiliation", "**作者", "*单位",
                "**Author", "*Correspondence", "*\\*", "**[",
                "**CRediT", "**Declaration", "**Data availability",
                "**Acknowledgements", "**Acknowledgments", "**Funding",
                "**Keywords", "**关键词", "**Highlights",
            )
        )
        or "Corresponding author" in stripped
        or "通讯作者" in stripped
        or bool(CAPTION_RE.match(stripped.rstrip()))
        or bool(TABLE_NOTE_RE.match(stripped))
    )


def _is_declaration_heading(line: str) -> bool:
    low = line.strip().lstrip("#").strip().lower()
    return low.startswith(
        (
            "credit",
            "author contribution",
            "作者贡献",
            "declaration of competing",
            "competing interest",
            "利益冲突",
            "acknowledgement",
            "acknowledgment",
            "致谢",
            "data availability",
            "数据可用",
            "funding",
            "appendix",
            "附录",
        )
    )


def _declaration_line_indices(lines: list[str]) -> set[int]:
    """Return 0-based line indices inside back-matter declaration/CRediT sections."""
    indices: set[int] = set()
    in_decl = False
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("## "):
            in_decl = _is_declaration_heading(stripped)
            continue
        if in_decl:
            indices.add(idx)
    return indices


def _mask_non_prose_sections(
    prose_masked: str,
    raw_lines: list[str],
    ref_idx: int,
    cap_idx: int | None = None,
) -> str:
    """Blank out References, figure captions, header metadata, and declaration lines for style auditing."""
    lines = prose_masked.splitlines(keepends=True)
    decl_indices = _declaration_line_indices(raw_lines)
    ref_end = len(raw_lines)
    if ref_idx < len(raw_lines):
        for idx in range(ref_idx + 1, len(raw_lines)):
            if raw_lines[idx].strip().startswith("## "):
                ref_end = idx
                break
    cap_end = len(raw_lines)
    if cap_idx is not None and cap_idx < len(raw_lines):
        for idx in range(cap_idx + 1, len(raw_lines)):
            if raw_lines[idx].strip().startswith("## "):
                cap_end = idx
                break
    in_caption = False
    in_nonprose_back = False
    for idx in range(len(lines)):
        raw_line = raw_lines[idx].strip()
        if raw_line.startswith("## "):
            h_low = _normalize_heading_spaces(raw_line.lstrip("#").strip()).rstrip(":：").lower()
            in_nonprose_back = h_low in {
                "tables", "表格", "figure captions", "figure legends", "图题", "图表说明",
            }
        if CAPTION_RE.match(raw_line) or TABLE_NOTE_RE.match(raw_line):
            in_caption = True
        elif not raw_line or raw_line.startswith(("#", "|")) or not lines[idx].strip():
            in_caption = False
        in_cap = cap_idx is not None and (cap_idx <= idx < cap_end)
        is_meta = _is_header_or_meta_line(raw_lines[idx]) if idx < len(raw_lines) else False
        if idx in decl_indices or (ref_idx <= idx < ref_end) or in_cap or in_nonprose_back or is_meta or in_caption:
            lines[idx] = re.sub(r"[^\r\n]", " ", lines[idx])
    return "".join(lines)


def _split_paragraphs_with_offsets(masked: str) -> list[tuple[int, str]]:
    paragraphs: list[tuple[int, str]] = []
    for match in re.finditer(r"(?:[^\S\n]*\S[^\n]*(?:\n|$))+", masked):
        chunk = match.group(0)
        if chunk.strip():
            paragraphs.append((match.start(), chunk))
    return paragraphs


def _split_sentences(para: str) -> list[str]:
    protected = ABBREV_DOT.sub(lambda m: m.group(0).replace(".", "<DOT>"), para)
    protected = re.sub(r"\b(?:[A-Z]\.\s*)+(?=[A-Z][a-z])", lambda m: m[0].replace(".", "<DOT>"), protected)
    protected = re.sub(r"(?<=\d)\.(?=\d)", "<DOT>", protected)
    parts = SENT_SPLIT.split(protected.strip())
    sentences: list[str] = []
    for part in parts:
        for sp in re.split(r"(?<=[。！？])", part):
            restored = sp.replace("<DOT>", ".").strip()
            if restored:
                sentences.append(restored)
    return sentences


def _prose_scale(masked: str) -> tuple[int, int]:
    en_words = len(EN_WORD.findall(masked))
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", masked))
    return en_words, zh_chars


def _strip_section_number(title: str) -> str:
    norm = _normalize_heading_spaces(title)
    cleaned = re.sub(
        r"^\s*(?:第\s*[0-9一二三四五六七八九十]+\s*[章节部分]|(?:I|II|III|IV|V|VI|VII|VIII|IX|X|XI|XII)\.\s+|[A-H]\.\s+|[一二三四五六七八九十]+[、.．]\s*|(?:（|\()[一二三四五六七八九十]+(?:）|\))\s*|chapter\s+\d+|section\s+\d+|\d+(?:\.\d+)*)[.\s、:：-]*",
        "",
        norm,
        flags=re.IGNORECASE,
    )
    return cleaned.strip() or norm


_SECTION_SYNONYMS: dict[str, tuple[str, ...]] = {
    "methods": ("methods", "method", "methodology", "experimental", "材料与方法", "实验方法", "研究方法", "方法"),
    "method": ("methods", "method", "methodology", "experimental", "材料与方法", "实验方法", "研究方法", "方法"),
    "introduction": ("introduction", "引言", "前言", "绪论"),
    "results": ("results", "result", "结果"),
    "discussion": ("discussion", "讨论"),
    "conclusion": ("conclusion", "conclusions", "结论"),
    "conclusions": ("conclusion", "conclusions", "结论"),
}


def _section_title_matches(query: str, title_plain: str) -> bool:
    q = query.strip().lower()
    t = title_plain.strip().lower()
    if q in t:
        return True
    syns = _SECTION_SYNONYMS.get(q)
    if not syns:
        return False
    for syn in syns:
        if syn.isascii():
            if re.search(rf"\b{re.escape(syn)}\b", t):
                return True
        elif syn in t:
            return True
    return False


def _extract_section_with_lines(
    text: str, section_query: str, is_tex: bool = False
) -> tuple[str, list[str], set[int], bool]:
    """Extract lines and 1-based line numbers belonging to headings matching section_query.

    Returns (section_text, matched_headings, matched_line_numbers, has_competing_top_section).
    """
    q = section_query.strip().lower()
    if not q:
        return text, [], set(range(1, len(text.splitlines()) + 1)), False
    lines = text.splitlines()
    collected: list[str] = []
    matched: list[str] = []
    line_nums: set[int] = set()
    active_level: int | None = None
    has_competing_top_section = False

    if is_tex:
        tex_sec_re = re.compile(r"^\s*\\((?:sub)*section)\*?(?:\[[^\]]*\])?\{([^}]*)\}")
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if active_level is not None and (
                stripped.startswith("\\begin{thebibliography}") or stripped.startswith("\\end{document}")
            ):
                active_level = None
                continue
            m = tex_sec_re.match(line)
            if m:
                cmd, raw_title = m.group(1), m.group(2).strip()
                level = 1 + cmd.count("sub")
                title_plain = _strip_section_number(raw_title).lower()
                if level == 1:
                    has_competing_top_section = True
                if active_level is not None and level <= active_level:
                    active_level = None
                if active_level is None and _section_title_matches(q, title_plain):
                    active_level = level
                    matched.append(raw_title)
                    collected.append(line)
                    line_nums.add(idx)
                    continue
            if active_level is not None:
                collected.append(line)
                line_nums.add(idx)
        return "\n".join(collected), matched, line_nums, has_competing_top_section

    md_head_re = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
    h1_count = 0
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        heading = stripped if stripped.startswith("#") else _format_pdf_heading(stripped, 10, False, 10)
        m = md_head_re.match(heading or "")
        if m:
            level = len(m.group(1))
            raw_title = m.group(2).strip()
            title_plain = _strip_section_number(raw_title).lower()
            is_back_matter = (
                title_plain in {"references", "bibliography", "参考文献", "figure captions", "figure legends", "图题", "图表说明", "tables", "表格"}
                or _is_declaration_heading(line.strip())
            )
            if not is_back_matter:
                if level == 1:
                    h1_count += 1
                    if h1_count >= 2 or PDF_KNOWN_SECTION_RE.match(title_plain):
                        has_competing_top_section = True
                elif level == 2:
                    has_competing_top_section = True
            if active_level is not None and (level <= active_level or is_back_matter):
                active_level = None
            if active_level is None and not is_back_matter and _section_title_matches(q, title_plain):
                active_level = level
                matched.append(raw_title)
                collected.append(heading)
                line_nums.add(idx)
                continue
        if active_level is not None:
            collected.append(heading if m else line)
            line_nums.add(idx)

    return "\n".join(collected), matched, line_nums, has_competing_top_section


def _extract_section_text(text: str, section_query: str, is_tex: bool = False) -> tuple[str, list[str]]:
    """Extract lines belonging to headings matching section_query from Markdown, DOCX-MD, or LaTeX."""
    sec_text, matched, _, _ = _extract_section_with_lines(text, section_query, is_tex=is_tex)
    return sec_text, matched


def _percentile(sorted_vals: list[int], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return round(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac, 2)


def _normalize_plain_headings(text: str, *, is_tex: bool) -> str:
    if is_tex:
        return text
    return "\n".join(
        line if line.lstrip().startswith("#") else (_format_pdf_heading(line, 10, False, 10) or line)
        for line in text.splitlines()
    )


def parse_unit_groups(values: Iterable[str]) -> list[tuple[str, tuple[str, ...]]]:
    groups = []
    for value in values:
        variants = tuple(item for item in value.split("|") if item)
        if len(variants) >= 2:
            groups.append((value, variants))
    return groups
