#!/usr/bin/env python3
"""初始化 2.5D 实时重打光项目目录与贴图 Prompt 模板（纯标准库，需显式传入 --dir 与 --name）。"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_SCENE = (
    "Atmospheric vintage study interior: foreground carved wooden desk with open leather book "
    "and brass candlestick on the left, midground upright wooden piano on the right, "
    "background textured stone wall with framed oil painting and bookshelf"
)


def build_prompts(scene: str, aspect_ratio: str) -> dict:
    clean_scene = scene.strip() or DEFAULT_SCENE
    albedo_prompt = (
        f"{clean_scene}, {aspect_ratio} wide angle, strong 3-layer depth with clear foreground, "
        f"midground, and background occlusion. Even soft diffuse ambient lighting from all directions, "
        f"flat shadowless illumination, no harsh directional shadows, no pitch black areas, "
        f"rich surface micro-relief details, photorealistic."
    )
    depth_prompt = (
        f"Generate an exact 1:1 pixel-aligned grayscale depth map of this exact reference image "
        f"({clean_scene}). Keep every object silhouette, foreground edge, midground subject, and "
        f"background wall structure in the exact same pixel coordinates. Pure white = closest "
        f"foreground objects, smooth mid-gray = midground objects, dark gray to pure black = "
        f"farthest background wall. Pure smooth depth gradient only, zero surface textures, "
        f"zero text, zero borders."
    )
    normal_prompt = (
        f"Generate an exact 1:1 pixel-aligned tangent-space normal map of this exact reference image "
        f"({clean_scene}), keeping all object boundaries identical in pixel coordinates. "
        f"Standard OpenGL normal map colors: lavender-blue RGB(128,128,255) for surfaces facing "
        f"the camera, cyan/teal for left-facing bevels, pink/magenta for right-facing edges, "
        f"yellow-green for upward-facing surfaces. Crisp surface micro-relief, no cast shadows, "
        f"zero text."
    )
    return {
        "albedo": {
            "title": "1) 柔和漫射固有色底图（Albedo Map）",
            "target_file": "maps/albedo.png",
            "requires_reference": False,
            "prompt": albedo_prompt,
            "checklist": [
                "暗部（桌底、墙角、遮挡背面）仍有清晰纹理细节，无死黑定向阴影",
                "画面具备明确的前/中/后三层空间纵深遮挡关系",
                "无强烈单向高光或自带投影，适合作为重打光固有色底图",
            ],
        },
        "depth": {
            "title": "2) 1:1 像素对齐灰度深度图（Depth Map）",
            "target_file": "maps/depth.png",
            "requires_reference": True,
            "reference_file": "maps/albedo.<ext>",
            "prompt": depth_prompt,
            "checklist": [
                "必须以定稿 Albedo 作为参考图输入生成",
                "近白远黑灰度过渡平滑，无多余表面纹理或文字水印",
                "在拉帘对齐模式下核对主要物体轮廓与 Albedo 1:1 像素重合",
            ],
        },
        "normal": {
            "title": "3) 1:1 像素对齐切线空间法线图（Tangent-Space Normal Map）",
            "target_file": "maps/normal.png",
            "requires_reference": True,
            "reference_file": "maps/albedo.<ext>",
            "prompt": normal_prompt,
            "checklist": [
                "必须以定稿 Albedo 作为参考图输入生成",
                "整体为 OpenGL 紫蓝基调 RGB(128,128,255)，保留微浮雕细节且无投影",
                "在 WebGL 中将鼠标移至前景物体左侧验证受光方向，如反向可切换 uFlipX/uFlipY",
            ],
        },
    }


def build_config(project_name: str, scene: str, aspect_ratio: str) -> dict:
    return {
        "project": project_name,
        "scene": scene.strip() or DEFAULT_SCENE,
        "aspect_ratio": aspect_ratio,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "maps": {
            "albedo": "maps/albedo.png",
            "depth": "maps/depth.png",
            "normal": "maps/normal.png",
        },
        "viewer_defaults": {
            "use_ign": True,
            "flip_x": True,
            "flip_y": False,
            "light_z": 0.58,
            "color_preset": "warm",
        },
    }


def render_prompts_markdown(project_name: str, scene: str, aspect_ratio: str, prompts: dict) -> str:
    channels = "四通道" if "emission" in prompts else "三通道"
    lines = [
        f"# {project_name} · 2.5D 重打光{channels} Prompt 清单",
        "",
        f"- **场景描述**：{scene.strip() or DEFAULT_SCENE}",
        f"- **画幅比例**：`{aspect_ratio}`",
        "- **执行顺序**：先生成并人工验收 `Albedo` 底图 → 再以 `Albedo` 为参考图分别提取以下其余通道 → 运行 `build_relight_viewer.py --inline` 验证对齐与打光。",
        "",
    ]
    for item in prompts.values():
        lines.append(f"## {item['title']}")
        lines.append("")
        lines.append(f"- **保存路径**：`{item['target_file']}`（支持 `.png` / `.jpg` / `.webp`）")
        if item.get("requires_reference"):
            lines.append(f"- **参考图要求**：必须上传定稿 `{item['reference_file']}` 作为参考图")
        lines.append("")
        lines.append("```text")
        lines.append(item["prompt"])
        lines.append("```")
        lines.append("")
        lines.append("**人工验收要点：**")
        for check in item["checklist"]:
            lines.append(f"- [ ] {check}")
        lines.append("")
    return "\n".join(lines)


def init_relight_project(
    project_dir: Path,
    project_name: str,
    scene: str = DEFAULT_SCENE,
    aspect_ratio: str = "16:9",
    force: bool = False,
    emission: bool = False,
) -> None:
    for sub in ("maps", "output"):
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    config_path = project_dir / "relight.json"
    prompts_json_path = project_dir / "prompts.json"
    prompts_md_path = project_dir / "prompts.md"

    prompts = build_prompts(scene, aspect_ratio)
    config = build_config(project_name, scene, aspect_ratio)
    if emission:
        config["maps"]["emission"] = "maps/emission.png"
        prompts["emission"] = {
            "title": "4) 彩色自发光图（Emission Map）",
            "target_file": config["maps"]["emission"],
            "requires_reference": True,
            "reference_file": "maps/albedo.<ext>",
            "prompt": (
                "Create a 1:1 pixel-aligned RGB emission map from the final albedo. "
                "Keep only visible luminous surfaces such as lamp glass and illuminated window panes "
                "in their intended light colors. Preserve exact edges, frames and foreground occlusion. "
                "Everything else must be pure black. No glow, reflections, cast light, labels or resizing."
            ),
            "checklist": [
                "与定稿 Albedo 画布、裁切和方向完全一致，优先用无损 PNG",
                "窗框、遮挡物和非发光表面为黑色，不烘焙光晕和反射",
                "拉帘核对灯面边缘，夜间开关自发光检查漏光",
            ],
        }
    prompts_payload = {
        "project": project_name,
        "scene": config["scene"],
        "aspect_ratio": aspect_ratio,
        "prompts": prompts,
    }

    if force or not config_path.exists():
        config_path.write_text(
            json.dumps(config, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    if force or not prompts_json_path.exists():
        prompts_json_path.write_text(
            json.dumps(prompts_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    if force or not prompts_md_path.exists():
        prompts_md_path.write_text(
            render_prompts_markdown(project_name, config["scene"], aspect_ratio, prompts),
            encoding="utf-8",
        )

    print(f"Initialized 2.5D relight project '{project_name}' -> {project_dir.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化 2.5D 实时重打光项目目录与贴图 Prompt 模板")
    parser.add_argument("--dir", required=True, help="目标重打光项目目录路径")
    parser.add_argument("--name", required=True, help="项目名称")
    parser.add_argument("--scene", default=DEFAULT_SCENE, help="场景描述（推荐英文，包含前/中/后三层元素）")
    parser.add_argument("--aspect-ratio", default="16:9", help="目标画幅比例（默认 16:9）")
    parser.add_argument("--emission", action="store_true", help="增加自发光贴图配置与提取提示词")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的 relight.json / prompts.json / prompts.md")
    args = parser.parse_args()
    init_relight_project(
        project_dir=Path(args.dir),
        project_name=args.name,
        scene=args.scene,
        aspect_ratio=args.aspect_ratio,
        force=args.force,
        emission=args.emission,
    )


if __name__ == "__main__":
    main()
