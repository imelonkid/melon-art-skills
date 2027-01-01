// Section interpolation and feature placement do not select a face by age or sex.
const { sin, cos, abs, exp } = Math
export const bell = (x) => exp(-x * x)
export function smooth(t) {
  t = Math.min(1, Math.max(0, t))
  return t * t * (3 - 2 * t)
}
// Cubic tangents around each section soften transitions between jaw, cheek and temple.
export function section(p, h) {
  const rows = p.sections
  let i = 0
  while (i < rows.length - 2 && h > rows[i + 1][0]) i++
  const a = rows[Math.max(i - 1, 0)],
    b = rows[i],
    c = rows[i + 1],
    d = rows[Math.min(rows.length - 1, i + 2)]
  // Parametrise height by distance from the pole. Each skull keeps its
  // own crown arc, with a horizontal tangent as the final ring closes.
  const top = rows.at(-1)[0]
  const height = (y) => -Math.sqrt(top - y)
  const start = height(b[0]),
    end = height(c[0])
  const t = (height(h) - start) / (end - start)
  const left = (end - start) / (end - height(a[0]))
  const right = (end - start) / (height(d[0]) - start)
  function value(k) {
    const slopeIn = (c[k] - a[k]) * left
    const slopeOut = (d[k] - b[k]) * right
    return b[k] + (c[k] - b[k]) * smooth(t) + t * (1 - t) * ((1 - t) * slopeIn - t * slopeOut)
  }
  return [value(1), value(2), value(3)]
}
export function relief(p, x, y, smile) {
  const spot = (u, v, w, h) => bell((abs(x) - u) / w) * bell((y - v) / h)
  const { eye, spread, nose, lips, wing } = p
  const orbit =
    -p.orbitDepth * spot(spread, eye + 1, 22, 13) +
    p.brow * spot(spread, eye + 15, 27, 11) +
    2.8 * spot(spread, eye, 13, 6) +
    smile * 1.65 * spot(spread + 4, eye - 7, 15, 6)
  const cheek =
    (p.cheek + smile * 2.3) *
      spot(41, eye - (p.cheekRadius + 1) * 0.92 + 5 * smile, 25, p.cheekRadius) -
    p.hollow * spot(52, lips + 11, 14, 17)
  const nosePlane =
    p.bridge * spot(0, nose + 0.4 * (eye - nose), 10.6, (eye - nose) * 0.66) +
    p.tip * spot(0, nose, 11.8, 9.7) +
    6.7 * spot(wing, nose - 3, 5.9, 5.6) -
    2.35 * spot(0, nose - 10, 7, 4.7)
  const mouth =
    3.5 * spot(0, lips, 24, 13) +
    2.4 * spot(0, lips + 3, 18, 3.9) +
    2.9 * spot(0, lips - 4.4, 16, 4.5) -
    1.15 * spot(0, lips - 12, 14, 6.2) -
    (1.4 + smile * 2.4) * spot(p.mouth, lips + smile * 4, 6, 6) +
    p.chin * spot(0, 17, 23, 15)
  const planes = p.folds
    ? -2.4 * spot(29, eye - 10, 16, 4.7) +
      2.3 * spot(43, 34, 14, 13) -
      2.2 * spot(18 + 0.36 * (nose - y), 56, 4.7, 14) -
      1.8 * spot(56, eye + 21, 14, 23)
    : 0
  return orbit + cheek + nosePlane + mouth + p.folds * planes
}
// The anterior and posterior contours must both survive the sweep.
// Keep the plane below the ear continuous when the chin turns into the throat.
function jawCorner(p, h) {
  return p.corner * bell((h - 18) / 38)
}

export function skin(p, h, a, smile = 0) {
  const [w, f, b] = section(p, h)
  const c = cos(a),
    s = sin(a)
  const x = w * s * (1 + jawCorner(p, h) * c * c)
  const turn = bell((h - 4) / 53)
  const rise = p.jawRise * s * s * smooth((c + 0.74) / 0.89) * turn
  const middle = (f + b) / 2
  const axis = p.earDepth - 9
  const pivot = axis + (middle - axis) * smooth((Math.abs(h) - 14) / 76)
  // Match the front and back tangents at the ear. The forward correction
  // vanishes on the posterior half, so the chin cannot crease the nape.
  const depth = pivot + c * (pivot - b) + Math.max(0, c) ** 2 * (f + b - 2 * pivot)
  const tendon =
    2.4 * bell((abs(s) - (0.48 - 0.003 * h)) / 0.18) * bell((h + 40) / 39) * Math.max(0, c)
  return [x, h + rise, depth + (c > 0 ? c * c * relief(p, x, h, smile) : 0) + tendon]
}
export function front(p, x, h, smile = 0, offset = 0) {
  const width = section(p, h)[0],
    corner = jawCorner(p, h)
  // Invert x = w sin(a) (1 + corner cos²(a)) to anchor marks to the skin.
  const target = x / width
  let s = target
  for (let i = 0; i < 3; i++)
    s -= (s * (1 + corner * (1 - s * s)) - target) / (1 + corner * (1 - 3 * s * s))
  const [u, y, z] = skin(p, h, Math.asin(s), smile)
  return [u, y, z + offset]
}
export function lid(p, t, smile) {
  const wave = Math.sin(Math.PI * t) * (1 + 3 * (p.lidPeak - 0.5) * (t - 0.5))
  const line = p.eye + p.tilt * t
  return [
    line - (p.aperture * 0.34 - 1.7 * smile) * wave ** 0.8,
    line + (p.aperture * 0.66 - 0.45 * smile) * wave ** 0.83,
  ]
}
// Let the lids move over the iris. Concentrate the change near each rim.
export function eyeHeight(p, t, v, smile) {
  const [lo, hi] = lid(p, t, 0)
  const [lower, upper] = lid(p, t, smile)
  return lo + (hi - lo) * v + (lower - lo) * (1 - v) ** 3 + (upper - hi) * v ** 3
}
export function seam(p, x, smile) {
  return p.lips + x * x * (p.lipTurn + 4.25 * smile) + 0.48 * p.fullness * Math.cos(x * 6)
}
