#!/usr/bin/env python3
"""根据 brief.json 编译标准化英文 Prompt 清单（prompts.md）与批量任务文件（jobs.json）。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KIND_RULES: dict[str, str] = {
    "single": "Balanced editorial composition, crisp focus on primary subject.",
    "turnaround": (
        "Character turnaround reference sheet showing front view, side profile view, and back view "
        "in consistent proportions, height alignment, outfit details, and neutral flat lighting."
    ),
    "mascot_transparent": (
        "Isolated centered mascot/icon silhouette with clean outer edges, bold readable shapes even at 32px, "
        "transparent background (or pure uniform flat background with zero drop shadow and zero checkerboard pattern)."
    ),
    "icon_pack": (
        "Unified icon set member matching the exact camera angle, stroke weight, material finish, "
        "and 15% safe margin of the benchmark reference icon."
    ),
    "inpaint": (
        "Keep 100% of unedited regions, composition, perspective, and lighting pixel-aligned with the reference image. "
        "Modify ONLY the explicitly specified target region."
    ),
}


def compile_item_prompt(brief: dict[str, Any], item: dict[str, Any]) -> str:
    sg = brief.get("style_guide", {})
    subjects = brief.get("subjects", [])
    kind = str(item.get("kind", "single")).strip().lower()

    parts: list[str] = []
    subj_prompt = str(item.get("subject_prompt", "")).strip()
    if subj_prompt:
        parts.append(subj_prompt if subj_prompt[-1] in ".!?" else f"{subj_prompt}.")

    if subjects:
        anchor_items: list[str] = []
        for s in subjects:
            if isinstance(s, str):
                val = s.strip()
                if val:
                    anchor_items.append(val)
            elif isinstance(s, dict):
                anchor = str(s.get("anchor", "")).strip()
                if anchor:
                    name = str(s.get("name", "")).strip()
                    anchor_items.append(f"{name}: {anchor}" if name else anchor)
        if anchor_items:
            parts.append(f"Consistent anchors: {'; '.join(anchor_items)}.")

    if kind in KIND_RULES:
        parts.append(KIND_RULES[kind])

    for key, label in (
        ("art_style", "Art style"),
        ("color_palette", "Color palette"),
        ("lighting", "Lighting"),
    ):
        val = str(sg.get(key, "")).strip()
        if val:
            parts.append(f"{label}: {val}.")

    suffix = str(sg.get("prompt_suffix", "")).strip()
    if suffix:
        parts.append(suffix.rstrip(".") + ".")

    neg = str(sg.get("negative_rules", "")).strip()
    if neg:
        parts.append(f"Avoid: {neg}.")

    return " ".join(parts).strip()


def build_prompts(project_dir: Path) -> tuple[Path, Path]:
    brief_path = project_dir / "brief.json"
    if not brief_path.is_file():
        raise FileNotFoundError(f"找不到 {brief_path}，请先运行 init_image_project.py")

    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    project = brief.get("project", "AI Image Project")
    default_model = brief.get("default_model", "gemini-nano-banana-3")
    items = brief.get("items", [])

    jobs: list[dict[str, Any]] = []
    md_lines: list[str] = [
        f"# 视觉资产 Prompt 清单 — `{project}`",
        "",
        f"- 预设类型：`{brief.get('preset', 'custom')}`",
        f"- 默认模型：`{default_model}`",
        "",
        "---",
        "",
    ]

    for idx, item in enumerate(items, 1):
        prompt = compile_item_prompt(brief, item)
        item_id = item.get("id", f"item_{idx:02d}")
        title = item.get("title", item_id)
        output = item.get("output", f"assets/raw/{item_id}.png")
        refs = item.get("refs", [])
        aspect = item.get("aspect_ratio", "1:1")
        img_size = item.get("image_size", "2K")

        jobs.append(
            {
                "id": item_id,
                "type": "image",
                "model": item.get("model", default_model),
                "prompt": prompt,
                "inputs": refs,
                "aspect_ratio": aspect,
                "image_size": img_size,
                "output": output,
            }
        )

        md_lines.extend(
            [
                f"## {idx:02d}. {title} (`{item_id}`)",
                f"- 类型：`{item.get('kind', 'single')}` · 画幅：`{aspect}` · 尺寸：`{img_size}`",
                f"- 输出路径：`{output}`",
                f"- 参考图：{', '.join(f'`{r}`' for r in refs) if refs else '无（基准首图）'}",
                "",
                "```text",
                prompt,
                "```",
                "",
            ]
        )

    md_path = project_dir / "prompts.md"
    jobs_path = project_dir / "jobs.json"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    jobs_path.write_text(json.dumps(jobs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Compiled {len(jobs)} prompt(s) -> {md_path} & {jobs_path}")
    return md_path, jobs_path


def main() -> int:
    parser = argparse.ArgumentParser(description="从 brief.json 编译标准化视觉资产 Prompt 与任务清单")
    parser.add_argument("--project-dir", required=True, help="独立视觉资产项目目录")
    args = parser.parse_args()
    try:
        build_prompts(Path(args.project_dir))
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"[ERROR] brief.json 格式错误: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
