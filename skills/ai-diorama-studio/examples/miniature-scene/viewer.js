import * as T from 'three'
import { cape } from './cape.js'
import { mesa } from './mesa.js'

const models = { cape: cape(), mesa: mesa() }
const canvas = document.querySelector('canvas')
const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true })
renderer.shadowMap.enabled = true
renderer.shadowMap.type = T.PCFSoftShadowMap
const world = new T.Scene()
const camera = new T.OrthographicCamera(-1, 1, 1, -1, 0.1, 100)
const sky = new T.HemisphereLight(0xfff9ef, 0xffddd0)
const key = new T.DirectionalLight(0xffeed2)
key.position.set(-5, 10, 5)
key.castShadow = true
key.shadow.mapSize.set(2048, 2048)
Object.assign(key.shadow.camera, { left: -7, right: 7, bottom: -7, top: 7, near: 0.1, far: 28 })
key.shadow.normalBias = 0.014
key.shadow.bias = -0.00018
const rim = new T.DirectionalLight(0xffdda1, 1)
rim.position.set(3, 4, -6)
const glow = new T.PointLight(0xff8b22, 0, 3)
const porch = new T.PointLight(0xffad4a, 0, 2)
world.add(glow, porch)
world.add(sky, key, rim, ...Object.values(models))

// Soft grounding independent of the key light's cast shadows.
const tex = document.createElement('canvas')
tex.width = tex.height = 256
const ctx = tex.getContext('2d')
const shade = ctx.createRadialGradient(128, 128, 0, 128, 128, 128)
shade.addColorStop(0, '#271720a8')
shade.addColorStop(0.64, '#27172050')
shade.addColorStop(1, '#27172000')
ctx.fillStyle = shade
ctx.fillRect(0, 0, 256, 256)
const base = new T.Mesh(
  new T.PlaneGeometry(13, 10),
  new T.MeshBasicMaterial({ map: new T.CanvasTexture(tex), transparent: true, depthWrite: false }),
)
base.rotation.x = -Math.PI / 2
base.position.y = -0.96
world.add(base)
const clay = new T.MeshStandardMaterial({ color: 0xe5c9a3, flatShading: true })
const mask = new T.MeshBasicMaterial({ color: 0xffc155 })
const inspector = document.querySelector('select')
inspector.onchange = () => render({ mode: inspector.value })
const black = new T.MeshBasicMaterial({ color: 0 })
const state = { scene: 'cape', light: 'day', angle: 32, mode: 'beauty' }
function render(update = {}) {
  const { scene: nextScene, light: nextLight, angle: nextAngle, mode: nextMode } = update
  state.scene = nextScene ?? state.scene
  state.light = nextLight ?? state.light
  state.angle = nextAngle ?? state.angle
  state.mode = nextMode ?? state.mode
  const { scene, light, angle, mode } = state
  const night = light === 'night'
  const ratio = innerWidth / innerHeight
  const half = Math.max(innerHeight < 540 ? 14 : 12.1, 12 / ratio) / 2
  if (canvas.clientWidth !== innerWidth || canvas.clientHeight !== innerHeight) {
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
    renderer.setSize(innerWidth, innerHeight)
  }
  Object.assign(camera, { left: -half * ratio, right: half * ratio, top: half, bottom: -half })
  camera.updateProjectionMatrix()
  const a = (angle * Math.PI) / 180
  const centre = scene === 'cape' ? 1.98 : 1.65
  camera.position.set(Math.sin(a) * 17, centre + 9.6, Math.cos(a) * 17)
  camera.lookAt(0, centre, 0)
  sky.color.set(night ? 0x99bbff : 0xfff9ef)
  sky.groundColor.set(night ? 0x945e88 : 0xffddd0)
  sky.intensity = night ? 0.68 : 1.53
  key.color.set(night ? 0x91bbff : 0xffeed2)
  key.intensity = night ? 1.17 : 2.35
  rim.color.set(night ? 0x91b9ff : 0xffdda1)
  rim.intensity = night ? 1.32 : 0.92
  const lit = night && (mode === 'beauty' || mode === 'unshadowed')
  glow.position.set(...(scene === 'cape' ? [-1.32, 5.34, -0.08] : [1.94, 2.92, 0.98]))
  porch.position.set(0.86, 1.99, 0.12)
  glow.intensity = lit ? 2.3 : 0
  porch.intensity = lit && scene === 'cape' ? 1.5 : 0
  for (const [id, model] of Object.entries(models)) {
    model.visible = id === scene
    for (const mesh of model.children) {
      const mat = (mesh.userData.original ??= mesh.material)
      mat.emissive.set(mat.userData.lamp && night ? 0xff9f23 : 0)
      mesh.material =
        mode === 'clay' ? clay : mode === 'emission' ? (mat.userData.lamp ? mask : black) : mat
      mesh.castShadow = mode !== 'unshadowed'
    }
  }
  base.visible = mode !== 'emission' && mode !== 'unshadowed'
  inspector.value = mode
  document.body.dataset.light = light
  document.querySelector('span').textContent = scene === 'cape' ? '01' : '02'
  document.querySelector('h1').textContent =
    scene === 'cape' ? 'The Lantern Cape' : 'The Ochre Observatory'
  document.querySelector('#time').textContent = night ? 'Day' : 'Night'
  for (const b of document.querySelectorAll('button[data-scene]'))
    b.setAttribute('aria-pressed', b.dataset.scene === scene)
  renderer.render(world, camera)
}
for (const b of document.querySelectorAll('button[data-scene]'))
  b.onclick = () => render({ scene: b.dataset.scene })
document.querySelector('#time').onclick = () =>
  render({ light: state.light === 'night' ? 'day' : 'night' })
document.querySelector('#orbit').onclick = () => render({ angle: state.angle + 90 })
document.querySelector('#reset').onclick = () => render({ angle: 32, light: 'day', mode: 'beauty' })
let start
canvas.onpointerdown = (e) => {
  canvas.setPointerCapture(e.pointerId)
  start = { x: e.clientX, angle: state.angle }
}
canvas.onpointermove = (e) => {
  if (canvas.hasPointerCapture(e.pointerId)) render({ angle: start.angle - (e.clientX - start.x) * 0.4 })
}
window.onresize = () => render()
render()
// The capture driver takes a fresh frame after each state is applied.
const views = Object.keys(models).flatMap((scene) =>
  [
    ['front', 32, 'day', 'beauty'],
    ['reverse', 212, 'day', 'beauty'],
    ['night', 32, 'night', 'beauty'],
    ['clay', 32, 'day', 'clay'],
    ['unshadowed', 32, 'day', 'unshadowed'],
    ['emission', 32, 'night', 'emission'],
  ].map(([name, angle, light, mode]) => ({ name: scene + '-' + name, scene, angle, light, mode })),
)
window.diorama = { render, state, views }
