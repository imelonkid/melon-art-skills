import { readdir, readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { run } from './browser.mjs'

await run(['input', 'out'], async (page, { input, out }) => {
  const names = (await readdir(input)).filter((n) => n.endsWith('.png')).sort()
  if (!names.length) throw new Error('No PNG inputs')
  const frames = await Promise.all(
    names.map(async (name) => ({
      name,
      src: 'data:image/png;base64,' + (await readFile(join(input, name), 'base64')),
    })),
  )
  const png = await page.evaluate(async (frames) => {
    const canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d')
    const columns = Math.min(2, frames.length)
    let w, h, width, height
    for (const [i, { name, src }] of frames.entries()) {
      const im = new Image()
      im.src = src
      await im.decode()
      if (i === 0) {
        width = im.width
        height = im.height
        w = Math.round(width / 4)
        h = Math.round(im.height / 4)
        canvas.width = (w * 2 + 24) * columns
        canvas.height = (h + 38) * Math.ceil(frames.length / columns)
        ctx.fillStyle = '#f1efe7'
        ctx.fillRect(0, 0, canvas.width, canvas.height)
        ctx.font = '14px monospace'
        ctx.imageSmoothingQuality = 'high'
      }
      if (im.width !== width || im.height !== height) throw new Error('Mixed frame sizes: ' + name)
      const x = (i % columns) * (2 * w + 24) + 8,
        y = Math.floor(i / columns) * (h + 38) + 29
      ctx.fillStyle = '#263848'
      ctx.fillText(name, x, y - 8)
      ctx.drawImage(im, x, y, w, h)
      ctx.filter = 'grayscale(100%)'
      ctx.drawImage(im, x + w + 4, y, w, h)
      ctx.filter = 'none'
    }
    return canvas.toDataURL().split(',')[1]
  }, frames)
  if (!png) throw new Error('Sheet exceeds browser canvas capacity')
  await writeFile(out, Buffer.from(png, 'base64'), { flag: 'wx' })
  console.log(names.length, 'pairs in', out)
})
