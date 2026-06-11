<#
.SYNOPSIS
  CodexSync 一键同步脚本 — 将本地 Codex 数据同步到云端
.DESCRIPTION
  双击运行此脚本，自动将 Codex 的所有对话历史和事件同步到云端服务器。
  同步完成后可以关闭电脑，手机上随时查看。
#>

param(
  [string]$CloudURL = "",
  [string]$Email = "",
  [string]$Password = ""
)

$ErrorActionPreference = "Stop"
$ProjectDir = Split-Path -Parent $PSCommandPath
$AgentDir = Join-Path $ProjectDir "desktop-agent"
$EnvFile = Join-Path $AgentDir ".env"

# 如果没有传参，尝试从本地 .env 读取
if (-not $CloudURL -or -not $Email -or -not $Password) {
  if (Test-Path $EnvFile) {
    $envContent = Get-Content $EnvFile
    $CloudURL = ($envContent | Select-String "CLOUD_BASE_URL=(.*)").Matches.Groups[1].Value.Trim()
    $Email = ($envContent | Select-String "CODEX_SYNC_EMAIL=(.*)").Matches.Groups[1].Value.Trim()
    $Password = ($envContent | Select-String "CODEX_SYNC_PASSWORD=(.*)").Matches.Groups[1].Value.Trim()
  }
}

if (-not $CloudURL -or -not $Email -or -not $Password) {
  Write-Output "`n=== 首次运行请配置云服务器 ==="
  $CloudURL = Read-Host "Cloud Base URL (例如 https://xxx.up.railway.app)"
  $Email = Read-Host "你的登录邮箱"
  $Password = Read-Host "你的登录密码"
  
  # 保存到 .env
  @"
CLOUD_BASE_URL=$CloudURL
CODEX_SYNC_EMAIL=$Email
CODEX_SYNC_PASSWORD=$Password
POLL_INTERVAL=30
LOG_LEVEL=INFO
CODEX_HOME=$env:USERPROFILE\.codex
"@ | Out-File -FilePath $EnvFile -Encoding utf8
}

Write-Output "`n======================================="
Write-Output "CodexSync 一键同步 v1.0"
Write-Output "  云端: $CloudURL"
Write-Output "  邮箱: $Email"
Write-Output "======================================="

# 安装依赖（如需要）
pip install -q aiohttp httpx python-dotenv 2>$null

# 运行同步
Write-Output "`n正在同步 Codex 数据到云端..."
Set-Location $AgentDir

$env:CLOUD_BASE_URL = $CloudURL
$env:CODEX_SYNC_EMAIL = $Email
$env:CODEX_SYNC_PASSWORD = $Password

python agent.py

Write-Output "`n同步完成！可以关闭电脑了。"
Read-Host "按 Enter 退出"
