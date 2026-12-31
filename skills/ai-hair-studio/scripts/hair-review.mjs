import { parseArgs } from 'node:util'
import { access, mkdir, readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'

const presets = [
  ['front', 0],
  ['left', -90],
  ['right', 90],
  ['back', 180],
  ['temple-left', -65, 0, 1.65],
  ['temple-right', 65, 0, 1.65],
  ['crown', -140, 52],
  ['clay-back', 180, 0, 1, true],
  ['clay-side', 90, 0, 1, true],
].map(([id, yaw, pitch = 0, zoom = 1, clay = false]) => ({ id, yaw, pitch, zoom, clay }))

async function options() {
  const { values: args } = parseArgs({
    options: {
      url: { type: 'string' },
      before: { type: 'string' },
      views: { type: 'string' },
      out: { type: 'string' },
    },
  })
  if (!args.url || !args.out) throw Error('Require --url and --out')
  for (const value of [args.url, args.before]) {
    if (value === undefined) continue
    const url = new URL(value)
    if (
      url.protocol !== 'http:' ||
      !['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname) ||
      url.username ||
      url.password
    )
      throw Error('Use an HTTP loopback URL without credentials')
  }
  const views = args.views === undefined ? presets : JSON.parse(await readFile(args.views, 'utf8'))
  if (!Array.isArray(views) || !views.length) throw Error('Expected a non-empty view list')
  const names = new Set()
  for (const { id, yaw, pitch, zoom, clay } of views) {
    if (typeof id !== 'string' || !/^[a-z0-9_-]+$/.test(id) || names.has(id))
      throw Error('Invalid or duplicate view ID')
    names.add(id)
    if (![yaw, pitch, zoom].every(Number.isFinite) || zoom <= 0 || typeof clay !== 'boolean')
      throw Error('Invalid view: ' + id)
  }
  return { ...args, views }
}

async function capture(browser, url, views) {
  const page = await browser.newPage({
    viewport: { width: 900, height: 900 },
    deviceScaleFactor: 1,
    serviceWorkers: 'block',
  })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text())
  })
  const origin = new URL(url).origin
  await page.route('**/*', (route) =>
    new URL(route.request().url()).origin === origin ? route.continue() : route.abort(),
  )
  await page.goto(url)
  if (errors.length) throw Error(errors.join('\n'))
  const canvas = page.locator('canvas[data-hair-review]')
  const frames = []
  for (const view of views) {
    await page.evaluate(async (pose) => {
      if (typeof window.hairReview?.render !== 'function')
        throw Error('Missing window.hairReview.render')
      await window.hairReview.render(pose)
      await document.fonts.ready
      await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))
    }, view)
    const png = await canvas.screenshot({ timeout: 5000 })
    if (errors.length) throw Error(errors.join('\n'))
    frames.push(png)
  }
  await page.close()
  return frames
}

// Keep each pair adjacent. Use a fresh page so viewer styles cannot affect
// the contact sheet. Only the local canvas and the view ID appear in output.
async function sheet(browser, views, sets) {
  const page = await browser.newPage()
  const images = views.flatMap(({ id }, i) =>
    Object.entries(sets).map(([label, list]) => ({
      title: id + ' / ' + label,
      src: 'data:image/png;base64,' + list[i].toString('base64'),
    })),
  )
  await page.evaluate(
    async ({ images, paired }) => {
      document.body.style.cssText =
        'margin:0;background:#f6eddc;display:grid;grid-template-columns:repeat(' +
        (paired ? 4 : 3) +
        ',320px);width:max-content'
      let width, height
      for (const { title, src } of images) {
        const box = document.createElement('div')
        box.style.cssText = 'text-align:center;padding:12px;color:#593523;font:16px Georgia'
        const img = new Image()
        img.src = src
        await img.decode()
        width ??= img.naturalWidth
        height ??= img.naturalHeight
        if (width !== img.naturalWidth || height !== img.naturalHeight)
          throw Error('Mismatched canvas size: ' + title)
        const probe = document.createElement('canvas')
        const ctx = probe.getContext('2d')
        ctx.drawImage(img, 0, 0, probe.width, probe.height)
        const pixels = new Uint32Array(
          ctx.getImageData(0, 0, probe.width, probe.height).data.buffer,
        )
        if (pixels.every((pixel) => pixel === pixels[0])) throw Error('Solid frame: ' + title)
        img.style.cssText =
          'display:block;width:296px;height:296px;object-fit:contain;margin-bottom:6px'
        box.append(img, title)
        document.body.append(box)
      }
    },
    { images, paired: !!sets.before },
  )
  return page.locator('body').screenshot()
}

async function main() {
  let args, chromium
  try {
    args = await options()
  } catch (e) {
    console.error(e.message)
    return 2
  }
  try {
    ;({ chromium } = await import('playwright'))
    await access(chromium.executablePath())
  } catch (e) {
    console.error(e.message, 'Run npm ci and npx playwright install chromium')
    return 3
  }
  const { url, before, out, views } = args
  const browser = await chromium.launch({ channel: 'chromium', args: ['--use-angle=swiftshader'] })
  try {
    const sets = {}
    if (before) sets.before = await capture(browser, before, views)
    sets.current = await capture(browser, url, views)
    const png = await sheet(browser, views, sets)
    await mkdir(out)
    for (const [label, frames] of Object.entries(sets)) {
      for (const [i, view] of views.entries())
        await writeFile(join(out, label + '-' + view.id + '.png'), frames[i])
    }
    await writeFile(join(out, 'review.png'), png)
    await writeFile(join(out, 'views.json'), JSON.stringify(views, null, 2) + '\n')
    console.log(views.length, 'views per model in', out)
    return 0
  } finally {
    await browser.close()
  }
}
main().then(
  (code) => {
    process.exitCode = code
  },
  (err) => {
    console.error(err.message)
    process.exitCode = 1
  },
)
