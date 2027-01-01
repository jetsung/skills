# 可选 GitHub Actions 工作流规范

GitHub Actions 为可选项：初始化/补全时必须逐项询问用户是否需要 CI、文档部署、Docker 镜像构建与发布、原生二进制发布等流水线，仅创建用户确认的工作流；未确认时不创建 `.github/` 下对应文件。已有工作流一律保留，只补缺失文件或经用户确认后调整，不覆盖、不重排。

**直接按模板生成**：由 AI 读取 `assets/ci/` 中的对应模板，按项目类型裁剪无关平台/job、替换占位符后写入目标项目 `.github/workflows/`。模板选择策略、占位符对照与实战踩坑见 `references/ci-scaffold.md`。

## 模板与产物映射

| 产物 | 模板 | 说明 |
| --- | --- | --- |
| `.github/workflows/ci.yml` | `assets/ci/rust/ci.yml` 或 `assets/ci/python/ci.yml` | Rust 精简基线（fmt/clippy/build/test，按需增删 job）；Python：uv sync + ruff check/format + pytest |
| `.github/workflows/ci-integration.yml` | `assets/ci/rust/ci-integration-dialect.yml` | 多方言（SQLite/MySQL/PostgreSQL）等价性集成测试；依赖 `ci.yml` 的 build job；按项目改测试文件名与连接串 env |
| `.github/workflows/docs.yml` | `assets/ci/docs/docs.yml` + `assets/ci/docs/zensical.toml` | 构建 zensical 站点并部署（gh-pages / SSH / EdgeOne，按 secrets/vars 门控）；同时写入 `zensical.toml` 并向 `.gitignore` 追加 `/site/` |
| `.github/workflows/docker-dev.yml` | `assets/ci/docker/docker-dev.yml` | `dev*` 分支构建多架构开发镜像 |
| `.github/workflows/docker-release.yml` | `assets/ci/docker/docker-release.yml` | tag 发布多架构镜像（ghcr + 可选 Docker Hub / ACR / Huawei HCR / TCR），配合 `docker/docker-bake.hcl` |
| `.github/workflows/release.yml` | `assets/ci/rust/release.yml`（跨平台 CLI）或 `release-matrix.yml`（矩阵加速）或 `release-linux-only.yml`（仅 Linux 单平台）或 `release-desktop.yml`（桌面软件）或 `release-workspace.yml`（workspace 子目录） | **按项目类型只选一个 release 模板**；详见 `references/ci-scaffold.md` 的 Rust 模板选择表 |
| `.github/workflows/release-linux-prerelease.yml` | `assets/ci/rust/release-linux-prerelease.yml` | alpha/preview 标签仅做 Linux 全架构构建验证，不发布 |
| `.github/workflows/release-extra.yml` | `assets/ci/rust/release-extra.yml` | 与 `release.yml` 成对复制；loongarch64/riscv64 交叉构建外挂（`workflow_call`，`BUILD_EXTRA=true` 开关） |

未启用 Docker 时不创建 docker 工作流；未启用文档站点时不创建 docs 工作流；仅 Linux 单平台项目不要生成 macOS/Windows job；桌面项目不套用 CLI 跨平台模板。

## 通用约定

- 分支触发按项目实际默认分支调整（模板默认 `main` 与 `dev*`）。
- **替换全部占位符**：`APP` → 真实包名/二进制名，`APP_NAME`/`BUNDLE_ID`/`APP_ICON` → 桌面应用信息，`APP_PATH` → workspace crate 子目录，`ORG`/`REPO` → 组织/项目名，`myapp` → 项目名，`__APP_*` → 镜像/服务名；并替换示例包名、连接串变量名等。`cargo metadata --no-deps` 可用于确认真实包名。
- 权限最小化：CI 仅 `contents: read`；镜像发布需 `packages: write` 并使用 `GITHUB_TOKEN`；发布 Release 的 job 需 `contents: write`；Pages 部署需 `pages: write`、`id-token: write`（按实际部署渠道保留）。
- 可选发布渠道必须由 secrets 存在性门控（未配置对应 secrets 时自动跳过），不可让缺失凭据导致流水线失败。
- `release.yml` 的发布不可逆：`concurrency.cancel-in-progress` 必须为 `false`；补发使用 `workflow_dispatch` 的 `tag_name` 输入。
- 多架构 Docker 使用同架构真实 runner（`ubuntu-24.04` → amd64，`ubuntu-24.04-arm` → arm64）或 bake matrix，镜像构建使用 `docker/Dockerfile`。
- 一个项目只启用一个 release 工作流；`release-extra.yml` 与 `release.yml` 必须成对下发，否则主流程的 `build-extra` job 会因引用缺失失败。
- 文档工作流 `paths` 覆盖 `docs/**`、`zensical.toml` 与自身 workflow；使用 `concurrency` 按分支取消旧任务；部署渠道的 secrets/vars 名称在文件注释或 README 中说明。
- 启用 `llms.txt` 时，文件放在 `docs/` 或由 zensical 插件生成到站点产物，随 docs 工作流部署到站点根 `/llms.txt`。
- 生成后不自动执行 `git add`、`commit` 或推送。

## 需要提示用户的 Secrets / Variables

- CI：无（使用默认 `GITHUB_TOKEN`）。
- 文档部署：`PAGES_DOMAIN`（Pages 自定义域名，可选，可执行 `gh variable set PAGES_DOMAIN --body "<domain>"` 设置）；`ENABLE_SSH_DEPLOY=true` + `SSH_HOSTNAME`、`SSH_PORT`、`SSH_USERNAME`、`SSH_KEY`（SSH 部署）；`EDGEONE_API_TOKEN`（EdgeOne Pages）。
- 镜像发布：ghcr 使用默认 `GITHUB_TOKEN`；Docker Hub 需 `DOCKERHUB_USERNAME`、`DOCKERHUB_TOKEN`；阿里云 ACR 需 `ALIYUN_USERNAME`、`ALIYUN_TOKEN`；腾讯云 TCR 需 `TENCENT_USERNAME`、`TENCENT_TOKEN`；华为云 SWR/HCR 按模板需要配置。
- 原生发布：`BUILD_EXTRA=true`（可选，启用 loongarch64/riscv64 外挂构建）、`CARGO_REGISTRY_TOKEN`（可选，发布 crates.io）。

## 检查核对清单

1. 是否已逐项询问用户并仅在确认后创建对应 workflow，未确认类别不创建。
2. 是否按项目类型选择了正确的 Rust release 模板（单平台 Linux / 跨平台 CLI / 桌面 / workspace / 矩阵），未混用模板。
3. `ci.yml` 是否与项目语言一致，并按项目实际增删了桌面系统依赖、frontend/docs/java/cargo-deny 等步骤。
4. `docs.yml` 是否仅在启用文档站点后创建，且能构建并部署到选定渠道；`/llms.txt` 如已启用是否随站点部署。
5. `docker-dev.yml` / `docker-release.yml` 是否仅在启用 Docker 后创建，镜像构建是否引用 `docker/Dockerfile` 与 `docker/docker-bake.hcl`。
6. release 工作流是否只启用一个；`release.yml` 与 `release-extra.yml` 是否成对；workspace 项目是否已替换 `APP` / `APP_PATH`；桌面项目是否替换 `APP_NAME`/`BUNDLE_ID`/`APP_ICON` 并按框架补充系统依赖。
7. 占位符是否全部替换；可选发布渠道是否由 secrets 存在性门控；权限是否最小化。
8. 已有 workflow 是否保留；是否未自动提交或推送；YAML 是否通过语法解析。
