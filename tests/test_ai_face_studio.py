"""Check geometry and the review CLI contract without an npm install or browser."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "ai-face-studio"


@unittest.skipUnless(shutil.which("node"), "Node required")
class FaceStudioTests(unittest.TestCase):
    def test_portraits_and_expressions(self):
        subprocess.run(["node", "--test", "scripts/shape.test.mjs", "scripts/contour.test.mjs"],
                       cwd=SKILL, check=True)

    def test_pair_requires_explicit_io_and_valid_framing(self):
        with tempfile.TemporaryDirectory() as tmp:
            cli = ["node", str(SKILL / "scripts" / "face-pair.mjs")]
            inputs = ["--left", "a.glb", "--right", "b.glb"]
            valid = inputs + ["--out", "result"]
            for args in (inputs, ["--out", "result"], valid + ["--pivot", "0,,0"],
                         valid + ["--height", "0"], valid + ["--height", "Infinity"],
                         valid + ["--view=0"], valid + ["--view=0,91"], valid + ["--view=-181,0"],
                         valid + ["--view=,0"], valid + ["--neck-base=0.2"],
                         valid + ["--neck-base="], valid + ["--neck-base=NaN"]):
                with self.subTest(args=args):
                    run = subprocess.run(cli + args, cwd=tmp, capture_output=True, text=True)
                    self.assertEqual(run.returncode, 2, run.stderr)
                    self.assertEqual(list(Path(tmp).iterdir()), [])
