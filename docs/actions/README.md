# 可选的 GitHub Actions 工作流模板

这里的 `workflows\pages.yml`、`workflows\ci.yml` 是可选的自动化工作流模板：

- `pages.yml`：`main` 更新后以静态演示模式构建前端并发布 GitHub Pages；
- `ci.yml`：`develop` 推送与 PR 时运行后端 pytest、校验依赖并构建前端（含演示构建）。

**当前状态**：仓库当前用于推送的访问令牌没有 `Workflows` 权限，GitHub 会拒绝推送任何包含
`.github/workflows/` 改动的提交，因此模板暂存在 `docs\actions\workflows\`，在线演示目前通过
`gh-pages` 分支发布（见仓库根目录 `分支管理规范.md` 第 8 节与 `scripts\publish-pages-demo.ps1`）。

## 启用方法

任选其一：

1. **在 GitHub 网页新建文件**：在仓库页面 Add file → Create new file，分别创建
   `.github/workflows/pages.yml` 与 `.github/workflows/ci.yml`，把 `docs\actions\workflows\` 中对应内容粘贴保存；
2. **给令牌补权限后推送**：为访问令牌授予 `Workflows: Read and write`（并确保有 `Contents: Read and write`），
   然后执行：

   ```powershell
   git switch develop
   git switch -c ci/actions-workflows
   New-Item -ItemType Directory -Force .github\workflows | Out-Null
   Copy-Item docs\actions\workflows\*.yml .github\workflows\
   git add .github\workflows
   git commit -m "ci: 启用 GitHub Actions 工作流"
   git push -u origin ci/actions-workflows
   ```

启用 `pages.yml` 后，请到 **Settings → Pages** 把 Source 从“Deploy from a branch（`gh-pages`）”切换为
**GitHub Actions**；之后每次 `main` 更新都会自动发布演示。
