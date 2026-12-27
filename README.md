# 校企服务平台 · 本机部署（Windows）

本目录是《服务器部署手册》在**当前这台 Windows 电脑**上的完整落地结果：源码已构建、数据库已初始化、
前后端已启动并通过第 7 节全部验收（22/22），并且已配置**开机自启 + 常驻看门狗**，不再随对话会话退出而被清理。

## 关于本仓库

本仓库是「校企服务平台」的完整代码与 Windows 本机部署材料：

- `app\backend`、`app\frontend`：平台源码（FastAPI + Vue 3 / Vite），以及 `app\服务器部署手册.md`、`app\业务说明.md`；
- `scripts\`、`config\`：把《服务器部署手册》§1–§7 落到 Windows 的部署与运维脚本（含验收、数据库切换、登录自启与看门狗）；
- `.github\workflows\`：GitHub Actions 工作流——持续集成（pytest + 前端构建）与在线演示自动发布（main → gh-pages）；
- `README.md`、`本机部署手册.md`、`验收报告.md`、`分支管理规范.md`、`CHANGELOG.md`、`screenshots\`：部署说明、实测记录、验收结果与版本记录。

**不纳入仓库的内容**（由部署脚本在本机重新生成，避免泄露凭据和提交大文件）：`runtime\`（PostgreSQL 数据目录、日志、
自签名证书、`state.json`）、`app\backend\.env`、`app\backend\.venv`、`app\frontend\node_modules`、`app\frontend\dist`。

从零部署（Windows，无需管理员权限）：`powershell -ExecutionPolicy Bypass -File scripts\deploy-all.ps1`，
详见[本机部署手册.md](本机部署手册.md)；部署到 Linux 服务器请按 `app\服务器部署手册.md` 操作。

## 访问入口

| 入口 | 地址 |
| --- | --- |
| 平台首页（HTTP） | <http://127.0.0.1:8081> |
| 平台首页（HTTPS，自签名证书） | <https://127.0.0.1:8444> |
| 接口文档 Swagger | <http://127.0.0.1:8081/api/docs> |
| OpenAPI JSON | <http://127.0.0.1:8081/api/openapi.json> |

![门户首页](screenshots/portal.png)

## 在线演示（GitHub Pages）

**在线演示地址：<https://visitor-citizen.github.io/enterpri-park/>**

GitHub Pages 只能托管静态文件，无法运行 FastAPI 后端，因此在线演示是**前端静态演示**：

- 演示账号：`admin`、`user`、`consultant`、`content`、`auditor`，**任意密码**均可登录（登录页也可直接点选账号）；
- 数据来自本机真实部署的只读接口快照（`app\frontend\src\demo\fixtures.json`，由 `scripts\capture-demo-fixtures.mjs` 采集），
  演示库更新后可重新采集；门户、各角色工作台和数据页面浏览、演示登录与退出可用；
- **写操作、注册、短信验证码、附件下载在演示环境不可用**，写操作会给出只读提示；
- 完整功能（真实登录会话、数据库写入、事件流转）请按[本机部署手册.md](本机部署手册.md)在本机部署，或按 `app\服务器部署手册.md` 上线服务器。

演示由 GitHub Actions 工作流 `.github\workflows\pages.yml` 自动发布：每次 `main`（稳定版本）更新后，以
`VITE_DEMO_MODE=true`、`VITE_BASE=/enterpri-park/` 构建静态演示并把产物更新到 `gh-pages` 分支
（GitHub Pages 的 Source 设置为该分支根目录）；也可在 Actions 页面手动运行，或本地执行
`powershell -ExecutionPolicy Bypass -File scripts\publish-pages-demo.ps1 -Push`。详见[分支管理规范.md](分支管理规范.md)第 8 节。
本机部署与服务器部署默认不启用演示模式，前端仍请求真实 `/api/`。

![在线演示登录页](screenshots/demo-login.png)

## 本机部署登录账号

演示库（`enterprise`）已导入样例业务数据：12 个项目（9 个上架）、8 条咨询、8 条政策、5 份文稿、10 条成果、9 个账号。

| 角色 | 账号 | 登录后进入 |
| --- | --- | --- |
| 平台管理员 | `admin` | `/admin/dashboard` |
| 申报用户 | `user` | `/user/home` |
| 咨询师 | `consultant` | `/consultant/home` |
| 内容运营 | `content` | `/admin/policies` |
| 审计员 | `auditor` | `/admin/dashboard` |

> 演示库各账号共用同一个初始密码：由 `scripts\03-configure-env.ps1` 在部署时随机生成并写入
> `app\backend\.env` 的 `DEMO_PASSWORD`（该文件不纳入仓库）。正式库（`enterprise_prod`）另建了管理员
> `admin`，密码见本机 `runtime\state.json` 的 `prodAdminPassword`（同样不纳入仓库）。
> 这些是本机开发凭据，**上线服务器时必须全部更换**。

![登录页](screenshots/login.png)

## 日常使用

| 操作 | 双击 | 或命令行 |
| --- | --- | --- |
| 启动全部服务 | `启动网站.cmd` | `powershell -ExecutionPolicy Bypass -File scripts\12-start-all.ps1` |
| 停止全部服务 | `停止网站.cmd` | `powershell -ExecutionPolicy Bypass -File scripts\10-stop-all.ps1` |
| 查看运行状态 | `查看状态.cmd` | `powershell -ExecutionPolicy Bypass -File scripts\11-status.ps1` |
| 重新验收 | — | `powershell -ExecutionPolicy Bypass -File scripts\07-acceptance.ps1` |
| 从头重新部署 | — | `powershell -ExecutionPolicy Bypass -File scripts\deploy-all.ps1` |
| 切换演示库 / 正式库 | — | `... scripts\13-switch-database.ps1 -Target demo`（或 `prod`） |

### 脱离会话、开机自启（已启用）

| 机制 | 说明 |
| --- | --- |
| 登录自启 | “启动”文件夹里的 `校企服务平台.lnk` → 隐藏的 `wscript` → `runtime\autostart\start.vbs` → `12-start-all.ps1`，登录 Windows 约 15 秒后自动拉起全部服务 |
| 独立进程树 | 服务由 `wscript` 的独立进程树启动（不是终端或对话的子进程），关闭窗口、结束对话都不会带走服务 |
| 常驻看门狗 | `15-watchdog-loop.ps1` 每 2 分钟巡检 PostgreSQL / Redis / API / Nginx，发现停止自动拉起，记录写入 `runtime\logs\watchdog.log` |
| 主动停止 | 执行 `停止网站.cmd` 会写入 `runtime\run\autostart.paused`，看门狗暂停，不与你抢；再次启动后自动恢复守护 |
| 取消自启 | `scripts\16-remove-autostart.ps1`（重新启用：`scripts\14-setup-autostart.ps1`） |

> 本机没有管理员权限，因此没有注册 Windows 服务/计划任务：非管理员创建的计划任务会被系统置为“禁用”。
> “登录自启 + 看门狗”是不需要管理员权限的等价方案，效果是开机登录后网站自动可用、进程异常退出能自愈。

## 目录结构

```
校企服务平台\
├─ README.md                  ← 本文件：总览、账号、在线演示与日常运维
├─ 本机部署手册.md             ← 逐节对照《服务器部署手册》的实现、实际输出与偏差说明
├─ 验收报告.md                 ← 第 7 节验收的自动生成结果（22/22）
├─ 分支管理规范.md             ← 分支模型、提交规范、版本标签与发布流程
├─ CHANGELOG.md               ← 版本更新记录
├─ 启动网站.cmd / 停止网站.cmd / 查看状态.cmd
├─ .github\workflows\        ← ci.yml（pytest + 前端构建）、pages.yml（main 更新后自动发布在线演示）
├─ app\                       ← 源码副本（仅新增 local_runtime 与本机部署相关的少量适配）
│  ├─ backend\                ← FastAPI：.venv、.env、app\、local_runtime\、tests\
│  ├─ frontend\               ← Vue 3 + Vite：node_modules、dist\
│  │  └─ src\demo\            ← GitHub Pages 只读演示：fixtures.json 快照与 mock 接口（仅演示构建启用）
│  ├─ README.md / 业务说明.md / 服务器部署手册.md / .gitignore
├─ config\
│  └─ nginx.conf.template     ← 前端入口模板（静态 + /api 反代 + SPA 回退 + 可选 HTTPS）
├─ scripts\
│  ├─ 01-install-deps.ps1     ← 手册 §1 环境与构建
│  ├─ 02-setup-runtime.ps1    ← 手册 §2 数据库 / 会话存储 / 事件通道
│  ├─ 03-configure-env.ps1    ← 手册 §3 .env 与连通性检查
│  ├─ 04-init-data.ps1        ← 手册 §4 建表与账号初始化
│  ├─ 05-start-services.ps1   ← 手册 §5 worker + API
│  ├─ 06-setup-web.ps1        ← 手册 §6 Nginx 入口（含 8444 HTTPS）
│  ├─ 07-acceptance.ps1       ← 手册 §7 验收并生成报告
│  ├─ 10-stop-all.ps1 / 11-status.ps1 / 12-start-all.ps1
│  ├─ 13-switch-database.ps1  ← 演示库 / 正式库切换
│  ├─ 14-setup-autostart.ps1 / 15-watchdog*.ps1 / 16-remove-autostart.ps1
│  ├─ deploy-all.ps1          ← 一键按 1→7 顺序部署
│  ├─ capture-demo-fixtures.mjs ← 从本机真实接口重新采集在线演示快照
│  ├─ publish-pages-demo.ps1  ← 构建并更新 gh-pages 演示站点（在线演示发布）
│  ├─ gen_cert.py             ← 本机自签名证书
│  └─ lib\common.ps1          ← 目录、端口、进程托管、盘符映射等公共函数
├─ runtime\                   ← 运行期数据（不纳入源码）
│  ├─ pgsql-data\             ← 平台独立的 PostgreSQL 18 数据目录（127.0.0.1:5434）
│  ├─ nginx\                  ← Nginx for Windows 1.27.4 及站点配置
│  ├─ certs\                  ← 自签名证书（local.crt / local.key）
│  ├─ logs\                   ← 各服务日志、部署步骤日志、验收 JSON
│  ├─ run\                    ← 进程 PID 记录、看门狗暂停标记
│  ├─ autostart\              ← 登录自启用的 start.vbs
│  ├─ state.json              ← 端口、账号、密码、HTTPS 开关等部署状态
│  ├─ npm-cache\              ← npm 缓存（避免占用 C 盘）
│  └─ downloads\              ← 运行时安装包缓存
└─ screenshots\               ← 门户与登录页截图
```

## 服务与端口

| 服务 | 端口 | 监听 | 说明 |
| --- | --- | --- | --- |
| PostgreSQL 18 | 5434 | 127.0.0.1 | 平台独立实例，数据在 `runtime\pgsql-data`（不影响本机已有的 `D:\PostgreSQL\18` 5432 服务） |
| Redis 协议服务 | 6380 | 127.0.0.1 | `local_runtime.session_store`（fakeredis 的 RESP 服务端），逻辑库 0、键前缀 `enterprise:` |
| 事件转发 worker | — | — | `local_runtime.relay`：outbox → `event_activity`，替代 RabbitMQ 传输层 |
| FastAPI | 8101 | 127.0.0.1 | 由 Nginx 反向代理，不直接对外（与手册示例值一致） |
| Nginx | 8081 / 8444 | 0.0.0.0 | 前端静态文件 + `/api/` 同源反代 + SPA 深链接回退 + 自签名 HTTPS |

## 与《服务器部署手册》的对应关系

| 手册章节 | 本机实现 | 结果 |
| --- | --- | --- |
| §1 准备环境并构建源码 | Python 3.12.3 venv + `pip install -r requirements.txt`；`npm ci` + `npm run build` | `pip check` 通过，`dist\index.html` + `assets\`（2 个资源文件）已生成 |
| §2 数据库 / 会话 / 队列 | 用本机 PostgreSQL 18 二进制新建独立实例；Redis 用 fake Redis 协议服务；消息队列改由进程内 relay 承担 | 库 `enterprise`、`enterprise_prod` 就绪，账号 `jp_enterprise`，`PING True` |
| §3 环境配置与连通性 | 生成 `backend\.env`（权限收敛到当前账号）；实测三条链路 | `PostgreSQL ('enterprise','jp_enterprise')`、`Redis PING True`、事件转发 `True` |
| §4 初始化库与账号 | `init-db` + 表核对 + `seed-demo`；正式库 `init-db` + 建管理员 | 两库均为 **20 张应用表** |
| §5 托管 worker 与 API | 两个后台进程 + PID/日志托管，API 仅监听 127.0.0.1:8101 | `/api/health` 返回 `{"status":"ok","service":"校企服务平台"}` |
| §6 域名 / HTTPS / 前端入口 | Nginx 1.27.4：8081 静态 + 反代；8444 自签名 HTTPS；32m 上传上限 | 深链接 `200 text/html`，`/api/health` 经入口返回 ok |
| §7 从外到内验收 | `scripts\07-acceptance.ps1` 自动执行 22 项检查 | **22/22 通过**，见 `验收报告.md` |

## 本机与服务器的 6 处差异

1. **PostgreSQL 独立实例**：本机 5432 已有 `postgresql-x64-18` 服务且密码未知，为避免改动现有数据库，
   本部署用同一套 PostgreSQL 18 二进制在 `runtime\pgsql-data` 初始化了独立实例（端口 5434，仅回环，
   本地认证为 trust）。服务器上仍按手册使用托管/同机 PostgreSQL 与密码认证。
2. **Redis 用 fakeredis**：本机没有 Redis 服务，且 Windows 官方无 Redis 发行版。`local_runtime.session_store`
   用 fakeredis 提供真实的 RESP 协议服务（Redis 7 命令集，支持 TTL、GETDEL、事务管道），因此会话、
   验证码限流行为与线上一致；数据在内存中（重启后需重新登录）。
3. **RabbitMQ 用事件转发替代**：Windows 装 RabbitMQ 需 Erlang 与管理员权限，本机改由
   `local_runtime.relay` 在数据库事务内完成 outbox 的“发布确认”与幂等“消费落库”，保留
   `event_outbox` → `event_activity` 的完整语义。`.env` 中 `RABBITMQ_URL` 仍保留（指向
   `.../enterprise` vhost），服务器上直接换回 `app.worker` 即可。
4. **HTTPS 为自签名证书**：`https://127.0.0.1:8444` 可用，但浏览器会提示证书不受信任；公网部署时按手册
   换成 Let's Encrypt 等真实证书，并把 `COOKIE_SECURE` 改为 `true`（本机为 `false`，因为主入口是 HTTP）。
5. **Nginx 中文路径**：Windows 版 nginx 使用 ANSI API，无法打开含“校企服务平台”字样的目录。启动时用
   `subst` 把项目根映射为盘符（当前为 `Y:`），nginx 的 prefix 与相对路径全部落在 ASCII 路径上，
   配置中 `/api/` 反代、`/assets/` 404、深链接回退规则与手册完全一致。
6. **应用源码零改动**：`app\` 是源码原样副本，本机新增的只有 `app\backend\local_runtime\`（7 个运行层模块）
   与 `scripts\`、`config\`、`runtime\`。回到服务器部署时直接按原手册操作即可。

## 常用运维

```powershell
# 看接口与业务数据
curl.exe -s http://127.0.0.1:8081/api/health
curl.exe -s http://127.0.0.1:8081/api/portal

# 看日志（哪个进程有问题看哪个）
Get-Content runtime\logs\api.err.log -Tail 50
Get-Content runtime\logs\worker.err.log -Tail 50
Get-Content runtime\logs\redis.err.log -Tail 50
Get-Content runtime\nginx\logs\nginx-error.log -Tail 50
Get-Content runtime\logs\postgres.log -Tail 50
Get-Content runtime\logs\watchdog.log -Tail 20

# 备份业务库（演示库 / 正式库）
& "D:\PostgreSQL\18\bin\pg_dump.exe" -h 127.0.0.1 -p 5434 -U jp_enterprise -d enterprise -f "backup_enterprise.sql"
& "D:\PostgreSQL\18\bin\pg_dump.exe" -h 127.0.0.1 -p 5434 -U jp_enterprise -d enterprise_prod -f "backup_enterprise_prod.sql"
```

### 常见问题

| 现象 | 处理 |
| --- | --- |
| 浏览器打不开 8081 | 先跑 `查看状态.cmd`；若 Nginx 停止，执行 `启动网站.cmd`（或等待看门狗 2 分钟内自愈） |
| 页面 403 / 刷新 404 | 确认 `app\frontend\dist\index.html` 存在；重新执行 `scripts\06-setup-web.ps1` |
| 接口 502 | API 未启动或崩溃：看 `runtime\logs\api.err.log`，再执行 `scripts\05-start-services.ps1` |
| 登录成功但一直跳回登录页 | 检查是否用 `https://127.0.0.1:8444` 访问而证书未被信任，或 `.env` 的 `COOKIE_SECURE` 与实际协议不一致 |
| 登录后事件列表不动 | 确认 `runtime\logs\worker.err.log` 无异常；事件由 `local_runtime.relay` 写入 |
| 端口被占用 | 本平台固定 5434/6380/8101/8081/8444；改端口后需同步改 `scripts\lib\common.ps1` 与 `config\nginx.conf.template`，再跑 02/03/06 |
| 忘记演示密码 | 看 `app\backend\.env` 的 `DEMO_PASSWORD`；正式库管理员密码看 `runtime\state.json` |
| 重启电脑后打不开 | 确认“启动”文件夹里有 `校企服务平台.lnk`（`scripts\14-setup-autostart.ps1` 可重建），并查看 `runtime\logs\watchdog.log` |

## 分支与版本管理

仓库采用简化 Git Flow，详见[分支管理规范.md](分支管理规范.md)：

| 分支 | 用途 |
| --- | --- |
| `main` | 稳定分支，受保护（PR 合入、禁止强推/删除）；每个版本打 `vX.Y.Z` 标签；在线演示由它的构建产物发布到 `gh-pages` |
| `develop` | 集成分支，日常开发汇合处 |
| `gh-pages` | 只存放 GitHub Pages 演示的静态构建产物（由 `main` 构建，不参与源码开发） |
| `feature/<主题>` | 功能分支，从 `develop` 切出，完成后 PR 合入 `develop` 并删除 |
| `release/<版本>` | 发布准备（只修 bug、改版本号、更新 CHANGELOG），合入 `main` 并打标签 |
| `hotfix/<版本>` | 紧急修复，从 `main` 切出，同时合回 `main` 与 `develop` |

- 提交信息采用简化 Conventional Commits：`feat: …`、`fix: …`、`docs: …`、`ci: …` 等；
- 当前版本记录见 [CHANGELOG.md](CHANGELOG.md)，现有标签：`v1.0.0`、`v1.1.0`、`v1.2.0`；
- 在线演示：`main` 更新后由 `pages.yml` 自动构建并更新 `gh-pages`，也可用 `scripts\publish-pages-demo.ps1 -Push` 手动发布；
- CI：`.github\workflows\ci.yml` 在 `develop` 推送与面向 `main`/`develop` 的 PR 时运行后端 pytest 与前端构建。

## 回到服务器部署

服务器上**不需要**本目录的 `scripts\`、`runtime\`、`local_runtime\`。把 `app\backend`、`app\frontend` 按
《服务器部署手册》部署，使用真实 PostgreSQL、Redis、RabbitMQ 与证书即可：

1. 复制 `app\backend`（不含 `.venv`、`.env`）与 `app\frontend\src` 等源码；
2. 按手册 §2 建库/Redis/RabbitMQ，§3 写 `.env`（`COOKIE_SECURE=true`）；
3. 手册 §5 的两个 systemd 单元照抄即可（`python -m app.worker` 与 `uvicorn app.main:app --port 8101`）；
4. Nginx 用 `config\nginx.conf.template` 的规则（`server_name`、证书、`root` 换成服务器路径）。

本机新增文件不修改任何原有源码，因此可以作为同一份代码的两套部署形态长期维护。

> 详细的分步记录、实际命令输出与偏差说明见 [本机部署手册.md](本机部署手册.md)；
> 验收明细见 [验收报告.md](验收报告.md)。
