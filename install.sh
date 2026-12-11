#!/usr/bin/env bash
# 将本仓库 skills/* 统一软链到 Claude Code、Codex 与 Antigravity，并启用 pre-commit 敏感信息扫描。
set -euo pipefail
R="$(cd "$(dirname "$0")" && pwd)"
STAMP="$(date +%Y%m%d-%H%M%S)"

AGENT_ROOTS=(
  "$HOME/.claude"
  "$HOME/.codex"
  "$HOME/.gemini/config"
)

for root in "${AGENT_ROOTS[@]}"; do
  D="$root/skills"
  BK="$root/skills-backup/$STAMP"
  label="${root#"$HOME/"}"
  mkdir -p "$D"
  for s in "$R"/skills/*/; do
    s="${s%/}"; n="$(basename "$s")"; dst="$D/$n"
    [[ -f "$s/SKILL.md" ]] || { echo "  ? 跳过 ${label}/${n}（没有 SKILL.md）"; continue; }
    if [[ -L "$dst" && "$(readlink "$dst")" == "$s" ]]; then echo "  = ${label}/${n}"; continue; fi
    if [[ -e "$dst" || -L "$dst" ]]; then mkdir -p "$BK"; mv "$dst" "$BK/"; echo "  ↪ 备份 $dst → $BK/"; fi
    ln -s "$s" "$dst"; echo "  + ${label}/${n} → $s"
  done
done

# 提交前敏感信息扫描（仓库是公开的）
git -C "$R" config core.hooksPath .githooks && echo "  ✓ pre-commit 敏感信息扫描已启用"
