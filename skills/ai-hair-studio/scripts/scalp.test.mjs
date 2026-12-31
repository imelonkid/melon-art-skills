import test from 'node:test'
import assert from 'node:assert/strict'
import { styles, head, root, lock, pigment, tau } from '../examples/hair-study/scalp.mjs'

const gap = (a, b) => Math.hypot(...a.map((n, i) => n - b[i]))
for (const style of Object.keys(styles)) {
  test(style + ' joins the scalp, wraps at the seam and converges at one tie', () => {
    for (let i = 0; i <= 180; i++) {
      const a = (tau * i) / 180
      assert.ok(gap(lock(style, a, 0), head(a, root(style, a))) < 1e-10)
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
