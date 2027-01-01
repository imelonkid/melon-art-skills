import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { chromium } from 'playwright'

test('study renders in every mode, preserves the camera and returns to neutral', async (t) => {
  const browser = await chromium.launch({ channel: 'chromium', args: ['--use-angle=swiftshader'] })
  t.after(() => browser.close())
  const page = await browser.newPage({ viewport: { width: 1100, height: 840 } })
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text())
  })
  const root = new URL('../', import.meta.url)
  const folder = 'examples/face-study/'
  // Serve the real modules offline, without occupying the interactive preview port.
  await page.route('**/*', async (route) => {
    const url = new URL(route.request().url())
    const path = url.pathname.slice(1)
    const file = path === folder ? folder + 'index.html' : path
    if (
      url.origin !== 'http://face.test' ||
      !(file.startsWith(folder) || file.startsWith('node_modules/three/build/'))
    )
      return route.abort()
    const contentType = file.endsWith('.html')
      ? 'text/html'
      : file.endsWith('.css')
        ? 'text/css'
        : 'text/javascript'
    await route.fulfill({ contentType, body: await readFile(new URL(file, root)) })
  })
  await page.goto('http://face.test/' + folder + '?id=man2&view=profile&lang=en')
  const click = (s) => page.locator(s).click()
  const canvas = page.locator('canvas')
  const frame = () =>
    canvas.evaluate((el) => {
      const buffer = document.createElement('canvas')
      buffer.width = buffer.height = 48
      const ctx = buffer.getContext('2d')
      ctx.drawImage(el, 0, 0, 48, 48)
      const data = ctx.getImageData(0, 0, 48, 48).data
      // A blank head under an override material may leave the shoulders visible.
      let filled = 0
      for (let y = 12; y < 29; y++)
        for (let x = 18; x < 30; x++) {
          const i = (y * 48 + x) * 4
          if (Math.abs(data[i] - data[0]) + Math.abs(data[i + 1] - data[1]) > 10) filled++
        }
      // Only sample above the collar when comparing hairless profiles.
      const mask = []
      for (let i = 0; i < 48 * 32 * 4; i += 4) mask.push(data[i] < 150)
      return { filled, mask, signature: buffer.toDataURL() }
    })
  assert.equal(await page.locator('h2').innerText(), 'Long face')
  assert.equal(await page.locator('[data-variant="2"]').getAttribute('aria-pressed'), 'true')
  assert.equal(await page.locator('output').innerText(), '90°')
  await page.locator('#hair').uncheck()
  await page.locator('#smile').fill('50')
  for (const id of ['man', 'woman', 'child', 'elder']) {
    await click('[data-id=' + id + ']')
    assert.equal(await page.locator('[data-variant="2"]').getAttribute('aria-pressed'), 'true')
    await click('[data-mode="silhouette"]')
    const masks = []
    for (const variant of [1, 3, 2]) {
      await click('[data-variant="' + variant + '"]')
      assert.equal(await page.locator('output').innerText(), '90°')
      assert.equal(await page.locator('#smile').inputValue(), '50')
      assert.ok(!(await page.locator('#hair').isChecked()))
      assert.equal(
        await page.locator('[data-mode="silhouette"]').getAttribute('aria-pressed'),
        'true',
      )
      const { mask, filled } = await frame()
      assert.ok(filled > 100, id + ' / ' + variant)
      for (const other of masks)
        assert.ok(mask.filter((v, i) => v !== other[i]).length > 10, id + ' / similar profiles')
      masks.push(mask)
    }
    const signatures = new Set()
    for (const mode of ['clay', 'silhouette', 'colour']) {
      await click('[data-mode=' + mode + ']')
      const { filled, signature } = await frame()
      assert.ok(filled > 100, id + ' / ' + mode + ' / ' + filled)
      signatures.add(signature)
    }
    assert.equal(signatures.size, 3)
  }
  await click('[data-yaw="0"]')
  const slider = page.locator('#smile')
  await slider.fill('0')
  const start = await frame()
  await slider.fill('100')
  assert.ok(start.signature !== (await frame()).signature)
  await slider.fill('0')
  assert.ok(start.signature === (await frame()).signature)
  await canvas.press('ArrowLeft')
  assert.equal(await page.locator('output').innerText(), '-10°')
  await click('#reset')
  assert.equal(await page.locator('output').innerText(), '-28°')
  await page.setViewportSize({ width: 375, height: 812 })
  for (const lang of ['en', 'zh-CN']) {
    assert.equal(await page.locator('html').getAttribute('lang'), lang)
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await click('#lang')
  }
  assert.deepEqual(errors, [])
})
