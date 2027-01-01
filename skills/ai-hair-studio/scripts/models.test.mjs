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

test('paired ears have mirrored shells and the eyes sit on both sides of the face', () => {
  const model = study('high')
  const parts = (name) => model.children.filter((o) => o.name === name).map((o) => o.geometry)
  const ears = parts('Pinna')
  assert.equal(ears.length, 2)
  for (const ear of ears) ear.computeBoundingBox()
  const [left, right] = ears.map((ear) => ear.boundingBox)
  assert.equal(left.min.x, -right.max.x)
  assert.equal(left.max.x, -right.min.x)
  assert.ok(right.min.x < 0.65 && right.max.x > 0.7)
  const eyes = parts('Eye')
  assert.equal(eyes.length, 2)
  for (const eye of eyes) eye.computeBoundingBox()
  assert.ok(eyes[0].boundingBox.max.x < 0 && eyes[1].boundingBox.min.x > 0)
})

test('the seller has a continuous face and neck and two separate groups of whiskers', () => {
  const model = study('tied')
  const face = model.getObjectByName('Face').geometry
  face.computeBoundingBox()
  assert.ok(face.boundingBox.min.y < -1.5 && face.boundingBox.max.y > 0.9)
  const whiskers = model.children.filter((o) => o.name === 'Moustache')
  assert.equal(whiskers.length, 2)
  for (const [i, mesh] of whiskers.entries()) {
    mesh.geometry.computeBoundingBox()
    const box = mesh.geometry.boundingBox
    assert.ok(i === 0 ? box.max.x < 0 : box.min.x > 0)
    assert.ok(box.max.y < -0.39 && box.min.y > -0.56)
  }
  assert.ok(model.getObjectByName('Smile'))
})

test('facial detail follows the brow asymmetry and leaves the eyes and smile in place', () => {
  const detail = study('tied')
  const block = study('tied', true)
  const parts = (model, name) => model.children.filter((o) => o.name === name)
  for (const name of ['Face', 'Eye', 'Smile']) {
    const positions = (model) => parts(model, name).map((o) => o.geometry.attributes.position.array)
    assert.deepEqual(positions(detail), positions(block))
  }
  const fresh = study('tied')
  for (const name of ['Eyebrow', 'Moustache']) {
    assert.equal(parts(block, name).length, 0)
    const tufts = parts(detail, name)
    assert.equal(tufts.length, 2)
    for (const [i, tuft] of tufts.entries()) {
      const g = tuft.geometry
      const copy = parts(fresh, name)[i].geometry
      assert.deepEqual(g.attributes.position.array, copy.attributes.position.array)
      assert.deepEqual(g.attributes.color.array, copy.attributes.color.array)
      g.computeBoundingBox()
      const box = g.boundingBox
      assert.ok(i === 0 ? box.max.x < 0 : box.min.x > 0)
      if (name === 'Eyebrow') {
        const eye = parts(detail, 'Eye')[i].geometry
        eye.computeBoundingBox()
        assert.ok(box.min.y > eye.boundingBox.max.y)
      }
    }
  }
  const peaks = parts(detail, 'Eyebrow').map((mesh) => mesh.geometry.boundingBox.max.y)
  assert.ok(peaks[1] > peaks[0])
})
