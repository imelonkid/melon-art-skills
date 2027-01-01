import * as T from 'three'
import { portraits } from './portraits.mjs'
import { section, skin, front, lid, eyeHeight, seam, bell, smooth } from './shape.mjs'
const { sin, cos, PI, abs } = Math,
  tau = 2 * PI
const colour = (x) => new T.Color(x)
const mix = (a, b, t) => colour(a).lerp(colour(b), Math.max(0, Math.min(1, t)))
const wave = (t) => sin(PI * t)
// Costume and palette belong to this particular ink-and-colour study.
const palette = {
  man: { skin: 0xe5b17d, lip: 0x95513a, hair: 0x302522, robe: 0x406463 },
  woman: { skin: 0xf2c59b, lip: 0xb55041, hair: 0x2b2222, robe: 0x986052 },
  child: { skin: 0xf1bb86, lip: 0xb76249, hair: 0x37251f, robe: 0xad4632 },
  elder: { skin: 0xd7a47b, lip: 0x975949, hair: 0x73685a, robe: 0x596272 },
}
const ink = 0x442920,
  sepia = 0x89523b

// Batch the continuous form separately from the ink study and hair.
// Joining coincident tips avoids a ring of zero-area triangles at each pole.
class Sheet {
  pos = []
  rgb = []
  index = []
  patch(cols, rows, sample, tint, loop = false) {
    let prev = []
    const width = loop ? cols : cols + 1
    for (let j = 0; j <= rows; j++) {
      const row = []
      for (let i = 0; i < width; i++) {
        const u = i / cols,
          v = j / rows
        const point = sample(u, v)
        const same = (k) =>
          k !== undefined && point.every((n, d) => abs(n - this.pos[3 * k + d]) < 1e-6)
        if (same(row[0])) row.push(row[0])
        else if (same(prev[i])) row.push(prev[i])
        else {
          row.push(this.pos.length / 3)
          this.pos.push(...point)
          const c = typeof tint === 'function' ? tint(u, v, point) : tint
          this.rgb.push(...colour(c).toArray())
        }
      }
      if (j)
        for (let i = 0; i < cols; i++) {
          const k = (i + 1) % width
          const a = prev[i],
            b = prev[k],
            c = row[i],
            d = row[k]
          if (a !== b && a !== c && b !== c) this.index.push(a, b, c)
          if (b !== c && b !== d && c !== d) this.index.push(b, d, c)
        }
      prev = row
    }
  }
  oval(center, r, c, n = 40) {
    this.patch(
      n,
      n / 2,
      (u, v) => [
        center[0] + r[0] * sin(u * tau) * wave(v),
        center[1] - r[1] * cos(PI * v),
        center[2] + r[2] * cos(u * tau) * wave(v),
      ],
      c,
      true,
    )
  }
  mesh(name) {
    const g = new T.BufferGeometry()
    g.setAttribute('position', new T.Float32BufferAttribute(this.pos, 3))
    g.setAttribute('color', new T.Float32BufferAttribute(this.rgb, 3))
    g.setIndex(this.index)
    g.computeVertexNormals()
    const mesh = new T.Mesh(
      g,
      new T.MeshLambertMaterial({ vertexColors: true, side: T.DoubleSide }),
    )
    mesh.name = name
    return mesh
  }
}

function pinna(form, paint, p, s) {
  const size = p.earSize
  const width = section(p, p.ear)[0] - 1
  const map = (u, v, w) => [
    s * (width + size * (0.6 * u + 0.8 * w)),
    p.ear + v * size,
    p.earDepth + size * (-0.8 * u + 0.6 * w),
  ]
  const shell = (a, r) => {
    const u = 14 * sin(a) * r,
      v = 25 * cos(a) * r
    const w = 4.8 * bell((r - 0.81) / 0.14) + 3 * bell((r - 0.49) / 0.13) + 2.1 * bell((v + 18) / 7)
    return map(u * (1 + v * 0.009) + v * 0.16, v, 5 + w - 6 * r ** 5)
  }
  form.patch(
    88,
    32,
    (u, r) => shell(tau * u, r),
    (u, r) => mix(p.skin, 0xab5d45, 0.55 * bell(r / 0.57) + 0.21 * bell((r - 0.96) / 0.12)),
    true,
  )
  form.patch(
    88,
    20,
    (u, v) => {
      const a = u * tau,
        r = 1 - v,
        y = 25 * cos(a) * r
      const rim = shell(a, 1)
      const xyz = map(14 * sin(a) * r * (1 + y * 0.009) + y * 0.16, y, -5)
      const lower = map(14 * sin(a) * (1 + 0.225 * cos(a)) + 4 * cos(a), 25 * cos(a), -5)
      return xyz.map((n, i) => n + (rim[i] - lower[i]) * r ** 3)
    },
    mix(p.skin, sepia, 0.18),
    true,
  )
  form.oval(map(-7, -3, 6.2), [3, 4.4, 3], mix(p.skin, sepia, 0.14), 16)
  paint.oval(map(-3, -3, 6), [1.9, 3.8, 2], sepia, 12)
  for (const [r, a, b, w] of [
    [0.7, -1.64, 2.67, 0.046],
    [0.43, -1.25, 2.12, 0.083],
  ]) {
    paint.patch(
      36,
      1,
      (u, v) => {
        const pt = shell(a + (b - a) * u, r + (v - 0.5) * w * wave(u))
        return [pt[0] + s * 0.38, pt[1], pt[2] + 0.27]
      },
      0xa66348,
    )
  }
}
function features(form, layer, p, s, smile) {
  const old = p.group === 'elder',
    child = p.group === 'child',
    woman = p.group === 'woman'
  const at = (x, y, d = 0.5) => front(p, s * x, y, smile, d)
  const draw = (path, w, c, depth = 0.62) => {
    layer.patch(
      46,
      1,
      (u, v) => {
        const [x, y] = path(u)
        const [x1, y1] = path(Math.max(0, u - 0.002)),
          [x2, y2] = path(Math.min(1, u + 0.002))
        const r = ((v - 0.5) * w * wave(u) ** 0.6) / Math.hypot(x2 - x1, y2 - y1)
        return at(x - (y2 - y1) * r, y + (x2 - x1) * r, depth)
      },
      c,
    )
  }
  const eyeX = (t) => p.spread + (2 * t - 1) * p.halfEye
  form.patch(
    84,
    28,
    (u, v) => {
      return at(eyeX(u), eyeHeight(p, u, v, smile), 0.43 + 2.25 * wave(u) * wave(v))
    },
    (u, v) => {
      const dx = eyeX(u) - p.spread + s * 0.72,
        dy = eyeHeight(p, u, v, smile) - (p.eye + 0.19 * p.aperture + 0.48 * p.tilt)
      const r = Math.hypot(dx, dy) / p.iris
      if (r > 1) return mix(0xf8dfbb, sepia, 0.24 * v + 0.3 * abs(u - 0.5))
      if (Math.hypot(dx + s * 1.44, dy - 1.05) < 0.88) return 0xffefd2
      return r < 0.61 ? 0x281b17 : r > 0.87 ? 0x3b271d : 0x6a4329
    },
  )
  // Roll the lids back over the visible eye. The ink seam and eyelid
  // share the same changing aperture in the neutral and smiling meshes.
  for (const upper of [false, true])
    form.patch(
      52,
      9,
      (u, v) => {
        const h = lid(p, u, smile)[Number(upper)]
        const extent = (upper ? 4.8 : -3.2) * wave(u) ** 0.68
        return at(
          eyeX(u),
          h + v * extent,
          0.48 * (1 - v) + wave(u) * wave(v) * (upper ? 1.18 : 0.7),
        )
      },
      (u, v) => mix(p.skin, sepia, (upper ? 0.24 : 0.2) * (1 - v) * wave(u)),
    )
  draw((t) => [eyeX(t), lid(p, t, smile)[1]], woman ? 2.15 : 1.75, ink, 0.82)
  draw((t) => [eyeX(t), lid(p, t, smile)[0]], 1.03, 0x80513b, 0.8)
  draw(
    (t) => [eyeX(0.07 + 0.9 * t), lid(p, 0.07 + 0.9 * t, smile)[1] + 1.8 + 1.72 * wave(t)],
    0.84,
    0x9c684b,
  )
  draw((t) => [eyeX(1) + 4.6 * t, lid(p, 1, smile)[1] + (woman ? 1.9 : 0.81) * t], 0.98, ink)
  if (!child)
    draw(
      (t) => [p.spread - 2 + 20 * t, p.eye - 6.25 + 3 * t * t + smile],
      old ? 1.1 : 0.56,
      0xb37853,
    )
  const brow = (x) =>
    p.eye +
    15.1 +
    (old ? 2 : 0) +
    1.1 * s +
    wave(x) * (1 + 3 * (p.archPeak - 0.5) * (x - 0.5)) * p.arch +
    p.tail * x -
    2.2 * x ** 3
  for (let i = 0; i < 116; i++) {
    const u = (i + 0.5) / 116,
      t = 0.87 * u
    const n = sin(i * 71.81 + 3 * s),
      offset = (woman ? 1.63 : child ? 1.76 : 2.4) * n * (0.5 + 0.5 * wave(t))
    draw(
      (v) => {
        const f = t + (0.07 + 0.078 * smooth(t / 0.35) + 0.013 * cos(i * 12)) * v
        return [
          p.spread + (f - 0.46) * (2 * p.halfEye + 11),
          brow(f) + offset * (1 - 0.61 * v) + (1.55 - 2 * t) * v + 0.46 * wave(v),
        ]
      },
      0.39 + 0.11 * cos(i * 43),
      mix(old ? 0x554637 : p.hair, 0x966143, 0.29 + 0.2 * n + 0.2 * (1 - smooth(t / 0.26))),
      0.21 + 0.17 * sin(i * 31) ** 2,
    )
  }
  draw(
    (t) => [3 + p.wing * t, p.nose - 6.1 + 1.48 * wave(t) - 0.87 * t],
    child ? 1.02 : 1.75,
    0x754530,
  )
  draw((t) => [p.wing + 1.9 + 3.6 * wave(t), p.nose - 6.9 + 8.48 * t], child ? 0.61 : 1, 0x96573e)
  if (old) {
    for (let i = 0; i < 3; i++)
      draw(
        (t) => [p.spread + 12 + 13 * t, p.eye - 0.6 - 2.6 * i + (2 - 2.2 * i) * t - 0.54 * wave(t)],
        0.7,
        0x9c6647,
      )
    draw((t) => [15 + 13 * t + 3.6 * wave(t), p.nose - 4 - 24 * t + smile * 3 * t], 0.83, 0xa97454)
    draw((t) => [p.mouth + smile * 1.8 + 4 * t, seam(p, 1, smile) - 1.7 - 10 * t], 0.74, 0xa67453)
    draw((t) => [18 + 25 * t, p.eye - 10 - 1.8 * wave(t) + 4 * t * t], 0.87, 0x9d6c55)
  }
  const m = p.mouth + smile * 1.8
  form.patch(
    45,
    12,
    (u, v) => {
      const h = seam(p, u, smile)
      const taper = (1 - u * u) ** 0.74
      return at(
        m * u,
        h + taper * (-4.4 + (7.36 + 1.19 * bell((u - 0.37) / 0.2)) * v) * p.fullness,
        0.53 + taper * 1.26 * sin(2 * PI * v) ** 2,
      )
    },
    (u, v) => mix(p.lip, p.skin, 0.44 * (1 - v)),
  )
  layer.patch(
    40,
    1,
    (u, v) => at(m * u, seam(p, u, smile) + (v - 0.5) * 1.32 * (1 - u * u) ** 0.45, 1.42),
    0x693524,
  )
  draw((t) => [12 * t, p.lips - 8.2 * p.fullness + 0.84 * t * t], 0.7, 0xb37554)
  draw((t) => [m - 1.6 + 3 * t, seam(p, 1, smile) - 2 + 5 * t], 0.24 + smile * 0.71, 0xa66a49)
}

function hairStudy(layer, p) {
  const child = p.group === 'child',
    old = p.group === 'elder',
    woman = p.group === 'woman'
  const top = p.sections.at(-1)[0],
    shade = p.hair
  const edge = (a) =>
    (child ? 99 : old ? 115 : woman ? 109 : 112) +
    (child ? 56 : old ? 69 : woman ? 63 : 59) * cos(a) +
    (child ? 5 : woman ? 9 : 12) * cos(2 * a) -
    (child ? 12 : 19) * bell((cos(a) - 0.25) / 0.16) +
    (old
      ? 16 * bell((cos(a) - 0.69) / 0.24)
      : woman
        ? 6 * sin(a * 2)
        : -5 * bell((cos(a) - 1) / 0.056)) +
    2 * sin(6 * a) +
    1.4 * cos(13 * a) +
    0.73 * sin(29 * a)
  const lock = (a, t, lift = 0) => {
    const b = a + 0.08 * wave(t),
      h = edge(a) + (top - edge(a)) * t * (2 - t)
    const point = skin(p, h, b)
    const rise = (3.1 + 1.5 * wave(t)) * smooth(t / 0.132) + lift
    return [
      point[0] + sin(b) * rise * (1 - t),
      point[1] + rise * t,
      point[2] + cos(b) * rise * (1 - t),
    ]
  }
  layer.patch(
    420,
    58,
    (u, v) => lock(tau * u, v ** 1.54),
    (u, v) => {
      const a = u * tau,
        t = v ** 1.54
      const density = smooth(
        ((top - edge(a)) * t * (2 - t)) / (8 + 2 * cos(17 * a) + 1.2 * cos(129 * a)),
      )
      const gleam = bell((t - 0.34 + 0.07 * sin(4 * a)) / 0.18)
      return mix(
        p.skin,
        mix(
          shade,
          old ? 0xe5d7b8 : 0x76503c,
          (0.09 + 0.16 * gleam) *
            (1 + 0.58 * sin(137 * a + 3 * sin(21 * a)) + 0.28 * cos(47 * a + 1.2 * sin(18 * a))),
        ),
        1 - (1 - density) ** 1.8,
      )
    },
    true,
  )
  for (let i = 0; i < 390; i++) {
    const a = (tau * (i + 0.4 * sin(i * 18.1))) / 390
    layer.patch(
      1,
      10,
      (u, v) => {
        const t = (2 + 3 * sin(i * 71.2) + v * (14 + 3 * cos(i))) / (2 * (top - edge(a)))
        const b = a + 0.015 * cos(i) * wave(v) + (u - 0.5) * 0.008 * wave(v)
        return t < 0 ? skin(p, edge(b) + t * 2 * (top - edge(b)), b) : lock(b, t, 0.17)
      },
      (u, v) => mix(p.skin, shade, smooth(v * 2.7)),
    )
  }
  for (const s of child ? [-1, 1] : [0]) {
    const r = child ? 23 : woman ? 39 : old ? 21 : 29,
      y = top + (child ? -14 : woman ? -5 : 11)
    layer.oval(
      [s * 55, y, woman ? -76 : -38],
      [r, r * 0.89, r * 1.17],
      (u, v) => mix(shade, old ? 0xf7eacf : 0x865e42, 0.21 * sin(u * tau * 21 + v * 6) ** 4),
      72,
    )
    layer.oval(
      [s * 52, y - r * 0.55, woman ? -69 : -38],
      [0.87 * r, 4.8, r],
      child ? 0xa33724 : 0x89442b,
    )
    if (woman) {
      layer.oval([0, y + 2, -63], [55, 1.5, 1.5], 0xbe883b)
      for (const dx of [-1, 1]) layer.oval([dx * 51, y + 2, -63], [4, 5, 5], 0xddbd78)
      for (let i = 0; i < 5; i++)
        layer.oval(
          [42 + 7 * cos((tau * i) / 5), y + 9 + 6 * sin((tau * i) / 5), -50],
          [5, 5, 4],
          0xbe5741,
        )
      layer.oval([42, y + 9, -45], [4, 4, 4], 0xffcc64)
    }
  }
}
export function buildStudy(id, smile = 0) {
  const design = portraits[id]
  const p = { ...design, ...palette[design.group] },
    top = p.sections.at(-1)[0]
  const form = new Sheet(),
    inkwork = new Sheet(),
    locks = new Sheet()
  form.patch(
    216,
    232,
    (u, v) => skin(p, -108 + (top + 108) * v, tau * u, smile),
    (u, v, [x, y, z]) => {
      const spot = (a, h, w, d) => bell((abs(x) - a) / w) * bell((y - h) / d)
      const blush =
        (p.group === 'child' ? 0.48 : 0.29) * spot(42, p.eye - 20 + 5 * smile, 20, 14) +
        0.27 * spot(0, p.nose, 12, 10)
      const orbit = 0.226 * spot(p.spread, p.eye + 6, 23, 9) + 0.18 * spot(11, p.nose - 5, 15, 6)
      const under = 0.23 * bell((y - 5) / 26) * smooth((68 - z) / 46)
      const base = mix(p.skin, 0x995c3a, under)
      if (z < 32) return base
      return mix(mix(base, 0xca5d43, blush), sepia, orbit)
    },
    true,
  )
  for (const side of [-1, 1]) {
    pinna(form, inkwork, p, side)
    features(form, inkwork, p, side, smile)
  }
  hairStudy(locks, p)
  const coat = new Sheet()
  // Fit each collar to the neck at its own height and fore-aft position.
  const [neckWidth, throat, nape] = section(p, p.collar)
  const collar = (a, t, d = 0) => {
    const flare = sin(t * 1.47)
    const r = neckWidth + 6 + 121 * flare
    const axis = (throat + nape) / 2
    return [
      (r + d) * sin(a),
      p.collar - 9 * cos(a) - 125 * t ** 1.41,
      axis + ((throat - nape) / 2 + 9 + 68 * flare + d) * cos(a),
    ]
  }
  coat.patch(
    144,
    64,
    (u, v) => collar(tau * u, 1 - v),
    (u, v) => mix(p.robe, 0x251f1a, 0.09 + 0.045 * sin(16 * tau * u + v)),
    true,
  )
  coat.patch(
    180,
    32,
    (u, v) => {
      const a = tau * u,
        t = (1 - v) * 0.128
      const [x, y, z] = collar(a, t, 1.3)
      return [x, y + (14 - 19 * smooth(cos(a)) * (1 - abs(sin(a)))) * v, z]
    },
    (u, v) => (v > 0.84 ? 0xe4cd9e : mix(p.robe, 0x422c20, 0.31)),
    true,
  )
  for (const s of [1, -1])
    coat.patch(
      24,
      32,
      (u, v) => {
        const a = s * ((-0.31 + u * 0.54) * (1 - v) + (0.37 + u * 0.53) * v)
        const t = 1 - v + 0.044 * v
        const [x, y, z] = collar(a, t, 2.3 + s * 0.63)
        return [x, y + 6 * v ** 4, z]
      },
      (u, v) => (u < 0.12 ? 0xead4a4 : mix(p.robe, 0x301d14, 0.23)),
    )
  coat.oval([0, p.collar - 115, (throat + nape) / 2], [143, 34, 106], p.robe, 64)
  const group = new T.Group()
  group.add(form.mesh('Head'), inkwork.mesh('Ink'), locks.mesh('Hair'), coat.mesh('Shoulders'))
  return group
}

// Build both poses once. Only the skin and the facial brushwork deform.
export function expressionStudy(id) {
  const base = buildStudy(id, 0),
    smiling = buildStudy(id, 1)
  for (const name of ['Head', 'Ink']) {
    const mesh = base.getObjectByName(name),
      target = smiling.getObjectByName(name)
    for (const key of ['position', 'normal']) {
      mesh.geometry.morphAttributes[key] = [target.geometry.attributes[key]]
    }
    mesh.updateMorphTargets()
  }
  return base
}
