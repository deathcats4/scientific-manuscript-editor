#!/usr/bin/env python3
"""Read-only scan for mechanical manuscript residue and AI-style structural signals.

The scanner reports locations and counts for review. It does not rewrite files,
output AI-probability scores, or decide whether a form is scientifically correct.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import sys


TEXT_EXTENSIONS = {".md", ".txt", ".tex", ".rst", ".csv", ".tsv"}
LOCAL_PATH = re.compile(
    r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|\\\\|/(?:Users|home|mnt|tmp)/)[^<>\r\n\t ]+"
)
EQ_RESIDUE = re.compile(r"^\s*>\s*Eq\.\s*(?:\(\s*)?\d+", re.IGNORECASE)
DASH_RUN = re.compile(r"—+|--+")

# Masking patterns (all preserve newlines so line/column numbers stay exact)
FENCE_BLOCK = re.compile(r"(?ms)^([ \t]*)(`{3,}|~{3,})[^\n]*\n.*?^\1\2[ \t\r]*$")
DISPLAY_DOLLAR = re.compile(r"(?s)\$\$.*?\$\$")
DISPLAY_BRACKET = re.compile(r"(?s)\\\[.*?\\\]")
LATEX_MATH_ENV = re.compile(
    r"(?s)\\begin\{(equation\*?|align\*?|gather\*?|multline\*?|eqnarray\*?)\}.*?\\end\{\1\}"
)
INLINE_DOLLAR = re.compile(r"(?<!\\)\$(?!\s)([^\n$]*?\S)(?<!\\)\$")
INLINE_PAREN_MATH = re.compile(r"\\\(.*?\\\)")
INLINE_CODE = re.compile(r"`[^`\n]+`")
LATEX_REF_CMD = re.compile(r"\\(?:cite[a-z]*|ref|eqref|autoref|cref|label)\*?(?:\[[^\]]*\])?\{[^}]*\}")
URL_TOKEN = re.compile(r"https?://\S+")

# Style-audit patterns (run on masked prose)
PAREN_EN = re.compile(r"\(([^()\n]{1,300})\)")
PAREN_ZH = re.compile(r"（([^（）\n]{1,300})）")
SAFE_PAREN_REF = re.compile(
    r"^(?:"
    r"(?:Fig(?:ure)?s?|Tables?|Eq(?:uation)?s?|S\d+|Appendix|Supplementary)\b[^;；]*"
    r"|[npPN]\s*[=<>≤≥]\s*[\d.]+"
    r"|[\d.]+%"
    r"|[A-Za-z][A-Za-z\s.&,-]{1,40},?\s*(?:19|20)\d{2}[a-z]?"
    r")$",
    re.IGNORECASE,
)

ARROW_CHAIN = re.compile(r"(?:\b[A-Za-z0-9_.%-]+\b\s*(?:→|->|⇒)\s*){1,}\b[A-Za-z0-9_.%-]+\b")
FUNC_NOTATION = re.compile(r"\b[MP]\([A-Za-z0-9_]+\s*(?:→|->|,)\s*[A-Za-z0-9_]+\)")
SLASH_CHAIN = re.compile(r"\b[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+){2,}\b")

ABBREV_DOT = re.compile(r"\b(?:e\.g|i\.e|et al|Fig|Figs|Eq|Eqs|Dr|Prof|vs|etc|ca|approx)\.", re.IGNORECASE)
SENT_SPLIT = re.compile(r"(?<=[.!?。！？])\s+")

STOCK_CONNECTORS = (
    "however", "moreover", "furthermore", "notably", "importantly",
    "additionally", "consequently", "collectively", "taken together",
    "in addition", "meanwhile", "interestingly", "significantly",
)
ZH_CONNECTORS = (
    "值得注意的是", "综上所述", "基于此", "由此可见", "此外", "然而", "不仅", "而且",
)
ORDINAL_SCAFFOLD = re.compile(
    r"(?:\b(?:first(?:ly)?|second(?:ly)?|third(?:ly)?|fourth(?:ly)?)\b|\(\s*[1-4]\s*\)|首先|其次|最后|第一|第二|第三)",
    re.IGNORECASE,
)
REPORTING_VERBS: tuple[tuple[str, str], ...] = (
    ("underscore", r"\bunderscores?\b"),
    ("highlight", r"\bhighlights?\b"),
    ("demonstrate", r"\bdemonstrates?\b"),
    ("reveal", r"\breveals?\b"),
    ("suggest", r"\bsuggests?\b"),
    ("indicate", r"\bindicates?\b"),
    ("is consistent with", r"\bis consistent with\b"),
    ("表明", "表明"),
    ("揭示", "揭示"),
    ("凸显", "凸显"),
)


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    column: int
    kind: str
    detail: str


def iter_paths(inputs: list[str]) -> list[Path]:
    paths: set[Path] = set()
    for value in inputs or ["."]:
        candidate = Path(value)
        if candidate.is_file():
            paths.add(candidate)
        elif candidate.is_dir():
            paths.update(
                path
                for path in candidate.rglob("*")
                if path.is_file() and path.suffix.lower() in TEXT_EXTENSIONS
            )
    return sorted(paths)


def read_text(path: Path) -> tuple[str, bool]:
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig"), False
    except UnicodeDecodeError:
        return data.decode("utf-8-sig", errors="replace"), True


def add_line_finding(
    findings: list[Finding], path: Path, line_number: int, kind: str, detail: str, column: int = 1
) -> None:
    findings.append(Finding(str(path), line_number, column, kind, detail))


def _blank_preserving_newlines(match: re.Match[str]) -> str:
    return "".join("\n" if ch == "\n" else " " for ch in match.group(0))


def _dummy_cite(match: re.Match[str]) -> str:
    text = match.group(0)
    if len(text) <= 4:
        return " " * len(text)
    return "REF" + " " * (len(text) - 3)


def mask_prose(text: str) -> str:
    """Replace non-prose regions with spaces while keeping line/column offsets exact."""
    masked = text

    # Mask YAML frontmatter at file start
    if masked.startswith("---\n") or masked.startswith("---\r\n"):
        end_fm = re.search(r"(?m)^---\s*$", masked[3:])
        if end_fm:
            end_idx = 3 + end_fm.end()
            masked = "".join("\n" if ch == "\n" else " " for ch in masked[:end_idx]) + masked[end_idx:]

    for pattern in (FENCE_BLOCK, LATEX_MATH_ENV, DISPLAY_DOLLAR, DISPLAY_BRACKET):
        masked = pattern.sub(_blank_preserving_newlines, masked)

    # Mask Markdown table rows (lines starting with |) and HTML comments
    lines = masked.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped.startswith("|") or stripped.startswith("<!--"):
            lines[idx] = "".join("\n" if ch in ("\r", "\n") else " " for ch in line)
    masked = "".join(lines)

    masked = LATEX_REF_CMD.sub(_dummy_cite, masked)
    for pattern in (INLINE_CODE, INLINE_DOLLAR, INLINE_PAREN_MATH, URL_TOKEN):
        masked = pattern.sub(_blank_preserving_newlines, masked)
    return masked


def _offset_to_line_col(text: str, offset: int) -> tuple[int, int]:
    line = text.count("\n", 0, offset) + 1
    line_start = text.rfind("\n", 0, offset) + 1
    return line, offset - line_start + 1


def _split_paragraphs_with_offsets(masked: str) -> list[tuple[int, str]]:
    paragraphs: list[tuple[int, str]] = []
    for match in re.finditer(r"(?:[^\S\n]*\S[^\n]*(?:\n|$))+", masked):
        chunk = match.group(0)
        if chunk.strip():
            paragraphs.append((match.start(), chunk))
    return paragraphs


def _split_sentences(para: str) -> list[str]:
    protected = ABBREV_DOT.sub(lambda m: m.group(0).replace(".", "<DOT>"), para)
    protected = re.sub(r"(?<=\d)\.(?=\d)", "<DOT>", protected)
    parts = SENT_SPLIT.split(protected.strip())
    return [p.replace("<DOT>", ".").strip() for p in parts if p.strip()]


def run_style_audit(path: Path, masked: str) -> list[Finding]:
    findings: list[Finding] = []
    paragraphs = _split_paragraphs_with_offsets(masked)

    connector_hits: dict[str, list[tuple[int, int]]] = defaultdict(list)
    verb_hits: dict[str, list[tuple[int, int]]] = defaultdict(list)
    ngram_paras: dict[str, list[tuple[int, int]]] = defaultdict(list)

    for p_idx, (p_start, para) in enumerate(paragraphs):
        p_line, _ = _offset_to_line_col(masked, p_start)

        # 1. Dash clustering per paragraph
        dash_matches = list(DASH_RUN.finditer(para))
        if len(dash_matches) >= 2:
            line, col = _offset_to_line_col(masked, p_start + dash_matches[0].start())
            add_line_finding(
                findings, path, line, "dash-cluster",
                f"{len(dash_matches)} dash runs in paragraph (lines starting at L{p_line})", col
            )

        # 2. Parenthetical overload
        substantive_parens = 0
        for pat in (PAREN_EN, PAREN_ZH):
            for m in pat.finditer(para):
                inner = m.group(1).strip()
                if not inner or SAFE_PAREN_REF.match(inner):
                    continue
                substantive_parens += 1
                has_semicolon = ";" in inner or "；" in inner
                word_count = len(inner.split())
                cjk_count = len(re.findall(r"[\u4e00-\u9fff]", inner))
                if has_semicolon or word_count >= 12 or cjk_count >= 25:
                    line, col = _offset_to_line_col(masked, p_start + m.start())
                    reason = "semicolon-stuffed" if has_semicolon else f"long ({word_count}w/{cjk_count}zh)"
                    add_line_finding(
                        findings, path, line, "parenthetical-overload",
                        f"{reason}: ({inner[:50]}{'...' if len(inner) > 50 else ''})", col
                    )
        if substantive_parens >= 3:
            add_line_finding(
                findings, path, p_line, "parenthetical-cluster",
                f"{substantive_parens} substantive parentheticals in one paragraph", 1
            )

        # 3. Code-like symbol / arrow chains in prose
        for kind, pat in (
            ("symbol-chain", ARROW_CHAIN),
            ("symbol-notation", FUNC_NOTATION),
            ("slash-chain", SLASH_CHAIN),
        ):
            for m in pat.finditer(para):
                line, col = _offset_to_line_col(masked, p_start + m.start())
                add_line_finding(findings, path, line, kind, m.group(0), col)

        # 4. Repeated sentence openers & ordinal scaffolds within paragraph
        sentences = _split_sentences(para)
        openers: list[str] = []
        for sent in sentences:
            words = re.findall(r"[A-Za-z']+", sent)
            if words:
                openers.append(words[0].lower())
        for i in range(len(openers) - 1):
            if openers[i] == openers[i + 1] and openers[i] not in {"the", "a", "an", "in", "on", "at"}:
                add_line_finding(
                    findings, path, p_line, "repeated-opener",
                    f"consecutive sentences open with {openers[i]!r}", 1
                )
                break

        ordinals = ORDINAL_SCAFFOLD.findall(para)
        if len(ordinals) >= 3:
            add_line_finding(
                findings, path, p_line, "ordinal-scaffold",
                f"{len(ordinals)} enumerative markers in paragraph: {', '.join(ordinals[:4])}", 1
            )

        # Collect connectors & reporting verbs across paragraphs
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

        # Collect 4-grams (EN) for cross-paragraph recurrence
        tokens = re.findall(r"[a-z]{2,}", lower_para)
        seen_in_para: set[str] = set()
        for i in range(len(tokens) - 3):
            gram = " ".join(tokens[i:i + 4])
            if gram not in seen_in_para:
                seen_in_para.add(gram)
                ngram_paras[gram].append((p_idx, p_line))

    for conn, locs in sorted(connector_hits.items()):
        if len(locs) >= 3:
            line, col = locs[0]
            lines_str = ", ".join(f"L{l}" for l, _ in locs[:5])
            add_line_finding(
                findings, path, line, "connector-cluster",
                f"{conn!r} appears {len(locs)} times ({lines_str})", col
            )

    for verb, locs in sorted(verb_hits.items()):
        if len(locs) >= 3:
            line, col = locs[0]
            lines_str = ", ".join(f"L{l}" for l, _ in locs[:5])
            add_line_finding(
                findings, path, line, "reporting-verb-cluster",
                f"{verb!r} appears {len(locs)} times ({lines_str})", col
            )

    for gram, para_locs in sorted(ngram_paras.items()):
        if len(para_locs) >= 3:
            lines_str = ", ".join(f"L{l}" for _, l in para_locs[:5])
            add_line_finding(
                findings, path, para_locs[0][1], "phrase-recurrence",
                f"4-gram {gram!r} recurs across {len(para_locs)} paragraphs ({lines_str})", 1
            )

    return findings


def scan_file(
    path: Path,
    unit_groups: list[tuple[str, tuple[str, ...]]],
    count_dashes: bool,
    style_audit: bool = False,
) -> list[Finding]:
    text, decode_error = read_text(path)
    findings: list[Finding] = []
    if decode_error:
        add_line_finding(findings, path, 1, "encoding", "file is not valid UTF-8")

    masked = mask_prose(text)
    raw_lines = text.splitlines()
    masked_lines = masked.splitlines()

    for line_number, line in enumerate(raw_lines, start=1):
        for match in LOCAL_PATH.finditer(line):
            add_line_finding(
                findings, path, line_number, "local-path",
                match.group(0), match.start() + 1,
            )
        replacement = line.find("\ufffd")
        if replacement >= 0:
            add_line_finding(
                findings, path, line_number, "encoding",
                "replacement character U+FFFD", replacement + 1,
            )
        equation = EQ_RESIDUE.search(line)
        if equation:
            add_line_finding(
                findings, path, line_number, "equation-residue",
                equation.group(0).strip(), equation.start() + 1,
            )

    if count_dashes:
        for line_number, mline in enumerate(masked_lines, start=1):
            runs = DASH_RUN.findall(mline)
            if runs:
                add_line_finding(
                    findings, path, line_number, "dash-count",
                    f"{len(runs)} run(s), {sum(len(run) for run in runs)} character(s)",
                    mline.find(runs[0]) + 1,
                )

    for label, variants in unit_groups:
        matches = []
        for variant in variants:
            pattern = re.compile(re.escape(variant))
            matches.extend((match, variant) for match in pattern.finditer(masked))
        present = {variant for _, variant in matches}
        if len(present) < 2:
            continue
        for match, variant in sorted(matches, key=lambda item: item[0].start()):
            line_number, col = _offset_to_line_col(masked, match.start())
            add_line_finding(
                findings, path, line_number, f"unit-variant:{label}",
                f"{variant!r}; variants present: {', '.join(sorted(present))}", col,
            )

    if style_audit:
        findings.extend(run_style_audit(path, masked))

    return findings


def parse_unit_groups(values: list[str]) -> list[tuple[str, tuple[str, ...]]]:
    groups = []
    for value in values:
        variants = tuple(item for item in value.split("|") if item)
        if len(variants) >= 2:
            groups.append((value, variants))
    return groups


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="text files or directories to scan, default: current directory")
    parser.add_argument("--count-dashes", action="store_true", help="report em-dash and double-hyphen runs")
    parser.add_argument(
        "--style-audit",
        action="store_true",
        help="report AI-style structural signals (dash clusters, parenthetical overload, symbol chains, repeated openers/connectors, phrase recurrence) on masked prose",
    )
    parser.add_argument(
        "--unit-variants",
        action="append",
        default=[],
        metavar="A|B|C",
        help="report a group when two or more supplied unit spellings occur, repeatable",
    )
    parser.add_argument("--json", action="store_true", help="write findings as JSON")
    args = parser.parse_args()

    findings: list[Finding] = []
    paths = iter_paths(args.paths)
    unit_groups = parse_unit_groups(args.unit_variants)
    for path in paths:
        findings.extend(scan_file(path, unit_groups, args.count_dashes, args.style_audit))

    if args.json:
        print(json.dumps([asdict(item) for item in findings], ensure_ascii=False, indent=2))
    else:
        for item in findings:
            print(f"{item.path}:{item.line}:{item.column}: {item.kind}: {item.detail}")
        print(f"{len(findings)} finding(s) in {len(paths)} file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
