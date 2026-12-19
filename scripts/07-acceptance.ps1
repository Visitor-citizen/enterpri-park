# 第 7 步 · 从外到内验收（对应服务器部署手册 §7）
# 通过前端入口（默认 http://127.0.0.1:8081）逐项验证：健康、门户、深链接、会话、异步事件、权限边界。
# 生成 验收报告.md 与 runtime\logs\acceptance.json。
param(
    [string]$Base = '',
    [string]$HttpsBase = ''
)

. "$PSScriptRoot\lib\common.ps1"

if (-not $Base) { $Base = "http://127.0.0.1:$WebPort" }
if (-not $HttpsBase -and (Test-Port -Port $HttpsPort)) { $HttpsBase = "https://127.0.0.1:$HttpsPort" }

Write-Step '7/7' '从外到内验收'

$envMap = Read-EnvFile -Path $EnvFile
if (-not $envMap['DEMO_PASSWORD']) { throw '缺少 .env 中的 DEMO_PASSWORD' }
$state = Get-State
$jsonPath = Join-Path $LogDir 'acceptance.json'

$env:DEMO_PASSWORD = $envMap['DEMO_PASSWORD']
Push-Location $BackendDir
try {
    $arguments = @('-m', 'local_runtime.acceptance', '--base', $Base, '--json', $jsonPath)
    if ($HttpsBase) { $arguments += @('--https-base', $HttpsBase) }
    & $PythonExe @arguments
    $code = $LASTEXITCODE
} finally { Pop-Location }

if (-not (Test-Path $jsonPath)) { throw '验收脚本未生成结果文件' }
$result = Get-Content -LiteralPath $jsonPath -Raw -Encoding UTF8 | ConvertFrom-Json

# ---------- 生成验收报告 ----------
$report = Join-Path $PlatformRoot '验收报告.md'
$sb = New-Object System.Text.StringBuilder
[void]$sb.AppendLine('# 校企服务平台 · 本机部署验收报告')
[void]$sb.AppendLine('')
[void]$sb.AppendLine('> 由 `scripts\07-acceptance.ps1` 自动生成，对应《服务器部署手册》第 7 节。')
[void]$sb.AppendLine('')
[void]$sb.AppendLine('| 项目 | 值 |')
[void]$sb.AppendLine('| --- | --- |')
[void]$sb.AppendLine("| 验收时间 | $($result.checkedAt) |")
[void]$sb.AppendLine("| 前端入口 | $($result.base) |")
[void]$sb.AppendLine("| 验收结果 | $($result.passed)/$($result.total) 项通过 |")
[void]$sb.AppendLine("| 数据库 | PostgreSQL 18（127.0.0.1:$PgPort / $($state.demoDatabase)） |")
[void]$sb.AppendLine("| 会话存储 | Redis 协议服务（127.0.0.1:$RedisPort，逻辑库 0） |")
[void]$sb.AppendLine('| 异步事件 | outbox → event_activity（local_runtime.relay） |')
[void]$sb.AppendLine('')
[void]$sb.AppendLine('| # | 检查项 | 结果 | 明细 |')
[void]$sb.AppendLine('| --- | --- | --- | --- |')
$index = 0
foreach ($item in $result.checks) {
    $index++
    $mark = if ($item.ok) { '通过' } else { '**失败**' }
    $detail = ([string]$item.detail) -replace '\|', '/'
    [void]$sb.AppendLine("| $index | $($item.name) | $mark | $detail |")
}
[void]$sb.AppendLine('')
[void]$sb.AppendLine('## 演示库业务数据')
[void]$sb.AppendLine('')
[void]$sb.AppendLine('| 实体 | 数量 |')
[void]$sb.AppendLine('| --- | --- |')
foreach ($key in $result.counts.PSObject.Properties.Name) {
    [void]$sb.AppendLine("| $key | $($result.counts.$key) |")
}
[void]$sb.AppendLine('')
[void]$sb.AppendLine('## 手工复核入口')
[void]$sb.AppendLine('')
[void]$sb.AppendLine('- 管理员：`/admin/dashboard`、`/admin/system`、`/admin/logs`、`/api/admin/health`')
[void]$sb.AppendLine('- 申报用户：`/user/home`、`/user/projects`、`/user/agent`')
[void]$sb.AppendLine('- 咨询师：`/consultant/home`、`/consultant/console`')
[void]$sb.AppendLine('- 接口文档：`/api/docs`')
[void]$sb.AppendLine('')
[void]$sb.AppendLine('演示库账号：`admin` / `user` / `consultant` / `content` / `auditor`，密码取 `app\backend\.env` 的 `DEMO_PASSWORD`；')
[void]$sb.AppendLine('正式库管理员密码取 `runtime\state.json` 的 `prodAdminPassword`。')
[System.IO.File]::WriteAllText($report, $sb.ToString(), (New-Object System.Text.UTF8Encoding($false)))
Write-Ok "验收报告已生成：$report"

if ($code -ne 0) {
    Write-Fail "验收未全部通过（$($result.passed)/$($result.total)），请查看报告与 runtime\logs 下的服务日志。"
    exit 1
}
Write-Ok "第 7 步完成：$($result.passed)/$($result.total) 项全部通过"
