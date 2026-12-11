---
name: ai-live2d-studio
description: 基于感知先验（Stage 0 白模/11色语义分割/深度/法线）与单跳绿幕（#00FF00）抠图拆件的 Live2D 角色分层与 Cubism 分组 PSD 生产工作流，内置独立项目目录隔离、15 层标准版与 31 层 Pro 版 Prompt 模板、四角落自适应绿幕抠图与去绿溢色（De-spill）、脸部肤色锚定对齐及三联图 QA 审计（Silhouette IoU 与 MAE）。适用于将 2D 角色立绘拆分为可直接导入 Live2D Cubism 绑骨的透明部件图层与分组 PSD。不用于独立单图生成（改用 ai-image-studio）、多镜头动态影片（改用 ai-video-studio）、2.5D 实时重打光（改用 ai-relight-studio）或将作品组件化上架展馆（改用 exhibit-publish）。
---

# ai-live2d-studio（Live2D 角色拆件与分组 PSD 工作流）

> [!IMPORTANT]
> **最高优先级红线（始终生效）**：
> 1. **物料彻底隔离（`--project-dir`）**：所有角色原图、感知先验、Prompt 清单、绿幕原件、透明切件与输出 PSD 必须严格隔离在独立的 `<live2d_project_dir>` 内，严禁写入 Skill 目录或公共脚本目录。
> 2. **先 Stage 0 感知先验，再 Stage 1 单跳拆层**：在同一生图会话中上传 `input/character.png` 后，必须先生成 `clay`（白模）与 `part_seg`（11 色语义部件分割图）作为空间与遮挡先验，再逐层执行 Stage 1 拆件，严禁跳过先验直接盲拆导致前后发/衣袖穿帮。
> 3. **纯绿幕（`#00FF00`）+ De-spill + 肤色锚定**：Stage 1 统一生成纯平 `#00FF00` 绿幕背景（零阴影、零渐变、零溢色）；本地流水线自动执行四角落自适应色键抠图、抗锯齿去绿边（De-spill）、按 `input/character.png` 对齐分辨率，并对 `face_skin` 层自动执行原画肤色锚定；若单层原图已含有效透明通道（>5% 透明像素），默认保留原 Alpha。
> 4. **QA 审计门禁（Silhouette IoU & MAE）**：打包后必须核验 `output/qa_audit.png`（原图 / 合成图 / 5× 差异热力图三联对比）与 `output/manifest.json` 中的 `silhouette_iou` 和 `mae` 指标，确认轮廓完整、无错位与绿边后再交付 Live2D Cubism 绑骨。
> 5. **公开仓库与凭据红线**：严禁在项目物料、Prompt 清单或日志中写入明文 API Key、个人账号/订阅信息或本机绝对路径坐标。

以「交互式多模态出图 + 本地自动化抠图对齐与分组打包」的人机协同闭环，将单张 2D 角色立绘高质量拆分为符合 Live2D Cubism 绑骨规范的透明图层集合与分组 PSD。

---

## 1. 标准项目目录结构（强约束）

每个角色的拆件工程必须独立存放在指定的 `<live2d_project_dir>` 中：

```text
<live2d_project_dir>/
├── input/               # 原始角色立绘（推荐命名为 character.png）
├── priors/              # Stage 0 感知先验图（clay.png, part_seg.png, depth.png, normals.png）
├── prompts/             # 自动生成的定制 Prompt 清单（prompts.md & prompts.json）
├── raw_layers/          # 生图下载的原始带绿幕（#00FF00）单层部件图（如 01_back_hair_core.png）
├── clean_layers/        # 抠图、De-spill、尺寸对齐与肤色锚定后的透明 PNG
└── output/              # 最终分组 PSD（<name>_live2d.psd）+ preview_composite.png + qa_audit.png + manifest.json
```

所有脚本位于本技能目录的 `scripts/` 下（记作 `<skill_dir>/scripts/`），统一通过 `--dir` / `--project-dir` 操作目标项目：

- 初始化项目并导出 Prompt 清单：
  `python3 <skill_dir>/scripts/init_live2d_project.py --dir <live2d_project_dir> --name <character_name> --preset <standard|pro> --notes "<角色特征备注>"`
- 查看项目状态（纯标准库可用）：
  `python3 <skill_dir>/scripts/split_pipeline.py --project-dir <live2d_project_dir> status`
- 批量绿幕抠图、对齐、肤色锚定与打包：
  `python3 <skill_dir>/scripts/split_pipeline.py --project-dir <live2d_project_dir> process [--key-threshold 0.24] [--key-softness 0.16] [--force-chroma]`
- 仅基于 `clean_layers/` 重新打包 PSD 与 QA 对比图：
  `python3 <skill_dir>/scripts/split_pipeline.py --project-dir <live2d_project_dir> pack [--name <character_name>]`
- 监听 `raw_layers/` 落地即自动抠图并重打包：
  `python3 <skill_dir>/scripts/split_pipeline.py --project-dir <live2d_project_dir> watch`

---

## 2. 拆层预设对比（`standard` vs `pro`）

| 维度 | `standard`（标准版 · 默认） | `pro`（精细版） |
| :--- | :--- | :--- |
| **总图层数** | **15 层** | **31 层** |
| **PSD 分组数** | **6 组**（`01_Back_Hair` ~ `06_Front_Hair_Acc`） | **8 组**（`01_Back_Hair` ~ `08_Headwear_Acc`） |
| **后发拆分** | 2 层（后发主体底座 + 左右飘动发束） | 4 层（中心主体 + 左/右外飘发束 + 飘散发梢碎发） |
| **服装与手臂** | 上衣主体 + 下装 + 腰带 + 左/右合并手臂外袖（共 5 层） | 拆出上衣前片折皱/翻领，且左/右外袖与左/右内臂手部分离（共 9 层） |
| **眼部精细度** | 2 层（眼白+虹膜+高光 / 上下睫毛+双眼皮+眉毛） | 7 层（眼白、虹膜底色、瞳孔外环、高光、下睫毛、上睫毛与双眼皮、眉毛独立拆分） |
| **前发与饰品** | 2 层（前发合并 + 头饰首饰合并） | 7 层（颅顶发、左/右鬓角、两侧刘海、眉心刘海、头饰、挂饰全部独立） |
| **适用场景** | 快速原型、常规虚拟主播/对话立绘、轻度物理摆动 | 精细表情追踪、高自由度物理头发/袖口/饰品、专业 Live2D Cubism 商业绑骨 |
| **推荐顺序** | 首次验证角色拆层可行性优先选 `standard` | 确认构图与先验稳定后升级 `pro` |

---

## 3. 依赖策略与降级说明

`scripts/templates.py` 与 `scripts/init_live2d_project.py` 仅使用 Python 标准库；`scripts/split_pipeline.py` 采用按需延迟导入：

- **零第三方依赖可用**：`--help`、`status`、`init_live2d_project.py`。
- **抠图与合成（`process` / `pack`）**：需要 `pillow` 与 `numpy`（缺失时输出明确安装提示并以退出码 `3` 中止）。
- **分组 PSD 导出**：需要 `psd-tools`；若未安装，脚本会自动输出警告并跳过 `.psd` 写入，同时**正常生成** `output/preview_composite.png`、`output/qa_audit.png` 与 `output/manifest.json`。
- **目录实时监听（`watch`）**：需要 `watchdog`（缺失时输出安装提示并以退出码 `3` 中止）。

按需安装完整可选依赖：

```bash
python3 -m pip install pillow numpy psd-tools watchdog
```

---

## 4. 分阶段拆件 SOP

### Phase 0：环境检查与规格确认（人工确认点）
在写入任何文件前，与用户确认：
1. **独立项目目录（`<live2d_project_dir>`）** 与 **角色标识名（`<character_name>`）**。
2. **拆层预设**：`standard`（15 层）或 `pro`（31 层）。
3. **角色特征备注（`--notes`）**：发色/发型、服饰层次、易混淆配饰（如双马尾、宽袖、半透明纱裙、眼镜等），用于强化每层 Prompt 约束。

### Phase 1：初始化目录与导出 Prompt 清单
1. 运行 `init_live2d_project.py --dir <live2d_project_dir> --name <character_name> --preset <standard|pro> --notes "<备注>"`。
2. 将原始角色立绘放入 `<live2d_project_dir>/input/character.png`（建议使用无裁剪完整半身/全身立绘，背景干净）。
3. 运行 `split_pipeline.py --project-dir <live2d_project_dir> status` 确认参考图与目录状态正常。

### Phase 2：Stage 0 感知先验生成（关键门禁）
1. 打开支持多轮图像参考的交互式生图会话，上传 `input/character.png`。
2. 按 `prompts/prompts.md` 顺序发送 **Stage 0**：
   - **必选**：`0.1 clay`（纯黑底 3D 白模与环境光遮蔽雕塑）→ 保存至 `priors/clay.png`。
   - **必选**：`0.2 part_seg`（11 色扁平语义部件分割图）→ 保存至 `priors/part_seg.png`。
   - **可选强化**：`0.3 depth`（深度图）与 `0.4 normals`（法线图），复杂叠穿服饰强烈建议一并生成。
3. **人工核对先验**：确认 `part_seg.png` 中后发（深蓝 `#0033CC`）与前发（亮青 `#00EEFF`）、外袖（亮绿 `#00DD44`）与手臂/手掌（亮橙 `#FF7700`）的遮挡边界无明显错标；若先验错标，先重抽先验再进 Stage 1。

### Phase 3：Stage 1 逐层单跳绿幕拆件
1. 在包含原图与 Stage 0 先验的同一会话中，按 `prompts/prompts.md` 编号顺序依次发送各层 Prompt。
2. 将每张生成结果严格按对应编号文件名保存至 `raw_layers/`（如 `01_back_hair_core.png`、`09_face_skin_complete.png`）。
3. 可选择以下任一本地处理方式：
   - **实时监听模式**：新开终端运行 `split_pipeline.py --project-dir <dir> watch`，每保存一张即自动抠图并更新合成预览与 PSD。
   - **批量处理模式**：下载完阶段性或全部图层后，运行 `split_pipeline.py --project-dir <dir> process`。

### Phase 4：绿幕抠图、分辨率对齐、肤色锚定与分组打包
`split_pipeline.py process` 自动完成以下流水线：
1. **透明通道检测**：若原图已有 >5% 透明像素且未传 `--force-chroma`，自动保留原 Alpha 并仅清理极低噪点（`< 10`）。
2. **四角落自适应绿幕抠图 + De-spill**：采样四角中位绿底色（容忍轻度压缩偏移），计算归一化绿度与色距生成平滑抗锯齿 Alpha，并对半透明发丝与细线边缘执行 De-spill 去绿溢色。
3. **分辨率等比对齐**：自动对齐至 `input/character.png` 画布尺寸（LANCZOS 重采样）。
4. **脸部肤色锚定**：检测到文件名包含 `face_skin` 且存在参考原图时，自动采样原图脸颊暖肤色分布执行分通道均值/标准差色彩锚定，防止独立补全脸底时偏色。
5. **按分组打包输出**：按 `lookup_layer_group` 归入对应 Cubism 文件夹分组，自底向上合成导出 `output/<name>_live2d.psd`、`output/preview_composite.png`、`output/qa_audit.png` 与 `output/manifest.json`。

**常见参数微调**：
- 绿边残留偏多：调低阈值或加宽羽化，例如 `--key-threshold 0.20 --key-softness 0.18`。
- 绿色服饰/饰品被误抠：适当提高 `--key-threshold 0.28`，或将对应单层改为自带透明通道 PNG 后不加 `--force-chroma` 重跑 `process`。
- 手工精修过 `clean_layers/*.png` 后：直接运行 `split_pipeline.py --project-dir <dir> pack` 重建 PSD 与 QA 报告。

### Phase 5：三联图 QA 审计与局部返工闭环
查看 `output/qa_audit.png`（左：原图｜中：全层合成图｜右：5× 差异热力图）与 `output/manifest.json`：
- **Silhouette IoU**（轮廓交并比）：建议 ≥ `0.95`；若偏低，多为漏层、某层缩放偏移或发丝被过抠。
- **MAE**（前景平均绝对色差）：建议 ≤ `12.0`；若某局部在 5× 热力图中发亮发黄，定位对应编号图层，重新生成并覆盖 `raw_layers/NN_xxx.png` 后重跑 `process`，无需改动其余已验收图层。

---

## 5. 交付前自检
- [ ] 所有角色物料隔离在 `<live2d_project_dir>` 内，Skill 目录保持纯净。
- [ ] `priors/clay.png` 与 `priors/part_seg.png` 已核对无明显前后遮挡错标。
- [ ] `clean_layers/` 所有部件均已对齐至 `input/character.png` 尺寸，无明显 `#00FF00` 绿边溢色与脸部肤色断层。
- [ ] `output/qa_audit.png` 与 `output/manifest.json` 已审阅，Silhouette IoU 与 MAE 处于合理范围，无漏层或错组。
- [ ] `output/<name>_live2d.psd`（如已安装 `psd-tools`）或完整 `clean_layers/*.png` + `preview_composite.png` + `manifest.json` 已准备就绪可交付绑骨。
