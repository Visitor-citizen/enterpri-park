# 构建 GitHub Pages 静态演示并更新 gh-pages 分支（见 分支管理规范.md 第 8 节）
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\publish-pages-demo.ps1        # 只构建到 runtime\pages-publish
#   powershell -ExecutionPolicy Bypass -File scripts\publish-pages-demo.ps1 -Push  # 构建并强制更新 gh-pages 分支
param(
    [switch]$Push,
    [string]$Remote = 'origin',
    [string]$Branch = 'gh-pages'
)
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }

$Root = Split-Path $PSScriptRoot -Parent
$Frontend = Join-Path $Root 'app\frontend'
$OutDir = Join-Path $Root 'runtime\pages-publish'

Write-Host '构建 GitHub Pages 静态演示（VITE_DEMO_MODE=true，VITE_BASE=/enterpri-park/）...'
$env:VITE_DEMO_MODE = 'true'
$env:VITE_BASE = '/enterpri-park/'
Push-Location $Frontend
try {
    if (-not (Test-Path (Join-Path $Frontend 'node_modules'))) {
        & npm.cmd ci --include=dev --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'npm ci 失败' }
    }
    & npm.cmd run build -- --outDir $OutDir --emptyOutDir
    if ($LASTEXITCODE -ne 0) { throw '前端构建失败' }
} finally {
    Pop-Location
    Remove-Item Env:VITE_DEMO_MODE -ErrorAction SilentlyContinue
    Remove-Item Env:VITE_BASE -ErrorAction SilentlyContinue
}

Copy-Item (Join-Path $OutDir 'index.html') (Join-Path $OutDir '404.html') -Force
[System.IO.File]::WriteAllText((Join-Path $OutDir '.nojekyll'), '', (New-Object System.Text.UTF8Encoding($false)))
Write-Host "静态产物已生成：$OutDir（含 404.html 与 .nojekyll）"

if (-not $Push) {
    Write-Host '未加 -Push：仅生成产物，不更新远端分支。'
    return
}

$gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
if (-not $gitCmd) { throw '未找到 git，请先安装 Git for Windows 并加入 PATH。' }
$git = $gitCmd.Source
$remoteUrl = & $git -C $Root remote get-url $Remote 2>$null
if (-not $remoteUrl) { throw "未找到 Git 远端 $Remote" }
$gitName = & $git -C $Root config user.name 2>$null
$gitEmail = & $git -C $Root config user.email 2>$null
if (-not $gitName) { $gitName = 'github-pages' }
if (-not $gitEmail) { $gitEmail = 'github-pages@users.noreply.github.com' }

# 用独立的临时仓库提交产物，避免把构建产物混入源码分支
$work = Join-Path $Root 'runtime\pages-git'
if (Test-Path $work) { Remove-Item $work -Recurse -Force }
New-Item -ItemType Directory -Force -Path $work | Out-Null
Get-ChildItem -LiteralPath $OutDir -Force | Copy-Item -Destination $work -Recurse -Force
Push-Location $work
try {
    & $git init -b $Branch | Out-Null
    & $git config user.name $gitName
    & $git config user.email $gitEmail
    & $git add -A
    & $git commit -m "deploy: 更新 GitHub Pages 演示 $(Get-Date -Format 'yyyy-MM-dd HH:mm')" | Out-Null
    & $git remote add origin $remoteUrl
    & $git push --force origin "${Branch}:${Branch}"
    if ($LASTEXITCODE -ne 0) { throw '推送 gh-pages 失败（请确认 git 凭据有效）' }
} finally {
    Pop-Location
}
Write-Host "已更新 $Branch 分支。GitHub Pages 通常 1～2 分钟内生效。"
