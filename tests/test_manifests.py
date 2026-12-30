import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")

MANIFEST_PATHS = [
    ROOT / "plugin.json",
    ROOT / ".claude-plugin" / "plugin.json",
    ROOT / ".claude-plugin" / "marketplace.json",
    ROOT / ".cursor-plugin" / "plugin.json",
    ROOT / ".codex-plugin" / "plugin.json",
    ROOT / ".agents" / "plugins" / "marketplace.json",
]


def parse_frontmatter(skill_md: Path) -> dict[str, str]:
    text = skill_md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        raise AssertionError(f"{skill_md} 缺少 YAML frontmatter")
    fields: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            fields[k.strip()] = v.strip()
    return fields


class TestMultiPlatformManifests(unittest.TestCase):
    def test_all_manifests_exist_and_share_identical_semver(self) -> None:
        versions: dict[str, str] = {}
        for path in MANIFEST_PATHS:
            self.assertTrue(path.is_file(), f"缺少 manifest 文件: {path.relative_to(ROOT)}")
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data.get("name"), "melon-art-skills", f"{path.relative_to(ROOT)} name 必须为 melon-art-skills")

            rel = str(path.relative_to(ROOT))
            if "version" in data:
                versions[f"{rel}:version"] = data["version"]
            if "metadata" in data and isinstance(data["metadata"], dict) and "version" in data["metadata"]:
                versions[f"{rel}:metadata.version"] = data["metadata"]["version"]
            if "plugins" in data and isinstance(data["plugins"], list):
                self.assertTrue(data["plugins"], f"{rel} plugins 列表不能为空")
                for idx, entry in enumerate(data["plugins"]):
                    self.assertIn("version", entry, f"{rel} plugins[{idx}] 缺少 version")
                    versions[f"{rel}:plugins[{idx}].version"] = entry["version"]

        self.assertGreaterEqual(len(versions), 7, "应至少校验 7 处 version 字段")
        for loc, ver in versions.items():
            self.assertRegex(ver, SEMVER_RE, f"{loc} 不是合法 semver: {ver!r}")
        self.assertEqual(
            len(set(versions.values())),
            1,
            f"多平台 manifest 的 version 不一致: {versions}",
        )

    def test_manifest_skill_and_source_pointers(self) -> None:
        for rel in (".cursor-plugin/plugin.json", ".codex-plugin/plugin.json"):
            data = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            self.assertEqual(data.get("skills"), "./skills", f"{rel} 必须显式指向 ./skills")

        claude_mkt = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(claude_mkt["plugins"][0].get("source"), "./")

        agents_mkt = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(agents_mkt["plugins"][0].get("source"), {"source": "local", "path": "./"})

    def test_skills_inventory_synced_with_readme(self) -> None:
        skill_dirs = sorted(
            p.name for p in (ROOT / "skills").iterdir() if p.is_dir() and not p.name.startswith(".")
        )
        self.assertTrue(skill_dirs, "skills/ 目录不能为空")

        readme_en_path = ROOT / "README.md"
        readme_zh_path = ROOT / "README.zh-CN.md"
        self.assertTrue(readme_en_path.is_file(), "缺少默认英文 README.md")
        self.assertTrue(readme_zh_path.is_file(), "缺少简体中文 README.zh-CN.md")

        readme_en = readme_en_path.read_text(encoding="utf-8")
        readme_zh = readme_zh_path.read_text(encoding="utf-8")

        self.assertIn("(README.zh-CN.md)", readme_en, "README.md 顶部缺少指向 README.zh-CN.md 的语言切换链接")
        self.assertIn("(README.md)", readme_zh, "README.zh-CN.md 顶部缺少指向 README.md 的语言切换链接")

        self.assertIn("assets/video-pipeline-pulse.svg", readme_en, "README.md 缺少英文流程图引用")
        self.assertIn("assets/video-pipeline-pulse.zh-CN.svg", readme_zh, "README.zh-CN.md 缺少中文流程图引用")
        self.assertTrue((ROOT / "assets" / "video-pipeline-pulse.svg").is_file(), "缺少英文流程图 SVG")
        self.assertTrue((ROOT / "assets" / "video-pipeline-pulse.zh-CN.svg").is_file(), "缺少中文流程图 SVG")

        for label, content in (("README.md", readme_en), ("README.zh-CN.md", readme_zh)):
            self.assertNotIn("docs/MAINTAINING.md", content, f"公开 {label} 禁止引用内部 docs/MAINTAINING.md")

        for name in skill_dirs:
            skill_md = ROOT / "skills" / name / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"缺少 {skill_md.relative_to(ROOT)}")
            fm = parse_frontmatter(skill_md)
            self.assertEqual(fm.get("name"), name, f"{skill_md.relative_to(ROOT)} frontmatter name 与目录名不一致")
            desc = fm.get("description", "")
            self.assertNotRegex(desc, r"[<>]", f"{skill_md.relative_to(ROOT)} description 不能含尖括号")
            self.assertTrue(desc, f"{skill_md.relative_to(ROOT)} 缺少 description")
            self.assertTrue(
                any(token in desc for token in ("不用于", "不适用", "Don't use")),
                f"{skill_md.relative_to(ROOT)} description 缺少负向边界路由（如「不用于……，改用 ……」）",
            )
            head_text = "\n".join(skill_md.read_text(encoding="utf-8").splitlines()[:25])
            self.assertIn(
                "> [!IMPORTANT]",
                head_text,
                f"{skill_md.relative_to(ROOT)} 顶部缺少 > [!IMPORTANT] 强护栏区块",
            )
            self.assertIn(f"skills/{name}/SKILL.md", readme_en, f"README.md 缺少 {name} 链接")
            self.assertIn(f"skills/{name}/SKILL.md", readme_zh, f"README.zh-CN.md 缺少 {name} 链接")


if __name__ == "__main__":
    unittest.main()
