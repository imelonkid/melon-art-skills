"""Prompt templates and Live2D layer schema for ai-live2d-studio.

Defines Stage 0 perception priors (clay, part_seg, depth, normals) and Stage 1
single-hop chroma-key (#00FF00) layer isolation presets (standard 15-layer and
pro 31-layer) with PSD folder group lookup. Pure Python standard library.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class PriorSpec:
    id: str
    order: int
    title_zh: str
    filename: str
    required: bool
    prompt: str


@dataclass(frozen=True)
class LayerSpec:
    index: int
    id: str
    group: str
    group_zh: str
    title_zh: str
    sem_color_name: str
    sem_color_hex: str
    instruction: str

    @property
    def filename(self) -> str:
        return f"{self.index:02d}_{self.id}.png"


# Stage 0: Perception Priors (establish 3D occlusion & semantic part map before layer split)
STAGE0_PRIORS: List[PriorSpec] = [
    PriorSpec(
        id="clay",
        order=1,
        title_zh="白模 / 环境光遮蔽雕塑 (Clay)",
        filename="clay.png",
        required=True,
        prompt=(
            "Render a clean, pixel-aligned 3D matte white clay / ambient-occlusion sculpture ('白模') "
            "of this 2D character on a pure solid black (#000000) background. "
            "Preserve the EXACT silhouette, pixel coordinates, scale, hair strands, fingers, clothing folds, "
            "and accessories (do NOT shift or crop). "
            "Strip away ALL color, albedo texture, makeup, and flat ink lines; show ONLY smooth matte "
            "light-gray/white sculptural 3D geometry with soft studio key lighting from top-left and crisp "
            "ambient occlusion shadows inside every overlap crease (hair over forehead, chin over neck/collar, "
            "outer sleeves/robes over torso/arms, raised hands over waist/torso, garments over back hair). "
            "Output ONLY this single 3D white clay sculpture image."
        ),
    ),
    PriorSpec(
        id="part_seg",
        order=2,
        title_zh="11色语义部件分割图 (Part Seg)",
        filename="part_seg.png",
        required=True,
        prompt=(
            "Produce a crisp, pixel-aligned universal Live2D semantic part segmentation map of this 2D character "
            "on a pure solid black (#000000) background. "
            "Preserve the EXACT silhouette, pixel coordinates, and fine hair/finger edges (do NOT shift or crop). "
            "Fill every visible part with a FLAT, UNIFORM, HIGH-CONTRAST solid RGB color "
            "(NO shading, NO gradients, NO outlines) using this EXACT legend (omit any category not present on this character):\n"
            "- Pure Dark Blue (#0033CC): ALL back hair hanging BEHIND the head, neck, shoulders, sleeves, or torso (including hair visible behind/below armpits or sleeves!);\n"
            "- Bright Cyan (#00EEFF): front hair crown, top bun/hair mass, forehead bangs, and side cheek/front locks strictly IN FRONT of the face, neck, and shoulders (NEVER color hair behind shoulders/sleeves cyan!);\n"
            "- Pure Yellow (#FFEE00): headwear & hair ornaments (hairpins, hats, ribbons, crowns, hairclips, horns);\n"
            "- Pure Red (#FF2222): jewelry & hanging accessories (earrings, tassels, necklaces, chokers, glasses, brooches);\n"
            "- Warm Peach (#FFCC99): head/face skin, ears, eyes, eyebrows, nose, mouth;\n"
            "- Hot Pink (#FF44AA): bare neck skin and any exposed bare collarbone/chest/shoulder skin;\n"
            "- Bright Green (#00DD44): outer sleeves, wide sleeves, off-shoulder wraps, jackets, coats, outer robes draped over the shoulders and arms;\n"
            "- Vivid Orange (#FF7700): bare arms, fitted inner sleeves/gloves, wrists, palms, hands, and fingers (especially any hand resting in front of the waist or chest!);\n"
            "- Bright Magenta (#DD00EE): main upper-torso garment / inner robe / shirt / blouse / bodice / collar;\n"
            "- Pure Light Gray (#DDDDDD): waist belt, waist sash, obi, corset, or waist tie;\n"
            "- Deep Purple (#7722FF): lower garment below the waist (skirt, lower robe, pants, shorts, legs).\n"
            "Output ONLY this single flat color-coded segmentation map image."
        ),
    ),
    PriorSpec(
        id="depth",
        order=3,
        title_zh="相机空间深度图 (Depth)",
        filename="depth.png",
        required=False,
        prompt=(
            "Compute a dense, pixel-aligned camera-space depth map of this 2D anime/illustrated character "
            "on a pure solid black (#000000) background. "
            "Preserve the EXACT silhouette, pixel coordinates, scale, and pose (do NOT shift, crop, or alter any edge). "
            "Encode relative camera depth as a smooth, high-precision monochrome grayscale map: closest foreground "
            "surfaces (front bangs, raised hands/forearms, front lapels/accessories, front cloth folds) are brightest "
            "white (#FFFFFF); farthest surfaces behind the torso (back hair behind shoulders/sleeves/body) are darkest "
            "gray (#202020). Pay STRICT attention to true 3D occlusion order: any hair hanging behind the neck, shoulders, "
            "sleeves, or torso MUST be darker/deeper than the shoulders, sleeves, and arms in front of it. "
            "Output ONLY this clean single grayscale depth map image."
        ),
    ),
    PriorSpec(
        id="normals",
        order=4,
        title_zh="3D 表面法线图 (Normals)",
        filename="normals.png",
        required=False,
        prompt=(
            "Predict a dense, pixel-aligned camera-space 3D surface normal map of this 2D character illustration "
            "on a pure solid black (#000000) background. "
            "Preserve the EXACT silhouette, pixel coordinates, scale, and pose (do NOT shift or crop). "
            "Use standard OpenGL camera-space RGB normal encoding: Red = X (-1 left -> 0, +1 right -> 255), "
            "Green = Y (-1 down -> 0, +1 up -> 255), Blue = Z (0 grazing -> 128, +1 facing camera -> 255; "
            "flat camera-facing = RGB(128,128,255)). "
            "Render rich, sculptural 3D surface curvature across the face, nose ridge, collar/chest, arms, hands, "
            "layered garment folds, and voluminous hair locks. "
            "Output ONLY this clean single RGB surface normal map image."
        ),
    ),
]


WEB_CHROMA_HEADER = (
    "You are a master Live2D character rigger performing SINGLE-HOP high-fidelity layer isolation "
    "directly from the ORIGINAL 2D character illustration (using the previously generated 3D White Clay "
    "and Semantic Part Map in this conversation strictly as spatial and occlusion guides).\n"
    "CRITICAL FIDELITY & CHROMA-KEY RULES:\n"
    "1. Preserve 100% of the ORIGINAL artwork's EXACT pixel coordinates, canvas framing, scale, silhouette, "
    "art style, lineart weight, shading, and color palette (do NOT zoom, crop, shift, brighten, or invent details).\n"
    "2. Render the isolated part on a PURE, FLAT, UNIFORM CHROMA-KEY GREEN (#00FF00) background with ZERO "
    "shadows, ZERO gradients, ZERO vignette, and ZERO green light spill onto the character edges.\n"
    "3. Cleanly inpaint ONLY hidden areas occluded behind front parts (e.g., back hair behind torso, neck behind chin, "
    "face skin behind bangs/eyes) so Live2D joint rotation and physics sway never open gaps.\n"
    "4. Output ONLY this single isolated layer image.\n"
)


# Preset 1: Standard 15-Layer (6 groups, fast turnaround)
STANDARD_LAYERS: List[LayerSpec] = [
    LayerSpec(
        1, "back_hair_core", "01_Back_Hair", "后发组", "后发主体底座",
        "Dark Blue", "#0033CC",
        "Extract ONLY the broad continuous central sheet of back hair (Dark Blue #0033CC region) behind the head, "
        "neck, shoulders, and torso. Cleanly inpaint the hidden central hair behind the head/neck/torso so head tilting "
        "never opens holes. STRICTLY EXCLUDE face, body, clothing, and front hair.",
    ),
    LayerSpec(
        2, "back_hair_sides", "01_Back_Hair", "后发组", "后发左右飘动发束",
        "Dark Blue", "#0033CC",
        "Extract ONLY the viewer-left and viewer-right outer flowing back-hair clumps / twintails / stray tips "
        "(outer part of Dark Blue #0033CC region) that sway independently from the core back hair. "
        "STRICTLY EXCLUDE torso, sleeves, and front cheek hair.",
    ),
    LayerSpec(
        3, "neck_chest_skin", "02_Body_Torso", "躯干基础组", "脖子与锁骨皮肤",
        "Hot Pink", "#FF44AA",
        "Extract ONLY the continuous bare neck cylinder and exposed collarbone/chest/shoulder skin (Hot Pink #FF44AA). "
        "Extend smoothly 40px upward BEHIND the jawline using shaded neck-shadow tone (NEVER draw a chin outline on top), "
        "and cleanly remove/inpaint behind any necklace, collar overlap, or draping hair.",
    ),
    LayerSpec(
        4, "lower_garment", "02_Body_Torso", "躯干基础组", "下装（裙子/裤子/腿部）",
        "Deep Purple", "#7722FF",
        "Extract ONLY the lower garment and legs below the waist (Deep Purple #7722FF), cleanly extending slightly upward "
        "behind the waist belt/sash. STRICTLY EXCLUDE back hair, hands, and upper topwear.",
    ),
    LayerSpec(
        5, "topwear_base", "02_Body_Torso", "躯干基础组", "上衣主体",
        "Bright Magenta", "#DD00EE",
        "Extract ONLY the main upper-torso garment / shirt / blouse / bodice / collar (Bright Magenta #DD00EE). "
        "Cleanly inpaint cloth underneath any front hair strands, ribbons, or hands resting in front. "
        "STRICTLY EXCLUDE bare neck skin, outer sleeves, arms, and back hair.",
    ),
    LayerSpec(
        6, "waist_belt", "02_Body_Torso", "躯干基础组", "腰带 / 腰饰 / 胸前领结",
        "Light Gray", "#DDDDDD",
        "Extract ONLY the waist belt, sash, obi, corset, or prominent front chest/waist ribbons (Light Gray #DDDDDD). "
        "Cleanly remove and inpaint behind any hand/fingers resting in front of it.",
    ),
    LayerSpec(
        7, "arm_sleeve_left", "03_Arms_Sleeves", "手臂与外袖组", "画面左侧手臂与袖子",
        "Green/Orange", "#00DD44",
        "Extract ONLY the viewer-left outer sleeve, arm, wrist, and hand (viewer-left half of Bright Green #00DD44 and "
        "Vivid Orange #FF7700). Round/inpaint the shoulder joint cap cleanly for Live2D arm rotation. "
        "Preserve exact boundaries between skin, cuffs, and gloves. ZERO back hair or torso pixels.",
    ),
    LayerSpec(
        8, "arm_sleeve_right", "03_Arms_Sleeves", "手臂与外袖组", "画面右侧手臂与袖子",
        "Green/Orange", "#FF7700",
        "Extract ONLY the viewer-right outer sleeve, arm, wrist, and hand (viewer-right half of Bright Green #00DD44 and "
        "Vivid Orange #FF7700). Round/inpaint the shoulder joint cap cleanly for Live2D arm rotation. "
        "Preserve exact boundaries between skin, cuffs, and gloves. ZERO back hair or torso pixels.",
    ),
    LayerSpec(
        9, "face_skin_complete", "04_Head_Face", "头部与五官组", "完整无五官脸部底图",
        "Warm Peach", "#FFCC99",
        "Extract ONLY the complete bald head dome and face skin (Warm Peach #FFCC99) stopping cleanly along the "
        "jawline/chin with ZERO neck or collar below. KEEP all original skin hue, cheek blush, and subtle shading, "
        "while cleanly removing and inpainting over ALL front hair, eyes, eyebrows, nose, mouth, and ears.",
    ),
    LayerSpec(
        10, "ears", "04_Head_Face", "头部与五官组", "左右耳朵",
        "Warm Peach", "#FFCC99",
        "Extract ONLY the visible left and right ears at their exact original pixel coordinates (ZERO face cheek skin, "
        "hair, or earrings).",
    ),
    LayerSpec(
        11, "mouth_nose", "04_Head_Face", "头部与五官组", "鼻子与闭合嘴巴",
        "Warm Peach", "#FFCC99",
        "Extract ONLY the exact original nose line/shadow/highlight and closed mouth line/lip shading at their exact "
        "original pixel coordinates (ZERO surrounding face skin).",
    ),
    LayerSpec(
        12, "eyes_sclera_iris", "05_Eyes", "眼部组", "眼白 + 虹膜瞳孔 + 高光",
        "Warm Peach", "#FFCC99",
        "Extract ONLY both eyes' sclera (eye whites with upper-lid shadow), iris base gradient, dark pupil, and "
        "catchlight highlights. Preserve 100% exact original iris palette and contrast. "
        "STRICTLY EXCLUDE eyelashes, eyebrows, face skin, and bangs.",
    ),
    LayerSpec(
        13, "eyes_lashes_brows", "05_Eyes", "眼部组", "上下睫毛 + 双眼皮 + 眉毛",
        "Warm Peach", "#FFCC99",
        "Extract ONLY both eyes' upper eyelashes, lower eyelashes, double-eyelid creases, and both eyebrows "
        "(exact original brushwork and thickness). STRICTLY EXCLUDE sclera, iris, face skin, and bangs.",
    ),
    LayerSpec(
        14, "front_hair_bangs", "06_Front_Hair_Acc", "前发与头饰组", "前发 / 颅顶 / 两侧鬓角",
        "Bright Cyan", "#00EEFF",
        "Extract ONLY the front hair strictly corresponding to Bright Cyan (#00EEFF): top crown hair, forehead bangs, "
        "and front cheek side locks. STRICTLY EXCLUDE ALL Dark Blue back hair behind shoulders and EXCLUDE headwear "
        "(inpaint smooth crown hair underneath any headwear/hairpins).",
    ),
    LayerSpec(
        15, "headwear_accessories", "06_Front_Hair_Acc", "前发与头饰组", "头饰与首饰配饰",
        "Yellow/Red", "#FFEE00",
        "Extract ONLY all headwear / hair ornaments (Pure Yellow #FFEE00: hairpins, hats, ribbons, clips) and "
        "jewelry / hanging accessories (Pure Red #FF2222: earrings, necklaces, glasses, brooches) at their exact "
        "original pixel coordinates. ZERO hair, ear, skin, or clothing pixels.",
    ),
]


# Preset 2: Pro 31-Layer (8 groups, fine-grained Live2D Cubism rigging)
PRO_LAYERS: List[LayerSpec] = [
    LayerSpec(
        1, "back_hair_core", "01_Back_Hair", "后发组", "后发中心主体",
        "Dark Blue", "#0033CC",
        "Extract ONLY back_hair_core: the broad continuous central sheet of back hair (Dark Blue #0033CC) behind head, "
        "neck, and torso, cleanly inpainting the hidden central area behind the head/neck/torso.",
    ),
    LayerSpec(
        2, "back_hair_left_clump", "01_Back_Hair", "后发组", "后发左侧外飘发束",
        "Dark Blue", "#0033CC",
        "Extract ONLY back_hair_left_clump: viewer-left outer flowing back hair clump (Dark Blue #0033CC) for independent sway.",
    ),
    LayerSpec(
        3, "back_hair_right_clump", "01_Back_Hair", "后发组", "后发右侧外飘发束",
        "Dark Blue", "#0033CC",
        "Extract ONLY back_hair_right_clump: viewer-right outer flowing back hair clump (Dark Blue #0033CC) for independent sway.",
    ),
    LayerSpec(
        4, "back_hair_accent_strands", "01_Back_Hair", "后发组", "后发飘散发梢碎发",
        "Dark Blue", "#0033CC",
        "Extract ONLY back_hair_accent_strands: outermost delicate floating back hair tips and stray wisps.",
    ),
    LayerSpec(
        5, "neck_chest_skin", "02_Torso_Foundation", "躯干基础组", "脖子与胸口皮肤",
        "Hot Pink", "#FF44AA",
        "Extract ONLY neck_chest_skin: continuous bare neck cylinder and exposed collarbone/chest/shoulder skin "
        "(Hot Pink #FF44AA), extending smoothly 40px upward BEHIND the jawline using shaded neck-shadow tone, "
        "cleanly inpainting behind necklaces, collars, or draping hair.",
    ),
    LayerSpec(
        6, "lower_garment_base", "02_Torso_Foundation", "躯干基础组", "下装主体",
        "Deep Purple", "#7722FF",
        "Extract ONLY lower_garment_base: lower garment below the waist (Deep Purple #7722FF), cleanly extending "
        "slightly upward behind the waist belt/sash.",
    ),
    LayerSpec(
        7, "waist_belt", "02_Torso_Foundation", "躯干基础组", "腰带 / 腰封",
        "Light Gray", "#DDDDDD",
        "Extract ONLY waist_belt: waist belt, sash, obi, or corset (Light Gray #DDDDDD), cleanly removing and inpainting "
        "behind any hand/fingers or ribbons resting in front of it.",
    ),
    LayerSpec(
        8, "topwear_base", "03_Topwear_Sleeves", "上衣与外袖组", "上衣底层主体",
        "Bright Magenta", "#DD00EE",
        "Extract ONLY topwear_base: main upper-torso garment foundation / inner collar / shirt / bodice base "
        "(Bright Magenta #DD00EE), cleanly inpainting behind front lapels, crossover wraps, or hands.",
    ),
    LayerSpec(
        9, "topwear_front_detail", "03_Topwear_Sleeves", "上衣与外袖组", "上衣前片折皱与翻领",
        "Bright Magenta", "#DD00EE",
        "Extract ONLY topwear_front_detail: frontmost overlapping upper-garment sculptural folds, lapels, crossover wrap, "
        "clasps, or central embroidery sitting on top of topwear_base (Bright Magenta #DD00EE).",
    ),
    LayerSpec(
        10, "sleeve_outer_left", "03_Topwear_Sleeves", "上衣与外袖组", "画面左侧外袖/外套",
        "Bright Green", "#00DD44",
        "Extract ONLY sleeve_outer_viewer_left: viewer-left outer sleeve, wide sleeve, off-shoulder wrap, or outer coat "
        "panel (viewer-left half of Bright Green #00DD44) — ZERO back hair curls!",
    ),
    LayerSpec(
        11, "sleeve_outer_right", "03_Topwear_Sleeves", "上衣与外袖组", "画面右侧外袖/外套",
        "Bright Green", "#00DD44",
        "Extract ONLY sleeve_outer_viewer_right: viewer-right outer sleeve, wide sleeve, off-shoulder wrap, or outer coat "
        "panel (viewer-right half of Bright Green #00DD44) — ZERO back hair curls!",
    ),
    LayerSpec(
        12, "arm_hand_left", "04_Arms_Hands", "手臂与手部组", "画面左侧内臂与手",
        "Vivid Orange", "#FF7700",
        "Extract ONLY viewer-left arm, inner sleeve/glove, wrist, palm, and fingers (viewer-left Vivid Orange #FF7700). "
        "Preserve exact skin/cuff/glove boundaries and round/inpaint the joint cap cleanly.",
    ),
    LayerSpec(
        13, "arm_hand_right", "04_Arms_Hands", "手臂与手部组", "画面右侧内臂与手",
        "Vivid Orange", "#FF7700",
        "Extract ONLY viewer-right arm, inner sleeve/glove, wrist, palm, and fingers (viewer-right Vivid Orange #FF7700). "
        "Preserve exact skin/cuff/glove boundaries and round/inpaint the joint cap cleanly.",
    ),
    LayerSpec(
        14, "face_skin_complete", "05_Head_Face", "头部与脸部组", "完整无五官脸部底图",
        "Warm Peach", "#FFCC99",
        "Extract ONLY face_skin_complete: complete bald head dome and face skin stopping cleanly at the chin/jawline "
        "with ZERO neck below, keeping subtle cheek blush and shading, with front hair, eyes, eyebrows, nose, mouth, "
        "and ears cleanly removed and inpainted.",
    ),
    LayerSpec(
        15, "ears", "05_Head_Face", "头部与脸部组", "左右耳朵",
        "Warm Peach", "#FFCC99",
        "Extract ONLY ears: visible left and right ears ONLY (no hair, no earrings, no face skin).",
    ),
    LayerSpec(
        16, "nose", "05_Head_Face", "头部与脸部组", "鼻子",
        "Warm Peach", "#FFCC99",
        "Extract ONLY nose: exact original nose line, shadow, and highlight ONLY.",
    ),
    LayerSpec(
        17, "mouth_closed", "05_Head_Face", "头部与脸部组", "闭合嘴巴",
        "Warm Peach", "#FFCC99",
        "Extract ONLY mouth_closed: exact original closed mouth line and subtle lip shading ONLY.",
    ),
    LayerSpec(
        18, "sclera", "06_Eyes", "精细眼部组", "眼白 (Sclera)",
        "Warm Peach", "#FFCC99",
        "Extract ONLY sclera: eye whites with upper-lid cast shadow for both eyes (ZERO iris, lashes, or face skin).",
    ),
    LayerSpec(
        19, "iris_base", "06_Eyes", "精细眼部组", "虹膜底色 (Iris Base)",
        "Warm Peach", "#FFCC99",
        "Extract ONLY iris_base: iris base color and gradient for both eyes (NO dark pupil center, NO white catchlights).",
    ),
    LayerSpec(
        20, "pupil_ring", "06_Eyes", "精细眼部组", "瞳孔与外环 (Pupil Ring)",
        "Warm Peach", "#FFCC99",
        "Extract ONLY pupil_ring: dark central pupil and dark outer iris limbal ring for both eyes.",
    ),
    LayerSpec(
        21, "eye_highlights", "06_Eyes", "精细眼部组", "眼部高光 (Highlights)",
        "Warm Peach", "#FFCC99",
        "Extract ONLY eye_highlights: specular catchlight dots and gleams inside both eyes.",
    ),
    LayerSpec(
        22, "lower_eyelashes", "06_Eyes", "精细眼部组", "下睫毛",
        "Warm Peach", "#FFCC99",
        "Extract ONLY lower_eyelashes: lower lash line and subtle under-eye lashes for both eyes.",
    ),
    LayerSpec(
        23, "upper_eyelashes_crease", "06_Eyes", "精细眼部组", "上睫毛与双眼皮褶",
        "Warm Peach", "#FFCC99",
        "Extract ONLY upper_eyelashes_crease: upper eyelashes, lash-line shadow, and double-eyelid creases for both eyes.",
    ),
    LayerSpec(
        24, "eyebrows", "06_Eyes", "精细眼部组", "左右眉毛",
        "Warm Peach", "#FFCC99",
        "Extract ONLY eyebrows: both eyebrows ONLY with exact original color and brushwork.",
    ),
    LayerSpec(
        25, "hair_crown", "07_Front_Hair", "精细前发组", "颅顶发 / 发包",
        "Bright Cyan", "#00EEFF",
        "Extract ONLY hair_crown: top crown hair dome / hair bun and parted scalp hair (Bright Cyan #00EEFF), "
        "with headwear cleanly removed and crown hair inpainted underneath.",
    ),
    LayerSpec(
        26, "side_hair_left", "07_Front_Hair", "精细前发组", "左侧脸颊鬓角",
        "Bright Cyan", "#00EEFF",
        "Extract ONLY side_hair_viewer_left: viewer-left cheek lock and front side hair strictly inside Bright Cyan (#00EEFF).",
    ),
    LayerSpec(
        27, "side_hair_right", "07_Front_Hair", "精细前发组", "右侧脸颊鬓角",
        "Bright Cyan", "#00EEFF",
        "Extract ONLY side_hair_viewer_right: viewer-right cheek lock and front side hair strictly inside Bright Cyan (#00EEFF).",
    ),
    LayerSpec(
        28, "bangs_sides", "07_Front_Hair", "精细前发组", "两侧刘海",
        "Bright Cyan", "#00EEFF",
        "Extract ONLY bangs_sides: viewer-left and viewer-right outer forehead bangs locks.",
    ),
    LayerSpec(
        29, "bangs_center", "07_Front_Hair", "精细前发组", "眉心主刘海",
        "Bright Cyan", "#00EEFF",
        "Extract ONLY bangs_center: central forehead bangs wisps over the glabella and brows.",
    ),
    LayerSpec(
        30, "headwear", "08_Headwear_Acc", "头饰与配饰组", "头饰 / 发饰",
        "Pure Yellow", "#FFEE00",
        "Extract ONLY headwear / hair ornaments (Pure Yellow #FFEE00: hairpins, hats, ribbons, crowns, hairclips) "
        "at exact original pixel coordinates (ZERO hair pixels!).",
    ),
    LayerSpec(
        31, "accessories", "08_Headwear_Acc", "头饰与配饰组", "耳饰 / 项链 / 挂饰",
        "Pure Red", "#FF2222",
        "Extract ONLY jewelry and hanging accessories (Pure Red #FF2222: earrings, tassels, necklaces, glasses, brooches) "
        "at exact original pixel coordinates (ZERO hair, ear, skin, or clothing pixels!).",
    ),
]


PRESETS: Dict[str, List[LayerSpec]] = {
    "standard": STANDARD_LAYERS,
    "pro": PRO_LAYERS,
}


def build_layer_prompt(spec: LayerSpec, character_notes: str = "") -> str:
    """Build the full prompt for a single isolated green-screen layer generation."""
    parts = [WEB_CHROMA_HEADER]
    if character_notes.strip():
        parts.append(f"CHARACTER CONTEXT: {character_notes.strip()}\n")
    parts.append(
        f"TARGET LAYER ({spec.index:02d} — {spec.id} / {spec.title_zh}, "
        f"Semantic Guide: {spec.sem_color_name} {spec.sem_color_hex}):\n"
        f"{spec.instruction}"
    )
    return "\n".join(parts)


def lookup_layer_group(stem: str) -> str:
    """Resolve PSD folder group name from a layer file stem (e.g. '01_back_hair_core')."""
    lower = stem.lower()

    # Pass 1: exact indexed match (keeps standard vs pro group distinctions intact)
    for layers in PRESETS.values():
        for spec in layers:
            if lower == f"{spec.index:02d}_{spec.id}":
                return spec.group

    # Pass 2: suffix or bare-id match
    for layers in PRESETS.values():
        for spec in layers:
            if lower.endswith(f"_{spec.id}") or lower == spec.id:
                return spec.group

    # Pass 3: heuristic fallback for custom-named layers
    if "back_hair" in lower or "後髪" in lower:
        return "01_Back_Hair"
    if any(k in lower for k in ("neck", "chest", "lower", "skirt", "waist", "belt", "topwear", "shirt", "body")):
        return "02_Body_Torso"
    if any(k in lower for k in ("arm", "hand", "sleeve")):
        return "03_Arms_Sleeves"
    if any(k in lower for k in ("face", "ear", "nose", "mouth", "head")):
        return "04_Head_Face"
    if any(k in lower for k in ("eye", "sclera", "iris", "pupil", "lash", "brow")):
        return "05_Eyes"
    if any(k in lower for k in ("front_hair", "bang", "crown", "side_hair")):
        return "06_Front_Hair"
    if any(k in lower for k in ("headwear", "hat", "ribbon", "acc", "earring", "glass")):
        return "08_Headwear_Acc"
    return "99_Custom_Layers"
