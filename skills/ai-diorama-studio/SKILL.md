---
name: ai-diorama-studio
description: 设计、制作或审查可运行的 Web 3D 微缩场景、等距箱庭、城市沙盘及立体剖面，处理构图、地形、水岸、建筑、材质和多角度视觉回归。不用于纯静态插画、单图重打光、笔触画卷或展品立项，分别改用 ai-image-studio、ai-relight-studio、ai-painted-studio 或 exhibit-init。
---

# AI 微缩场景工作坊

> [!IMPORTANT]
> 修改原作前记录同机位基线，试验写入工作副本。先做一个可运行、能代表目标品质的局部，真实审图后再批量铺设。保留用户指定的艺术方向。示例的配色、投影、底座和昼夜属于示范选择。
> 必须打开实际渲染检查，未运行的状态列为未验证。截图、测试和视觉判断分别报告。

## 工作流

1. 说明作品用途、第一眼识别物、可见范围与目标设备。用[美术方向](guides/art-direction.md)定取舍，用[空间构图](guides/composition.md)验证剪影。系列作品先并排比较同视角灰模。
2. 选择最能暴露风险的交界处，例如屋檐与窗灯、坡岸与桥脚。按需读[资产生产](guides/asset-production.md)、[地形与水岸](guides/terrain-and-water.md)、[光照与材料](guides/lighting-and-materials.md)。改现有项目时沿用其引擎、资产和相机。
3. 按[视觉验收](guides/visual-review.md)检查代表局部，记录问题、修复与同机位复测。再扩展全景，复查真实交互、窄屏和适用的光照状态。若只要求审查，返回证据与建议，不改作品。

## 运行参考场景

在本目录的工作副本执行。需要 Node 20+、npm、Python 3 和支持 WebGL2 的浏览器。首次安装需要下载依赖。示例不依赖远端素材或 API。

```sh
npm ci
npm start
```

打开 [本机示例](http://127.0.0.1:8080/examples/miniature-scene/)，拖动旋转，切换 Cape / Mesa、昼夜与诊断模式。另开终端在同目录执行以下命令，输出使用不存在的新路径。

```sh
npx playwright install chromium
npm run capture -- --url http://127.0.0.1:8080/examples/miniature-scene/ --out ../proof-01
npm run sheet -- --input ../proof-01 --out ../review-01.png
npm test
```

[截图](scripts/capture.mjs)需要同源本机页面提供约定的视图列表与渲染函数。[联系表](scripts/review-sheet.mjs)也能独立读取同尺寸 PNG。退出码 0 成功，1 运行失败，2 参数错误，3 缺少 Playwright 或浏览器。接入方式见[验收指南](guides/visual-review.md)。
