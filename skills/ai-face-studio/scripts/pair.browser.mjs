import test from 'node:test'
import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'
import { BoxGeometry } from 'three'
import { chromium } from 'playwright'

// Same depth, different widths. An ignored pivot puts both boxes above the center line.
function box(width) {
  const mesh = new BoxGeometry(width, 0.13, 0.05).toNonIndexed().translate(0, 0.15, 0)
  mesh.computeBoundingBox()
  const { position, normal } = mesh.attributes
  const binary = Buffer.concat([position, normal].map((a) => Buffer.from(a.array.buffer)))
  const byteLength = position.array.byteLength
  const attribute = { componentType: 5126, count: position.count, type: 'VEC3' }
  const json = JSON.stringify({
    asset: { version: '2.0' },
    scene: 0,
    scenes: [{ nodes: [0] }],
    nodes: [{ mesh: 0 }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 1 } }] }],
    buffers: [{ byteLength: binary.length }],
    bufferViews: [0, byteLength].map((byteOffset) => ({ buffer: 0, byteLength, byteOffset })),
    accessors: [
      { ...attribute, bufferView: 0, min: mesh.boundingBox.min.toArray(), max: mesh.boundingBox.max.toArray() },
      { ...attribute, bufferView: 1 },
    ],
  })
  const header = Buffer.from(json.padEnd(Math.ceil(json.length / 4) * 4))
  const words = (...values) => Buffer.from(new Uint32Array(values).buffer)
  return Buffer.concat([
    words(0x46546c67, 2, 28 + header.length + binary.length, header.length, 0x4e4f534a),
    header,
    words(binary.length, 0x004e4942),
    binary,
  ])
}

async function projectedWidths(page, file, rows) {
  const src = 'data:image/jpeg;base64,' + (await readFile(file)).toString('base64')
  return page.evaluate(async ({ src, rows }) => {
    const img = new Image()
    img.src = src
    await img.decode()
    const canvas = document.createElement('canvas')
    canvas.width = img.width
    canvas.height = img.height
    const ctx = canvas.getContext('2d')
    ctx.drawImage(img, 0, 0)
    const w = img.width / 4
    const h = img.height / rows
    return Array.from({ length: rows * 4 }, (_, i) => {
      // Inset from separators and skip the corner labels.
      const line = ctx.getImageData((i % 4 + 0.1) * w, (Math.floor(i / 4) + 0.5) * h, 0.8 * w, 1).data
      let pixels = 0
      for (let p = 0; p < line.length; p += 4) {
        if (Math.abs(line[p] - line[0]) > 40) pixels++
      }
      return pixels / h
    })
  }, { src, rows })
}

test('paired sheets keep real scale, share a pivot and refuse to overwrite a run', async (t) => {
  const dir = await mkdtemp(join(tmpdir(), 'face-pair-'))
  t.after(() => rm(dir, { recursive: true, force: true }))
  await writeFile(join(dir, 'a.glb'), box(0.07))
  await writeFile(join(dir, 'b.glb'), box(0.14))
  const cli = fileURLToPath(new URL('./face-pair.mjs', import.meta.url))
  const run = () => promisify(execFile)(process.execPath, [
    cli, '--left', 'a.glb', '--right', 'b.glb', '--out', 'pair',
    '--pivot', '0,0.15,0', '--height', '0.32', '--view=-125,6', '--neck-base=0.1',
  ], { cwd: dir })
  await run()
  const output = (file) => join(dir, 'pair', file)
  const views = JSON.parse(await readFile(output('views.json'), 'utf8'))
  assert.deepEqual(views.pivot, [0, 0.15, 0])
  assert.equal(views.height, 0.32)
  assert.deepEqual(views.camera.ring, [0, -45, -90, -135, 180, 135, 90, 45].map(a => [a, 0]))
  assert.deepEqual(views.camera.focus, [-125, 6])
  assert.ok(views.camera.tilt[0][1] > 0 && views.camera.tilt[1][1] < 0)
  assert.equal(views.review, 'needs-visual-review')
  const review = await readFile(output('review.md'), 'utf8')
  assert.match(review, /-125°, 6°/)
  assert.match(review, /待看/)
  assert.ok(review.includes('(checks.jpg)'))
  assert.deepEqual(views.checks.map(c => c.yaw), [-90, -90, -135, -135, 135, 135, 90, 90])
  assert.ok(views.checks.every(c => c.limit === 305 && !c.clipped))
  const browser = await chromium.launch({ channel: 'chromium' })
  t.after(() => browser.close())
  const page = await browser.newPage()
  const clay = await projectedWidths(page, output('clay.jpg'), 3)
  assert.ok(clay.every((v) => v > 0.08), 'missing geometry in clay panels: ' + clay)
  const widths = await projectedWidths(page, output('silhouette.jpg'), 1)
  for (const [name, rows] of [['ring', 4], ['outline', 4], ['checks', 2], ['focus', 1], ['tilt', 1]]) {
    const panels = await projectedWidths(page, output(name + '.jpg'), rows)
    assert.ok(panels.every(v => v > .08), name + ' is missing geometry')
    if (name === 'outline') {
      const [a, b] = panels
      assert.ok(a < b)
      for (const i of [4, 5, 12, 13]) assert.ok(Math.abs(panels[i] * views.height - .05) < .004)
    }
  }
  for (const [i, expected] of [0.07, 0.14, 0.05, 0.05].entries()) {
    assert.ok(Math.abs(widths[i] * views.height - expected) < 0.004, 'wrong projection: ' + widths)
  }
  await writeFile(output('views.json'), 'kept')
  await assert.rejects(run, { code: 1 })
  assert.equal(await readFile(output('views.json'), 'utf8'), 'kept')
})
