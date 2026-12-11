import argparse
import html
import json
from pathlib import Path


def calc_total_duration(shots: list) -> float:
    if not shots:
        return 0.0
    total = 0.0
    for i, s in enumerate(shots):
        dur = max(0.0, float(s.get("trim_end", 5.0)) - float(s.get("trim_start", 0.0)))
        total += dur
        if i < len(shots) - 1:
            trans = s.get("transition_after", {})
            if trans.get("type", "none") != "none":
                total -= float(trans.get("duration", 0.0))
    return round(max(0.0, total), 2)


def resolve_asset(project_dir: Path, rel_or_abs: str) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else (project_dir / p)


def build_preview(project_dir: Path, storyboard_name: str = "storyboard.json", output_name: str = "preview.html"):
    sb_path = project_dir / storyboard_name
    out_path = project_dir / output_name
    with sb_path.open("r", encoding="utf-8") as f:
        sb = json.load(f)

    project = html.escape(sb.get("project", "AI Video Project"))
    fps = sb.get("fps", 24)
    res = html.escape(sb.get("resolution", "1920x1080"))
    style_guide = sb.get("style_guide", {})
    characters = sb.get("characters", [])
    shots = sb.get("shots", [])
    audio_tracks = sb.get("audio_tracks", [])
    total_dur = calc_total_duration(shots)

    ready_imgs = sum(
        1 for s in shots
        if resolve_asset(project_dir, s.get("image_file", f"assets/images/shot_{s.get('id', '')}.png")).exists()
    )
    ready_vids = sum(
        1 for s in shots
        if resolve_asset(project_dir, s.get("video_file", f"assets/videos/shot_{s.get('id', '')}.mp4")).exists()
    )

    bible_html = ""
    if any(str(v).strip() for v in style_guide.values()) or characters:
        style_rows = "".join(
            f"<tr><td class='key-col'>{html.escape(str(k))}</td>"
            f"<td>{html.escape(str(v))}</td></tr>"
            for k, v in style_guide.items()
            if str(v).strip()
        )
        char_rows = "".join(
            f"<tr><td class='key-col'>{html.escape(c.get('name', ''))}</td>"
            f"<td>{html.escape(c.get('anchor', ''))}</td></tr>"
            for c in characters
        )
        bible_html = f'''
        <section class="card" id="bible">
          <div class="section-head">
            <h2>视觉圣经与角色锚点</h2>
            <span class="subtle">全片一致性基准</span>
          </div>
          {f'<div class="sub-label">Style Guide</div><table class="clean-table"><tbody>{style_rows}</tbody></table>' if style_rows else ''}
          {f'<div class="sub-label" style="margin-top:20px;">Characters & Props</div><table class="clean-table"><tbody>{char_rows}</tbody></table>' if char_rows else ''}
        </section>
        '''

    cards_html = []
    for s in shots:
        sid = html.escape(str(s.get("id", "")))
        title = html.escape(s.get("title", ""))
        img_rel = s.get("image_file", f"assets/images/shot_{sid}.png")
        vid_rel = s.get("video_file", f"assets/videos/shot_{sid}.mp4")
        img_exists = resolve_asset(project_dir, img_rel).exists()
        vid_exists = resolve_asset(project_dir, vid_rel).exists()
        img_block = (
            f'<img src="{html.escape(img_rel)}" alt="Shot {sid}" />'
            if img_exists
            else f'<div class="placeholder"><span>未生成底图</span><code>{html.escape(img_rel)}</code></div>'
        )
        vid_block = (
            f'<video src="{html.escape(vid_rel)}" controls playsinline muted></video>'
            if vid_exists
            else f'<div class="placeholder"><span>待放入视频</span><code>{html.escape(vid_rel)}</code></div>'
        )
        trans = s.get("transition_after", {})
        t_type = trans.get("type", "none")
        t_dur = trans.get("duration", 0)
        t_info = f"{t_type} · {t_dur}s" if t_type != "none" else "硬切"
        trim_info = f"{s.get('trim_start', 0)}s – {s.get('trim_end', 5)}s"
        mute_info = "静音" if s.get("mute_original", True) else "保留原声"

        cards_html.append(f'''
        <section class="card" id="shot-{sid}">
          <div class="card-header">
            <div class="shot-title"><span class="badge">SHOT {sid}</span>{title}</div>
            <div class="meta">
              <span>{trim_info}</span>
              <span class="dot">·</span>
              <span>{mute_info}</span>
              <span class="dot">·</span>
              <span>转场 {html.escape(t_info)}</span>
            </div>
          </div>
          <div class="media-grid">
            <div class="media-box">
              <div class="media-head"><span class="sub-label">关键帧底图</span><span class="status-tag {'ok' if img_exists else 'pending'}">{'已就绪' if img_exists else '待生成'}</span></div>
              {img_block}
            </div>
            <div class="media-box">
              <div class="media-head"><span class="sub-label">动态视频片段</span><span class="status-tag {'ok' if vid_exists else 'pending'}">{'已就绪' if vid_exists else '待放入'}</span></div>
              {vid_block}
            </div>
          </div>
          <div class="prompts">
            <div class="prompt-item">
              <div class="prompt-head"><span class="sub-label">Image Prompt</span><button class="copy-btn" onclick="copyPrompt(this)">复制</button></div>
              <pre>{html.escape(s.get("image_prompt", ""))}</pre>
            </div>
            <div class="prompt-item">
              <div class="prompt-head"><span class="sub-label">Video Prompt</span><button class="copy-btn" onclick="copyPrompt(this)">复制</button></div>
              <pre>{html.escape(s.get("video_prompt", ""))}</pre>
            </div>
          </div>
        </section>
        ''')

    audio_rows = []
    for a in audio_tracks:
        exists = resolve_asset(project_dir, a.get("file", "")).exists()
        status_badge = "<span class='status-tag ok'>就绪</span>" if exists else "<span class='status-tag pending'>缺失</span>"
        audio_rows.append(
            f"<tr><td>{html.escape(a.get('name', ''))}</td>"
            f"<td><code>{html.escape(a.get('file', ''))}</code></td>"
            f"<td class='num'>{a.get('start', 0)}s / {a.get('duration', 0)}s</td>"
            f"<td class='num'>{a.get('volume_db', 0)} dB</td>"
            f"<td class='num'>{a.get('fade_in', 0)}s / {a.get('fade_out', 0)}s</td>"
            f"<td class='num'>{status_badge}</td></tr>"
        )

    toc_bible = '<a href="#bible"><span class="toc-idx">§</span>视觉圣经与角色</a>' if bible_html else ""
    toc_items = "".join(
        f'<a href="#shot-{html.escape(str(s.get("id", "")))}"><span class="toc-idx">{html.escape(str(s.get("id", "")))}</span>{html.escape(s.get("title", ""))}</a>'
        for s in shots
    )

    page = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{project} · 审片看板</title>
<style>
  :root {{
    --bg: #FAF9F5;
    --surface: #F4F2EA;
    --surface-inner: #ECE9DF;
    --border: #E5E1D6;
    --border-soft: #EBE8DE;
    --text: #24221E;
    --text-muted: #6F6A60;
    --text-faint: #969084;
    --accent: #A95C3A;
    --accent-bg: #EFE2DA;
    --ok-text: #45684C;
    --ok-bg: #E4EDE5;
    --shadow: 0 10px 28px rgba(40, 35, 26, 0.055), 0 1px 3px rgba(40, 35, 26, 0.04);
  }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "SF Pro Text", "Hiragino Sans GB", "Helvetica Neue", sans-serif;
    background: var(--bg);
    color: var(--text);
    display: flex;
    min-height: 100vh;
    -webkit-font-smoothing: antialiased;
  }}
  aside {{
    width: 236px;
    background: var(--bg);
    border-right: 1px solid var(--border);
    padding: 28px 18px;
    position: sticky;
    top: 0;
    height: 100vh;
    overflow-y: auto;
    flex-shrink: 0;
  }}
  aside h2 {{
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.06em;
    margin: 0 0 14px 10px;
    color: var(--text-faint);
    text-transform: uppercase;
  }}
  aside a {{
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 9px 10px;
    margin-bottom: 4px;
    color: var(--text-muted);
    text-decoration: none;
    border-radius: 10px;
    font-size: 13.5px;
    transition: background 0.15s ease, color 0.15s ease;
  }}
  aside a:hover {{
    background: var(--surface);
    color: var(--text);
  }}
  .toc-idx {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 22px;
    height: 20px;
    font-size: 11px;
    font-weight: 600;
    color: var(--text-muted);
    background: var(--surface-inner);
    border-radius: 6px;
    font-variant-numeric: tabular-nums;
  }}
  main {{
    flex: 1;
    padding: 36px 44px 64px;
    max-width: 1160px;
  }}
  header {{
    margin-bottom: 28px;
    padding: 22px 28px;
    background: var(--surface);
    border: 1px solid var(--border-soft);
    border-radius: 20px;
    box-shadow: var(--shadow);
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
  }}
  header h1 {{
    margin: 0;
    font-size: 21px;
    font-weight: 600;
    letter-spacing: -0.01em;
    color: var(--text);
  }}
  .spec-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    font-size: 13px;
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }}
  .spec-pill {{
    background: var(--bg);
    border: 1px solid var(--border);
    padding: 5px 11px;
    border-radius: 999px;
  }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border-soft);
    border-radius: 20px;
    padding: 26px 28px;
    margin-bottom: 24px;
    box-shadow: var(--shadow);
  }}
  .section-head, .card-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 18px;
    padding-bottom: 14px;
    border-bottom: 1px solid var(--border);
  }}
  .section-head h2 {{
    margin: 0;
    font-size: 16px;
    font-weight: 600;
  }}
  .subtle {{
    font-size: 12.5px;
    color: var(--text-muted);
  }}
  .shot-title {{
    font-size: 16.5px;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .badge {{
    display: inline-block;
    background: var(--text);
    color: var(--bg);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.04em;
    padding: 3px 9px;
    border-radius: 999px;
    font-variant-numeric: tabular-nums;
  }}
  .meta {{
    font-size: 13px;
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }}
  .dot {{
    margin: 0 5px;
    color: var(--text-faint);
  }}
  .media-grid, .prompts {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    margin-bottom: 18px;
  }}
  .prompts {{ margin-bottom: 0; }}
  .media-head, .prompt-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
  }}
  .sub-label {{
    font-size: 12.5px;
    font-weight: 600;
    color: var(--text-muted);
  }}
  .status-tag {{
    font-size: 11.5px;
    font-weight: 500;
    padding: 2px 9px;
    border-radius: 999px;
  }}
  .status-tag.ok {{
    color: var(--ok-text);
    background: var(--ok-bg);
  }}
  .status-tag.pending {{
    color: var(--accent);
    background: var(--accent-bg);
  }}
  .media-box img, .media-box video {{
    width: 100%;
    aspect-ratio: 16 / 9;
    object-fit: cover;
    border-radius: 12px;
    background: #1c1a17;
    border: 1px solid var(--border);
    display: block;
  }}
  .placeholder {{
    width: 100%;
    aspect-ratio: 16 / 9;
    background: var(--bg);
    border: 1px dashed #D3CEC1;
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 6px;
    color: var(--text-muted);
    font-size: 13px;
    text-align: center;
    padding: 16px;
  }}
  code {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px;
    color: var(--text-muted);
    background: var(--surface-inner);
    padding: 2px 6px;
    border-radius: 6px;
  }}
  pre {{
    margin: 0;
    padding: 12px 14px;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 12px;
    font-size: 12.5px;
    line-height: 1.6;
    color: var(--text);
    white-space: pre-wrap;
    word-break: break-word;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  .copy-btn {{
    appearance: none;
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--text-muted);
    font-size: 11.5px;
    padding: 3px 10px;
    border-radius: 999px;
    cursor: pointer;
    transition: all 0.15s ease;
  }}
  .copy-btn:hover {{
    color: var(--text);
    border-color: #CFC9BC;
    background: var(--surface-inner);
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 14px;
  }}
  th, td {{
    padding: 13px 10px;
    text-align: left;
    border-bottom: 1px solid var(--border);
    line-height: 1.6;
  }}
  th {{
    font-size: 13px;
    font-weight: 600;
    color: var(--text-muted);
    background: transparent;
  }}
  tr:last-child td {{
    border-bottom: none;
  }}
  .key-col {{
    width: 150px;
    font-weight: 500;
    color: var(--text-muted);
    vertical-align: top;
  }}
  .num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  @media (max-width: 900px) {{
    body {{ flex-direction: column; }}
    aside {{ width: 100%; height: auto; position: static; border-right: none; border-bottom: 1px solid var(--border); }}
    main {{ padding: 20px; }}
    .media-grid, .prompts {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
  <aside>
    <h2>分镜目录</h2>
    {toc_bible}
    {toc_items}
    <a href="#audio"><span class="toc-idx">♪</span>音轨配置</a>
  </aside>
  <main>
    <header>
      <h1>{project}</h1>
      <div class="spec-row">
        <span class="spec-pill">{res} · {fps} fps</span>
        <span class="spec-pill">共 {len(shots)} 镜 · 预计 {total_dur}s</span>
        <span class="spec-pill">底图 {ready_imgs}/{len(shots)} · 视频 {ready_vids}/{len(shots)}</span>
      </div>
    </header>
    {bible_html}
    {''.join(cards_html)}
    <section class="card" id="audio">
      <div class="section-head">
        <h2>音轨配置</h2>
        <span class="subtle">本地 FFmpeg 自动混音</span>
      </div>
      <table>
        <thead><tr><th>名称</th><th>文件</th><th class="num">起始 / 时长</th><th class="num">音量</th><th class="num">淡入 / 淡出</th><th class="num">状态</th></tr></thead>
        <tbody>{''.join(audio_rows) if audio_rows else '<tr><td colspan="6" style="color:var(--text-muted);">暂无音轨</td></tr>'}</tbody>
      </table>
    </section>
  </main>
  <script>
    function copyPrompt(btn) {{
      const pre = btn.closest('.prompt-item').querySelector('pre');
      navigator.clipboard.writeText(pre.textContent).then(() => {{
        const old = btn.textContent;
        btn.textContent = '已复制';
        setTimeout(() => btn.textContent = old, 1200);
      }});
    }}
  </script>
</body>
</html>'''

    out_path.write_text(page, encoding="utf-8")
    print(f"Preview updated -> {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="根据 storyboard.json 生成审片看板 preview.html")
    parser.add_argument("--project-dir", default=".", help="视频项目目录（默认当前目录）")
    args = parser.parse_args()
    build_preview(Path(args.project_dir))
