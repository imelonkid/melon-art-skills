import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "ai-relight-studio"
SCRIPTS_DIR = SKILL_DIR / "scripts"


def make_tiny_png(rgb: tuple[int, int, int] = (128, 128, 255)) -> bytes:
    """Generate a valid minimal 1x1 RGB PNG using Python stdlib only."""
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    raw_scanline = b"\x00" + bytes(rgb)
    idat = zlib.compress(raw_scanline)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class AiRelightStudioTests(unittest.TestCase):
    def test_skill_and_scripts_exist_executable_and_compile(self) -> None:
        skill_md = SKILL_DIR / "SKILL.md"
        self.assertTrue(skill_md.is_file(), "missing SKILL.md")
        text = skill_md.read_text(encoding="utf-8")

        m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
        self.assertIsNotNone(m, "SKILL.md 缺少 YAML frontmatter")
        fm = m.group(1)
        self.assertIn("name: ai-relight-studio", fm)
        for peer in ("ai-image-studio", "ai-video-studio", "ai-live2d-studio"):
            self.assertIn(peer, fm, f"frontmatter 缺少负向边界路由: {peer}")
        self.assertIn("> [!IMPORTANT]", "\n".join(text.splitlines()[:25]))

        for name in ("init_relight_project.py", "build_relight_viewer.py"):
            script = SCRIPTS_DIR / name
            self.assertTrue(script.is_file(), f"missing script: {name}")
            self.assertTrue(os.access(script, os.X_OK), f"script is not executable (chmod +x): {name}")
            res = subprocess.run([sys.executable, "-m", "py_compile", str(script)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)

    def test_no_personal_hardcodes(self) -> None:
        forbidden = ("$40", "Ultra", "Google Developer Program", "信用卡", "~/Workspace")
        targets = [SKILL_DIR / "SKILL.md", *sorted(SCRIPTS_DIR.glob("*.py"))]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(token, text, f"{path.relative_to(ROOT)} 包含个人订阅/环境硬编码: {token!r}")

    def test_init_and_build_viewer_external_and_inline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "study-relight"
            scene = "Moonlit stone library with foreground carved desk and midground brass globe"

            init_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_relight_project.py"),
                    "--dir", str(proj),
                    "--name", "STUDY_RELIGHT",
                    "--scene", scene,
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("STUDY_RELIGHT", init_res.stdout)
            self.assertTrue((proj / "maps").is_dir())
            self.assertTrue((proj / "output").is_dir())
            self.assertTrue((proj / "relight.json").is_file())
            self.assertTrue((proj / "prompts.md").is_file())
            self.assertTrue((proj / "prompts.json").is_file())

            cfg = json.loads((proj / "relight.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["project"], "STUDY_RELIGHT")
            self.assertEqual(cfg["scene"], scene)

            prompts_data = json.loads((proj / "prompts.json").read_text(encoding="utf-8"))
            self.assertIn(scene, prompts_data["prompts"]["albedo"]["prompt"])
            self.assertIn("flat shadowless", prompts_data["prompts"]["albedo"]["prompt"])
            self.assertIn("1:1 pixel-aligned", prompts_data["prompts"]["depth"]["prompt"])
            self.assertIn("tangent-space normal map", prompts_data["prompts"]["normal"]["prompt"])

            # Create synthetic 1x1 PNG maps
            (proj / "maps" / "albedo.png").write_bytes(make_tiny_png((200, 175, 140)))
            (proj / "maps" / "depth.png").write_bytes(make_tiny_png((180, 180, 180)))
            (proj / "maps" / "normal.png").write_bytes(make_tiny_png((128, 128, 255)))

            # 1) External-relative mode (default)
            ext_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "build_relight_viewer.py"),
                    "--project-dir", str(proj),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("external-relative", ext_res.stdout)
            viewer_path = proj / "output" / "relight_viewer.html"
            self.assertTrue(viewer_path.is_file())
            ext_html = viewer_path.read_text(encoding="utf-8")

            self.assertIn("STUDY_RELIGHT", ext_html)
            self.assertIn("../maps/albedo.png", ext_html)
            self.assertIn("../maps/depth.png", ext_html)
            self.assertIn("../maps/normal.png", ext_html)
            self.assertIn("float ign(vec2 p)", ext_html)
            self.assertIn("uUseIgn", ext_html)
            self.assertIn("uFlipX", ext_html)
            self.assertIn("uFlipY", ext_html)
            self.assertIn("clip-path", ext_html)
            self.assertNotIn("data:image/png;base64,", ext_html)

            # 2) Inline Base64 zero-CORS mode
            inline_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "build_relight_viewer.py"),
                    "--project-dir", str(proj),
                    "--inline",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("inline-base64", inline_res.stdout)
            inline_html = viewer_path.read_text(encoding="utf-8")
            self.assertGreaterEqual(inline_html.count("data:image/png;base64,"), 3)
            self.assertIn("float ign(vec2 p)", inline_html)
            self.assertIn("uFlipX", inline_html)
            self.assertIn("uFlipY", inline_html)
            self.assertNotIn("../maps/albedo.png", inline_html)

    def test_auto_detects_mixed_extensions_and_errors_on_missing_maps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "mixed-ext"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_relight_project.py"),
                    "--dir", str(proj),
                    "--name", "MIXED_EXT",
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            # Missing maps should fail cleanly with exit code 1
            missing_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "build_relight_viewer.py"),
                    "--project-dir", str(proj),
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(missing_res.returncode, 0)
            self.assertIn("maps/albedo", missing_res.stderr)

            # Auto-detect .webp / .jpg / .png
            (proj / "maps" / "albedo.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBP")
            (proj / "maps" / "depth.jpg").write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF")
            (proj / "maps" / "normal.png").write_bytes(make_tiny_png((128, 128, 255)))

            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "build_relight_viewer.py"),
                    "--project-dir", str(proj),
                    "--inline",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            html_out = (proj / "output" / "relight_viewer.html").read_text(encoding="utf-8")
            self.assertIn("data:image/webp;base64,", html_out)
            self.assertIn("data:image/jpeg;base64,", html_out)
            self.assertIn("data:image/png;base64,", html_out)


if __name__ == "__main__":
    unittest.main()
