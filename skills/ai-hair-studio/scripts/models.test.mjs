import test from 'node:test'
import assert from 'node:assert/strict'
import { study } from '../examples/hair-study/model.mjs'
import { styles } from '../examples/hair-study/scalp.mjs'

for (const name of Object.keys(styles)) {
  test(name + ' builds both passes on the same head with finite geometry', () => {
    const block = study(name, true)
    const final = study(name)
    const scalp = (g) => g.getObjectByName('Scalp').geometry
    assert.deepEqual(scalp(block).attributes.position.array, scalp(final).attributes.position.array)
    assert.ok(!block.getObjectByName('Root brushwork'))
    assert.ok(final.getObjectByName('Root brushwork'))
    for (const g of [block, final])
      g.traverse((o) => {
        if (!o.isMesh) return
        for (const [key, attribute] of Object.entries(o.geometry.attributes))
          assert.ok(attribute.array.every(Number.isFinite), o.name + ' ' + key)
      })
  })
}

test('the topknot tails meet the lower cord at a shared knot', () => {
  const model = study('tied')
  const points = (name) => model.getObjectByName(name).geometry.parameters.path.points
  const knot = points('Cord ends')[1]
  assert.ok(points('Lower cord').some((point) => point.equals(knot)))
})
