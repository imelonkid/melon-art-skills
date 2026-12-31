// Head-local space: +Z faces the viewer, +Y is up. Angles are radians.
// Each profile describes a destination and a hairline, independent of pigment.
const { PI, sin, cos, exp, abs } = Math
export const tau = PI * 2
export const styles = {
  high: { brow: 0.48, temple: 0.22, width: 0.09, turn: 0.31, sweep: 0.09, loft: 0.136 },
  tied: { brow: 0.54, temple: 0.29, width: 0.145, turn: 0.18, sweep: -0.11, loft: 0.077 },
  wrapped: { brow: 0.42, temple: 0.205, width: 0.112, turn: 1.12, sweep: -0.34, loft: 0.103 },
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

// Shape the same skull for the face, exposed scalp and the start of each lock.
export function skull(x, y, z) {
  const jaw = smooth((-y - 0.22) / 0.79)
  const X = 0.775 * x * (1 - 0.28 * jaw)
  const Y = y
  let Z = 0.93 * z - 0.09 + 0.44 * jaw
  if (z > 0) {
    const bell = (cx, cy, w, h) => exp(-(((abs(X) - cx) / w) ** 2 + ((Y - cy) / h) ** 2))
    Z +=
      0.18 * bell(0, -0.31, 0.102, 0.1) +
      0.109 * bell(0, -0.18, 0.082, 0.25) +
      0.067 * bell(0, -0.52, 0.27, 0.17) -
      0.047 * bell(0.3, -0.11, 0.17, 0.1) +
      0.028 * bell(0.38, -0.27, 0.23, 0.135)
  }
  return [X, Y, Z]
}

export function head(a, latitude) {
  return skull(sin(a) * cos(latitude), sin(latitude), cos(a) * cos(latitude))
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
  const [px, py, pz] = skull(x, Y, Z)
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
