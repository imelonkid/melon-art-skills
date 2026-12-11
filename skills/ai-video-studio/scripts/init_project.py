#!/usr/bin/env python3
"""初始化标准 AI 视频项目目录结构（写入文件：需显式传入 --dir 与 --name）。"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def build_storyboard_template(project_name: str, resolution: str, fps: int) -> dict:
    return {
        "project": project_name,
        "fps": fps,
        "resolution": resolution,
        "style_guide": {
            "visual_style": "",
            "color_palette": "",
            "lighting": "",
            "prompt_suffix": "",
        },
        "characters": [],
        "shots": [],
        "audio_tracks": [],
    }


def build_budget_template(
    project_name: str,
    billing_month: str,
    usd_limit: float = 20.0,
    credits_limit: float = 500.0,
) -> dict:
    return {
        "project": project_name,
        "billing_month": billing_month,
        "hard_stop": True,
        "warn_threshold_pct": 80,
        "accounts": [
            {
                "id": "subscription_credits",
                "name": "交互式订阅积分通道（Flow / Gemini Web 等）",
                "unit": "credits",
                "mode": "ledger",
                "budget_limit": float(credits_limit),
                "initial_balance": float(credits_limit),
                "spent_in_project": 0.0,
                "notes": "消费级交互通道按台账记账；开片前与关键阶段请用 quota_guard.py sync 校准当前剩余积分。",
            },
            {
                "id": "api_usd",
                "name": "自动化 API 美元预算账户（gemini-api CLI）",
                "unit": "usd",
                "mode": "ledger",
                "monthly_allowance": float(usd_limit),
                "budget_limit": float(usd_limit),
                "initial_balance": float(usd_limit),
                "spent_in_project": 0.0,
                "gcp_billing_bq_table": "",
                "notes": "默认按本项目预算上限硬熔断；如已开启 GCP BigQuery Billing Export，可将 mode 改为 gcp_bigquery 并填入表名。",
            },
        ],
        "ledger": [],
    }


def init_project(
    project_dir: Path,
    project_name: str,
    resolution: str,
    fps: int,
    usd_limit: float = 20.0,
    credits_limit: float = 500.0,
    force: bool = False,
) -> None:
    for sub in ("assets/refs", "assets/images", "assets/videos", "assets/audio", "output"):
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    sb_path = project_dir / "storyboard.json"
    bg_path = project_dir / "budget.json"
    month = datetime.now(timezone.utc).strftime("%Y-%m")

    if force or not sb_path.exists():
        sb_path.write_text(
            json.dumps(build_storyboard_template(project_name, resolution, fps), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    if force or not bg_path.exists():
        bg_path.write_text(
            json.dumps(
                build_budget_template(project_name, month, usd_limit=usd_limit, credits_limit=credits_limit),
                ensure_ascii=False,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )

    print(f"Initialized video project '{project_name}' -> {project_dir.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化标准 AI 视频项目目录结构")
    parser.add_argument("--dir", required=True, help="目标视频项目目录路径")
    parser.add_argument("--name", required=True, help="视频项目名称")
    parser.add_argument("--resolution", default="1920x1080", help="分辨率（默认 1920x1080）")
    parser.add_argument("--fps", type=int, default=24, help="帧率（默认 24）")
    parser.add_argument("--usd-limit", type=float, default=20.0, help="自动化 API 美元预算上限（默认 20.0）")
    parser.add_argument("--credits-limit", type=float, default=500.0, help="交互式订阅积分预算上限（默认 500.0）")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的 storyboard.json / budget.json")
    args = parser.parse_args()
    init_project(
        Path(args.dir),
        args.name,
        args.resolution,
        args.fps,
        usd_limit=args.usd_limit,
        credits_limit=args.credits_limit,
        force=args.force,
    )


if __name__ == "__main__":
    main()
