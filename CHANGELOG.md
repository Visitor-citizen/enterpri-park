# 更新记录

本项目版本号采用语义化版本（`vMAJOR.MINOR.PATCH`），分支与发布流程见 [分支管理规范.md](分支管理规范.md)。

## [v1.3.0] - 2026-12-27

### 调整

- **GitHub Pages 发布方式切换为 GitHub Actions 部署**（令牌补齐 Pages 权限后）：
  - 仓库 Pages 的构建类型已切换为 GitHub Actions；`.github/workflows/pages.yml` 改用
    `actions/configure-pages` + `actions/upload-pages-artifact` + `actions/deploy-pages`，
    构建静态演示后直接部署，不再推送 `gh-pages` 分支；
  - 移除 `gh-pages` 分支与手动发布脚本 `scripts\publish-pages-demo.ps1`（v1.2.0 的旧发布方式停止使用）；
    `.github/workflows/ci.yml` 保持不变。
- 文档同步更新：`README.md` 与 `分支管理规范.md` 第 8 节改为 Actions 部署说明。

## [v1.2.0] - 2026-12-27

### 新增

- **启用 GitHub Actions**：访问令牌补齐 Workflows 权限后，工作流正式入库：
  - `.github/workflows/ci.yml`：`develop` 推送与面向 `main`/`develop` 的 PR 运行后端 pytest（11 项）、
    `pip check` 与前端构建（数据库模式 + GitHub Pages 演示模式）；
  - `.github/workflows/pages.yml`：每次 `main` 更新（或手动触发）以静态演示模式构建前端，并把
    `index.html`、`404.html`、`.nojekyll`、`assets\` 强制推送到 `gh-pages` 分支，由 GitHub Pages 自动发布。

### 调整

- 在线演示继续从 `gh-pages` 分支发布，改为由 `pages.yml` 自动更新；`scripts\publish-pages-demo.ps1 -Push`
  保留为手动发布/兜底方式（v1.3.0 起改用 GitHub Actions 部署后，该脚本与 `gh-pages` 分支已移除）；
- 移除临时目录 `docs\actions\`（模板内容已进入 `.github\workflows\`），相关说明见 `分支管理规范.md` 第 8 节。

## [v1.1.0] - 2026-12-26

### 新增

- **GitHub Pages 在线演示**：`app/frontend/src/demo/` 提供静态演示模式（`VITE_DEMO_MODE=true`），
  门户、五个演示角色（admin / user / consultant / content / auditor）与各角色主要页面均可公开浏览；
  数据为 `fixtures.json` 只读快照，由 `scripts/capture-demo-fixtures.mjs` 从本机真实接口采集；
  登录页可直接点选演示账号（任意密码），写操作统一提示只读。
- **分支管理规范**：[分支管理规范.md](分支管理规范.md)，约定 `main` / `develop` / `feature/*` / `release/*` /
  `hotfix/*` 的流转、提交信息、版本标签与 Pages 发布规则；`main` 受保护（PR 合入、禁止强推/删除）。
- **在线演示发布与可选 CI**：
  - 演示产物发布在 `gh-pages` 分支（GitHub Pages 源为该分支根目录），可用
    `scripts\publish-pages-demo.ps1 -Push` 重新构建并更新；
  - 当时因令牌没有 Workflows 权限，CI 与 Pages 自动部署工作流模板暂放在 `docs\actions\`；
    v1.2.0 已正式启用工作流并移除该临时目录。
- **前端工程适配**：Vite `base` 支持 `VITE_BASE`（GitHub Pages 为 `/enterpri-park/`），Vue Router 使用
  `import.meta.env.BASE_URL`，保证子路径部署与 SPA 深链接正常。

### 修复

- `app/backend/app/domain/seed.py` 读取 `demo.json` 时显式指定 `encoding="utf-8"`，修复 Windows 默认
  GBK 编码下 `seed-demo` 与后端测试失败的问题（`pytest` 现为 11 项全部通过）。

### 数据与验收

- 本机部署：`scripts/07-acceptance.ps1` **22/22 通过**（重建前端后复验）。
- 在线演示（本地预览）：无头浏览器检查 **43/43 通过**（门户、演示登录、五个角色共 27 个页面、
  写操作只读提示、未登录重定向、根路径跳转、无未捕获脚本异常）。

## [v1.0.0] - 2026-12-13

### 首次发布

- 基于《服务器部署手册》在 Windows 本机完成完整落地：Python 3.12 + Vite/Vue 3 构建、
  独立 PostgreSQL 18 实例（5434）、Redis 协议服务（fakeredis，6380）、事件转发 worker
  （`local_runtime.relay` 替代 RabbitMQ）、FastAPI（8101）、Nginx（8081 / 8444 自签名 HTTPS）。
- 20 张应用表；演示库 `enterprise` 与正式库 `enterprise_prod`；演示数据与首个管理员初始化。
- Windows 本机部署脚本（`scripts\01`～`16`、`deploy-all.ps1`）、一键部署与第 7 节验收（22 项）、
  登录自启与常驻看门狗。
- 部署文档：[README.md](README.md)、[本机部署手册.md](本机部署手册.md)、[验收报告.md](验收报告.md)、
  `app/服务器部署手册.md`、`app/业务说明.md`。
- 仓库首次提交并发布为公开仓库 `Visitor-citizen/enterpri-park`。
