---
name: exhibit-publish
description: 通用 AI 展品组件化封装与展馆上架工作流，适用于「发布新展品」「上架展馆」「组件化上架」「把作品做成展馆组件」「exhibit-publish」等场景：对独立互动/3D/2.5D/Live2D/图文作品执行组件契约体检（assetBaseUrl 注入、声明式 manifest.json、WebGL/音频生命周期清理与零敏感信息检查）、生成通用展品卡片清单（exhibit.json）与运行时媒体交付包，并完成展馆组件集成与实机交互验收。不用于从零生图或角色三视图制作（改用 ai-image-studio）、多镜头动态影片生产与剪辑（改用 ai-video-studio）、2.5D 单图深度/法线重打光资产提取（改用 ai-relight-studio）或 Live2D 15/31 层角色拆件（改用 ai-live2d-studio）。
---

# exhibit-publish（展品组件化封装与展馆上架工作流）

> [!IMPORTANT]
> **最高优先级红线（始终生效）**：
> 1. **组件契约优先，不整站硬拷**：独立作品必须拆分为「纯引擎 + 可复用 Stage 组件（如 `<Work>Stage.vue`）+ 声明式 `manifest.json`」，严禁把独立 `App.vue` 全局外壳、`100vw/100vh` 锁死布局或硬编码根路径直接揉进展馆。
> 2. **媒体基址必须可注入（`assetBaseUrl`）**：组件内所有贴图、视频、音频、清单路径一律经 `assetBaseUrl` 解析，支持本地 `./` 与远端 CDN/对象存储零代码切换，禁止写死本机路径或私有桶名。
> 3. **WebGL/音频生命周期严格回收**：组件卸载（`onBeforeUnmount` / `disconnectedCallback`）必须释放 Renderer、Geometry、Texture、ResizeObserver、AudioContext 与全局事件监听，杜绝展馆多次进出详情页导致 WebGL Context 泄漏。
> 4. **开源与零敏感红线**：展品清单、教程片段与组件代码中严禁残留 API Key、私有域名、主机坐标、个人订阅账单或本机绝对路径。
> 5. **先体检再上架，先实机再发版**：上架展馆前必须过 `exhibit_audit.py` 组件契约体检与素材完整性校验，集成后必须在展馆详情页实机验证桌面/移动视图零 404、零控制台报错。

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
5. **相对构建兼容**：
   - 若独立仓库使用 Vite，保持 `base: './'` 相对路径构建，保证独立预览与子路径嵌入行为一致。

改造完成后再次运行 `exhibit_audit.py audit`，确保退出码为 `0`（零硬性错误）。

### Phase 3：展馆组件集成与媒体分发
1. **同步引擎与 Stage 组件**：
   - 仅将源项目的纯引擎目录（如 `src/engine/`）、可复用 Stage 组件（如 `src/components/<Work>Stage.vue`）及对应样式同步至目标展馆的展品组件目录；**不要**复制源项目的 `App.vue`、`main.ts` 或 `index.html`。
   - 在展馆工程中检查依赖版本（如 `three`、`@types/three`）并统一通过展馆包管理器安装。
2. **整理并分发运行时媒体包**：
   - 运行 `exhibit_audit.py stage-bundle --src <exhibit_project_dir> --manifest <rel_manifest> --out <bundle_dir>`，仅拷贝 `manifest.json` 实际引用的运行时文件并生成带 SHA-256 校验信息的 `bundle-report.json`（自动排除 `assets-source/` 原始稿与未引用冗余文件）。
   - 将 `<bundle_dir>` 交由目标展馆自身的媒体同步脚本或静态托管流程上传至对象存储 / CDN 前缀，并记录最终公开可访问的只读基址。
3. **登记展馆作品注册表**：
   - 在目标展馆的作品数据清单/注册表中新增展品条目，配置封面图、分类标签、文案介绍与 `<Work>Stage` 组件挂载点，并通过 `:asset-base-url` 传入展馆环境对应的媒体前缀。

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

- [ ] `exhibit_audit.py audit --src <exhibit_project_dir>` 退出码为 `0`（零断链、零硬编码本机路径、零敏感信息）。
- [ ] Stage 组件已暴露 `assetBaseUrl` prop，且容器尺寸完全自适应父容器（无 `100vw`/`100vh` 锁死）。
- [ ] WebGL / Canvas / Audio / ResizeObserver / 全局事件监听均在组件卸载时完整释放，连续进出详情页 3 次无上下文泄漏。
- [ ] 已通过 `exhibit_audit.py stage-bundle` 产出纯运行时媒体交付包与 `bundle-report.json`，未混入原始创作底稿。
- [ ] 目标展馆端 `test` / `build` 全绿，桌面与移动实机预览零 404、零控制台报错。
