"""Deterministic mechanical hygiene checkers for manuscripts."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

from .carriers import _read_carrier
from .patterns import (
    AUTHOR_YEAR_CITE_RE,
    DISPLAY_ID,
    INLINE_BOLD_RE,
    LATEX_CITE_KEYS_RE,
    LOCAL_PATH,
    MANUFACTURER_HINT,
    NUMBER_UNIT_RE,
    PAREN_ZH,
    PLACEHOLDER_PATTERNS,
    RUNIN_BOLD_LABEL_RE,
    STD_EN_EXACT,
    STD_ZH_EXACT,
    TABLE_NOTE_RE,
    US_UK_PAIRS,
    YEARS,
    ZH_NARR_CITE_RE,
    Finding,
    add_line_finding,
    is_citation_paren_content,
    is_plausible_zh_author,
)
from .text_utils import (
    _declaration_line_indices,
    _is_header_or_meta_line,
    mask_code_and_math,
    split_sections,
)


def is_standard_en_paren(
    content: str, line: str, allowed_parens: set[str] | None = None
) -> bool:
    c = content.strip()
    if not c:
        return True
    if allowed_parens and c in allowed_parens:
        return True
    if is_citation_paren_content(c) or re.fullmatch(YEARS, c):
        return True
    if re.match(
        r"^(?:Figs?\.|Figures?|Tables?|Extended\s+Data\s+(?:Figs?\.?|Figures?|Tables?)|Supplementary\s+(?:Tables?|Figs?\.?|Figures?|Texts?|Notes?|Methods?|Data|Datasets?|Files?|Schemes?)|Texts?\s+S\d|Data\s+S\d|Schemes?\s+S\d|Eqs?\.|Equations?|Sections?|Appendix)(?=\s|~|$)",
        c,
    ):
        return True
    if re.fullmatch(r"[a-i](?:[–\-][a-i]|,\s*[a-i])*|[1-9]", c):
        return True
    if re.fullmatch(r"[A-Z][A-Za-z0-9\-]{1,11}", c) and sum(ch.isupper() for ch in c) >= 2:
        return True
    if c in STD_EN_EXACT:
        return True
    if re.fullmatch(r"[A-Z]\.\s*[A-Z][a-z]+", c) and "Corresponding author" in line:
        return True
    if MANUFACTURER_HINT.search(c):
        return True
    if line.lstrip().startswith(">") or "*L*" in c or ("_{" in c and "/" in c):
        return True
    return False


def is_standard_zh_paren(
    content: str, line: str, allowed_parens: set[str] | None = None
) -> bool:
    c = content.strip()
    if not c:
        return True
    if allowed_parens and c in allowed_parens:
        return True
    if is_citation_paren_content(c) or re.fullmatch(YEARS, c):
        return True
    if re.match(r"^(?:图|表|附表|附图|附录|式|第)\s*[A-Za-z0-9]", c):
        return True
    if re.fullmatch(r"[a-i](?:[–\-][a-i]|、\s*[a-i]|,\s*[a-i])*|[1-9]", c):
        return True
    if re.fullmatch(r"[A-Z][A-Za-z0-9\-]{1,11}", c) and sum(ch.isupper() for ch in c) >= 2:
        return True
    if c in STD_ZH_EXACT:
        return True
    if _is_header_or_meta_line(line) and re.fullmatch(r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+", c):
        return True
    return False


# Flag measurements even in a mixed callout such as "Table 1, n = 24".
# Bare integers can be equation or reference numbers. Leave ambiguous
# identifiers and mathematical notation for the manuscript reader.
_REPORTED_DATA = re.compile(
    r"\d\s*(?:(?:area|vol|wt|mol|at)\.?\s*)?\\?[%％‰]"
    r"|(?<![A-Za-z])(?:[nprtzfb]|r(?:²|\^?\{?2\}?)|ρ|β|χ²|or|hr|rr|ci|sd|se|mean|median|样本量|均值|标准差)"
    r"\s*(?:[=:：<>≤≥≈＝]\s*=?|为)\s*[-+−]?(?:\d|\.\d)"
    r"|\d\s*(?:倍|例|名|件|个样本|毫米|厘米|微米|千克|毫克|小时|分钟|秒|天|次)"
    r"|\d\s+(?:samples?|subjects?|patients?|participants?|replicates?|days?|hours?|seconds?|fold)\b"
    r"|^(?:约|约为|≈|~|[<>≤≥])?\s*[-+−]?(?:\d*\.\d+|\d+\s*(?:±|–|至)\s*\d+(?:\.\d+)?)"
    r"(?=\s*(?:$|[,，;；±–]))",
    re.I,
)


# An attached panel ID such as "2g" can look like a mass. Mask just
# the locator so that the rest of a mixed callout is still checked.
_PANEL_REF = re.compile(
    rf"(?:图|表|式|\b(?:fig(?:ure)?s?|tables?|eqs?)\.?)\s*{DISPLAY_ID}"
    r"(?:\s*(?:[、,，–-]|\band\b)\s*S?\d+[a-z](?![a-z]))*",
    re.I,
)


def _reports_data(content: str) -> bool:
    if not re.search(r"\d", content) or re.fullmatch(YEARS, content):
        return False
    if is_citation_paren_content(content):
        return False
    return bool(_REPORTED_DATA.search(content) or NUMBER_UNIT_RE.search(_PANEL_REF.sub(" ", content)))


def is_standard_paren(
    content: str, line: str, cjk_doc: bool, allowed_parens: set[str] | None = None
) -> bool:
    if allowed_parens and content.strip() in allowed_parens:
        return True
    if _reports_data(content):
        return False
    if cjk_doc:
        return is_standard_zh_paren(content, line, allowed_parens)
    return is_standard_en_paren(content, line, allowed_parens)


def check_parentheses(
    path: Path,
    lines: list[str],
    ref_idx: int,
    cap_idx: int,
    cjk_doc: bool,
    strict_parens: bool,
    allowed_parens: set[str] | None,
    findings: list[Finding],
) -> int:
    total_parens = 0
    end_body = min(ref_idx, cap_idx)
    decl_indices = _declaration_line_indices(lines)
    # Accept either width of parentheses in mixed-language manuscripts.
    paren_re = PAREN_ZH

    for i in range(end_body):
        if i in decl_indices:
            continue
        line = lines[i]
        stripped = line.strip()
        if (
            not stripped
            or stripped.startswith(("#", "|", ">", "```", "^{", "\\"))
            or _is_header_or_meta_line(line)
        ):
            continue

        matches = [m for m in paren_re.finditer(line) if m.group(1).strip()]
        total_parens += len(matches)

        non_std_spans: list[tuple[int, str]] = []
        for m in matches:
            c = m.group(1).strip()
            if is_standard_paren(c, line, cjk_doc, allowed_parens):
                continue
            if strict_parens:
                add_line_finding(
                    findings, path, i + 1, "strict-parens",
                    f"non-standard parenthetical: {m.group(0)}", m.start() + 1, "error",
                )
            elif _reports_data(c):
                add_line_finding(
                    findings, path, i + 1, "parenthetical-data",
                    f"integrate necessary values into prose or cite the display for a simple trend: {m.group(0)[:90]}",
                    m.start() + 1, "error",
                )
            else:
                non_std_spans.append((m.start(), c))
                word_count = len(c.split())
                has_semi = (";" in c) or ("；" in c)
                cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", c))
                if (has_semi and (word_count >= 6 or cjk_chars >= 12)) or word_count >= 12 or cjk_chars >= 22:
                    add_line_finding(
                        findings, path, i + 1, "paren-overload",
                        f"long/multi-clause parenthetical: {m.group(0)[:70]}", m.start() + 1, "error",
                    )

        if not strict_parens and len(non_std_spans) >= 3:
            masked = paren_re.sub(lambda m: " " * len(m.group(0)), line)
            boundaries = [0] + [bm.end() for bm in re.finditer(r"(?:[.!?]+(?:\s+|$)|[。！？]+)", masked)] + [len(line)]
            for b0, b1 in zip(boundaries, boundaries[1:]):
                in_sent = [c for pos, c in non_std_spans if b0 <= pos < b1]
                if len(in_sent) >= 3:
                    add_line_finding(
                        findings, path, i + 1, "paren-overload",
                        f"{len(in_sent)} non-standard parentheticals in one sentence: {in_sent[:3]}",
                        1, "error",
                    )
    return total_parens


def check_decorative_bold(
    path: Path,
    lines: list[str],
    body_end: int,
    findings: list[Finding],
) -> None:
    """Warn on report-style run-in bold-colon labels and inline decorative bold in body prose."""
    decl_indices = _declaration_line_indices(lines)
    for i in range(body_end):
        if i in decl_indices:
            continue
        line = lines[i]
        stripped = line.strip()
        if (
            not stripped
            or stripped.startswith(("#", "|", ">", "```", "- ", "* ", "\\"))
            or re.match(r"^\d+[.)]\s+", stripped)
            or _is_header_or_meta_line(line)
            or stripped.startswith(("**Fig", "**Table", "**Eq", "**Supplementary"))
        ):
            continue
        # Allow standalone whole-line bold subheadings
        if re.fullmatch(r"\*\*[^*\n]+\*\*", stripped):
            continue
        m_runin = RUNIN_BOLD_LABEL_RE.match(stripped)
        if m_runin:
            add_line_finding(
                findings,
                path,
                i + 1,
                "report-style-label",
                f"run-in bold-colon label in narrative prose: '**{m_runin.group(1)}**'",
                1,
                "warn",
            )
            continue
        for m in INLINE_BOLD_RE.finditer(stripped):
            add_line_finding(
                findings,
                path,
                i + 1,
                "decorative-bold",
                f"decorative bold in narrative prose: {m.group(0)}",
                m.start() + 1,
                "warn",
            )


def check_tables(path: Path, lines: list[str], findings: list[Finding]) -> None:
    in_table = False
    expected_cols = 0
    for i, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|") and stripped.count("|") >= 2:
            cols = len(stripped.split("|")[1:-1])
            if not in_table:
                in_table = True
                expected_cols = cols
            elif cols != expected_cols:
                add_line_finding(
                    findings, path, i, "table-columns",
                    f"expected {expected_cols} columns, found {cols}", 1, "error",
                )
        else:
            in_table = False
            expected_cols = 0


def expand_panel_letters(spec: str) -> set[str]:
    letters: set[str] = set()
    for part in re.split(r"(?:[,，、\s]+|\band\b)+", spec.lower()):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"([a-z])[–—\-]([a-z])", part)
        if m:
            for code in range(ord(m.group(1)), ord(m.group(2)) + 1):
                letters.add(chr(code))
        elif re.fullmatch(r"[a-z]", part):
            letters.add(part)
    return letters


def check_docx_metadata(path: Path, findings: list[Finding], *, double_blind: bool = False) -> None:
    """Flag generator metadata and packaging hygiene issues in DOCX files (delegates to submission_hygiene)."""
    from .submission_hygiene import check_docx_carrier_hygiene

    check_docx_carrier_hygiene(path, findings, double_blind=double_blind)


_FIG_TITLE = re.compile(
    r"^(?P<bold>\*{1,2})?(?:Fig\.|Figure|图)\s*(?P<num>\d+)"
    r"(?:\*{1,2})?(?P<punct>[.:：])?(?:\*{1,2})?(?=\s|$|(?<=[：:])|(?<=\.)[^\d])"
)
_PANEL_KEY = re.compile(
    r"[（(]([a-z](?:[–—-][a-z])?)[）)]|(?:^|[;；。:：])\s*([a-z])\s*[–—-]", re.I
)


def _panel_keys(text: str) -> set[str]:
    return {key for m in _PANEL_KEY.finditer(text)
            for key in expand_panel_letters(m.group(1) or m.group(2))}


def _figure_captions(lines: list[str], cap_idx: int) -> tuple[dict[int, tuple[int, set[str]]], set[int]]:
    """Group bilingual titles and adjacent keys. Keep all source line numbers intact."""
    titles: dict[int, int] = {}
    strong: set[int] = set()
    keys: dict[int, set[str]] = {}
    content = [i for i, line in enumerate(lines) if line.strip()]
    for i in content:
        s = lines[i].strip()
        m = _FIG_TITLE.match(s)
        if m:
            tail = s[m.end():].strip()
            explicit = i >= cap_idx or m["punct"] or m["bold"]
            if not explicit and re.match(
                r"(?:显示|表明|给出|展示|所示|中|可见|为|说明|和|与|的|"
                r"(?:is|was|shows?|illustrates?|presents?|depicts?|and|in|summarizes?)\b)", tail, re.I
            ):
                continue
            titles[i] = int(m["num"])
            keys[i] = _panel_keys(tail)
            if explicit or keys[i]:
                strong.add(i)
        elif _PANEL_KEY.match(s):
            keys[i] = _panel_keys(s)

    # An unpunctuated line such as "Figure 1 shows ..." is not by itself
    # evidence of a caption. Require title markup, panel keys or a paired title.
    notes: dict[int, set[int]] = defaultdict(set)
    placements: set[str] = set()
    between: list[tuple[int, int, list[int]]] = []
    j = 0
    while j < len(content):
        i = content[j]
        if i in titles:
            if j and titles.get(content[j - 1]) == titles[i]:
                strong.update((i, content[j - 1]))
            j += 1
            continue
        if i not in keys:
            j += 1
            continue
        start = j
        j += 1
        while j < len(content) and content[j] in keys and content[j] not in titles:
            if "a" in keys[content[j]]:
                break
            j += 1
        neighbors = [content[k] for k in (start - 1, j)
                     if 0 <= k < len(content) and content[k] in titles]
        if len(neighbors) == 2:
            between.append((*neighbors, content[start:j]))
        elif neighbors:
            k = neighbors[0]
            placements.add("before" if i < k else "after")
            strong.add(k)
            notes[titles[k]].update(content[start:j])

    # DOCX extraction can drop the intervening picture. Use placement only
    # when unambiguous examples elsewhere in this document agree.
    for left, right, rows in between:
        if titles[left] == titles[right]:
            k = left
        elif placements == {"before"}:
            k = right
        elif placements == {"after"}:
            k = left
        else:
            continue
        strong.add(k)
        notes[titles[k]].update(rows)

    captions: dict[int, tuple[int, set[str]]] = {}
    used: set[int] = set()
    for i in sorted(strong):
        num = titles[i]
        _, panels = captions.setdefault(num, (i + 1, set()))
        panels.update(keys[i])
        used.add(i + 1)
    for num, rows in notes.items():
        if num in captions:
            for i in rows:
                captions[num][1].update(keys[i])
                used.add(i + 1)
    return captions, used


def _tex_figure_lines(lines: list[str]) -> list[str]:
    """Normalize simple numbered floats and explicit labels, without compiling TeX."""
    text = "\n".join(lines)
    if re.search(r"\\(?:setcounter|addtocounter|counterwithin)\{figure\}|\\(?:thefigure|ContinuedFloat)\b", text):
        return lines
    out = lines.copy()
    labels: dict[str, int] = {}
    number = 0
    for env in re.finditer(r"\\begin\{(figure\*?)\}(.*?)\\end\{\1\}", text, re.S):
        block = env[2]
        caps = list(re.finditer(r"\\caption\s*(?:\[[^\]]*\])?\s*\{", block))
        if not caps:
            continue
        if len(caps) != 1 or re.search(r"\\(?:subfloat|subcaption|begin\{subfigure\})", block):
            return lines
        number += 1
        start = text.count("\n", 0, env.start(2) + caps[0].start())
        end = text.count("\n", 0, env.end())
        if (text[text.rfind("\n", 0, env.start()) + 1:env.start()].strip()
                or text[env.end():].split("\n", 1)[0].strip()):
            return lines
        for label in re.findall(r"\\label\{([^{}]+)\}", block[caps[0].end():]):
            labels[label] = number
        out[start] = f"Fig. {number}: " + " ".join(out[start:end + 1])
        out[start + 1:end + 1] = [""] * (end - start)
    ref = re.compile(r"(?:(?:Fig\.|Figure|图)[~\s]*\\ref|\\(?:autoref|cref))\{([^{}]+)\}")
    return [ref.sub(lambda m: f"Fig. {labels[m[1]]}" if m[1] in labels else m[0], s) for s in out]


def check_displays(
    path: Path,
    lines: list[str],
    ref_idx: int,
    cap_idx: int,
    cjk_doc: bool,
    findings: list[Finding],
    *,
    has_external_supplements: bool = False,
) -> None:
    body_end = min(ref_idx, cap_idx)
    body_lines = lines[:body_end]

    fig_lines = _tex_figure_lines(lines) if path.suffix.lower() == ".tex" else lines
    caption_figs, fig_caption_lines = _figure_captions(fig_lines, cap_idx)

    fig_first_order: list[tuple[int, int]] = []
    seen_figs: set[int] = set()
    whole_cited_figs: set[int] = set()
    cited_panels: dict[int, list[tuple[str, int]]] = defaultdict(list)

    spec = r"[a-z](?:(?:[–—-]|[,，、]\s*|\s+and\s+)[a-z](?![a-z]))*"
    fig_re = re.compile(
        r"(?:(?<!附)图|\b(?:(?:Supplementary|Extended\s+Data)\s+)?(?:Figs?\.|Figures?))\s*(\d+)"
        rf"(?:-?({spec})(?![a-z])|\s*[（(]({spec})[）)])?(?:[–-](\d+))?", re.I
    )
    cont_fig_panel_re = re.compile(r"^\s*(?:[,，、]|\band\b)\s*(\d+)([a-z])(?![a-z])", re.I)

    for ln_idx, line in enumerate(fig_lines[:body_end], start=1):
        stripped = line.strip()
        if stripped.startswith(("#", "|")) or ln_idx in fig_caption_lines:
            continue
        line = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)
        for m in fig_re.finditer(line):
            if m.group(0).lower().startswith(("supplementary", "extended")):
                continue
            start_num = int(m.group(1))
            panel_spec = m.group(2) or m.group(3)
            end_num = int(m.group(4)) if m.group(4) else start_num
            for num in range(start_num, end_num + 1):
                if num not in seen_figs:
                    seen_figs.add(num)
                    fig_first_order.append((num, ln_idx))
            if panel_spec and start_num == end_num:
                for p in expand_panel_letters(panel_spec):
                    cited_panels[start_num].append((p, ln_idx))
                # Handle continuations like 'Fig. 7a, 7b, and 7c'
                pos = m.end()
                while True:
                    cm = cont_fig_panel_re.match(line[pos:])
                    if not cm:
                        break
                    c_num = int(cm.group(1))
                    if c_num not in seen_figs:
                        seen_figs.add(c_num)
                        fig_first_order.append((c_num, ln_idx))
                    cited_panels[c_num].append((cm.group(2).lower(), ln_idx))
                    pos += cm.end()
            else:
                for num in range(start_num, end_num + 1):
                    whole_cited_figs.add(num)

    max_so_far = 0
    for num, ln_idx in fig_first_order:
        if num > max_so_far + 1:
            add_line_finding(
                findings, path, ln_idx, "display-order",
                f"Figure {num} cited before Figure {max_so_far + 1}", 1, "error",
            )
        if num > max_so_far:
            max_so_far = num

    if caption_figs:
        for num in sorted(seen_figs - set(caption_figs)):
            ln = next(l for n, l in fig_first_order if n == num)
            add_line_finding(
                findings, path, ln, "display-ref",
                f"Figure {num} cited in body but missing caption", 1, "error",
            )
        for num in sorted(set(caption_figs) - seen_figs):
            ln, _ = caption_figs[num]
            add_line_finding(
                findings, path, ln, "display-ref",
                f"Figure {num} has caption but is never cited in body", 1, "error",
            )
        for num, panel_refs in cited_panels.items():
            if num in caption_figs and not caption_figs[num][1]:
                add_line_finding(
                    findings, path, caption_figs[num][0], "display-panel-unverified",
                    f"Figure {num} has panel citations but no reliable panel definitions were parsed",
                    1, "warn",
                )
            if num in caption_figs and caption_figs[num][1]:
                defined_panels = caption_figs[num][1]
                for panel, ln in panel_refs:
                    if panel not in defined_panels:
                        add_line_finding(
                            findings, path, ln, "display-panel",
                            f"Figure {num}{panel} cited but caption defines panels {sorted(defined_panels)}",
                            1, "error",
                        )
        for num, (cap_ln, defined_panels) in sorted(caption_figs.items()):
            if not defined_panels:
                continue
            refs_for_num = cited_panels.get(num, ())
            if not refs_for_num:
                continue
            if num in whole_cited_figs and len(refs_for_num) < 2:
                continue
            cited_for_num = {p for p, _ in refs_for_num}
            missing_panels = sorted(defined_panels - cited_for_num)
            if missing_panels:
                add_line_finding(
                    findings, path, cap_ln, "display-panel-uncited",
                    f"Figure {num} panel(s) {', '.join(missing_panels)} defined in caption but not cited in body",
                    1, "warn",
                )

    # Main-text Table 1/2/3 (表1/2/3) order and caption pairing
    table_cap_re = re.compile(
        r"^(?:#{1,6}\s+)?(?:\*{1,2})?(?:Table|表)\s*(\d+)(?:\*{1,2})?[.:：](?:\*{1,2})?(?:\s|$)"
        r"|^(?:#{1,6}\s+|\*{2})(?:Table|表)\s*(\d+)(?:\*{2})?(?:\s|$)"
    )
    caption_tables: dict[int, int] = {}
    table_cap_lines: set[int] = set()
    for idx, line in enumerate(lines):
        m_tc = table_cap_re.match(line.strip())
        if m_tc:
            tnum = int(m_tc.group(1) or m_tc.group(2))
            caption_tables.setdefault(tnum, idx + 1)
            table_cap_lines.add(idx + 1)

    table_first_order: list[tuple[int, int]] = []
    seen_tables: set[int] = set()
    if cjk_doc:
        table_re = re.compile(r"(?<!附)表\s*(\d+)(?:[–\-](\d+))?(?![A-Za-z0-9])")
    else:
        table_re = re.compile(r"\b(?:(?:Supplementary|Extended\s+Data)\s+)?Tables?\s*(\d+)(?:[–\-](\d+))?\b")

    for ln_idx, line in enumerate(body_lines, start=1):
        stripped = line.strip()
        if ln_idx in table_cap_lines or stripped.startswith(("#", "|")):
            continue
        for m in table_re.finditer(line):
            if not cjk_doc and m.group(0).lower().startswith(("supplementary", "extended")):
                continue
            start_num = int(m.group(1))
            end_num = int(m.group(2)) if m.group(2) else start_num
            if end_num < start_num or (end_num - start_num) > 30:
                end_num = start_num
            for num in range(start_num, end_num + 1):
                if num not in seen_tables:
                    seen_tables.add(num)
                    table_first_order.append((num, ln_idx))

    max_tbl = 0
    for num, ln_idx in table_first_order:
        if num > max_tbl + 1:
            add_line_finding(
                findings, path, ln_idx, "display-order",
                f"Table {num} cited before Table {max_tbl + 1}", 1, "error",
            )
        if num > max_tbl:
            max_tbl = num

    if caption_tables:
        for num in sorted(seen_tables - set(caption_tables)):
            ln = next(l for n, l in table_first_order if n == num)
            add_line_finding(
                findings, path, ln, "display-ref",
                f"Table {num} cited in body but missing caption", 1, "error",
            )
        for num in sorted(set(caption_tables) - seen_tables):
            ln = caption_tables[num]
            add_line_finding(
                findings, path, ln, "display-ref",
                f"Table {num} has caption but is never cited in body", 1, "error",
            )

    # Equation numbering order, bidirectional coverage, and Eq. (1) vs Eq. 1 style mix
    eq_def_re = re.compile(
        r"^\s*(?:>\s*)?(?:\*{1,2})?(?:Eq\.|Equation|式)\s*\((\d+)\)(?:\*{1,2})?\s*[:：]?"
    )
    eq_tag_re = re.compile(r"\\tag\{\s*(\d+)\s*\}")
    defined_eqs: dict[int, int] = {}
    eq_def_lines: set[int] = set()
    for ln_idx, line in enumerate(lines[:ref_idx], start=1):
        m_ed = eq_def_re.match(line)
        if m_ed:
            defined_eqs.setdefault(int(m_ed.group(1)), ln_idx)
            eq_def_lines.add(ln_idx)
            continue
        m_tag = eq_tag_re.search(line)
        if m_tag:
            defined_eqs.setdefault(int(m_tag.group(1)), ln_idx)
            eq_def_lines.add(ln_idx)

    eq_ref_re = (
        re.compile(r"(?:公式|式)\s*[（(]?(\d+)[）)]?")
        if cjk_doc
        else re.compile(r"\b(?:Eqs?\.|Equations?)\s*\(?(\d+)\)?(?:[–\-]\(?(\d+)\)?)?")
    )
    eq_first_order: list[tuple[int, int]] = []
    seen_eqs: set[int] = set()
    for ln_idx, line in enumerate(body_lines, start=1):
        if ln_idx in eq_def_lines or line.strip().startswith(("#", "|")):
            continue
        for m_eq in eq_ref_re.finditer(line):
            start_n = int(m_eq.group(1))
            end_n = int(m_eq.group(2)) if (not cjk_doc and m_eq.group(2)) else start_n
            if end_n < start_n or (end_n - start_n) > 30:
                end_n = start_n
            for n in range(start_n, end_n + 1):
                if n not in seen_eqs:
                    seen_eqs.add(n)
                    eq_first_order.append((n, ln_idx))

    max_eq = 0
    for num, ln_idx in eq_first_order:
        if num > max_eq + 1:
            add_line_finding(
                findings, path, ln_idx, "display-order",
                f"Equation {num} cited before Equation {max_eq + 1}", 1, "error",
            )
        if num > max_eq:
            max_eq = num

    if defined_eqs:
        for num in sorted(seen_eqs - set(defined_eqs)):
            ln = next(l for n, l in eq_first_order if n == num)
            add_line_finding(
                findings, path, ln, "display-ref",
                f"Equation ({num}) cited in body but not defined", 1, "error",
            )
        for num in sorted(set(defined_eqs) - seen_eqs):
            add_line_finding(
                findings, path, defined_eqs[num], "display-ref",
                f"Equation ({num}) defined but never cited in body", 1, "warn",
            )

    if not cjk_doc:
        eq_paren_cnt = 0
        eq_bare_cnt = 0
        first_eq_bare_ln = 0
        for ln_idx, line in enumerate(lines, start=1):
            if ln_idx > ref_idx and ln_idx < cap_idx:
                continue
            eq_paren_cnt += len(re.findall(r"\bEqs?\.\s*\(\s*\d+", line))
            bare_hits = list(re.finditer(r"\bEqs?\.\s*\d+\b", line))
            if bare_hits:
                eq_bare_cnt += len(bare_hits)
                if not first_eq_bare_ln:
                    first_eq_bare_ln = ln_idx
        if eq_paren_cnt > 0 and eq_bare_cnt > 0:
            add_line_finding(
                findings, path, first_eq_bare_ln or 1, "display-style-mix",
                f"mixed equation callout styles: 'Eq. (N)' ({eq_paren_cnt}) vs 'Eq. N' ({eq_bare_cnt})",
                1, "warn",
            )

    check_supplementary_displays(
        path,
        lines,
        ref_idx,
        cap_idx,
        findings,
        has_external_supplements=has_external_supplements,
    )


_SUPP_CAT_LABELS = {
    "supp_fig": "Supplementary Fig.",
    "supp_table": "Supplementary Table",
    "ed_fig": "Extended Data Fig.",
    "ed_table": "Extended Data Table",
    "supp_text": "Supplementary Text/Note",
    "supp_data": "Supplementary Data",
    "supp_scheme": "Supplementary Scheme",
    "appendix": "Appendix",
    "app_fig": "Appendix Fig.",
    "app_table": "Appendix Table",
}

_SUBPANEL_OPT = r"(?:[a-z]|\([a-z](?:[–\-][a-z])?\))?"
_SUPP_NUM_LIST = rf"\d+{_SUBPANEL_OPT}(?:\s*(?:[–\-]|,\s*|\band\s+)\s*\d+{_SUBPANEL_OPT})*"
_SUPP_S_OPT_LIST = rf"S?\d+{_SUBPANEL_OPT}(?:\s*(?:[–\-]|,\s*|\band\s+)\s*S?\d+{_SUBPANEL_OPT})*"
_SUPP_S_REQ_LIST = rf"S\d+{_SUBPANEL_OPT}(?:\s*(?:[–\-]|,\s*|\band\s+)\s*S?\d+{_SUBPANEL_OPT})*"
_ZH_BARE_NUM_GUARD = r"(?!\s*(?:[\d.年月日个组例次种项倍层条行列位份件张类块篇段处套名%℃]|(?:mm|cm|km|m|mg|kg|g|µm|μm|nm|ppm|ppb|wt|vol|area)\b))"
_ZH_FIG_CONT = rf"(?:[–\-至]\s*[Ss]?\d+(?:[a-z](?![A-Za-z]))?|[、,]\s*[Ss]?\d+(?:[a-z](?![A-Za-z]))?|[与和及]\s*(?:[Ss]\d+(?:[a-z](?![A-Za-z]))?|\d+(?:[a-z](?![A-Za-z]))?{_ZH_BARE_NUM_GUARD}))"
_ZH_TAB_CONT = rf"(?:[–\-至]\s*[Ss]?\d+|[、,]\s*[Ss]?\d+|[与和及]\s*(?:[Ss]\d+|\d+{_ZH_BARE_NUM_GUARD}))"

_SUPP_BODY_REF_RE = re.compile(
    rf"(?P<ed_fig>\bExtended\s+Data\s+(?:Figs?\.?|Figures?)\s*)(?P<ed_fig_id>{_SUPP_NUM_LIST})"
    rf"|(?P<ed_table>\bExtended\s+Data\s+Tables?\s*)(?P<ed_table_id>{_SUPP_NUM_LIST})"
    rf"|(?P<s_fig_pre>\bSupplementary\s+(?:Figs?\.?|Figures?)\s*)(?P<s_fig_id>{_SUPP_S_OPT_LIST})"
    rf"|(?P<s_tab_pre>\bSupplementary\s+Tables?\s*)(?P<s_tab_id>{_SUPP_S_OPT_LIST})"
    rf"|(?P<s_txt_pre>\bSupplementary\s+(?:Texts?|Notes?|Methods?)\s*)(?P<s_txt_id>{_SUPP_S_OPT_LIST})"
    rf"|(?P<s_dat_pre>\bSupplementary\s+(?:Data|Datasets?|Files?)\s*)(?P<s_dat_id>{_SUPP_S_OPT_LIST})"
    rf"|(?P<s_sch_pre>\bSupplementary\s+Schemes?\s*)(?P<s_sch_id>{_SUPP_S_OPT_LIST})"
    rf"|(?P<fig_s_pre>\b(?:Figs?\.?|Figures?)\s*)(?P<fig_s_id>{_SUPP_S_REQ_LIST})"
    rf"|(?P<fig_s_lo_pre>\bfigs?\.?\s*)(?P<fig_s_lo_id>{_SUPP_S_REQ_LIST})"
    rf"|(?P<tab_s_pre>\bTables?\s*)(?P<tab_s_id>{_SUPP_S_REQ_LIST})"
    rf"|(?P<tab_s_lo_pre>\btables?\s*)(?P<tab_s_lo_id>{_SUPP_S_REQ_LIST})"
    rf"|(?P<txt_s_pre>\b(?:Texts?|Notes?|Methods?)\s*)(?P<txt_s_id>{_SUPP_S_REQ_LIST})"
    rf"|(?P<dat_s_pre>\b(?:Data|data|Datasets?)\s*)(?P<dat_s_id>{_SUPP_S_REQ_LIST})"
    rf"|(?P<sch_s_pre>\bSchemes?\s*)(?P<sch_s_id>{_SUPP_S_REQ_LIST})"
    r"|(?P<app_fig_pre>\b(?:Figs?\.?|Figures?)\s+)(?P<app_fig_id>[A-RT-Z]\.?\d+)\b"
    r"|(?P<app_tab_pre>\bTables?\s+)(?P<app_tab_id>[A-RT-Z]\.?\d+)\b"
    r"|(?P<app_en_pre>\bAppendix\s+)(?P<app_en_id>[A-Z](?![A-Za-z0-9])|\d+(?![A-Za-z]))"
    rf"|(?P<zh_fig_pre>附图\s*)(?P<zh_fig_id>[Ss]?\d+(?:[a-z](?![A-Za-z]))?(?:\s*{_ZH_FIG_CONT})*)"
    rf"|(?P<zh_tab_pre>附表\s*)(?P<zh_tab_id>[Ss]?\d+(?:\s*{_ZH_TAB_CONT})*)"
    r"|(?P<zh_app_pre>附录\s*)(?P<zh_app_id>[A-Z](?![A-Za-z0-9])|\d+)"
)

_SUPP_CAPTION_LINE_RE = re.compile(
    r"^\s*(?:\*{1,2}|_{1,2})?"
    r"(?:Supplementary\s+|Extended\s+Data\s+)?"
    r"(?:Figs?\.?|Figures?|Tables?|Schemes?|Datasets?|Data|Files?|Texts?|Notes?|Methods?|Appendix|附图|附表|附录)"
    r"\s*_?\s*(?:[Ss]?\d+[a-z]?|[A-Z](?:\.?\d+)?)"
    r"(?:\*{1,2}|_{1,2})?\s*(?:[.:：|—–\-]|$)"
)

_SUPP_DEF_ITEM_RE = re.compile(
    r"(?P<ed_fig>\bExtended\s+Data\s+(?:Figs?\.?|Figures?)\s*_?\s*(?P<ed_fig_id>\d+))"
    r"|(?P<ed_table>\bExtended\s+Data\s+Tables?\s*_?\s*(?P<ed_table_id>\d+))"
    r"|(?P<s_fig>\bSupplementary\s+(?:Figs?\.?|Figures?)\s*_?\s*(?P<s_fig_id>[Ss]?\d+))"
    r"|(?P<s_tab>\bSupplementary\s+Tables?\s*_?\s*(?P<s_tab_id>[Ss]?\d+))"
    r"|(?P<s_txt>\bSupplementary\s+(?:Texts?|Notes?|Methods?)\s*_?\s*(?P<s_txt_id>[Ss]?\d+))"
    r"|(?P<s_dat>\bSupplementary\s+(?:Data|Datasets?|Files?)\s*_?\s*(?P<s_dat_id>[Ss]?\d+))"
    r"|(?P<s_sch>\bSupplementary\s+Schemes?\s*_?\s*(?P<s_sch_id>[Ss]?\d+))"
    r"|(?P<fig_s>\b(?:Figs?\.?|Figures?)\s*_?\s*(?P<fig_s_id>S\d+))"
    r"|(?P<tab_s>\bTables?\s*_?\s*(?P<tab_s_id>S\d+))"
    r"|(?P<txt_s>\b(?:Texts?|Notes?|Methods?)\s*_?\s*(?P<txt_s_id>S\d+))"
    r"|(?P<dat_s>\b(?:Data|Datasets?|Files?)\s*_?\s*(?P<dat_s_id>S\d+))"
    r"|(?P<sch_s>\bSchemes?\s*_?\s*(?P<sch_s_id>S\d+))"
    r"|(?P<app_fig>\b(?:Figs?\.?|Figures?)\s*_?\s*(?P<app_fig_id>[A-RT-Z]\.?\d+))"
    r"|(?P<app_tab>\bTables?\s*_?\s*(?P<app_tab_id>[A-RT-Z]\.?\d+))"
    r"|(?P<app_en>\bAppendix\s*_?\s*(?P<app_en_id>[A-Z](?![A-Za-z0-9])|\d+(?![A-Za-z])))"
    r"|(?P<zh_fig>附图\s*_?\s*(?P<zh_fig_id>[Ss]?\d+))"
    r"|(?P<zh_tab>附表\s*_?\s*(?P<zh_tab_id>[Ss]?\d+))"
    r"|(?P<zh_app>附录\s*_?\s*(?P<zh_app_id>[A-Z](?![A-Za-z0-9])|\d+))",
    re.IGNORECASE,
)


def _expand_numeric_supp_ids(raw: str) -> list[int]:
    """Expand 'S1–S3', 'S1a and S2b', 'S1 与 S2', or '1, 2' into integer item numbers."""
    nums: list[int] = []
    sub_opt = r"(?:[a-z]|\([a-z](?:[–\-][a-z])?\))?"
    for part in re.split(r"\s*(?:,|、|\band\b|[与和及])\s*", raw.strip()):
        tok = part.strip()
        if not tok:
            continue
        m_rng = re.fullmatch(rf"[Ss]?(\d+){sub_opt}\s*(?:[–\-]|至)\s*[Ss]?(\d+){sub_opt}", tok)
        if m_rng:
            lo, hi = int(m_rng.group(1)), int(m_rng.group(2))
            if 1 <= lo <= hi and (hi - lo) <= 30:
                nums.extend(range(lo, hi + 1))
            else:
                nums.append(lo)
            continue
        m_one = re.fullmatch(rf"[Ss]?(\d+){sub_opt}", tok)
        if m_one:
            nums.append(int(m_one.group(1)))
    return nums


def _format_supp_key(cat: str, item_id: str) -> str:
    label = _SUPP_CAT_LABELS.get(cat, cat)
    if cat in {"supp_fig", "supp_table", "supp_text", "supp_data", "supp_scheme"}:
        return f"{label} S{item_id}"
    return f"{label} {item_id}"


def extract_supplementary_refs(
    lines: list[str], body_end: int
) -> tuple[dict[str, list[tuple[str, int]]], dict[str, Counter[str]]]:
    """Extract ordered supplementary/appendix callouts and prefix-style counts from body lines."""
    refs_by_cat: dict[str, list[tuple[str, int]]] = defaultdict(list)
    seen_per_cat: dict[str, set[str]] = defaultdict(set)
    styles_by_cat: dict[str, Counter[str]] = defaultdict(Counter)

    def _record_num(cat: str, raw_ids: str, ln: int, style_family: str | None = None) -> None:
        if style_family:
            styles_by_cat[cat][style_family] += 1
        for num in _expand_numeric_supp_ids(raw_ids):
            key = str(num)
            if key not in seen_per_cat[cat]:
                seen_per_cat[cat].add(key)
                refs_by_cat[cat].append((key, ln))

    def _record_id(cat: str, item_id: str, ln: int) -> None:
        norm = item_id.upper().replace(".", "")
        if norm not in seen_per_cat[cat]:
            seen_per_cat[cat].add(norm)
            refs_by_cat[cat].append((norm, ln))

    for ln_idx, line in enumerate(lines[:body_end], start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "|")) or _SUPP_CAPTION_LINE_RE.match(stripped):
            continue
        for m in _SUPP_BODY_REF_RE.finditer(line):
            if m.group("ed_fig_id"):
                _record_num("ed_fig", m.group("ed_fig_id"), ln_idx)
            elif m.group("ed_table_id"):
                _record_num("ed_table", m.group("ed_table_id"), ln_idx)
            elif m.group("s_fig_id"):
                raw = m.group("s_fig_id")
                fam = "Supplementary Fig./Figure SN" if raw.startswith(("S", "s")) else "Supplementary Fig./Figure N"
                _record_num("supp_fig", raw, ln_idx, fam)
            elif m.group("s_tab_id"):
                raw = m.group("s_tab_id")
                fam = "Supplementary Table SN" if raw.startswith(("S", "s")) else "Supplementary Table N"
                _record_num("supp_table", raw, ln_idx, fam)
            elif m.group("s_txt_id"):
                _record_num("supp_text", m.group("s_txt_id"), ln_idx)
            elif m.group("s_dat_id"):
                _record_num("supp_data", m.group("s_dat_id"), ln_idx)
            elif m.group("s_sch_id"):
                _record_num("supp_scheme", m.group("s_sch_id"), ln_idx)
            elif m.group("fig_s_id"):
                _record_num("supp_fig", m.group("fig_s_id"), ln_idx, "Fig./Figure SN")
            elif m.group("fig_s_lo_id"):
                _record_num("supp_fig", m.group("fig_s_lo_id"), ln_idx, "fig. SN")
            elif m.group("tab_s_id"):
                _record_num("supp_table", m.group("tab_s_id"), ln_idx, "Table SN")
            elif m.group("tab_s_lo_id"):
                _record_num("supp_table", m.group("tab_s_lo_id"), ln_idx, "table SN")
            elif m.group("txt_s_id"):
                _record_num("supp_text", m.group("txt_s_id"), ln_idx)
            elif m.group("dat_s_id"):
                _record_num("supp_data", m.group("dat_s_id"), ln_idx)
            elif m.group("sch_s_id"):
                _record_num("supp_scheme", m.group("sch_s_id"), ln_idx)
            elif m.group("app_fig_id"):
                _record_id("app_fig", m.group("app_fig_id"), ln_idx)
            elif m.group("app_tab_id"):
                _record_id("app_table", m.group("app_tab_id"), ln_idx)
            elif m.group("app_en_id"):
                _record_id("appendix", m.group("app_en_id"), ln_idx)
            elif m.group("zh_fig_id"):
                raw = m.group("zh_fig_id")
                fam = "附图 SN" if raw.startswith(("S", "s")) else "附图 N"
                _record_num("supp_fig", raw, ln_idx, fam)
            elif m.group("zh_tab_id"):
                raw = m.group("zh_tab_id")
                fam = "附表 SN" if raw.startswith(("S", "s")) else "附表 N"
                _record_num("supp_table", raw, ln_idx, fam)
            elif m.group("zh_app_id"):
                _record_id("appendix", m.group("zh_app_id"), ln_idx)

    return refs_by_cat, styles_by_cat


def extract_supplementary_defs(
    lines: list[str], *, start_idx: int = 0
) -> dict[tuple[str, str], int]:
    """Extract defined supplementary/appendix items (headings, captions, sheet names) with 1-based lines."""
    defs: dict[tuple[str, str], int] = {}
    for idx in range(start_idx, len(lines)):
        stripped = lines[idx].strip()
        if not stripped:
            continue
        is_heading = bool(
            re.match(r"^#{1,6}\s+", stripped)
            or re.match(r"^\\(?:sub)*section\*?(?:\[[^\]]*\])?\{", stripped)
            or re.match(r"^\\caption(?:\[[^\]]*\])?\{", stripped)
        )
        candidate = stripped
        if is_heading:
            candidate = re.sub(r"^#{1,6}\s+", "", candidate)
            m_tex = re.match(r"^\\(?:(?:sub)*section\*?|caption)(?:\[[^\]]*\])?\{(.+)\}", candidate)
            if m_tex:
                candidate = m_tex.group(1)
        elif not _SUPP_CAPTION_LINE_RE.match(stripped):
            continue

        m = _SUPP_DEF_ITEM_RE.search(candidate)
        if not m:
            continue
        if not is_heading and m.start() > 4:
            continue

        cat = ""
        raw_id = ""
        for grp, c_name in (
            ("ed_fig_id", "ed_fig"),
            ("ed_table_id", "ed_table"),
            ("s_fig_id", "supp_fig"),
            ("s_tab_id", "supp_table"),
            ("s_txt_id", "supp_text"),
            ("s_dat_id", "supp_data"),
            ("s_sch_id", "supp_scheme"),
            ("fig_s_id", "supp_fig"),
            ("tab_s_id", "supp_table"),
            ("txt_s_id", "supp_text"),
            ("dat_s_id", "supp_data"),
            ("sch_s_id", "supp_scheme"),
            ("app_fig_id", "app_fig"),
            ("app_tab_id", "app_table"),
            ("app_en_id", "appendix"),
            ("zh_fig_id", "supp_fig"),
            ("zh_tab_id", "supp_table"),
            ("zh_app_id", "appendix"),
        ):
            if m.group(grp):
                cat = c_name
                raw_id = m.group(grp)
                break
        if not cat:
            continue
        if cat in {"supp_fig", "supp_table", "ed_fig", "ed_table", "supp_text", "supp_data", "supp_scheme"}:
            norm_id = str(int(re.sub(r"^[Ss]", "", raw_id)))
        else:
            norm_id = raw_id.upper().replace(".", "")
        defs.setdefault((cat, norm_id), idx + 1)
    return defs


def check_supplementary_displays(
    path: Path,
    lines: list[str],
    ref_idx: int,
    cap_idx: int,
    findings: list[Finding],
    *,
    has_external_supplements: bool = False,
) -> None:
    """Check in-body supplementary/appendix callout order, prefix consistency, and inline defs."""
    body_end = min(ref_idx, cap_idx)
    refs_by_cat, styles_by_cat = extract_supplementary_refs(lines, body_end)

    for cat in ("supp_fig", "supp_table", "ed_fig", "ed_table", "supp_text", "supp_data", "supp_scheme"):
        max_so_far = 0
        for id_str, ln_idx in refs_by_cat.get(cat, []):
            num = int(id_str)
            if num > max_so_far + 1:
                add_line_finding(
                    findings, path, ln_idx, "display-order",
                    f"{_format_supp_key(cat, str(num))} cited before {_format_supp_key(cat, str(max_so_far + 1))}",
                    1, "error",
                )
            if num > max_so_far:
                max_so_far = num

    max_app_ord = 0
    for id_str, ln_idx in refs_by_cat.get("appendix", []):
        if len(id_str) == 1 and "A" <= id_str <= "Z":
            pos = ord(id_str) - ord("A") + 1
            if pos > max_app_ord + 1:
                expected_letter = chr(ord("A") + max_app_ord)
                add_line_finding(
                    findings, path, ln_idx, "display-order",
                    f"Appendix {id_str} cited before Appendix {expected_letter}",
                    1, "error",
                )
            if pos > max_app_ord:
                max_app_ord = pos

    for cat in ("supp_fig", "supp_table"):
        fams = styles_by_cat.get(cat)
        if fams and len(fams) >= 2:
            summary = " vs ".join(f"'{k}' ({v})" for k, v in fams.most_common())
            first_ln = refs_by_cat[cat][0][1] if refs_by_cat.get(cat) else 1
            add_line_finding(
                findings, path, first_ln, "display-style-mix",
                f"mixed {_SUPP_CAT_LABELS[cat]} callout styles in body: {summary}",
                1, "warn",
            )

    if not has_external_supplements and body_end < len(lines):
        inline_defs = extract_supplementary_defs(lines, start_idx=body_end)
        if inline_defs:
            cats_with_defs = {cat for cat, _ in inline_defs}
            cited_keys: set[tuple[str, str]] = set()
            for cat, entries in refs_by_cat.items():
                for item_id, ln_idx in entries:
                    cited_keys.add((cat, item_id))
                    if cat in cats_with_defs and (cat, item_id) not in inline_defs:
                        add_line_finding(
                            findings, path, ln_idx, "supp-missing",
                            f"{_format_supp_key(cat, item_id)} cited in body but not defined in supplementary/appendix block",
                            1, "error",
                        )
            for (cat, item_id), def_ln in sorted(inline_defs.items(), key=lambda kv: kv[1]):
                if (cat, item_id) not in cited_keys:
                    add_line_finding(
                        findings, path, def_ln, "supp-orphan",
                        f"{_format_supp_key(cat, item_id)} defined in supplementary/appendix block but never cited in body",
                        1, "warn",
                    )


def check_supplement_files(
    main_paths: list[Path],
    supp_paths: list[Path],
    *,
    fail_on_placeholders: bool = False,
    double_blind: bool = False,
) -> tuple[list[Finding], dict]:
    """Cross-check supplementary/appendix citations in main_paths against definitions in supp_paths."""
    findings: list[Finding] = []
    main_cited: dict[tuple[str, str], tuple[Path, int]] = {}
    all_defs: dict[tuple[str, str], tuple[Path, int]] = {}

    for mpath in main_paths:
        text, err, _ = _read_carrier(mpath)
        if not text and err:
            continue
        is_tex = mpath.suffix.lower() == ".tex"
        cm_lines = mask_code_and_math(text, is_tex=is_tex).splitlines()
        ref_idx, cap_idx = split_sections(cm_lines)
        body_end = min(ref_idx, cap_idx)
        refs_by_cat, _ = extract_supplementary_refs(cm_lines, body_end)
        for cat, entries in refs_by_cat.items():
            for item_id, ln_idx in entries:
                main_cited.setdefault((cat, item_id), (mpath, ln_idx))
        if body_end < len(cm_lines):
            for key, def_ln in extract_supplementary_defs(cm_lines, start_idx=body_end).items():
                all_defs.setdefault(key, (mpath, def_ln))

    scanned_supps: list[str] = []
    for spath in supp_paths:
        text, err, backend = _read_carrier(spath)
        scanned_supps.append(str(spath))
        if err and not text:
            add_line_finding(findings, spath, 1, "read-error", err, 1, "error")
            continue
        if err:
            add_line_finding(findings, spath, 1, "encoding", err, 1, "error")
        if "\ufffd" in text:
            add_line_finding(findings, spath, 1, "encoding", "Unicode replacement character U+FFFD found", 1, "error")
        is_tex = spath.suffix.lower() == ".tex"
        raw_lines = text.splitlines()
        cm_lines = mask_code_and_math(text, is_tex=is_tex).splitlines()
        for ln_idx, raw_line in enumerate(raw_lines, start=1):
            m_path = LOCAL_PATH.search(raw_line)
            if m_path:
                add_line_finding(
                    findings, spath, ln_idx, "local-path",
                    f"local filesystem path in supplementary file: {m_path.group(0)}",
                    m_path.start() + 1, "error",
                )
            for pat in PLACEHOLDER_PATTERNS:
                m_ph = pat.search(raw_line)
                if m_ph:
                    add_line_finding(
                        findings, spath, ln_idx, "placeholder",
                        f"unresolved placeholder in supplementary file: {m_ph.group(0)}",
                        m_ph.start() + 1, "error" if fail_on_placeholders else "warn",
                    )
        if backend == "text" and spath.suffix.lower() in {".md", ".qmd", ".rmd"}:
            check_tables(spath, cm_lines, findings)
        if spath.suffix.lower() == ".docx":
            check_docx_metadata(spath, findings)
        if double_blind:
            check_double_blind(spath, text, cm_lines, findings)
        for key, def_ln in extract_supplementary_defs(cm_lines, start_idx=0).items():
            all_defs.setdefault(key, (spath, def_ln))

    for key, (mpath, ln_idx) in main_cited.items():
        if key not in all_defs:
            cat, item_id = key
            add_line_finding(
                findings, mpath, ln_idx, "supp-missing",
                f"{_format_supp_key(cat, item_id)} cited in manuscript but not defined in supplementary file(s)",
                1, "error",
            )

    supp_set = set(supp_paths)
    for key, (spath, def_ln) in sorted(all_defs.items(), key=lambda kv: (str(kv[1][0]), kv[1][1])):
        if spath in supp_set and key not in main_cited:
            cat, item_id = key
            add_line_finding(
                findings, spath, def_ln, "supp-orphan",
                f"{_format_supp_key(cat, item_id)} defined in supplementary file but never cited in manuscript",
                1, "warn",
            )

    summary = {
        "supplement_files": scanned_supps,
        "cited_count": len(main_cited),
        "defined_count": len(all_defs),
        "errors": sum(1 for f in findings if f.severity == "error"),
        "warnings": sum(1 for f in findings if f.severity == "warn"),
    }
    return findings, summary


def normalize_surname(name: str) -> str:
    cleaned = re.sub(r"^(?:[A-Z]\.\s*)+", "", name.strip())
    return cleaned.lower()


def _check_tex_thebibliography(
    path: Path, lines: list[str], ref_idx: int, findings: list[Finding]
) -> int:
    bibitems: dict[str, int] = {}
    bibitem_re = re.compile(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}")
    for idx in range(ref_idx, len(lines)):
        for m in bibitem_re.finditer(lines[idx]):
            key = m.group(1).strip()
            if key in bibitems:
                add_line_finding(
                    findings, path, idx + 1, "ref-duplicate",
                    f"duplicate \\bibitem key '{key}'", 1, "error",
                )
            elif key:
                bibitems[key] = idx + 1
        if "\\end{thebibliography}" in lines[idx]:
            break

    if not bibitems:
        return 0

    cited_keys: dict[str, int] = {}
    for ln_idx, line in enumerate(lines[:ref_idx], start=1):
        for m in LATEX_CITE_KEYS_RE.finditer(line):
            for raw_k in m.group(1).split(","):
                k = raw_k.strip()
                if k:
                    cited_keys.setdefault(k, ln_idx)

    for k, ln in cited_keys.items():
        if k not in bibitems:
            add_line_finding(
                findings, path, ln, "citation-missing-ref",
                f"\\cite{{{k}}} not found in thebibliography", 1, "error",
            )
    for k, ln in bibitems.items():
        if k not in cited_keys:
            add_line_finding(
                findings, path, ln, "ref-uncited",
                f"\\bibitem{{{k}}} is not cited in body", 1, "error",
            )
    return len(bibitems)


def check_citations_and_refs(
    path: Path,
    lines: list[str],
    ref_idx: int,
    findings: list[Finding],
    is_tex: bool = False,
) -> int:
    if ref_idx >= len(lines):
        return 0

    if is_tex and any("\\bibitem" in ln for ln in lines[ref_idx:]):
        return _check_tex_thebibliography(path, lines, ref_idx, findings)

    ref_end = len(lines)
    for idx in range(ref_idx + 1, len(lines)):
        if lines[idx].startswith("## "):
            ref_end = idx
            break

    ref_keys: dict[tuple[str, str, str], int] = {}
    surname_years: dict[str, list[tuple[str, int]]] = defaultdict(list)
    ref_count = 0

    entry_re = re.compile(
        r"^(?:[-*]\s+|\d+\.\s+)?([^,]+),\s*([A-Z](?:\.[A-Z])*\.|[A-Z]\.(?:\s*[A-Z]\.)*),.*?\b((?:18|19|20)\d{2}[a-z]?)\."
    )

    for idx in range(ref_idx + 1, ref_end):
        stripped = lines[idx].strip()
        if not stripped or stripped.startswith("（"):
            continue
        m = entry_re.match(stripped)
        if not m:
            continue
        ref_count += 1
        surname = normalize_surname(m.group(1))
        initials = re.sub(r"\s+", "", m.group(2)).upper()
        year = m.group(3)
        key = (surname, initials, year)
        if key in ref_keys:
            add_line_finding(
                findings, path, idx + 1, "ref-duplicate",
                f"duplicate reference entry for {m.group(1).strip()}, {initials} ({year})",
                1, "error",
            )
        else:
            ref_keys[key] = idx + 1
            surname_years[surname].append((year, idx + 1))

    if ref_count == 0:
        # Fallback: numbered references ([1] ... or 1. ...) paired with in-text [1], [1,2], [2-4]
        num_refs: dict[int, int] = {}
        num_entry_re = re.compile(r"^\s*(?:\[(\d+)\]|(\d+)\.)\s+\S")
        for idx in range(ref_idx + 1, ref_end):
            m_num = num_entry_re.match(lines[idx].strip())
            if not m_num:
                continue
            rnum = int(m_num.group(1) or m_num.group(2))
            if rnum in num_refs:
                add_line_finding(
                    findings, path, idx + 1, "ref-duplicate",
                    f"duplicate numbered reference entry [{rnum}]", 1, "error",
                )
            else:
                num_refs[rnum] = idx + 1
        if not num_refs:
            return 0
        sorted_ref_nums = sorted(num_refs)
        if sorted_ref_nums[0] == 1:
            for exp_n, act_n in enumerate(sorted_ref_nums, start=1):
                if act_n != exp_n:
                    add_line_finding(
                        findings, path, num_refs[act_n], "ref-number-gap",
                        f"numbered reference list skips [{exp_n}] before [{act_n}]", 1, "error",
                    )
                    break
        cited_nums: dict[int, int] = {}
        cited_order: list[tuple[int, int]] = []
        bracket_re = re.compile(r"(?<!\^)\[\s*(\d+(?:\s*[-–,，]\s*\d+)*)\s*\](?!\()")
        for ln_idx, line in enumerate(lines[:ref_idx], start=1):
            if line.strip().startswith("#"):
                continue
            for mb in bracket_re.finditer(line):
                for part in re.split(r"[,，]", mb.group(1)):
                    part = part.strip()
                    if not part:
                        continue
                    m_rng = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", part)
                    if m_rng:
                        lo, hi = int(m_rng.group(1)), int(m_rng.group(2))
                        if 1 <= lo <= hi and hi - lo <= 50:
                            for n in range(lo, hi + 1):
                                if n not in cited_nums:
                                    cited_nums[n] = ln_idx
                                    cited_order.append((n, ln_idx))
                    elif part.isdigit():
                        n = int(part)
                        if n not in cited_nums:
                            cited_nums[n] = ln_idx
                            cited_order.append((n, ln_idx))
        max_cited = 0
        for n, ln in cited_order:
            if n in num_refs:
                if n > max_cited + 1:
                    add_line_finding(
                        findings, path, ln, "citation-order",
                        f"numeric citation [{n}] appears before [{max_cited + 1}]", 1, "warn",
                    )
                if n > max_cited:
                    max_cited = n
        for n, ln in sorted(cited_nums.items()):
            if n not in num_refs:
                add_line_finding(
                    findings, path, ln, "citation-missing-ref",
                    f"in-text numeric citation [{n}] not found in References", 1, "error",
                )
        for n, ln in sorted(num_refs.items()):
            if n not in cited_nums:
                add_line_finding(
                    findings, path, ln, "ref-uncited",
                    f"numbered reference [{n}] is not cited in body", 1, "error",
                )
        return len(num_refs)

    for surname, ylist in surname_years.items():
        by_base: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for y, ln in ylist:
            if y[-1].isalpha():
                by_base[y[:-1]].append((y[-1], ln))
        for base, letters_lns in by_base.items():
            letters = sorted(set(l for l, _ in letters_lns))
            expected = [chr(ord("a") + k) for k in range(len(letters))]
            if letters != expected:
                add_line_finding(
                    findings, path, letters_lns[0][1], "ref-year-gap",
                    f"{surname} {base} has letter suffixes {letters}, expected {expected}",
                    1, "error",
                )

    cited_keys: dict[tuple[str, str, str], int] = {}
    cite_item_re = re.compile(
        r"((?:[A-Z]\.(?:\s*[A-Z]\.)*\s*)?)([A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\-]+(?:\s+[A-Z][a-z]+)?)"
        r"(?:\s+and\s+[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\-]+|\s+et\s+al\.)?"
        r",?\s*((?:18|19|20)\d{2}[a-z]?(?:\s*,\s*(?:18|19|20)\d{2}[a-z]?)*)"
    )
    skip_words = {
        "table", "fig", "figure", "section", "zone", "january", "february",
        "march", "april", "may", "june", "july", "august", "september",
        "october", "november", "december", "in", "by", "from", "since",
        "and", "or", "for", "with", "at", "on", "to", "of", "the",
    }

    for ln_idx, line in enumerate(lines[:ref_idx], start=1):
        for m in cite_item_re.finditer(line):
            raw_init = re.sub(r"\s+", "", m.group(1)).upper()
            raw_author = m.group(2).strip()
            if raw_author.lower() in skip_words:
                continue
            ctx = line[max(0, m.start() - 2) : min(len(line), m.end() + 2)]
            if not any(ch in ctx for ch in ("(", ")", "（", "）", ",", ";")):
                continue
            surname = normalize_surname(raw_author)
            for y in re.findall(r"(?:18|19|20)\d{2}[a-z]?", m.group(3)):
                cited_keys.setdefault((surname, raw_init, y), ln_idx)
        for m in re.finditer(
            r"((?:[A-Z]\.(?:\s*[A-Z]\.)*\s*)?)([A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\-]+(?:\s+[A-Z][a-z]+)?)"
            r"(?:\s+and\s+[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\-]+|\s+et\s+al\.)?\s*"
            r"[（(]((?:18|19|20)\d{2}[a-z]?(?:\s*,\s*(?:18|19|20)\d{2}[a-z]?)*)[）)]",
            line,
        ):
            raw_init = re.sub(r"\s+", "", m.group(1)).upper()
            surname = normalize_surname(m.group(2))
            for y in re.findall(r"(?:18|19|20)\d{2}[a-z]?", m.group(3)):
                cited_keys.setdefault((surname, raw_init, y), ln_idx)

    def find_ref_matches(surname: str, initials: str, year: str) -> list[tuple[str, str, str]]:
        hits = []
        for rs, ri, ry in ref_keys:
            if ry != year:
                continue
            if not (rs == surname or rs.endswith(surname) or surname.endswith(rs)):
                continue
            if initials and ri and not (ri == initials or ri.startswith(initials) or initials.startswith(ri)):
                continue
            hits.append((rs, ri, ry))
        return hits

    matched_refs: set[tuple[str, str, str]] = set()
    for (cs, ci, cy), ln in cited_keys.items():
        hits = find_ref_matches(cs, ci, cy)
        if hits:
            matched_refs.update(hits)
        else:
            label = f"{ci} {cs}".strip()
            add_line_finding(
                findings, path, ln, "citation-missing-ref",
                f"in-text citation ({label}, {cy}) not found in References", 1, "error",
            )

    for rkey, ln in ref_keys.items():
        if rkey not in matched_refs:
            add_line_finding(
                findings, path, ln, "ref-uncited",
                f"reference ({rkey[0]}, {rkey[1]}, {rkey[2]}) is not cited in body", 1, "error",
            )

    return ref_count


def _find_body_start_for_acronyms(lines: list[str], body_end: int) -> int:
    plain_intro_re = re.compile(
        r"^(?:#{1,3}\s+)?(?:(?:0|1|I)\.?\s+(?:Introduction|Background|引言|前言)|Introduction|引言)\b",
        re.IGNORECASE,
    )
    for i, line in enumerate(lines[:body_end]):
        stripped = line.strip()
        if (
            re.match(r"^##\s+1\.", stripped)
            or re.match(r"^\\section\*?\{1\.?", stripped)
            or (len(stripped) <= 60 and plain_intro_re.match(stripped))
        ):
            return i
    in_abstract = False
    for i, line in enumerate(lines[:body_end]):
        stripped = line.strip()
        if re.match(r"^##\s+(?:Abstract|摘要)\b", stripped, re.IGNORECASE) or "\\begin{abstract}" in stripped:
            in_abstract = True
            continue
        if in_abstract and (
            stripped.startswith("## ")
            or re.match(r"^\\(?:section|chapter)", stripped)
            or "\\end{abstract}" in stripped
            or (len(stripped) <= 60 and re.match(r"^(?:1|I)\.?\s+[A-Z]", stripped))
        ):
            return i + (1 if "\\end{abstract}" in stripped else 0)
    return 0


def check_acronyms(path: Path, lines: list[str], ref_idx: int, cap_idx: int, findings: list[Finding]) -> None:
    """Check acronyms defined via 'Full Phrase (ACR)' in Abstract and main English body."""
    body_end = min(ref_idx, cap_idx)
    body_start = _find_body_start_for_acronyms(lines, body_end)

    skip_acrs = {"IV", "VI", "II", "III", "SD", "SE", "CI", "IQR", "DOI", "URL", "DNA", "RNA", "US", "UK"}
    def_re = re.compile(r"\b[A-Za-z][A-Za-z0-9\-]+\s+\(([A-Z]{2,8}(?:-[A-Z]{2,5})?)\)")

    abs_defs: dict[str, int] = {}
    if body_start > 0:
        for i in range(0, body_start):
            stripped = lines[i].strip()
            if not stripped or stripped.startswith(("#", "|", ">", "\\", "**Keywords", "Keywords")):
                continue
            for m in def_re.finditer(stripped):
                acr = m.group(1)
                if acr not in skip_acrs:
                    abs_defs.setdefault(acr, i + 1)

    defs: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for i in range(body_start, body_end):
        stripped = lines[i].strip()
        if not stripped or stripped.startswith(("#", "|", ">", "\\")):
            continue
        for m in def_re.finditer(stripped):
            acr = m.group(1)
            if acr in skip_acrs:
                continue
            defs[acr].append((i + 1, m.start(1)))

    # Collect body + captions/tables (excluding References) for reuse counting
    body_only_text = "\n".join(lines[body_start:body_end])
    body_word_count = len(re.findall(r"\b[A-Za-z]{2,}\b", body_only_text))
    non_ref_text = "\n".join(
        lines[i] for i in range(body_start, len(lines)) if not (ref_idx <= i < cap_idx)
    )

    for acr, def_locs in defs.items():
        first_def_line, first_def_col = def_locs[0]
        if len(def_locs) > 1:
            add_line_finding(
                findings, path, def_locs[1][0], "acronym-redefined",
                f"acronym '{acr}' redefined in body (first defined on line {first_def_line})",
                1, "warn",
            )
        use_re = re.compile(rf"\b{re.escape(acr)}\b")
        for i in range(body_start, first_def_line):
            stripped = lines[i].strip()
            if not stripped or stripped.startswith(("#", "|", ">", "\\")):
                continue
            prefix = stripped[: max(0, first_def_col - 1)] if (i + 1 == first_def_line) else stripped
            if use_re.search(prefix):
                add_line_finding(
                    findings, path, i + 1, "acronym-before-def",
                    f"acronym '{acr}' used before its first body definition on line {first_def_line}",
                    1, "error",
                )
                break
        if body_word_count >= 150:
            total_mentions = len(use_re.findall(non_ref_text))
            if total_mentions <= len(def_locs):
                add_line_finding(
                    findings, path, first_def_line, "acronym-single-use",
                    f"acronym '{acr}' defined in body on line {first_def_line} is never used again",
                    1, "warn",
                )

    if body_word_count >= 150:
        for acr, abs_ln in abs_defs.items():
            if acr in defs:
                continue
            use_re = re.compile(rf"\b{re.escape(acr)}\b")
            for i in range(body_start, body_end):
                stripped = lines[i].strip()
                if not stripped or stripped.startswith(("#", "|", ">", "\\")):
                    continue
                if use_re.search(stripped):
                    add_line_finding(
                        findings, path, i + 1, "acronym-body-undef",
                        f"acronym '{acr}' defined in Abstract (line {abs_ln}) but used in body without redefinition",
                        1, "warn",
                    )
                    break


def check_sections_and_headings(
    path: Path,
    lines: list[str],
    ref_idx: int,
    cap_idx: int,
    cjk_doc: bool,
    findings: list[Finding],
    *,
    is_tex: bool = False,
) -> None:
    """Check section numbering order/duplicates, broken section cross-refs, and heading trailing punctuation."""
    body_end = min(ref_idx, cap_idx)
    if is_tex:
        return

    heading_re = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
    num_head_re = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+\S")
    skip_punct_re = re.compile(
        r"^(?:Table|Fig(?:ure)?\.?|Supplementary|Extended\s+Data|Appendix|附表|附图|附录)\b",
        re.IGNORECASE,
    )

    numbered_secs: list[tuple[tuple[int, ...], int, str]] = []
    defined_sec_ids: set[str] = set()
    seen_tuples: dict[tuple[int, ...], int] = {}

    for idx in range(body_end):
        m_h = heading_re.match(lines[idx].strip())
        if not m_h:
            continue
        level = len(m_h.group(1))
        title = m_h.group(2).strip()
        if level >= 2 and not skip_punct_re.match(title):
            if re.search(r"[.。:：;；,，]$", title) and not re.search(
                r"(?:et\s+al\.|e\.g\.|i\.e\.|Inc\.|Ltd\.|U\.S\.|U\.K\.|etc\.)$", title
            ):
                add_line_finding(
                    findings, path, idx + 1, "heading-punct",
                    f"heading ends with trailing punctuation: {title!r}", 1, "warn",
                )
        m_num = num_head_re.match(title)
        if m_num:
            sec_id = m_num.group(1)
            sec_tuple = tuple(int(p) for p in sec_id.split("."))
            if sec_tuple in seen_tuples:
                add_line_finding(
                    findings, path, idx + 1, "section-order",
                    f"duplicate section number '{sec_id}' (first seen on line {seen_tuples[sec_tuple]})",
                    1, "error",
                )
            else:
                seen_tuples[sec_tuple] = idx + 1
            numbered_secs.append((sec_tuple, idx + 1, sec_id))
            defined_sec_ids.add(sec_id)
            if len(sec_tuple) >= 2:
                defined_sec_ids.add(str(sec_tuple[0]))

    if len(numbered_secs) >= 2:
        last_by_parent: dict[tuple[int, ...], int] = {}
        has_top_one = any(t[0] == 1 for t, _, _ in numbered_secs)
        for sec_tuple, ln, sec_id in numbered_secs:
            parent = sec_tuple[:-1]
            cur = sec_tuple[-1]
            if parent not in last_by_parent:
                if (parent != () or has_top_one) and cur > 1:
                    expected = ".".join(str(x) for x in (*parent, 1))
                    add_line_finding(
                        findings, path, ln, "section-order",
                        f"section {sec_id} appears before section {expected}", 1, "error",
                    )
                last_by_parent[parent] = cur
            else:
                prev = last_by_parent[parent]
                if cur > prev + 1:
                    expected = ".".join(str(x) for x in (*parent, prev + 1))
                    add_line_finding(
                        findings, path, ln, "section-order",
                        f"section {sec_id} appears before section {expected}", 1, "error",
                    )
                if cur > prev:
                    last_by_parent[parent] = cur

    if len(defined_sec_ids) >= 2:
        sec_ref_re = (
            re.compile(r"第\s*(\d+(?:\.\d+)*)\s*节")
            if cjk_doc
            else re.compile(r"(?:\b(?:Sections?|Secs?\.)\s*|§\s*)(\d+(?:\.\d+)*)(?:\s*[–\-]\s*(\d+(?:\.\d+)*))?")
        )
        for ln_idx in range(1, body_end + 1):
            line = lines[ln_idx - 1]
            if line.strip().startswith(("#", "|")):
                continue
            for m_sr in sec_ref_re.finditer(line):
                refs_to_check = [m_sr.group(1)]
                if not cjk_doc and m_sr.group(2):
                    refs_to_check.append(m_sr.group(2))
                for ref_id in refs_to_check:
                    if ref_id not in defined_sec_ids:
                        add_line_finding(
                            findings, path, ln_idx, "section-ref",
                            f"Section {ref_id} cited in body does not match any section heading",
                            m_sr.start() + 1, "error",
                        )


def check_table_footnotes(path: Path, lines: list[str], findings: list[Finding]) -> None:
    """Check bidirectional match between Markdown table superscript markers ^{a} and footnotes below."""
    sup_re = re.compile(r"\^\{([a-g])\}")
    note_def_re = re.compile(r"(?:^|(?<=[\s。；.;]))\^\{([a-g])\}")

    i = 0
    n = len(lines)
    while i < n:
        if not lines[i].strip().startswith("|"):
            i += 1
            continue
        tbl_start = i
        body_markers: dict[str, int] = {}
        while i < n and lines[i].strip().startswith("|"):
            for m in sup_re.finditer(lines[i]):
                body_markers.setdefault(m.group(1), i + 1)
            i += 1
        # Inspect footnote lines directly following the table (skip at most 1 blank line)
        j = i
        blanks = 0
        note_markers: dict[str, int] = {}
        while j < n:
            s = lines[j].strip()
            if not s:
                blanks += 1
                if blanks > 1:
                    break
                j += 1
                continue
            if s.startswith(("#", "|", "<!--", "---")):
                break
            if TABLE_NOTE_RE.match(s) or s.startswith("^{"):
                for m in note_def_re.finditer(s):
                    note_markers.setdefault(m.group(1), j + 1)
                blanks = 0
                j += 1
                continue
            break

        if body_markers or note_markers:
            for mk, ln in sorted(body_markers.items(), key=lambda kv: kv[1]):
                if mk not in note_markers:
                    add_line_finding(
                        findings, path, ln, "table-note-missing",
                        f"table footnote marker '^ {{{mk}}}' used in table (line {ln}) but not defined in footnote below".replace("^ {", "^{"),
                        1, "error",
                    )
            for mk, ln in sorted(note_markers.items(), key=lambda kv: kv[1]):
                if mk not in body_markers:
                    add_line_finding(
                        findings, path, ln, "table-note-orphan",
                        f"table footnote marker '^ {{{mk}}}' defined in footnote but not referenced in table above (lines {tbl_start + 1}-{i})".replace("^ {", "^{"),
                        1, "warn",
                    )


def check_abstract_citations(
    path: Path,
    abstract_text: str | None,
    abs_line: int,
    has_numeric_refs: bool,
    findings: list[Finding],
) -> None:
    """Warn if citations appear inside the Abstract."""
    if not abstract_text:
        return
    has_zh_narr = any(is_plausible_zh_author(m.group(1)) for m in ZH_NARR_CITE_RE.finditer(abstract_text))
    if (
        LATEX_CITE_KEYS_RE.search(abstract_text)
        or AUTHOR_YEAR_CITE_RE.search(abstract_text)
        or has_zh_narr
        or re.search(r"[（(][^（）()\n]{2,40}[,，]\s*(?:18|19|20)\d{2}[a-z]?[）)]", abstract_text)
        or (has_numeric_refs and re.search(r"(?<!\^)\[\s*\d+(?:\s*[-–,，]\s*\d+)*\s*\](?!\()", abstract_text))
    ):
        add_line_finding(
            findings, path, abs_line, "abstract-citation",
            "citation detected in Abstract (most journals disallow citations in the Abstract)",
            1, "warn",
        )


def check_numbers_units_and_ranges(
    path: Path,
    lines: list[str],
    ref_idx: int,
    cap_idx: int,
    cjk_doc: bool,
    findings: list[Finding],
) -> None:
    """Check range syntax overlaps (from 5–10), value-unit spacing mixes, and minus-sign mixes."""
    body_end = min(ref_idx, cap_idx)
    range_overlap_re = re.compile(
        r"\b(?:from|between)\s+[-−]?\d+(?:\.\d+)?"
        r"(?:\s*(?:%|wt%|vol%|area%|°C|µm|μm|nm|mm|cm|m|km|mg|g|kg|s|min|h|d|K|kV|W|mL|L|ppm|ppb))?"
        r"\s*[–\-]\s*[-−]?\d+(?:\.\d+)?(?!-\d{2}\b)",
        re.IGNORECASE,
    )
    si_units = (
        "µm", "μm", "nm", "mm", "cm", "km", "mg", "kg", "mL",
        "kV", "eV", "keV", "MeV", "MPa", "GPa", "kPa", "Hz", "kHz", "MHz",
        "°C", "wt%", "vol%", "area%", "mol%", "ppm", "ppb",
    )
    unit_spaced: Counter[str] = Counter()
    unit_tight: Counter[str] = Counter()
    unit_first_ln: dict[str, int] = {}
    unit_pat = re.compile(
        r"(?<!\w)\d+(?:\.\d+)?(\s*)(" + "|".join(re.escape(u) for u in si_units) + r")(?![A-Za-z0-9_])"
    )
    wt_dot_cnt = 0
    wt_plain_cnt = 0
    wt_first_ln = 0
    unicode_minus_cnt = 0
    ascii_minus_cnt = 0
    ascii_minus_ln = 0
    unicode_minus_re = re.compile(r"(?:^|[\s(=,;：，；])\u2212\d+(?:\.\d+)?")
    ascii_minus_re = re.compile(r"(?:^|[=(,;：，；]\s+|(?<=[=(,;：，；])|(?<=\s))-\d+(?:\.\d+)?(?![\-–]\d)")

    for ln_idx in range(1, body_end + 1):
        line = lines[ln_idx - 1]
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "|")):
            continue
        if not cjk_doc:
            for m_ro in range_overlap_re.finditer(line):
                add_line_finding(
                    findings, path, ln_idx, "range-overlap",
                    f"range syntax overlap {m_ro.group(0)!r} (use 'from X to Y' / 'between X and Y' or bare 'X–Y')",
                    m_ro.start() + 1, "warn",
                )
        for m_u in unit_pat.finditer(line):
            u = m_u.group(2)
            if m_u.group(1):
                unit_spaced[u] += 1
            else:
                unit_tight[u] += 1
                unit_first_ln.setdefault(u, ln_idx)
        m_wtd = re.findall(r"\b(?:wt|vol|mol|at)\.\s*%", line)
        m_wtp = re.findall(r"\b(?:wt|vol|mol|at)%", line)
        if m_wtd:
            wt_dot_cnt += len(m_wtd)
            wt_first_ln = wt_first_ln or ln_idx
        if m_wtp:
            wt_plain_cnt += len(m_wtp)
        unicode_minus_cnt += len(unicode_minus_re.findall(line))
        a_hits = list(ascii_minus_re.finditer(line))
        if a_hits:
            ascii_minus_cnt += len(a_hits)
            ascii_minus_ln = ascii_minus_ln or ln_idx

    for u in sorted(set(unit_spaced) & set(unit_tight)):
        add_line_finding(
            findings, path, unit_first_ln.get(u, 1), "unit-spacing-mix",
            f"inconsistent spacing before '{u}': spaced ({unit_spaced[u]}) vs tight ({unit_tight[u]})",
            1, "warn",
        )
    if wt_dot_cnt > 0 and wt_plain_cnt > 0:
        add_line_finding(
            findings, path, wt_first_ln or 1, "unit-spacing-mix",
            f"mixed percent-unit notation: 'wt.%' ({wt_dot_cnt}) vs 'wt%' ({wt_plain_cnt})",
            1, "warn",
        )
    if unicode_minus_cnt > 0 and ascii_minus_cnt > 0:
        add_line_finding(
            findings, path, ascii_minus_ln or 1, "minus-sign-mix",
            f"mixed minus signs for negative values: Unicode '−' ({unicode_minus_cnt}) vs ASCII '-' ({ascii_minus_cnt})",
            1, "warn",
        )


def check_punctuation_and_typos(
    path: Path,
    lines: list[str],
    ref_idx: int,
    cap_idx: int,
    cjk_doc: bool,
    findings: list[Finding],
    *,
    is_tex: bool = False,
) -> None:
    """Check Latin abbrev typos, unbalanced parens, duplicate words, keywords punctuation, and CJK ASCII punct."""
    body_end = min(ref_idx, cap_idx)
    dup_word_re = re.compile(
        r"\b(the|a|an|in|of|to|for|with|and|or|is|are|was|were|be|by|on|at|from|as)\s+\1\b",
        re.IGNORECASE,
    )
    kw_line_re = re.compile(r"^(?:\*{1,2})?(?:Keywords?|关键词)(?:\*{1,2})?\s*[:：]")
    cjk_ascii_punct_re = re.compile(r"[\u4e00-\u9fff]([,;:!?])\s*[\u4e00-\u9fff]")
    list_item_paren_re = re.compile(r"^\s*(?:[-*]\s+)?(?:\d+|[a-zA-Z])\)")

    # Paragraph-level unbalanced parentheses
    para_lines: list[tuple[int, str]] = []

    def _flush_para() -> None:
        if not para_lines:
            return
        start_ln = para_lines[0][0]
        cleaned_lines = [
            re.sub(r"^\s*(?:[-*]\s+)?(?:\d+|[a-zA-Z])\)\s+", "", txt)
            for _, txt in para_lines
        ]
        joined = " ".join(cleaned_lines)
        en_open, en_close = joined.count("("), joined.count(")")
        zh_open, zh_close = joined.count("（"), joined.count("）")
        if (en_open + zh_open) != (en_close + zh_close):
            add_line_finding(
                findings, path, start_ln, "unbalanced-parens",
                f"unbalanced parentheses in paragraph (open={en_open + zh_open}, close={en_close + zh_close})",
                1, "error",
            )
        para_lines.clear()

    for ln_idx in range(1, body_end + 1):
        line = lines[ln_idx - 1]
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "|", ">", "<!--", "---")):
            _flush_para()
            continue
        para_lines.append((ln_idx, stripped))

        if kw_line_re.match(stripped):
            plain_kw = stripped.rstrip("*_ ").strip()
            if plain_kw.endswith((".", "。")) and not re.search(r"(?:et\s+al\.|etc\.)$", plain_kw):
                add_line_finding(
                    findings, path, ln_idx, "keywords-punct",
                    "Keywords line should not end with trailing punctuation",
                    len(stripped), "warn",
                )

        if not cjk_doc:
            m_etal_nodot = re.search(r"\bet\s+al\b(?!\.)", line)
            if m_etal_nodot:
                add_line_finding(
                    findings, path, ln_idx, "latin-abbrev",
                    "'et al' missing trailing period (use 'et al.')",
                    m_etal_nodot.start() + 1, "warn",
                )
            m_etdot = re.search(r"\bet\.\s*al\.?", line)
            if m_etdot:
                add_line_finding(
                    findings, path, ln_idx, "latin-abbrev",
                    f"{m_etdot.group(0)!r} has stray period after 'et' (use 'et al.')",
                    m_etdot.start() + 1, "warn",
                )
            m_egie = re.search(r"(?<![A-Za-z.])\b(e\.g|i\.e)\b(?!\.)", line)
            if m_egie:
                add_line_finding(
                    findings, path, ln_idx, "latin-abbrev",
                    f"{m_egie.group(1)!r} missing trailing period (use '{m_egie.group(1)}.')",
                    m_egie.start() + 1, "warn",
                )
            m_dup = dup_word_re.search(line)
            if m_dup:
                add_line_finding(
                    findings, path, ln_idx, "duplicate-word",
                    f"adjacent duplicate word {m_dup.group(0)!r}",
                    m_dup.start() + 1, "warn",
                )
        elif not is_tex:
            m_cp = cjk_ascii_punct_re.search(line)
            if m_cp:
                add_line_finding(
                    findings, path, ln_idx, "mixed-punctuation",
                    f"ASCII punctuation '{m_cp.group(1)}' between Chinese characters",
                    m_cp.start(1) + 1, "warn",
                )
    _flush_para()


def check_highlights_file(
    path: Path,
    *,
    max_chars: int = 85,
    min_items: int = 3,
    max_items: int = 5,
    fail_on_placeholders: bool = False,
) -> tuple[list[Finding], dict]:
    """Validate Highlights bullet count, per-bullet character limit (including spaces), and hygiene."""
    findings: list[Finding] = []
    text, err, _ = _read_carrier(path)
    if err and not text:
        add_line_finding(findings, path, 1, "read-error", err, 1, "error")
        return findings, {"path": str(path), "bullets": 0, "max_len": 0, "limit": max_chars, "errors": 1, "warnings": 0}
    if err:
        add_line_finding(findings, path, 1, "encoding", err, 1, "error")

    raw_lines = text.splitlines()
    bullet_prefix_re = re.compile(r"^(?:[-*•·]\s+|\d+[.)]\s+)")
    title_skip_re = re.compile(r"^(?:#{1,6}\s+|highlights?\s*[:：]?$|研究亮点\s*[:：]?$|---+$|<!--)", re.IGNORECASE)

    explicit_bullets: list[tuple[int, str]] = []
    fallback_lines: list[tuple[int, str]] = []
    for ln_idx, raw_line in enumerate(raw_lines, start=1):
        s = raw_line.strip()
        if not s:
            continue
        m_path = LOCAL_PATH.search(raw_line)
        if m_path:
            add_line_finding(
                findings, path, ln_idx, "local-path",
                f"local filesystem path in Highlights: {m_path.group(0)}", m_path.start() + 1, "error",
            )
        for pat in PLACEHOLDER_PATTERNS:
            m_ph = pat.search(raw_line)
            if m_ph:
                add_line_finding(
                    findings, path, ln_idx, "placeholder",
                    f"unresolved placeholder in Highlights: {m_ph.group(0)}",
                    m_ph.start() + 1, "error" if fail_on_placeholders else "warn",
                )
        if title_skip_re.match(s):
            continue
        if bullet_prefix_re.match(s):
            body = bullet_prefix_re.sub("", s).strip()
            explicit_bullets.append((ln_idx, body))
        else:
            fallback_lines.append((ln_idx, s))

    bullets = explicit_bullets if explicit_bullets else fallback_lines
    lengths: list[int] = []
    for idx, (ln_idx, b_raw) in enumerate(bullets, start=1):
        plain = re.sub(r"\*\*([^*]+)\*\*|\*([^*]+)\*|`([^`]+)`", lambda m: m.group(1) or m.group(2) or m.group(3), b_raw)
        plain = re.sub(r"\s+", " ", plain).strip()
        blen = len(plain)
        lengths.append(blen)
        if max_chars > 0 and blen > max_chars:
            add_line_finding(
                findings, path, ln_idx, "highlight-length",
                f"highlight bullet {idx} has {blen} chars (limit: {max_chars}): {plain[:60]}...",
                1, "error",
            )

    b_count = len(bullets)
    if b_count < min_items or b_count > max_items:
        add_line_finding(
            findings, path, 1, "highlight-count",
            f"Highlights file has {b_count} bullet(s) (expected {min_items}–{max_items})",
            1, "error",
        )

    summary = {
        "path": str(path),
        "bullets": b_count,
        "max_len": max(lengths) if lengths else 0,
        "limit": max_chars,
        "errors": sum(1 for f in findings if f.severity == "error"),
        "warnings": sum(1 for f in findings if f.severity == "warn"),
    }
    return findings, summary


_REQUIRED_SECTION_PATTERNS: dict[str, str] = {
    "credit": r"(?:^|\n)\s*(?:#{1,6}\s+|\*{2}|\\section\*?\{)?(?:credit\b|author\s+contributions?|作者贡献)",
    "competing interest": r"(?:^|\n)\s*(?:#{1,6}\s+|\*{2}|\\section\*?\{)?(?:declaration\s+of\s+competing\s+interests?|competing\s+interests?|conflicts?\s+of\s+interest|利益冲突)",
    "data availability": r"(?:^|\n)\s*(?:#{1,6}\s+|\*{2}|\\section\*?\{)?(?:(?:code\s+and\s+)?data\s+availability|数据可用性?)",
    "acknowledgements": r"(?:^|\n)\s*(?:#{1,6}\s+|\*{2}|\\section\*?\{)?(?:acknowledg(?:e)?ments?|致谢)",
    "acknowledgments": r"(?:^|\n)\s*(?:#{1,6}\s+|\*{2}|\\section\*?\{)?(?:acknowledg(?:e)?ments?|致谢)",
    "funding": r"(?:(?:^|\n)\s*(?:#{1,6}\s+|\*{2}|\\section\*?\{)?(?:funding\b|基金资助|资助项目)|supported\s+by\b|funded\s+by\b|grant\s+(?:no\.?|number)|国家自然科学基金)",
    "ethics statement": r"(?:^|\n)\s*(?:#{1,6}\s+|\*{2}|\\section\*?\{)?(?:ethics\s+(?:statement|approval|declaration)|ethical\s+approval|伦理审批|伦理声明)",
    "generative ai declaration": r"(?:^|\n)\s*(?:#{1,6}\s+|\*{2}|\\section\*?\{)?(?:(?:declaration\s+of\s+)?generative\s+ai|ai[- ]assisted\s+technologies|生成式\s*ai|人工智能辅助)",
    "keywords": r"(?:^|\n)\s*(?:#{1,6}\s+|\*{2}|\\keywords\{)?(?:keywords?|关键词)\s*[:：]?",
    "abstract": r"(?:^|\n)\s*(?:#{1,6}\s+|\\begin\{)?(?:abstract|摘要)\b",
}


def check_required_sections(
    path: Path, lines: list[str], required_sections: list[str], findings: list[Finding]
) -> None:
    """Verify configured required sections/declarations are present in the manuscript."""
    if not required_sections:
        return
    joined = "\n".join(lines)
    for req in required_sections:
        label = req.strip()
        if not label:
            continue
        pat = _REQUIRED_SECTION_PATTERNS.get(label.lower())
        if pat:
            found = bool(re.search(pat, joined, re.IGNORECASE))
        else:
            esc = re.escape(label)
            found = bool(
                re.search(
                    rf"(?:^|\n)\s*(?:#{{1,6}}\s+|\*{{2}}|\\(?:sub)*section\*?\{{)?(?:\d+(?:\.\d+)*\.?\s+)?{esc}\b",
                    joined,
                    re.IGNORECASE,
                )
            )
        if not found:
            add_line_finding(
                findings, path, 1, "missing-section",
                f"required section/declaration '{label}' not found", 1, "error",
            )


def check_double_blind(
    path: Path, raw_text: str, lines: list[str], findings: list[Finding]
) -> None:
    """Scan manuscript or supplement for identity leaks under double-blind review."""
    email_re = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
    id_heading_re = re.compile(
        r"^(?:#{1,6}\s+|\*{2}|\\(?:sub)*section\*?\{)?"
        r"(?:acknowledg(?:e)?ments?|credit\b|author\s+contributions?|funding\b|correspond(?:ing|ence)\s+author|"
        r"致谢|作者贡献|作者简介|通讯作者|基金资助)\b",
        re.IGNORECASE,
    )
    anon_tail_re = re.compile(
        r"^(?:[:：]\s*|\*{2}\s*)*(?:none|n/?a|not\s+applicable|nil|"
        r"(?:\[|\()?(?:omitted|redacted|anonymized|anonymous|blinded)(?:\s+for\s+(?:double-)?blind(?:\s+review)?)?(?:\]|\))?|"
        r"无|略|匿名|已匿名)[.。!！\s]*$",
        re.IGNORECASE,
    )
    author_line_re = re.compile(
        r"^(?:authors?|affiliations?|作者|单位)\s*[:：]\s*(.+)$",
        re.IGNORECASE,
    )
    front_affil_re = re.compile(
        r"\b(?:Department\s+of|School\s+of|Faculty\s+of|Institute\s+of|College\s+of|University\b|"
        r"State\s+Key\s+Laboratory|Key\s+Laboratory)\b|大学|学院|研究所|重点实验室",
        re.IGNORECASE,
    )
    body_start_re = re.compile(
        r"^(?:#{1,6}\s+|\*{2}|\\(?:sub)*section\*?\{)?(?:\d+(?:\.\d+)*\.?\s+)?"
        r"(?:abstract|keywords|introduction|methods|materials\s+and\s+methods|results|discussion|引言|摘要|方法|结果|讨论)\b",
        re.IGNORECASE,
    )
    grant_re = re.compile(
        r"\b(?:Grant\s+No\.?|NSFC|National\s+Natural\s+Science\s+Foundation|ERC\s+Grant)\b|国家自然科学基金|项目编号",
        re.IGNORECASE,
    )
    repo_re = re.compile(
        r"https?://(?:www\.)?(?:github\.com/(?!anonymous\b)[A-Za-z0-9_.-]+|gitlab\.com/[A-Za-z0-9_.-]+|orcid\.org/\d)",
        re.IGNORECASE,
    )
    self_cite_re = re.compile(
        r"\b(?:in\s+our\s+(?:previous|earlier)\s+(?:study|work|paper|research)|we\s+previously\s+(?:showed|reported|proposed|demonstrated))\b",
        re.IGNORECASE,
    )

    in_front_matter = True
    for ln_idx, line in enumerate(raw_text.splitlines(), start=1):
        s = line.strip()
        if not s:
            continue
        if body_start_re.match(s) or ln_idx > 30:
            in_front_matter = False
        m_em = email_re.search(s)
        if m_em:
            add_line_finding(
                findings, path, ln_idx, "blind-leak",
                f"email address exposed in double-blind file: {m_em.group(0)}", m_em.start() + 1, "error",
            )
        m_id = id_heading_re.match(s)
        if m_id:
            tail = s[m_id.end():].strip()
            if not (tail and anon_tail_re.match(tail)):
                add_line_finding(
                    findings, path, ln_idx, "blind-leak",
                    f"identifying section/line present in double-blind file: {s[:60]}", 1, "error",
                )
        m_au = author_line_re.match(s)
        if m_au and not anon_tail_re.match(m_au.group(1)):
            add_line_finding(
                findings, path, ln_idx, "blind-leak",
                f"author/affiliation line present in double-blind file: {s[:60]}", 1, "error",
            )
        elif in_front_matter and front_affil_re.search(s):
            add_line_finding(
                findings, path, ln_idx, "blind-leak",
                f"front-matter affiliation exposed in double-blind file: {s[:60]}", 1, "error",
            )
        m_gr = grant_re.search(s)
        if m_gr:
            add_line_finding(
                findings, path, ln_idx, "blind-leak",
                f"funding/grant identifier exposed in double-blind file: {m_gr.group(0)}", m_gr.start() + 1, "error",
            )
        m_rp = repo_re.search(s)
        if m_rp:
            add_line_finding(
                findings, path, ln_idx, "blind-leak",
                f"potentially identifying repository/ORCID URL in double-blind file: {m_rp.group(0)}",
                m_rp.start() + 1, "error",
            )
        m_sc = self_cite_re.search(s)
        if m_sc:
            add_line_finding(
                findings, path, ln_idx, "blind-leak",
                f"self-identifying phrasing in double-blind file: {m_sc.group(0)!r}",
                m_sc.start() + 1, "warn",
            )

    if path.suffix.lower() in {".docx", ".xlsx"} and path.is_file():
        try:
            with zipfile.ZipFile(path, "r") as zf:
                names = set(zf.namelist())
                if "docProps/core.xml" in names:
                    root = ET.fromstring(zf.read("docProps/core.xml"))
                    for elem in root:
                        tag = elem.tag.split("}")[-1].lower()
                        val = (elem.text or "").strip()
                        if tag in {"creator", "lastmodifiedby"} and val:
                            add_line_finding(
                                findings, path, 1, "blind-leak",
                                f"{path.suffix.upper().lstrip('.')} metadata '{tag}' exposes identity ({val!r}) in double-blind file",
                                1, "error",
                            )
                if path.suffix.lower() == ".docx":
                    for member in sorted(names):
                        if member == "word/comments.xml":
                            c_root = ET.fromstring(zf.read(member))
                            for elem in c_root.iter():
                                if elem.tag.split("}")[-1] == "comment":
                                    author = next(
                                        (v.strip() for k, v in elem.attrib.items() if k.split("}")[-1] == "author" and v.strip()),
                                        "",
                                    )
                                    if author:
                                        add_line_finding(
                                            findings, path, 1, "blind-leak",
                                            f"DOCX comment author exposes identity ({author!r}) in double-blind file",
                                            1, "error",
                                        )
                                        break
                        elif re.fullmatch(r"word/(?:header|footer)\d*\.xml", member):
                            h_root = ET.fromstring(zf.read(member))
                            h_text = " ".join("".join(t.text or "" for t in p.iter() if t.tag.split("}")[-1] == "t") for p in h_root.iter() if p.tag.split("}")[-1] == "p").strip()
                            if h_text and (email_re.search(h_text) or front_affil_re.search(h_text) or grant_re.search(h_text)):
                                add_line_finding(
                                    findings, path, 1, "blind-leak",
                                    f"DOCX {member} exposes identifying text ({h_text[:60]!r}) in double-blind file",
                                    1, "error",
                                )
        except (OSError, zipfile.BadZipFile, ET.ParseError):
            pass


def check_latex_hygiene(
    path: Path,
    raw_text: str,
    cm_lines: list[str],
    findings: list[Finding],
    *,
    strict_cite_tilde: bool = False,
) -> None:
    """Check LaTeX-specific mechanical hygiene: \\label/\\ref pairing, label spaces, straight quotes, ~\\cite."""
    raw_no_comments = re.sub(r"(?m)(?<!\\)%[^\n]*", "", raw_text)
    has_subfiles = bool(re.search(r"\\(?:input|include)\s*\{", raw_no_comments))

    labels: dict[str, int] = {}
    label_re = re.compile(r"\\label\{([^}]+)\}")
    ref_re = re.compile(r"\\(?:eq|auto|page|[Cc])?ref\*?\{([^}]+)\}")
    raw_nc_lines = raw_no_comments.splitlines()
    for ln_idx, line in enumerate(raw_nc_lines, start=1):
        for m in label_re.finditer(line):
            key = m.group(1)
            if re.search(r"\s", key):
                add_line_finding(
                    findings, path, ln_idx, "tex-label-space",
                    f"LaTeX \\label{{{key}}} contains whitespace", m.start() + 1, "error",
                )
            k_clean = key.strip()
            if k_clean in labels:
                add_line_finding(
                    findings, path, ln_idx, "tex-label-dup",
                    f"duplicate LaTeX \\label{{{k_clean}}} (first defined on line {labels[k_clean]})",
                    m.start() + 1, "error",
                )
            elif k_clean:
                labels[k_clean] = ln_idx

    referenced: dict[str, int] = {}
    for ln_idx, line in enumerate(raw_nc_lines, start=1):
        for m in ref_re.finditer(line):
            for raw_k in m.group(1).split(","):
                k = raw_k.strip()
                if k:
                    referenced.setdefault(k, ln_idx)

    if labels:
        for k, ln in referenced.items():
            if k not in labels:
                add_line_finding(
                    findings, path, ln, "tex-ref-missing",
                    f"LaTeX \\ref{{{k}}} has no matching \\label{{{k}}}",
                    1, "warn" if has_subfiles else "error",
                )
        for k, ln in labels.items():
            if k not in referenced and re.match(r"^(?:fig|tab|eq|alg|thm|lem|prop)[:_-]", k, re.IGNORECASE):
                add_line_finding(
                    findings, path, ln, "tex-label-unused",
                    f"LaTeX \\label{{{k}}} is never referenced via \\ref/\\eqref",
                    1, "warn",
                )

    cite_notilde_re = re.compile(r"[A-Za-z0-9)][ \t]*\\cite(?:p|alp|author|year)?\*?(?:\[[^\]]*\])*\{")
    for ln_idx, cm_line in enumerate(cm_lines, start=1):
        s = cm_line.strip()
        if not s:
            continue
        no_umlaut = re.sub(r'\\"(?:\{[A-Za-z]\}|[A-Za-z])', "", cm_line)
        m_q = re.search(r'"', no_umlaut)
        if m_q:
            add_line_finding(
                findings, path, ln_idx, "tex-straight-quote",
                "straight ASCII double quote '\"' in LaTeX prose (use ``...'' instead)",
                m_q.start() + 1, "warn",
            )
        if strict_cite_tilde and ln_idx - 1 < len(raw_nc_lines):
            m_ct = cite_notilde_re.search(raw_nc_lines[ln_idx - 1])
            if m_ct:
                add_line_finding(
                    findings, path, ln_idx, "tex-cite-tilde",
                    "missing non-breaking space '~' before \\cite command",
                    m_ct.start() + 1, "warn",
                )


def check_micro_and_spelling(path: Path, text: str, cjk_doc: bool, findings: list[Finding]) -> None:
    micro_forms = []
    if re.search(r"\bug/[gmL]\b", text):
        micro_forms.append("ASCII 'ug/'")
    if "\u00b5" in text:
        micro_forms.append("U+00B5 'µ'")
    if "\u03bc" in text:
        micro_forms.append("U+03BC 'μ'")
    if len(micro_forms) >= 2:
        add_line_finding(
            findings, path, 1, "micro-symbol-mix",
            f"mixed micro symbols in same file: {', '.join(micro_forms)}", 1, "error",
        )

    if cjk_doc:
        return

    body = re.split(r"(?m)^##\s+References\b|^\\begin\{thebibliography\}", text, maxsplit=1)[0]
    for us, uk in US_UK_PAIRS:
        has_us = re.search(rf"\b{us}\b", body, re.IGNORECASE)
        has_uk = re.search(rf"\b{uk}\b", body, re.IGNORECASE)
        if has_us and has_uk:
            ln = body.count("\n", 0, has_uk.start()) + 1
            add_line_finding(
                findings, path, ln, "spelling-mix",
                f"mixed US/UK spelling in body: '{us}' and '{uk}'", 1, "warn",
            )


def _count_substantive_parens(
    para: str, cjk_doc: bool, allowed_parens: set[str] | None = None
) -> int:
    count = 0
    for p_line_text in para.splitlines():
        if _is_header_or_meta_line(p_line_text):
            continue
        for m in PAREN_ZH.finditer(p_line_text):
            inner = m.group(1).strip()
            if inner and not is_standard_paren(inner, p_line_text, cjk_doc, allowed_parens):
                count += 1
    return count


def _strip_standard_parens(para: str, cjk_doc: bool, allowed_parens: set[str] | None = None) -> str:
    """Blank out standard parentheticals (display/stat/cite) before counting prose semicolons."""
    def _repl(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        if is_standard_paren(inner, para, cjk_doc, allowed_parens):
            return " " * len(match.group(0))
        return match.group(0)
    return PAREN_ZH.sub(_repl, para)
