# 切换 .env 的 DATABASE_URL 指向演示库或正式库，然后重启 API 与 worker
param(
    [Parameter(Mandatory = $true)][ValidateSet('demo', 'prod')][string]$Target
)

. "$PSScriptRoot\lib\common.ps1"

Write-Step '切换' "切换数据库 → $Target"

$state = Get-State
if (-not $state) { throw '缺少 runtime\state.json，请先完成部署' }
$envMap = Read-EnvFile -Path $EnvFile
if (-not $envMap['DATABASE_URL']) { throw '缺少 backend\.env' }

$database = if ($Target -eq 'demo') { $state.demoDatabase } else { $state.prodDatabase }
$current = $envMap['DATABASE_URL']
$replaced = [regex]::Replace($current, '/[^/?]+(\?|$)', "/$database`$1")
if ($replaced -eq $current -and $current -notmatch "/$database(\?|$)") { throw '无法解析 DATABASE_URL 中的数据库名' }

$content = [System.IO.File]::ReadAllText($EnvFile, [System.Text.Encoding]::UTF8)
$content = [regex]::Replace($content, '(?m)^DATABASE_URL=.*$', "DATABASE_URL=$replaced")
[System.IO.File]::WriteAllText($EnvFile, $content, (New-Object System.Text.UTF8Encoding($false)))
Write-Ok "backend\.env 已指向数据库 $database"

Stop-Managed -Name 'api'
Stop-Managed -Name 'worker'
& (Join-Path $PSScriptRoot '05-start-services.ps1')

$counts = & $PythonExe -c @"
from sqlalchemy import text
from app.core import engine
with engine().connect() as db:
    print(db.execute(text('select current_database(), current_user')).one())
    print('项目', db.scalar(text('select count(*) from ent_projects')))
    print('账号', db.scalar(text('select count(*) from users')))
"@
Write-Host "    $counts"
Write-Ok "已切换到 $Target 库（$database）"
