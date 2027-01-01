[English](README.md) / **简体中文**

# Melon Art Skills

在浏览器里转动一座小岛，沿着码头的木梯望向灯塔。切到夜晚，小屋的窗户就亮了。用这十个技能，你可以和 AI 一起画插画、拍短片、做能亲手把玩的互动展品。

**[下载 ZIP](https://github.com/imelonkid/melon-art-skills/archive/refs/heads/main.zip)**　/　[10 秒演示](assets/showcase/pocket-landscapes.mp4)　/　[十个技能](#按作品选技能)　/　[安装](#安装)

![白天的灯塔岬，红白条纹灯塔旁有一座小屋，木码头边停着帆船](assets/showcase/lantern-cape.jpg)

## 试玩口袋风景

解压工具包，在仓库根目录执行以下命令。需要 Node.js 20+、npm、Python 3 和支持 WebGL2 的浏览器。示例可以在本地独立运行，无需安装 Agent 或配置 API 密钥。

```sh
cd skills/ai-diorama-studio
npm ci
npm start
```

打开[口袋风景](http://127.0.0.1:8080/examples/miniature-scene/)，拖动小岛换个角度，点 **Night** 看灯塔亮起。选 **Lamp mask**，看看哪些窗户在发光。切回 **Full color** 和 **Day**，再点 **Mesa**，看看峡谷木桥另一头的天文台。

| 入夜的灯塔岬 | 日光下的赤岩天文台 |
| --- | --- |
| ![灯塔和小屋的窗户透出暖光](assets/showcase/lantern-cape-night.jpg) | ![两座砂岩台地之间架着木桥，天文望远镜从穹顶探出](assets/showcase/ochre-observatory.jpg) |

[看场景源码](skills/ai-diorama-studio/examples/miniature-scene/) · [对比不同视角和光照](skills/ai-diorama-studio/guides/visual-review.md)

## 更多作品

| [为纸飞机的旅程画分镜](skills/ai-video-studio/SKILL.md) | [画出机械猫 PIKO 的不同侧面](skills/ai-image-studio/SKILL.md) |
| --- | --- |
| ![纸飞机动画短片](assets/showcase/video-paper-plane.webp) | ![机械猫 PIKO 多视图设定](assets/showcase/image-piko.webp) |
| **[移动书房里的光源](skills/ai-relight-studio/SKILL.md)** | **[检查 Live2D 角色拆件](skills/ai-live2d-studio/SKILL.md)** |
| ![用来交互打光的书房插画](assets/showcase/relight-study.webp) | ![角色原图、图层合成与差异热图](assets/showcase/live2d-qa.webp) |

**[做两个同龄人，试试只看侧脸能不能认出来](skills/ai-face-studio/SKILL.md)**

![两位成年人的正面和纯侧剪影，按同一尺度并排](skills/ai-face-studio/guides/pair-silhouette.jpg)

[从六个角度比较两人](skills/ai-face-studio/guides/pair-portraits.jpg)，再看[一只耳朵精修前后的转折](skills/ai-face-studio/guides/ear-fold.jpg)。也可以用[同机位审图工具](skills/ai-face-studio/guides/visual-review.md#同机位审图工具)检查自己的模型，看看修改后还保留了哪些特征。

**[从相同角度对照三种发式](skills/ai-hair-studio/SKILL.md)**

![折叠高髻、露额小髻和包巾后髻的侧前与斜后对照](skills/ai-hair-studio/guides/studies.jpg)

## 按作品选技能

八个创作工作坊可以单独使用。做互动展品时，另外两个技能可以帮你搭建项目、准备展馆草稿。

| 技能 | 可以试试 |
| --- | --- |
| [`ai-diorama-studio`](skills/ai-diorama-studio/SKILL.md) | 用 Three.js 搭一座微缩场景，用灰模检查轮廓，再对比昼夜光照。 |
| [`ai-face-studio`](skills/ai-face-studio/SKILL.md) | 按场景画风独立塑造三维人脸，精修局部，用同机位灰模与剪影检查结构和辨识度。 |
| [`ai-hair-studio`](skills/ai-hair-studio/SKILL.md) | 精修三维人物的发际线、鬓角、发髻、眉毛和胡须，在同一机位对照彩色与灰模。 |
| [`ai-painted-studio`](skills/ai-painted-studio/SKILL.md) | 用立体笔触画一幅画，让观众用手势揭开画面，还能导出循环短片。 |
| [`ai-relight-studio`](skills/ai-relight-studio/SKILL.md) | 用深度图和法线图给插画重新打光，配上自发光贴图，让夜里的灯亮起来。 |
| [`ai-image-studio`](skills/ai-image-studio/SKILL.md) | 画角色设定或成套图标，用 25% 缩略图看剪影，用灰度图看明暗。 |
| [`ai-live2d-studio`](skills/ai-live2d-studio/SKILL.md) | 拆分角色图层，对照原图检查合成结果，导出分组 PSD。 |
| [`ai-video-studio`](skills/ai-video-studio/SKILL.md) | 写分镜、审镜头、设定预算上限，用 FFmpeg 在本地渲染短片。 |
| [`exhibit-init`](skills/exhibit-init/SKILL.md) | 建立双语互动展品项目，生成设计页、舞台控件和资源清单。 |
| [`exhibit-publish`](skills/exhibit-publish/SKILL.md) | 检查展品包，准备展馆草稿并预检，正式发布由作者手动完成。 |

## 安装

按下方平台选择安装方式。装好后，可以让 Agent 试着做一个新场景。

> 用 `ai-diorama-studio` 在独立项目里做一座山顶风车。先给我看同一角度的白天彩色图和灰模图，确认后再加其他建筑。

### 按平台安装

<details>
<summary>Antigravity</summary>

```sh
agy plugin install https://github.com/imelonkid/melon-art-skills
```

</details>

<details>
<summary>Claude Code（在对话中执行）</summary>

```text
/plugin marketplace add imelonkid/melon-art-skills
/plugin install melon-art-skills@melon-art-skills
```

</details>

<details>
<summary>Cursor（在编辑器命令中执行）</summary>

```text
/add-plugin imelonkid/melon-art-skills
```

</details>

<details>
<summary>OpenAI Codex</summary>

```sh
codex plugin marketplace add imelonkid/melon-art-skills
codex plugin add melon-art-skills@melon-art-skills
```

</details>

<details>
<summary>Vercel skills CLI</summary>

```sh
npx skills add imelonkid/melon-art-skills
```

</details>

<details>
<summary>Context7 CLI</summary>

```sh
npx ctx7 skills install /imelonkid/melon-art-skills
```

</details>

### 本地开发安装

```bash
git clone https://github.com/imelonkid/melon-art-skills.git ~/Workspace/melon-art-skills
~/Workspace/melon-art-skills/install.sh
```

`install.sh` 会将 `skills/*` 统一软链至 `~/.claude/skills`、`~/.codex/skills` 与 `~/.gemini/config/skills`（冲突条目自动备份到 `skills-backup/<时间戳>/`），并启用本仓库的 pre-commit 敏感信息扫描钩子。

<details>
<summary>短片制作流程与预算控制</summary>

![从分镜到本地渲染的两种制作流程](assets/video-pipeline-pulse.zh-CN.svg)

**手动试镜头。** 探索风格、调整关键帧时，可以用交互工具逐张生成，把素材放回项目的 `assets/` 目录。订阅额度由 `quota_guard.py sync` 手动同步。

**批量制作。** 多镜头制作可以用 `produce.py --dry-run` 先检查任务。付费 API 调用前，`quota_guard.py check` 会核对预算。超出上限或无法核实用量时，任务会停止。

两种方式都可以用 `build_preview.py` 审片，单独返工某个镜头，最后用 `render.py` 调用本地 FFmpeg 输出影片。[查看视频工作坊](skills/ai-video-studio/SKILL.md)

</details>

## 依赖说明

- **基础运行环境**：`python3`（各 Python 技能的项目初始化、Prompt 编译、审片/审图/重打光 HTML 构建、展品契约体检/打包与状态查询均为纯标准库，零额外 pip 依赖）；`ai-video-studio` 的本地渲染与视频预处理需 `ffmpeg` / `ffprobe`。
- **WebGL2 笔触世界运行环境（可选）**：`ai-painted-studio` 单文件离线 HTML 打包（`build.mjs`）需 `node`（Node 20+）；无头静帧/成片渲染与交互回归测试（`render.mjs`、`sheet.mjs`、`check.mjs`、`test-pages.mjs`）另需 `puppeteer-core`（在 `skills/ai-painted-studio/scripts/` 执行 `npm install`）、Chrome/Chromium 与 `ffmpeg` / `ffprobe`。
- **微缩场景运行环境（可选）**需要 Node 20+、npm、Python 3 和 WebGL2。在 `skills/ai-diorama-studio/` 运行 `npm ci`，截图与审图另需 `npx playwright install chromium`。
- **三维面部审图（可选）**需要 Node 20+、npm 和 WebGL2。在 `skills/ai-face-studio/` 执行 `npm ci`、`npx playwright install chromium`。用 `npm run pair -- --left A.glb --right B.glb --out review-01` 对照已对齐的两份静态 GLB。另可在有 Python 3 的环境执行 `npm start`，打开[待修造型册](http://127.0.0.1:8082/examples/face-study/)练习诊断。
- **三维毛发示例（可选）**沿用上述运行环境。在 `skills/ai-hair-studio/` 执行 `npm ci`、`npm start`，打开[发型造型册](http://127.0.0.1:8081/examples/hair-study/)。选 **Topknot** 和 **Face** 查看眉毛和唇须。同机位截图另需 `npx playwright install chromium`。
- **图像处理与 PSD 导出（按需安装）**：`pip install pillow numpy psd-tools watchdog` — `ai-live2d-studio` 的绿幕抠图、合成与 QA 审计需 `pillow` + `numpy`（分组 `.psd` 导出需 `psd-tools`，实时目录监听需 `watchdog`）；`ai-image-studio` 的 `favicon` 打包与 `webp` 导出支持 `pillow`（`webp` 亦可自动回退至本机 `cwebp` 或 `ffmpeg`）。
- **云端自动化生产（可选）**：仅在启用 `ai-video-studio` 通道 B（Tier 2）时需要 `gemini-api` CLI 与对应 API Key；凭据须由本机环境变量或系统 Keychain 管理，严禁写入任何项目文件或仓库。

## 校验与测试

```bash
python3 -m unittest discover -s tests -v
bash scripts/scan-secrets.sh
```

## License

[MIT](LICENSE)
