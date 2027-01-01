import * as T from 'three'
import { expressionStudy } from './model.mjs'
import { portraits } from './portraits.mjs'
const notes = {
  man: [
    ['方阔', '方颌与厚颈', '侧看下颌角转入厚实的颈根。切换到「清瘦」，比较耳下到颏底的斜度。'],
    [
      'Square',
      'Jaw and neck',
      'Follow the jaw into the thick neck in profile. Switch to Lean and compare the slope from the ear to the chin.',
    ],
  ],
  man2: [
    ['清瘦', '长面与窄颏', '关掉头发，从正面看颧下如何收窄。转到侧面，留意鼻根至口唇的距离。'],
    [
      'Lean',
      'Long face',
      'Hide the hair and look at the taper below the cheeks. In profile, trace the distance from the nose bridge to the lips.',
    ],
  ],
  man3: [
    ['丰颊', '颊面与圆颏', '从斜前看饱满的面颊。切到剪影，与「方阔」比较下巴的弧度。'],
    [
      'Full',
      'Full cheeks',
      'View the full cheeks at an angle. In silhouette, compare the curve under the chin with Square.',
    ],
  ],
  woman: [
    [
      '修长',
      '卵形脸与修颈',
      '从颧部向下看，脸颊渐收。切到侧面，沿耳后看枕部过渡到细长后颈的弧线。',
    ],
    [
      'Oval',
      'Oval and nape',
      'Trace the taper below the cheeks. In profile, follow the curve behind the ear into the slender neck.',
    ],
  ],
  woman2: [
    [
      '圆润',
      '圆脸与丰颊',
      '从斜前看颊面到下巴的圆弧。拖动微笑滑块，观察嘴角和下眼睑如何一起抬升。',
    ],
    [
      'Round',
      'Full cheeks',
      'Observe the arc from cheek to chin. Increase the smile to see the mouth corners and lower lids lift together.',
    ],
  ],
  woman3: [
    ['宽颧', '颧弓与方颌', '从正面比较颧部和下颌角的宽度。转到斜前，观察两处转折之间的颊侧平面。'],
    [
      'Angular',
      'Cheek and jaw',
      'Compare the widths at the cheekbones and jaw. Turn slightly to see the plane of the cheek between them.',
    ],
  ],
  child: [
    ['圆颊', '圆颊与短颈', '关掉头发，先看饱满的后脑。顺着圆颊向下看，留意短下巴怎样转入颈前。'],
    [
      'Round',
      'Short neck',
      'Hide the hair to see the full back of the skull. Follow the round cheek into the short chin and neck.',
    ],
  ],
  child2: [
    ['高额', '高额与窄颊', '转到侧面看眼睛以上的空间，再从正面比较额头与两颊的宽度。'],
    [
      'Tall',
      'High forehead',
      'Check the space above the eyes in profile. From the front, compare the width of the forehead and cheeks.',
    ],
  ],
  child3: [
    ['宽颌', '短面与宽颌', '用灰模看鼻口到颏底的距离。稍微仰视，检查下巴两侧如何转向耳下。'],
    [
      'Broad',
      'Broad jaw',
      'In clay, trace the short span from nose to chin. View from below to see the jaw turn back toward the ears.',
    ],
  ],
  elder: [
    [
      '瘦长',
      '长面与颈势',
      '侧看耳根相对领口的位置，留意头颈前倾的走势。切换灰模看眶下到颧面的起伏。',
    ],
    [
      'Lean',
      'Forward lean',
      'In profile, compare the ear with the collar to see the forward lean. Switch to clay for the planes under the eyes.',
    ],
  ],
  elder2: [
    ['方阔', '方颌与颈根', '关闭头发，转到侧面看后颈的厚度。再从斜前看下颌角如何承接颧部。'],
    [
      'Square',
      'Square jaw',
      'Hide the hair to see the depth of the neck in profile. Turn toward the front to see the jaw below the cheekbone.',
    ],
  ],
  elder3: [
    ['圆润', '短面与圆颊', '用剪影比较鼻尖、嘴唇和圆颏。回到设色，留意微笑时眼角和颊部的变化。'],
    [
      'Round',
      'Short face',
      'Compare the nose, lips and chin in silhouette. Return to color to watch the eyes and cheeks move with a smile.',
    ],
  ],
}
const $ = (s) => document.querySelector(s)
const canvas = $('canvas')
const renderer = new T.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true })
const camera = new T.OrthographicCamera(-1, 1, 1, -1, 1, 1200)
camera.position.z = 720
const scene = new T.Scene()
scene.background = new T.Color(0xf1e4ca)
const key = new T.DirectionalLight(0xffefd9, 1.94)
key.position.set(-3, 5, 4)
scene.add(key, new T.HemisphereLight(0xfffbf5, 0xefd5be, 2.12))
const clay = new T.MeshLambertMaterial({ color: 0xbfb6a8, side: T.DoubleSide })
const silhouette = new T.MeshBasicMaterial({ color: 0x433630, side: T.DoubleSide })
const params = new URLSearchParams(location.search)
const ids = Object.keys(portraits)
let id = ids.includes(params.get('id')) ? params.get('id') : 'man'
const groupIds = (group) => ids.filter((key) => portraits[key].group === group)
const variants = document.querySelectorAll('[data-variant]')
let english = params.get('lang') === 'en'
const initial = { yaw: -28, pitch: 0, zoom: 1 }
const view = { ...initial }
if (params.get('view') === 'profile') view.yaw = 90
let mode = 'colour',
  model
for (const el of document.querySelectorAll('[data-en]')) el.dataset.zh = el.textContent
function captions() {
  document.documentElement.lang = english ? 'en' : 'zh-CN'
  for (const el of document.querySelectorAll('[data-en]'))
    el.textContent = english ? el.dataset.en : el.dataset.zh
  $('#lang').textContent = english ? '中文' : 'EN'
  const group = portraits[id].group
  const members = groupIds(group)
  for (const el of document.querySelectorAll('[data-id]'))
    el.setAttribute('aria-pressed', el.dataset.id === group)
  variants.forEach((el, i) => {
    el.textContent = notes[members[i]][Number(english)][0]
    el.setAttribute('aria-pressed', members[i] === id)
  })
  const [, name, description] = notes[id][Number(english)]
  $('#folio').textContent = String(ids.indexOf(id) + 1).padStart(2, '0') + ' / ' + ids.length
  $('h2').textContent = name
  $('p').textContent = description
}
function draw() {
  const w = canvas.clientWidth,
    h = canvas.clientHeight
  const size = Math.min(devicePixelRatio + 0.5, 2, 2100 / Math.max(w, h))
  if (canvas.width !== Math.floor(size * w) || canvas.height !== Math.floor(size * h))
    renderer.setSize(w * size, h * size, false)
  const half = Math.max(209, (145 * h) / w) / view.zoom
  camera.top = half
  camera.bottom = -half
  camera.left = (-half * w) / h
  camera.right = -camera.left
  camera.position.y = 87 + 22 * (view.zoom - 1)
  camera.updateProjectionMatrix()
  model.rotation.set((view.pitch * Math.PI) / 180, (view.yaw * Math.PI) / 180, 0, 'XYZ')
  model.position
    .copy(new T.Vector3(0, -105, 12).applyEuler(model.rotation))
    .add(new T.Vector3(0, 105, -12))
  model.getObjectByName('Ink').visible = mode === 'colour'
  model.getObjectByName('Hair').visible = $('#hair').checked
  scene.overrideMaterial = mode === 'clay' ? clay : mode === 'silhouette' ? silhouette : null
  renderer.render(scene, camera)
  $('output').textContent = Math.round(view.yaw) + '°'
  for (const el of document.querySelectorAll('[data-mode]'))
    el.setAttribute('aria-pressed', el.dataset.mode === mode)
}
function build() {
  if (model) {
    scene.remove(model)
    for (const part of model.children) {
      part.geometry.dispose()
      part.material.dispose()
    }
  }
  model = expressionStudy(id)
  scene.add(model)
  express()
}
function express() {
  for (const name of ['Head', 'Ink'])
    model.getObjectByName(name).morphTargetInfluences[0] = Number($('#smile').value) / 100
  draw()
}
function select(group, index) {
  const next = groupIds(group)[index]
  if (next === id) return
  id = next
  captions()
  build()
}
for (const b of document.querySelectorAll('[data-id]'))
  b.onclick = () => select(b.dataset.id, groupIds(portraits[id].group).indexOf(id))
variants.forEach((b, i) => {
  b.onclick = () => select(portraits[id].group, i)
})
for (const b of document.querySelectorAll('[data-mode]'))
  b.onclick = () => {
    mode = b.dataset.mode
    draw()
  }
for (const b of document.querySelectorAll('[data-yaw]'))
  b.onclick = () => {
    view.yaw = Number(b.dataset.yaw)
    view.pitch = 0
    draw()
  }
$('#hair').onchange = draw
$('#smile').oninput = express
$('#lang').onclick = () => {
  english = !english
  captions()
}
$('#reset').onclick = () => {
  Object.assign(view, initial)
  draw()
}
$('#under').onclick = () => {
  view.yaw = -17
  view.pitch = -24
  draw()
}
function zoom(amount) {
  view.zoom = T.MathUtils.clamp(view.zoom * amount, 0.76, 2.2)
  draw()
}
$('#in').onclick = () => zoom(1.19)
$('#out').onclick = () => zoom(1 / 1.19)
canvas.onwheel = (e) => {
  e.preventDefault()
  zoom(Math.exp(-e.deltaY * 0.001))
}
canvas.onpointerdown = (e) => canvas.setPointerCapture(e.pointerId)
function turn(dx, dy) {
  view.yaw = ((view.yaw + dx + 540) % 360) - 180
  view.pitch = T.MathUtils.clamp(view.pitch + dy, -60, 60)
  draw()
}
canvas.onpointermove = (e) => {
  if (canvas.hasPointerCapture(e.pointerId)) turn(e.movementX * 0.52, e.movementY * 0.42)
}
canvas.onkeydown = (e) => {
  const delta = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowDown: [0, 10], ArrowUp: [0, -10] }[
    e.key
  ]
  if (delta) {
    e.preventDefault()
    turn(...delta)
  }
}
captions()
build()
new ResizeObserver(draw).observe(canvas)
