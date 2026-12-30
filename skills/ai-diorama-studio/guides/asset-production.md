# 从一个局部复用资产

[造型工具](../examples/miniature-scene/atelier.js)返回独立工作台。Y 向上，组使用局部原点，尺寸为模型单位，角度为弧度。先放支承面，再按锚点组装构件。以下片段可以放进场景模块。

```js
import { workshop } from './atelier.js'

export function pier() {
  const {root, group, drum, box, finish} = workshop(5)
  const post = group(root, 0, 0, 0)
  drum(post, '#794632', 0, .3, 0, .08, .6)
  box(post, '#e5c08e', 0, .64, 0, .21, .08, .21)
  return finish()
}
```

- 复制示例到工作副本，在 [viewer.js](../examples/miniature-scene/viewer.js) 注册模型，配套更新场景选择、标题、镜头中心与局部灯位。共用组件从组原点派生，独立构件保留可调尺寸。
- 箱体与圆柱用中心点，梁用两端点，slab 用 XZ 轮廓和上下边界。slab 已将平面旋至水平，改作竖直帆面要核对最终顶点高度。转动前后各检查一次水线。
- finish 将静态节点的世界变换烘入顶点，按材质合并。活动部件、需拾取对象或独立诊断的表面单独保留在批次外。随机摆放使用固定种子，避免每次截图对象位置不同。
- 外部模型先核对许可、朝向、比例与原点，再在目标镜头下检查法线、背面、UV 接缝和贴图分辨率。路径从场景相对位置解析。压缩前后用同机位比较轮廓、细杆件和加载表现。
