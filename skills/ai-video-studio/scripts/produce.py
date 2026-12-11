#!/usr/bin/env python3
"""云端多媒体生产执行脚本（写入文件并触发 API 调用：非 --dry-run 必须先过 quota_guard 门禁）。

封装 gemini-api CLI 执行：
- image：gemini-nano-banana-3（关键帧/定妆照/透明通道/局部重绘）
- video：gemini-omni-1.2-flash（360p 试拍 → 1080p/4K、参考图、首尾帧、续写、previous-interaction-id）
- tts：gemini-3.8-flash-tts（多说话人配音/音色合成）
- music：lyria-3.5（立体声配乐）
- --batch jobs.json --concurrency 3：批量并发执行

安全与风控保证：
1. 任何非 --dry-run 调用前强制执行 quota_guard.py check；返回非零码立即 Hard Stop 阻断并警告。
2. 所有报错经 sanitize_error() 脱敏（打码 GEMINI_API_KEY / AIza* / AQ.* / ya29.* / URL 查询参数，并截断大段 HTML）。
3. 退出码契约：0 成功 | 1 运行失败 | 2 预算拦截或参数错误 | 3 鉴权或依赖缺失。
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_RUNTIME = 1
EXIT_BUDGET_OR_VALIDATION = 2
EXIT_AUTH_OR_DEP = 3

DEFAULT_MODELS = {
    "image": "gemini-nano-banana-3",
    "video": "gemini-omni-1.2-flash",
    "tts": "gemini-3.8-flash-tts",
    "music": "lyria-3.5",
}


def sanitize_error(raw: str, env_key: str | None = None) -> str:
    """脱敏 API Key / OAuth Token / URL 敏感查询参数，并截断大段 HTML 错误页。"""
    if not raw:
        return ""
    text = str(raw)
    active_key = env_key if env_key is not None else os.environ.get("GEMINI_API_KEY", "")
    if active_key and len(active_key) >= 8:
        text = text.replace(active_key, "[REDACTED_KEY]")

    text = re.sub(r"AIza[0-9A-Za-z_\-]{20,}", "[REDACTED_KEY]", text)
    text = re.sub(r"AQ\.[0-9A-Za-z_\-]{16,}", "[REDACTED_KEY]", text)
    text = re.sub(r"ya29\.[0-9A-Za-z_\-]+", "[REDACTED_TOKEN]", text)
    text = re.sub(r"Bearer\s+[A-Za-z0-9_\-\.]+", "Bearer [REDACTED_TOKEN]", text, flags=re.IGNORECASE)
    text = re.sub(
        r"([?&](?:key|api_key|apiKey|access_token|auth|signature)=)[^&\s\"'<>()]+",
        r"\1[REDACTED]",
        text,
    )
    if "<html" in text.lower() or "<!doctype" in text.lower():
        m = re.search(r"<title>(.*?)</title>", text, flags=re.IGNORECASE | re.DOTALL)
        text = f"HTTP Error Response: {m.group(1).strip()}" if m else re.sub(r"<[^>]+>", " ", text)

    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > 500:
        text = text[:497] + "..."
    return text


def build_cli_command(job: dict, project_dir: Path, dry_run: bool = False) -> tuple[list[str], Path]:
    kind = job.get("type", "").strip().lower()
    if kind not in DEFAULT_MODELS:
        raise ValueError(f"不支持的任务类型: {kind!r}（仅支持 image / video / tts / music）")

    prompt = job.get("prompt", "").strip()
    if not prompt:
        raise ValueError(f"{kind} 任务缺少 prompt")

    out_rel = job.get("output", "").strip()
    if not out_rel:
        raise ValueError(f"{kind} 任务缺少 output 路径")
    out_path = Path(out_rel) if Path(out_rel).is_absolute() else (project_dir / out_rel)

    model = job.get("model") or DEFAULT_MODELS[kind]
    cmd = ["gemini-api", kind, prompt, "-m", model, "-o", "json", "--out", str(out_path)]

    for ref in job.get("inputs", []):
        ref_path = Path(ref) if Path(ref).is_absolute() else (project_dir / ref)
        cmd.extend(["-i", str(ref_path)])

    if job.get("aspect_ratio"):
        cmd.extend(["--aspect-ratio", str(job["aspect_ratio"])])
    if kind == "image" and job.get("image_size"):
        cmd.extend(["--image-size", str(job["image_size"])])
    if kind == "video" and job.get("resolution"):
        cmd.extend(["--resolution", str(job["resolution"])])
    if job.get("previous_interaction_id"):
        cmd.extend(["--previous-interaction-id", str(job["previous_interaction_id"])])
    if kind == "tts" and job.get("multi_speaker"):
        cmd.extend(["--multi-speaker", str(job["multi_speaker"])])
    if kind == "tts" and job.get("voice"):
        cmd.extend(["--voice", str(job["voice"])])
    if job.get("body"):
        body_str = json.dumps(job["body"], ensure_ascii=False) if isinstance(job["body"], dict) else str(job["body"])
        cmd.extend(["--body", body_str])
    if dry_run:
        cmd.append("--dry-run")

    return cmd, out_path


def run_quota_check(project_dir: Path, estimated_total: float, account: str = "api_usd") -> int:
    guard_script = Path(__file__).resolve().parent / "quota_guard.py"
    res = subprocess.run(
        [
            sys.executable,
            str(guard_script),
            "--project-dir", str(project_dir),
            "check",
            "--account", account,
            "--estimated", f"{estimated_total:.4f}",
        ],
        capture_output=True,
        text=True,
    )
    if res.stdout:
        print(res.stdout.strip(), file=sys.stderr)
    if res.stderr:
        print(res.stderr.strip(), file=sys.stderr)
    return res.returncode


def run_quota_record(project_dir: Path, cost: float, note: str, account: str = "api_usd") -> None:
    if cost <= 0:
        return
    guard_script = Path(__file__).resolve().parent / "quota_guard.py"
    res = subprocess.run(
        [
            sys.executable,
            str(guard_script),
            "--project-dir", str(project_dir),
            "record",
            "--account", account,
            "--cost", f"{cost:.4f}",
            "--note", note,
        ],
        capture_output=True,
        text=True,
    )
    if res.stdout:
        print(res.stdout.strip(), file=sys.stderr)


def execute_job(job: dict, project_dir: Path, dry_run: bool) -> dict:
    cmd, out_path = build_cli_command(job, project_dir, dry_run=dry_run)
    if not dry_run:
        out_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        err_msg = sanitize_error(proc.stderr or proc.stdout)
        return {
            "ok": False,
            "type": job.get("type"),
            "output": str(out_path),
            "returncode": proc.returncode,
            "error": err_msg,
        }
    return {
        "ok": True,
        "type": job.get("type"),
        "output": str(out_path),
        "estimated_usd": float(job.get("estimated_usd", 0.0)),
        "dry_run": dry_run,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="云端多媒体生产执行工具（内置预算熔断与报错脱敏）")
    parser.add_argument("--project-dir", required=True, help="独立视频项目目录路径")
    parser.add_argument("--account", default="api_usd", help="预算扣减账户 ID（默认 api_usd）")
    parser.add_argument("--batch", help="批量任务 JSON 清单路径（数组格式）")
    parser.add_argument("--type", choices=sorted(DEFAULT_MODELS), help="单任务类型：image / video / tts / music")
    parser.add_argument("--prompt", help="单任务提示词")
    parser.add_argument("--output", help="单任务输出路径（相对 project-dir 或绝对路径）")
    parser.add_argument("--model", help="覆盖默认模型")
    parser.add_argument("--input", dest="inputs", action="append", default=[], help="参考图/参考视频路径（可重复）")
    parser.add_argument("--aspect-ratio", help="画幅，如 16:9 / 9:16")
    parser.add_argument("--resolution", help="视频分辨率，如 360p / 720p / 1080p / 4k")
    parser.add_argument("--image-size", help="图片尺寸，如 1K / 2K / 4K")
    parser.add_argument("--previous-interaction-id", help="上一轮 interaction ID（多轮增量微调）")
    parser.add_argument("--multi-speaker", help="多说话人映射，如 Alice=Kore,Bob=Puck")
    parser.add_argument("--estimated-usd", type=float, default=0.05, help="单任务预估美元成本（用于 quota_guard 门禁）")
    parser.add_argument("--concurrency", type=int, default=3, help="批量并发数（默认 3）")
    parser.add_argument("--dry-run", action="store_true", help="离线预检模式，不实际计费也不记账")
    args = parser.parse_args()

    project_dir = Path(args.project_dir)
    if not (project_dir / "budget.json").is_file():
        print(f"[ERROR] 找不到 {project_dir / 'budget.json'}，请先运行 init_project.py", file=sys.stderr)
        sys.exit(EXIT_BUDGET_OR_VALIDATION)

    if shutil.which("gemini-api") is None:
        print("[ERROR] 未找到 `gemini-api` CLI，请先安装 google-gemini/gemini-api-cli", file=sys.stderr)
        sys.exit(EXIT_AUTH_OR_DEP)

    if args.batch:
        batch_path = Path(args.batch)
        if not batch_path.is_file():
            print(f"[ERROR] 找不到批量任务文件: {batch_path}", file=sys.stderr)
            sys.exit(EXIT_BUDGET_OR_VALIDATION)
        jobs = json.loads(batch_path.read_text(encoding="utf-8"))
        if not isinstance(jobs, list) or not jobs:
            print("[ERROR] 批量任务 JSON 必须为非空数组", file=sys.stderr)
            sys.exit(EXIT_BUDGET_OR_VALIDATION)
    else:
        if not (args.type and args.prompt and args.output):
            print("[ERROR] 单任务模式必须提供 --type、--prompt 与 --output（或使用 --batch）", file=sys.stderr)
            sys.exit(EXIT_BUDGET_OR_VALIDATION)
        jobs = [
            {
                "type": args.type,
                "prompt": args.prompt,
                "output": args.output,
                "model": args.model,
                "inputs": args.inputs,
                "aspect_ratio": args.aspect_ratio,
                "resolution": args.resolution,
                "image_size": args.image_size,
                "previous_interaction_id": args.previous_interaction_id,
                "multi_speaker": args.multi_speaker,
                "estimated_usd": args.estimated_usd,
            }
        ]

    estimated_total = sum(float(j.get("estimated_usd", 0.05)) for j in jobs)
    guard_rc = run_quota_check(project_dir, estimated_total, account=args.account)
    if guard_rc != 0:
        print(
            "[HARD STOP] 预算预检未通过：超出项目设定上限或余额无法核验，已阻断本次生产任务！",
            file=sys.stderr,
        )
        sys.exit(guard_rc)

    workers = max(1, min(args.concurrency, len(jobs)))
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute_job, job, project_dir, args.dry_run) for job in jobs]
        for fut in as_completed(futures):
            results.append(fut.result())

    succeeded = [r for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]

    if not args.dry_run and succeeded:
        spent = sum(r["estimated_usd"] for r in succeeded)
        run_quota_record(project_dir, spent, f"produce.py 批量生成 {len(succeeded)} 项", account=args.account)

    print(json.dumps({"succeeded": succeeded, "failed": failed}, ensure_ascii=False, indent=2))
    if failed:
        if any(r.get("returncode") == 3 for r in failed):
            sys.exit(EXIT_AUTH_OR_DEP)
        sys.exit(EXIT_RUNTIME)


if __name__ == "__main__":
    main()
