import { parseArgs } from 'node:util'
import { access } from 'node:fs/promises'

export async function run(options, action) {
  let args
  try {
    const { values } = parseArgs({
      options: Object.fromEntries(options.map((k) => [k, { type: 'string' }])),
    })
    if (options.some((k) => !values[k])) throw new Error('missing argument')
    if (values.url && !['127.0.0.1', 'localhost', '[::1]'].includes(new URL(values.url).hostname))
      throw new Error('expected loopback server')
    args = values
  } catch (err) {
    console.error(err.message, options.map((k) => '--' + k + ' <value>').join(' '))
    process.exitCode = 2
    return
  }
  let chromium
  try {
    chromium = (await import('playwright')).chromium
    await access(chromium.executablePath())
  } catch (err) {
    console.error(err.message, 'Run npm ci and npx playwright install chromium.')
    process.exitCode = 3
    return
  }
  let browser
  try {
    browser = await chromium.launch({ channel: 'chromium', args: ['--use-angle=swiftshader'] })
    const page = await browser.newPage({
      viewport: { width: 1280, height: 960 },
      deviceScaleFactor: 1,
      serviceWorkers: 'block',
    })
    const errors = []
    page.on('pageerror', (err) => errors.push(err.message))
    page.on('console', (msg) => {
      if (msg.type() === 'error') errors.push(msg.text())
    })
    await page.addInitScript(() => {
      window.addEventListener('webglcontextlost', () => console.error('WebGL context lost'), true)
    })
    await action(page, args, () => {
      if (errors.length) throw new Error(errors.join('\n'))
    })
  } catch (err) {
    console.error(err.message)
    process.exitCode = 1
  } finally {
    await browser?.close()
  }
}
