# melon-art-skills

[English](README.md) | **简体中文**

[![Skills](https://img.shields.io/badge/Skills-8_Ready-2c7a5b?style=flat-square)](#已上线-skills-清单)
[![Platforms](https://img.shields.io/badge/Platforms-6_Agents-c97b18?style=flat-square)](#安装)
[![Core](https://img.shields.io/badge/Core-Python_3_Stdlib_%2B_FFmpeg-4a5568?style=flat-square)](#依赖说明)
[![License](https://img.shields.io/badge/License-MIT-6e6354?style=flat-square)](#license)

面向 AI 视觉与多媒体创作及展馆上架的通用 Agent Skills 工具箱。采用**按交付职责解耦**的模块化设计（`exhibit-init` 展品骨架初始化 + 5 套 `ai-*-studio` 创作工作坊 + `exhibit-publish` 展品组件化上架工作流），内置独立项目目录隔离、视觉圣经锚定、人工审片卡点与分层预算硬熔断机制；一份 `skills/` 兼容 **Antigravity、Claude Code、Cursor、OpenAI Codex、Vercel skills CLI 与 Context7 CLI** 六端即装即用。

---

## 真实案例展示（4-Studio Showcase）

以下缩略图均来自四套 `*-studio` 工作流的真实产出样例，涵盖动态影片、静态角色定妆、2.5D 实时重打光与 Live2D 角色拆件 QA 闭环：

<table width="100%">
  <tr>
    <td width="50%" valign="top">
      <a href="skills/ai-video-studio/SKILL.md">
        <img src="assets/showcase/video-paper-plane.webp" alt="ai-video-studio 纸飞机短片案例" width="100%" />
      </a>
      <br />
      <strong><a href="skills/ai-video-studio/SKILL.md"><code>ai-video-studio</code></a> · 多镜头 AI 动画短片</strong><br />
      <sub>视觉圣经锁定画风与角色锚点，支持免费交互试错与 API 并发双通道生产，经暖米白审片看板与本地 FFmpeg 渲染成片。</sub>
    </td>
    <td width="50%" valign="top">
      <a href="skills/ai-image-studio/SKILL.md">
        <img src="assets/showcase/image-piko.webp" alt="ai-image-studio 机械猫 PIKO 角色三视图定妆圣经" width="100%" />
      </a>
      <br />
      <strong><a href="skills/ai-image-studio/SKILL.md"><code>ai-image-studio</code></a> · 角色三视图与定妆圣经</strong><br />
      <sub>通过 <code>brief.json</code> 统一材质与比例约束，批量编译英文 Prompt 并导出多端 WebP / 透明底图标与 Favicon 套装。</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="skills/ai-relight-studio/SKILL.md">
        <img src="assets/showcase/relight-study.webp" alt="ai-relight-studio 古典书房 2.5D 实时重打光底图" width="100%" />
      </a>
      <br />
      <strong><a href="skills/ai-relight-studio/SKILL.md"><code>ai-relight-studio</code></a> · 2.5D 实时重打光展品</strong><br />
      <sub>从平光漫射 Albedo 底图 1:1 对齐提取 Depth / Normal 通道，生成 64-step 光线步进 + IGN 抗锯齿 WebGL 互动打光页。</sub>
    </td>
    <td width="50%" valign="top">
      <a href="skills/ai-live2d-studio/SKILL.md">
        <img src="assets/showcase/live2d-qa.webp" alt="ai-live2d-studio Live2D 拆件三联 QA 审计图" width="100%" />
      </a>
      <br />
      <strong><a href="skills/ai-live2d-studio/SKILL.md"><code>ai-live2d-studio</code></a> · Live2D 角色拆件与 QA 审计</strong><br />
      <sub>Stage 0 白模/语义分割先验引导 + <code>#00FF00</code> 绿幕抠图去溢色 + 分组 PSD 导出，自动输出原图 / 合成 / 5× 差分热力图与 IoU/MAE。</sub>
    </td>
  </tr>
</table>

---

## 完整 AI 视频生成双通道流程图

`ai-video-studio` 将影片制作拆分为「**立项分镜（Tier 0）→ 双通道资产生产（Tier 1 免费交互 / Tier 2 API 自动化）→ 预处理、审片返工与本地 FFmpeg 渲染（Tier 0）**」的完整闭环，所有云端计费均受 `quota_guard.py` 硬熔断门禁保护：

![AI 视频生成双通道电子脉冲流程图](assets/video-pipeline-pulse.zh-CN.svg)

### 双通道选型对照

| 维度 | 通道 A · 免费 / 交互式订阅通道（Tier 1） | 通道 B · API 收费自动化通道（Tier 2） |
| :--- | :--- | :--- |
| **计费与台账** | `$0` 额外 API 计费，走 `subscription_credits` 本地台账（`quota_guard.py sync` 校准） | 按用量计入 `api_usd` 台账（支持本地账本或 GCP BigQuery Export） |
| **核心工具 / 模型** | 内置生图工具、Google Flow、Gemini 网页端等可视化交互通道 | `gemini-api` CLI + `produce.py` 并发驱动 `gemini-nano-banana-3`、`gemini-omni-1.2-flash`、`gemini-3.8-flash-tts`、`lyria-3.5` |
| **预算保护机制** | 导演在关键阶段手动核对剩余积分并同步台账 | `produce.py` 强制前置 `quota_guard.py check` 硬熔断（`exit 2` 超预算 / `exit 3` 无法核验即触发 🔴 Hard Stop），支持 `--dry-run` 离线预演 |
| **核心优势** | 零脚本门槛、即时可视化抽卡微调、前期探索零 API 支出 | 支持批量并发（`--batch jobs.json --concurrency 3`）、最多 6 图锁角色、先 `360p` 试拍再升 `1080p/4K`、`--previous-interaction-id` 增量微调 |
| **何时选用** | **≤ 6 镜**前期灵感探索、风格定调、手动精修关键帧或触发熔断后的低成本降级 | **多镜头正式制作**、多角色强一致性、需要批量并发出图/生视频/配音/配乐及局部返工复现 |

> 两条通道产出的素材最终都会汇流到 `<video_project_dir>/assets/`，经 `prep_video.py --strip-audio`（编辑重配音前剥离原音轨）→ `build_preview.py`（暖米白审片看板与局部返工回路）→ `render.py`（本地 FFmpeg 零成本输出 `H.264 yuv420p + AAC 192k + faststart` 递增成片）。

---

## 已上线 Skills 清单

| Skill | 定位与覆盖范围 | 核心能力与内置护栏 | 状态 |
| :--- | :--- | :--- | :---: |
| [`ai-video-studio`](skills/ai-video-studio/SKILL.md) | AI 影片生产工作流（分镜、多图锁角色、视频/配音/配乐、FFmpeg 渲染） | 独立项目目录隔离、视觉圣经 `storyboard.json`、双通道分层控费与 `quota_guard.py` 硬熔断、`prep_video.py --strip-audio`、暖米白审片看板与本地渲染闭环 | ✅ 已可用 |
| [`ai-image-studio`](skills/ai-image-studio/SKILL.md) | 通用 AI 静态视觉资产工作流（单图、角色三视图、透明吉祥物、图标组） | 4 套预设模板、Style Bible 与 Prompt 批量编译、支持 25% 缩略、灰度、透明棋盘格与同尺寸叠合的审图联系表、多端 WebP 与 Favicon 套装导出 | ✅ 已可用 |
| [`ai-relight-studio`](skills/ai-relight-studio/SKILL.md) | 2.5D 实时重打光工作流（单图几何通道提取 + WebGL 动态阴影交互） | Albedo、Depth、Normal 与可选 Emission 提示词编排、昼夜滑块、解码尺寸检查、64-step 屏幕空间光线步进 + IGN 抗锯齿抖动、X/Y 法线翻转、1:1 拉帘比对与 `--inline` 离线单 HTML 打包 | ✅ 已可用 |
| [`ai-live2d-studio`](skills/ai-live2d-studio/SKILL.md) | Live2D 角色拆件与分组 PSD 流水线（支持导入 Cubism 绑骨） | Stage 0 白模/11 色语义分割先验、`standard`（15 层）/ `pro`（31 层）Prompt 模板、四角落自适应 `#00FF00` 绿幕抠图与 De-spill、肤色锚定、分组 PSD 导出与 IoU/MAE 三联 QA 审计 | ✅ 已可用 |
| [`ai-painted-studio`](skills/ai-painted-studio/SKILL.md) | 纯代码 WebGL2 3D 立体笔触画作工作流（零外部素材、单手势揭晓交互 + 循环成片） | 内置增强版 Painted World WebGL2 引擎（`PW.Film` + `PW.renderSound` + `dispose()`/`pause()`/`resume()`）、60fps 无缝循环 1080×1080 MP4 与程序化自然音景渲染、`--still`/`sheet`/`--seam`/`check`/`test-pages` 视觉 QA 闭环、单文件离线 HTML 打包、16:9 封面导出与 `exhibit-publish` 展馆移交 | ✅ 已可用 |
| [`ai-diorama-studio`](skills/ai-diorama-studio/SKILL.md) | Web 3D 微缩场景创作与视觉验收 | 两个原创 Three.js 场景、可复用造型工具、旋转与昼夜切换、灰模和灯光遮罩检查、多视角截图与灰度联系表 | ✅ 已可用 |
| [`exhibit-init`](skills/exhibit-init/SKILL.md) | AI 互动展品工程初始化与脚手架（默认推荐 `iframe` 或 `native` 模式） | `exhibit_init.py` 一键生成原生 `zh`/`en` 双语（`INIT.locale` + `SET_LOCALE`）、双舞台（`featured`/`detail`）暗色毛玻璃工具条契约、可注入 `assetBaseUrl` 与不可变版本路径、`iframe` 版本化 `_shared/vendor` `importmap` + `export-shared-vendor.mjs` 共享依赖导出、显式 `dispose()` 清理、可直通体检的 `exhibit.json` + `manifest.json`，并自动生成 Painted World 风格 HTML 设计提案（`docs/works/<id>.html`）幂等注册至 `docs/index.html` | ✅ 已可用 |
| [`exhibit-publish`](skills/exhibit-publish/SKILL.md) | 通用 AI 展品组件化封装与展馆全链路免发版上架工作流（3D / 2.5D / Live2D / 多媒体作品） | `exhibit_audit.py` 组件契约体检（`assetBaseUrl`、`manifest.json`、`exhibit.json` 与 `i18n.en`、`SET_LOCALE`/`locale`、`iframe` 共享依赖 `importmap`、`dispose()` 清理与零敏感扫描）、`scaffold-manifest`、`stage-bundle`，以及脱离特定 Agent 的 `publish_exhibit.py` 一键上架脚本（构建 → 体检 → 不可变版本冲突阻断 → `_shared/vendor` 增量上传与清单并集合并 → 对象存储 CORS 核验 → Streamable HTTP Admin MCP 写草稿与预检，最终发布留人工确认） | ✅ 已可用 |

---

## 安装

### 方式一：六端一键安装（一份 `skills/`，多平台通用）

```bash
# 1. Antigravity
agy plugin install https://github.com/imelonkid/melon-art-skills

# 2. Claude Code（在对话中执行）
/plugin marketplace add imelonkid/melon-art-skills
/plugin install melon-art-skills@melon-art-skills

# 3. Cursor（在编辑器命令中执行）
/add-plugin imelonkid/melon-art-skills

# 4. OpenAI Codex
codex plugin marketplace add imelonkid/melon-art-skills
codex plugin add melon-art-skills@melon-art-skills

# 5. Vercel skills CLI
npx skills add imelonkid/melon-art-skills --list

# 6. Context7 CLI
npx ctx7 skills install /imelonkid/melon-art-skills
```

### 方式二：本地工作区软链（开发者实时同步推荐）

```bash
git clone https://github.com/imelonkid/melon-art-skills.git ~/Workspace/melon-art-skills
~/Workspace/melon-art-skills/install.sh
```

`install.sh` 会将 `skills/*` 统一软链至 `~/.claude/skills`、`~/.codex/skills` 与 `~/.gemini/config/skills`（冲突条目自动备份到 `skills-backup/<时间戳>/`），并启用本仓库的 pre-commit 敏感信息扫描钩子。

---

## 依赖说明

- **基础运行环境**：`python3`（各 Python 技能的项目初始化、Prompt 编译、审片/审图/重打光 HTML 构建、展品契约体检/打包与状态查询均为纯标准库，零额外 pip 依赖）；`ai-video-studio` 的本地渲染与视频预处理需 `ffmpeg` / `ffprobe`。
- **WebGL2 笔触世界运行环境（可选）**：`ai-painted-studio` 单文件离线 HTML 打包（`build.mjs`）需 `node`（Node 20+）；无头静帧/成片渲染与交互回归测试（`render.mjs`、`sheet.mjs`、`check.mjs`、`test-pages.mjs`）另需 `puppeteer-core`（在 `skills/ai-painted-studio/scripts/` 执行 `npm install`）、Chrome/Chromium 与 `ffmpeg` / `ffprobe`。
- **微缩场景运行环境（可选）**需要 Node 20+、npm、Python 3 和 WebGL2。在 `skills/ai-diorama-studio/` 运行 `npm ci`，截图与审图另需 `npx playwright install chromium`。
- **图像处理与 PSD 导出（按需安装）**：`pip install pillow numpy psd-tools watchdog` — `ai-live2d-studio` 的绿幕抠图、合成与 QA 审计需 `pillow` + `numpy`（分组 `.psd` 导出需 `psd-tools`，实时目录监听需 `watchdog`）；`ai-image-studio` 的 `favicon` 打包与 `webp` 导出支持 `pillow`（`webp` 亦可自动回退至本机 `cwebp` 或 `ffmpeg`）。
- **云端自动化生产（可选）**：仅在启用 `ai-video-studio` 通道 B（Tier 2）时需要 `gemini-api` CLI 与对应 API Key；凭据须由本机环境变量或系统 Keychain 管理，严禁写入任何项目文件或仓库。

## 校验与测试

```bash
python3 -m unittest discover -s tests -v
bash scripts/scan-secrets.sh
```

## License

MIT
