"""Tests for gen_strings.py. Run: python -m unittest discover -s v2/android/tools"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_strings as g  # noqa: E402


class GenStringsTest(unittest.TestCase):
    def test_placeholders_positional(self):
        order = g.placeholder_order("{name}, page {n} of {name}")
        self.assertEqual(order, ["name", "n"])
        self.assertEqual(g.convert("{n}: {name}", order), "%2$s: %1$s")

    def test_escaping(self):
        self.assertEqual(g.convert("It's \"x\" & <y>", []), "It\\'s \\\"x\\\" &amp; &lt;y&gt;")
        self.assertEqual(g.convert("?what", []), "\\?what")

    def test_percent_with_args(self):
        self.assertEqual(g.convert("100% of {n}", ["n"]), "100%% of %1$s")

    def test_committed_files_in_sync(self):
        import json
        data = json.loads(g.SRC.read_text(encoding="utf-8"))
        for path, txt in g.generate(data).items():
            self.assertTrue(path.exists(), path)
            self.assertEqual(path.read_text(encoding="utf-8"), txt, f"{path} out of sync")


if __name__ == "__main__":
    unittest.main()
