import { workshop, tau } from './atelier.js'

export function cape() {
  const { root, group, box, drum, rock, slab, beam, random, finish } = workshop(32)
  const ink = '#253d4b',
    cream = '#fff1ce',
    red = '#cf4532',
    pine = '#246660',
    wood = '#99503a'
  const sea = [
    [-4, -2.6],
    [-3.45, -3.15],
    [3.45, -3.15],
    [4, -2.6],
    [4, 2.6],
    [3.45, 3.15],
    [-3.45, 3.15],
    [-4, 2.6],
  ]
  slab(root, ink, sea, -0.9, -0.71, 0.08)
  slab(root, '#c58345', sea, -0.71, -0.65, 0.04)
  slab(root, '#156674', sea, -0.65, -0.22, 0.05)
  slab(root, '#268e99', sea, -0.22, -0.06, 0.05)
  slab(root, '#45b9b4', sea, -0.06, 0, 0.024)
  const shore = [
    [-3.75, -2.5],
    [-3.3, -3],
    [2.35, -3],
    [3.1, -2.3],
    [3.25, -1.4],
    [2.6, -0.25],
    [1.85, 0.22],
    [0.87, 0.35],
    [0.12, 0.07],
    [-0.62, 0.85],
    [-1.62, 1.1],
    [-2.8, 0.95],
    [-3.7, 0.2],
  ]
  slab(root, '#626573', shore, -0.1, 1.25)
  slab(root, '#80974c', shore, 1.25, 1.42, 0.06)
  for (let i = 0; i < shore.length; i++) {
    const [x, z] = shore[i],
      [u, v] = shore[(i + 1) % shore.length]
    const count = Math.ceil(Math.hypot(u - x, v - z) / 0.48)
    for (let k = 0; k < count; k++) {
      const a = x + ((u - x) * k) / count,
        b = z + ((v - z) * k) / count
      const h = 1.18 + random() * 0.16
      const cliff = drum(
        root,
        ['#878087', '#a89a8e', '#716e76', '#c2af90'][k % 4],
        a,
        h / 2 - 0.05,
        b,
        0.47,
        h + 0.1,
        0.32,
        6,
      )
      cliff.rotation.y = random()
      if (Math.abs(a - 1.66) > 0.62 || b < 0) rock(root, '#a2ac52', a, h, b, 0.35, 0.14, 0.33)
      if (b > -0.4 || a > 2.5) {
        rock(root, '#e3f4d9', a, 0.01, b + 0.18, 0.66, 0.028, 0.55)
        rock(root, '#66737a', a, 0.08, b + 0.22, 0.48, 0.31, 0.44)
      }
    }
  }
  for (let i = 0; i < 130; i++) {
    const x = random() * 7.6 - 3.8,
      z = random() * 5.6 - 2.8
    if (z > 0 || x > 3.2)
      box(
        root,
        ['#b5ece0', '#74d4c9', '#208d9e'][i % 3],
        x,
        0.012,
        z,
        0.06 + random() * 0.37,
        0.012,
        0.018 + random() * 0.025,
      )
  }
  // Lantern, gallery and striped masonry share one radial origin.
  const tower = group(root, -1.52, 1.42, -0.6)
  drum(tower, '#b5a084', 0, 0.105, 0, 0.86, 0.21, 0.81)
  for (let i = 0; i < 5; i++)
    drum(tower, i % 2 ? red : cream, 0, 0.52 + 0.62 * i, 0, 0.72 - 0.053 * i, 0.62, 0.667 - 0.053 * i)
  for (let i = 0; i < 3; i++) {
    const wall = group(tower, 0, 0.52 + 1.24 * i, 0, 0.46)
    box(wall, ink, 0, 0, 0.702 - 0.106 * i, 0.22, 0.39, 0.055)
    box(wall, '@#75acb3', 0, 0, 0.736 - 0.106 * i, 0.14, 0.27, 0.025)
    box(wall, cream, 0, -0.2, 0.74 - 0.106 * i, 0.31, 0.05, 0.12)
  }
  drum(tower, ink, 0, 3.38, 0, 0.47, 0.18, 0.75)
  drum(tower, ink, 0, 3.51, 0, 0.77, 0.09)
  drum(tower, '@#ffbe51', 0, 3.92, 0, 0.43, 0.76)
  for (let i = 0; i < 16; i++) {
    const p = group(tower, 0, 3.55, 0, (i * tau) / 16)
    drum(p, ink, 0, 0.16, 0.71, 0.018, 0.32)
    beam(p, ink, [0, 0.32, 0.71], [0.272, 0.32, 0.656], 0.019)
    if (i % 2 === 0) box(p, ink, 0, 0.37, 0.43, 0.058, 0.76, 0.058)
  }
  drum(tower, ink, 0, 4.32, 0, 0.59, 0.09)
  drum(tower, red, 0, 4.55, 0, 0.62, 0.4, 0.085)
  drum(tower, ink, 0, 4.89, 0, 0.037, 0.35)
  rock(tower, '#e99c36', 0, 5.08, 0, 0.09, 0.09, 0.09)

  const cottage = group(root, 0.83, 1.42, -1.04, -0.08)
  box(cottage, cream, 0, 0.48, 0, 1.83, 0.96, 1.23)
  box(cottage, wood, 0, 0.08, 0, 1.92, 0.16, 1.31)
  for (const s of [-1, 1]) {
    box(cottage, red, 0, 1.16, 0.38 * s, 2.17, 0.12, 0.99).rotation.x = s * 0.66
    for (let i = -5; i <= 5; i++)
      box(cottage, '#aa3829', i * 0.19, 1.225, 0.41 * s, 0.025, 0.024, 0.98).rotation.x = s * 0.66
    for (let i = 0; i < 10; i++)
      box(cottage, cream, s * 0.884, 0.98 + i * 0.05, 0, 0.065, 0.05, 1.2 - i * 0.12)
    box(cottage, ink, s * 0.92, 0.54, 0, 0.05, 0.41, 0.36)
    box(cottage, '@#82afb0', s * 0.95, 0.54, 0, 0.024, 0.31, 0.26)
    box(cottage, ink, s * 0.58, 0.52, 0.63, 0.41, 0.43, 0.05)
    box(cottage, '@#8dc2cb', s * 0.58, 0.52, 0.662, 0.31, 0.33, 0.03)
    box(cottage, cream, s * 0.58, 0.52, 0.69, 0.035, 0.35, 0.03)
  }
  box(cottage, wood, 0, 0.39, 0.63, 0.35, 0.78, 0.05)
  box(cottage, cream, 0.57, 1.49, -0.14, 0.22, 0.65, 0.22)
  box(cottage, ink, 0.57, 1.84, -0.14, 0.28, 0.09, 0.28)
  for (const [x, z, h] of [
    [-3, -1, 1.3],
    [-2.65, -2, 1.8],
    [-0.38, -2.47, 1.6],
    [1.8, -2.4, 1.7],
    [2.45, -1.65, 1.35],
    [2.75, -1.1, 0.83],
    [-2.6, 0.15, 0.87],
  ]) {
    drum(root, wood, x, 1.7, z, 0.07, 0.56)
    for (let j = 0; j < 3; j++)
      drum(
        root,
        [pine, '#317c66', '#50996a'][j],
        x,
        1.61 + h * (0.29 + j * 0.2),
        z,
        h * (0.29 - 0.04 * j),
        h * 0.6,
        0,
        8,
      )
  }
  for (let i = 0; i < 65; i++) {
    const x = random() * 5.6 - 3,
      z = random() * 3 - 2.7
    if (z > 0 && x > -0.6) continue
    rock(root, i % 4 ? '#749438' : '#ffb62e', x, 1.46, z, 0.1, 0.09, 0.1)
  }
  for (let i = 0; i < 10; i++) {
    box(root, i % 2 ? '#cf864c' : '#e8ad68', 1.66, 0.24, 0.68 + i * 0.2, 0.98, 0.12, 0.184)
    if (i < 7) box(root, '#a46b45', 1.66, 1.39 - i * 0.17, 0.39 + i * 0.155, 0.85, 0.18, 0.18)
  }
  for (const x of [1.17, 2.15])
    for (const z of [0.85, 1.58, 2.41]) {
      drum(root, wood, x, 0.22, z, 0.071, 0.57)
      drum(root, cream, x, 0.45, z, 0.075, 0.065)
    }
  for (let j = 0; j < 8; j++) {
    const x = 0.8 - j * 0.22
    rock(root, '#ddc38a', x, 1.43, -0.25 + 0.38 * Math.sin(j * 0.42), 0.17, 0.034, 0.125)
  }
  for (const x of [1.24, 2.08]) {
    beam(root, wood, [x, 1.86, 0.36], [x, 0.78, 1.38], 0.04)
    for (let i = 0; i <= 6; i += 3) drum(root, wood, x, 1.68 - i * 0.17, 0.39 + i * 0.155, 0.036, 0.48)
  }
  for (const [x, z] of [
    [2.31, -0.37],
    [-2.31, 0.46],
    [-1.75, 0.62],
    [-0.9, 0.51],
    [0.17, -0.53],
  ]) {
    for (let j = 0; j < 6; j++) {
      const a = x + random() * 0.34 - 0.17,
        b = z + random() * 0.24 - 0.12
      const h = 0.11 + random() * 0.15
      drum(root, pine, a, 1.42 + h / 2, b, 0.013, h)
      rock(root, j % 2 ? '#ffb324' : cream, a, 1.42 + h, b, 0.048, 0.048, 0.048)
    }
  }
  for (let i = 0; i < 3; i++) {
    const x = 2.88 + i * 0.26,
      z = 1.38 + i * 0.33
    drum(root, cream, x, 0.085, z, 0.09, 0.19, 0.055)
    drum(root, red, x, 0.18, z, 0.062, 0.085, 0.04)
  }
  const boat = group(root, -0.78, 0, 2.19, 0.08)
  const hull = [
    [-0.78, 0],
    [-0.42, -0.26],
    [0.57, -0.26],
    [0.67, 0],
    [0.57, 0.26],
    [-0.42, 0.26],
  ]
  slab(boat, red, hull, 0.015, 0.175, 0.035)
  slab(boat, cream, hull, 0.175, 0.23, 0.02)
  drum(boat, wood, 0, 0.87, 0, 0.024, 1.34)
  for (const s of [-1, 1]) {
    const sail = slab(
      boat,
      s === 1 ? cream : '#ffc04b',
      [
        [0.057 * s, 0.39],
        [0.56 * s, 0.39],
        [0.057 * s, s === 1 ? 1.49 : 1.23],
      ],
      0,
      0.028,
    )
    sail.rotation.x = -Math.PI / 2
  }
  return finish()
}
