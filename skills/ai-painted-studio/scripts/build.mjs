// Joins the Painted World WebGL2 engine and one scene file into a single offline HTML file.
// Usage:
//   node scripts/build.mjs --scene <path/to/scene.js> --out <path/to/out.html>
//   node scripts/build.mjs <path/to/scene.js> [--out <path/to/out.html>]
//   node scripts/build.mjs                    (smoke build using guides/scene-template.js)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const ENGINE_PARTS = ['geometry', 'builder', 'kit', 'renderer', 'player', 'sound'];

export function resolveScenePath(input) {
  if (!input || input === 'template' || input === 'scene-template') {
    return path.join(ROOT, 'guides', 'scene-template.js');
  }
  const candidates = [
    path.resolve(process.cwd(), input),
    path.resolve(ROOT, input),
    path.resolve(process.cwd(), 'scenes', input.endsWith('.js') ? input : `${input}.js`),
    path.resolve(ROOT, 'scenes', input.endsWith('.js') ? input : `${input}.js`),
  ];
  for (const p of candidates) {
    if (fs.existsSync(p) && fs.statSync(p).isFile()) return p;
  }
  throw new Error(`Scene file not found: ${input}`);
}

export function sceneNameOf(scenePath) {
  return path.basename(scenePath, path.extname(scenePath));
}

export function page(sceneInput, film = false) {
  const scenePath = resolveScenePath(sceneInput);
  const name = sceneNameOf(scenePath);
  const engineJs = ENGINE_PARTS
    .map((f) => path.join(ROOT, 'engine', `${f}.js`))
    .filter((p) => fs.existsSync(p))
    .map((p) => fs.readFileSync(p, 'utf8'));
  const sceneJs = fs.readFileSync(scenePath, 'utf8');
  const js = [...engineJs, sceneJs].join('\n').replace(/<\/script/gi, '<\\/script');
  const titleMatch = /title:\s*(['"])([^'"]+)\1/.exec(sceneJs);
  const altMatch = /alt:\s*(['"])([^'"]+)\1/.exec(sceneJs);
  const title = titleMatch ? titleMatch[2] : name;
  const alt = altMatch ? altMatch[2] : '';

  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${title}</title>
<style>html,body{margin:0;height:100%;background:#F1EADB;overflow:hidden}body{display:grid;place-items:center}canvas{width:min(100vw,100vh);height:min(100vw,100vh);display:block;touch-action:none;cursor:pointer}body[data-error]::after{content:attr(data-error);position:fixed;font:18px/1.4 Georgia,serif;color:#5b5246;padding:24px;text-align:center}</style></head>
<body><canvas id="c" width="720" height="720" role="img" aria-label="${alt}"></canvas><script>
${js}
${film ? '' : "PW.play(document.getElementById('c'), PW.scene);"}
</script></body></html>`;
}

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

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { opt, pos } = parseArgs(process.argv.slice(2));
  if (opt.help || opt.h) {
    console.log('usage: node scripts/build.mjs [--scene <scene.js>] [--out <out.html>] [--film]');
    process.exit(0);
  }
  const sceneInput = opt.scene || pos[0] || 'scene-template';
  const scenePath = resolveScenePath(sceneInput);
  const name = sceneNameOf(scenePath);
  const outPath = path.resolve(opt.out || path.join(process.cwd(), 'output', `${name}.html`));
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, page(scenePath, Boolean(opt.film)));
  console.log(outPath, `${(fs.statSync(outPath).size / 1024).toFixed(0)} KB`);
}
