"""Unit tests for scripts/manuscript_lint.py masking and style-audit signals."""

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

    def _scan(self, content: str, *, count_dashes: bool = False, style_audit: bool = True) -> list[ml.Finding]:
        path = self.root / "sample.md"
        path.write_text(content, encoding="utf-8")
        return ml.scan_file(path, [], count_dashes=count_dashes, style_audit=style_audit)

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


if __name__ == "__main__":
    unittest.main()
