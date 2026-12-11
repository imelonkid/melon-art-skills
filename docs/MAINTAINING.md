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
