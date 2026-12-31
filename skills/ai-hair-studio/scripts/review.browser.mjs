import test from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises'

test('paired local views, blank frames, mismatched sizes and existing outputs', async (t) => {
  const tmp = await mkdtemp(join(tmpdir(), 'hair-review-'))
  t.after(() => rm(tmp, { recursive: true, force: true }))
  const server = createServer((req, res) => {
    res.writeHead(200, { 'Content-Type': 'text/html' })
    res.end(`<canvas data-hair-review width="${req.url === '/wide' ? 240 : 180}" height="180"></canvas>
      <script>window.hairReview={render({yaw}){
        const ctx=document.querySelector('canvas').getContext('2d')
        ctx.fillStyle=location.pathname==='/before'?'red':'blue'
        if(location.pathname!=='/blank')ctx.fillRect(yaw,32,72,80)
      }}</script>`)
  })
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve))
  t.after(() => server.close())
  const base = 'http://127.0.0.1:' + server.address().port
  const views = [{ id: 'detail', yaw: 12, pitch: 0, zoom: 1.5, clay: false }]
  const plan = join(tmp, 'plan.json')
  await writeFile(plan, JSON.stringify(views))
  const run = (path, dir) =>
    promisify(execFile)(process.execPath, [
      'scripts/hair-review.mjs',
      '--url',
      base + path,
      '--before',
      base + '/before',
      '--views',
      plan,
      '--out',
      join(tmp, dir),
    ])
  await run('/after', 'ok')
  const file = (name) => readFile(join(tmp, 'ok', name))
  assert.deepEqual(JSON.parse(await file('views.json')), views)
  assert.notDeepEqual(await file('before-detail.png'), await file('current-detail.png'))
  const sheet = await file('review.png')
  await assert.rejects(run('/after', 'ok'), { code: 1, message: /EEXIST/ })
  assert.deepEqual(await file('review.png'), sheet)
  await assert.rejects(run('/wide', 'wide'), { code: 1, message: /Mismatched canvas/ })
  await assert.rejects(run('/blank', 'blank'), { code: 1, message: /Solid frame/ })
})
