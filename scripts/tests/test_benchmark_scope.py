import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lint_lib import style_audit as audit
from lint_lib.benchmark_scope import prepare


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.ref = Path(work.name) / "sample.pdf"
        self.ref.write_bytes(b"example")

    def parse(self, raw, section):
        with patch.object(audit, "_read_carrier", return_value=(raw, None, "pymupdf")):
            return audit._profile_source(self.ref, section, None)

    def test_parallel_abstracts(self):
        raw = ("摘 要 样品分为两组。两组差异明显。\n关键词 观察\n## Abstract\n"
               "Minerals differ.The coarse group contains more feldspar.In contrast, clay varies.\n"
               "Key words samples\nAbout the author\n1 概述研究开始了。")
        cn, body, _ = self.parse(raw, "摘要")
        self.assertNotIn("关键词", body)
        self.assertEqual(2, cn["sentences"])
        en, body, _ = self.parse(raw, "Abstract")
        self.assertEqual((3, 0), (en["sentences"], en["zh_chars"]))
        self.assertNotIn("author", body)
        intact = "Fig.A vs.La/Sc at 0.5 mm. www.Example.org A.B. Inc.Ltd"
        self.assertEqual(intact, prepare(intact, pdf=True))

    def test_scope(self):
        raw = ("## 讨论\n证据支持分组。\n## 0 其中，测定了含量\n5.5 深层差异有待解释。\n"
               "６　结论\n结果支持分组。\n附加文件：明细\n参考文献（R eferences） 样例\n正文以外。")
        self.assertIn("深层差异", self.parse(raw, "讨论")[1])
        result = self.parse(raw, "结论")[1]
        self.assertIn("分组", result)
        self.assertNotIn("明细", result)
        self.assertNotIn("样例", result)

    def test_interrupted_by_caption(self):
        raw = ("## 结论\n研究时第12卷第2期作者等：样例研究 1234\n\n图2 示意图\n\n"
               "Fig. 2 Diagram of regions 期成分不同。\n## 致谢\n其他信息。")
        self.assertIn("研究时期成分不同", self.parse(raw, "结论")[1])

    def test_joined_words_and_merged_sections(self):
        self.assertIn("spacing", self.parse("Abstract " + "ManyWords"*14, "Abstract")[0]["reason"])
        self.assertIn("combined", self.parse("## 结果与讨论\n实测分成两组。", "讨论")[0]["reason"])
        self.assertIsNotNone(self.parse("## 结果与讨论\n实测分成两组。", "结果与讨论")[2])

    def test_old_and_changed_cache(self):
        ref = self.ref.with_suffix(".md")
        ref.write_text("## Results\nThe two sample groups differed.")
        cache = self.ref.with_suffix(".json")
        baseline = audit.build_ref_baseline([str(ref)], section_query="Results")
        audit.write_baseline_cache(cache, baseline)
        def reason():
            return audit.build_ref_baseline([str(cache)], section_query="Results")["skipped_sources"][0]["reason"]
        ref.write_text("## Results\nMore data were collected.")
        self.assertIn("changed", reason())
        old = json.loads(cache.read_text(encoding="utf-8"))
        del old["sections"]["Results"]["extractor"]
        cache.write_text(json.dumps(old))
        self.assertIn("obsolete", reason())
