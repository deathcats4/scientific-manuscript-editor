"""Unit tests for scripts/manuscript_lint.py universal checks, style-audit, and compare gate."""

import json
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manuscript_lint as ml


class ManuscriptLintTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="manuscript-lint-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write_doc(self, name: str, content: str) -> Path:
        p = self.root / name
        p.write_text(content, encoding="utf-8")
        return p

    def _scan(
        self,
        content: str,
        **kwargs,
    ) -> list[ml.Finding]:
        path = self.write_doc("sample.md", content)
        findings, _ = ml.scan_file(path, [], **kwargs)
        return findings

    def test_masking_prevents_false_positives_in_non_prose(self):
        text = (
            "---\n"
            "title: A -- B\n"
            "---\n\n"
            "| Col A | Col B |\n"
            "| --- | --- |\n"
            "| 1 | 2 |\n\n"
            "```python\n"
            "# A -> B -> C; ~80; 中文逗号，\n"
            "x = 'a--b'\n"
            "```\n\n"
            "Inline math $M(A \\rightarrow B; ~80) = 1.0$ and citation \\cite{smith--2020} "
            "plus standard callouts (Fig. 1) and (Smith et al., 2020) are preserved in 12 samples.\n"
        )
        findings = self._scan(
            text, count_dashes=True, no_tilde=True, no_em_dash=True, style_audit=True
        )
        self.assertEqual([], findings)

    def test_style_audit_detects_dash_cluster_and_parenthetical_overload(self):
        text = (
            "The reaction—which occurred at 150 C—proceeded rapidly—despite low permeability.\n\n"
            "This sample (collected from core A; depth 120 m; heated prior to analysis) "
            "showed enrichment (observed in three replicates; see appendix for raw counts) "
            "and stability (measured across five intervals under anoxic conditions).\n"
        )
        findings = self._scan(text, style_audit=True)
        kinds = {f.kind for f in findings}
        self.assertIn("dash-cluster", kinds)
        self.assertIn("paren-overload", kinds)
        self.assertIn("parenthetical-cluster", kinds)
        self.assertTrue(all(f.severity == "warn" for f in findings if f.kind in {"dash-cluster", "parenthetical-cluster"}))

    def test_style_audit_detects_symbol_chains_openers_and_recurrence(self):
        text = (
            "However, the contact frequency M(A->B) shifted from 24.5 -> 11.2 -> 3.8 across zones. "
            "However, this pattern in the upper sandstone unit differs from A/B/C.\n\n"
            "Moreover, this pattern in the upper sandstone unit suggests three drivers: "
            "First, porosity; Second, mineralogy; Third, fluid flux.\n\n"
            "Furthermore, this pattern in the upper sandstone unit highlights the role of texture. "
            "Taken together, these observations underscore the mechanism. "
            "Collectively, these results underscore the trend. "
            "Notably, the model underscores the boundary.\n"
        )
        findings = self._scan(text, style_audit=True)
        kinds = {f.kind for f in findings}
        self.assertIn("symbol-notation", kinds)
        self.assertIn("symbol-chain", kinds)
        self.assertIn("slash-chain", kinds)
        self.assertIn("repeated-opener", kinds)
        self.assertIn("ordinal-scaffold", kinds)
        self.assertIn("phrase-recurrence", kinds)
        self.assertIn("reporting-verb-cluster", kinds)

    def test_style_audit_detects_consistent_with_variants(self):
        text = (
            "The phase boundary shifted, consistent with earlier observations.\n\n"
            "Consistent with field constraints, the pore network remained connected.\n\n"
            "This mineral assemblage is consistent with reducing conditions.\n"
        )
        findings = self._scan(text, style_audit=True)
        clusters = [f for f in findings if f.kind == "reporting-verb-cluster"]
        self.assertTrue(
            any("'consistent with' appears 3 times" in f.detail for f in clusters),
            clusters,
        )

    def test_default_mode_without_style_audit_stays_mechanical_only(self):
        text = (
            "The reaction—which occurred at 150 C—proceeded rapidly.\n"
            "Value chain 24.5 -> 11.2 -> 3.8 in prose.\n"
        )
        findings = self._scan(text, count_dashes=False, style_audit=False)
        self.assertEqual([], findings)

    def test_tier2_single_use_silent_and_tier1_cluster_flagged(self):
        clean_single = "Accurate boundary conditions are crucial for the reactive-transport solver."
        self.assertEqual([], self._scan(clean_single, style_audit=True))

        noisy = "This study delves into the intricate porosity network, highlighting a crucial control."
        findings = self._scan(noisy, style_audit=True)
        kinds = {f.kind for f in findings}
        self.assertIn("tier1-style-word", kinds)
        self.assertIn("trailing-participle-commentary", kinds)
        self.assertIn("style-cluster", kinds)

    def test_ignore_and_watch_terms_and_zh_ngrams(self):
        doc = (
            "砂岩储层孔隙连通性控制着铀浸出效率。\n\n"
            "在深部还原带中，砂岩储层孔隙连通性明显偏低。\n\n"
            "对比表明，砂岩储层孔隙连通性与方解石胶结有关。\n"
        )
        findings = self._scan(doc, style_audit=True, extra_terms=["方解石胶结"])
        kinds = {f.kind for f in findings}
        self.assertIn("phrase-recurrence", kinds)
        self.assertIn("author-watch", kinds)

        robust_doc = "The estimator is robust to outliers.\n\nA robust regression confirmed the slope."
        self.assertEqual([], self._scan(robust_doc, style_audit=True))

        clustered = "The estimator is robust to outliers and crucial for calibration."
        self.assertTrue(any(f.kind == "style-cluster" for f in self._scan(clustered, style_audit=True)))
        self.assertEqual([], self._scan(clustered, style_audit=True, ignore_terms=["robust"]))

    def test_ref_baseline_comparison(self):
        ref_file = self.write_doc(
            "ref.md",
            "A robust estimator handled outliers well. Another robust method gave stable fits. "
            "However, variance remained low across all intervals.",
        )
        target_file = self.write_doc(
            "target.md",
            "A robust fit was used here. A robust check confirmed it. A robust test held.\n\n"
            "This step is crucial. Another crucial point follows. A third crucial constraint applies.",
        )
        baseline = ml.build_ref_baseline([str(ref_file)])
        findings, _ = ml.scan_file(target_file, [], style_audit=True, ref_baseline=baseline)
        details = " | ".join(f.detail for f in findings if f.kind == "ref-excess")
        self.assertIn("crucial", details)
        self.assertNotIn("robust", details)

    def test_section_citation_move_is_visible_even_when_full_counts_match(self):
        before = "## Introduction\nBackground.\n## Discussion\nContrast (Lee, 2020)."
        after = "## Introduction\nBackground (Lee, 2020).\n## Discussion\nContrast."
        baseline = ml.run_compare(before, after)
        report = ml.run_compare(before, after, citation_section="Discussion")
        self.assertTrue(report["hard_gate_passed"])
        section = report["advisory_checks"].pop("citation_section")
        self.assertEqual(report, baseline)
        self.assertEqual(section["removed_here_still_elsewhere"], ["Lee, 2020"])
        self.assertEqual(section["removed_from_text"], [])
        self.assertEqual((section["before_distinct"], section["after_distinct"]), (1, 0))

    def test_section_citation_cli_bilingual_and_repeated_labels(self):
        before = self.write_doc("a.md", "## 4. 讨论\n结果（张三等，2020）。\n### 小节\n"
                                "对照（张三等，2020）[2, 3]。\n## 参考文献\n[4] Jones, 2019.\n")
        after = self.write_doc("b.md", "## Discussion\nResults [3, 4].\n## References\n[2] 张三等，2020.\n")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = ml._main_compare([str(before), str(after), "--citation-section", "Discussion", "--json"])
        self.assertEqual(code, 2)
        section = json.loads(output.getvalue())["advisory_checks"]["citation_section"]
        self.assertEqual((section["before_distinct"], section["after_distinct"]), (3, 2))
        self.assertEqual(section["removed_from_text"], ["[2]", "张三等, 2020"])
        self.assertEqual(section["added_here"], ["[4]"])

    def test_section_citation_compound_surname_is_distinct_from_last_word(self):
        before = ("## Discussion\nResults (Van Dorn et al., 2020; Dorn et al., 2020).\n"
                  "## References\n- Van Dorn, R., Lee, C., 2020. Study.\n")
        after = "## Discussion\nSee Dorn et al. (2020)."
        result = ml.run_compare(before, after, citation_section="Discussion")
        section = result["advisory_checks"]["citation_section"]
        self.assertEqual(section["before_distinct"], 2)
        self.assertEqual(section["removed_from_text"], ["Van Dorn et al., 2020"])
        self.assertEqual(result["hard_checks"]["citations"]["missing"], {"Van Dorn et al., 2020": 1})
        # Both drafts use the same name even if one lacks a bibliography.
        same = ml.run_compare(before, before.split("## References")[0])
        self.assertTrue(same["hard_gate_passed"])

    def test_section_citation_missing_or_ambiguous_is_not_zero(self):
        before = "## Discussion\nObserved [1]."
        for after in ("No heading.", before + "\n## Discussion\nAgain [2]."):
            report = ml.run_compare(before, after, citation_section="Discussion")
            section = report["advisory_checks"]["citation_section"]
            self.assertEqual(section["status"], "unavailable")
            self.assertNotIn("removed_from_text", section)
            self.assertIn("unavailable", ml.format_compare_markdown(report, "a", "b"))

    def test_section_citation_latex_includes_subsections_only(self):
        before = "\\section{Discussion}\n\\subsection{Scope}\nSee \\cite{refA,refB}.\n\\section{Conclusion}\nSee \\cite{refC}."
        after = before.replace("refA,refB", "refB,refD")
        report = ml.run_compare(before, after, True, True, citation_section="Discussion")
        section = report["advisory_checks"]["citation_section"]
        self.assertEqual(section["before_distinct"], 2)
        self.assertEqual(section["removed_from_text"], [r"\cite{refA}"])
        self.assertIn(r"\cite{refD}", ml.format_compare_markdown(report, "a", "b"))

    def test_compare_fidelity_gate(self):
        before = "It is important to note that porosity reached 1,000 ppm in Fig. 3 \\cite{smith2020}. This may indicate dissolution."
        after = "Porosity reached 1000 ppm in Fig. 3 \\cite{smith2020}, which may indicate dissolution."
        res_ok = ml.run_compare(before, after)
        self.assertTrue(res_ok["hard_gate_passed"])
        self.assertEqual([], res_ok["advisory_checks"]["flags"])

        bad_before = "Permeability increased from 12.5 to 28.4 mD in Fig. 2 \\cite{lee2021}. These data may suggest clay migration."
        bad_after = "Permeability increased to 28.4 mD in Fig. 2. These data prove clay migration."
        res_bad = ml.run_compare(bad_before, bad_after)
        self.assertFalse(res_bad["hard_gate_passed"])
        self.assertIn("12.5", res_bad["hard_checks"]["numbers"]["missing"])
        self.assertIn("\\cite{lee2021}", res_bad["hard_checks"]["citations"]["missing"])
        self.assertTrue(any("upgrade" in flag.lower() for flag in res_bad["advisory_checks"]["flags"]))

    def test_clean_manuscript_passes_strict_checks(self):
        doc = self.write_doc(
            "clean.md",
            """# Sample Study

## Abstract

We analyze sandstone pore networks via 3D micro-computed tomography (Micro-CT) and automated mineralogy (TIMA). Heavy phases agree at 14.08 vol% versus 15.33 area%.

**Keywords:** Porosity; Uranium

## 1. Introduction

Natural pore networks govern fluid flow (Smith, 2020; H. Zhang et al., 2023; H.J. Zhang, 2023). We use Micro-CT and TIMA to quantify ore textures (Fig. 1).

## 2. Results

Porosity reaches 13.09 area% across the section (Fig. 1a; Fig. 2).

| Phase | Value |
|---|---:|
| Porosity | 13.09 |

## References

- Smith, A., 2020. Pore flow. Journal 1, 1-10.
- Zhang, H., Li, B., 2023. Flow paths. Journal 2, 11-20.
- Zhang, H.J., 2023. Ore textures. Journal 3, 21-30.

## FIGURE CAPTIONS

**Fig. 1.** Overview of (a) pores and (b) grains.

**Fig. 2.** Summary profile.
""",
        )
        findings, metrics = ml.scan_file(
            doc,
            [],
            strict_parens=True,
            no_em_dash=True,
            no_tilde=True,
            max_abstract_words=250,
            max_sentence_words=70,
            forbid_patterns=["tracer"],
            fail_on_placeholders=True,
        )
        self.assertEqual([], findings)
        self.assertEqual(3, metrics["references_count"])
        self.assertEqual(0, metrics["errors"])

    def test_universal_defects_detected_by_default(self):
        doc = self.write_doc(
            "bad.md",
            """# Bad Draft

## Abstract

Here is the revised abstract with [email to be inserted] and modeling versus modelling at 10 µm and 10 μm.

**Keywords:** Test

## 1. Introduction

Using BSE before defining backscattered electron (BSE) fails. Citing Fig. 2 before Fig. 1 and panel Fig. 1c out of bounds (Alpha, 2021). Also C:\\temp\\secret.txt and中文逗号，in English.
Long overload (this is a very long explanatory parenthetical clause; with semicolon and many extra words that should be prose).

| A | B |
|---|---|
| 1 | 2 | 3 |

## References

- Alpha, A., 2021. Paper one. Journal 1, 1-5.
- Beta, B., 2022b. Paper two. Journal 2, 6-10.

## FIGURE CAPTIONS

**Fig. 1.** Only panels (a) and (b).

**Fig. 2.** Second figure.
""",
        )
        findings, _ = ml.scan_file(doc, [])
        kinds = {f.kind for f in findings}
        for expected in (
            "placeholder",
            "spelling-mix",
            "micro-symbol-mix",
            "acronym-before-def",
            "display-order",
            "display-panel",
            "local-path",
            "mixed-punctuation",
            "paren-overload",
            "table-columns",
            "ref-year-gap",
            "ref-uncited",
        ):
            self.assertIn(expected, kinds, f"Missing expected finding kind: {expected} in {kinds}")

    def test_parenthetical_data_is_an_error_even_once(self):
        for value in (
            "约 7.8%；图 7", "图 1，15.34 area%", "表 2；6.8％", "5.92% 对比 9.22%",
            "11.2–13.7 mg/L", "1–10 μm", "0.42", "24 例", "3.4‰", "n = 12",
            "p < 0.05", "r = −0.83", "R^{2} = 0.61", "95% CI 0.31–0.53",
            "Table 1, n = 24", "Fig. 2g, 4.5%", "Fig. 2, 15%", "SD = 0.7", "12 samples",
        ):
            with self.subTest(value=value):
                text = f"Observed values differed （{value}）.\n"
                found = [f for f in self._scan(text) if f.kind == "parenthetical-data"]
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0].severity, "error")

    def test_parenthetical_data_exceptions_are_exact(self):
        text = "The estimate was 0.42 (n = 12) with low variance (p < 0.05).\n"
        for strict in (False, True):
            found = self._scan(text, allowed_parens={"n = 12"}, strict_parens=strict)
            flags = [f for f in found if f.kind in {"parenthetical-data", "strict-parens"}]
            self.assertEqual(len(flags), 1)
            self.assertIn("p < 0.05", flags[0].detail)

    def test_parenthetical_data_excludes_references_and_notation(self):
        text = (
            "U(VI) reached 8.4% (Fig. 2g; Table 3) in the samples (Smith, 2021). "
            "The test (CT) used 12 samples and returned p < 0.05 (Section 3.2).\n"
            "孔隙度为 15.34 area%（图 1g、图 2m，表 1），见张三等（2021）。\n"
            "多个分图也显示这一关系（图 8b、图 9f、9g）。\n"
            "Inline math $f(0.12)$, code `(95%)` and U(IV).\n"
            "| estimate | error |\n|---|---|\n| 2 | (0.14) |\n"
        )
        self.assertFalse([f for f in self._scan(text) if f.kind == "parenthetical-data"])

    def test_opt_in_strict_parens_allow_paren_and_config(self):
        doc = self.write_doc(
            "style.md",
            """# Style Check

## Abstract

Porosity differs (6.32 vol% vs. 13.09 area%) with ~80 vol% matrix—plus tracer (3D Micro-CT).

**Keywords:** Style
""",
        )
        default_findings, _ = ml.scan_file(doc, [])
        self.assertEqual(["parenthetical-data"], [f.kind for f in default_findings])

        strict_findings, _ = ml.scan_file(
            doc,
            [],
            strict_parens=True,
            no_em_dash=True,
            no_tilde=True,
            forbid_patterns=["tracer"],
            allowed_parens={"3D Micro-CT"},
        )
        kinds = {f.kind for f in strict_findings}
        self.assertEqual({"strict-parens", "informal-tilde", "em-dash", "forbidden-term"}, kinds)
        self.assertEqual(1, sum(1 for f in strict_findings if f.kind == "strict-parens"))

        cfg_path = self.write_doc(
            "lint.json",
            json.dumps({"strict_parens": True, "forbid": ["tracer"], "allowed_parens": ["3D Micro-CT"]}),
        )
        cfg = ml.load_config(str(cfg_path))
        self.assertTrue(cfg["strict_parens"])
        self.assertEqual(["tracer"], cfg["forbid"])
        self.assertEqual(["3D Micro-CT"], cfg["allowed_parens"])

    def _write_minimal_docx(self, name: str, document_xml: str, footnotes_xml: str | None = None) -> Path:
        path = self.root / name
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
            zf.writestr("word/document.xml", document_xml)
            if footnotes_xml is not None:
                zf.writestr("word/footnotes.xml", footnotes_xml)
        return path

    def test_docx_extraction_skips_del_field_codes_omath_and_lock_files(self):
        doc_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
  <w:body>
    <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Abstract</w:t></w:r></w:p>
    <w:p>
      <w:r><w:t>Porosity reached 14.5 vol% (Smith, 2020) while </w:t></w:r>
      <w:del><w:r><w:delText>this study delves into old deleted prose (long; semicolon; deleted aside) and</w:delText></w:r></w:del>
      <w:r><w:instrText> ADDIN ZOTERO_ITEM CSL_CITATION {"raw":"C:\\\\temp\\\\secret.txt"} </w:instrText></w:r>
      <m:oMath><m:r><m:t>M(A-&gt;B)</m:t></m:r></m:oMath>
      <w:r><w:t> remained stable (Fig. 1).</w:t></w:r>
    </w:p>
    <w:tbl>
      <w:tr><w:tc><w:p><w:r><w:t>Col A</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Col B</w:t></w:r></w:p></w:tc></w:tr>
      <w:tr><w:tc><w:p><w:r><w:t>Merged row</w:t></w:r></w:p></w:tc></w:tr>
    </w:tbl>
    <w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t>References</w:t></w:r></w:p>
    <w:p><w:r><w:t>Smith, A., 2020. Pore flow. Journal 1, 1-10.</w:t></w:r></w:p>
    <w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t>Figure Captions</w:t></w:r></w:p>
    <w:p><w:r><w:t>Fig. 1. Overview profile.</w:t></w:r></w:p>
  </w:body>
</w:document>"""
        foot_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:t>---</w:t></w:r></w:p></w:footnote>
  <w:footnote w:id="1"><w:p><w:r><w:t>Measurement note.</w:t></w:r></w:p></w:footnote>
</w:footnotes>"""
        docx_path = self._write_minimal_docx("paper.docx", doc_xml, foot_xml)
        # Lock file ~$paper.docx should be ignored when scanning directory
        (self.root / "~$paper.docx").write_bytes(b"not a zip")

        paths = ml.iter_paths([str(self.root)])
        self.assertEqual([docx_path], paths)

        findings, metrics = ml.scan_file(docx_path, [], strict_parens=True, style_audit=True)
        self.assertEqual([], findings)
        self.assertEqual("docx", metrics["carrier"])
        self.assertEqual(1, metrics["references_count"])

        # Compare .docx against modified text detects dropped number
        cmp_res = ml.run_compare(ml.read_text(docx_path)[0], "Porosity reached 15.0 vol% (Smith, 2020) (Fig. 1).")
        self.assertFalse(cmp_res["hard_gate_passed"])
        self.assertIn("14.5", cmp_res["hard_checks"]["numbers"]["missing"])

    def test_tex_and_qmd_carriers_and_unsupported_error(self):
        tex_path = self.write_doc(
            "paper.tex",
            r"""\documentclass{article}
\usepackage[utf8]{inputenc}
\newcommand{\myterm}{A -> B -> C}
\begin{document}
\begin{abstract}
Porosity reached 14.5 vol\% across pages 10--20 (Fig.~\ref{fig:1}).
\end{abstract}
% Old comment with delve and (a; b; c; d; e; f) and 中文逗号，
Porosity remained stable in Table~1 \cite{smith2020}.
\begin{thebibliography}{9}
\bibitem{smith2020} Smith, 2020.
\bibitem{unused2021} Unused, 2021.
\end{thebibliography}
\end{document}
""",
        )
        findings, metrics = ml.scan_file(
            tex_path, [], count_dashes=True, no_tilde=True, strict_parens=True, style_audit=True
        )
        kinds = {f.kind for f in findings}
        self.assertEqual({"ref-uncited"}, kinds)
        self.assertEqual("tex", metrics["carrier"])

        qmd_path = self.write_doc(
            "analysis.qmd",
            "---\ntitle: Quarto Draft\n---\n\n```{r}\nx <- 1 -- 2\n```\n\nPorosity remained steady.\n",
        )
        self.assertIn(qmd_path, ml.iter_paths([str(self.root)]))
        self.assertEqual([], ml.scan_file(qmd_path, [], count_dashes=True, style_audit=True)[0])

        doc_legacy = self.write_doc("legacy.doc", "binary")
        legacy_findings, _ = ml.scan_file(doc_legacy, [])
        self.assertEqual("carrier-read-error", legacy_findings[0].kind)

    def test_decorative_bold_credit_exemption_cjk_ngrams_and_compare_years(self):
        prose_doc = self.write_doc(
            "bold_and_credit.md",
            """# Study

## Abstract

We measured **high porosity** in sandstone cores.

**Keywords:** Porosity

## 1. Introduction

**Method A:** We processed 100 samples across Zone A and Zone B.

## CRediT authorship contribution statement

**Alice Chen (Conceptualization, Methodology); Bob Li (Writing – review & editing).**

## References

- Chen, A., 2020. Sandstone pores (1), 10-20.
- Li, B., 2021. Core imaging (2), 21-30.
- Wang, C., 2022. Mineral maps (3), 31-40.
""",
        )
        findings, _ = ml.scan_file(prose_doc, [], strict_parens=True, style_audit=True)
        kinds = [f.kind for f in findings]
        self.assertIn("decorative-bold", kinds)
        self.assertIn("report-style-label", kinds)
        self.assertNotIn("parenthetical-cluster", kinds)
        self.assertNotIn("strict-parens", kinds)

        zh_doc = (
            "## 1. 引言\n\n"
            "样本 Zone A 的孔隙率与 Zone B 明显不同。\n\n"
            "在另一段中，Zone C 与 Zone A 的差异仍然存在。\n\n"
            "第三段再次比较 Zone B 和 Zone C 的趋势。\n"
        )
        zh_findings = self._scan(zh_doc, style_audit=True)
        zh_en_ngrams = [f.detail for f in zh_findings if f.kind == "phrase-recurrence" and "[en]" in f.detail]
        self.assertEqual([], zh_en_ngrams)

        cmp_moved = ml.run_compare(
            "Mean permeability is 0.85 m/d (see also Huang, 2017; Zhang et al., 2024).",
            "Mean permeability is 0.85 m/d (Huang, 2017; Zhang et al., 2024).",
        )
        self.assertTrue(cmp_moved["hard_gate_passed"])

    def test_section_extraction_and_profile_generation(self):
        ref_md = self.write_doc(
            "ref_paper.md",
            """# Reference Paper

## 1. Introduction
However, previous models overlooked fluid mixing. This gap persists in deep basins.

## 4. Discussion
Surface morphology indicates two distinct stages (Smith, 2020). Fluid inclusions show modest salinity across all samples. This pattern likely reflects progressive cooling along fault zones. Early grains preserve pristine cores, whereas late rims record sulfur loss. Consequently, isotope fractionation remained buffered during late alteration.

## References
- Smith, A., 2020. Surface changes. Journal 1, 1-10.
""",
        )
        ref_tex = self.write_doc(
            "ref_tex.tex",
            r"""\section{Introduction}
Intro text that should not enter discussion profile.
\section{Discussion}
Trace element ratios suggest rapid precipitation under reducing conditions. The observed trend may indicate localized sulfate reduction.
\begin{thebibliography}{9}
\bibitem{smith2020} Smith 2020.
\end{thebibliography}
""",
        )
        extracted_md, matched_md = ml._extract_section_text(ref_md.read_text(encoding="utf-8"), "Discussion")
        self.assertEqual(["4. Discussion"], matched_md)
        self.assertIn("Surface morphology", extracted_md)
        self.assertNotIn("previous models overlooked", extracted_md)

        extracted_tex, matched_tex = ml._extract_section_text(ref_tex.read_text(encoding="utf-8"), "Discussion", is_tex=True)
        self.assertEqual(["Discussion"], matched_tex)
        self.assertIn("Trace element ratios", extracted_tex)
        self.assertNotIn("should not enter", extracted_tex)

        target_md = self.write_doc(
            "target_draft.md",
            """## Discussion
We observed complex spatial zoning—with three distinct generations—across the core (collected from deep intervals; heated in vacuum; measured twice) and moreover the trend proves rapid mixing. Furthermore, however, the signal shows high variance (mostly due to local alteration; see notes; repeated across five intervals) in every zone.
""",
        )
        out_profile = self.root / "VENUE-PROFILE.md"
        rc = ml.main([
            "profile",
            str(ref_md),
            str(ref_tex),
            "--section",
            "Discussion",
            "--target",
            str(target_md),
            "--target-role",
            "content-only",
            "--venue",
            "Journal of Earth Testing",
            "--article-type",
            "Research Article",
            "--out",
            str(out_profile),
        ])
        self.assertEqual(0, rc)
        rendered = out_profile.read_text(encoding="utf-8")
        self.assertIn("# Venue Profile (VENUE-PROFILE)", rendered)
        self.assertIn("Journal of Earth Testing", rendered)
        self.assertIn("`content-only`", rendered)
        self.assertIn("Target vs. Benchmark Contrastive Delta", rendered)
        self.assertIn("Per-Paper Dispersion & Pooled Baseline", rendered)
        self.assertIn("Range (min–max)", rendered)
        self.assertIn("`Discussion`", rendered)

        # Omitting --target-role keeps role 'unset' even when --target is supplied
        unset_target_report = ml.build_style_profile_report(
            [str(ref_md)],
            section_query="Discussion",
            target_path=target_md,
        )
        self.assertEqual("unset", unset_target_report["draft_style_role"])

        # Canonical approved-anchor and legacy anchor alias both normalize to approved-anchor
        anchor_report = ml.build_style_profile_report(
            [str(ref_md)],
            section_query="Discussion",
            target_path=target_md,
            target_role="approved-anchor",
        )
        self.assertEqual("approved-anchor", anchor_report["draft_style_role"])
        self.assertIn("`approved-anchor`", ml.format_style_profile_markdown(anchor_report))

        alias_report = ml.build_style_profile_report(
            [str(ref_md)],
            section_query="Discussion",
            target_path=target_md,
            target_role="anchor",
        )
        self.assertEqual("approved-anchor", alias_report["draft_style_role"])

        unset_report = ml.build_style_profile_report([str(ref_md)], section_query="Discussion")
        self.assertEqual("unset", unset_report["draft_style_role"])

    def test_ref_style_drift_and_compare_preference_learning(self):
        ref_clean = self.write_doc(
            "ref_clean.md",
            """## Discussion
Solute concentration decreases with cooling across the upper sandstone unit. Fluid mixing remains limited along low-permeability barriers. Solids precipitate slowly when sulfate supply stays low. Local redox gradients control mineral zonation across beds. Isotope ratios confirm limited thermal overprinting in deeper cores. Pore connectivity drops sharply near cemented fractures.
""",
        )
        drifty_target = self.write_doc(
            "drifty_target.md",
            """## Discussion
This section—which covers every single sample from the deep core—highlights how permeability drops (observed in twenty cores; measured under dry air; tested across four cycles) while porosity stays low—even when temperature rises—across the entire upper horizon (unlike adjacent units; see supplementary notes; tested at room pressure) and shows strong heterogeneity (measured across five slices; verified twice; compared against regional controls) in the matrix.
In addition, the cementation pattern—observed in thin sections—indicates rapid precipitation across multiple stages without sustained mixing in any of the tested intervals.
More specifically, grain coatings thicken along microfractures where fluid velocity slows near clay-rich laminae during late diagenetic burial across the basin.
Furthermore, dissolution pores remain isolated inside dense overgrowths where reactive fluids could not penetrate dense matrix patches during peak burial stages.
""",
        )
        baseline = ml.build_ref_baseline([str(ref_clean)], section_query="Discussion")
        self.assertIsNotNone(baseline)
        findings, _ = ml.scan_file(drifty_target, [], style_audit=True, ref_baseline=baseline)
        drift_details = " | ".join(f.detail for f in findings if f.kind == "ref-style-drift")
        self.assertIn("mean sentence length", drift_details)
        self.assertIn("substantive parentheticals", drift_details)
        self.assertIn("em/double dashes", drift_details)

        before_ai = (
            "However, the sample—which was heated—showed a crucial shift (collected in summer; dried overnight) "
            "and proved dissolution (tested twice; see notes). Moreover, this underscores the mechanism."
        )
        after_author = (
            "The sample was heated and showed a shift after summer collection and overnight drying, "
            "which may indicate dissolution. This mechanism fits the field data."
        )
        cmp_res = ml.run_compare(before_ai, after_author)
        rules_text = " | ".join(cmp_res["style_deltas"]["candidate_rules"])
        self.assertIn("no_em_dash", rules_text)
        self.assertIn("parentheticals", rules_text)
        self.assertIn("connectors", rules_text)
        self.assertIn("crucial", rules_text)
        self.assertIn("softened assertive", rules_text)

    def test_reference_insertion_preserves_all_prose_counts_and_offsets(self):
        original = "A signal persisted{}; a second signal increased. Both were stable."
        expected = ml.compute_prose_profile(ml._mask_for_style(original.format(""))[0])
        self.assertEqual((10, 2, 1), (expected["en_words"], expected["sentences"], expected["counts"]["semicolons"]))
        for insertion in (
            " (Fig. 10d, e; Worden and Morad, 1999)", " (Table S1; Figs. 1–3)",
            " (Smith et al., 2023a, b; H.J. Zhang, 2023)", " H.J. Zhang, 2023",
            " (Van Allen et al., 2023)", " Zhang (2023)", " Figure 10a", " [1; 3–5]",
            r" \citep[see][p. 2]{a,b}", " $x;y$", " (Eq. (2); Table 1)",
        ):
            with self.subTest(insertion=insertion):
                raw = original.format(insertion)
                masked, _ = ml._mask_for_style(raw)
                self.assertEqual(len(raw), len(masked))
                self.assertEqual(raw.index("Both"), masked.index("Both"))
                self.assertEqual(expected, ml.compute_prose_profile(masked))

    def test_experimental_year_is_body_and_initials_are_not_sentences(self):
        note = "(Zone A was compared with Zone B in March 2023)"
        self.assertEqual(note, ml.mask_prose(note))
        raw = "We repeated the trial (in March 2023; conditions varied)."
        p = ml.compute_prose_profile(ml._mask_for_style(raw)[0])
        self.assertEqual((8, 1, 1), (p["en_words"], p["counts"]["parens"], p["counts"]["semicolons"]))
        self.assertEqual(2, len(ml._split_sentences("H.J. Zhang, 2023 reported the change. It persisted.")))
        self.assertIn("2023", ml._extract_numbers(note))

    def test_table_and_note_do_not_affect_body_profile(self):
        body = "The table shows a change; both groups may differ."
        expected = ml.compute_prose_profile(body)
        for table in (
            "**Table 1.** This may prove a difference; an estimate follows.\n\n"
            "| Group | Mean |\n|---|---|\n| First | 2 |\n\n^{a} This proves a change; use caution.",
            "Table S2. The groups may differ.\n\nGroup | Mean\n--- | ---\nA | may prove; verify",
            r"\begin{table}\caption{This may prove a difference; see estimates.}\end{table}",
        ):
            with self.subTest(table=table):
                masked, _ = ml._mask_for_style(body + "\n\n" + table, is_tex=table.startswith("\\"))
                self.assertEqual(expected, ml.compute_prose_profile(masked))
        self.assertIn("shows a change", ml._mask_for_style("Table 1 shows a change.")[0])

    def test_plain_and_pdf_headings_and_column_order(self):
        for line in ("0.62. Mixtures were prepared", "728.50 Mass of", "307", "Results are shown below."):
            self.assertIsNone(ml._format_pdf_heading(line, 14, True, 10))
        path = self.write_doc("paper.txt", "1. Introduction\nIntro alone.\n2. Results and discussion\n"
                              "Both groups differ.\n2.1. Additional results\nAnother finding.\n"
                              "2.2. Sensitivity\nThe finding persists.\n3. Conclusions\nConclusion alone.")
        for q in ("Results", "Discussion"):
            report = ml.build_style_profile_report([str(path)], section_query=q)
            self.assertIsNone(report["profile"])
            self.assertIn("combined", report["skipped_sources"][0]["reason"])
        for q, count in (("Introduction", 1), ("Results and discussion", 3)):
            report = ml.build_style_profile_report([str(path)], section_query=q)
            self.assertEqual(count, report["profile"]["sentences"])
            self.assertEqual(1, len(report["sources"][0]["matched_headings"]))
        blocks = [dict(x0=x, y0=y, x1=x+w, y1=y+10, name=n)
                  for n,x,y,w in (("right2",320,160,220), ("left1",40,80,220),
                                  ("divider",40,130,500), ("right1",320,80,220), ("left2",40,160,220))]
        self.assertEqual(["left1","right1","divider","left2","right2"],
                         [b["name"] for b in ml._order_pdf_blocks(blocks, 600)])

    def test_pypdf_wraps_page_numbers_margins_and_table_rows(self):
        pages = ["Journal header\n1. Introduction 10\nOne measurement was repro- 11\n"
                 "ducible across trials. 12\n2. Results 13\nThis signal 14\n1",
                 "Journal header\npersisted across trials. 15\nA separate 16\nmeasurement agreed. 17\n"
                 "3. Discussion 18\nWe interpret it. 19\n2"]
        path = self.write_doc("paper.pdf", "fixture")
        fake = Mock()
        fake.PdfReader.return_value.pages = [Mock(extract_text=Mock(return_value=p)) for p in pages]
        with patch.dict(sys.modules, {"pymupdf": None, "pypdf": fake}):
            text, err, backend = ml._read_carrier(path)
            self.assertIsNone(err)
            self.assertEqual("pypdf", backend)
            self.assertIn("reproducible across trials.", text)
            self.assertNotIn("Journal header", text)
            self.assertNotIn(" 17", text)
            report = ml.build_style_profile_report([str(path)], section_query="Results")
        self.assertEqual(["2. Results"], report["sources"][0]["matched_headings"])
        self.assertEqual((2, 9), (report["profile"]["sentences"], report["profile"]["en_words"]))
        self.assertIsNone(report["profile"]["mean_sents_per_para"])
        self.assertIn("pypdf", ml.format_style_profile_markdown(report))
        blocks = ["Table 2. Distribution.", "Group Mean SD", "A 1 2 3", "B 2 3 4", "Both groups changed."]
        self.assertEqual([blocks[0], blocks[-1]], ml._without_pdf_table_rows(blocks))

    def test_source_accounting_blocked_deltas_and_dependency_diagnostics(self):
        good = self.write_doc("good.txt", "Discussion\nThe signal persisted.")
        missed = self.write_doc("other.md", "## Results\nAn unrelated result.")
        missing = self.root / "absent.txt"
        pdf = self.write_doc("needs_reader.pdf", "")
        with patch.dict(sys.modules, {"pymupdf": None, "pypdf": None}):
            baseline = ml.build_ref_baseline([str(p) for p in (good, missed, missing, pdf)], "Discussion")
            self.assertEqual((4, 1), (baseline["requested_count"], baseline["success_count"]))
            self.assertEqual(["Discussion"], baseline["sources"][0]["matched_headings"])
            reasons = {Path(s["path"]).name: s["reason"] for s in baseline["skipped_sources"]}
            self.assertIn("no section", reasons[missed.name])
            self.assertIn("not found", reasons[missing.name])
            self.assertIn("install 'pymupdf' or 'pypdf'", reasons[pdf.name])
            for ref, target in ((good, missed), (missed, good), (pdf, good)):
                with self.subTest(ref=ref, target=target):
                    out = io.StringIO()
                    with contextlib.redirect_stdout(out):
                        rc = ml.main(["profile", str(ref), "--section", "Discussion", "--target", str(target), "--json"])
                    self.assertEqual(1, rc)
                    report = json.loads(out.getvalue())
                    self.assertEqual([], report["contrastive_deltas"])
                    self.assertTrue(report["comparison_blocked"])
                    self.assertIn("Comparison blocked", ml.format_style_profile_markdown(report))
                    if target == missed:
                        self.assertIsNone(report["target"]["profile"])
                    else:
                        self.assertIsNone(report["profile"])

    def test_paragraph_uncertainty_and_function_paired_template(self):
        good = self.write_doc("paragraphs.md", "Two trials agreed.\n\nA third differed.")
        for text in ("A trial finished. " * 20, "\n\n".join(["small fragment"] * 12)):
            poor = self.write_doc("uncertain.txt", text)
            for ref, target in ((poor, good), (good, poor)):
                report = ml.build_style_profile_report([str(ref)], target_path=target)
                metrics = {row["metric"] for row in report["contrastive_deltas"]}
                self.assertNotIn("Sentences per paragraph", metrics)
                self.assertIn("Sentence length mean", metrics)
                md = ml.format_style_profile_markdown(report)
                self.assertIn("unavailable", md.lower())
                self.assertIn("Function-paired comparison", md)
                self.assertIn("Keep both sides", md)
                self.assertIn("AI-assisted", md)
                self.assertIn("confirmation of future use", md)

    def test_semicolon_masking_and_native_pdf_profile(self):
        md_doc = self.write_doc(
            "masked_semi.md",
            """# Study

**Keywords:** Imaging; Sampling; Resolution; Variability

## 1. Results
Porosity drops across Zone C (Fig. 2a; Table 1). Multi-author works agree (Youlton and Kinnaird, 2013; Zhang et al., 2023a, b).

## FIGURE CAPTIONS
**Fig. 1.** Overview of (a) pores; (b) particles; and (c) voids.
""",
        )
        masked, is_cjk = ml._mask_for_style(md_doc.read_text(encoding="utf-8"))
        prof = ml.compute_prose_profile(masked, cjk_doc=is_cjk)
        self.assertEqual(0, prof["counts"]["semicolons"])

        try:
            import pymupdf  # type: ignore[import-not-found]
        except ImportError:
            self.skipTest("pymupdf not installed")

        pdf_path = self.root / "ref_sample.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=595, height=842)
        # Running header & footer page number (should be stripped)
        page.insert_text((50, 30), "M. Author / Example Journal 12 (2022) 100", fontsize=8)
        page.insert_text((290, 815), "12", fontsize=8)
        # Two-column text with section headings, hyphenation, and paragraph gap
        page.insert_textbox(
            pymupdf.Rect(50, 70, 280, 760),
            "1. Introduction\n\n"
            "Solute release depends on pore access.\n"
            "Previous models overlooked mineral-\n"
            "ization barriers.\n\n"
            "2. Discussion\n\n"
            "Surface coatings may limit acid flow.\n"
            "Early grains preserve cores.",
            fontsize=10,
        )
        page.insert_textbox(
            pymupdf.Rect(310, 70, 540, 760),
            "2.1 Surface controls\n\n"
            "The coating dissolves rapidly in dilute acid.\n"
            "This reaction likely alters local pores.\n\n"
            "References\n\n"
            "Smith, A., 2020. Pore networks. Journal 1, 1-10.",
            fontsize=10,
        )
        doc.save(str(pdf_path))
        doc.close()

        # Default iter_paths skips PDFs in dirs, while include_pdf=True includes them
        self.assertNotIn(pdf_path, ml.iter_paths([str(self.root)]))
        self.assertIn(pdf_path, ml.iter_paths([str(self.root)], include_pdf=True))

        report = ml.build_style_profile_report([str(self.root)], section_query="Discussion")
        self.assertIsNotNone(report)
        self.assertEqual(["2. Discussion"], report["sources"][0]["matched_headings"])
        self.assertGreaterEqual(report["profile"]["paragraphs"], 2)
        self.assertEqual(4, report["profile"]["sentences"])


        # Table footnote lines should not trigger parenthetical-cluster
        table_fn_doc = self.write_doc(
            "table_fn.md",
            """## 3. Results
Porosity drops across Zone C.

| Col A | Col B |
|---|---|
| 1 | 2 |

^{a} Undifferentiated phases (see methods; measured at 15 um); Dash (–) indicates below detection (below 0.01 wt%; n = 3); Extra note (see Table S1).
""",
        )
        fn_findings, _ = ml.scan_file(table_fn_doc, [], style_audit=True)
        self.assertFalse(any(f.kind == "parenthetical-cluster" for f in fn_findings))

        # README.md inside a reference directory should be skipped when scanning ref dirs
        self.write_doc("README.md", "## Discussion\nCatalog note that should not pollute benchmarks.\n")
        self.assertNotIn(self.root / "README.md", ml.iter_paths([str(self.root)], include_pdf=True))

        # Single-block page PDF (len(blocks) == 1) + soft hyphen + skipped_sources test
        pdf_single = self.root / "single_block_nodisc.pdf"
        doc2 = pymupdf.open()
        p2 = doc2.new_page(width=595, height=842)
        p2.insert_textbox(
            pymupdf.Rect(50, 70, 540, 760),
            "1. Introduction\n\n"
            "Only one block on this page with rela\xad\ntively clean \x01 text.",
            fontsize=10,
        )
        doc2.save(str(pdf_single))
        doc2.close()

        extracted_single, err_single = ml.read_text(pdf_single)
        self.assertIsNone(err_single)
        self.assertIn("relatively", extracted_single)
        self.assertNotIn("\x01", extracted_single)

        report_with_skip = ml.build_style_profile_report([str(pdf_path), str(pdf_single)], section_query="Discussion")
        self.assertIsNotNone(report_with_skip)
        self.assertEqual(1, len(report_with_skip["skipped_sources"]))
        md_rendered = ml.format_style_profile_markdown(report_with_skip)
        self.assertIn("Skipped", md_rendered)
        self.assertIn("single_block_nodisc.pdf", md_rendered)

    def test_format_snapshot_guide_and_write_config(self):
        ref_paper = self.write_doc(
            "venue_ref.md",
            """# Sample Venue Paper

## Abstract
Porosity and mineral connectivity govern fluid transport across sandstone units.

## 1. Introduction
Earlier characterization focused on bulk averages (Smith and Lee, 2020; Zhang et al., 2022).

## 2. Materials and methods
Samples were imaged at 15 um using standardized characterization protocols in Fig. 1a and Eq. (1).

## 3. Results and discussion
Permeability decreases sharply in Zone C (Fig. 2b; Table 1).

| Phase | Share |
|---|---:|
| Quartz | 65.2 |

^{a} Determined by automated mineralogy; dash (–) indicates below detection.

## 4. Conclusions
Pore-wall locking controls acid access across the interval.

## CRediT authorship contribution statement
Alice Chen: Conceptualization.

## Declaration of competing interest
The authors declare no competing interests.

## Data availability
Data are available on request.

## References
- Smith, A., Lee, B., 2020. Pore flow. Journal 1, 1-10.
- Zhang, H., 2022. Mineralization. Journal 2, 11-20.

## FIGURE CAPTIONS
Fig. 1. Overview of (a) pore networks and (b) mineral phases. Qtz = quartz; Py = pyrite.
""",
        )
        guide_doc = self.write_doc(
            "guide.md",
            """# Guide for Authors
- Abstract must not exceed 250 words.
- Highlights: 3 to 5 bullet points, maximum 85 characters per bullet.
- This journal uses double-blind review and American English spelling.
- Author-year (Harvard) citations are required; avoid em-dashes in prose.
- Include CRediT, Declaration of competing interest, and Data availability.
""",
        )
        out_profile = self.root / "VENUE-PROFILE.md"
        out_cfg = self.root / ".manuscript_lint.json"
        out_base = self.root / ".manuscript_lint.baseline.json"
        rc = ml.main([
            "profile",
            str(ref_paper),
            "--section",
            "Results and discussion",
            "--guide",
            str(guide_doc),
            "--out",
            str(out_profile),
            "--write-config",
            str(out_cfg),
            "--write-baseline",
            str(out_base),
        ])
        self.assertEqual(0, rc)

        profile_md = out_profile.read_text(encoding="utf-8")
        self.assertIn("## 1. Venue Format & Submission Contract", profile_md)
        self.assertIn("Abstract limit: <= 250 words/chars", profile_md)
        self.assertIn("3 to 5 bullets, <= 85 chars/bullet", profile_md)
        self.assertIn("Fig. N", profile_md)
        self.assertIn("Observed caption samples:", profile_md)
        self.assertIn("Observed table-footnote samples:", profile_md)
        self.assertIn("CRediT", profile_md)

        cfg = json.loads(out_cfg.read_text(encoding="utf-8"))
        self.assertEqual(250, cfg["max_abstract_words"])
        self.assertTrue(cfg["no_em_dash"])
        self.assertNotIn("style_audit", cfg)
        self.assertNotIn("ref", cfg)
        self.assertNotIn("ref_section", cfg)
        self.assertEqual(".manuscript_lint.baseline.json", cfg["ref_baseline"])
        self.assertTrue(out_base.is_file())

    def test_qa_regressions_guide_multibullet_pdf_spaced_abstract_and_section_drift(self):
        # 1. Guide with bold sub-bullets, Either US/UK, double-anonymized, Generative AI, no em-dash ban
        guide_multi = self.write_doc(
            "guide_multi.md",
            """## Guide
- **Abstract:** Concise summary of purpose and results.
  - **Word limit:** Maximum **250 words** for research articles.
- **Highlights:** Mandatory short summary.
  - **3 to 5 bullet points** with maximum **85 characters** per bullet.
- **Language:** Either **US English** or **UK English** is acceptable, provided spelling is consistent.
- **Review:** Uses double-anonymized peer review and **Declaration of Generative AI**.
""",
        )
        g_rules = ml._parse_guide_constraints(guide_multi)
        self.assertEqual(250, g_rules["abstract_word_limit"])
        self.assertIn("3 to 5 bullets", g_rules["highlights"])
        self.assertIn("<= 85 chars/bullet", g_rules["highlights"])
        self.assertEqual("US or UK (consistent)", g_rules["spelling"])
        self.assertEqual("double-blind", g_rules["blinding"])
        self.assertIn("Generative AI declaration", g_rules["required_declarations"])

        # 2. Heading filter rejections + PDF degraded superscript note + spaced A B S T R A C T
        self.assertIsNone(ml._format_pdf_heading("10 K PARTICLES ~ 168 min", 12.0, True, 10.0))
        self.assertIsNone(ml._format_pdf_heading("method.", 10.0, False, 10.0))
        self.assertEqual("## Abstract", ml._format_pdf_heading("A B S T R A C T", 11.0, True, 10.0))
        self.assertIsNone(ml._PDF_SUPERSCRIPT_NOTE_RE.match("A typical sample was scanned for total porosity."))
        self.assertIsNotNone(ml._PDF_SUPERSCRIPT_NOTE_RE.match("b Reported in this study for total porosity."))

        paper_other = self.write_doc(
            "other_sec.md",
            """## Abstract
Sample abstract text with several words.

## 1. Introduction
Intro text.

## 3. Results
Result text with Eq. (1) and Figure 1.

b Reported in this study. Surface area is determined on mixed powder.

## CRediT authorship contribution statement
Bob Li: Data curation.
""",
        )
        report = ml.build_style_profile_report(
            [str(self.write_doc("has_disc.md", "## Abstract\nShort.\n\n## 4. Discussion\n" + " ".join(["This may suggest mild mixing."] * 220) + "\n")), str(paper_other)],
            section_query="Discussion",
            guide_path=guide_multi,
        )
        self.assertIsNotNone(report)
        self.assertEqual(1, len(report["skipped_sources"]))
        self.assertIn("1. Introduction", report["skipped_sources"][0]["all_headings"])
        # Skipped paper still enters Track B format snapshot!
        fmt_names = {p["name"] for p in report["format_snapshot"]["papers"]}
        self.assertIn("other_sec.md", fmt_names)
        self.assertEqual("superscript-letter", report["format_snapshot"]["conventions"]["table_note_style"])
        # No explicit em-dash ban in guide -> advisory count_dashes, not hard no_em_dash
        self.assertNotIn("no_em_dash", report["format_snapshot"]["suggested_config"])
        self.assertTrue(report["format_snapshot"]["suggested_config"].get("count_dashes"))

        # 3. --ref-section aligns target section in run_style_audit (and hedging no longer warns as drift)
        ref_disc = self.write_doc(
            "ref_disc.md",
            "## Discussion\n" + " ".join(["This pattern may indicate local mixing and likely reflects cooling."] * 8),
        )
        target_mixed = self.write_doc(
            "target_mixed.md",
            "## 1. Introduction\nHowever, prior work varied. However, samples differed. However, models lagged. "
            "This is crucial for mapping, crucial for scaling, and crucial for calibration.\n\n"
            "## 4. Discussion\n" + " ".join(["Porosity drops across every interval and confirms channel blocking."] * 25),
        )
        baseline = ml.build_ref_baseline([str(ref_disc)], section_query="Discussion")
        findings, _ = ml.scan_file(target_mixed, [], style_audit=True, ref_baseline=baseline)
        # Hedging rate must NOT emit ref-style-drift warnings (hedging reflects evidence strength)
        hedge_drift = [f for f in findings if f.kind == "ref-style-drift" and "hedging rate" in f.detail]
        self.assertEqual([], hedge_drift)
        # Connectors / Tier-2 words in Introduction must NOT leak into Discussion ref-excess
        ref_excess = [f for f in findings if f.kind == "ref-excess"]
        self.assertEqual([], ref_excess)

    def test_broad_publisher_ieee_nature_and_cjk_format_support(self):
        # 1. IEEE Roman-numeral & lettered subheadings without false positives
        self.assertEqual("## I. INTRODUCTION", ml._format_pdf_heading("I. INTRODUCTION", 12.0, True, 10.0))
        self.assertEqual("## IV. DISCUSSION", ml._format_pdf_heading("IV. DISCUSSION", 12.0, True, 10.0))
        self.assertEqual("### A. Sample Prep", ml._format_pdf_heading("A. Sample Prep", 11.0, True, 10.0))
        self.assertIsNone(ml._format_pdf_heading("I am investigating this sample.", 10.0, False, 10.0))
        self.assertIsNone(ml._format_pdf_heading("A. Smith (2021) reported porosity.", 10.0, False, 10.0))
        self.assertIsNone(ml._format_pdf_heading("A. Smith", 10.0, True, 10.0))

        ieee_txt = self.write_doc(
            "ieee_paper.txt",
            """Abstract
This study evaluates transient impedance.

I. INTRODUCTION
Previous studies reported sharp decay [1].

II. METHODS
A. Sample Prep
Cores were dried prior to testing [2].

IV. DISCUSSION
These trends may reflect pore connectivity and likely indicate capillary trapping [1,2]. This behavior could limit flow across tight layers.

V. REFERENCES
[1] Smith A. 2020.
[2] Doe B. 2021.
""",
        )
        ieee_report = ml.build_style_profile_report([str(ieee_txt)], section_query="Discussion")
        self.assertIsNotNone(ieee_report)
        self.assertEqual(["IV. DISCUSSION"], ieee_report["sources"][0]["matched_headings"])
        ieee_fmt = ieee_report["format_snapshot"]
        self.assertIn("IV. DISCUSSION", ieee_fmt["papers"][0]["top_headings"])
        self.assertEqual("numeric [N]", ieee_fmt["conventions"]["citation_style"])

        # 2. Chinese journal spaced headings, CJK abstract char count, captions, notes & Chinese guide
        self.assertEqual("## 引言", ml._format_pdf_heading("引\u3000言", 12.0, True, 10.0))
        self.assertEqual("## 1 引言", ml._format_pdf_heading("1 引 言", 10.0, False, 10.0))
        self.assertEqual("## 一、 实验材料与方法", ml._format_pdf_heading("一、 实验材料 与 方法", 10.0, False, 10.0))
        self.assertEqual("## 参考文献", ml._format_pdf_heading("参 考 文 献", 12.0, True, 10.0))
        self.assertIsNone(ml._format_pdf_heading("3 个样品测得如下数据", 10.0, False, 10.0))

        zh_guide = self.write_doc(
            "zh_guide.md",
            """# 投稿须知
- 摘要不超过 300 字，正文不超过 8000 字。
- 本刊实行双盲匿名审稿，参考文献采用顺序编码制（GB/T 7714）。
- 需附作者贡献、利益冲突、基金资助及伦理声明。
""",
        )
        zh_paper = self.write_doc(
            "zh_paper.md",
            """## 摘　要
本文测定了页岩样品孔隙度演化规律。

## 1 引　言
页岩储层非均质性显著 [1]。如图 1 所示，渗透率遵循式 (1) 变化 [2]。

图 1：不同温度下孔隙度变化曲线

表 1：样品基础物性参数汇总

注：TOC 为总有机碳含量，数据为三次平行测定均值。

## 3 结果与分析
孔隙度变化可能与黏土矿物脱水有关，这表明微裂缝发育控制渗透率演化。因此，后续实验仍需约束有效应力条件。

## 4 结论
温度升高显著促进微孔发育。

## 参 考 文 献
[1] 张三. 页岩孔隙演化[J]. 石油学报, 2023.
""",
        )
        zh_report = ml.build_style_profile_report([str(zh_paper)], section_query="结果与分析", guide_path=zh_guide)
        self.assertIsNotNone(zh_report)
        self.assertEqual(["3 结果与分析"], zh_report["sources"][0]["matched_headings"])
        zh_fmt = zh_report["format_snapshot"]
        self.assertEqual(16, zh_fmt["papers"][0]["abstract_words"])
        self.assertTrue(zh_fmt["papers"][0]["merged_results_discussion"])
        self.assertTrue(zh_fmt["papers"][0]["standalone_conclusion"])
        self.assertEqual("图 N", zh_fmt["conventions"]["figure_callout"])
        self.assertEqual("式 (N)", zh_fmt["conventions"]["equation_callout"])
        self.assertEqual("注：", zh_fmt["conventions"]["table_note_style"])
        self.assertEqual(300, zh_fmt["guide"]["abstract_word_limit"])
        self.assertEqual(8000, zh_fmt["guide"]["main_text_word_limit"])
        self.assertEqual("double-blind", zh_fmt["guide"]["blinding"])
        self.assertEqual("numeric", zh_fmt["guide"]["citation_style"])
        self.assertIn("Ethics statement", zh_fmt["guide"]["required_declarations"])

        # 3. Nature/ACS post-References Methods + '|' caption prefix + main_text_word_limit + TOC Graphic
        nature_guide = self.write_doc(
            "nature_acs_guide.md",
            """# Author Guide
- Main text: maximum 2,500 words (excluding Methods and References).
- Provide a TOC graphic, Ethics statement, and Data availability section.
""",
        )
        nature_paper = self.write_doc(
            "nature_post_ref.md",
            """## Introduction
Carbonate precipitation shapes fluid pathways [1].

## Results
Precipitation fronts advance radially (Fig. 1a).

Fig. 1 | Overview of radial precipitation front.

## Discussion
Diffusion-limited growth likely dominates late-stage sealing.

## References
[1] Roe C. Nature 2022.

## Methods
Core floods were conducted at 60 C.
""",
        )
        nat_report = ml.build_style_profile_report([str(nature_paper)], guide_path=nature_guide)
        self.assertIsNotNone(nat_report)
        nat_fmt = nat_report["format_snapshot"]
        self.assertEqual(2500, nat_fmt["guide"]["main_text_word_limit"])
        self.assertIn("TOC Graphic / Graphical Abstract", nat_fmt["guide"]["required_declarations"])
        self.assertIn("Ethics statement", nat_fmt["guide"]["required_declarations"])
        self.assertIn("Methods (post-ref)", nat_fmt["papers"][0]["top_headings"])
        self.assertEqual("Fig. N|", nat_fmt["conventions"]["caption_prefix"])

    def test_plan_a_section_merge_cached_baseline_cjk_abstract_and_artifact_guards(self):
        # 1. Non-destructive section-aware merge in VENUE-PROFILE.md preserves manual notes & other sections
        ref_a = self.write_doc(
            "ref_a.md",
            """## 1. Introduction
Sandstone aquifers control subsurface fluid migration across basins. Earlier studies reported bulk porosity.

## 4. Discussion
Pore connectivity decreases near cemented intervals. Microfractures sustain residual flow across tight layers.
""",
        )
        venue_file = self.root / "VENUE-PROFILE.md"
        base_file = self.root / ".manuscript_lint.baseline.json"
        cfg_file = self.root / ".manuscript_lint.json"

        rc1 = ml.main([
            "profile", str(ref_a), "--section", "Discussion",
            "--out", str(venue_file), "--write-baseline", str(base_file), "--write-config", str(cfg_file),
        ])
        self.assertEqual(0, rc1)

        # Simulate manual author edits in Section 2 (Evidence Threshold) and Discussion SECTION-NOTES
        txt = venue_file.read_text(encoding="utf-8")
        txt = txt.replace(
            "<!-- What orthogonal evidence or conditions license causal/mechanistic claims here -->",
            "Requires orthogonal mineralogical + isotopic evidence before causal verbs.",
        )
        txt = txt.replace(
            "<!-- How fast this section reaches the observation/question -->",
            "Opens directly with the key pore-connectivity contrast in sentence 1.",
        )
        venue_file.write_text(txt, encoding="utf-8")

        # Run profile for Introduction -> must add Introduction without deleting Discussion or manual notes
        rc2 = ml.main([
            "profile", str(ref_a), "--section", "Introduction",
            "--out", str(venue_file), "--write-baseline", str(base_file),
        ])
        self.assertEqual(0, rc2)
        merged = venue_file.read_text(encoding="utf-8")
        self.assertIn("<!-- SECTION-PROFILE:START Discussion -->", merged)
        self.assertIn("<!-- SECTION-PROFILE:START Introduction -->", merged)
        self.assertIn("Requires orthogonal mineralogical + isotopic evidence", merged)
        self.assertIn("Opens directly with the key pore-connectivity contrast", merged)

        # Re-running Discussion must preserve Discussion's manual SECTION-NOTES
        rc3 = ml.main(["profile", str(ref_a), "--section", "Discussion", "--out", str(venue_file)])
        self.assertEqual(0, rc3)
        remerged = venue_file.read_text(encoding="utf-8")
        self.assertIn("Opens directly with the key pore-connectivity contrast", remerged)
        self.assertIn("<!-- SECTION-PROFILE:START Introduction -->", remerged)

        # --force resets from scratch
        rc4 = ml.main(["profile", str(ref_a), "--section", "Discussion", "--out", str(venue_file), "--force"])
        self.assertEqual(0, rc4)
        forced = venue_file.read_text(encoding="utf-8")
        self.assertNotIn("<!-- SECTION-PROFILE:START Introduction -->", forced)

        # 2. Cached baseline JSON works after original reference file is removed
        ref_a.unlink()
        cached_disc = ml.build_ref_baseline([str(base_file)], section_query="Discussion")
        self.assertEqual(1, cached_disc["success_count"])
        cached_intro = ml.build_ref_baseline([str(base_file)], section_query="Introduction")
        self.assertEqual(1, cached_intro["success_count"])

        # Section mismatch: intro-only draft checked against Discussion baseline emits no ref-excess
        intro_only = self.write_doc(
            "intro_only.md",
            "## 1. Introduction\nHowever, grain size varies. However, porosity drops. However, permeability shifts.\n",
        )
        rc_cfg = ml.main([str(intro_only), "--config", str(cfg_file), "--ref-section", "Discussion"])
        self.assertEqual(0, rc_cfg)
        f_mismatch, _ = ml.scan_file(intro_only, [], style_audit=True, ref_baseline=cached_disc)
        self.assertEqual([], [f for f in f_mismatch if f.kind in {"ref-excess", "ref-style-drift"}])

        # Discussion with excess connectors DOES trigger section-scoped ref-excess via cached JSON
        disc_excess = self.write_doc(
            "disc_excess.md",
            "## 1. Introduction\nBackground context only.\n\n"
            "## 4. Discussion\nHowever, porosity fell. However, cement grew. However, pores closed. However, flow stopped.\n",
        )
        f_hit, _ = ml.scan_file(disc_excess, [], style_audit=True, ref_baseline=cached_disc)
        excess_hits = [f for f in f_hit if f.kind == "ref-excess"]
        self.assertTrue(excess_hits)
        self.assertIn("[section 'Discussion']", excess_hits[0].detail)

        # 3. Chinese abstract char limit actively fires abstract-length error
        zh_long_abs = self.write_doc(
            "zh_abs.md",
            "## 摘要\n" + ("页岩储层微孔隙演化特征与黏土矿物转化过程控制了深层流体运移路径。" * 6) + "\n\n## 1 引言\n正文内容。\n",
        )
        zh_findings, zh_metrics = ml.scan_file(zh_long_abs, [], max_abstract_words=100)
        abs_errs = [f for f in zh_findings if f.kind == "abstract-length"]
        self.assertEqual(1, len(abs_errs))
        self.assertIn("chars (limit: 100)", abs_errs[0].detail)
        self.assertGreater(zh_metrics["abstract_words"], 100)

        # 4. Skill artifacts skipped in manuscript dir scan AND rejected if passed to --ref
        self.write_doc("MANUSCRIPT-CONTEXT.md", "TODO: placeholder inside context artifact should be ignored in dir scan.\n")
        self.write_doc("AUTHOR-VOICE.md", "TODO: placeholder inside voice artifact should be ignored in dir scan.\n")
        dir_paths = [p.name for p in ml.iter_paths([str(self.root)])]
        self.assertNotIn("VENUE-PROFILE.md", dir_paths)
        self.assertNotIn("MANUSCRIPT-CONTEXT.md", dir_paths)
        self.assertNotIn("AUTHOR-VOICE.md", dir_paths)

        bad_ref = ml.build_ref_baseline([str(venue_file)], section_query="Discussion")
        self.assertEqual(0, bad_ref["success_count"])
        self.assertIn("skill profile/context artifact", bad_ref["skipped_sources"][0]["reason"])

        # 5. --write-config merges non-destructively into existing .manuscript_lint.json
        hand_cfg = self.root / "hand_lint.json"
        hand_cfg.write_text(
            json.dumps({
                "strict_parens": True,
                "no_em_dash": True,
                "no_tilde": True,
                "max_sentence_words": 70,
                "forbid": ["coffinite", "C%("],
                "ignore": ["pitchblende"],
            }, indent=2),
            encoding="utf-8",
        )
        ref_b = self.write_doc(
            "ref_b.md",
            "## 4. Discussion\n" + " ".join(["Pore connectivity limits acid migration across tight beds."] * 140) + "\n",
        )
        guide_b = self.write_doc("guide_b.md", "# Guide\n- Abstract must not exceed 250 words.\n")
        rc_merge = ml.main([
            "profile", str(ref_b), "--section", "Discussion",
            "--guide", str(guide_b), "--write-config", str(hand_cfg),
        ])
        self.assertEqual(0, rc_merge)
        merged_cfg = json.loads(hand_cfg.read_text(encoding="utf-8"))
        self.assertEqual(["coffinite", "C%("], merged_cfg["forbid"])
        self.assertEqual(["pitchblende"], merged_cfg["ignore"])
        self.assertTrue(merged_cfg["strict_parens"])
        self.assertTrue(merged_cfg["no_em_dash"])
        self.assertTrue(merged_cfg["no_tilde"])
        self.assertEqual(70, merged_cfg["max_sentence_words"])
        self.assertEqual(250, merged_cfg["max_abstract_words"])
        # Because no_em_dash is already True, count_dashes must NOT be redundantly added
        self.assertNotIn("count_dashes", merged_cfg)

    def test_e2e_audit_regressions_iteration_1(self):
        # 1. Chinese Body Scale uses CJK chars, inline 摘要:, dominant 图 N, space-delimited caption, & ## 表格 masking
        zh_paper = self.write_doc(
            "zh_real.md",
            """# 砂岩型铀矿表征

摘要：本文采用 TIMA 与 Micro-CT 分析了砂岩孔隙演化与铀矿化控制因素。

## 0 引言
如图 1 与图 2 所示，微孔隙与黏土矿物控制了流体运移（Fig. 1 英文对照）[1,2]。

图1 不同微区孔隙分布特征

## 1 材料与方法
试验采用场发射扫描电镜观察微孔结构。在三个样品中，场发射扫描电镜显示微裂缝连通。

## 2 结果与讨论
场发射扫描电镜结果证实致密沥青铀矿包裹孔隙，沥青铀矿与黄铁矿共生，沥青铀矿富集于上部微区。

## 参考文献
[1] 张三. 页岩孔隙演化[J]. 石油学报, 2023.
[2] 李四. 铀矿表征[J]. 矿床地质, 2024.

## 表格
**表 1.** 不同微区沥青铀矿与黏土矿物定量汇总（沥青铀矿、沥青铀矿、沥青铀矿）。
""",
        )
        zh_rep = ml.build_style_profile_report([str(zh_paper)], section_query="Methods")
        self.assertIsNotNone(zh_rep)
        self.assertEqual(["1 材料与方法"], zh_rep["sources"][0]["matched_headings"])
        fmt = zh_rep["format_snapshot"]
        p0 = fmt["papers"][0]
        self.assertGreater(p0["body_words"], 50)
        self.assertGreater(p0["abstract_words"], 15)
        self.assertEqual("图 N", fmt["conventions"]["figure_callout"])
        self.assertEqual("图 N", fmt["conventions"]["caption_prefix"])

        # ## 表格 back-matter and ignored Chinese terms do not leak broken sub-grams
        zh_f, _ = ml.scan_file(zh_paper, [], style_audit=True, ignore_terms=["沥青铀矿"])
        zh_rec = [f.detail for f in zh_f if f.kind == "phrase-recurrence"]
        self.assertFalse(any("沥青铀" in d or "青铀矿" in d for d in zh_rec), zh_rec)
        self.assertFalse(any("表 1" in d for d in zh_rec), zh_rec)

        # 2. Numeric citations [1,9] in Markdown caught by check_citations_and_refs
        bad_num_cite = self.write_doc(
            "bad_num.md",
            "## 1 引言\n已有研究报道了该现象[1,9]。\n\n## 参考文献\n[1] 张三. 2023.\n[2] 李四. 2024.\n",
        )
        num_f, num_m = ml.scan_file(bad_num_cite, [])
        self.assertEqual(2, num_m["references_count"])
        self.assertTrue(any(f.kind == "citation-missing-ref" and "[9]" in f.detail for f in num_f))
        self.assertTrue(any(f.kind == "ref-uncited" and "[2]" in f.detail for f in num_f))

        # 3. PDF spurious headings rejected + Methods synonym matching + Color online caption masked
        self.assertIsNone(ml._format_pdf_heading("V. Cnudde: 0000-0002-3269-5914", 11.0, True, 10.0))
        self.assertIsNone(ml._format_pdf_heading("10.51. The reaction order, n, was", 10.0, False, 10.0))
        self.assertEqual("## 0 引言", ml._format_pdf_heading("0 引言", 10.0, False, 10.0))
        meth_doc = self.write_doc(
            "meth_syn.md",
            "## 2. Methodology\nSamples were imaged using standard protocols.\n\n"
            "## 4. Discussion\nFig. 16 (Color online) a Zone A; b Zone B; c Zone C; d Zone D.\n\n"
            "Pore connectivity declines sharply across the upper cemented bed.\n",
        )
        m_sec, m_heads = ml._extract_section_text(meth_doc.read_text(encoding="utf-8"), "Methods")
        self.assertEqual(["2. Methodology"], m_heads)
        self.assertIn("standard protocols", m_sec)
        disc_masked, _ = ml._mask_for_style(
            ml._extract_section_text(meth_doc.read_text(encoding="utf-8"), "Discussion")[0]
        )
        self.assertEqual(0, ml.compute_prose_profile(disc_masked)["counts"]["semicolons"])

        # 4. DOCX Normal-style 1. Introduction skips Abstract/Keywords in check_acronyms + spaced 摘　要
        normal_docx_md = self.write_doc(
            "normal_headings.md",
            "## Abstract\nBSE and EDS reveal TIMA mineral textures.\n\n"
            "Keywords: TIMA; ISR\n\n"
            "1. Introduction\nAutomated mineralogy (TIMA) and backscattered electron (BSE) imaging quantify ores.\n",
        )
        acr_f, _ = ml.scan_file(normal_docx_md, [])
        self.assertEqual([], [f for f in acr_f if f.kind.startswith("acronym-")])
        self.assertEqual("## 摘要", ml._format_docx_paragraph("摘　要：", "Normal"))

        # 5. Colon headings ## 摘要： / ## Abstract: and bilingual abstract_unit
        biling = self.write_doc(
            "biling.md",
            "## 摘要：\n" + ("页岩孔隙演化规律研究。" * 4) + "\n\n## 1. Introduction\nSandstone porosity controls flow.\n",
        )
        b_f, b_m = ml.scan_file(biling, [], max_abstract_words=20)
        self.assertEqual("c", b_m["abstract_unit"])
        self.assertTrue(any(f.kind == "abstract-length" and "chars" in f.detail for f in b_f))
        colon_en = self.write_doc("colon_en.md", "## Abstract:\nOne two three four five six.\n")
        _, ce_m = ml.scan_file(colon_en, [], max_abstract_words=5)
        self.assertEqual(6, ce_m["abstract_words"])

        # 6. Incremental merge preserves --venue/--article-type/--guide, refuses failed overwrite, migrates legacy
        ref_v = self.write_doc(
            "ref_v.md",
            "## 1. Introduction\nBackground prose for testing venue retention.\n\n"
            "## 4. Discussion\nPore locking controls flow across the interval.\n",
        )
        guide_v = self.write_doc("guide_v.md", "# Guide\n- Abstract must not exceed 250 words.\n")
        vp = self.root / "VENUE-MERGE.md"
        ml.main([
            "profile", str(ref_v), "--section", "Discussion",
            "--venue", "Minerals Engineering", "--article-type", "Research Article",
            "--guide", str(guide_v), "--out", str(vp),
        ])
        ml.main(["profile", str(ref_v), "--section", "Introduction", "--out", str(vp)])
        vp_txt = vp.read_text(encoding="utf-8")
        self.assertIn("- Target venue: Minerals Engineering", vp_txt)
        self.assertIn("- Article type: Research Article", vp_txt)
        self.assertIn("Abstract limit: <= 250", vp_txt)
        self.assertNotIn("(`and`)", vp_txt)

        # Failed run (missing section) must NOT wipe existing Discussion section
        no_disc = self.write_doc("no_disc.md", "## 1. Introduction\nOnly intro here.\n")
        rc_fail = ml.main(["profile", str(no_disc), "--section", "Discussion", "--out", str(vp)])
        self.assertEqual(1, rc_fail)
        self.assertIn("Pore locking" if False else "Per-Paper Dispersion", vp.read_text(encoding="utf-8"))

        # Legacy STYLE-PROFILE migration injects VENUE-FORMAT block instead of dropping it
        legacy_sp = self.write_doc("LEGACY-STYLE.md", "# Controlled Style Profile\n\n## 1. Benchmark Sources\n- old note\n")
        ml.main(["profile", str(ref_v), "--section", "Discussion", "--out", str(legacy_sp)])
        self.assertIn("<!-- VENUE-FORMAT:START -->", legacy_sp.read_text(encoding="utf-8"))

        # 7. Corrupted config / baseline raises ValueError; ref_baseline drops legacy ref/ref_section
        bad_json = self.write_doc("bad_cfg.json", "{invalid json")
        with self.assertRaises(ValueError):
            ml.write_lint_config(bad_json, {"max_abstract_words": 250})
        with self.assertRaises(ValueError):
            ml.write_baseline_cache(bad_json, {"section_query": "Discussion", "counts": {}})
        legacy_cfg = self.write_doc(
            "legacy_cfg.json",
            json.dumps({"ref": ["old.pdf"], "ref_section": "Discussion", "forbid": ["coffinite"], "style_audit": False}),
        )
        updated_cfg = ml.write_lint_config(legacy_cfg, {"ref_baseline": ".base.json", "style_audit": True})
        self.assertNotIn("ref", updated_cfg)
        self.assertNotIn("ref_section", updated_cfg)
        self.assertEqual(["coffinite"], updated_cfg["forbid"])
        self.assertFalse(updated_cfg["style_audit"])

        # 8. EN ignore covers compound/plural phrases; single-arrow A->B not symbol-chain; compare ignores DOI/2D/sample ID
        en_ign = self.write_doc(
            "en_ign.md",
            "Pore-wall pitchblende contact dominates Zone C across micro-domains.\n\n"
            "Pore-wall pitchblende contact persists across micro-domains in C_{A→B}.\n\n"
            "Pore-wall pitchblende contact controls flow across micro-domains.\n",
        )
        ign_f, _ = ml.scan_file(en_ign, [], style_audit=True, ignore_terms=["pitchblende", "micro-domain"])
        self.assertEqual([], [f for f in ign_f if f.kind in {"phrase-recurrence", "symbol-chain"}])

        cmp_before = "## 1. Results\nSample ZK08-746.86 shows 14.08 vol% heavy phases.\n\n## References\n- Smith, A., 2020. doi:10.1016/j.mineng.2020.106500\n"
        cmp_after = "# 2D-3D Study\n## 1. Results\nSample ZK08-746.86 (core ZK08-746.86) shows 14.08 vol% heavy phases.\n\n## References\n- Smith, A., 2020. https://doi.org/10.1016/j.mineng.2020.999999\n"
        self.assertTrue(ml.run_compare(cmp_before, cmp_after)["hard_gate_passed"])

        # 9. Non-baseline .json rejected by --ref; missing target exits 1; isolated ### 4.4 subsection not section_mismatch
        non_base_json = self.write_doc("other.json", '{"max_abstract_words": 250}')
        bad_json_ref = ml.build_ref_baseline([str(non_base_json)])
        self.assertEqual(0, bad_json_ref["success_count"])
        self.assertIn("non-baseline JSON", bad_json_ref["skipped_sources"][0]["reason"])
        self.assertEqual(1, ml.main([str(self.root / "definitely_missing_file.md")]))

        subsec = self.write_doc(
            "subsec.md",
            "### 4.4. Prototype calibration\nHowever, porosity fell. However, cement grew. However, pores closed. However, flow stopped.\n",
        )
        ref_base = ml.build_ref_baseline([str(ref_v)], section_query="Discussion")
        sub_f, sub_m = ml.scan_file(subsec, [], style_audit=True, ref_baseline=ref_base)
        self.assertIsNone(sub_m["ref_skip_reason"])
        self.assertTrue(any(f.kind == "ref-excess" for f in sub_f))

        # 10. Failed profile does not write dangling ref_baseline; hyphenated EN & partial-overlap ZH ignore; UTF-8 BOM config; CRLF blank-line line number
        dangle_cfg = self.root / "dangle.json"
        dangle_base = self.root / "dangle.baseline.json"
        self.assertEqual(1, ml.main([
            "profile", str(no_disc), "--section", "Discussion",
            "--write-config", str(dangle_cfg), "--write-baseline", str(dangle_base),
        ]))
        self.assertFalse(dangle_base.exists())
        self.assertNotIn("ref_baseline", json.loads(dangle_cfg.read_text(encoding="utf-8")))

        hy_zh = self.write_doc(
            "hy_zh.md",
            "The upper pitchblende-enriched interval shows tight pores. 黄铁矿与沥青铀矿接触占比高。\n\n"
            "The upper pitchblende-enriched interval limits flow. 黄铁矿与沥青铀矿接触占比显著。\n\n"
            "The upper pitchblende-enriched interval seals fractures. 黄铁矿与沥青铀矿接触占比持续升高。\n",
        )
        hy_f, _ = ml.scan_file(hy_zh, [], style_audit=True, ignore_terms=["pitchblende", "沥青铀矿"])
        hy_rec = [f.detail for f in hy_f if f.kind == "phrase-recurrence"]
        self.assertFalse(any("pitchblende" in d for d in hy_rec), hy_rec)
        self.assertFalse(any("沥青铀" in d or "青铀矿" in d for d in hy_rec), hy_rec)

        bom_cfg = self.root / "bom.json"
        bom_cfg.write_text('{"max_abstract_words": 200}', encoding="utf-8-sig")
        self.assertEqual(200, ml.load_config(str(bom_cfg))["max_abstract_words"])

        _, abs_ln = ml.extract_abstract("## 摘要：\r\n\r\n测试正文内容。\r\n")
        self.assertEqual(3, abs_ln)

    def test_compare_citation_formats_numeric_zh_ampersand_suffix_and_body_scope(self):
        # 1. Numeric citations: comma drop, range shrink, range split missing middle, superscript drop, range equivalence
        r_num = ml.run_compare("渗流规律[1-4]与孔隙结构^[5,7]^。", "渗流规律[1, 2, 4]与孔隙结构^[5]^。")
        self.assertFalse(r_num["hard_gate_passed"])
        self.assertEqual({"[3]": 1, "[7]": 1}, r_num["hard_checks"]["citations"]["missing"])
        self.assertEqual({}, r_num["hard_checks"]["numbers"]["missing"])

        r_num_eq = ml.run_compare("Models capture dissolution [1, 2, 3].", "Models capture dissolution [1–3].")
        self.assertTrue(r_num_eq["hard_gate_passed"])

        # 2. Chinese author-year: parenthetical, mixed ZH/EN parenthetical, narrative single/multi, letter suffix, sep equivalence
        r_zh = ml.run_compare(
            "黏土包裹制约浸出（张三等，2023a, b；Smith & Lee, 2020），李四和王五（2021）及黄涛（2017）亦有报道。",
            "黏土包裹制约浸出（张三等，2023a；Smith & Lee, 2020），已有研究及黄涛（2017）亦有报道。",
        )
        self.assertFalse(r_zh["hard_gate_passed"])
        self.assertEqual({"张三等, 2023b": 1, "李四和王五, 2021": 1}, r_zh["hard_checks"]["citations"]["missing"])
        self.assertEqual({}, r_zh["hard_checks"]["numbers"]["missing"])

        r_zh_eq = ml.run_compare("微裂缝控制渗流（李四、王五，2021）。", "李四和王五（2021）发现微裂缝控制渗流。")
        self.assertTrue(r_zh_eq["hard_gate_passed"])

        # 3. English '&' normalization (APA parenthetical <-> narrative) and '2023a, b, 2024' suffix expansion
        r_en = ml.run_compare(
            "Gradients align with Hou et al. (2023a, b, 2024) and (Radwany & Barton, 2022).",
            "Gradients align with Hou et al. (2023a, 2024).",
        )
        self.assertFalse(r_en["hard_gate_passed"])
        self.assertEqual(
            {"Hou et al., 2023b": 1, "Radwany and Barton, 2022": 1},
            r_en["hard_checks"]["citations"]["missing"],
        )
        self.assertEqual({}, r_en["hard_checks"]["numbers"]["missing"])

        r_en_eq = ml.run_compare(
            "Locking restricts recovery (Radwany & Barton, 2022; Hou et al., 2023a, b).",
            "Radwany and Barton (2022) and Hou et al. (2023a, 2023b) showed locking restricts recovery.",
        )
        self.assertTrue(r_en_eq["hard_gate_passed"])

        # 4. Negative controls: non-citation ZH nouns, [2020] year, markdown links, math/code brackets, ref-section-only edits
        r_neg_zh = ml.run_compare("本区（2022）采用该方案（2024）。", "本区在 2022 年采用 2024 年方案。")
        self.assertEqual({}, r_neg_zh["hard_checks"]["citations"]["missing"])
        self.assertEqual({}, r_neg_zh["hard_checks"]["citations"]["added"])

        r_math = ml.run_compare("Compute $A[1]$ with `arr[2]` and [2020] log.", "Compute $A[3]$ with `arr[2]` and [2020] log.")
        self.assertEqual({}, r_math["hard_checks"]["citations"]["missing"])
        self.assertEqual({}, r_math["hard_checks"]["citations"]["added"])
        self.assertEqual({"1": 1}, r_math["hard_checks"]["numbers"]["missing"])

        r_link = ml.run_compare("Dataset [1](https://example.org/a).", "Dataset [2](https://example.org/b).")
        self.assertEqual({}, r_link["hard_checks"]["citations"]["missing"])
        self.assertEqual({}, r_link["hard_checks"]["citations"]["added"])

        r_ref_only = ml.run_compare(
            "## 1. Intro\nFlow drops (Smith & Lee, 2020).\n\n## References\n- Smith, A., 2020. Old.\n",
            "## 1. Intro\nFlow declines (Smith and Lee, 2020).\n\n## References\n- Smith, A., Lee, B., 2020. New. doi:10.1016/j.x.2020.1\n",
        )
        self.assertTrue(r_ref_only["hard_gate_passed"])

    def _write_minimal_xlsx(self, name: str, sheets: list[tuple[str, list[list[str]]]]) -> Path:
        p = self.root / name
        s_ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        r_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
        sheet_xmls = []
        rel_xmls = []
        with zipfile.ZipFile(p, "w") as zf:
            for idx, (sname, rows) in enumerate(sheets, start=1):
                sheet_xmls.append(f'<sheet name="{sname}" sheetId="{idx}" r:id="rId{idx}"/>')
                rel_xmls.append(
                    f'<Relationship Id="rId{idx}" '
                    f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                    f'Target="worksheets/sheet{idx}.xml"/>'
                )
                row_parts = []
                for r_idx, row in enumerate(rows, start=1):
                    c_parts = [
                        f'<c t="inlineStr"><is><t>{cell}</t></is></c>' for cell in row
                    ]
                    row_parts.append(f'<row r="{r_idx}">{"".join(c_parts)}</row>')
                zf.writestr(
                    f"xl/worksheets/sheet{idx}.xml",
                    f'<?xml version="1.0" encoding="UTF-8"?>'
                    f'<worksheet xmlns="{s_ns}"><sheetData>{"".join(row_parts)}</sheetData></worksheet>',
                )
            zf.writestr(
                "xl/workbook.xml",
                f'<?xml version="1.0" encoding="UTF-8"?>'
                f'<workbook xmlns="{s_ns}" xmlns:r="{r_ns}"><sheets>{"".join(sheet_xmls)}</sheets></workbook>',
            )
            zf.writestr(
                "xl/_rels/workbook.xml.rels",
                f'<?xml version="1.0" encoding="UTF-8"?>'
                f'<Relationships xmlns="{rel_ns}">{"".join(rel_xmls)}</Relationships>',
            )
        return p

    def test_supplementary_order_prefix_mix_and_inline_defs(self):
        # 1. Clean order + sentence-initial Figure S2 vs parenthetical Fig. S1 should not warn
        clean = (
            "## 1. Results\n"
            "Calibration curves agree (Figs. S1a and S2b; Table S1). "
            "Figure S3 confirms linearity, and Appendix A derives the filter. "
            "Appendix materials are archived online.\n\n"
            "## Supplementary data\n"
            "Supplementary data to this article can be found online at https://example.org/si.\n"
        )
        findings = self._scan(clean)
        kinds = {f.kind for f in findings}
        self.assertNotIn("display-order", kinds)
        self.assertNotIn("display-style-mix", kinds)
        self.assertNotIn("supp-missing", kinds)

        # 2. Out-of-order Table S3 before S2, Appendix C before B, and mixed Fig. S1 vs Supplementary Figure 2
        broken = (
            "## 1. Results\n"
            "Raw measurements appear in Table S1 and Table S3 before Table S2. "
            "See Fig. S1 and Supplementary Figure 2 for controls. "
            "Derivations appear in Appendix A and Appendix C.\n"
        )
        b_findings = self._scan(broken)
        order_msgs = [f.detail for f in b_findings if f.kind == "display-order"]
        self.assertTrue(any("Supplementary Table S3 cited before Supplementary Table S2" in m for m in order_msgs))
        self.assertTrue(any("Appendix C cited before Appendix B" in m for m in order_msgs))
        mix_msgs = [f.detail for f in b_findings if f.kind == "display-style-mix"]
        self.assertTrue(any("Supplementary Fig." in m for m in mix_msgs))

        # 3. Single-file manuscript with inline supplementary definitions catches missing & orphan
        inline_doc = (
            "## 1. Results\n"
            "Dataset summaries appear in Table S1 and Table S2.\n\n"
            "## References\n"
            "- Doe, J., 2020. Sample.\n\n"
            "## Supplementary Material\n"
            "**Table S1.** Primary dataset.\n\n"
            "**Table S3.** Uncited extra dataset.\n"
        )
        i_findings = self._scan(inline_doc)
        self.assertTrue(any(f.kind == "supp-missing" and "Table S2" in f.detail for f in i_findings))
        self.assertTrue(any(f.kind == "supp-orphan" and "Table S3" in f.detail for f in i_findings))

        # 4. Chinese supplementary order and prefix-mix checks (附表1/附表3/附表S2, 附录A/附录C)
        zh_doc = (
            "## 1. 结果\n"
            "全岩主量数据见附表1和附表3，微量元素补充见附表S2，推导见附录A与附录C。\n"
        )
        zh_findings = self._scan(zh_doc)
        self.assertTrue(any(f.kind == "display-order" and "Supplementary Table S3" in f.detail for f in zh_findings))
        self.assertTrue(any(f.kind == "display-order" and "Appendix C" in f.detail for f in zh_findings))
        self.assertTrue(any(f.kind == "display-style-mix" and "附表" in f.detail for f in zh_findings))

        # 5. Chinese compound supplementary refs (附表 S1 与 S2 / 附图 S1 和 S2 / 附表 S1 至 S3)
        # should expand without false display-order errors, while guarding bare-digit quantities (和 3 个样品)
        zh_compound = (
            "## 1. 结果\n"
            "主量与微量数据见附表 S1 与 S2，连通性统计见附表 S3，补充剖面见附图 S1 和 S2 以及附图 S3。\n"
            "进一步验证见附表 S4、S5 及 S6，汇总见附表 S7 至 S9。\n"
        )
        zh_c_findings = self._scan(zh_compound)
        self.assertFalse(any(f.kind == "display-order" for f in zh_c_findings))

        zh_guard = (
            "## 1. 结果\n"
            "全岩数据见附表 1 和 3 个样品的显微观察，结果与 2024 年报道一致，并对比了附表 1 和 3.5 mm 岩心，其余数据见附表 2。\n"
        )
        zh_g_findings = self._scan(zh_guard)
        self.assertFalse(any(f.kind == "display-order" for f in zh_g_findings))

    def test_cross_file_supplement_and_xlsx_hygiene(self):
        main_p = self.write_doc(
            "main.md",
            "## 1. Results\n"
            "Full element data are listed in Table S1 and Table S2, with spectra in Fig. S1. "
            "Missing validation is cited as Table S3.\n\n"
            "## References\n"
            "- Doe, J., 2020. Ref.\n",
        )
        si_md = self.write_doc(
            "Supplementary_Information.md",
            "# Supplementary Information\n\n"
            "## Fig. S1\n"
            "Representative Raman spectra corresponding to Fig. 2.\n\n"
            "## Fig. S3\n"
            "Uncited extra micrograph saved at D:\\lab\\raw\\img01.tif [TBD].\n",
        )
        si_xlsx = self._write_minimal_xlsx(
            "Raw_Data.xlsx",
            [
                ("README", [["Sheet", "Description"], ["Table_S1", "Major elements"]]),
                ("Table_S1", [["Sample", "Fe (wt%)"], ["HHG-1", "45.2"]]),
                ("Dataset_2", [["Table S2. Trace element concentrations (ppm)"], ["Sample", "As"]]),
            ],
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ml.main([str(main_p), "--supplement", str(si_md), "--supplement", str(si_xlsx), "--json"])
        self.assertEqual(rc, 1)
        payload = json.loads(buf.getvalue())
        findings = payload["findings"]
        self.assertEqual(payload["supplement_summary"]["cited_count"], 4)
        self.assertTrue(any(f["kind"] == "supp-missing" and "Table S3" in f["detail"] for f in findings))
        self.assertFalse(any(f["kind"] == "supp-missing" and ("Table S1" in f["detail"] or "Table S2" in f["detail"] or "Fig. S1" in f["detail"]) for f in findings))
        self.assertTrue(any(f["kind"] == "supp-orphan" and "Fig. S3" in f["detail"] for f in findings))
        self.assertTrue(any(f["kind"] == "local-path" and "Supplementary_Information.md" in f["path"] for f in findings))
        self.assertTrue(any(f["kind"] == "placeholder" and "Supplementary_Information.md" in f["path"] for f in findings))

        # Missing --supplement path fails cleanly with exit code 1
        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf):
            rc_missing = ml.main([str(main_p), "--supplement", str(self.root / "nope.docx")])
        self.assertEqual(rc_missing, 1)
        self.assertIn("supplement path not found", err_buf.getvalue())

    def test_profile_extracts_supplementary_conventions(self):
        ref_p = self.write_doc(
            "ref_paper.md",
            "## Abstract\nWe quantify sulfur cycling across three basins.\n\n"
            "## 1. Results\n"
            "Isotope profiles vary across strata (Extended Data Fig. 1; Table S1; Appendix A). "
            "Additional sensitivity checks appear in Extended Data Fig. 2 and Table S2. "
            "The variance remains bounded across all forty measured samples in the basin.\n",
        )
        guide_p = self.write_doc(
            "GUIDE.md",
            "## Extended Data\n"
            "Extended Data figures and tables are limited to up to 10 items.\n\n"
            "## Supplementary Information\n"
            "Compile text and supplementary figures into a single PDF. "
            "Large datasets may be submitted as Excel spreadsheets. "
            "Ensure all supplementary files are anonymized for double-blind review.\n",
        )
        vp = self.root / "VENUE-PROFILE.md"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ml.main([
                "profile", str(ref_p), "--section", "Results",
                "--guide", str(guide_p), "--venue", "Test Journal",
                "--out", str(vp),
            ])
        self.assertEqual(rc, 0)
        vp_text = vp.read_text(encoding="utf-8")
        self.assertIn("Extended Data (<= 10 items)", vp_text)
        self.assertIn("single PDF", vp_text)
        self.assertIn("Excel/CSV datasets", vp_text)
        self.assertIn("anonymized/double-blind", vp_text)
        self.assertIn("Supplementary / Appendix callouts:", vp_text)
        self.assertIn("Extended Data Fig. N (2)", vp_text)
        self.assertIn("Table SN (2)", vp_text)
        self.assertIn("Appendix A/N (1)", vp_text)

    def test_panel_definitions_across_carriers(self):
        from xml.sax.saxutils import escape

        def scan(ext, body, caption):
            text = body + "\n\n" + caption
            if ext == "docx":
                path = self.root / "sample.docx"
                paragraphs = "".join(
                    f"<w:p><w:r><w:t>{escape(s)}</w:t></w:r></w:p>" for s in text.splitlines()
                )
                with zipfile.ZipFile(path, "w") as doc:
                    doc.writestr("word/document.xml",
                                 '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                                 f"<w:body>{paragraphs}</w:body></w:document>")
            else:
                if ext == "tex":
                    text = "\\begin{document}\n" + text + "\n\\end{document}"
                path = self.write_doc("sample." + ext, text)
            return [f for f in ml.scan_file(path, [])[0] if f.kind.startswith("display-")]

        for ext in ("md", "docx", "tex"):
            for cap in (
                "图1： 样品结构。（a）外观；（b）内部；（c）边缘",
                "图1：样品结构。（a）外观；（b）内部；（c）边缘",
                "图1 样品结构。（a）外观；（b）内部；（c）边缘",
                "图1： 样品结构。\n（a）外观；（b）内部；（c）边缘",
                "a–外观；b–内部；c–边缘\n图1 样品结构\nFig. 1 Sample structures",
                "**图1** 样品结构\n**Fig. 1** Sample structures\n\nA—外观\nB—内部\nC—边缘",
            ):
                with self.subTest(ext=ext, caption=cap):
                    self.assertEqual([], scan(ext, "样品各部位见图1a–c。", cap))
                    missing = scan(ext, "样品外观见图1a，内部见图1b。", cap)
                    self.assertEqual(["display-panel-uncited"], [f.kind for f in missing])
                    self.assertIn(" c ", missing[0].detail)
                    wrong = scan(ext, "样品外观见图1a，内部见图1d。", cap)
                    self.assertTrue(any(f.kind == "display-panel" and "1d" in f.detail for f in wrong))

    def test_panel_context_and_caption_boundaries(self):
        good = (
            "图1显示样品的外观。图2A、B显示分布。\n"
            "![图1](a.png)\n\na–外观；b–内部；c–边缘\n**图1** 样品结构\n**Fig. 1** Structure\n"
            "![图2](b.png)\n\na–顶部；b–底部\n**图2** 样品分布\n**Fig. 2** Distribution\n"
        )
        self.assertFalse([f for f in self._scan(good) if f.kind.startswith("display-")])
        self.assertTrue(any(f.kind == "display-panel" and "2c" in f.detail
                            for f in self._scan(good.replace("2A、B", "2A、C"))))
        self.assertTrue(any(f.kind == "display-ref" and "never cited" in f.detail
                            for f in self._scan(good.replace("图1显示样品的外观。", ""))))
        prose = "Figure 1 shows the data. The inset is enlarged.\nFigure 2 is a map.\n"
        self.assertFalse([f for f in self._scan(prose) if f.kind.startswith("display-")])
        split = "See Fig. 1c.\n## FIGURE CAPTIONS\nFig. 1. Sample\n(a) Front\n(b) Back\n"
        self.assertTrue(any(f.kind == "display-panel" for f in self._scan(split)))

    def test_tex_figure_panel_references(self):
        template = (
            "\\begin{document}\nSee Fig.~\\ref{fig:x}c.\n"
            "\\begin{figure*}\n\\caption[Short]{Sample:\n(a) Front; (b) Back.}\\label{fig:x}\n"
            "\\end{figure*}\n\\end{document}"
        )
        for ref in (r"Fig.~\ref{fig:x}", "Fig. 1"):
            path = self.write_doc("panels.tex", template.replace(r"Fig.~\ref{fig:x}", ref))
            findings = ml.scan_file(path, [])[0]
            self.assertTrue(any(f.kind == "display-panel" and "1c" in f.detail for f in findings))

    def test_adjacent_bilingual_titles_and_uncertain_keys(self):
        adjacent = (
            "样品见图1、图2，边缘见图3-c。\n"
            "图2 样品分布\nFig. 2 Sites\n"
            "a—外观；b—内部\n图3 样品结构\nFig. 3 Structure\n"
        )
        unknown = self._scan(adjacent)
        self.assertTrue(any(f.kind == "display-panel-unverified" for f in unknown))
        self.assertFalse(any(f.kind == "display-panel" for f in unknown))
        known = self._scan("a—外观；b—横截面\n图1 岩心\nFig. 1 Core\n" + adjacent)
        self.assertTrue(any(f.kind == "display-panel" and "3c" in f.detail for f in known))

    def test_pdf_panel_key_and_broken_callout(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest("PDF extraction requires pymupdf")
        path = self.root / "fig.pdf"
        with pymupdf.open() as doc:
            page = doc.new_page()
            for y, s in [(100, "样品外观与内部结构（图1a，图"), (150, "1b）。"),
                         (300, "a–外观；b–内部；c–边缘"), (315, "图1 样品结构")]:
                page.insert_text((80, y), s, fontname="china-s")
            doc.save(path)
        findings, _ = ml.scan_file(path, [])
        panels = [f.detail for f in findings if f.kind.startswith("display-panel")]
        self.assertEqual(["Figure 1 panel(s) c defined in caption but not cited in body"], panels)

    def test_uncited_subpanels_main_table_order_eq_mix_and_docx_meta(self):
        # 1. Uncited subpanels (e.g., Fig. 1a, 1b, 1b missing c, d) + 'Figure 1 is' not matching panel i
        doc_panels = (
            "## 1. Results\n"
            "Figure 1 is summarized in panels: see Fig. 1a, Fig. 1b, and Fig. 1b again. "
            "Table 2 is cited before Table 1, using Eq. (1) and Eq. 1.\n\n"
            "**Table 1.** First summary table.\n\n"
            "**Table 3.** Uncited table.\n\n"
            "## FIGURE CAPTIONS\n"
            "**Fig. 1.** Four-panel summary: (a) pores; (b) clays; (c) pyrite; (d) pitchblende.\n"
        )
        findings = self._scan(doc_panels)
        self.assertTrue(
            any(f.kind == "display-panel-uncited" and "c, d" in f.detail for f in findings)
        )
        self.assertFalse(any(f.kind == "display-panel" and "1i" in f.detail for f in findings))
        self.assertTrue(any(f.kind == "display-order" and "Table 2 cited before Table 1" in f.detail for f in findings))
        self.assertTrue(any(f.kind == "display-ref" and "Table 2 cited in body but missing caption" in f.detail for f in findings))
        self.assertTrue(any(f.kind == "display-ref" and "Table 3 has caption but is never cited" in f.detail for f in findings))
        self.assertTrue(any(f.kind == "display-style-mix" and "Eq. (N)" in f.detail for f in findings))

        # 2. Chinese main table out of order (表2 before 表1)
        zh_tbl = self._scan("## 1. 结果\n对比结果见表2和表1。\n")
        self.assertTrue(any(f.kind == "display-order" and "Table 2 cited before Table 1" in f.detail for f in zh_tbl))

        # 3. DOCX default python-docx core.xml metadata flagged as warn
        docx_p = self.root / "gen.docx"
        with zipfile.ZipFile(docx_p, "w") as zf:
            zf.writestr(
                "word/document.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body><w:p><w:r><w:t>Clean sentence.</w:t></w:r></w:p></w:body></w:document>',
            )
            zf.writestr(
                "docProps/core.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/">'
                '<dc:creator>python-docx</dc:creator>'
                '<dc:description>generated by python-docx</dc:description>'
                '<dcterms:created>2013-12-23T23:15:00Z</dcterms:created></cp:coreProperties>',
            )
        docx_findings, _ = ml.scan_file(docx_p, [])
        self.assertTrue(any(f.kind == "docx-meta" and "python-docx" in f.detail for f in docx_findings))

    def test_batch1_mechanical_format_checks_en_and_zh(self):
        # 1. Sections, broken section ref, heading trailing punct, table footnotes, equations,
        #    abstract citation, Latin abbrev, range overlap, unit spacing mix, minus mix,
        #    unbalanced parens, duplicate word, keywords punct, abstract-only & single-use acronyms
        filler = " ".join(["Sandstone porosity controls fluid accessibility across mineral domains."] * 25)
        en_doc = (
            "# Title\n\n"
            "## Abstract\n"
            "We measure pore networks via automated mineralogy (TIMA) following prior work (Smith, 2020).\n\n"
            "**Keywords:** Porosity; Uranium.\n\n"
            "## 1. Introduction.\n"
            "As shown in Section 2.3 and Eq. (2), the the porosity varies from 5–10 µm and 12µm "
            "(see Smith et al, 2020; e.g pores; r = −0.50 vs r = -0.40) and TIMA confirms it. "
            "We also introduce single-use optical microscopy (OM) here. "
            "Unclosed paren (missing right side.\n\n"
            f"{filler}\n\n"
            "> **Eq. (1):** `a = b`\n\n"
            "## 2. Methods\n\n"
            "### 2.1. Sampling\n"
            "Samples were prepared.\n\n"
            "### 2.3. Analysis\n"
            "Skipped section 2.2.\n\n"
            "| Sample | Value^{a} | Extra^{b} |\n"
            "|---|---:|---:|\n"
            "| S1 | 1.0 | 2.0 |\n\n"
            "^{a} Primary note. ^{c} Orphan note.\n\n"
            "## References\n"
            "- Smith, A., 2020. Study. Journal 1, 1-10.\n"
        )
        en_findings = self._scan(en_doc)
        en_kinds = {f.kind for f in en_findings}
        for expected_kind in (
            "abstract-citation",
            "keywords-punct",
            "heading-punct",
            "section-order",
            "display-order",
            "display-ref",
            "duplicate-word",
            "range-overlap",
            "unit-spacing-mix",
            "minus-sign-mix",
            "latin-abbrev",
            "unbalanced-parens",
            "acronym-body-undef",
            "acronym-single-use",
            "table-note-missing",
            "table-note-orphan",
        ):
            self.assertIn(expected_kind, en_kinds, f"missing {expected_kind}; got {sorted(en_kinds)}")

        # Broken section ref (Section 2.9 does not exist)
        bad_sec_ref = self._scan(
            "## 1. Intro\nSee Section 2.9.\n\n## 2. Methods\n### 2.1. Prep\nDone.\n"
        )
        self.assertTrue(any(f.kind == "section-ref" and "2.9" in f.detail for f in bad_sec_ref))

        # 2. Numeric citations order & bibliography gap + Chinese ASCII punctuation mix & footnote ^{b}
        zh_doc = (
            "## 1. 引言\n"
            "储层孔隙结构控制渗流,进而影响浸出效率[3]。具体方法见第2.5节与[1]。\n\n"
            "## 2. 方法\n\n"
            "### 2.1. 取样\n"
            "| 样品 | 孔隙度^{a} | 连通度^{b} |\n"
            "|---|---:|---:|\n"
            "| S1 | 6.32 | 2.87 |\n\n"
            "^{a} 微米尺度。^{b} 六连通结果。\n\n"
            "## 参考文献\n"
            "[1] 张三. 论文一. 2020.\n"
            "[3] 李四. 论文三. 2022.\n"
        )
        zh_findings = self._scan(zh_doc)
        zh_kinds = {f.kind for f in zh_findings}
        self.assertIn("mixed-punctuation", zh_kinds)
        self.assertIn("section-ref", zh_kinds)
        self.assertIn("ref-number-gap", zh_kinds)
        self.assertIn("citation-order", zh_kinds)
        # Chinese footnote 。^{b} must NOT false-fire table-note-missing
        self.assertNotIn("table-note-missing", zh_kinds)

    def test_batch2_highlights_required_sections_double_blind_and_latex(self):
        # 1. Highlights bullet count & char limit + required sections
        main_p = self.write_doc(
            "main_sub.md",
            "## Abstract\nShort abstract.\n\n"
            "**Keywords:** Porosity; Uranium\n\n"
            "## 1. Introduction\nSandstone porosity governs fluid flow.\n\n"
            "## Acknowledgements\nThis work was supported by Grant 12345.\n",
        )
        hl_bad = self.write_doc(
            "Highlights.md",
            "# Highlights\n\n"
            "- Concise bullet within the eighty-five character limit for Elsevier journals.\n"
            "- This second highlight bullet intentionally exceeds the strict eighty-five character submission ceiling.\n",
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ml.main([
                str(main_p),
                "--highlights", str(hl_bad),
                "--require-section", "Funding",
                "--require-section", "Data availability",
                "--json",
            ])
        self.assertEqual(rc, 1)
        payload = json.loads(buf.getvalue())
        f_list = payload["findings"]
        self.assertEqual(payload["highlights_summary"]["bullets"], 2)
        self.assertTrue(any(f["kind"] == "highlight-count" for f in f_list))
        self.assertTrue(any(f["kind"] == "highlight-length" for f in f_list))
        # Funding is satisfied inside Acknowledgements ('supported by'), Data availability is missing
        self.assertFalse(any(f["kind"] == "missing-section" and "Funding" in f["detail"] for f in f_list))
        self.assertTrue(any(f["kind"] == "missing-section" and "Data availability" in f["detail"] for f in f_list))

        # 2. Double-blind across main manuscript + supplement .docx core.xml
        blind_main = self.write_doc(
            "blind.md",
            "## 1. Introduction\n"
            "In our previous work we used code at https://github.com/alice/repo (alice@uni.edu).\n\n"
            "## Acknowledgements\nSupported by NSFC Grant No. 42000001.\n",
        )
        blind_si = self.root / "SI_blind.docx"
        with zipfile.ZipFile(blind_si, "w") as zf:
            zf.writestr(
                "word/document.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body><w:p><w:r><w:t>Supplementary material.</w:t></w:r></w:p></w:body></w:document>',
            )
            zf.writestr(
                "docProps/core.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/">'
                '<dc:creator>Alice Zhang</dc:creator></cp:coreProperties>',
            )
        buf_b = io.StringIO()
        with contextlib.redirect_stdout(buf_b):
            rc_b = ml.main([str(blind_main), "--supplement", str(blind_si), "--double-blind", "--json"])
        self.assertEqual(rc_b, 1)
        b_findings = json.loads(buf_b.getvalue())["findings"]
        self.assertTrue(any(f["kind"] == "blind-leak" and "email" in f["detail"] for f in b_findings))
        self.assertTrue(any(f["kind"] == "blind-leak" and "repository" in f["detail"] for f in b_findings))
        self.assertTrue(any(f["kind"] == "blind-leak" and "NSFC" in f["detail"] for f in b_findings))
        self.assertTrue(any(f["kind"] == "blind-leak" and "Alice Zhang" in f["detail"] for f in b_findings))

        # 3. LaTeX mechanical hygiene (\label/\ref, spaces, duplicate, straight quotes, ~\cite)
        bad_tex = self.write_doc(
            "bad_tex.tex",
            r"""\documentclass{article}
\begin{document}
We test "straight quotes" and M\"uller in Section 1 \cite{a2020}.
See Fig.~\ref{fig:ok} and Fig.~\ref{fig:missing}.
\begin{figure}\caption{First}\label{fig:ok}\label{fig:ok}\end{figure}
\begin{figure}\caption{Second}\label{fig:unused}\end{figure}
\begin{figure}\caption{Third}\label{fig:bad space}\end{figure}
\begin{thebibliography}{9}
\bibitem{a2020} Author, 2020.
\end{thebibliography}
\end{document}
""",
        )
        tex_f, _ = ml.scan_file(bad_tex, [], tex_strict_cite_tilde=True)
        tex_kinds = {f.kind for f in tex_f}
        for exp in ("tex-label-space", "tex-label-dup", "tex-ref-missing", "tex-label-unused", "tex-straight-quote", "tex-cite-tilde"):
            self.assertIn(exp, tex_kinds, f"missing {exp}; got {sorted(tex_kinds)}")

    def test_markdown_url_parens_and_required_section_headings(self) -> None:
        doc = self.write_doc(
            "url_and_h1.md",
            "# Discussion\n\n"
            "The model followed [Ward, 1963](https://doi.org/10.1080/01621459.1963.10500845) "
            "and [Wiki](https://en.wikipedia.org/wiki/Foo_(bar)) cleanly.\n",
        )
        findings, _ = ml.scan_file(
            doc, [], strict_parens=True, required_sections=["Discussion"]
        )
        kinds = {f.kind for f in findings}
        self.assertNotIn("unbalanced-parens", kinds, f"unexpected findings: {findings}")
        self.assertNotIn("strict-parens", kinds, f"unexpected findings: {findings}")
        self.assertNotIn("missing-section", kinds, f"unexpected findings: {findings}")

        bare_paren = self.write_doc(
            "bare_url_paren.md",
            "## 4. Discussion\n\nPlain body text (see https://en.wikipedia.org/wiki/Foo_(bar)) here.\n",
        )
        findings2, _ = ml.scan_file(bare_paren, [], required_sections=["Discussion"])
        kinds2 = {f.kind for f in findings2}
        self.assertNotIn("unbalanced-parens", kinds2, f"unexpected: {findings2}")
        self.assertNotIn("missing-section", kinds2, f"unexpected: {findings2}")

    def test_double_blind_affiliations_negative_funding_and_xlsx_metadata(self) -> None:
        clean_blind = self.write_doc(
            "blind_neg.md",
            "# Title\n\nFunding: None.\nAcknowledgments: [Redacted for blind review]\n\n"
            "## 1. Introduction\nA previous University of Example report noted regional trends.\n",
        )
        findings_clean, _ = ml.scan_file(clean_blind, [], double_blind=True)
        self.assertFalse(any(f.kind == "blind-leak" for f in findings_clean), f"unexpected: {findings_clean}")

        leak_blind = self.write_doc(
            "blind_affil.md",
            "# Title\nLina Chen, Department of Geology, Example University.\n\n## 1. Introduction\nText.\n",
        )
        xlsx_si = self.root / "SI_blind.xlsx"
        with zipfile.ZipFile(xlsx_si, "w") as zf:
            zf.writestr(
                "xl/workbook.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                '<sheets><sheet name="Data" sheetId="1" r:id="rId1"/></sheets></workbook>',
            )
            zf.writestr(
                "xl/_rels/workbook.xml.rels",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
                '</Relationships>',
            )
            zf.writestr(
                "xl/worksheets/sheet1.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<sheetData><row><c t="inlineStr"><is><t>Sample</t></is></c></row></sheetData></worksheet>',
            )
            zf.writestr(
                "docProps/core.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/">'
                '<dc:creator>Lina Chen</dc:creator></cp:coreProperties>',
            )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ml.main([str(leak_blind), "--supplement", str(xlsx_si), "--double-blind", "--json"])
        self.assertEqual(rc, 1)
        f_list = json.loads(buf.getvalue())["findings"]
        self.assertTrue(any(f["kind"] == "blind-leak" and "affiliation" in f["detail"] for f in f_list), f"missing affil leak: {f_list}")
        self.assertTrue(any(f["kind"] == "blind-leak" and "XLSX metadata" in f["detail"] and "Lina Chen" in f["detail"] for f in f_list), f"missing xlsx metadata leak: {f_list}")

    def test_compare_semantic_swaps_venue_transfer_optional_guide_and_missing_ref_status(self) -> None:
        # 1. Compare catches unit swaps (hard fail) + group/citation/figure/direction/scope/negation swaps (advisory)
        r_unit = ml.run_compare("The concentration was 5 mg/L.", "The concentration was 5 g/L.")
        self.assertFalse(r_unit["hard_gate_passed"])
        self.assertEqual({"mg/L": 1}, r_unit["hard_checks"]["units"]["missing"])
        self.assertEqual({"g/L": 1}, r_unit["hard_checks"]["units"]["added"])

        for b_txt, a_txt, expected_substr in (
            ("Group A yielded 12 mg and group B yielded 24 mg.", "Group A yielded 24 mg and group B yielded 12 mg.", "Number order/pairing changed"),
            ("The signal increased by 5%.", "The signal decreased by 5%.", "Direction polarity shifted"),
            ("In two selected fields, X was associated with Y.", "Throughout the region, X was associated with Y.", "Scope/quantifier markers changed"),
            ("X was common [1]. Y was rare [2].", "X was common [2]. Y was rare [1].", "Citation order changed"),
            ("A was rare (Fig. 1). B was common (Fig. 2).", "A was rare (Fig. 2). B was common (Fig. 1).", "Display-reference order changed"),
            ("甲组未检出，乙组检出。", "甲组检出，乙组未检出。", "Negation attachment changed"),
        ):
            r = ml.run_compare(b_txt, a_txt)
            self.assertTrue(r["hard_gate_passed"], b_txt)
            self.assertTrue(any(expected_substr in flag for flag in r["advisory_checks"]["flags"]), (b_txt, r["advisory_checks"]["flags"]))
            self.assertTrue(r["advisory_checks"]["changed_clauses"], b_txt)

        # 2. Optional/negative guide constraints do not become hard config errors
        opt_guide = self.write_doc(
            "opt_guide.md",
            "Review is single-blind. We do not offer double-blind review.\n"
            "Funding and Data availability statements are optional. Ethics approval is not required.\n",
        )
        opt_rules = ml._parse_guide_constraints(opt_guide)
        self.assertEqual("single-blind", opt_rules["blinding"])
        self.assertEqual([], opt_rules.get("required_declarations", []))
        self.assertEqual({"Funding", "Data availability", "Ethics statement"}, set(opt_rules.get("optional_declarations", [])))

        ref_doc = self.write_doc(
            "ref_venue.md",
            "# Introduction\n\nEarlier work studied bulk flow.\n\n# Discussion\n\nPermeability controls migration.\n",
        )
        opt_cfg = self.root / "opt_cfg.json"
        self.assertEqual(0, ml.main(["profile", str(ref_doc), "--section", "Discussion", "--guide", str(opt_guide), "--write-config", str(opt_cfg)]))
        opt_loaded = json.loads(opt_cfg.read_text(encoding="utf-8"))
        self.assertNotIn("double_blind", opt_loaded)
        self.assertNotIn("required_sections", opt_loaded)

        # 3. Venue transfer drops old venue rules, profile sections, and cached baseline sections while keeping user keys
        guide_a = self.write_doc("guide_a.md", "Abstract: maximum 200 words.\nReview is double-blind. Funding is required.\n")
        guide_b = self.write_doc("guide_b.md", "This journal uses single-blind review.\n")
        vp = self.root / "TRANSFER-VENUE.md"
        t_cfg = self.root / "transfer.json"
        t_cfg.write_text(json.dumps({"forbid": ["custom-term"], "strict_parens": True}), encoding="utf-8")
        t_base = self.root / "transfer.baseline.json"
        self.assertEqual(0, ml.main([
            "profile", str(ref_doc), "--venue", "Journal A", "--section", "Discussion",
            "--guide", str(guide_a), "--out", str(vp), "--write-config", str(t_cfg), "--write-baseline", str(t_base),
        ]))
        self.assertEqual(0, ml.main([
            "profile", str(ref_doc), "--venue", "Journal B", "--section", "Introduction",
            "--guide", str(guide_b), "--out", str(vp), "--write-config", str(t_cfg), "--write-baseline", str(t_base),
        ]))
        t_cfg_after = json.loads(t_cfg.read_text(encoding="utf-8"))
        self.assertEqual(["custom-term"], t_cfg_after["forbid"])
        self.assertTrue(t_cfg_after["strict_parens"])
        self.assertNotIn("double_blind", t_cfg_after)
        self.assertNotIn("max_abstract_words", t_cfg_after)
        self.assertNotIn("required_sections", t_cfg_after)
        t_base_after = json.loads(t_base.read_text(encoding="utf-8"))
        self.assertEqual(["Introduction"], list(t_base_after["sections"]))
        vp_after = vp.read_text(encoding="utf-8")
        self.assertIn("- Target venue: Journal B", vp_after)
        self.assertNotIn("### Section: Discussion", vp_after)

        # 4. Missing requested reference baseline or 0-source ref-section returns rc=1 and reports explicit status
        draft = self.write_doc("draft_chk.md", "The temperature increased by 5%.\n")
        miss_cfg = self.write_doc("miss_cfg.json", '{"ref_baseline": "absent.json"}')
        buf_m = io.StringIO()
        with contextlib.redirect_stdout(buf_m):
            rc_m = ml.main([str(draft), "--config", str(miss_cfg), "--style-audit", "--ref-section", "Discussion", "--json"])
        self.assertEqual(1, rc_m)
        m_json = json.loads(buf_m.getvalue())
        self.assertEqual("missing_input", m_json["checks"]["reference_comparison"])
        self.assertTrue(m_json["notices"])

        buf_s = io.StringIO()
        with contextlib.redirect_stdout(buf_s):
            rc_s = ml.main([str(draft), "--ref", str(ref_doc), "--ref-section", "Methods", "--json"])
        self.assertEqual(1, rc_s)
        s_json = json.loads(buf_s.getvalue())
        self.assertEqual("missing_input", s_json["checks"]["reference_comparison"])

    def test_comma_separated_citations_keep_year_lists_and_display_refs(self):
        for block in ("Smith, 2020, Jones, 2021", "Smith, 2020a, b, 2021, Jones, 2022",
                      "Smith, 2020, Fig. 1", "Smith, 2020, Jones, 2021；王建国等，2022"):
            with self.subTest(block=block):
                text = f"Evidence ({block}) is clear."
                self.assertFalse(any(f.kind == "strict-parens" for f in self._scan(text, strict_parens=True)))
                self.assertEqual("Evidence is clear.", " ".join(ml.mask_prose(text).split()))
        bad = "A result (Smith, 2020, sample size unknown) was reported."
        self.assertTrue(any(f.kind == "strict-parens" for f in self._scan(bad, strict_parens=True)))

    def test_zh_author_ending_in_guo_and_non_author_dates(self):
        for cite in ("（张国庆等，2021；王建国等，2019）", "王建国等（2019）", "（李国，2020）"):
            with self.subTest(cite=cite):
                self.assertFalse(any(f.kind == "strict-parens" for f in self._scan(cite + "。", strict_parens=True)))
                self.assertFalse(ml.mask_prose(cite).strip())
                checks = ml.run_compare(cite + "。", "。")["hard_checks"]
                self.assertIn("李国, 2020" if "李国" in cite else "王建国等, 2019", checks["citations"]["missing"])
                self.assertFalse(checks["numbers"]["missing"])
        for label in ("本区", "中国", "美国", "样品"):
            with self.subTest(label=label):
                text = f"采样记录（{label}，2020）。"
                self.assertTrue(any(f.kind == "strict-parens" for f in self._scan(text, strict_parens=True)))
                checks = ml.run_compare(text, "采样记录。")["hard_checks"]
                self.assertIn("2020", checks["numbers"]["missing"])
                self.assertFalse(checks["citations"]["missing"])

    def test_zh_and_mixed_citations_and_sentence_splits_across_carriers(self):
        zh_para = (
            "砂岩型铀矿在资源保障中占据主体地位（吴柏林等，2017；焦养泉等，2022）。"
            "近年来勘查方向向红杂色碎屑岩系拓展（Zhang et al.，2022；Jiang et al., 2024）。"
            "区域古气候发生了由湿润向干旱的转型（邓胜徽等，2017；焦养泉等，2026）。"
            "不同观察尺度下颜色成因存在多解性（McBride，1974；蒋昊原等，2023）。\n"
        )
        # 1. Markdown: 4 standard ZH/mixed citations in one paragraph -> 0 errors, 0 substantive parens/semicolons
        md_findings = self._scan(zh_para, strict_parens=True, style_audit=True)
        self.assertEqual([], [f for f in md_findings if f.kind in {"paren-overload", "strict-parens", "parenthetical-cluster"}])
        prof = ml.compute_prose_profile(ml.mask_prose(zh_para), cjk_doc=True)
        self.assertEqual(0, prof["counts"]["parens"])
        self.assertEqual(0, prof["counts"]["semicolons"])

        # 2. Genuine Chinese non-standard parentheticals across separate sentences (no spaces after 。)
        #    should NOT trigger single-sentence 3-paren overload, whereas 3 inside ONE sentence MUST trigger.
        split_ok = "样品一表现稳定（偏高）。样品二表现稳定（略低）。样品三表现稳定（适中）。\n"
        self.assertEqual([], [f for f in self._scan(split_ok) if f.kind == "paren-overload"])
        single_bad = "该结果（偏高）且条件（略低）同时趋势（适中）变化明显。\n"
        self.assertTrue(any(f.kind == "paren-overload" for f in self._scan(single_bad)))
        # Non-author Chinese term + year must NOT be falsely whitelisted as a citation
        non_auth = "该指标在特定阶段变化明显（本区，2020）。\n"
        self.assertTrue(any(f.kind == "strict-parens" for f in self._scan(non_auth, strict_parens=True)))

        # 3. Chinese narrative citation inside Abstract triggers abstract-citation warning
        abs_doc = "摘 要：焦养泉等（2026）总结了红杂色含铀岩系的成矿特征。\n\n## 1 引言\n正文。\n"
        self.assertTrue(any(f.kind == "abstract-citation" for f in self._scan(abs_doc)))

        # 4. LaTeX (.tex) carrier parity
        tex_path = self.write_doc(
            "zh_sample.tex",
            "\\documentclass{article}\n\\begin{document}\n" + zh_para + "\\end{document}\n",
        )
        tex_findings, _ = ml.scan_file(tex_path, [], strict_parens=True, style_audit=True)
        self.assertEqual([], [f for f in tex_findings if f.kind in {"paren-overload", "strict-parens", "parenthetical-cluster"}])

        # 5. Word (.docx) carrier parity
        docx_path = self.root / "zh_sample.docx"
        doc_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body>"
            f"<w:p><w:r><w:t>{zh_para.strip()}</w:t></w:r></w:p>"
            f"<w:p><w:r><w:t>{split_ok.strip()}</w:t></w:r></w:p>"
            "</w:body></w:document>"
        )
        with zipfile.ZipFile(docx_path, "w") as zf:
            zf.writestr("word/document.xml", doc_xml)
        docx_findings, _ = ml.scan_file(docx_path, [], style_audit=True)
        self.assertEqual([], [f for f in docx_findings if f.kind == "paren-overload"])
        self.assertEqual([], [f for f in docx_findings if f.line == 1 and f.kind == "parenthetical-cluster"])
        self.assertTrue(any(f.line == 3 and f.kind == "parenthetical-cluster" for f in docx_findings))

        # 6. compare._changed_clauses splits Chinese sentences without trailing spaces
        cmp_res = ml.run_compare("第一句保持不变。第二句指标升高。第三句保持不变。", "第一句保持不变。第二句指标降低。第三句保持不变。")
        changed = cmp_res["advisory_checks"]["changed_clauses"]
        self.assertEqual(1, len(changed))
        self.assertEqual("第二句指标升高。", changed[0]["before"])
        self.assertEqual("第二句指标降低。", changed[0]["after"])


if __name__ == "__main__":
    unittest.main()
