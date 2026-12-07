"""Unit tests for scripts/manuscript_lint.py universal checks, style-audit, and compare gate."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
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
            "plus standard callouts (Fig. 1) and (Smith et al., 2020) are preserved (n = 12).\n"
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
            "Furthermore, this pattern in the upper sandstone unit highlights the role of pyrite. "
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
            forbid_patterns=["coffinite"],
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

    def test_opt_in_strict_parens_allow_paren_and_config(self):
        doc = self.write_doc(
            "style.md",
            """# Style Check

## Abstract

Porosity differs (6.32 vol% vs. 13.09 area%) with ~80 vol% quartz—plus coffinite (3D Micro-CT).

**Keywords:** Style
""",
        )
        default_findings, _ = ml.scan_file(doc, [])
        self.assertEqual([], default_findings)

        strict_findings, _ = ml.scan_file(
            doc,
            [],
            strict_parens=True,
            no_em_dash=True,
            no_tilde=True,
            forbid_patterns=["coffinite"],
            allowed_parens={"3D Micro-CT"},
        )
        kinds = {f.kind for f in strict_findings}
        self.assertEqual({"strict-parens", "informal-tilde", "em-dash", "forbidden-term"}, kinds)
        self.assertEqual(1, sum(1 for f in strict_findings if f.kind == "strict-parens"))

        cfg_path = self.write_doc(
            "lint.json",
            json.dumps({"strict_parens": True, "forbid": ["coffinite"], "allowed_parens": ["3D Micro-CT"]}),
        )
        cfg = ml.load_config(str(cfg_path))
        self.assertTrue(cfg["strict_parens"])
        self.assertEqual(["coffinite"], cfg["forbid"])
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
Pyrite morphology indicates two distinct mineralization stages (Smith, 2020). Fluid inclusions show modest salinity across all samples. This pattern likely reflects progressive cooling along fault zones. Early grains preserve pristine cores, whereas late rims record sulfur loss. Consequently, isotope fractionation remained buffered during late alteration.

## References
- Smith, A., 2020. Pyrite stages. Journal 1, 1-10.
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
        self.assertIn("Pyrite morphology", extracted_md)
        self.assertNotIn("previous models overlooked", extracted_md)

        extracted_tex, matched_tex = ml._extract_section_text(ref_tex.read_text(encoding="utf-8"), "Discussion", is_tex=True)
        self.assertEqual(["Discussion"], matched_tex)
        self.assertIn("Trace element ratios", extracted_tex)
        self.assertNotIn("should not enter", extracted_tex)

        target_md = self.write_doc(
            "target_draft.md",
            """## Discussion
We observed complex pyrite zoning—with three distinct generations—across the core (collected from deep intervals; heated in vacuum; measured twice) and moreover the trend proves rapid mixing. Furthermore, however, the signal shows high variance (mostly due to local alteration; see notes; repeated across five intervals) in every zone.
""",
        )
        out_profile = self.root / "STYLE-PROFILE.md"
        rc = ml.main([
            "profile",
            str(ref_md),
            str(ref_tex),
            "--section",
            "Discussion",
            "--target",
            str(target_md),
            "--out",
            str(out_profile),
        ])
        self.assertEqual(0, rc)
        rendered = out_profile.read_text(encoding="utf-8")
        self.assertIn("# Controlled Style Profile", rendered)
        self.assertIn("`content-only`", rendered)
        self.assertIn("Target vs. Benchmark Contrastive Delta", rendered)
        self.assertIn("`Discussion`", rendered)

        anchor_report = ml.build_style_profile_report(
            [str(ref_md)],
            section_query="Discussion",
            target_path=target_md,
            target_role="anchor",
        )
        self.assertEqual("anchor", anchor_report["draft_style_role"])
        self.assertIn("`anchor`", ml.format_style_profile_markdown(anchor_report))

        unset_report = ml.build_style_profile_report([str(ref_md)], section_query="Discussion")
        self.assertEqual("unset", unset_report["draft_style_role"])

    def test_ref_style_drift_and_compare_preference_learning(self):
        ref_clean = self.write_doc(
            "ref_clean.md",
            """## Discussion
Quartz solubility decreases with cooling across the upper sandstone unit. Fluid mixing remains limited along low-permeability barriers. Iron sulfides precipitate slowly when sulfate supply stays low. Local redox gradients control mineral zonation across beds. Isotope ratios confirm limited thermal overprinting in deeper cores. Pore connectivity drops sharply near cemented fractures.
""",
        )
        drifty_target = self.write_doc(
            "drifty_target.md",
            """## Discussion
This section—which covers every single sample from the deep core—highlights how permeability drops (observed in twenty cores; measured under dry air; tested across four cycles) while porosity stays low—even when temperature rises—across the entire upper horizon (unlike adjacent units; see supplementary notes; tested at room pressure) and shows strong heterogeneity (measured across five slices; verified twice; compared against regional controls) in the matrix.
In addition, the cementation pattern—observed in thin sections—indicates rapid precipitation across multiple stages without sustained mixing in any of the tested intervals.
More specifically, grain coatings thicken along microfractures where fluid velocity slows near clay-rich laminae during late diagenetic burial across the basin.
Furthermore, dissolution pores remain isolated inside quartz overgrowths where reactive fluids could not penetrate dense carbonate patches during peak burial stages.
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

    def test_semicolon_masking_and_native_pdf_profile(self):
        md_doc = self.write_doc(
            "masked_semi.md",
            """# Study

**Keywords:** Uranium; Micro-CT; TIMA; Heterogeneity

## 1. Results
Porosity drops across Zone C (Fig. 2a; Table 1). Multi-author works agree (Youlton and Kinnaird, 2013; Zhang et al., 2023a, b).

## FIGURE CAPTIONS
**Fig. 1.** Overview of (a) pores; (b) pyrite; and (c) pitchblende.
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
        page.insert_text((50, 30), "M. Author / Minerals Engineering 187 (2022) 107811", fontsize=8)
        page.insert_text((290, 815), "12", fontsize=8)
        # Two-column text with section headings, hyphenation, and paragraph gap
        page.insert_textbox(
            pymupdf.Rect(50, 70, 280, 760),
            "1. Introduction\n\n"
            "Uranium leaching depends on pore access.\n"
            "Previous models overlooked mineral-\n"
            "ization barriers.\n\n"
            "2. Discussion\n\n"
            "Quartz coatings may limit acid flow.\n"
            "Early grains preserve cores.",
            fontsize=10,
        )
        page.insert_textbox(
            pymupdf.Rect(310, 70, 540, 760),
            "2.1 Clay controls\n\n"
            "Chlorite dissolves rapidly in dilute acid.\n"
            "This reaction likely alters local pores.\n\n"
            "References\n\n"
            "Smith, A., 2020. Uranium pores. Min. Eng. 1, 1-10.",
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


if __name__ == "__main__":
    unittest.main()
