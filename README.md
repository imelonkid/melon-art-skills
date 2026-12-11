# melon-art-skills

面向 AI 视觉与多媒体创作的通用 Agent Skills 工具箱，采用「**一个交付形态一个 `*-studio` Skill**」的模块化结构，兼容 Antigravity、Claude Code、Cursor、OpenAI Codex 等多平台。

## 已上线 Skills

| Skill | 定位 | 核心能力 |
|---|---|---|
| [`ai-video-studio`](skills/ai-video-studio/SKILL.md) | AI 影片生产工作流 | 独立项目目录隔离、视觉圣经与分镜编排、暖米白审片看板、分层预算熔断、基于 `gemini-api` CLI 的云端资产生产与视频预处理、本地 FFmpeg 渲染闭环 |
| [`ai-image-studio`](skills/ai-image-studio/SKILL.md) | 通用 AI 静态视觉资产工作流 | 独立项目目录隔离、4 套预设（单图 / 三视图 / 透明吉祥物 / 图标组）、Style Bible 与 Prompt 批量编译、棋盘格审图联系表、多端 WebP 与 Favicon 套装导出 |
| [`ai-relight-studio`](skills/ai-relight-studio/SKILL.md) | 2.5D 实时重打光工作流 | 单图几何通道提示词编排（Albedo / Depth / Normal）、WebGL 64-step 光线步进与 IGN 抗条纹抖动、X/Y 法线翻转、1:1 卷帘对齐检视与离线单 HTML 打包 |
| [`ai-live2d-studio`](skills/ai-live2d-studio/SKILL.md) | Live2D 角色拆件与 PSD 流水线 | Stage 0 几何先验引导、`standard`（15 层）/ `pro`（31 层）语义拆件、`#00FF00` 绿幕自适应抠图与去溢色、肤色锚定、分组 PSD 导出与 IoU/MAE 质量审计 |

## `*-studio` 全家桶矩阵

| Skill | 覆盖范围 | 状态 |
|---|---|---|
| [`ai-video-studio`](skills/ai-video-studio/SKILL.md) | 剧本分镜、多参考图锁角色、视频/配音/配乐生成与 FFmpeg 渲染 | ✅ 已可用 |
| [`ai-image-studio`](skills/ai-image-studio/SKILL.md) | 独立 AI 生图：角色定妆照/三视图、透明底吉祥物与图标、风格圣经、WebP/Favicon 导出 | ✅ 已可用 |
| [`ai-relight-studio`](skills/ai-relight-studio/SKILL.md) | 单图几何通道提取（Albedo / Depth / Normal）+ WebGL 实时重打光交互 | ✅ 已可用 |
| [`ai-live2d-studio`](skills/ai-live2d-studio/SKILL.md) | 角色立绘几何先验提取、15/31 层语义部件拆件、分组 PSD 与边缘伪影 QA 审计 | ✅ 已可用 |

## 安装

### 方式一：多平台插件 / CLI 一键安装（一份 `skills/`，多端通用）

```bash
# Antigravity
agy plugin install https://github.com/imelonkid/melon-art-skills

# Claude Code（在对话中执行）
/plugin marketplace add imelonkid/melon-art-skills
/plugin install melon-art-skills@melon-art-skills

# Cursor（在编辑器命令中执行）
/add-plugin imelonkid/melon-art-skills

# OpenAI Codex
codex plugin marketplace add imelonkid/melon-art-skills
codex plugin add melon-art-skills@melon-art-skills

# Vercel skills CLI / Context7 CLI
npx skills add imelonkid/melon-art-skills --list
npx ctx7 skills install /imelonkid/melon-art-skills
```

### 方式二：本地工作区软链（开发者实时同步推荐）

```bash
git clone https://github.com/imelonkid/melon-art-skills.git ~/Workspace/melon-art-skills
~/Workspace/melon-art-skills/install.sh
```

`install.sh` 会将 `skills/*` 统一软链至 `~/.claude/skills`、`~/.codex/skills` 与 `~/.gemini/config/skills`（冲突条目自动备份到 `skills-backup/<时间戳>/`），并启用本仓库的 pre-commit 敏感信息扫描钩子。

## 依赖说明

- **基础运行环境**：`python3`（所有项目的初始化、Prompt 编译、审图/重打光 HTML 构建与状态查询均为纯标准库，无需额外 pip 依赖）；`ai-video-studio` 本地渲染与视频预处理需 `ffmpeg` / `ffprobe`
- **图像处理与 PSD 导出（可选 Python 依赖）**：按需安装 `pip install pillow numpy psd-tools watchdog` — `ai-live2d-studio` 绿幕抠图/合成/QA 审计需 `pillow` + `numpy`（分组 `.psd` 导出需 `psd-tools`，实时监听需 `watchdog`）；`ai-image-studio` 的 `favicon` 打包与 `webp` 导出支持 `pillow`（`webp` 亦可回退到本机 `cwebp` 或 `ffmpeg`）
- **云端自动化生产（可选）**：`gemini-api` CLI 与对应 API Key（凭据由本机环境变量或系统 Keychain 管理，严禁写入项目文件）

## 校验与测试

```bash
python3 -m unittest discover -s tests -v
bash scripts/scan-secrets.sh
```

## License

MIT
