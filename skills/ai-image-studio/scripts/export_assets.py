#!/usr/bin/env python3
"""视觉资产探针、审图联系表生成、WebP 批量导出与多尺寸 Favicon 打包工具。

子命令：
  inspect        只读输出项目内图片尺寸、格式、体积与透明通道信息（JSON）
  contact-sheet  生成暖米白审图联系表 contact_sheet.html（支持缩略、灰度、棋盘格、贴图叠合与复制 Prompt）
  webp           将 raw/ 或指定图片批量转为轻量 WebP 输出到 assets/exports/
  favicon        将单张透明正方形源图一键导出为多尺寸 Favicon 套装（.ico + PNG + WebP）
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def _probe_png_basic(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if len(data) >= 26 and data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        color_type = data[25]
        return {"width": w, "height": h, "has_alpha": color_type in (4, 6)}
    return {"width": None, "height": None, "has_alpha": None}


def inspect_image(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "format": path.suffix.lower().lstrip("."),
        "width": None,
        "height": None,
        "has_alpha": None,
    }
    try:
        from PIL import Image  # type: ignore

        with Image.open(path) as im:
            info["width"], info["height"] = im.size
            info["mode"] = im.mode
            info["has_alpha"] = "A" in im.getbands() or "transparency" in im.info
        return info
    except ImportError:
        pass
    except OSError:
        return info

    if path.suffix.lower() == ".png":
        info.update(_probe_png_basic(path))
    return info


def cmd_inspect(project_dir: Path) -> int:
    results = []
    for sub in ("assets/refs", "assets/raw", "assets/exports"):
        d = project_dir / sub
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS:
                item = inspect_image(p)
                item["rel_path"] = p.relative_to(project_dir).as_posix()
                results.append(item)
    print(json.dumps({"project_dir": str(project_dir), "count": len(results), "images": results}, ensure_ascii=False, indent=2))
    return 0


def cmd_contact_sheet(project_dir: Path) -> Path:
    brief_path = project_dir / "brief.json"
    brief = json.loads(brief_path.read_text(encoding="utf-8")) if brief_path.is_file() else {}
    jobs_path = project_dir / "jobs.json"
    compiled_prompts: dict[str, str] = {}
    if jobs_path.is_file():
        try:
            jobs_data = json.loads(jobs_path.read_text(encoding="utf-8"))
            if isinstance(jobs_data, list):
                for job in jobs_data:
                    if isinstance(job, dict) and job.get("id") and job.get("prompt"):
                        compiled_prompts[str(job["id"])] = str(job["prompt"])
        except json.JSONDecodeError:
            pass

    project = html.escape(brief.get("project", project_dir.name))
    items = brief.get("items", [])

    cards: list[str] = []
    options: list[str] = []
    for idx, item in enumerate(items, 1):
        item_id = str(item.get("id", f"item_{idx:02d}"))
        out_rel = item.get("output", f"assets/raw/{item_id}.png")
        out_path = project_dir / out_rel
        exists = out_path.is_file()
        meta = inspect_image(out_path) if exists else {}
        dim_str = "读取中" if exists else "待生成"
        if meta.get("width"):
            dim_str = f"{meta['width']}×{meta['height']}"
        size_kb = f"{meta.get('size_bytes', 0) / 1024:.1f} KB" if exists else "—"
        alpha_str = " · 透明" if meta.get("has_alpha") else ""
        prompt_text = compiled_prompts.get(item_id) or str(item.get("subject_prompt", ""))
        if exists:
            label = html.escape(item.get("title") or item_id)
            options.append(f'<option value="{len(options)}">#{idx:02d} {label}</option>')
        media_html = (
            f'<img src="{html.escape(out_rel)}" alt="{html.escape(item.get("title", ""))}" />'
            if exists
            else f'<div class="empty">待生成<code>{html.escape(out_rel)}</code></div>'
        )
        cards.append(
            f"""
            <article class="card">
              <div class="head">
                <span class="badge">#{idx:02d}</span>
                <strong>{html.escape(item.get("title", item_id))}</strong>
                <span class="meta">{html.escape(item.get("kind", "single"))} · <span class="dimensions">{dim_str}</span> · {size_kb}{alpha_str}</span>
              </div>
              <div class="stage">{media_html}</div>
              <div class="prompt-row">
                <p class="prompt">{html.escape(prompt_text)}</p>
                <button class="copy-btn" type="button" data-prompt="{html.escape(prompt_text, quote=True)}" onclick="copyPrompt(this)">复制 Prompt</button>
              </div>
            </article>
            """
        )

    comparison = ""
    if len(options) >= 2:
        choices = "".join(options)
        comparison = f"""
        <details class="comparison">
          <summary>贴图对齐检查</summary>
          <div class="tools">
            <label>底图 <select id="base">{choices}</select></label>
            <label>叠图 <select id="overlay">{choices}</select></label>
            <label>叠图不透明度 <input type="range" id="opacity" value="50" disabled /></label>
          </div>
          <p role="status" id="alignment"></p>
          <div class="stage" id="pair" hidden></div>
        </details>"""

    page = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{project} · 视觉资产审图联系表</title>
<style>
  :root {{ --bg:#faf8f3; --card:#fffdf9; --border:#e6dfd2; --ink:#221e19; --muted:#6f675b; --amber:#c97b18; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:28px; background:var(--bg); color:var(--ink); font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif; }}
  header {{ max-width:1180px; margin:0 auto 24px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; }}
  h1 {{ margin:0; font-size:22px; }}
  .toggle {{ display:inline-flex; align-items:center; gap:8px; padding:7px 14px; border-radius:999px; border:1px solid var(--border); background:var(--card); cursor:pointer; font-size:13px; }}
  .tools {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; }}
  .toggle[aria-pressed=true] {{ background:var(--ink); color:var(--card); }}
  .comparison {{ max-width:1180px; margin:0 auto 20px; padding:16px; border-radius:16px; background:var(--card); border:1px solid var(--border); font-size:14px; }}
  summary {{ font-weight:600; cursor:pointer; }}
  .comparison .tools {{ margin-top:16px; gap:16px; }}
  label {{ display:flex; align-items:center; gap:8px; min-width:0; white-space:nowrap; }}
  select {{ min-width:0; max-width:18em; padding:6px; color:inherit; background:var(--bg); border:1px solid var(--border); border-radius:6px; }}
  input {{ accent-color:var(--amber); }}
  #alignment {{ color:var(--muted); line-height:1.6; }}
  #pair:not([hidden]), body.quarter .stage:has(img) {{ display:grid; place-items:safe center; grid-template-columns:max-content; justify-content:safe center; aspect-ratio:auto; overflow:auto; max-height:65vh; min-height:120px; }}
  #pair[hidden] {{ display:none; }}
  #pair img, body.quarter .stage img {{ grid-area:1 / 1; max-width:none; max-height:none; }}
  body.quarter .stage img {{ width:var(--quarter-width); }}
  body.gray .stage img {{ filter:grayscale(1); }}
  .grid {{ max-width:1180px; margin:0 auto; display:grid; grid-template-columns:repeat(auto-fill,minmax(min(320px,100%),1fr)); gap:20px; }}
  body.quarter .grid {{ grid-template-columns:repeat(auto-fill,minmax(min(var(--card-width,320px),100%),1fr)); }}
  .card {{ min-width:0; overflow-wrap:anywhere; background:var(--card); border:1px solid var(--border); border-radius:16px; padding:16px; box-shadow:0 8px 24px rgba(40,32,20,.05); }}
  .head {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:12px; }}
  .badge {{ background:var(--ink); color:#fff; font-size:11px; padding:2px 8px; border-radius:999px; }}
  .meta {{ flex-basis:100%; font-size:12px; color:var(--muted); font-variant-numeric:tabular-nums; }}
  .stage {{ aspect-ratio:16/10; border-radius:12px; overflow:hidden; border:1px solid var(--border); background:#f2ede2; display:flex; align-items:center; justify-content:center; }}
  body.checker .stage:has(img) {{ background-image:linear-gradient(45deg,#d8d3c8 25%,transparent 25%),linear-gradient(-45deg,#d8d3c8 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#d8d3c8 75%),linear-gradient(-45deg,transparent 75%,#d8d3c8 75%); background-size:20px 20px; background-position:0 0,0 10px,10px -10px,-10px 0; background-color:#faf8f3; }}
  .stage img {{ max-width:100%; max-height:100%; object-fit:contain; display:block; }}
  .empty {{ max-width:100%; color:var(--muted); font-size:13px; text-align:center; display:flex; flex-direction:column; gap:6px; padding:16px; }}
  .prompt-row {{ margin-top:12px; display:flex; align-items:flex-start; justify-content:space-between; gap:10px; }}
  .prompt {{ margin:0; font-size:12.5px; color:var(--muted); line-height:1.55; flex:1; }}
  .copy-btn {{ flex-shrink:0; padding:4px 10px; border-radius:8px; border:1px solid var(--border); background:var(--bg); color:var(--ink); font-size:11.5px; cursor:pointer; }}
  .copy-btn:hover {{ border-color:var(--amber); color:var(--amber); }}
</style>
</head>
<body>
  <header>
    <h1>{project} · 审图联系表</h1>
    <div class="tools">
      <button class="toggle" type="button" aria-pressed="false" data-mode="quarter">原图 25%</button>
      <button class="toggle" type="button" aria-pressed="false" data-mode="gray">灰度</button>
      <button class="toggle" type="button" aria-pressed="false" data-mode="checker">透明棋盘格</button>
    </div>
  </header>
  {comparison}
  <main class="grid">{''.join(cards) or '<p>brief.json 中暂无资产条目。</p>'}</main>
  <script>
    for (const button of document.querySelectorAll('[data-mode]')) {{
      button.onclick = () => button.setAttribute('aria-pressed', document.body.classList.toggle(button.dataset.mode));
    }}
    const images = document.querySelectorAll('.card img');
    const panel = document.querySelector('.comparison');
    function compare() {{
      const base = images[document.querySelector('#base').value];
      const overlay = images[document.querySelector('#overlay').value];
      const pair = document.querySelector('#pair');
      const opacity = document.querySelector('#opacity');
      const status = document.querySelector('#alignment');
      pair.replaceChildren();
      pair.hidden = opacity.disabled = true;
      if (base === overlay) {{
        status.textContent = '请选择两张不同的图片。';
      }} else if (!base.complete || !overlay.complete) {{
        status.textContent = '正在加载图片…';
      }} else if (!base.naturalWidth || !overlay.naturalWidth) {{
        status.textContent = '图片加载失败，请检查源文件。';
      }} else if (base.naturalWidth !== overlay.naturalWidth || base.naturalHeight !== overlay.naturalHeight) {{
        status.textContent = '尺寸不一致，无法原位叠合。请核对画布与裁切。';
      }} else {{
        status.textContent = '两图尺寸相同。拖动滑块检查轮廓、遮挡和灯光边界，确认是否错位。';
        pair.append(base.cloneNode(), overlay.cloneNode());
        pair.hidden = opacity.disabled = false;
        pair.lastElementChild.style.opacity = opacity.value / 100;
      }}
    }}
    if (panel) {{
      document.querySelector('#overlay').selectedIndex = 1;
      panel.ontoggle = () => {{ if (panel.open) compare(); }};
      for (const select of panel.querySelectorAll('select')) select.onchange = compare;
      document.querySelector('#opacity').oninput = event => {{
        document.querySelector('#pair').lastElementChild.style.opacity = event.target.value / 100;
      }};
    }}
    let cardWidth = 320;
    for (const img of images) {{
      function ready() {{
        img.closest('.card').querySelector('.dimensions').textContent =
          img.naturalWidth ? img.naturalWidth + '×' + img.naturalHeight : '加载失败';
        const width = img.naturalWidth / 4;
        img.style.setProperty('--quarter-width', width + 'px');
        // Include card padding and both card and stage borders.
        cardWidth = Math.max(cardWidth, width + 36);
        document.querySelector('.grid').style.setProperty('--card-width', cardWidth + 'px');
        if (panel?.open) compare();
      }}
      if (img.complete) ready();
      else img.onload = img.onerror = ready;
    }}

    function copyPrompt(btn) {{
      const text = btn.dataset.prompt || "";
      if (!text) return;
      const done = () => {{
        const orig = btn.textContent;
        btn.textContent = "已复制";
        setTimeout(() => {{ btn.textContent = orig; }}, 1200);
      }};
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).then(done).catch(() => {{}});
      }}
    }}
  </script>
</body>
</html>
"""
    out_path = project_dir / "contact_sheet.html"
    out_path.write_text(page, encoding="utf-8")
    print(f"Contact sheet generated -> {out_path}")
    return out_path


def cmd_webp(project_dir: Path, max_width: int, quality: int) -> int:
    if not (1 <= quality <= 100):
        print(f"[ERROR] --quality 必须在 1–100 之间，当前为 {quality}", file=sys.stderr)
        return 2

    raw_dir = project_dir / "assets/raw"
    out_dir = project_dir / "assets/exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    sources = sorted(p for p in raw_dir.glob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTS) if raw_dir.is_dir() else []
    if not sources:
        print(f"[WARN] {raw_dir} 中暂无待转换图片", file=sys.stderr)
        return 0

    try:
        from PIL import Image  # type: ignore

        for src in sources:
            dst = out_dir / f"{src.stem}.webp"
            with Image.open(src) as im:
                if im.mode == "P":
                    im = im.convert("RGBA" if "transparency" in im.info else "RGB")
                if max_width > 0 and im.width > max_width:
                    nh = max(1, round(im.height * max_width / im.width))
                    im = im.resize((max_width, nh), Image.Resampling.LANCZOS)
                im.save(dst, format="WEBP", quality=quality, method=6)
            print(f"  ✓ {src.name} -> exports/{dst.name} ({dst.stat().st_size / 1024:.1f} KB)")
        return 0
    except ImportError:
        pass

    if shutil.which("cwebp"):
        for src in sources:
            dst = out_dir / f"{src.stem}.webp"
            meta = inspect_image(src)
            cmd = ["cwebp", "-quiet", "-q", str(quality)]
            if max_width > 0 and (meta["width"] is None or meta["width"] > max_width):
                cmd += ["-resize", str(max_width), "0"]
            cmd += [str(src), "-o", str(dst)]
            subprocess.run(cmd, check=True)
            print(f"  ✓ {src.name} -> exports/{dst.name} ({dst.stat().st_size / 1024:.1f} KB)")
        return 0

    if shutil.which("ffmpeg"):
        for src in sources:
            dst = out_dir / f"{src.stem}.webp"
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]
            if max_width > 0:
                cmd += ["-vf", f"scale='min({max_width},iw)':-1"]
            cmd += ["-c:v", "libwebp", "-quality", str(quality), str(dst)]
            subprocess.run(cmd, check=True)
            print(f"  ✓ {src.name} -> exports/{dst.name} ({dst.stat().st_size / 1024:.1f} KB)")
        return 0

    print("[ERROR] 需要安装 Python Pillow（pip install pillow）、cwebp 或 ffmpeg 才能导出 WebP。", file=sys.stderr)
    return 3


def cmd_favicon(project_dir: Path, src_path: Path) -> int:
    if not src_path.is_file():
        print(f"[ERROR] 找不到源图标文件: {src_path}", file=sys.stderr)
        return 2
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        print("[ERROR] 导出 Favicon 套装需要 Pillow（pip install pillow）。", file=sys.stderr)
        return 3

    out_dir = project_dir / "assets/exports/favicon"
    out_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as raw:
        im = raw.convert("RGBA")
        # Pad non-square image cleanly onto a transparent square canvas
        side = max(im.width, im.height)
        if im.width != im.height:
            canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            canvas.paste(im, ((side - im.width) // 2, (side - im.height) // 2), im)
            im = canvas

        for fname, px in (
            ("favicon-32x32.png", 32),
            ("favicon-64x64.png", 64),
            ("apple-touch-icon.png", 180),
        ):
            im.resize((px, px), Image.Resampling.LANCZOS).save(out_dir / fname, format="PNG")
            print(f"  ✓ {fname} ({px}x{px})")

        im.resize((256, 256), Image.Resampling.LANCZOS).save(out_dir / "logo.webp", format="WEBP", quality=90)
        print("  ✓ logo.webp (256x256)")

        ico_base = im if im.width >= 48 else im.resize((48, 48), Image.Resampling.LANCZOS)
        ico_base.save(out_dir / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
        print("  ✓ favicon.ico (16/32/48)")

    print(f"Favicon bundle ready -> {out_dir}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="视觉资产探针、审图联系表与多端导出工具")
    parser.add_argument("--project-dir", required=True, help="独立视觉资产项目目录")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("inspect", help="只读输出项目内所有图片尺寸与透明通道 JSON")
    sub.add_parser("contact-sheet", help="生成支持 25%% 缩略、灰度、棋盘格和贴图叠合的 contact_sheet.html")

    p_webp = sub.add_parser("webp", help="批量将 assets/raw/* 转为 WebP 输出到 assets/exports/")
    p_webp.add_argument("--max-width", type=int, default=1600, help="最大宽度像素（0 为不缩放，默认 1600）")
    p_webp.add_argument("--quality", type=int, default=85, help="WebP 质量 1-100（默认 85）")

    p_fav = sub.add_parser("favicon", help="从单张透明源图一键生成多尺寸 Favicon 套装")
    p_fav.add_argument("--src", required=True, help="源图标路径（相对 project-dir 或绝对路径）")

    args = parser.parse_args()
    project_dir = Path(args.project_dir)
    if not project_dir.is_dir():
        print(f"[ERROR] 视觉资产项目目录不存在: {project_dir}", file=sys.stderr)
        return 2
    if args.cmd == "inspect":
        return cmd_inspect(project_dir)
    if args.cmd == "contact-sheet":
        cmd_contact_sheet(project_dir)
        return 0
    if args.cmd == "webp":
        return cmd_webp(project_dir, max_width=args.max_width, quality=args.quality)
    if args.cmd == "favicon":
        src = Path(args.src)
        if not src.is_absolute():
            src = project_dir / src
        return cmd_favicon(project_dir, src)
    return 0


if __name__ == "__main__":
    sys.exit(main())
