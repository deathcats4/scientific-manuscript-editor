"""Unit tests for scripts/manuscript_lint.py masking, style-audit, compare gate, and ESL negative samples."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manuscript_lint as ml


class ManuscriptLintTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="manuscript-lint-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def _scan(
        self,
        content: str,
        *,
        count_dashes: bool = False,
        style_audit: bool = True,
        extra_terms: list[str] | None = None,
        ignore_terms: list[str] | None = None,
    ) -> list[ml.Finding]:
        path = self.root / "sample.md"
        path.write_text(content, encoding="utf-8")
        return ml.scan_file(
            path,
            [],
            count_dashes=count_dashes,
            style_audit=style_audit,
            extra_terms=extra_terms,
            ignore_terms=ignore_terms,
        )

    def test_masking_prevents_false_positives_in_non_prose(self):
        text = (
            "---\n"
            "title: A -- B\n"
            "---\n\n"
            "| Col A | Col B |\n"
            "| --- | --- |\n"
            "| 1 | 2 |\n\n"
            "```python\n"
            "# A -> B -> C\n"
            "x = 'a--b'\n"
            "```\n\n"
            "Inline math $M(A \\rightarrow B) = 1.0$ and citation \\cite{smith--2020} "
            "plus standard callouts (Fig. 1) and (Smith et al., 2020) are preserved (n = 12).\n"
        )
        findings = self._scan(text, count_dashes=True, style_audit=True)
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
        self.assertIn("parenthetical-overload", kinds)
        self.assertIn("parenthetical-cluster", kinds)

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
        # Without --ref, isolated Tier-2 recurrence across paragraphs does not trigger noise
        self.assertEqual([], self._scan(robust_doc, style_audit=True))

        # When co-occurring with another style marker in the same paragraph, style-cluster fires unless ignored
        clustered = "The estimator is robust to outliers and crucial for calibration."
        self.assertTrue(any(f.kind == "style-cluster" for f in self._scan(clustered, style_audit=True)))
        self.assertEqual([], self._scan(clustered, style_audit=True, ignore_terms=["robust"]))

    def test_ref_baseline_comparison(self):
        ref_file = self.root / "ref.md"
        ref_file.write_text(
            "A robust estimator handled outliers well. Another robust method gave stable fits. "
            "However, variance remained low across all intervals.",
            encoding="utf-8",
        )
        target_file = self.root / "target.md"
        target_file.write_text(
            "A robust fit was used here. A robust check confirmed it. A robust test held.\n\n"
            "This step is crucial. Another crucial point follows. A third crucial constraint applies.",
            encoding="utf-8",
        )
        baseline = ml.build_ref_baseline([str(ref_file)])
        findings = ml.scan_file(target_file, [], count_dashes=False, style_audit=True, ref_baseline=baseline)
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

    def test_zero_false_positives_on_synthetic_academic_samples(self):
        """Synthetic unit-test regression samples (not a real pre-2022 published corpus)."""
        samples = [
            (
                "Core plugs (25 mm in diameter and 50 mm in length) were dried at 60 °C for 48 h "
                "prior to helium porosimetry. Pore-size distributions were measured by mercury intrusion "
                "capillary pressure at pressures up to 200 MPa (Washburn, 1921). Thin sections were "
                "impregnated with blue epoxy and point-counted (300 points per slide) to quantify detrital "
                "quartz, feldspar, and authigenic clay fractions."
            ),
            (
                "Mean connected porosity was 18.4% ± 1.2% in the upper sandstone unit and 11.7% ± 0.9% "
                "in the lower cemented unit (Fig. 4; Table 2). Permeability followed a similar contrast, "
                "ranging from 142 to 310 mD in the upper unit compared with 8 to 34 mD in the lower unit. "
                "No statistically significant correlation was observed between bulk carbonate content and "
                "median throat radius (r = -0.14, p = 0.42)."
            ),
            (
                "The lower permeability of Sample B cannot be explained by bulk porosity alone, because "
                "its total porosity (16.1%) is comparable to that of Sample A (16.8%). Instead, micro-CT "
                "slices show kaolinite booklets bridging pore throats narrower than 5 μm. This occlusion "
                "may restrict fluid access during leaching, although reactive-transport modeling is needed "
                "to separate geometric tortuosity from mineral dissolution kinetics."
            ),
            (
                "In this study, we collected 24 sandstone samples from three boreholes in the Ordos Basin. "
                "We measured mineral composition using X-ray diffraction and pore structure using micro-CT. "
                "The results show that quartz is the dominant framework grain, accounting for 62% to 74% "
                "of the rock volume. Clay minerals mainly occur as grain coatings and pore fillings."
            ),
            (
                "实验选用粒径为 0.15–0.25 mm 的砂岩样品，在 25 °C、pH = 2.0 条件下进行柱浸实验。"
                "每隔 12 h 采集浸出液并采用 ICP-OES 测定铀及主要伴生离子浓度（表 1）。"
                "结果表明，前 48 h 内铀浸出率由 12.3% 快速升至 61.8%，随后增速放缓并于 120 h 趋于稳定（图 3）。"
            ),
            (
                "与浅部氧化带样品相比，深部还原带砂岩的喉道连通性明显偏低，这与局部方解石胶结物充填孔隙有关。"
                "前人研究表明，碳酸盐胶结含量超过 8% 时，渗透率通常下降一个数量级以上（张明等, 2019）。"
                "因此，在评估低渗透砂岩浸出效率时，需要同时考虑宏观孔隙度与微观喉道堵塞效应。"
            ),
        ]
        for idx, sample in enumerate(samples, start=1):
            with self.subTest(sample_id=idx):
                findings = self._scan(sample, style_audit=True)
                self.assertEqual([], findings, f"Unexpected finding on sample #{idx}: {findings}")


if __name__ == "__main__":
    unittest.main()
