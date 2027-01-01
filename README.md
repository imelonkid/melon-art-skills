**English** / [简体中文](README.zh-CN.md)

# Melon Art Skills

Spin a tiny island in your browser. Follow the wooden steps from the dock to the lighthouse, then switch to night and watch the cottage windows glow. Ten agent skills help you create images, films and interactive exhibits.

**[Download the kit](https://github.com/imelonkid/melon-art-skills/archive/refs/heads/main.zip)**　/　[Watch 10 seconds](assets/showcase/pocket-landscapes.mp4)　/　[Explore the ten skills](#available-skills)　/　[Install](#installation)

![The Lantern Cape in daylight, with a striped lighthouse, a cottage and a sailboat beside the dock](assets/showcase/lantern-cape.jpg)

## Try Pocket Landscapes

Unzip the kit and run these commands from the repository root. You'll need Node.js 20+, npm, Python 3 and a browser with WebGL2. The demo runs locally without an agent or API key.

```sh
cd skills/ai-diorama-studio
npm ci
npm start
```

Open [Pocket Landscapes](http://127.0.0.1:8080/examples/miniature-scene/). Drag to orbit the island and select **Night**. Try **Lamp mask** to see which windows emit light. Return to **Full color**, choose **Day**, then select **Mesa** to find the observatory across the bridge.

| Lantern Cape at night | Ochre Observatory by day |
| --- | --- |
| ![Light spills from the tower and the cottage](assets/showcase/lantern-cape-night.jpg) | ![A telescope above two sandstone cliffs joined by a bridge](assets/showcase/ochre-observatory.jpg) |

[Read the scene code](skills/ai-diorama-studio/examples/miniature-scene/) · [Compare camera angles and lighting](skills/ai-diorama-studio/guides/visual-review.md)

## More from the studios

| [Storyboard a paper plane’s flight](skills/ai-video-studio/SKILL.md) | [Draw PIKO from several angles](skills/ai-image-studio/SKILL.md) |
| --- | --- |
| ![Paper plane short film](assets/showcase/video-paper-plane.webp) | ![PIKO the mechanical cat in multiple views](assets/showcase/image-piko.webp) |
| **[Move a light through a study](skills/ai-relight-studio/SKILL.md)** | **[Check a Live2D character’s layers](skills/ai-live2d-studio/SKILL.md)** |
| ![Study illustration for interactive relighting](assets/showcase/relight-study.webp) | ![Original, recomposed portrait and difference map](assets/showcase/live2d-qa.webp) |

**[Sculpt two faces of the same age](skills/ai-face-studio/SKILL.md)**

![Two adult heads in front view and profile at the same scale](skills/ai-face-studio/guides/pair-silhouette.jpg)

[Compare six angles](skills/ai-face-studio/guides/pair-portraits.jpg) and [see how the ear folds back](skills/ai-face-studio/guides/ear-fold.jpg). Use [matched views of your own models](skills/ai-face-studio/guides/visual-review.md#同机位审图工具) to check which features survive a revision.

**[Compare three hairstyles from matching angles](skills/ai-hair-studio/SKILL.md)**

![Folded crown, topknot and wrapped bun from two angles](skills/ai-hair-studio/guides/studies.jpg)

## Available skills

Use any of the eight studios on its own. The two exhibit skills help you set up a project and prepare a gallery draft.

| Skill | What you can make or check |
| --- | --- |
| [`ai-diorama-studio`](skills/ai-diorama-studio/SKILL.md) | Model a miniature in Three.js, inspect it in clay and compare day and night views. |
| [`ai-face-studio`](skills/ai-face-studio/SKILL.md) | Sculpt distinct faces for your scene, refine a character’s features and compare two heads in clay and silhouette. |
| [`ai-hair-studio`](skills/ai-hair-studio/SKILL.md) | Shape hairlines, knots, eyebrows and facial hair. Compare the same pose in color and clay. |
| [`ai-painted-studio`](skills/ai-painted-studio/SKILL.md) | Build a painting from 3D brushstrokes, reveal it with a gesture and export a looping film. |
| [`ai-relight-studio`](skills/ai-relight-studio/SKILL.md) | Relight an illustration with depth and normal maps. Add an optional emission map for lights after dark. |
| [`ai-image-studio`](skills/ai-image-studio/SKILL.md) | Make a character sheet or icon set. Check silhouettes at 25% scale and values in grayscale. |
| [`ai-live2d-studio`](skills/ai-live2d-studio/SKILL.md) | Separate a portrait into layers, compare the composite with the original and export a grouped PSD. |
| [`ai-video-studio`](skills/ai-video-studio/SKILL.md) | Plan shots, review takes, set spending limits and render a short film locally with FFmpeg. |
| [`exhibit-init`](skills/exhibit-init/SKILL.md) | Start a bilingual interactive exhibit with a design page, stage controls and a manifest. |
| [`exhibit-publish`](skills/exhibit-publish/SKILL.md) | Audit the bundle and prepare a gallery draft for review. The author publishes it manually. |

## Installation

Choose your platform below. Once installed, try asking your agent to build a variation.

> Use `ai-diorama-studio` to build a hilltop windmill in a new project. Show me one daylight view and one clay view from the same angle before adding more buildings.

### Install by platform

<details>
<summary>Antigravity</summary>

```sh
agy plugin install https://github.com/imelonkid/melon-art-skills
```

</details>

<details>
<summary>Claude Code (run inside a session)</summary>

```text
/plugin marketplace add imelonkid/melon-art-skills
/plugin install melon-art-skills@melon-art-skills
```

</details>

<details>
<summary>Cursor (run in editor command chat)</summary>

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

### Local install for contributors

```bash
git clone https://github.com/imelonkid/melon-art-skills.git ~/Workspace/melon-art-skills
~/Workspace/melon-art-skills/install.sh
```

`install.sh` symlinks `skills/*` into `~/.claude/skills`, `~/.codex/skills`, and `~/.gemini/config/skills` (backing up any conflicting entries under `skills-backup/<timestamp>/`) and activates the repository's pre-commit secret-scanning hook.

<details>
<summary>Video production and budget controls</summary>

![Two paths from storyboard to local render](assets/video-pipeline-pulse.svg)

**Try a shot by hand.** Explore a style or refine a keyframe in an interactive tool. Save the result in your project's `assets/` directory and sync subscription credits with `quota_guard.py sync`.

**Produce a batch.** Preview the jobs with `produce.py --dry-run`. Before paid API calls, `quota_guard.py check` stops the batch if spending would exceed the cap or usage cannot be verified.

For either path, review takes with `build_preview.py`, redo individual shots and use `render.py` to assemble the film locally with FFmpeg. [Open the video guide](skills/ai-video-studio/SKILL.md)

</details>

## Dependencies

- **Core Runtime**: `python3` (project initialization, prompt compilation, review/contact-sheet/relight HTML builders, exhibit contract auditing/bundling, and status queries across the Python-based skills use the Python standard library with zero pip dependencies); `ai-video-studio` local rendering and video preprocessing require `ffmpeg` / `ffprobe`.
- **WebGL2 Painted Worlds Runtime (Optional)**: `ai-painted-studio` offline HTML bundling (`build.mjs`) requires `node` (Node 20+); headless frame/film rendering and interactive regression tests (`render.mjs`, `sheet.mjs`, `check.mjs`, `test-pages.mjs`) additionally require `puppeteer-core` (`npm install` in `skills/ai-painted-studio/scripts/`), Chrome/Chromium, and `ffmpeg` / `ffprobe`.
- **Miniature scenes (optional)** require Node 20+, npm, Python 3 and WebGL2. Run `npm ci` in `skills/ai-diorama-studio/`. For capture and review, also run `npx playwright install chromium`.
- **3D face studies (optional)** use Node 20+, npm and WebGL2. In `skills/ai-face-studio/`, run `npm ci` and `npx playwright install chromium`. Compare two aligned static GLBs with `npm run pair -- --left A.glb --right B.glb --out review-01`. For the separate [diagnostic exercises](http://127.0.0.1:8082/examples/face-study/?lang=en), run `npm start` with Python 3 available.
- **3D hair studies (optional)** use the same runtime. In `skills/ai-hair-studio/`, run `npm ci` and `npm start`, then open [Hair studies](http://127.0.0.1:8081/examples/hair-study/). Select **Topknot** and **Face** to inspect the brows and moustache. For matched captures, run `npx playwright install chromium`.
- **Image Processing & PSD Export (Optional)**: `pip install pillow numpy psd-tools watchdog` — `ai-live2d-studio` chroma keying, compositing, and QA auditing use `pillow` + `numpy` (grouped `.psd` export uses `psd-tools`, live folder watching uses `watchdog`); `ai-image-studio` `favicon` bundling and `webp` export support `pillow` (`webp` also falls back automatically to local `cwebp` or `ffmpeg`).
- **Cloud Automated Production (Optional)**: Required only when using `ai-video-studio` Channel B (Tier 2), via the `gemini-api` CLI and your API key. Keep credentials strictly in local environment variables or your OS keychain — never write keys into project files or repositories.

## Testing & Secret Scanning

```bash
python3 -m unittest discover -s tests -v
bash scripts/scan-secrets.sh
```

## License

[MIT](LICENSE)
