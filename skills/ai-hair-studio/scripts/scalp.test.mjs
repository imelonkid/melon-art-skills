import test from 'node:test'
import assert from 'node:assert/strict'
import { styles, head, root, lock, pigment, tau } from '../examples/hair-study/scalp.mjs'

const gap = (a, b) => Math.hypot(...a.map((n, i) => n - b[i]))
for (const style of Object.keys(styles)) {
  test(style + ' joins the scalp, wraps at the seam and converges at one tie', () => {
    for (let i = 0; i <= 180; i++) {
      const a = (tau * i) / 180
      assert.ok(gap(lock(style, a, 0), head(a, root(style, a), style)) < 1e-10)
      assert.ok(gap(lock(style, a, 1), lock(style, 0, 1)) < 1e-10)
      assert.ok(gap(lock(style, 0, i / 180), lock(style, tau, i / 180)) < 1e-10)
      assert.equal(pigment(style, a, 0).density, 0)
      assert.equal(pigment(style, a, 0.2).density, 1)
    }
  })
}
test('wrapped locks travel over the crown to a lower posterior tie', () => {
  const [, , z] = lock('wrapped', 0, 1)
  assert.ok(z < -0.85)
  assert.ok(lock('tied', 0, 1)[1] > lock('wrapped', 0, 1)[1] + 0.45)
  assert.ok(lock('wrapped', 0, 0.53)[1] > lock('wrapped', 0, 0.98)[1])
})

test('the nose projects beyond the lips and the chin recedes in profile', () => {
  const depth = (y) => head(0, Math.asin(y))[2]
  assert.ok(depth(-0.33) > depth(-0.51))
  assert.ok(depth(-0.51) > depth(-0.8))
  assert.ok(depth(-0.57) > depth(-0.65))
})

test('the upper temples carry the width and the skull clears the nape', () => {
  const halfWidth = (y) => head(Math.PI / 2, Math.asin(y))[0]
  assert.ok(halfWidth(0.32) > halfWidth(-0.2))
  assert.ok(halfWidth(-0.2) > halfWidth(-0.55))
  assert.ok(halfWidth(-0.55) > halfWidth(-0.8))
  const back = (y) => head(Math.PI, Math.asin(y))
  assert.ok(back(0.15)[2] < back(0)[2])
  assert.ok(back(-0.55)[1] > head(0, Math.asin(-0.55))[1])
})

test('the study head retains a rounded chin in frontal silhouette', () => {
  // Regression bounds for this bust only. Sample the surface, since the
  // lowest part of the chin sits forward of the mesh's bottom pole.
  const rows = []
  for (let i = 0; i <= 48; i++)
    for (let j = 0; j <= 36; j++) rows.push(head((j * Math.PI) / 36, -Math.PI / 2 + i * 0.012))
  const bottom = Math.min(...rows.map(([, y]) => y))
  const chin = Math.max(...rows.filter(([, y]) => y <= bottom + 0.05).map(([x]) => x))
  const temple = head(Math.PI / 2, Math.asin(0.15))[0]
  assert.ok(chin / temple > 0.3 && chin / temple < 0.38)
})

test('the seller has a distinct jaw and brow before adding any brushwork', () => {
  const at = (a, y, style) => head(a, Math.asin(y), style)
  for (const other of ['high', 'wrapped']) {
    assert.ok(at(Math.PI / 2, -0.55, 'tied')[0] > at(Math.PI / 2, -0.55, other)[0])
    assert.ok(at(0.4, 0.073, 'tied')[2] > at(0.4, 0.073, other)[2])
  }
})
