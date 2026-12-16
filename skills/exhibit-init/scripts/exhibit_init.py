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
  <div ref="rootEl" class="exhibit-stage" data-component="{component_name}">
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


def build_export_shared_vendor_mjs() -> str:
    return """import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(__dirname, '..');

function parseCliOptions(argv) {
  const outIdx = argv.indexOf('--out');
  const hasExplicitOut = outIdx !== -1 && Boolean(argv[outIdx + 1]);
  const outDir = hasExplicitOut
    ? path.resolve(process.cwd(), argv[outIdx + 1])
    : path.resolve(projectRoot, 'dist-vendor');
  const shouldClean = !hasExplicitOut || argv.includes('--clean');
  return { outDir, shouldClean };
}

function readPkgVersionOptional(pkgName) {
  const pkgPath = path.resolve(projectRoot, 'node_modules', pkgName, 'package.json');
  if (!fs.existsSync(pkgPath)) return null;
  const parsed = JSON.parse(fs.readFileSync(pkgPath, 'utf-8'));
  return typeof parsed.version === 'string' ? parsed.version : null;
}

function walkFiles(dir, exts) {
  const results = [];
  if (!fs.existsSync(dir)) return results;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...walkFiles(full, exts));
    } else if (exts.some((ext) => entry.name.endsWith(ext))) {
      results.push(full);
    }
  }
  return results;
}

function collectThreeJsmSpecifiers(srcDir) {
  const files = walkFiles(srcDir, ['.ts', '.tsx', '.js', '.mjs', '.vue']);
  const specifiers = new Set();
  const re = /(?:from\\s*['"]|import\\s*\\(\\s*['"]|import\\s+['"])three\\/(?:examples\\/jsm|addons)\\/([^'"]+)['"]/g;

  for (const file of files) {
    const content = fs.readFileSync(file, 'utf-8');
    let match;
    while ((match = re.exec(content)) !== null) {
      let rel = match[1];
      if (!rel.endsWith('.js')) rel += '.js';
      specifiers.add(rel);
    }
  }
  return [...specifiers].sort();
}

function stripJsComments(source) {
  return source
    .replace(/\\/\\*[\\s\\S]*?\\*\\//g, '')
    .replace(/(^|[^:\\\\])\\/\\/[^\\n]*/g, '$1');
}

function collectRelativeImports(jsContent) {
  const cleaned = stripJsComments(jsContent);
  const rels = [];
  const re = /(?:import|export)\\s+(?:[^'"]*?\\s+from\\s+)?['"](\\.\\.?\\/[^'"]+)['"]|import\\s*\\(\\s*['"](\\.\\.?\\/[^'"]+)['"]\\s*\\)/g;
  let match;
  while ((match = re.exec(cleaned)) !== null) {
    const spec = match[1] || match[2];
    if (spec) rels.push(spec);
  }
  return rels;
}

function copyFileRecorded(srcPath, destRel, outDir, recorded) {
  const destPath = path.join(outDir, destRel);
  fs.mkdirSync(path.dirname(destPath), { recursive: true });
  const buf = fs.readFileSync(srcPath);
  fs.writeFileSync(destPath, buf);
  const sha256 = crypto.createHash('sha256').update(buf).digest('hex');
  const norm = destRel.split(path.sep).join('/');
  recorded.set(norm, { path: norm, bytes: buf.length, sha256 });
}

function main() {
  const { outDir, shouldClean } = parseCliOptions(process.argv.slice(2));
  const vueVersion = readPkgVersionOptional('vue');
  const threeVersion = readPkgVersionOptional('three');

  if (shouldClean) {
    fs.rmSync(outDir, { recursive: true, force: true });
  }
  fs.mkdirSync(outDir, { recursive: true });

  const recorded = new Map();
  const versions = {};

  // 1. Vue runtime ESM browser prod build (when installed)
  if (vueVersion) {
    const vueSrc = path.resolve(
      projectRoot,
      'node_modules/vue/dist/vue.runtime.esm-browser.prod.js',
    );
    if (fs.existsSync(vueSrc)) {
      versions.vue = vueVersion;
      copyFileRecorded(
        vueSrc,
        path.join('vue', vueVersion, 'vue.runtime.esm-browser.prod.js'),
        outDir,
        recorded,
      );
    }
  }

  // 2. Three.js module + core + used JSM modules (when installed)
  if (threeVersion) {
    const threeBuildDir = path.resolve(projectRoot, 'node_modules/three/build');
    const threeModuleSrc = path.join(threeBuildDir, 'three.module.min.js');
    if (fs.existsSync(threeModuleSrc)) {
      versions.three = threeVersion;
      copyFileRecorded(
        threeModuleSrc,
        path.join('three', threeVersion, 'three.module.min.js'),
        outDir,
        recorded,
      );

      const threeCoreSrc = path.join(threeBuildDir, 'three.core.min.js');
      if (fs.existsSync(threeCoreSrc)) {
        copyFileRecorded(
          threeCoreSrc,
          path.join('three', threeVersion, 'three.core.min.js'),
          outDir,
          recorded,
        );
      }

      const jsmRoot = path.resolve(projectRoot, 'node_modules/three/examples/jsm');
      const initialSpecs = collectThreeJsmSpecifiers(path.resolve(projectRoot, 'src'));
      const queue = initialSpecs.map((rel) => path.resolve(jsmRoot, rel));
      const visited = new Set();

      while (queue.length > 0) {
        const absFile = queue.shift();
        if (!absFile || visited.has(absFile)) continue;
        visited.add(absFile);

        if (!fs.existsSync(absFile)) {
          throw new Error(`Missing Three.js JSM module: ${absFile}`);
        }

        const relFromJsm = path.relative(jsmRoot, absFile);
        if (relFromJsm.startsWith('..')) {
          throw new Error(`Resolved JSM dependency outside examples/jsm: ${absFile}`);
        }

        copyFileRecorded(
          absFile,
          path.join('three', threeVersion, 'examples/jsm', relFromJsm),
          outDir,
          recorded,
        );

        const content = fs.readFileSync(absFile, 'utf-8');
        for (const relImport of collectRelativeImports(content)) {
          let resolved = path.resolve(path.dirname(absFile), relImport);
          if (!fs.existsSync(resolved) && fs.existsSync(`${resolved}.js`)) {
            resolved = `${resolved}.js`;
          }
          if (fs.existsSync(resolved) && !visited.has(resolved)) {
            queue.push(resolved);
          }
        }
      }
    }
  }

  const files = [...recorded.values()].sort((a, b) => a.path.localeCompare(b.path));
  const totalBytes = files.reduce((sum, f) => sum + f.bytes, 0);

  const manifest = {
    schemaVersion: 1,
    generatedAt: new Date().toISOString(),
    versions,
    totalBytes,
    files,
  };

  fs.writeFileSync(
    path.join(outDir, 'vendor-manifest.json'),
    `${JSON.stringify(manifest, null, 2)}\\n`,
    'utf-8',
  );

  console.log(
    `Exported ${files.length} shared vendor file(s) (${(totalBytes / 1024).toFixed(1)} KB) to ${outDir}`,
  );
  for (const f of files) {
    console.log(`  - ${f.path} (${(f.bytes / 1024).toFixed(1)} KB)`);
  }
}

main();
"""


def build_vite_config(mode: str) -> str:
    if mode == "iframe":
        return """import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig, type Plugin } from 'vite';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function readPkgVersionOptional(pkgName: string): string | null {
  const pkgPath = path.resolve(__dirname, 'node_modules', pkgName, 'package.json');
  if (!fs.existsSync(pkgPath)) return null;
  const parsed = JSON.parse(fs.readFileSync(pkgPath, 'utf-8')) as { version?: string };
  return typeof parsed.version === 'string' ? parsed.version : null;
}

function sharedVendorImportMapPlugin(vendorBase: string): Plugin {
  const cleanBase = vendorBase.replace(/\\/+$/, '');
  const vueVersion = readPkgVersionOptional('vue');
  const threeVersion = readPkgVersionOptional('three');

  const imports: Record<string, string> = {};
  const preloadHrefs: string[] = [];

  if (vueVersion) {
    const vueEntry = `${cleanBase}/vue/${vueVersion}/vue.runtime.esm-browser.prod.js`;
    imports.vue = vueEntry;
    preloadHrefs.push(vueEntry);
  }

  if (threeVersion) {
    const threeEntry = `${cleanBase}/three/${threeVersion}/three.module.min.js`;
    imports.three = threeEntry;
    imports['three/'] = `${cleanBase}/three/${threeVersion}/`;
    imports['three/examples/jsm/'] = `${cleanBase}/three/${threeVersion}/examples/jsm/`;
    imports['three/addons/'] = `${cleanBase}/three/${threeVersion}/examples/jsm/`;
    preloadHrefs.push(threeEntry);
  }

  return {
    name: 'shared-vendor-importmap',
    apply: 'build',
    transformIndexHtml: {
      order: 'post',
      handler(html) {
        if (Object.keys(imports).length === 0) return html;
        return {
          html,
          tags: [
            {
              tag: 'script',
              attrs: { type: 'importmap' },
              children: `\\n${JSON.stringify({ imports }, null, 2)}\\n`,
              injectTo: 'head-prepend',
            },
            ...preloadHrefs.map((href) => ({
              tag: 'link',
              attrs: { rel: 'modulepreload', href },
              injectTo: 'head-prepend' as const,
            })),
          ],
        };
      },
    },
  };
}

export default defineConfig(({ command }) => {
  const isBuild = command === 'build';
  const vendorBase = process.env.VITE_SHARED_VENDOR_BASE || '../../_shared/vendor';
  const external: Array<string | RegExp> = [];
  if (isBuild) {
    if (readPkgVersionOptional('vue')) external.push('vue');
    if (readPkgVersionOptional('three')) external.push('three', /^three\\//);
  }

  return {
    base: './',
    plugins: isBuild ? [sharedVendorImportMapPlugin(vendorBase)] : [],
    build: {
      rollupOptions: {
        input: 'embed.html',
        ...(external.length > 0 ? { external } : {}),
      },
    },
  };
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

    category_defaults: dict[str, tuple[str, str]] = {
        "interactive": ("互动实验", "Interactive"),
        "3d": ("3D 交互", "3D Interactive"),
        "relight": ("2.5D 重打光", "2.5D Relight"),
        "live2d": ("Live2D 拆件", "Live2D Layers"),
        "image": ("视觉锚点", "Visual Anchor"),
        "video": ("AI 影像", "AI Video"),
    }
    def_cat_zh, def_cat_en = category_defaults.get(args.category, ("互动实验", "Interactive"))
    cat_label_zh = (args.category_label or "").strip() or def_cat_zh
    cat_label_en = (args.category_label_en or "").strip() or def_cat_en
    cost_badge = (args.cost_badge or "").strip()
    model_chain = (args.model_chain or "").strip()
    kicker = (args.kicker or "").strip()

    exhibit_json: dict[str, Any] = {
        "schemaVersion": 1,
        "id": slug,
        "version": version,
        "mode": args.mode,
        "category": args.category,
        "categoryLabel": cat_label_zh,
        "costBadge": cost_badge,
        "modelChain": model_chain,
        "kicker": kicker,
        "detailReady": True,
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
                "categoryLabel": cat_label_zh,
                "costBadge": cost_badge,
                "specs": [
                    {"label": "类型", "value": cat_label_zh},
                    {"label": "集成模式", "value": args.mode},
                ],
                "creatorNotes": {
                    "heading": "创作复盘",
                    "paragraphs": [f"{title_zh} 的核心交互设计与视觉拆解。"],
                    "highlights": [
                        {"title": "核心亮点", "detail": f"{title_zh} 的核心交互与视觉实现说明。"},
                    ],
                },
            },
            "en": {
                "title": title_en,
                "subtitle": f"{title_en} · Interactive Exhibit",
                "summary": f"{title_en} interactive exhibit",
                "categoryLabel": cat_label_en,
                "costBadge": cost_badge,
                "specs": [
                    {"label": "Category", "value": cat_label_en},
                    {"label": "Integration", "value": args.mode},
                ],
                "creatorNotes": {
                    "heading": "Creator Notes",
                    "paragraphs": [f"Core interaction design and visual breakdown of {title_en}."],
                    "highlights": [
                        {"title": "Core Highlight", "detail": f"Key interactive and visual craft of {title_en}."},
                    ],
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

    files[".gitignore"] = "node_modules/\ndist/\ndist-vendor/\n.env\n.DS_Store\n"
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
        files["scripts/export-shared-vendor.mjs"] = build_export_shared_vendor_mjs()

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
    p_init.add_argument("--category-label", default="", help="Chinese category display label (default from category)")
    p_init.add_argument("--category-label-en", default="", help="English category display label (default from category)")
    p_init.add_argument("--cost-badge", default="", help="Optional cost badge displayed on gallery cards")
    p_init.add_argument("--model-chain", default="", help="Optional model/tech chain shown on card footer")
    p_init.add_argument("--kicker", default="", help="Optional short eyebrow/kicker text on detail page")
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
