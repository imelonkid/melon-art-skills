#!/usr/bin/env python3
"""
exhibit-publish: Exhibit component-contract auditor, card manifest scaffolder,
and runtime media bundler (pure Python 3 standard library).

Exit codes (aligned with melon-art-skills contract):
  0 - Success (warnings allowed)
  1 - Unexpected runtime error
  2 - Contract validation failure, missing assets, or invalid arguments
  3 - Missing required dependency
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

EXIT_OK = 0
EXIT_RUNTIME = 1
EXIT_VALIDATION = 2
EXIT_DEPENDENCY = 3

MEDIA_EXTENSIONS = {
    ".png",
    ".webp",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".avif",
    ".mp4",
    ".webm",
    ".mp3",
    ".wav",
    ".ogg",
    ".glb",
    ".gltf",
    ".bin",
    ".hdr",
    ".exr",
    ".ktx2",
    ".wasm",
    ".ttf",
    ".otf",
    ".woff",
    ".woff2",
    ".json",
}

SOURCE_EXTENSIONS = {
    ".vue",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".svelte",
    ".css",
    ".scss",
    ".html",
}

TEXT_SCAN_EXTENSIONS = SOURCE_EXTENSIONS | {
    ".json",
    ".md",
    ".py",
    ".sh",
    ".yml",
    ".yaml",
    ".toml",
}

SKIP_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "dist-vendor",
    "build",
    ".vite",
    "coverage",
    "__pycache__",
    ".pytest_cache",
}

SKIP_FILES = {
    "pnpm-lock.yaml",
    "package-lock.json",
    "yarn.lock",
}

ALLOWED_CATEGORIES = ("interactive", "3d", "relight", "live2d", "image", "video")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")

PERSONAL_PATH_PATTERNS = [
    ("macOS absolute path", re.compile(r"/Users/[A-Za-z0-9._-]+/")),
    ("Linux home path", re.compile(r"/home/[A-Za-z0-9._-]+/")),
    ("Windows user path", re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+\\")),
]

# Secret patterns constructed cleanly to avoid tripping static secret scanners.
SECRET_PATTERNS = [
    ("Private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("Google API key", re.compile(r"\bAI" + r"za[0-9A-Za-z_-]{20,}")),
    ("Google OAuth token", re.compile(r"\bya" + r"29\.[0-9A-Za-z_-]{16,}")),
    ("Aliyun AK", re.compile(r"\bLT" + r"AI[0-9A-Za-z]{12,}")),
    ("Tencent AK", re.compile(r"\bAK" + r"ID[0-9A-Za-z]{13,}")),
    ("GitHub token", re.compile(r"\bgh" + r"[pousr]_[0-9A-Za-z]{30,}")),
    ("Generic API key", re.compile(r"\bsk" + r"-[0-9A-Za-z_-]{20,}")),
]

WEBGL_AUDIO_INDICATORS = (
    "WebGLRenderer",
    "from 'three'",
    'from "three"',
    "getContext('webgl",
    'getContext("webgl',
    "AudioContext",
    "webkitAudioContext",
    "requestAnimationFrame",
)

CLEANUP_INDICATORS = (
    "onBeforeUnmount",
    "beforeUnmount",
    "onUnmounted",
    "disconnectedCallback",
    ".dispose(",
    "dispose()",
    "cancelAnimationFrame",
)

VIEWPORT_LOCK_RE = re.compile(r"\b100v[wh]\b")


def is_test_file(path: Path) -> bool:
    name = path.name
    return (
        ".test." in name
        or ".spec." in name
        or "tests" in path.parts
        or "__tests__" in path.parts
    )


def discover_manifest(src_dir: Path, explicit: str | None) -> Path | None:
    if explicit:
        candidate = (src_dir / explicit).resolve()
        return candidate if candidate.is_file() else None

    preferred = [
        src_dir / "public" / "book" / "manifest.json",
        src_dir / "public" / "manifest.json",
        src_dir / "manifest.json",
    ]
    for path in preferred:
        if path.is_file():
            return path

    public_dir = src_dir / "public"
    if public_dir.is_dir():
        found = sorted(public_dir.glob("*/manifest.json"))
        if found:
            return found[0]

    exhibit_json = src_dir / "exhibit.json"
    if exhibit_json.is_file():
        return exhibit_json
    return None


def looks_like_asset_path(value: str) -> bool:
    s = value.strip()
    if not s or " " in s:
        return False
    lower = s.lower()
    if lower.startswith(("http://", "https://", "data:", "mailto:", "#")):
        return False
    ext = Path(s).suffix.lower()
    return ext in MEDIA_EXTENSIONS


def extract_manifest_assets(obj: Any) -> list[str]:
    paths: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, str) and looks_like_asset_path(node):
            paths.append(node.strip())

    walk(obj)
    return sorted(set(paths))


def safe_resolve_under(base_dir: Path, rel_path: str) -> Path | None:
    cleaned = rel_path.lstrip("/")
    try:
        resolved = (base_dir / cleaned).resolve()
        resolved.relative_to(base_dir.resolve())
        return resolved
    except ValueError:
        return None


def iter_project_files(src_dir: Path) -> list[Path]:
    collected: list[Path] = []
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        root_path = Path(root)
        for fname in sorted(files):
            if fname in SKIP_FILES:
                continue
            collected.append(root_path / fname)
    return collected


def discover_stage_components(src_dir: Path, explicit: str | None) -> list[Path]:
    if explicit:
        p = (src_dir / explicit).resolve()
        return [p] if p.is_file() else []

    candidates: list[Path] = []
    src_root = src_dir / "src"
    search_root = src_root if src_root.is_dir() else src_dir

    for p in iter_project_files(search_root):
        if is_test_file(p):
            continue
        if p.suffix.lower() not in {".vue", ".tsx", ".jsx", ".ts", ".js", ".svelte"}:
            continue
        stem_lower = p.stem.lower()
        if (
            stem_lower.endswith("stage")
            or stem_lower.endswith("viewer")
            or stem_lower.endswith("exhibit")
            or "components" in p.parts
        ):
            candidates.append(p)
    return sorted(set(candidates))


def read_text_safely(path: Path) -> str | None:
    try:
        raw = path.read_bytes()
        if b"\x00" in raw[:4096]:
            return None
        return raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cmd_audit(args: argparse.Namespace) -> int:
    src_dir = Path(args.src).expanduser().resolve()
    if not src_dir.is_dir():
        msg = f"Source directory does not exist: {args.src}"
        if args.json:
            print(json.dumps({"status": "fail", "errors": [msg]}, ensure_ascii=False, indent=2))
        else:
            print(f"[ERROR] {msg}", file=sys.stderr)
        return EXIT_VALIDATION

    errors: list[str] = []
    warnings: list[str] = []
    max_bytes = int(args.max_asset_mb * 1024 * 1024)

    # 1. Manifest validation & referenced runtime assets check
    manifest_path = discover_manifest(src_dir, args.manifest)
    manifest_rel: str | None = None
    referenced_assets: list[str] = []
    missing_assets: list[str] = []
    oversized_assets: list[dict[str, Any]] = []
    manifest_ok = False

    if manifest_path is None:
        if args.manifest:
            errors.append(f"Specified manifest not found: {args.manifest}")
        else:
            errors.append(
                "No declarative manifest.json found (checked public/book/manifest.json, public/manifest.json, manifest.json)"
            )
    else:
        manifest_rel = str(manifest_path.relative_to(src_dir))
        try:
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_ok = True
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Failed to parse {manifest_rel}: {exc}")
            manifest_data = None

        if manifest_data is not None:
            referenced_assets = extract_manifest_assets(manifest_data)
            manifest_dir = manifest_path.parent
            for rel_asset in referenced_assets:
                resolved = safe_resolve_under(manifest_dir, rel_asset)
                if resolved is None:
                    errors.append(f"Manifest asset escapes runtime directory: {rel_asset}")
                    continue
                if not resolved.is_file():
                    missing_assets.append(rel_asset)
                else:
                    size = resolved.stat().st_size
                    if size > max_bytes:
                        oversized_assets.append(
                            {
                                "path": rel_asset,
                                "size_mb": round(size / (1024 * 1024), 2),
                            }
                        )
            if missing_assets:
                errors.append(
                    f"{len(missing_assets)} referenced asset(s) missing under {manifest_dir.relative_to(src_dir)}: "
                    + ", ".join(missing_assets[:8])
                    + (" ..." if len(missing_assets) > 8 else "")
                )

            # Also check any oversized file inside the runtime manifest directory
            for fpath in iter_project_files(manifest_dir):
                size = fpath.stat().st_size
                if size > max_bytes:
                    rel_to_manifest = str(fpath.relative_to(manifest_dir))
                    if not any(item["path"] == rel_to_manifest for item in oversized_assets):
                        oversized_assets.append(
                            {
                                "path": rel_to_manifest,
                                "size_mb": round(size / (1024 * 1024), 2),
                            }
                        )
            for item in oversized_assets:
                warnings.append(
                    f"Oversized runtime asset ({item['size_mb']} MB > {args.max_asset_mb} MB): {item['path']}"
                )

    # 2. Component contract checks (assetBaseUrl, lifecycle dispose, viewport locks)
    if args.component and not (src_dir / args.component).is_file():
        errors.append(f"Specified component not found: {args.component}")

    stage_components = discover_stage_components(src_dir, args.component)
    src_root = src_dir / "src"
    code_files = [
        p
        for p in iter_project_files(src_root if src_root.is_dir() else src_dir)
        if p.suffix.lower() in SOURCE_EXTENSIONS and not is_test_file(p)
    ]

    stage_texts: list[tuple[Path, str]] = []
    for comp in stage_components:
        txt = read_text_safely(comp)
        if txt is not None:
            stage_texts.append((comp, txt))

    all_code_texts: list[tuple[Path, str]] = []
    for cf in code_files:
        txt = read_text_safely(cf)
        if txt is not None:
            all_code_texts.append((cf, txt))

    has_asset_base_url = any(
        ("assetBaseUrl" in txt or "asset-base-url" in txt) for _, txt in (stage_texts or all_code_texts)
    )
    if not stage_components:
        warnings.append(
            "No dedicated Stage/Viewer component detected under src/components/ (recommended: <Work>Stage.vue)"
        )
    if not has_asset_base_url:
        errors.append(
            "Missing injectable `assetBaseUrl` prop/option in Stage component or source code"
        )

    uses_webgl_or_audio = any(
        any(tok in txt for tok in WEBGL_AUDIO_INDICATORS) for _, txt in all_code_texts
    )
    has_unmount_hook = any(
        any(tok in txt for tok in ("onBeforeUnmount", "beforeUnmount", "onUnmounted", "disconnectedCallback"))
        for _, txt in (stage_texts or all_code_texts)
    )
    has_dispose_cleanup = any(
        any(tok in txt for tok in (".dispose(", "dispose()", "cancelAnimationFrame"))
        for _, txt in all_code_texts
    )
    has_any_cleanup = any(
        any(tok in txt for tok in CLEANUP_INDICATORS) for _, txt in all_code_texts
    )

    if uses_webgl_or_audio:
        if not (has_unmount_hook and has_dispose_cleanup):
            errors.append(
                "WebGL/Canvas/Audio usage detected without both unmount lifecycle hook (e.g. onBeforeUnmount) and resource disposal (dispose()/cancelAnimationFrame)"
            )
    elif not has_any_cleanup and stage_components:
        warnings.append("No explicit component unmount cleanup hook detected")

    # Check viewport locks (`100vw` / `100vh`) in components and styles
    viewport_lock_hits: list[str] = []
    for cf, txt in all_code_texts:
        if cf.suffix.lower() in {".vue", ".css", ".scss", ".tsx", ".jsx"}:
            for idx, line in enumerate(txt.splitlines(), 1):
                if "scan:allow" in line:
                    continue
                if VIEWPORT_LOCK_RE.search(line):
                    rel = str(cf.relative_to(src_dir))
                    viewport_lock_hits.append(f"{rel}:{idx}")
    if viewport_lock_hits:
        warnings.append(
            "Viewport-locked CSS units (100vw/100vh) detected — prefer container-relative 100% sizing for gallery embedding: "
            + ", ".join(viewport_lock_hits[:6])
        )

    # Check Vite relative base if vite.config.* exists
    vite_base_ok: bool | None = None
    vite_cfg_txt = ""
    vite_cfg_name = ""
    for cfg_name in ("vite.config.ts", "vite.config.js", "vite.config.mts", "vite.config.mjs"):
        cfg_path = src_dir / cfg_name
        if cfg_path.is_file():
            vite_cfg_name = cfg_name
            vite_cfg_txt = read_text_safely(cfg_path) or ""
            vite_base_ok = bool(re.search(r"""base\s*:\s*['"]\./['"]""", vite_cfg_txt))
            if not vite_base_ok:
                warnings.append(
                    f"{cfg_name} does not declare `base: './'` — relative base is recommended for subpath/embedded builds"
                )
            break

    # 2b. Optional exhibit.json schema, single-source i18n & CN/EN specs parity check
    exhibit_card_path = src_dir / "exhibit.json"
    exhibit_card_ok: bool | None = None
    exhibit_i18n_en: bool | None = None
    exhibit_i18n_specs_parity: bool | None = None
    is_iframe_exhibit = (src_dir / "embed.html").is_file()
    if exhibit_card_path.is_file():
        try:
            card_data = json.loads(exhibit_card_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Failed to parse exhibit.json: {exc}")
            card_data = None
            exhibit_card_ok = False
        if isinstance(card_data, dict):
            if card_data.get("mode") == "iframe":
                is_iframe_exhibit = True
            has_schema = card_data.get("schemaVersion") == 1
            has_modes = isinstance(card_data.get("modes"), list) and len(card_data["modes"]) > 0
            i18n_obj = card_data.get("i18n") if isinstance(card_data.get("i18n"), dict) else None
            cn_meta = i18n_obj.get("cn") if isinstance(i18n_obj, dict) else None
            en_meta = i18n_obj.get("en") if isinstance(i18n_obj, dict) else None
            exhibit_i18n_en = isinstance(en_meta, dict) and bool(en_meta.get("title"))
            exhibit_card_ok = has_schema and has_modes
            if not has_schema:
                warnings.append("exhibit.json is missing `schemaVersion: 1`")
            if not has_modes:
                warnings.append("exhibit.json is missing non-empty `modes` array (e.g. ['cover', 'interactive'])")
            if not exhibit_i18n_en:
                warnings.append("exhibit.json is missing `i18n.en.title` metadata for bilingual galleries")

            cn_specs = cn_meta.get("specs") if isinstance(cn_meta, dict) else None
            en_specs = en_meta.get("specs") if isinstance(en_meta, dict) else None
            if cn_specs is not None or en_specs is not None:
                if not isinstance(cn_specs, list) or not isinstance(en_specs, list):
                    exhibit_i18n_specs_parity = False
                    warnings.append(
                        "exhibit.json `i18n.cn.specs` and `i18n.en.specs` must both be arrays when specs are declared"
                    )
                elif len(cn_specs) != len(en_specs):
                    exhibit_i18n_specs_parity = False
                    warnings.append(
                        f"exhibit.json i18n specs parity mismatch: cn has {len(cn_specs)} row(s) vs en has {len(en_specs)} row(s)"
                    )
                else:
                    exhibit_i18n_specs_parity = True

    # 2c. Shared-vendor importmap hygiene for iframe exhibits using Vue/Three
    uses_heavy_vendor = any(
        re.search(r"""(?:from\s+|import\s*\(\s*)['"](?:vue|three(?:/[^'"]*)?)['"]""", txt)
        for _, txt in all_code_texts
    )
    shared_vendor_ready: bool | None = None
    if is_iframe_exhibit and uses_heavy_vendor and vite_cfg_txt:
        has_importmap_cfg = ("importmap" in vite_cfg_txt or "VITE_SHARED_VENDOR_BASE" in vite_cfg_txt) and (
            "external" in vite_cfg_txt
        )
        dist_embed = src_dir / "dist" / "embed.html"
        dist_importmap_ok = True
        if dist_embed.is_file():
            embed_txt = read_text_safely(dist_embed) or ""
            im_match = re.search(r"""type\s*=\s*['"]importmap['"]""", embed_txt)
            mod_match = re.search(r"""type\s*=\s*['"]module['"]""", embed_txt)
            if im_match is None:
                dist_importmap_ok = False
                warnings.append(
                    "dist/embed.html is missing `<script type=\"importmap\">` for shared vendor resolution"
                )
            elif mod_match is not None and im_match.start() > mod_match.start():
                dist_importmap_ok = False
                warnings.append(
                    "dist/embed.html declares `<script type=\"importmap\">` after `<script type=\"module\">` — importmap must precede module scripts"
                )
        shared_vendor_ready = has_importmap_cfg and dist_importmap_ok
        if not has_importmap_cfg:
            warnings.append(
                f"{vite_cfg_name} does not configure shared-vendor `importmap` + `external` for iframe build — prefer versioned `_shared/vendor` to avoid duplicating Vue/Three bundles"
            )

    # 2d. Multi-language & host locale sync check (SET_LOCALE / locale prop)
    has_locale_sync = any(
        ("SET_LOCALE" in txt or "locale" in txt) for _, txt in all_code_texts
    )
    is_bilingual_or_iframe = exhibit_card_path.is_file() or any(
        "postMessage" in txt for _, txt in all_code_texts
    )
    if all_code_texts and is_bilingual_or_iframe and not has_locale_sync:
        warnings.append(
            "No `SET_LOCALE` handler or `locale` prop detected — add zh/en host locale sync for bilingual galleries"
        )

    # 3. Secret & personal absolute path scan across project text files
    leak_hits: list[str] = []
    for fpath in iter_project_files(src_dir):
        if fpath.suffix.lower() not in TEXT_SCAN_EXTENSIONS:
            continue
        txt = read_text_safely(fpath)
        if txt is None:
            continue
        rel = str(fpath.relative_to(src_dir))
        for idx, line in enumerate(txt.splitlines(), 1):
            if "scan:allow" in line:
                continue
            for label, rx in PERSONAL_PATH_PATTERNS:
                if rx.search(line):
                    leak_hits.append(f"{label} at {rel}:{idx}")
            for label, rx in SECRET_PATTERNS:
                if rx.search(line):
                    leak_hits.append(f"{label} at {rel}:{idx}")

    if leak_hits:
        errors.append(
            f"Found {len(leak_hits)} personal path or secret pattern(s): "
            + "; ".join(leak_hits[:6])
            + (" ..." if len(leak_hits) > 6 else "")
        )

    status = "pass" if not errors else "fail"
    report: dict[str, Any] = {
        "status": status,
        "src": str(src_dir.name),
        "manifest": manifest_rel,
        "components": [str(p.relative_to(src_dir)) for p in stage_components],
        "checks": {
            "manifest_valid": manifest_ok,
            "assets_complete": manifest_ok and len(missing_assets) == 0,
            "asset_base_url_injectable": has_asset_base_url,
            "lifecycle_cleanup_ready": (has_unmount_hook and has_dispose_cleanup)
            if uses_webgl_or_audio
            else has_any_cleanup,
            "uses_webgl_or_audio": uses_webgl_or_audio,
            "vite_relative_base": vite_base_ok,
            "shared_vendor_ready": shared_vendor_ready,
            "exhibit_json_valid": exhibit_card_ok,
            "exhibit_i18n_en": exhibit_i18n_en,
            "exhibit_i18n_specs_parity": exhibit_i18n_specs_parity,
            "locale_sync_ready": has_locale_sync,
            "zero_leaks_or_personal_paths": len(leak_hits) == 0,
        },
        "stats": {
            "referenced_assets": len(referenced_assets),
            "missing_assets": len(missing_assets),
            "oversized_assets": len(oversized_assets),
            "scanned_code_files": len(code_files),
        },
        "warnings": warnings,
        "errors": errors,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        badge = "PASS" if status == "pass" else "FAIL"
        print(f"[{badge}] Exhibit contract audit for '{src_dir.name}'")
        print(f"  Manifest   : {manifest_rel or '(none)'} ({len(referenced_assets)} referenced assets)")
        print(f"  Components : {', '.join(report['components']) or '(none detected)'}")
        print(f"  assetBaseUrl: {'yes' if has_asset_base_url else 'NO'}")
        print(
            f"  Lifecycle  : {'ok' if report['checks']['lifecycle_cleanup_ready'] else 'MISSING'} "
            f"(webgl/audio={'yes' if uses_webgl_or_audio else 'no'})"
        )
        print(f"  Leaks scan : {'clean' if not leak_hits else f'{len(leak_hits)} hit(s)'}")
        if warnings:
            print("  Warnings:")
            for w in warnings:
                print(f"    - [WARN] {w}")
        if errors:
            print("  Errors:")
            for e in errors:
                print(f"    - [FAIL] {e}")

    return EXIT_OK if status == "pass" else EXIT_VALIDATION


def detect_cover_from_manifest(manifest_data: Any) -> str | None:
    if not isinstance(manifest_data, dict):
        return None
    cover = manifest_data.get("cover")
    if isinstance(cover, str) and looks_like_asset_path(cover):
        return cover
    if isinstance(cover, dict):
        page = cover.get("page")
        if isinstance(page, dict):
            for key in ("webp", "png", "jpg"):
                val = page.get(key)
                if isinstance(val, str) and looks_like_asset_path(val):
                    return val
        for key in ("webp", "png", "image"):
            val = cover.get(key)
            if isinstance(val, str) and looks_like_asset_path(val):
                return val
    return None


def cmd_scaffold_manifest(args: argparse.Namespace) -> int:
    src_dir = Path(args.src).expanduser().resolve()
    if not src_dir.is_dir():
        print(f"[ERROR] Source directory does not exist: {args.src}", file=sys.stderr)
        return EXIT_VALIDATION

    if not SLUG_RE.match(args.id):
        print(
            f"[ERROR] Invalid --id '{args.id}': must match ^[a-z0-9][a-z0-9_-]{{1,63}}$",
            file=sys.stderr,
        )
        return EXIT_VALIDATION

    if args.category not in ALLOWED_CATEGORIES:
        print(
            f"[ERROR] Invalid --category '{args.category}': choose from {', '.join(ALLOWED_CATEGORIES)}",
            file=sys.stderr,
        )
        return EXIT_VALIDATION

    manifest_path = discover_manifest(src_dir, args.manifest)
    manifest_rel = str(manifest_path.relative_to(src_dir)) if manifest_path else None
    manifest_data: Any = None
    asset_count = 0
    cover_rel: str | None = None
    subtitle = args.subtitle or ""

    if manifest_path is not None:
        try:
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            asset_count = len(extract_manifest_assets(manifest_data))
            cover_rel = detect_cover_from_manifest(manifest_data)
            if not subtitle and isinstance(manifest_data, dict):
                sub = manifest_data.get("subtitle")
                if isinstance(sub, str):
                    subtitle = sub
        except (OSError, json.JSONDecodeError):
            manifest_data = None

    stage_components = discover_stage_components(src_dir, args.component)
    primary_comp = stage_components[0] if stage_components else None
    comp_rel = str(primary_comp.relative_to(src_dir)) if primary_comp else None
    comp_name = primary_comp.stem if primary_comp else "ExhibitStage"

    default_base = "./media"
    if manifest_path is not None:
        try:
            rel_parent = manifest_path.parent.relative_to(src_dir / "public")
            default_base = f"./{rel_parent.as_posix()}" if str(rel_parent) != "." else "."
        except ValueError:
            rel_parent = manifest_path.parent.relative_to(src_dir)
            default_base = f"./{rel_parent.as_posix()}" if str(rel_parent) != "." else "."

    code_texts = [
        read_text_safely(p) or ""
        for p in iter_project_files(src_dir / "src" if (src_dir / "src").is_dir() else src_dir)
        if p.suffix.lower() in SOURCE_EXTENSIONS and not is_test_file(p)
    ]
    uses_webgl = any(
        any(tok in t for tok in ("WebGLRenderer", "from 'three'", 'from "three"', "webgl"))
        for t in code_texts
    )
    uses_audio = any(("AudioContext" in t or "webkitAudioContext" in t) for t in code_texts)

    exhibit_card: dict[str, Any] = {
        "schemaVersion": 1,
        "id": args.id,
        "title": args.title,
        "subtitle": subtitle,
        "category": args.category,
        "entry": {
            "type": "vue-component" if (comp_rel and comp_rel.endswith(".vue")) else "web-component",
            "component": comp_name,
            "componentPath": comp_rel,
            "assetBaseUrlProp": "assetBaseUrl",
            "defaultAssetBaseUrl": default_base,
        },
        "media": {
            "manifest": manifest_rel,
            "cover": cover_rel,
            "assetCount": asset_count,
        },
        "capabilities": {
            "webgl": uses_webgl,
            "audio": uses_audio,
            "responsive": True,
        },
    }

    payload = json.dumps(exhibit_card, ensure_ascii=False, indent=2) + "\n"
    if args.out == "-":
        sys.stdout.write(payload)
        return EXIT_OK

    out_path = Path(args.out).expanduser().resolve() if args.out else (src_dir / "exhibit.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(payload, encoding="utf-8")
    print(f"[OK] Wrote exhibit card manifest: {out_path.name} (id={args.id}, assets={asset_count})")
    return EXIT_OK


def cmd_stage_bundle(args: argparse.Namespace) -> int:
    src_dir = Path(args.src).expanduser().resolve()
    if not src_dir.is_dir():
        print(f"[ERROR] Source directory does not exist: {args.src}", file=sys.stderr)
        return EXIT_VALIDATION

    manifest_path = safe_resolve_under(src_dir, args.manifest)
    if manifest_path is None or not manifest_path.is_file():
        print(f"[ERROR] Manifest file not found under source dir: {args.manifest}", file=sys.stderr)
        return EXIT_VALIDATION

    try:
        manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[ERROR] Invalid manifest JSON: {exc}", file=sys.stderr)
        return EXIT_VALIDATION

    manifest_dir = manifest_path.parent
    referenced_assets = extract_manifest_assets(manifest_data)
    missing: list[str] = []
    copy_plan: list[tuple[Path, str]] = [(manifest_path, manifest_path.name)]

    for rel_asset in referenced_assets:
        resolved = safe_resolve_under(manifest_dir, rel_asset)
        if resolved is None:
            print(f"[ERROR] Path traversal rejected in manifest: {rel_asset}", file=sys.stderr)
            return EXIT_VALIDATION
        if not resolved.is_file():
            missing.append(rel_asset)
        else:
            copy_plan.append((resolved, rel_asset.lstrip("/")))

    if missing:
        print(
            f"[ERROR] Cannot stage bundle — {len(missing)} referenced asset(s) missing: "
            + ", ".join(missing[:10]),
            file=sys.stderr,
        )
        return EXIT_VALIDATION

    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    staged_files: list[dict[str, Any]] = []
    total_bytes = 0
    ext_counts: dict[str, int] = {}

    for src_file, rel_dest in copy_plan:
        dest_file = safe_resolve_under(out_dir, rel_dest)
        if dest_file is None:
            print(f"[ERROR] Unsafe destination path: {rel_dest}", file=sys.stderr)
            return EXIT_VALIDATION
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dest_file)
        size = dest_file.stat().st_size
        total_bytes += size
        ext = dest_file.suffix.lower() or "(none)"
        ext_counts[ext] = ext_counts.get(ext, 0) + 1
        staged_files.append(
            {
                "path": Path(rel_dest).as_posix(),
                "bytes": size,
                "sha256": sha256_file(dest_file),
            }
        )

    bundle_report = {
        "schemaVersion": 1,
        "manifest": manifest_path.name,
        "fileCount": len(staged_files),
        "totalBytes": total_bytes,
        "totalMB": round(total_bytes / (1024 * 1024), 3),
        "extensions": dict(sorted(ext_counts.items())),
        "files": staged_files,
    }
    report_path = out_dir / "bundle-report.json"
    report_path.write_text(
        json.dumps(bundle_report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if args.json:
        print(json.dumps(bundle_report, ensure_ascii=False, indent=2))
    else:
        print(
            f"[OK] Staged {bundle_report['fileCount']} runtime files "
            f"({bundle_report['totalMB']} MB) -> {out_dir.name}/bundle-report.json"
        )
    return EXIT_OK


def _git_recent_commit_count(root_dir: Path, subdir_name: str, days: int) -> int:
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(root_dir),
                "log",
                f"--since={days} days ago",
                "--oneline",
                "--",
                subdir_name,
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return 0
        return sum(1 for line in proc.stdout.splitlines() if line.strip())
    except (OSError, subprocess.SubprocessError):
        return 0


def _looks_like_exhibit_dir(candidate: Path) -> bool:
    if (candidate / "exhibit.json").is_file() or (candidate / "embed.html").is_file():
        return True
    if discover_manifest(candidate, None) is not None:
        return True
    if (candidate / "package.json").is_file() and (candidate / "src").is_dir():
        return True
    return False


def cmd_discover(args: argparse.Namespace) -> int:
    root_dir = Path(args.root).expanduser().resolve()
    if not root_dir.is_dir():
        print(f"[ERROR] Exhibits root directory does not exist: {args.root}", file=sys.stderr)
        return EXIT_VALIDATION

    days = max(1, int(args.days))
    cutoff_ts = time.time() - days * 86400
    exhibits: list[dict[str, Any]] = []

    for child in sorted(root_dir.iterdir(), key=lambda p: p.name):
        if not child.is_dir() or child.name.startswith(".") or child.name in SKIP_DIRS:
            continue
        if not _looks_like_exhibit_dir(child):
            continue

        exhibit_id = child.name
        title = child.name
        version = ""
        mode = "iframe" if (child / "embed.html").is_file() else "native"
        exhibit_json_path = child / "exhibit.json"
        if exhibit_json_path.is_file():
            try:
                data = json.loads(exhibit_json_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    if isinstance(data.get("id"), str) and data["id"].strip():
                        exhibit_id = data["id"].strip()
                    if isinstance(data.get("title"), str) and data["title"].strip():
                        title = data["title"].strip()
                    elif isinstance(data.get("i18n"), dict):
                        cn = data["i18n"].get("cn")
                        if isinstance(cn, dict) and isinstance(cn.get("title"), str) and cn["title"].strip():
                            title = cn["title"].strip()
                    if isinstance(data.get("version"), str):
                        version = data["version"].strip()
                    if isinstance(data.get("mode"), str) and data["mode"].strip():
                        mode = data["mode"].strip()
            except (OSError, json.JSONDecodeError):
                pass

        latest_mtime = 0.0
        recent_files = 0
        for p in iter_project_files(child):
            try:
                mtime = p.stat().st_mtime
            except OSError:
                continue
            if mtime > latest_mtime:
                latest_mtime = mtime
            if mtime >= cutoff_ts:
                recent_files += 1

        recent_commits = _git_recent_commit_count(root_dir, child.name, days)
        last_iso = (
            datetime.fromtimestamp(latest_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if latest_mtime > 0
            else ""
        )
        exhibits.append(
            {
                "dir": child.name,
                "id": exhibit_id,
                "title": title,
                "version": version,
                "mode": mode,
                "recentCommits": recent_commits,
                "recentFilesChanged": recent_files,
                "lastModifiedTs": round(latest_mtime, 3),
                "lastModifiedIso": last_iso,
            }
        )

    exhibits.sort(
        key=lambda item: (
            -item["recentCommits"],
            -item["recentFilesChanged"],
            -item["lastModifiedTs"],
            item["dir"],
        )
    )

    payload = {
        "schemaVersion": 1,
        "windowDays": days,
        "count": len(exhibits),
        "exhibits": exhibits,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        if not exhibits:
            print("[INFO] No exhibit projects found.")
        else:
            for idx, item in enumerate(exhibits, 1):
                ver = f" {item['version']}" if item["version"] else ""
                print(
                    f"{idx}. {item['title']} ({item['dir']}, id={item['id']}{ver}, {item['mode']}) "
                    f"— {days}d commits={item['recentCommits']}, recentFiles={item['recentFilesChanged']}, "
                    f"updated={item['lastModifiedIso'] or '-'}"
                )
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="exhibit_audit.py",
        description="Audit exhibit component contracts, scaffold gallery card manifests, and stage runtime media bundles.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Audit an exhibit project for component-contract readiness")
    p_audit.add_argument("--src", required=True, help="Path to source exhibit project directory")
    p_audit.add_argument("--component", help="Relative path to primary Stage component")
    p_audit.add_argument("--manifest", help="Relative path to runtime manifest.json")
    p_audit.add_argument(
        "--max-asset-mb",
        type=float,
        default=5.0,
        help="Warn when a runtime media asset exceeds this size in MB (default: 5.0)",
    )
    p_audit.add_argument("--json", action="store_true", help="Output structured JSON report")
    p_audit.set_defaults(func=cmd_audit)

    p_scaffold = sub.add_parser(
        "scaffold-manifest",
        help="Generate a clean generic exhibit.json card manifest for gallery registration",
    )
    p_scaffold.add_argument("--src", required=True, help="Path to source exhibit project directory")
    p_scaffold.add_argument("--id", required=True, help="URL-safe slug ID (e.g. bianjing-dream)")
    p_scaffold.add_argument("--title", required=True, help="Display title of the exhibit")
    p_scaffold.add_argument("--subtitle", default="", help="Optional short subtitle")
    p_scaffold.add_argument(
        "--category",
        default="interactive",
        choices=ALLOWED_CATEGORIES,
        help="Exhibit category (default: interactive)",
    )
    p_scaffold.add_argument("--component", help="Relative path to primary Stage component")
    p_scaffold.add_argument("--manifest", help="Relative path to runtime manifest.json")
    p_scaffold.add_argument("--out", help="Output file path (default: <src>/exhibit.json, or '-' for stdout)")
    p_scaffold.set_defaults(func=cmd_scaffold_manifest)

    p_discover = sub.add_parser(
        "discover",
        help="Scan an exhibits root directory and rank candidate exhibits by recent update frequency",
    )
    p_discover.add_argument("--root", required=True, help="Root directory containing standalone exhibit projects")
    p_discover.add_argument(
        "--days",
        type=int,
        default=30,
        help="Lookback window in days for commit/file update frequency (default: 30)",
    )
    p_discover.add_argument("--json", action="store_true", help="Output structured JSON list")
    p_discover.set_defaults(func=cmd_discover)

    p_bundle = sub.add_parser(
        "stage-bundle",
        help="Copy only manifest-referenced runtime assets into a clean delivery bundle",
    )
    p_bundle.add_argument("--src", required=True, help="Path to source exhibit project directory")
    p_bundle.add_argument("--manifest", required=True, help="Relative path to runtime manifest.json")
    p_bundle.add_argument("--out", required=True, help="Output directory for the staged runtime bundle")
    p_bundle.add_argument("--json", action="store_true", help="Print bundle-report JSON to stdout")
    p_bundle.set_defaults(func=cmd_stage_bundle)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else EXIT_VALIDATION
        return EXIT_OK if code == 0 else EXIT_VALIDATION

    try:
        return int(args.func(args))
    except Exception as exc:  # pragma: no cover
        print(f"[ERROR] Unexpected runtime failure: {exc}", file=sys.stderr)
        return EXIT_RUNTIME


if __name__ == "__main__":
    sys.exit(main())
