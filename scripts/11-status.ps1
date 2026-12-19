# 查看运行状态：端口、进程、入口地址、账号提示与最近日志
. "$PSScriptRoot\lib\common.ps1"

Write-Step '状态' '本机服务运行状态'

Show-ServiceTable

Write-Host ''
Write-Host '  进程明细：' -ForegroundColor Cyan
foreach ($name in @('redis', 'worker', 'api')) {
    $info = Get-Managed -Name $name
    if ($info -and (Get-Process -Id $info.pid -ErrorAction SilentlyContinue)) {
        Write-Host ("    {0,-8} PID {1,-8} 启动于 {2}" -f $name, $info.pid, $info.startedAt) -ForegroundColor Green
    } else {
        Write-Host ("    {0,-8} 未运行" -f $name) -ForegroundColor DarkGray
    }
}

$state = Get-State
$envMap = Read-EnvFile -Path $EnvFile
Write-Host ''
Write-Host '  访问地址：' -ForegroundColor Cyan
Write-Host "    http://127.0.0.1:$WebPort"
if ($state -and $state.https) { Write-Host "    https://127.0.0.1:$HttpsPort （自签名证书）" }
Write-Host "  接口文档：http://127.0.0.1:$WebPort/api/docs"
Write-Host ''
Write-Host '  账号：' -ForegroundColor Cyan
Write-Host "    演示库 admin / user / consultant / content / auditor，密码：$($envMap['DEMO_PASSWORD'])"
if ($state) { Write-Host "    正式库管理员 $($state.adminAccount)，密码：$($state.prodAdminPassword)" }
Write-Host ''
Write-Host '  日志目录：runtime\logs（api / worker / redis / postgres / watchdog）' -ForegroundColor DarkGray
if (Test-Path (Join-Path $RunDir 'autostart.paused')) {
    Write-Host '  注意：看门狗当前处于暂停状态（执行 启动网站.cmd 后恢复）' -ForegroundColor Yellow
}
