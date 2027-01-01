import test from 'node:test'
import assert from 'node:assert/strict'
import { portraits } from '../examples/face-study/portraits.mjs'
import { skin } from '../examples/face-study/shape.mjs'
import { rearTurns } from './contour.mjs'

test('a smooth, deliberately displaced section draws attention in the side view', () => {
  const head = structuredClone(portraits.man)
  const top = head.sections.at(-1)[0]
  const sample = () => Array.from({ length: top - head.sections[0][0] + 1 },
    (_, i) => 200 + skin(head, top - i, Math.PI)[2])
  const out = () => rearTurns(sample()).find(mark => mark.kind === 'out')
  const before = out()
  head.sections.find(row => row[0] === 99)[3] -= 20
  const after = out()
  assert.ok(Math.abs(top - after.y - 99) < 4)
  assert.ok(after.contrast > before.contrast * 2)
})

test('different placements and widths retain their own peaks across scales', () => {
  for (const [center, radius] of [[.32, .06], [.55, .12], [.72, .045]]) {
    for (const h of [200, 400]) {
      const edge = Array.from({ length: h }, (_, i) =>
        70 + h * (.4 - .1 * Math.exp(-(((i / h - center) / radius) ** 2))))
      const marks = rearTurns([null, ...edge, null])
      const peak = marks.find(m => m.kind === 'out')
      assert.ok(Math.abs(peak.y - 1 - h * center) <= 1)
      assert.ok(marks.some(m => m.kind === 'in'))
    }
  }
})

test('flat, empty and interrupted contours do not invent a bend across a gap', () => {
  assert.deepEqual(rearTurns([]), [])
  const strip = Array(100).fill(2)
  assert.deepEqual(rearTurns(strip), [])
  assert.deepEqual(rearTurns([...strip, null, ...strip.map(v => v + 30)]), [])
})
