---
name: ai-painted-studio
description: 纯代码 WebGL2 3D 立体笔触画作工作流（基于 MIT 协议 Painted World 引擎增强版）：从四行概念与单手手势出发，用真实 3D 笔触在 #F1EADB 素纸上构筑可交互的活画卷，支持离线 60fps 无缝循环 1080x1080 MP4 成片与程序化自然音景（WAV→AAC 192k）渲染、16:9 展馆封面导出、单文件零依赖离线 HTML 打包以及自动化指针交互与零网络回归测试。适用于创作油画/水粉质感 3D 笔触微缩景观、单手势揭晓交互画作或纯代码无素材循环艺术短片。不用于 AI 静态单图/三视图生成（改用 ai-image-studio）、AI 多镜头影片剪辑（改用 ai-video-studio）、2.5D 单图重打光（改用 ai-relight-studio）、Live2D 角色拆件（改用 ai-live2d-studio）或将作品组件化上架展馆（改用 exhibit-publish）。
---

# ai-painted-studio（纯代码 3D 笔触交互画作工作流）

> [!IMPORTANT]
> **最高优先级红线（始终生效）**：
> 1. **项目目录严格隔离**：严禁将任何特定作品的场景文件（`scenes/*.js`）、渲染静帧、成片（`.mp4`）、封面图或交付 HTML 写入本 Skill 目录；所有作品产出必须落在独立的 `<painted_project_dir>` 内。
> 2. **纯代码零外部素材**：场景全部由 WebGL2 3D 笔触与程序化 Web Audio 声景生成，严禁引入外部图片、下载模型、AI 生图或在线 CDN 请求。
> 3. **先看图再动效（强制视觉闭环）**：绝不能只看代码就宣称完工。必须先渲染开场与揭晓两张静帧（`--still 0,9`），**真实打开图像**对照 [guides/review-checklist.md](guides/review-checklist.md) 逐轮迭代至画面成立，再进入接触表与成片渲染。
> 4. **触控前静默、物理驱动、精确循环**：互动网页在首次指针触控前严禁创建 `AudioContext`；揭晓与回归必须由材质物理驱动而非透明度淡入淡出；所有待机循环使用整数 `turn(k)` 且仿真禁止 `Math.random()`。
> 5. **视觉四律不可破**：① 3D 笔触即实体（每笔单一纯色，不做全屏滤镜）；② 暖亮冷暗双色系（无死黑、无脏灰）；③ `#F1EADB` 无框素纸留白（无天空、无画框、无暗角，岛屿以笔锋自然收边）；④ 材质回应而非 UI 控件。

基于 MIT 开源的 [Painted World](THIRD_PARTY_NOTICES.md) 方法论与增强版 WebGL2 引擎（保留离线 `PW.Film` + `PW.renderSound` 渲染管线，并内置 `dispose()` / `pause()` / `resume()` / `ResizeObserver` 容器自适应与 5 档 FPS 自动降级），以「**四行概念定调 → 静帧多轮视觉打磨 → 接触表与首尾缝检验 → 60fps 有声循环成片 → 单文件离线页与自动化回归 → 展馆无损移交**」六步闭环，交付可直接把玩、可循环放映、亦可平滑上架数字展馆的纯代码 3D 笔触艺术作品。

---

## 1. 环境准备与标准项目目录

### 环境前置
- 需要本机安装 **Node 20+**、**Google Chrome / Chromium** 与 **FFmpeg / FFprobe**（若 Chrome 位于非常规路径，通过环境变量 `CHROME=/path/to/chrome` 指定）。
- 首次使用渲染或自动化测试脚本前，在本技能 `scripts/` 目录执行一次依赖安装：
  ```bash
  cd <skill_dir>/scripts && npm install
  ```

### 标准作品项目目录（独立隔离）
```text
<painted_project_dir>/
├── scenes/
│   └── <slug>.js             # 唯一核心场景脚本（复制自 guides/scene-template.js）
└── output/
    ├── still-0.png           # 开场静帧（1080x1080）
    ├── still-9.png           # 揭晓静帧（1080x1080）
    ├── <slug>-sheet.png      # 全循环接触表（默认 12 帧）
    ├── <slug>.mp4            # 1080x1080 60fps H.264 + AAC 192k 无缝循环成片
    ├── <slug>-cover-16x9.png # 1280x720 16:9 居中素纸封面（供展馆/分享）
    └── <slug>.html           # 零网络单文件离线互动网页
```

---

## 2. 按需查阅的参考指南

| 阶段 | 参考文档 |
| :--- | :--- |
| 四行概念、材质手势、色彩光影、笔触预算与循环声景 | [guides/painting-and-motion.md](guides/painting-and-motion.md) |
| `PW.scene` 全字段、`Builder` / `G` / `kit` / `glsl` / `sim` / `PW.play` 句柄 | [guides/scene-api.md](guides/scene-api.md) |
| 可直接运行与复制的完整模板场景（The Buried Floor） | [guides/scene-template.js](guides/scene-template.js) |
| 三视角看图法、硬门禁清单、画面病症速查与七维评分 | [guides/review-checklist.md](guides/review-checklist.md) |

---

## 3. 分阶段生产与 QA 闭环 SOP

### Phase 1：四行概念立项（先写概念，再写代码）
在编写任何场景代码前，先向用户明确并固定四行概念：
- **Place（场景）**：何地、何季、何时；
- **Gesture（手势）**：单手的一个自然动词（如拂开沙、拉开潮、拨开藤、推散雾）；
- **Reveal（揭晓）**：初始画面未承诺、但合情合理的意外发现；
- **Return（回归）**：松手后令世界自然复原的物理原因。

**一句话惊喜测试**：能否用一句话讲清并在后半句制造惊喜？（例：「退开潮水，通往礼拜堂的古道浮现」通过；「滑动鼠标长出花朵」不通过）。并对照 [guides/painting-and-motion.md](guides/painting-and-motion.md) 做 10 分预检（< 8 分重定创意）。

### Phase 2：编写场景与静帧多轮打磨（强制视觉验收点）
1. 将 `<skill_dir>/guides/scene-template.js` 复制到 `<painted_project_dir>/scenes/<slug>.js`，按「岛屿轮廓 → 大块剪影 → 单一主光 → 材质笔触 → 少量点睛」顺序构建。
2. 渲染开场（`0s`）与揭晓（`9s`）两张高清静帧：
   ```bash
   node <skill_dir>/scripts/render.mjs \
     --scene <painted_project_dir>/scenes/<slug>.js \
     --still 0,9 \
     --out <painted_project_dir>/output
   ```
3. **必须真实打开两张 PNG 图像**，按 [guides/review-checklist.md](guides/review-checklist.md) 的「全图 / 100px 缩略图 / 400px 局部裁切」三视角审查，每次锁定**最弱的一项**修改并重渲（通常需要 3–10 轮）。用户在线时，展示双静帧获得认可后再进入下一阶段。

### Phase 3：接触表低成本验动态（Contact Sheet）
生成全循环 12 帧低清拼图，低成本排查甩鞭、闪烁、穿模、齐刷刷倒放等问题：
```bash
node <skill_dir>/scripts/sheet.mjs \
  --scene <painted_project_dir>/scenes/<slug>.js \
  --count 12 \
  --out <painted_project_dir>/output
```
打开 `<slug>-sheet.png` 确认揭晓分阶段到来、回归慢于手势且具有自然推进方向。

### Phase 4：循环接缝预检、60fps 有声成片渲染与量化质检
1. **先跑原始帧接缝预检（数秒完成）**，确认首尾完全闭合后再渲染长视频：
   ```bash
   node <skill_dir>/scripts/render.mjs \
     --scene <painted_project_dir>/scenes/<slug>.js \
     --seam
   ```
2. **渲染 1080×1080 60fps H.264 + AAC 192k 程序化自然声景成片**：
   ```bash
   node <skill_dir>/scripts/render.mjs \
     --scene <painted_project_dir>/scenes/<slug>.js \
     --film \
     --out <painted_project_dir>/output
   ```
3. **量化成片质检**（校验格式、循环接缝、单帧异常跳变、黑帧与音频响度峰值）：
   ```bash
   node <skill_dir>/scripts/check.mjs <painted_project_dir>/output/<slug>.mp4
   ```
   凡出现 `LOOK` 标记的指标，必须定位对应时间点排查修复，不得放宽阈值。

### Phase 5：单文件离线页打包、16:9 封面导出与自动化交互回归
1. **打包零依赖单文件离线 HTML**（支持双击 `file://` 直接把玩，零 CORS 报错）：
   ```bash
   node <skill_dir>/scripts/build.mjs \
     --scene <painted_project_dir>/scenes/<slug>.js \
     --out <painted_project_dir>/output/<slug>.html
   ```
2. **导出 1280×720 16:9 居中素纸封面图**（用于香蕉厨房数字展馆卡片与社交分享海报）：
   ```bash
   node <skill_dir>/scripts/render.mjs \
     --scene <painted_project_dir>/scenes/<slug>.js \
     --cover16x9 \
     --at 9 \
     --out <painted_project_dir>/output
   ```
3. **运行自动化真指针回归测试**（校验触控前零 `AudioContext`、真实拖拽触发 `open/clear` 揭晓与松手回归、触控后发声、零外网请求、零控制台报错与实测 FPS）：
   ```bash
   node <skill_dir>/scripts/test-pages.mjs \
     --html <painted_project_dir>/output/<slug>.html
   ```

---

## 4. 移交香蕉厨房数字展馆（`exhibit-init` / `exhibit-publish`）

若需将已验收的 3D 笔触作品作为独立互动展品上架香蕉厨房数字展馆，移交 `exhibit-init` 与 `exhibit-publish` 时请确认以下 4 项契约已就绪：

1. **资源与生命周期回收**：本技能 `engine/player.js` 的 `PW.play(canvas, scene, opts)` 已原生返回 `{ pause, resume, setMuted, isMuted, resize, dispose }` 句柄；封装 Vue/Web Component 舞台时在 `onBeforeUnmount` 中调用 `handle.dispose({ loseContext: true })`，并监听页面可见性或弹窗切换调用 `pause()` / `resume()`。
2. **容器自适应**：引擎内置 `ResizeObserver` 自动跟随画布容器重算分辨率（360–1080px）并支持 5 档 FPS 自动降级；外层 Stage 容器使用 `width: 100%; height: 100%; background: #F1EADB;` 贴合展馆画框，不锁死 `100vw/100vh`。
3. **16:9 展馆封面**：使用 Phase 5 `--cover16x9` 生成的 `1280×720` 素纸居中封面图（建议转 WebP 控体积）作为 `exhibit.json` 正式封面，确保只读 CORS 兼容分享海报绘制。
4. **宿主双语同步（`SET_LOCALE`）**：嵌入模式下由宿主 `INIT` / `SET_LOCALE` 统一控制中英文标题、副标题与轻提示文案，不在画布内渲染额外语言切换按钮。

---

## 5. 交付前自检清单

- [ ] 作品源码与全部产出均隔离在 `<painted_project_dir>` 内，Skill 目录纯净无残留。
- [ ] 已真实目视审查 `still-0.png`、`still-9.png` 与 `<slug>-sheet.png`，满足视觉四律与四行概念。
- [ ] `render.mjs --seam` 通过，`check.mjs` 无未解释的 `LOOK` 项。
- [ ] `test-pages.mjs` 全部通过（触控前静默、揭晓与回归达标、零网络请求、零报错）。
- [ ] 单文件 `<slug>.html`、循环成片 `<slug>.mp4`、双静帧及（如需上架展馆）`<slug>-cover-16x9.png` 均已就位；交付时附上一句话说明手势揭晓内容与诚实自评。
