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

    def test_generates_painted_world_design_doc_and_idempotent_docs_hub(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docs_dir = Path(tmp) / "docs"
            out1 = Path(tmp) / "work-one"
            res1 = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out1),
                "--id",
                "frosted-window",
                "--title",
                "霜窗炉火",
                "--title-en",
                "The Frosted Window",
                "--mode",
                "iframe",
                "--category",
                "interactive",
                "--docs-dir",
                str(docs_dir),
                "--json",
            )
            self.assertEqual(res1.returncode, 0, res1.stderr)
            report1 = json.loads(res1.stdout)
            self.assertTrue(report1["docs"]["enabled"])
            doc1 = Path(report1["docs"]["doc_html"])
            index_html = Path(report1["docs"]["index_html"])
            registry_js = Path(report1["docs"]["registry_js"])
            self.assertTrue(doc1.is_file())
            self.assertTrue(index_html.is_file())
            self.assertTrue(registry_js.is_file())
            self.assertTrue(report1["docs"]["index_created"])

            doc1_text = doc1.read_text(encoding="utf-8")
            self.assertIn("#F1EADB", doc1_text)
            self.assertIn("Georgia", doc1_text)
            self.assertIn("#3f382e", doc1_text)
            self.assertIn("#2f6f80", doc1_text)
            self.assertIn("作品定位与设计理念", doc1_text)
            self.assertIn("核心交互与四行立意", doc1_text)
            self.assertIn("视觉风格与色彩规范", doc1_text)
            visual = doc1_text.split('id="visual-palette"', 1)[1].split("</section>", 1)[0]
            self.assertIn("第一眼看到什么", visual)
            self.assertIn("与相近作品的差异", visual)
            self.assertIn('aria-labelledby="visual-review"', visual)
            for label, status in [("工程检查", "待检查"), ("静帧观察", "待审图"),
                                  ("交互与性能", "待实测"), ("未验证项", "待填写")]:
                self.assertIn(f'{label}</th><td>{status}', visual)
            self.assertIn("技术架构与复刻清单", doc1_text)
            self.assertIn("香蕉厨房展馆契约核对", doc1_text)
            self.assertNotIn("https://", doc1_text)
            self.assertNotIn('src="http', doc1_text)
            self.assertNotIn('href="http', doc1_text)

            # Second work into the same --docs-dir preserves the first work and adds the second
            out2 = Path(tmp) / "work-two"
            res2 = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out2),
                "--id",
                "reed-lantern",
                "--title",
                "苇深萤灯",
                "--title-en",
                "The Reed Lantern",
                "--mode",
                "iframe",
                "--category",
                "3d",
                "--docs-dir",
                str(docs_dir),
                "--json",
            )
            self.assertEqual(res2.returncode, 0, res2.stderr)
            report2 = json.loads(res2.stdout)
            self.assertFalse(report2["docs"]["index_created"])
            self.assertTrue((docs_dir / "works" / "reed-lantern.html").is_file())

            reg_text = registry_js.read_text(encoding="utf-8")
            self.assertIn("EXHIBIT_DOCS_REGISTRY", reg_text)
            obj_start = reg_text.index("{", reg_text.index("const registry"))
            obj_end = reg_text.index("// EXHIBIT_WORKS_REGISTRY_END")
            reg_obj = json.loads(reg_text[obj_start:obj_end].strip().rstrip(";"))
            entries = reg_obj["works"]
            self.assertEqual([e["slug"] for e in entries], ["frosted-window", "reed-lantern"])
            self.assertEqual(entries[0]["docPath"], "works/frosted-window.html")
            self.assertEqual(entries[1]["docPath"], "works/reed-lantern.html")

            # Re-initializing the first work with --force updates in-place without duplicating
            res1_again = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out1),
                "--id",
                "frosted-window",
                "--title",
                "霜窗炉火·改",
                "--title-en",
                "The Frosted Window Rev",
                "--docs-dir",
                str(docs_dir),
                "--force",
                "--json",
            )
            self.assertEqual(res1_again.returncode, 0, res1_again.stderr)
            reg_text2 = registry_js.read_text(encoding="utf-8")
            obj_start2 = reg_text2.index("{", reg_text2.index("const registry"))
            obj_end2 = reg_text2.index("// EXHIBIT_WORKS_REGISTRY_END")
            entries2 = json.loads(reg_text2[obj_start2:obj_end2].strip().rstrip(";"))["works"]
            self.assertEqual([e["slug"] for e in entries2], ["frosted-window", "reed-lantern"])
            self.assertEqual(entries2[0]["title"], "霜窗炉火·改")

    def test_docs_dir_auto_detects_parent_monorepo_docs_and_respects_no_docs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mono_docs = Path(tmp) / "docs"
            mono_docs.mkdir()
            (mono_docs / "index.html").write_text("<!-- custom hub -->\n", encoding="utf-8")
            seed_registry = {
                "hub": {"title": "Custom Hub", "updatedAt": "2026-01-01"},
                "works": [
                    {
                        "slug": "painted-world",
                        "dir": "mk-painted-world",
                        "title": "四时微景",
                        "titleEn": "Painted World",
                        "status": "complete",
                        "statusLabel": "完整方案",
                        "featured": True,
                        "docPath": "works/painted-world.html",
                    }
                ],
            }
            (mono_docs / "works-registry.js").write_text(
                "window.EXHIBIT_DOCS_REGISTRY = " + json.dumps(seed_registry, ensure_ascii=False, indent=2) + ";\n",
                encoding="utf-8",
            )
            (mono_docs / "works.json").write_text(
                json.dumps(seed_registry, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            out = Path(tmp) / "mk-hearth-embers"
            res = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out),
                "--id",
                "hearth-embers",
                "--title",
                "灰下余烬",
                "--json",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(Path(report["docs"]["docs_dir"]).resolve(), mono_docs.resolve())
            self.assertFalse(report["docs"]["index_created"])
            self.assertEqual((mono_docs / "index.html").read_text(encoding="utf-8"), "<!-- custom hub -->\n")
            self.assertTrue((mono_docs / "works" / "hearth-embers.html").is_file())
            self.assertTrue((mono_docs / "works-registry.js").is_file())
            synced_json = json.loads((mono_docs / "works.json").read_text(encoding="utf-8"))
            self.assertEqual([w["slug"] for w in synced_json["works"]], ["painted-world", "hearth-embers"])
            self.assertEqual(synced_json["works"][0]["status"], "complete")
            self.assertEqual(synced_json["works"][1]["dir"], "mk-hearth-embers")

            # --no-docs skips doc generation entirely
            out_nodocs = Path(tmp) / "mk-no-docs"
            res_nd = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out_nodocs),
                "--id",
                "no-docs-work",
                "--title",
                "无文档测试",
                "--no-docs",
                "--json",
            )
            self.assertEqual(res_nd.returncode, 0, res_nd.stderr)
            report_nd = json.loads(res_nd.stdout)
            self.assertFalse(report_nd["docs"]["enabled"])
            self.assertFalse((out_nodocs / "docs").exists())

    def test_upserts_js_object_literal_registry_without_clobbering_existing_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mono_docs = Path(tmp) / "docs"
            mono_docs.mkdir()
            (mono_docs / "index.html").write_text("<!-- painted world hub -->\n", encoding="utf-8")
            # JS object literal with unquoted keys, single quotes, comments, and trailing commas
            js_registry = """/* Hand-authored JS registry */
window.EXHIBIT_DOCS_REGISTRY = {
  // hub metadata
  hub: {
    kicker: 'EXHIBIT ARCHIVE',
    title: '香蕉厨房展品设计档案',
    subtitle: 'One menu item per work',
    updatedAt: '2026-01-01',
  },
  works: [
    {
      slug: 'painted-world',
      dir: 'mk-painted-world',
      title: '四时微景',
      titleEn: 'Painted World: Four Seasons',
      status: 'complete',
      statusLabel: '完整方案',
      featured: true,
      docPath: 'works/painted-world.html',
    },
    {
      slug: 'foldfall',
      dir: 'mk-foldfall',
      title: '折落',
      titleEn: 'Foldfall',
      status: 'summary',
      statusLabel: '待补档 / Summary',
      featured: false,
      docPath: null,
    },
  ],
};
"""
            (mono_docs / "works-registry.js").write_text(js_registry, encoding="utf-8")
            (mono_docs / "works.json").write_text(
                json.dumps(
                    {
                        "hub": {"title": "香蕉厨房展品设计档案", "updatedAt": "2026-01-01"},
                        "works": [
                            {"slug": "painted-world", "title": "四时微景", "status": "complete"},
                            {"slug": "foldfall", "title": "折落", "status": "summary"},
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            out = Path(tmp) / "mk-new-work"
            res = self._run(
                INIT_SCRIPT,
                "init",
                "--out",
                str(out),
                "--id",
                "new-work",
                "--title",
                "测试新作",
                "--title-en",
                "New Work",
                "--json",
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            updated_js = (mono_docs / "works-registry.js").read_text(encoding="utf-8")
            self.assertIn("window.EXHIBIT_DOCS_REGISTRY =", updated_js)
            obj_start = updated_js.index("{")
            obj_end = updated_js.rindex("}") + 1
            parsed = json.loads(updated_js[obj_start:obj_end])
            self.assertEqual(parsed["hub"]["title"], "香蕉厨房展品设计档案")
            self.assertEqual([w["slug"] for w in parsed["works"]], ["painted-world", "foldfall", "new-work"])
            self.assertTrue(parsed["works"][0]["featured"])
            self.assertIsNone(parsed["works"][1]["docPath"])
            self.assertEqual(parsed["works"][2]["docPath"], "works/new-work.html")

            synced_json = json.loads((mono_docs / "works.json").read_text(encoding="utf-8"))
            self.assertEqual([w["slug"] for w in synced_json["works"]], ["painted-world", "foldfall", "new-work"])


if __name__ == "__main__":
    unittest.main()
