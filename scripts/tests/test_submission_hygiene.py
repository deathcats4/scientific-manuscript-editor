"""Unit tests for multi-format pre-submission hygiene, typography checks, and --submission-pack."""

from __future__ import annotations

import contextlib
from datetime import date
import io
import json
from pathlib import Path
import struct
import sys
import tarfile
import tempfile
import unittest
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manuscript_lint as ml


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
ODF_TEXT_NS = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
ODF_OFFICE_NS = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
ODF_DC_NS = "http://purl.org/dc/elements/1.1/"
ODF_META_NS = "urn:oasis:names:tc:opendocument:xmlns:meta:1.0"


def _make_docx(
    path: Path,
    paragraphs: list[str] | None = None,
    *,
    body_xml: str | None = None,
    core_xml: str | None = None,
    app_xml: str | None = None,
    custom_xml: str | None = None,
    settings_xml: str | None = None,
    comments_xml: str | None = None,
    rels_xml: str | None = None,
    media: dict[str, bytes] | None = None,
) -> Path:
    if body_xml is None:
        paras_xml = "".join(
            f'<w:p><w:r><w:t xml:space="preserve">{p}</w:t></w:r></w:p>'
            for p in (paragraphs or ["Clean manuscript body."])
        )
        body_xml = f"{paras_xml}<w:sectPr/>"

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )
    default_core = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/">'
        "<dc:creator>Alex Researcher</dc:creator>"
        "<cp:lastModifiedBy>Alex Researcher</cp:lastModifiedBy>"
        "<dcterms:created>2026-12-30T08:00:00Z</dcterms:created>"
        "</cp:coreProperties>"
    )
    default_app = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        "<Application>Microsoft Office Word</Application>"
        "<AppVersion>16.0000</AppVersion>"
        "<Pages>5</Pages><Words>1200</Words>"
        "</Properties>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("docProps/core.xml", core_xml if core_xml is not None else default_core)
        zf.writestr("docProps/app.xml", app_xml if app_xml is not None else default_app)
        if custom_xml is not None:
            zf.writestr("docProps/custom.xml", custom_xml)
        if settings_xml is not None:
            zf.writestr("word/settings.xml", settings_xml)
        if comments_xml is not None:
            zf.writestr("word/comments.xml", comments_xml)
        if rels_xml is not None:
            zf.writestr("word/_rels/document.xml.rels", rels_xml)
        if media:
            for name, payload in media.items():
                zf.writestr(f"word/media/{name}", payload)
    return path


def _make_xlsx(
    path: Path,
    *,
    creator: str = "Author",
    hidden: bool = False,
    formula_error: str | None = None,
    external_link: bool = False,
    comment_author: str | None = None,
) -> Path:
    state_attr = ' state="hidden"' if hidden else ""
    wb_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<workbook xmlns="{S_NS}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="Data" sheetId="1" r:id="rId1"{state_attr}/></sheets></workbook>'
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )
    err_cell = f'<row r="2"><c r="B2" t="e"><v>{formula_error}</v></c></row>' if formula_error else ""
    ws_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<worksheet xmlns="{S_NS}"><sheetData>'
        '<row r="1"><c r="A1" t="inlineStr"><is><t>Sample</t></is></c></row>'
        f"{err_cell}</sheetData></worksheet>"
    )
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:creator>{creator}</dc:creator></cp:coreProperties>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", ws_xml)
        zf.writestr("docProps/core.xml", core_xml)
        if external_link:
            zf.writestr("xl/externalLinks/externalLink1.xml", "<externalLink/>")
        if comment_author is not None:
            zf.writestr(
                "xl/comments1.xml",
                f'<comments xmlns="{S_NS}"><authors><author>{comment_author}</author></authors>'
                '<commentList><comment ref="A1" authorId="0"><text><t>Check value</t></text></comment></commentList></comments>',
            )
    return path


def _make_png(path: Path, width: int, height: int, dpi: int | None = None) -> Path:
    def chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    phys = b""
    if dpi is not None:
        ppm = int(round(dpi / 0.0254))
        phys = chunk(b"pHYs", struct.pack(">IIB", ppm, ppm, 1))
    # Minimal valid compressed scanline payload (1x1 or small image)
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * width for _ in range(height))
    idat = chunk(b"IDAT", zlib.compress(raw))
    iend = chunk(b"IEND", b"")
    path.write_bytes(sig + ihdr + phys + idat + iend)
    return path


def _make_odt(path: Path, body: str, *, creator: str = "Author", tracked: bool = False, comment_author: str | None = None) -> Path:
    meta_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<office:document-meta xmlns:office="{ODF_OFFICE_NS}" xmlns:dc="{ODF_DC_NS}" xmlns:meta="{ODF_META_NS}">'
        f"<office:meta><dc:creator>{creator}</dc:creator></office:meta></office:document-meta>"
    )
    tc_xml = f'<text:tracked-changes><text:changed-region text:id="c1"/></text:tracked-changes>' if tracked else ""
    cm_xml = (
        f'<office:annotation><dc:creator>{comment_author}</dc:creator><text:p>note</text:p></office:annotation>'
        if comment_author
        else ""
    )
    content_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<office:document-content xmlns:office="{ODF_OFFICE_NS}" xmlns:text="{ODF_TEXT_NS}" xmlns:dc="{ODF_DC_NS}">'
        f"<office:body><office:text>{tc_xml}{cm_xml}<text:p>{body}</text:p></office:text></office:body></office:document-content>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("meta.xml", meta_xml)
        zf.writestr("content.xml", content_xml)
    return path


class WordAndDocxHygieneTests(unittest.TestCase):
    def test_docx_detects_template_fingerprint_protection_revisions_comments_external_image_and_zero_media(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "Manuscript.docx"
            _make_docx(
                p,
                body_xml=(
                    f'<w:p><w:r><w:t>Clean prose.</w:t></w:r>'
                    f'<w:ins w:id="1" w:author="Alex Researcher"><w:r><w:t> added</w:t></w:r></w:ins></w:p>'
                    "<w:sectPr/>"
                ),
                app_xml=(
                    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
                    "<Application>Microsoft Macintosh Word</Application><AppVersion>14.0000</AppVersion>"
                    "<Pages>1</Pages><Words>0</Words></Properties>"
                ),
                custom_xml='<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"><property name="KSOProductBuildVer"/></Properties>',
                settings_xml=f'<w:settings xmlns:w="{W_NS}"><w:trackRevisions/><w:documentProtection w:edit="readOnly" w:enforcement="1"/></w:settings>',
                comments_xml=f'<w:comments xmlns:w="{W_NS}"><w:comment w:id="1" w:author="Alex Researcher"/></w:comments>',
                rels_xml=(
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="file:///C:/Users/demo/draft.md" TargetMode="External"/>'
                    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="https://example.org/fig1.png" TargetMode="External"/>'
                    "</Relationships>"
                ),
                media={"image1.png": b""},
            )
            findings: list[ml.Finding] = []
            ml.check_docx_carrier_hygiene(p, findings, double_blind=True, submission_gate=True)
            kinds = {f.kind for f in findings}
            self.assertIn("docx-meta", kinds)
            self.assertIn("docx-custom-meta", kinds)
            self.assertIn("docx-tracked-changes", kinds)
            self.assertIn("docx-track-revisions-on", kinds)
            self.assertIn("docx-protected", kinds)
            self.assertIn("docx-comments", kinds)
            self.assertIn("local-path", kinds)
            self.assertIn("docx-external-image", kinds)
            self.assertIn("docx-broken-media", kinds)
            self.assertIn("blind-leak", kinds)

    def test_docm_and_legacy_doc_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docm = Path(tmp) / "Manuscript.docm"
            _make_docx(docm)
            legacy = Path(tmp) / "OldDraft.doc"
            legacy.write_bytes(b"\xd0\xcf\x11\xe0dummy")
            findings: list[ml.Finding] = []
            ml.check_carrier_hygiene(docm, findings, submission_gate=True)
            ml.check_carrier_hygiene(legacy, findings, submission_gate=True)
            kinds = {f.kind for f in findings}
            self.assertIn("docx-macro-enabled", kinds)
            self.assertIn("legacy-format", kinds)


class PdfHygieneTests(unittest.TestCase):
    def test_pdf_detects_encryption_unembedded_font_blank_page_and_blind_author(self) -> None:
        try:
            import pymupdf  # type: ignore
        except ImportError:
            self.skipTest("pymupdf not installed")

        with tempfile.TemporaryDirectory() as tmp:
            locked = Path(tmp) / "locked.pdf"
            doc = pymupdf.open()
            p1 = doc.new_page()
            p1.insert_text((72, 72), "Manuscript body text.", fontname="helv")
            doc.new_page()  # blank page
            doc.set_metadata({"author": "Alex Researcher", "producer": "matplotlib 3.9"})
            doc.save(str(locked), encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="secret", user_pw="")
            doc.close()

            findings: list[ml.Finding] = []
            ml.check_pdf_carrier_hygiene(locked, findings, double_blind=True, submission_gate=True)
            kinds = {f.kind for f in findings}
            self.assertIn("pdf-encrypted", kinds)
            self.assertIn("pdf-unembedded-font", kinds)
            self.assertIn("pdf-blank-page", kinds)
            self.assertIn("blind-leak", kinds)
            # Normal generator metadata (matplotlib/LaTeX/LibreOffice) must not trigger false pdf-meta noise
            self.assertNotIn("pdf-meta", kinds)


class LatexSubmissionPackTests(unittest.TestCase):
    def test_latex_bundle_detects_case_mismatch_missing_assets_local_path_junk_and_blind_leaks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "figures").mkdir()
            (root / "figures" / "Fig1.PNG").write_bytes(b"pngdata")
            (root / "sections").mkdir()
            (root / "sections" / "intro.tex").write_text(
                "\\section{Introduction}\\label{sec:intro}\nSee Fig.~\\ref{fig:one} and \\ref{sec:missing}.\n",
                encoding="utf-8",
            )
            (root / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{graphicx}\n"
                "\\title{Unified Seismic Inversion Framework}\n"
                "\\affil[1]{Department of Earth Physics, North University}\n"
                "\\affil[2]{Department of Earth Physics, North University}\n"
                "\\hypersetup{pdfauthor={Alex Researcher}}\n"
                "\\begin{document}\n"
                "\\input{sections/intro}\n"
                "\\input{sections/missing_methods}\n"
                "\\includegraphics{figures/fig1.png}\n"
                "\\includegraphics{C:/Users/demo/local_fig.pdf}\n"
                "\\begin{figure}\\label{fig:one}\\end{figure}\n"
                "% internal note: contact lead@north.edu\n"
                "\\cite{smith2024}\n"
                "\\bibliography{refs}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            (root / "main.aux").write_text("\\relax\n", encoding="utf-8")
            (root / ".DS_Store").write_bytes(b"\x00\x01")

            findings, summary = ml.check_submission_pack(root, double_blind=True)
            kinds = {f.kind for f in findings}
            self.assertIn("tex-case-mismatch", kinds)
            self.assertIn("tex-missing-asset", kinds)
            self.assertIn("tex-ref-missing", kinds)
            self.assertIn("tex-bib-missing", kinds)
            self.assertIn("tex-build-artifact", kinds)
            self.assertIn("pack-junk-file", kinds)
            self.assertIn("local-path", kinds)
            self.assertIn("blind-leak", kinds)
            self.assertIn("duplicate-affiliation", kinds)
            self.assertTrue(any("subfolders" in n for n in summary["notices"]))

    def test_latex_false_positive_guards_for_independent_docs_per_author_affils_and_mwe_images(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Two independent \documentclass files sharing \label{sec:intro} must NOT trigger tex-label-dup
            (root / "manuscript.tex").write_text(
                "\\documentclass{article}\n"
                "\\title{Clean Multi-Document Study}\n"
                "\\author{Author One}\\affiliation{Department of Physics, North University}\n"
                "\\author{Author Two}\\affiliation{Department of Physics, North University}\n"
                "\\begin{document}\n"
                "\\section{Introduction}\\label{sec:intro}\n"
                "Liquid–solid interfaces behave differently from face-sharing pores (Section~\\ref{sec:intro}).\n"
                "\\includegraphics{example-image-a}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            (root / "supplement.tex").write_text(
                "\\documentclass{article}\n"
                "\\title{Clean Multi-Document Study}\n"
                "\\begin{document}\n"
                "\\section{Introduction}\\label{sec:intro}\n"
                "Supporting details in Section~\\ref{sec:intro}.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            findings, summary = ml.check_submission_pack(root)
            self.assertEqual(summary["errors"], 0, findings)
            self.assertEqual(summary["warnings"], 0, findings)

    def test_tar_gz_archive_passed_directly_to_submission_pack(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / "main.tex").write_text(
                "\\documentclass{article}\n\\title{Archive Submission Test}\n"
                "\\begin{document}\n\\includegraphics{missing_plot.pdf}\n\\end{document}\n",
                encoding="utf-8",
            )
            tar_path = Path(tmp) / "paper_source.tar.gz"
            with tarfile.open(tar_path, "w:gz") as tf:
                tf.add(src / "main.tex", arcname="main.tex")
            findings, summary = ml.check_submission_pack(tar_path)
            self.assertIn("tex-missing-asset", {f.kind for f in findings})
            self.assertTrue(any("::main.tex" in f.path for f in findings))


class SpreadsheetFigureArchiveAndCompatTests(unittest.TestCase):
    def test_xlsx_hygiene_formula_errors_hidden_sheet_external_link_comments_and_blind_leak(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            xlsx = _make_xlsx(
                Path(tmp) / "Table_S1.xlsx",
                creator="Alex Researcher",
                hidden=True,
                formula_error="#REF!",
                external_link=True,
                comment_author="Alex Researcher",
            )
            findings: list[ml.Finding] = []
            ml.check_xlsx_carrier_hygiene(xlsx, findings, double_blind=True, submission_gate=True)
            kinds = {f.kind for f in findings}
            self.assertIn("xlsx-formula-error", kinds)
            self.assertIn("xlsx-hidden-sheet", kinds)
            self.assertIn("xlsx-external-link", kinds)
            self.assertIn("xlsx-comments", kinds)
            self.assertIn("blind-leak", kinds)

    def test_figure_hygiene_low_res_png_vs_high_pixel_retina_png_svg_eps_and_missing_figure_number(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Manuscript.md").write_text(
                "# Coastal Sediment Transport Analysis\n\n"
                "Corresponding author: lead@north.edu\n\n"
                "Observations appear in Fig. 1 and Fig. 2.\n",
                encoding="utf-8",
            )
            # Low-res 72 DPI small PNG -> flagged
            _make_png(root / "Fig1.png", 400, 300, dpi=72)
            # High-pixel 144 DPI Retina PNG (1400x1000) -> NOT false-flagged
            _make_png(root / "Fig3.png", 1400, 1000, dpi=144)
            # SVG missing viewBox + local file href
            (root / "Fig4.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"><image href="file:///C:/data/plot.png"/></svg>',
                encoding="utf-8",
            )
            # EPS missing BoundingBox
            (root / "Fig5.eps").write_text("%!PS-Adobe-3.0 EPSF-3.0\n%%Title: Plot\n", encoding="utf-8")

            findings, _ = ml.check_submission_pack(root)
            kinds = {f.kind for f in findings}
            self.assertIn("figure-low-dpi", kinds)
            self.assertIn("figure-svg-bounds", kinds)
            self.assertIn("local-path", kinds)
            self.assertIn("figure-eps-bbox", kinds)
            self.assertIn("pack-figure-missing", kinds)
            # Ensure high-pixel Fig3.png was NOT falsely flagged
            self.assertFalse(any("Fig3.png" in f.path for f in findings))

    def test_odt_rtf_and_uncompiled_qmd_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_odt(root / "Manuscript.odt", "Body with TODO placeholder.", creator="Alex Researcher", tracked=True, comment_author="Alex Researcher")
            (root / "Cover_Letter.rtf").write_text(
                r"{\rtf1\ansi{\info{\author Alex Researcher}}Dear Editor, TBD.}",
                encoding="latin-1",
            )
            (root / "draft.qmd").write_text("# Draft\nSome text.\n", encoding="utf-8")
            findings, _ = ml.check_submission_pack(root, double_blind=True)
            kinds = {f.kind for f in findings}
            self.assertIn("odt-tracked-changes", kinds)
            self.assertIn("odt-comments", kinds)
            self.assertIn("pack-source-file", kinds)
            self.assertIn("placeholder", kinds)
            self.assertGreaterEqual(sum(1 for f in findings if f.kind == "blind-leak"), 2)


class TypographyAndCrossFileTests(unittest.TestCase):
    def test_cjk_extra_space_flags_pangu_spaces_in_md_docx_and_tex_while_sparing_valid_units(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. Chinese prose with superfluous Pangu spaces across MD, DOCX, and TeX -> flagged
            bad_zh = (
                "# 研究结果\n\n"
                "研究区 17 件杂色泥岩样品的 Al2O3 均值高于 17%，且在 732.00 m 处变化明显。\n"
            )
            p_md = root / "bad_zh.md"
            p_md.write_text(bad_zh, encoding="utf-8")
            findings_md: list[ml.Finding] = []
            ml.check_invisible_and_typography(p_md, bad_zh.splitlines(), 999, 999, True, findings_md)
            self.assertIn("cjk-extra-space", {f.kind for f in findings_md})

            docx_dir = root / "docx_pack"
            docx_dir.mkdir()
            _make_docx(
                docx_dir / "bad_zh.docx",
                ["研究区 17 件杂色泥岩样品的 Al2O3 均值高于 17%，FeO 含量明显升高。"],
            )
            findings_docx, _ = ml.check_submission_pack(docx_dir)
            self.assertIn("cjk-extra-space", {f.kind for f in findings_docx})

            bad_tex = (
                "\\section{结果}\n"
                "研究区 17 件样品的 Al2O3 均值高于 17\\%，参见 \\cite{ref1} 与 $x = 1$。\n"
            )
            p_tex = root / "bad_zh.tex"
            p_tex.write_text(bad_tex, encoding="utf-8")
            findings_tex: list[ml.Finding] = []
            ml.check_invisible_and_typography(p_tex, bad_tex.splitlines(), 999, 999, True, findings_tex, is_tex=True)
            self.assertIn("cjk-extra-space", {f.kind for f in findings_tex})

            # 2. Clean Chinese manuscript with legal number-unit spaces, headings, captions, author bylines, and metadata -> 0 hits
            clean_zh = (
                "杜钱敏1 宋 昊1,2 李 梅1 王泽鑫1\n"
                "1 成都理工大学地球与行星科学学院，四川成都 610059\n"
                "摘 要  中侏罗世气候演化研究。\n"
                "关键词  杂色泥岩  古气候  伊犁盆地\n"
                "## 1 区域地质背景\n"
                "研究区17件杂色泥岩样品的Al2O3均值高于17%，在732.00 m处Sr含量低于71 μg/g，烘干温度60 ℃、耗时24 h。\n"
                "**图1** 伊犁盆地南缘区域地质简图\n"
                "(1) 不同颜色泥岩具有一致的稀土元素配分曲线。\n"
            )
            p_clean = root / "clean_zh.md"
            p_clean.write_text(clean_zh, encoding="utf-8")
            findings_clean: list[ml.Finding] = []
            ml.check_invisible_and_typography(p_clean, clean_zh.splitlines(), 999, 999, True, findings_clean)
            self.assertNotIn("cjk-extra-space", {f.kind for f in findings_clean})

            # 3. English manuscript -> never flagged by cjk-extra-space
            en_txt = "All 17 samples show Al2O3 above 17% at 732.00 m depth.\n"
            p_en = root / "en.md"
            p_en.write_text(en_txt, encoding="utf-8")
            findings_en: list[ml.Finding] = []
            ml.check_invisible_and_typography(p_en, en_txt.splitlines(), 999, 999, False, findings_en)
            self.assertNotIn("cjk-extra-space", {f.kind for f in findings_en})
    def test_invisible_chars_mixed_compound_dash_and_quote_mix_without_false_endash_alarm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "draft.md"
            p.write_text(
                "Standard liquid–solid and mineral–pore interfaces coexist with face-sharing pores.\n"
                "However, kaolinite–pyrite-enriched layers\u00A0had mixed dashes and NBSP.\n"
                "It's mixed with it\u2019s, plus it's again and it\u2019s again.\n",
                encoding="utf-8",
            )
            lines = p.read_text(encoding="utf-8").splitlines()
            findings: list[ml.Finding] = []
            ml.check_invisible_and_typography(p, lines, len(lines), len(lines), False, findings)
            kinds = {f.kind for f in findings}
            self.assertIn("invisible-char", kinds)
            self.assertIn("word-dash-mix", kinds)
            self.assertIn("quote-style-mix", kinds)

            # Clean paper using standard word-pair en-dashes alongside hyphenated compounds must pass cleanly
            p_clean = Path(tmp) / "clean.md"
            p_clean.write_text(
                "Liquid–solid interfaces and mineral–pore boundaries govern face-sharing transport.\n",
                encoding="utf-8",
            )
            clean_findings: list[ml.Finding] = []
            ml.check_invisible_and_typography(
                p_clean, p_clean.read_text(encoding="utf-8").splitlines(), 10, 10, False, clean_findings
            )
            self.assertEqual(clean_findings, [])

    def test_cross_file_title_email_highlights_stale_venue_and_cli_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root / "submission"
            pack.mkdir()
            (root / "VENUE-FORMAT.md").write_text("# Venue Format\nVerified: 2026-01-01\n", encoding="utf-8")
            _make_docx(
                pack / "Manuscript.docx",
                [
                    "Pore-Scale Controls on Fluid Transport in Layered Media",
                    "1 Department of Earth Physics, North University",
                    "2 Department of Earth Physics, North University",
                    "Corresponding author: lead@north.edu",
                    "1. Introduction",
                    "Clean body prose without placeholders.",
                    "Generative AI declaration",
                    "No generative AI tools were used.",
                ],
            )
            _make_docx(
                pack / "Cover_Letter.docx",
                [
                    'We submit our manuscript entitled "Pore Scale Controls on Fluid Transport in Layered Media".',
                    "Corresponding author: other@south.edu",
                ],
            )
            _make_docx(
                pack / "Highlights.docx",
                [
                    "Highlights",
                    "First highlight bullet is concise.",
                    "Second highlight bullet exceeds the eighty-five character limit by adding unnecessary words here.",
                ],
            )
            findings, summary = ml.check_submission_pack(
                pack, required_sections=["generative ai declaration"], today=date(2026, 6, 1)
            )
            kinds = {f.kind for f in findings}
            self.assertIn("pack-title-mismatch", kinds)
            self.assertIn("pack-email-mismatch", kinds)
            self.assertIn("duplicate-affiliation", kinds)
            self.assertIn("highlight-count", kinds)
            self.assertIn("highlight-length", kinds)
            self.assertTrue(any("2026-01-01" in n for n in summary["notices"]))

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = ml.main(["--submission-pack", str(pack), "--json"])
            self.assertEqual(rc, 1)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["checks"]["submission_pack"], "findings")
            self.assertIn("submission_pack_summary", payload)


if __name__ == "__main__":
    unittest.main()
