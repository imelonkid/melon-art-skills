// Contact sheet of a whole loop, small and quick.
// Usage: node scripts/sheet.mjs --scene <scene.js> [--count 12] [--from s] [--to s] [--out dir]
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { ROOT, resolveScenePath, sceneNameOf } from './build.mjs';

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
if (!sceneInput) {
  console.log('usage: sheet.mjs --scene <scene.js> [--count 12] [--from s] [--to s] [--out dir]');
  process.exit(1);
}

const scenePath = resolveScenePath(sceneInput);
const name = sceneNameOf(scenePath);
const n = +(opt.count || (pos[1] && !opt.scene ? pos[1] : 12));
const sceneSrc = fs.readFileSync(scenePath, 'utf8');
const loop = +(/loop:\s*([\d.]+)/.exec(sceneSrc)?.[1] ?? 18);
const a = opt.from !== undefined ? +opt.from : 0;
const b = opt.to !== undefined ? +opt.to : loop - 0.05;

const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'ai-painted-studio-sheet-'));
const t = [...Array(n)].map((_, i) => (a + ((b - a) * i) / Math.max(1, n - 1)).toFixed(2));

const run = (cmd, args) => {
  const p = spawnSync(cmd, args, { stdio: 'inherit' });
  if (p.status) process.exit(p.status);
};

try {
  run(process.execPath, [
    path.join(ROOT, 'scripts', 'render.mjs'),
    '--scene', scenePath,
    '--still', t.join(','),
    '--size', '480',
    '--out', tmpDir,
    '--sheet',
  ]);
  t.forEach((x, i) => {
    fs.renameSync(path.join(tmpDir, `still-${+x}.png`), path.join(tmpDir, `f${String(i).padStart(2, '0')}.png`));
  });
  const outArg = opt.out ? path.resolve(opt.out) : path.resolve(process.cwd(), 'output');
  const outFile = outArg.endsWith('.png') ? outArg : path.join(outArg, `${name}-sheet.png`);
  fs.mkdirSync(path.dirname(outFile), { recursive: true });
  const cols = Math.min(4, n);
  run('ffmpeg', [
    '-v', 'error', '-y',
    '-i', path.join(tmpDir, 'f%02d.png'),
    '-vf', `tile=${cols}x${Math.ceil(n / cols)}`,
    '-frames:v', '1',
    outFile,
  ]);
  console.log(`${outFile}\ntimes: ${t.join(' ')}`);
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
