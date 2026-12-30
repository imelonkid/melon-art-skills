import importlib.util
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
SKILL_DIR = ROOT / "skills" / "ai-image-studio"
SCRIPTS_DIR = SKILL_DIR / "scripts"
HAS_PIL = importlib.util.find_spec("PIL") is not None


def make_minimal_rgba_png(width: int, height: int, rgba: tuple[int, int, int, int] = (230, 140, 40, 200)) -> bytes:
    """Build a valid minimal RGBA PNG using only Python stdlib (struct + zlib)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA (color_type=6)
    row = b"\x00" + bytes(rgba) * width
    raw = row * height
    idat = zlib.compress(raw)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", idat)
        + chunk(b"IEND", b"")
    )


class AiImageStudioTests(unittest.TestCase):
    def test_skill_frontmatter_guardrails_and_scripts_compile(self) -> None:
        skill_md = SKILL_DIR / "SKILL.md"
        self.assertTrue(skill_md.is_file(), "缺少 skills/ai-image-studio/SKILL.md")

        text = skill_md.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
        self.assertIsNotNone(m, "SKILL.md 缺少 YAML frontmatter")
        fields: dict[str, str] = {}
        for line in m.group(1).splitlines():
            if ":" in line and not line.startswith((" ", "\t")):
                k, v = line.split(":", 1)
                fields[k.strip()] = v.strip()

        self.assertEqual(fields.get("name"), "ai-image-studio")
        desc = fields.get("description", "")
        self.assertTrue(desc, "SKILL.md frontmatter 缺少 description")
        self.assertTrue(
            any(tok in desc for tok in ("不用于", "不适用", "Don't use")),
            "SKILL.md description 缺少负向路由声明",
        )
        head_text = "\n".join(text.splitlines()[:25])
        self.assertIn("> [!IMPORTANT]", head_text, "SKILL.md 顶部 25 行内缺少 > [!IMPORTANT] 强护栏")

        for name in ("init_image_project.py", "prompt_builder.py", "export_assets.py"):
            script = SCRIPTS_DIR / name
            self.assertTrue(script.is_file(), f"缺少脚本: {name}")
            self.assertTrue(os.access(script, os.X_OK), f"脚本未设置可执行权限 (+x): {name}")
            res = subprocess.run([sys.executable, "-m", "py_compile", str(script)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)

    def test_no_personal_hardcodes(self) -> None:
        forbidden = ("$40", "Ultra", "Google Developer Program", "信用卡", "~/Workspace")
        targets = [SKILL_DIR / "SKILL.md", *sorted(SCRIPTS_DIR.glob("*.py"))]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(token, text, f"{path.relative_to(ROOT)} 包含个人订阅/环境硬编码: {token!r}")

    def test_init_image_project_all_presets(self) -> None:
        expected_item_counts = {
            "single": 1,
            "turnaround": 2,
            "mascot": 1,
            "icon_pack": 2,
        }
        with tempfile.TemporaryDirectory() as tmp:
            for preset, count in expected_item_counts.items():
                proj = Path(tmp) / f"proj-{preset}"
                res = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPTS_DIR / "init_image_project.py"),
                        "--dir", str(proj),
                        "--name", f"DEMO_{preset.upper()}",
                        "--preset", preset,
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertIn(f"DEMO_{preset.upper()}", res.stdout)
                for sub in ("assets/refs", "assets/raw", "assets/exports"):
                    self.assertTrue((proj / sub).is_dir(), f"{preset} 缺少子目录 {sub}")

                brief_path = proj / "brief.json"
                self.assertTrue(brief_path.is_file())
                brief = json.loads(brief_path.read_text(encoding="utf-8"))
                self.assertEqual(brief["preset"], preset)
                self.assertEqual(len(brief["items"]), count)
                self.assertIn("style_guide", brief)
                self.assertIn("art_style", brief["style_guide"])

            # Without --force, existing brief.json should not be overwritten
            single_proj = Path(tmp) / "proj-single"
            custom_brief = single_proj / "brief.json"
            custom_brief.write_text('{"project": "KEEP_ME", "items": []}\n', encoding="utf-8")
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_image_project.py"),
                    "--dir", str(single_proj),
                    "--name", "OVERWRITE_ATTEMPT",
                    "--preset", "single",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(json.loads(custom_brief.read_text(encoding="utf-8"))["project"], "KEEP_ME")

            # With --force, existing brief.json should be replaced
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_image_project.py"),
                    "--dir", str(single_proj),
                    "--name", "FORCED_NAME",
                    "--preset", "mascot",
                    "--force",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            forced = json.loads(custom_brief.read_text(encoding="utf-8"))
            self.assertEqual(forced["project"], "FORCED_NAME")
            self.assertEqual(forced["preset"], "mascot")

    def test_prompt_builder_compiles_subjects_and_style_guide(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "char-pack"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_image_project.py"),
                    "--dir", str(proj),
                    "--name", "FOXY_CHAR",
                    "--preset", "turnaround",
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            brief_path = proj / "brief.json"
            brief = json.loads(brief_path.read_text(encoding="utf-8"))
            brief["subjects"] = [
                {"name": "Milo", "anchor": "amber fox with cobalt scarf and brass goggles"},
                "Prop: tiny leather sketchbook",
            ]
            brief["style_guide"]["art_style"] = "warm watercolor ink illustration"
            brief["style_guide"]["color_palette"] = "amber, cobalt blue, parchment cream"
            brief["style_guide"]["lighting"] = "neutral studio softbox"
            brief["style_guide"]["prompt_suffix"] = "crisp edges, 2K master quality"
            brief["style_guide"]["negative_rules"] = "no watermark, no extra limbs"
            brief_path.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")

            res = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "prompt_builder.py"), "--project-dir", str(proj)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("Compiled 2 prompt(s)", res.stdout)

            prompts_md = (proj / "prompts.md").read_text(encoding="utf-8")
            jobs = json.loads((proj / "jobs.json").read_text(encoding="utf-8"))

            self.assertEqual(len(jobs), 2)
            self.assertEqual(jobs[0]["id"], "char_anchor")
            self.assertEqual(jobs[1]["id"], "char_turnaround")
            self.assertEqual(jobs[1]["inputs"], ["assets/refs/char_anchor.png"])

            for job in jobs:
                p = job["prompt"]
                self.assertIn("Consistent anchors:", p)
                self.assertIn("Milo: amber fox with cobalt scarf and brass goggles", p)
                self.assertIn("Prop: tiny leather sketchbook", p)
                self.assertIn("Art style: warm watercolor ink illustration.", p)
                self.assertIn("Color palette: amber, cobalt blue, parchment cream.", p)
                self.assertIn("Lighting: neutral studio softbox.", p)
                self.assertIn("crisp edges, 2K master quality.", p)
                self.assertIn("Avoid: no watermark, no extra limbs.", p)

            self.assertIn("Character turnaround reference sheet", jobs[1]["prompt"])
            self.assertIn("FOXY_CHAR", prompts_md)
            self.assertIn("`assets/refs/char_anchor.png`", prompts_md)

            # Missing brief.json should exit cleanly with code 2
            empty_dir = Path(tmp) / "empty-dir"
            empty_dir.mkdir()
            err_res = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "prompt_builder.py"), "--project-dir", str(empty_dir)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(err_res.returncode, 2)
            self.assertIn("[ERROR]", err_res.stderr)

    def test_export_assets_inspect_and_contact_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "mascot-demo"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_image_project.py"),
                    "--dir", str(proj),
                    "--name", "MASCOT_DEMO",
                    "--preset", "mascot",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "prompt_builder.py"), "--project-dir", str(proj)],
                capture_output=True,
                text=True,
                check=True,
            )

            png_path = proj / "assets/raw/mascot_main.png"
            png_path.write_bytes(make_minimal_rgba_png(64, 32))

            # Pure-stdlib PNG probe fallback check
            sys.path.insert(0, str(SCRIPTS_DIR))
            try:
                import export_assets  # type: ignore

                basic = export_assets._probe_png_basic(png_path)
                self.assertEqual(basic, {"width": 64, "height": 32, "has_alpha": True})
            finally:
                sys.path.pop(0)

            inspect_res = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "export_assets.py"), "--project-dir", str(proj), "inspect"],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(inspect_res.stdout)
            self.assertEqual(payload["count"], 1)
            img = payload["images"][0]
            self.assertEqual(img["rel_path"], "assets/raw/mascot_main.png")
            self.assertEqual(img["width"], 64)
            self.assertEqual(img["height"], 32)
            self.assertTrue(img["has_alpha"])
            self.assertEqual(img["format"], "png")
            self.assertGreater(img["size_bytes"], 0)

            cs_res = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "export_assets.py"), "--project-dir", str(proj), "contact-sheet"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("contact_sheet.html", cs_res.stdout)
            html_text = (proj / "contact_sheet.html").read_text(encoding="utf-8")
            self.assertIn("MASCOT_DEMO", html_text)
            for mode in ("quarter", "gray", "checker"):
                self.assertIn(f'data-mode="{mode}"', html_text)
            self.assertNotIn('<details class="comparison">', html_text)
            self.assertIn("body.checker .stage", html_text)
            self.assertIn('<article class="card">', html_text)
            self.assertIn('src="assets/raw/mascot_main.png"', html_text)
            self.assertIn("64×32", html_text)
            self.assertIn("copyPrompt", html_text)

            # Non-existent project dir should fail cleanly with exit code 2
            bad_res = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "export_assets.py"), "--project-dir", str(Path(tmp) / "nope"), "inspect"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(bad_res.returncode, 2)
            self.assertIn("[ERROR]", bad_res.stderr)

    def test_export_help_displays_preview_scale(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "export_assets.py"), "--help"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("25%", result.stdout)

    def test_contact_sheet_comparison_only_lists_existing_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            items = [
                {"id": "missing", "output": "missing.png"},
                {"id": "base", "title": "A & <B>", "output": "a.png"},
                {"id": "mask", "output": "b.png"},
            ]
            (proj / "brief.json").write_text(json.dumps({"items": items}), encoding="utf-8")
            for name in ("a.png", "b.png"):
                (proj / name).write_bytes(make_minimal_rgba_png(80, 40))
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "export_assets.py"), "--project-dir", tmp, "contact-sheet"],
                capture_output=True, check=True,
            )
            page = (proj / "contact_sheet.html").read_text(encoding="utf-8")
            choices = re.findall(r'<option value="(\d+)">([^<]+)</option>', page)
            self.assertEqual(choices, [("0", "#02 A &amp; &lt;B&gt;"), ("1", "#03 mask")] * 2)
            self.assertIn('<code>missing.png</code>', page)

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Optional Playwright browser checks")
    def test_contact_sheet_browser_controls(self) -> None:
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            if not Path(pw.chromium.executable_path).is_file():
                self.skipTest("Chromium is not installed")
            proj = Path(tmp)
            items = [{"id": name, "output": name + ".png"} for name in ("base", "mask", "wide")]
            (proj / "brief.json").write_text(json.dumps({"items": items}), encoding="utf-8")
            for item, width in zip(items, (1024, 1024, 2048)):
                (proj / item["output"]).write_bytes(make_minimal_rgba_png(width, 820))
            subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "export_assets.py"), "--project-dir", tmp, "contact-sheet"],
                capture_output=True, check=True,
            )
            browser = pw.chromium.launch(channel="chromium")
            page = browser.new_page(viewport={"width": 390, "height": 844})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto((proj / "contact_sheet.html").as_uri())
            for mode in ("quarter", "gray", "checker"):
                page.click(f"[data-mode={mode}]")
            page.set_viewport_size({"width": 1200, "height": 800})
            self.assertTrue(page.locator(".card .stage").last.evaluate("e => e.scrollWidth === e.clientWidth"))
            page.set_viewport_size({"width": 390, "height": 844})
            page.click("summary")
            page.fill("#opacity", "37")
            layers = page.locator("#pair img")
            self.assertEqual(layers.count(), 2)
            self.assertEqual(layers.first.bounding_box(), layers.last.bounding_box())
            self.assertEqual(layers.last.evaluate(
                "e => [e.width, e.height, getComputedStyle(e).filter, getComputedStyle(e).opacity]"
            ), [256, 205, "grayscale(1)", "0.37"])
            page.click("[data-mode=quarter]")
            self.assertEqual(layers.first.evaluate("e => e.width"), 1024)
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
            page.select_option("#overlay", "2")
            self.assertIn("尺寸不一致", page.inner_text("#alignment"))
            self.assertTrue(page.is_hidden("#pair"))
            page.select_option("#overlay", "0")
            self.assertTrue(page.is_disabled("#opacity"))
            self.assertEqual(errors, [])
            browser.close()

    @unittest.skipUnless(HAS_PIL, "Pillow (PIL) is not installed")
    def test_export_assets_webp_and_favicon_with_pillow(self) -> None:
        from PIL import Image  # type: ignore

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "export-demo"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "init_image_project.py"),
                    "--dir", str(proj),
                    "--name", "EXPORT_DEMO",
                    "--preset", "mascot",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            src_png = proj / "assets/raw/mascot_main.png"
            src_png.write_bytes(make_minimal_rgba_png(200, 120, (210, 115, 25, 220)))

            # WebP batch export with downscaling
            webp_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "export_assets.py"),
                    "--project-dir", str(proj),
                    "webp",
                    "--max-width", "100",
                    "--quality", "80",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("mascot_main.webp", webp_res.stdout)
            out_webp = proj / "assets/exports/mascot_main.webp"
            self.assertTrue(out_webp.is_file())
            with Image.open(out_webp) as im:
                self.assertEqual(im.format, "WEBP")
                self.assertEqual(im.size, (100, 60))
                self.assertIn("A", im.getbands())

            # Invalid quality returns clean exit code 2
            bad_q = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "export_assets.py"),
                    "--project-dir", str(proj),
                    "webp",
                    "--quality", "150",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(bad_q.returncode, 2)

            # Favicon bundle export from non-square RGBA PNG
            fav_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "export_assets.py"),
                    "--project-dir", str(proj),
                    "favicon",
                    "--src", "assets/raw/mascot_main.png",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("Favicon bundle ready", fav_res.stdout)
            fav_dir = proj / "assets/exports/favicon"
            expected_sizes = {
                "favicon-32x32.png": (32, 32, "PNG"),
                "favicon-64x64.png": (64, 64, "PNG"),
                "apple-touch-icon.png": (180, 180, "PNG"),
                "logo.webp": (256, 256, "WEBP"),
            }
            for fname, (w, h, fmt) in expected_sizes.items():
                fpath = fav_dir / fname
                self.assertTrue(fpath.is_file(), f"缺少导出文件: {fname}")
                with Image.open(fpath) as im:
                    self.assertEqual(im.size, (w, h), f"{fname} 尺寸不匹配")
                    self.assertEqual(im.format, fmt, f"{fname} 格式不匹配")
                    self.assertIn("A", im.getbands(), f"{fname} 丢失透明通道")

            ico_path = fav_dir / "favicon.ico"
            self.assertTrue(ico_path.is_file())
            self.assertGreater(ico_path.stat().st_size, 0)
            with Image.open(ico_path) as ico:
                self.assertEqual(ico.format, "ICO")
                self.assertEqual(ico.info.get("sizes"), {(16, 16), (32, 32), (48, 48)})

            # Missing --src returns clean exit code 2
            missing_fav = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "export_assets.py"),
                    "--project-dir", str(proj),
                    "favicon",
                    "--src", "assets/raw/does_not_exist.png",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(missing_fav.returncode, 2)


if __name__ == "__main__":
    unittest.main()
