import * as T from 'three'
import { study } from './model.mjs'
import { styles } from './scalp.mjs'

const canvas = document.querySelector('canvas')
const renderer = new T.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true })
renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
const scene = new T.Scene()
scene.background = new T.Color('#faf3e4')
const camera = new T.OrthographicCamera(-2, 2, 2, -2, 0.1, 25)
camera.position.z = 6
const sun = new T.DirectionalLight(0xfff0e1, 1.52)
sun.position.set(-3, 5, 4)
scene.add(sun, new T.HemisphereLight(0xfffaff, 0xf0d5c2, 2.18))
const clay = new T.MeshLambertMaterial({ color: 0xb2a596, side: T.DoubleSide })
const query = new URLSearchParams(location.search)
let style = query.get('style') || 'high',
  block = query.get('block') === '1'
if (!Object.hasOwn(styles, style)) throw new Error('Unknown style')
let model
const face = query.get('focus') === 'face'
const start = { yaw: face ? 0 : -32, pitch: 0, zoom: face ? 2.1 : 1, face, clay: false }
const view = { ...start }
function draw() {
  const w = canvas.clientWidth,
    h = canvas.clientHeight
  renderer.setSize(w, h, false)
  const half = Math.max(1.79, (1.64 * h) / w) / view.zoom
  camera.top = half
  camera.bottom = -half
  camera.left = (-half * w) / h
  camera.right = -camera.left
  camera.position.y = view.face ? -0.19 : 0.16 + 0.22 * (view.zoom - 1)
  camera.updateProjectionMatrix()
  model.rotation.set((view.pitch * Math.PI) / 180, (view.yaw * Math.PI) / 180, 0, 'XYZ')
  scene.overrideMaterial = view.clay ? clay : null
  renderer.render(scene, camera)
  document.querySelector('output').textContent = Math.round(view.yaw) + '°'
  for (const b of document.querySelectorAll('[data-style]'))
    b.setAttribute('aria-pressed', b.dataset.style === style)
  document.querySelector('#block').setAttribute('aria-pressed', block)
  document.querySelector('#face').setAttribute('aria-pressed', view.face)
  document.querySelector('#clay').setAttribute('aria-pressed', view.clay)
}
function replace() {
  if (model) {
    scene.remove(model)
    model.traverse((o) => {
      if (o.isMesh) {
        o.geometry.dispose()
        o.material.dispose()
      }
    })
  }
  model = study(style, block)
  scene.add(model)
  draw()
}
for (const b of document.querySelectorAll('[data-style]'))
  b.onclick = () => {
    style = b.dataset.style
    replace()
  }
for (const b of document.querySelectorAll('[data-yaw]'))
  b.onclick = () => {
    view.yaw = Number(b.dataset.yaw)
    view.pitch = 0
    draw()
  }
document.querySelector('#face').onclick = () => {
  view.face = !view.face
  view.zoom = view.face ? 2.1 : 1
  draw()
}
document.querySelector('#block').onclick = () => {
  block = !block
  replace()
}
document.querySelector('#clay').onclick = () => {
  view.clay = !view.clay
  draw()
}
document.querySelector('#reset').onclick = () => {
  Object.assign(view, start)
  draw()
}
canvas.onpointerdown = (e) => canvas.setPointerCapture(e.pointerId)
canvas.onpointermove = (e) => {
  if (!canvas.hasPointerCapture(e.pointerId)) return
  view.yaw = (view.yaw + e.movementX * 0.54) % 360
  view.pitch = T.MathUtils.clamp(view.pitch + e.movementY * 0.4, -65, 65)
  draw()
}
canvas.onwheel = (e) => {
  e.preventDefault()
  view.zoom = T.MathUtils.clamp(
    view.zoom * Math.exp(-0.001 * e.deltaY),
    0.72,
    view.face ? 3.4 : 2.1,
  )
  draw()
}
replace()
new ResizeObserver(draw).observe(canvas)
window.hairReview = {
  render(pose) {
    Object.assign(view, pose)
    draw()
  },
}
