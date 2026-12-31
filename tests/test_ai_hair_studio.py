"""Offline CLI boundaries and analytic tests, without npm install."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "ai-hair-studio"


@unittest.skipUnless(shutil.which("node"), "Node required")
class HairStudioTests(unittest.TestCase):
    def test_scalp_geometry(self):
        subprocess.run(["node", "--test", "scripts/scalp.test.mjs"], cwd=SKILL, check=True)

    def test_invalid_inputs_do_not_launch_or_write(self):
        url = "http://127.0.0.1:8081/"
        pose = dict(id="front", yaw=0, pitch=0, zoom=1, clay=False)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "output"
            views = Path(tmp) / "views.json"
            for args, plan in [
                (["--url", url], []),
                (["--url", "https://example.org"], [pose]),
                (["--url", url, "--before", "http://localhost.example.org/"], [pose]),
                (["--url", url], [pose, pose]),
                (["--url", url], [dict(pose, id="../escape")]),
                (["--url", url], [dict(pose, zoom=0)]),
                (["--url", url], [dict(pose, clay="no")]),
                ([], [pose]),
            ]:
                with self.subTest(args=args, plan=plan):
                    views.write_text(json.dumps(plan))
                    result = subprocess.run(
                        ["node", "scripts/hair-review.mjs", *args, "--views", str(views),
                         "--out", str(out)], cwd=SKILL, capture_output=True, timeout=10,
                    )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertFalse(out.exists())
