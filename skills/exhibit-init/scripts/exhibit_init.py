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
import html
import json
import re
import sys
from datetime import date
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


REGISTRY_START_MARKER = "// EXHIBIT_WORKS_REGISTRY_START"
REGISTRY_END_MARKER = "// EXHIBIT_WORKS_REGISTRY_END"

DEFAULT_DOC_PALETTE = [
    ("#F1EADB", "暖米白纸底 · Cream Paper", "画布与文档主背景，低眩光纸张质感"),
    ("#3F382E", "温润墨褐 · Warm Ink", "正文与主标题墨色，柔和阅读对比度"),
    ("#6F6558", "静谧石灰 · Muted Stone", "副标题、注释与元信息辅助文字"),
    ("#2F6F80", "松烟青蓝 · Muted Teal", "交互强调、链接与活跃状态指示色"),
    ("#B87333", "暖炉赭金 · Hearth Ochre", "暖光源、重点标注与材质点缀色"),
]


def resolve_docs_dir(out_dir: Path, docs_dir_arg: str) -> Path:
    if docs_dir_arg.strip():
        return Path(docs_dir_arg).expanduser().resolve()
    parent_docs = out_dir.parent / "docs"
    if (parent_docs / "index.html").is_file() or (parent_docs / "works-registry.js").is_file():
        return parent_docs
    return out_dir / "docs"


def build_design_doc_html(
    *,
    slug: str,
    title_zh: str,
    title_en: str,
    mode: str,
    category: str,
    category_label_zh: str,
    category_label_en: str,
    version: str,
    component_name: str,
    asset_prefix: str,
    kicker: str,
    model_chain: str,
) -> str:
    esc = lambda s: html.escape(s, quote=True)
    eyebrow = esc(kicker or f"DESIGN PROPOSAL · {slug.upper()}")
    t_zh = esc(title_zh)
    t_en = esc(title_en)
    cat_zh = esc(category_label_zh)
    cat_en = esc(category_label_en)
    ver = esc(version)
    mode_esc = esc(mode)
    slug_esc = esc(slug)
    comp_esc = esc(component_name)
    prefix_esc = esc(asset_prefix)
    chain_esc = esc(model_chain or ("WebGL / Canvas / Audio" if mode == "iframe" else "Vue 3 / Vite / WebGL"))
    entry_file = "./embed.html" if mode == "iframe" else f"src/components/{component_name}.vue"
    entry_esc = esc(entry_file)
    updated_str = date.today().isoformat()

    swatch_cards = []
    for hex_code, label, desc in DEFAULT_DOC_PALETTE:
        swatch_cards.append(
            f"""        <div class="swatch-card">
          <div class="swatch-chip" style="background:{hex_code};"></div>
          <div class="swatch-meta">
            <div class="swatch-name">{esc(label)}</div>
            <div class="swatch-hex">{esc(hex_code)}</div>
            <p class="swatch-desc">{esc(desc)}</p>
          </div>
        </div>"""
        )
    swatches_html = "\n".join(swatch_cards)

    vendor_step = (
        """      <li>若引入 <code>vue</code> 或 <code>three</code> 等共享运行时，执行 <code>node scripts/export-shared-vendor.mjs</code> 导出至 <code>dist-vendor/</code>，与 <code>dist/</code> 分离上传。</li>"""
        if mode == "iframe"
        else """      <li>确认 <code>src/components/""" + comp_esc + """.vue</code> 接受 <code>assetBaseUrl</code>、<code>featured</code>、<code>locale</code> 三个 Props 并在 <code>onBeforeUnmount</code> 释放引擎实例。</li>"""
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{t_zh} · {t_en} — 设计提案与复刻手册</title>
  <style>
    :root {{
      --paper: #F1EADB;
      --paper-card: #F8F3E8;
      --paper-tint: #EAE1CE;
      --ink: #3f382e;
      --stone: #6f6558;
      --accent: #2f6f80;
      --accent-soft: rgba(47, 111, 128, 0.10);
      --ochre: #b87333;
      --line: rgba(63, 56, 46, 0.14);
      --shadow: 0 12px 32px rgba(63, 56, 46, 0.06);
      --serif: Georgia, "Songti SC", "Noto Serif SC", "Source Han Serif SC", "STSong", serif;
      --sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif;
      --mono: ui-monospace, "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      min-height: 100%;
      background: var(--paper);
      color: var(--ink);
      font-family: var(--serif);
      line-height: 1.78;
      -webkit-font-smoothing: antialiased;
    }}
    body::before {{
      content: "";
      position: fixed;
      inset: 0;
      pointer-events: none;
      opacity: 0.34;
      background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='180' height='180' filter='url(%23n)' opacity='0.14'/%3E%3C/svg%3E");
    }}
    .page {{
      position: relative;
      max-width: 920px;
      margin: 0 auto;
      padding: 40px 28px 72px;
    }}
    .is-embedded .back-bar {{ display: none; }}
    .back-bar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 28px;
      padding-bottom: 14px;
      border-bottom: 1px solid var(--line);
      font-family: var(--sans);
      font-size: 13px;
      color: var(--stone);
    }}
    .back-link {{
      color: var(--accent);
      text-decoration: none;
      font-weight: 500;
    }}
    .back-link:hover {{ text-decoration: underline; }}
    header.hero {{
      margin-bottom: 36px;
    }}
    .kicker {{
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: var(--accent);
      margin-bottom: 10px;
    }}
    h1 {{
      margin: 0 0 6px;
      font-size: clamp(28px, 4vw, 40px);
      font-weight: 600;
      line-height: 1.24;
      letter-spacing: 0.01em;
    }}
    .subtitle-en {{
      margin: 0 0 18px;
      font-size: 18px;
      color: var(--stone);
      font-style: italic;
    }}
    .meta-pills {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      font-family: var(--sans);
      font-size: 12px;
    }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 12px;
      border-radius: 999px;
      background: var(--paper-card);
      border: 1px solid var(--line);
      color: var(--stone);
    }}
    .pill strong {{ color: var(--ink); font-weight: 600; }}
    .brush-divider {{
      display: block;
      width: 100%;
      height: 18px;
      margin: 26px 0 30px;
      opacity: 0.72;
    }}
    section.card {{
      background: var(--paper-card);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 28px 30px;
      margin-bottom: 24px;
      box-shadow: var(--shadow);
    }}
    h2 {{
      margin: 0 0 6px;
      font-size: 21px;
      font-weight: 600;
      color: var(--ink);
    }}
    .section-en {{
      margin: 0 0 18px;
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--stone);
    }}
    p {{ margin: 0 0 14px; }}
    .pillars {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 14px;
      margin-top: 16px;
    }}
    .pillar {{
      padding: 16px 18px;
      border-radius: 10px;
      background: rgba(241, 234, 219, 0.65);
      border: 1px solid var(--line);
    }}
    .pillar h3 {{
      margin: 0 0 6px;
      font-size: 15px;
      color: var(--accent);
    }}
    .pillar p {{
      margin: 0;
      font-size: 14px;
      color: var(--stone);
      line-height: 1.65;
    }}
    .four-line-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 14px;
      margin-top: 14px;
    }}
    .intent-cell {{
      padding: 16px;
      border-radius: 10px;
      background: #FCF9F2;
      border: 1px solid var(--line);
      border-top: 3px solid var(--accent);
    }}
    .intent-tag {{
      font-family: var(--mono);
      font-size: 11px;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--ochre);
      margin-bottom: 4px;
    }}
    .intent-title {{
      font-size: 16px;
      font-weight: 600;
      margin-bottom: 6px;
    }}
    .intent-body {{
      font-size: 14px;
      color: var(--stone);
      margin: 0;
    }}
    .swatch-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 14px;
      margin-top: 14px;
    }}
    .swatch-card {{
      border: 1px solid var(--line);
      border-radius: 10px;
      overflow: hidden;
      background: #FCF9F2;
    }}
    .swatch-chip {{
      height: 54px;
      border-bottom: 1px solid var(--line);
    }}
    .swatch-meta {{ padding: 10px 12px; }}
    .swatch-name {{ font-size: 13px; font-weight: 600; }}
    .swatch-hex {{
      font-family: var(--mono);
      font-size: 12px;
      color: var(--accent);
      margin: 2px 0 4px;
    }}
    .swatch-desc {{
      font-family: var(--sans);
      font-size: 12px;
      color: var(--stone);
      margin: 0;
      line-height: 1.5;
    }}
    table.spec-table {{
      width: 100%;
      border-collapse: collapse;
      margin: 12px 0 18px;
      font-family: var(--sans);
      font-size: 14px;
    }}
    table.spec-table th, table.spec-table td {{
      overflow-wrap: anywhere;
      text-align: left;
      padding: 10px 12px;
      border-bottom: 1px solid var(--line);
    }}
    table.spec-table th {{
      width: 28%;
      color: var(--stone);
      font-weight: 500;
    }}
    code {{
      font-family: var(--mono);
      font-size: 0.88em;
      background: rgba(63, 56, 46, 0.07);
      padding: 2px 6px;
      border-radius: 5px;
    }}
    ol.steps, ul.checklist {{
      margin: 12px 0 0;
      padding-left: 20px;
    }}
    ol.steps li, ul.checklist li {{
      margin-bottom: 10px;
      font-size: 15px;
    }}
    ul.checklist {{
      list-style: none;
      padding-left: 0;
    }}
    ul.checklist li {{
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 10px 14px;
      border-radius: 9px;
      background: rgba(241, 234, 219, 0.55);
      border: 1px solid var(--line);
    }}
    .chk-box {{
      flex: 0 0 auto;
      width: 18px;
      height: 18px;
      margin-top: 4px;
      border-radius: 4px;
      border: 1.5px solid var(--accent);
      background: var(--accent-soft);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      color: var(--accent);
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
    }}
    footer.doc-foot {{
      margin-top: 32px;
      text-align: center;
      font-family: var(--sans);
      font-size: 12px;
      color: var(--stone);
    }}
    @media (max-width: 640px) {{
      .page {{ padding: 24px 16px 56px; }}
      section.card {{ padding: 20px 18px; }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <div class="back-bar">
      <a class="back-link" href="../index.html">← 返回展品设计目录 · Docs Hub</a>
      <span>slug: <code>{slug_esc}</code> · updated {updated_str}</span>
    </div>

    <header class="hero">
      <div class="kicker">{eyebrow}</div>
      <h1>{t_zh}</h1>
      <p class="subtitle-en">{t_en}</p>
      <div class="meta-pills">
        <span class="pill">模式 <strong>{mode_esc}</strong></span>
        <span class="pill">分类 <strong>{cat_zh} / {cat_en}</strong></span>
        <span class="pill">版本 <strong>{ver}</strong></span>
        <span class="pill">资源前缀 <strong><code>{prefix_esc}/</code></strong></span>
      </div>
    </header>

    <svg class="brush-divider" viewBox="0 0 800 18" preserveAspectRatio="none" aria-hidden="true">
      <path d="M4 11 C 140 4, 280 15, 420 9 C 560 3, 690 14, 796 8" fill="none" stroke="#2f6f80" stroke-width="2.2" stroke-linecap="round" opacity="0.6"/>
      <path d="M24 14 C 180 10, 340 16, 520 11 C 640 8, 720 15, 780 12" fill="none" stroke="#b87333" stroke-width="1.2" stroke-linecap="round" opacity="0.45"/>
    </svg>

    <section class="card" id="philosophy">
      <h2>一、作品定位与设计理念</h2>
      <div class="section-en">01 · Design Philosophy &amp; Positioning</div>
      <p>
        <strong>{t_zh}</strong>（<em>{t_en}</em>）是一款面向香蕉厨房展馆的 {cat_zh} 互动作品。
        请在此明确作品的核心情绪命题、画面语言与观者第一眼感受到的“呼吸感”，避免堆砌说明文字或重型仪表盘 UI。
      </p>
      <div class="pillars">
        <div class="pillar">
          <h3>物性反馈而非 UI</h3>
          <p>优先以材质、光影、声景或物理阻尼回应指针与触控操作，仅在必要时保留克制的暗色毛玻璃胶囊。</p>
        </div>
        <div class="pillar">
          <h3>画布即空间</h3>
          <p>去框化构图与自然留白，容器自适应 <code>100%</code> 宽高，杜绝 <code>100vw/100vh</code> 视口锁死与滚轮劫持。</p>
        </div>
        <div class="pillar">
          <h3>暖亮 / 冷暗双色族</h3>
          <p>用暖色受光面与冷色背光面拉开空间层次，让关键交互触发前后产生清晰的情绪与明暗对照。</p>
        </div>
      </div>
    </section>

    <section class="card" id="interaction">
      <h2>二、核心交互与四行立意</h2>
      <div class="section-en">02 · Core Interaction &amp; Four-Line Intent</div>
      <p>
        用“四行立意法（Place / Gesture / Reveal / Return）”约束单次交互闭环，确保观者无需教程即可在 3 秒内完成第一次有效触达。
      </p>
      <div class="four-line-grid">
        <div class="intent-cell">
          <div class="intent-tag">Place · 场景</div>
          <div class="intent-title">初始静帧世界</div>
          <p class="intent-body">描述画面静止时的时间、光影、材质层次与情绪锚点。</p>
        </div>
        <div class="intent-cell">
          <div class="intent-tag">Gesture · 手势</div>
          <div class="intent-title">单一自然动作</div>
          <p class="intent-body">定义主手势（擦拭、拨开、轻拂、拖拽等）及其触感阻尼曲线。</p>
        </div>
        <div class="intent-cell">
          <div class="intent-tag">Reveal · 显影</div>
          <div class="intent-title">后半句惊喜</div>
          <p class="intent-body">手势深入后露出的隐藏细节、光影翻转或程序化声景变化。</p>
        </div>
        <div class="intent-cell">
          <div class="intent-tag">Return · 回落</div>
          <div class="intent-title">自然恢复韵律</div>
          <p class="intent-body">松手后场景如何缓慢复原或沉淀，邀请观者再次互动。</p>
        </div>
      </div>
    </section>

    <section class="card" id="visual-palette">
      <h2>三、视觉风格与色彩规范</h2>
      <div class="section-en">03 · Palette Swatches &amp; Material Language</div>
      <p>
        以下为初始化默认暖纸基准色板；请在确定最终美术风格后替换为本作品的受光暖色族与背光冷色族色值，并补充材质、笔触与光照约束。
      </p>
      <div class="swatch-grid">
{swatches_html}
      </div>
      <div class="pillars" id="visual-goals">
        <div class="pillar">
          <h3>第一眼看到什么</h3>
          <p>写下主体、视线落点和一个能从缩略图认出的细节。哪些区域要为标题和控件留白？</p>
        </div>
        <div class="pillar">
          <h3>与相近作品的差异</h3>
          <p>选一件相近作品作对照。遮住标题、去掉颜色后，轮廓、空间布局或交互路径有何不同？</p>
        </div>
      </div>
      <h3 id="visual-review">视觉验收记录</h3>
      <p>记录实际看到的效果和证据路径。构建与契约检查通过后，仍需打开作品逐项核对。</p>
      <table class="spec-table" aria-labelledby="visual-review">
        <tbody>
          <tr><th scope="row">工程检查</th><td>待检查 · 填写构建、契约与自动化测试结果。</td></tr>
          <tr><th scope="row">静帧观察</th><td>待审图 · 附主画面与灰度缩略图，说明主次关系和辨识度。</td></tr>
          <tr><th scope="row">交互与性能</th><td>待实测 · 记录设备、视口、操作与控件遮挡情况。测过帧率时注明测量方式。</td></tr>
          <tr><th scope="row">未验证项</th><td>待填写 · 列出缺少的状态或设备、已知问题和复查结果。</td></tr>
        </tbody>
      </table>
    </section>

    <section class="card" id="architecture">
      <h2>四、技术架构与复刻清单</h2>
      <div class="section-en">04 · Tech Stack, Assets &amp; Replication Steps</div>
      <table class="spec-table">
        <tbody>
          <tr><th>作品标识（id）</th><td><code>{slug_esc}</code></td></tr>
          <tr><th>集成模式（mode）</th><td><code>{mode_esc}</code>（入口：<code>{entry_esc}</code>）</td></tr>
          <tr><th>核心组件 / 引擎</th><td><code>src/components/{comp_esc}.vue</code> · <code>src/engine/index.ts</code></td></tr>
          <tr><th>技术链路</th><td>{chain_esc}</td></tr>
          <tr><th>不可变版本前缀</th><td><code>{prefix_esc}/</code>（运行时通过 <code>assetBaseUrl</code> 注入）</td></tr>
        </tbody>
      </table>
      <ol class="steps">
        <li>使用 <code>exhibit-init</code> 生成标准工程骨架、<code>exhibit.json</code> 与本设计文档。</li>
        <li>按需调用 <code>ai-image-studio</code> / <code>ai-relight-studio</code> / <code>ai-live2d-studio</code> / <code>ai-video-studio</code> 产出正式资产，替换 <code>public/media/cover.svg</code> 为 <strong>16:9 CORS 正式封面</strong>，并更新 <code>public/media/manifest.json</code>。</li>
        <li>在 <code>src/engine/index.ts</code> 实现核心渲染、物理/交互状态机与程序化声景，在 <code>src/i18n.ts</code> 补齐中英文词条。</li>
{vendor_step}
        <li>执行 <code>exhibit_audit.py audit --src &lt;project_dir&gt; --json</code> 确保退出码为 <code>0</code> 且零告警，再经 <code>exhibit-publish</code> 打包上架。</li>
      </ol>
    </section>

    <section class="card" id="gallery-contract">
      <h2>五、香蕉厨房展馆契约核对</h2>
      <div class="section-en">05 · Banana Kitchen Gallery Contract Checklist</div>
      <ul class="checklist">
        <li><span class="chk-box">✓</span><div><strong><code>dispose()</code> 生命周期清理</strong>：引擎显式释放 WebGL / Canvas / AudioContext / RAF / 事件监听；<code>DESTROY</code> 消息与 <code>onBeforeUnmount</code> 均可靠触发，且具备 WebGL 不可用降级封面。</div></li>
        <li><span class="chk-box">✓</span><div><strong><code>assetBaseUrl</code> 与不可变版本路径</strong>：所有媒体与清单经 <code>resolveAssetUrl(assetBaseUrl, relPath)</code> 解析，遵循 <code>{prefix_esc}/</code>，严禁硬编码根路径 <code>/</code> 或私有域名。</div></li>
        <li><span class="chk-box">✓</span><div><strong>原生 <code>zh</code>/<code>en</code> 双语与 <code>SET_LOCALE</code> 同步</strong>：嵌入时不渲染自建语言切换按钮，完整响应 <code>INIT.payload.locale</code> 与 <code>SET_LOCALE</code>；<code>exhibit.json</code> 中英文 <code>specs</code> 行数对齐。</div></li>
        <li><span class="chk-box">✓</span><div><strong><code>16:9</code> CORS 封面与双舞台规范</strong>：正式封面满足 <code>16:9</code> 与只读 CORS；首页 <code>featured</code> 隐藏重型侧栏且不劫持页面滚轮，右下使用暗色毛玻璃胶囊工具条。</div></li>
        <li><span class="chk-box">✓</span><div><strong>零敏感信息</strong>：仓库与文档均无 API Key、真实账号、私有域名或本机绝对路径。</div></li>
      </ul>
    </section>

    <footer class="doc-foot">
      Generated by <code>exhibit-init</code> · Painted World Editorial Paper Theme · Zero External CDN
    </footer>
  </div>
  <script>
    if (window.self !== window.top) {{
      document.documentElement.classList.add('is-embedded');
    }}
  </script>
</body>
</html>
"""


def build_docs_index_html() -> str:
    return """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>展品设计档案 · Exhibit Design Docs</title>
  <style>
    :root {
      --paper: #F1EADB;
      --paper-card: #F8F3E8;
      --paper-active: #E8DFCC;
      --ink: #3f382e;
      --stone: #6f6558;
      --accent: #2f6f80;
      --ochre: #b87333;
      --line: rgba(63, 56, 46, 0.14);
      --serif: Georgia, "Songti SC", "Noto Serif SC", "Source Han Serif SC", "STSong", serif;
      --sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif;
      --mono: ui-monospace, "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
    }
    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      height: 100%;
      background: var(--paper);
      color: var(--ink);
      font-family: var(--serif);
      -webkit-font-smoothing: antialiased;
    }
    .shell {
      display: grid;
      grid-template-columns: 296px minmax(0, 1fr);
      height: 100%;
      min-height: 100%;
    }
    aside.sidebar {
      display: flex;
      flex-direction: column;
      background: var(--paper-card);
      border-right: 1px solid var(--line);
      overflow: hidden;
    }
    .brand {
      padding: 24px 22px 16px;
      border-bottom: 1px solid var(--line);
    }
    .brand-kicker {
      font-family: var(--mono);
      font-size: 11px;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: var(--accent);
      margin-bottom: 6px;
    }
    .brand h1 {
      margin: 0 0 4px;
      font-size: 20px;
      font-weight: 600;
    }
    .brand p {
      margin: 0;
      font-family: var(--sans);
      font-size: 12px;
      color: var(--stone);
    }
    nav.work-menu {
      flex: 1 1 auto;
      overflow-y: auto;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .menu-item {
      width: 100%;
      text-align: left;
      border: 1px solid transparent;
      background: transparent;
      border-radius: 10px;
      padding: 12px 14px;
      cursor: pointer;
      color: var(--ink);
      font-family: var(--serif);
      transition: background 0.18s ease, border-color 0.18s ease;
    }
    .menu-item:hover {
      background: rgba(63, 56, 46, 0.05);
    }
    .menu-item.is-active {
      background: var(--paper-active);
      border-color: rgba(47, 111, 128, 0.35);
    }
    .menu-title-row {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 8px;
    }
    .menu-title {
      font-size: 15px;
      font-weight: 600;
    }
    .menu-badge {
      flex: 0 0 auto;
      font-family: var(--sans);
      font-size: 11px;
      padding: 1px 8px;
      border-radius: 999px;
      background: rgba(47, 111, 128, 0.10);
      color: var(--accent);
    }
    .menu-en {
      font-size: 12px;
      font-style: italic;
      color: var(--stone);
      margin-top: 2px;
    }
    .menu-meta {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-top: 8px;
      font-family: var(--mono);
      font-size: 11px;
      color: var(--stone);
    }
    .palette-dots {
      display: inline-flex;
      gap: 4px;
    }
    .palette-dot {
      width: 9px;
      height: 9px;
      border-radius: 50%;
      border: 1px solid rgba(63, 56, 46, 0.22);
    }
    main.viewer {
      display: flex;
      flex-direction: column;
      min-width: 0;
      height: 100%;
    }
    .viewer-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 12px 20px;
      background: rgba(248, 243, 232, 0.85);
      border-bottom: 1px solid var(--line);
      font-family: var(--sans);
      font-size: 13px;
    }
    .viewer-left {
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }
    .menu-toggle {
      display: none;
      border: 1px solid var(--line);
      background: var(--paper);
      color: var(--ink);
      border-radius: 8px;
      padding: 5px 10px;
      font-size: 13px;
      cursor: pointer;
    }
    .viewer-title {
      font-family: var(--serif);
      font-size: 15px;
      font-weight: 600;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .open-direct {
      color: var(--accent);
      text-decoration: none;
      white-space: nowrap;
    }
    .open-direct:hover { text-decoration: underline; }
    iframe#work-frame {
      flex: 1 1 auto;
      width: 100%;
      height: 100%;
      border: 0;
      background: var(--paper);
    }
    .empty-state {
      padding: 64px 28px;
      text-align: center;
      color: var(--stone);
    }
    @media (max-width: 860px) {
      .shell { grid-template-columns: 1fr; }
      aside.sidebar {
        position: fixed;
        inset: 0 auto 0 0;
        width: 288px;
        max-width: 86%;
        z-index: 20;
        transform: translateX(-100%);
        transition: transform 0.22s ease;
        box-shadow: 12px 0 32px rgba(63, 56, 46, 0.16);
      }
      aside.sidebar.is-open { transform: translateX(0); }
      .menu-toggle { display: inline-flex; }
    }
  </style>
</head>
<body>
  <div class="shell">
    <aside class="sidebar" id="sidebar">
      <div class="brand">
        <div class="brand-kicker">EXHIBIT DESIGN ARCHIVE</div>
        <h1>展品设计提案目录</h1>
        <p id="work-count">加载目录中…</p>
      </div>
      <nav class="work-menu" id="work-menu" aria-label="展品目录"></nav>
    </aside>
    <main class="viewer">
      <div class="viewer-bar">
        <div class="viewer-left">
          <button type="button" class="menu-toggle" id="menu-toggle">☰ 目录</button>
          <span class="viewer-title" id="active-title">展品设计提案</span>
        </div>
        <a class="open-direct" id="open-direct" href="#" target="_blank" rel="noopener">独立打开 ↗</a>
      </div>
      <iframe id="work-frame" title="Exhibit Design Document"></iframe>
    </main>
  </div>
  <script src="./works-registry.js"></script>
  <script>
    (function () {
      const reg = window.EXHIBIT_DOCS_REGISTRY;
      const works = (reg && Array.isArray(reg.works))
        ? reg.works
        : (window.EXHIBIT_WORKS_REGISTRY || window.WORKS_REGISTRY || []);
      const menuEl = document.getElementById('work-menu');
      const countEl = document.getElementById('work-count');
      const frameEl = document.getElementById('work-frame');
      const titleEl = document.getElementById('active-title');
      const directEl = document.getElementById('open-direct');
      const sidebarEl = document.getElementById('sidebar');
      const toggleBtn = document.getElementById('menu-toggle');

      countEl.textContent = works.length + ' 件展品提案 · 一作品一菜单';

      if (toggleBtn) {
        toggleBtn.addEventListener('click', function () {
          sidebarEl.classList.toggle('is-open');
        });
      }

      if (!works.length) {
        menuEl.innerHTML = '<div class="empty-state">暂无已注册展品提案。</div>';
        return;
      }

      function workKey(w) { return w.slug || w.id; }
      function workHref(w) { return w.docPath || w.href || ('works/' + workKey(w) + '.html'); }

      function getInitialId() {
        const hash = window.location.hash || '';
        const m = hash.match(/work=([a-z0-9_-]+)/i);
        if (m && works.some(function (w) { return workKey(w) === m[1]; })) return m[1];
        return workKey(works[0]);
      }

      function selectWork(id) {
        const work = works.find(function (w) { return workKey(w) === id; }) || works[0];
        if (!work) return;
        const key = workKey(work);
        const href = workHref(work);
        frameEl.src = href;
        titleEl.textContent = work.title + (work.titleEn ? ' · ' + work.titleEn : '');
        directEl.href = href;
        Array.prototype.forEach.call(menuEl.querySelectorAll('.menu-item'), function (btn) {
          btn.classList.toggle('is-active', btn.dataset.workId === key);
        });
        sidebarEl.classList.remove('is-open');
        if (window.location.hash !== '#work=' + key) {
          try { window.history.replaceState(null, '', '#work=' + key); } catch (_) {}
        }
      }

      works.forEach(function (w) {
        const key = workKey(w);
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'menu-item';
        btn.dataset.workId = key;

        const dots = (Array.isArray(w.palette) ? w.palette.slice(0, 4) : ['#F1EADB', '#3f382e', '#2f6f80'])
          .map(function (c) { return '<span class="palette-dot" style="background:' + c + '"></span>'; })
          .join('');

        btn.innerHTML =
          '<div class="menu-title-row">' +
            '<span class="menu-title"></span>' +
            '<span class="menu-badge"></span>' +
          '</div>' +
          '<div class="menu-en"></div>' +
          '<div class="menu-meta">' +
            '<span class="menu-cat"></span>' +
            '<span class="palette-dots">' + dots + '</span>' +
          '</div>';

        btn.querySelector('.menu-title').textContent = w.title || key;
        btn.querySelector('.menu-badge').textContent = w.statusLabel || '设计方案';
        btn.querySelector('.menu-en').textContent = w.titleEn || '';
        btn.querySelector('.menu-cat').textContent = (w.categoryLabel || w.category || 'interactive') + ' · ' + (w.version || 'v1.0.0');

        btn.addEventListener('click', function () { selectWork(key); });
        menuEl.appendChild(btn);
      });

      selectWork(getInitialId());
    })();
  </script>
</body>
</html>
"""


def _default_registry_hub() -> dict[str, Any]:
    return {
        "kicker": "EXHIBIT DESIGN ARCHIVE",
        "title": "展品设计提案目录",
        "subtitle": "Painted World Paper Docs Hub · 一作品一菜单",
        "updatedAt": date.today().isoformat(),
    }


def _format_registry_js(registry: dict[str, Any]) -> str:
    payload = json.dumps(registry, ensure_ascii=False, indent=2)
    indented = "\n".join("  " + line for line in payload.splitlines())
    return (
        "/* Auto-managed by exhibit-init (safe to edit; keep markers for idempotent updates) */\n"
        "(function (global) {\n"
        f"  {REGISTRY_START_MARKER}\n"
        f"  const registry = {indented.lstrip()};\n"
        f"  {REGISTRY_END_MARKER}\n"
        "  global.EXHIBIT_DOCS_REGISTRY = registry;\n"
        "  global.EXHIBIT_WORKS_REGISTRY = registry.works;\n"
        "  global.WORKS_REGISTRY = registry.works;\n"
        "  if (typeof module !== 'undefined' && module.exports) {\n"
        "    module.exports = registry;\n"
        "  }\n"
        "})(typeof window !== 'undefined' ? window : globalThis);\n"
    )


def _merge_registry_entry(
    entries: list[dict[str, Any]], new_entry: dict[str, Any]
) -> list[dict[str, Any]]:
    target_key = new_entry.get("slug") or new_entry.get("id")
    result: list[dict[str, Any]] = []
    replaced = False
    for item in entries:
        if isinstance(item, dict) and (
            item.get("slug") == target_key or item.get("id") == target_key
        ):
            merged = dict(item)
            merged.update(new_entry)
            # Preserve richer status/statusLabel/featured if an existing entry was already marked complete
            if item.get("status") == "complete":
                merged["status"] = item["status"]
                if item.get("statusLabel"):
                    merged["statusLabel"] = item["statusLabel"]
            if item.get("featured") is True:
                merged["featured"] = True
            result.append(merged)
            replaced = True
        else:
            result.append(item)
    if not replaced:
        result.append(new_entry)
    return result


def _parse_js_literal(raw: str) -> Any | None:
    """Parse a JSON or JS object/array literal (handles comments, unquoted keys, single quotes, trailing commas)."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    tokens: list[tuple[str, str]] = []
    n = len(raw)
    i = 0

    def skip_ws_and_comments(pos: int) -> int:
        while pos < n:
            ch = raw[pos]
            if ch in " \t\r\n":
                pos += 1
            elif ch == "/" and pos + 1 < n and raw[pos + 1] == "/":
                pos += 2
                while pos < n and raw[pos] != "\n":
                    pos += 1
            elif ch == "/" and pos + 1 < n and raw[pos + 1] == "*":
                pos += 2
                end_c = raw.find("*/", pos)
                pos = n if end_c == -1 else end_c + 2
            else:
                break
        return pos

    while i < n:
        i = skip_ws_and_comments(i)
        if i >= n:
            break
        ch = raw[i]
        if ch in ('"', "'"):
            quote = ch
            i += 1
            buf: list[str] = []
            while i < n:
                c = raw[i]
                if c == "\\" and i + 1 < n:
                    nxt = raw[i + 1]
                    if quote == "'" and nxt == "'":
                        buf.append("'")
                    elif quote == "'" and nxt == '"':
                        buf.append('\\"')
                    else:
                        buf.append("\\" + nxt)
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                if quote == "'" and c == '"':
                    buf.append('\\"')
                else:
                    buf.append(c)
                i += 1
            tokens.append(("str", '"' + "".join(buf) + '"'))
        elif ch in "{}[]:,":
            tokens.append(("punct", ch))
            i += 1
        elif ch.isalpha() or ch in "_$":
            start = i
            while i < n and (raw[i].isalnum() or raw[i] in "_$"):
                i += 1
            ident = raw[start:i]
            look = skip_ws_and_comments(i)
            if look < n and raw[look] == ":":
                tokens.append(("str", json.dumps(ident)))
            else:
                tokens.append(("ident", ident))
        else:
            start = i
            while i < n and raw[i] not in " \t\r\n{}[]:,\"'/":
                i += 1
            if i == start:
                return None
            tokens.append(("num", raw[start:i]))

    cleaned: list[str] = []
    for idx, (kind, val) in enumerate(tokens):
        if kind == "punct" and val == "," and idx + 1 < len(tokens):
            nxt_kind, nxt_val = tokens[idx + 1]
            if nxt_kind == "punct" and nxt_val in ("}", "]"):
                continue
        cleaned.append(val)

    try:
        return json.loads("".join(cleaned))
    except json.JSONDecodeError:
        return None


def _extract_balanced_json(raw: str, open_ch: str, close_ch: str) -> tuple[int, int, Any] | None:
    start = raw.find(open_ch)
    end = raw.rfind(close_ch)
    if start == -1 or end == -1 or end <= start:
        return None
    parsed = _parse_js_literal(raw[start : end + 1])
    if parsed is None:
        return None
    return start, end + 1, parsed


def upsert_works_registry(registry_path: Path, entry: dict[str, Any]) -> dict[str, Any]:
    works_json_path = registry_path.parent / "works.json"

    def _sync_works_json(reg: dict[str, Any]) -> None:
        if works_json_path.is_file():
            works_json_path.write_text(
                json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

    if not registry_path.is_file():
        if works_json_path.is_file():
            try:
                seed = json.loads(works_json_path.read_text(encoding="utf-8"))
                if isinstance(seed, dict) and isinstance(seed.get("works"), list):
                    if isinstance(seed.get("hub"), dict):
                        seed["hub"]["updatedAt"] = date.today().isoformat()
                    seed["works"] = _merge_registry_entry(seed["works"], entry)
                    registry_path.parent.mkdir(parents=True, exist_ok=True)
                    registry_path.write_text(_format_registry_js(seed), encoding="utf-8")
                    _sync_works_json(seed)
                    return seed
            except json.JSONDecodeError:
                pass
        registry = {"hub": _default_registry_hub(), "works": [entry]}
        registry_path.parent.mkdir(parents=True, exist_ok=True)
        registry_path.write_text(_format_registry_js(registry), encoding="utf-8")
        _sync_works_json(registry)
        return registry

    raw = registry_path.read_text(encoding="utf-8")

    # Path 1: Marker-delimited registry generated by exhibit-init
    if REGISTRY_START_MARKER in raw and REGISTRY_END_MARKER in raw:
        start_idx = raw.index(REGISTRY_START_MARKER) + len(REGISTRY_START_MARKER)
        end_idx = raw.index(REGISTRY_END_MARKER)
        block = raw[start_idx:end_idx]
        obj_hit = _extract_balanced_json(block, "{", "}")
        if obj_hit and isinstance(obj_hit[2], dict) and isinstance(obj_hit[2].get("works"), list):
            registry = obj_hit[2]
            if isinstance(registry.get("hub"), dict):
                registry["hub"]["updatedAt"] = date.today().isoformat()
            registry["works"] = _merge_registry_entry(registry["works"], entry)
            registry_path.write_text(_format_registry_js(registry), encoding="utf-8")
            _sync_works_json(registry)
            return registry
        arr_hit = _extract_balanced_json(block, "[", "]")
        if arr_hit and isinstance(arr_hit[2], list):
            registry = {"hub": _default_registry_hub(), "works": _merge_registry_entry(arr_hit[2], entry)}
            registry_path.write_text(_format_registry_js(registry), encoding="utf-8")
            _sync_works_json(registry)
            return registry

    # Path 2: Custom works-registry.js assigning { hub, works } object (JSON or JS object literal)
    obj_hit = _extract_balanced_json(raw, "{", "}")
    if obj_hit and isinstance(obj_hit[2], dict) and isinstance(obj_hit[2].get("works"), list):
        start, end, registry = obj_hit
        if isinstance(registry.get("hub"), dict):
            registry["hub"]["updatedAt"] = date.today().isoformat()
        registry["works"] = _merge_registry_entry(registry["works"], entry)
        serialized = json.dumps(registry, ensure_ascii=False, indent=2)
        registry_path.write_text(raw[:start] + serialized + raw[end:], encoding="utf-8")
        _sync_works_json(registry)
        return registry

    # Path 3: Custom works-registry.js with a top-level JSON/JS array assignment
    arr_hit = _extract_balanced_json(raw, "[", "]")
    if arr_hit and isinstance(arr_hit[2], list):
        start, end, existing = arr_hit
        updated = _merge_registry_entry(existing, entry)
        serialized = json.dumps(updated, ensure_ascii=False, indent=2)
        registry_path.write_text(raw[:start] + serialized + raw[end:], encoding="utf-8")
        return {"hub": _default_registry_hub(), "works": updated}

    # Path 4: Sibling works.json fallback before ever overwriting an existing registry
    if works_json_path.is_file():
        try:
            seed = json.loads(works_json_path.read_text(encoding="utf-8"))
            if isinstance(seed, dict) and isinstance(seed.get("works"), list):
                if isinstance(seed.get("hub"), dict):
                    seed["hub"]["updatedAt"] = date.today().isoformat()
                seed["works"] = _merge_registry_entry(seed["works"], entry)
                registry_path.write_text(_format_registry_js(seed), encoding="utf-8")
                _sync_works_json(seed)
                return seed
        except json.JSONDecodeError:
            pass

    # Fallback: write canonical format
    registry = {"hub": _default_registry_hub(), "works": [entry]}
    registry_path.write_text(_format_registry_js(registry), encoding="utf-8")
    _sync_works_json(registry)
    return registry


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

    docs_report: dict[str, Any] = {"enabled": False}
    if not args.no_docs:
        docs_dir = resolve_docs_dir(out_dir, args.docs_dir)
        works_dir = docs_dir / "works"
        works_dir.mkdir(parents=True, exist_ok=True)

        doc_html_path = works_dir / f"{slug}.html"
        doc_html_path.write_text(
            build_design_doc_html(
                slug=slug,
                title_zh=title_zh,
                title_en=title_en,
                mode=args.mode,
                category=args.category,
                category_label_zh=cat_label_zh,
                category_label_en=cat_label_en,
                version=version,
                component_name=component_name,
                asset_prefix=asset_prefix,
                kicker=kicker,
                model_chain=model_chain,
            ),
            encoding="utf-8",
        )

        index_html_path = docs_dir / "index.html"
        index_created = False
        if not index_html_path.is_file():
            index_html_path.write_text(build_docs_index_html(), encoding="utf-8")
            index_created = True

        registry_js_path = docs_dir / "works-registry.js"
        registry_entry: dict[str, Any] = {
            "slug": slug,
            "id": slug,
            "dir": out_dir.name,
            "title": title_zh,
            "titleEn": title_en,
            "kicker": kicker or f"{cat_label_en.upper()} · {version}",
            "version": version,
            "category": args.category,
            "categoryLabel": cat_label_zh,
            "categoryLabelEn": cat_label_en,
            "mode": args.mode,
            "status": "draft",
            "statusLabel": "设计方案",
            "featured": False,
            "docPath": f"works/{slug}.html",
            "href": f"works/{slug}.html",
            "subtitle": f"{title_zh} · 互动展品",
            "summary": f"{title_zh} 互动展品",
            "capabilities": ["mute", "reset"],
            "palette": [c[0] for c in DEFAULT_DOC_PALETTE[:4]],
            "updatedAt": date.today().isoformat(),
        }
        upsert_works_registry(registry_js_path, registry_entry)

        docs_report = {
            "enabled": True,
            "docs_dir": str(docs_dir),
            "doc_html": str(doc_html_path),
            "index_html": str(index_html_path),
            "registry_js": str(registry_js_path),
            "index_created": index_created,
        }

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
        "docs": docs_report,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"[OK] Initialized {args.mode} exhibit '{slug}' ({version}) in {out_dir}")
        print(f"  Title (zh/en): {title_zh} / {title_en}")
        print(f"  Component    : {report['component']}")
        print(f"  Manifest     : {report['manifest']}")
        if docs_report["enabled"]:
            print(f"  Design Doc   : {docs_report['doc_html']}")
            print(f"  Docs Hub     : {docs_report['index_html']}")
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
    p_init.add_argument(
        "--docs-dir",
        default="",
        help="Target docs hub directory (default: <out>/../docs if parent docs/index.html exists, else <out>/docs)",
    )
    p_init.add_argument("--no-docs", action="store_true", help="Skip generating HTML design doc and docs hub entry")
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
