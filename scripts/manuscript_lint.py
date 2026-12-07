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
     unresolved placeholders & chat residue, mixed CJK/ASCII punctuation in
     English prose, micro-prefix symbol splits (ug/µg/μg), US/UK spelling
     mixes, Markdown table column mismatches, bidirectional Figure/Table
     numbering & sub-panel checks, bidirectional author-year citation vs.
     References checks (plus duplicate & letter-year gap checks), acronym
     used-before-defined checks, and heavy parenthetical overload.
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
  4. profile <refs...> [--section NAME] [--target DRAFT] [--guide GUIDE]
     [--venue NAME] [--article-type TYPE] [--out VENUE-PROFILE.md]
     [--write-config .manuscript_lint.json] [--write-baseline .manuscript_lint.baseline.json]
     [--force]:
     Extract a reusable per-section writing profile (per-paper and pooled
     sentence length, paragraph pacing, dash/paren/semicolon density,
     informational hedging/reporting rates, top connectors), full-paper venue
     format & submission snapshot (headings, captions, table notes, display/
     citation conventions, declarations), optional Target-vs-Benchmark
     contrastive deltas, fast mechanical .manuscript_lint.json, and optional
     cached baseline JSON. Re-running on an existing VENUE-PROFILE.md updates
     only the targeted section and format block while preserving other sections
     and manual qualitative notes unless --force is passed.
  5. compare <before> <after>:
     Deterministic post-edit fidelity gate across any supported carriers
     (including .docx <-> .md/.tex), checking numbers, citations, display refs,
     advisory shifts in negation/direction/modality, and candidate author style
     preferences from revision diffs.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import difflib
import json
from pathlib import Path
import re
import statistics
import sys
from typing import Iterable
import xml.etree.ElementTree as ET
import zipfile


TEXT_EXTENSIONS = {".md", ".qmd", ".rmd", ".txt", ".tex", ".rst", ".csv", ".tsv"}
WORD_EXTENSIONS = {".docx"}
PDF_EXTENSIONS = {".pdf"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | WORD_EXTENSIONS
REF_SUPPORTED_EXTENSIONS = SUPPORTED_EXTENSIONS | PDF_EXTENSIONS
UNSUPPORTED_CARRIER_EXTENSIONS = {".doc", ".odt", ".rtf"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
SKILL_ARTIFACT_NAMES = {
    "venue-profile.md", "style-profile.md", "author-voice.md",
    "manuscript-context.md", "manuscript-session-handoff.md",
}
REF_DIR_SKIP_NAMES = SKILL_ARTIFACT_NAMES | {
    "readme.md", "index.md", "changelog.md", "license.md", "skill.md",
    "agents.md", "task_manager.md", "project_context.md", "research_log.md",
}

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

LOCAL_PATH = re.compile(
    r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|\\\\|/(?:Users|home|mnt|tmp)/)[^<>\r\n\t ]+"
)
EQ_RESIDUE = re.compile(r"^\s*>\s*Eq\.\s*(?:\(\s*)?\d+", re.IGNORECASE)
DASH_RUN = re.compile(r"—+|--+")
TEX_DASH_RUN = re.compile(r"—+|(?<!\d)--+(?!\d)")
EM_DASH = re.compile(r"—")
INFORMAL_TILDE = re.compile(r"(?<![A-Za-z0-9~.])~\s*\d")

PLACEHOLDER_PATTERNS = [
    re.compile(
        r"\[[^\]]*(?:to be inserted|to be confirmed|to be added|insert\s+here|submission date|grant number|funding|email)[^\]]*\]",
        re.IGNORECASE,
    ),
    re.compile(r"\[[^\]]*(?:投稿前|待填入|待确认|待补充)[^\]]*\]"),
    re.compile(r"\b(?:TBD|TODO|FIXME|XXX)\b"),
    re.compile(r"(?<!\?)\?\?(?!\?)"),
    re.compile(r"\b(?:As requested,|Here is the revised|I have updated the manuscript)\b", re.IGNORECASE),
]

US_UK_PAIRS = [
    ("modeling", "modelling"),
    ("modeled", "modelled"),
    ("characterization", "characterisation"),
    ("mineralization", "mineralisation"),
    ("optimization", "optimisation"),
    ("analyze", "analyse"),
    ("analyzed", "analysed"),
    ("analyzing", "analysing"),
    ("sulfur", "sulphur"),
    ("sulfide", "sulphide"),
    ("sulfate", "sulphate"),
    ("color", "colour"),
    ("behavior", "behaviour"),
    ("vapor", "vapour"),
    ("center", "centre"),
    ("centered", "centred"),
    ("fiber", "fibre"),
    ("oxidized", "oxidised"),
    ("normalized", "normalised"),
]

# Standard cross-disciplinary parenthetical tokens always permitted even under --strict-parens.
STD_EN_EXACT = {
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "vol%", "area%", "wt%", "mol%", "at%",
    "SD", "SE", "CI", "IQR", "RMSE", "MAE",
    "p < 0.05", "p < 0.01", "p < 0.001",
}
STD_ZH_EXACT = {
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "vol%", "area%", "wt%", "mol%", "at%",
    "p < 0.05", "p < 0.01", "p < 0.001",
}

MANUFACTURER_HINT = re.compile(
    r"\b(?:Co\.,\s*Ltd\.|Inc\.|Corp\.|GmbH|AG|LLC|Instruments|Technologies|Analytical|Scientific)\b"
)

# Masking patterns (preserve newlines so line/column offsets remain exact)
FENCE_BLOCK = re.compile(r"(?ms)^([ \t]*)(`{3,}|~{3,})[^\n]*\n.*?^\1\2[ \t\r]*$")
DISPLAY_DOLLAR = re.compile(r"(?s)\$\$.*?\$\$")
DISPLAY_BRACKET = re.compile(r"(?s)\\\[.*?\\\]")
LATEX_MATH_ENV = re.compile(
    r"(?s)\\begin\{(equation\*?|align\*?|gather\*?|multline\*?|eqnarray\*?)\}.*?\\end\{\1\}"
)
LATEX_VERBATIM_ENV = re.compile(
    r"(?s)\\begin\{(verbatim\*?|lstlisting|minted)\}.*?\\end\{\1\}"
)
LATEX_TABLE_BIB_ENV = re.compile(
    r"(?s)\\begin\{(table\*?|tabular\*?|longtable|thebibliography)\}.*?\\end\{\1\}"
)
LATEX_COMMENT = re.compile(r"(?m)(?<!\\)%[^\n]*")
LATEX_META_CMD = re.compile(
    r"\\(?:documentclass|usepackage|includegraphics|bibliographystyle|bibliography|"
    r"newcommand|renewcommand|providecommand|hypersetup|geometry|input|include)"
    r"\*?(?:\[[^\]]*\])?(?:\{[^}]*\})+"
)
INLINE_DOLLAR = re.compile(r"(?<!\\)\$(?!\s)([^\n$]*?\S)(?<!\\)\$")
INLINE_PAREN_MATH = re.compile(r"\\\(.*?\\\)")
INLINE_CODE = re.compile(r"`[^`\n]+`")
LATEX_REF_CMD = re.compile(r"\\(?:cite[a-z]*|ref|eqref|autoref|cref|label)\*?(?:\[[^\]]*\])*\{[^}]*\}")
YEAR = r"(?:18|19|20)\d{2}[a-z]?"
YEARS = rf"{YEAR}(?:,\s*(?:{YEAR}|[a-z]\b))*"
SURNAME = r"(?:(?:de|van|von|der|la)\s+)*(?:[A-ZÀ-ÖØ-Þ][^\W\d_]+(?:[-’'][^\W\d_]+)*)"
AUTHOR = rf"(?:[A-Z]\.\s*)*{SURNAME}"
AUTHORS = rf"{AUTHOR}(?:\s+(?:(?:and|&)\s+{AUTHOR}|et\s+al\.))?"
DISPLAY_ID = r"[Ss]?\d+(?:[a-z]|\([a-z](?:[–-][a-z])?\))?"
DISPLAY_ITEM = (
    rf"(?i:(?:supplementary\s+)?(?:fig(?:ure)?s?|tables?|eq(?:uation)?s?)\.?\s*|图|表|式)"
    rf"(?:[（(]{DISPLAY_ID}[）)]|{DISPLAY_ID})(?:\s*(?:[,–-]|\band\b)\s*(?:{DISPLAY_ID}|[a-z]\b(?=\s*(?:[,;；.)）–-]|$))))*"
)
BARE_CITE_RE = re.compile(rf"\b({AUTHORS})(?:,\s*{YEARS}|\s*\({YEARS}\))")
BODY_DISPLAY_RE = re.compile(rf"(?<![A-Za-z]){DISPLAY_ITEM}(?:\s*(?:[;,；]|\band\b)\s*{DISPLAY_ITEM})*(?![A-Za-z0-9])")
NUMERIC_CITE_RE = re.compile(r"\[\s*\d+(?:\s*[,;–-]\s*\d+)*\s*\]")
CAPTION_RE = re.compile(r"^(?:\*{1,2})?(?:Table|Fig(?:ure)?\.?)\s+S?\d+[a-z]?(?:[.:](?:\*{1,2})?(?:\s|$)|\*{1,2}(?:\s|$)|$)", re.I)
AUTHOR_YEAR_CITE_RE = re.compile(
    r"\b([A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\-]+(?:\s+and\s+[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\-]+|\s+et\s+al\.)?)"
    r"(?:\s*,|\s*[（(])\s*((?:18|19|20)\d{2}[a-z]?(?:\s*,\s*(?:18|19|20)\d{2}[a-z]?)*)"
)
NON_AUTHOR_CAPS = {
    "january", "february", "march", "april", "may", "june", "july",
    "august", "september", "october", "november", "december",
    "table", "fig", "figure", "section", "zone", "phase", "stage",
    "sample", "core", "model", "case", "group", "year", "appendix",
    "in", "by", "from", "since", "between", "during", "after", "before",
}
NON_AUTHOR = "|".join(sorted(NON_AUTHOR_CAPS))
AUTHOR_DATE = rf"(?!(?i:{NON_AUTHOR})\b)(?:{SURNAME}\s+)?{AUTHORS}\s*,?\s+{YEARS}"
CITE_ITEM = rf"(?:{AUTHOR_DATE}|{DISPLAY_ITEM})"
PAREN_CITE_RE = re.compile(
    rf"[（(]\s*(?:(?:see(?: also)?|e\.g\.,?|cf\.)\s+)?"
    rf"{CITE_ITEM}(?:\s*[;；,]\s*{CITE_ITEM})*\s*[）)]"
)
TABLE_NOTE_RE = re.compile(r"^(?:\^\{[a-zA-Z0-9*†‡]+\}|\^[a-zA-Z0-9*†‡]+\^?\s+|\*?(?:Table\s+)?Notes?\*?\s*[:：])")
RUNIN_BOLD_LABEL_RE = re.compile(r"^\*\*([^*\n]{2,60}[:：])\*\*\s+\S")
INLINE_BOLD_RE = re.compile(r"\*\*([^*\n]{1,80})\*\*")
URL_TOKEN = re.compile(r"https?://\S+")

# Style-audit patterns (run on masked prose)
PAREN_EN = re.compile(r"\(([^()\n]{1,300})\)")
PAREN_ZH = re.compile(r"[（(]([^（）()\n]{1,300})[）)]")

ARROW_CHAIN = re.compile(r"(?:\b[A-Za-z0-9_.%-]+\b\s*(?:→|->|⇒)\s*){1,}\b[A-Za-z0-9_.%-]+\b")
FUNC_NOTATION = re.compile(r"\b[MP]\([A-Za-z0-9_]+\s*(?:→|->|,)\s*[A-Za-z0-9_]+\)")
SLASH_CHAIN = re.compile(r"\b[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+){2,}\b")

ABBREV_DOT = re.compile(
    r"\b(?:e\.g|i\.e|et al|Fig|Figs|Eq|Eqs|Ref|Refs|Tab|Dr|Prof|vs|etc|ca|cf|No|Vol|approx)\.",
    re.IGNORECASE,
)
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
    ("consistent with", r"\bconsistent with\b"),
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

# Tier-2 (common academic words; silent on isolated single use, surfaced via cluster or --ref excess)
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
    "ref", "math",
}
ZH_BOUNDARY_STOP = set("的了和与及或在为是对中上下前后也并将把被由向从以而但其这那所等")

# Compare fidelity-gate patterns
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])(?:\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+)?%?)")
LATEX_CITE_KEYS_RE = re.compile(r"\\cite[a-zA-Z*]*\s*(?:\[[^\]]*\]\s*)*\{([^}]*)\}")
DISPLAY_REF_RE = re.compile(rf"(?<![A-Za-z]){DISPLAY_ITEM}(?![A-Za-z0-9])")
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
    severity: str  # "error" or "warn"
    kind: str
    detail: str


def iter_paths(inputs: list[str], *, include_pdf: bool = False) -> list[Path]:
    allowed_exts = REF_SUPPORTED_EXTENSIONS if include_pdf else SUPPORTED_EXTENSIONS
    paths: set[Path] = set()
    for value in inputs or ["."]:
        candidate = Path(value)
        if candidate.is_file():
            paths.add(candidate)
        elif candidate.is_dir():
            for path in candidate.rglob("*"):
                if not path.is_file():
                    continue
                if any(part in SKIP_DIRS for part in path.parts):
                    continue
                if path.name.startswith("~$"):
                    continue
                if path.name.lower() in SKILL_ARTIFACT_NAMES:
                    continue
                if include_pdf and path.name.lower() in REF_DIR_SKIP_NAMES:
                    continue
                if path.suffix.lower() in allowed_exts:
                    paths.add(path)
    return sorted(paths)


def _docx_paragraph_text(p_elem: ET.Element) -> tuple[str, str]:
    """Return (text, style_val) for a Word <w:p> element, skipping deleted & field-code runs."""
    style_val = ""
    ppr = p_elem.find(f"{{{W_NS}}}pPr")
    if ppr is not None:
        pstyle = ppr.find(f"{{{W_NS}}}pStyle")
        if pstyle is not None:
            style_val = pstyle.attrib.get(f"{{{W_NS}}}val", "")

    parts: list[str] = []

    def walk(node: ET.Element) -> None:
        tag = node.tag
        if tag in {
            f"{{{W_NS}}}del",
            f"{{{W_NS}}}delText",
            f"{{{W_NS}}}instrText",
            f"{{{W_NS}}}fldData",
            f"{{{W_NS}}}proofErr",
            f"{{{W_NS}}}pPr",
            f"{{{W_NS}}}rPr",
        }:
            return
        if tag in {f"{{{M_NS}}}oMath", f"{{{M_NS}}}oMathPara"}:
            parts.append(" $MATH$ ")
            return
        if tag == f"{{{W_NS}}}t":
            if node.text:
                parts.append(node.text)
            return
        if tag == f"{{{W_NS}}}tab":
            parts.append(" ")
            return
        if tag in {f"{{{W_NS}}}br", f"{{{W_NS}}}cr"}:
            parts.append("\n")
            return
        if tag == f"{{{W_NS}}}noBreakHyphen":
            parts.append("-")
            return
        for child in node:
            walk(child)

    walk(p_elem)
    text = re.sub(r"[ \t]+", " ", "".join(parts)).strip()
    return text, style_val


def _format_docx_paragraph(text: str, style_val: str) -> str:
    if not text:
        return ""
    low_style = style_val.lower()
    low_text = text.strip().rstrip(":：").lower()
    if low_text in {"abstract", "摘要", "references", "参考文献", "figure captions", "图题"}:
        return text if text.startswith("#") else f"## {text}"
    if low_style == "title" and not text.startswith("#"):
        return f"# {text}"
    m_head = re.match(r"(?:heading|标题)\s*([1-6])$", low_style)
    if m_head and not text.startswith("#"):
        level = int(m_head.group(1))
        return f"{'#' * level} {text}"
    return text


def _extract_docx_text(path: Path) -> tuple[str, str | None]:
    """Read-only extraction of paragraphs, tables, footnotes, and endnotes from a .docx file."""
    try:
        with zipfile.ZipFile(path, "r") as zf:
            if "word/document.xml" not in zf.namelist():
                return "", "invalid .docx archive: missing word/document.xml"
            doc_root = ET.fromstring(zf.read("word/document.xml"))
            blocks: list[str] = []
            body = doc_root.find(f"{{{W_NS}}}body")
            if body is not None:
                for child in body:
                    if child.tag == f"{{{W_NS}}}p":
                        ptext, style_val = _docx_paragraph_text(child)
                        formatted = _format_docx_paragraph(ptext, style_val)
                        if formatted:
                            blocks.append(formatted)
                    elif child.tag == f"{{{W_NS}}}tbl":
                        tbl_lines: list[str] = []
                        for tr in child.findall(f"{{{W_NS}}}tr"):
                            cells: list[str] = []
                            for tc in tr.findall(f"{{{W_NS}}}tc"):
                                cell_parts = [
                                    _docx_paragraph_text(p)[0]
                                    for p in tc.findall(f"{{{W_NS}}}p")
                                ]
                                cell_txt = " ".join(part for part in cell_parts if part).replace("|", "/")
                                cells.append(cell_txt)
                            if cells:
                                tbl_lines.append("| " + " | ".join(cells) + " |")
                        if tbl_lines:
                            blocks.append("\n".join(tbl_lines))

            for part_name, tag_name, heading in (
                ("word/footnotes.xml", f"{{{W_NS}}}footnote", "## Footnotes"),
                ("word/endnotes.xml", f"{{{W_NS}}}endnote", "## Endnotes"),
            ):
                if part_name not in zf.namelist():
                    continue
                notes_root = ET.fromstring(zf.read(part_name))
                note_lines: list[str] = []
                for note in notes_root.findall(tag_name):
                    ntype = note.attrib.get(f"{{{W_NS}}}type", "")
                    nid = note.attrib.get(f"{{{W_NS}}}id", "")
                    if ntype in {"separator", "continuationSeparator"} or nid in {"-1", "0"}:
                        continue
                    paras = [_docx_paragraph_text(p)[0] for p in note.findall(f"{{{W_NS}}}p")]
                    joined = " ".join(p for p in paras if p)
                    if joined:
                        note_lines.append(joined)
                if note_lines:
                    blocks.append(heading)
                    blocks.extend(note_lines)

            return "\n\n".join(blocks), None
    except (zipfile.BadZipFile, ET.ParseError, KeyError, OSError) as exc:
        return "", f"cannot read .docx carrier: {exc}"


_ROMAN_NUM_PAT = r"(?:I|II|III|IV|V|VI|VII|VIII|IX|X|XI|XII)"
_ZH_NUM_PAT = r"[一二三四五六七八九十]+"
PDF_KNOWN_SECTION_RE = re.compile(
    rf"^(?:(?:\d+(?:\.\d+)*\.?|[A-H]\.|{_ROMAN_NUM_PAT}\.|第\s*[0-9{_ZH_NUM_PAT[1:-1]}]+\s*[章节部分]|{_ZH_NUM_PAT}[、.．])\s*)?"
    r"(?:Abstract|Introduction|Background|Geological\s+background|Related\s+work|Literature\s+review|Theoretical\s+framework|"
    r"Materials?\s+and\s+methods?|Methodology|Online\s+methods?|Methods?|Experimental(?:\s+(?:setup|procedures?|methodology|methods?))?|"
    r"Evaluation|Results?(?:\s+(?:and|&)\s+discussion)?|Discussion(?:\s+and\s+conclusions?)?|"
    r"Conclusions?|Summary|Acknowledgements?|Acknowledgments?|References|Bibliography|"
    r"Extended\s+data|Supplementary\s+(?:information|materials?|notes?|methods?)|"
    r"CRediT(?:\s+authorship\s+contribution\s+statement)?|Declaration\s+of\s+competing\s+interests?|Competing\s+interests?|"
    r"Data\s+availability|Code\s+availability|Ethics\s+statement|Funding|Figure\s+(?:captions|legends)|"
    r"摘要|引言|绪论|前言|背景|研究背景|文献综述|理论基础|材料与方法|研究方法|实验方法|实验设计|试验方法|方法|"
    r"结果与分析|结果与讨论|分析与讨论|结果|讨论|结论与展望|结论|结语|致谢|基金项目|作者贡献|利益冲突|数据可用性|参考文献|图题|图表说明)[:：.]?$",
    re.IGNORECASE,
)
PDF_NUMBERED_HEADING_RE = re.compile(r"^([1-9]\d?(?:\.[1-9]\d?)*)\.?\s+([A-Z\u4e00-\u9fff][^\n]{1,100})$")
PDF_ROMAN_HEADING_RE = re.compile(rf"^({_ROMAN_NUM_PAT})\.\s+([A-Z\u4e00-\u9fff][^\n]{{1,100}})$")
PDF_LETTER_SUBHEADING_RE = re.compile(r"^([A-H])\.\s+([A-Z][^\n]{1,100})$")
PDF_ZH_HEADING_RE = re.compile(rf"^(?:({_ZH_NUM_PAT})[、．.]\s*|(?:（|\()({_ZH_NUM_PAT})(?:）|\))\s*|(第\s*[0-9一二三四五六七八九十]+\s*[章节部分])\s+)([\u4e00-\u9fffA-Za-z][^\n]{{1,60}})$")
_ZH_CLASSIFIER_START_RE = re.compile(r"^(?:个|种|次|组|条|项|年|月|日|天|小时|分钟|秒|倍|篇|页|章|节|例|株|名|位|类|家|所)")
PDF_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"})


def _normalize_heading_spaces(text: str) -> str:
    s = re.sub(r"[\s\u3000]+", " ", text).strip()
    if re.fullmatch(r"(?:[A-Za-z]\s+){3,}[A-Za-z]", s):
        s = s.replace(" ", "").title()
    return re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", s)


def _format_pdf_heading(text: str, max_size: float, is_bold: bool, body_size: float) -> str | None:
    s = _normalize_heading_spaces(text)
    if not s or len(s) > 160 or s.endswith((",", ";", "，", "；")) or "~" in s or "=" in s:
        return None
    words = s.split()
    if len(words) > 18:
        return None
    if s[0].isdigit() and not PDF_NUMBERED_HEADING_RE.fullmatch(s):
        return None

    m_roman = PDF_ROMAN_HEADING_RE.match(s)
    if m_roman:
        title_part = m_roman.group(2).strip()
        if (
            not title_part.endswith((".", "。", ",", ";", "，", "；"))
            and not re.search(r"\b(?:of|in|to|the|and|or|a|an)$", title_part, re.I)
            and len(words) <= 12
            and (
                PDF_KNOWN_SECTION_RE.match(title_part)
                or title_part.isupper()
                or is_bold
                or max_size >= body_size * 1.03
                or (2 <= len(title_part.split()) <= 8 and "," not in title_part)
            )
        ):
            return f"## {s}"
        return None

    m_letter = PDF_LETTER_SUBHEADING_RE.match(s)
    if m_letter:
        title_part = m_letter.group(2).strip()
        if (
            len(words) <= 8
            and "," not in title_part
            and not title_part.endswith((".", ",", ";"))
            and not re.search(r"\b(?:of|in|to|the|and|or|a|an)$", title_part, re.I)
            and (len(title_part.split()) >= 2 or bool(PDF_KNOWN_SECTION_RE.match(title_part)))
            and (is_bold or max_size >= body_size * 1.03 or bool(PDF_KNOWN_SECTION_RE.match(title_part)))
        ):
            return f"### {s}"
        return None

    m_zh = PDF_ZH_HEADING_RE.match(s)
    if m_zh:
        sub_num, title_part = m_zh.group(2), m_zh.group(4).strip()
        if not title_part.endswith(("。", "，", "；", "！", "？", ".", ",", ";")) and (
            is_bold
            or max_size >= body_size * 1.03
            or PDF_KNOWN_SECTION_RE.match(title_part)
            or (len(title_part) <= 22 and not re.search(r"[。，；！？,.;?!]", title_part))
        ):
            return f"{'###' if sub_num else '##'} {s}"
        return None

    m_num = PDF_NUMBERED_HEADING_RE.match(s)
    if m_num:
        num_part, title_part = m_num.group(1), m_num.group(2).strip()
        if "." not in num_part and int(num_part) >= 10 and not s.startswith(num_part + "."):
            return None
        if re.search(r"\b(?:of|in|to|the|and|or|a|an)$", title_part, re.I):
            return None
        if title_part.endswith((".", "。")) and not PDF_KNOWN_SECTION_RE.match(s):
            return None
        is_cjk_title = bool(re.match(r"[\u4e00-\u9fff]", title_part)) and len(title_part) <= 24 and not re.search(
            r"[。，；！？,.;?!、]", title_part
        ) and not _ZH_CLASSIFIER_START_RE.match(title_part)
        is_subsection = "." in num_part and all(len(n) == 1 for n in num_part.split(".")) and len(words) <= 12
        numbered_title = s.startswith(num_part + ". ") and len(words) <= 9 and not re.search(r"[.;?!]", title_part)
        if not (numbered_title or is_subsection or is_cjk_title or is_bold or max_size >= body_size * 1.04 or PDF_KNOWN_SECTION_RE.match(s)):
            return None
        # Reject single-number affiliation / numbered-list prose items
        if "." not in num_part and not PDF_KNOWN_SECTION_RE.match(s) and not is_cjk_title and not (is_bold or max_size >= body_size * 1.04) and len(words) > 7:
            return None
        level = 2 if "." not in num_part else min(4, 2 + num_part.count("."))
        return f"{'#' * level} {s}"

    if not re.match(r"^[A-Z\u4e00-\u9fff]", s) or s.endswith((".", "。")):
        return None
    if PDF_KNOWN_SECTION_RE.match(s) and (is_bold or max_size >= body_size * 1.02 or len(words) <= 4):
        return f"## {s}"
    return None


def _join_pdf_lines(lines_text: list[str]) -> str:
    out = ""
    for raw in lines_text:
        part = raw.replace("\xad", "").strip()
        raw_clean = raw.strip()
        if not part:
            continue
        if not out:
            out = raw_clean
            continue
        if re.search(r"[A-Za-z][-\xad]$", out) and re.match(r"^[a-z]", part):
            out = out[:-1] + raw_clean
        elif re.search(r"[\u4e00-\u9fff]$", out) and re.match(r"^[\u4e00-\u9fff]", part):
            out += raw_clean
        else:
            out += " " + raw_clean
    return out.replace("\xad", "").translate(PDF_LIGATURES)


def _pdf_table_row(text: str) -> bool:
    cells = text.split()
    numeric = sum(bool(re.fullmatch(r"[±<>−–-]?(?:\d+(?:\.\d+)?%?|[-–])", c)) for c in cells)
    return numeric >= 3 and numeric >= len(cells) / 3


def _without_pdf_table_rows(blocks: list[str]) -> list[str]:
    """Drop compact cell runs next to a table label only when numeric rows corroborate them."""
    kept = []
    i = 0
    while i < len(blocks):
        caption = blocks[i]
        kept.append(caption)
        i += 1
        if not (CAPTION_RE.match(caption) and caption.lower().startswith("table")):
            continue
        j = i
        found_row = False
        while j < len(blocks):
            candidate = blocks[j]
            row = _pdf_table_row(candidate)
            # A superscript, an abbreviated cell value, or a wrapped column label
            # may contain periods. A sentence plus a prose-length span ends the run.
            sentence = re.search(r"[a-z]{2}[.!?](?:$|\s)|[。！？]", candidate)
            if candidate.startswith("#") or CAPTION_RE.match(candidate) or (
                not row and (sentence or len(candidate.split()) > 48)
            ):
                break
            found_row |= row
            j += 1
        if found_row:
            i = j
    return kept


def _order_pdf_blocks(blocks: list[dict], page_w: float) -> list[dict]:
    """Order PDF text blocks for single- or two-column academic layouts."""
    if len(blocks) <= 1 or page_w <= 0:
        ordered_small = sorted(blocks, key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))
        for b in ordered_small:
            b["col"] = "full"
        return ordered_small

    mid = page_w * 0.5
    left: list[dict] = []
    right: list[dict] = []
    full: list[dict] = []
    for b in blocks:
        x0, x1 = b["x0"], b["x1"]
        cx = 0.5 * (x0 + x1)
        width = x1 - x0
        if width > page_w * 0.54 and x0 < page_w * 0.42 and x1 > page_w * 0.58:
            full.append(b)
        elif cx <= mid and x1 <= page_w * 0.58:
            left.append(b)
        elif cx > mid and x0 >= page_w * 0.42:
            right.append(b)
        else:
            full.append(b)

    if left and right and any(a["y0"] < b["y1"] and b["y0"] < a["y1"] for a in left for b in right):
        dividers = sorted(b["y0"] for b in full)
        for group, col in ((left, "left"), (right, "right"), (full, "full")):
            for b in group:
                b["col"] = col
        return sorted(blocks, key=lambda b: (
            sum(y < b["y0"] for y in dividers), {"left": 0, "right": 1, "full": 2}[b["col"]],
            b["y0"], b["x0"],
        ))

    ordered = sorted(blocks, key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))
    for b in ordered:
        b["col"] = "full"
    return ordered


def _extract_pdf_text(path: Path) -> tuple[str, str | None, str | None]:
    """Read-only layout-aware extraction from academic PDFs (pymupdf preferred, pypdf fallback)."""
    try:
        import pymupdf  # type: ignore[import-not-found]
    except ImportError:
        pymupdf = None  # type: ignore[assignment]

    if pymupdf is not None:
        try:
            doc = pymupdf.open(str(path))
        except (OSError, RuntimeError, ValueError) as exc:
            return "", f"cannot read .pdf carrier: {exc}", "pymupdf"

        pages_data: list[tuple[float, float, list[dict]]] = []
        font_weights: Counter[float] = Counter()
        margin_freq: Counter[str] = Counter()

        try:
            for page in doc:
                pw = float(page.rect.width)
                ph = float(page.rect.height)
                raw_dict = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)
                page_blocks: list[dict] = []
                for blk in raw_dict.get("blocks", []):
                    if blk.get("type") != 0:
                        continue
                    lines_out: list[dict] = []
                    for ln in blk.get("lines", []):
                        spans = ln.get("spans", [])
                        txt_parts: list[str] = []
                        max_sz = 0.0
                        bold_chars = 0
                        total_chars = 0
                        for sp in spans:
                            stxt = sp.get("text", "")
                            if not stxt:
                                continue
                            txt_parts.append(stxt)
                            sz = round(float(sp.get("size", 10.0)), 1)
                            max_sz = max(max_sz, sz)
                            nch = len(stxt.strip())
                            total_chars += nch
                            if int(sp.get("flags", 0)) & 16:
                                bold_chars += nch
                            if ph > 0 and ph * 0.08 <= ln["bbox"][1] <= ph * 0.92:
                                font_weights[sz] += nch
                        line_txt = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", "".join(txt_parts))
                        line_txt = re.sub(r"[ \t]+", " ", line_txt).strip()
                        if not line_txt or re.fullmatch(r"[#*•·]+", line_txt):
                            continue
                        if line_txt.startswith("#"):
                            line_txt = line_txt.lstrip("#").strip()
                            if not line_txt:
                                continue
                        x0, y0, x1, y1 = [float(v) for v in ln["bbox"]]
                        # Skip isolated margin line numbers
                        if re.fullmatch(r"\d{1,4}", line_txt) and (x1 < pw * 0.14 or x0 > pw * 0.86):
                            continue
                        lines_out.append({
                            "text": line_txt,
                            "x0": x0,
                            "y0": y0,
                            "x1": x1,
                            "y1": y1,
                            "size": max_sz or 10.0,
                            "bold": (bold_chars * 2 >= max(total_chars, 1)),
                        })
                    if not lines_out:
                        continue
                    bx0 = min(l["x0"] for l in lines_out)
                    by0 = min(l["y0"] for l in lines_out)
                    bx1 = max(l["x1"] for l in lines_out)
                    by1 = max(l["y1"] for l in lines_out)
                    joined_blk = " ".join(l["text"] for l in lines_out)
                    if ph > 0 and (by0 < ph * 0.085 or by1 > ph * 0.915) and len(joined_blk) <= 140:
                        norm_hdr = re.sub(r"\d+", "#", joined_blk.lower()).strip()
                        margin_freq[norm_hdr] += 1
                    page_blocks.append({"x0": bx0, "y0": by0, "x1": bx1, "y1": by1, "lines": lines_out})
                pages_data.append((pw, ph, page_blocks))
        except (OSError, RuntimeError, ValueError) as exc:
            return "", f"cannot extract .pdf text: {exc}", "pymupdf"
        finally:
            doc.close()

        body_size = font_weights.most_common(1)[0][0] if font_weights else 10.0
        blocks_out: list[str] = []

        for pw, ph, page_blocks in pages_data:
            kept_blocks: list[dict] = []
            for b in page_blocks:
                joined_blk = " ".join(l["text"] for l in b["lines"])
                norm_hdr = re.sub(r"\d+", "#", joined_blk.lower()).strip()
                if re.fullmatch(r"(?:page\s*)?\d{1,3}", joined_blk, re.IGNORECASE):
                    continue
                in_edge_margin = ph > 0 and (b["y0"] < ph * 0.065 or b["y1"] > ph * 0.935)
                if in_edge_margin and len(joined_blk) <= 120 and not PDF_KNOWN_SECTION_RE.match(joined_blk):
                    continue
                if ph > 0 and (b["y0"] < ph * 0.09 or b["y1"] > ph * 0.91) and margin_freq[norm_hdr] >= 2 and len(joined_blk) <= 140:
                    continue
                kept_blocks.append(b)

            ordered = _order_pdf_blocks(kept_blocks, pw)
            col_bounds: dict[str, tuple[float, float]] = {}
            for col_name in {b["col"] for b in ordered}:
                col_lines = [
                    l for b in ordered if b["col"] == col_name for l in b["lines"]
                    if l["size"] >= body_size * 0.85
                ]
                if col_lines:
                    col_bounds[col_name] = (
                        min(l["x0"] for l in col_lines),
                        max(l["x1"] for l in col_lines),
                    )

            for blk in ordered:
                lines = blk["lines"]
                col_x0, col_x1 = col_bounds.get(blk["col"], (blk["x0"], blk["x1"]))
                steps = [
                    lines[i]["y0"] - lines[i - 1]["y0"]
                    for i in range(1, len(lines))
                    if 0 < lines[i]["y0"] - lines[i - 1]["y0"] < body_size * 3.0
                ]
                med_step = statistics.median(steps) if steps else body_size * 1.25

                para_buf: list[str] = []
                prev_ln: dict | None = None
                for ln in lines:
                    heading = _format_pdf_heading(ln["text"], ln["size"], ln["bold"], body_size)
                    if heading:
                        if para_buf:
                            blocks_out.append(_join_pdf_lines(para_buf))
                            para_buf = []
                        blocks_out.append(heading)
                        prev_ln = None
                        continue

                    m_inline_abs = re.match(r"^Abstract[:：]?\s+([A-Z].*)$", ln["text"]) if not para_buf else None
                    if m_inline_abs:
                        blocks_out.append("## Abstract")
                        para_buf.append(m_inline_abs.group(1))
                        prev_ln = ln
                        continue

                    if prev_ln is not None and para_buf:
                        v_gap = ln["y0"] - prev_ln["y0"]
                        indented = (ln["x0"] - col_x0) >= 6.0 and bool(re.search(r"[.!?。！？\"”)]$", prev_ln["text"]))
                        short_prev = (col_x1 - prev_ln["x1"]) >= 28.0 and bool(re.search(r"[.!?。！？]$", prev_ln["text"]))
                        if v_gap > max(med_step * 1.45, body_size * 1.8) or indented or short_prev:
                            blocks_out.append(_join_pdf_lines(para_buf))
                            para_buf = []
                    para_buf.append(ln["text"])
                    prev_ln = ln

                if para_buf:
                    blocks_out.append(_join_pdf_lines(para_buf))

        # Merge paragraphs broken cleanly across column or page boundaries
        merged: list[str] = []
        caption_start_re = re.compile(r"^(?:Fig(?:ure)?\.?|Table|Scheme|Plate)\s*S?\d+", re.IGNORECASE)
        open_tail_re = re.compile(r"(?:[,;(\-–]|(?:\b(?:and|or|of|in|to|for|with|by|from|as|at|the|a|an|that|which|where|when|while)))$", re.IGNORECASE)
        for blk in blocks_out:
            s = blk.strip()
            if not s:
                continue
            prev_is_cap = bool(merged) and bool(caption_start_re.match(merged[-1]))
            can_merge = (
                bool(merged)
                and not merged[-1].startswith("#")
                and not _pdf_table_row(s)
                and not s.startswith("#")
                and not caption_start_re.match(s)
                and not re.search(r"[.!?。！？:：\"”\]]$", merged[-1])
                and (
                    prev_is_cap
                    or bool(re.match(r"^(?:[a-z(,;)]|[\u4e00-\u9fff])", s))
                    or bool(open_tail_re.search(merged[-1]))
                )
            )
            if can_merge:
                if re.search(r"[A-Za-z][-\xad]$", merged[-1]) and re.match(r"^[a-z]", s):
                    merged[-1] = merged[-1][:-1] + s
                elif re.search(r"[\u4e00-\u9fff]$", merged[-1]) and re.match(r"^[\u4e00-\u9fff]", s):
                    merged[-1] += s
                else:
                    merged[-1] += " " + s
            else:
                merged.append(s)

        return "\n\n".join(_without_pdf_table_rows(merged)), None, "pymupdf"

    try:
        import pypdf  # type: ignore[import-not-found]
    except ImportError:
        return "", "cannot read .pdf carrier: install 'pymupdf' or 'pypdf'", None

    try:
        reader = pypdf.PdfReader(str(path))
        raw_pages = [page.extract_text() or "" for page in reader.pages]
    except (OSError, ValueError, RuntimeError, pypdf.errors.PdfReadError) as exc:
        return "", f"cannot read .pdf carrier: {exc}", "pypdf"
    return _reflow_pdf_pages(raw_pages), None, "pypdf"


def _reflow_pdf_pages(pages: list[str]) -> str:
    """Keep hard boundaries where plain extraction supplies evidence for them."""
    page_lines = [[line.strip() for line in p.splitlines()] for p in pages]
    edges = Counter(line for lines in page_lines for line in set(lines[:2] + lines[-2:]) if line)
    blocks: list[str] = []
    pending: list[str] = []

    def flush():
        if pending:
            blocks.append(_join_pdf_lines(pending))
            pending.clear()

    for lines in page_lines:
        widths = [len(line) for line in lines if len(line) >= 25]
        usual_width = statistics.median(widths) if widths else 0
        # Remove trailing review line numbers only with a run of consecutive labels.
        labels = [re.search(r"(?:^|\s)(\d{1,4})$", line) for line in lines]
        numbered = [int(m[1]) for m in labels if m]
        numbered_page = sum(b == a + 1 for a, b in zip(numbered, numbered[1:])) >= max(3, len(numbered) * .6)
        for i, line in enumerate(lines):
            edge = i < 2 or i >= len(lines) - 2
            if edge and (line.isdigit() or (edges[line] >= 2 and not PDF_KNOWN_SECTION_RE.fullmatch(line))):
                continue
            if numbered_page and labels[i]:
                line = line[:labels[i].start()].rstrip()
            heading = _format_pdf_heading(line, 10, False, 10)
            paragraph_end = pending and (
                len(pending[-1]) < usual_width * .78 or CAPTION_RE.match(pending[0])
            ) and re.search(r"[.!?。！？]$", pending[-1]) and line[:1].isupper()
            if _pdf_table_row(line):
                flush()
                blocks.append(line)
                continue
            if heading or not line or CAPTION_RE.match(line) or paragraph_end:
                flush()
                if heading:
                    blocks.append(heading)
                    continue
            if line:
                pending.append(line)
    flush()
    return "\n\n".join(_without_pdf_table_rows(blocks))


def _read_carrier(path: Path) -> tuple[str, str | None, str | None]:
    suffix = path.suffix.lower()
    if suffix in WORD_EXTENSIONS:
        return (*_extract_docx_text(path), "docx")
    if suffix in PDF_EXTENSIONS:
        return _extract_pdf_text(path)
    if suffix in UNSUPPORTED_CARRIER_EXTENSIONS:
        return "", (
            f"unsupported binary/external carrier '{suffix}'; "
            "convert or export to .docx, .md, .tex, or .txt to scan"
        ), None
    try:
        data = path.read_bytes()
    except OSError as exc:
        return "", str(exc), None
    try:
        return data.decode("utf-8-sig"), None, "text"
    except UnicodeDecodeError:
        return data.decode("utf-8-sig", errors="replace"), "encoding: file is not valid UTF-8", "text"


def read_text(path: Path) -> tuple[str, str | None]:
    text, err, _ = _read_carrier(path)
    return text, err


def add_line_finding(
    findings: list[Finding],
    path: Path,
    line_number: int,
    kind: str,
    detail: str,
    column: int = 1,
    severity: str = "error",
) -> None:
    findings.append(Finding(str(path), line_number, column, severity, kind, detail))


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

    for pattern in (LATEX_REF_CMD, PAREN_CITE_RE, NUMERIC_CITE_RE, BODY_DISPLAY_RE):
        masked = pattern.sub(_blank_preserving_newlines, masked)
    masked = BARE_CITE_RE.sub(_mask_bare_citation, masked)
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
            r"^#{1,6}\s+(?:FIGURE CAPTIONS|FIGURE LEGENDS|图题|图表说明)[:：]?$", stripped, re.IGNORECASE
        ):
            cap_idx = i
    return ref_idx, cap_idx


def extract_abstract(text: str) -> tuple[str | None, int]:
    """Return (abstract_text, start_line_1based)."""
    m = re.search(
        r"^#{1,3}\s+(?:Abstract|摘[\s\u3000]*要)\s*\n+(.+?)(?=\n+(?:\*\*)?(?:Keywords|Key\s*words|关键词)|\n+#{1,3}\s|\Z)",
        text,
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    if not m:
        m = re.search(
            r"\\begin\{abstract\}\s*\n?(.+?)\\end\{abstract\}",
            text,
            re.DOTALL,
        )
    if not m:
        return None, 1
    body = re.sub(
        r"^(?:\*\*)?(?:Keywords|Key\s*words|关键词)(?:\*\*)?[:：]?[^\n]*(?:\n|$)",
        "",
        m.group(1).strip(),
        flags=re.IGNORECASE | re.MULTILINE,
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
    for idx in range(len(lines)):
        raw_line = raw_lines[idx].strip()
        if CAPTION_RE.match(raw_line) or TABLE_NOTE_RE.match(raw_line):
            in_caption = True
        elif not raw_line or raw_line.startswith(("#", "|")) or not lines[idx].strip():
            in_caption = False
        in_cap = cap_idx is not None and (cap_idx <= idx < cap_end)
        is_meta = _is_header_or_meta_line(raw_lines[idx]) if idx < len(raw_lines) else False
        if idx in decl_indices or (ref_idx <= idx < ref_end) or in_cap or is_meta or in_caption:
            lines[idx] = re.sub(r"[^\r\n]", " ", lines[idx])
    return "".join(lines)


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
        return 0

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
    for i, line in enumerate(lines[:body_end]):
        if re.match(r"^##\s+1\.", line.strip()) or re.match(r"^\\section\*?\{1\.?", line.strip()):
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


EN_WORD = re.compile(r"[A-Za-z]+(?:[-'][A-Za-z]+)*")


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


def _extract_section_with_lines(
    text: str, section_query: str, is_tex: bool = False
) -> tuple[str, list[str], set[int], bool]:
    """Extract lines and 1-based line numbers belonging to headings matching section_query.

    Returns (section_text, matched_headings, matched_line_numbers, has_any_section_heading).
    """
    q = section_query.strip().lower()
    if not q:
        return text, [], set(range(1, len(text.splitlines()) + 1)), False
    lines = text.splitlines()
    collected: list[str] = []
    matched: list[str] = []
    line_nums: set[int] = set()
    active_level: int | None = None
    has_any_heading = False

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
                has_any_heading = True
                cmd, raw_title = m.group(1), m.group(2).strip()
                level = 1 + cmd.count("sub")
                title_plain = _strip_section_number(raw_title).lower()
                if active_level is not None and level <= active_level:
                    active_level = None
                if active_level is None and q in title_plain:
                    active_level = level
                    matched.append(raw_title)
                    collected.append(line)
                    line_nums.add(idx)
                    continue
            if active_level is not None:
                collected.append(line)
                line_nums.add(idx)
        return "\n".join(collected), matched, line_nums, has_any_heading

    md_head_re = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        heading = stripped if stripped.startswith("#") else _format_pdf_heading(stripped, 10, False, 10)
        m = md_head_re.match(heading or "")
        if m:
            level = len(m.group(1))
            raw_title = m.group(2).strip()
            title_plain = _strip_section_number(raw_title).lower()
            is_back_matter = title_plain in {"references", "参考文献", "figure captions", "图题"} or _is_declaration_heading(line.strip())
            if not is_back_matter and level >= 2:
                has_any_heading = True
            if active_level is not None and (level <= active_level or is_back_matter):
                active_level = None
            if active_level is None and not is_back_matter and q in title_plain:
                active_level = level
                matched.append(raw_title)
                collected.append(heading)
                line_nums.add(idx)
                continue
        if active_level is not None:
            collected.append(heading if m else line)
            line_nums.add(idx)

    return "\n".join(collected), matched, line_nums, has_any_heading


def _extract_section_text(text: str, section_query: str, is_tex: bool = False) -> tuple[str, list[str]]:
    """Extract lines belonging to headings matching section_query from Markdown, DOCX-MD, or LaTeX."""
    sec_text, matched, _, _ = _extract_section_with_lines(text, section_query, is_tex=is_tex)
    return sec_text, matched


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


def _mask_for_style(raw_text: str, is_tex: bool = False) -> tuple[str, bool]:
    raw_lines = raw_text.splitlines()
    ref_idx, cap_idx = split_sections(raw_lines)
    prose_masked = mask_prose(raw_text, mask_headings_and_quotes=True, is_tex=is_tex)
    style_masked = _mask_non_prose_sections(prose_masked, raw_lines, ref_idx, cap_idx=cap_idx)
    cjk_doc = is_cjk_dominant(style_masked or raw_text)
    return style_masked, cjk_doc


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


def _strip_standard_parens(para: str, cjk_doc: bool, allowed_parens: set[str] | None = None) -> str:
    """Blank out standard parentheticals (display/stat/cite) before counting prose semicolons."""
    def _repl(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        if is_standard_paren(inner, para, cjk_doc, allowed_parens):
            return " " * len(match.group(0))
        return match.group(0)
    return PAREN_ZH.sub(_repl, para)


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


def _normalize_plain_headings(text: str, *, is_tex: bool) -> str:
    if is_tex:
        return text
    return "\n".join(
        line if line.lstrip().startswith("#") else (_format_pdf_heading(line, 10, False, 10) or line)
        for line in text.splitlines()
    )


def _profile_source(
    path: Path, section: str | None, allowed_parens: set[str] | None = None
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
    text, error, source["backend"] = _read_carrier(path)
    if error or not text.strip():
        source["reason"] = error or "no extractable text"
        return source, "", None
    is_tex = path.suffix.lower() == ".tex"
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
        text, source["matched_headings"] = _extract_section_text(text, section, is_tex)
        if not source["matched_headings"]:
            source["reason"] = f"no section matching {section!r}"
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


_NUMERIC_BRACKET_CITE_RE = re.compile(r"(?<!\^)\[\s*\d+(?:\s*[-–,]\s*\d+)*\s*\](?!\()")
_CAPTION_SAMPLE_RE = re.compile(
    r"^(?:\*\*)?(Fig(?:ure)?\.?|Table|图|表)\s*S?\d+(?:\s*([.:：|]))?(?:\*\*)?(\s+\S.*)",
    re.IGNORECASE,
)
_TABLE_NOTE_LINE_RE = re.compile(
    r"^(?:\^\{[a-zA-Z0-9*†‡]+\}|\^[a-zA-Z0-9*†‡]+\s+|\*?(?:Table\s+)?Notes?\*?\s*[:：]|Abbreviations?\s*[:：]|\*?(?:注|表注|说明)\*?\s*[:：]|\*?(?:缩略语|缩写)\*?\s*[:：])\s*\S",
    re.IGNORECASE,
)
_PDF_SUPERSCRIPT_NOTE_RE = re.compile(
    r"^[a-f*†‡]\s+[A-Z][a-z]{2,}.*\b(?i:determined|measured|reported|below detection|not detected|n\.d\.|mean|SD|abbreviat|standard|analytical|total)\b"
)
_POST_REF_METHOD_RE = re.compile(
    r"^(?:online\s+)?methods?$|^materials?\s+and\s+methods?$|^experimental(?:\s+(?:setup|procedures?|methods?))?$",
    re.IGNORECASE,
)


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
        if m_hl_ch:
            hl_parts.append(f"<= {m_hl_ch.group(1)} chars/bullet")
        rules["highlights"] = ", ".join(hl_parts)
        notes.append(f"Highlights: {rules['highlights']}")

    if re.search(r"\bdouble[- ]?(?:blind(?:ed)?|anonymi[sz]ed)\b|双盲|匿名审稿", collapsed, re.IGNORECASE):
        rules["blinding"] = "double-blind"
        notes.append("Review model: double-blind / double-anonymized")
    elif re.search(r"\bsingle[- ]?(?:blind(?:ed)?|anonymi[sz]ed)\b|单盲", collapsed, re.IGNORECASE):
        rules["blinding"] = "single-blind"
        notes.append("Review model: single-blind / single-anonymized")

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

    decl_hits: list[str] = []
    for label, pat in (
        ("CRediT", r"\bCRediT\b|author\s+contributions?|作者贡献"),
        ("Competing interest", r"competing\s+interests?|conflict\s+of\s+interest|利益冲突"),
        ("Data availability", r"data\s+availability|数据可用性?"),
        ("Generative AI declaration", r"generative\s+ai|ai[- ]assisted\s+technologies|生成式\s*AI|人工智能辅助"),
        ("Ethics statement", r"\bethics\s+(?:statement|approval|declaration)\b|ethical\s+approval|伦理审批|伦理声明"),
        ("TOC Graphic / Graphical Abstract", r"\bTOC\s+graphic\b|\btable\s+of\s+contents\s+graphic\b|\bgraphical\s+abstract\b|图文摘要"),
        ("Acknowledgements", r"acknowledgements?|致谢"),
        ("Funding", r"\bfunding\b|基金资助|资助项目"),
    ):
        if re.search(pat, collapsed, re.IGNORECASE):
            decl_hits.append(label)
    if decl_hits:
        rules["required_declarations"] = decl_hits
        notes.append(f"Declarations mentioned: {', '.join(decl_hits)}")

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
        abs_en, abs_zh = _prose_scale(abs_text)
        abs_words = abs_zh if is_cjk_dominant(abs_text) else abs_en
    else:
        abs_words = None
    body_en, body_zh = _prose_scale(mask_prose(body_raw, mask_headings_and_quotes=True, is_tex=is_tex))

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

    author_year_cites = sum(_extract_citations(cm_body).values())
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
    for _, pchunk in paras:
        body_lines = [ln for ln in pchunk.splitlines() if not ln.lstrip().startswith("#")]
        p_flat = re.sub(r"\s+", " ", " ".join(body_lines)).strip()
        m_cap = _CAPTION_SAMPLE_RE.match(p_flat)
        if m_cap and (m_cap.group(2) or p_flat.startswith("**")):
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
        "is_cjk": is_cjk_dominant(body_raw),
        "abstract_words": abs_words,
        "body_words": body_en or body_zh,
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
    ref_inputs: list[str],
    section_query: str | None = None,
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
    cap_samples: list[dict[str, str]] = []
    note_samples: list[dict[str, str]] = []

    for p in papers:
        cap_prefix_counts.update(p["caption_prefixes"])
        note_style_counts.update(p["table_note_styles"])
        decl_counts.update(p["declarations"])
        for smp in p["caption_samples"]:
            if len(cap_samples) < 3:
                cap_samples.append({"source": p["name"], "text": smp})
        for smp in p["table_note_samples"]:
            if len(note_samples) < 3:
                note_samples.append({"source": p["name"], "text": smp})

    if tot_fig_abbr == 0 and tot_fig_full == 0:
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
    if tot_eq_abbr == 0 and tot_eq_full == 0:
        eq_style = "式 (N)" if tot_eq_zh > 0 else "unobserved"
    else:
        eq_style = "Eq. (N)" if tot_eq_abbr >= tot_eq_full else "Equation (N)"

    if guide and guide.get("citation_style"):
        cite_style = f"{guide['citation_style']} (guide)"
    elif tot_ay == 0 and tot_num == 0:
        cite_style = "unobserved"
    elif tot_ay >= tot_num:
        conn_word = "`&`" if tot_amp > tot_and else "`and`"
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

    suggested_config: dict[str, object] = {
        "style_audit": True,
    }
    if baseline_config_ref:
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

    return {
        "guide": guide,
        "papers": papers,
        "conventions": {
            "figure_callout": fig_style,
            "subpanel_label": subpanel_style,
            "equation_callout": eq_style,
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


def _load_cached_ref_baseline(cache_path: Path, section_query: str | None = None) -> dict | None:
    """Load a cached baseline JSON created by `profile --write-baseline`."""
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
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
    if matched_entry is None:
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
                "reason": f"cached baseline has no section matching {target_key!r} (available: {avail_str})",
            }],
            "profile": None,
        }
    restored = dict(matched_entry)
    restored["counts"] = Counter(matched_entry.get("counts", {}))
    return restored


def write_baseline_cache(cache_path: Path, baseline: dict, *, force: bool = False) -> None:
    """Merge a section baseline into a reusable JSON cache without dropping other sections."""
    sec_key = (baseline.get("section_query") or "__all__").strip()
    payload: dict[str, object] = {"format_version": 1, "sections": {}}
    if cache_path.is_file() and not force:
        try:
            existing = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(existing, dict) and isinstance(existing.get("sections"), dict):
                payload = existing
        except (OSError, ValueError):
            pass
    sections: dict = payload.setdefault("sections", {})  # type: ignore[assignment]
    for old_key in [k for k in sections if isinstance(k, str) and k.strip().lower() == sec_key.lower()]:
        del sections[old_key]
    entry = dict(baseline)
    entry["counts"] = dict(baseline.get("counts", {}))
    sections[sec_key] = entry
    cache_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_ref_baseline(
    ref_inputs: list[str],
    section_query: str | None = None,
    allowed_parens: set[str] | None = None,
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
    total_en = 0
    total_zh = 0
    counts: Counter[str] = Counter()
    masked_chunks: list[str] = []
    sources: list[dict[str, object]] = []
    skipped_sources: list[dict] = []
    tex_chunks = 0

    for rpath in sorted(ref_paths):
        source, masked, source_profile = _profile_source(rpath, section_query, allowed_parens)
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
    return {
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

        if cjk_doc:
            en_spans = re.findall(
                r"[A-Za-z][A-Za-z\-']*(?:[ \t]+[A-Za-z][A-Za-z\-']*)+", para
            )
        else:
            en_spans = [para]

        for span in en_spans:
            en_tokens = [
                w.lower() for w in re.findall(r"[A-Za-z][A-Za-z\-']+", span)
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
            sec_tag = f" [section {ref_baseline.get('section_query')!r}]" if (section_masked and ref_baseline.get("section_query")) else ""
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
    check_micro_and_spelling(path, code_math_masked, cjk_doc, findings)
    check_decorative_bold(path, cm_lines, body_end, findings)
    total_parens = check_parentheses(
        path, cm_lines, ref_idx, cap_idx, cjk_doc, strict_parens, allowed_parens, findings
    )
    check_displays(path, cm_lines, ref_idx, cap_idx, cjk_doc, findings)
    ref_count = check_citations_and_refs(path, cm_lines, ref_idx, findings, is_tex=is_tex)
    if not cjk_doc:
        check_acronyms(path, cm_lines, ref_idx, cap_idx, findings)

    abstract_text, abs_line = extract_abstract(code_math_masked)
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

    if style_audit:
        style_masked = _mask_non_prose_sections(prose_masked, raw_lines, ref_idx, cap_idx=cap_idx)
        section_masked = None
        section_lines: set[int] | None = None
        section_mismatch = False
        if isinstance(ref_baseline, dict) and ref_baseline.get("section_query"):
            sec_raw, sec_matched, sec_line_set, has_other_headings = _extract_section_with_lines(
                text, str(ref_baseline["section_query"]), is_tex=is_tex
            )
            if sec_matched and sec_raw.strip():
                section_masked, _ = _mask_for_style(sec_raw, is_tex=is_tex)
                section_lines = sec_line_set
            elif has_other_headings:
                section_mismatch = True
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
        "total_parens": total_parens,
        "references_count": ref_count,
        "errors": sum(1 for f in findings if f.severity == "error"),
        "warnings": sum(1 for f in findings if f.severity == "warn"),
    }
    return findings, metrics


def _extract_citations(text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for m in LATEX_CITE_KEYS_RE.finditer(text):
        for key in m.group(1).split(","):
            k = key.strip()
            if k:
                counts[f"\\cite{{{k}}}"] += 1
    for m in AUTHOR_YEAR_CITE_RE.finditer(text):
        author = m.group(1).strip()
        if author.lower() in NON_AUTHOR_CAPS:
            continue
        for y in re.findall(r"(?:18|19|20)\d{2}[a-z]?", m.group(2)):
            counts[f"{author}, {y}"] += 1
    return counts


def _extract_display_refs(text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for m in DISPLAY_REF_RE.finditer(text):
        norm = re.sub(r"\s+", " ", m.group(0)).strip().lower()
        norm = norm.replace("figure", "fig").replace("equation", "eq")
        norm = norm.replace(".", "").replace("(", "").replace(")", "").replace("（", "").replace("）", "")
        counts[norm] += 1
    return counts


def _strip_author_year_nums(match: re.Match[str]) -> str:
    if match.group(1).strip().lower() in NON_AUTHOR_CAPS:
        return match.group(0)
    return " "


def _extract_numbers(text: str) -> Counter[str]:
    cleaned = LATEX_CITE_KEYS_RE.sub(" ", text)
    cleaned = PAREN_CITE_RE.sub(" ", cleaned)
    cleaned = AUTHOR_YEAR_CITE_RE.sub(_strip_author_year_nums, cleaned)
    cleaned = DISPLAY_REF_RE.sub(" ", cleaned)
    counts: Counter[str] = Counter()
    for m in NUMBER_RE.finditer(cleaned):
        counts[m.group(0).replace(",", "")] += 1
    return counts


def _counter_diff(before: Counter[str], after: Counter[str]) -> tuple[dict[str, int], dict[str, int]]:
    missing = {k: before[k] - after[k] for k in sorted(before) if before[k] > after[k]}
    added = {k: after[k] - before[k] for k in sorted(after) if after[k] > before[k]}
    return missing, added


def run_compare(
    before_text: str,
    after_text: str,
    before_is_tex: bool = False,
    after_is_tex: bool = False,
) -> dict:
    b_prose, _ = _mask_for_style(before_text, is_tex=before_is_tex)
    a_prose, _ = _mask_for_style(after_text, is_tex=after_is_tex)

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
        "style_deltas": style_deltas,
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

    candidate_rules = report.get("style_deltas", {}).get("candidate_rules", [])
    if candidate_rules:
        lines.append("")
        lines.append("Style & Preference Deltas (revision observations; future use requires author confirmation):")
        for rule in candidate_rules:
            lines.append(f"- [LEARN] {rule}")
    return "\n".join(lines)


def parse_unit_groups(values: Iterable[str]) -> list[tuple[str, tuple[str, ...]]]:
    groups = []
    for value in values:
        variants = tuple(item for item in value.split("|") if item)
        if len(variants) >= 2:
            groups.append((value, variants))
    return groups


def load_config(config_path: str | None) -> dict:
    if not config_path:
        return {}
    data = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Config file must be a JSON object")
    return data


def build_style_profile_report(
    ref_inputs: list[str],
    *,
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
    baseline = build_ref_baseline(ref_inputs, section_query=section_query)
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
        sp = Path(spath)
        if not sp.is_file() or sp.name.lower() in SKILL_ARTIFACT_NAMES or sp.suffix.lower() == ".json":
            continue
        txt, err, _ = _read_carrier(sp)
        if txt and not err:
            seen_doc_paths.add(spath)
            raw_docs.append((sp, txt, sp.suffix.lower() == ".tex"))
    format_snapshot = extract_format_snapshot(
        raw_docs,
        ref_inputs=ref_inputs,
        section_query=section_query,
        guide_path=guide_path,
        prose_profile=baseline["profile"],  # type: ignore[arg-type]
        baseline_config_ref=baseline_config_ref,
    )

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
        "target": target_info,
        "contrastive_deltas": contrastive_deltas,
    }


def _render_venue_format_block(report: dict) -> str:
    fmt = report.get("format_snapshot")
    lines = [
        "<!-- VENUE-FORMAT:START -->",
        "## 1. Venue Format & Submission Contract",
        "> **Priority:** Official Guide for Authors / submission template controls delivery layout and hard limits; benchmark papers supply text-level micro-conventions where the guide is silent. For complex or multi-tier author guides, review the guide directly with the author rather than relying on regex extraction alone.",
    ]
    if report.get("venue"):
        lines.append(f"- Target venue: {report['venue']}")
    if report.get("article_type"):
        lines.append(f"- Article type: {report['article_type']}")
    if isinstance(fmt, dict):
        conv = fmt["conventions"]
        guide = fmt.get("guide")
        if guide:
            g_notes = "; ".join(guide.get("notes") or ["no explicit numeric/format constraints matched"])
            lines.append(f"- Official guide (`{guide['path']}`): {g_notes}")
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
                hd_str = " / ".join(pinfo["top_headings"][:6]) or "—"
                lines.append(
                    f"| `{pinfo['name']}` | {abs_str} | {pinfo['body_words']} | {rd_str} | {conc_str} | {hd_str} |"
                )

        decl_str = ", ".join(conv["declarations_seen"]) or "unobserved"
        lines.extend([
            "",
            f"- In-text callouts: figures `{conv['figure_callout']}`, subpanels `{conv['subpanel_label']}`, equations `{conv['equation_callout']}`",
            f"- Captions & table notes: prefix `{conv['caption_prefix']}`, inline abbrev key `{conv['inline_caption_abbrev']}`, table-note style `{conv['table_note_style']}`",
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
        f"- Draft style role: {role_note}",
        f"- References used: {report['success_count']} / {report['requested_count']} requested",
    ]
    for src in report.get("sources", []):
        hd = ", ".join(src["matched_headings"]) if src["matched_headings"] else "full body"
        lines.append(f"- `{src['path']}` ({src['backend']}, {hd})")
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
                f"#### Target vs. Benchmark Contrastive Delta (`{target_info['path']}`)",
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
    """Update only the venue format block and active section block, preserving other sections and manual notes."""
    updated = existing
    fmt = report.get("format_snapshot")
    has_fmt_data = isinstance(fmt, dict) and (bool(fmt.get("papers")) or bool(fmt.get("guide")))
    fmt_pat = re.compile(r"<!-- VENUE-FORMAT:START -->.*?<!-- VENUE-FORMAT:END -->", re.DOTALL)
    if has_fmt_data and fmt_pat.search(updated):
        new_fmt = _render_venue_format_block(report)
        updated = fmt_pat.sub(lambda _: new_fmt, updated, count=1)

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
    prov_match = re.search(r"(?m)^## 4\. Project Revision Provenance\b", updated)
    if prov_match:
        return updated[: prov_match.start()].rstrip() + "\n\n" + new_sec + "\n\n" + updated[prov_match.start() :]
    return updated.rstrip() + "\n\n" + new_sec


def _main_profile(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="manuscript_lint.py profile",
        description="Extract a reusable venue format snapshot, per-section writing profile, and optional target delta",
    )
    parser.add_argument("refs", nargs="+", help="Reference files or directories")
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
    parser.add_argument("--out", default=None, help="Optional path to write/update Markdown profile (e.g. VENUE-PROFILE.md)")
    parser.add_argument("--write-config", default=None, help="Optional path to write fast mechanical .manuscript_lint.json")
    parser.add_argument("--write-baseline", default=None, help="Optional path to write/merge cached section baseline JSON (e.g. .manuscript_lint.baseline.json)")
    parser.add_argument("--force", action="store_true", help="Overwrite --out / --write-baseline from scratch instead of merging by section")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)

    baseline_config_ref = None
    if args.write_baseline:
        if args.write_config:
            cfg_parent = Path(args.write_config).resolve().parent
            base_resolved = Path(args.write_baseline).resolve()
            try:
                baseline_config_ref = base_resolved.relative_to(cfg_parent).as_posix()
            except ValueError:
                baseline_config_ref = str(args.write_baseline)
        else:
            baseline_config_ref = str(args.write_baseline)

    try:
        report = build_style_profile_report(
            args.refs,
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
    if args.out:
        out_path = Path(args.out)
        if out_path.is_file() and not args.force:
            merged_md = merge_venue_profile_markdown(out_path.read_text(encoding="utf-8"), report)
            out_path.write_text(merged_md.rstrip() + "\n", encoding="utf-8")
        else:
            out_path.write_text(rendered_md.rstrip() + "\n", encoding="utf-8")
    if args.write_baseline and report.get("baseline") and report["baseline"].get("profile"):
        write_baseline_cache(Path(args.write_baseline), report["baseline"], force=args.force)
    if args.write_config and isinstance(report.get("format_snapshot"), dict):
        cfg_text = json.dumps(report["format_snapshot"]["suggested_config"], ensure_ascii=False, indent=2) + "\n"
        Path(args.write_config).write_text(cfg_text, encoding="utf-8")
    if args.json:
        json_out = {k: v for k, v in report.items() if k != "baseline"}
        print(json.dumps(json_out, ensure_ascii=False, indent=2))
    else:
        print(rendered_md)
    return int(bool(report["comparison_blocked"]))


def _main_compare(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="manuscript_lint.py compare", description="Post-edit fidelity gate")
    parser.add_argument("before", help="Path to original manuscript file")
    parser.add_argument("after", help="Path to revised manuscript file")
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
    parser.add_argument("--strict-parens", action="store_true", help="disallow non-standard numerical/explanatory parentheticals in prose")
    parser.add_argument("--allow-paren", action="append", default=[], metavar="TEXT", help="extra parenthetical content allowed under --strict-parens, repeatable")
    parser.add_argument("--max-abstract-words", type=int, default=None, help="fail if English Abstract exceeds N words")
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
        help="author-selected reference files or directories for normalized baseline comparison under --style-audit",
    )
    parser.add_argument(
        "--ref-section",
        default=None,
        help="extract only matching section from --ref papers (e.g. Discussion, Introduction)",
    )
    parser.add_argument(
        "--unit-variants",
        action="append",
        default=[],
        metavar="A|B|C",
        help="report a group when two or more supplied unit spellings occur, repeatable",
    )
    parser.add_argument("--json", action="store_true", help="write findings and metrics as JSON")
    args = parser.parse_args(args_list)

    cfg = load_config(args.config)
    count_dashes = args.count_dashes or bool(cfg.get("count_dashes", False))
    no_em_dash = args.no_em_dash or bool(cfg.get("no_em_dash", False))
    no_tilde = args.no_tilde or bool(cfg.get("no_tilde", False))
    strict_parens = args.strict_parens or bool(cfg.get("strict_parens", False))
    fail_on_placeholders = args.fail_on_placeholders or bool(cfg.get("fail_on_placeholders", False))
    strict = args.strict or bool(cfg.get("strict", False))
    style_audit = args.style_audit or bool(cfg.get("style_audit", False))
    max_abstract_words = args.max_abstract_words if args.max_abstract_words is not None else cfg.get("max_abstract_words")
    max_sentence_words = args.max_sentence_words if args.max_sentence_words is not None else cfg.get("max_sentence_words")
    forbid_patterns = list(cfg.get("forbid", [])) + list(args.forbid)
    allowed_parens = set(cfg.get("allowed_parens", [])) | set(args.allow_paren)
    watch_terms = list(cfg.get("watch", [])) + list(args.watch)
    ignore_terms = list(cfg.get("ignore", [])) + list(args.ignore)
    ref_paths = list(cfg.get("ref", [])) + list(args.ref)
    ref_section = args.ref_section if args.ref_section is not None else cfg.get("ref_section")
    cfg_baseline = cfg.get("ref_baseline")
    unit_groups = parse_unit_groups(list(cfg.get("unit_variants", [])) + list(args.unit_variants))

    target_paths = iter_paths(args.paths)
    ref_baseline = None
    if style_audit:
        if ref_paths:
            ref_baseline = build_ref_baseline(ref_paths, section_query=ref_section, allowed_parens=allowed_parens or None)
        elif isinstance(cfg_baseline, str) and cfg_baseline.strip():
            base_p = Path(cfg_baseline)
            if not base_p.is_absolute() and args.config:
                base_p = Path(args.config).resolve().parent / base_p
            if base_p.is_file():
                if ref_section:
                    ref_baseline = _load_cached_ref_baseline(base_p, section_query=ref_section)
                else:
                    loaded_all = _load_cached_ref_baseline(base_p, section_query=None)
                    if loaded_all and loaded_all.get("success_count"):
                        ref_baseline = loaded_all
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
        )
        all_findings.extend(f_list)
        all_metrics.append(metrics)

    if args.json:
        print(
            json.dumps(
                {"metrics": all_metrics, "findings": [asdict(item) for item in all_findings],
                 **({"ref_baseline": ref_baseline} if ref_baseline is not None else {})},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        if ref_baseline is not None:
            print(f"References used: {ref_baseline['success_count']} / {ref_baseline['requested_count']} requested")
            for source in ref_baseline["sources"] + ref_baseline["skipped_sources"]:
                detail = source.get("reason") or ", ".join(source["matched_headings"]) or "full body"
                print(f"  {source['path']} ({source['backend'] or 'no backend'}): {detail}")
            if not ref_baseline["sources"]:
                print("Reference comparison blocked: no usable reference prose")
        for item in all_findings:
            print(f"[{item.severity.upper()}] {item.path}:{item.line}:{item.column}: {item.kind}: {item.detail}")
        for m in all_metrics:
            abs_u = "c" if m["language"] == "zh" else "w"
            abs_str = f"abstract={m['abstract_words']}{abs_u}, " if m["abstract_words"] is not None else ""
            print(
                f"SUMMARY {m['path']} ({m['carrier']}/{m['language']}): {abs_str}parens={m['total_parens']}, "
                f"refs={m['references_count']}, errors={m['errors']}, warnings={m['warnings']}"
            )

    has_error = any(f.severity == "error" for f in all_findings)
    has_warn = any(f.severity == "warn" for f in all_findings)
    return 1 if (has_error or (strict and has_warn)) else 0


if __name__ == "__main__":
    sys.exit(main())
