import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "ai-painted-studio"

MANIFEST_PATHS = [
    ROOT / "plugin.json",
    ROOT / ".claude-plugin" / "plugin.json",
    ROOT / ".claude-plugin" / "marketplace.json",
    ROOT / ".cursor-plugin" / "plugin.json",
    ROOT / ".codex-plugin" / "plugin.json",
    ROOT / ".agents" / "plugins" / "marketplace.json",
]

REQUIRED_FILES = [
    "SKILL.md",
    "THIRD_PARTY_NOTICES.md",
    "engine/geometry.js",
    "engine/builder.js",
    "engine/kit.js",
    "engine/renderer.js",
    "engine/player.js",
    "engine/sound.js",
    "guides/scene-api.md",
    "guides/painting-and-motion.md",
    "guides/review-checklist.md",
    "guides/scene-template.js",
    "scripts/package.json",
    "scripts/build.mjs",
    "scripts/render.mjs",
    "scripts/sheet.mjs",
    "scripts/check.mjs",
    "scripts/test-pages.mjs",
]


def parse_frontmatter(skill_md: Path) -> dict[str, str]:
    text = skill_md.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        raise AssertionError(f"{skill_md} missing YAML frontmatter")
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, val = line.split(":", 1)
            fields[key.strip()] = val.strip()
    return fields


class TestAiPaintedStudio(unittest.TestCase):
    def test_required_files_and_frontmatter(self) -> None:
        for rel in REQUIRED_FILES:
            path = SKILL_DIR / rel
            self.assertTrue(path.is_file(), f"Missing required file: {rel}")

        skill_md = SKILL_DIR / "SKILL.md"
        fm = parse_frontmatter(skill_md)
        self.assertEqual(fm.get("name"), "ai-painted-studio")
        desc = fm.get("description", "")
        self.assertTrue(desc, "SKILL.md frontmatter description must not be empty")
        self.assertTrue(
            any(tok in desc for tok in ("不用于", "不适用", "Don't use")),
            "SKILL.md description must include negative routing boundary",
        )

        head = "\n".join(skill_md.read_text(encoding="utf-8").splitlines()[:25])
        self.assertIn("> [!IMPORTANT]", head)

        notices = (SKILL_DIR / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        self.assertIn("MIT License", notices)
        self.assertIn("painted-world", notices.lower())

        pkg = json.loads((SKILL_DIR / "scripts" / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg.get("type"), "module")
        self.assertIn("puppeteer-core", pkg.get("dependencies", {}))

    def test_engine_preserves_film_audio_and_lifecycle_hooks(self) -> None:
        player_js = (SKILL_DIR / "engine" / "player.js").read_text(encoding="utf-8")
        sound_js = (SKILL_DIR / "engine" / "sound.js").read_text(encoding="utf-8")

        for token in ("PW.Film", "PW.play", "dispose", "pause", "resume", "setMuted"):
            self.assertIn(token, player_js, f"engine/player.js missing {token}")
        for token in ("PW.renderSound", "PW.soundTrack"):
            self.assertIn(token, sound_js, f"engine/sound.js missing {token}")

    def test_all_js_and_mjs_pass_node_check(self) -> None:
        node = shutil.which("node")
        self.assertIsNotNone(node, "node executable is required to syntax-check JS/MJS files")
        js_files = sorted(
            p for p in SKILL_DIR.rglob("*")
            if p.is_file() and p.suffix in {".js", ".mjs"} and "node_modules" not in p.parts
        )
        self.assertGreaterEqual(len(js_files), 12, "Expected at least 12 JS/MJS files in ai-painted-studio")
        for path in js_files:
            proc = subprocess.run(
                [node, "--check", str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"node --check failed for {path.relative_to(ROOT)}:\n{proc.stderr}",
            )

    def test_build_mjs_produces_offline_standalone_html(self) -> None:
        node = shutil.which("node")
        self.assertIsNotNone(node, "node executable is required to run build.mjs")
        build_script = SKILL_DIR / "scripts" / "build.mjs"
        template_scene = SKILL_DIR / "guides" / "scene-template.js"

        with tempfile.TemporaryDirectory() as tmpdir:
            out_html = Path(tmpdir) / "scene-template.html"
            proc = subprocess.run(
                [node, str(build_script), "--scene", str(template_scene), "--out", str(out_html)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"build.mjs failed:\nstdout={proc.stdout}\nstderr={proc.stderr}",
            )
            self.assertTrue(out_html.is_file(), "build.mjs did not write output HTML")
            html = out_html.read_text(encoding="utf-8")
            self.assertIn("<!DOCTYPE html>", html)
            self.assertIn("PW.play", html)
            self.assertNotRegex(html, r"<script[^>]+src=", "Standalone HTML must not contain external <script src=...>")
            self.assertNotRegex(
                html,
                r"https?://(?:cdn\.|unpkg\.com|jsdelivr\.net|cdnjs\.cloudflare\.com|fonts\.googleapis\.com)",
                "Standalone HTML must not reference external CDNs",
            )

    def test_manifests_register_ai_painted_studio(self) -> None:
        for path in MANIFEST_PATHS:
            raw = path.read_text(encoding="utf-8")
            self.assertIn(
                "ai-painted-studio",
                raw,
                f"Manifest {path.relative_to(ROOT)} does not register ai-painted-studio",
            )

    def test_zero_local_absolute_paths_in_skill(self) -> None:
        local_path_prefix = "/" + "Users/"
        offenders: list[str] = []
        for path in sorted(SKILL_DIR.rglob("*")):
            if not path.is_file() or "node_modules" in path.parts:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if local_path_prefix in text:
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(
            offenders,
            [],
            f"Found hardcoded local absolute paths in ai-painted-studio: {offenders}",
        )


if __name__ == "__main__":
    unittest.main()
