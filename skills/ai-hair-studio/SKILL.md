---
name: ai-hair-studio
description: 设计、制作、局部精修或审查风格化三维人物的发型与面部毛发。处理发际线、鬓角、发髻与巾帽遮挡，以及眉毛、胡须、胡茬和睫毛的贴合、毛流与疏密。适用于可旋转角色和历史人物造型。不用于静态定妆图、Live2D 拆层或整体沙盘，分别改用 ai-image-studio、ai-live2d-studio 或 ai-diorama-studio。
---

# AI 三维发型与面部毛发工作坊

> [!IMPORTANT]
> 先区分设计、制作、局部修订和只读审查。只读审查给出机位、所见、推断与复测建议，保留原文件。修订前保留认可稿与同机位基线。遵守指定的人物、区域和交付范围，保留脸型、表情、姿态及已认可的部分。独立样件与入景分开处理。

1. **先看原件。** 记录人物朝向、头部中心、实际观看距离、参考图及必须保留的特征。按本作认可稿决定用整块、分束还是细丝表现毛发。有意的齐边和纯色可以保留。系列先做一个能暴露问题的头模。需要依据或区分背影时读[发型设计](guides/hairstyle-design.md)。
2. **按部位选切入点。** 先在反馈角度看轮廓，再切同角度灰模。
   - 眉毛像一整笔、胡须像贴片、胡茬发脏或睫毛穿插，读[面部毛发](guides/facial-hair.md)。先确认原表情和根部附着面，只动指定区域。
   - 长须根部有横缝、须尾像硬片或换装后向外翘，读[长须对照](guides/long-beard.md)。先追踪下巴转折处的毛流，再侧看当前衣领是否承托须身。
   - 发根生硬、鬓角突兀，读[发际与鬓角](guides/scalp-and-hairline.md)。发髻悬空、帽下穿插、后脑雷同，读[收束与遮挡](guides/locks-and-buns.md)。
   - 头型已改、要保留原发型，或加眉发后神态变了，读[仕女正例](guides/lady-hair.md)。按新头皮、耳位和眉弓重定根部，核对表情与发饰接触。换角色或画风时重新决定轮廓、疏密和用线。
   - 形体成立后仍有大片色块、木纹或碎光，读[发丝与明暗](guides/hair-texture.md)。
3. **在原工具里完成修改。** 保留当前确认的头骨、坐标、材质与导出约定。先修根因，复查后再决定是否继续细化。示例的数值只适用于各自头模。
4. **按[视觉验收](guides/visual-review.md)回看。** 交付同机位证据、修改范围、依据与推演、技术检查、视觉判断和未验证项。单张照片无法验证背面。未看到实际渲染时明确标注。

## 可选的本机示例

在技能目录的工作副本中使用 Node 20+、npm、Python 3 和 WebGL2。首次安装需要下载依赖。模型由代码生成。

```sh
npm ci
npm test
npm start
```

打开[三种头模](http://127.0.0.1:8081/examples/hair-study/)，拖动旋转，滚轮缩放。选 Topknot 和 Face 进入[眉须近景](http://127.0.0.1:8081/examples/hair-study/?style=tied&focus=face)。Blockout 隐去头发细丝和发际晕染，小髻示例还会隐去眉须细丝并保留皮肤底色。Clay 只换材质。另开终端在同一目录运行[审图工具](scripts/hair-review.mjs)。

```sh
npx playwright install chromium
npm run review -- --url 'http://127.0.0.1:8081/examples/hair-study/?style=wrapped' --out ../wrapped-01
```

`--url` 指定接入审图接口的本机页面，`--out` 指定不存在的新目录。可用 `--before` 指定基线页面，`--views` 指定机位 JSON。退出码 0 成功，1 执行或输出失败，2 参数或机位表错误，3 缺少 Playwright 或 Chromium。已有手工转台或其他引擎时，可按同一检查方法直接审图。
