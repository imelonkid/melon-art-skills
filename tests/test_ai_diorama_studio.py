import re
import shutil
import subprocess
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "ai-diorama-studio"


class DioramaStudioTests(unittest.TestCase):
    def test_local_references(self):
        for doc in [SKILL / "SKILL.md", *SKILL.glob("guides/*.md")]:
            for href in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                if "://" not in href:
                    target = (doc.parent / href.split("#")[0]).resolve()
                    self.assertIn(SKILL, target.parents)
                    self.assertTrue(target.is_file(), href)

    @unittest.skipUnless(shutil.which("node"), "Node required")
    def test_cli_rejects_invalid_arguments_before_launch(self):
        for args in [
            ["capture.mjs", "--url", "https://example.org/", "--out", "unused"],
            ["capture.mjs", "--url", "http://localhost/"],
            ["review-sheet.mjs", "--input", "."],
        ]:
            with self.subTest(args=args):
                run = subprocess.run(
                    ["node", "scripts/" + args[0], *args[1:]], cwd=SKILL, capture_output=True
                )
                self.assertEqual(run.returncode, 2, run.stderr)
