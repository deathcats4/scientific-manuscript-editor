import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import author_feedback as feedback


class FeedbackTest(unittest.TestCase):
    def test_project_learning_and_later_correction(self):
        with tempfile.TemporaryDirectory() as name, patch.object(Path, "home", return_value=Path(name)):
            a, b = Path(name) / "a", Path(name) / "b"
            a.mkdir()
            b.mkdir()
            def learn(rule, signal="correction", source="comment", **kw):
                return feedback.suggest(a, rule, "文风", source, "Discussion", signal=signal, **kw)
            folder, project = feedback.library(a)
            rules = folder / "rules"
            rules.mkdir(parents=True)
            for p in (a, b):
                (rules / (feedback.library(p)[1] + ".enabled")).touch()
            with self.assertRaises(ValueError):
                learn("One")
            (rules / (project + ".adaptive")).touch()
            key = learn("One")
            self.assertEqual(key, learn("One", source="another comment"))
            hint = learn("Example", "retained")
            state = feedback.check(a)
            self.assertEqual([key], [r["id"] for r in state["active"]])
            self.assertEqual([hint], [r["id"] for r in state["style_hints"]])
            self.assertEqual(feedback.check(b), {"capture": True, "active": []})
            with self.assertRaises(ValueError):
                feedback.suggest(a, "Claim", "论证", "comment", "Results", signal="retained")
            with self.assertRaises(ValueError):
                learn("Wrong", replace=key, revision=3)
            learn("Two", replace=key, revision=1)
            self.assertEqual(feedback.check(a)["active"][0]["rule"], "Two")
            path = rules / (key + ".json")
            row = json.loads(path.read_text(encoding="utf8"))
            self.assertEqual(row["history"][0]["rule"], "One")
            path.write_text(json.dumps(dict(row, status="retired")), encoding="utf8")
            learn("One")
            learn("Two")
            self.assertFalse(feedback.check(a)["active"])
            (rules / (project + ".enabled")).unlink()
            with self.assertRaises(ValueError):
                learn("Disabled")
            self.assertEqual([], list(a.iterdir()))

    def test_author_control(self):
        with tempfile.TemporaryDirectory() as name, patch.object(Path, "home", return_value=Path(name)):
            a, b = Path(name) / "a", Path(name) / "b"
            a.mkdir()
            b.mkdir()
            args = (a, "Check the context", "论证", "example", "contrasts")
            key = feedback.suggest(*args)
            self.assertEqual([], list(feedback.active(a)))
            folder, _ = feedback.library(a)
            path = folder / "rules" / (key + ".json")
            row = json.loads(path.read_text(encoding="utf8"))
            for status, counts in [("project", [1, 0]), ("personal", [1, 1]), ("retired", [0, 0])]:
                path.write_text(json.dumps(dict(row, status=status)), encoding="utf8")
                feedback.suggest(*args)
                self.assertEqual(counts, [len(list(feedback.active(p))) for p in (a, b)])
            self.assertEqual([], list(a.iterdir()))

    def test_cli_check_and_suggest(self):
        script = Path(__file__).resolve().parents[1] / "author_feedback.py"
        with tempfile.TemporaryDirectory() as name:
            home = Path(name) / "home"
            proj = Path(name) / "proj"
            home.mkdir()
            proj.mkdir()
            env = dict(os.environ, USERPROFILE=str(home), HOME=str(home))
            out = subprocess.check_output(
                [sys.executable, "-B", "-X", "utf8", str(script), "--root", str(proj), "--check"],
                env=env,
                text=True,
                encoding="utf8",
            )
            self.assertEqual(json.loads(out), {"capture": False, "active": []})
            key = subprocess.check_output(
                [
                    sys.executable, "-B", "-X", "utf8", str(script),
                    "--root", str(proj),
                    "--suggest", "区分空间邻接与含量相关",
                    "--category", "论证",
                    "--source", "会话 2026-12-27",
                    "--context", "写转折句时先核对证据",
                ],
                env=env,
                text=True,
                encoding="utf8",
            ).strip()
            self.assertEqual(len(key), 32)
            out2 = subprocess.check_output(
                [sys.executable, "-B", "-X", "utf8", str(script), "--root", str(proj), "--check"],
                env=env,
                text=True,
                encoding="utf8",
            )
            self.assertEqual(json.loads(out2), {"capture": False, "active": []})
