---
name: exhibit-publish
description: 通用 AI 展品组件化封装与展馆上架工作流，适用于「发布新展品」「上架展馆」「组件化上架」「把作品做成展馆组件」「exhibit-publish」等场景：对独立互动/3D/2.5D/Live2D/图文作品执行组件契约体检（assetBaseUrl 注入、声明式 manifest.json、exhibit.json schema 与 i18n.en、SET_LOCALE/locale 双语同步、WebGL/音频生命周期清理与零敏感信息检查）、生成通用展品卡片清单（exhibit.json）与运行时媒体交付包，并完成展馆组件集成与实机交互验收。不用于从零初始化新展品工程骨架（改用 exhibit-init）、从零生图或角色三视图制作（改用 ai-image-studio）、多镜头动态影片生产与剪辑（改用 ai-video-studio）、2.5D 单图深度/法线重打光资产提取（改用 ai-relight-studio）或 Live2D 15/31 层角色拆件（改用 ai-live2d-studio）。
---

# exhibit-publish（展品组件化封装与展馆上架工作流）

> [!IMPORTANT]
> **最高优先级红线（始终生效）**：
> 1. **组件契约优先，不整站硬拷**：独立作品必须拆分为「纯引擎 + 可复用 Stage 组件（如 `<Work>Stage.vue`）+ 声明式 `manifest.json`」，严禁把独立 `App.vue` 全局外壳、`100vw/100vh` 锁死布局或硬编码根路径直接揉进展馆。
> 2. **媒体基址必须可注入（`assetBaseUrl`）与 16:9 CORS 封面**：组件内所有贴图、视频、音频、清单路径一律经 `assetBaseUrl` 解析，支持本地 `./` 与远端 CDN/对象存储不可变版本路径（`works/<id>/<version>/`）零代码切换，禁止写死本机路径或私有桶名；正式封面图须为 **16:9 比例** 且配置只读 CORS（`Access-Control-Allow-Origin`），确保 Canvas 2D 社交分享海报与动态 OG 卡片可跨域绘制。
> 3. **首页主推舞台工具条原则**：首页 `featured` 模式右下使用暗色半透明毛玻璃胶囊（dark frosted-glass capsule）+ 香槟金选中态（`#f2c572`）；左下操作提示**仅用于非显性画布手势**（如鼠标移灯、拖拽视角），按钮自解释的舞台一律省略左下提示。
> 4. **WebGL/音频生命周期严格回收**：组件卸载（`onBeforeUnmount` / `disconnectedCallback`）必须释放 Renderer、Geometry、Texture、ResizeObserver、AudioContext 与全局事件监听，杜绝展馆多次进出详情页导致 WebGL Context 泄漏。
> 5. **开源与零敏感红线**：展品清单、教程片段与组件代码中严禁残留 API Key、私有域名、主机坐标、个人订阅账单或本机绝对路径。
> 6. **先体检再上架，先实机再发版**：上架展馆前必须过 `exhibit_audit.py` 组件契约体检与素材完整性校验，发布后必须在展馆详情页实机验证桌面/移动视图零 404、零控制台报错。

通过「**组件契约体检 → 可复用 Stage 封装 → 纯运行时媒体打包与展馆注册 → 实机构建与防泄漏验收**」四阶段闭环，将任意独立创作的 3D / 2.5D / Live2D / 多媒体互动作品平滑转化为可嵌入数字展馆的高质量展品组件。

---

## 1. 标准展品契约与脚本入口

一个具备上架条件的独立作品仓库应遵循以下最小组件契约：

```text
<exhibit_project_dir>/
├── public/<media_dir>/
│   ├── manifest.json          # 声明式展品清单（页面/图层/媒体相对路径与元信息）
│   └── ...                    # 仅运行时所需的轻量媒体文件（优先 WebP/PNG/GLB）
├── src/
│   ├── engine/                # 纯渲染/交互/音频引擎（与外层页面壳解耦，提供 dispose()）
│   └── components/
│       └── <Work>Stage.vue    # 可复用展馆舞台组件（接收 assetBaseUrl prop，自适应父容器）
└── exhibit.json               # 可选：由 scaffold-manifest 生成的展馆卡片注册清单
```

配套脚本位于本技能目录 `scripts/exhibit_audit.py`（纯 Python 3 标准库实现、零外部依赖；退出码遵循统一契约：`0` 通过 / `1` 运行错误 / `2` 契约校验或参数错误 / `3` 依赖缺失）：

- **组件契约体检（上线前必跑）**：
  ```bash
  python3 <skill_dir>/scripts/exhibit_audit.py audit \
    --src <exhibit_project_dir> \
    [--component src/components/<Work>Stage.vue] \
    [--manifest public/book/manifest.json] \
    [--max-asset-mb 5.0] \
    [--json]
  ```
- **生成展馆卡片清单（`exhibit.json`）**：
  ```bash
  python3 <skill_dir>/scripts/exhibit_audit.py scaffold-manifest \
    --src <exhibit_project_dir> \
    --id <work_slug> \
    --title "<展品标题>" \
    [--category <interactive|3d|relight|live2d|image|video>] \
    [--out <exhibit_project_dir>/exhibit.json]
  ```
- **整理纯运行时媒体交付包（剔除源稿与未引用文件）**：
  ```bash
  python3 <skill_dir>/scripts/exhibit_audit.py stage-bundle \
    --src <exhibit_project_dir> \
    --manifest public/book/manifest.json \
    --out <bundle_output_dir>
  ```

---

## 2. 分阶段上架 SOP

### Phase 1：展品体检与声明式清单标准化
1. 确认目标展品源码目录 `<exhibit_project_dir>`、展品唯一标识 `<work_slug>`（小写字母/数字/连字符）以及媒体分类（`interactive` / `3d` / `relight` / `live2d` / `image` / `video`）。
2. 运行 `exhibit_audit.py audit --src <exhibit_project_dir> --json` 进行契约初检，重点核对：
   - `manifest.json` 语法合法，且所有声明的相对媒体路径在磁盘上真实存在（零断链）；
   - 若存在 `exhibit.json`，核对 `schemaVersion: 1`、`modes` 数组、单源 `i18n: { version: 1, cn: { title, subtitle, summary, specs, creatorNotes }, en: { ... } }` 与中英文 `specs` 行数对齐；
   - 核对正式封面图为 **16:9 比例**（推荐 `1280×720` 或 `1920×1080` WebP/PNG），且对象存储/CDN 具备只读 CORS 头，兼容 Canvas 2D 社交分享海报与动态 OG 卡片；
   - 源码中具备多语言与宿主语言同步支持（`iframe` 模式监听 `SET_LOCALE`，`native` 模式接收 `locale` prop）；
   - 运行时媒体目录中无超体积未压缩原图（超过阈值给出告警，建议转为 WebP 或合理缩放）；
   - 源码与清单中无本机绝对路径（`/Users/...`、`/home/...`、`C:\Users\...`）与敏感凭据残留。
3. 运行 `exhibit_audit.py scaffold-manifest` 生成标准化 `exhibit.json`，梳理展品标题、副标题、封面图、组件入口名与默认 `assetBaseUrl`。

### Phase 2：组件契约化改造（Vue 3 / Web Component Stage 规范）
在把展品同步进目标展馆之前，先在源项目中确认组件满足以下 5 项硬契约：

1. **可注入媒体基址（`assetBaseUrl`）**：
   - 组件必须暴露 `assetBaseUrl` prop（默认值如 `'./book'` 或 `'./media'`），内部统一经 `resolveAssetUrl(baseUrl, relPath)` 拼接 `manifest.json` 与贴图/音频路径。
   - 支持相对路径（`./...`）与远端 HTTPS CDN/对象存储前缀无缝切换，不依赖站点根路径 `/`。
2. **容器自适应与 CSS 隔离**：
   - Stage 根容器采用 `width: 100%; height: 100%; position: relative; overflow: hidden;` 贴合展馆分配的画框容器。
   - 严禁在组件或样式中硬写 `100vw` / `100vh` 锁死整屏或污染全局 `body` / `html` 样式；样式须采用作用域隔离（`<style scoped>` 或专属语义类名前缀）。
3. **WebGL / 音频 / 监听生命周期回收**：
   - 引擎类必须提供显式 `dispose()`：取消 `requestAnimationFrame`、断开 `ResizeObserver`、移除 `window` 键盘与指针监听、释放所有 `BufferGeometry` / `Material` / `Texture` / `WebGLRenderer`，并关闭 `AudioContext`。
   - 组件在 `onBeforeUnmount`（或自定义元素的 `disconnectedCallback`）中可靠调用 `dispose()`。
4. **友好降级与状态呈现**：
   - 检测 WebGL 可用性，无硬件加速时呈现温和降级提示卡而非白屏报错；加载态与网络失败态均在组件容器内收敛展示。
5. **首页主推舞台工具条、相对构建与共享依赖 `importmap`**：
   - `featured` 主推舞台右下统一采用暗色毛玻璃悬浮胶囊 + 香槟金 `#f2c572` 选中态；左下轻提示仅用于非显性画布手势，按钮驱动舞台省略左下提示。
   - 若独立仓库使用 Vite，保持 `base: './'` 相对路径构建，保证独立预览与子路径嵌入行为一致；使用 `vue` / `three` 等重型运行时的 `iframe` 展品应在 `build` 阶段外置这些依赖并在 `embed.html` 顶部注入 `<script type="importmap">`（默认 `VITE_SHARED_VENDOR_BASE='../../_shared/vendor'`，指向不可变版本路径 `works/_shared/vendor/<pkg>/<exact-version>/`），避免每个展品重复打包一份框架。

改造完成后再次运行 `exhibit_audit.py audit`，确保退出码为 `0`（零硬性错误）。

### Phase 3：媒体分发与展馆上架（默认免发版 B 端后台发布）
1. **整理并上传纯运行时媒体包与版本化共享依赖**：
   - 运行 `exhibit_audit.py stage-bundle --src <exhibit_project_dir> --manifest <rel_manifest> --out <bundle_dir>`，仅拷贝 `manifest.json` 实际引用的运行时文件并生成带 SHA-256 校验信息的 `bundle-report.json`（自动排除 `assets-source/` 原始稿与未引用冗余文件）。
   - 将 `<bundle_dir>`（以及 `iframe` 展品独立构建产物与 16:9 CORS 封面图）上传至对象存储 / CDN 不可变版本目录 `works/<id>/<version>/`；若使用 `importmap` 共享运行时，运行 `node scripts/export-shared-vendor.mjs` 并将 `dist-vendor/` 中新增版本同步至 `works/_shared/vendor/<pkg>/<exact-version>/`（强缓存复用，多展品零重复下载），并记录公开只读基址。
2. **默认路径 — 免主站发版 B 端后台发布（适用于所有 `iframe` 展品及复用已有 `native` 渲染器的作品）**：
   - 登录展馆 B 端管理后台 → 新建或编辑作品草稿，录入单源 `cn` / `en` 双语文案（`title`、`subtitle`、`summary`、`specs`、`creatorNotes`）、16:9 封面图与 `works/<id>/<version>/` 媒体/入口地址；
   - 在后台「实时预览」抽屉中分别核对中/英文 C 端首页舞台与详情页效果；
   - 打开「发布对比（Publish Diff）」核查中英文变更摘要后点击发布，**无需修改主站代码或重新部署主站**。
3. **例外路径 — 主站代码 PR 集成（仅用于新增全新 `native` Vue 渲染器）**：
   - 仅当作品需要全新 `native` Vue 渲染器（如深度共享宿主组件或路由状态）时，才将纯引擎目录（`src/engine/`）与可复用 Stage 组件（`src/components/<Work>Stage.vue`）同步至主站展品组件目录（**不要**复制源项目的 `App.vue`、`main.ts` 或 `index.html`），在主站安装所需依赖并提交 PR 走常规发版；后续内容与素材更新仍通过 B 端后台免发版完成。

### Phase 4：展馆端构建与实机交互验收
1. 在目标展馆仓库运行单元测试与生产构建（如 `pnpm test`、`pnpm typecheck`、`pnpm build`），确认零 TypeScript 与打包报错。
2. 启动本地预览并在真实浏览器中完成实机验收：
   - **桌面端与移动端视图**：检查展品画框无裁切、无横向溢出、工具栏不遮挡主体；
   - **网络与控制台**：确认 `manifest.json`、贴图、音频全部 HTTP 200（零 404 / CORS 报错），控制台零未捕获异常与 WebGL 警告；
   - **生命周期防泄漏压测**：连续在「展馆首页 ↔ 展品详情页」往返切换 **3 次以上**，确认画面正常重载、无重复事件触发、无 `Too many active WebGL contexts` 警告；
   - **交互与开关全量核对**：验证核心交互（翻页/拖拽/视角预设/工艺开关/快捷键/悬浮提示）在展馆容器内全部响应正常。

---

## 3. 常见问题与排障速查

| 现象 | 常见原因 | 解决方案 |
| :--- | :--- | :--- |
| 上架展馆后贴图全部 404 | 组件内硬编码 `/book/...` 根路径或未走 `assetBaseUrl` | 统一改为 `resolveAssetUrl(props.assetBaseUrl, relPath)`，通过 `exhibit_audit.py audit` 复检 |
| 展品在展馆详情页撑破布局或出现双滚动条 | 遗留独立站点的 `100vw` / `100vh` 或全局 `body` 样式 | 将 Stage 根容器改为 `width: 100%; height: 100%`，并移除对 `html`/`body` 的侵入样式 |
| 多次进出详情页后画面黑屏或报 `Context Lost` | `onBeforeUnmount` 未释放 `WebGLRenderer` / `Texture` / `ResizeObserver` | 在引擎 `dispose()` 中彻底释放 GPU 资源并移除 DOM Canvas 与 `window` 事件监听 |
| 媒体包体积过大、加载缓慢 | 把 `assets-source/` 原始未压缩 PNG 一并上传了对象存储 | 使用 `exhibit_audit.py stage-bundle` 仅打包 `manifest.json` 引用的运行时文件，并将大图优先转为 WebP |
| 跨站 CDN 加载贴图触发 WebGL CORS 报错 | 对象存储桶未返回 `Access-Control-Allow-Origin` 或 `TextureLoader` 未设置跨域 | 在对象存储配置只读 CORS 头，并确保 `TextureLoader` 使用 `crossOrigin = 'anonymous'` |

---

## 4. 上架前自检清单

- [ ] `exhibit_audit.py audit --src <exhibit_project_dir>` 退出码为 `0`（零断链、中英文 `specs` 对齐、`iframe` 共享依赖 `importmap` 就绪、零硬编码本机路径、零敏感信息）。
- [ ] 封面图为 16:9 比例且静态托管已开启只读 CORS，兼容 Canvas 2D 社交分享海报与动态 OG 卡片。
- [ ] Stage 组件已暴露 `assetBaseUrl` prop，容器自适应父容器（无 `100vw`/`100vh` 锁死），首页 `featured` 工具条符合暗色毛玻璃 + 香槟金 `#f2c572` 规范。
- [ ] WebGL / Canvas / Audio / ResizeObserver / 全局事件监听均在组件卸载时完整释放，连续进出详情页 3 次无上下文泄漏。
- [ ] 已通过 `exhibit_audit.py stage-bundle` 产出纯运行时媒体交付包与 `bundle-report.json` 并上传至 `works/<id>/<version>/`，未混入原始创作底稿。
- [ ] 已通过展馆 B 端后台预览 + 双语 Publish Diff 完成免发版上架（若新增 `native` 渲染器，主站 `test` / `build` 全绿），桌面与移动实机预览零 404、零控制台报错。
