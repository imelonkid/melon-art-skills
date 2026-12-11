---
name: ai-video-studio
description: 基于 Google AI 多模态生态（gemini-api CLI + 交互式生图/生视频通道 + 本地 FFmpeg）的通用 AI 影片生产工作流，内置独立视频项目目录隔离、分层预算熔断（Hard Stop）、云端资产生产与视频预处理脚本以及本地渲染闭环。适用于策划剧本分镜、制作任意题材的 AI 短片、宣传片、动画或分镜样片，以及控制生图/生视频/配音/配乐成本。不用于独立单图或三视图资产制作（改用 ai-image-studio）、2.5D 实时重打光（改用 ai-relight-studio）、Live2D 角色拆件（改用 ai-live2d-studio）或将作品组件化上架展馆（改用 exhibit-publish）。
---

# ai-video-studio（通用 AI 影片生产工作流）

> [!IMPORTANT]
> **最高优先级红线（始终生效）**：
> 1. **先预算门禁，再云端计费（Hard Stop）**：任何会消耗积分或 API 费用的调用前，必须先通过 `quota_guard.py check` 预检；返回非零退出码（`2` = 超出项目预算上限，`3` = 余额无法核验）时必须立即阻断后续调用，未经用户明确确认严禁绕过。
> 2. **物料彻底隔离**：严禁将任何特定影片的物料（`storyboard.json`、`budget.json`、`preview.html`、`jobs.json`、`assets/`、`output/`）写入 Skill 目录或公共脚本目录。
> 3. **先低清试拍，再升高清**：动态视频默认先用 `360p/720p` 验证构图、动作与角色一致性，经导演确认后再升级 `1080p/4K`。
> 4. **编辑重配音必剥离原声**：使用视频编辑模型对已有视频从零重做音效或配音时，必须先用 `prep_video.py --strip-audio` 剥离原音轨。
> 5. **凭据零落盘**：API Key 仅由本机环境变量或系统 Keychain 管理，严禁写入 `budget.json`、日志或项目仓库。

以「用户当导演把关，Agent 当技术制片兼剪辑师」的人机协同模式，通过 **目录彻底隔离 + 视觉圣经 + 分层预算熔断 + 云端生产执行层（`produce.py` / `prep_video.py`）+ 本地 FFmpeg 渲染闭环**，稳定产出多镜头、角色一致、可局部返工的 AI 影片。

---

## 1. 标准视频项目目录结构（强约束）

每部影片必须独立存放在导演指定的 `<video_project_dir>` 中：

```text
<video_project_dir>/
├── storyboard.json          # 本片唯一数据源（规格、视觉圣经、角色锚点、分镜、音轨）
├── budget.json              # 本片预算配置与消耗台账（严禁含明文 API Key）
├── preview.html             # 本地审片看板（由 build_preview.py 自动生成）
├── jobs.json                # 可选：produce.py 批量并发任务清单
├── assets/
│   ├── refs/                # 角色定妆照 / 道具 / 画风参考图（供视频模型多图锁一致性）
│   ├── images/              # 关键帧底图：shot_01.png, shot_02.png ...
│   ├── videos/              # 动态视频片段：shot_01.mp4, shot_02.mp4 ...
│   └── audio/               # 外挂音轨：bgm.wav(mp3), vo_XX.wav, sfx_XX.wav
└── output/                  # 渲染成片：v1.mp4, v2.mp4 ...（版本号自动递增）
```

所有脚本位于本技能目录的 `scripts/` 下（记作 `<skill_dir>/scripts/`），统一通过 `--project-dir <video_project_dir>` 操作目标项目：

- 初始化项目目录：`python3 <skill_dir>/scripts/init_project.py --dir <video_project_dir> --name <project_name> --resolution 1920x1080 --fps 24 --usd-limit 20 --credits-limit 500`
- 刷新审片看板：`python3 <skill_dir>/scripts/build_preview.py --project-dir <video_project_dir>`
- 预算预检与记账：`python3 <skill_dir>/scripts/quota_guard.py --project-dir <video_project_dir> <status|check|record|sync>`
- 源视频预处理：`python3 <skill_dir>/scripts/prep_video.py <src.mp4> --duration 10 --resolution 1280x720 --fps 24 [--strip-audio] -o <dst.mp4>`
- 云端批量/单任务生产：`python3 <skill_dir>/scripts/produce.py --project-dir <video_project_dir> (--type ... | --batch jobs.json --concurrency 3) [--dry-run]`
- 本地渲染成片：`python3 <skill_dir>/scripts/render.py --project-dir <video_project_dir>`

---

## 2. 分层生产通道与模型矩阵

按「**Tier 0 本地零成本 → Tier 1 交互式订阅通道 → Tier 2 自动化 API 通道**」分层选用，按项目需求与预算灵活搭配：

| 层级 | 对应工具 / 模型 | 适用环节与核心能力 | 预算台账账户 |
| :--- | :--- | :--- | :--- |
| **Tier 0（本地零成本）** | Agent 编排 + 本地 FFmpeg（`build_preview.py` / `prep_video.py` / `render.py`） | 剧本分镜、审片看板、源视频规整、裁剪/转场/混音/递增版本导出 | 0 外部费用 |
| **Tier 1（交互式通道）** | 网页端 / 客户端 / 内置生图工具（如 Google Flow、Gemini 网页端等） | 前期 ≤ 6 镜灵感试错、手动抽卡与可视化微调 | `subscription_credits`（台账模式） |
| **Tier 2 · 底图** | `gemini-nano-banana-3`（经 `produce.py --type image`） | 2K–4K 角色定妆照与关键帧、透明背景、局部重绘、批量并发 | `api_usd` |
| **Tier 2 · 视频** | `gemini-omni-1.2-flash`（经 `produce.py --type video`） | `360p` 试拍 → `1080p/4K` 终版、最多 6 参考图锁角色、首尾帧插值（3–10s）、续写、`--previous-interaction-id` 多轮微调 | `api_usd` |
| **Tier 2 · 音频** | `gemini-3.8-flash-tts` + `lyria-3.5`（经 `produce.py --type tts\|music`） | 多说话人对话与音色配音（VO）+ 立体声情绪配乐（BGM） | `api_usd` |

> 注：模型名称可通过 `produce.py --model <model_id>` 或 `jobs.json` 中的 `model` 字段随时覆盖，无需修改脚本。

---

## 3. 预算守卫与主动熔断协议（Budget Guard · 强制）

### 3.1 账户模式与计费核验
- **交互式订阅积分（`subscription_credits`）**：默认走 `mode: "ledger"` 本地台账，开片前与关键阶段请导演核对当前剩余积分并用 `quota_guard.py sync` 校准。
- **自动化 API 预算（`api_usd`）**：支持 `mode: "ledger"`（默认，按本项目 `budget_limit` 与 `initial_balance` 控费）或 `mode: "gcp_bigquery"`（接入官方 GCP Cloud Billing BigQuery Export）。
- 执行 Tier 2 API 前，先运行 `gemini-api whoami` 确认当前生效的 Key 来源与计费项目归属，并先用 `--dry-run` 离线核对请求参数。

### 3.2 主动中断（Hard Stop）触发条件与动作
只要出现以下任一情况，**必须立即阻断**后续所有计费调用：
1. `quota_guard.py check` 返回非零退出码（`2` = 超出项目预算或余额不足，`3` = 账单查询失败导致无法确认余额）。
2. 云端 API 返回 `429 Quota Exceeded`、`RESOURCE_EXHAUSTED` 或账单超限错误（报错经 `sanitize_error()` 脱敏后输出）。
3. 预估消耗会超出导演在 `budget.json` 中设定的上限。

**阻断后必须执行**：
1. 立即停止后续生成步骤，完整保留 `<video_project_dir>` 内已完成素材与进度。
2. 向导演输出简洁的**熔断报告**：已消耗额度、当前剩余额度、本次超出缺口。
3. 给出低成本降级建议（降 `360p` 试拍、切回交互式通道、精简镜头数、改静态底图 + FFmpeg 动效，或由导演显式调高 `budget.json` 上限）。
4. **未经导演明确批准，严禁绕过 `quota_guard.py` 继续发起计费调用。**

---

## 4. 分阶段制片 SOP

### Phase 0：环境与鉴权预检
- 检查本地 `ffmpeg`、`ffprobe` 与 `python3` 是否可用；若计划使用 Tier 2 API，检查 `gemini-api` CLI 并运行 `gemini-api whoami` 确认生效凭据归属。

### Phase 1：立项、确认目录与分镜编排（人工确认点）
在写入任何影片物料前，与导演确认：
1. **独立视频项目目录（`<video_project_dir>`）与项目名称（`<project_name>`）**。
2. **核心规格**：题材/情绪、目标总时长、镜头数、画幅（默认 `1920x1080`）与帧率（默认 `24fps`）。
3. **本项目预算上限**：确认 `api_usd` 与 `subscription_credits` 的项目上限和初始可用余额。

确认后运行 `init_project.py` 初始化目录，编写 `storyboard.json`（视觉圣经 `style_guide`、角色锚点 `characters`、分镜 `shots`、音轨骨架 `audio_tracks`），运行 `build_preview.py` 生成暖米白审片看板供导演拍板。

### Phase 2：关键帧底图与角色锚点制作（人工确认点）
- 小批量（≤ 6 镜）可走 Tier 1 交互式通道或直接用 `produce.py --type image`；批量并发或需统一参数时用 `produce.py --batch jobs.json`。
- 角色定妆照归档至 `assets/refs/`，分镜底图归档至 `assets/images/shot_XX.png`。
- 英文 `image_prompt` 推荐结构：`[Shot Size & Composition] + [Character/Subject Anchor] + [Action & Expression] + [Environment & Lighting] + [Style Guide Suffix]`。
- 完成后刷新 `preview.html` 供导演审定定妆与构图。

### Phase 3：动态视频生成、预处理与续写（先试拍、后升清）
- 批量并发、多图锁角色、首尾帧插值或增量微调走 `produce.py --type video` 或 `--batch jobs.json --concurrency 3`。
- 坚持**先 `360p` 试拍、导演确认后再升 `1080p/4K`**，单镜微调优先传 `--previous-interaction-id`。
- **已有视频编辑/续写必做预处理**：先用 `prep_video.py` 规整到 `<=10s / 720p / 24fps`；**若需模型从零重做音效/配音，必须加 `--strip-audio` 剥离原音轨**。
- 视频归档至 `assets/videos/shot_XX.mp4`，自动记账并刷新 `preview.html`。

### Phase 4：音频对齐（BGM / VO / SFX）
- 多角色对话/旁白走 `produce.py --type tts`（支持 `--multi-speaker`）；情绪配乐走 `produce.py --type music`；归档至 `assets/audio/`。
- 在 `storyboard.json` 配置 `start`、`duration`、`volume_db`、`fade_in`、`fade_out`（有人声旁白时 BGM 建议 `-14` ~ `-18 dB`；纯音乐建议 `-6` ~ `-10 dB`；保留某镜原声时设 `mute_original: false`）。

### Phase 5：本地 FFmpeg 渲染与局部返工闭环
1. 运行 `python3 <skill_dir>/scripts/render.py --project-dir <video_project_dir>` 导出递增版本（`output/v1.mp4`, `v2.mp4`…），强制输出 `H.264 (yuv420p) + AAC 192k + -movflags +faststart`。
2. **局部返工**：只修改 `storyboard.json` 对应镜头或用 `--previous-interaction-id` 微调单镜 → 刷新 `preview.html` → 重新渲染新版本对比，不动已确认镜头。

---

## 5. 交付前自检
- [ ] 所有物料隔离在 `<video_project_dir>` 内，Skill 目录保持纯净。
- [ ] `budget.json` 不含任何明文 API Key，且 `quota_guard.py --project-dir <dir> status` 已记录最新消耗。
- [ ] 需重做音效的编辑视频已走 `prep_video.py --strip-audio` 预处理。
- [ ] `storyboard.json` 与 `preview.html` 已同步，无缺失素材。
- [ ] 最新 `output/vN.mp4` 编码为 `H.264 (yuv420p) + AAC + -movflags +faststart`，时长、转场与音画同步正常。
