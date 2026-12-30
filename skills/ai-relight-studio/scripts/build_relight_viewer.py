#!/usr/bin/env python3
"""从三张核心贴图与可选自发光贴图 生成 2.5D WebGL 实时重打光交互页（纯标准库，支持 --inline 零 CORS 单文件模式）。"""
import argparse
import base64
import html
import json
import os
import sys
from pathlib import Path

SUPPORTED_EXTS = (".png", ".webp", ".jpg", ".jpeg")
MIME_MAP = {
    ".png": "image/png",
    ".webp": "image/webp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def find_map_file(project_dir: Path, channel: str, configured: str | None = None) -> Path | None:
    if configured:
        cfg_path = Path(configured)
        candidate = cfg_path if cfg_path.is_absolute() else (project_dir / cfg_path)
        if candidate.is_file():
            return candidate
        if channel == "emission" and cfg_path != Path("maps/emission.png"):
            return None  # Never substitute an unrelated file for a custom lamp map.

    maps_dir = project_dir / "maps"
    for ext in SUPPORTED_EXTS:
        candidate = maps_dir / f"{channel}{ext}"
        if candidate.is_file():
            return candidate

    if maps_dir.is_dir():
        prefix = f"{channel}."
        for entry in sorted(maps_dir.iterdir()):
            if channel == "emission" and entry.stem.lower() != channel:
                continue
            if entry.is_file() and entry.name.lower().startswith(prefix) and entry.suffix.lower() in MIME_MAP:
                return entry
    return None


def encode_map_source(map_path: Path, output_path: Path, inline: bool) -> str:
    if inline:
        suffix = map_path.suffix.lower()
        mime = MIME_MAP.get(suffix, "application/octet-stream")
        raw = map_path.read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        return f"data:{mime};base64,{b64}"

    rel = os.path.relpath(map_path.resolve(), start=output_path.parent.resolve())
    return Path(rel).as_posix()


def load_project_config(project_dir: Path) -> dict:
    cfg_path = project_dir / "relight.json"
    if not cfg_path.is_file():
        return {}
    return json.loads(cfg_path.read_text(encoding="utf-8"))


def render_viewer_html(
    title: str,
    scene: str,
    albedo_src: str,
    depth_src: str,
    normal_src: str,
    inline: bool,
    defaults: dict,
    map_names: dict[str, str],
    emission_src: str | None = None,
) -> str:
    esc_title = html.escape(title)
    esc_scene = html.escape(scene)
    mode_badge = "离线单文件内联（Inline Base64 · 零 CORS）" if inline else "外部相对路径（建议经 HTTP 服务访问）"

    use_ign_default = bool(defaults.get("use_ign", True))
    flip_x_default = bool(defaults.get("flip_x", True))
    flip_y_default = bool(defaults.get("flip_y", False))
    light_z_default = float(defaults.get("light_z", 0.58))
    light_z_default = max(0.25, min(1.10, light_z_default))
    preset_default = str(defaults.get("color_preset", "warm"))
    if preset_default not in ("warm", "neutral", "moon"):
        preset_default = "warm"

    config_json = json.dumps(
        {
            "albedo": albedo_src,
            "depth": depth_src,
            "normal": normal_src,
            "emission": emission_src,
            "inline": inline,
            "defaults": {
                "useIgn": use_ign_default,
                "flipX": flip_x_default,
                "flipY": flip_y_default,
                "lightZ": round(light_z_default, 2),
                "preset": preset_default,
            },
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<link rel="icon" href="data:," />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{esc_title} · 2.5D 实时重打光交互页</title>
<style>
  :root {{
    --bg: #FAF8F4;
    --surface: #F3EFE7;
    --card: #FDFBF7;
    --border: rgba(46, 38, 28, 0.14);
    --text: #221E19;
    --muted: #6C6459;
    --amber: #D08922;
    --amber-deep: #965A0A;
    --green: #2C7A5B;
    --green-soft: rgba(44, 122, 91, 0.11);
    --red: #B54534;
    --red-soft: rgba(181, 69, 52, 0.10);
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "SF Pro Text", "Hiragino Sans GB", sans-serif;
    min-height: 100vh;
    padding: 24px 20px 44px;
    -webkit-font-smoothing: antialiased;
  }}
  .page {{
    max-width: 1120px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}
  .header {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 16px 20px;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    flex-wrap: wrap;
    gap: 12px;
  }}
  .header h1 {{
    margin: 0 0 4px;
    font-size: 20px;
    font-weight: 650;
    letter-spacing: -0.01em;
  }}
  .scene-desc {{
    margin: 0;
    font-size: 12.5px;
    color: var(--muted);
    max-width: 720px;
    line-height: 1.5;
  }}
  .meta-pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }}
  .pill {{
    font-family: var(--mono);
    font-size: 11px;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--muted);
  }}
  .pill.inline {{
    border-color: rgba(44, 122, 91, 0.36);
    background: var(--green-soft);
    color: var(--green);
  }}
  .stage-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 14px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .stage-frame {{
    position: relative;
    border-radius: 12px;
    overflow: hidden;
    background: #171411;
    border: 1px solid rgba(46, 38, 28, 0.2);
    aspect-ratio: 16 / 9;
    cursor: crosshair;
    user-select: none;
    touch-action: none;
  }}
  .stage-canvas {{
    width: 100%;
    height: 100%;
    display: block;
  }}
  .stage-badge {{
    position: absolute;
    top: 12px;
    left: 12px;
    background: rgba(20, 18, 16, 0.72);
    backdrop-filter: blur(8px);
    color: #F4EEE4;
    font-size: 12px;
    font-family: var(--mono);
    padding: 5px 12px;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    pointer-events: none;
    z-index: 4;
  }}
  .stage-modes {{
    margin-top: 10px;
    display: inline-flex;
    flex-wrap: wrap;
    gap: 4px;
    background: rgba(20, 18, 16, 0.76);
    backdrop-filter: blur(8px);
    padding: 4px;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.15);
    z-index: 5;
  }}
  .sm-btn {{
    border: none;
    background: transparent;
    color: rgba(244, 238, 228, 0.8);
    font-size: 12px;
    font-weight: 600;
    padding: 5px 11px;
    border-radius: 999px;
    cursor: pointer;
    transition: all 0.14s ease;
  }}
  .sm-btn:hover {{ color: #FFF; }}
  .sm-btn.active {{
    background: var(--amber);
    color: #1F1608;
  }}
  .error-banner {{
    display: none;
    position: absolute;
    inset: 0;
    background: rgba(20, 18, 16, 0.9);
    color: #F8EFE2;
    padding: 24px;
    align-items: center;
    justify-content: center;
    text-align: center;
    font-size: 14px;
    line-height: 1.7;
    z-index: 10;
  }}
  .error-banner.show {{ display: flex; }}
  .control-bar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 10px 14px;
  }}
  .ctrl-group {{
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }}
  .toggle-pill {{
    display: inline-flex;
    align-items: center;
    cursor: pointer;
    user-select: none;
  }}
  .toggle-pill input {{ display: none; }}
  .toggle-pill span {{
    font-size: 12px;
    font-weight: 600;
    padding: 5px 11px;
    border-radius: 999px;
    border: 1px solid rgba(181, 69, 52, 0.36);
    background: var(--red-soft);
    color: var(--red);
    transition: all 0.15s ease;
  }}
  .toggle-pill span.on {{
    border-color: rgba(44, 122, 91, 0.4);
    background: var(--green-soft);
    color: var(--green);
  }}
  .toggle-pill.axis span {{
    border-color: var(--border);
    background: var(--card);
    color: var(--muted);
  }}
  .toggle-pill.axis span.on {{
    border-color: rgba(208, 137, 34, 0.55);
    background: rgba(208, 137, 34, 0.14);
    color: var(--amber-deep);
  }}
  .color-group {{
    display: inline-flex;
    gap: 4px;
    background: var(--card);
    padding: 3px;
    border-radius: 999px;
    border: 1px solid var(--border);
  }}
  .cg-btn {{
    border: none;
    background: transparent;
    color: var(--muted);
    font-size: 12px;
    padding: 4px 11px;
    border-radius: 999px;
    cursor: pointer;
    transition: all 0.14s ease;
  }}
  .cg-btn.active {{
    background: var(--amber);
    color: #1F1608;
    font-weight: 600;
  }}
  .z-slider {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-family: var(--mono);
    font-size: 12px;
    color: var(--muted);
  }}
  .z-slider input {{
    width: 112px;
    accent-color: var(--amber);
  }}

  /* 1:1 Pixel-Alignment Split-Curtain Compare Overlay */
  .compare-panel {{
    display: none;
    flex-direction: column;
    gap: 10px;
  }}
  .compare-panel.active {{ display: flex; }}
  .compare-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
  }}
  .compare-head b {{
    font-family: var(--mono);
    font-size: 12px;
    color: var(--amber-deep);
    display: block;
  }}
  .compare-sub {{
    font-size: 12px;
    color: var(--muted);
  }}
  .compare-tabs {{
    display: inline-flex;
    flex-wrap: wrap;
    gap: 6px;
  }}
  .cc-btn {{
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--muted);
    font-size: 12px;
    padding: 5px 12px;
    border-radius: 999px;
    cursor: pointer;
  }}
  .cc-btn.active {{
    background: var(--amber);
    border-color: var(--amber);
    color: #1F1608;
    font-weight: 600;
  }}
  .cc-viewport {{ overflow: auto; }}
  .cc-viewport:has(.native) {{ max-height: 65vh; }}
  .cc-stage.native {{
    width: var(--map-width);
    height: var(--map-height);
    margin: auto;
    border: none;
    border-radius: 0;
    touch-action: auto;
  }}
  .native .cc-tag, .native .cc-knob {{ display: none; }}
  .cc-stage {{
    position: relative;
    border-radius: 12px;
    overflow: hidden;
    aspect-ratio: 16 / 9;
    cursor: ew-resize;
    user-select: none;
    touch-action: none;
    background: #171411;
    border: 1px solid rgba(46, 38, 28, 0.2);
  }}
  .cc-img {{
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
  }}
  .cc-overlay {{
    position: absolute;
    inset: 0;
  }}
  .cc-tag {{
    position: absolute;
    top: 12px;
    background: rgba(20, 18, 16, 0.78);
    color: #FAF7F2;
    font-family: var(--mono);
    font-size: 11px;
    padding: 4px 10px;
    border-radius: 6px;
    pointer-events: none;
  }}
  .cc-tag.left {{ left: 12px; }}
  .cc-tag.right {{ right: 12px; }}
  .cc-divider {{
    position: absolute;
    top: 0;
    bottom: 0;
    width: 2px;
    background: #F5BE4F;
    transform: translateX(-1px);
    box-shadow: 0 0 10px rgba(0, 0, 0, 0.5);
    pointer-events: none;
  }}
  .cc-knob {{
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    width: 34px;
    height: 34px;
    border-radius: 50%;
    background: #FDFBF7;
    color: #A9660A;
    border: 2px solid #CF8517;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 14px;
    font-weight: 700;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
  }}
  .cc-range-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    font-family: var(--mono);
    font-size: 11.5px;
    color: var(--muted);
  }}
  .cc-range-row input {{
    flex: 1;
    accent-color: var(--amber);
  }}
  .footer-info {{
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    font-family: var(--mono);
    font-size: 11px;
    color: var(--muted);
    padding: 0 4px;
  }}
  .sun-controls {{ display: flex; align-items: center; flex-wrap: wrap; gap: 8px; flex: 1 1 460px; font-size: 13px; }}
  #timeSlider {{ flex: 1 1 140px; min-width: 90px; accent-color: var(--amber); }}
  #emissionToggle {{ accent-color: var(--amber); }}
  #timeValue {{ min-width: 4ch; font-family: var(--mono); }}
  .footer-info {{ overflow-wrap: anywhere; }}
  @media (max-width: 640px) {{
    body {{ padding: 10px; }}
    .stage-modes {{ border-radius: 14px; display: flex; }}
    .sm-btn {{ flex: 1 0 auto; padding: 6px 8px; }}
    .stage-badge {{ display: none; }}
    .cc-tag {{ padding: 3px 5px; font-size: 10px; }}
    .cg-btn {{ padding: 4px 7px; }}
    .color-group {{ flex-wrap: wrap; }}
  }}
  .hidden {{ display: none !important; }}
</style>
</head>
<body>
  <div class="page">
    <header class="header">
      <div>
        <h1>{esc_title}</h1>
        <p class="scene-desc">{esc_scene}</p>
      </div>
      <div class="meta-pills">
        <span class="pill {'inline' if inline else ''}">{mode_badge}</span>
        <span class="pill">64-Step Raymarching + IGN</span>
      </div>
    </header>

    <section class="stage-card">
      <div id="webglSection">
        <div id="stageFrame" class="stage-frame">
          <canvas id="glCanvas" width="1280" height="720" class="stage-canvas"></canvas>
          <div id="stageBadge" class="stage-badge">移动鼠标打光 · 滚轮调 Z={light_z_default:.2f}</div>
          <div id="errorBanner" class="error-banner" role="alert"></div>
        </div>
        <div class="stage-modes" role="group" aria-label="视图模式切换">
          <button class="sm-btn active" type="button" data-mode="0">重打光</button>
          <button class="sm-btn" type="button" data-mode="5">昼夜</button>
          <button class="sm-btn" type="button" data-mode="1">原图 Albedo</button>
          <button class="sm-btn" type="button" data-mode="2">深度 Depth</button>
          <button class="sm-btn" type="button" data-mode="3">法线 Normal</button>
          {'<button class="sm-btn" type="button" data-mode="4">自发光 Emission</button>' if emission_src else ''}
          <button class="sm-btn" type="button" data-mode="compare" disabled>拉帘对齐</button>
        </div>
      </div>

      <div id="comparePanel" class="compare-panel">
        <div class="compare-head">
          <div>
            <b>1:1 像素对齐拉帘检验台</b>
            <span class="compare-sub">左右拖动分割线，核对前景与中景轮廓是否与 Albedo 像素级重合</span>
          </div>
          <div class="compare-tabs">
            <button id="cmpDepthBtn" class="cc-btn active" type="button">对比 Depth 深度图</button>
            <button id="cmpNormalBtn" class="cc-btn" type="button">对比 Normal 法线图</button>
            {'<button id="cmpEmissionBtn" class="cc-btn" type="button">对比 Emission 自发光图</button>' if emission_src else ''}
            <button id="nativeSize" class="cc-btn" type="button" aria-pressed="false">原尺寸 1:1</button>
            <button id="backToRelightBtn" class="cc-btn" type="button">返回查看器</button>
          </div>
        </div>
        <div class="cc-viewport">
          <div id="ccStage" class="cc-stage">
            <img id="ccRightImg" class="cc-img" alt="右侧对比通道" draggable="false" />
            <div id="ccOverlay" class="cc-overlay" style="clip-path: inset(0 48% 0 0);">
              <img id="ccLeftImg" class="cc-img" alt="左侧 Albedo 原图" draggable="false" />
            </div>
            <span class="cc-tag left">左侧 · ALBEDO 固有色</span>
            <span id="ccRightTag" class="cc-tag right">右侧 · DEPTH 灰度深度图</span>
            <div id="ccDivider" class="cc-divider" style="left: 52%;">
              <div class="cc-knob">⇄</div>
            </div>
          </div>
        </div>
        <div class="cc-range-row">
          <span>0%</span>
          <input id="ccSlider" type="range" min="0" max="100" step="0.5" value="52" aria-label="拉帘分割位置" />
          <span>100%</span>
        </div>
      </div>

      <div id="relightControls" class="control-bar">
        <div class="ctrl-group">
          <label class="toggle-pill" title="切换 64 步 IGN 软半影与原始 44 步硬锯齿">
            <input id="ignToggle" type="checkbox" {'checked' if use_ign_default else ''} />
            <span id="ignPill" class="{'on' if use_ign_default else ''}"></span>
          </label>
          <label class="toggle-pill axis" title="水平翻转法线 X 轴，修正 AI 提取法线左右反向">
            <input id="flipXToggle" type="checkbox" {'checked' if flip_x_default else ''} />
            <span id="flipXPill" class="{'on' if flip_x_default else ''}"></span>
          </label>
          <label class="toggle-pill axis" title="垂直翻转法线 Y 轴，修正上下受光反向">
            <input id="flipYToggle" type="checkbox" {'checked' if flip_y_default else ''} />
            <span id="flipYPill" class="{'on' if flip_y_default else ''}"></span>
          </label>
        </div>

        <div class="sun-controls hidden" id="sunControls">
          <button class="cc-btn" type="button" data-time="0">白昼</button>
          <button class="cc-btn" type="button" data-time="50">黄昏</button>
          <button class="cc-btn" type="button" data-time="100">夜晚</button>
          <input type="range" id="timeSlider" min="0" max="100" value="50" aria-label="昼夜进度" />
          <output id="timeValue" for="timeSlider">50%</output>
          {'<label><input id="emissionToggle" type="checkbox" checked /> 自发光</label>' if emission_src else ''}
        </div>
        <div class="ctrl-group" id="pointControls">
          <div class="color-group" role="group" aria-label="光源色温预设">
            <button class="cg-btn {'active' if preset_default == 'warm' else ''}" type="button" data-preset="warm">暖烛光</button>
            <button class="cg-btn {'active' if preset_default == 'neutral' else ''}" type="button" data-preset="neutral">中性棚拍</button>
            <button class="cg-btn {'active' if preset_default == 'moon' else ''}" type="button" data-preset="moon">冷月光</button>
          </div>
          <label class="z-slider">
            <span>Z 高度</span>
            <input id="zSlider" type="range" min="0.25" max="1.10" step="0.02" value="{light_z_default:.2f}" />
            <span id="zVal">{light_z_default:.2f}</span>
          </label>
        </div>
      </div>
    </section>

    <div class="footer-info">
      <span>贴图源：{" · ".join(html.escape(name) for name in map_names.values())}</span>
      <span>重打光模式可移动点光源，昼夜模式可拖动时间滑块。</span>
    </div>
  </div>

<script>
const RELIGHT_CONFIG = {config_json};

const COLOR_MAP = {{
  warm: [1.0, 0.78, 0.48],
  neutral: [0.98, 0.96, 0.92],
  moon: [0.64, 0.80, 1.0],
}};

const VERT_SRC = `
attribute vec2 aPos;
varying vec2 vUv;
void main() {{
  vUv = aPos * 0.5 + 0.5;
  vUv.y = 1.0 - vUv.y;
  gl_Position = vec4(aPos, 0.0, 1.0);
}}`;

const FRAG_SRC = `
precision highp float;
varying vec2 vUv;
uniform sampler2D uAlbedo;
uniform sampler2D uDepth;
uniform sampler2D uNormal;
uniform sampler2D uEmission;
uniform float uTimeOfDay;
uniform int uLamps;
uniform vec3 uLight;
uniform vec3 uColor;
uniform int uMode;
uniform int uUseIgn;
uniform int uFlipX;
uniform int uFlipY;
uniform vec2 uRes;

float ign(vec2 p) {{
  return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));
}}

void main() {{
  vec3 albedo = texture2D(uAlbedo, vUv).rgb;
  float depth = texture2D(uDepth, vUv).r;
  vec3 rawN = texture2D(uNormal, vUv).rgb * 2.0 - 1.0;

  if (uMode == 1) {{ gl_FragColor = vec4(albedo, 1.0); return; }}
  if (uMode == 2) {{ gl_FragColor = vec4(vec3(depth), 1.0); return; }}
  if (uMode == 3) {{ gl_FragColor = vec4(texture2D(uNormal, vUv).rgb, 1.0); return; }}

  if (uMode == 4) {{
    vec4 lamp = texture2D(uEmission, vUv);
    gl_FragColor = vec4(lamp.rgb * lamp.a, 1.0);
    return;
  }}

  float nx = uFlipX == 1 ? -rawN.x : rawN.x;
  float ny = uFlipY == 1 ? -rawN.y : rawN.y;
  vec3 N = normalize(vec3(nx, ny, max(rawN.z, 0.14)));

  // UV y increases downwards. The sky light has parallel rays, unlike the pointer.
  float sunset = smoothstep(0.0, 0.5, uTimeOfDay);
  float night = smoothstep(0.5, 1.0, uTimeOfDay);
  vec3 sun = mix(vec3(-0.42, -0.65, 0.86), vec3(-0.95, -0.12, 0.34), sunset);
  sun = mix(sun, vec3(0.65, -0.58, 0.55), night);
  vec3 pos = vec3(vUv.x, vUv.y, depth * 0.55);
  vec3 Lvec = uLight - pos;
  float dist = length(Lvec);
  vec3 L = normalize(uMode == 5 ? sun : Lvec);
  vec3 V = vec3(0.0, 0.0, 1.0);
  vec3 H = normalize(L + V);

  float diff = max(dot(N, L), 0.0);
  float spec = pow(max(dot(N, H), 0.0), 28.0) * 0.28;
  float atten = 1.0 / (1.0 + 2.2 * dist * dist);

  // Screen-space raymarching shadows: 64 steps + IGN vs raw 44 fixed steps
  vec3 rayEnd = uMode == 5
    ? vec3(vUv, depth) + sun * vec3(uRes.y / uRes.x, 1.0, 1.0) * 0.22
    : uLight;
  float receiver = smoothstep(0.08, 0.3, depth);
  float jitter = uUseIgn == 1 ? ign(gl_FragCoord.xy) : 0.0;
  float shadow = 1.0;
  for (int i = 1; i <= 64; i++) {{
    if (uUseIgn == 0 && i > 44) break;
    float denom = uUseIgn == 1 ? 64.0 : 44.0;
    float t = (float(i) - 1.0 + jitter) / denom;
    if (t <= 0.015 || t >= 0.985) continue;
    vec2 sUv = mix(vUv, rayEnd.xy, t);
    float rayZ = mix(depth, rayEnd.z, t);
    float occ = texture2D(uDepth, sUv).r - rayZ;
    // Limit directional screen-space shadows to nearby receivers. Fade at the
    // ray boundary and on the far background.
    float strength = uMode == 5
      ? receiver * (1.0 - smoothstep(0.0, 1.0, t))
      : 1.0;
    if (uUseIgn == 1) {{
      float penumbra = 0.014 + t * 0.055;
      shadow = min(shadow, 1.0 - strength * smoothstep(0.008, 0.008 + penumbra, occ));
    }} else {{
      if (occ > 0.012) {{
        shadow = min(shadow, 1.0 - strength);
        if (shadow == 0.0) break;
      }}
    }}
  }}
  shadow = mix(0.14, 1.0, shadow);

  if (uMode == 5) {{
    vec3 sky = mix(vec3(0.42, 0.49, 0.57), vec3(0.22, 0.14, 0.19), sunset);
    vec3 direct = mix(vec3(0.93, 0.83, 0.68), vec3(1.23, 0.47, 0.13), sunset);
    sky = mix(sky, vec3(0.025, 0.044, 0.102), night);
    direct = mix(direct, vec3(0.075, 0.16, 0.31), night);
    // Approximate linear-light compositing. Lamps are independent of cast shadows.
    vec3 radiance = pow(albedo, vec3(2.2)) * (sky + direct * diff * shadow);
    if (uLamps == 1) {{
      vec4 lamp = texture2D(uEmission, vUv);
      radiance += pow(lamp.rgb, vec3(2.2)) * lamp.a * smoothstep(0.28, 0.8, uTimeOfDay);
    }}
    gl_FragColor = vec4(pow(min(radiance, vec3(1.0)), vec3(1.0 / 2.2)), 1.0);
    return;
  }}

  vec3 ambient = albedo * vec3(0.11, 0.12, 0.15);
  vec3 lit = albedo * uColor * (diff * 1.45 + 0.12) * atten * shadow;
  vec3 highlight = uColor * spec * atten * shadow;

  float halo = exp(-dist * dist * 16.0) * 0.18;
  vec3 col = ambient + lit + highlight + uColor * halo;
  col = pow(clamp(col, 0.0, 1.0), vec3(0.95));
  gl_FragColor = vec4(col, 1.0);
}}`;

const state = {{
  mode: 0,
  useIgn: RELIGHT_CONFIG.defaults.useIgn,
  flipX: RELIGHT_CONFIG.defaults.flipX,
  flipY: RELIGHT_CONFIG.defaults.flipY,
  lightZ: RELIGHT_CONFIG.defaults.lightZ,
  preset: RELIGHT_CONFIG.defaults.preset,
  targetX: 0.36,
  targetY: 0.44,
  curX: 0.36,
  curY: 0.44,
  compareMode: false,
  compareRight: 'depth',
  splitPct: 52,
}};

const canvas = document.getElementById('glCanvas');
const stageFrame = document.getElementById('stageFrame');
const stageBadge = document.getElementById('stageBadge');
const errorBanner = document.getElementById('errorBanner');
const webglSection = document.getElementById('webglSection');
const comparePanel = document.getElementById('comparePanel');
const relightControls = document.getElementById('relightControls');

const ignToggle = document.getElementById('ignToggle');
const ignPill = document.getElementById('ignPill');
const flipXToggle = document.getElementById('flipXToggle');
const flipXPill = document.getElementById('flipXPill');
const flipYToggle = document.getElementById('flipYToggle');
const flipYPill = document.getElementById('flipYPill');
const zSlider = document.getElementById('zSlider');
const zVal = document.getElementById('zVal');

const ccStage = document.getElementById('ccStage');
const ccLeftImg = document.getElementById('ccLeftImg');
const ccRightImg = document.getElementById('ccRightImg');
const ccOverlay = document.getElementById('ccOverlay');
const ccDivider = document.getElementById('ccDivider');
const ccRightTag = document.getElementById('ccRightTag');
const ccSlider = document.getElementById('ccSlider');
const cmpDepthBtn = document.getElementById('cmpDepthBtn');
const cmpEmissionBtn = document.getElementById('cmpEmissionBtn');
const cmpNormalBtn = document.getElementById('cmpNormalBtn');
const backToRelightBtn = document.getElementById('backToRelightBtn');

ccLeftImg.src = RELIGHT_CONFIG.albedo;
ccRightImg.src = RELIGHT_CONFIG.depth;

function showError(msg) {{
  errorBanner.textContent = msg;
  errorBanner.classList.add('show');
}}

function syncControlLabels() {{
  ignPill.textContent = state.useIgn
    ? '✓ IGN 抗锯齿：开（64 步软半影）'
    : '✕ IGN 抗锯齿：关（44 步硬锯齿）';
  ignPill.classList.toggle('on', state.useIgn);

  flipXPill.textContent = state.flipX ? '法线 X 翻转 (uFlipX): 开' : '法线 X 翻转 (uFlipX): 关';
  flipXPill.classList.toggle('on', state.flipX);

  flipYPill.textContent = state.flipY ? '法线 Y 翻转 (uFlipY): 开' : '法线 Y 翻转 (uFlipY): 关';
  flipYPill.classList.toggle('on', state.flipY);

  zSlider.value = state.lightZ.toFixed(2);
  zVal.textContent = state.lightZ.toFixed(2);
  stageBadge.textContent = `移动鼠标打光 · 滚轮调 Z=${{state.lightZ.toFixed(2)}}`;
}}

function setSplit(pct) {{
  const clamped = Math.round(Math.min(100, Math.max(0, pct)) * 10) / 10;
  state.splitPct = clamped;
  ccOverlay.style.clipPath = `inset(0 ${{100 - clamped}}% 0 0)`;
  ccDivider.style.left = `${{clamped}}%`;
  ccSlider.value = String(clamped);
}}

function setCompareRight(channel) {{
  state.compareRight = channel;
  ccRightImg.src = RELIGHT_CONFIG[channel];
  ccRightTag.textContent = '右侧 · ' + channel.toUpperCase();
  cmpEmissionBtn?.classList.toggle('active', channel === 'emission');
  cmpDepthBtn.classList.toggle('active', channel === 'depth');
  cmpNormalBtn.classList.toggle('active', channel === 'normal');
}}

function setViewMode(modeValue) {{
  if (modeValue === 'compare') {{
    state.compareMode = true;
    webglSection.classList.add('hidden');
    relightControls.classList.add('hidden');
    comparePanel.classList.add('active');
  }} else {{
    state.compareMode = false;
    state.mode = Number(modeValue);
    webglSection.classList.remove('hidden');
    relightControls.classList.toggle('hidden', state.mode !== 0 && state.mode !== 5);
    document.getElementById('pointControls').classList.toggle('hidden', state.mode !== 0);
    document.getElementById('sunControls').classList.toggle('hidden', state.mode !== 5);
    stageBadge.classList.toggle('hidden', state.mode !== 0);
    comparePanel.classList.remove('active');
  }}
  document.querySelectorAll('.sm-btn').forEach((btn) => {{
    btn.classList.toggle('active', btn.dataset.mode === String(modeValue));
  }});
}}

document.querySelectorAll('.sm-btn').forEach((btn) => {{
  btn.addEventListener('click', () => setViewMode(btn.dataset.mode));
}});

backToRelightBtn.addEventListener('click', () => setViewMode(state.mode));
cmpDepthBtn.addEventListener('click', () => setCompareRight('depth'));
cmpNormalBtn.addEventListener('click', () => setCompareRight('normal'));

cmpEmissionBtn?.addEventListener('click', () => setCompareRight('emission'));

const timeSlider = document.getElementById('timeSlider');
const emissionToggle = document.getElementById('emissionToggle');
function setTime(value) {{
  timeSlider.value = value;
  document.getElementById('timeValue').textContent = value + '%';
  for (const btn of document.querySelectorAll('[data-time]')) {{
    btn.classList.toggle('active', btn.dataset.time === value);
  }}
}}
timeSlider.oninput = () => setTime(timeSlider.value);
for (const btn of document.querySelectorAll('[data-time]')) btn.onclick = () => setTime(btn.dataset.time);
setTime(timeSlider.value);

const nativeSize = document.getElementById('nativeSize');
nativeSize.onclick = () => {{
  const native = ccStage.classList.toggle('native');
  nativeSize.classList.toggle('active', native);
  nativeSize.setAttribute('aria-pressed', native);
}};

let draggingCurtain = false;
function updateCurtainFromClientX(clientX) {{
  const r = ccStage.getBoundingClientRect();
  if (r.width <= 0) return;
  setSplit(((clientX - r.left) / r.width) * 100);
}}
ccStage.addEventListener('pointerdown', (e) => {{
  if (e.pointerType === 'touch' && ccStage.classList.contains('native')) return;
  draggingCurtain = true;
  ccStage.setPointerCapture(e.pointerId);
  updateCurtainFromClientX(e.clientX);
}});
ccStage.addEventListener('pointermove', (e) => {{
  if (draggingCurtain) updateCurtainFromClientX(e.clientX);
}});
ccStage.addEventListener('pointerup', () => {{ draggingCurtain = false; }});
ccStage.addEventListener('pointercancel', () => {{ draggingCurtain = false; }});
ccSlider.addEventListener('input', (e) => setSplit(Number(e.target.value)));

ignToggle.addEventListener('change', (e) => {{
  state.useIgn = e.target.checked;
  syncControlLabels();
}});
flipXToggle.addEventListener('change', (e) => {{
  state.flipX = e.target.checked;
  syncControlLabels();
}});
flipYToggle.addEventListener('change', (e) => {{
  state.flipY = e.target.checked;
  syncControlLabels();
}});
zSlider.addEventListener('input', (e) => {{
  state.lightZ = Number(e.target.value);
  syncControlLabels();
}});
document.querySelectorAll('.cg-btn').forEach((btn) => {{
  btn.addEventListener('click', () => {{
    state.preset = btn.dataset.preset;
    document.querySelectorAll('.cg-btn').forEach((b) => b.classList.toggle('active', b === btn));
  }});
}});

function updatePointer(clientX, clientY) {{
  if (state.mode !== 0) return;
  const rect = canvas.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) return;
  state.targetX = Math.min(1, Math.max(0, (clientX - rect.left) / rect.width));
  state.targetY = Math.min(1, Math.max(0, (clientY - rect.top) / rect.height));
}}
stageFrame.addEventListener('pointermove', (e) => updatePointer(e.clientX, e.clientY));
stageFrame.addEventListener('pointerdown', (e) => updatePointer(e.clientX, e.clientY));
stageFrame.addEventListener('wheel', (e) => {{
  if (state.mode !== 0) return;
  e.preventDefault();
  const next = state.lightZ - Math.sign(e.deltaY) * 0.05;
  state.lightZ = Math.round(Math.min(1.10, Math.max(0.25, next)) * 100) / 100;
  syncControlLabels();
}}, {{ passive: false }});

function compileShader(gl, type, src) {{
  const s = gl.createShader(type);
  if (!s) return null;
  gl.shaderSource(s, src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {{
    console.error(gl.getShaderInfoLog(s));
    gl.deleteShader(s);
    return null;
  }}
  return s;
}}

async function loadMaps(gl) {{
  const channels = ['albedo', 'depth', 'normal'];
  if (RELIGHT_CONFIG.emission) channels.push('emission');
  const images = await Promise.all(channels.map(channel => new Promise((resolve, reject) => {{
    const img = new Image();
    if (!RELIGHT_CONFIG.inline) img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(channel + ' 贴图载入失败，请检查文件和访问路径。'));
    img.src = RELIGHT_CONFIG[channel];
  }})));
  const w = images[0].naturalWidth, h = images[0].naturalHeight;
  for (const [unit, img] of images.entries()) {{
    if (img.naturalWidth !== w || img.naturalHeight !== h) {{
      throw new Error(`${{channels[unit]}} 尺寸 ${{img.naturalWidth}}×${{img.naturalHeight}} 与 Albedo ${{w}}×${{h}} 不一致，请按同一画布重新导出。`);
    }}
  }}
  if (Math.max(w, h) > gl.getParameter(gl.MAX_TEXTURE_SIZE)) {{
    throw new Error('贴图尺寸超过本机 WebGL 上限，请等比缩小所有通道。');
  }}
  for (const [unit, img] of images.entries()) {{
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
  }}
  const scale = Math.min(1, 1920 / w);
  canvas.width = Math.max(1, Math.round(w * scale));
  canvas.height = Math.max(1, Math.round(h * scale));
  ccStage.style.setProperty('--map-width', w + 'px');
  ccStage.style.setProperty('--map-height', h + 'px');
  stageFrame.style.aspectRatio = ccStage.style.aspectRatio = `${{w}} / ${{h}}`;
  gl.viewport(0, 0, canvas.width, canvas.height);
  document.querySelector('[data-mode="compare"]').disabled = false;
}}

async function boot() {{
  syncControlLabels();
  const gl = canvas.getContext('webgl', {{ antialias: true, preserveDrawingBuffer: false }});
  if (!gl) {{
    showError('当前浏览器不支持 WebGL，无法渲染 2.5D 实时重打光。');
    return;
  }}

  const vs = compileShader(gl, gl.VERTEX_SHADER, VERT_SRC);
  const fs = compileShader(gl, gl.FRAGMENT_SHADER, FRAG_SRC);
  if (!vs || !fs) {{
    showError('WebGL 着色器编译失败，请检查浏览器控制台日志。');
    return;
  }}

  const prog = gl.createProgram();
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {{
    showError('WebGL 着色器程序链接失败。');
    return;
  }}
  gl.useProgram(prog);

  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const posLoc = gl.getAttribLocation(prog, 'aPos');
  gl.enableVertexAttribArray(posLoc);
  gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

  gl.uniform1i(gl.getUniformLocation(prog, 'uAlbedo'), 0);
  gl.uniform1i(gl.getUniformLocation(prog, 'uDepth'), 1);
  gl.uniform1i(gl.getUniformLocation(prog, 'uNormal'), 2);

  if (RELIGHT_CONFIG.emission) gl.uniform1i(gl.getUniformLocation(prog, 'uEmission'), 3);
  const uTimeLoc = gl.getUniformLocation(prog, 'uTimeOfDay');
  const uLampsLoc = gl.getUniformLocation(prog, 'uLamps');
  const uLightLoc = gl.getUniformLocation(prog, 'uLight');
  const uColorLoc = gl.getUniformLocation(prog, 'uColor');
  const uModeLoc = gl.getUniformLocation(prog, 'uMode');
  const uIgnLoc = gl.getUniformLocation(prog, 'uUseIgn');
  const uFlipXLoc = gl.getUniformLocation(prog, 'uFlipX');
  const uFlipYLoc = gl.getUniformLocation(prog, 'uFlipY');
  const uResLoc = gl.getUniformLocation(prog, 'uRes');

  try {{
    await loadMaps(gl);
  }} catch (err) {{
    const hint = !RELIGHT_CONFIG.inline && location.protocol === 'file:'
      ? ' 外部贴图请通过 HTTP 访问，或使用 --inline 构建离线页。' : '';
    showError(err.message + hint);
    return;
  }}

  function frame() {{
    if (!state.compareMode) {{
      state.curX += (state.targetX - state.curX) * 0.14;
      state.curY += (state.targetY - state.curY) * 0.14;
      const c = COLOR_MAP[state.preset] || COLOR_MAP.warm;
      gl.uniform1f(uTimeLoc, timeSlider.valueAsNumber / 100);
      gl.uniform1i(uLampsLoc, emissionToggle?.checked ? 1 : 0);
      gl.uniform3f(uLightLoc, state.curX, state.curY, state.lightZ);
      gl.uniform3f(uColorLoc, c[0], c[1], c[2]);
      gl.uniform1i(uModeLoc, state.mode);
      gl.uniform1i(uIgnLoc, state.useIgn ? 1 : 0);
      gl.uniform1i(uFlipXLoc, state.flipX ? 1 : 0);
      gl.uniform1i(uFlipYLoc, state.flipY ? 1 : 0);
      gl.uniform2f(uResLoc, canvas.width, canvas.height);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }}
    requestAnimationFrame(frame);
  }}
  frame();
}}

boot();
</script>
</body>
</html>
'''


def build_relight_viewer(
    project_dir: Path,
    inline: bool = False,
    output_path: Path | None = None,
    title_override: str | None = None,
) -> Path:
    cfg = load_project_config(project_dir)
    cfg_maps = cfg.get("maps", {}) if isinstance(cfg.get("maps"), dict) else {}

    found: dict[str, Path] = {}
    missing: list[str] = []
    for channel in ("albedo", "depth", "normal", "emission"):
        configured = cfg_maps.get(channel)
        hit = find_map_file(project_dir, channel, configured)
        if hit is not None:
            found[channel] = hit
        elif channel != "emission" or configured:
            missing.append(configured or f"maps/{channel}.(png|webp|jpg|jpeg)")

    if missing:
        raise FileNotFoundError(
            f"缺少必需通道贴图，请先补齐后再构建：{', '.join(missing)}（项目目录：{project_dir.resolve()}）"
        )

    out = output_path if output_path is not None else Path("output/relight_viewer.html")
    if not out.is_absolute():
        out = project_dir / out
    out.parent.mkdir(parents=True, exist_ok=True)

    albedo_src = encode_map_source(found["albedo"], out, inline=inline)
    depth_src = encode_map_source(found["depth"], out, inline=inline)
    normal_src = encode_map_source(found["normal"], out, inline=inline)

    title = title_override or str(cfg.get("project") or project_dir.resolve().name)
    scene = str(cfg.get("scene") or "2.5D Screen-Space Raymarching Relight Stage")
    defaults = cfg.get("viewer_defaults", {}) if isinstance(cfg.get("viewer_defaults"), dict) else {}

    html_doc = render_viewer_html(
        title=title,
        scene=scene,
        albedo_src=albedo_src,
        depth_src=depth_src,
        normal_src=normal_src,
        emission_src=encode_map_source(found["emission"], out, inline) if "emission" in found else None,
        inline=inline,
        defaults=defaults,
        map_names={k: v.name for k, v in found.items()},
    )
    out.write_text(html_doc, encoding="utf-8")
    mode_tag = "inline-base64" if inline else "external-relative"
    print(f"Built 2.5D relight viewer ({mode_tag}) -> {out.resolve()}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 2.5D WebGL 实时重打光交互页 output/relight_viewer.html")
    parser.add_argument("--project-dir", default=".", help="2.5D 重打光项目目录（默认当前目录）")
    parser.add_argument(
        "--inline",
        action="store_true",
        help="将全部贴图（含可选 Emission）编码为 Base64 Data URI 内联进单文件 HTML（零 CORS 离线可双击打开）",
    )
    parser.add_argument("--output", default=None, help="自定义输出 HTML 路径（默认 output/relight_viewer.html）")
    parser.add_argument("--title", default=None, help="自定义页面标题（默认读取 relight.json 的 project）")
    args = parser.parse_args()
    try:
        build_relight_viewer(
            project_dir=Path(args.project_dir),
            inline=args.inline,
            output_path=Path(args.output) if args.output else None,
            title_override=args.title,
        )
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
