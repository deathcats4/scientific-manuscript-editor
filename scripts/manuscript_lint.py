#!/usr/bin/env python3
"""Read-only scan for mechanical manuscript residue, AI-style signals, and post-edit fidelity.

Modes:
  - Default / --style-audit : Scan files or directories for mechanical residue,
      punctuation/symbol/parenthetical clustering, Tier-1/Tier-2 style markers,
      trailing participle commentary, rhetorical scaffolds, and bilingual
      cross-paragraph N-gram recurrence (masked prose only; never scores).
  - compare <before> <after>: Deterministic post-edit fidelity gate checking
      numbers, citations, display refs, and advisory shifts in negation,
      direction, and modality strength.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import difflib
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
PAREN_CITE_RE = re.compile(
    r"\((?:[^()\n]{0,40}?(?:et al\.|[A-Z][a-zA-Z\-]+)\s*,?\s*(?:19|20)\d{2}[a-z]?"
    r"(?:\s*;\s*[^()\n]{0,40}?(?:19|20)\d{2}[a-z]?)*)\)"
)
URL_TOKEN = re.compile(r"https?://\S+")

# Style-audit patterns (run on masked prose)
PAREN_EN = re.compile(r"\(([^()\n]{1,300})\)")
PAREN_ZH = re.compile(r"（([^（）\n]{1,300})）")
SAFE_PAREN_PART = re.compile(
    r"^(?:"
    r"(?:Fig(?:ure)?s?|Tables?|Eq(?:uation)?s?|S\d+|Appendix|Supplementary|图|表|式)\b[^;；]*"
    r"|[npPNrR]\s*[=<>≤≥]\s*[-+]?[\d.]+"
    r"|[\d.]+%"
    r"|REF"
    r"|[A-Za-z][A-Za-z\s.&,-]{1,40},?\s*(?:19|20)\d{2}[a-z]?"
    r")$",
    re.IGNORECASE,
)


def _is_safe_paren(inner: str) -> bool:
    parts = [p.strip() for p in re.split(r"[;；]", inner) if p.strip()]
    return bool(parts) and all(SAFE_PAREN_PART.match(p) for p in parts)

ARROW_CHAIN = re.compile(r"(?:\b[A-Za-z0-9_.%-]+\b\s*(?:→|->|⇒)\s*){1,}\b[A-Za-z0-9_.%-]+\b")
FUNC_NOTATION = re.compile(r"\b[MP]\([A-Za-z0-9_]+\s*(?:→|->|,)\s*[A-Za-z0-9_]+\)")
SLASH_CHAIN = re.compile(r"\b[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+){2,}\b")

ABBREV_DOT = re.compile(r"\b(?:e\.g|i\.e|et al|Fig|Figs|Eq|Eqs|Ref|Refs|Tab|Dr|Prof|vs|etc|ca|cf|No|Vol|approx)\.", re.IGNORECASE)
SENT_SPLIT = re.compile(r"(?<=[.!?。！？])\s+")

STOCK_CONNECTORS = (
    "however", "moreover", "furthermore", "notably", "importantly",
    "additionally", "consequently", "collectively", "taken together",
    "in addition", "meanwhile", "interestingly", "significantly",
)
ZH_CONNECTORS = (
    "值得注意的是", "需要指出的是", "综上所述", "总而言之", "基于此", "由此可见", "此外", "然而", "不仅", "而且",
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

# Tier-1 (high-signal post-2022 surge words; flagged at count >= 1)
EN_TIER1_STYLE: tuple[tuple[str, str], ...] = (
    ("delve*", r"\bdelve(?:s|d|ing)?\b"),
    ("underscore*", r"\bunderscore(?:s|d|ing)?\b"),
    ("showcase*", r"\bshowcase(?:s|d)?\b|\bshowcasing\b"),
    ("intricate", r"\bintricate(?:ly)?\b"),
    ("pivotal", r"\bpivotal\b"),
    ("meticulous*", r"\bmeticulous(?:ly)?\b"),
    ("boast*", r"\bboast(?:s|ed|ing)?\b"),
    ("commendable", r"\bcommendable\b"),
    ("tapestry", r"\btapestry\b"),
    ("realm", r"\brealm\b"),
    ("paramount", r"\bparamount\b"),
    ("seamless*", r"\bseamless(?:ly)?\b"),
    ("holistic", r"\bholistic(?:ally)?\b"),
    ("multifaceted", r"\bmultifaceted\b"),
    ("nuanced", r"\bnuanced\b"),
    ("foster*", r"\bfoster(?:s|ed|ing)?\b"),
    ("unlock*", r"\bunlock(?:s|ed|ing)\b"),
    ("testament", r"\btestament\b"),
)

ZH_TIER1_STYLE: tuple[tuple[str, str], ...] = (
    ("凸显/彰显", r"(?:凸显|彰显)了?"),
    ("不可或缺", r"不可或缺"),
    ("至关重要", r"至关重要"),
    ("关键转折点", r"关键转折点"),
    ("不断演变的格局", r"不断演变的格局"),
    ("标志着……关键/重要", r"标志着.{0,12}(?:关键|重要|新)"),
    ("为……奠定基础", r"为.{1,20}奠定(?:了)?(?:坚实)?基础"),
    ("赋能", r"赋能"),
    ("随着……的不断发展", r"随着.{1,20}的不断发展"),
)

# Tier-2 (common academic words; silent on isolated single use, flagged on >=2 or paragraph cluster)
EN_TIER2_STYLE: tuple[tuple[str, str], ...] = (
    ("crucial", r"\bcrucial(?:ly)?\b"),
    ("comprehensive*", r"\bcomprehensive(?:ly)?\b"),
    ("enhance*", r"\benhance(?:s|d|ing|ment)?\b"),
    ("robust", r"\brobust(?:ness|ly)?\b"),
    ("notable/notably", r"\bnotabl[ey]\b"),
    ("importantly", r"\bimportantly\b"),
    ("highlight*", r"\bhighlight(?:s|ed|ing)?\b"),
    ("leverage*", r"\bleverage(?:s|ed|ing)?\b"),
    ("remarkable/remarkably", r"\bremarkabl[ey]\b"),
    ("compelling", r"\bcompelling\b"),
    ("profound*", r"\bprofound(?:ly)?\b"),
    ("interplay", r"\binterplay\b"),
    ("paradigm", r"\bparadigm\b"),
    ("landscape", r"\blandscape\b"),
)

ZH_TIER2_STYLE: tuple[tuple[str, str], ...] = (
    ("具有重要意义", r"具有重要(?:的)?意义"),
    ("提供了重要依据/参考", r"提供了重要(?:依据|参考|启示|支撑)"),
    ("值得注意的是", r"值得注意的是"),
    ("需要指出的是", r"需要指出的是"),
    ("不容忽视", r"不容忽视"),
    ("在一定程度上", r"在一定程度上"),
    ("综上所述/总而言之", r"(?:综上所述|总而言之)"),
    ("在……的背景下/基于……视角", r"(?:在.{1,16}的背景下|基于.{1,14}的视角)"),
)

TRAILING_PARTICIPLE_RE = re.compile(
    r",\s+(?:highlighting|underscoring|showcasing|demonstrating|"
    r"ensuring|reflecting|fostering|paving|contributing to|"
    r"emphasizing|illustrating|revealing)\b",
    re.IGNORECASE,
)

EMPTY_PREFACE_PATTERNS: tuple[tuple[str, str], ...] = (
    ("it is important/worth to note that", r"\bit is (?:important|worth|interesting) to note that\b"),
    ("play(s) a crucial/key role in", r"\bplays? a (?:crucial|pivotal|key|vital|important) role in\b"),
    ("pave(s) the way for", r"\bpaves? the way for\b"),
    ("shed(s) light on", r"\bsheds? (?:new )?light on\b"),
    ("provide(s) valuable/important insights into", r"\bprovides? (?:valuable|important|crucial|new) insights? into\b"),
    ("collectively/taken together, these results", r"\b(?:collectively|taken together|overall), these (?:results|findings)\b"),
)

RHETORICAL_SCAFFOLDS: tuple[tuple[str, str], ...] = (
    ("not only ... but also", r"\bnot only\b[^.?!\n]{1,120}\bbut also\b"),
    ("not just/merely X, but Y", r"\bnot (?:just|merely|simply)\b[^.?!\n]{1,80},\s*but\b"),
    ("不仅……而且", r"不仅.{1,40}而且"),
    ("这不仅仅是……而是", r"(?:这)?不仅仅?是.{1,35}[，,]\s*而是"),
)

EN_STOPWORDS = {
    "the", "a", "an", "of", "in", "to", "for", "and", "or", "on", "at", "by",
    "with", "from", "as", "is", "are", "was", "were", "be", "been", "being",
    "that", "this", "these", "those", "it", "its", "into", "than", "we",
    "our", "their", "which", "when", "where", "while", "between", "across",
    "under", "within", "through", "during", "after", "before", "both", "each",
    "ref",
}
ZH_BOUNDARY_STOP = set("的了和与及或在为是对中上下前后也并将把被由向从以而但其这那所等")

# Compare fidelity-gate patterns
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])(?:\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+)?%?)")
LATEX_CITE_KEYS_RE = re.compile(r"\\cite[a-zA-Z*]*\s*(?:\[[^\]]*\]\s*)*\{([^}]*)\}")
DISPLAY_REF_RE = re.compile(
    r"\b(Fig(?:ure)?\.?\s*S?\d+[a-z]?|Table\s*S?\d+|Eq(?:uation)?\.?\s*\(?\d+\)?)"
    r"|(图\s*S?\d+[a-z]?|表\s*S?\d+|式\s*[（(]?\d+[）)]?)",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(
    r"\b(?:not|no|never|neither|nor|without|cannot|can't|did not|do not|does not)\b|"
    r"(?:并非|未能|未|无|没有|不是|难以)"
)
DIRECTION_RE = re.compile(
    r"\b(?:increase[sd]?|increasing|decrease[sd]?|decreasing|higher|lower|rise[sn]?|rising|"
    r"drop(?:s|ped|ping)?|decline[sd]?|declining|elevate[sd]?|reduce[sd]?|reducing)\b|"
    r"(?:升高|降低|增加|减少|上升|下降|提高|减弱|增强)"
)
HEDGE_RE = re.compile(
    r"\b(?:may|might|could|possibly|likely|suggest(?:s|ed|ing)?|appear(?:s|ed)?|seem(?:s|ed)?|"
    r"consistent with|tentatively|potentially)\b|"
    r"(?:可能|或许|倾向于|推测|初步表明|在一定程度上)"
)
ASSERTIVE_RE = re.compile(
    r"\b(?:prove[sd]?|establish(?:es|ed)?|confirm(?:s|ed)?|demonstrate[sd]?|"
    r"verify|verified|always|definitely|conclusively)\b|"
    r"(?:证实|证明|确立|明确表明|必然)"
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


def _dummy_token(match: re.Match[str]) -> str:
    text = match.group(0)
    if len(text) <= 4:
        return " " * len(text)
    return "REF" + " " * (len(text) - 3)


def mask_prose(text: str, mask_headings_and_quotes: bool = False) -> str:
    """Replace non-prose regions with spaces while keeping line/column offsets exact."""
    masked = text

    if masked.startswith("---\n") or masked.startswith("---\r\n"):
        end_fm = re.search(r"(?m)^---\s*$", masked[3:])
        if end_fm:
            end_idx = 3 + end_fm.end()
            masked = "".join("\n" if ch == "\n" else " " for ch in masked[:end_idx]) + masked[end_idx:]

    for pattern in (FENCE_BLOCK, LATEX_MATH_ENV, DISPLAY_DOLLAR, DISPLAY_BRACKET):
        masked = pattern.sub(_blank_preserving_newlines, masked)

    lines = masked.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        stripped = line.lstrip()
        is_non_prose_line = stripped.startswith("|") or stripped.startswith("<!--")
        if mask_headings_and_quotes and not is_non_prose_line:
            is_non_prose_line = (
                stripped.startswith("#")
                or stripped.startswith(">")
                or bool(re.fullmatch(r"[-*_]{3,}\s*", stripped))
            )
        if is_non_prose_line:
            lines[idx] = "".join("\n" if ch in ("\r", "\n") else " " for ch in line)
    masked = "".join(lines)

    masked = LATEX_REF_CMD.sub(_dummy_token, masked)
    masked = PAREN_CITE_RE.sub(_dummy_token, masked)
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
    sentences: list[str] = []
    for part in parts:
        for sp in re.split(r"(?<=[。！？])", part):
            restored = sp.replace("<DOT>", ".").strip()
            if restored:
                sentences.append(restored)
    return sentences


def _prose_scale(masked: str) -> tuple[int, int]:
    en_words = len(re.findall(r"[A-Za-z][A-Za-z\-']+", masked))
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", masked))
    return en_words, zh_chars


def build_ref_baseline(ref_inputs: list[str]) -> dict[str, object] | None:
    """Compute normalized per-1000-unit rates across author-selected reference texts."""
    ref_paths = iter_paths(ref_inputs)
    if not ref_paths:
        return None
    total_en = 0
    total_zh = 0
    counts: Counter[str] = Counter()

    for rpath in ref_paths:
        text, _ = read_text(rpath)
        masked = mask_prose(text, mask_headings_and_quotes=True)
        en_w, zh_c = _prose_scale(masked)
        total_en += en_w
        total_zh += zh_c
        lower = masked.lower()
        for label, pat in EN_TIER2_STYLE:
            counts[f"tier2:{label}"] += len(re.findall(pat, lower))
        for label, pat in ZH_TIER2_STYLE:
            counts[f"tier2:{label}"] += len(re.findall(pat, masked))
        for conn in STOCK_CONNECTORS:
            counts[f"conn:{conn}"] += len(re.findall(rf"\b{re.escape(conn)}\b", lower))
        for conn in ZH_CONNECTORS:
            counts[f"conn:{conn}"] += len(re.findall(re.escape(conn), masked))

    return {"en_words": total_en, "zh_chars": total_zh, "counts": counts}


def _norm_rate(count: int, en_words: int, zh_chars: int, is_ascii: bool) -> float:
    denom = en_words if is_ascii else zh_chars
    if denom <= 0:
        return 0.0
    return (count / denom) * 1000.0


def run_style_audit(
    path: Path,
    masked: str,
    extra_terms: list[str] | None = None,
    ignore_terms: list[str] | None = None,
    ref_baseline: dict[str, object] | None = None,
) -> list[Finding]:
    findings: list[Finding] = []
    ignored = {t.strip().lower() for t in (ignore_terms or []) if t.strip()}
    paragraphs = _split_paragraphs_with_offsets(masked)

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
        dash_matches = list(DASH_RUN.finditer(para))
        if len(dash_matches) >= 2:
            line, col = _offset_to_line_col(masked, p_start + dash_matches[0].start())
            add_line_finding(
                findings, path, line, "dash-cluster",
                f"{len(dash_matches)} dash runs in paragraph (lines starting at L{p_line})", col
            )

        # 2. Parenthetical overload (semicolon-stuffed or long, sparing standard callouts/citations)
        substantive_parens = 0
        for pat in (PAREN_EN, PAREN_ZH):
            for m in pat.finditer(para):
                inner = m.group(1).strip()
                if not inner or _is_safe_paren(inner):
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

        # 3. Code-like symbol / arrow / slash chains in prose
        for kind, pat in (
            ("symbol-chain", ARROW_CHAIN),
            ("symbol-notation", FUNC_NOTATION),
            ("slash-chain", SLASH_CHAIN),
        ):
            for m in pat.finditer(para):
                line, col = _offset_to_line_col(masked, p_start + m.start())
                add_line_finding(findings, path, line, kind, m.group(0), col)

        # 4. Tier-1 style words, empty prefaces, trailing participle commentary, author watch
        for label, regex in tier1_compiled:
            for m in regex.finditer(para):
                if m.group(0).lower() in ignored:
                    continue
                line, col = _offset_to_line_col(masked, p_start + m.start())
                add_line_finding(findings, path, line, "tier1-style-word", f"{label}: {m.group(0)!r}", col)
                para_style_markers.append(label)

        for label, regex in preface_compiled:
            for m in regex.finditer(para):
                line, col = _offset_to_line_col(masked, p_start + m.start())
                add_line_finding(findings, path, line, "empty-preface-or-closer", f"{label}: {m.group(0)!r}", col)

        for m in TRAILING_PARTICIPLE_RE.finditer(para):
            line, col = _offset_to_line_col(masked, p_start + m.start())
            add_line_finding(findings, path, line, "trailing-participle-commentary", m.group(0).strip(), col)
            para_style_markers.append("trailing-participle")

        for label, regex in watch_compiled:
            for m in regex.finditer(para):
                line, col = _offset_to_line_col(masked, p_start + m.start())
                add_line_finding(findings, path, line, "author-watch", m.group(0), col)

        # Collect Tier-2 style words (silent on isolated single use)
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
                f"{len(distinct_markers)} distinct style markers in paragraph: {', '.join(distinct_markers)}", 1
            )

        # Collect rhetorical scaffolds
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

        # Collect EN 2-4 word & ZH 3-6 char n-grams for cross-paragraph recurrence
        en_tokens = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z\-']+", para) if w.lower() != "ref"]
        for n in (2, 3, 4):
            for i in range(len(en_tokens) - n + 1):
                gram = en_tokens[i : i + n]
                if all(w in EN_STOPWORDS for w in gram):
                    continue
                if n == 2 and gram[0] in EN_STOPWORDS and gram[-1] in EN_STOPWORDS:
                    continue
                phrase = " ".join(gram)
                if phrase not in ignored:
                    en_ngram_paras[phrase].append((p_idx, p_line))

        for span in re.findall(r"[\u4e00-\u9fff]{3,}", para):
            for n in (3, 4, 5, 6):
                for i in range(len(span) - n + 1):
                    gram_zh = span[i : i + n]
                    if gram_zh[0] in ZH_BOUNDARY_STOP or gram_zh[-1] in ZH_BOUNDARY_STOP:
                        continue
                    if gram_zh not in ignored:
                        zh_ngram_paras[gram_zh].append((p_idx, p_line))

    target_en, target_zh = _prose_scale(masked)
    ref_counts: Counter[str] = ref_baseline["counts"] if ref_baseline else Counter()  # type: ignore[assignment]
    ref_en = int(ref_baseline["en_words"]) if ref_baseline else 0
    ref_zh = int(ref_baseline["zh_chars"]) if ref_baseline else 0

    def _is_ref_excess(key: str, target_count: int, is_ascii: bool) -> tuple[bool, float, float]:
        t_rate = _norm_rate(target_count, target_en, target_zh, is_ascii)
        r_rate = _norm_rate(ref_counts.get(key, 0), ref_en, ref_zh, is_ascii)
        if r_rate == 0.0:
            return target_count >= 3, t_rate, r_rate
        return (target_count >= 3 and t_rate >= 2.0 * r_rate), t_rate, r_rate

    for label, locs in sorted(tier2_hits.items()):
        if ref_baseline is not None:
            is_excess, t_rate, r_rate = _is_ref_excess(f"tier2:{label}", len(locs), label.isascii())
            if is_excess:
                line, col = locs[0]
                lines_str = ", ".join(f"L{l}" for l, _ in locs[:5])
                add_line_finding(
                    findings, path, line, "ref-excess",
                    f"Tier-2 {label!r}: {len(locs)}x ({t_rate:.2f}/1k vs ref {r_rate:.2f}/1k; {lines_str})", col
                )
        # Without --ref, Tier-2 words only surface via same-paragraph style-cluster (never isolated)

    for label, locs in sorted(scaffold_hits.items()):
        if len(locs) >= 2:
            line, col = locs[0]
            lines_str = ", ".join(f"L{l}" for l, _ in locs[:5])
            add_line_finding(
                findings, path, line, "rhetorical-scaffold",
                f"{label!r} recurs {len(locs)} times ({lines_str})", col
            )

    for conn, locs in sorted(connector_hits.items()):
        if ref_baseline is not None:
            is_excess, t_rate, r_rate = _is_ref_excess(f"conn:{conn}", len(locs), conn.isascii())
            if is_excess:
                line, col = locs[0]
                lines_str = ", ".join(f"L{l}" for l, _ in locs[:5])
                add_line_finding(
                    findings, path, line, "ref-excess",
                    f"connector {conn!r}: {len(locs)}x ({t_rate:.2f}/1k vs ref {r_rate:.2f}/1k; {lines_str})", col
                )
        elif len(locs) >= 3:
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
                f"[{lang_tag}] {phrase!r} appears {cnt} times across paragraphs ({lines_str})", 1
            )

    emit_pruned_ngrams(en_ngram_paras, "en")
    emit_pruned_ngrams(zh_ngram_paras, "zh")

    return findings


def scan_file(
    path: Path,
    unit_groups: list[tuple[str, tuple[str, ...]]],
    count_dashes: bool,
    style_audit: bool = False,
    extra_terms: list[str] | None = None,
    ignore_terms: list[str] | None = None,
    ref_baseline: dict[str, object] | None = None,
) -> list[Finding]:
    text, decode_error = read_text(path)
    findings: list[Finding] = []
    if decode_error:
        add_line_finding(findings, path, 1, "encoding", "file is not valid UTF-8")

    masked = mask_prose(text, mask_headings_and_quotes=style_audit)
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
        findings.extend(
            run_style_audit(
                path,
                masked,
                extra_terms=extra_terms,
                ignore_terms=ignore_terms,
                ref_baseline=ref_baseline,
            )
        )

    return findings


def _extract_citations(text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for m in LATEX_CITE_KEYS_RE.finditer(text):
        for key in m.group(1).split(","):
            k = key.strip()
            if k:
                counts[f"\\cite{{{k}}}"] += 1
    for m in PAREN_CITE_RE.finditer(text):
        counts[re.sub(r"\s+", " ", m.group(0)).strip()] += 1
    return counts


def _extract_display_refs(text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for m in DISPLAY_REF_RE.finditer(text):
        norm = re.sub(r"\s+", " ", m.group(0)).strip().lower()
        norm = norm.replace("figure", "fig").replace("equation", "eq")
        norm = norm.replace(".", "").replace("(", "").replace(")", "").replace("（", "").replace("）", "")
        counts[norm] += 1
    return counts


def _extract_numbers(text: str) -> Counter[str]:
    cleaned = LATEX_CITE_KEYS_RE.sub(" ", text)
    cleaned = PAREN_CITE_RE.sub(" ", cleaned)
    cleaned = DISPLAY_REF_RE.sub(" ", cleaned)
    counts: Counter[str] = Counter()
    for m in NUMBER_RE.finditer(cleaned):
        # Normalize thousands separators (e.g., 1,000 -> 1000) to avoid formatting false-fails
        counts[m.group(0).replace(",", "")] += 1
    return counts


def _counter_diff(before: Counter[str], after: Counter[str]) -> tuple[dict[str, int], dict[str, int]]:
    missing = {k: before[k] - after[k] for k in sorted(before) if before[k] > after[k]}
    added = {k: after[k] - before[k] for k in sorted(after) if after[k] > before[k]}
    return missing, added


def run_compare(before_text: str, after_text: str) -> dict:
    b_prose = mask_prose(before_text, mask_headings_and_quotes=True)
    a_prose = mask_prose(after_text, mask_headings_and_quotes=True)

    num_missing, num_added = _counter_diff(_extract_numbers(before_text), _extract_numbers(after_text))
    cite_missing, cite_added = _counter_diff(_extract_citations(before_text), _extract_citations(after_text))
    ref_missing, ref_added = _counter_diff(_extract_display_refs(before_text), _extract_display_refs(after_text))

    hard_pass = not any([num_missing, num_added, cite_missing, cite_added, ref_missing, ref_added])

    def _count_delta(regex: re.Pattern[str]) -> dict[str, int]:
        b_cnt = len(regex.findall(b_prose))
        a_cnt = len(regex.findall(a_prose))
        return {"before": b_cnt, "after": a_cnt, "delta": a_cnt - b_cnt}

    neg_delta = _count_delta(NEGATION_RE)
    dir_delta = _count_delta(DIRECTION_RE)
    hedge_delta = _count_delta(HEDGE_RE)
    assertive_delta = _count_delta(ASSERTIVE_RE)

    advisory_flags: list[str] = []
    if neg_delta["delta"] != 0:
        advisory_flags.append(
            f"Negation count changed ({neg_delta['before']} -> {neg_delta['after']}); verify polarity."
        )
    if dir_delta["delta"] != 0:
        advisory_flags.append(
            f"Direction-word count changed ({dir_delta['before']} -> {dir_delta['after']}); verify trend direction."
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

    return {
        "mode": "compare",
        "hard_gate_passed": hard_pass,
        "edit_ratio": round(1.0 - similarity, 3),
        "hard_checks": {
            "numbers": {"missing": num_missing, "added": num_added},
            "citations": {"missing": cite_missing, "added": cite_added},
            "display_refs": {"missing": ref_missing, "added": ref_added},
        },
        "advisory_checks": {
            "negation": neg_delta,
            "direction": dir_delta,
            "hedges": hedge_delta,
            "assertive": assertive_delta,
            "flags": advisory_flags,
        },
    }


def format_compare_markdown(report: dict, before_name: str, after_name: str) -> str:
    status = "PASS" if report["hard_gate_passed"] else "FAIL (review hard discrepancies)"
    lines = [
        f"Fidelity Gate Compare: {before_name} -> {after_name}",
        f"Hard Gate: {status} | Token Edit Ratio: {report['edit_ratio'] * 100:.1f}%",
        "",
    ]
    hc = report["hard_checks"]
    for label, key in [("Numbers", "numbers"), ("Citations", "citations"), ("Display Refs", "display_refs")]:
        missing = hc[key]["missing"]
        added = hc[key]["added"]
        if missing or added:
            lines.append(f"- [HARD] {label}: missing={missing or '{}'}, added={added or '{}'}")
    if report["hard_gate_passed"]:
        lines.append("- [HARD] Numbers, citations, and display references preserved.")

    flags = report["advisory_checks"]["flags"]
    if flags:
        lines.append("")
        lines.append("Advisory Checks (verify semantic intent):")
        for f in flags:
            lines.append(f"- [ADVISORY] {f}")
    return "\n".join(lines)


def parse_unit_groups(values: list[str]) -> list[tuple[str, tuple[str, ...]]]:
    groups = []
    for value in values:
        variants = tuple(item for item in value.split("|") if item)
        if len(variants) >= 2:
            groups.append((value, variants))
    return groups


def _main_compare(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="manuscript_lint.py compare", description="Post-edit fidelity gate")
    parser.add_argument("before", help="Path to original manuscript file")
    parser.add_argument("after", help="Path to revised manuscript file")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)

    before_text, _ = read_text(Path(args.before))
    after_text, _ = read_text(Path(args.after))
    report = run_compare(before_text, after_text)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_compare_markdown(report, args.before, args.after))
    return 0 if report["hard_gate_passed"] else 2


def main(argv: list[str] | None = None) -> int:
    args_list = sys.argv[1:] if argv is None else argv
    if args_list[:1] == ["compare"]:
        return _main_compare(args_list[1:])

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="text files or directories to scan, default: current directory")
    parser.add_argument("--count-dashes", action="store_true", help="report em-dash and double-hyphen runs")
    parser.add_argument(
        "--style-audit",
        action="store_true",
        help="report AI-style structural signals (dash clusters, parenthetical overload, symbol chains, Tier-1/2 markers, scaffolds, and cross-paragraph N-grams)",
    )
    parser.add_argument("--watch", action="append", default=[], help="extra custom term to track under --style-audit")
    parser.add_argument("--ignore", action="append", default=[], help="protected term to exempt under --style-audit")
    parser.add_argument(
        "--ref",
        action="append",
        default=[],
        help="author-selected reference files or directories for normalized baseline comparison under --style-audit",
    )
    parser.add_argument(
        "--unit-variants",
        action="append",
        default=[],
        metavar="A|B|C",
        help="report a group when two or more supplied unit spellings occur, repeatable",
    )
    parser.add_argument("--json", action="store_true", help="write findings as JSON")
    args = parser.parse_args(args_list)

    findings: list[Finding] = []
    paths = iter_paths(args.paths)
    unit_groups = parse_unit_groups(args.unit_variants)
    ref_baseline = build_ref_baseline(args.ref) if (args.style_audit and args.ref) else None
    for path in paths:
        findings.extend(
            scan_file(
                path,
                unit_groups,
                args.count_dashes,
                args.style_audit,
                extra_terms=args.watch,
                ignore_terms=args.ignore,
                ref_baseline=ref_baseline,
            )
        )

    if args.json:
        print(json.dumps([asdict(item) for item in findings], ensure_ascii=False, indent=2))
    else:
        for item in findings:
            print(f"{item.path}:{item.line}:{item.column}: {item.kind}: {item.detail}")
        print(f"{len(findings)} finding(s) in {len(paths)} file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
