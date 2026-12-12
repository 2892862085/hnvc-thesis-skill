#!/usr/bin/env bash
# install.sh —— 知课毕设 skill 一键安装器（macOS / Linux）
#
# 一句话安装：
#   curl -fsSL https://raw.githubusercontent.com/2892862085/hnvc-thesis-skill/main/install.sh | bash
#
# 国内网络可换 Gitee 源：
#   curl -fsSL https://gitee.com/small-dish-521/hnvc-thesis-skill/raw/main/install.sh | bash
#
# 可选参数：
#   bash install.sh --agent all              装到全部检测到的宿主
#   bash install.sh --agent workbuddy,qoder  装到指定宿主
#   bash install.sh --with-mcp                同时写入 StarUML MCP 配置
#   bash install.sh --uninstall              卸载
#   bash install.sh --dry-run                 演练

set -euo pipefail

REPO="${REPO:-https://github.com/2892862085/hnvc-thesis-skill}"
AGENT="all"
WITH_MCP=""
UNINSTALL=""
DRY_RUN=""

while [ $# -gt 0 ]; do
  case "$1" in
    --agent) AGENT="$2"; shift 2 ;;
    --agent=*) AGENT="${1#*=}"; shift ;;
    --with-mcp) WITH_MCP="--with-mcp"; shift ;;
    --uninstall) UNINSTALL="--uninstall"; shift ;;
    --dry-run) DRY_RUN="--dry-run"; shift ;;
    *) shift ;;
  esac
done

echo ""
echo "=============================================================="
echo "  湖南工程职业技术学院任务书和说明书 skill"
echo "  作者 xiaocai"
echo "=============================================================="
echo ""

# ---- 1. 找 Python --------------------------------------------------------
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo "❌ 未找到 Python。请先安装 Python 3.9+。"
  exit 1
fi
echo "✅ Python: $($PY --version 2>&1)"

# ---- 2. 定位 skill 源码 ---------------------------------------------------
SKILL_ROOT=""
if [ -f "$(dirname "$0")/SKILL.md" ]; then
  SKILL_ROOT="$(cd "$(dirname "$0")" && pwd)"
  echo "✅ 使用本地仓库源码：$SKILL_ROOT"
else
  TMP="$(mktemp -d)"
  echo "⬇ 从 GitHub 下载源码..."
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$REPO/archive/refs/heads/main.zip" -o "$TMP/skill.zip"
  else
    wget -q "$REPO/archive/refs/heads/main.zip" -O "$TMP/skill.zip"
  fi
  unzip -q "$TMP/skill.zip" -d "$TMP" || { echo "❌ 解压失败"; exit 1; }
  for d in "$TMP"/*/; do
    if [ -f "$d/SKILL.md" ]; then SKILL_ROOT="${d%/}"; break; fi
  done
  if [ -z "$SKILL_ROOT" ]; then echo "❌ 压缩包里没找到 SKILL.md"; exit 1; fi
  echo "✅ 已下载：$SKILL_ROOT"
fi

# ---- 3. Python 依赖 -------------------------------------------------------
echo ""
echo "⬇ 检查 Python 依赖..."
"$PY" -m pip install --quiet pillow numpy >/dev/null 2>&1 || \
  echo "⚠ 依赖安装有告警，可手动执行：$PY -m pip install pillow numpy"

# ---- 4. 装到各宿主 -------------------------------------------------------
echo ""
if [ "$AGENT" = "all" ]; then
  TARGET_ARG="--all"
else
  TARGET_ARG="--agent $AGENT"
fi
"$PY" "$SKILL_ROOT/scripts/install.py" $TARGET_ARG $WITH_MCP $UNINSTALL $DRY_RUN

# ---- 5. 体检 --------------------------------------------------------------
echo ""
echo "⬇ 环境体检..."
"$PY" "$SKILL_ROOT/scripts/preflight.py" || \
  echo "⚠ 环境体检未全绿，请按上方提示处理（通常是 StarUML 未启动或 API 端口未开）。"

echo ""
echo "✅ 安装完成。重启你的 Agent（或新开一个对话）即可使用。"
echo ""
