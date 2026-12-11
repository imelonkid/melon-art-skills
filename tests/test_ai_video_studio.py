import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "ai-video-studio"
SCRIPTS_DIR = SKILL_DIR / "scripts"


class AiVideoStudioTests(unittest.TestCase):
    def test_skill_and_scripts_exist_and_compile(self) -> None:
        self.assertTrue((SKILL_DIR / "SKILL.md").exists())
        for name in ("init_project.py", "build_preview.py", "render.py", "quota_guard.py", "prep_video.py", "produce.py"):
            script = SCRIPTS_DIR / name
            self.assertTrue(script.exists(), f"missing script: {name}")
            res = subprocess.run([sys.executable, "-m", "py_compile", str(script)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)

    def test_no_personal_subscription_hardcodes(self) -> None:
        forbidden = ("$40", "Google AI Ultra", "Google Developer Program", "信用卡", "~/Workspace")
        targets = [SKILL_DIR / "SKILL.md", *sorted(SCRIPTS_DIR.glob("*.py"))]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(token, text, f"{path.relative_to(ROOT)} 包含个人订阅/环境硬编码: {token!r}")

    def test_render_enforces_yuv420p_and_faststart(self) -> None:
        content = (SCRIPTS_DIR / "render.py").read_text(encoding="utf-8")
        self.assertIn('"-pix_fmt", "yuv420p"', content)
        self.assertIn('"-movflags", "+faststart"', content)

    def test_init_preview_and_quota_guard_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "demo-film"
            res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_project.py"),
                    "--dir", str(proj),
                    "--name", "DEMO_FILM",
                    "--usd-limit", "15",
                    "--credits-limit", "300",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("DEMO_FILM", res.stdout)
            self.assertTrue((proj / "storyboard.json").exists())
            self.assertTrue((proj / "budget.json").exists())
            for sub in ("assets/refs", "assets/images", "assets/videos", "assets/audio", "output"):
                self.assertTrue((proj / sub).is_dir())

            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "build_preview.py"), "--project-dir", str(proj)],
                capture_output=True,
                text=True,
                check=True,
            )
            preview_html = (proj / "preview.html").read_text(encoding="utf-8")
            self.assertIn("DEMO_FILM", preview_html)
            self.assertIn("copyPrompt", preview_html)

            pass_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "quota_guard.py"),
                    "--project-dir", str(proj),
                    "check",
                    "--account", "api_usd",
                    "--estimated", "10.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(pass_res.returncode, 0, pass_res.stderr)

            abort_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "quota_guard.py"),
                    "--project-dir", str(proj),
                    "check",
                    "--account", "api_usd",
                    "--estimated", "20.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(abort_res.returncode, 2)

            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "quota_guard.py"),
                    "--project-dir", str(proj),
                    "record",
                    "--account", "subscription_credits",
                    "--cost", "45",
                    "--note", "test run",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            budget = json.loads((proj / "budget.json").read_text(encoding="utf-8"))
            sub_acct = next(a for a in budget["accounts"] if a["id"] == "subscription_credits")
            self.assertEqual(sub_acct["spent_in_project"], 45.0)

    def test_prep_video_and_produce_helpers(self) -> None:
        sys.path.insert(0, str(SCRIPTS_DIR))
        try:
            import prep_video
            import produce
        finally:
            sys.path.pop(0)

        cmd_strip = prep_video.build_ffmpeg_cmd(
            Path("in.mp4"), Path("out.mp4"), 0.0, 10.0, 24, "1280x720", strip_audio=True
        )
        self.assertIn("-an", cmd_strip)
        self.assertIn("yuv420p", cmd_strip)

        cmd_keep = prep_video.build_ffmpeg_cmd(
            Path("in.mp4"), Path("out.mp4"), 0.0, 10.0, 24, "1280x720", strip_audio=False
        )
        self.assertNotIn("-an", cmd_keep)
        self.assertIn("aac", cmd_keep)

        fake_key = "AIza" + "X" * 30
        fake_aq = "AQ." + "Y" * 24
        raw = f"Error calling https://example.com/v1?key={fake_key} with {fake_aq} and Bearer abc.def"
        cleaned = produce.sanitize_error(raw, env_key=fake_key)
        self.assertNotIn(fake_key, cleaned)
        self.assertNotIn(fake_aq, cleaned)
        self.assertIn("[REDACTED", cleaned)

        html_err = "<!DOCTYPE html><html><head><title>502 Bad Gateway</title></head><body>" + "x" * 1000 + "</body></html>"
        self.assertEqual(produce.sanitize_error(html_err), "HTTP Error Response: 502 Bad Gateway")

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            cmd, out_path = produce.build_cli_command(
                {
                    "type": "video",
                    "prompt": "Slow dolly in",
                    "output": "assets/videos/shot_01.mp4",
                    "inputs": ["assets/refs/hero.png"],
                    "resolution": "360p",
                },
                proj,
                dry_run=True,
            )
            self.assertEqual(out_path, proj / "assets/videos/shot_01.mp4")
            self.assertIn("gemini-omni-1.2-flash", cmd)
            self.assertIn("360p", cmd)
            self.assertIn("--dry-run", cmd)


if __name__ == "__main__":
    unittest.main()
