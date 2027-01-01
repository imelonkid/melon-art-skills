// Two registered local GLBs. Keep both at export scale, even for a large height difference.
import { parseArgs } from 'node:util'
import { access, mkdir, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

function options() {
  const { values } = parseArgs({
    options: {
      left: { type: 'string' },
      right: { type: 'string' },
      out: { type: 'string' },
      pivot: { type: 'string', default: '0,0,0' },
      height: { type: 'string', default: '0.36' },
      view: { type: 'string', default: '-135,0' },
      'neck-base': { type: 'string' },
    },
  })
  const { left, right, out } = values
  if (!left || !right || !out) throw Error('Require --left A.glb --right B.glb --out NEW_DIRECTORY')
  const pivot = values.pivot.split(',').map((v) => v.trim() ? Number(v) : NaN)
  const height = Number(values.height)
  if (pivot.length !== 3 || !pivot.every(Number.isFinite) || !Number.isFinite(height) || height <= 0)
    throw Error('Use --pivot X,Y,Z and a positive --height in the same units as the models')
  const clay = [[0, 0], [32, -4], [70, 0], [90, 0], [-40, 3], [16, 23]]
  const focus = values.view.split(',').map((v) => v.trim() ? Number(v) : NaN)
  if (focus.length !== 2 || !focus.every(Number.isFinite) ||
      Math.abs(focus[0]) > 180 || Math.abs(focus[1]) > 90)
    throw Error('Use --view=YAW,PITCH in degrees, yaw ±180, pitch ±90')
  const ring = [0, -45, -90, -135, 180, 135, 90, 45].map(yaw => [yaw, 0])
  const camera = { ring, tilt: [[-35, 25], [-35, -25]], focus }
  const neckBase = values['neck-base'] === undefined ? null : Number(values['neck-base'])
  if (neckBase !== null && (!values['neck-base'].trim() || !Number.isFinite(neckBase) ||
      Math.abs(neckBase - pivot[1]) >= height / 2))
    throw Error('Use --neck-base=Y inside the vertical frame, in export units')
  return { left, right, out, views: { pivot, height, clay, silhouette: [clay[0], clay[3]], camera, neckBase } }
}

// Run in a page with no external network access. Keep paths and filenames out of the plates.
async function render({ pivot, height, clay, silhouette, camera: views, neckBase }) {
  const T = await import('three')
  const { rearTurns } = await import('/contour.mjs')
  const { GLTFLoader } = await import('/loaders/GLTFLoader.js')
  const manager = new T.LoadingManager()
  manager.setURLModifier((url) => {
    if (!url.startsWith('blob:') && !url.startsWith('data:')) throw Error('Embed GLB resources')
    return url
  })
  const width = 400, rows = 464
  const half = height / 2, side = half * width / rows
  const camera = new T.OrthographicCamera(-side, side, half, -half, height * .01, height * 6)
  camera.position.z = 3 * height
  const renderer = new T.WebGLRenderer({ antialias: true, alpha: true })
  renderer.setSize(width * 2, rows * 2)
  renderer.toneMapping = T.NeutralToneMapping
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.PCFShadowMap
  const scene = new T.Scene()
  const key = new T.DirectionalLight(0xfff8f2, 3.1)
  key.position.set(-1, 1, 1).multiplyScalar(height * 1.5)
  key.castShadow = true
  key.shadow.mapSize.set(2048, 2048)
  Object.assign(key.shadow.camera, {
    left: -height, right: height, top: height, bottom: -height, near: .01 * height, far: 5 * height,
  })
  key.shadow.camera.updateProjectionMatrix()
  key.shadow.normalBias = .001 * height
  key.shadow.intensity = .32
  const fill = new T.DirectionalLight(0xe7ecfc, .67)
  fill.position.set(4, 1, 3)
  const rim = new T.DirectionalLight(0xfff5e7, 2.25)
  rim.position.set(3, 2.8, -5)
  const turn = new T.Group()
  scene.add(turn, key, fill, rim, new T.HemisphereLight(0xf1f4ff, 0xd8c8b2, .85))
  const neutral = new T.MeshStandardMaterial({ color: 0xbebcb8, roughness: .88 })
  const flat = new T.MeshBasicMaterial({ color: 0x242522, toneMapped: false })
  const pair = []
  for (const file of document.querySelector('input').files) {
    const data = await file.arrayBuffer()
    if (new DataView(data).getUint32(0, true) !== 0x46546c67) throw Error('Expected a binary GLB')
    const { scene: root } = await new GLTFLoader(manager).parseAsync(data, '')
    root.traverse((object) => {
      if (object.isLight) object.visible = false
      if (object.isMesh) object.castShadow = object.receiveShadow = true
    })
    root.position.sub(new T.Vector3(...pivot))
    pair.push(root)
  }

  const checks = []
  // Only level cameras share a world-space horizontal cut. Leave the
  // complete bust visible even when the measurement excludes shoulders.
  const limit = neckBase === null ? rows : Math.round(rows * (.5 + (pivot[1] - neckBase) / height))
  function markEdge(ctx, pixels, x, y, yaw, model) {
    const fromLeft = yaw < 0
    const column = d => fromLeft ? d : width - 1 - d
    const edge = Array.from({ length: rows }, (_, row) => {
      for (let d = 0; d < width; d++) {
        if (pixels[4 * (row * width + column(d))] < 128) return d
      }
      return null
    })
    const sample = edge.slice(0, limit)
    const marks = rearTurns(sample)
    const clipped = sample[0] != null || (limit === rows && edge.at(-1) !== null) || sample.includes(0)
    checks.push({ model, yaw, clipped, limit, marks })
    if (neckBase !== null) {
      ctx.fillStyle = '#aa9f88'
      ctx.fillRect(x + (fromLeft ? 0 : width - 16), y + limit, 16, 2)
    }
    for (const mark of marks) {
      ctx.fillStyle = mark.kind === 'out' ? '#bd4c20' : '#167e83'
      ctx.beginPath()
      ctx.arc(x + column(mark.inset), y + mark.y, 5, 0, 2 * Math.PI)
      ctx.fill()
    }
  }
  function sheet(poses, outline, mode = '') {
    const paper = document.createElement('canvas')
    paper.width = 4 * width
    paper.height = (poses.length / 2) * rows
    const ctx = paper.getContext('2d')
    ctx.fillStyle = outline ? '#e6e2da' : '#393a38'
    ctx.fillRect(0, 0, paper.width, paper.height)
    ctx.font = 'italic 19px Georgia, serif'
    ctx.imageSmoothingQuality = 'high'
    scene.overrideMaterial = outline ? flat : neutral
    renderer.shadowMap.enabled = !outline
    for (const [i, [yaw, pitch]] of poses.entries()) {
      // Orbit angles describe the camera. Invert its transform on the model.
      turn.rotation.set(T.MathUtils.degToRad(pitch), -T.MathUtils.degToRad(yaw), 0, 'XYZ')
      const mirrored = mode === 'light' && i === 1
      key.position.x = (mirrored ? 1 : -1) * height * 1.5
      fill.position.x = mirrored ? -4 : 4
      rim.position.x = mirrored ? -3 : 3
      for (const [j, root] of pair.entries()) {
        const x = (2 * (i % 2) + j) * width, y = Math.floor(i / 2) * rows
        turn.add(root)
        renderer.render(scene, camera)
        turn.remove(root)
        ctx.drawImage(renderer.domElement, x, y, width, rows)
        const pixels = ctx.getImageData(x, y, width, rows).data
        if (!pixels.some((v, k) => v !== pixels[k % 4]))
          throw Error('Empty or solid frame. Check --pivot, --height and export visibility')
        const model = j ? 'B' : 'A'
        if (mode === 'check') markEdge(ctx, pixels, x, y, yaw, model)
        ctx.fillStyle = outline ? '#615541' : '#e5d3ae'
        ctx.fillText(model, x + 14, y + 26)
        if (mode) {
          const label = mode === 'light' ? (mirrored ? 'R' : 'L') : ''
          ctx.font = '14px sans-serif'
          ctx.fillText([yaw + '°', pitch ? pitch + '°' : '', label].filter(Boolean).join(' / '), x + 39, y + 25)
          ctx.font = 'italic 19px Georgia, serif'
        }
        ctx.fillStyle = outline ? '#9f9686' : '#222322'
        ctx.fillRect(x, y, j ? 1 : 3, rows)
        ctx.fillRect(x, y, width, 2)
      }
    }
    return paper.toDataURL('image/jpeg', .96).split(',')[1]
  }
  // Preserve the two original plates and their model-rotation metadata.
  const orbit = angles => angles.map(([a, b]) => [-a, -b])
  const rear = views.ring.filter(([a]) => Math.abs(a) === 90 || Math.abs(a) === 135)
  const images = {
    clay: sheet(orbit(clay), false),
    silhouette: sheet(orbit(silhouette), true),
    ring: sheet(views.ring, false, 'orbit'),
    outline: sheet(views.ring, true, 'orbit'),
    checks: sheet(rear, true, 'check'),
    tilt: sheet(views.tilt, false, 'orbit'),
    focus: sheet([views.focus, views.focus], false, 'light'),
  }
  return { images, checks }
}

function reviewSheet({ focus }) {
  return `# 头颈复查

填写 A、B 的身份、对照目的、画风依据、想保留的特征与目标镜头。每格记录通过、返工、证据不足或不适用，附机位和具体所见。先独立判断，再比较两者。头颅大形和面部体块各自通过后再推进细节。

| 项目 | A | B |
| --- | --- | --- |
| [无发剪影](outline.jpg) · 左右纯侧、两侧斜后、正后，从颅顶到颈根 | 待看 | 待看 |
| [环绕灰模](ring.jpg) · 后脑、耳根、颈侧与下颌的支撑 | 待看 | 待看 |
| [俯仰](tilt.jpg) · 颅深与颏底 | 待看 | 待看 |
| [指定机位](focus.jpg) · ${focus.join('°, ')}° 换光是否仍在 | 待看 | 待看 |
| [转折提示](checks.jpg) · 标记落在哪里，有没有遮挡或设计依据 | 待看 | 待看 |
| [面部体块](clay.jpg) · 眉弓、颧颊、上颌口周与下巴 | 待看 | 待看 |
| 五官、神态与审美、毛发与材质 · 按授权范围另附实际镜头 | 待看 | 待看 |

## 结论与保留项

写清可进入的阶段、返工范围和未验证项。用[正侧剪影](silhouette.jpg)复查辨识度。保留[机位与取样记录](views.json)以便复测。
`
}

async function run() {
  let args, chromium
  try {
    args = options()
  } catch (e) {
    console.error(e.message)
    return 2
  }
  const modules = ['build/three.module.js', 'build/three.core.js',
    'loaders/GLTFLoader.js', 'utils/BufferGeometryUtils.js']
  const files = new Map()
  files.set('http://pair.test/contour.mjs', fileURLToPath(new URL('./contour.mjs', import.meta.url)))
  try {
    ;({ chromium } = await import('playwright'))
    await access(chromium.executablePath())
    for (const name of modules) {
      const source = name.startsWith('build/') ? name : 'examples/jsm/' + name
      const path = fileURLToPath(new URL('../node_modules/three/' + source, import.meta.url))
      await access(path)
      files.set('http://pair.test/' + name, path)
    }
  } catch (e) {
    console.error(e.message, 'Run npm ci and npx playwright install chromium')
    return 3
  }
  const { left, right, out, views } = args
  const browser = await chromium.launch({ channel: 'chromium', args: ['--use-angle=swiftshader'] })
  try {
    const page = await browser.newPage({ serviceWorkers: 'block' })
    await page.route('**/*', (route) => {
      const url = route.request().url()
      if (url === 'http://pair.test/') return route.fulfill({
        contentType: 'text/html',
        body: '<script type="importmap">{"imports":{"three":"/build/three.module.js"}}</script><input type="file" multiple>',
      })
      const path = files.get(url)
      return path ? route.fulfill({ path, contentType: 'text/javascript' }) : route.abort()
    })
    await page.goto('http://pair.test/')
    await page.locator('input').setInputFiles([left, right])
    const { images, checks } = await page.evaluate(render, views)
    await mkdir(out)
    for (const [name, data] of Object.entries(images))
      await writeFile(join(out, name + '.jpg'), Buffer.from(data, 'base64'))
    const report = { ...views, checks, review: 'needs-visual-review' }
    await writeFile(join(out, 'views.json'), JSON.stringify(report, null, 2) + '\n')
    await writeFile(join(out, 'review.md'), reviewSheet(views.camera))
    console.log('Wrote seven plates, views.json and review.md in', out)
    console.log('Inspect the silhouettes and marked bends in context. Visual review required.')
    if (checks.some(c => c.clipped)) console.warn('Frame edge touched. Check --pivot and --height.')
    if (checks.some(c => !c.marks.length)) console.warn('No distinct turn in some views. Inspect framing and coverage.')
    return 0
  } finally {
    await browser.close()
  }
}

run().then(
  (status) => { process.exitCode = status },
  (err) => { console.error(err.message); process.exitCode = 1 },
)
