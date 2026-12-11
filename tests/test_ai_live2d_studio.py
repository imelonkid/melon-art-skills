import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "ai-live2d-studio"
SCRIPTS_DIR = SKILL_DIR / "scripts"

HAS_PIL_NUMPY = (
    importlib.util.find_spec("PIL") is not None
    and importlib.util.find_spec("numpy") is not None
)
HAS_WATCHDOG = importlib.util.find_spec("watchdog") is not None


class AiLive2dStudioTests(unittest.TestCase):
    def test_skill_and_scripts_exist_executable_and_compile(self) -> None:
        skill_md = SKILL_DIR / "SKILL.md"
        self.assertTrue(skill_md.is_file(), "missing SKILL.md")
        text = skill_md.read_text(encoding="utf-8")

        m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
        self.assertIsNotNone(m, "SKILL.md missing YAML frontmatter")
        fm_text = m.group(1)
        self.assertIn("name: ai-live2d-studio", fm_text)
        for peer in ("ai-image-studio", "ai-video-studio", "ai-relight-studio"):
            self.assertIn(peer, fm_text, f"frontmatter description missing negative routing to {peer}")
        self.assertIn("> [!IMPORTANT]", "\n".join(text.splitlines()[:25]))

        for name in ("templates.py", "init_live2d_project.py", "split_pipeline.py"):
            script = SCRIPTS_DIR / name
            self.assertTrue(script.is_file(), f"missing script: {name}")
            res = subprocess.run(
                [sys.executable, "-m", "py_compile", str(script)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

        for cli in ("init_live2d_project.py", "split_pipeline.py"):
            self.assertTrue(
                os.access(SCRIPTS_DIR / cli, os.X_OK),
                f"script should be executable (chmod +x): {cli}",
            )

    def test_no_personal_subscription_or_path_hardcodes(self) -> None:
        forbidden = (
            "$40",
            "Ultra",
            "Google Developer Program",
            "信用卡",
            "~/Workspace",
        )
        targets = [SKILL_DIR / "SKILL.md", *sorted(SCRIPTS_DIR.glob("*.py"))]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(
                    token,
                    text,
                    f"{path.relative_to(ROOT)} 包含个人订阅/路径硬编码: {token!r}",
                )
            self.assertIsNone(
                re.search(r"/Users/[A-Za-z0-9._-]+", text),
                f"{path.relative_to(ROOT)} 包含个人绝对路径",
            )

    def test_init_live2d_project_standard_and_pro(self) -> None:
        cases = [
            ("standard", 15, "alice", "蓝色双马尾、黑色百褶裙"),
            ("pro", 31, "serena", "白色宽袖长袍、金色发簪"),
        ]
        for preset, expected_layers, char_name, notes in cases:
            with self.subTest(preset=preset), tempfile.TemporaryDirectory() as tmp:
                proj = Path(tmp) / f"proj-{preset}"
                res = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPTS_DIR / "init_live2d_project.py"),
                        "--dir", str(proj),
                        "--name", char_name,
                        "--preset", preset,
                        "--notes", notes,
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertIn(char_name, res.stdout)
                self.assertIn(preset, res.stdout)

                for sub in ("input", "priors", "prompts", "raw_layers", "clean_layers", "output"):
                    self.assertTrue((proj / sub).is_dir(), f"missing directory: {sub}")

                md_path = proj / "prompts" / "prompts.md"
                json_path = proj / "prompts" / "prompts.json"
                self.assertTrue(md_path.is_file())
                self.assertTrue(json_path.is_file())

                bundle = json.loads(json_path.read_text(encoding="utf-8"))
                self.assertEqual(bundle["character"], char_name)
                self.assertEqual(bundle["preset"], preset)
                self.assertEqual(bundle["notes"], notes)
                self.assertEqual(len(bundle["priors"]), 4)
                self.assertEqual([p["id"] for p in bundle["priors"]], ["clay", "part_seg", "depth", "normals"])
                self.assertEqual(len(bundle["layers"]), expected_layers)
                self.assertIn(notes, bundle["layers"][0]["prompt"])
                self.assertIn("#00FF00", bundle["layers"][0]["prompt"])

                md_text = md_path.read_text(encoding="utf-8")
                self.assertIn(char_name, md_text)
                self.assertIn(notes, md_text)
                self.assertIn("Stage 0", md_text)
                self.assertIn("Stage 1", md_text)

    def test_lookup_layer_group(self) -> None:
        sys.path.insert(0, str(SCRIPTS_DIR))
        try:
            import templates
        finally:
            sys.path.pop(0)

        self.assertEqual(len(templates.STANDARD_LAYERS), 15)
        self.assertEqual(len(templates.PRO_LAYERS), 31)
        self.assertEqual(templates.lookup_layer_group("01_back_hair_core"), "01_Back_Hair")
        self.assertEqual(templates.lookup_layer_group("03_neck_chest_skin"), "02_Body_Torso")
        self.assertEqual(templates.lookup_layer_group("05_neck_chest_skin"), "02_Torso_Foundation")
        self.assertEqual(templates.lookup_layer_group("12_eyes_sclera_iris"), "05_Eyes")
        self.assertEqual(templates.lookup_layer_group("15_headwear_accessories"), "06_Front_Hair_Acc")
        self.assertEqual(templates.lookup_layer_group("18_sclera"), "06_Eyes")
        self.assertEqual(templates.lookup_layer_group("25_hair_crown"), "07_Front_Hair")
        self.assertEqual(templates.lookup_layer_group("31_accessories"), "08_Headwear_Acc")
        self.assertEqual(templates.lookup_layer_group("custom_ribbon"), "08_Headwear_Acc")
        self.assertEqual(templates.lookup_layer_group("mystery_prop"), "99_Custom_Layers")

    def test_split_pipeline_help_and_status_stdlib_only(self) -> None:
        help_res = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "split_pipeline.py"), "--help"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("--project-dir", help_res.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "status-demo"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_live2d_project.py"),
                    "--dir", str(proj),
                    "--name", "luna",
                    "--preset", "standard",
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            # Both `--project-dir <dir> status` and `status --project-dir <dir>` work
            res_before = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "split_pipeline.py"), "--project-dir", str(proj), "status"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("Character : luna", res_before.stdout)
            self.assertIn("Preset    : standard (15 layers)", res_before.stdout)
            self.assertIn("Raw layers: 0 / 15 file(s)", res_before.stdout)

            res_after = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "split_pipeline.py"), "status", "--project-dir", str(proj)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(res_before.stdout, res_after.stdout)

            if not HAS_WATCHDOG:
                watch_res = subprocess.run(
                    [sys.executable, str(SCRIPTS_DIR / "split_pipeline.py"), "--project-dir", str(proj), "watch"],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(watch_res.returncode, 3)
                self.assertIn("watchdog", watch_res.stderr.lower())

            # Simulate missing numpy/PIL in a clean subprocess to guarantee lazy imports + exit code 3
            block_code = (
                "import sys; sys.modules['numpy'] = None; sys.modules['PIL'] = None; "
                f"sys.path.insert(0, {str(SCRIPTS_DIR)!r}); "
                "import split_pipeline; "
                f"rc_s = split_pipeline.main(['--project-dir', {str(proj)!r}, 'status']); "
                f"rc_p = split_pipeline.main(['--project-dir', {str(proj)!r}, 'process']); "
                "assert rc_s == 0 and rc_p == 3, (rc_s, rc_p)"
            )
            dep_res = subprocess.run(
                [sys.executable, "-c", block_code],
                capture_output=True,
                text=True,
            )
            self.assertEqual(dep_res.returncode, 0, dep_res.stderr)
            self.assertIn("pip install", dep_res.stderr)

    @unittest.skipUnless(HAS_PIL_NUMPY, "PIL and numpy required for green-screen keying tests")
    def test_remove_green_screen_and_end_to_end_process(self) -> None:
        import numpy as np
        from PIL import Image

        sys.path.insert(0, str(SCRIPTS_DIR))
        try:
            import split_pipeline
        finally:
            sys.path.pop(0)

        # 1. Synthetic #00FF00 green screen with warm-red foreground block in center
        img = Image.new("RGB", (64, 64), (0, 255, 0))
        for y in range(16, 48):
            for x in range(16, 48):
                img.putpixel((x, y), (220, 80, 90))

        cleaned = split_pipeline.remove_green_screen(img)
        arr = np.asarray(cleaned)
        self.assertEqual(cleaned.mode, "RGBA")
        # Corners (#00FF00) must be fully transparent
        self.assertEqual(int(arr[0, 0, 3]), 0)
        self.assertEqual(int(arr[63, 63, 3]), 0)
        # Center foreground must remain opaque and preserve RGB values
        self.assertEqual(int(arr[32, 32, 3]), 255)
        self.assertGreater(int(arr[32, 32, 0]), 200)
        self.assertLess(int(arr[32, 32, 1]), 100)

        # 2. Existing-alpha preservation (>5% transparent pixels skips chroma-key)
        rgba_in = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        for y in range(20, 44):
            for x in range(20, 44):
                rgba_in.putpixel((x, y), (40, 210, 60, 255))
        preserved = split_pipeline.remove_green_screen(rgba_in, force_chroma=False)
        p_arr = np.asarray(preserved)
        self.assertEqual(int(p_arr[0, 0, 3]), 0)
        self.assertEqual(int(p_arr[32, 32, 3]), 255)
        self.assertEqual(int(p_arr[32, 32, 1]), 210)

        # 3. End-to-end process subcommand with reference + green-screen raw layer
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "e2e-char"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_live2d_project.py"),
                    "--dir", str(proj),
                    "--name", "mira",
                    "--preset", "standard",
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            # Reference character image (transparent bg with same red block)
            ref = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            for y in range(16, 48):
                for x in range(16, 48):
                    ref.putpixel((x, y), (220, 80, 90, 255))
            ref.save(proj / "input" / "character.png", format="PNG")

            # Raw layer saved at different size (128x128) on #00FF00 to also test alignment
            raw_layer = img.resize((128, 128), Image.Resampling.NEAREST)
            raw_layer.save(proj / "raw_layers" / "01_back_hair_core.png", format="PNG")

            proc_res = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "split_pipeline.py"), "--project-dir", str(proj), "process"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("[ALIGN]", proc_res.stdout)
            self.assertIn("[PACK]", proc_res.stdout)

            clean_layer = proj / "clean_layers" / "01_back_hair_core.png"
            self.assertTrue(clean_layer.is_file())
            with Image.open(clean_layer) as cl_im:
                self.assertEqual(cl_im.size, (64, 64))

            self.assertTrue((proj / "output" / "preview_composite.png").is_file())
            self.assertTrue((proj / "output" / "qa_audit.png").is_file())
            manifest = json.loads((proj / "output" / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["character"], "mira")
            self.assertEqual(manifest["canvas"], [64, 64])
            self.assertEqual(manifest["layer_count"], 1)
            self.assertEqual(manifest["groups"][0]["group"], "01_Back_Hair")
            self.assertGreater(manifest["qa"]["silhouette_iou"], 0.95)
            self.assertLess(manifest["qa"]["mae"], 5.0)


if __name__ == "__main__":
    unittest.main()
