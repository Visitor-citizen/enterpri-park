# 停止全部服务：按 API → worker → Nginx → Redis → PostgreSQL 的顺序停止，并暂停看门狗
. "$PSScriptRoot\lib\common.ps1"

Write-Step '停止' '停止本机全部服务'

# 写入暂停标记，避免看门狗把刚停掉的服务又拉起来
New-Item -ItemType File -Force -Path (Join-Path $RunDir 'autostart.paused') | Out-Null
Write-Ok '看门狗已暂停（下次启动时自动恢复）'

Stop-Managed -Name 'api'
Stop-Managed -Name 'worker'
Stop-Nginx
Stop-Managed -Name 'redis'
Stop-Postgres

Write-Host ''
Show-ServiceTable
Write-Host ''
Write-Ok '全部服务已停止'
