#!/usr/bin/env pwsh
# install.ps1 —— 知课毕设 skill 一键安装器（Windows / PowerShell）
#
# 一句话安装：
#   irm https://raw.githubusercontent.com/2892862085/hnvc-thesis-skill/main/install.ps1 | iex
#
# 国内网络可换 Gitee 源：
#   irm https://gitee.com/small-dish-521/hnvc-thesis-skill/raw/main/install.ps1 | iex
#
# 可选参数（本地执行时）：
#   .\install.ps1 -Agent all              装到全部检测到的宿主
#   .\install.ps1 -Agent workbuddy,qoder  装到指定宿主
#   .\install.ps1 -WithMcp                同时写入 StarUML MCP 配置
#   .\install.ps1 -Uninstall              卸载
#   .\install.ps1 -DryRun                 演练

param(
  [string]$Agent = "all",
  [switch]$WithMcp,
  [switch]$Uninstall,
  [switch]$DryRun,
  [string]$Repo = "https://github.com/2892862085/hnvc-thesis-skill"
)

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "==============================================================" -ForegroundColor Cyan
Write-Host "  湖南工程职业技术学院任务书和说明书 skill" -ForegroundColor Cyan
Write-Host "  作者 xiaocai" -ForegroundColor Cyan
Write-Host "==============================================================" -ForegroundColor Cyan
Write-Host ""

# ---- 1. 找 Python -------------------------------------------------------
$python = $null
foreach ($cand in @("python", "python3", "py")) {
  $cmd = Get-Command $cand -ErrorAction SilentlyContinue
  if ($cmd) { $python = $cmd.Source; break }
}
if (-not $python) {
  Write-Host "❌ 未找到 Python。请先安装 Python 3.9+：https://www.python.org/downloads/" -ForegroundColor Red
  exit 1
}
Write-Host "✅ Python: $python" -ForegroundColor Green

# ---- 2. 定位 skill 源码 --------------------------------------------------
$skillRoot = $null
# 2a. 本地仓库内（clone 后直接跑）
if (Test-Path (Join-Path $PSScriptRoot "SKILL.md")) {
  $skillRoot = $PSScriptRoot
  Write-Host "✅ 使用本地仓库源码：$skillRoot" -ForegroundColor Green
}
# 2b. 从 GitHub 下载
if (-not $skillRoot) {
  $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("hnvc-skill-" + [guid]::NewGuid().ToString("N"))
  New-Item -ItemType Directory -Path $tmp -Force | Out-Null
  Write-Host "⬇ 从 GitHub 下载源码..." -ForegroundColor Cyan
  $zip = Join-Path $tmp "skill.zip"
  try {
    Invoke-WebRequest -Uri "$Repo/archive/refs/heads/main.zip" -OutFile $zip -UseBasicParsing
    Expand-Archive -Path $zip -DestinationPath $tmp -Force
    $inner = Get-ChildItem -Path $tmp -Directory | Where-Object { $_.Name -ne "skill" } | Select-Object -First 1
    if (-not $inner) { $inner = Get-Item $tmp }
    if (Test-Path (Join-Path $inner.FullName "SKILL.md")) {
      $skillRoot = $inner.FullName
      Write-Host "✅ 已下载：$skillRoot" -ForegroundColor Green
    }
  } catch {
    Write-Host "❌ 下载失败：$($_.Exception.Message)" -ForegroundColor Red
    Write-Host "   手动方式：git clone $Repo" -ForegroundColor Yellow
    exit 1
  }
}

# ---- 3. 装 Python 依赖 --------------------------------------------------
Write-Host ""
Write-Host "⬇ 检查 Python 依赖..." -ForegroundColor Cyan
& $python -m pip install --quiet pillow numpy 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
  Write-Host "⚠ 依赖安装有告警，可手动执行：$python -m pip install pillow numpy" -ForegroundColor Yellow
} else {
  Write-Host "✅ pillow / numpy 就绪" -ForegroundColor Green
}

# ---- 4. 调用安装器 -------------------------------------------------------
Write-Host ""
$installScript = Join-Path $skillRoot "scripts\install.py"
if (-not (Test-Path $installScript)) {
  Write-Host "❌ 找不到 scripts/install.py" -ForegroundColor Red
  exit 1
}

$argList = @()
if ($Agent -eq "all") { $argList += "--all" } else { $argList += @("--agent", $Agent) }
if ($WithMcp)   { $argList += "--with-mcp" }
if ($Uninstall) { $argList += "--uninstall" }
if ($DryRun)    { $argList += "--dry-run" }

& $python $installScript @argList
$code = $LASTEXITCODE

# ---- 5. 体检 -------------------------------------------------------------
Write-Host ""
Write-Host "⬇ 环境体检..." -ForegroundColor Cyan
& $python (Join-Path $skillRoot "scripts\preflight.py")
$code2 = $LASTEXITCODE

Write-Host ""
if ($code -eq 0) {
  Write-Host "✅ 安装完成。重启你的 Agent（或新开一个对话）即可使用。" -ForegroundColor Green
} else {
  Write-Host "⚠ 安装过程中有告警，请看上方输出。" -ForegroundColor Yellow
}
if ($code2 -ne 0) {
  Write-Host "⚠ 环境体检未全绿，请按上方提示处理（通常是 StarUML 未启动或 API 端口未开）。" -ForegroundColor Yellow
}
Write-Host ""
exit 0
