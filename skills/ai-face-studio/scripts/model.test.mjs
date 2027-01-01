import assert from 'node:assert/strict'
import test from 'node:test'
import { buildStudy, expressionStudy } from '../examples/face-study/model.mjs'
import { portraits } from '../examples/face-study/portraits.mjs'

for (const id of Object.keys(portraits)) {
  test(id + ' / poses have corresponding vertices and triangle indices', () => {
    const model = expressionStudy(id),
      end = buildStudy(id, 1)
    for (const name of ['Head', 'Ink', 'Hair', 'Shoulders']) {
      const mesh = model.getObjectByName(name)
      const g = mesh.geometry,
        target = end.getObjectByName(name).geometry
      assert.deepEqual(g.index.array, target.index.array)
      assert.ok(g.index.array.every((i) => i < g.attributes.position.count))
      for (const attr of Object.values(g.attributes)) assert.ok(attr.array.every(Number.isFinite))
      if (name === 'Hair' || name === 'Shoulders') {
        assert.deepEqual(g.attributes.position.array, target.attributes.position.array)
        continue
      }
      assert.equal(mesh.morphTargetInfluences.length, 1)
      for (const k of ['position', 'normal']) {
        const pose = g.morphAttributes[k][0]
        assert.equal(pose.count, g.attributes[k].count)
        assert.ok(pose.array.every(Number.isFinite))
        assert.deepEqual(pose.array, target.attributes[k].array)
        assert.ok(pose.array.some((n, i) => n !== g.attributes[k].array[i]))
      }
    }
  })
}
