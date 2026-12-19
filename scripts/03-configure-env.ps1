# 第 3 步 · 填写环境配置并检查连通性（对应服务器部署手册 §3）
# 生成 backend\.env（相当于 cp .env.example .env 后逐项填写），随后实测 PostgreSQL / Redis / 事件转发。
param(
    [switch]$Force
)

. "$PSScriptRoot\lib\common.ps1"

Write-Step '3/7' '填写环境配置并检查连通性'

$state = Get-State
if (-not $state) { throw '缺少 runtime\state.json，请先执行 02-setup-runtime.ps1' }

$pgPassword = $state.pgPassword
$redisPassword = $state.redisPassword
$demoPassword = $state.demoPassword
if (-not $pgPassword) { throw 'state.json 缺少数据库密码，请重新执行第 2 步' }

if ((Test-Path $EnvFile) -and -not $Force) {
    Write-Warn "已存在 backend\.env，保留现有配置（-Force 可重置为本机默认值）"
} else {
    $redisUrl = if ($redisPassword) { "redis://:$redisPassword@127.0.0.1:$RedisPort/0" } else { "redis://127.0.0.1:$RedisPort/0" }
    $lines = @(
        '# 本机（Windows）部署配置 —— 由 scripts\03-configure-env.ps1 生成',
        '# 数据库、Redis 仅监听回环地址；上线服务器请按《服务器部署手册》替换为正式地址与证书。',
        "DATABASE_URL=postgresql+psycopg://jp_enterprise:$pgPassword@127.0.0.1:$PgPort/$($state.demoDatabase)",
        "REDIS_URL=$redisUrl",
        "RABBITMQ_URL=amqp://jp_enterprise:$pgPassword@127.0.0.1:5672/$($state.rabbitVhost)",
        "# 本机同源入口为 http://127.0.0.1:$WebPort（另有自带证书的 https 8444），因此关闭 Secure Cookie；服务器部署须为 true。",
        'COOKIE_SECURE=false',
        '# 仅 seed-demo 使用：演示账号初始密码。',
        "DEMO_PASSWORD=$demoPassword",
        'DEMO_CODES=0',
        'SMS_GATEWAY_URL=',
        'SMS_GATEWAY_TOKEN=',
        'KIMI_AUTH_URL=',
        'KIMI_OPEN_URL=',
        'KIMI_CLIENT_ID=',
        'KIMI_CLIENT_SECRET=',
        'KIMI_REDIRECT_URI=',
        'AI_BASE_URL=',
        'AI_API_KEY=',
        'AI_MODEL='
    )
    [System.IO.File]::WriteAllLines($EnvFile, $lines, (New-Object System.Text.UTF8Encoding($false)))
    # backend\.env 只允许当前账号与管理员读取（对应手册的 chmod 0640）
    try {
        & icacls.exe $EnvFile /inheritance:r /grant:r "$($env:USERNAME):(R,W)" /grant:r 'SYSTEM:(F)' /grant:r 'Administrators:(F)' 2>&1 | Out-Null
    } catch { }
    Write-Ok "已生成 backend\.env（数据库 $($state.demoDatabase)，Redis 逻辑库 0，键前缀 enterprise:）"
}

Write-Host ''
Write-Host '  · 三条真实连接检查（PostgreSQL / Redis / 事件转发）'
Push-Location $BackendDir
try {
    & $PythonExe -m local_runtime.check_connections
    if ($LASTEXITCODE -ne 0) { throw '连通性检查未通过，请核对 .env 中的连接串与中间件状态。' }
} finally { Pop-Location }

Write-Ok '第 3 步完成'
