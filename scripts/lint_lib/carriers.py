"""Carrier-agnostic file discovery and read-only Markdown/LaTeX/DOCX/PDF extraction."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
import statistics
import xml.etree.ElementTree as ET
import zipfile

from .patterns import (
    CAPTION_RE,
    M_NS,
    PDF_EXTENSIONS,
    PDF_KNOWN_SECTION_RE,
    PDF_LETTER_SUBHEADING_RE,
    PDF_LIGATURES,
    PDF_NUMBERED_HEADING_RE,
    PDF_ROMAN_HEADING_RE,
    PDF_ZH_HEADING_RE,
    REF_DIR_SKIP_NAMES,
    REF_SUPPORTED_EXTENSIONS,
    SKILL_ARTIFACT_NAMES,
    SKIP_DIRS,
    SPREADSHEET_EXTENSIONS,
    SUPPLEMENT_SUPPORTED_EXTENSIONS,
    SUPPORTED_EXTENSIONS,
    UNSUPPORTED_CARRIER_EXTENSIONS,
    W_NS,
    WORD_EXTENSIONS,
    _ZH_CLASSIFIER_START_RE,
)


def iter_paths(
    inputs: list[str], *, include_pdf: bool = False, include_spreadsheets: bool = False
) -> list[Path]:
    if include_spreadsheets:
        allowed_exts = SUPPLEMENT_SUPPORTED_EXTENSIONS
    elif include_pdf:
        allowed_exts = REF_SUPPORTED_EXTENSIONS
    else:
        allowed_exts = SUPPORTED_EXTENSIONS
    paths: set[Path] = set()
    for value in inputs or ["."]:
        candidate = Path(value)
        if candidate.is_file():
            paths.add(candidate)
        elif candidate.is_dir():
            for path in candidate.rglob("*"):
                if not path.is_file():
                    continue
                if any(part in SKIP_DIRS for part in path.relative_to(candidate).parts):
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
    norm_text = _normalize_heading_spaces(text)
    low_text = norm_text.rstrip(":：").lower()
    if low_text in {"abstract", "摘要", "references", "参考文献", "figure captions", "图题", "表格"}:
        return text if text.startswith("#") else f"## {norm_text.rstrip(':：')}"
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


def _normalize_heading_spaces(text: str) -> str:
    s = re.sub(r"[\s\u3000]+", " ", text).strip()
    if re.fullmatch(r"(?:[A-Za-z]\s+){3,}[A-Za-z]", s):
        s = s.replace(" ", "").title()
    return re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", s)


def _format_pdf_heading(text: str, max_size: float, is_bold: bool, body_size: float) -> str | None:
    s = _normalize_heading_spaces(text)
    if not s or len(s) > 160 or s.endswith((",", ";", "，", "；")) or "~" in s or "=" in s:
        return None
    # Reject ORCID / DOI / URL / email lines before Roman or numbered heading checks
    if re.search(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b|https?://|doi:|@", s, re.I):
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
            ":" not in title_part
            and not title_part.endswith((".", "。", ",", ";", "，", "；"))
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
        # Reject single-number affiliation / numbered-list prose items (allow up to 9 words for real headings)
        if "." not in num_part and not PDF_KNOWN_SECTION_RE.match(s) and not is_cjk_title and not (is_bold or max_size >= body_size * 1.04) and len(words) > 9:
            return None
        level = 2 if "." not in num_part else min(4, 2 + num_part.count("."))
        return f"{'#' * level} {s}"

    if not re.match(r"^[A-Z\u4e00-\u9fff]", s) or s.endswith((".", "。")):
        return None
    # When font geometry is available (max_size != body_size or bold), require styling on bare 1-word known headings
    if PDF_KNOWN_SECTION_RE.match(s) and (
        is_bold or max_size >= body_size * 1.02 or (max_size == body_size and len(words) <= 4)
    ):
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

        # Do not merge titles and panel keys into preceding prose or into
        # another figure's English title, even when they share a PDF block.
        caption_start_re = re.compile(
            r"^(?:(?:Fig(?:ure)?\.?|Table|Scheme|Plate)\s*S?\d+|[图表]\s*S?\d+(?=[\s:：.])|"
            r"[a-z]\s*[—–](?=\S))", re.I
        )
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
                        if (v_gap > max(med_step * 1.45, body_size * 1.8) or indented
                                or short_prev or caption_start_re.match(ln["text"])):
                            blocks_out.append(_join_pdf_lines(para_buf))
                            para_buf = []
                    para_buf.append(ln["text"])
                    prev_ln = ln

                if para_buf:
                    blocks_out.append(_join_pdf_lines(para_buf))

        # Merge paragraphs broken cleanly across column or page boundaries
        merged: list[str] = []
        open_tail_re = re.compile(r"(?:[,;(\-–]|(?:\b(?:and|or|of|in|to|for|with|by|from|as|at|the|a|an|that|which|where|when|while)))$", re.IGNORECASE)
        for blk in blocks_out:
            s = blk.strip()
            if not s:
                continue
            prev_is_cap = bool(merged) and bool(caption_start_re.match(merged[-1]))
            if (merged and re.search(r"(?:[（(，,；;、]|见)图$", merged[-1])
                    and re.match(r"^\d+[a-z](?![A-Za-z])", s, re.I)):
                merged[-1] += s
                continue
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


def _extract_xlsx_text(path: Path, max_rows_per_sheet: int = 8) -> tuple[str, str | None]:
    """Read-only stdlib extraction of sheet names and leading rows from an .xlsx workbook."""
    s_ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    r_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    try:
        with zipfile.ZipFile(path, "r") as zf:
            names = set(zf.namelist())
            if "xl/workbook.xml" not in names:
                return "", "invalid .xlsx: missing xl/workbook.xml"

            shared_strings: list[str] = []
            if "xl/sharedStrings.xml" in names:
                ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in ss_root.findall(f"{{{s_ns}}}si"):
                    txt = "".join(t.text or "" for t in si.iter(f"{{{s_ns}}}t"))
                    shared_strings.append(re.sub(r"\s+", " ", txt).strip())

            rel_map: dict[str, str] = {}
            if "xl/_rels/workbook.xml.rels" in names:
                rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
                for rel in rels_root.findall(f"{{{rel_ns}}}Relationship"):
                    rid = rel.attrib.get("Id", "")
                    target = rel.attrib.get("Target", "").lstrip("/")
                    if rid and target:
                        rel_map[rid] = target if target.startswith("xl/") else f"xl/{target}"

            wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
            blocks: list[str] = []
            for sheet in wb_root.findall(f".//{{{s_ns}}}sheet"):
                sheet_name = sheet.attrib.get("name", "").strip()
                rid = sheet.attrib.get(f"{{{r_ns}}}id", "")
                if sheet_name:
                    blocks.append(f"## {sheet_name}")
                ws_path = rel_map.get(rid)
                if not ws_path or ws_path not in names:
                    continue
                ws_root = ET.fromstring(zf.read(ws_path))
                row_count = 0
                for row in ws_root.findall(f".//{{{s_ns}}}sheetData/{{{s_ns}}}row"):
                    cells: list[str] = []
                    for c in row.findall(f"{{{s_ns}}}c"):
                        ctype = c.attrib.get("t", "")
                        val = ""
                        if ctype == "s":
                            v = c.find(f"{{{s_ns}}}v")
                            if v is not None and v.text and v.text.isdigit():
                                idx = int(v.text)
                                if 0 <= idx < len(shared_strings):
                                    val = shared_strings[idx]
                        elif ctype == "inlineStr":
                            val = "".join(t.text or "" for t in c.iter(f"{{{s_ns}}}t")).strip()
                        elif ctype == "str":
                            v = c.find(f"{{{s_ns}}}v")
                            val = (v.text or "").strip() if v is not None else ""
                        else:
                            v = c.find(f"{{{s_ns}}}v")
                            if v is not None and v.text:
                                val = v.text.strip()
                        if val:
                            cells.append(re.sub(r"\s+", " ", val))
                    if cells:
                        blocks.append(" | ".join(cells[:12]))
                        row_count += 1
                        if row_count >= max_rows_per_sheet:
                            break
            return "\n".join(blocks), None
    except (OSError, zipfile.BadZipFile, ET.ParseError) as exc:
        return "", f"failed to parse .xlsx: {exc}"


def _read_carrier(path: Path) -> tuple[str, str | None, str | None]:
    suffix = path.suffix.lower()
    if suffix in WORD_EXTENSIONS:
        return (*_extract_docx_text(path), "docx")
    if suffix in PDF_EXTENSIONS:
        return _extract_pdf_text(path)
    if suffix in SPREADSHEET_EXTENSIONS:
        return (*_extract_xlsx_text(path), "xlsx")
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
