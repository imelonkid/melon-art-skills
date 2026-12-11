#!/usr/bin/env python3
"""初始化标准 AI 视觉资产项目目录结构（写入文件：需显式传入 --dir 与 --name）。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PRESET_TEMPLATES = {
    "single": {
        "style_guide": {
            "art_style": "editorial warm gouache and crisp ink illustration",
            "color_palette": "warm cream, roasted amber, espresso brown, soft sage accents",
            "lighting": "soft diffused daylight with gentle ambient bounce",
            "negative_rules": "no watermark, no gibberish text, no cropped limbs, no oversaturated neon",
            "prompt_suffix": "high detail, clean composition, balanced negative space, studio quality",
        },
        "items": [
            {
                "id": "hero_01",
                "title": "主视觉定稿",
                "kind": "single",
                "aspect_ratio": "16:9",
                "image_size": "2K",
                "subject_prompt": "describe your main subject, pose, and environment here",
                "refs": [],
                "output": "assets/raw/hero_01.png",
            }
        ],
    },
    "turnaround": {
        "style_guide": {
            "art_style": "clean anime cel-shaded character concept art",
            "color_palette": "harmonious cohesive character palette",
            "lighting": "neutral flat studio lighting, zero harsh directional shadows",
            "negative_rules": "no dramatic rim shadows, no text labels, no cropped head or feet",
            "prompt_suffix": "consistent proportions, crisp lineart, plain light gray background",
        },
        "items": [
            {
                "id": "char_anchor",
                "title": "角色正面定妆照",
                "kind": "single",
                "aspect_ratio": "3:4",
                "image_size": "2K",
                "subject_prompt": "full body front standing pose of the character",
                "refs": [],
                "output": "assets/refs/char_anchor.png",
            },
            {
                "id": "char_turnaround",
                "title": "角色三视图（正 / 侧 / 背）",
                "kind": "turnaround",
                "aspect_ratio": "16:9",
                "image_size": "2K",
                "subject_prompt": "matching character from reference image in front, side profile, and back views",
                "refs": ["assets/refs/char_anchor.png"],
                "output": "assets/raw/char_turnaround.png",
            },
        ],
    },
    "mascot": {
        "style_guide": {
            "art_style": "friendly minimal flat-shaded vector mascot illustration with bold warm outlines",
            "color_palette": "warm golden yellow, cream white, roasted orange, dark cocoa outline",
            "lighting": "clean soft top-left studio fill, zero drop shadow",
            "negative_rules": "no checkerboard pattern, no background scenery, no tiny illegible details, no text",
            "prompt_suffix": "centered icon composition with 15% safe margin, readable at 32x32 favicon scale",
        },
        "items": [
            {
                "id": "mascot_main",
                "title": "主吉祥物透明底图标",
                "kind": "mascot_transparent",
                "aspect_ratio": "1:1",
                "image_size": "2K",
                "subject_prompt": "describe your brand mascot character and iconic prop here",
                "refs": [],
                "output": "assets/raw/mascot_main.png",
            }
        ],
    },
    "icon_pack": {
        "style_guide": {
            "art_style": "tactile minimal 3D-lite studio icon set with smooth ceramic matte finish",
            "color_palette": "warm ivory, amber gold, terracotta, muted slate",
            "lighting": "consistent top-left softbox studio lighting",
            "negative_rules": "no text, no watermark, no inconsistent camera angle",
            "prompt_suffix": "centered object with 15% safe margin, unified scale and outline thickness",
        },
        "items": [
            {
                "id": "icon_01",
                "title": "基准风格图标 #01",
                "kind": "icon_pack",
                "aspect_ratio": "1:1",
                "image_size": "1K",
                "subject_prompt": "describe first benchmark icon object here",
                "refs": [],
                "output": "assets/refs/icon_01.png",
            },
            {
                "id": "icon_02",
                "title": "系列图标 #02（锁风格）",
                "kind": "icon_pack",
                "aspect_ratio": "1:1",
                "image_size": "1K",
                "subject_prompt": "describe second icon object matching the exact material and angle of icon_01",
                "refs": ["assets/refs/icon_01.png"],
                "output": "assets/raw/icon_02.png",
            },
        ],
    },
}


def init_image_project(project_dir: Path, project_name: str, preset: str = "single", force: bool = False) -> Path:
    for sub in ("assets/refs", "assets/raw", "assets/exports"):
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    tpl = PRESET_TEMPLATES[preset]
    brief = {
        "project": project_name,
        "preset": preset,
        "default_model": "gemini-nano-banana-3",
        "style_guide": tpl["style_guide"],
        "subjects": [],
        "items": tpl["items"],
    }
    brief_path = project_dir / "brief.json"
    if force or not brief_path.exists():
        brief_path.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Initialized image project '{project_name}' ({preset}) -> {project_dir.resolve()}")
    return brief_path


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化标准 AI 视觉资产项目目录结构")
    parser.add_argument("--dir", required=True, help="目标视觉资产项目目录路径")
    parser.add_argument("--name", required=True, help="项目名称")
    parser.add_argument(
        "--preset",
        choices=sorted(PRESET_TEMPLATES.keys()),
        default="single",
        help="资产预设模板：single / turnaround / mascot / icon_pack（默认 single）",
    )
    parser.add_argument("--force", action="store_true", help="覆盖已存在的 brief.json")
    args = parser.parse_args()
    init_image_project(Path(args.dir), args.name, preset=args.preset, force=args.force)


if __name__ == "__main__":
    main()
