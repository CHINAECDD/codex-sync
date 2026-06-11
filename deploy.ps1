<#
.SYNOPSIS
  CodexSync 一键部署脚本 — GitHub + Railway
.DESCRIPTION
  这个脚本会：
  1. 用你的 GitHub Personal Access Token 创建仓库并推送
  2. 安装 Railway CLI 并部署到 Railway
  3. 输出你的云服务器地址
.PARAMETER GitHubToken
  你的 GitHub Personal Access Token（需要有 repo 权限）
.PARAMETER RepoName
  仓库名称（默认为 codex-sync）
#>

param(
  [Parameter(Mandatory=$true)]
  [string]$GitHubToken,
  [string]$RepoName = "codex-sync"
)

$ErrorActionPreference = "Stop"
$ProjectDir = Split-Path -Parent $PSCommandPath

Write-Output "`n==================================="
Write-Output "CodexSync 一键部署 v1.0"
Write-Output "===================================`n"

# 1. GitHub
Write-Output "[1/4] 创建 GitHub 仓库..."
$headers = @{
  Authorization = "Bearer $GitHubToken"
  "Content-Type" = "application/json"
  "User-Agent" = "CodexSync-Deploy"
}
$body = @{ name = $RepoName; private = $false } | ConvertTo-Json

try {
  $resp = Invoke-RestMethod -Uri "https://api.github.com/user/repos" -Method POST -Headers $headers -Body $body
  $repoUrl = "https://github.com/$($resp.full_name).git"
  Write-Output "  仓库创建成功: $($resp.html_url)"
}
catch {
  if ($_.Exception.Response.StatusCode -eq 422) {
    Write-Output "  仓库已存在，直接推送"
    $uname = (Invoke-RestMethod -Uri "https://api.github.com/user" -Headers $headers).login
    $repoUrl = "https://github.com/$uname/$RepoName.git"
  } else {
    throw $_
  }
}

# 2. Git Push
Write-Output "[2/4] 推送到 GitHub..."
Set-Location $ProjectDir
$remoteUrl = "https://oauth2:$GitHubToken@github.com/$((Invoke-RestMethod -Uri 'https://api.github.com/user' -Headers $headers).login)/$RepoName.git"
git remote remove origin 2>$null
git remote add origin $remoteUrl
git push -u origin master --force
Write-Output "  推送完成"

# 3. Railway CLI
Write-Output "[3/4] 检查 Railway CLI..."
if (!(Get-Command "railway" -ErrorAction SilentlyContinue)) {
  Write-Output "  正在安装 Railway CLI..."
  npm install -g @railway/cli 2>&1 | Out-Null
}

Write-Output "[4/4] 部署到 Railway..."
try {
  railway login --browserless 2>$null
  railway init --name $RepoName 2>$null
  railway up --detach
  $domain = railway domain 2>$null
  Write-Output "`n==================================="
  Write-Output "✅ 部署成功！"
  Write-Output "   云服务器地址: https://$domain"
  Write-Output "===================================`n"
  
  # 保存地址到文件
  $domain | Out-File -FilePath "$ProjectDir\CLOUD_URL.txt"
  Write-Output "  已保存到 CLOUD_URL.txt"
}
catch {
  Write-Output "  Railway 部署失败: $_"
  Write-Output "  请手动在 https://railway.app 上连接 GitHub 仓库部署"
}

Set-Location $ProjectDir
Write-Output "`n部署完成！"
