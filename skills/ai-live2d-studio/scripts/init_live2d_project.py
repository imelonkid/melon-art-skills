#!/usr/bin/env python3
"""Initialize an isolated Live2D split project directory and export Stage 0 & Stage 1 prompts.

Pure Python standard library (zero third-party dependencies).

Usage:
  python3 init_live2d_project.py --dir /path/to/my-character --name alice --preset standard --notes "蓝色双马尾、黑色百褶裙"
  python3 init_live2d_project.py --dir /path/to/my-character --name alice --preset pro
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from templates import PRESETS, STAGE0_PRIORS, build_layer_prompt  # noqa: E402

PROJECT_SUBDIRS: Tuple[str, ...] = (
    "input",
    "priors",
    "prompts",
    "raw_layers",
    "clean_layers",
    "output",
)


def build_prompt_bundle(preset: str = "standard", name: str = "character", notes: str = "") -> Dict[str, Any]:
    """Assemble structured Stage 0 priors and Stage 1 layer prompts."""
    if preset not in PRESETS:
        raise ValueError(f"Unknown preset '{preset}'. Choose from: {', '.join(sorted(PRESETS))}")

    priors_list: List[Dict[str, Any]] = [
        {
            "id": p.id,
            "order": p.order,
            "title_zh": p.title_zh,
            "filename": p.filename,
            "required": p.required,
            "prompt": p.prompt,
        }
        for p in STAGE0_PRIORS
    ]

    layers_list: List[Dict[str, Any]] = [
        {
            "index": spec.index,
            "id": spec.id,
            "filename": spec.filename,
            "group": spec.group,
            "group_zh": spec.group_zh,
            "title_zh": spec.title_zh,
            "sem_color_name": spec.sem_color_name,
            "sem_color_hex": spec.sem_color_hex,
            "prompt": build_layer_prompt(spec, character_notes=notes),
        }
        for spec in PRESETS[preset]
    ]

    return {
        "character": name,
        "preset": preset,
        "notes": notes,
        "priors": priors_list,
        "layers": layers_list,
    }


def render_prompts_markdown(bundle: Dict[str, Any]) -> str:
    """Render human-readable Markdown prompt checklist for Stage 0 and Stage 1."""
    name = bundle["character"]
    preset = bundle["preset"]
    notes = str(bundle.get("notes", ""))
    layers = bundle["layers"]

    md_lines: List[str] = [
        f"# Live2D 拆层 Prompt 清单 — `{name}` ({preset} · {len(layers)} 层)",
        "",
        (
            "> 使用方式：在交互式多模态生图会话中上传 `input/character.png` 后，"
            "先按顺序发送 **Stage 0** 先验 Prompt（至少发送 `clay` 和 `part_seg`），"
            "再依次发送 **Stage 1** 拆层 Prompt，并将下载结果按对应编号文件名保存到 `raw_layers/`。"
        ),
        "",
    ]
    if notes.strip():
        md_lines.extend([f"**角色特征备注**：{notes.strip()}", ""])

    md_lines.extend(
        [
            "---",
            "",
            "## Stage 0：感知先验图（保存到 `priors/`，前 2 项必选）",
            "",
        ]
    )
    for p in bundle["priors"]:
        tag = "必选推荐" if p["required"] else "可选参考"
        md_lines.extend(
            [
                f"### 0.{p['order']} {p['title_zh']} — `{p['filename']}`（{tag}）",
                "",
                "```text",
                p["prompt"],
                "```",
                "",
            ]
        )

    md_lines.extend(
        [
            "---",
            "",
            "## Stage 1：按序拆层（下载到 `raw_layers/`，按文件名编号保存）",
            "",
        ]
    )
    cur_group = None
    for layer in layers:
        if layer["group"] != cur_group:
            cur_group = layer["group"]
            md_lines.extend([f"### 分组：`{layer['group']}`（{layer['group_zh']}）", ""])
        md_lines.extend(
            [
                f"#### {layer['index']:02d}. {layer['title_zh']} -> `raw_layers/{layer['filename']}`",
                f"- 语义参考色：`{layer['sem_color_name']}` (`{layer['sem_color_hex']}`)",
                "",
                "```text",
                layer["prompt"],
                "```",
                "",
            ]
        )

    return "\n".join(md_lines)


def init_live2d_project(
    project_dir: Path,
    name: str = "character",
    preset: str = "standard",
    notes: str = "",
) -> Tuple[Path, Path, Path]:
    """Create standard Live2D project folders and export prompts/prompts.{md,json}."""
    root = Path(project_dir).expanduser().resolve()
    for sub in PROJECT_SUBDIRS:
        (root / sub).mkdir(parents=True, exist_ok=True)

    bundle = build_prompt_bundle(preset=preset, name=name, notes=notes)
    prompts_dir = root / "prompts"

    json_path = prompts_dir / "prompts.json"
    json_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md_path = prompts_dir / "prompts.md"
    md_path.write_text(render_prompts_markdown(bundle), encoding="utf-8")

    return root, md_path, json_path


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Initialize an isolated Live2D split project directory and export Stage 0/1 prompts."
    )
    parser.add_argument("--dir", required=True, help="Target isolated Live2D project directory")
    parser.add_argument("--name", default="character", help="Character name for output PSD (default: character)")
    parser.add_argument(
        "--preset",
        choices=sorted(PRESETS.keys()),
        default="standard",
        help="Layer preset: standard (15 layers) or pro (31 layers) (default: standard)",
    )
    parser.add_argument("--notes", default="", help="Optional character traits (e.g. '蓝色双马尾、黑色百褶裙')")
    args = parser.parse_args(argv)

    root, md_path, json_path = init_live2d_project(
        project_dir=Path(args.dir),
        name=args.name,
        preset=args.preset,
        notes=args.notes,
    )
    layer_count = len(PRESETS[args.preset])
    print(f"[OK] Initialized Live2D project: {root}")
    print(f"  Character : {args.name}")
    print(f"  Preset    : {args.preset} ({layer_count} layers + {len(STAGE0_PRIORS)} Stage 0 priors)")
    print(f"  Prompts MD: {md_path}")
    print(f"  Prompts JS: {json_path}")
    print("  Next step : Place original artwork at input/character.png, then follow prompts/prompts.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
