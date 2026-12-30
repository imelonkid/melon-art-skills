import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

// Coordinates are in model units. Y is up. All solids except beams use centres.
export const tau = Math.PI * 2
export function workshop(seed) {
  const root = new T.Group()
  const materials = new Map()
  const random = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 2 ** 32
  function group(parent, x, y, z, yaw = 0) {
    const g = new T.Group()
    parent.add(g)
    g.position.set(x, y, z)
    g.rotation.y = yaw
    return g
  }
  function solid(parent, geometry, color, x, y, z) {
    if (!materials.has(color)) {
      const light = color.startsWith('@')
      const mat = new T.MeshStandardMaterial({
        color: light ? color.slice(1) : color,
        roughness: 0.88,
        flatShading: true,
      })
      mat.userData.lamp = light
      materials.set(color, mat)
    }
    const mesh = new T.Mesh(geometry, materials.get(color))
    parent.add(mesh)
    mesh.position.set(x, y, z)
    return mesh
  }
  const box = (p, c, x, y, z, w, h, d) => solid(p, new T.BoxGeometry(w, h, d), c, x, y, z)
  const drum = (p, c, x, y, z, r, h, top = r, n = 16) =>
    solid(p, new T.CylinderGeometry(top, r, h, n), c, x, y, z)
  function rock(p, c, x, y, z, w, h, d) {
    const m = solid(p, new T.DodecahedronGeometry(1), c, x, y, z)
    m.scale.set(w, h, d)
    m.rotation.y = random() * tau
    return m
  }
  function beam(p, c, a, b, r) {
    const v = new T.Vector3(...b).sub(new T.Vector3(...a))
    const centre = v
      .clone()
      .multiplyScalar(0.5)
      .add(new T.Vector3(...a))
    const m = drum(p, c, ...centre.toArray(), r, v.length(), r, 7)
    m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), v.normalize())
    return m
  }
  // Linked outlines keep strata registered without a separate edge mask.
  function slab(p, c, outline, bottom, top, bevel = 0) {
    const path = new T.Shape(outline.map(([x, z]) => new T.Vector2(x, -z)))
    const geo = new T.ExtrudeGeometry(path, {
      depth: top - bottom - 2 * bevel,
      bevelEnabled: bevel > 0,
      bevelSegments: 1,
      bevelSize: bevel,
      bevelThickness: bevel,
    })
    return solid(p, geo.rotateX(-Math.PI / 2), c, 0, bottom + bevel, 0)
  }
  function finish() {
    // Only static geometry is batched. Keep material identity for inspection.
    root.updateMatrixWorld()
    const batches = new Map()
    root.traverse((m) => {
      if (!m.isMesh) return
      if (!batches.has(m.material)) batches.set(m.material, [])
      const g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry
      batches.get(m.material).push(g.applyMatrix4(m.matrixWorld))
    })
    const scene = new T.Group()
    for (const [material, parts] of batches) {
      const mesh = new T.Mesh(mergeGeometries(parts), material)
      mesh.castShadow = mesh.receiveShadow = true
      scene.add(mesh)
    }
    return scene
  }
  return { root, group, box, drum, rock, slab, solid, beam, random, finish }
}
