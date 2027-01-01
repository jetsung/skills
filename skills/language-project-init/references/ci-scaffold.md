# CI / 发布工作流模板选择与使用规范

本文件约束 AI 在为目标项目挑选、裁剪并写入 `.github/workflows/` 时的判断。模板全部位于 skill 内 `assets/ci/`，由 AI 直接读取、按项目真实信息替换占位符并写入目标项目，不使用交互式脚手架脚本。

## 1. 先判型，再选模板

拿到一个项目，**先判断项目类型与交付产物**，再决定使用哪些模板；不要默认全量复制。

| 项目类型 | 核心交付物 | 必选 | 可选 / 注意 | 参考实例 |
|---|---|---|---|---|
| CLI 工具（跨平台） | 多平台二进制、deb/rpm、tar.xz/zip | `ci.yml` + `release.yml`（或 `release-matrix.yml`） | `docs/`、`publish-crates` 段、`release-linux-prerelease.yml`、`release-extra.yml` | acmecast |
| CLI / 服务（单平台） | 仅 Linux x86_64 二进制（可选 deb/rpm） | `ci.yml` + `release-linux-only.yml` | `docs/`、`docker/` | 仅 Linux 部署的服务 |
| Web 服务 | 容器镜像（多 registry） | `ci.yml` + `assets/ci/docker/` 全套 | `docs/`、`ci-integration-dialect.yml`（多方言项目）；需要裸机分发时再加 Linux/跨平台 release | unidns |
| 桌面软件 | 平台安装包（deb/rpm、.app、zip） | `ci.yml`（Linux 需系统依赖）+ `release-desktop.yml` | `docs/`、`docker/`（按需） | quota-watch |
| 库（library） | crates.io / npm 等注册表发布 | `ci.yml` + 语言对应 publish 工作流（如 release 模板的 `publish-crates` job） | — | — |

判定依据（按优先级）：项目 README 的自我描述 > 代码入口（`main` 起 HTTP 服务 = webserver；TUI/参数驱动 = CLI；GUI 框架 = desktop；仅有 lib.rs = library）> 用户明确说明。**不要给单平台项目强行生成 macOS/Windows 矩阵，也不要给桌面项目套 CLI 的 musl/跨平台 CLI 模板。**

## 2. Rust 模板选择

### 2.1 CI（质量闸门）

| 场景 | 模板 | 说明 |
|---|---|---|
| 所有 Rust 项目 | `assets/ci/rust/ci.yml` | 精简基线：fmt、clippy `-D warnings`、build、test；按项目增删，不默认携带 frontend/docs/java/cargo-deny |
| 多方言 ORM（sea-orm 等） | `assets/ci/rust/ci-integration-dialect.yml` | SQLite/MySQL/PostgreSQL service containers 并行验证；`APP` 替换为真实包名；依赖 ci.yml 的 build job；手动改测试文件名（`dialect_equivalence`）与连接串 env 变量名 |

按项目实际情况为 `ci.yml` 增补（不要无条件保留）：
- 桌面/GUI 项目：在 Ubuntu job 安装框架所需系统依赖（如 `pkg-config`、`libfontconfig1-dev`、`libfreetype-dev`、`libxkbcommon-dev`、`libxkbcommon-x11-dev`；Tauri 另需 webkit2gtk/gtk 等）。
- 含前端：另加 frontend job；维护 Zensical 文档站：另加 docs job；测试依赖 Java：再加 setup-java 步骤。
- 需要依赖合规：另加 cargo-deny job（先提供 `deny.toml`，固定 `cargo-deny` 版本如 `0.22.3`，勿浮动安装）。

### 2.2 发布（release）模板

| 场景 | 模板 | 说明 |
|---|---|---|
| 仅 Linux 单平台（x86_64） | `release-linux-only.yml` | 最小发布：仅 Linux x86_64 二进制 tar.xz（deb/rpm 步骤按注释可选）；无 macOS/Windows/多架构矩阵 |
| 跨平台 CLI（完整矩阵） | `release.yml` | Linux x86_64/aarch64 × gnu/musl + macOS/Windows 双架构 + deb/rpm + checksums；loongarch64/riscv64 由 `release-extra.yml` 外挂（`BUILD_EXTRA=true`） |
| 跨平台 CLI（加速矩阵） | `release-matrix.yml` | Linux x86_64/aarch64 原生 runner 矩阵并发 + macOS + Windows，含 cache/校验和 |
| 桌面软件 | `release-desktop.yml` | Linux gnu deb/rpm/tar.xz（GUI 不构建 musl）+ macOS Universal .app（ad-hoc 签名）+ Windows zip；替换 `APP`、`APP_NAME`、`BUNDLE_ID`、`APP_ICON` 并按框架补充系统依赖 |
| Cargo workspace 且二进制在子目录 | `release-workspace.yml` | 已内置 workspace 三坑修复（见 §4）；替换 `APP` 与 `APP_PATH`（包在仓库根写 `.`） |
| Linux 全架构构建验证（不发布） | `release-linux-prerelease.yml` | alpha/preview 标签验证「原生 + zig 交叉」全部目标可编译，含 smoke test 与 report 汇总，不创建 Release |
| 补齐 loongarch64/riscv64 | `release-extra.yml` | 必须与 `release.yml` **成对**复制为 `.github/workflows/release-extra.yml`，否则主流程 `build-extra` job 因引用缺失失败 |

**一个项目只启用一个 release 工作流**（`release-linux-prerelease.yml` 可与正式发布并存，标签范围互不干扰）。多个 release 工作流并存时同一 tag 会重复创建 Release 与资产。

## 3. Python / 其它模板

| 项目 | 模板 | 目标路径 |
|---|---|---|
| Python CI | `assets/ci/python/ci.yml` | `.github/workflows/ci.yml`（uv sync + ruff check/format + pytest） |
| 文档站工作流 | `assets/ci/docs/docs.yml` + `assets/ci/docs/zensical.toml` | `.github/workflows/docs.yml` + `zensical.toml`；同时确保 `.gitignore` 含 `/site/` |
| Docker 资源 | `assets/ci/docker/` | 见 `references/docker.md` |

复制模板并写入目标项目时：保留模板头部注释中与项目相关的说明；把 `APP`、`ORG`、`REPO`、`myapp`、`__APP_*` 等占位符替换为项目真实信息；删除项目不需要的平台 job、步骤与可选发布渠道；不改模板中已验证的发布不可逆约束与缓存策略。

占位符替换对照（人工/AI 替换，无脚本）：

| 占位符 | 出现位置 | 替换为 |
|---|---|---|
| `APP` | release*.yml 的 `-p`、二进制名、产物名；ci-integration-dialect.yml 的 `cargo test -p` | 真实包名/二进制名（用 `cargo metadata --no-deps` 确认，不一定等于仓库名） |
| `APP_NAME` / `BUNDLE_ID` / `APP_ICON` | `release-desktop.yml` | 应用显示名 / macOS Bundle ID / PNG 图标路径 |
| `APP_PATH` | `release-workspace.yml` | crate 子目录（如 `crates/APP`），包在仓库根写 `.` |
| `ORG` / `REPO` | docker-release.yml、compose.yaml、zensical.toml、readme-deploy.md | 组织名 / 项目名 |
| `myapp` | `assets/ci/docker/rust.1.Dockerfile`、`rust.1.CN.Dockerfile`、`python.2.Dockerfile` | 项目名/二进制名 |
| `__APP_NAME__`、`__APP_IMAGE__`、`__APP_CONTAINER__`、`__APP_HOST__` | `assets/ci/docker/compose.yaml` | 服务/容器/主机名与 `ghcr.io/ORG/REPO` |

## 4. AI 必须遵守的约束（实战踩坑）

以下均来自真实构建失败，处理 CI 问题时先对照排查：

1. **`-p` 的包名必须真实存在**。不要用仓库/目录名想当然写包名（会得到 `package ID specification 'xxx' did not match any packages`，三平台同时失败）；先用 `cargo metadata --no-deps` 确认包名与二进制名。
2. **workspace + 子目录打包**：`cargo deb` 必须在 crate 子目录执行；`cargo generate-rpm` 的 assets 路径相对 Cargo.toml 目录解析，须设 `CARGO_TARGET_DIR="$GITHUB_WORKSPACE/target"` 指回 workspace 根的 `target/`，否则报 `Asset file not found`。
3. **deb/rpm 元数据段位置**：`[package.metadata.deb]` 与 `[package.metadata.generate-rpm]` 必须放在 `[package]` 段所在清单（二进制 crate 的 Cargo.toml），且 `[package]` 下必须有 `description`。
4. **镜像 tag 无 `v` 前缀**：`v0.1.0` 产出的 tag 是 `0.1.0` + `latest`，验证镜像用 `:0.1.0` 而不是 `:v0.1.0`。
5. **构建缓存**：release 模板带 `actions/cache`（registry + target，按 Cargo.lock 哈希）；交叉编译耗时较长，勿随意删缓存步骤。
6. **发布不可逆**：release 工作流 `concurrency.cancel-in-progress` 必须为 `false`；补发用 `workflow_dispatch` 的 `tag_name` 输入，不要删除重建 tag。
7. **macOS runner 偶发取消**：job 在整数时间点被 cancelled 且 steps 为空时属基础设施问题，用 `gh api -X POST repos/<org>/<repo>/actions/jobs/<job_id>/rerun` 单独重跑。
8. **cargo-deny 版本必须固定**（模板固定 0.22.3），浮动安装会让 CI 行为随上游发版漂移；升级时显式改版本并核对 deny.toml。
9. **deny.toml 豁免会随依赖树演进失效**：修复漏洞/升级依赖后清理不再命中的 ignore 条目，避免 `advisory-not-detected` 残留。
10. **桌面软件约束**：Linux 桌面构建不产 musl；macOS Sequoia 15.1+ 需要 `.app` 至少 ad-hoc 签名（`codesign --force --sign -`）；Windows GUI 子系统需保持无控制台窗口（按需在 CI 断言 PE Subsystem==2）；`release-desktop.yml` 的 `APP_ICON` 不存在时会跳过 .icns 生成，按实际图标路径调整。
11. **桌面与单平台按需选模板**：桌面项目不要复制 CLI 的 `release.yml`/`release-matrix.yml`；仅 Linux 项目用 `release-linux-only.yml`，不要为了“齐全”添加 macOS/Windows job。

## 5. 产物验证清单

生成或修改工作流后按需验证：

1. 所有 workflow YAML 可被解析（`python3 -c "import yaml; yaml.safe_load(open('<file>'))"`）。
2. workflow 各 job 结论全绿；
3. `gh release view <tag>` 列出资产：linux/macos tar.xz、windows zip、deb、rpm、SHA256SUMS.txt（按所选模板）；
4. 镜像：GHCR/Docker Hub API 查 tag 存在；本地 `docker inspect` 并运行一次无害子命令；
5. 下载 1 个 tar.xz/zip 列目录，确认包内二进制名与文档一致。

## 6. 模板目录速查

| 路径 | 内容 |
|---|---|
| `assets/ci/rust/` | Rust CI（`ci.yml`、`ci-integration-dialect.yml`）与发布模板（`release.yml`、`release-matrix.yml`、`release-linux-only.yml`、`release-desktop.yml`、`release-workspace.yml`、`release-linux-prerelease.yml`、`release-extra.yml`） |
| `assets/ci/python/` | Python CI 模板（`ci.yml`） |
| `assets/ci/docker/` | Dockerfile 编译层/运行时层（含 CN 与 Python 变体）、docker-dev/release 工作流、bake、compose、readme-deploy 片段、dockerignore 模板 |
| `assets/ci/docs/` | Zensical 文档站工作流与配置 |

## 7. 修改模板的纪律

- 模板改动必须能在真实项目跑通后再入库；保持中文注释、步骤名与现有模板一致。
- 保持占位符约定（`APP`、`ORG`、`REPO`、`APP_PATH`、`myapp`、`__APP_*` 等），新增占位符须同步更新本文件与 `references/github-actions.md`、`references/docker.md`。
- 桌面 / 单平台 / 跨平台 CLI / Web 服务的模板边界保持清晰，不要用一个模板硬套所有项目类型。
- YAML 改完用 Python YAML 解析自检；项目内不生成 `__pycache__`。
