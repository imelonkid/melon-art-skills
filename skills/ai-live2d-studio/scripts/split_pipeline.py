#!/usr/bin/env python3
"""Live2D Split Pipeline: Green-Screen Chroma-Key + Alignment + Skin Anchor + Grouped PSD + QA Audit.

All commands operate on an explicit isolated project directory via `--project-dir <dir>`.
Optional third-party libraries (numpy, Pillow, psd-tools, watchdog) are lazy-imported only
inside commands that require them, so `--help`, `status`, and `py_compile` work with pure stdlib.

Usage:
  python3 split_pipeline.py --project-dir <dir> status
  python3 split_pipeline.py --project-dir <dir> process [--key-threshold 0.24] [--key-softness 0.16]
  python3 split_pipeline.py --project-dir <dir> pack [--name <character>]
  python3 split_pipeline.py --project-dir <dir> watch
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from templates import lookup_layer_group  # noqa: E402

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
INDEX_RE = re.compile(r"^(\d+)[_\-\s]*(.*)$")
EXIT_MISSING_DEP = 3


class MissingDependencyError(RuntimeError):
    """Raised when an optional runtime dependency is unavailable."""


@dataclass(frozen=True)
class ProjectPaths:
    root: Path
    input_dir: Path
    priors_dir: Path
    prompts_dir: Path
    raw_dir: Path
    clean_dir: Path
    output_dir: Path

    @classmethod
    def from_root(cls, project_dir: Path) -> "ProjectPaths":
        root = Path(project_dir).expanduser().resolve()
        return cls(
            root=root,
            input_dir=root / "input",
            priors_dir=root / "priors",
            prompts_dir=root / "prompts",
            raw_dir=root / "raw_layers",
            clean_dir=root / "clean_layers",
            output_dir=root / "output",
        )

    def ensure_dirs(self) -> None:
        for d in (
            self.input_dir,
            self.priors_dir,
            self.prompts_dir,
            self.raw_dir,
            self.clean_dir,
            self.output_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


def _require_imaging() -> Tuple[Any, Any]:
    """Lazy-import numpy and PIL.Image; raise MissingDependencyError with clear hint if missing."""
    missing: List[str] = []
    np_mod = None
    image_mod = None
    try:
        import numpy as np  # type: ignore

        np_mod = np
    except ImportError:
        missing.append("numpy")
    try:
        from PIL import Image  # type: ignore

        image_mod = Image
    except ImportError:
        missing.append("pillow")

    if missing:
        pkg_str = " ".join(missing)
        raise MissingDependencyError(
            f"Missing required imaging dependency: {', '.join(missing)}. "
            f"Install with: python3 -m pip install {pkg_str}"
        )
    return np_mod, image_mod


def _require_watchdog() -> Tuple[Any, Any]:
    """Lazy-import watchdog Observer & FileSystemEventHandler."""
    try:
        from watchdog.events import FileSystemEventHandler  # type: ignore
        from watchdog.observers import Observer  # type: ignore
    except ImportError as exc:
        raise MissingDependencyError(
            "Missing required dependency for watch mode: watchdog. "
            "Install with: python3 -m pip install watchdog"
        ) from exc
    return Observer, FileSystemEventHandler


def _try_import_psd_tools() -> Optional[Tuple[Any, Any, Any]]:
    """Optional lazy-import of psd_tools; returns None when not installed."""
    try:
        from psd_tools import PSDImage  # type: ignore
        from psd_tools.api.layers import Group, PixelLayer  # type: ignore
    except ImportError:
        return None
    return PSDImage, Group, PixelLayer


def find_reference_image(paths: ProjectPaths) -> Optional[Path]:
    """Locate original character artwork in input/ (prefers character.png)."""
    if not paths.input_dir.exists():
        return None
    preferred = paths.input_dir / "character.png"
    if preferred.is_file():
        return preferred
    candidates = sorted(
        p for p in paths.input_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )
    return candidates[0] if candidates else None


def load_prompts_metadata(paths: ProjectPaths) -> Dict[str, Any]:
    """Read prompts/prompts.json metadata if available."""
    prompts_json = paths.prompts_dir / "prompts.json"
    if not prompts_json.is_file():
        return {}
    try:
        data = json.loads(prompts_json.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def get_character_name(paths: ProjectPaths, override: Optional[str] = None) -> str:
    if override:
        return override
    meta = load_prompts_metadata(paths)
    if meta.get("character"):
        return str(meta["character"])
    ref = find_reference_image(paths)
    if ref:
        return ref.stem
    return "character"


def get_target_size(paths: ProjectPaths) -> Optional[Tuple[int, int]]:
    ref = find_reference_image(paths)
    if ref is None:
        return None
    _, Image = _require_imaging()
    with Image.open(ref) as im:
        return im.size


def _sample_corner_green(rgb: Any, np: Any) -> Any:
    """Sample 4 corners to adapt to slightly compressed green-screen hues (e.g. #04FA08)."""
    h, w, _ = rgb.shape
    patch = max(4, min(16, h // 20, w // 20))
    patch = min(patch, h, w)
    corners = np.concatenate(
        [
            rgb[:patch, :patch].reshape(-1, 3),
            rgb[:patch, -patch:].reshape(-1, 3),
            rgb[-patch:, :patch].reshape(-1, 3),
            rgb[-patch:, -patch:].reshape(-1, 3),
        ],
        axis=0,
    )
    med = np.median(corners, axis=0)
    # Only trust sampled background if it is clearly green-dominant
    if med[1] > 120.0 and (med[1] - max(med[0], med[2])) > 45.0:
        return med.astype(np.float32)
    return np.array([0.0, 255.0, 0.0], dtype=np.float32)


def remove_green_screen(
    im: Any,
    key_threshold: float = 0.24,
    key_softness: float = 0.16,
    despill_strength: float = 0.85,
    force_chroma: bool = False,
) -> Any:
    """Remove #00FF00 green screen with smooth anti-aliased alpha & edge de-spill.

    If the input image already contains meaningful transparency (>5% pixels with alpha < 250)
    and force_chroma is False, the existing alpha channel is preserved as-is.
    """
    np, Image = _require_imaging()
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32)

    if not force_chroma:
        existing_alpha = arr[:, :, 3]
        transparent_ratio = float(np.mean(existing_alpha < 250.0))
        if transparent_ratio > 0.05:
            # Already transparent RGBA — only clean near-zero alpha noise
            out = arr.copy()
            low_mask = out[:, :, 3] < 10.0
            out[low_mask] = 0.0
            return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGBA")

    rgb = arr[:, :, :3]
    r = rgb[:, :, 0] / 255.0
    g = rgb[:, :, 1] / 255.0
    b = rgb[:, :, 2] / 255.0

    bg = _sample_corner_green(rgb, np) / 255.0
    max_rb = np.maximum(r, b)
    green_excess = np.clip(g - max_rb, 0.0, 1.0)

    # Distance from sampled green key color in normalized RGB space
    dist = np.sqrt((r - bg[0]) ** 2 + (g - bg[1]) ** 2 + (b - bg[2]) ** 2) / np.sqrt(3.0)

    # Combine green dominance and proximity to background green
    bg_score = np.clip(green_excess * 1.25 - dist * 0.42, 0.0, 1.0)

    lo = max(0.01, key_threshold)
    hi = min(0.99, key_threshold + max(0.02, key_softness))

    # alpha = 1.0 for foreground (bg_score <= lo), 0.0 for background (bg_score >= hi)
    alpha = 1.0 - np.clip((bg_score - lo) / (hi - lo), 0.0, 1.0)

    # Strong de-spill: neutralize green fringe on semi-transparent edges and compressed thin lines
    fringe = np.clip((1.0 - alpha) * 1.8, 0.0, 1.0)
    green_tint = np.clip((green_excess - 0.03) * 4.0, 0.0, 1.0)
    spill_mask = np.clip(np.maximum(fringe, green_tint * (1.0 - alpha * 0.45)), 0.0, 1.0)
    despilled_g = np.minimum(g, np.maximum(max_rb, (r + b) * 0.5))
    g_out = g * (1.0 - spill_mask * despill_strength) + despilled_g * (spill_mask * despill_strength)

    # Un-premultiply subtle green contribution on semi-transparent fringe pixels
    edge_band = (alpha > 0.05) & (alpha < 0.92) & (green_excess > 0.02)
    g_out = np.where(edge_band, np.minimum(g_out, (r + b) * 0.52), g_out)

    alpha_u8 = np.clip(alpha * 255.0, 0.0, 255.0)
    clean_zero = alpha_u8 < 18.0

    out = np.empty_like(arr)
    out[:, :, 0] = r * 255.0
    out[:, :, 1] = g_out * 255.0
    out[:, :, 2] = b * 255.0
    out[:, :, 3] = alpha_u8
    out[clean_zero] = 0.0

    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGBA")


def _anchor_face_skin_tone(face_rgba: Any, ref_path: Path) -> Any:
    """Match face_skin layer tone to the original reference artwork's cheek/skin pixels."""
    np, Image = _require_imaging()
    with Image.open(ref_path) as ref_im:
        ref = ref_im.convert("RGBA")
    if ref.size != face_rgba.size:
        ref = ref.resize(face_rgba.size, Image.Resampling.LANCZOS)

    f_arr = np.asarray(face_rgba, dtype=np.float32).copy()
    r_arr = np.asarray(ref, dtype=np.float32)

    alpha_ok = f_arr[:, :, 3] > 220.0
    r_r, r_g, r_b = r_arr[:, :, 0], r_arr[:, :, 1], r_arr[:, :, 2]
    # Reference skin pixels: bright, warm (R >= G - 5, R > B + 5), not pure white background
    ref_skin = (
        alpha_ok
        & (r_r > 180.0)
        & (r_g > 150.0)
        & (r_b > 130.0)
        & (r_r >= r_g - 5.0)
        & (r_r > r_b + 5.0)
        & ~((r_r > 248.0) & (r_g > 248.0) & (r_b > 248.0))
    )
    if int(np.sum(ref_skin)) < 500:
        return face_rgba

    # Per-channel mean/std transfer on all opaque/semi-opaque face pixels
    fg = f_arr[:, :, 3] > 10.0
    for ch in range(3):
        src_vals = f_arr[:, :, ch][ref_skin]
        dst_vals = r_arr[:, :, ch][ref_skin]
        src_mean, src_std = float(np.mean(src_vals)), max(1.0, float(np.std(src_vals)))
        dst_mean, dst_std = float(np.mean(dst_vals)), max(1.0, float(np.std(dst_vals)))
        scale = min(1.35, max(0.65, dst_std / src_std))
        transferred = (f_arr[:, :, ch] - src_mean) * scale + dst_mean
        f_arr[:, :, ch] = np.where(fg, np.clip(transferred, 0.0, 255.0), f_arr[:, :, ch])

    return Image.fromarray(np.clip(f_arr, 0, 255).astype(np.uint8), mode="RGBA")


def process_layer_file(
    paths: ProjectPaths,
    raw_path: Path,
    target_size: Optional[Tuple[int, int]] = None,
    key_threshold: float = 0.24,
    key_softness: float = 0.16,
    force_chroma: bool = False,
) -> Path:
    """Process a single raw layer image -> <project_dir>/clean_layers/<stem>.png."""
    _, Image = _require_imaging()
    paths.clean_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(raw_path) as im:
        orig_size = im.size
        cleaned = remove_green_screen(
            im,
            key_threshold=key_threshold,
            key_softness=key_softness,
            force_chroma=force_chroma,
        )

    if target_size and cleaned.size != target_size:
        print(f"  [ALIGN] {raw_path.name}: {orig_size[0]}x{orig_size[1]} -> {target_size[0]}x{target_size[1]}")
        cleaned = cleaned.resize(target_size, Image.Resampling.LANCZOS)

    # Color-anchor face skin layer to original artwork if reference image exists
    if "face_skin" in raw_path.stem.lower():
        ref = find_reference_image(paths)
        if ref is not None:
            cleaned = _anchor_face_skin_tone(cleaned, ref)
            print(f"  [COLOR] Anchored {raw_path.name} skin tone to input/{ref.name}")

    out_path = paths.clean_dir / f"{raw_path.stem}.png"
    cleaned.save(out_path, format="PNG")
    return out_path


def _layer_sort_key(path: Path) -> Tuple[int, str]:
    m = INDEX_RE.match(path.stem)
    if m:
        return (int(m.group(1)), path.stem.lower())
    return (9999, path.stem.lower())


def list_clean_layers(paths: ProjectPaths) -> List[Path]:
    if not paths.clean_dir.exists():
        return []
    files = [p for p in paths.clean_dir.iterdir() if p.is_file() and p.suffix.lower() == ".png"]
    return sorted(files, key=_layer_sort_key)


def _render_qa_sheet(orig_path: Path, composite: Any, out_path: Path) -> Dict[str, float]:
    """Render 3-panel QA audit sheet (Original | Composite | 5x Diff Heatmap) + metrics."""
    np, Image = _require_imaging()
    with Image.open(orig_path) as orig_im:
        orig = orig_im.convert("RGBA")
    if orig.size != composite.size:
        orig = orig.resize(composite.size, Image.Resampling.LANCZOS)

    o_arr = np.asarray(orig, dtype=np.float32)
    c_arr = np.asarray(composite, dtype=np.float32)

    # If reference artwork has an opaque white background (no alpha cutout), exclude near-white bg from QA mask
    if float(np.mean(o_arr[:, :, 3] > 250.0)) > 0.98:
        o_mask = ~((o_arr[:, :, 0] > 246.0) & (o_arr[:, :, 1] > 246.0) & (o_arr[:, :, 2] > 246.0))
    else:
        o_mask = o_arr[:, :, 3] > 20.0
    c_mask = c_arr[:, :, 3] > 20.0
    inter = int(np.sum(o_mask & c_mask))
    union = int(np.sum(o_mask | c_mask))
    iou = float(inter / union) if union > 0 else 0.0

    diff_rgb = np.mean(np.abs(o_arr[:, :, :3] - c_arr[:, :, :3]), axis=2)
    mae = float(np.mean(diff_rgb[o_mask])) if np.any(o_mask) else 0.0

    # 5x diff heatmap
    e5 = np.clip(diff_rgb * 5.0, 0.0, 255.0)
    hm = np.zeros((o_arr.shape[0], o_arr.shape[1], 3), dtype=np.uint8)
    hm[:, :, 0] = np.where(o_mask, e5, 20).astype(np.uint8)
    hm[:, :, 1] = np.where(o_mask, np.clip((e5 - 120.0) * 1.5, 0.0, 255.0), 24).astype(np.uint8)
    hm[:, :, 2] = np.where(o_mask, 35, 30).astype(np.uint8)
    hm_img = Image.fromarray(hm, mode="RGB")

    bg_color = (26, 31, 39)
    panel_size = (640, max(1, int(640 * orig.height / max(1, orig.width))))
    o_flat = Image.new("RGB", orig.size, bg_color)
    o_flat.paste(orig, mask=orig.split()[3])
    c_flat = Image.new("RGB", composite.size, bg_color)
    c_flat.paste(composite, mask=composite.split()[3])

    sheet = Image.new("RGB", (panel_size[0] * 3, panel_size[1]), bg_color)
    sheet.paste(o_flat.resize(panel_size, Image.Resampling.LANCZOS), (0, 0))
    sheet.paste(c_flat.resize(panel_size, Image.Resampling.LANCZOS), (panel_size[0], 0))
    sheet.paste(hm_img.resize(panel_size, Image.Resampling.LANCZOS), (panel_size[0] * 2, 0))
    sheet.save(out_path, format="PNG")

    return {"silhouette_iou": round(iou, 4), "mae": round(mae, 2)}


def build_psd(paths: ProjectPaths, character_name: Optional[str] = None) -> Optional[Path]:
    """Assemble all clean_layers/*.png into a grouped Live2D PSD + preview + QA audit + manifest.

    If `psd-tools` is not installed, logs a clear warning and skips `.psd` export while still
    generating `preview_composite.png`, `qa_audit.png`, and `manifest.json`.
    """
    _, Image = _require_imaging()
    paths.ensure_dirs()
    layers = list_clean_layers(paths)
    if not layers:
        print("[PACK] No PNG files in clean_layers/ yet.")
        return None

    target_size = get_target_size(paths)
    if target_size is None:
        with Image.open(layers[0]) as first_im:
            target_size = first_im.size
    w, h = target_size

    # Group layers while preserving bottom-to-top order
    grouped: "OrderedDict[str, List[Tuple[str, Any]]]" = OrderedDict()
    composite = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    for path in layers:
        group_name = lookup_layer_group(path.stem)
        with Image.open(path) as im:
            rgba = im.convert("RGBA")
            if rgba.size != (w, h):
                rgba = rgba.resize((w, h), Image.Resampling.LANCZOS)
            grouped.setdefault(group_name, []).append((path.stem, rgba))
            composite = Image.alpha_composite(composite, rgba)

    manifest_groups: List[Dict[str, object]] = [
        {"group": group_name, "layers": [layer_name for layer_name, _ in items]}
        for group_name, items in grouped.items()
    ]

    char_name = get_character_name(paths, character_name)
    psd_path: Optional[Path] = None
    psd_mod = _try_import_psd_tools()
    if psd_mod is not None:
        PSDImage, Group, PixelLayer = psd_mod
        psd = PSDImage.new("RGBA", (w, h))
        # In psd-tools, creating groups/layers with parent appends them in bottom -> top order
        for group_name, items in grouped.items():
            grp = Group.new(psd, name=group_name, open_folder=True)
            for layer_name, rgba in items:
                PixelLayer.frompil(rgba, grp, name=layer_name)
        psd_path = paths.output_dir / f"{char_name}_live2d.psd"
        psd.save(str(psd_path))
    else:
        print(
            "[WARN] psd-tools is not installed; skipping .psd export "
            "(install via: python3 -m pip install psd-tools). "
            "Continuing with preview_composite.png, qa_audit.png, and manifest.json.",
            file=sys.stderr,
        )

    preview_path = paths.output_dir / "preview_composite.png"
    composite.save(preview_path, format="PNG")

    qa_metrics: Dict[str, float] = {}
    ref = find_reference_image(paths)
    if ref is not None:
        qa_path = paths.output_dir / "qa_audit.png"
        qa_metrics = _render_qa_sheet(ref, composite, qa_path)

    manifest: Dict[str, Any] = {
        "character": char_name,
        "canvas": [w, h],
        "layer_count": len(layers),
        "psd_file": psd_path.name if psd_path else None,
        "psd_skipped": psd_path is None,
        "preview_file": preview_path.name,
        "qa_file": "qa_audit.png" if qa_metrics else None,
        "groups": manifest_groups,
        "qa": qa_metrics,
    }
    (paths.output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    qa_str = f" | IoU={qa_metrics['silhouette_iou']} MAE={qa_metrics['mae']}" if qa_metrics else ""
    target_label = psd_path.name if psd_path else preview_path.name
    print(f"[PACK] Built {target_label} ({w}x{h}, {len(layers)} layers, {len(grouped)} groups){qa_str}")
    return psd_path or preview_path


def process_all_and_pack(
    paths: ProjectPaths,
    character_name: Optional[str] = None,
    key_threshold: float = 0.24,
    key_softness: float = 0.16,
    force_chroma: bool = False,
) -> Optional[Path]:
    _require_imaging()
    paths.ensure_dirs()
    target_size = get_target_size(paths)
    raw_files = sorted(
        (p for p in paths.raw_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS),
        key=_layer_sort_key,
    )
    if not raw_files:
        print("[PROCESS] No images found in raw_layers/.")
        return build_psd(paths, character_name=character_name)

    print(f"[PROCESS] Processing {len(raw_files)} file(s) from raw_layers/...")
    for p in raw_files:
        out = process_layer_file(
            paths,
            p,
            target_size=target_size,
            key_threshold=key_threshold,
            key_softness=key_softness,
            force_chroma=force_chroma,
        )
        print(f"  [OK] {p.name} -> clean_layers/{out.name}")
    return build_psd(paths, character_name=character_name)


def _wait_file_stable(path: Path, retries: int = 12, interval: float = 0.15) -> bool:
    """Wait until a newly downloaded file stops growing."""
    last_size = -1
    for _ in range(retries):
        if not path.exists():
            return False
        size = path.stat().st_size
        if size > 0 and size == last_size:
            return True
        last_size = size
        time.sleep(interval)
    return path.exists() and path.stat().st_size > 0


def run_watch(
    paths: ProjectPaths,
    character_name: Optional[str] = None,
    key_threshold: float = 0.24,
    key_softness: float = 0.16,
    force_chroma: bool = False,
) -> None:
    _require_imaging()
    Observer, FileSystemEventHandler = _require_watchdog()
    paths.ensure_dirs()

    class RawLayerHandler(FileSystemEventHandler):  # type: ignore[misc,valid-type]
        def __init__(self) -> None:
            super().__init__()
            self._last_handled: Dict[str, float] = {}

        def _handle_path(self, raw_path: Path) -> None:
            if raw_path.name.startswith(".") or raw_path.suffix.lower() not in IMAGE_EXTS:
                return
            now = time.time()
            key = str(raw_path.resolve())
            if now - self._last_handled.get(key, 0.0) < 0.8:
                return
            self._last_handled[key] = now

            if not _wait_file_stable(raw_path):
                return
            try:
                target_size = get_target_size(paths)
                out = process_layer_file(
                    paths,
                    raw_path,
                    target_size=target_size,
                    key_threshold=key_threshold,
                    key_softness=key_softness,
                    force_chroma=force_chroma,
                )
                print(f"[WATCH] Processed {raw_path.name} -> clean_layers/{out.name}")
                build_psd(paths, character_name=character_name)
            except Exception as exc:
                print(f"[ERROR] Failed processing {raw_path.name}: {exc}", file=sys.stderr)

        def on_created(self, event: Any) -> None:
            if not event.is_directory:
                self._handle_path(Path(str(event.src_path)))

        def on_modified(self, event: Any) -> None:
            if not event.is_directory:
                self._handle_path(Path(str(event.src_path)))

        def on_moved(self, event: Any) -> None:
            if not event.is_directory and hasattr(event, "dest_path"):
                self._handle_path(Path(str(event.dest_path)))

    print(f"[WATCH] Watching {paths.raw_dir} (Ctrl+C to stop)")
    ref = find_reference_image(paths)
    if ref:
        sz = get_target_size(paths)
        if sz:
            print(f"[WATCH] Reference artwork: input/{ref.name} ({sz[0]}x{sz[1]})")
    else:
        print("[WATCH] Tip: Put your original artwork at input/character.png for auto-alignment & QA diff.")

    existing = [p for p in paths.raw_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    if existing:
        process_all_and_pack(paths, character_name, key_threshold, key_softness, force_chroma)

    handler = RawLayerHandler()
    observer = Observer()
    observer.schedule(handler, str(paths.raw_dir), recursive=False)
    observer.start()
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[WATCH] Stopping...")
    finally:
        observer.stop()
        observer.join()


def print_status(paths: ProjectPaths) -> None:
    """Print project workspace & layer status using pure Python standard library."""
    meta = load_prompts_metadata(paths)
    preset = meta.get("preset")
    expected_layers = len(meta.get("layers", [])) if isinstance(meta.get("layers"), list) else 0
    char_name = get_character_name(paths)

    ref = find_reference_image(paths)
    prior_files = (
        sorted(p.name for p in paths.priors_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
        if paths.priors_dir.exists()
        else []
    )
    raw_files = (
        sorted(p.name for p in paths.raw_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
        if paths.raw_dir.exists()
        else []
    )
    clean_files = [p.name for p in list_clean_layers(paths)]
    psds = (
        sorted(p.name for p in paths.output_dir.iterdir() if p.is_file() and p.suffix.lower() == ".psd")
        if paths.output_dir.exists()
        else []
    )

    qa_summary = "(not built yet)"
    manifest_path = paths.output_dir / "manifest.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            qa = manifest.get("qa") or {}
            if "silhouette_iou" in qa and "mae" in qa:
                qa_summary = f"IoU={qa['silhouette_iou']} MAE={qa['mae']}"
            else:
                qa_summary = "manifest.json built (no reference QA)"
        except Exception:
            qa_summary = "(manifest unreadable)"

    preset_str = f"{preset} ({expected_layers} layers)" if preset else "(not initialized)"
    raw_suffix = f" / {expected_layers}" if expected_layers else ""
    clean_suffix = f" / {expected_layers}" if expected_layers else ""

    print(f"Project   : {paths.root}")
    print(f"Character : {char_name}")
    print(f"Preset    : {preset_str}")
    print(f"Reference : {ref.name if ref else '(none — place character.png in input/)'}")
    print(f"Priors    : {len(prior_files)} file(s)")
    print(f"Raw layers: {len(raw_files)}{raw_suffix} file(s)")
    print(f"Clean PNGs: {len(clean_files)}{clean_suffix} file(s)")
    print(f"Output PSD: {', '.join(psds) if psds else '(not built yet)'}")
    print(f"QA Audit  : {qa_summary}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Live2D Split Pipeline (Chroma-Key + Alignment + Skin Anchor + Grouped PSD + QA Audit)"
    )
    parser.add_argument(
        "--project-dir",
        default=None,
        help="Path to the isolated Live2D project directory",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    for cmd_name, help_text in (
        ("watch", "Watch raw_layers/ and auto-process + pack on file changes"),
        ("process", "Process all raw_layers/ (chroma-key, align, anchor) and pack output"),
    ):
        p = sub.add_parser(cmd_name, help=help_text)
        p.add_argument("--project-dir", default=argparse.SUPPRESS, help="Path to the isolated Live2D project directory")
        p.add_argument("--name", default=None, help="Override character name for output PSD")
        p.add_argument("--key-threshold", type=float, default=0.24, help="Green-screen key threshold (default: 0.24)")
        p.add_argument("--key-softness", type=float, default=0.16, help="Alpha edge feather softness (default: 0.16)")
        p.add_argument("--force-chroma", action="store_true", help="Force green-screen removal even if image has alpha")

    p_pack = sub.add_parser("pack", help="Rebuild PSD, preview composite, and QA audit from clean_layers/")
    p_pack.add_argument("--project-dir", default=argparse.SUPPRESS, help="Path to the isolated Live2D project directory")
    p_pack.add_argument("--name", default=None, help="Override character name for output PSD")

    p_status = sub.add_parser("status", help="Show project workspace & layer status (stdlib-only)")
    p_status.add_argument("--project-dir", default=argparse.SUPPRESS, help="Path to the isolated Live2D project directory")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.project_dir:
        parser.error("the following arguments are required: --project-dir")

    paths = ProjectPaths.from_root(Path(args.project_dir))

    try:
        if args.cmd == "watch":
            run_watch(paths, args.name, args.key_threshold, args.key_softness, args.force_chroma)
        elif args.cmd == "process":
            process_all_and_pack(paths, args.name, args.key_threshold, args.key_softness, args.force_chroma)
        elif args.cmd == "pack":
            build_psd(paths, args.name)
        elif args.cmd == "status":
            print_status(paths)
    except MissingDependencyError as exc:
        print(f"[DEP ERROR] {exc}", file=sys.stderr)
        return EXIT_MISSING_DEP
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
