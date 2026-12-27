"""Regression checks for persistent, source-scoped layout evidence."""

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manuscript_lint as ml
from lint_lib import layout
from lint_lib.profile_report import _inspect_paper_format


class LayoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def word(self, name="template.dotx", margin=720, size=22):
        path = self.root / name
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("word/document.xml", f"""<w:document xmlns:w="urn:test"><w:body>
            <w:p><w:r><w:t>Table 1. Data</w:t></w:r></w:p>
            <w:tbl><w:tblGrid><w:gridCol/><w:gridCol/></w:tblGrid><w:tr>
            <w:trPr><w:tblHeader/></w:trPr><w:tc><w:tcPr><w:gridSpan w:val="2"/></w:tcPr></w:tc></w:tr></w:tbl>
            <w:p><w:r><w:t>Note: confidential data</w:t></w:r></w:p>
            <w:sectPr><w:pgMar w:left="{margin}"/><w:lnNumType w:restart="continuous"/></w:sectPr>
            </w:body></w:document>""")
            z.writestr("word/styles.xml", f"""<w:styles xmlns:w="urn:test">
            <w:style w:styleId="c"><w:name w:val="Caption"/><w:rPr><w:sz w:val="{size}"/></w:rPr></w:style>
            </w:styles>""")
        return path

    def cli(self, *args, status=0):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            result = ml.main(["profile", *map(str, args)])
        self.assertEqual(status, result, stream.getvalue())
        return stream.getvalue()

    def test_template_only_and_output_comparison(self):
        template = self.word()
        output = self.word("target.docx", 900, 24)
        r = json.loads(self.cli("--layout-only", "--template", template, "--target", output, "--json"))
        item = r["layout"][0]
        self.assertEqual("continuous", item["sections"][0]["lnNumType"]["restart"])
        self.assertEqual([1, 3], [a["block"] for a in item["anchors"]])
        t = item["tables"][0]
        self.assertEqual((2, 2, 1, 1), (t["block"], t["grid_columns"], t["spans"], t["repeating_headers"]))
        self.assertNotIn("confidential", str(r))
        self.assertEqual(2, len(r["review"]))
        self.assertIn("pgMar.left", str(r["review"]))
        self.assertIn("Caption.rPr.sz", str(r["review"]))

    def test_venue_scope_and_failed_update(self):
        template = self.word()
        out = self.root / "layout.md"
        args = ["--layout-only", "--template", template, "--out", out]
        self.cli(*args, "--venue", "A")
        original = out.read_bytes()
        self.cli(*args, "--venue", "B", status=1)
        self.cli(*args, "--target", template, status=1)
        template.write_text("broken", encoding="utf-8")
        self.cli(*args, status=1)
        self.assertEqual(out.read_bytes(), original)

    def test_table_title_order_and_repeated_header(self):
        model = layout.inspect_layout(self.word(), "Template")
        output = layout.inspect_layout(self.word("out.docx"), "Output")
        output["tables"][0].update(repeating_headers=0)
        output["anchors"][0]["block"] = 3
        output["anchors"][1]["block"] = 1
        issues = layout.compare_template(model, output)
        self.assertIn("reverse order", str(issues))
        self.assertIn("Note candidate and table", str(issues))
        self.assertIn("no repeated header", str(issues))

    def test_section_refresh_keeps_notes_and_source_history(self):
        ref = self.root / "paper.md"
        ref.write_text("## Results\nWe observed a change in both groups.\n\n"
                       "## Discussion\nThe change reflects differences between the groups.", encoding="utf-8")
        out = self.root / "VENUE-PROFILE.md"
        self.cli(ref, "--template", self.word(), "--out", out, "--venue", "A", "--section", "Results")
        text = out.read_text(encoding="utf-8")
        self.assertIn("Template ·", text)
        text = text.replace("<!-- LAYOUT-NOTES:END -->", "Retain legend outside panel.\n<!-- LAYOUT-NOTES:END -->")
        out.write_text(text, encoding="utf-8")
        self.cli(ref, "--out", out, "--venue", "A", "--section", "Discussion")
        self.cli("--layout-only", "--template", self.word(margin=901), "--out", out, "--venue", "A")
        text = out.read_text(encoding="utf-8")
        self.assertEqual(1, text.count("Template ·"))
        self.assertIn("Retain legend outside panel.", text)
        self.assertIn("left=901", text)
        self.cli(ref, "--out", out, "--venue", "B", "--section", "Discussion")
        self.assertNotIn("Retain legend", out.read_text(encoding="utf-8"))
        self.assertNotIn("Template ·", out.read_text(encoding="utf-8"))

    def test_ocr_fragments_do_not_vote_on_note_style(self):
        for ext in ("pdf", "txt", "md"):
            r = _inspect_paper_format(Path("ref." + ext), "Table 1. Samples\n\n^t 寸 o\n^T )\n^r oo\n^t oo o o o", False)
            self.assertFalse(r["table_note_styles"])
        r = _inspect_paper_format(Path("ref.pdf"), "Note: a narrative aside", False)
        self.assertFalse(r["table_note_styles"])
        self.assertIsNone(layout._role("^t 寸 o"))
        self.assertIsNone(layout._role("^ozaj ) UIX66SU +"))
        self.assertEqual("note?", layout._role("a Values below detection are omitted."))

    def test_ambiguous_references_are_not_caption_examples(self):
        r = _inspect_paper_format(Path("article.pdf"), "Table 1. The samples differ.\n\n"
                                  "Table 1. Samples\n\nTable 2. Other data", False)
        self.assertEqual(["Table 2. Other data"], r["caption_samples"])

    def test_template_in_reference_folder_is_never_an_example(self):
        (self.root / "paper.md").write_text("## Results\nWe observed a change in both groups.", encoding="utf-8")
        template = self.word("submission.docx")
        data = json.loads(self.cli(self.root, "--template", template, "--json"))
        self.assertEqual(["Template"], [item["role"] for item in data["layout"]])
        self.assertNotIn("submission.docx", str(data["sources"] + data["skipped_sources"]))
        template.write_text("broken", encoding="utf-8")
        self.cli(self.root, "--template", template, status=1)

    def test_pdf_geometry_and_empty_page(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest("optional PyMuPDF")
        p = self.root / "sample.pdf"
        with pymupdf.open() as doc:
            page = doc.new_page()
            page.insert_text((90, 260), "Figure 1 shows a change.")
            page.insert_text((90, 300), "Fig. 1. Uptake", fontsize=9)
            for i in range(1, 8):
                page.insert_text((25, 20 * i), str(i))
            doc.new_page()
            doc.save(p)
        item = layout.inspect_layout(p, "Example")
        self.assertEqual([2], item["no_text"])
        self.assertEqual(20, item["margin_sequences"][0]["pitch_pt"])
        self.assertEqual(["Fig.1"], [a["role"] for a in item["anchors"]])
        self.assertEqual(9, item["anchors"][0]["size_pt"])
        self.assertIn("p.1", layout.render_layout([item]))
