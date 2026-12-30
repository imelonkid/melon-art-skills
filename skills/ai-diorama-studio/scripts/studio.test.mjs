import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn, execFile } from 'node:child_process'
import { once } from 'node:events'
import { promisify } from 'node:util'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { chromium } from 'playwright'

test('orbit, inspect, capture and compare two landscapes', async (t) => {
  const temp = await mkdtemp(join(tmpdir(), 'miniatures-'))
  t.after(() => rm(temp, { recursive: true, force: true }))
  const server = spawn('python3', ['-u', '-m', 'http.server', '0', '--bind', '127.0.0.1'])
  t.after(() => server.kill())
  const [line] = await once(server.stdout, 'data')
  const url = 'http://127.0.0.1:' + line.toString().match(/port (\d+)/)[1] + '/examples/miniature-scene/'
  const browser = await chromium.launch({ channel: 'chromium', args: ['--use-angle=swiftshader'] })
  t.after(() => browser.close())
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  await page.goto(url)
  const state = () => page.evaluate(() => window.diorama.state)
  assert.equal((await state()).scene, 'cape')
  await page.click('[data-scene="mesa"]')
  await page.click('#time')
  await page.click('#orbit')
  await page.selectOption('select', 'clay')
  assert.deepEqual(await state(), { scene: 'mesa', light: 'night', angle: 122, mode: 'clay' })
  await page.click('#reset')
  assert.deepEqual(await state(), { scene: 'mesa', light: 'day', angle: 32, mode: 'beauty' })
  await page.mouse.move(200, 390)
  await page.mouse.down()
  await page.mouse.move(280, 390)
  await page.mouse.up()
  assert.equal((await state()).angle, 0)

  // Read the actual model pixels before the WebGL buffer is discarded.
  const samples = await page.evaluate(() => {
    const frame = document.createElement('canvas')
    frame.width = 128
    frame.height = 192
    const ctx = frame.getContext('2d', { willReadFrequently: true })
    return window.diorama.views
      .filter((v) => v.mode === 'beauty')
      .map((v) => {
        window.diorama.render(v)
        ctx.clearRect(0, 0, 128, 192)
        ctx.drawImage(document.querySelector('canvas'), 0, 0, 128, 192)
        const pixels = ctx.getImageData(0, 0, 128, 192).data
        let count = 0,
          brightness = 0
        for (let i = 0; i < pixels.length; i += 4) {
          if (pixels[i + 3] !== 255) continue
          count++
          brightness += pixels[i] + pixels[i + 1] + pixels[i + 2]
        }
        return { name: v.name, count, brightness: brightness / count }
      })
  })
  for (const sample of samples) assert.ok(sample.count > 500, sample.name)
  for (const scene of ['cape', 'mesa']) {
    const brightness = (view) => samples.find((s) => s.name === scene + '-' + view).brightness
    assert.ok(brightness('front') > brightness('night'), scene)
  }
  const run = promisify(execFile)
  const dir = join(temp, 'captures'),
    out = join(temp, 'sheet.png')
  await run(process.execPath, ['scripts/capture.mjs', '--url', url, '--out', dir])
  const views = JSON.parse(await readFile(join(dir, 'views.json')))
  assert.equal(views.length, 12)
  const screenshots = new Set()
  for (const { name } of views) {
    const bytes = await readFile(join(dir, name + '.png'))
    assert.ok(bytes.length > 10000, name)
    screenshots.add(bytes.toString('base64'))
  }
  assert.equal(screenshots.size, 12)
  const sheet = () => run(process.execPath, ['scripts/review-sheet.mjs', '--input', dir, '--out', out])
  await sheet()
  const data = await readFile(out, 'base64')
  const result = await page.evaluate(async (data) => {
    const img = new Image()
    img.src = 'data:image/png;base64,' + data
    await img.decode()
    const c = document.createElement('canvas')
    c.width = img.width
    c.height = img.height
    const ctx = c.getContext('2d')
    ctx.drawImage(img, 0, 0)
    function chroma(x) {
      const pixels = ctx.getImageData(x, 29, 320, 240).data
      let max = 0
      for (let i = 0; i < pixels.length; i += 4) max = Math.max(max, Math.abs(pixels[i] - pixels[i + 2]))
      return max
    }
    return [img.width, img.height, chroma(8) > 30, chroma(332)]
  }, data)
  assert.deepEqual(result, [1328, 1668, true, 0])
  await assert.rejects(sheet(), /EEXIST/)
  assert.equal(await readFile(out, 'base64'), data)
})
