import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { smooth, head, root, lock, pigment, tau } from './scalp.mjs'
const { PI, cos, sin } = Math
const V = (...p) => new T.Vector3(...p)
const skin = 0xe7b28b,
  ink = 0x302321,
  gold = 0xb38648
const rgb = ([r, g, b]) => new T.Color().setRGB(r / 255, g / 255, b / 255, T.SRGBColorSpace)

// Use shared seam vertices around closed surfaces. Narrow brush marks are open.
function surface(group, nu, nv, point, color, wrap = true) {
  const pos = [],
    colors = [],
    indices = []
  const stride = nu + (wrap ? 0 : 1)
  for (let j = 0; j <= nv; j++)
    for (let i = 0; i < stride; i++) {
      const u = i / nu,
        v = j / nv
      pos.push(...point(u, v))
      if (typeof color === 'function') colors.push(...color(u, v).toArray())
      if (i === nu || j === nv) continue
      const a = j * stride + i,
        b = j * stride + ((i + 1) % stride)
      indices.push(a, b, a + stride, b, b + stride, a + stride)
    }
  const geo = new T.BufferGeometry()
  geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3))
  if (colors.length) geo.setAttribute('color', new T.Float32BufferAttribute(colors, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  const material = new T.MeshLambertMaterial({
    color: colors.length ? 0xffffff : color,
    vertexColors: !!colors.length,
    side: wrap ? T.FrontSide : T.DoubleSide,
  })
  const mesh = new T.Mesh(geo, material)
  group.add(mesh)
  return mesh
}
function oval(g, c, pos, r) {
  const m = new T.Mesh(new T.SphereGeometry(1, 48, 32), new T.MeshLambertMaterial({ color: c }))
  m.position.set(...pos)
  m.scale.set(...r)
  g.add(m)
  return m
}
function stroke(g, c, width, points) {
  const path = new T.CatmullRomCurve3(points.map((p) => V(...p)))
  const mesh = new T.Mesh(
    new T.TubeGeometry(path, Math.max(points.length - 1, 16), width, 8, false),
    new T.MeshLambertMaterial({ color: c }),
  )
  if (path.points[0].distanceTo(path.points.at(-1)) > 1e-5) {
    for (const end of [points[0], points.at(-1)]) oval(g, c, end, [width, width, width])
  }
  g.add(mesh)
  return mesh
}
const series = (n, fn) => Array.from({ length: n + 1 }, (_, i) => fn(i / n))
function bust(g) {
  surface(g, 144, 108, (u, v) => head(tau * u, PI * (v - 0.5)), skin)
  oval(g, skin, [0, -1.12, -0.11], [0.37, 0.74, 0.39])
  oval(g, 0x35625e, [0, -1.86, -0.13], [1.25, 0.55, 0.72])
  for (const sign of [-1, 1]) {
    oval(g, skin, [sign * 0.767, -0.205, -0.022], [0.116, 0.207, 0.125])
    const face = (a, y, d) => {
      const p = head(sign * a, Math.asin(y))
      p[2] += d
      return p
    }
    surface(
      g,
      18,
      2,
      (u, v) =>
        face(
          0.167 + 0.47 * u,
          -0.11 + 0.03 * u + 0.019 * sin(PI * u) + (v - 0.5) * 0.028 * sin(PI * u),
          0.009,
        ),
      ink,
      false,
    )
    surface(
      g,
      18,
      2,
      (u, v) =>
        face(
          0.137 + 0.59 * u,
          0.02 + 0.026 * u + 0.045 * sin(PI * u) + (v - 0.5) * 0.037 * sin(PI * u) ** 0.55,
          0.009,
        ),
      ink,
      false,
    )
    stroke(g, 0xae7254, 0.01, [
      [sign * 0.806, -0.27, 0.075],
      [sign * 0.822, -0.13, 0.079],
      [sign * 0.78, -0.115, 0.096],
    ])
  }
  surface(
    g,
    32,
    4,
    (u, v) => {
      const p = head(
        (u - 0.5) * 0.5,
        Math.asin(-0.51 + (v - 0.51) * 0.065 * sin(PI * u) + 0.008 * cos(tau * u)),
      )
      p[2] += 0.008 + 0.012 * sin(PI * v)
      return p
    },
    0x954339,
    false,
  )
}

function brushed(g, style, block) {
  const body = surface(
    g,
    420,
    55,
    (u, t) => lock(style, u * tau, t),
    block
      ? ink
      : (u, t) => {
          const { density, rgb: shade } = pigment(style, u * tau, t)
          return new T.Color(skin).lerp(rgb(shade), density)
        },
  )
  body.name = 'Scalp'
  if (block) return
  // Repeatable, tapered wisps crossing the root. Sample the actual skull
  // below the edge and the combed surface above it.
  const wisps = new T.Group()
  for (let i = 0; i < 296; i++) {
    const a = ((i + 0.43 * sin(i * 37)) * tau) / 296
    const offset = 0.009 + 0.017 * cos(i * 11)
    const width = 0.0034 + 0.002 * sin(i * 13)
    surface(
      wisps,
      1,
      10,
      (u, v) => {
        const b = a + 0.014 * sin(i * 33) * sin(PI * v) + (2 * u - 1) * width * sin(PI * v)
        const t = v * 0.079 - offset * 0.62
        if (t >= 0) return lock(style, b, t, 0.0034)
        const p = head(b, root(style, b) + t)
        p[0] += 0.0034 * sin(b)
        p[2] += 0.0034 * cos(b)
        return p
      },
      (_, v) => new T.Color(0xc08d6c).lerp(new T.Color(ink), smooth(v * 2.3)),
      false,
    )
  }
  const merged = mergeGeometries(wisps.children.map((o) => o.geometry))
  const tips = new T.Mesh(merged, wisps.children[0].material)
  tips.name = 'Root brushwork'
  g.add(tips)
}
function bundle(g, center, r, twist, block) {
  surface(
    g,
    154,
    36,
    (u, t) => {
      const a = u * tau + twist * (t - 0.5)
      const b = PI * (t - 0.5)
      const f = cos(b) * (1 + 0.045 * sin(3 * u * tau) * cos(b))
      return [
        center[0] + r[0] * f * sin(a),
        center[1] + r[1] * sin(b),
        center[2] + r[2] * f * cos(a),
      ]
    },
    block
      ? ink
      : (u, t) => {
          const c =
            42 +
            5 * sin(12 * tau * u) +
            8 * sin(61 * tau * u) +
            22 * sin(PI * t) ** 4 * cos(33 * tau * u) ** 6
          return rgb([c, 0.72 * c + 4, 0.6 * c + 7])
        },
  )
}
function high(g, block) {
  for (const s of [-1, 1, 0]) {
    bundle(
      g,
      [0.37 * s, 1.2 - 0.093 * Math.abs(s), -0.435],
      [0.305, 0.42, 0.43],
      1.36 + s * 0.55,
      block,
    )
  }
  // Trace the outside of all three folds at the binding height.
  stroke(
    g,
    0x993d2c,
    0.044,
    series(80, (t) => {
      const a = t * tau
      return [
        0.37 * Math.tanh(6 * sin(a)) + 0.307 * sin(a),
        1.03 + 0.014 * cos(a),
        -0.43 + 0.435 * cos(a),
      ]
    }),
  )
  stroke(g, gold, 0.026, [
    [-0.91, 1.02, -0.41],
    [0.88, 0.9, -0.41],
  ])
  for (let i = 0; i < 5; i++) {
    const a = (tau * i) / 5
    oval(g, 0xc45c42, [-0.586 + 0.096 * cos(a), 1 + 0.1 * sin(a), -0.13], [0.076, 0.095, 0.064])
  }
  oval(g, 0xecc982, [-0.58, 1, -0.066], [0.063, 0.063, 0.042])
}
function tied(g, block) {
  bundle(g, [0, 1.19, -0.29], [0.323, 0.29, 0.338], 2.2, block)
  const binding = (s) =>
    series(48, (t) => [
      0.282 * sin(t * tau),
      1.042 + s * 0.019 + 0.016 * sin(t * tau),
      -0.29 + 0.298 * cos(t * tau),
    ])
  const lower = binding(-1)
  stroke(g, 0x985130, 0.018, lower).name = 'Lower cord'
  stroke(g, 0x985130, 0.018, binding(1))
  const knot = lower[21]
  oval(g, 0x985130, knot, [0.047, 0.04, 0.045])
  stroke(g, 0x985130, 0.021, [
    [0.048, 0.92, -0.74],
    knot,
    [0.19, 0.96, -0.66],
  ]).name = 'Cord ends'
}
function wrapped(g) {
  const local = new T.Group()
  local.position.set(0, 0.4, -1.02)
  local.rotation.set(-0.46, -0.32, 0.04)
  g.add(local)
  function cloth(u, t) {
    const a = tau * u + 0.28 * sin(PI * t)
    const r = sin(PI * t) * (1 + 0.028 * sin(tau * u * 9 + 2 * t) + 0.012 * cos(15 * tau * u))
    return [0.58 * sin(a) * r, 0.55 * cos(a) * r, 0.478 * cos(PI * t)]
  }
  surface(local, 128, 44, cloth, (u, t) => {
    const c = 223 + 13 * sin(tau * u * 9 + 2 * t) - 36 * t ** 6
    return rgb([c + 8, c, c - 21])
  })
  const hem = (u, v) =>
    cloth(u, 0.55 + 0.17 * cos(tau * u - 0.6) - 0.29 * (1 - v)).map(
      (x) => x * (0.992 + 0.056 * sin(v * PI) ** 0.6),
    )
  surface(local, 128, 24, hem, 0xede0c3)
  stroke(
    local,
    0xb19b72,
    0.005,
    series(80, (t) => hem(t, 0.94)),
  )
  oval(local, 0xe1cca6, [0, 0, -0.485], [0.117, 0.086, 0.067])
  for (const s of [-1, 1]) {
    surface(
      local,
      12,
      16,
      (u, t) => [
        s * (0.04 + 0.218 * t) + 0.15 * (u - 0.5),
        -(0.345 + s * 0.066) * t + 0.08 * s * (u - 0.5),
        -0.497 + 0.083 * t * t + 0.013 * cos(u * tau),
      ],
      0xf0deb8,
      false,
    )
  }
  stroke(g, 0x885433, 0.021, [
    [-0.78, 0.27, -1],
    [0.814, 0.57, -1],
  ])
  oval(g, 0x885433, [0.82, 0.57, -1], [0.062, 0.035, 0.038])
}
export function study(style, block = false) {
  const g = new T.Group()
  bust(g)
  brushed(g, style, block)
  ;({ high, tied, wrapped })[style](g, block)
  return g
}
