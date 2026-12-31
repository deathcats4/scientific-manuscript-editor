"""Pre-submission carrier hygiene, typography checks, and multi-format submission-pack audit.

Covers real-world academic submission packages across:
  - Word (.docx / .docm / .doc)
  - LaTeX source bundles (.tex / .bib / .bbl / .cls / .sty, flat, subfolder, or .zip/.tar.gz)
  - PDF (.pdf: encryption/locks, font embedding, local links, blank pages, double-blind metadata)
  - Standalone figures (.tif/.tiff/.png/.jpg/.jpeg/.eps/.svg: DPI, resolution, alpha channel, bounds, numbering)
  - Spreadsheets (.xlsx/.xls/.csv/.tsv: double-blind metadata, formula errors, external links, hidden sheets, comments)
  - Archives (.zip/.tar.gz/.tgz: system/build junk, nested LaTeX bundle audit, double-blind path checks)
  - Compatibility carriers (.odt/.rtf and uncompiled .qmd/.rmd/.typ source warnings)

Core XML/ZIP/TAR/text checks run on the Python standard library alone; optional
pymupdf/pypdf/Pillow libraries automatically enrich PDF and raster inspection.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace as dc_replace
from datetime import date
from pathlib import Path
import re
import struct
import tarfile
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from .carriers import read_text
from .patterns import (
    Finding,
    LOCAL_PATH,
    PLACEHOLDER_PATTERNS,
    SKIP_DIRS,
    add_line_finding,
)

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
S = f"{{{S_NS}}}"
ODF_TEXT_NS = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
ODF_OFFICE_NS = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
ODF_DC_NS = "http://purl.org/dc/elements/1.1/"
ODF_META_NS = "urn:oasis:names:tc:opendocument:xmlns:meta:1.0"

_INVISIBLE_CHARS: dict[str, str] = {
    "\u00A0": "non-breaking space (U+00A0)",
    "\u200B": "zero-width space (U+200B)",
    "\u200C": "zero-width non-joiner (U+200C)",
    "\u200D": "zero-width joiner (U+200D)",
    "\u202F": "narrow no-break space (U+202F)",
    "\u00AD": "soft hyphen (U+00AD)",
    "\uFEFF": "byte-order mark / ZWNBSP (U+FEFF)",
}

_ANON_VALUES = {
    "", "author", "authors", "anonymous", "blinded", "redacted",
    "user", "none", "n/a", "unknown",
}

_WPS_CUSTOM_PROPS = {
    "ksoproductbuildver",
    "ksotemplatedocersaverecord",
    "icv",
}

_SYSTEM_JUNK_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}
_SYSTEM_JUNK_DIRS = {"__macosx", ".git", "__pycache__", ".svn", ".hg"}

_TEX_BUILD_EXTS = {
    ".aux", ".log", ".out", ".toc", ".lof", ".lot", ".fls",
    ".fdb_latexmk", ".blg", ".nav", ".snm", ".bcf", ".dvi",
    ".spl", ".synctex", ".idx", ".ilg", ".ind", ".brf",
}
_TEX_BUILD_SUFFIXES = (".synctex.gz", ".run.xml")

_RASTER_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}
_VECTOR_FIG_EXTS = {".eps", ".svg"}
_FIGURE_EXTS = _RASTER_EXTS | _VECTOR_FIG_EXTS
_ARCHIVE_EXTS = {".zip", ".tgz"}
_ARCHIVE_SUFFIXES = (".tar.gz", ".tar.bz2", ".tar.xz")
_UNCOMPILED_SOURCE_EXTS = {".qmd", ".rmd", ".typ"}
_TEXT_BEARERS = {".docx", ".pdf", ".md", ".txt", ".tex", ".odt", ".rtf", ".qmd", ".rmd", ".typ"}

_PORTAL_UNSAFE_CHARS = re.compile(r"[%#&;!?*$<>|\"\\]")

_BASE14_FONTS = {
    "Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique",
    "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique",
    "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic",
    "Symbol", "ZapfDingbats",
}

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_MIXED_DASH_TOKEN_RE = re.compile(
    r"\b[A-Za-z0-9]+(?:–[A-Za-z0-9]+-[A-Za-z0-9]+|-[A-Za-z0-9]+–[A-Za-z0-9]+)\b"
)

_AFFIL_STOPWORDS = {
    "of", "in", "the", "and", "for", "at", "on", "to", "by", "from", "with",
    "university", "college", "school", "institute", "department", "faculty",
    "center", "centre", "laboratory", "lab", "key", "state", "national",
    "academy", "research", "sciences", "science", "hospital", "medical",
    "china", "usa", "united", "states", "kingdom", "germany", "france",
    "japan", "canada", "australia", "province", "city", "street", "road",
}

_AFFIL_KEYWORDS = (
    "university", "laboratory", "institute", "college", "school",
    "academy", "department", "faculty", "hospital", "center", "centre",
)

_XLSX_HARD_ERRORS = {"#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#NUM!", "#NULL!"}
_XLSX_WARN_ERRORS = {"#N/A"}

_TEX_IMAGE_EXTS = (".pdf", ".png", ".jpg", ".jpeg", ".eps", ".tif", ".tiff", ".mps")
_TEX_BUILTIN_IMAGES = {
    "example-image", "example-image-a", "example-image-b", "example-image-c",
    "example-image-16x9", "example-image-4x3", "example-image-1x1",
    "example-image-golden", "example-grid-100x100pt", "example-image-empty",
    "example-image-plain", "example-image-letter", "example-image-duck",
}
_TEX_ASSET_DIRS = {"fig", "figs", "figure", "figures", "img", "imgs", "image", "images", "asset", "assets", "graphics"}

_FIG_FILE_NUM_RE = re.compile(
    r"(?:^|[_\-\s])(?:fig(?:ure)?)[_\-\s.]*0*(\d+)(?![0-9])",
    re.IGNORECASE,
)
_SUPP_FIG_FILE_RE = re.compile(
    r"(?:^|[_\-\s])(?:fig(?:ure)?)[_\-\s.]*s\d+|supplement|supporting|appendix",
    re.IGNORECASE,
)
_MAIN_FIG_CITE_RE = re.compile(
    r"\b(?:Figs?\.?|Figures?)\s*0*(\d+)(?:\s*[–\-]\s*0*(\d+))?",
    re.IGNORECASE,
)


def _is_archive_path(path: Path) -> bool:
    low = path.name.lower()
    return path.suffix.lower() in _ARCHIVE_EXTS or any(low.endswith(s) for s in _ARCHIVE_SUFFIXES)


def _is_tex_build_artifact(name: str) -> bool:
    low = name.lower()
    if any(low.endswith(suf) for suf in _TEX_BUILD_SUFFIXES):
        return True
    return Path(low).suffix in _TEX_BUILD_EXTS


def _strip_tex_comments(text: str) -> str:
    return re.sub(r"(?m)(?<!\\)%[^\n]*", "", text)


def _extract_braced_arg(text: str, start_brace: int) -> tuple[str, int] | None:
    """Extract balanced {...} starting at start_brace; returns (inner, end_idx_exclusive)."""
    if start_brace >= len(text) or text[start_brace] != "{":
        return None
    depth = 0
    i = start_brace
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start_brace + 1 : i], i + 1
        i += 1
    return None


def _clean_tex_inline(raw: str) -> str:
    """Convert light LaTeX inline markup inside \\title or \\affil to comparable plain text."""
    s = _strip_tex_comments(raw)
    s = s.replace("\\\\", " ")
    # Unwrap common formatting commands iteratively
    for _ in range(4):
        nxt = re.sub(
            r"\\(?:textbf|textit|emph|textrm|textsf|texttt|text|mathrm|mathbf|mathit|underline|sc|textsc|MakeUppercase)\s*\{([^{}]*)\}",
            r"\1",
            s,
        )
        if nxt == s:
            break
        s = nxt
    s = re.sub(r"\\(?:thanks|footnote|corref|tnoteref|fnref)\*?(?:\[[^\]]*\])?\{[^{}]*\}", "", s)
    s = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", s)
    s = s.replace("{", "").replace("}", "").replace("~", " ")
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------------------
# 1. Word (.docx / .docm / .doc) carrier hygiene
# ---------------------------------------------------------------------------

def check_docx_carrier_hygiene(
    path: Path,
    findings: list[Finding],
    *,
    double_blind: bool = False,
    submission_gate: bool = False,
) -> None:
    """Audit Word carrier metadata, protection locks, tracked changes, comments, external links, and media."""
    ext = path.suffix.lower()
    if not path.is_file():
        return
    if ext == ".doc":
        if submission_gate:
            add_line_finding(
                findings, path, 1, "legacy-format",
                "legacy binary .doc format cannot be XML-audited automatically; prefer .docx when accepted by the journal",
                1, "warn",
            )
        return
    if ext == ".docm":
        add_line_finding(
            findings, path, 1, "docx-macro-enabled",
            "macro-enabled .docm file is commonly rejected by submission portals; save as clean .docx without macros",
            1, "warn",
        )
    elif ext != ".docx":
        return

    try:
        zf = zipfile.ZipFile(path, "r")
    except (OSError, zipfile.BadZipFile) as exc:
        add_line_finding(
            findings, path, 1, "carrier-read-error",
            f"corrupt or unreadable DOCX archive: {exc}",
            1, "error",
        )
        return

    with zf:
        names = set(zf.namelist())
        if "word/document.xml" not in names:
            add_line_finding(
                findings, path, 1, "carrier-read-error",
                "invalid DOCX archive: missing word/document.xml",
                1, "error",
            )
            return

        # 1. docProps/core.xml
        if "docProps/core.xml" in names:
            try:
                core_root = ET.fromstring(zf.read("docProps/core.xml"))
                core_hits: list[str] = []
                blind_hits: list[str] = []
                for elem in core_root:
                    tag = elem.tag.split("}")[-1].lower()
                    val = (elem.text or "").strip()
                    if not val:
                        continue
                    low = val.lower()
                    if tag in {"creator", "description", "lastmodifiedby"}:
                        if "python-docx" in low:
                            core_hits.append(f"{tag}={val!r}")
                        elif double_blind and tag in {"creator", "lastmodifiedby"} and low not in _ANON_VALUES:
                            blind_hits.append(f"core.{tag}={val!r}")
                    elif tag == "created" and val.startswith("2013-12-23T23:15:00"):
                        core_hits.append("default python-docx template timestamp (2013-12-23)")
                if core_hits:
                    add_line_finding(
                        findings, path, 1, "docx-meta",
                        f"DOCX core properties contain unedited template placeholder metadata ({', '.join(core_hits)}); clear or update before submission",
                        1, "warn",
                    )
                if blind_hits:
                    add_line_finding(
                        findings, path, 1, "blind-leak",
                        f"DOCX core metadata exposes author identity under double-blind review ({', '.join(blind_hits)})",
                        1, "error",
                    )
            except ET.ParseError:
                pass

        # 2. docProps/app.xml
        if "docProps/app.xml" in names:
            try:
                app_root = ET.fromstring(zf.read("docProps/app.xml"))
                app_map = {elem.tag.split("}")[-1].lower(): (elem.text or "").strip() for elem in app_root}
                app_name = app_map.get("application", "")
                app_ver = app_map.get("appversion", "")
                words_val = app_map.get("words", "")
                pages_val = app_map.get("pages", "")
                if (
                    "macintosh word" in app_name.lower()
                    and app_ver == "14.0000"
                    and words_val in {"", "0"}
                    and pages_val in {"", "0", "1"}
                ):
                    add_line_finding(
                        findings, path, 1, "docx-meta",
                        "DOCX app properties retain default python-docx template fingerprint (Macintosh Word 14.0000, Words=0); refresh or scrub before submission",
                        1, "warn",
                    )
                if double_blind:
                    for field in ("company", "manager"):
                        fval = app_map.get(field, "")
                        if fval and fval.lower() not in _ANON_VALUES:
                            add_line_finding(
                                findings, path, 1, "blind-leak",
                                f"DOCX app.{field} exposes identity under double-blind review: {fval!r}",
                                1, "error",
                            )
            except ET.ParseError:
                pass

        # 3. docProps/custom.xml (suite tracking tags)
        if "docProps/custom.xml" in names:
            try:
                cust_root = ET.fromstring(zf.read("docProps/custom.xml"))
                found_props = [
                    elem.attrib.get("name", "")
                    for elem in cust_root
                    if elem.attrib.get("name", "").lower() in _WPS_CUSTOM_PROPS
                ]
                if found_props:
                    add_line_finding(
                        findings, path, 1, "docx-custom-meta",
                        f"DOCX custom.xml contains suite tracking properties ({', '.join(found_props)})",
                        1, "warn",
                    )
            except ET.ParseError:
                pass

        # 4. Tracked changes across main body, headers, footers, footnotes, and endnotes
        xml_parts = [
            n for n in sorted(names)
            if n == "word/document.xml"
            or re.fullmatch(r"word/(?:header|footer)\d*\.xml", n, re.I)
            or n in {"word/footnotes.xml", "word/endnotes.xml"}
        ]
        ins_count = 0
        del_count = 0
        rev_authors: set[str] = set()
        for part in xml_parts:
            try:
                part_root = ET.fromstring(zf.read(part))
            except ET.ParseError:
                continue
            ins_nodes = list(part_root.iter(W + "ins"))
            del_nodes = list(part_root.iter(W + "del"))
            ins_count += len(ins_nodes)
            del_count += len(del_nodes)
            if double_blind:
                for el in ins_nodes + del_nodes:
                    au = (el.attrib.get(W + "author") or "").strip()
                    if au and au.lower() not in _ANON_VALUES:
                        rev_authors.add(au)
        if ins_count or del_count:
            if submission_gate:
                add_line_finding(
                    findings, path, 1, "docx-tracked-changes",
                    f"DOCX contains unaccepted tracked changes (insertions={ins_count}, deletions={del_count})",
                    1, "warn",
                )
            if double_blind and rev_authors:
                add_line_finding(
                    findings, path, 1, "blind-leak",
                    f"DOCX tracked changes expose reviewer/author names: {', '.join(sorted(rev_authors)[:5])}",
                    1, "error",
                )

        # 5. word/settings.xml: document protection & Track Changes toggle
        if "word/settings.xml" in names:
            try:
                st_root = ET.fromstring(zf.read("word/settings.xml"))
                prot_el = st_root.find(f".//{W}documentProtection")
                if prot_el is not None:
                    enforced = (prot_el.attrib.get(W + "enforcement") or "1").lower()
                    if enforced not in {"0", "false", "off"}:
                        edit_mode = prot_el.attrib.get(W + "edit", "protected")
                        add_line_finding(
                            findings, path, 1, "docx-protected",
                            f"DOCX has document protection enabled ({edit_mode}); remove protection/read-only lock before submission",
                            1, "error" if submission_gate else "warn",
                        )
                if submission_gate:
                    tr_el = st_root.find(f".//{W}trackRevisions")
                    if tr_el is not None and (tr_el.attrib.get(W + "val") or "1").lower() not in {"0", "false", "off"}:
                        add_line_finding(
                            findings, path, 1, "docx-track-revisions-on",
                            "DOCX has Track Changes mode enabled (w:trackRevisions); turn off before clean submission",
                            1, "warn",
                        )
            except ET.ParseError:
                pass

        # 6. word/comments.xml
        if "word/comments.xml" in names:
            try:
                cm_root = ET.fromstring(zf.read("word/comments.xml"))
                cm_nodes = list(cm_root.iter(W + "comment"))
                if cm_nodes:
                    if submission_gate:
                        add_line_finding(
                            findings, path, 1, "docx-comments",
                            f"DOCX contains {len(cm_nodes)} comment(s); remove before clean submission",
                            1, "warn",
                        )
                    if double_blind:
                        cm_authors = sorted({
                            (el.attrib.get(W + "author") or "").strip()
                            for el in cm_nodes
                            if (el.attrib.get(W + "author") or "").strip().lower() not in _ANON_VALUES
                        })
                        if cm_authors:
                            add_line_finding(
                                findings, path, 1, "blind-leak",
                                f"DOCX comments expose author names under double-blind review: {', '.join(cm_authors[:5])}",
                                1, "error",
                            )
            except ET.ParseError:
                pass

        # 7. External local hyperlinks & unembedded external images in *.rels
        for rel_name in sorted(n for n in names if n.endswith(".rels")):
            try:
                rel_root = ET.fromstring(zf.read(rel_name))
                for rel in rel_root:
                    target = rel.attrib.get("Target", "")
                    rtype = rel.attrib.get("Type", "")
                    tmode = rel.attrib.get("TargetMode", "")
                    if target.lower().startswith("file://") or LOCAL_PATH.search(target):
                        add_line_finding(
                            findings, path, 1, "local-path",
                            f"DOCX relationship ({rel_name}) links to local filesystem path: {target}",
                            1, "error",
                        )
                    elif rtype.endswith("/image") and tmode.lower() == "external":
                        add_line_finding(
                            findings, path, 1, "docx-external-image",
                            f"DOCX links external unembedded image ({target}); embed images so figures do not break on portal conversion",
                            1, "error",
                        )
            except ET.ParseError:
                pass

        # 8. Zero-byte embedded media
        for info in zf.infolist():
            if info.filename.startswith("word/media/") and not info.is_dir() and info.file_size == 0:
                add_line_finding(
                    findings, path, 1, "docx-broken-media",
                    f"DOCX contains 0-byte embedded media entry: {info.filename}",
                    1, "error",
                )


# ---------------------------------------------------------------------------
# 2. PDF carrier hygiene (encryption, fonts, links, blank pages, double-blind)
# ---------------------------------------------------------------------------

def _extract_pdf_metadata_stdlib(path: Path) -> tuple[dict[str, str], bool]:
    """Lightweight stdlib PDF metadata & /Encrypt check when pymupdf/pypdf are absent."""
    out: dict[str, str] = {}
    encrypted = False
    try:
        raw = path.read_bytes()
        head_tail = raw[:65536] + b"\n" + raw[-65536:]
        text = head_tail.decode("latin-1", errors="ignore")
        if re.search(r"/Encrypt\b", text):
            encrypted = True
        for key in ("Author", "Creator", "Producer", "Title", "Subject"):
            m = re.search(rf"/{key}\s*\(([^()\\]{{1,200}})\)", text)
            if m:
                out[key.lower()] = m.group(1).strip()
    except OSError:
        pass
    return out, encrypted


def check_pdf_carrier_hygiene(
    path: Path,
    findings: list[Finding],
    *,
    double_blind: bool = False,
    submission_gate: bool = False,
) -> None:
    """Audit PDF encryption/locks, font embedding, local hyperlinks, blank pages, and double-blind metadata."""
    if path.suffix.lower() != ".pdf" or not path.is_file():
        return

    meta: dict[str, str] = {}
    try:
        import pymupdf  # type: ignore

        try:
            doc = pymupdf.open(str(path))
        except Exception as exc:
            add_line_finding(
                findings, path, 1, "pdf-corrupt",
                f"corrupt or unreadable PDF: {exc}",
                1, "error",
            )
            return

        with doc:
            meta = {str(k).lower(): str(v or "").strip() for k, v in (doc.metadata or {}).items()}
            if doc.needs_pass or doc.is_encrypted or bool(meta.get("encryption")):
                add_line_finding(
                    findings, path, 1, "pdf-encrypted",
                    "PDF is encrypted or permission-locked; remove password/security restrictions before submission",
                    1, "error",
                )
                if doc.needs_pass:
                    return

            if len(doc) == 0:
                add_line_finding(
                    findings, path, 1, "pdf-corrupt",
                    "PDF has 0 pages",
                    1, "error",
                )
                return

            if submission_gate:
                unemb_non_base14: set[str] = set()
                unemb_base14: set[str] = set()
                blank_pages: list[int] = []
                local_link_hits: list[tuple[int, str]] = []
                scan_pages = min(len(doc), 50)
                for idx in range(scan_pages):
                    page = doc[idx]
                    # Font embedding check
                    for f in page.get_fonts(full=True):
                        ext_flag = f[1]
                        ftype = f[2]
                        basefont = str(f[3] or "").strip()
                        if ext_flag == "n/a" and ftype != "Type3" and basefont:
                            if basefont in _BASE14_FONTS:
                                unemb_base14.add(basefont)
                            else:
                                unemb_non_base14.add(basefont)
                    # Local filesystem hyperlinks
                    for link in page.get_links():
                        uri = str(link.get("uri") or link.get("file") or "").strip()
                        if uri and (uri.lower().startswith("file://") or LOCAL_PATH.search(uri)):
                            local_link_hits.append((idx + 1, uri))
                    # Blank page detection
                    if (
                        not page.get_text("text").strip()
                        and not page.get_images()
                        and not page.get_drawings()
                    ):
                        blank_pages.append(idx + 1)

                if unemb_non_base14:
                    sample = ", ".join(sorted(unemb_non_base14)[:6])
                    add_line_finding(
                        findings, path, 1, "pdf-unembedded-font",
                        f"PDF contains unembedded non-standard font(s) ({sample}); embed all fonts to avoid rendering substitution",
                        1, "warn",
                    )
                elif unemb_base14:
                    sample = ", ".join(sorted(unemb_base14)[:6])
                    add_line_finding(
                        findings, path, 1, "pdf-unembedded-font",
                        f"PDF references unembedded Base-14 font(s) ({sample}); embed all fonts if required by strict portals (e.g., IEEE PDF eXpress)",
                        1, "warn",
                    )
                for pg_no, uri in local_link_hits[:5]:
                    add_line_finding(
                        findings, path, pg_no, "local-path",
                        f"PDF page {pg_no} links to local filesystem path: {uri}",
                        1, "error",
                    )
                if blank_pages:
                    pg_list = ", ".join(str(p) for p in blank_pages[:6])
                    add_line_finding(
                        findings, path, blank_pages[0], "pdf-blank-page",
                        f"PDF contains empty/blank page(s): {pg_list}",
                        1, "warn",
                    )
    except ImportError:
        try:
            from pypdf import PdfReader  # type: ignore

            try:
                reader = PdfReader(str(path))
            except Exception as exc:
                add_line_finding(findings, path, 1, "pdf-corrupt", f"corrupt or unreadable PDF: {exc}", 1, "error")
                return
            if reader.is_encrypted:
                add_line_finding(
                    findings, path, 1, "pdf-encrypted",
                    "PDF is encrypted or permission-locked; remove password/security restrictions before submission",
                    1, "error",
                )
                return
            meta = {str(k).lstrip("/").lower(): str(v or "").strip() for k, v in (reader.metadata or {}).items()}
        except ImportError:
            meta, encrypted = _extract_pdf_metadata_stdlib(path)
            if encrypted:
                add_line_finding(
                    findings, path, 1, "pdf-encrypted",
                    "PDF appears encrypted (/Encrypt dictionary present); remove security restrictions before submission",
                    1, "error",
                )

    if double_blind:
        au = meta.get("author", "")
        if au and au.lower() not in _ANON_VALUES:
            add_line_finding(
                findings, path, 1, "blind-leak",
                f"PDF Author metadata exposes identity under double-blind review: {au!r}",
                1, "error",
            )


# ---------------------------------------------------------------------------
# 3. Spreadsheet (.xlsx / .xls) carrier hygiene
# ---------------------------------------------------------------------------

def check_xlsx_carrier_hygiene(
    path: Path,
    findings: list[Finding],
    *,
    double_blind: bool = False,
    submission_gate: bool = False,
) -> None:
    """Audit Excel workbooks for double-blind metadata, formula errors, external links, hidden sheets, and comments."""
    ext = path.suffix.lower()
    if not path.is_file():
        return
    if ext == ".xls":
        if submission_gate:
            add_line_finding(
                findings, path, 1, "legacy-format",
                "legacy binary .xls workbook cannot be XML-audited automatically; prefer .xlsx or .csv",
                1, "warn",
            )
        return
    if ext != ".xlsx":
        return

    try:
        zf = zipfile.ZipFile(path, "r")
    except (OSError, zipfile.BadZipFile) as exc:
        add_line_finding(findings, path, 1, "carrier-read-error", f"corrupt or unreadable XLSX archive: {exc}", 1, "error")
        return

    with zf:
        names = set(zf.namelist())
        if "xl/workbook.xml" not in names:
            add_line_finding(findings, path, 1, "carrier-read-error", "invalid XLSX archive: missing xl/workbook.xml", 1, "error")
            return

        # 1. Double-blind metadata in core.xml / app.xml
        if double_blind and "docProps/core.xml" in names:
            try:
                core_root = ET.fromstring(zf.read("docProps/core.xml"))
                hits = []
                for elem in core_root:
                    tag = elem.tag.split("}")[-1].lower()
                    val = (elem.text or "").strip()
                    if tag in {"creator", "lastmodifiedby"} and val and val.lower() not in _ANON_VALUES:
                        hits.append(f"core.{tag}={val!r}")
                if hits:
                    add_line_finding(
                        findings, path, 1, "blind-leak",
                        f"XLSX metadata exposes author identity under double-blind review ({', '.join(hits)})",
                        1, "error",
                    )
            except ET.ParseError:
                pass

        if double_blind and "docProps/app.xml" in names:
            try:
                app_root = ET.fromstring(zf.read("docProps/app.xml"))
                for elem in app_root:
                    tag = elem.tag.split("}")[-1].lower()
                    val = (elem.text or "").strip()
                    if tag in {"company", "manager"} and val and val.lower() not in _ANON_VALUES:
                        add_line_finding(
                            findings, path, 1, "blind-leak",
                            f"XLSX app.{tag} exposes identity under double-blind review: {val!r}",
                            1, "error",
                        )
            except ET.ParseError:
                pass

        # 2. Hidden sheets
        sheet_names: dict[str, str] = {}
        try:
            wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
            hidden: list[str] = []
            for idx, sheet in enumerate(wb_root.findall(f".//{S}sheet"), start=1):
                sname = sheet.attrib.get("name", f"Sheet{idx}")
                sheet_names[f"xl/worksheets/sheet{idx}.xml"] = sname
                state = (sheet.attrib.get("state") or "visible").lower()
                if state in {"hidden", "veryhidden"}:
                    hidden.append(f"{sname} ({state})")
            if submission_gate and hidden:
                add_line_finding(
                    findings, path, 1, "xlsx-hidden-sheet",
                    f"XLSX contains hidden worksheet(s): {', '.join(hidden[:5])}",
                    1, "warn",
                )
        except ET.ParseError:
            pass

        # 3. External workbook links
        ext_links = [n for n in names if n.startswith("xl/externalLinks/") and n.endswith(".xml")]
        if submission_gate and ext_links:
            add_line_finding(
                findings, path, 1, "xlsx-external-link",
                f"XLSX references {len(ext_links)} external workbook link(s); break links or paste values before submission",
                1, "warn",
            )

        # 4. Formula error cells across worksheets
        hard_errs: list[str] = []
        na_errs: list[str] = []
        for ws_name in sorted(n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)):
            try:
                ws_root = ET.fromstring(zf.read(ws_name))
            except ET.ParseError:
                continue
            label = sheet_names.get(ws_name, Path(ws_name).stem)
            for cell in ws_root.iter(S + "c"):
                if cell.attrib.get("t") == "e":
                    v = cell.find(S + "v")
                    err_val = (v.text or "").strip() if v is not None else ""
                    ref = cell.attrib.get("r", "?")
                    if err_val in _XLSX_HARD_ERRORS:
                        hard_errs.append(f"{label}!{ref}={err_val}")
                    elif err_val in _XLSX_WARN_ERRORS:
                        na_errs.append(f"{label}!{ref}={err_val}")
        if hard_errs:
            add_line_finding(
                findings, path, 1, "xlsx-formula-error",
                f"XLSX contains formula error cell(s): {', '.join(hard_errs[:8])}",
                1, "error",
            )
        if submission_gate and na_errs:
            add_line_finding(
                findings, path, 1, "xlsx-formula-error",
                f"XLSX contains formula #N/A cell(s) (verify intentional vs broken lookup): {', '.join(na_errs[:8])}",
                1, "warn",
            )

        # 5. Comments
        comment_files = sorted(n for n in names if re.fullmatch(r"xl/(?:comments\d+|threadedComments/threadedComment\d+)\.xml", n))
        if comment_files:
            cm_total = 0
            cm_authors: set[str] = set()
            for cf in comment_files:
                try:
                    c_root = ET.fromstring(zf.read(cf))
                    for el in c_root.iter():
                        local = el.tag.split("}")[-1]
                        if local in {"comment", "threadedComment"}:
                            cm_total += 1
                        elif local == "author" and (el.text or "").strip():
                            au = (el.text or "").strip()
                            if au.lower() not in _ANON_VALUES:
                                cm_authors.add(au)
                except ET.ParseError:
                    pass
            if submission_gate and cm_total:
                add_line_finding(
                    findings, path, 1, "xlsx-comments",
                    f"XLSX contains {cm_total} cell comment(s); remove internal notes before submission",
                    1, "warn",
                )
            if double_blind and cm_authors:
                add_line_finding(
                    findings, path, 1, "blind-leak",
                    f"XLSX comments expose author names under double-blind review: {', '.join(sorted(cm_authors)[:5])}",
                    1, "error",
                )

        # 6. Local filesystem hyperlinks in rels
        for rel_name in sorted(n for n in names if n.endswith(".rels")):
            try:
                rel_root = ET.fromstring(zf.read(rel_name))
                for rel in rel_root:
                    target = rel.attrib.get("Target", "")
                    if target.lower().startswith("file://") or LOCAL_PATH.search(target):
                        add_line_finding(
                            findings, path, 1, "local-path",
                            f"XLSX relationship ({rel_name}) links to local filesystem path: {target}",
                            1, "error",
                        )
            except ET.ParseError:
                pass


# ---------------------------------------------------------------------------
# 4. ODT / RTF compatibility carrier hygiene
# ---------------------------------------------------------------------------

def _read_odt_text(path: Path) -> tuple[str, str | None]:
    try:
        with zipfile.ZipFile(path, "r") as zf:
            if "content.xml" not in zf.namelist():
                return "", "invalid ODT: missing content.xml"
            root = ET.fromstring(zf.read("content.xml"))
            paras: list[str] = []
            for p in root.iter():
                if p.tag in {f"{{{ODF_TEXT_NS}}}p", f"{{{ODF_TEXT_NS}}}h"}:
                    txt = "".join(p.itertext()).strip()
                    if txt:
                        paras.append(txt)
            return "\n".join(paras), None
    except (OSError, zipfile.BadZipFile, ET.ParseError) as exc:
        return "", f"failed to read ODT: {exc}"


def check_odt_carrier_hygiene(
    path: Path,
    findings: list[Finding],
    *,
    double_blind: bool = False,
    submission_gate: bool = False,
) -> None:
    if path.suffix.lower() != ".odt" or not path.is_file():
        return
    try:
        zf = zipfile.ZipFile(path, "r")
    except (OSError, zipfile.BadZipFile) as exc:
        add_line_finding(findings, path, 1, "carrier-read-error", f"corrupt or unreadable ODT archive: {exc}", 1, "error")
        return

    with zf:
        names = set(zf.namelist())
        if double_blind and "meta.xml" in names:
            try:
                m_root = ET.fromstring(zf.read("meta.xml"))
                hits = []
                for elem in m_root.iter():
                    if elem.tag in {f"{{{ODF_DC_NS}}}creator", f"{{{ODF_META_NS}}}initial-creator"}:
                        val = (elem.text or "").strip()
                        if val and val.lower() not in _ANON_VALUES:
                            hits.append(f"{elem.tag.split('}')[-1]}={val!r}")
                if hits:
                    add_line_finding(
                        findings, path, 1, "blind-leak",
                        f"ODT meta.xml exposes author identity under double-blind review ({', '.join(hits)})",
                        1, "error",
                    )
            except ET.ParseError:
                pass
        if "content.xml" in names:
            try:
                c_root = ET.fromstring(zf.read("content.xml"))
                changes = list(c_root.iter(f"{{{ODF_TEXT_NS}}}changed-region"))
                if submission_gate and changes:
                    add_line_finding(
                        findings, path, 1, "odt-tracked-changes",
                        f"ODT contains {len(changes)} unaccepted tracked change(s)",
                        1, "warn",
                    )
                annots = list(c_root.iter(f"{{{ODF_OFFICE_NS}}}annotation"))
                if submission_gate and annots:
                    add_line_finding(
                        findings, path, 1, "odt-comments",
                        f"ODT contains {len(annots)} comment annotation(s)",
                        1, "warn",
                    )
                if double_blind:
                    c_authors = {
                        (el.text or "").strip()
                        for el in c_root.iter(f"{{{ODF_DC_NS}}}creator")
                        if (el.text or "").strip().lower() not in _ANON_VALUES
                    }
                    if c_authors:
                        add_line_finding(
                            findings, path, 1, "blind-leak",
                            f"ODT changes/comments expose author names under double-blind review: {', '.join(sorted(c_authors)[:5])}",
                            1, "error",
                        )
            except ET.ParseError:
                pass


def _read_rtf_text(path: Path) -> tuple[str, str | None]:
    try:
        raw = path.read_bytes().decode("latin-1", errors="ignore")
    except OSError as exc:
        return "", str(exc)
    # Remove info/fonttbl/colortbl/stylesheet groups
    cleaned = re.sub(r"\{\\(?:fonttbl|colortbl|stylesheet|info|pict)\b[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", " ", raw)
    cleaned = re.sub(r"\\par\b", "\n", cleaned)
    cleaned = re.sub(r"\\'[0-9a-fA-F]{2}", " ", cleaned)
    cleaned = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", cleaned)
    cleaned = cleaned.replace("{", "").replace("}", "")
    return cleaned, None


def check_rtf_carrier_hygiene(
    path: Path,
    findings: list[Finding],
    *,
    double_blind: bool = False,
    submission_gate: bool = False,
) -> None:
    if path.suffix.lower() != ".rtf" or not path.is_file():
        return
    try:
        raw = path.read_bytes().decode("latin-1", errors="ignore")
    except OSError as exc:
        add_line_finding(findings, path, 1, "carrier-read-error", str(exc), 1, "error")
        return
    if not raw.lstrip().startswith("{\\rtf"):
        add_line_finding(findings, path, 1, "carrier-read-error", "file does not start with valid {\\rtf header", 1, "error")
        return
    if double_blind:
        hits = []
        for field in ("author", "operator", "company"):
            m = re.search(rf"\{{\\{field}\s+([^}}]+)\}}", raw, re.I)
            if m:
                val = m.group(1).strip()
                if val and val.lower() not in _ANON_VALUES:
                    hits.append(f"{field}={val!r}")
        if hits:
            add_line_finding(
                findings, path, 1, "blind-leak",
                f"RTF \\info metadata exposes identity under double-blind review ({', '.join(hits)})",
                1, "error",
            )


# ---------------------------------------------------------------------------
# 5. Standalone figure hygiene (.tif/.tiff/.png/.jpg/.jpeg/.eps/.svg)
# ---------------------------------------------------------------------------

def _inspect_raster_stdlib(path: Path) -> tuple[int, int, float | None, float | None, str | None, str | None]:
    """Return (width, height, dpi_x, dpi_y, mode, error) using stdlib binary headers."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        return 0, 0, None, None, None, str(exc)
    ext = path.suffix.lower()
    if ext == ".png":
        if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
            return 0, 0, None, None, None, "invalid PNG signature"
        w, h = struct.unpack(">II", data[16:24])
        color_type = data[25] if len(data) > 25 else 0
        mode = {0: "L", 2: "RGB", 3: "P", 4: "LA", 6: "RGBA"}.get(color_type)
        dpi_x = dpi_y = None
        pos = 8
        while pos + 12 <= len(data):
            length = struct.unpack(">I", data[pos : pos + 4])[0]
            ctype = data[pos + 4 : pos + 8]
            if ctype == b"pHYs" and length == 9 and pos + 17 <= len(data):
                px, py, unit = struct.unpack(">IIB", data[pos + 8 : pos + 17])
                if unit == 1 and px > 0 and py > 0:
                    dpi_x = px * 0.0254
                    dpi_y = py * 0.0254
                break
            if ctype == b"IDAT":
                break
            pos += 12 + length
        return w, h, dpi_x, dpi_y, mode, None
    if ext in {".jpg", ".jpeg"}:
        if len(data) < 4 or data[:2] != b"\xff\xd8":
            return 0, 0, None, None, None, "invalid JPEG signature"
        dpi_x = dpi_y = None
        w = h = 0
        pos = 2
        while pos + 4 <= len(data):
            if data[pos] != 0xFF:
                pos += 1
                continue
            marker = data[pos + 1]
            if marker in {0xD8, 0xD9, 0x01} or 0xD0 <= marker <= 0xD7:
                pos += 2
                continue
            if pos + 4 > len(data):
                break
            seg_len = struct.unpack(">H", data[pos + 2 : pos + 4])[0]
            if marker == 0xE0 and seg_len >= 14 and data[pos + 4 : pos + 9] == b"JFIF\x00":
                units = data[pos + 11]
                xd, yd = struct.unpack(">HH", data[pos + 12 : pos + 16])
                if units == 1 and xd > 0 and yd > 0:
                    dpi_x, dpi_y = float(xd), float(yd)
                elif units == 2 and xd > 0 and yd > 0:
                    dpi_x, dpi_y = xd * 2.54, yd * 2.54
            elif marker in {0xC0, 0xC1, 0xC2, 0xC3} and pos + 9 <= len(data):
                h, w = struct.unpack(">HH", data[pos + 5 : pos + 9])
                break
            pos += 2 + max(seg_len, 2)
        if w == 0 or h == 0:
            return 0, 0, dpi_x, dpi_y, None, "could not read JPEG dimensions"
        return w, h, dpi_x, dpi_y, "RGB", None
    return 0, 0, None, None, None, None


def check_figure_hygiene(
    path: Path,
    findings: list[Finding],
    *,
    min_dpi: int = 300,
) -> None:
    """Audit standalone raster/vector figure files for corruption, DPI/resolution, TIFF alpha, and SVG/EPS bounds."""
    ext = path.suffix.lower()
    if not path.is_file():
        return

    if ext in _RASTER_EXTS:
        w = h = 0
        dpi_x = dpi_y = None
        mode: str | None = None
        err: str | None = None
        try:
            from PIL import Image  # type: ignore

            try:
                with Image.open(path) as im:
                    w, h = im.size
                    mode = im.mode
                    dpi_info = im.info.get("dpi")
                    if isinstance(dpi_info, tuple) and len(dpi_info) >= 2:
                        dx, dy = float(dpi_info[0]), float(dpi_info[1])
                        if dx > 0 and dy > 0:
                            dpi_x, dpi_y = dx, dy
                    im.verify()
            except Exception as exc:
                err = str(exc)
        except ImportError:
            w, h, dpi_x, dpi_y, mode, err = _inspect_raster_stdlib(path)

        if err:
            add_line_finding(findings, path, 1, "figure-corrupt", f"corrupt or unreadable image: {err}", 1, "error")
            return
        if dpi_x is not None and dpi_y is not None:
            low_dpi = min(dpi_x, dpi_y) < min_dpi - 0.5
            # Print TIFFs are audited strictly on DPI tag; PNG/JPEG screen DPI tags (72/96/144)
            # are only flagged when pixel dimensions are also too small for a single journal column.
            if low_dpi and (ext in {".tif", ".tiff"} or (w > 0 and h > 0 and max(w, h) < 1200)):
                add_line_finding(
                    findings, path, 1, "figure-low-dpi",
                    f"raster figure resolution is {dpi_x:.0f}x{dpi_y:.0f} DPI ({w}x{h} px), below {min_dpi} DPI publication minimum",
                    1, "warn",
                )
        elif w > 0 and h > 0 and max(w, h) < 900:
            add_line_finding(
                findings, path, 1, "figure-low-res",
                f"raster figure has no DPI metadata and low pixel dimensions ({w}x{h} px; <900 px on long edge)",
                1, "warn",
            )
        if ext in {".tif", ".tiff"} and mode and ("A" in mode):
            add_line_finding(
                findings, path, 1, "figure-tiff-alpha",
                f"TIFF figure uses alpha/transparency channel ({mode}); flatten onto white background (RGB/CMYK/L) if required by production",
                1, "warn",
            )
        return

    if ext == ".svg":
        try:
            raw = path.read_text(encoding="utf-8", errors="ignore")
            root = ET.fromstring(raw)
        except (OSError, ET.ParseError) as exc:
            add_line_finding(findings, path, 1, "figure-corrupt", f"corrupt or unreadable SVG: {exc}", 1, "error")
            return
        if not root.attrib.get("viewBox") and not (root.attrib.get("width") and root.attrib.get("height")):
            add_line_finding(
                findings, path, 1, "figure-svg-bounds",
                "SVG lacks viewBox and width/height attributes; may clip or scale unpredictably",
                1, "warn",
            )
        for el in root.iter():
            for attr, val in el.attrib.items():
                if attr.endswith("href") and val and not val.startswith("data:"):
                    if val.lower().startswith("file://") or LOCAL_PATH.search(val):
                        add_line_finding(
                            findings, path, 1, "local-path",
                            f"SVG references local filesystem asset: {val}",
                            1, "error",
                        )
        return

    if ext == ".eps":
        try:
            head = path.read_bytes()[:4096].decode("latin-1", errors="ignore")
        except OSError as exc:
            add_line_finding(findings, path, 1, "figure-corrupt", str(exc), 1, "error")
            return
        if "%!PS-Adobe" not in head and not head.startswith("\xc5\xd0\xd3\xc6"):
            add_line_finding(findings, path, 1, "figure-corrupt", "EPS lacks valid PostScript header (%!PS-Adobe)", 1, "error")
        elif "%%BoundingBox" not in head and "%%HiResBoundingBox" not in head:
            add_line_finding(
                findings, path, 1, "figure-eps-bbox",
                "EPS header lacks %%BoundingBox; verify cropping before submission",
                1, "warn",
            )


def check_carrier_hygiene(
    path: Path,
    findings: list[Finding],
    *,
    double_blind: bool = False,
    submission_gate: bool = False,
    min_figure_dpi: int = 300,
) -> None:
    """Dispatch carrier-specific metadata and packaging hygiene checks."""
    ext = path.suffix.lower()
    if ext in {".docx", ".docm", ".doc"}:
        check_docx_carrier_hygiene(path, findings, double_blind=double_blind, submission_gate=submission_gate)
    elif ext == ".pdf":
        check_pdf_carrier_hygiene(path, findings, double_blind=double_blind, submission_gate=submission_gate)
    elif ext in {".xlsx", ".xls"}:
        check_xlsx_carrier_hygiene(path, findings, double_blind=double_blind, submission_gate=submission_gate)
    elif ext == ".odt":
        check_odt_carrier_hygiene(path, findings, double_blind=double_blind, submission_gate=submission_gate)
    elif ext == ".rtf":
        check_rtf_carrier_hygiene(path, findings, double_blind=double_blind, submission_gate=submission_gate)
    elif ext in _FIGURE_EXTS:
        check_figure_hygiene(path, findings, min_dpi=min_figure_dpi)


# ---------------------------------------------------------------------------
# 6. Invisible characters & low-false-positive typography hygiene
# ---------------------------------------------------------------------------

_CJK_META_LINE_RE = re.compile(
    r"^(?:\*\*|【)?(?:摘\s*要|关\s*键\s*词|第一作者简介|通讯作者简介|作者简介|"
    r"中图分类号|文献标志码|基金项目|收稿日期|修回日期|致\s*谢|附\s*表|"
    r"Abstract|Key\s*words|About\s+the)(?:\*\*|】)?(?:\s|[:：]|$)",
    re.I,
)
_CJK_LEADING_NUM_RE = re.compile(
    r"^(?:\*{0,2}(?:图|表|附表|附图)\s*[A-Za-z0-9.\-]+\*{0,2}\s+|"
    r"(?:[\(（]?\d+(?:\.\d+)*[\)）\.、]?|[一二三四五六七八九十]+、|[-*+])\s+)"
)
_CJK_EXTRA_SPACE_RE = re.compile(
    r"([\u4e00-\u9fff])[ ]([A-Za-z0-9])|([A-Za-z0-9])[ ]([\u4e00-\u9fff])"
)
_TEX_INLINE_CMD_RE = re.compile(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?(?:\{[^}]*\})?")


_CJK_AUTHOR_LINE_RE = re.compile(r"[\u4e00-\u9fff]\d+(?:,\d+)*")
_CJK_AFFIL_POSTCODE_RE = re.compile(r"^(?:\d+\s+)?[\u4e00-\u9fff].*[，,\s]\d{6}\s*$")


def _find_cjk_extra_spaces(line: str, *, is_tex: bool = False) -> list[tuple[int, str]]:
    """Return (1-based col, short snippet) hits for superfluous ASCII spaces between Han and Latin/digit tokens."""
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "![", ">", "|", "<!--", "---", "$$", "\\")):
        return []
    if _CJK_META_LINE_RE.match(stripped):
        return []
    # Skip Chinese author-byline rows (e.g. '杜钱敏1 宋 昊1,2 李 梅1') and affiliation-postcode rows
    if not re.search(r"[。！？；]", stripped) and len(_CJK_AUTHOR_LINE_RE.findall(stripped)) >= 2:
        return []
    if _CJK_AFFIL_POSTCODE_RE.match(stripped) and "。" not in stripped:
        return []
    # Skip mostly-Latin lines (e.g. English title/abstract/captions/author affiliations)
    if len(re.findall(r"[\u4e00-\u9fff]", stripped)) < 4:
        return []

    # Mask regions where ASCII spaces are intentional while preserving character offsets
    masked = line
    for pat in (
        re.compile(r"`[^`]+`"),
        re.compile(r"\$[^$\n]+\$"),
        re.compile(r"https?://\S+"),
        re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    ):
        masked = pat.sub(lambda m: "_" * len(m.group(0)), masked)
    if is_tex:
        masked = _TEX_INLINE_CMD_RE.sub(lambda m: "_" * len(m.group(0)), masked)

    # Exempt leading section/list/caption prefixes (e.g. '1 引言', '(1) 正文', '**图1** 标题')
    lead_ws = len(line) - len(line.lstrip())
    m_lead = _CJK_LEADING_NUM_RE.match(stripped)
    min_pos = lead_ws + (m_lead.end() if m_lead else 0)

    hits: list[tuple[int, str]] = []
    for m in _CJK_EXTRA_SPACE_RE.finditer(masked):
        if m.start() < min_pos:
            continue
        # Extract compact context around the single space for actionable reporting
        s = max(0, m.start() - 2)
        e = min(len(line), m.end() + 4)
        snippet = line[s:e].strip()
        hits.append((m.start() + 1, snippet))
    return hits


def check_invisible_and_typography(
    path: Path,
    lines: list[str],
    ref_idx: int,
    cap_idx: int,
    cjk_doc: bool,
    findings: list[Finding],
    *,
    is_tex: bool = False,
) -> None:
    """Detect invisible whitespace (e.g. U+00A0/U+200B), mixed dashes, mixed quotes, and CJK extra spaces."""
    inv_counts: Counter[str] = Counter()
    inv_first: dict[str, tuple[int, int]] = {}
    mixed_dash_tokens: list[tuple[int, int, str]] = []
    cjk_space_hits: list[tuple[int, int, str]] = []
    straight_ap = 0
    curly_ap = 0
    ap_first_ln = 0
    straight_dq = 0
    curly_dq = 0
    dq_first_ln = 0
    in_fence = False

    for ln_idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        # 1. Invisible/special whitespace across the entire document
        for col_i, ch in enumerate(line, start=1):
            if ch in _INVISIBLE_CHARS:
                inv_counts[ch] += 1
                inv_first.setdefault(ch, (ln_idx, col_i))
            elif not cjk_doc and ch == "\u3000":
                inv_counts[ch] += 1
                inv_first.setdefault(ch, (ln_idx, col_i))

        # Skip references (preserve cited titles), markdown tables, and TeX comment lines
        if ref_idx <= ln_idx - 1 < cap_idx:
            continue
        if not stripped or stripped.startswith(("|", "<!--", "---")):
            continue
        if is_tex and stripped.startswith("%"):
            continue

        # 2. Mixed hyphen and en-dash inside the SAME compound token (e.g. kaolinite–pyrite-enriched)
        for m in _MIXED_DASH_TOKEN_RE.finditer(line):
            mixed_dash_tokens.append((ln_idx, m.start() + 1, m.group(0)))

        # 2b. Superfluous ASCII spaces between Han characters and Latin/digit tokens in Chinese manuscripts
        if cjk_doc:
            for col_hit, snip in _find_cjk_extra_spaces(line, is_tex=is_tex):
                cjk_space_hits.append((ln_idx, col_hit, snip))

        # 3. Mixed straight vs curly quotes in non-TeX English prose
        if not cjk_doc and not is_tex and not stripped.startswith(">"):
            # Strip inline code and URLs before counting quotes
            clean_ln = re.sub(r"`[^`]+`|https?://\S+", "", line)
            s_ap = len(re.findall(r"[A-Za-z]'[A-Za-z]", clean_ln))
            c_ap = len(re.findall(r"[A-Za-z]\u2019[A-Za-z]", clean_ln))
            if s_ap:
                straight_ap += s_ap
                ap_first_ln = ap_first_ln or ln_idx
            if c_ap:
                curly_ap += c_ap
            s_dq = clean_ln.count('"')
            c_dq = clean_ln.count("\u201c") + clean_ln.count("\u201d")
            if s_dq:
                straight_dq += s_dq
                dq_first_ln = dq_first_ln or ln_idx
            if c_dq:
                curly_dq += c_dq

    for ch, cnt in inv_counts.items():
        ln, col = inv_first[ch]
        label = _INVISIBLE_CHARS.get(ch, f"ideographic space (U+{ord(ch):04X}) in English text")
        add_line_finding(
            findings, path, ln, "invisible-char",
            f"{label} appears {cnt} time(s) (first at L{ln}:{col}); replace with standard ASCII space unless required",
            col, "warn",
        )

    if mixed_dash_tokens:
        ln, col, _ = mixed_dash_tokens[0]
        samples = ", ".join(dict.fromkeys(t for _, _, t in mixed_dash_tokens[:4]))
        add_line_finding(
            findings, path, ln, "word-dash-mix",
            f"mixed en-dash and hyphen within same compound ({samples}); unify dash style",
            col, "warn",
        )

    if len(cjk_space_hits) >= 3:
        ln, col, _ = cjk_space_hits[0]
        samples = ", ".join(repr(s) for s in dict.fromkeys(t for _, _, t in cjk_space_hits[:4]))
        add_line_finding(
            findings, path, ln, "cjk-extra-space",
            f"superfluous ASCII spaces between Chinese text and Latin/digits appear {len(cjk_space_hits)} time(s) "
            f"(first at L{ln}:{col}; e.g. {samples}); remove extra spaces in Chinese prose (keep number-unit spaces like '42.2 m')",
            col, "warn",
        )

    min_mix = 2 if len(lines) < 40 else 3
    if straight_ap >= min_mix and curly_ap >= min_mix and min(straight_ap, curly_ap) / (straight_ap + curly_ap) >= 0.05:
        add_line_finding(
            findings, path, ap_first_ln or 1, "quote-style-mix",
            f"mixed straight apostrophes ({straight_ap}) and curly apostrophes ({curly_ap}); unify quote typography",
            1, "warn",
        )
    if straight_dq >= min_mix and curly_dq >= min_mix and min(straight_dq, curly_dq) / (straight_dq + curly_dq) >= 0.05:
        add_line_finding(
            findings, path, dq_first_ln or 1, "quote-style-mix",
            f"mixed straight double quotes ({straight_dq}) and curly double quotes ({curly_dq}); unify quote typography",
            1, "warn",
        )


# ---------------------------------------------------------------------------
# 7. LaTeX source bundle checks (multi-file assets, case sensitivity, labels, blind)
# ---------------------------------------------------------------------------

def _extract_tex_title(text: str) -> str | None:
    stripped = _strip_tex_comments(text)
    m = re.search(r"\\title(?:\[[^\]]*\])?\s*\{", stripped)
    if not m:
        return None
    res = _extract_braced_arg(stripped, m.end() - 1)
    if not res:
        return None
    cleaned = _clean_tex_inline(res[0])
    return cleaned if len(cleaned.split()) >= 3 else None


def _extract_tex_affiliations(text: str) -> list[str]:
    """Extract explicitly indexed LaTeX affiliations (e.g. \\affil[1]{...}); skips unindexed per-author affiliations."""
    stripped = _strip_tex_comments(text)
    out: list[str] = []
    seen_keys: set[str] = set()
    for m in re.finditer(r"\\(?:affil|affiliation|address|institute)\s*\[([^\]]+)\]\s*\{", stripped):
        key = m.group(1).strip()
        if not key or key in seen_keys:
            continue
        res = _extract_braced_arg(stripped, m.end() - 1)
        if not res:
            continue
        cleaned = _clean_tex_inline(res[0])
        if len(cleaned) >= 8 and any(k in cleaned.lower() for k in _AFFIL_KEYWORDS):
            seen_keys.add(key)
            out.append(cleaned)
    return out


def _find_tex_body_bounds(lines: list[str]) -> tuple[int, int]:
    """Return (body_start_idx, bib_start_idx) 0-based for a .tex file."""
    body_start = 0
    bib_start = len(lines)
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("%"):
            continue
        if "\\begin{document}" in s:
            body_start = i + 1
        if "\\begin{thebibliography}" in s or re.search(r"\\bibliography\s*\{", s):
            bib_start = i
            break
    return body_start, bib_start


def _resolve_tex_asset(
    raw_ref: str,
    root_dir: Path,
    file_dir: Path,
    graphics_dirs: list[str],
    rel_exact: set[str],
    rel_lower_map: dict[str, str],
    exts: tuple[str, ...],
) -> tuple[str, str | None]:
    """Return ('ok', matched) | ('case', actual_rel) | ('missing', None)."""
    norm = raw_ref.strip().replace("\\", "/")
    if norm.startswith("./"):
        norm = norm[2:]

    search_prefixes = [""]
    for gdir in graphics_dirs:
        g = gdir.strip().replace("\\", "/").lstrip("./")
        if g and not g.endswith("/"):
            g += "/"
        if g and g not in search_prefixes:
            search_prefixes.append(g)

    try:
        sub_rel = file_dir.relative_to(root_dir).as_posix()
        if sub_rel and sub_rel != ".":
            pref = sub_rel.rstrip("/") + "/"
            if pref not in search_prefixes:
                search_prefixes.append(pref)
    except ValueError:
        pass

    candidates: list[str] = []
    has_ext = bool(Path(norm).suffix)
    for pref in search_prefixes:
        base_c = f"{pref}{norm}" if not norm.startswith(pref) else norm
        base_c = re.sub(r"/+", "/", base_c).lstrip("/")
        if has_ext:
            candidates.append(base_c)
        else:
            candidates.append(base_c)
            for ext in exts:
                candidates.append(base_c + ext)

    for cand in candidates:
        if cand in rel_exact:
            return "ok", cand
    for cand in candidates:
        actual = rel_lower_map.get(cand.lower())
        if actual is not None:
            return "case", actual
    return "missing", None


def check_latex_pack(
    pack_root: Path,
    tex_files: list[Path],
    all_files: list[Path],
    findings: list[Finding],
    notices: list[str],
    *,
    double_blind: bool = False,
    submission_gate: bool = True,
) -> None:
    """Audit a LaTeX submission bundle: multi-file labels/refs, asset resolution, case mismatches, bib, and blinding."""
    if not tex_files:
        return

    rel_exact: set[str] = set()
    rel_lower_map: dict[str, str] = {}
    has_subfolders = False
    has_bbl = False
    for fp in all_files:
        try:
            rel = fp.relative_to(pack_root).as_posix()
        except ValueError:
            continue
        rel_exact.add(rel)
        rel_lower_map[rel.lower()] = rel
        if "/" in rel:
            has_subfolders = True
        if fp.suffix.lower() == ".bbl":
            has_bbl = True

    if submission_gate and has_subfolders:
        notices.append(
            "[NOTICE] LaTeX bundle uses subfolders; arXiv/Overleaf accept subfolders, but some portals (e.g., Editorial Manager) require a flat directory."
        )

    # First pass: read texts, collect \graphicspath and document trees per \documentclass root
    tex_texts: dict[Path, str] = {}
    tex_no_cm: dict[Path, str] = {}
    graphics_dirs: list[str] = []
    uses_cite = False
    bib_refs: list[tuple[Path, int, str]] = []

    label_re = re.compile(r"\\label\{([^}]+)\}")
    ref_re = re.compile(r"\\(?:eq|auto|page|[Cc])?ref\*?\{([^}]+)\}")
    cite_re = re.compile(r"\\cite[a-z]*\*?(?:\[[^\]]*\])*\{[^}]+\}")
    verb_env_re = re.compile(r"(?s)\\begin\{(verbatim\*?|lstlisting|minted|comment)\}.*?\\end\{\1\}")
    incl_img_re = re.compile(r"\\includegraphics\*?(?:\[[^\]]*\])?\{([^}]+)\}")
    incl_tex_re = re.compile(r"\\(?:input|include)\s*\{([^}]+)\}")
    bib_cmd_re = re.compile(r"\\(?:bibliography|addbibresource)\s*\{([^}]+)\}")

    rel_to_tex: dict[str, Path] = {}
    for tf in tex_files:
        txt, err = read_text(tf)
        if err and not txt:
            continue
        tex_texts[tf] = txt
        no_verb = verb_env_re.sub(lambda m: "\n" * m.group(0).count("\n"), txt)
        no_cm = _strip_tex_comments(no_verb)
        tex_no_cm[tf] = no_cm
        try:
            rel_to_tex[tf.relative_to(pack_root).as_posix()] = tf
        except ValueError:
            pass
        for gm in re.finditer(r"\\graphicspath\s*\{", no_cm):
            res = _extract_braced_arg(no_cm, gm.end() - 1)
            if res:
                for sub in re.findall(r"\{([^{}]+)\}", res[0]):
                    if sub.strip() and sub.strip() not in graphics_dirs:
                        graphics_dirs.append(sub.strip())
        if cite_re.search(no_cm):
            uses_cite = True

    # Build independent document trees rooted at each \documentclass file
    roots = [tf for tf, nc in tex_no_cm.items() if re.search(r"\\documentclass\b", nc)]
    if not roots:
        doc_groups: list[list[Path]] = [list(tex_no_cm.keys())]
    else:
        doc_groups = []
        claimed: set[Path] = set()
        for root_tf in roots:
            group: list[Path] = []
            stack = [root_tf]
            seen_g: set[Path] = set()
            while stack:
                cur = stack.pop()
                if cur in seen_g or cur not in tex_no_cm:
                    continue
                seen_g.add(cur)
                claimed.add(cur)
                group.append(cur)
                for m in incl_tex_re.finditer(tex_no_cm[cur]):
                    ref = m.group(1).strip()
                    if not ref or "#" in ref or "\\" in ref or LOCAL_PATH.search(ref) or ref.startswith("/"):
                        continue
                    st, matched = _resolve_tex_asset(ref, pack_root, cur.parent, [], rel_exact, rel_lower_map, (".tex",))
                    if st == "ok" and matched and matched in rel_to_tex:
                        stack.append(rel_to_tex[matched])
            doc_groups.append(group)
        orphans = [tf for tf in tex_no_cm if tf not in claimed]
        if orphans:
            if len(doc_groups) == 1:
                doc_groups[0].extend(orphans)
            else:
                doc_groups.append(orphans)

    # Check \label / \ref per independent document tree
    for group in doc_groups:
        group_labels: dict[str, tuple[Path, int]] = {}
        group_refs: list[tuple[Path, int, str]] = []
        for tf in group:
            lines_nc = tex_no_cm[tf].splitlines()
            for ln_i, line in enumerate(lines_nc, start=1):
                if re.match(r"^\s*\\(?:re)?newcommand|^\s*\\def\b", line):
                    continue
                for m in label_re.finditer(line):
                    key = m.group(1)
                    if re.search(r"\s", key):
                        add_line_finding(
                            findings, tf, ln_i, "tex-label-space",
                            f"LaTeX \\label{{{key}}} contains whitespace",
                            m.start() + 1, "error",
                        )
                    k = key.strip()
                    if k and k in group_labels:
                        prev_f, prev_ln = group_labels[k]
                        # Skip mutually exclusive \if...\else...\fi branches in the same file
                        between = "\n".join(lines_nc[max(0, prev_ln - 1) : ln_i]) if prev_f == tf and ln_i - prev_ln <= 12 else ""
                        if not re.search(r"\\else\b", between):
                            add_line_finding(
                                findings, tf, ln_i, "tex-label-dup",
                                f"duplicate LaTeX \\label{{{k}}} (first defined at {prev_f.name}:{prev_ln})",
                                m.start() + 1, "error",
                            )
                    elif k:
                        group_labels[k] = (tf, ln_i)
                for m in ref_re.finditer(line):
                    for raw_k in m.group(1).split(","):
                        k = raw_k.strip()
                        if k and "#" not in k and "\\" not in k:
                            group_refs.append((tf, ln_i, k))
        if group_labels:
            seen_missing: set[str] = set()
            for tf, ln_i, k in group_refs:
                if k not in group_labels and k not in seen_missing:
                    seen_missing.add(k)
                    add_line_finding(
                        findings, tf, ln_i, "tex-ref-missing",
                        f"LaTeX \\ref{{{k}}} has no matching \\label{{{k}}} in the LaTeX document",
                        1, "error",
                    )

    # Second pass: asset resolution, absolute paths, bib check, double-blind TeX checks
    for tf, txt in tex_texts.items():
        no_cm = tex_no_cm[tf]
        lines_nc = no_cm.splitlines()
        raw_lines = txt.splitlines()

        for ln_i, line in enumerate(lines_nc, start=1):
            if re.match(r"^\s*\\(?:re)?newcommand|^\s*\\def\b", line):
                continue

            # \includegraphics
            for m in incl_img_re.finditer(line):
                ref = m.group(1).strip()
                if not ref or "#" in ref or "\\" in ref:
                    continue
                if Path(ref).stem.lower() in _TEX_BUILTIN_IMAGES:
                    continue
                if LOCAL_PATH.search(ref) or ref.startswith("/"):
                    add_line_finding(
                        findings, tf, ln_i, "local-path",
                        f"LaTeX \\includegraphics uses absolute local path: {ref}",
                        m.start() + 1, "error",
                    )
                    continue
                status, actual = _resolve_tex_asset(
                    ref, pack_root, tf.parent, graphics_dirs, rel_exact, rel_lower_map, _TEX_IMAGE_EXTS
                )
                if status == "case":
                    add_line_finding(
                        findings, tf, ln_i, "tex-case-mismatch",
                        f"LaTeX image reference {ref!r} differs in letter case from file {actual!r} (fails on Linux build servers)",
                        m.start() + 1, "error",
                    )
                elif status == "missing":
                    add_line_finding(
                        findings, tf, ln_i, "tex-missing-asset",
                        f"LaTeX image referenced by \\includegraphics{{{ref}}} not found in submission bundle",
                        m.start() + 1, "error",
                    )

            # \input / \include
            for m in incl_tex_re.finditer(line):
                ref = m.group(1).strip()
                if not ref or "#" in ref or "\\" in ref:
                    continue
                if LOCAL_PATH.search(ref) or ref.startswith("/"):
                    add_line_finding(
                        findings, tf, ln_i, "local-path",
                        f"LaTeX \\input/\\include uses absolute local path: {ref}",
                        m.start() + 1, "error",
                    )
                    continue
                status, actual = _resolve_tex_asset(
                    ref, pack_root, tf.parent, [], rel_exact, rel_lower_map, (".tex",)
                )
                if status == "case":
                    add_line_finding(
                        findings, tf, ln_i, "tex-case-mismatch",
                        f"LaTeX \\input{{{ref}}} differs in letter case from file {actual!r} (fails on Linux build servers)",
                        m.start() + 1, "error",
                    )
                elif status == "missing":
                    add_line_finding(
                        findings, tf, ln_i, "tex-missing-asset",
                        f"LaTeX subfile referenced by \\input{{{ref}}} not found in submission bundle",
                        m.start() + 1, "error",
                    )

            # \bibliography / \addbibresource
            for m in bib_cmd_re.finditer(line):
                for raw_b in m.group(1).split(","):
                    b = raw_b.strip()
                    if not b or "#" in b or "\\" in b:
                        continue
                    if LOCAL_PATH.search(b) or b.startswith("/"):
                        add_line_finding(
                            findings, tf, ln_i, "local-path",
                            f"LaTeX bibliography uses absolute local path: {b}",
                            m.start() + 1, "error",
                        )
                        continue
                    bib_refs.append((tf, ln_i, b))

        # Double-blind TeX checks: \hypersetup{pdfauthor=...} and author/comment leaks
        if double_blind:
            m_pdfau = re.search(r"pdfauthor\s*=\s*(?:\{([^}]*)\}|([^,\}\n]+))", no_cm, re.I)
            if m_pdfau:
                val = (m_pdfau.group(1) or m_pdfau.group(2) or "").strip()
                if val and val.lower() not in _ANON_VALUES:
                    add_line_finding(
                        findings, tf, 1, "blind-leak",
                        f"LaTeX hypersetup pdfauthor exposes author identity under double-blind review: {val!r}",
                        1, "error",
                    )
            for ln_i, raw_ln in enumerate(raw_lines, start=1):
                m_cm = re.search(r"(?<!\\)%(.*)$", raw_ln)
                if m_cm:
                    cm_txt = m_cm.group(1)
                    if _EMAIL_RE.search(cm_txt) or re.search(r"github\.com/[A-Za-z0-9_-]+", cm_txt, re.I):
                        add_line_finding(
                            findings, tf, ln_i, "blind-leak",
                            "LaTeX % comment contains email or repository handle under double-blind review",
                            m_cm.start() + 1, "error",
                        )

    # Bibliography presence check (only warn if \bibliography is called and neither .bib nor .bbl exists)
    if bib_refs:
        for tf, ln_i, b in bib_refs:
            status, actual = _resolve_tex_asset(
                b, pack_root, tf.parent, [], rel_exact, rel_lower_map, (".bib",)
            )
            if status == "case":
                add_line_finding(
                    findings, tf, ln_i, "tex-case-mismatch",
                    f"LaTeX bibliography {b!r} differs in letter case from file {actual!r}",
                    1, "error",
                )
            elif status == "missing" and not has_bbl and uses_cite:
                add_line_finding(
                    findings, tf, ln_i, "tex-bib-missing",
                    f"LaTeX bibliography {b!r} not found and no precompiled .bbl is present in bundle",
                    1, "warn",
                )


# ---------------------------------------------------------------------------
# 8. Archive hygiene (.zip / .tar.gz / .tgz)
# ---------------------------------------------------------------------------

def _list_archive_members(path: Path) -> tuple[list[tuple[str, int]], str | None]:
    """Return list of (member_path, size_bytes) for a .zip or .tar.* archive."""
    low = path.name.lower()
    try:
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path, "r") as zf:
                return [(i.filename, i.file_size) for i in zf.infolist() if not i.is_dir()], None
        if path.suffix.lower() == ".tgz" or any(low.endswith(s) for s in _ARCHIVE_SUFFIXES):
            with tarfile.open(path, "r:*") as tf:
                return [(m.name, m.size) for m in tf.getmembers() if m.isfile()], None
    except (OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
        return [], f"corrupt or unreadable archive: {exc}"
    return [], None


def check_archive_hygiene(
    path: Path,
    findings: list[Finding],
    notices: list[str],
    *,
    double_blind: bool = False,
    submission_gate: bool = True,
    inspect_nested_tex: bool = True,
) -> None:
    """Audit .zip/.tar.gz attachments for OS/build junk, double-blind leaks, and nested LaTeX bundles."""
    members, err = _list_archive_members(path)
    if err:
        add_line_finding(findings, path, 1, "carrier-read-error", err, 1, "error")
        return

    junk_hits: list[str] = []
    tex_junk_hits: list[str] = []
    has_tex = False
    for mname, _size in members:
        parts = [p for p in mname.replace("\\", "/").split("/") if p]
        base_low = parts[-1].lower() if parts else ""
        if any(p.lower() in _SYSTEM_JUNK_DIRS for p in parts[:-1]) or base_low in _SYSTEM_JUNK_NAMES:
            junk_hits.append(mname)
        elif _is_tex_build_artifact(base_low):
            tex_junk_hits.append(mname)
        if base_low.endswith(".tex"):
            has_tex = True

    if submission_gate and junk_hits:
        add_line_finding(
            findings, path, 1, "pack-junk-file",
            f"archive contains OS/VCS junk ({', '.join(junk_hits[:5])}); clean before submission",
            1, "warn",
        )
    if submission_gate and tex_junk_hits:
        add_line_finding(
            findings, path, 1, "tex-build-artifact",
            f"archive contains LaTeX build artifacts ({', '.join(tex_junk_hits[:5])}); remove temporary compilation files",
            1, "warn",
        )

    # If archive is a LaTeX bundle and caller requested nested audit, unpack safely into temp dir
    if inspect_nested_tex and has_tex:
        with tempfile.TemporaryDirectory(prefix="sme_pack_") as tmp:
            tmp_root = Path(tmp)
            try:
                if path.suffix.lower() == ".zip":
                    with zipfile.ZipFile(path, "r") as zf:
                        for info in zf.infolist():
                            if info.is_dir():
                                continue
                            dest = (tmp_root / info.filename).resolve()
                            if not str(dest).startswith(str(tmp_root.resolve())):
                                continue
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            dest.write_bytes(zf.read(info.filename))
                else:
                    with tarfile.open(path, "r:*") as tf:
                        for m in tf.getmembers():
                            if not m.isfile():
                                continue
                            dest = (tmp_root / m.name).resolve()
                            if not str(dest).startswith(str(tmp_root.resolve())):
                                continue
                            fobj = tf.extractfile(m)
                            if fobj is not None:
                                dest.parent.mkdir(parents=True, exist_ok=True)
                                dest.write_bytes(fobj.read())
            except Exception:
                return
            extracted = sorted(p for p in tmp_root.rglob("*") if p.is_file())
            # Strip single top-level wrapper folder if archive packed one
            top_entries = list(tmp_root.iterdir())
            root_dir = top_entries[0] if len(top_entries) == 1 and top_entries[0].is_dir() else tmp_root
            tex_list = [p for p in extracted if p.suffix.lower() == ".tex"]
            nested_findings: list[Finding] = []
            check_latex_pack(
                root_dir, tex_list, extracted, nested_findings, notices,
                double_blind=double_blind, submission_gate=submission_gate,
            )
            # Rewrite temp paths to archive::relpath for clear reporting
            for nf in nested_findings:
                try:
                    rel = Path(nf.path).relative_to(tmp_root).as_posix()
                except ValueError:
                    rel = Path(nf.path).name
                findings.append(dc_replace(nf, path=f"{path}::{rel}"))


# ---------------------------------------------------------------------------
# 9. Cross-file submission-pack classification & consistency
# ---------------------------------------------------------------------------

def _classify_pack_file(path: Path, text_hint: str = "") -> str:
    stem = path.stem.lower()
    ext = path.suffix.lower()
    if ext in _FIGURE_EXTS:
        return "figures"
    if ext == ".pdf" and ("fig" in stem or "graphical" in stem):
        return "figures"
    if ext in {".xlsx", ".xls", ".csv", ".tsv"}:
        return "supplementary"
    if _is_archive_path(path):
        return "archive"
    if "highlight" in stem:
        return "highlights"
    if "cover" in stem and "letter" in stem:
        return "cover_letter"
    if any(k in stem for k in ("supplement", "supporting", "appendix", "table_s", "tables_s")):
        return "supplementary"
    if ext == ".tex":
        if text_hint and "\\documentclass" not in text_hint:
            return "tex_subfile"
        return "manuscript"
    if "manuscript" in stem or ext in {".docx", ".docm", ".doc", ".odt", ".rtf", ".md"}:
        return "manuscript"
    return "other"


def _extract_title_from_text(role: str, text: str, *, is_tex: bool = False) -> str | None:
    if is_tex and role in {"manuscript", "supplementary"}:
        t = _extract_tex_title(text)
        if t:
            return t
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return None
    if role == "cover_letter":
        m = re.search(r'(?:entitled|titled)\s+["“]([^"”\n]{15,300})["”]', text, re.IGNORECASE)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).strip()
        return None
    if role == "supplementary":
        for ln in lines[:10]:
            clean = ln.lstrip("#* ").rstrip("* ").strip()
            low = clean.lower()
            if low in {
                "supplementary material", "supplementary materials",
                "supporting information", "supporting materials",
                "supplementary information", "appendix",
            }:
                continue
            if "@" in clean or low.startswith(("corresponding", "e-mail", "email", "orcid")):
                continue
            # Skip likely author-list line (multiple commas + superscript numbers/asterisks)
            if clean.count(",") >= 2 and re.search(r"[\d\*†‡]", clean):
                continue
            if len(clean.split()) >= 5:
                return re.sub(r"\s+", " ", clean)
        return None
    if is_tex:
        return None
    first = lines[0].lstrip("#* ").rstrip("* ").strip()
    if len(first.split()) >= 4:
        return re.sub(r"\s+", " ", first)
    return None


def _extract_affiliations(text: str, *, is_tex: bool = False) -> list[str]:
    if is_tex:
        return _extract_tex_affiliations(text)
    affils: list[str] = []
    for ln in text.splitlines()[:30]:
        s = ln.strip()
        if not s:
            continue
        if re.match(r"^(?:#{1,3}\s+)?(?:abstract|keywords|1\.\s+introduction)\b", s, re.I):
            break
        m = re.match(r"^(?:\*Affiliation\s+\d+:\*\s*)?(?:\^\{)?(\d+)(?:\})?\s+(.+)$", s)
        if m and any(k in m.group(2).lower() for k in _AFFIL_KEYWORDS):
            affils.append(m.group(2).strip())
        elif re.match(r"^\d+[A-Z]", s) and any(k in s.lower() for k in _AFFIL_KEYWORDS):
            affils.append(re.sub(r"^\d+", "", s).strip())
    return affils


def _affil_tokens(affil: str) -> set[str]:
    toks = {
        w.lower()
        for w in re.findall(r"[A-Za-z]{3,}", affil)
        if w.lower() not in _AFFIL_STOPWORDS
    }
    return {t.rstrip("s") for t in toks}


def _extract_cited_main_figures(text: str) -> set[int]:
    nums: set[int] = set()
    for m in _MAIN_FIG_CITE_RE.finditer(text):
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        if 1 <= a <= 50 and a <= b <= min(a + 10, 50):
            nums.update(range(a, b + 1))
    return nums


def _check_venue_freshness(pack_dir: Path, today: date | None = None) -> list[str]:
    notices: list[str] = []
    ref_day = today or date.today()
    for cand_dir in (pack_dir, pack_dir.parent):
        for fname in ("VENUE-FORMAT.md", "VENUE-PROFILE.md"):
            fp = cand_dir / fname
            if not fp.is_file():
                continue
            try:
                txt = fp.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            dates = []
            for m in re.finditer(r"\b(20\d{2})-(\d{2})-(\d{2})\b", txt):
                try:
                    dates.append(date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
                except ValueError:
                    pass
            if dates:
                newest = max(dates)
                age_days = (ref_day - newest).days
                if age_days > 30:
                    notices.append(
                        f"[NOTICE] {fp.name} latest recorded date is {newest.isoformat()} ({age_days} days old); "
                        "recheck live journal Guide for Authors (AI disclosure wording, limits, upload file types) before final upload."
                    )
            return notices
    return notices


def _read_pack_text(path: Path) -> tuple[str, str | None]:
    ext = path.suffix.lower()
    if ext == ".odt":
        return _read_odt_text(path)
    if ext == ".rtf":
        return _read_rtf_text(path)
    return read_text(path)


def check_submission_pack(
    pack_dir: Path,
    *,
    double_blind: bool = False,
    fail_on_placeholders: bool = True,
    required_sections: list[str] | None = None,
    max_highlight_chars: int = 85,
    min_highlights: int = 3,
    max_highlights: int = 5,
    min_figure_dpi: int = 300,
    max_file_mb: int = 50,
    today: date | None = None,
) -> tuple[list[Finding], dict]:
    """Run holistic pre-submission checks across a submission directory or .zip/.tar.gz bundle."""
    # Support passing a .zip/.tar.gz submission archive directly
    if pack_dir.is_file() and _is_archive_path(pack_dir):
        findings: list[Finding] = []
        notices: list[str] = []
        check_archive_hygiene(
            pack_dir, findings, notices,
            double_blind=double_blind, submission_gate=True, inspect_nested_tex=False,
        )
        with tempfile.TemporaryDirectory(prefix="sme_pack_root_") as tmp:
            tmp_root = Path(tmp)
            try:
                if pack_dir.suffix.lower() == ".zip":
                    with zipfile.ZipFile(pack_dir, "r") as zf:
                        for info in zf.infolist():
                            if info.is_dir():
                                continue
                            dest = (tmp_root / info.filename).resolve()
                            if str(dest).startswith(str(tmp_root.resolve())):
                                dest.parent.mkdir(parents=True, exist_ok=True)
                                dest.write_bytes(zf.read(info.filename))
                else:
                    with tarfile.open(pack_dir, "r:*") as tf:
                        for m in tf.getmembers():
                            if not m.isfile():
                                continue
                            dest = (tmp_root / m.name).resolve()
                            if str(dest).startswith(str(tmp_root.resolve())):
                                fobj = tf.extractfile(m)
                                if fobj is not None:
                                    dest.parent.mkdir(parents=True, exist_ok=True)
                                    dest.write_bytes(fobj.read())
            except Exception as exc:
                add_line_finding(findings, pack_dir, 1, "carrier-read-error", f"failed to extract archive: {exc}", 1, "error")
                return findings, {"dir": str(pack_dir), "files": [], "roles": {}, "notices": notices, "errors": 1, "warnings": 0}
            top = list(tmp_root.iterdir())
            inner_root = top[0] if len(top) == 1 and top[0].is_dir() else tmp_root
            inner_findings, inner_summary = check_submission_pack(
                inner_root,
                double_blind=double_blind,
                fail_on_placeholders=fail_on_placeholders,
                required_sections=required_sections,
                max_highlight_chars=max_highlight_chars,
                min_highlights=min_highlights,
                max_highlights=max_highlights,
                min_figure_dpi=min_figure_dpi,
                max_file_mb=max_file_mb,
                today=today,
            )
            # Filter duplicate junk/build findings already flagged on archive level
            seen_archive_kinds = {f.kind for f in findings}
            for nf in inner_findings:
                if nf.kind in seen_archive_kinds and nf.kind in {"pack-junk-file", "tex-build-artifact"}:
                    continue
                try:
                    rel = Path(nf.path).relative_to(tmp_root).as_posix()
                except ValueError:
                    rel = Path(nf.path).name
                findings.append(dc_replace(nf, path=f"{pack_dir}::{rel}"))
            notices.extend(inner_summary.get("notices", []))
            inner_summary["dir"] = str(pack_dir)
            inner_summary["notices"] = notices
            inner_summary["errors"] = sum(1 for f in findings if f.severity == "error")
            inner_summary["warnings"] = sum(1 for f in findings if f.severity == "warn")
            return findings, inner_summary

    from .checks import check_highlights_file, check_required_sections

    findings = []
    notices = []
    if not pack_dir.is_dir():
        add_line_finding(findings, pack_dir, 1, "pack-missing", f"submission pack path not found: {pack_dir}", 1, "error")
        return findings, {"dir": str(pack_dir), "files": [], "roles": {}, "notices": [], "errors": 1, "warnings": 0}

    all_raw_files = sorted(p for p in pack_dir.rglob("*") if p.is_file())
    active_files: list[Path] = []
    junk_files: list[str] = []
    tex_build_files: list[str] = []

    for fp in all_raw_files:
        rel_parts = fp.relative_to(pack_dir).parts
        rel_str = fp.relative_to(pack_dir).as_posix()
        if fp.name.startswith("~$"):
            junk_files.append(rel_str)
            continue
        if any(part.lower() in _SYSTEM_JUNK_DIRS for part in rel_parts[:-1]) or fp.name.lower() in _SYSTEM_JUNK_NAMES:
            junk_files.append(rel_str)
            continue
        if any(part in SKIP_DIRS for part in rel_parts[:-1]):
            continue
        if _is_tex_build_artifact(fp.name):
            tex_build_files.append(rel_str)
            continue
        active_files.append(fp)

    if junk_files:
        add_line_finding(
            findings, pack_dir, 1, "pack-junk-file",
            f"submission folder contains OS/temporary junk ({', '.join(junk_files[:6])}); remove before upload",
            1, "warn",
        )
    if tex_build_files:
        add_line_finding(
            findings, pack_dir, 1, "tex-build-artifact",
            f"submission folder contains LaTeX build artifacts ({', '.join(tex_build_files[:6])}); clean temporary compilation files",
            1, "warn",
        )

    tex_files = [p for p in active_files if p.suffix.lower() == ".tex"]
    has_tex_bundle = bool(tex_files)
    max_bytes = max_file_mb * 1024 * 1024

    roles: dict[str, list[Path]] = {}
    titles: dict[str, tuple[Path, str]] = {}
    emails_by_file: dict[str, tuple[Path, set[str]]] = {}
    cited_fig_nums: set[int] = set()
    standalone_fig_nums: set[int] = set()

    for fp in active_files:
        rel_str = fp.relative_to(pack_dir).as_posix()
        ext = fp.suffix.lower()

        # 0. Empty & oversize & filename hygiene
        try:
            fsize = fp.stat().st_size
        except OSError:
            fsize = 0
        if fsize == 0:
            add_line_finding(findings, fp, 1, "pack-empty-file", f"file is 0 bytes (empty): {rel_str}", 1, "error")
            continue
        if fsize > max_bytes:
            add_line_finding(
                findings, fp, 1, "pack-oversize",
                f"file size is {fsize / (1024 * 1024):.1f} MB (exceeds {max_file_mb} MB typical portal limit)",
                1, "warn",
            )
        if _PORTAL_UNSAFE_CHARS.search(fp.name):
            add_line_finding(
                findings, fp, 1, "pack-filename",
                f"filename contains portal-unsafe special character(s): {fp.name!r}",
                1, "warn",
            )
        elif has_tex_bundle and " " in fp.name and ext in ({".tex", ".bib", ".bbl", ".cls", ".sty"} | _FIGURE_EXTS | {".pdf"}):
            add_line_finding(
                findings, fp, 1, "pack-filename",
                f"LaTeX source/asset filename contains spaces ({fp.name!r}); rename with underscores/hyphens for TeX build servers",
                1, "warn",
            )

        if ext in _UNCOMPILED_SOURCE_EXTS:
            add_line_finding(
                findings, fp, 1, "pack-source-file",
                f"uncompiled authoring source ({ext}) found in submission folder; confirm whether portal accepts raw source or compiled PDF/DOCX/LaTeX",
                1, "warn",
            )

        # 1. Carrier-specific hygiene
        if _is_archive_path(fp):
            roles.setdefault("archive", []).append(fp)
            check_archive_hygiene(
                fp, findings, notices,
                double_blind=double_blind, submission_gate=True,
                inspect_nested_tex=not has_tex_bundle,
            )
            continue

        check_carrier_hygiene(
            fp, findings,
            double_blind=double_blind, submission_gate=True, min_figure_dpi=min_figure_dpi,
        )

        # Skip PDFs inside LaTeX figure/asset subfolders (already carrier-audited above)
        in_tex_asset_dir = has_tex_bundle and ext == ".pdf" and any(
            part.lower() in _TEX_ASSET_DIRS for part in fp.relative_to(pack_dir).parts[:-1]
        )
        if in_tex_asset_dir:
            roles.setdefault("figures", []).append(fp)
            continue

        # Extract text if text-bearing (also inspect .xlsx text for placeholders)
        text = ""
        text_err: str | None = None
        if ext in _TEXT_BEARERS or ext == ".xlsx":
            text, text_err = _read_pack_text(fp)
            if text_err and not text:
                if ext not in {".doc", ".xls"}:
                    add_line_finding(findings, fp, 1, "carrier-read-error", text_err, 1, "error")
                continue

        role = _classify_pack_file(fp, text_hint=text[:4000])
        roles.setdefault(role, []).append(fp)

        # Track standalone figure file numbering (excluding supplementary Fig S1, graphical abstract, and LaTeX embedded asset folders)
        if role == "figures" and not _SUPP_FIG_FILE_RE.search(fp.stem):
            m_fn = _FIG_FILE_NUM_RE.search(fp.stem)
            if m_fn:
                standalone_fig_nums.add(int(m_fn.group(1)))

        if role == "figures" or ext not in (_TEXT_BEARERS | {".xlsx"}):
            continue

        lines = text.splitlines()
        is_tex = ext == ".tex"

        # 2. Placeholder check across text-bearing files (skip LaTeX comments here)
        scan_lines = _strip_tex_comments(text).splitlines() if is_tex else lines
        for ln_i, ln in enumerate(scan_lines, start=1):
            for pat in PLACEHOLDER_PATTERNS:
                m = pat.search(ln)
                if m:
                    sev = "error" if fail_on_placeholders else "warn"
                    add_line_finding(findings, fp, ln_i, "placeholder", m.group(0), m.start() + 1, sev)

        if ext == ".xlsx":
            continue

        # 3. Invisible whitespace & low-false-positive typography hygiene
        if is_tex:
            body_start, ref_i = _find_tex_body_bounds(lines)
            cap_i = len(lines)
            typo_lines = ([""] * body_start) + lines[body_start:]
        else:
            ref_i = next(
                (i for i, l in enumerate(lines) if re.match(r"^(?:#{1,3}\s+)?references\b", l.strip(), re.I)),
                len(lines),
            )
            cap_i = next(
                (i for i, l in enumerate(lines) if re.match(r"^(?:#{1,3}\s+)?(?:tables|figure captions)\b", l.strip(), re.I)),
                len(lines),
            )
            typo_lines = lines

        is_cjk = len(re.findall(r"[\u4e00-\u9fff]", text)) > len(re.findall(r"[A-Za-z]", text)) * 0.3
        check_invisible_and_typography(fp, typo_lines, ref_i, cap_i, is_cjk, findings, is_tex=is_tex)

        # 4. Highlights bullet count & character limits
        if role == "highlights":
            hl_f, _ = check_highlights_file(
                fp,
                max_chars=max_highlight_chars,
                min_items=min_highlights,
                max_items=max_highlights,
                fail_on_placeholders=fail_on_placeholders,
            )
            findings.extend(f for f in hl_f if f.kind != "placeholder")

        # 5. Required sections & cited figure numbers on manuscript
        if role in {"manuscript", "tex_subfile"}:
            if role == "manuscript" and required_sections:
                check_required_sections(fp, lines, required_sections, findings)
            cited_fig_nums.update(_extract_cited_main_figures(text))

        # 6. Titles, emails, and duplicate affiliations
        if role in {"manuscript", "cover_letter", "supplementary"}:
            t = _extract_title_from_text(role, text, is_tex=is_tex)
            if t and role not in titles:
                titles[role] = (fp, t)
            ems = {e.lower() for e in _EMAIL_RE.findall(text[:5000] + "\n" + text[-2500:])}
            if ems and role not in emails_by_file:
                emails_by_file[role] = (fp, ems)

        if role in {"manuscript", "supplementary"}:
            affils = _extract_affiliations(text, is_tex=is_tex)
            for i in range(len(affils)):
                ti = _affil_tokens(affils[i])
                if len(ti) < 2:
                    continue
                for j in range(i + 1, len(affils)):
                    tj = _affil_tokens(affils[j])
                    if len(tj) < 2:
                        continue
                    overlap = len(ti & tj) / min(len(ti), len(tj))
                    if overlap >= 0.75:
                        add_line_finding(
                            findings, fp, 1, "duplicate-affiliation",
                            f"affiliations {i + 1} and {j + 1} appear substantively duplicated ({affils[i][:60]} vs {affils[j][:60]})",
                            1, "warn",
                        )

    # 7. LaTeX source bundle checks (multi-file assets, case sensitivity, labels/refs, bib, blind)
    if tex_files:
        check_latex_pack(
            pack_dir, tex_files, active_files, findings, notices,
            double_blind=double_blind, submission_gate=True,
        )

    # 8. Cross-file title consistency
    if "manuscript" in titles:
        ms_path, ms_title = titles["manuscript"]
        for role, (fp, other_title) in titles.items():
            if role == "manuscript":
                continue
            if ms_title.lower() != other_title.lower():
                add_line_finding(
                    findings, fp, 1, "pack-title-mismatch",
                    f"title in {fp.name} differs from {ms_path.name}: {other_title!r} vs {ms_title!r}",
                    1, "warn",
                )

    # 9. Cross-file corresponding email consistency (skip under double-blind)
    if not double_blind and "manuscript" in emails_by_file:
        ms_path, ms_emails = emails_by_file["manuscript"]
        for role, (fp, other_emails) in emails_by_file.items():
            if role == "manuscript":
                continue
            if ms_emails != other_emails:
                add_line_finding(
                    findings, fp, 1, "pack-email-mismatch",
                    f"corresponding email(s) in {fp.name} ({sorted(other_emails)}) do not match {ms_path.name} ({sorted(ms_emails)})",
                    1, "error",
                )

    # 10. Standalone figure file completeness (only when standalone numbered figures exist in a non-LaTeX pack)
    if standalone_fig_nums and cited_fig_nums and not has_tex_bundle:
        missing_figs = sorted(n for n in cited_fig_nums if n not in standalone_fig_nums)
        if missing_figs:
            fig_labels = ", ".join(f"Fig. {n}" for n in missing_figs[:8])
            add_line_finding(
                findings, pack_dir, 1, "pack-figure-missing",
                f"manuscript cites {fig_labels}, but no matching standalone figure file was found in submission folder",
                1, "warn",
            )

    notices.extend(_check_venue_freshness(pack_dir, today=today))
    summary = {
        "dir": str(pack_dir),
        "files": [p.relative_to(pack_dir).as_posix() for p in active_files],
        "roles": {k: [p.relative_to(pack_dir).as_posix() for p in v] for k, v in roles.items()},
        "notices": notices,
        "errors": sum(1 for f in findings if f.severity == "error"),
        "warnings": sum(1 for f in findings if f.severity == "warn"),
    }
    return findings, summary
