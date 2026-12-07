"""Deterministic mechanical hygiene checkers for manuscripts."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import re

from .patterns import (
    INLINE_BOLD_RE,
    LATEX_CITE_KEYS_RE,
    MANUFACTURER_HINT,
    PAREN_CITE_RE,
    PAREN_EN,
    PAREN_ZH,
    RUNIN_BOLD_LABEL_RE,
    STD_EN_EXACT,
    STD_ZH_EXACT,
    US_UK_PAIRS,
    YEARS,
    Finding,
    add_line_finding,
)
from .text_utils import (
    _declaration_line_indices,
    _is_header_or_meta_line,
)


def is_standard_en_paren(
    content: str, line: str, allowed_parens: set[str] | None = None
) -> bool:
    c = content.strip()
    if not c:
        return True
    if allowed_parens and c in allowed_parens:
        return True
    if PAREN_CITE_RE.fullmatch(f"({c})") or re.fullmatch(YEARS, c):
        return True
    if re.match(
        r"^(?:Figs?\.|Figures?|Tables?|Supplementary\s+Tables?|Supplementary\s+Figs?\.?|Eqs?\.|Equations?|Sections?|Appendix)(?=\s|~|$)",
        c,
    ):
        return True
    if re.fullmatch(r"[a-i](?:[–\-][a-i]|,\s*[a-i])*|[1-9]", c):
        return True
    if re.fullmatch(r"[A-Z][A-Za-z0-9\-]{1,11}", c) and sum(ch.isupper() for ch in c) >= 2:
        return True
    if re.fullmatch(r"[nNpPrR]\s*[=<>≤≥]\s*[-+]?[\d.]+", c):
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
    if PAREN_CITE_RE.fullmatch(f"({c})") or re.fullmatch(YEARS, c):
        return True
    if re.match(r"^(?:图|表|附表|附图|式|第)\s*[A-Za-z0-9]", c):
        return True
    if re.fullmatch(r"[a-i](?:[–\-][a-i]|、\s*[a-i]|,\s*[a-i])*|[1-9]", c):
        return True
    if re.fullmatch(r"[A-Z][A-Za-z0-9\-]{1,11}", c) and sum(ch.isupper() for ch in c) >= 2:
        return True
    if re.fullmatch(r"[nNpPrR]\s*[=<>≤≥]\s*[-+]?[\d.]+", c):
        return True
    if c in STD_ZH_EXACT:
        return True
    if _is_header_or_meta_line(line) and re.fullmatch(r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+", c):
        return True
    return False


def is_standard_paren(
    content: str, line: str, cjk_doc: bool, allowed_parens: set[str] | None = None
) -> bool:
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
    paren_re = PAREN_ZH if cjk_doc else PAREN_EN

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

        matches = list(paren_re.finditer(line))
        total_parens += len(matches)

        non_std_spans: list[tuple[int, str]] = []
        for m in matches:
            c = m.group(1).strip()
            if is_standard_paren(c, line, cjk_doc, allowed_parens):
                continue
            non_std_spans.append((m.start(), c))
            if strict_parens:
                add_line_finding(
                    findings, path, i + 1, "strict-parens",
                    f"non-standard parenthetical: {m.group(0)}", m.start() + 1, "error",
                )
            else:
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
            boundaries = [0] + [bm.end() for bm in re.finditer(r"[.!?。！？]+(?:\s+|$)", masked)] + [len(line)]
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
    for part in re.split(r"[,、\s]+", spec):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"([a-i])[–\-]([a-i])", part)
        if m:
            for code in range(ord(m.group(1)), ord(m.group(2)) + 1):
                letters.add(chr(code))
        elif re.fullmatch(r"[a-i]", part):
            letters.add(part)
    return letters


def check_displays(
    path: Path,
    lines: list[str],
    ref_idx: int,
    cap_idx: int,
    cjk_doc: bool,
    findings: list[Finding],
) -> None:
    body_end = min(ref_idx, cap_idx)
    body_lines = lines[:body_end]

    caption_figs: dict[int, tuple[int, set[str]]] = {}
    if cap_idx < len(lines):
        cap_re = re.compile(r"^(?:\*\*)?(?:Fig\.|Figure|图)\s*(\d+)\s*[.:：]?(?:\*\*)?[.:：]?(?:\s|$)")
        for idx in range(cap_idx, len(lines)):
            m = cap_re.match(lines[idx].strip())
            if m:
                num = int(m.group(1))
                panels: set[str] = set()
                for pm in re.finditer(r"[（(]([a-i](?:[–\-][a-i])?)[）)]", lines[idx]):
                    panels |= expand_panel_letters(pm.group(1))
                caption_figs[num] = (idx + 1, panels)

    fig_first_order: list[tuple[int, int]] = []
    seen_figs: set[int] = set()
    cited_panels: dict[int, list[tuple[str, int]]] = defaultdict(list)

    if cjk_doc:
        fig_re = re.compile(r"图\s*(\d+)(?:\s*([a-i](?:[–\-][a-i]|、[a-i])*))?(?:[–\-](\d+))?")
    else:
        fig_re = re.compile(
            r"\b(?:Fig\.|Figs\.|Figure|Figures)\s*(\d+)(?:\s*([a-i](?:[–\-][a-i]|,\s*[a-i])*))?(?:[–\-](\d+))?"
        )

    for ln_idx, line in enumerate(body_lines, start=1):
        if line.strip().startswith(("#", "|")):
            continue
        for m in fig_re.finditer(line):
            start_num = int(m.group(1))
            end_num = int(m.group(3)) if m.group(3) else start_num
            for num in range(start_num, end_num + 1):
                if num not in seen_figs:
                    seen_figs.add(num)
                    fig_first_order.append((num, ln_idx))
            if m.group(2) and start_num == end_num:
                for p in expand_panel_letters(m.group(2)):
                    cited_panels[start_num].append((p, ln_idx))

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
            if num in caption_figs and caption_figs[num][1]:
                defined_panels = caption_figs[num][1]
                for panel, ln in panel_refs:
                    if panel not in defined_panels:
                        add_line_finding(
                            findings, path, ln, "display-panel",
                            f"Figure {num}{panel} cited but caption defines panels {sorted(defined_panels)}",
                            1, "error",
                        )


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
        cited_nums: dict[int, int] = {}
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
                                cited_nums.setdefault(n, ln_idx)
                    elif part.isdigit():
                        cited_nums.setdefault(int(part), ln_idx)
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
    """Check acronyms explicitly defined via 'Full Phrase (ACR)' in main English body."""
    body_end = min(ref_idx, cap_idx)
    body_start = _find_body_start_for_acronyms(lines, body_end)

    def_re = re.compile(r"\b[A-Za-z][A-Za-z0-9\-]+\s+\(([A-Z]{2,8}(?:-[A-Z]{2,5})?)\)")
    defs: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for i in range(body_start, body_end):
        stripped = lines[i].strip()
        if not stripped or stripped.startswith(("#", "|", ">", "\\")):
            continue
        for m in def_re.finditer(stripped):
            acr = m.group(1)
            if acr in {"IV", "VI", "II", "III", "SD"}:
                continue
            defs[acr].append((i + 1, m.start(1)))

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
