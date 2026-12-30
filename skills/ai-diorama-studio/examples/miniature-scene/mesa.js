import * as T from 'three'
import { workshop, tau } from './atelier.js'

export function mesa() {
  const { root, group, box, drum, rock, solid, slab, beam, random, finish } = workshop(7)
  const dark = '#273446',
    jade = '#168686',
    gold = '#dd8934',
    sand = '#ffda93',
    rust = '#a54533'
  const footprint = [
    [-4.4, -0.6],
    [-3, -2.16],
    [-0.5, -2.68],
    [2.8, -2.23],
    [4.26, -1.1],
    [4.2, 1],
    [2.4, 2.57],
    [-0.6, 2.68],
    [-3.66, 1.85],
  ]
  slab(root, dark, footprint, -0.92, -0.65, 0.11)
  slab(root, gold, footprint, -0.65, -0.56, 0.06)
  slab(root, rust, footprint, -0.56, -0.34, 0.07)
  slab(root, '#ed9b55', footprint, -0.34, -0.22, 0.06)
  const strata = ['#ae4732', '#d56736', '#ef924a', '#c45633', '#933833', '#da6b3a', '#f6a659', '#ffc479']
  function ridge(x, z, w, d, h) {
    const p = group(root, x, -0.22, z, random() * 0.23)
    const levels = [1, 0.91, 0.85, 0.86, 0.78, 0.8, 0.75, 0.84, 0.81]
    const outline = Array.from({ length: 9 }, (_, i) => {
      const a = (i * tau) / 9,
        r = 0.9 + random() * 0.18
      return [Math.cos(a) * w * r, Math.sin(a) * d * r]
    })
    strata.forEach((c, i) => {
      const ring = outline.map(([u, v]) => [u * levels[i], v * levels[i]])
      slab(p, c, ring, (h * i) / 8, (h * (i + 1)) / 8, 0.022)
    })
  }
  ridge(1.91, -0.46, 2.04, 1.88, 2.36)
  ridge(-2.36, 0.38, 1.68, 1.35, 2.36)
  ridge(-2.41, -1.19, 0.89, 0.84, 3.38)
  ridge(-3.38, -0.65, 0.58, 0.55, 2.78)
  ridge(2.91, 0.93, 0.85, 0.82, 1.3)
  ridge(-1.59, 1.42, 0.73, 0.6, 1.19)
  // A real opening keeps the canyon visible from both banks.
  const arch = new T.Shape()
  arch.moveTo(-1.55, 0.41)
  arch.lineTo(-1.11, 0.41)
  arch.lineTo(-1.11, 0.69)
  arch.absarc(0, 0.69, 1.11, Math.PI, 0, true)
  arch.lineTo(1.11, 0.41)
  arch.lineTo(1.55, 0.41)
  arch.lineTo(1.55, 2.04)
  arch.lineTo(-1.55, 2.04)
  arch.closePath()
  solid(
    root,
    new T.ExtrudeGeometry(arch, { depth: 0.64, bevelEnabled: false }),
    '#bb6747',
    -0.31,
    0,
    -0.32,
  )
  for (let i = 0; i < 17; i++) {
    const a = (Math.PI * (i + 0.5)) / 17
    box(
      root,
      i % 2 ? '#ffe3aa' : '#e6a674',
      -0.31 + 1.19 * Math.cos(a),
      0.69 + 1.19 * Math.sin(a),
      0,
      0.21,
      0.23,
      0.71,
    ).rotation.z = a
  }
  box(root, sand, -0.31, 2.1, 0, 3.64, 0.13, 0.87)
  for (const s of [-1, 1]) {
    box(root, dark, -0.31, 2.43, s * 0.39, 3.6, 0.045, 0.045)
    for (let i = 0; i <= 10; i++) box(root, dark, -2.1 + 0.36 * i, 2.3, s * 0.39, 0.04, 0.28, 0.04)
  }
  for (const x of [-2.1, 0.67]) {
    for (const z of [-0.39, 0.39]) {
      box(root, rust, x, 2.36, z, 0.16, 0.42, 0.16)
      box(root, '@#ffce72', x, 2.64, z, 0.134, 0.18, 0.134)
      box(root, dark, x, 2.76, z, 0.2, 0.054, 0.2)
    }
  }
  for (let i = 0; i < 12; i++) {
    box(root, '#c38551', -1.91 + i * 0.22, 2.166, 0, 0.018, 0.01, 0.69)
  }
  const obs = group(root, 1.94, 2.14, -0.47)
  drum(obs, rust, 0, 0.12, 0, 1.26, 0.24)
  drum(obs, '#ffe7ba', 0, 0.68, 0, 1.14, 1.02, 1.14, 24)
  for (let i = 0; i < 12; i++) {
    const w = group(obs, 0, 0.68, 0, (i * tau) / 12)
    if (i === 10) {
      box(w, dark, 0, -0.055, 1.146, 0.47, 0.94, 0.09)
      box(w, rust, 0, -0.09, 1.2, 0.35, 0.86, 0.04)
      box(w, gold, 0, 0.36, 1.21, 0.58, 0.06, 0.11)
      box(w, '@#6ca691', 0, 0.2, 1.23, 0.26, 0.15, 0.03)
      continue
    }
    box(w, dark, 0, 0, 1.137, 0.25, 0.61, 0.055)
    box(w, '@#65b6be', 0, 0, 1.17, 0.16, 0.52, 0.035)
    box(w, gold, 0, -0.31, 1.18, 0.33, 0.075, 0.11)
  }
  for (const [y, c, r] of [
    [1.17, dark, 1.29],
    [1.27, gold, 1.24],
    [1.37, dark, 1.21],
  ])
    drum(obs, c, 0, y, 0, r, 0.1, r, 32)
  const dome = group(obs, 0, 1.4, 0, 1.91)
  for (const s of [-1, 1]) {
    const shell = solid(
      dome,
      new T.SphereGeometry(1.13, 20, 10, Math.PI / 2, Math.PI, 0, Math.PI / 2),
      jade,
      s * 0.106,
      0,
      0,
    )
    if (s < 0) shell.rotation.y = Math.PI
    solid(dome, new T.TorusGeometry(1.131, 0.047, 6, 32, Math.PI), gold, s * 0.106, 0, 0).rotation.y =
      Math.PI / 2
  }
  solid(dome, new T.SphereGeometry(1.08, 24, 12), dark, 0, 0, 0)
  const scope = group(dome, 0, 0, 0)
  scope.rotation.x = 1.01
  drum(scope, dark, 0, 1.52, 0, 0.19, 1.58, 0.255, 24)
  for (const y of [1.15, 1.87, 2.29]) drum(scope, gold, 0, y, 0, 0.28, 0.114, 0.28, 24)
  drum(scope, '#71caca', 0, 2.355, 0, 0.216, 0.02, 0.216, 24)

  function cactus(x, y, z, h) {
    const p = group(root, x, y, z, random() * 0.6)
    p.scale.setScalar(h)
    drum(p, '#3b7760', 0, 0.5, 0, 0.113, 1, 0.09, 8)
    rock(p, '#3b7760', 0, 1, 0, 0.09, 0.095, 0.09)
    for (const s of [-1, 1]) {
      const a = 0.49 + s * 0.14
      beam(p, '#53865c', [0, a, 0], [0.27 * s, a + 0.1, 0], 0.071)
      drum(p, '#53865c', 0.27 * s, a + 0.24, 0, 0.074, 0.32, 0.067, 8)
      rock(p, '#e84c32', 0.27 * s, a + 0.42, 0, 0.075, 0.065, 0.075)
    }
  }
  cactus(-2.67, 2.14, 0.4, 1.28)
  cactus(-2.05, 2.14, 0.83, 0.58)
  cactus(2.93, 1.08, 1.02, 0.81)
  cactus(-0.49, -0.22, 1.75, 0.69)
  for (let i = 0; i < 54; i++) {
    const a = random() * tau,
      x = 3.46 * Math.cos(a),
      z = 1.98 * Math.sin(a)
    const r = random() * 0.19 + 0.056
    rock(root, i % 3 ? '#b95837' : '#ffd276', x, -0.19, z, r * 1.42, r * 0.85, r)
  }
  for (const [x, y, z] of [
    [-3.18, 2.14, 0.12],
    [-2.66, 2.14, 1.02],
    [-1.6, 0.97, 1.42],
    [1.27, 2.14, 0.65],
    [1.86, 2.14, 0.79],
    [1.03, -0.22, 1.87],
    [0.29, -0.22, 2.29],
    [-2.75, -0.22, 1.68],
  ]) {
    for (let k = 0; k < 9; k++) {
      const leaf = group(root, x, y, z, k * 2.4)
      const blade = drum(leaf, k % 2 ? '#648357' : '#87984c', 0, 0.118, 0.114, 0.067, 0.34, 0, 5)
      blade.rotation.x = 0.45 + random() * 0.78
    }
  }
  return finish()
}
