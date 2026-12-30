# 维护者清单（内部参考）

> 本文档面向仓库维护者，不在公开 `README.md` 中引用。

## 平台边界与联动

- 平台地图权威源：`$OPS_REPO/docs/09-projects.md`。
- 本仓库专注通用 AI 视觉与多媒体创作技能（公开、MIT），与工程运维基线仓 `imelonkid/melon-skills` 及作品展示站 `imelonkid/mk-banana-cook` 解耦。

## 发版与版本校验

1. 升级插件版本时，同步修改全部 6 份 manifest 的 `version` 字段：
   - `plugin.json`
   - `.claude-plugin/plugin.json`
   - `.claude-plugin/marketplace.json`（`metadata.version` 与 `plugins[0].version`）
   - `.cursor-plugin/plugin.json`
   - `.codex-plugin/plugin.json`
   - `.agents/plugins/marketplace.json`（`plugins[0].version`）
2. 运行全量校验：
   ```bash
   python3 -m unittest discover -s tests -v
   bash scripts/scan-secrets.sh
   ```
3. 合并 PR 到 `main` 并确认 GitHub Actions `ci.yml` 全绿。

## 视觉验收回归

- 默认单测检查每个 Skill 的入口、清单与 Markdown 行内链接。相对文件和图片需要随 Skill 一起分发。检查文件路径，不验证标题锚点或外部站点。
- 联系表与重打光查看器的浏览器测试需要可选的 Python Playwright 与 Chromium。可在独立测试环境执行以下命令。仓库默认环境没有这些依赖时会跳过该用例。

```bash
python3 -m pip install playwright
python3 -m playwright install chromium
python3 -m unittest discover -s tests -p test_ai_image_studio.py -v
python3 -m unittest discover -s tests -p test_ai_relight_studio.py -v
```
