// Renders stills, 16:9 gallery covers, loop seam checks, or 60fps looping MP4 films in headless Chrome.
// Usage:
//   node scripts/render.mjs --scene <scene.js> --still 0,9 [--size 1080] [--ss 2] [--out dir]
//   node scripts/render.mjs --scene <scene.js> --cover16x9 [--at 9] [--out dir]
//   node scripts/render.mjs --scene <scene.js> --seam
//   node scripts/render.mjs --scene <scene.js> --film [--size 1080] [--ss 2] [--out dir]
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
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
const sceneInput = opt.scene || pos[0];
if (!sceneInput || !(opt.still || opt.film || opt.seam || opt.cover16x9)) {
  console.log('usage: render.mjs --scene <scene.js> (--still t1,t2 | --cover16x9 [--at 9] | --seam | --film) [--size 1080] [--ss 2] [--out dir]');
  process.exit(1);
}

const scenePath = resolveScenePath(sceneInput);
const name = sceneNameOf(scenePath);
const size = +(opt.size || 1080);
const ss = +(opt.ss || 2);
const out = path.resolve(opt.out || path.join(process.cwd(), 'output'));
fs.mkdirSync(out, { recursive: true });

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

let sink = null;
const body = async (q) => {
  const chunks = [];
  for await (const chunk of q) chunks.push(chunk);
  return Buffer.concat(chunks);
};

const srv = http.createServer(async (q, r) => {
  if (q.method === 'POST') {
    const b = await body(q);
    await sink(q.url, b);
    r.end('ok');
  } else {
    r.setHeader('content-type', 'text/html; charset=utf-8');
    r.end(q.url === '/' ? buildHtml(scenePath, true) : '');
  }
}).listen(0, '127.0.0.1');
await once(srv, 'listening');

const br = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  protocolTimeout: 3600000,
  args: [
    '--use-angle=' + (process.env.ANGLE || (process.platform === 'win32' ? 'd3d11' : 'default')),
    '--enable-gpu',
    '--ignore-gpu-blocklist',
    '--force_high_performance_gpu',
  ],
});

const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'ai-painted-studio-'));

try {
  const pg = await br.newPage();
  let bad = null;
  pg.on('console', (m) => {
    if (m.type() === 'error' && !/favicon/.test(m.text())) console.error('page:', m.text());
  });
  pg.on('pageerror', (e) => {
    bad = e;
    console.error('page error:', e.message);
  });
  await pg.goto(`http://127.0.0.1:${srv.address().port}/`);
  if (bad) throw bad;

  const renderSize = opt.cover16x9 ? 720 : size;
  console.log(await pg.evaluate((sz, superSample) => {
    const c = document.getElementById('c');
    c.width = c.height = sz;
    const t = performance.now();
    window.film = new PW.Film(c, PW.scene, { ss: superSample });
    const g = film.p.gl, e = g.getExtension('WEBGL_debug_renderer_info');
    return `${PW.scene.title}: ${film.p.count} strokes, built in ${((performance.now() - t) / 1000).toFixed(1)} s, ${e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : ''}`;
  }, renderSize, ss));

  if (opt.seam) {
    const m = await pg.evaluate(() => {
      const g = film.p.gl, W = film.p.cv.width, n = film.n;
      const at = (i) => {
        film.seek(i);
        film.draw();
        const d = new Uint8Array(W * W * 4);
        g.bindFramebuffer(g.FRAMEBUFFER, null);
        g.readPixels(0, 0, W, W, g.RGBA, g.UNSIGNED_BYTE, d);
        return d;
      };
      const f = [0, 1, n - 2, n - 1].map(at);
      const D = (a, b) => {
        let s = 0, big = 0;
        for (let i = 0; i < a.length; i += 4) {
          const e = Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]);
          s += e;
          if (e > 90) big++;
        }
        return [s / (W * W * 3), big];
      };
      return { first: D(f[0], f[1]), last: D(f[2], f[3]), seam: D(f[3], f[0]) };
    });
    const near = [0, 1].map((k) => Math.max(m.first[k], m.last[k]));
    const good = m.seam[0] < near[0] * 1.5 + 0.02 && m.seam[1] < near[1] * 1.8 + 60;
    console.log(`${good ? 'ok  ' : 'LOOK'} raw seam    change ${m.seam[0].toFixed(3)} against ${near[0].toFixed(3)}, strongly changed pixels ${m.seam[1]} against ${near[1]}`);
    process.exitCode = good ? 0 : 1;
  } else if (opt.cover16x9) {
    const coverFile = path.join(out, opt.name ? `${opt.name}.png` : `${name}-cover-16x9.png`);
    const atSec = opt.at !== undefined ? Number(opt.at) : null;
    sink = async (_, b) => fs.writeFileSync(coverFile, b);
    await pg.evaluate(async (at) => {
      const targetSec = at !== null && !Number.isNaN(at) ? at : Math.min(9, PW.scene.loop * 0.55);
      film.seek(Math.round(targetSec * 60));
      film.draw();
      const cv2 = document.createElement('canvas');
      cv2.width = 1280;
      cv2.height = 720;
      const ctx = cv2.getContext('2d');
      ctx.fillStyle = '#F1EADB';
      ctx.fillRect(0, 0, 1280, 720);
      ctx.drawImage(film.p.cv, (1280 - 720) / 2, 0, 720, 720);
      const blob = await new Promise((r) => cv2.toBlob(r, 'image/png'));
      await fetch('/cover', { method: 'POST', body: blob });
    }, atSec);
    console.log(coverFile);
  } else if (opt.still) {
    for (const t of String(opt.still).split(',').map(Number)) {
      const f = path.join(out, opt.name ? `${opt.name}.png` : `still-${t}.png`);
      sink = async (_, b) => fs.writeFileSync(f, b);
      await pg.evaluate(async (sec) => {
        film.seek(Math.round(sec * 60));
        film.draw();
        const blob = await new Promise((r) => film.p.cv.toBlob(r, 'image/png'));
        await fetch('/still', { method: 'POST', body: blob });
      }, t);
      if (!opt.sheet) console.log(f);
    }
  } else {
    const n = await pg.evaluate(() => film.n);
    const wav = path.join(tmpDir, `${name}.wav`);
    const part = path.join(tmpDir, `${name}.part.mp4`);
    const mp4 = path.join(out, `${name}.mp4`);
    sink = async (_, b) => fs.writeFileSync(wav, b);
    const have = await pg.evaluate(async () => {
      if (!PW.renderSound || !PW.scene.audio) return false;
      await fetch('/sound', { method: 'POST', body: await PW.renderSound(PW.scene) });
      return true;
    });
    const ff = spawn('ffmpeg', [
      '-y', '-v', 'error',
      '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${size}x${size}`, '-r', '60', '-i', '-',
      ...(have ? ['-i', wav, '-c:a', 'aac', '-b:a', '192k', '-shortest'] : []),
      '-vf', 'vflip,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '17',
      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
      '-movflags', '+faststart',
      part,
    ], { stdio: ['pipe', 'inherit', 'inherit'] });

    sink = async (_, b) => {
      if (!ff.stdin.write(b)) await once(ff.stdin, 'drain');
    };
    const t0 = Date.now();
    for (let i = 0; i < n; i += 30) {
      await pg.evaluate(async (a, b) => {
        const g = film.p.gl, W = film.p.cv.width, d = new Uint8Array(W * W * 4);
        for (let k = a; k < b; k++) {
          film.seek(k);
          film.draw();
          g.bindFramebuffer(g.FRAMEBUFFER, null);
          g.readPixels(0, 0, W, W, g.RGBA, g.UNSIGNED_BYTE, d);
          await fetch('/frame', { method: 'POST', body: d });
        }
      }, i, Math.min(n, i + 30));
      if (i % 240 === 0) console.log(`${i}/${n}  ${((Date.now() - t0) / 1000).toFixed(0)} s`);
    }
    ff.stdin.end();
    const [code] = await once(ff, 'close');
    if (code) throw new Error('ffmpeg stopped with code ' + code);
    fs.copyFileSync(part, mp4);
    console.log(mp4);
  }
} finally {
  await br.close();
  srv.close();
  srv.closeAllConnections?.();
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
