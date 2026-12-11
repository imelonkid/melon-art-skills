---
name: ai-relight-studio
description: 2.5D 实时重打光与动态阴影工作流：从单张柔和漫射底图（Albedo）出发，1:1 像素对齐提取深度图（Depth）与切线空间法线图（Normal），并生成内置 64 步屏幕空间光线步进 + IGN 抗锯齿抖动、法线 X/Y 轴向翻转校验、4 通道切换与 1:1 拉帘比对台的 WebGL 交互页。适用于制作网页互动提灯/点光源打光展品、场景光影预演或 2.5D 立体浮雕阴影实验。不用于独立单图生成（改用 ai-image-studio）、多镜头影片生产（改用 ai-video-studio）、Live2D 角色拆件（改用 ai-live2d-studio）或将作品组件化上架展馆（改用 exhibit-publish）。
---

# ai-relight-studio（2.5D 实时重打光工作流）

> [!IMPORTANT]
> **最高优先级红线（始终生效）**：
> 1. **项目目录严格隔离**：严禁将任何特定场景的贴图（`maps/`）、提示词清单（`prompts.md` / `prompts.json`）、配置文件（`relight.json`）或交付网页（`output/`）写入 Skill 目录或公共脚本目录，所有产出一律落在独立的 `<relight_project_dir>` 内。
> 2. **先出平光无阴影 Albedo，再提通道**：第一张底图（Albedo 固有色）必须为全方位柔和漫射光（flat shadowless diffuse illumination），具备清晰的前/中/后三层纵深且无死黑定向阴影；自带强光影的精修图严禁直接进入通道提取。
> 3. **1:1 像素对齐硬卡点**：提取 Depth 与 Normal 时必须以定稿 Albedo 为参考图输入，生成后必须在拉帘对比模式下核对前景、中景、背景轮廓 1:1 像素重合，凡有偏移必须重出。
> 4. **IGN 抗锯齿与法线轴向校验**：WebGL 默认启用 64 步光线步进 + Interleaved Gradient Noise（IGN）抖动消除阶梯锯齿；交付前必须用鼠标绕前景物体打光测试，若左右/上下受光反向，用 `uFlipX` / `uFlipY` 实时校准。
> 5. **离线单文件必加 `--inline` 防 CORS**：直接双击 `file://` 打开外部贴图模式会触发浏览器 WebGL 跨域拦截；交付离线单文件 HTML 时必须运行 `build_relight_viewer.py --inline` 将三张贴图编码为 Base64 Data URI 内联。

通过「**柔和漫射 Albedo 底图 → 1:1 像素对齐 Depth / Normal 通道提取 → WebGL 屏幕空间光线步进 + IGN 软半影渲染**」三步闭环，把一张静态 2D 插画或写实场景转化为可在浏览器中随鼠标实时打光、投射立体动态阴影的 2.5D 交互展品。

---

## 1. 标准项目目录结构与脚本入口

每个 2.5D 重打光场景必须独立存放于用户指定的 `<relight_project_dir>` 中：

```text
<relight_project_dir>/
├── relight.json              # 项目元信息与 WebGL 交互页默认参数（IGN、法线轴向、默认色温与 Z 高度）
├── prompts.md                # 可直接复制的英文三通道提示词与人工审图卡点清单
├── prompts.json              # 结构化提示词清单（便于脚本或工具链读取）
├── maps/                     # 三张 1:1 对齐的核心贴图（自动识别 .png / .jpg / .jpeg / .webp）
│   ├── albedo.<ext>          # 柔和漫射固有色底图
│   ├── depth.<ext>           # 灰度深度图（纯白=最近前景，纯黑=最远背景）
│   └── normal.<ext>          # 切线空间法线图（OpenGL 标准紫蓝色基调）
└── output/
    └── relight_viewer.html   # 自动生成的独立 WebGL 2.5D 重打光交互页
```

所有脚本位于本技能目录的 `scripts/` 下（记作 `<skill_dir>/scripts/`），纯 Python 标准库实现、零外部依赖：

- **初始化项目与提示词模板**：
  ```bash
  python3 <skill_dir>/scripts/init_relight_project.py \
    --dir <relight_project_dir> \
    --name "<project_name>" \
    --scene "<英文场景描述（含前/中/后三层遮挡元素）>"
  ```
- **生成 WebGL 交互页（静态站 / 本地 HTTP 预览，外部相对路径模式）**：
  ```bash
  python3 <skill_dir>/scripts/build_relight_viewer.py --project-dir <relight_project_dir>
  ```
- **生成零 CORS 离线单文件 HTML（推荐直接双击交付或分享）**：
  ```bash
  python3 <skill_dir>/scripts/build_relight_viewer.py --project-dir <relight_project_dir> --inline
  ```

---

## 2. 分阶段制作 SOP

### Phase 1：立项与目录初始化
1. 与用户确认：
   - 独立项目目录路径（`<relight_project_dir>`）与项目名称（`<project_name>`）；
   - 场景题材与空间层次（明确**前景遮挡物 / 中景主体 / 背景墙面或浮雕**三层结构，例如复古书房、石柱神殿、工作台静物）；
   - 目标画幅（默认 `16:9`）。
2. 运行 `init_relight_project.py` 生成项目骨架、`relight.json`、`prompts.md` 与 `prompts.json`。

### Phase 2：生成平光漫射 Albedo 底图（人工审图卡点 #1）
1. 使用 `prompts.md` 中的 **Albedo Prompt**，通过生图模型或交互式生图通道生成底图，并保存至 `<relight_project_dir>/maps/albedo.png`（或 `.jpg` / `.webp`）。
2. **人工审图卡点（不通过严禁进入下一阶段）**：
   - [ ] 暗部（如桌底、角落、物体背面）仍保留清晰材质纹理，**无死黑定向阴影**；
   - [ ] 画面未自带强烈单向高光或硬投影；
   - [ ] 空间上至少存在**前 / 中 / 后三层明确纵深遮挡**，且表面具备可供法线提取的微浮雕细节（木纹、砖缝、雕刻、织物褶皱等）。

### Phase 3：1:1 像素对齐提取 Depth 与 Normal（人工审图卡点 #2）
1. **必须将定稿的 `maps/albedo.*` 作为参考图输入**（图生图 / 图像编辑模式），分别使用 `prompts.md` 中的 **Depth Prompt** 和 **Normal Prompt** 提取两张通道图：
   - 深度图保存至 `maps/depth.<ext>`：近白远黑平滑灰度渐变，无表面花纹和文字。
   - 法线图保存至 `maps/normal.<ext>`：标准 OpenGL 切线空间配色（正对镜头为薰衣草紫蓝 `RGB(128,128,255)`，左斜面偏青蓝，右斜面偏粉红，顶面偏黄绿）。
2. 确保三张图分辨率一致、无裁切偏移。若某张通道尺寸有轻微缩放，保持相同宽高比后再进入校验。

### Phase 4：构建 WebGL 交互页与实测校准
1. 运行 `build_relight_viewer.py --project-dir <relight_project_dir> --inline` 生成 `output/relight_viewer.html`，在浏览器打开实测：
   - **拉帘 1:1 像素对齐验收**：切换到顶部「`拉帘对齐`」模式，分别对比 `Depth 深度图` 与 `Normal 法线图`，左右拖动分割线确认前景、中景物体边缘与 Albedo 像素级重合。若明显重影或位移，退回 Phase 3 重新提取对应通道。
   - **法线轴向校验（`uFlipX` / `uFlipY`）**：切回「`重打光`」模式，将鼠标移到前景物体的**左侧**，观察物体左侧斜面是否被照亮、右侧是否变暗；再将鼠标移到物体**上方**检查顶面受光。若左右受光反向，切换工具栏的「`翻转法线 X (uFlipX)`」开关；若上下反向，切换「`翻转法线 Y (uFlipY)`」开关，并将确认后的布尔值同步回 `relight.json` 的 `viewer_defaults` 中重编交付版。
   - **IGN 抗锯齿验证**：切换「`IGN 抗锯齿`」开关对比 64 步软半影与 44 步硬锯齿，确认斜边阴影无规则阶梯条纹；用鼠标滚轮或 Z 高度滑块测试 `0.25 ~ 1.10` 不同打光高度与暖烛光 / 中性棚拍 / 冷月光三种预设。

### Phase 5：交付打包
- **本地审阅 / 单文件分发**：使用 `--inline` 生成单文件 `output/relight_viewer.html`，支持任意设备双击 `file://` 零报错打开。
- **静态站点集成**：使用默认外部相对路径模式生成，并将 `maps/` 下的三张图（建议转为 WebP 控制体积）随页面一并部署至同一静态源站。

---

## 3. 常见问题与排障速查

| 现象 | 常见原因 | 解决方案 |
| :--- | :--- | :--- |
| 双击打开 HTML 画面全黑或控制台报 CORS / `Tainted canvas` | `file://` 协议阻止 WebGL 读取本地独立图片 | 重新运行 `build_relight_viewer.py --project-dir <dir> --inline` 生成内联单文件，或通过本地 HTTP 服务预览 |
| 阴影边缘出现明显规则阶梯锯齿 | 未开启 IGN 抖动，固定步长跨步对齐 | 开启工具栏的「`IGN 抗锯齿（64 步软半影）`」开关 |
| 光源在物体左侧，但物体右侧反倒变亮 | AI 提取的法线图 X/Y 通道与 OpenGL 切线空间反向 | 点击工具栏「`翻转法线 X`」或「`翻转法线 Y`」实时校准，并同步更新 `relight.json` |
| 阴影与物体边缘错位、边缘发虚重影 | Depth 或 Normal 未与 Albedo 1:1 像素对齐 | 切至「`拉帘对齐`」模式定位漂移通道，重新以 Albedo 为参考图提取 |
| 光源移走后暗部依然发亮或有固定死黑影 | Albedo 底图自带强光照/烘焙阴影 | 回到 Phase 2，强化 `flat shadowless illumination, no harsh directional shadows` 重出底图 |

---

## 4. 交付前自检清单

- [ ] 所有贴图、配置与输出 HTML 严格隔离在 `<relight_project_dir>` 内，Skill 目录保持纯净。
- [ ] `maps/albedo.*` 为柔和漫射无死黑阴影底图，具备前/中/后三层纵深。
- [ ] 拉帘比对模式下，`Depth` 与 `Normal` 相对 `Albedo` 轮廓 1:1 像素重合。
- [ ] 已在重打光模式下实测前景物体左右/上下受光方向，`uFlipX` / `uFlipY` 默认值配置正确。
- [ ] 默认开启 64 步光线步进 + IGN 抗锯齿，暖烛光 / 中性棚拍 / 冷月光与 Z 高度滑块交互正常。
- [ ] 如需离线直接双击打开，已使用 `--inline` 生成单文件 `output/relight_viewer.html` 且零 CORS 报错。
