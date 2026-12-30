import { mkdir, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { run } from './browser.mjs'

await run(['url', 'out'], async (page, { url, out }, check) => {
  const origin = new URL(url).origin
  await page.route('**/*', (route) =>
    new URL(route.request().url()).origin === origin ? route.continue() : route.abort(),
  )
  await page.goto(url)
  check()
  const views = await page.evaluate(() => window.diorama?.views)
  if (!Array.isArray(views) || !views.length) throw new Error('Expected window.diorama.views')
  const names = new Set()
  for (const { name } of views) {
    if (typeof name !== 'string' || !/^[a-z0-9_-]+$/.test(name) || names.has(name))
      throw new Error('Invalid or duplicate view name: ' + name)
    names.add(name)
  }
  await mkdir(out)
  for (const view of views) {
    await page.evaluate(async (v) => {
      await window.diorama.render(v)
      await document.fonts.ready
      await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))
    }, view)
    check()
    await page.screenshot({ path: join(out, view.name + '.png') })
    check()
  }
  await writeFile(join(out, 'views.json'), JSON.stringify(views, null, 2) + '\n')
  console.log(views.length, 'views in', out)
})
