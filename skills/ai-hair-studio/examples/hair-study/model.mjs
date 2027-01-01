import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { styles, smooth, head, root, lock, pigment, tau } from './scalp.mjs'
const { PI, cos, sin } = Math
const V = (...p) => new T.Vector3(...p)
const skin = 0xf7cea6,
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
      const sample = point(u, v)
      if (color === undefined) {
        pos.push(...sample.pos)
        colors.push(...sample.color.toArray())
      } else {
        pos.push(...sample)
        if (typeof color === 'function') colors.push(...color(u, v).toArray())
      }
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
// Use the same coordinates for the painted features and the sculpted skin.
// A small radial offset keeps the brushwork on the face even in profile.
const arc = (u) => sin(PI * u)
function portrait(g, sign, point, features, block) {
  const place = (a, y, lift) => {
    const p = point(sign * a, Math.asin(y))
    p[0] += sign * sin(a) * lift
    p[2] += cos(a) * lift
    return p
  }
  const brush = (color, path, width, lift = 0.004) =>
    surface(
      g,
      48,
      2,
      (u, v) => {
        const [a, y] = path(u)
        return place(a, y + (v - 0.5) * width(u), lift)
      },
      color,
      false,
    )
  features(g, sign, place, brush, block)
}

function fineFeatures(g, sign, place, brush) {
  brush(
    0x45292a,
    (u) => [0.147 + 0.667 * u, 0.076 + 0.051 * arc(u) + 0.018 * u],
    (u) => 0.033 * arc(u) ** 0.58 * (1.42 - u),
  )
  const corner = (u) => -0.095 + 0.031 * u
  const upper = (u) => corner(u) + 0.039 * arc(u) * (1.18 - 0.42 * u)
  const lower = (u) => corner(u) - 0.029 * arc(u)
  const angle = (u) => 0.164 + 0.516 * u
  eye(g, sign, place, angle, upper, lower, 0.411, 0.645, 0.073)
  brush(
    0x422025,
    (u) => [angle(u), upper(u)],
    (u) => 0.019 * arc(u) ** 0.52 * (0.74 + 0.57 * u),
    0.006,
  )
  brush(
    0x422025,
    (u) => [angle(0.76 + 0.36 * u), upper(0.76 + 0.36 * u) + 0.036 * u ** 3],
    (u) => 0.017 * (1 - u ** 2),
    0.006,
  )
  brush(
    0x965342,
    (u) => [angle(u), lower(u)],
    (u) => 0.008 * arc(u) ** 0.55,
  )
  brush(
    0xbb7459,
    (u) => [angle(0.08 + 0.91 * u), upper(0.08 + 0.91 * u) + 0.032 * arc(u) ** 0.55 + 0.008],
    (u) => 0.008 * arc(u) ** 0.48,
  )
  brush(
    0x8e4834,
    (u) => [0.054 + 0.116 * u, -0.383 - 0.009 * arc(u) + 0.005 * u],
    (u) => 0.012 * arc(u) ** 0.7,
  )
  brush(
    0xb56045,
    (u) => [0.171 + 0.037 * sin(PI * u * 0.84), -0.382 + 0.057 * u],
    (u) => 0.008 * arc(u) ** 0.53,
  )
}

function eye(g, sign, place, angle, upper, lower, center, scale, irisY) {
  const eyeY = (u, v) => lower(u) + (upper(u) - lower(u)) * v
  // Paint the iris inside the lid opening so the upper lid occludes it.
  surface(
    g,
    104,
    32,
    (u, v) => place(angle(u), eyeY(u, v), 0.003 + 0.009 * arc(u) * arc(v)),
    (u, v) => {
      const x = (angle(u) - center) * sign * scale - 0.009
      const y = eyeY(u, v) + irisY
      const r = Math.hypot(x, y)
      if (Math.hypot(x + 0.014, y - 0.009) < 0.008) return new T.Color(0xffebc4)
      if (r < 0.052)
        return new T.Color(0x28191a).lerp(
          new T.Color(0x965535),
          smooth((r - 0.021) / 0.015) * smooth((0.052 - r) / 0.009) * (1 - v),
        )
      return new T.Color(0xb57762).lerp(new T.Color(0xffe8cc), arc(u) ** 0.32 * (1 - 0.42 * v ** 3))
    },
    false,
  ).name = 'Eye'
}

function browHeight(sign, u) {
  return 0.069 + 0.036 * arc(u) + 0.015 * sign * (1 - u) - 0.022 * u ** 3
}

function browWash(a, y, sign) {
  const u = (a - 0.132) / 0.642
  if (u <= 0 || u >= 1) return 0
  const body = smooth(u / 0.21) * smooth((1 - u) / 0.35)
  const d = (y - browHeight(sign, u)) / (0.012 + 0.013 * body)
  return 0.76 * body * Math.exp(-d * d)
}

function addTufts(g, group, name) {
  const mesh = new T.Mesh(
    mergeGeometries(group.children.map((o) => o.geometry)),
    group.children[0].material,
  )
  mesh.name = name
  g.add(mesh)
}

// The two margins of the arch feed a shared centre. The wisp direction
// follows the original expression, even when only one brow is raised.
function eyebrow(g, sign, place) {
  const hairs = new T.Group()
  for (let i = 0; i < 60; i++) {
    const phase = 11.37 * i + 1.7 * sin(i * 17 + sign) + sign * 3.1
    const u = (i + 0.5 + 0.36 * sin(phase)) / 60
    const turn = smooth(u / 0.23)
    const tail = smooth((u - 0.54) / 0.46)
    const span = 0.014 + 0.014 * arc(u) ** 0.63 - 0.009 * tail
    for (let j = 0; j < 4; j++) {
      const seed = phase + 7.41 * j
      const start = 0.88 * u + 0.007 * sin(seed)
      const reach = (0.046 + 0.102 * turn + 0.022 * cos(2 * seed)) * (1 - 0.38 * tail)
      const row = (j / 3 - 0.5) * 1.75 + 0.21 * sin(seed * 3)
      const root = (-0.65 + row * 0.49) * (1 - turn) + row * turn
      const tip = 1 - turn + 0.38 * row * turn + 0.21 * cos(seed)
      const width = (0.0035 + 0.001 * sin(seed * 5)) * (0.67 + 0.33 * turn)
      const c = 47 + 14 * cos(seed) + 37 * (1 - turn) + 10 * tail
      const pigment = rgb([c, c * 0.71, c * 0.53])
      surface(
        hairs,
        1,
        10,
        (v, t) => {
          const across = (v - 0.5) * width * arc(t) ** 0.64
          const f = start + reach * t
          const rise = root * (1 - t) + tip * t + 0.13 * arc(t)
          return place(
            0.132 + 0.642 * f - across * (1 - turn),
            browHeight(sign, f) + rise * span + across * (0.5 + 0.5 * turn),
            0.0007 + (0.0018 + 0.0006 * sin(seed * 4)) * smooth(t),
          )
        },
        (_, t) =>
          new T.Color(0xa16740).lerp(
            pigment,
            smooth(0.08 + t * 2.8) * (1 - 0.42 * smooth((t - 0.68) / 0.32)),
          ),
        false,
      )
    }
  }
  addTufts(g, hairs, 'Eyebrow')
}

// Let the upper cheek compress the eye and carry the smile into the lids.
function sellerFeatures(g, sign, place, brush, block) {
  const a = (u) => 0.179 + 0.492 * u
  const base = (u) => -0.086 + 0.01 * u + 0.002 * sign
  const upper = (u) => base(u) + 0.036 * arc(u) ** 0.89 * (1.13 - 0.36 * u)
  const lower = (u) => base(u) - 0.025 * arc(u) + 0.009 * arc(u) ** 2
  eye(g, sign, place, a, upper, lower, 0.403, 0.724, 0.073 - 0.002 * sign)
  brush(
    0x39241f,
    (u) => [a(u), upper(u)],
    (u) => 0.016 * arc(u) ** 0.45,
    0.006,
  )
  brush(
    0x784333,
    (u) => [a(u), lower(u)],
    (u) => 0.009 * arc(u) ** 0.5,
  )
  brush(
    0x9e6144,
    (u) => [a(0.13 + 0.85 * u), upper(0.13 + 0.85 * u) + 0.029 * arc(u) ** 0.5],
    (u) => 0.008 * arc(u),
  )
  brush(
    0xb0704c,
    (u) => [0.326 + 0.359 * u, -0.126 - 0.008 * arc(u) + 0.029 * u],
    (u) => 0.009 * arc(u),
  )
  brush(
    0x9f6043,
    (u) => [0.659 + 0.099 * u, base(1) + 0.014 * u],
    (u) => 0.008 * arc(u) ** 0.5,
  )
  brush(
    0x673426,
    (u) => [0.05 + 0.156 * u, -0.384 - 0.005 * arc(u) + 0.005 * u],
    (u) => 0.012 * arc(u) ** 0.63,
    0.006,
  )
  brush(
    0x945339,
    (u) => [0.201 + 0.06 * sin(PI * u * 0.77), -0.38 + 0.063 * u],
    (u) => 0.01 * arc(u) ** 0.58,
  )
  brush(
    0xb3734e,
    (u) => [0.272 + 0.184 * u + 0.023 * arc(u), -0.37 - 0.146 * u],
    (u) => 0.009 * arc(u) ** 0.62,
  )
  if (block) return
  eyebrow(g, sign, place)
  // Each tapered whisker starts on the upper lip and sweeps away from
  // the philtrum. Fixed seeds keep the same tufts in every camera view.
  const hairs = new T.Group()
  let seed = sign > 0 ? 743 : 419
  function noise() {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0
    return seed / 4294967296
  }
  for (let i = 0; i < 164; i++) {
    const t = (i + noise()) / 164
    const root = 0.025 + 0.253 * t
    const height = -0.411 - 0.034 * t + (noise() - 0.5) * 0.028 + 0.003 * sign * t
    const sweep = (0.044 + 0.058 * t ** 0.66) * (0.68 + noise() * 0.42)
    const fall = (0.064 - 0.029 * t) * (0.64 + noise() * 0.41)
    const width = 0.0019 + 0.0021 * noise()
    const lift = 0.0016 + noise() * 0.0023
    const c = 51 + noise() * 48 + 28 * smooth((t - 0.8) / 0.2)
    const strand = rgb([c, c * 0.7, c * 0.53])
    surface(
      hairs,
      1,
      10,
      (u, v) => {
        const edge = (u - 0.5) * width * sin(PI * v) ** 0.67
        const a = root + sweep * (v - 0.14 * arc(v)) + edge
        const y = height - fall * (v + 0.105 * arc(v)) + edge
        return place(a, y, 0.0012 + lift * (arc(v) * 0.62 + v))
      },
      (_, v) =>
        new T.Color(0xba8257).lerp(
          strand,
          smooth(v / 0.48) * (1 - 0.52 * smooth((v - 0.65) / 0.35)),
        ),
      false,
    )
  }
  addTufts(g, hairs, 'Moustache')
}

function smile(g, point) {
  const seam = (x) => -0.543 + 0.051 * x * x + 0.009 * x + 0.003 * cos(tau * x)
  for (const side of [-1, 1]) {
    surface(
      g,
      80,
      8,
      (u, v) => {
        const x = 2 * u - 1
        const p = point(
          0.386 * x,
          Math.asin(seam(x) + side * (side > 0 ? 0.025 : 0.036) * v * (1 - x * x)),
        )
        p[2] += 0.004
        return p
      },
      (u, v) => new T.Color(0x7d392a).lerp(new T.Color(side > 0 ? 0xb46048 : 0xd88861), v ** 0.59),
      false,
    )
  }
  surface(
    g,
    80,
    2,
    (u, v) => {
      const x = 2 * u - 1
      const p = point(0.395 * x, Math.asin(seam(x) + (v - 0.5) * 0.014 * sin(PI * u) ** 0.45))
      p[2] += 0.007
      return p
    },
    0x552b21,
    false,
  ).name = 'Smile'
}

function lips(g, point) {
  const seam = (x) => -0.544 + 0.013 * x ** 2 + 0.004 * cos(tau * x)
  for (const s of [-1, 1]) {
    surface(
      g,
      64,
      8,
      (u, v) => {
        const x = u * 2 - 1
        const height = s > 0 ? 0.041 - 0.014 * cos(tau * x) : 0.041 * (1 - x * x)
        const p = point(0.255 * x, Math.asin(seam(x) + s * height * (1 - x * x) * v))
        p[2] += 0.003
        return p
      },
      (u, v) =>
        new T.Color(0x872b2a).lerp(
          new T.Color(s > 0 ? 0xc04a41 : 0xe77d63),
          (s > 0 ? v : sin(PI * v * 0.77)) * sin(PI * u),
        ),
      false,
    )
  }
  surface(
    g,
    56,
    2,
    (u, v) => {
      const x = u * 2 - 1
      const p = point(0.284 * x, Math.asin(seam(x) + (v - 0.5) * 0.011 * (1 - x * x)))
      p[2] += 0.006
      return p
    },
    0x752726,
    false,
  )
}

// Tilt the pinna away from the skull. The helix, concha and inner ridge
// share a curved shell that rolls into the lobe and closes behind the ear.
function ear(g, sign, profile) {
  function shell(u, v) {
    const a = u * tau
    const t = PI * (v - 0.5)
    const h = sin(t)
    const w = sin(a) * cos(t)
    const outward = cos(a) * cos(t)
    const bell = (x, y, dx, dy) => Math.exp(-(((w - x) / dx) ** 2 + ((h - y) / dy) ** 2))
    const bowl = bell(0.17, -0.1, 0.355, 0.33)
    const tragus = bell(0.54, -0.22, 0.21, 0.167)
    // The inner ridge forks below the upper rim, leaving a narrow shaded groove.
    const rim = Math.hypot(w + 0.03, (h - 0.08) * 1.05)
    const groove = Math.exp(-(((rim - 0.641) / 0.073) ** 2)) * smooth((h + 0.57) / 0.6)
    const ridge = Math.exp(-(((rim - 0.817) / 0.125) ** 2))
    const fold =
      bell(-0.272 + h * h * 0.58, -0.017, 0.142, 0.458) +
      0.82 * bell(-0.28 - 0.7 * (h - 0.17), 0.31, 0.127, 0.184) +
      0.8 * bell(0.117, 0.329 - 0.28 * w, 0.319, 0.102)
    const relief = smooth(outward / 0.42) * smooth((h + 0.85) / 0.55)
    const depth =
      0.071 * outward +
      relief * (0.031 * ridge - 0.036 * bowl + 0.018 * fold + 0.034 * tragus - 0.008 * groove)
    const breadth = w * (0.119 + 0.017 * h - 0.01 * bell(0.8, -0.5, 0.3, 0.17)) - 0.033 * h
    const pos = [
      sign * (profile.earRoot + depth * 0.84 - breadth * 0.54),
      -0.198 + profile.earHeight * h,
      0.011 + depth * 0.54 + breadth * 0.84,
    ]
    const shade =
      relief *
      (0.3 +
        0.5 * bowl +
        0.36 * groove -
        0.27 * ridge -
        0.25 * fold -
        0.32 * tragus +
        0.186 * bell(0.295, -0.12, 0.135, 0.2))
    return { pos, shade }
  }
  const mesh = surface(
    g,
    128,
    84,
    (u, v) => shell(-sign * u, v).pos,
    (u, v) => new T.Color(profile.earColor).lerp(new T.Color(0x924830), shell(-sign * u, v).shade),
  )
  mesh.name = 'Pinna'
}

// Open the cranial surface around a pole tilted towards the nape. Each
// meridian continues into the neck with the same tangent at the jaw.
function sellerBust(g, profile) {
  const skin = new T.Color(profile.skin)
  const shade = new T.Color(0x82422c)
  const pole = 0.53
  function sample(a, r) {
    const x = sin(a) * sin(r)
    const y = -cos(pole) * cos(r) - sin(pole) * sin(r) * cos(a)
    const z = -sin(pole) * cos(r) + cos(pole) * sin(r) * cos(a)
    return { pos: styles.tied.shape(x, y, z), az: Math.atan2(Math.abs(x), z), y }
  }
  function paint({ az: a, y, pos }) {
    const wash = (cx, cy, w, h) => Math.exp(-(((a - cx) / w) ** 2 + ((y - cy) / h) ** 2))
    const sun = 0.33 * wash(0.68, -0.229, 0.286, 0.121) + 0.18 * wash(0, -0.343, 0.187, 0.084)
    const crease = 0.38 * wash(0.416, -0.014, 0.27, 0.079) + 0.39 * wash(0.14, -0.389, 0.145, 0.031)
    const beard = smooth((-y - 0.48) / 0.34) * smooth((1.48 - a) / 0.68)
    const shadow = smooth((-pos[1] - 0.53) / 0.43) * smooth((0.71 - pos[2]) / 0.37)
    return skin
      .clone()
      .lerp(new T.Color(0xc35d3d), sun)
      .lerp(shade, crease)
      .lerp(new T.Color(ink), browWash(a, y, Math.sign(pos[0])))
      .lerp(new T.Color(0x866849), 0.16 * beard + 0.45 * wash(0.205, -0.444, 0.168, 0.032))
      .lerp(shade, 0.41 * shadow)
  }
  const cols = 304
  const rings = Array.from({ length: cols }, (_, i) => {
    const a = (tau * i) / cols,
      s = sin(a),
      c = cos(a)
    const r = 0.502 + 0.15 * s * s - 0.022 * c
    const edge = sample(a, r)
    const tip = V(...edge.pos)
    const tangent = V(...sample(a, r + 0.002).pos)
      .sub(tip)
      .multiplyScalar((0.295 + 0.015 * c) / 0.002)
    const curve = new T.CubicBezierCurve3(
      V(0.52 * s, -1.665, 0.5 * c - 0.14),
      V(0.331 * s, -1.242, 0.337 * c - 0.123),
      tip.clone().sub(tangent),
      tip,
    )
    const rimColor = paint(edge)
    return (t) => {
      if (t >= 1) {
        const p = sample(a, r + ((PI - r) * (t - 1)) / 4)
        return { pos: p.pos, color: paint(p) }
      }
      const p = curve.getPoint(t)
      // A shallow sternomastoid ridge runs from behind the ear to the collar.
      const muscle = Math.exp(-(((c - 0.62 + 1.02 * t) / 0.27) ** 2)) * sin(PI * t) ** 2
      p.x += 0.043 * s * muscle
      p.z += 0.021 * c * muscle + 0.027 * smooth((c - 0.85) / 0.15) * sin(PI * t) ** 2
      const color = skin
        .clone()
        .lerp(shade, 0.09 + 0.4 * t - 0.105 * muscle)
        .lerp(rimColor, smooth((t - 0.64) / 0.36))
      return { pos: p.toArray(), color }
    }
  })
  // The first 52 rows form the neck. The remaining rows share the rim.
  surface(g, cols, 260, (u, v) => rings[Math.round(u * cols)](5 * v)).name = 'Face'
}

const portraits = {
  high: {
    skin,
    earRoot: 0.658,
    earHeight: 0.187,
    earColor: 0xf5c09b,
    neck: 0.336,
    features: fineFeatures,
    lips,
  },
  tied: {
    skin: 0xdda373,
    earRoot: 0.724,
    earHeight: 0.21,
    earColor: 0xd5966b,
    features: sellerFeatures,
    lips: smile,
  },
  wrapped: {
    skin,
    earRoot: 0.658,
    earHeight: 0.187,
    earColor: 0xf5c09b,
    neck: 0.336,
    features: fineFeatures,
    lips,
  },
}
function bust(g, style, block) {
  const profile = portraits[style]
  const point = (a, lat) => head(a, lat, style)
  if (style === 'tied') sellerBust(g, profile)
  else {
    const skin = profile.skin
    surface(
      g,
      288,
      216,
      (u, v) => point(tau * u, PI * (v - 0.5)),
      (u, v) => {
        const a = Math.acos(cos(tau * u))
        const y = sin(PI * (v - 0.5))
        const wash = (cx, cy, w, h) => Math.exp(-(((a - cx) / w) ** 2 + ((y - cy) / h) ** 2))
        const blush = 0.48 * wash(0.63, -0.238, 0.326, 0.149) + 0.225 * wash(0, -0.33, 0.17, 0.082)
        const shadow =
          0.32 * wash(0.413, -0.022, 0.25, 0.057) + 0.31 * wash(0.12, -0.382, 0.093, 0.031)
        return new T.Color(skin)
          .lerp(new T.Color(0xe17766), blush)
          .lerp(new T.Color(0xae5d48), shadow)
      },
    ).name = 'Face'
    surface(
      g,
      72,
      40,
      (u, v) => {
        const r = profile.neck + 0.112 * (1 - v) ** 5 + 0.077 * v ** 4
        return [
          r * sin(u * tau),
          -1.61 + v * 1.18,
          r * 1.06 * cos(u * tau) - 0.066 + 0.019 * v - 0.042 * sin(PI * v),
        ]
      },
      (_, v) => new T.Color(skin).lerp(new T.Color(0xb47454), 0.62 * smooth((v - 0.26) / 0.51)),
    )
  }
  if (style === 'tied') oval(g, 0x415b46, [0, -1.82, -0.116], [1.35, 0.56, 0.82])
  else oval(g, 0x35625e, [0, -1.885, -0.078], [1.25, 0.55, 0.72])
  for (const sign of [-1, 1]) {
    ear(g, sign, profile)
    portrait(g, sign, point, profile.features, block)
  }
  profile.lips(g, point)
}

function brushed(g, style, block) {
  const skin = portraits[style].skin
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
        const p = head(b, root(style, b) + t, style)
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
  stroke(g, 0x985130, 0.021, [[0.048, 0.92, -0.74], knot, [0.19, 0.96, -0.66]]).name = 'Cord ends'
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
  bust(g, style, block)
  brushed(g, style, block)
  ;({ high, tied, wrapped })[style](g, block)
  return g
}
