# melon-art-skills

面向 AI 视觉与多媒体创作的通用 Agent Skills 工具箱，采用「**一个交付形态一个 `*-studio` Skill**」的模块化结构，兼容 Antigravity、Claude Code、Cursor、OpenAI Codex 等多平台。

## 已上线 Skills

| Skill | 定位 | 核心能力 |
|---|---|---|
| [`ai-video-studio`](skills/ai-video-studio/SKILL.md) | AI 影片生产工作流 | 独立项目目录隔离、视觉圣经与分镜编排、暖米白审片看板、分层预算熔断、基于 `gemini-api` CLI 的云端资产生产与视频预处理、本地 FFmpeg 渲染闭环 |

## 规划中的 `*-studio` 矩阵

| Skill | 计划范围 | 状态 |
|---|---|---|
| `ai-video-studio` | 剧本分镜、多参考图锁角色、视频/配音/配乐生成与 FFmpeg 渲染 | ✅ 已可用 |
| `ai-image-studio` | 独立 AI 生图：角色定妆照/三视图、透明底图标、风格圣经、局部重绘与超分 | 🗓 规划中 |
| `ai-relight-studio` | 单图几何通道提取（Albedo / Depth / Normal）+ WebGL 实时重打光交互 | 🗓 规划中 |
| `ai-live2d-studio` | 角色立绘几何先验提取、15 层语义部件拆件与边缘伪影 QA 审计 | 🗓 规划中 |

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

- **本地渲染与视频预处理**：`ffmpeg` / `ffprobe`、`python3`（纯标准库，无需额外 pip 依赖）
- **云端自动化生产（可选）**：`gemini-api` CLI 与对应 API Key（凭据由本机环境变量或系统 Keychain 管理，严禁写入项目文件）

## 校验与测试

```bash
python3 -m unittest discover -s tests -v
bash scripts/scan-secrets.sh
```

## License

MIT
