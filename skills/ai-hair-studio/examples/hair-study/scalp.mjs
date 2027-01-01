// Head-local space: +Z faces the viewer, +Y is up. Angles are radians.
// Each profile describes a destination and a hairline, independent of pigment.
const { PI, sin, cos, exp, abs } = Math
export const tau = PI * 2
export const styles = {
  high: {
    shape: skull,
    brow: 0.48,
    temple: 0.22,
    width: 0.09,
    turn: 0.31,
    sweep: 0.09,
    loft: 0.136,
  },
  tied: {
    shape: sellerSkull,
    brow: 0.54,
    temple: 0.29,
    width: 0.145,
    turn: 0.18,
    sweep: -0.11,
    loft: 0.077,
  },
  wrapped: {
    shape: skull,
    brow: 0.42,
    temple: 0.205,
    width: 0.112,
    turn: 1.12,
    sweep: -0.34,
    loft: 0.103,
  },
}
export const smooth = (x) => {
  x = Math.min(1, Math.max(x, 0))
  return x * x * (3 - 2 * x)
}
export function root(style, a) {
  const s = styles[style]
  const side = Math.acos(cos(a))
  const temple = exp(-(((side - 1.26) / s.width) ** 2))
  const forehead = Math.max(0, cos(a))
  const part =
    style === 'tied'
      ? -0.059 * cos(4 * a)
      : style === 'wrapped'
        ? -0.065 * sin(3 * a)
        : -0.019 * cos(5 * a)
  return (
    0.098 +
    (s.brow - 0.098) * forehead +
    part * forehead -
    0.58 * Math.max(0, -cos(a)) -
    s.temple * temple +
    0.014 * sin(8 * a + 0.4) +
    0.008 * cos(13 * a) +
    0.005 * sin(21 * a)
  )
}

// The skin and hair share one skull. Keep the brow, eyes, nose and lips
// fixed while rounding the forehead and drawing the jaw in below the cheeks.
export function skull(x, y, z) {
  const lower = Math.max(0, -y)
  const vault = smooth((y - 0.16) / 0.43) * smooth((1 - y) / 0.55)
  const temple = smooth((abs(x) - 0.73) / 0.25) * smooth((y + 0.16) / 0.52)
  const jaw = smooth((lower - 0.32) / 0.51)
  // Keep width at the mandibular angles and carry it forward to a broad chin.
  const angle = smooth((lower - 0.32) / 0.44) * smooth((0.8 - z) / 0.55)
  const chin = smooth((lower - 0.61) / 0.39)
  const X =
    0.695 * x * (1 - 0.085 * jaw + 0.045 * temple + 0.042 * vault + 0.049 * angle + 0.05 * chin)
  let Z = 0.866 * z - 0.116 + 0.409 * lower ** 2.65 + 0.051 * vault * Math.max(0, z)
  // Lift the underside of the cranium behind the ear, leaving a distinct
  // angle between the jaw and the nape instead of a single arc.
  const nape = smooth((0.19 - Z) / 0.91)
  const underside = smooth((lower - 0.25) / 0.72)
  const Y =
    y +
    0.032 * lower ** 2 +
    0.022 * vault +
    underside * (0.05 * smooth((0.625 - Z) / 0.54) + 0.17 * nape) +
    0.069 * chin * lower ** 3
  Z += 0.245 * nape * smooth((0.25 - y) / 0.93) + 0.144 * chin * smooth((0.72 - Z) / 0.59)
  if (z > 0) {
    const bell = (cx, cy, w, h) => exp(-(((abs(X) - cx) / w) ** 2 + ((y - cy) / h) ** 2))
    // Brow, orbit, lids and cheek.
    const relief =
      0.022 * bell(0.242, 0.094, 0.205, 0.09) -
      0.065 * bell(0.265, -0.058, 0.178, 0.097) +
      0.02 * bell(0.26, -0.073, 0.164, 0.056) +
      0.045 * bell(0.37, -0.213, 0.19, 0.151) +
      // Bridge, tip, wings and hollow below the septum.
      0.087 * bell(0, -0.204, 0.079, 0.203) +
      0.106 * bell(0, -0.328, 0.089, 0.074) +
      0.045 * bell(0.091, -0.356, 0.042, 0.047) -
      0.009 * bell(0, -0.419, 0.041, 0.057) +
      // Upper and lower lip planes, labiomental fold and chin.
      0.042 * bell(0, -0.535, 0.205, 0.125) +
      0.023 * bell(0, -0.513, 0.11, 0.035) +
      0.027 * bell(0, -0.574, 0.109, 0.034) -
      0.012 * bell(0, -0.647, 0.145, 0.051) +
      0.021 * bell(0, -0.799, 0.172, 0.104) +
      chin * 0.016 * bell(0, -0.76, 0.208, 0.092)
    Z += relief * smooth(z / 0.3)
  }
  return [X, Y, Z]
}

// The fruit seller has his own cranial envelope. Work in the same unit sphere
// as the hair so the root and short wisps follow the wider temples.
function sellerSkull(x, y, z) {
  const lower = Math.max(0, -y)
  const jaw = smooth((lower - 0.31) / 0.48)
  const chin = smooth((lower - 0.62) / 0.38)
  const side = smooth((0.86 - z) / 0.64)
  const vault = smooth((y - 0.13) / 0.42) * smooth((1 - y) / 0.53)
  // A broad masseter under the cheekbone turns into a short, rounded chin.
  const X = 0.754 * x * (1 + 0.041 * vault + 0.013 * jaw * side + 0.029 * chin)
  let Z = 0.918 * z - 0.129 + 0.451 * lower ** 2.72 + 0.043 * vault * Math.max(0, z)
  const nape = smooth((0.17 - Z) / 0.9)
  const Y =
    y -
    0.056 * lower * smooth(lower / 0.17) +
    0.02 * vault +
    0.05 * chin * lower ** 3 +
    smooth((lower - 0.27) / 0.7) * (0.066 * smooth((0.6 - Z) / 0.69) + 0.167 * nape)
  Z += 0.266 * nape * smooth((0.24 - y) / 0.94) + 0.16 * chin * smooth((0.74 - Z) / 0.65)
  if (z > 0) {
    const d = abs(X)
    const bell = (cx, cy, w, h) => exp(-(((d - cx) / w) ** 2 + ((y - cy) / h) ** 2))
    // Brow ridge, recessed orbit and the raised cheek under the lower lid.
    const orbit =
      0.062 * bell(0.278, 0.073, 0.229, 0.093) +
      0.033 * bell(0, 0.047, 0.106, 0.136) -
      0.078 * bell(0.294, -0.049, 0.186, 0.092) +
      0.039 * bell(0.295, -0.074, 0.156, 0.051) +
      0.072 * bell(0.412, -0.199, 0.213, 0.141) -
      0.018 * bell(0.476, -0.399, 0.137, 0.124)
    const nose =
      0.122 * bell(0, -0.182, 0.104, 0.23) +
      0.121 * bell(0, -0.32, 0.12, 0.085) +
      0.065 * bell(0.124, -0.353, 0.056, 0.062) -
      0.015 * bell(0, -0.433, 0.044, 0.055)
    // Sweep the mouth planes upward at the corners and turn under the lip.
    const v = y - 0.05 * smooth(d / 0.28)
    const mouth =
      0.046 * bell(0, -0.521, 0.269, 0.132) +
      0.042 *
        exp(-((d / 0.189) ** 2)) *
        (exp(-(((v + 0.504) / 0.041) ** 2)) + 0.86 * exp(-(((v + 0.575) / 0.041) ** 2))) -
      0.018 * bell(0.269, -0.481, 0.041, 0.055) -
      0.015 * bell(0, -0.638, 0.173, 0.049) +
      0.04 * bell(0, -0.766, 0.235, 0.125)
    Z += (orbit + nose + mouth) * smooth(z / 0.3)
  }
  return [X, Y, Z]
}

export function head(a, latitude, style = 'high') {
  return styles[style].shape(sin(a) * cos(latitude), sin(latitude), cos(a) * cos(latitude))
}

// Move the pole toward the tie as we climb. A fixed pole makes a false
// whorl on the crown when the actual knot sits behind the head.
export function lock(style, a, t, lift = 0) {
  const s = styles[style]
  const lat = root(style, a) * (1 - t) + (PI / 2) * t
  const swing = s.turn * t
  const b = a + s.sweep * sin(PI * t) * (0.52 + 0.48 * cos(a))
  const x = sin(b) * cos(lat),
    y = sin(lat),
    z = cos(b) * cos(lat)
  const Y = y * cos(swing) + z * sin(swing),
    Z = z * cos(swing) - y * sin(swing)
  const [px, py, pz] = s.shape(x, Y, Z)
  const r = lift + s.loft * smooth(t / 0.16) * (0.76 + sin(PI * t) * (0.28 + 0.045 * cos(6 * a)))
  return [px + r * x, py + r * Y, pz + r * Z]
}

// Stable strand grain, intermittent highlights and a transition measured
// across the hairline rather than in screen pixels.
export function pigment(style, a, t) {
  const arc = t * (PI / 2 - root(style, a) + styles[style].turn * cos(a))
  const density = smooth(arc / (0.092 + 0.017 * cos(13 * a) + 0.008 * sin(21 * a)))
  const noise = sin(131 * a + 3 * sin(29 * a)) + cos(83 * a + sin(41 * a) + 2 * t)
  const grain = (0.5 + 0.25 * noise) ** 1.6
  const band = exp(-(((t - 0.36 - 0.048 * cos(5 * a) - 0.039 * sin(19 * a)) / 0.124) ** 2))
  const shade =
    37 +
    4.6 * sin(14 * a + 0.8 * sin(t * 6)) +
    3 * cos(37 * a) +
    grain * (22 + 10 * sin(10 * t + 9 * a)) +
    band * (5 + 38 * grain ** 2)
  return { density, rgb: [shade, shade * 0.73 + 4, shade * 0.59 + 7] }
}
