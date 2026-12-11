import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path


def ensure_ffmpeg():
    missing = [cmd for cmd in ("ffmpeg", "ffprobe") if shutil.which(cmd) is None]
    if missing:
        raise RuntimeError(
            f"缺少必要依赖: {', '.join(missing)}。请先安装 FFmpeg（例如 macOS 运行 `brew install ffmpeg`）。"
        )


def probe_media(path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration:stream=codec_type",
        "-of", "json",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    info = json.loads(res.stdout)
    duration = float(info.get("format", {}).get("duration", 0.0))
    streams = info.get("streams", [])
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    return {"duration": duration, "has_audio": has_audio}


def next_version_path(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    existing = []
    for p in output_dir.glob("v*.mp4"):
        m = re.match(r"^v(\d+)\.mp4$", p.name)
        if m:
            existing.append(int(m.group(1)))
    next_num = (max(existing) + 1) if existing else 1
    return output_dir / f"v{next_num}.mp4"


def resolve_asset(project_dir: Path, rel_or_abs: str) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else (project_dir / p)


def render(project_dir: Path, output_path=None):
    ensure_ffmpeg()

    sb_path = project_dir / "storyboard.json"
    with sb_path.open("r", encoding="utf-8") as f:
        sb = json.load(f)

    out_file = Path(output_path) if output_path else next_version_path(project_dir / "output")
    out_file.parent.mkdir(parents=True, exist_ok=True)

    fps = sb.get("fps", 24)
    w, h = sb.get("resolution", "1920x1080").split("x")
    shots = sb.get("shots", [])
    audio_tracks = sb.get("audio_tracks", [])

    if not shots:
        raise ValueError(f"{sb_path} 中没有定义任何镜头 (shots)")

    inputs = []
    filter_parts = []
    durations = []
    shot_meta = []

    for i, shot in enumerate(shots):
        sid = shot.get("id", f"{i + 1:02d}")
        v_path = resolve_asset(project_dir, shot["video_file"])
        if not v_path.exists():
            raise FileNotFoundError(f"镜头 {sid} 缺少视频素材: {v_path}")

        start = float(shot.get("trim_start", 0.0))
        end = float(shot.get("trim_end", 5.0))
        if start < 0 or end <= start:
            raise ValueError(f"镜头 {sid} 裁剪区间无效: trim_start={start}, trim_end={end}")

        media = probe_media(v_path)
        if media["duration"] > 0 and end > media["duration"] + 0.05:
            raise ValueError(
                f"镜头 {sid} ({v_path}) 实际时长为 {media['duration']:.2f}s，"
                f"小于配置的 trim_end={end:.2f}s，请调小 trim_end 或重新生成素材。"
            )

        inputs.extend(["-i", str(v_path)])
        dur = round(end - start, 3)
        durations.append(dur)
        shot_meta.append({
            "id": sid,
            "start": start,
            "end": end,
            "dur": dur,
            "mute_original": shot.get("mute_original", True),
            "original_volume_db": shot.get("original_volume_db", 0),
            "has_audio": media["has_audio"],
        })
        filter_parts.append(
            f"[{i}:v]trim=start={start}:end={end},setpts=PTS-STARTPTS,"
            f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,format=yuv420p[v{i}]"
        )

    timeline_starts = [0.0]
    if len(shots) == 1:
        v_out = "[v0]"
        total_duration = durations[0]
    else:
        prev = "[v0]"
        cur_total = durations[0]
        for i in range(1, len(shots)):
            trans = shots[i - 1].get("transition_after", {})
            t_type = trans.get("type", "none")
            t_dur = float(trans.get("duration", 0.0))
            out_label = f"[vx{i}]"

            if t_type != "none" and t_dur > 0:
                if t_dur >= durations[i - 1] or t_dur >= durations[i]:
                    raise ValueError(
                        f"镜头 {shot_meta[i - 1]['id']} -> {shot_meta[i]['id']} 的转场时长 ({t_dur}s) "
                        f"必须小于前后两镜的裁剪时长 ({durations[i - 1]}s / {durations[i]}s)。"
                    )
                offset = round(cur_total - t_dur, 3)
                timeline_starts.append(offset)
                filter_parts.append(
                    f"{prev}[v{i}]xfade=transition={t_type}:duration={t_dur}:offset={offset}{out_label}"
                )
                cur_total = round(cur_total + durations[i] - t_dur, 3)
            else:
                timeline_starts.append(round(cur_total, 3))
                filter_parts.append(f"{prev}[v{i}]concat=n=2:v=1:a=0{out_label}")
                cur_total = round(cur_total + durations[i], 3)
            prev = out_label
        v_out = prev
        total_duration = cur_total

    audio_labels = []

    for i, meta in enumerate(shot_meta):
        if not meta["mute_original"]:
            if not meta["has_audio"]:
                print(f"[提示] 镜头 {meta['id']} 设置了 mute_original=false，但源视频不含音轨，已跳过。")
                continue
            delay_ms = int(round(timeline_starts[i] * 1000))
            orig_chain = [
                f"atrim=start={meta['start']}:end={meta['end']}",
                "asetpts=PTS-STARTPTS",
                f"volume={meta['original_volume_db']}dB",
            ]
            if delay_ms > 0:
                orig_chain.append(f"adelay={delay_ms}|{delay_ms}")
            label = f"[va{i}]"
            filter_parts.append(f"[{i}:a]" + ",".join(orig_chain) + label)
            audio_labels.append(label)

    base_idx = len(shots)
    added_audio_inputs = 0
    for j, track in enumerate(audio_tracks):
        a_path = resolve_asset(project_dir, track["file"])
        if not a_path.exists():
            print(f"[警告] 跳过不存在的音轨: {a_path}")
            continue
        idx = base_idx + added_audio_inputs
        added_audio_inputs += 1
        inputs.extend(["-i", str(a_path)])
        dur = float(track["duration"])
        vol = track.get("volume_db", 0)
        fi = float(track.get("fade_in", 0.0))
        fo = float(track.get("fade_out", 0.0))
        delay_ms = int(round(float(track.get("start", 0.0)) * 1000))

        a_chain = [f"atrim=0:{dur}", "asetpts=PTS-STARTPTS", f"volume={vol}dB"]
        if fi > 0:
            a_chain.append(f"afade=t=in:st=0:d={fi}")
        if fo > 0:
            a_chain.append(f"afade=t=out:st={max(0, round(dur - fo, 3))}:d={fo}")
        if delay_ms > 0:
            a_chain.append(f"adelay={delay_ms}|{delay_ms}")

        label = f"[a{j}]"
        filter_parts.append(f"[{idx}:a]" + ",".join(a_chain) + label)
        audio_labels.append(label)

    cmd = ["ffmpeg", "-y"] + inputs
    if len(audio_labels) == 1:
        cmd += ["-filter_complex", ";".join(filter_parts), "-map", v_out, "-map", audio_labels[0]]
    elif len(audio_labels) > 1:
        filter_parts.append(
            f"{''.join(audio_labels)}amix=inputs={len(audio_labels)}:duration=longest:normalize=0[aout]"
        )
        cmd += ["-filter_complex", ";".join(filter_parts), "-map", v_out, "-map", "[aout]"]
    else:
        cmd += ["-filter_complex", ";".join(filter_parts), "-map", v_out]

    cmd += [
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(out_file),
    ]

    print(f"Rendering -> {out_file} (expected duration: {total_duration:.2f}s) ...")
    subprocess.run(cmd, check=True)
    print(f"Done -> {out_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="按 storyboard.json 执行本地 FFmpeg 渲染")
    parser.add_argument("--project-dir", default=".", help="视频项目目录（默认当前目录）")
    parser.add_argument("--output", default=None, help="自定义输出文件路径（默认 <project-dir>/output/vN.mp4）")
    args = parser.parse_args()
    render(Path(args.project_dir), args.output)
