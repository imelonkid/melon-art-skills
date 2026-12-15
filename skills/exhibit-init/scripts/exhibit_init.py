#!/usr/bin/env python3
"""
exhibit-init: Scaffold a gallery-ready interactive exhibit project (iframe or native)
aligned with Banana Cooker / melon-art-skills 5-point exhibit standards.
Pure Python 3 standard library.

Exit codes:
  0 - Success
  1 - Unexpected runtime error
  2 - Validation failure or invalid arguments
  3 - Missing required dependency
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

EXIT_OK = 0
EXIT_RUNTIME = 1
EXIT_VALIDATION = 2
EXIT_DEPENDENCY = 3

ALLOWED_MODES = ("iframe", "native")
ALLOWED_CATEGORIES = ("interactive", "3d", "relight", "live2d", "image", "video")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
VERSION_RE = re.compile(r"^v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")


def to_pascal_case(slug: str) -> str:
    parts = [p for p in re.split(r"[-_]+", slug) if p]
    return "".join(p[:1].upper() + p[1:] for p in parts) or "Exhibit"


def default_en_title(slug: str) -> str:
    parts = [p for p in re.split(r"[-_]+", slug) if p]
    return " ".join(p[:1].upper() + p[1:] for p in parts) or "Interactive Exhibit"


def build_cover_svg(title_en: str, slug: str) -> str:
    safe_title = title_en.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">
  <rect width="1280" height="720" fill="#FAF7F2"/>
  <rect x="32" y="32" width="1216" height="656" rx="18" fill="#F3EDE2" stroke="#D8CBB8" stroke-width="2"/>
  <text x="640" y="340" text-anchor="middle" font-family="Georgia, serif" font-size="44" fill="#1F1C18">{safe_title}</text>
  <text x="640" y="395" text-anchor="middle" font-family="monospace" font-size="20" fill="#884E0D">EXHIBIT · {slug.upper()}</text>
</svg>
"""


def build_i18n_ts(title_zh: str, title_en: str) -> str:
    return f"""export type Locale = 'zh' | 'en';

export const MESSAGES: Record<Locale, Record<string, string>> = {{
  zh: {{
    title: {json.dumps(title_zh, ensure_ascii=False)},
    loading: '正在加载展品…',
    webglFallback: '当前浏览器不支持 WebGL，已切换为静态预览。',
    mute: '静音',
    unmute: '开启声音',
    reset: '复位',
  }},
  en: {{
    title: {json.dumps(title_en, ensure_ascii=False)},
    loading: 'Loading exhibit...',
    webglFallback: 'WebGL is unavailable in this browser. Showing static preview.',
    mute: 'Mute',
    unmute: 'Unmute',
    reset: 'Reset',
  }},
}};

export function detectInitialLocale(): Locale {{
  if (typeof window !== 'undefined') {{
    const lang = new URLSearchParams(window.location.search).get('lang');
    if (lang === 'en' || lang === 'zh') return lang;
  }}
  return 'zh';
}}

export function createTranslator(locale: Locale) {{
  return (key: string): string => MESSAGES[locale]?.[key] ?? MESSAGES.zh[key] ?? key;
}}
"""


def build_engine_ts() -> str:
    return """import type { Locale } from '../i18n';

export interface ExhibitEngineOptions {
  container: HTMLElement;
  assetBaseUrl: string;
  featured?: boolean;
  locale?: Locale;
}

export function resolveAssetUrl(baseUrl: string, relPath: string): string {
  const cleanBase = baseUrl.replace(/\\/+$/, '');
  const cleanRel = relPath.replace(/^\\/+/, '');
  return `${cleanBase}/${cleanRel}`;
}

export function isWebGLAvailable(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(canvas.getContext('webgl2') || canvas.getContext('webgl'));
  } catch {
    return false;
  }
}

export class ExhibitEngine {
  private container: HTMLElement;
  private assetBaseUrl: string;
  private featured: boolean;
  private locale: Locale;
  private muted = true;
  private paused = false;
  private rafId: number | null = null;
  private resizeObserver: ResizeObserver | null = null;
  private disposed = false;

  constructor(opts: ExhibitEngineOptions) {
    this.container = opts.container;
    this.assetBaseUrl = opts.assetBaseUrl;
    this.featured = Boolean(opts.featured);
    this.locale = opts.locale ?? 'zh';
  }

  async mount(): Promise<void> {
    if (this.disposed) return;
    const manifestUrl = resolveAssetUrl(this.assetBaseUrl, 'manifest.json');
    try {
      await fetch(manifestUrl);
    } catch {
      // Allow offline/static initialization to continue gracefully.
    }
    if (typeof ResizeObserver !== 'undefined') {
      this.resizeObserver = new ResizeObserver(() => this.resize());
      this.resizeObserver.observe(this.container);
    }
    this.tick();
  }

  private tick = () => {
    if (this.disposed || this.paused) return;
    this.rafId = window.requestAnimationFrame(this.tick);
  };

  resize(): void {
    // Update renderer viewport to match container dimensions (never 100vw/100vh).
  }

  setLocale(next: Locale): void {
    this.locale = next;
  }

  setMuted(muted: boolean): void {
    this.muted = muted;
  }

  isMuted(): boolean {
    return this.muted;
  }

  isFeatured(): boolean {
    return this.featured;
  }

  getLocale(): Locale {
    return this.locale;
  }

  pause(): void {
    this.paused = true;
    if (this.rafId !== null) {
      window.cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
  }

  resume(): void {
    if (!this.paused || this.disposed) return;
    this.paused = false;
    this.tick();
  }

  reset(): void {
    // Reset camera/state without hijacking page scroll in featured mode.
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    if (this.rafId !== null) {
      window.cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    if (this.resizeObserver) {
      this.resizeObserver.disconnect();
      this.resizeObserver = null;
    }
  }
}
"""


def build_stage_vue(component_name: str) -> str:
    return f"""<script setup lang="ts">
import {{ computed, onBeforeUnmount, onMounted, ref, watch }} from 'vue';
import {{ ExhibitEngine, isWebGLAvailable, resolveAssetUrl }} from '../engine';
import {{ createTranslator, type Locale }} from '../i18n';

const props = withDefaults(
  defineProps<{{
    assetBaseUrl?: string;
    featured?: boolean;
    locale?: Locale;
  }}>(),
  {{
    assetBaseUrl: './media',
    featured: false,
    locale: 'zh',
  }},
);

const rootEl = ref<HTMLElement | null>(null);
const webglReady = ref(true);
const muted = ref(true);
let engine: ExhibitEngine | null = null;

const t = computed(() => createTranslator(props.locale));
const coverUrl = computed(() => resolveAssetUrl(props.assetBaseUrl, 'cover.svg'));

function toggleMute() {{
  muted.value = !muted.value;
  engine?.setMuted(muted.value);
}}

function resetView() {{
  engine?.reset();
}}

watch(
  () => props.locale,
  (next) => {{
    engine?.setLocale(next);
  }},
);

onMounted(async () => {{
  webglReady.value = isWebGLAvailable();
  if (!rootEl.value || !webglReady.value) return;
  engine = new ExhibitEngine({{
    container: rootEl.value,
    assetBaseUrl: props.assetBaseUrl,
    featured: props.featured,
    locale: props.locale,
  }});
  await engine.mount();
}});

onBeforeUnmount(() => {{
  engine?.dispose();
  engine = null;
}});
</script>

<template>
  <div ref="rootEl" class="exhibit-stage" :data-component="{json.dumps(component_name)}">
    <img v-if="!webglReady" :src="coverUrl" :alt="t('title')" class="fallback-cover" />
    <div v-if="!webglReady" class="fallback-note">{{{{ t('webglFallback') }}}}</div>

    <!-- Bottom-right dark frosted-glass floating capsule (StageFloatingBar contract) -->
    <div class="stage-floating-bar">
      <div class="sfb-capsule">
        <button type="button" :class="['sfb-btn', {{ 'is-active': !muted }}]" @click="toggleMute">
          {{{{ muted ? t('unmute') : t('mute') }}}}
        </button>
        <button type="button" class="sfb-btn" @click="resetView">
          {{{{ t('reset') }}}}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.exhibit-stage {{
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 360px;
  overflow: hidden;
  background: #faf7f2;
}}
.fallback-cover {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}}
.fallback-note {{
  position: absolute;
  left: 16px;
  top: 16px;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(24, 19, 14, 0.72);
  color: #fff8ee;
  font-size: 12px;
}}
.stage-floating-bar {{
  position: absolute;
  left: 22px;
  right: 22px;
  bottom: 18px;
  display: flex;
  justify-content: flex-end;
  pointer-events: none;
}}
.sfb-capsule {{
  pointer-events: auto;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 4px;
  border-radius: 999px;
  background: rgba(24, 19, 14, 0.48);
  backdrop-filter: blur(16px) saturate(140%);
  -webkit-backdrop-filter: blur(16px) saturate(140%);
  border: 1px solid rgba(255, 240, 215, 0.24);
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.28);
}}
.sfb-btn {{
  border: 0;
  background: transparent;
  color: rgba(255, 248, 238, 0.9);
  padding: 7px 14px;
  border-radius: 999px;
  font-size: 13px;
  cursor: pointer;
}}
.sfb-btn.is-active {{
  background: #f2c572;
  color: #241b12;
  font-weight: 600;
}}
</style>
"""


def build_bridge_ts() -> str:
    return """import { ExhibitEngine } from './engine';
import { detectInitialLocale, type Locale } from './i18n';

interface HostMessage {
  protocolVersion: 1;
  instanceId?: string;
  type: 'INIT' | 'SET_LOCALE' | 'PAUSE' | 'RESUME' | 'ACTION' | 'DESTROY';
  payload?: {
    assetBaseUrl?: string;
    featured?: boolean;
    locale?: Locale;
    action?: string;
  };
}

let engine: ExhibitEngine | null = null;
let instanceId = '';

function applyDocumentLocale(loc: Locale) {
  document.documentElement.lang = loc === 'en' ? 'en' : 'zh-CN';
}

function handleMessage(event: MessageEvent<HostMessage>) {
  const msg = event.data;
  if (!msg || msg.protocolVersion !== 1) return;

  if (msg.type === 'INIT') {
    instanceId = msg.instanceId ?? '';
    const locale = msg.payload?.locale ?? detectInitialLocale();
    applyDocumentLocale(locale);
    const root = document.getElementById('app');
    if (root) {
      engine?.dispose();
      engine = new ExhibitEngine({
        container: root,
        assetBaseUrl: msg.payload?.assetBaseUrl ?? './media',
        featured: Boolean(msg.payload?.featured),
        locale,
      });
      void engine.mount();
    }
    return;
  }

  if (msg.type === 'SET_LOCALE' && msg.payload?.locale) {
    applyDocumentLocale(msg.payload.locale);
    engine?.setLocale(msg.payload.locale);
    return;
  }

  if (msg.type === 'PAUSE') {
    engine?.pause();
    return;
  }

  if (msg.type === 'RESUME') {
    engine?.resume();
    return;
  }

  if (msg.type === 'ACTION') {
    if (msg.payload?.action === 'mute') {
      engine?.setMuted(!(engine?.isMuted() ?? true));
    } else if (msg.payload?.action === 'reset') {
      engine?.reset();
    }
    return;
  }

  if (msg.type === 'DESTROY') {
    engine?.dispose();
    engine = null;
    window.removeEventListener('message', handleMessage);
  }
}

window.addEventListener('message', handleMessage);
window.addEventListener('beforeunload', () => {
  engine?.dispose();
  engine = null;
});

if (window.parent && window.parent !== window) {
  window.parent.postMessage({ protocolVersion: 1, instanceId, type: 'READY' }, '*');
}
"""


def build_embed_html(title_zh: str) -> str:
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title_zh}</title>
  <style>
    html, body, #app {{ margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; background: #faf7f2; }}
  </style>
</head>
<body>
  <div id="app"></div>
  <script type="module" src="./src/bridge.ts"></script>
</body>
</html>
"""


def build_vite_config(mode: str) -> str:
    if mode == "iframe":
        return """import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  build: {
    rollupOptions: {
      input: 'embed.html',
    },
  },
});
"""
    return """import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
});
"""


def cmd_init(args: argparse.Namespace) -> int:
    slug = args.id.strip()
    if not SLUG_RE.match(slug):
        print(
            f"[ERROR] Invalid exhibit id '{slug}' (must match ^[a-z0-9][a-z0-9_-]{{1,63}}$)",
            file=sys.stderr,
        )
        return EXIT_VALIDATION

    version = args.version.strip()
    if not VERSION_RE.match(version):
        print(f"[ERROR] Invalid version '{version}' (expected semver like v1.0.0)", file=sys.stderr)
        return EXIT_VALIDATION

    out_dir = Path(args.out).expanduser().resolve()
    if out_dir.exists() and any(out_dir.iterdir()) and not args.force:
        print(
            f"[ERROR] Target directory is not empty: {out_dir} (pass --force to overwrite)",
            file=sys.stderr,
        )
        return EXIT_VALIDATION

    title_zh = args.title.strip()
    title_en = (args.title_en or "").strip() or default_en_title(slug)
    component_name = f"{to_pascal_case(slug)}Stage"
    asset_prefix = f"works/{slug}/{version}"

    files: dict[str, str] = {}

    exhibit_json: dict[str, Any] = {
        "schemaVersion": 1,
        "id": slug,
        "version": version,
        "mode": args.mode,
        "category": args.category,
        "title": title_zh,
        "subtitle": f"{title_zh} · 互动展品",
        "summary": f"{title_zh} 互动展品",
        "cover": "cover.svg",
        "modes": ["cover", "interactive"],
        "capabilities": ["mute", "reset"],
        "assetBaseUrl": "./media",
        "cdnPrefix": asset_prefix,
        "entry": "./embed.html" if args.mode == "iframe" else f"src/components/{component_name}.vue",
        "i18n": {
            "version": 1,
            "cn": {
                "title": title_zh,
                "subtitle": f"{title_zh} · 互动展品",
                "summary": f"{title_zh} 互动展品",
                "specs": [
                    {"label": "类型", "value": args.category},
                    {"label": "集成模式", "value": args.mode},
                ],
                "creatorNotes": {
                    "title": "创作复盘",
                    "paragraphs": [f"{title_zh} 的核心交互设计与视觉拆解。"],
                    "highlights": [],
                },
            },
            "en": {
                "title": title_en,
                "subtitle": f"{title_en} · Interactive Exhibit",
                "summary": f"{title_en} interactive exhibit",
                "specs": [
                    {"label": "Category", "value": args.category},
                    {"label": "Integration", "value": args.mode},
                ],
                "creatorNotes": {
                    "title": "Creator Notes",
                    "paragraphs": [f"Core interaction design and visual breakdown of {title_en}."],
                    "highlights": [],
                },
            },
        },
    }

    manifest_json: dict[str, Any] = {
        "schemaVersion": 1,
        "id": slug,
        "version": version,
        "title": title_zh,
        "cover": "cover.svg",
        "i18n": {
            "en": {
                "title": title_en,
            }
        },
    }

    files[".gitignore"] = "node_modules/\ndist/\n.env\n.DS_Store\n"
    files["vite.config.ts"] = build_vite_config(args.mode)
    files["exhibit.json"] = json.dumps(exhibit_json, ensure_ascii=False, indent=2) + "\n"
    files["public/media/manifest.json"] = json.dumps(manifest_json, ensure_ascii=False, indent=2) + "\n"
    files["public/media/cover.svg"] = build_cover_svg(title_en, slug)
    files["src/i18n.ts"] = build_i18n_ts(title_zh, title_en)
    files["src/engine/index.ts"] = build_engine_ts()
    files[f"src/components/{component_name}.vue"] = build_stage_vue(component_name)

    if args.mode == "iframe":
        files["embed.html"] = build_embed_html(title_zh)
        files["src/bridge.ts"] = build_bridge_ts()

    created: list[str] = []
    for rel, content in files.items():
        target = out_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        created.append(rel)

    report = {
        "status": "ok",
        "id": slug,
        "mode": args.mode,
        "category": args.category,
        "version": version,
        "out": str(out_dir),
        "component": f"src/components/{component_name}.vue",
        "manifest": "public/media/manifest.json",
        "created_files": sorted(created),
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"[OK] Initialized {args.mode} exhibit '{slug}' ({version}) in {out_dir}")
        print(f"  Title (zh/en): {title_zh} / {title_en}")
        print(f"  Component    : {report['component']}")
        print(f"  Manifest     : {report['manifest']}")
        print(f"  Files        : {len(created)} created")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="exhibit_init.py",
        description="Scaffold a gallery-ready interactive exhibit project (iframe or native).",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_init = sub.add_parser("init", help="Create a new exhibit scaffold")
    p_init.add_argument("--out", required=True, help="Target project directory")
    p_init.add_argument("--id", required=True, help="Exhibit slug ID (lowercase letters/digits/hyphens)")
    p_init.add_argument("--title", required=True, help="Chinese exhibit title")
    p_init.add_argument("--title-en", default="", help="English exhibit title (auto-generated if omitted)")
    p_init.add_argument("--mode", choices=ALLOWED_MODES, default="iframe", help="Exhibit integration mode")
    p_init.add_argument("--category", choices=ALLOWED_CATEGORIES, default="interactive", help="Exhibit category")
    p_init.add_argument("--version", default="v1.0.0", help="Immutable media version prefix (default: v1.0.0)")
    p_init.add_argument("--force", action="store_true", help="Allow writing into a non-empty directory")
    p_init.add_argument("--json", action="store_true", help="Print JSON report to stdout")
    p_init.set_defaults(func=cmd_init)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_VALIDATION if exc.code != 0 else EXIT_OK
    try:
        return int(args.func(args))
    except Exception as exc:
        print(f"[ERROR] Unexpected error: {exc}", file=sys.stderr)
        return EXIT_RUNTIME


if __name__ == "__main__":
    raise SystemExit(main())
