"""Shared regex patterns, constants, and Finding model for manuscript_lint."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


TEXT_EXTENSIONS = {".md", ".qmd", ".rmd", ".txt", ".tex", ".rst", ".csv", ".tsv"}
WORD_EXTENSIONS = {".docx"}
PDF_EXTENSIONS = {".pdf"}
SPREADSHEET_EXTENSIONS = {".xlsx"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | WORD_EXTENSIONS
REF_SUPPORTED_EXTENSIONS = SUPPORTED_EXTENSIONS | PDF_EXTENSIONS
SUPPLEMENT_SUPPORTED_EXTENSIONS = REF_SUPPORTED_EXTENSIONS | SPREADSHEET_EXTENSIONS
UNSUPPORTED_CARRIER_EXTENSIONS = {".doc", ".odt", ".rtf"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
SKILL_ARTIFACT_NAMES = {
    "venue-profile.md", "layout-profile.md", "style-profile.md", "author-voice.md",
    "manuscript-context.md", "manuscript-session-handoff.md",
    "guide-for-authors.md",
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
}
STD_ZH_EXACT = {
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "vol%", "area%", "wt%", "mol%", "at%",
}

# Shared by numerical fidelity checks and manuscript prose checks.
_UNIT_TOKEN_PATTERN = (
    r"(?:%|‰|°[CF]?|℃|vol%|area%|wt%|mol%|at%|ppm|ppb|ppt|mD|"
    r"[µμumkMGTnp]?(?:Hz|Pa|e?V|[AWJ]|mol|eq|bar|atm|rpm|bp|kb|Mb|Gb)|"
    r"[µμumnc]?m(?:/[A-Za-z0-9µμ°%^-]+)*|"
    r"[µμumk]?g(?:/[A-Za-z0-9µμ°%^-]+)*|"
    r"[µμumk]?L(?:/[A-Za-z0-9µμ°%^-]+)*|"
    r"ms|µs|μs|ns|min|hrs?)"
    r"(?:(?:\s*[·•]\s*|\s*/\s*)[A-Za-z0-9µμ°%^-]+|\^-?\d+)*"
)
NUMBER_UNIT_RE = re.compile(
    rf"(?<![A-Za-z0-9_])(\d+(?:,\d{{3}})*(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*({_UNIT_TOKEN_PATTERN})(?![A-Za-z0-9_])"
)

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
YEARS = rf"{YEAR}(?:\s*[,，]\s*(?:{YEAR}|[a-z]\b))*"
SURNAME = r"(?:(?:de|van|von|der|la)\s+)*(?:[A-ZÀ-ÖØ-Þ][^\W\d_]+(?:[-’'][^\W\d_]+)*)"
AUTHOR = rf"(?:[A-Z]\.\s*)*{SURNAME}"
AUTHORS = rf"{AUTHOR}(?:\s+(?:(?:and|&)\s+{AUTHOR}|et\s+al\.))?"
DISPLAY_ID = r"[Ss]?\d+(?:[a-z]|\([a-z](?:[–-][a-z])?\))?"
DISPLAY_ITEM = (
    rf"(?i:(?:supplementary\s+)?(?:fig(?:ure)?s?|tables?|eq(?:uation)?s?)\.?\s*|图|表|式)"
    rf"(?:[（(]{DISPLAY_ID}[）)]|{DISPLAY_ID})(?:\s*(?:[,–-]|\band\b)\s*(?:{DISPLAY_ID}|[a-z]\b(?=\s*(?:[,;；.)）–-]|$))))*"
)
ZH_AUTHOR = r"[\u4e00-\u9fff]{2,4}(?:等|(?:和|与|、)[\u4e00-\u9fff]{2,4})?"
ZH_AUTHOR_DATE = rf"(?:见|参见|如|据)?{ZH_AUTHOR}\s*[,，]\s*{YEARS}"
ZH_NARR_CITE_RE = re.compile(
    rf"([\u4e00-\u9fff]{{2,4}}(?:等|(?:和|与)[\u4e00-\u9fff]{{2,4}}))\s*[（(]\s*({YEARS})\s*[）)]"
)
ZH_NON_AUTHOR_TERMS = {
    "本区", "我国", "中国", "新疆", "全国", "全球", "世界", "该区", "研究区", "本矿", "矿区",
    "美国", "英国", "法国", "德国", "韩国", "泰国", "俄国", "外国", "各国",
    "方案", "该方案", "样品", "样本", "试验", "实验", "方法", "该方法", "模型", "该模型",
    "结果", "数据", "标准", "规范", "指南", "报告", "文献", "研究", "系统", "地区", "项目",
    "工程", "阶段", "时期", "过程", "现象", "条件", "范围", "区间", "分析", "对比", "统计",
    "调查", "监测", "评估", "规划", "年度", "年代", "世纪", "因素", "指标", "参数", "矿物",
    "岩心", "剖面", "钻孔", "层位", "盆地", "凹陷", "沉积", "储层", "矿床", "流体", "孔隙",
    "例如", "比如", "其中", "包括", "此外", "因此", "综上", "如图", "见表",
}
ZH_NON_AUTHOR_PREFIX = tuple("本该此其某各诸第")
ZH_NON_AUTHOR_SUFFIX = tuple("年月日期区省市县矿组层带段型法率量度值版表图式节章")


def is_plausible_zh_author(name: str, *, allow_suffix_et: bool = True) -> bool:
    clean = re.sub(r"^(?:见|参见|如|据)", "", name.strip())
    base = clean[:-1] if (allow_suffix_et and clean.endswith("等")) else clean
    parts = re.split(r"[和与、]", base)
    for part in parts:
        if not (2 <= len(part) <= 4):
            return False
        if part in ZH_NON_AUTHOR_TERMS:
            return False
        if part.startswith(ZH_NON_AUTHOR_PREFIX) or part.endswith(ZH_NON_AUTHOR_SUFFIX):
            return False
    return True


BARE_CITE_RE = re.compile(rf"\b({AUTHORS})(?:\s*[,，]\s*{YEARS}|\s*[（(]{YEARS}[）)])")
BODY_DISPLAY_RE = re.compile(rf"(?<![A-Za-z]){DISPLAY_ITEM}(?:\s*(?:[;,；]|\band\b)\s*{DISPLAY_ITEM})*(?![A-Za-z0-9])")
NUMERIC_CITE_RE = re.compile(r"\[\s*\d+(?:\s*[,;–-]\s*\d+)*\s*\]")
CAPTION_RE = re.compile(
    r"^(?:\*{1,2})?(?:"
    r"(?:Table|Fig(?:ure)?\.?)\s+S?\d+[a-z]?(?:[.:|](?:\*{1,2})?(?:\s|$)|\*{1,2}(?:\s|$)|\s+\((?:Color\s+online|color\s+in\s+print|continued|cont\.)\)|$)"
    r"|(?:图|表)\s*S?\d+[a-z]?(?:[.:：|](?:\*{1,2})?(?:\s|$)|\*{1,2}(?:\s|$))"
    r")",
    re.I,
)
AUTHOR_YEAR_CITE_RE = re.compile(
    r"\b([A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\-]+(?:\s+(?:and|&)\s+[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'\-]+|\s+et\s+al\.)?)"
    r"(?:\s*[,，]|\s*[（(])\s*((?:18|19|20)\d{2}[a-z]?(?:\s*[,，]\s*(?:(?:18|19|20)\d{2}[a-z]?|[a-z]\b))*)"
)
NON_AUTHOR_CAPS = {
    "january", "february", "march", "april", "may", "june", "july",
    "august", "september", "october", "november", "december",
    "table", "fig", "figure", "section", "zone", "phase", "stage",
    "sample", "core", "model", "case", "group", "year", "appendix",
    "in", "by", "from", "since", "between", "during", "after", "before",
}
NON_AUTHOR = "|".join(sorted(NON_AUTHOR_CAPS))
AUTHOR_DATE = rf"(?!(?i:{NON_AUTHOR})\b)(?:{SURNAME}\s+)?{AUTHORS}(?:\s*[,，]\s*|\s+){YEARS}"
# A comma can separate works as well as years belonging to a single author.
_EN_OR_DISPLAY = rf"(?:{AUTHOR_DATE}|{DISPLAY_ITEM})"
_EN_OR_DISPLAY_LIST = rf"{_EN_OR_DISPLAY}(?:\s*[,，]\s*{_EN_OR_DISPLAY})*"
CITE_ITEM = rf"(?:{_EN_OR_DISPLAY_LIST}|{ZH_AUTHOR_DATE})"
_EN_OR_DISPLAY_ITEM_RE = re.compile(rf"^(?:(?:see(?: also)?|e\.g\.,?|cf\.)\s+)?{_EN_OR_DISPLAY_LIST}$")
_ZH_CITE_ITEM_RE = re.compile(rf"^(?:见|参见|如|据)?({ZH_AUTHOR})\s*[,，]\s*{YEARS}$")
PAREN_CITE_RE = re.compile(
    rf"[（(]\s*(?:(?:see(?: also)?|e\.g\.,?|cf\.|见|参见|如|据)\s*)?"
    rf"{CITE_ITEM}(?:\s*[;；]\s*{CITE_ITEM})*\s*[）)]"
)


def is_citation_paren_content(content: str) -> bool:
    """Return True iff every semicolon-separated item inside parens is a valid EN/ZH citation or display ref."""
    c = content.strip()
    if not c:
        return False
    c_no_prefix = re.sub(r"^(?:see(?: also)?|e\.g\.,?|cf\.)\s+", "", c, flags=re.I)
    c_no_prefix = re.sub(r"^(?:见|参见|如|据)\s*", "", c_no_prefix)
    items = re.split(r"\s*[;；]\s*", c_no_prefix)
    for it in items:
        if _EN_OR_DISPLAY_ITEM_RE.fullmatch(it):
            continue
        m_zh = _ZH_CITE_ITEM_RE.fullmatch(it)
        if m_zh and is_plausible_zh_author(m_zh.group(1)):
            continue
        return False
    return True
TABLE_NOTE_RE = re.compile(r"^(?:\^\{[a-zA-Z0-9*†‡]+\}|\^[a-zA-Z0-9*†‡]+\^?\s+|\*?(?:Table\s+)?Notes?\*?\s*[:：])")
RUNIN_BOLD_LABEL_RE = re.compile(r"^\*\*([^*\n]{2,60}[:：])\*\*\s+\S")
INLINE_BOLD_RE = re.compile(r"\*\*([^*\n]{1,80})\*\*")
URL_TOKEN = re.compile(r"https?://[^\s<>()]+(?:\([^\s<>()]*\)[^\s<>()]*)*")

# Style-audit patterns (run on masked prose)
PAREN_EN = re.compile(r"\(([^()\n]{1,300})\)")
PAREN_ZH = re.compile(r"[（(]([^（）()\n]{1,300})[）)]")

ARROW_CHAIN = re.compile(r"(?:\b[A-Za-z0-9_.%-]+\b\s*(?:→|->|⇒)\s*){2,}\b[A-Za-z0-9_.%-]+\b")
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
PDF_NUMBERED_HEADING_RE = re.compile(r"^([0-9]|(?:[1-9]\d?)(?:\.(?:[1-9]|1\d)){1,2})\.?\s+([A-Z\u4e00-\u9fff][^\n]{1,100})$")
PDF_ROMAN_HEADING_RE = re.compile(rf"^({_ROMAN_NUM_PAT})\.\s+([A-Z\u4e00-\u9fff][^\n]{{1,100}})$")
PDF_LETTER_SUBHEADING_RE = re.compile(r"^([A-H])\.\s+([A-Z][^\n]{1,100})$")
PDF_ZH_HEADING_RE = re.compile(rf"^(?:({_ZH_NUM_PAT})[、．.]\s*|(?:（|\()({_ZH_NUM_PAT})(?:）|\))\s*|(第\s*[0-9一二三四五六七八九十]+\s*[章节部分])\s+)([\u4e00-\u9fffA-Za-z][^\n]{{1,60}})$")
_ZH_CLASSIFIER_START_RE = re.compile(r"^(?:个|种|次|组|条|项|年|月|日|天|小时|分钟|秒|倍|篇|页|章|节|例|株|名|位|类|家|所)")
PDF_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"})


EN_WORD = re.compile(r"[A-Za-z]+(?:[-'][A-Za-z]+)*")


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
