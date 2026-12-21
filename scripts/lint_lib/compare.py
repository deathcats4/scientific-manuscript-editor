"""Post-edit fidelity gate and candidate author revision-preference extraction."""

from __future__ import annotations

from collections import Counter
import difflib
import re

from .patterns import (
    ASSERTIVE_RE,
    AUTHOR_YEAR_CITE_RE,
    DIRECTION_RE,
    DISPLAY_REF_RE,
    HEDGE_RE,
    LATEX_CITE_KEYS_RE,
    NEGATION_RE,
    NON_AUTHOR_CAPS,
    NUMBER_RE,
    PAREN_CITE_RE,
    URL_TOKEN,
)
from .style_audit import _mask_for_style, compute_prose_profile
from .text_utils import _extract_section_text, mask_code_and_math, split_sections


_DOI_TOKEN_RE = re.compile(r"\b10\.\d{4,9}/[^\s,;)}\]]+")
_SAMPLE_ID_RE = re.compile(r"\b[A-Za-z]{1,6}\d*[-_]\d+(?:\.\d+)?(?:[-_][A-Za-z0-9.]+)*\b")
_DIM_TAG_RE = re.compile(r"\b[23]D\b")
_YEARS_PAT = r"(?:18|19|20)\d{2}[a-z]?(?:\s*[,，]\s*(?:(?:18|19|20)\d{2}[a-z]?|[a-z]\b))*"
_ZH_PAREN_BLOCK_RE = re.compile(r"[（(]([^（）()\n]{4,240})[）)]")
_ZH_PAREN_ITEM_RE = re.compile(
    rf"^\s*(?:见|参见|如)?([\u4e00-\u9fff]{{2,4}}(?:等|(?:和|与|、)[\u4e00-\u9fff]{{2,4}})?)\s*[,，]\s*({_YEARS_PAT})\s*$"
)
_ZH_NARR_MULTI_RE = re.compile(
    rf"([\u4e00-\u9fff]{{2,4}}(?:等|(?:和|与)[\u4e00-\u9fff]{{2,4}}))\s*[（(]\s*({_YEARS_PAT})\s*[）)]"
)
_ZH_NARR_SINGLE_RE = re.compile(
    rf"(?:^|[\s，。；：、！？（(「『“”据按如由被将把对向从在为是及和与])([\u4e00-\u9fff]{{2,3}})\s*[（(]\s*({_YEARS_PAT})\s*[）)]"
)
_ZH_NON_AUTHOR_TERMS = {
    "本区", "我国", "中国", "新疆", "全国", "全球", "世界", "该区", "研究区", "本矿", "矿区",
    "方案", "该方案", "样品", "样本", "试验", "实验", "方法", "该方法", "模型", "该模型",
    "结果", "数据", "标准", "规范", "指南", "报告", "文献", "研究", "系统", "地区", "项目",
    "工程", "阶段", "时期", "过程", "现象", "条件", "范围", "区间", "分析", "对比", "统计",
    "调查", "监测", "评估", "规划", "年度", "年代", "世纪", "因素", "指标", "参数", "矿物",
    "岩心", "剖面", "钻孔", "层位", "盆地", "凹陷", "沉积", "储层", "矿床", "流体", "孔隙",
}
_ZH_NON_AUTHOR_PREFIX = tuple("本该此其某各诸第")
_ZH_NON_AUTHOR_SUFFIX = tuple("年月日期区省市县国矿组层带段型法率量度值版表图式节章")
_NUM_CITE_BRACKET_RE = re.compile(r"(?<!\\)\[\s*(\d+(?:\s*[-–,，]\s*\d+)*)\s*\](?!\()")
_MD_REF_DEF_LINE_RE = re.compile(r"^\s*\[\d+\]:")
_UNIT_TOKEN_PATTERN = (
    r"(?:%|‰|°[CF]?|℃|vol%|area%|wt%|mol%|at%|ppm|ppb|ppt|mD|"
    r"[µμumkMGTnp]?(?:Hz|Pa|e?V|[AWJ]|mol|eq|bar|atm|rpm|bp|kb|Mb|Gb)|"
    r"[µμumnc]?m(?:/[A-Za-z0-9µμ°%^-]+)*|"
    r"[µμumk]?g(?:/[A-Za-z0-9µμ°%^-]+)*|"
    r"[µμumk]?L(?:/[A-Za-z0-9µμ°%^-]+)*|"
    r"ms|µs|μs|ns|min|hrs?)"
    r"(?:(?:\s*[·•]\s*|\s*/\s*)[A-Za-z0-9µμ°%^-]+|\^-?\d+)*"
)
_NUMBER_UNIT_RE = re.compile(
    rf"(?<![A-Za-z0-9_])(\d+(?:,\d{{3}})*(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*({_UNIT_TOKEN_PATTERN})(?![A-Za-z0-9_])"
)
_DIR_UP_RE = re.compile(
    r"\b(?:increase[sd]?|increasing|higher|rise[sn]?|rising|elevate[sd]?)\b|(?:升高|增加|上升|提高|增强)"
)
_DIR_DOWN_RE = re.compile(
    r"\b(?:decrease[sd]?|decreasing|lower|drop(?:s|ped|ping)?|decline[sd]?|declining|reduce[sd]?|reducing)\b|(?:降低|减少|下降|减弱)"
)
_SCOPE_BROAD_RE = re.compile(
    r"\b(?:all|every|always|throughout|entire(?:ly)?|whole|global(?:ly)?|universal(?:ly)?)\b|"
    r"(?:全部|所有|全区|整体|普遍|始终)",
    re.IGNORECASE,
)
_SCOPE_NARROW_RE = re.compile(
    r"\b(?:selected|subset|partial(?:ly)?|local(?:ly)?|limited|only|merely|solely|few|several|"
    r"two|three|four|five|six|seven|eight|nine|ten)\b|"
    r"(?:仅|局部|部分|少数|特定|个别|有限)",
    re.IGNORECASE,
)


def _body_without_references(text: str, is_tex: bool = False) -> str:
    """Return manuscript text excluding the References / 参考文献 bibliography block."""
    if is_tex:
        text = re.sub(r"(?s)\\begin\{thebibliography\}.*?\\end\{thebibliography\}", " ", text)
    lines = text.splitlines()
    ref_idx, _ = split_sections(lines)
    if ref_idx < len(lines):
        ref_end = len(lines)
        for idx in range(ref_idx + 1, len(lines)):
            if lines[idx].strip().startswith("## "):
                ref_end = idx
                break
        return "\n".join(lines[:ref_idx] + lines[ref_end:])
    return text


def _expand_year_list(years_str: str) -> list[str]:
    """Expand '2023a, b, 2024' into ['2023a', '2023b', '2024']."""
    out: list[str] = []
    last_year = ""
    for raw in re.split(r"[,，]", years_str):
        tok = raw.strip()
        if not tok:
            continue
        if re.fullmatch(r"(?:18|19|20)\d{2}[a-z]?", tok):
            last_year = tok[:4]
            out.append(tok)
        elif re.fullmatch(r"[a-z]", tok) and last_year:
            out.append(f"{last_year}{tok}")
    return out


def _is_plausible_zh_author(name: str, *, allow_suffix_et: bool = True) -> bool:
    base = name[:-1] if (allow_suffix_et and name.endswith("等")) else name
    parts = re.split(r"[和与、]", base)
    for part in parts:
        if not (2 <= len(part) <= 4):
            return False
        if part in _ZH_NON_AUTHOR_TERMS:
            return False
        if part.startswith(_ZH_NON_AUTHOR_PREFIX) or part.endswith(_ZH_NON_AUTHOR_SUFFIX):
            return False
    return True


def _expand_numeric_bracket(inner: str) -> list[int] | None:
    """Parse '1, 3-5' into [1, 3, 4, 5] if all entries are plausible reference numbers (1..500)."""
    nums: list[int] = []
    for raw in re.split(r"[,，]", inner):
        tok = raw.strip()
        if not tok:
            continue
        m_rng = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", tok)
        if m_rng:
            lo, hi = int(m_rng.group(1)), int(m_rng.group(2))
            if not (1 <= lo <= hi <= 500 and hi - lo <= 50):
                return None
            nums.extend(range(lo, hi + 1))
        elif tok.isdigit():
            val = int(tok)
            if not (1 <= val <= 500):
                return None
            nums.append(val)
        else:
            return None
    return nums or None


def _strip_zh_citations(text: str) -> str:
    """Blank out recognized Chinese author-year citations so their years do not leak into Numbers."""
    def _clean_paren(match: re.Match[str]) -> str:
        items = re.split(r"([;；])", match.group(1))
        changed = False
        rebuilt: list[str] = []
        for part in items:
            if part in {";", "；"}:
                rebuilt.append(part)
                continue
            m = _ZH_PAREN_ITEM_RE.match(part)
            if m and _is_plausible_zh_author(m.group(1)):
                rebuilt.append(" ")
                changed = True
            else:
                rebuilt.append(part)
        return "(" + "".join(rebuilt) + ")" if changed else match.group(0)

    def _clean_multi(match: re.Match[str]) -> str:
        return " " if _is_plausible_zh_author(match.group(1)) else match.group(0)

    def _clean_single(match: re.Match[str]) -> str:
        if _is_plausible_zh_author(match.group(1), allow_suffix_et=False):
            return match.group(0)[: match.start(1) - match.start(0)] + " "
        return match.group(0)

    cleaned = _ZH_PAREN_BLOCK_RE.sub(_clean_paren, text)
    cleaned = _ZH_NARR_MULTI_RE.sub(_clean_multi, cleaned)
    cleaned = _ZH_NARR_SINGLE_RE.sub(_clean_single, cleaned)
    return cleaned


def _compound_surnames(text: str) -> set[str]:
    """Use explicit bibliography names to avoid guessing from capitalized prose."""
    lines = text.splitlines()
    ref_idx, _ = split_sections(lines)
    names = set()
    for line in lines[ref_idx + 1:]:
        if line.startswith("## "):
            break
        match = re.match(r"^\s*(?:[-*]\s+|\d+\.\s+)?([^\W\d_][\w’'-]*(?:\s+[\w’'-]+){1,4}),\s*[A-Z]\.", line)
        if match:
            names.add(match.group(1))
    return names


def _extract_citations_and_seq(
    text: str,
    *,
    include_numeric: bool = True,
    is_tex: bool = False,
    compound_names: set[str] | None = None,
) -> tuple[Counter[str], list[str]]:
    counts: Counter[str] = Counter()
    events: list[tuple[int, str]] = []
    body = _body_without_references(text, is_tex=is_tex)
    masked_body = mask_code_and_math(body, is_tex=is_tex)

    for m in LATEX_CITE_KEYS_RE.finditer(body):
        for key in m.group(1).split(","):
            k = key.strip()
            if k:
                tok = f"\\cite{{{k}}}"
                counts[tok] += 1
                events.append((m.start(), tok))

    names = sorted(compound_names or (), key=len, reverse=True)
    for m in AUTHOR_YEAR_CITE_RE.finditer(masked_body):
        author = re.sub(r"\s*&\s*", " and ", m.group(1).strip())
        if author.lower() in NON_AUTHOR_CAPS:
            continue
        if names:
            last = author.split()[0]
            end = m.start(1) + len(last)
            for name in names:
                start = end - len(name)
                if (name.endswith(" " + last) and start >= 0 and masked_body[start:end] == name
                        and (start == 0 or not masked_body[start - 1].isalnum())):
                    author = name + author[len(last):]
                    break
        for y in _expand_year_list(m.group(2)):
            tok = f"{author}, {y}"
            counts[tok] += 1
            events.append((m.start(), tok))

    # Chinese parenthetical author-year: （张三等，2023；李四、王五，2021a, b）
    paren_spans: list[tuple[int, int]] = []
    for m_blk in _ZH_PAREN_BLOCK_RE.finditer(masked_body):
        items = re.split(r"[;；]", m_blk.group(1))
        matched_any = False
        for it in items:
            m_it = _ZH_PAREN_ITEM_RE.match(it)
            if not m_it or not _is_plausible_zh_author(m_it.group(1)):
                continue
            matched_any = True
            zh_author = re.sub(r"[与、]", "和", m_it.group(1).strip())
            for y in _expand_year_list(m_it.group(2)):
                tok = f"{zh_author}, {y}"
                counts[tok] += 1
                events.append((m_blk.start(), tok))
        if matched_any:
            paren_spans.append((m_blk.start(), m_blk.end()))

    def _in_spans(pos: int, spans: list[tuple[int, int]]) -> bool:
        return any(s <= pos < e for s, e in spans)

    multi_spans: list[tuple[int, int]] = []
    for m in _ZH_NARR_MULTI_RE.finditer(masked_body):
        if _in_spans(m.start(), paren_spans) or not _is_plausible_zh_author(m.group(1)):
            continue
        zh_author = re.sub(r"[与、]", "和", m.group(1).strip())
        for y in _expand_year_list(m.group(2)):
            tok = f"{zh_author}, {y}"
            counts[tok] += 1
            events.append((m.start(), tok))
        multi_spans.append((m.start(), m.end()))

    for m in _ZH_NARR_SINGLE_RE.finditer(masked_body):
        pos = m.start(1)
        if _in_spans(pos, paren_spans) or _in_spans(pos, multi_spans):
            continue
        if not _is_plausible_zh_author(m.group(1), allow_suffix_et=False):
            continue
        zh_author = m.group(1).strip()
        for y in _expand_year_list(m.group(2)):
            tok = f"{zh_author}, {y}"
            counts[tok] += 1
            events.append((pos, tok))

    if include_numeric:
        offset = 0
        for line in masked_body.splitlines(keepends=True):
            if not _MD_REF_DEF_LINE_RE.match(line):
                for m in _NUM_CITE_BRACKET_RE.finditer(line):
                    expanded = _expand_numeric_bracket(m.group(1))
                    if expanded:
                        for n in expanded:
                            tok = f"[{n}]"
                            counts[tok] += 1
                            events.append((offset + m.start(), tok))
            offset += len(line)

    events.sort(key=lambda item: item[0])
    return counts, [tok for _, tok in events]


def _extract_citations(
    text: str,
    *,
    include_numeric: bool = True,
    is_tex: bool = False,
    compound_names: set[str] | None = None,
) -> Counter[str]:
    counts, _ = _extract_citations_and_seq(text, include_numeric=include_numeric, is_tex=is_tex,
                                          compound_names=compound_names)
    return counts


def _extract_display_refs_and_seq(text: str) -> tuple[Counter[str], list[str]]:
    counts: Counter[str] = Counter()
    seq: list[str] = []
    for m in DISPLAY_REF_RE.finditer(text):
        norm = re.sub(r"\s+", " ", m.group(0)).strip().lower()
        norm = norm.replace("figure", "fig").replace("equation", "eq")
        norm = norm.replace(".", "").replace("(", "").replace(")", "").replace("（", "").replace("）", "")
        counts[norm] += 1
        seq.append(norm)
    return counts, seq


def _extract_display_refs(text: str) -> Counter[str]:
    counts, _ = _extract_display_refs_and_seq(text)
    return counts


def _strip_author_year_nums(match: re.Match[str]) -> str:
    if match.group(1).strip().lower() in NON_AUTHOR_CAPS:
        return match.group(0)
    return " "


def _strip_numeric_cites_for_numbers(body_text: str, is_tex: bool = False) -> str:
    """Blank out numeric bracket citations outside code/math so math/code brackets like $A[1]$ stay intact."""
    masked_cm = mask_code_and_math(body_text, is_tex=is_tex)
    chars = list(body_text)
    offset = 0
    for line in masked_cm.splitlines(keepends=True):
        if not _MD_REF_DEF_LINE_RE.match(line):
            for m in _NUM_CITE_BRACKET_RE.finditer(line):
                if _expand_numeric_bracket(m.group(1)):
                    for pos in range(offset + m.start(), min(offset + m.end(), len(chars))):
                        if chars[pos] not in "\r\n":
                            chars[pos] = " "
        offset += len(line)
    return "".join(chars)


def _norm_unit(raw_unit: str) -> str:
    u = re.sub(r"\s+", "", raw_unit).replace("μ", "µ").replace("℃", "°C")
    return u


def _extract_numbers_and_units(text: str, is_tex: bool = False) -> tuple[Counter[str], list[str], Counter[str]]:
    body_text = _body_without_references(text, is_tex=is_tex)
    cleaned = _strip_numeric_cites_for_numbers(body_text, is_tex=is_tex)
    cleaned = URL_TOKEN.sub(" ", cleaned)
    cleaned = _DOI_TOKEN_RE.sub(" ", cleaned)
    cleaned = LATEX_CITE_KEYS_RE.sub(" ", cleaned)
    cleaned = PAREN_CITE_RE.sub(" ", cleaned)
    cleaned = AUTHOR_YEAR_CITE_RE.sub(_strip_author_year_nums, cleaned)
    cleaned = _strip_zh_citations(cleaned)
    cleaned = DISPLAY_REF_RE.sub(" ", cleaned)
    cleaned = _SAMPLE_ID_RE.sub(" ", cleaned)
    cleaned = _DIM_TAG_RE.sub(" ", cleaned)
    counts: Counter[str] = Counter()
    seq: list[str] = []
    for m in NUMBER_RE.finditer(cleaned):
        tok = m.group(0).replace(",", "")
        counts[tok] += 1
        seq.append(tok)
    unit_counts: Counter[str] = Counter()
    for m in _NUMBER_UNIT_RE.finditer(cleaned):
        unit_counts[_norm_unit(m.group(2))] += 1
    return counts, seq, unit_counts


def _extract_numbers(text: str, is_tex: bool = False) -> Counter[str]:
    counts, _, _ = _extract_numbers_and_units(text, is_tex=is_tex)
    return counts


def _negation_clause_signatures(prose: str) -> list[set[str]]:
    """Capture content-token contexts for each clause carrying a negation marker."""
    clauses = [c.strip() for c in re.split(r"[.!?;。！？；,，\n]+", prose) if c.strip()]
    sigs: list[set[str]] = []
    for clause in clauses:
        if not NEGATION_RE.search(clause):
            continue
        stripped = NEGATION_RE.sub(" ", clause)
        en_toks = set(re.findall(r"[A-Za-z0-9]{2,}", stripped.lower()))
        zh_runs = re.findall(r"[\u4e00-\u9fff]+", stripped)
        zh_toks: set[str] = set()
        for run in zh_runs:
            if len(run) <= 2:
                zh_toks.add(run)
            else:
                zh_toks.update(run[i : i + 2] for i in range(len(run) - 1))
        sigs.append(en_toks | zh_toks)
    return sigs


def _negation_attachment_changed(before_prose: str, after_prose: str) -> bool:
    b_sigs = _negation_clause_signatures(before_prose)
    a_sigs = _negation_clause_signatures(after_prose)
    if not b_sigs or len(b_sigs) != len(a_sigs):
        return False
    # Each original negated clause should retain strong overlap with a matching revised negated clause.
    used: set[int] = set()
    for bs in b_sigs:
        if not bs:
            continue
        best_idx = -1
        best_jaccard = -1.0
        for idx, asig in enumerate(a_sigs):
            if idx in used or not asig:
                continue
            jaccard = len(bs & asig) / max(1, len(bs | asig))
            if jaccard > best_jaccard:
                best_jaccard = jaccard
                best_idx = idx
        if best_idx == -1 or best_jaccard < 0.6:
            return True
        used.add(best_idx)
    return False


def _changed_clauses(before_prose: str, after_prose: str, limit: int = 6) -> list[dict[str, str]]:
    """Pair changed clauses/sentences for manual verification."""
    split_pat = re.compile(
        r"(?<!\bFig)(?<!\bFigs)(?<!\bEq)(?<!\bEqs)(?<!\bRef)(?<!\bRefs)(?<!\bTab)(?<!\bNo)(?<!\bVol)(?<!\bDr)(?<!\bet al)"
        r"(?<=[.!?;。！？；])\s+|\n+"
    )
    b_parts = [p.strip() for p in split_pat.split(before_prose) if p.strip()]
    a_parts = [p.strip() for p in split_pat.split(after_prose) if p.strip()]
    if not b_parts or not a_parts:
        return []
    sm = difflib.SequenceMatcher(None, b_parts, a_parts)
    changes: list[dict[str, str]] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        before_span = " ".join(b_parts[i1:i2]).strip()
        after_span = " ".join(a_parts[j1:j2]).strip()
        if before_span == after_span:
            continue
        changes.append({"before": before_span[:240], "after": after_span[:240]})
        if len(changes) >= limit:
            break
    return changes


def _counter_diff(before: Counter[str], after: Counter[str]) -> tuple[dict[str, int], dict[str, int]]:
    missing = {k: before[k] - after[k] for k in sorted(before) if before[k] > after[k]}
    added = {k: after[k] - before[k] for k in sorted(after) if after[k] > before[k]}
    return missing, added


def _compare_section_citations(
    query: str, before: str, after: str, before_is_tex: bool, after_is_tex: bool,
    compound_names: set[str],
) -> dict:
    """Compare distinct citation labels in one section, independently of the full-text gate."""
    def body(text: str, is_tex: bool) -> str:
        return _body_without_references(mask_code_and_math(text, is_tex=is_tex), is_tex=is_tex)

    old = body(before, before_is_tex)
    new = body(after, after_is_tex)
    old_section, old_titles = _extract_section_text(old, query, is_tex=before_is_tex)
    new_section, new_titles = _extract_section_text(new, query, is_tex=after_is_tex)
    result = {"query": query, "before_headings": old_titles, "after_headings": new_titles}
    if len(old_titles) != 1 or len(new_titles) != 1:
        return {**result, "status": "unavailable"}

    old_labels = set(_extract_citations(old_section, is_tex=before_is_tex, compound_names=compound_names))
    new_labels = set(_extract_citations(new_section, is_tex=after_is_tex, compound_names=compound_names))
    removed = old_labels - new_labels
    in_text = set(_extract_citations(new, is_tex=after_is_tex, compound_names=compound_names)) if removed else set()
    return {
        **result,
        "status": "compared",
        "before_distinct": len(old_labels),
        "after_distinct": len(new_labels),
        "removed_here_still_elsewhere": sorted(removed & in_text),
        "removed_from_text": sorted(removed - in_text),
        "added_here": sorted(new_labels - old_labels),
    }


def run_compare(
    before_text: str,
    after_text: str,
    before_is_tex: bool = False,
    after_is_tex: bool = False,
    *,
    citation_section: str | None = None,
) -> dict:
    b_prose, _ = _mask_for_style(before_text, is_tex=before_is_tex)
    a_prose, _ = _mask_for_style(after_text, is_tex=after_is_tex)

    b_nums, b_num_seq, b_units = _extract_numbers_and_units(before_text, is_tex=before_is_tex)
    a_nums, a_num_seq, a_units = _extract_numbers_and_units(after_text, is_tex=after_is_tex)
    num_missing, num_added = _counter_diff(b_nums, a_nums)

    # Share both lists so removing a bibliography entry cannot rename an unchanged citation.
    compound_names = _compound_surnames(before_text) | _compound_surnames(after_text)
    b_cites, b_cite_seq = _extract_citations_and_seq(before_text, is_tex=before_is_tex, compound_names=compound_names)
    a_cites, a_cite_seq = _extract_citations_and_seq(after_text, is_tex=after_is_tex, compound_names=compound_names)
    cite_missing, cite_added = _counter_diff(b_cites, a_cites)

    b_refs, b_ref_seq = _extract_display_refs_and_seq(before_text)
    a_refs, a_ref_seq = _extract_display_refs_and_seq(after_text)
    ref_missing, ref_added = _counter_diff(b_refs, a_refs)

    unit_missing_all, unit_added_all = _counter_diff(b_units, a_units)
    # A unit replaced by another unit (disappearing completely or newly introduced) is a hard discrepancy;
    # a partial count reduction when the same unit remains (e.g. "12 mg and 24 mg" -> "12 and 24 mg") is advisory.
    unit_missing = {u: cnt for u, cnt in unit_missing_all.items() if a_units[u] == 0}
    unit_added = {u: cnt for u, cnt in unit_added_all.items() if b_units[u] == 0}

    hard_pass = not any([num_missing, num_added, unit_missing, unit_added, cite_missing, cite_added, ref_missing, ref_added])

    def _count_delta(regex: re.Pattern[str]) -> dict[str, int]:
        b_cnt = len(regex.findall(b_prose))
        a_cnt = len(regex.findall(a_prose))
        return {"before": b_cnt, "after": a_cnt, "delta": a_cnt - b_cnt}

    neg_delta = _count_delta(NEGATION_RE)
    dir_delta = _count_delta(DIRECTION_RE)
    dir_up_delta = _count_delta(_DIR_UP_RE)
    dir_down_delta = _count_delta(_DIR_DOWN_RE)
    scope_broad_delta = _count_delta(_SCOPE_BROAD_RE)
    scope_narrow_delta = _count_delta(_SCOPE_NARROW_RE)
    hedge_delta = _count_delta(HEDGE_RE)
    assertive_delta = _count_delta(ASSERTIVE_RE)

    advisory_flags: list[str] = []
    if not unit_missing and not unit_added and (unit_missing_all or unit_added_all):
        advisory_flags.append(
            f"Attached unit count shifted (missing={unit_missing_all or {}}, added={unit_added_all or {}}); verify unit sharing."
        )
    if not num_missing and not num_added and b_num_seq != a_num_seq:
        advisory_flags.append(
            f"Number order/pairing changed ({' -> '.join(b_num_seq[:6])} vs {' -> '.join(a_num_seq[:6])}); verify subject attachment."
        )
    if not cite_missing and not cite_added and b_cite_seq != a_cite_seq:
        advisory_flags.append(
            f"Citation order changed ({' ; '.join(b_cite_seq[:5])} vs {' ; '.join(a_cite_seq[:5])}); verify claim attribution."
        )
    if not ref_missing and not ref_added and b_ref_seq != a_ref_seq:
        advisory_flags.append(
            f"Display-reference order changed ({', '.join(b_ref_seq[:6])} vs {', '.join(a_ref_seq[:6])}); verify figure/table pairing."
        )
    if neg_delta["delta"] != 0:
        advisory_flags.append(
            f"Negation count changed ({neg_delta['before']} -> {neg_delta['after']}); verify polarity."
        )
    elif _negation_attachment_changed(b_prose, a_prose):
        advisory_flags.append(
            "Negation attachment changed while total negation count stayed constant; verify polarity per subject."
        )
    if dir_delta["delta"] != 0 or dir_up_delta["delta"] != 0 or dir_down_delta["delta"] != 0:
        advisory_flags.append(
            f"Direction polarity shifted (up {dir_up_delta['before']}->{dir_up_delta['after']}, "
            f"down {dir_down_delta['before']}->{dir_down_delta['after']}); verify trend direction."
        )
    if scope_broad_delta["delta"] != 0 or scope_narrow_delta["delta"] != 0:
        advisory_flags.append(
            f"Scope/quantifier markers changed (broad {scope_broad_delta['before']}->{scope_broad_delta['after']}, "
            f"narrow {scope_narrow_delta['before']}->{scope_narrow_delta['after']}); verify scope boundaries."
        )
    if assertive_delta["delta"] > 0 and hedge_delta["delta"] < 0:
        advisory_flags.append(
            f"Possible claim-strength upgrade: hedges {hedge_delta['before']}->{hedge_delta['after']}, "
            f"assertive verbs {assertive_delta['before']}->{assertive_delta['after']}."
        )
    elif assertive_delta["delta"] != 0 or hedge_delta["delta"] != 0:
        advisory_flags.append(
            f"Modality balance shifted (hedges {hedge_delta['before']}->{hedge_delta['after']}, "
            f"assertive {assertive_delta['before']}->{assertive_delta['after']}); confirm intended strength."
        )

    b_tokens = re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]", b_prose.lower())
    a_tokens = re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]", a_prose.lower())
    similarity = difflib.SequenceMatcher(None, b_tokens, a_tokens).ratio() if (b_tokens or a_tokens) else 1.0

    b_prof = compute_prose_profile(b_prose, is_tex=before_is_tex)
    a_prof = compute_prose_profile(a_prose, is_tex=after_is_tex)
    b_conn = Counter(b_prof["markers"]["connectors"])
    a_conn = Counter(a_prof["markers"]["connectors"])
    conn_removed, conn_added = _counter_diff(b_conn, a_conn)

    b_tier = Counter(b_prof["markers"]["tier1"]) + Counter(b_prof["markers"]["tier2"])
    a_tier = Counter(a_prof["markers"]["tier1"]) + Counter(a_prof["markers"]["tier2"])
    tier_removed, tier_added = _counter_diff(b_tier, a_tier)

    b_sent_mean = b_prof["sentence_length"]["mean"]
    a_sent_mean = a_prof["sentence_length"]["mean"]
    b_parens = b_prof["counts"]["parens"]
    a_parens = a_prof["counts"]["parens"]
    b_dashes = b_prof["counts"]["dashes"]
    a_dashes = a_prof["counts"]["dashes"]

    candidate_rules: list[str] = []
    if b_dashes >= 2 and a_dashes == 0:
        candidate_rules.append("The revision removed all em/double dashes. Confirm scope before adopting `no_em_dash: true`.")
    elif b_dashes - a_dashes >= 2:
        candidate_rules.append(f"The revision cut dashes ({b_dashes} -> {a_dashes}).")
    if b_parens - a_parens >= 2:
        candidate_rules.append(f"The revision reduced substantive parentheticals ({b_parens} -> {a_parens}).")
    if conn_removed:
        removed_list = ", ".join(f"{k} (-{v})" for k, v in conn_removed.items())
        candidate_rules.append(f"The revision pruned stock connectors: {removed_list}.")
    if tier_removed:
        removed_t = ", ".join(f"{k} (-{v})" for k, v in tier_removed.items())
        candidate_rules.append(f"The revision removed marked terms: {removed_t}.")
    if assertive_delta["delta"] < 0 and hedge_delta["delta"] >= 0:
        candidate_rules.append("The revision softened assertive verbs.")
    if b_prof["sentences"] >= 3 and a_prof["sentences"] >= 3 and b_sent_mean > 0:
        rel_shift = (a_sent_mean - b_sent_mean) / b_sent_mean
        if abs(rel_shift) >= 0.20:
            direction = "shorter" if rel_shift < 0 else "longer"
            candidate_rules.append(f"The revision shifted toward {direction} sentences (mean {b_sent_mean:.1f} -> {a_sent_mean:.1f}).")

    style_deltas = {
        "sentence_mean": {"before": b_sent_mean, "after": a_sent_mean, "delta": round(a_sent_mean - b_sent_mean, 2)},
        "parens": {"before": b_parens, "after": a_parens, "delta": a_parens - b_parens},
        "dashes": {"before": b_dashes, "after": a_dashes, "delta": a_dashes - b_dashes},
        "connectors": {"removed": conn_removed, "added": conn_added},
        "style_markers": {"removed": tier_removed, "added": tier_added},
        "candidate_rules": candidate_rules,
    }

    changed_clauses = (
        _changed_clauses(
            _body_without_references(before_text, is_tex=before_is_tex),
            _body_without_references(after_text, is_tex=after_is_tex),
        )
        if (not hard_pass or advisory_flags)
        else []
    )

    report = {
        "mode": "compare",
        "hard_gate_passed": hard_pass,
        "edit_ratio": round(1.0 - similarity, 3),
        "hard_checks": {
            "numbers": {"missing": num_missing, "added": num_added},
            "units": {"missing": unit_missing, "added": unit_added},
            "citations": {"missing": cite_missing, "added": cite_added},
            "display_refs": {"missing": ref_missing, "added": ref_added},
        },
        "advisory_checks": {
            "negation": neg_delta,
            "direction": dir_delta,
            "direction_polarity": {"up": dir_up_delta, "down": dir_down_delta},
            "scope": {"broad": scope_broad_delta, "narrow": scope_narrow_delta},
            "hedges": hedge_delta,
            "assertive": assertive_delta,
            "flags": advisory_flags,
            "changed_clauses": changed_clauses,
        },
        "style_deltas": style_deltas,
    }
    if citation_section is not None:
        report["advisory_checks"]["citation_section"] = _compare_section_citations(
            citation_section, before_text, after_text, before_is_tex, after_is_tex, compound_names
        )
    return report


def format_compare_markdown(report: dict, before_name: str, after_name: str) -> str:
    status = "PASS" if report["hard_gate_passed"] else "FAIL (review hard discrepancies)"
    lines = [
        f"Fidelity Gate Compare: {before_name} -> {after_name}",
        f"Hard Gate: {status} | Token Edit Ratio: {report['edit_ratio'] * 100:.1f}%",
        "",
    ]
    hc = report["hard_checks"]
    for label, key in [("Numbers", "numbers"), ("Units", "units"), ("Citations", "citations"), ("Display Refs", "display_refs")]:
        missing = hc.get(key, {}).get("missing")
        added = hc.get(key, {}).get("added")
        if missing or added:
            lines.append(f"- [HARD] {label}: missing={missing or '{}'}, added={added or '{}'}")
    if report["hard_gate_passed"]:
        lines.append("- [HARD] Extracted number, unit, citation, and display-reference counts match (verify pairing and clause attachment below).")

    section = report["advisory_checks"].get("citation_section")
    if section:
        lines.append("")
        lines.append(f"Section citation labels ({section['query']}): "
                     f"{section['before_headings']} -> {section['after_headings']}")
        if section["status"] == "unavailable":
            lines.append("- [ADVISORY] Comparison unavailable. Check for one matching heading in each draft.")
        else:
            lines.append(f"- Distinct labels: {section['before_distinct']} -> {section['after_distinct']}")
            for key, title in (
                ("removed_here_still_elsewhere", "Lost here, still cited elsewhere"),
                ("removed_from_text", "Lost here and absent from revised text"),
                ("added_here", "New here"),
            ):
                labels = section[key]
                if labels:
                    lines.append(f"- {title} ({len(labels)}): " + "; ".join(labels))
            lines.append("- [ADVISORY] Verify heading scope, source identity, renumbering and claim support manually.")

    flags = report["advisory_checks"]["flags"]
    if flags:
        lines.append("")
        lines.append("Advisory Checks (verify semantic intent):")
        for f in flags:
            lines.append(f"- [ADVISORY] {f}")
    changed = report["advisory_checks"].get("changed_clauses") or []
    if changed:
        lines.append("")
        lines.append("Changed Clauses for Manual Confirmation:")
        for item in changed:
            lines.append(f"- BEFORE: {item['before']}")
            lines.append(f"  AFTER:  {item['after']}")

    candidate_rules = report.get("style_deltas", {}).get("candidate_rules", [])
    if candidate_rules:
        lines.append("")
        lines.append("Style & Preference Deltas (revision observations; future use requires author confirmation):")
        for rule in candidate_rules:
            lines.append(f"- [LEARN] {rule}")
    return "\n".join(lines)
