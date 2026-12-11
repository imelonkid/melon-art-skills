#!/usr/bin/env python3
"""源视频探针与预处理工具（写入文件：需显式传入输出路径或不使用 --inspect/--dry-run）。

用于在调用 gemini-omni-1.2-flash 编辑或续写源视频前：
1. 检查视频时长、分辨率、帧率、音轨与体积（--inspect）；
2. 按需规整为 <=10s / 720p / 24fps，显著压缩上传耗时并防超时；
3. 提供 --strip-audio 剥离原音轨，触发 Omni 重新生成全套音效/配音。

退出码约定：0 成功 | 1 运行失败 | 2 参数校验失败 | 3 依赖缺失（ffmpeg/ffprobe）。
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_RUNTIME = 1
EXIT_VALIDATION = 2
EXIT_MISSING_DEP = 3


def ensure_ffmpeg() -> None:
    missing = [cmd for cmd in ("ffmpeg", "ffprobe") if shutil.which(cmd) is None]
    if missing:
        print(f"[ERROR] 缺少依赖: {', '.join(missing)}（macOS 可运行 `brew install ffmpeg`）", file=sys.stderr)
        sys.exit(EXIT_MISSING_DEP)


def inspect_video(path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate",
        "-of", "json",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    raw = json.loads(res.stdout)
    fmt = raw.get("format", {})
    streams = raw.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    fps = None
    rfr = v_stream.get("r_frame_rate", "")
    if "/" in rfr:
        num, den = rfr.split("/", 1)
        if float(den) > 0:
            fps = round(float(num) / float(den), 2)
    return {
        "path": str(path),
        "duration_seconds": round(float(fmt.get("duration", 0.0)), 3),
        "size_bytes": int(fmt.get("size", 0)),
        "width": int(v_stream.get("width", 0)) if v_stream.get("width") else None,
        "height": int(v_stream.get("height", 0)) if v_stream.get("height") else None,
        "fps": fps,
        "video_codec": v_stream.get("codec_name"),
        "has_audio": has_audio,
    }


def parse_timecode(value: str, total_duration: float, target_duration: float) -> float:
    text = (value or "0").strip().lower()
    if text == "last":
        return max(0.0, total_duration - target_duration)
    if ":" in text:
        parts = text.split(":")
        if len(parts) == 2:
            return float(parts[0]) * 60.0 + float(parts[1])
        if len(parts) == 3:
            return float(parts[0]) * 3600.0 + float(parts[1]) * 60.0 + float(parts[2])
        raise ValueError(f"非法时间码格式: {value!r}（支持秒数、MM:SS、HH:MM:SS 或 last）")
    return float(text)


def build_ffmpeg_cmd(
    input_path: Path,
    output_path: Path,
    start_seconds: float,
    duration: float,
    fps: int | None,
    resolution: str | None,
    strip_audio: bool,
) -> list[str]:
    cmd = ["ffmpeg", "-y", "-ss", f"{start_seconds:.3f}", "-i", str(input_path), "-t", f"{duration:.3f}"]
    vf_filters: list[str] = []
    if resolution:
        try:
            w_str, h_str = resolution.lower().split("x", 1)
            w, h = int(w_str), int(h_str)
        except ValueError as exc:
            raise ValueError(f"非法分辨率格式: {resolution!r}（示例: 1280x720）") from exc
        vf_filters.append(
            f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad=ceil(iw/2)*2:ceil(ih/2)*2"
        )
    if fps:
        vf_filters.append(f"fps={fps}")
    if vf_filters:
        cmd.extend(["-vf", ",".join(vf_filters)])

    cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    if strip_audio:
        cmd.append("-an")
    else:
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    cmd.append(str(output_path))
    return cmd


def main() -> None:
    parser = argparse.ArgumentParser(description="源视频探针与 Omni 编辑/续写前预处理工具")
    parser.add_argument("input", help="源视频路径")
    parser.add_argument("--inspect", action="store_true", help="仅用 ffprobe 输出 JSON 摘要（只读）")
    parser.add_argument("--output", "-o", help="输出视频路径（默认同目录 prepped_<文件名>.mp4）")
    parser.add_argument("--start", default="0", help="起始时间码：秒数 / MM:SS / HH:MM:SS / last（默认 0）")
    parser.add_argument("--duration", type=float, default=10.0, help="裁剪时长秒数（默认 10.0，Omni 编辑上限 10s）")
    parser.add_argument("--fps", type=int, default=24, help="目标帧率（默认 24，传 0 保持原帧率）")
    parser.add_argument("--resolution", default="1280x720", help="最大等比缩放分辨率（默认 1280x720，传 none 不缩放）")
    parser.add_argument("--strip-audio", "-a", action="store_true", help="剥离原音轨（用于 Omni 从零重新生成音效/配音）")
    parser.add_argument("--dry-run", action="store_true", help="仅预览将要执行的 FFmpeg 命令，不写文件")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"[ERROR] 找不到源视频: {input_path}", file=sys.stderr)
        sys.exit(EXIT_VALIDATION)

    ensure_ffmpeg()

    try:
        info = inspect_video(input_path)
    except Exception as exc:
        print(f"[ERROR] ffprobe 读取失败: {exc}", file=sys.stderr)
        sys.exit(EXIT_RUNTIME)

    if args.inspect:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        sys.exit(EXIT_OK)

    if args.duration <= 0 or args.duration > 30:
        print(f"[ERROR] duration 必须在 (0, 30] 之间，当前为 {args.duration}", file=sys.stderr)
        sys.exit(EXIT_VALIDATION)

    try:
        start_sec = parse_timecode(args.start, info["duration_seconds"], args.duration)
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(EXIT_VALIDATION)

    if start_sec < 0 or (info["duration_seconds"] > 0 and start_sec >= info["duration_seconds"]):
        print(f"[ERROR] 起始时间 {start_sec}s 超出视频时长 {info['duration_seconds']}s", file=sys.stderr)
        sys.exit(EXIT_VALIDATION)

    output_path = Path(args.output) if args.output else input_path.with_name(f"prepped_{input_path.stem}.mp4")
    res_arg = None if args.resolution.lower() == "none" else args.resolution
    fps_arg = None if args.fps == 0 else args.fps

    try:
        cmd = build_ffmpeg_cmd(
            input_path=input_path,
            output_path=output_path,
            start_seconds=start_sec,
            duration=args.duration,
            fps=fps_arg,
            resolution=res_arg,
            strip_audio=args.strip_audio,
        )
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(EXIT_VALIDATION)

    if args.dry_run:
        print(f"[DRY-RUN] {' '.join(cmd)}", file=sys.stderr)
        print(str(output_path))
        sys.exit(EXIT_OK)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"[INFO] 正在预处理 {input_path.name} -> {output_path} (strip_audio={args.strip_audio})", file=sys.stderr)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"[ERROR] FFmpeg 预处理失败: {proc.stderr[-400:]}", file=sys.stderr)
        sys.exit(EXIT_RUNTIME)

    print(str(output_path))


if __name__ == "__main__":
    main()
