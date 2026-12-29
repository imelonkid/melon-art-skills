# Third-Party Notices

This skill (`ai-painted-studio`) adapts the methodology, WebGL2 3D brushstroke engine, offline rendering pipeline, and procedural audio synthesis from **[leojhonson/painted-world](https://github.com/leojhonson/painted-world)**.

## Included / Adapted Components

- `engine/geometry.js`, `engine/builder.js`, `engine/kit.js`, `engine/renderer.js`, `engine/player.js`, `engine/sound.js`
  - Preserves upstream `PW.Film`, `PW.soundTrack`, and `PW.renderSound` offline WAV synthesis.
  - Extends `PW.Painter`, `PW.Sound`, and `PW.play()` with explicit `dispose()`, `pause()`, `resume()`, `setMuted()`, `ResizeObserver` container-responsive sizing, and 5-tier adaptive FPS quality scaling for gallery embedding.
- `scripts/build.mjs`, `scripts/render.mjs`, `scripts/sheet.mjs`, `scripts/check.mjs`, `scripts/test-pages.mjs`
  - Adapted to accept external `--scene <path>` inputs, `--cover16x9` gallery cover export, and isolated temporary directories.
- `guides/scene-template.js`, `guides/scene-api.md`, `guides/painting-and-motion.md`, `guides/review-checklist.md`

## Upstream License

```text
MIT License

Copyright (c) 2026 Painted World contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
