# 取消开机自启与看门狗
. "$PSScriptRoot\lib\common.ps1"

Write-Step '自启' '取消开机自启'

$startupDir = [Environment]::GetFolderPath('Startup')
$lnkPath = Join-Path $startupDir '校企服务平台.lnk'
if (Test-Path $lnkPath) { Remove-Item $lnkPath -Force; Write-Ok "已移除启动项：$lnkPath" } else { Write-Warn '启动项不存在' }

$loop = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -and $_.CommandLine -match '15-watchdog-loop\.ps1' }
foreach ($proc in $loop) {
    Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
}
if ($loop) { Write-Ok "已停止看门狗进程 $($loop.Count) 个" } else { Write-Warn '看门狗未在运行' }

Write-Ok '已取消自启（服务本身仍在运行，可用 停止网站.cmd 关闭）'
