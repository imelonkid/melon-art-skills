---
name: ai-image-studio
description: 通用 AI 静态视觉资产生产工作流，适用于独立单图创作、角色定妆照与三视图（Turnaround Sheet）、品牌吉祥物与透明底图标/Favicon 套装、视觉圣经（Style Bible）维护、硬遮罩局部重绘（Inpainting）以及多端 WebP/缩略图批量导出。不用于多镜头动态影片剪辑与音画渲染（改用 ai-video-studio）、2.5D 实时交互重打光（改用 ai-relight-studio）、Live2D 15/31 层角色拆件（改用 ai-live2d-studio）或将作品组件化上架展馆（改用 exhibit-publish）。
---

# ai-image-studio（通用 AI 视觉资产与多图一致性工作流）

> [!IMPORTANT]
> **最高优先级红线（始终生效）**：
> 1. **物料彻底隔离**：所有项目简报（`brief.json`）、参考图、原始出图与导出成品必须存放在导演指定的独立 `<image_project_dir>`，严禁写入 Skill 目录或公共脚本目录。
> 2. **先立视觉圣经，再批量出图**：超过 1 张关联资产（如系列插画、角色三视图、整套图标）必须先在 `brief.json` 锁定风格后缀与角色锚点，经人工确认首张定妆后再扩展其余资产。
> 3. **透明通道必须实测棋盘格**：图标、吉祥物、贴纸类透明底资产，交付前必须用联系表（`contact_sheet.html`）棋盘格背景核对边缘无白边/绿边残留，绝不把「假棋盘格图案」当透明背景。
> 4. **先低清/小批验方向，再升 2K/4K 导出**：不确定构图或风格时先小批量试稿，确认方向后再批量生产高分辨率成品与多端 WebP/Favicon 套装。
> 5. **凭据零落盘**：API Key 仅由本机环境变量或系统 Keychain 管理，严禁写入 `brief.json`、日志或项目仓库。

以「用户把关审美与方向，Agent 负责风格锚定、Prompt 编译、自动化出图与多端资产导出」的人机协同方式，稳定产出风格统一、可直接上线的静态视觉资产。

---

## 1. 标准视觉资产项目目录结构（强约束）

```text
<image_project_dir>/
├── brief.json               # 项目规格、视觉圣经（Style Bible）、主体锚点与资产清单
├── prompts.md               # 由 prompt_builder.py 编译出的标准化英文 Prompt 清单
├── jobs.json                # 可选：供自动化生图 CLI 批量执行的任务清单
├── contact_sheet.html       # 暖米白审图联系表（内置 25% 缩略、灰度、透明棋盘格、贴图叠合与 Prompt 复制）
└── assets/
    ├── refs/                # 参考图 / 角色定妆照 / 品牌色卡
    ├── raw/                 # 模型原始高清出图（PNG/JPG/WebP）
    └── exports/             # 面向 Web/App 的最终交付物（WebP、缩略图、Favicon 套装）
```

所有脚本位于本技能目录 `scripts/` 下（记作 `<skill_dir>/scripts/`），统一通过 `--project-dir` 操作目标项目：

- 初始化项目：`python3 <skill_dir>/scripts/init_image_project.py --dir <image_project_dir> --name <project_name> --preset <single|turnaround|mascot|icon_pack>`
- 编译 Prompt 与任务清单：`python3 <skill_dir>/scripts/prompt_builder.py --project-dir <image_project_dir>`
- [生成联系表 / 探针 / 导出 WebP 与 Favicon](scripts/export_assets.py)：`python3 <skill_dir>/scripts/export_assets.py --project-dir <image_project_dir> <contact-sheet|inspect|favicon|webp>`

---

## 2. 常见资产类型与 Prompt 结构公式

统一使用英文结构化 Prompt，避免中文直译导致画风漂移：

| 资产类型 (`kind`) | 推荐 Prompt 骨架 | 关键避坑点 |
| :--- | :--- | :--- |
| **`single`**（主视觉/封面/场景） | `[Framing & Lens] + [Subject & Action] + [Environment & Composition] + [Lighting & Palette] + [Style Suffix]` | 明确画幅比例（如 `16:9` / `3:4`）与留白区域（方便放标题） |
| **`turnaround`**（角色三视图/定妆照） | `[Character Anchor] + "character turnaround sheet, front view, side profile view, back view, consistent proportions and outfit, neutral flat studio lighting, plain light gray background" + [Style Suffix]` | 必须用 `neutral flat studio lighting`，禁止强戏剧光干扰配色采样 |
| **`mascot_transparent`**（吉祥物/贴纸/Logo） | `[Mascot Anchor] + "centered isolated icon, crisp clean silhouette, bold readable shapes at 32px, solid flat #00FF00 background (or transparent PNG), zero drop shadow, zero text" + [Style Suffix]` | 绝不要写 "transparent checkerboard"（模型会画死灰白格子）；优先选原生透明通道或纯平背景后抠图 |
| **`icon_pack`**（系列图标/UI 徽章） | `[Icon Item] + [Shared Stroke Weight & Material] + [Shared Palette] + "consistent isometric/flat angle, centered with 15% safe margin"` | 先定 1 张基准图标作为 `-i` 参考图，后续图标全部带该基准图锁质感 |
| **`inpaint`**（局部重绘/修图） | `"Keep 100% of the original composition, lighting, and unedited regions pixel-aligned. Modify ONLY [Target Region]: [Exact Change]."` | 写清「保持未改区域像素不动」，避免模型重绘整张脸或背景 |

---

## 3. 分阶段生产 SOP

### Phase 1：立项与视觉圣经锁定（人工确认点）
1. 确认 `<image_project_dir>`、项目名称、资产类型（单图 / 角色三视图 / 透明吉祥物 / 图标组 / 局部重绘）以及目标分辨率与画幅。
2. 运行 `init_image_project.py` 初始化目录，在 `brief.json` 中补全：
   - `style_guide`：`art_style`、`color_palette`、`lighting`、`negative_rules`、`prompt_suffix`
   - `subjects`：角色/产品外观锚点（发色、服饰、材质、标志物，固定英文短语）
   - `items`：逐项资产的 `id`、`title`、`kind`、`aspect_ratio`、`image_size`、`subject_prompt`、`refs`、`output`
3. 运行 `prompt_builder.py` 编译 `prompts.md` 和 `jobs.json`，由用户确认方向后再出图。

### Phase 2：首张锚点出图与人工审图（核心卡点）
- 可通过交互式生图通道（如内置 `image-generator` / 网页端）或自动化 CLI（`gemini-api image` + `gemini-nano-banana-3`）先出 1–2 张基准图保存到 `assets/refs/` 或 `assets/raw/`。
- 运行 `export_assets.py --project-dir <dir> contact-sheet`，打开 `contact_sheet.html`。联系表读取 `brief.json` 中每项的 `output`，参考图需要列入条目才能参与对照。
- 先看全图，再组合「原图 25%」与「灰度」检查主角剪影、明暗主次与留白。25% 按原图宽高计算，超出卡片可滚动。系列图盖住标题后仍应能从轮廓和构图区分。由用户确认首张画风、配色与细节后再批量扩展。

### Phase 3：批量出图与多图锁一致性
- 后续每张资产都引用已确认的基准参考图（`refs`），确保角色面部、材质线条、色温保持一致。
- 使用「透明棋盘格」检查透明边缘的白边和绿边。
- 需要配准的颜色、法线、发光或遮罩图共用画布、裁切和朝向。至少两张输出存在时，展开「贴图对齐检查」，选取同一对象的底图与叠图。关闭缩略后拖动不透明度，检查轮廓、遮挡边界和窗灯锚点。尺寸一致只说明可以叠合。发现偏移时回查源图导出，修复后同位置复看。

### Phase 4：多端规格导出与交付验收
- **Web 站点资产**：执行 `export_assets.py --project-dir <dir> webp --max-width 1600 --quality 85`（需本地安装 `cwebp`、`ffmpeg` 或 Python `Pillow` 之一）生成轻量 WebP。
- **Favicon / 应用图标套装**：确认定稿透明底源图后，执行 `export_assets.py --project-dir <dir> favicon --src assets/raw/<icon>.png` 一键导出 `favicon.ico`（含 16/32/48px）、`favicon-32x32.png`、`favicon-64x64.png`、`apple-touch-icon.png`（180×180）与 `logo.webp`。

---

## 4. 交付前自检
- [ ] 分别记录导出检查结果、实际审图结论与未验证项。附上文件、检查模式、可见问题及修复后的对照。
- [ ] 所有物料隔离在 `<image_project_dir>` 内，Skill 目录纯净无残留。
- [ ] `brief.json` 与 `prompts.md` 已同步，系列资产共享同一套视觉圣经后缀。
- [ ] 透明底资产已在 `contact_sheet.html` 棋盘格模式下核验边缘干净，无假格子背景。
- [ ] 导出图通过 `export_assets.py inspect` 核对尺寸、格式与体积符合目标端要求。
