import assert from 'node:assert/strict'
import test from 'node:test'
import { portraits } from '../examples/face-study/portraits.mjs'
import { section, skin, front, lid, eyeHeight, seam } from '../examples/face-study/shape.mjs'

const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-6, `${a} vs ${b}`)

test('the four studies differ in shape without colour or hair', () => {
  const { man, woman, child, elder } = portraits
  const eyeLevel = (p) => p.eye / p.sections.at(-1)[0]
  for (const p of [man, woman, elder]) {
    assert.ok(eyeLevel(child) < eyeLevel(p))
    assert.ok(child.eye - child.lips < p.eye - p.lips)
  }
  assert.ok(section(man, 23)[0] > section(woman, 23)[0])
  const cheek = (p) => front(p, 52, p.lips + 11)[2]
  assert.ok(cheek(elder) < cheek(man))
})

// Regression limits for these studies only. A larger copy of the same
// head, a different palette or an accessory must not count as a new face.
function contours(p) {
  const height = p.sections.at(-1)[0]
  const at = (angle, levels, axis = 2) =>
    levels.map((y) => skin(p, y * height, angle)[axis] / height)
  return {
    profile: at(0, [0.06, 0.13, 0.2, 0.32, 0.48, 0.6, 0.74, 0.86]),
    front: at(Math.PI / 2, [0.03, 0.11, 0.18, 0.24, 0.32, 0.5, 0.66, 0.82], 0),
    neck: [...at(0, [-0.05, 0, 0.03, 0.07]), ...at(Math.PI, [-0.05, 0.05, 0.15, 0.25])],
  }
}

test('same-group faces and the lead quartet retain distinct bare contours', () => {
  const groups = ['man', 'woman', 'child', 'elder']
  const data = Object.entries(portraits)
  for (const group of groups) {
    assert.equal(data.filter(([, p]) => p.group === group).length, 3)
  }
  for (const [i, [id, p]] of data.entries()) {
    const a = contours(p)
    for (const [other, q] of data.slice(i + 1)) {
      if (p.group !== q.group && !(groups.includes(id) && groups.includes(other))) continue
      const b = contours(q)
      for (const key of Object.keys(a)) {
        const rms = Math.sqrt(
          a[key].reduce((sum, n, j) => sum + (n - b[key][j]) ** 2, 0) / a[key].length,
        )
        assert.ok(rms > 0.015, `${id} vs ${other}: ${key} almost identical`)
      }
    }
  }
})

for (const [id, p] of Object.entries(portraits)) {
  test(id + ' / continuous head and neck from throat to crown', () => {
    const top = p.sections.at(-1)[0]
    for (let i = 1; i < p.sections.length; i++)
      assert.ok(p.sections[i][0] > p.sections[i - 1][0], 'ring order ' + i)
    for (let h = p.sections[0][0]; h <= top; h++) {
      const [width, face, back] = section(p, h)
      assert.ok(width >= 0 && face >= back)
      const end = skin(p, h, 2 * Math.PI)
      skin(p, h, 0).forEach((n, i) => close(n, end[i]))
      for (let k = 0; k < 12; k++) assert.ok(skin(p, h, (k * Math.PI) / 6).every(Number.isFinite))
    }
    close(section(p, top)[0], 0)
    const depth = (h) => front(p, 0, h)[2]
    assert.ok(depth(p.nose) > depth(p.lips))
    assert.ok(depth(17) > depth(-23))
    for (const [h] of p.sections.slice(1, -1)) {
      const delta = 0.0001
      const before = section(p, h - delta),
        after = section(p, h + delta)
      section(p, h).forEach((n, k) =>
        assert.ok(Math.abs((2 * n - before[k] - after[k]) / delta) < 0.01, 'slope at ' + h),
      )
    }
  })
  test(id + ' / lids frame the iris throughout a smile', () => {
    for (const smile of [0, 0.5, 1]) {
      for (const t of [0, 0.1, 0.5, 0.9, 1]) {
        const [lo, hi] = lid(p, t, smile)
        close(eyeHeight(p, t, 0, smile), lo)
        close(eyeHeight(p, t, 1, smile), hi)
        if (t === 0 || t === 1) close(lo, hi)
        else
          for (let i = 1; i <= 28; i++)
            assert.ok(eyeHeight(p, t, i / 28, smile) > eyeHeight(p, t, (i - 1) / 28, smile))
      }
    }
    const lift = lid(p, 0.5, 1)[0] - lid(p, 0.5, 0)[0]
    assert.ok(lift > 0)
    assert.ok(Math.abs(eyeHeight(p, 0.5, 0.5, 1) - eyeHeight(p, 0.5, 0.5, 0)) < lift * 0.2)
    assert.ok(seam(p, 1, 1) > seam(p, 1, 0))
    close(seam(p, 0, 0), seam(p, 0, 1))
    assert.ok(front(p, 41, p.eye - 13, 1)[2] > front(p, 41, p.eye - 13, 0)[2])
    assert.deepEqual(skin(p, 100, Math.PI, 0), skin(p, 100, Math.PI, 1))
  })
}
