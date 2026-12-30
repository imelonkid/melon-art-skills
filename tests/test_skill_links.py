"""Offline checks for Markdown destinations shipped with each standalone skill."""
import os
import re
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def check_links(skill: Path):
    for folder, dirs, files in os.walk(skill):
        dirs[:] = [d for d in dirs if d not in {"node_modules", ".venv", ".git"}]
        for name in files:
            if not name.endswith(".md"):
                continue
            doc = Path(folder) / name
            fence = None
            for number, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
                marker = line.lstrip()[:3]
                if marker in ("~~~", "```"):
                    if not fence:
                        fence = marker
                    elif fence == marker:
                        fence = None
                    continue
                if fence:
                    continue
                line = re.sub(r"`[^`]*`", "", line)
                for href in re.findall(r"\]\((<[^>]+>|[^\s)]+)", line):
                    url = urlsplit(href.strip("<>"))
                    if url.scheme in {"http", "https", "mailto"} or not url.path:
                        continue
                    path = Path(unquote(url.path))
                    target = (doc.parent / path).resolve()
                    if url.scheme or url.netloc or path.is_absolute() or not target.is_relative_to(skill):
                        yield f"{doc.relative_to(skill)}:{number}: outside skill: {href}"
                    elif not target.exists():
                        yield f"{doc.relative_to(skill)}:{number}: missing: {href}"


class SkillLinksTests(unittest.TestCase):
    def test_skill_documents(self):
        for skill in SKILLS.iterdir():
            if skill.is_dir() and not skill.name.startswith("."):
                with self.subTest(skill=skill.name):
                    self.assertEqual(list(check_links(skill)), [])

    def test_local_links_and_package_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp).resolve() / "demo"
            skill.mkdir()
            (skill / "a b.md").touch()
            (skill.parent / "outside.md").touch()
            (skill / "SKILL.md").write_text(
                "[valid](a%20b.md#heading) [local](#heading) [web](https://example.org)\n"
                "`[sample](ignored)`\n```md\n[example](ignored.md)\n```\n"
                "![broken](absent.png) [other](../outside.md) [absolute](/tmp)\n",
                encoding="utf-8",
            )
            self.assertEqual(list(check_links(skill)), [
                "SKILL.md:6: missing: absent.png",
                "SKILL.md:6: outside skill: ../outside.md",
                "SKILL.md:6: outside skill: /tmp",
            ])
