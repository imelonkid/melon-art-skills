import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "exhibit-publish" / "scripts" / "exhibit_audit.py"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def create_valid_exhibit_project(base: Path) -> Path:
    """Create a minimal clean Vue 3 + Three.js exhibit fixture."""
    (base / "public" / "book" / "pages").mkdir(parents=True)
    (base / "public" / "book" / "cutouts").mkdir(parents=True)
    (base / "assets-source" / "raw").mkdir(parents=True)
    (base / "src" / "components").mkdir(parents=True)
    (base / "src" / "engine").mkdir(parents=True)
    (base / "src" / "styles").mkdir(parents=True)

    (base / "public" / "book" / "pages" / "cover.webp").write_bytes(b"RIFFxxxxWEBP")
    (base / "public" / "book" / "cutouts" / "bridge.webp").write_bytes(b"RIFFyyyyWEBP")
    (base / "public" / "book" / "unused.png").write_bytes(b"unreferenced")
    (base / "assets-source" / "raw" / "master.png").write_bytes(b"raw-source-art")

    manifest = {
        "version": 1,
        "id": "demo-scroll",
        "title": "Demo Scroll",
        "subtitle": "Interactive 3D demo",
        "cover": {
            "id": "cover",
            "page": {"webp": "pages/cover.webp"},
        },
        "spreads": [
            {
                "id": "spread_01",
                "cutouts": [
                    {"id": "bridge", "webp": "cutouts/bridge.webp"},
                ],
            }
        ],
    }
    (base / "public" / "book" / "manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )

    (base / "vite.config.ts").write_text(
        "import { defineConfig } from 'vite';\nexport default defineConfig({ base: './' });\n",
        encoding="utf-8",
    )

    (base / "src" / "engine" / "BookScene.ts").write_text(
        "import * as THREE from 'three';\n"
        "export class BookScene {\n"
        "  private renderer = new THREE.WebGLRenderer();\n"
        "  dispose() { this.renderer.dispose(); }\n"
        "}\n",
        encoding="utf-8",
    )

    (base / "src" / "components" / "ScrollStage.vue").write_text(
        "<script setup lang='ts'>\n"
        "import { onBeforeUnmount } from 'vue';\n"
        "import { BookScene } from '../engine/BookScene';\n"
        "const props = withDefaults(defineProps<{ assetBaseUrl?: string }>(), { assetBaseUrl: './book' });\n"
        "let scene: BookScene | null = null;\n"
        "onBeforeUnmount(() => { scene?.dispose(); });\n"
        "</script>\n"
        "<template><div class='stage'>{{ props.assetBaseUrl }}</div></template>\n",
        encoding="utf-8",
    )

    (base / "src" / "styles" / "main.css").write_text(
        ".stage { width: 100%; height: 100%; position: relative; }\n",
        encoding="utf-8",
    )
    return base


class TestExhibitPublishAudit(unittest.TestCase):
    def test_audit_passes_clean_project(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-scroll")
            proc = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["status"], "pass")
            self.assertEqual(report["manifest"], "public/book/manifest.json")
            self.assertEqual(report["components"], ["src/components/ScrollStage.vue"])
            self.assertEqual(report["stats"]["referenced_assets"], 2)
            self.assertEqual(report["stats"]["missing_assets"], 0)
            self.assertTrue(report["checks"]["asset_base_url_injectable"])
            self.assertTrue(report["checks"]["lifecycle_cleanup_ready"])
            self.assertTrue(report["checks"]["zero_leaks_or_personal_paths"])
            self.assertEqual(report["warnings"], [])
            self.assertEqual(report["errors"], [])

    def test_audit_fails_on_missing_manifest_asset(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-missing")
            (proj / "public" / "book" / "cutouts" / "bridge.webp").unlink()
            proc = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc.returncode, 2)
            report = json.loads(proc.stdout)
            self.assertEqual(report["status"], "fail")
            self.assertFalse(report["checks"]["assets_complete"])
            self.assertEqual(report["stats"]["missing_assets"], 1)

    def test_audit_fails_on_missing_asset_base_url(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-nobase")
            (proj / "src" / "components" / "ScrollStage.vue").write_text(
                "<script setup lang='ts'>\n"
                "import { onBeforeUnmount } from 'vue';\n"
                "onBeforeUnmount(() => { /* cleanup */ });\n"
                "</script>\n"
                "<template><div class='stage'>fixed</div></template>\n",
                encoding="utf-8",
            )
            proc = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc.returncode, 2)
            report = json.loads(proc.stdout)
            self.assertFalse(report["checks"]["asset_base_url_injectable"])

    def test_audit_fails_on_missing_webgl_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-noleakfix")
            (proj / "src" / "engine" / "BookScene.ts").write_text(
                "import * as THREE from 'three';\n"
                "export const renderer = new THREE.WebGLRenderer();\n",
                encoding="utf-8",
            )
            (proj / "src" / "components" / "ScrollStage.vue").write_text(
                "<script setup lang='ts'>\n"
                "defineProps<{ assetBaseUrl?: string }>();\n"
                "</script>\n"
                "<template><div /></template>\n",
                encoding="utf-8",
            )
            proc = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc.returncode, 2)
            report = json.loads(proc.stdout)
            self.assertFalse(report["checks"]["lifecycle_cleanup_ready"])

    def test_audit_fails_on_personal_path_and_secret(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-leak")
            fake_path = "/" + "Users" + "/alice/secret/project"
            fake_key = "AI" + "za" + "AbCdEfGhIjKlMnOpQrStUvWx"
            (proj / "README.md").write_text(
                f"Local dir: {fake_path}\nKey: {fake_key}\n",
                encoding="utf-8",
            )
            proc = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc.returncode, 2)
            report = json.loads(proc.stdout)
            self.assertFalse(report["checks"]["zero_leaks_or_personal_paths"])
            self.assertTrue(any("personal path or secret" in e for e in report["errors"]))

    def test_audit_warns_on_viewport_lock_and_oversized_asset(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-warn")
            (proj / "src" / "styles" / "main.css").write_text(
                ".stage { width: 100vw; height: 100vh; }\n",
                encoding="utf-8",
            )
            (proj / "public" / "book" / "pages" / "cover.webp").write_bytes(b"0" * 16000)
            proc = run_cli("audit", "--src", str(proj), "--max-asset-mb", "0.01", "--json")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["status"], "pass")
            self.assertTrue(any("100vw/100vh" in w for w in report["warnings"]))
            self.assertTrue(any("Oversized runtime asset" in w for w in report["warnings"]))

    def test_audit_warns_on_i18n_specs_parity_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-specs-mismatch")
            exhibit_card = {
                "schemaVersion": 1,
                "id": "demo-scroll",
                "modes": ["cover", "interactive"],
                "i18n": {
                    "version": 1,
                    "cn": {
                        "title": "演示长卷",
                        "specs": [
                            {"label": "类型", "value": "3d"},
                            {"label": "引擎", "value": "Three.js"},
                        ],
                    },
                    "en": {
                        "title": "Demo Scroll",
                        "specs": [
                            {"label": "Category", "value": "3d"},
                        ],
                    },
                },
            }
            (proj / "exhibit.json").write_text(
                json.dumps(exhibit_card, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            proc = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertFalse(report["checks"]["exhibit_i18n_specs_parity"])
            self.assertTrue(any("specs parity mismatch" in w for w in report["warnings"]))

    def test_audit_warns_on_iframe_missing_shared_vendor_importmap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-iframe-novendor")
            (proj / "embed.html").write_text(
                "<!doctype html><html><body><div id='app'></div></body></html>\n",
                encoding="utf-8",
            )
            proc = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertFalse(report["checks"]["shared_vendor_ready"])
            self.assertTrue(any("importmap" in w for w in report["warnings"]))

    def test_audit_validates_dist_embed_importmap_ordering(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-iframe-order")
            (proj / "embed.html").write_text(
                "<!doctype html><html><body><div id='app'></div></body></html>\n",
                encoding="utf-8",
            )
            (proj / "vite.config.ts").write_text(
                "import { defineConfig } from 'vite';\n"
                "export default defineConfig({ base: './', build: { rollupOptions: { external: ['vue', 'three'] } } });\n"
                "// VITE_SHARED_VENDOR_BASE importmap\n",
                encoding="utf-8",
            )
            (proj / "dist").mkdir()
            # Bad order: module before importmap
            (proj / "dist" / "embed.html").write_text(
                '<script type="module" src="./a.js"></script><script type="importmap">{}</script>\n',
                encoding="utf-8",
            )
            proc = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertFalse(report["checks"]["shared_vendor_ready"])
            self.assertTrue(any("must precede module scripts" in w for w in report["warnings"]))

            # Good order: single-quoted importmap before module
            (proj / "dist" / "embed.html").write_text(
                "<script type='importmap'>{}</script><script type='module' src='./a.js'></script>\n",
                encoding="utf-8",
            )
            proc2 = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)
            report2 = json.loads(proc2.stdout)
            self.assertTrue(report2["checks"]["shared_vendor_ready"])
            self.assertEqual(report2["warnings"], [])

    def test_audit_detects_dynamic_import_heavy_vendor_in_iframe(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-dynamic-import")
            (proj / "embed.html").write_text(
                "<!doctype html><html><body><div id='app'></div></body></html>\n",
                encoding="utf-8",
            )
            (proj / "src" / "engine" / "BookScene.ts").write_text(
                "export async function load() { return import('three'); }\n"
                "export function dispose() { cancelAnimationFrame(0); }\n",
                encoding="utf-8",
            )
            (proj / "src" / "components" / "ScrollStage.vue").write_text(
                "<script setup lang='ts'>\n"
                "const props = { assetBaseUrl: './book' };\n"
                "const onBeforeUnmount = () => {};\n"
                "</script>\n"
                "<template><div>{{ props.assetBaseUrl }}</div></template>\n",
                encoding="utf-8",
            )
            proc = run_cli("audit", "--src", str(proj), "--json")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertFalse(report["checks"]["shared_vendor_ready"])
            self.assertTrue(any("importmap" in w for w in report["warnings"]))

    def test_audit_fails_on_missing_src_dir(self) -> None:
        proc = run_cli("audit", "--src", "/nonexistent/exhibit/dir")
        self.assertEqual(proc.returncode, 2)


class TestExhibitPublishScaffoldAndBundle(unittest.TestCase):
    def test_scaffold_manifest_generates_clean_exhibit_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-scroll")
            out_file = proj / "exhibit.json"
            proc = run_cli(
                "scaffold-manifest",
                "--src",
                str(proj),
                "--id",
                "bianjing-dream",
                "--title",
                "汴京遗梦",
                "--category",
                "3d",
                "--out",
                str(out_file),
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(data["id"], "bianjing-dream")
            self.assertEqual(data["title"], "汴京遗梦")
            self.assertEqual(data["category"], "3d")
            self.assertEqual(data["entry"]["component"], "ScrollStage")
            self.assertEqual(data["entry"]["componentPath"], "src/components/ScrollStage.vue")
            self.assertEqual(data["entry"]["defaultAssetBaseUrl"], "./book")
            self.assertEqual(data["media"]["cover"], "pages/cover.webp")
            self.assertEqual(data["media"]["assetCount"], 2)
            self.assertTrue(data["capabilities"]["webgl"])
            self.assertNotIn(str(proj), out_file.read_text(encoding="utf-8"))

    def test_scaffold_manifest_rejects_invalid_slug(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-scroll")
            proc = run_cli(
                "scaffold-manifest",
                "--src",
                str(proj),
                "--id",
                "Bad Slug!",
                "--title",
                "Test",
                "--out",
                "-",
            )
            self.assertEqual(proc.returncode, 2)

    def test_stage_bundle_copies_only_referenced_runtime_assets(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-scroll")
            bundle_dir = Path(td) / "bundle"
            proc = run_cli(
                "stage-bundle",
                "--src",
                str(proj),
                "--manifest",
                "public/book/manifest.json",
                "--out",
                str(bundle_dir),
                "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["fileCount"], 3)
            self.assertTrue((bundle_dir / "manifest.json").is_file())
            self.assertTrue((bundle_dir / "pages" / "cover.webp").is_file())
            self.assertTrue((bundle_dir / "cutouts" / "bridge.webp").is_file())
            self.assertTrue((bundle_dir / "bundle-report.json").is_file())
            # Unreferenced runtime file and raw source art must NOT be bundled
            self.assertFalse((bundle_dir / "unused.png").exists())
            self.assertFalse((bundle_dir / "assets-source").exists())
            # No personal absolute paths inside bundle-report.json
            report_text = (bundle_dir / "bundle-report.json").read_text(encoding="utf-8")
            self.assertNotIn(str(proj), report_text)

    def test_stage_bundle_rejects_missing_asset_and_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = create_valid_exhibit_project(Path(td) / "demo-bad")
            (proj / "public" / "book" / "pages" / "cover.webp").unlink()
            proc = run_cli(
                "stage-bundle",
                "--src",
                str(proj),
                "--manifest",
                "public/book/manifest.json",
                "--out",
                str(Path(td) / "out1"),
            )
            self.assertEqual(proc.returncode, 2)

            # Now write a path traversal into manifest.json
            bad_manifest = {"cover": "../../assets-source/raw/master.png"}
            (proj / "public" / "book" / "manifest.json").write_text(
                json.dumps(bad_manifest),
                encoding="utf-8",
            )
            proc2 = run_cli(
                "stage-bundle",
                "--src",
                str(proj),
                "--manifest",
                "public/book/manifest.json",
                "--out",
                str(Path(td) / "out2"),
            )
            self.assertEqual(proc2.returncode, 2)

    def test_discover_ranks_exhibits_by_recent_activity(self) -> None:
        import os

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old_proj = create_valid_exhibit_project(root / "mk-old-house")
            (old_proj / "exhibit.json").write_text(
                json.dumps({"id": "old-house", "title": "老房子", "version": "v1.0.0", "mode": "iframe"}),
                encoding="utf-8",
            )
            ancient = 1_600_000_000.0
            for p in old_proj.rglob("*"):
                if p.is_file():
                    os.utime(p, (ancient, ancient))

            active_proj = create_valid_exhibit_project(root / "mk-sketch-house")
            (active_proj / "exhibit.json").write_text(
                json.dumps({"id": "sketch-house", "title": "手绘微缩小屋", "version": "v1.0.0", "mode": "iframe"}),
                encoding="utf-8",
            )
            (root / "random-notes").mkdir()
            (root / "random-notes" / "README.md").write_text("notes\n", encoding="utf-8")

            proc = run_cli("discover", "--root", str(root), "--json")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["count"], 2)
            self.assertEqual(report["exhibits"][0]["dir"], "mk-sketch-house")
            self.assertEqual(report["exhibits"][0]["title"], "手绘微缩小屋")
            self.assertEqual(report["exhibits"][1]["dir"], "mk-old-house")
            self.assertNotIn(str(root), proc.stdout)


class PublishExhibitScriptTests(unittest.TestCase):
    PUBLISH_SCRIPT = (
        Path(__file__).resolve().parent.parent
        / "skills"
        / "exhibit-publish"
        / "scripts"
        / "publish_exhibit.py"
    )

    def test_publish_script_help_exits_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(self.PUBLISH_SCRIPT), "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--dry-run", proc.stdout)
        self.assertIn("--allow-overwrite-draft", proc.stdout)

    def test_merge_vendor_manifests_unions_files_and_packages(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("publish_exhibit", self.PUBLISH_SCRIPT)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        remote = {
            "schemaVersion": 1,
            "packages": {"three": {"version": "0.175.0", "entry": "three.module.min.js"}},
            "files": [
                {"path": "three/0.175.0/three.module.min.js", "size": 100},
                {"path": "three/0.175.0/examples/jsm/controls/OrbitControls.js", "size": 50},
            ],
        }
        local = {
            "schemaVersion": 1,
            "packages": {
                "three": {"version": "0.175.0", "svgLoader": "examples/jsm/loaders/SVGLoader.js"},
                "vue": {"version": "3.5.47"},
            },
            "files": [
                {"path": "three/0.175.0/examples/jsm/loaders/SVGLoader.js", "size": 70},
                {"path": "vue/3.5.47/vue.runtime.esm-browser.prod.js", "size": 80},
            ],
        }
        merged = mod.merge_vendor_manifests(remote, local)
        merged_paths = [f["path"] for f in merged["files"]]
        self.assertEqual(
            merged_paths,
            [
                "three/0.175.0/examples/jsm/controls/OrbitControls.js",
                "three/0.175.0/examples/jsm/loaders/SVGLoader.js",
                "three/0.175.0/three.module.min.js",
                "vue/3.5.47/vue.runtime.esm-browser.prod.js",
            ],
        )
        self.assertIn("vue", merged["packages"])
        self.assertEqual(merged["packages"]["three"]["entry"], "three.module.min.js")
        self.assertEqual(merged["packages"]["three"]["svgLoader"], "examples/jsm/loaders/SVGLoader.js")

    def test_live_version_guard_uses_target_param_across_coexisting_live_and_draft(self) -> None:
        import importlib.util
        import os
        from unittest import mock

        spec = importlib.util.spec_from_file_location("publish_exhibit", self.PUBLISH_SCRIPT)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as tmp:
            exhibit_dir = Path(tmp) / "demo-work"
            (exhibit_dir / "dist").mkdir(parents=True)
            (exhibit_dir / "dist" / "embed.html").write_text("<html></html>", encoding="utf-8")
            (exhibit_dir / "exhibit.json").write_text(
                json.dumps({"id": "demo-work", "version": "v1.0.0"}), encoding="utf-8"
            )

            base_env = {
                "OSS_BUCKET": "demo-bucket",
                "OSS_ENDPOINT": "oss-cn-beijing.aliyuncs.com",
                "EXHIBIT_ADMIN_MCP_URL": "https://admin.example.test/api/admin/v1/mcp",
                "EXHIBIT_ADMIN_MCP_TOKEN": "test-token",
            }
            argv = [
                "--dir", str(exhibit_dir),
                "--skip-build", "--skip-audit",
                "--allow-overwrite-draft", "--dry-run",
            ]

            def run_case(live_ver: str | None, draft_ver: str | None):
                seen_args: list[dict] = []

                def fake_call_mcp(_url, _token, _req_id, tool_name, arguments):
                    seen_args.append({"tool": tool_name, "arguments": dict(arguments)})
                    self.assertEqual(tool_name, "get_work")
                    self.assertIn("target", arguments)
                    self.assertNotIn("version", arguments)
                    if arguments["target"] == "live":
                        if not live_ver:
                            return {"error": "not found"}
                        return {
                            "etag": '"2"',
                            "work": {"renderer": {"entry": f"https://cdn.example.test/works/demo-work/{live_ver}/embed.html"}},
                        }
                    if not draft_ver:
                        return {"error": "not found"}
                    return {
                        "etag": '"3"',
                        "work": {"renderer": {"entry": f"https://cdn.example.test/works/demo-work/{draft_ver}/embed.html"}},
                    }

                with mock.patch.dict(os.environ, base_env, clear=False), \
                     mock.patch.object(mod, "call_mcp", side_effect=fake_call_mcp), \
                     mock.patch.object(mod, "oss_head", return_value=(200, {})):
                    try:
                        rc = mod.main(argv)
                        return rc, "", seen_args
                    except SystemExit as exc:
                        return 1, str(exc), seen_args

            # 1. live=v1.0.0, draft=None, upload=v1.0.0 -> MUST block
            rc1, msg1, seen1 = run_case("v1.0.0", None)
            self.assertNotEqual(rc1, 0)
            self.assertIn("已是线上 live 版本", msg1)
            self.assertEqual([s["arguments"]["target"] for s in seen1], ["live", "draft"])

            # 2. live=v1.0.0, draft=v1.0.1, upload=v1.0.0 (--allow-overwrite-draft) -> MUST still block
            rc2, msg2, _ = run_case("v1.0.0", "v1.0.1")
            self.assertNotEqual(rc2, 0)
            self.assertIn("已是线上 live 版本", msg2)

            # 3. live=v1.0.1, draft=v1.0.0, upload=v1.0.0 (--allow-overwrite-draft) -> MUST allow
            rc3, msg3, _ = run_case("v1.0.1", "v1.0.0")
            self.assertEqual(rc3, 0, msg3)


if __name__ == "__main__":
    unittest.main()
