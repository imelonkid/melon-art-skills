import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INIT_SCRIPT = ROOT / "skills" / "exhibit-init" / "scripts" / "exhibit_init.py"
AUDIT_SCRIPT = ROOT / "skills" / "exhibit-publish" / "scripts" / "exhibit_audit.py"


class TestExhibitInitAndAuditIntegration(unittest.TestCase):
    def _run(self, script: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_scaffold_iframe_exhibit_passes_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "starlight-lantern"
            res = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out),
                "--id",
                "starlight-lantern",
                "--title",
                "星光提灯",
                "--title-en",
                "Starlight Lantern",
                "--mode",
                "iframe",
                "--category",
                "interactive",
                "--version",
                "v1.0.0",
                "--json",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            init_report = json.loads(res.stdout)
            self.assertEqual(init_report["status"], "ok")
            self.assertTrue((out / "embed.html").is_file())
            self.assertTrue((out / "src" / "bridge.ts").is_file())
            self.assertTrue((out / "scripts" / "export-shared-vendor.mjs").is_file())
            self.assertIn("SET_LOCALE", (out / "src" / "bridge.ts").read_text(encoding="utf-8"))
            vite_cfg = (out / "vite.config.ts").read_text(encoding="utf-8")
            self.assertIn("VITE_SHARED_VENDOR_BASE", vite_cfg)
            self.assertIn("importmap", vite_cfg)
            self.assertIn("external", vite_cfg)
            stage_vue = (out / "src" / "components" / "StarlightLanternStage.vue").read_text(encoding="utf-8")
            self.assertIn('data-component="StarlightLanternStage"', stage_vue)
            self.assertNotIn(':data-component=""', stage_vue)
            self.assertIn("dist-vendor/", (out / ".gitignore").read_text(encoding="utf-8"))

            card = json.loads((out / "exhibit.json").read_text(encoding="utf-8"))
            self.assertEqual(card["schemaVersion"], 1)
            self.assertEqual(card["i18n"]["version"], 1)
            self.assertEqual(card["i18n"]["cn"]["title"], "星光提灯")
            self.assertEqual(card["i18n"]["en"]["title"], "Starlight Lantern")
            self.assertEqual(len(card["i18n"]["cn"]["specs"]), len(card["i18n"]["en"]["specs"]))
            self.assertIn("creatorNotes", card["i18n"]["cn"])
            self.assertIn("creatorNotes", card["i18n"]["en"])
            self.assertIn("interactive", card["modes"])

            audit_res = self._run(AUDIT_SCRIPT, "audit", "--src", str(out), "--json")
            self.assertEqual(audit_res.returncode, 0, audit_res.stdout + audit_res.stderr)
            audit_report = json.loads(audit_res.stdout)
            self.assertEqual(audit_report["status"], "pass")
            self.assertTrue(audit_report["checks"]["exhibit_json_valid"])
            self.assertTrue(audit_report["checks"]["exhibit_i18n_en"])
            self.assertTrue(audit_report["checks"]["exhibit_i18n_specs_parity"])
            self.assertTrue(audit_report["checks"]["locale_sync_ready"])
            self.assertTrue(audit_report["checks"]["shared_vendor_ready"])
            self.assertEqual(audit_report["warnings"], [])
            self.assertEqual(audit_report["errors"], [])

    def test_scaffold_native_exhibit_passes_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "paper-crane"
            res = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out),
                "--id",
                "paper-crane",
                "--title",
                "折纸仙鹤",
                "--mode",
                "native",
                "--category",
                "3d",
                "--json",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertFalse((out / "embed.html").exists())
            self.assertFalse((out / "src" / "bridge.ts").exists())
            self.assertFalse((out / "scripts" / "export-shared-vendor.mjs").exists())
            self.assertTrue((out / "src" / "components" / "PaperCraneStage.vue").is_file())

            audit_res = self._run(AUDIT_SCRIPT, "audit", "--src", str(out), "--json")
            self.assertEqual(audit_res.returncode, 0, audit_res.stdout + audit_res.stderr)
            audit_report = json.loads(audit_res.stdout)
            self.assertEqual(audit_report["status"], "pass")
            self.assertTrue(audit_report["checks"]["exhibit_json_valid"])
            self.assertTrue(audit_report["checks"]["exhibit_i18n_en"])
            self.assertTrue(audit_report["checks"]["locale_sync_ready"])
            self.assertIsNone(audit_report["checks"]["shared_vendor_ready"])
            self.assertEqual(audit_report["warnings"], [])

    def test_invalid_slug_returns_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(Path(tmp) / "bad"),
                "--id",
                "Bad Slug!",
                "--title",
                "非法名称",
            )
            self.assertEqual(res.returncode, 2)

    def test_generated_export_shared_vendor_safe_out_merge(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "starlight-lantern"
            res = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out),
                "--id",
                "starlight-lantern",
                "--title",
                "星光提灯",
                "--mode",
                "iframe",
                "--json",
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            shared_dir = Path(tmp) / "shared-vendor"
            sibling = shared_dir / "three" / "0.187.0" / "keep.js"
            sibling.parent.mkdir(parents=True)
            sibling.write_text("export const keep = true;\n", encoding="utf-8")

            script = out / "scripts" / "export-shared-vendor.mjs"
            proc = subprocess.run(
                [node, str(script), "--out", str(shared_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(sibling.is_file(), "--out without --clean must preserve sibling vendor files")
            self.assertTrue((shared_dir / "vendor-manifest.json").is_file())

            proc_clean = subprocess.run(
                [node, str(script), "--out", str(shared_dir), "--clean"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_clean.returncode, 0, proc_clean.stdout + proc_clean.stderr)
            self.assertFalse(sibling.exists(), "--out with --clean should clean target directory")

    def test_exhibit_json_includes_gallery_metadata_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "sketch-diorama"
            res = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out),
                "--id",
                "sketch-diorama",
                "--title",
                "手绘微缩小屋",
                "--title-en",
                "Sketch Diorama",
                "--mode",
                "iframe",
                "--category",
                "3d",
                "--cost-badge",
                "$0.00",
                "--model-chain",
                "Three.js -> NPR",
                "--kicker",
                "3D SKETCH",
                "--json",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            exhibit = json.loads((out / "exhibit.json").read_text(encoding="utf-8"))
            self.assertEqual(exhibit["mode"], "iframe")
            self.assertEqual(exhibit["categoryLabel"], "3D 交互")
            self.assertEqual(exhibit["costBadge"], "$0.00")
            self.assertEqual(exhibit["modelChain"], "Three.js -> NPR")
            self.assertEqual(exhibit["kicker"], "3D SKETCH")
            self.assertTrue(exhibit["detailReady"])
            self.assertEqual(exhibit["i18n"]["cn"]["categoryLabel"], "3D 交互")
            self.assertEqual(exhibit["i18n"]["en"]["categoryLabel"], "3D Interactive")
            cn_notes = exhibit["i18n"]["cn"]["creatorNotes"]
            self.assertIn("heading", cn_notes)
            self.assertNotIn("title", cn_notes)
            self.assertIsInstance(cn_notes["highlights"][0], dict)
            self.assertIn("title", cn_notes["highlights"][0])
            self.assertIn("detail", cn_notes["highlights"][0])


if __name__ == "__main__":
    unittest.main()
