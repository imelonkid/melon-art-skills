# 场景文件 API 参考（Scene API）

一个 Painted World 场景是一个完全自包含的纯脚本文件，给全局 `PW.scene` 赋值：不依赖任何外部图片、模型、字体或网络请求。建议从 [scene-template.js](scene-template.js) 复制起步。

坐标系：`x` 向右、`y` 向上、`z` 朝向观者；一座岛屿/场景的典型宽度约为 `20` 单位。

---

## 1. `PW.scene` 核心字段

| 字段 | 说明 |
| :--- | :--- |
| `title`, `alt` | 页面标题与无障碍描述（单句）。建议用单引号且内部不含撇号 |
| `loop` | 完整循环时长（秒），推荐 `14`–`20` |
| `radius`, `center` | 阴影贴图覆盖半径与中心点（默认 `radius: 13`, `center: [0,0,0]`） |
| `cam` | 固定机位 `{ eye, at, fov }` |
| `sun` | **指向太阳**的方向向量 |
| `skyDir` | 天空开阔方向（用于软阴影/环境光遮蔽，默认 `[0,1,0]`；面向墙面时可指向墙外） |
| `light` | `{ sun, shade, add, soft, skyR, lit }` 双色系光照参数 |
| `relief`, `lift` | 笔触厚涂浮雕感（默认 `0.2`）与低饱和色提亮（默认 `0.12`） |
| `plane`, `start` | 交互拾取平面 `{ o, n }` 与首次入场光环提示坐标 `start` |
| `build()` | 构建 3D 底模与笔触组，返回 `[{ b, castMesh, castStrokes, sky }]` |
| `glsl` | 顶点/变换反馈着色器代码，包含 `world(inout St s)` 与 `finish(inout St s, float lit, float sky)` |
| `hand` | 离线成片的手势路径，由 `PW.path([...])` 生成 |
| `sim()` | 返回 `{ step(dt, hand, t), state(), sound() }` 确定性物理仿真 |
| `audio` | 程序化自然音景 `{ layers, calls }` |

---

## 2. `build()` 与 `PW.Builder` / `PW.G` / `PW.kit`

为每个需要独立阴影属性或材质分组的图层创建一个 `new PW.Builder(seed)`，最终返回数组：

- `castMesh`（默认 `true`）：底模是否投射阴影（水面、雾层等透明/覆盖层设 `false`）。
- `castStrokes`（默认 `false`）：单个笔触是否投射阴影（草叶、垂藤等设 `true`）。
- `sky`（默认 `true`）：是否参与天空遮蔽计算。

### Builder 常用方法

| 方法 | 用途 |
| :--- | :--- |
| `b.paint(form, opts)` | 常规用法：同时生成底色（underpainting）与表层 3D 笔触 |
| `b.under(form, { col, mat, q, keep })` | 仅绘制底色网格（封住笔触间隙） |
| `b.cover(form, opts)` | 仅按表面积均匀铺设笔触 |
| `b.stroke({ p, n, t, c, len, wid, brush, bias, curve, face, mat, q })` | 手动安放单根精确笔触 |
| `b.vary(col, value, warmth)` | 对颜色做轻度明度与冷暖抖动 |
| `b.rng` | 确定性随机数发生器：`rng()`、`.range(a, b)`、`.gauss()`、`.pick(list)` |

### 笔刷编号（`PW.BRUSH`）与朝向（`face`）

- **笔刷（0–7）**：`0 broad`（宽刷）、`1 flat`（平刷）、`2 worn`（枯磨损）、`3 round`（圆笔）、`4 dab`（点彩）、`5 blade`（草叶尖）、`6 leaf`（叶片）、`7 dry`（干笔飞白）。
- **朝向（`face`）**：
  - `0`：贴合几何体表面（地面、石墙、水面）。
  - `1`：宽度始终面向相机（藤茎、落水、细枝）。
  - `2`：生根草叶（`p` 为根部、`t` 指向上、`n` 为倾斜方向、`curve` 为弯曲度）。

### 内置几何体（`PW.G`）与绘画习惯（`PW.kit`）

- **`PW.G`**：`ground(x0, x1, z0, z1, nx, nz, h)`、`sheet(nu, nv, fn)`、`box(sx, sy, sz, k)`、`ball(n, r, warp)`、`rock(rng, r, cuts, n)`、`tube(pts, r, sides)`，配合 `place`、`map`、`facet`、`join`、`out(g, center)`（强制法线朝外）。
- **`PW.kit`**：`island(rx, rz, seed, rough, cx, cz)`（自然手绘岛屿轮廓）、`grass(b, opts)`、`foliage(b, blobs, opts)`、`curve(pts)`、`near(curve, n)`。

---

## 3. `glsl` 着色器契约

`world` 与 `finish` 之间**必须保留 `//#FINISH` 分隔行**（阴影 Pass 仅编译该行之前的代码）：

```glsl
void world(inout St s) { }                        // 移动、旋转、通过 s.vis 渐隐/显现
//#FINISH
void finish(inout St s, float lit, float sky) { } // 在光照计算后微调颜色（如水面倒影）
```

- `St` 结构体：`p` 位置、`n` 法线、`t` 切向、`c` 颜色、`len` 长、`wid` 宽、`vis` 可见度（0–1）、`dry` 干笔飞白度、`seed` 笔触固有随机值（0–1）、`mat` 材质编号、`q` 自定义 `vec4` 数据、`under`（1 表示底色网格）。
- 内置函数：`is(s.mat, 2.)`、`turn(k)`（每循环整圈 `k` 次）、`vn(p)`、`fbm(p)`、`hash`、`rot(v, axis, angle)`。
- 如需为门后空间单独布光，可在 `glsl` 中定义 `#define RELIGHT` 并实现 `float relight(St s, float lit)`。

---

## 4. `sim()` 与 `audio` 契约

- `step(dt, hand, t)`：固定 `60Hz` 步进。`hand.p` 为拾取平面坐标，`hand.a` 为力度（0–1）。兼容页面与离线渲染请写 `const down = hand.down ?? hand.a > 0.5;`。**严禁使用 `Math.random()`**。
- `state()`：返回 `{ textures: { uTex: { w, h, data, nearest } }, uniforms: { ... } }`。`data` 为 `Float32Array`（每格 4 个 float）；列表类数据传 `nearest: true`，平滑场省略。
- `sound()`：返回 0–1 的控制信号字典，**必须包含 `open`（或 `clear`）** 表示揭晓进度（`test-pages.mjs` 依赖该信号验收交互揭晓与自动回归）。
- `audio`：
  - `layers`：持续滤波噪声层 `{ noise: 'brown'|'pink'|'white', type, f, q, pan, g: (s, t) => gain, fr: (s, t) => freq }`。
  - `calls`：定时自然声效 `[timeInLoop, voiceName, (s) => gain, pan]`。内置 10 种音色：`robin`、`wren`、`dove`、`cuckoo`、`gull`、`drip`、`plop`、`bell`、`frog`、`latch`。

---

## 5. 运行时播放句柄（`PW.play`）

调用 `const handle = PW.play(canvas, PW.scene, opts)` 返回标准生命周期控制句柄（支持展馆嵌入式托管）：

- `handle.pause()` / `handle.resume()`：暂停或恢复 `requestAnimationFrame` 与 `AudioContext`。
- `handle.setMuted(bool)` / `handle.isMuted()`：静音切换（首次触控前默认零 `AudioContext` 实例化）。
- `handle.resize()`：手动触发画布自适应重算（默认已挂载 `ResizeObserver`）。
- `handle.dispose({ loseContext })`：彻底释放所有 WebGL Buffer/VAO/Texture/Framebuffer/Program、断开 `ResizeObserver`、解绑指针监听并关闭 `AudioContext`。
- 同时内置 5 档自适应降级（`[[1,2],[0.8,2],[1,1],[0.7,1],[0.45,1]]`），低性能设备帧耗时超标时自动下调笔触密度与超采样倍率。
