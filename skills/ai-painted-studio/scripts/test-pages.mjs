// Opens a built offline HTML page (or builds a scene temporarily), makes the gesture with a real pointer,
// lets go, and checks reveal, return, silence before touch, sound after touch, zero network, and zero errors.
// Usage:
//   node scripts/test-pages.mjs --html <page.html> [--shots dir]
//   node scripts/test-pages.mjs --scene <scene.js> [--shots dir]
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import puppeteer from 'puppeteer-core';
import { page as buildHtml, resolveScenePath, sceneNameOf } from './build.mjs';

function parseArgs(argv) {
  const opt = {};
  const pos = [];
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--')) {
      const k = argv[i].slice(2);
      opt[k] = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true;
    } else {
      pos.push(argv[i]);
    }
  }
  return { opt, pos };
}

const { opt, pos } = parseArgs(process.argv.slice(2));
const shots = opt.shots ? path.resolve(opt.shots) : null;
if (shots) fs.mkdirSync(shots, { recursive: true });

let tmpDir = null;
const targets = [];

if (opt.html) {
  const htmlPath = path.resolve(opt.html);
  targets.push({ label: path.basename(htmlPath, '.html'), htmlPath });
} else if (opt.scene) {
  const scenePath = resolveScenePath(opt.scene);
  const label = sceneNameOf(scenePath);
  tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'ai-painted-studio-test-'));
  const htmlPath = path.join(tmpDir, `${label}.html`);
  fs.writeFileSync(htmlPath, buildHtml(scenePath, false));
  targets.push({ label, htmlPath });
} else if (pos[0]) {
  const p = path.resolve(pos[0]);
  if (p.endsWith('.html') && fs.existsSync(p)) {
    targets.push({ label: path.basename(p, '.html'), htmlPath: p });
  } else {
    const scenePath = resolveScenePath(pos[0]);
    const label = sceneNameOf(scenePath);
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'ai-painted-studio-test-'));
    const htmlPath = path.join(tmpDir, `${label}.html`);
    fs.writeFileSync(htmlPath, buildHtml(scenePath, false));
    targets.push({ label, htmlPath });
  }
} else {
  const scenePath = resolveScenePath('scene-template');
  tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'ai-painted-studio-test-'));
  const htmlPath = path.join(tmpDir, 'scene-template.html');
  fs.writeFileSync(htmlPath, buildHtml(scenePath, false));
  targets.push({ label: 'scene-template', htmlPath });
}

const chrome = process.env.CHROME || [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
].find((p) => fs.existsSync(p));

if (!chrome) {
  console.error('Chrome not found. Install Google Chrome/Chromium or set CHROME=/path/to/chrome.');
  process.exit(1);
}

const br = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  args: ['--ignore-gpu-blocklist', '--enable-gpu', ...(process.platform === 'win32' ? ['--use-angle=d3d11'] : [])],
});

let failed = 0;
try {
  for (const { label, htmlPath } of targets) {
    const p = await br.newPage();
    await p.setViewport({ width: 900, height: 900 });
    const err = [], net = [];
    p.on('pageerror', (e) => err.push(e.message));
    p.on('console', (m) => m.type() === 'error' && err.push(m.text()));
    p.on('request', (r) => {
      if (!r.url().startsWith('file:') && !r.url().startsWith('data:')) net.push(r.url());
    });
    await p.evaluateOnNewDocument(() => {
      window.__ctx = 0;
      const A = window.AudioContext;
      if (A) {
        window.AudioContext = class extends A {
          constructor(...a) {
            super(...a);
            window.__ctx++;
          }
        };
      }
    });
    await p.goto(pathToFileURL(htmlPath).href);
    await p.waitForFunction(() => window.PW && PW.live, { timeout: 60000 });
    await new Promise((r) => setTimeout(r, 3500));

    const quiet = await p.evaluate(() => window.__ctx === 0);
    const sig = () => p.evaluate(() => {
      const v = PW.live.sim.sound();
      return v.open ?? v.clear ?? 0;
    });
    const before = await sig();

    // Follow the film's own hand path, sampled into screen positions
    const path2 = await p.evaluate(() => {
      const o = [];
      for (let t = 0; t < PW.scene.loop; t += 0.1) {
        const h = PW.scene.hand(t);
        if (h.a > 0.5) {
          const q = PW.live.painter.project(h.p);
          const r = document.getElementById('c').getBoundingClientRect();
          o.push([r.left + q[0] * r.width, r.top + (1 - q[1]) * r.height]);
        }
      }
      return o;
    });

    if (path2.length > 0) {
      await p.mouse.move(...path2[0]);
      await p.mouse.down();
      for (const q of path2) {
        await p.mouse.move(...q);
        await new Promise((r) => setTimeout(r, 85));
      }
    }
    const held = await sig();
    if (shots) await p.screenshot({ path: path.join(shots, `${label}-page.png`) });
    const sound = await p.evaluate(() => window.__ctx === 1);
    const fps = await p.evaluate(() => new Promise((r) => {
      let n = 0;
      const a = performance.now();
      const f = () => (++n < 60 ? requestAnimationFrame(f) : r(59000 / (performance.now() - a)));
      requestAnimationFrame(f);
    }));
    const lv = await p.evaluate(() => PW.live.level);

    await p.mouse.up();
    await new Promise((r) => setTimeout(r, 9000));
    const after = await sig();
    const pass = !err.length && !net.length && quiet && sound && held > before + 0.4 && after < before + 0.12;
    if (!pass) failed++;
    console.log(`${pass ? 'ok  ' : 'FAIL'} ${label}: reveal ${before.toFixed(2)} -> ${held.toFixed(2)} -> ${after.toFixed(2)}, silent before touch ${quiet}, sound after ${sound}, network ${net.length}, errors ${err.length ? err[0] : 0}, ${fps.toFixed(0)} fps at quality step ${lv}`);
    await p.close();
  }
} finally {
  await br.close();
  if (tmpDir) fs.rmSync(tmpDir, { recursive: true, force: true });
}
process.exit(failed ? 1 : 0);
