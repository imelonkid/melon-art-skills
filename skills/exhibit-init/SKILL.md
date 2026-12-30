---
name: exhibit-init
description: 通用 AI 互动展品脚手架与架构初始化工作流，适用于「初始化新展品」「新建香蕉厨房作品」「新建展品骨架」「exhibit-init」等场景：按主站 5 大硬契约（原生 zh/en 双语与 SET_LOCALE 同步、双舞台 featured/detail 与暗色毛玻璃工具条、可注入 assetBaseUrl 与不可变版本路径、显式 dispose() 生命周期清理、公开库零敏感）一键生成可直接通过 exhibit-publish 体检的 iframe（默认推荐）或 native 展品工程骨架，并自动生成 Painted World 风格 HTML 设计提案与理念文档（含视觉目标、差异对照与验收记录）且幂等注册到 docs/index.html（一作品一菜单）。不用于从零生图或角色三视图制作（改用 ai-image-studio）、多镜头动态影片生产（改用 ai-video-studio）、2.5D 重打光贴图提取（改用 ai-relight-studio）、Live2D 角色拆件（改用 ai-live2d-studio）或已有作品的上架体检与媒体打包（改用 exhibit-publish）。
---

# exhibit-init（AI 展品工程初始化与架构脚手架）

> [!IMPORTANT]
> **最高优先级红线（从 Day 1 固化）**：
> 1. **原生 `zh`/`en` 双语、完整作品属性与宿主语言同步**：在 `src/i18n.ts` 维护双语文案，嵌入时只由宿主控制语言。`exhibit.json` 必须包含展馆前后端可直接消费的完整属性（`mode` 为立项上传 OSS 即锁定的**不可变出生属性**，后续草稿与发版不做跨模式切换；另含 `categoryLabel`、`costBadge`、`modelChain`、`kicker`、`detailReady` 及单源 `i18n: { version: 1, cn: { title, subtitle, summary, categoryLabel, costBadge, specs, creatorNotes: { heading, paragraphs, highlights: [{ title, detail }] } }, en: { ... } }`），且中英文 `specs` 行数对齐。
> 2. **双舞台（`featured` vs `detail`）与暗色毛玻璃工具条规范**：首页 `featured` 模式隐藏重型侧栏、**禁止劫持页面滚轮**；右下采用暗色半透明毛玻璃胶囊（dark frosted-glass capsule）+ 香槟金选中态胶囊（`#f2c572`）；左下轻提示**仅用于非显性画布手势**（如鼠标移灯、拖拽视角），按钮自解释的舞台直接省略左下提示。
> 3. **可注入 `assetBaseUrl`、不可变版本路径、共享依赖 `importmap` 与 16:9 CORS 封面**：所有贴图、音频、清单经 `assetBaseUrl` 解析，媒体路径遵循不可变版本目录约定 `works/<id>/<version>/`，禁止硬编码站点根路径 `/`、私有域名或本机绝对路径；`iframe` 展品构建默认通过 `<script type="importmap">` + 相对基址 `VITE_SHARED_VENDOR_BASE`（默认 `../../_shared/vendor`）复用到 `works/_shared/vendor/<pkg>/<exact-version>/` 下的共享运行时（`vue` / `three` 等），避免多展品重复打包重型依赖；正式封面图须为 **16:9 比例**（如 `1280×720` / `1920×1080` WebP/PNG）且支持只读 CORS（`Access-Control-Allow-Origin`），确保 Canvas 2D 社交分享海报与动态 OG 卡片不触发画布污染。
> 4. **显式 `dispose()` 生命周期清理与 WebGL 降级**：引擎类必须提供 `dispose()` 释放 WebGL/Canvas/AudioContext/RAF/监听，组件卸载与 `DESTROY` 消息可靠触发，WebGL 不可用时优雅降级。
> 5. **公开仓库零敏感信息**：严禁写入 API Key、私有域名、主机坐标、个人账单或本机绝对路径。

`exhibit-init` 是完整展品生产链路的起点：**`exhibit-init`（立项骨架）→ `ai-*-studio`（AI 视觉/媒体资产生产）→ `exhibit-publish`（契约体检、运行时打包与展馆上架）**。

---

## 1. 模式选择：`iframe`（默认推荐）vs `native`

| 维度 | `iframe` 模式（默认推荐） | `native` 模式 |
| :--- | :--- | :--- |
| **适用场景** | 独立交互实验、小游戏、自定义 WebGL/Canvas/音频作品、跨技术栈展品 | 需与展馆深度共享组件、路由状态续接（如 3D 立体书 `?spread=`）或共用工具条的作品 |
| **隔离性** | 独立沙盒、零样式/依赖污染、独立构建分发 | 与展馆共用 Vue 3 / Vite 构建与依赖版本 |
| **语言同步** | 从 `INIT.payload.locale` 初始化，按 `SET_LOCALE.payload.locale` 更新（`protocolVersion: 1`） | `:locale` prop 响应式同步 |
| **生命周期** | `PAUSE` / `RESUME` / `ACTION` / `DESTROY` 协议消息 | Vue `onBeforeUnmount` 调用 `engine.dispose()` |

### 语言入口与状态

- 首页首推（`featured`）和详情页（`detail`）跟随主站，后台预览跟随当前编辑语言。嵌入时不渲染作品自己的语言按钮、菜单项及其分隔线，包括全屏预览。只在独立运行（`standalone`）的外壳保留语言切换，可用 `?lang=zh|en` 初始化。按实际入口区分两种场景，不能仅凭 `!featured` 判断独立运行。
- 运行时用 `zh` / `en`，读取清单时对应 `i18n.cn` / `i18n.en`。宿主传入的语言优先于作品的 URL 参数、浏览器语言和本地偏好。切换时原位更新界面、提示、无障碍标签和画布文字，保留当前实例、选中项、播放状态与游戏进度。

### 按需保存用户数据

- 收藏、书签、偏好、单份进度使用作品包 `features.userData`，值为 `{"protocolVersion":1,"schemaVersion":1}`。每个账号、作品 ID 和数据版本一份文档。兼容更新沿用数据版本，不兼容时先规划迁移，升版会读取独立空文档。多槽游戏存档使用 `features.save`，两项分别授权。无需求时不声明。
- 公开首推和详情核对来源、父窗口、协议与实例，读取 `INIT.payload.userData`。先回 READY，等 `USER_DATA_STATE` 给出当前 session、mode 和 data 后才可写。loading 或换号时清空旧状态。未授权预览与独立版只在内存试用。作品不获取账号凭据，不直连私有接口。
- 用 `USER_DATA_WRITE` 发 `{session, data}`，data 是完整非空 JSON 对象，最多 64 KiB、深度 32，使用稳定 ID。处理 `USER_DATA_STATUS` 的 saving、saved、error、invalid、conflict。失败可发 `USER_DATA_RETRY`，冲突须先确认放弃未同步修改再重读，不能覆盖他处修改。
- guest 仅用页面内存，刷新清空。由用户触发 `USER_DATA_LOGIN`。account 若同时收到 guest，确认后去重合并并在写入时带 `consumeGuest: true`，成功后再清旧副本。明确放弃时发 `USER_DATA_DISCARD_GUEST`。所有请求带当前 session，忽略旧回执。

---

## 2. 一键初始化命令

配套脚本位于 `scripts/exhibit_init.py`（纯 Python 3 标准库实现，零外部依赖；退出码遵循统一契约：`0` 成功 / `1` 运行错误 / `2` 参数或校验错误 / `3` 依赖缺失）：

```bash
python3 <skill_dir>/scripts/exhibit_init.py init \
  --out <target_project_dir> \
  --id <work_slug> \
  --title "<中文作品标题>" \
  [--title-en "<English Title>"] \
  [--mode iframe|native] \
  [--category interactive|3d|relight|live2d|image|video] \
  [--version v1.0.0] \
  [--docs-dir <docs_hub_dir>] \
  [--no-docs] \
  [--json]
```

### 设计文档与目录自动生成（Painted World 纸本美学）

每次 `init` 默认同步生成一份离线可读（零外部 CDN、支持 `file://` 与 HTTP）的 **Painted World 风格 HTML 设计提案与理念文档**（暖米白纸底 `#F1EADB`、`Georgia`/衬线排版、温润墨褐 `#3f382e`、松烟青蓝 `#2f6f80`），并幂等注册到设计目录：

- **目录自动探测规则**：
  - 显式传入 `--docs-dir <dir>` 时写入该目录；
  - 未传入 `--docs-dir` 时，若 `<out>/../docs/index.html` 或 `<out>/../docs/works-registry.js` 已存在（多作品仓库模式），自动复用 `<out>/../docs`；
  - 否则默认生成在独立项目内 `<out>/docs`；传入 `--no-docs` 可跳过。
- **生成与幂等更新行为**：
  - `<docs_dir>/works/<id>.html`：包含五大必选章节——① 作品定位与设计理念（Design Philosophy）、② 核心交互与四行立意（Place / Gesture / Reveal / Return）、③ 视觉风格与色彩规范（含视觉目标、差异对照与验收记录）、④ 技术架构与复刻清单、⑤ 香蕉厨房展馆契约核对（`dispose()`、`assetBaseUrl`、`i18n`、`16:9` Cover）。
  - `<docs_dir>/works-registry.js`：按 `id` 幂等合并作品条目（保留已有作品菜单，新增或原地更新当前作品，不覆盖历史条目）。
  - `<docs_dir>/index.html`：首次不存在时创建「一作品一菜单」双栏响应式目录页；若已存在定制目录页则保持原样不覆盖。
  - 传 `--json` 时，输出包含 `docs.doc_html`、`docs.index_html`、`docs.registry_js` 路径。

生成目录结构（可直接通过 `exhibit-publish` 的 `exhibit_audit.py audit` 体检，退出码 `0`）：

```text
<target_project_dir>/
├── .gitignore
├── vite.config.ts               # 内置 base: './'；iframe 构建自动注入共享依赖 importmap（VITE_SHARED_VENDOR_BASE）
├── scripts/
│   └── export-shared-vendor.mjs # 仅 iframe 模式：按精确版本导出 vue/three 及已用 JSM 到 dist-vendor/
├── exhibit.json                 # schemaVersion: 1, modes, capabilities, i18n.en
├── public/media/
│   ├── manifest.json            # 声明式资产清单 + i18n.en
│   └── cover.svg                # 占位封面（后续替换为正式 WebP 资产）
├── embed.html                   # 仅 iframe 模式：独立沙盒入口页
└── src/
    ├── i18n.ts                  # 原生 zh/en 字典 + ?lang= 初始化
    ├── bridge.ts                # 仅 iframe 模式：INIT(locale)/SET_LOCALE/PAUSE/RESUME/ACTION/DESTROY
    ├── engine/
    │   └── index.ts             # 纯渲染/交互引擎（含显式 dispose() 与 WebGL 降级检测）
    └── components/
        └── <Name>Stage.vue      # 可复用舞台组件（assetBaseUrl / featured / locale）
```

---

## 3. 下一步衔接

1. 先完善[初始化脚本](scripts/exhibit_init.py)生成的 `<docs_dir>/works/<id>.html` 中的设计理念、四行立意（Place / Gesture / Reveal / Return）与受光暖色族/背光冷色族色板，作为后续美术生成与跨团队复刻的唯一设计基准。
   - 在第三章写清第一眼识别物与控件留白。对照相近作品，说明去色后仍可识别的构图、轮廓或交互差异。
   - 实现后在原设计页补写视觉验收记录，分别附工程检查结果、静帧与灰度对照、交互与性能证据、未验证项。保留作者编辑，勿为补记录重新初始化。工程与契约通过不能代替实际审图。
2. 按需调用 `ai-image-studio`、`ai-relight-studio`、`ai-live2d-studio` 或 `ai-video-studio` 生产正式视觉/媒体资产，并替换 `public/media/` 中的占位资源与 `manifest.json`。
3. 在 `src/engine/index.ts` 与 `src/components/<Name>Stage.vue` 中实现核心交互，并在 `src/i18n.ts` 补齐中英文词条。
4. 若为 `iframe` 模式且引入了 `vue` / `three` 等重型运行时，执行 `node scripts/export-shared-vendor.mjs` 生成版本化共享依赖包（`dist-vendor/`），与 `dist/` 一并按 `works/_shared/vendor/<pkg>/<version>/` 与 `works/<id>/<version>/` 布局分发。
5. 完成后调用 `exhibit-publish` 执行 `exhibit_audit.py audit` 契约体检与 `stage-bundle` 纯运行时打包上架。
