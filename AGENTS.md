# melon-art-skills 维护规范

给在本仓库工作的 AI 助手（Antigravity、Claude Code、Codex、Cursor 等）和人看。`CLAUDE.md` 引用本文件。

## 边界（强制）

平台项目地图见运维仓库 `$OPS_REPO/docs/09-projects.md`。

- **本项目负责**：通用 AI 视觉与多媒体创作 Agent Skills（`skills/`）、配套可执行脚本、多平台插件清单、本地安装脚本与敏感信息扫描。
- **本项目不负责**：工程与运维基线技能（→ `melon-skills`）；作品陈列站点与站点专属 OSS 上传脚本（→ `mk-banana-cook`）；运维事实与主机坐标（→ `melon-ops`）；可复用流水线（→ `melon-ci`）；门户（→ `melon-portal`）。
- **契约**：所有 skill 对外暴露的名称（创作工作坊类 `ai-<领域>-studio`、初始化/发布/策展/上架类动词短语如 `exhibit-init` / `exhibit-publish`）、脚本退出码契约（`0` 成功 / `1` 运行失败 / `2` 预算拦截或参数错误 / `3` 鉴权或依赖缺失）与多平台 manifest 版本号；改名或破坏性改动同步更新文档与单测。

## 仓库结构

```text
skills/<名>/SKILL.md        必需：frontmatter（name、description）+ 顶部 > [!IMPORTANT] 强护栏 + 正文
skills/<名>/scripts/        可选：可执行脚本，写文件/计费操作须有显式参数与门禁
plugin.json                 Antigravity 插件清单（指向同级 skills/）
.claude-plugin/             Claude Code 插件与市场清单（plugin.json、marketplace.json）
.cursor-plugin/plugin.json  Cursor 插件清单（显式指向 ./skills）
.codex-plugin/plugin.json   OpenAI Codex 插件清单（显式指向 ./skills）
.agents/plugins/            OpenAI Codex / Agent 市场清单（marketplace.json）
scripts/scan-secrets.sh     敏感信息扫描；.githooks/pre-commit 调用它
install.sh                  将 skills/ 软链到 Claude / Codex / Antigravity 并启用 pre-commit
tests/                      多平台清单一致性与各 skill 脚本单测
docs/MAINTAINING.md         维护者检查清单（不在 README.md 中引用）
```

## 一、敏感信息与个人数据：零容忍

本仓库为**公开仓库**，任何文件、任何提交都**不得**出现：

- 任何 API Key（`AIza*`、`AQ.*`、`sk-*`、`gh*_*`）、私钥、云厂商 AK/SK、OAuth token、密码
- 公网 IP（`127.0.0.1` 等本地示例除外）、服务器路径、私有端口与面板入口
- 手机号、身份证号、真实邮箱/账号
- 个人订阅账单细节（如具体个人赠金额度、个人信用卡扣款约定、个人本机绝对路径）

提交前 pre-commit 会运行 `scripts/scan-secrets.sh --staged`。**严禁用 `--no-verify` 绕过。** 确属误报的行在行尾加 `scan:allow` 并在提交信息中说明。

## 二、写 Skill 的约定

- 按交付物职责解耦，不把无关工作流塞进同一个 Skill：创作工作坊类沿用 `ai-<领域>-studio` 命名（如 `ai-image-studio`、`ai-video-studio`、`ai-relight-studio`、`ai-live2d-studio`、`ai-painted-studio`），初始化/发布/策展/上架类按动词短语命名（如 `exhibit-init`、`exhibit-publish`）。
- `description` 写清触发条件，并在末尾写明**负向边界路由**（如「不用于……，改用 `...`」），防止多 Skill 误触发。
- `SKILL.md` 顶部使用 `> [!IMPORTANT]` 固化最高优先级红线。
- 涉及云端计费调用的脚本必须先过预算门禁（`quota_guard.py`）且所有报错经脱敏函数处理，严禁泄露环境变量中的 Key。
- 面向外部用户的说明放 `README.md`，内部发版/基线维护说明放 `docs/MAINTAINING.md`（且不在 `README.md` 中引用）。

## 三、变更与同步检查

| 改了什么 | 必须同步 |
|---|---|
| 新增 / 改名 / 删除 skill | `README.md` 表格、对应 `tests/test_*.py` |
| 发版升版本号 | 同步更新全部 6 份 manifest 的 `version`（由 `tests/test_manifests.py` 校验） |
| 改动脚本参数或退出码 | `SKILL.md`、`tests/` |

## 四、提交规范

- 默认分支 `main`，PR 一律以 `main` 为目标；提交信息格式 `<类型>(<范围>): <中文描述>`。
- 提交前运行 `python3 -m unittest discover -s tests -v` 与 `bash scripts/scan-secrets.sh`。
