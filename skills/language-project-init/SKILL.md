---
name: language-project-init
description: 初始化或检查编程语言项目的清单文件与通用项目文件（LICENSE、justfile、direnv 环境文件）。支持 Rust（Cargo.toml 元数据、deb/rpm 打包配置）与 Python（pyproject.toml、uv/ruff/pytest 配置）项目，以及 prek.toml、.gitignore 与 justfile 规则；内置 CI/发布/Docker/文档模板库，由 AI 按项目类型选择并优化，可按需可选初始化文档站点（zensical.toml + docs/，API 项目由 AI 生成部署到文档站点的 llms.txt）、Docker（含 CN.Dockerfile）、GitHub Actions（CI/方言集成/原生发布，Rust 区分单平台/跨平台 CLI/桌面软件/Docker/文档部署）。当用户要求「初始化 Rust 项目」「初始化 Python 项目」「新建项目并配置 Cargo.toml/pyproject.toml」「检查项目清单规范」「补全项目元数据」「添加 deb/rpm 打包配置」「添加/检查 prek.toml」「初始化项目通用文件/许可证/justfile/direnv」「添加文档站点」「生成 llms.txt」「添加 Docker 部署/CN.Dockerfile」「添加 GitHub Actions/CI 工作流」「初始化 CI/发布流水线」「优化 Rust GitHub Actions（单平台/桌面）」时使用本技能。
license: Apache-2.0
metadata:
  version: "1.6.0"
---

# 编程语言项目初始化规范

按编程语言规范初始化新项目或检查已有项目的清单文件与通用项目文件，确保必备元数据与跨项目配置文件完整一致；支持 Rust 与 Python 项目，并按需为 Rust 桌面应用补齐 deb/rpm 打包配置。

## 何时使用

- 初始化新的编程语言项目（支持 Rust、Python）
- 检查已有项目的清单文件及通用项目文件是否符合初始化规范
- 补全 `Cargo.toml` 缺失的 `[package]` 元数据或桌面打包元数据，或补齐 `pyproject.toml` 的 `[project]` 元数据、uv/ruff/pytest 配置
- 为项目添加或检查 `prek.toml`（prek 是 pre-commit 的替代工具）
- 创建或检查通用项目文件：`LICENSE`、`justfile`、`.env`/`.envrc`、`.gitignore`，以及可选 `docs/`/`zensical.toml`/`llms.txt`、`docker/`/`.dockerignore`、`.github/workflows/`
- 按项目类型从模板库选择并适配 CI/发布/Docker/文档工作流（Rust 区分单平台无跨平台需求、跨平台 CLI、桌面软件等场景）
- 用户要求"初始化项目规范""补全项目清单字段""添加 deb/rpm 打包配置""添加 prek.toml""初始化项目通用文件""添加文档站点""生成 llms.txt""添加 Docker 部署""添加 GitHub Actions""初始化 CI/发布流水线""优化 Rust 发布工作流"

## 参考文件索引（按需加载）

所有相对路径均以本 skill 目录为根。每次初始化/检查必读 [references/common-files.md](references/common-files.md)，其余按场景加载：

| 文件 | 内容 | 何时加载 |
| --- | --- | --- |
| [references/common-files.md](references/common-files.md) | 通用文件（LICENSE、prek.toml、justfile、.env/.envrc、.gitignore）与可选增强总则 | 每次初始化/检查必读 |
| [references/rust.md](references/rust.md) | Rust `Cargo.toml` 元数据、deb/rpm 打包、语言专属配置、Rust Actions 选型 | 目标语言为 Rust |
| [references/python.md](references/python.md) | Python `pyproject.toml`、uv/ruff/pytest 与语言专属配置 | 目标语言为 Python |
| [references/github-actions.md](references/github-actions.md) | GitHub Actions 产物映射、通用约定、Secrets 与检查清单 | 需要 CI/文档/Docker/发布工作流 |
| [references/ci-scaffold.md](references/ci-scaffold.md) | 项目类型判定、工作流模板选择、占位符对照与实战踩坑 | 选择、裁剪或编写工作流模板 |
| [references/docker.md](references/docker.md) | Docker 部署文件（Dockerfile/CN.Dockerfile/compose/bake）规范 | 用户确认添加 Docker 部署 |

可选增强（均须用户逐项确认后创建，不默认生成）：文档站点与 API 项目 `llms.txt`（见 [references/common-files.md](references/common-files.md)）、Docker 部署（见 [references/docker.md](references/docker.md)）、GitHub Actions/发布流水线（见 [references/github-actions.md](references/github-actions.md) 与 [references/ci-scaffold.md](references/ci-scaffold.md)）。

模板与静态资源位于 `assets/`：`assets/LICENSE`、`assets/ci/{rust,python,docker,docs}/`。各项目均需包含 `prek.toml`、`LICENSE`、`justfile`、`.env` 与 `.envrc`；语言专属钩子、justfile 任务与忽略条目见对应语言参考。只有已登记语言才使用本技能规范；遇到未支持的语言时说明支持范围并询问是否继续通用初始化。

## 工作流程

1. **识别语言与项目目录**
   - 从用户请求中的语言名，或项目目录中已有的清单文件（如 `Cargo.toml`、`pyproject.toml`）判断目标语言。
   - 无法识别语言或项目目录时，先向用户确认，不要套用错误语言的规范。
2. **加载规范**：按上方「参考文件索引」读取 `references/common-files.md` 与对应语言参考，取得必备字段表、完整示例、打包配置与通用文件约定；涉及可选增强时按索引加载对应参考文件。
3. **检查 prek.toml**：按「prek.toml」节与对应语言参考核对基线钩子与语言钩子是否齐全。
4. **检查通用项目文件**：按 `references/common-files.md` 核对 `LICENSE`、`justfile`、`.env`/`.envrc` 与 `.gitignore`；缺失时在初始化/补全模式补齐（`LICENSE` 直接复制 `assets/LICENSE` 模板），检查模式仅报告。
5. **询问可选增强并按项目类型适配模板**（仅初始化/补全模式，逐项确认，未确认不创建）：
   - **先判型再选模板**：按 `references/ci-scaffold.md` 判断项目类型（单平台 CLI/服务、跨平台 CLI、Web 服务、桌面软件、库），不要默认全量下发；模板由 AI 直接从 `assets/ci/` 读取、替换占位符并按项目裁剪后写入。
   - **文档站点**：询问是否添加 `docs/` 与 `zensical.toml`；确认后按 `references/common-files.md` 创建最小骨架并添加文档任务（工作流与配置模板见 `assets/ci/docs/`）。文档站点初始化的用户提示中，若项目是 API 项目（提供 REST API / OpenAPI / MCP 等），同时询问是否生成 `llms.txt`（需要文档站点域名，由 AI 根据项目实际文档内容生成，不套用固定模板，随文档站点部署到 `/llms.txt`），确认后按规范生成。
   - **Docker 部署**：询问是否添加容器化文件；确认后按 `references/docker.md` 用 `assets/ci/docker/` 模板生成 `docker/Dockerfile`、`docker/CN.Dockerfile`、`docker/compose.yaml`、`docker/docker-bake.hcl` 与根 `.dockerignore`。
   - **GitHub Actions / 发布流水线**：询问是否需要 CI、方言集成测试、文档部署、Docker 镜像构建/发布、原生二进制发布（可多选）；Rust 项目必须按类型选择：仅 Linux 单平台用 `release-linux-only.yml`，跨平台 CLI 用 `release.yml`/`release-matrix.yml`，桌面软件用 `release-desktop.yml`（不套用 CLI 模板），workspace 子目录用 `release-workspace.yml`；按 `references/ci-scaffold.md` 与 `references/github-actions.md` 裁剪 job、替换占位符并校验 YAML。
6. **确定模式**
   - **检查模式**（用户要求"检查/校验/是否符合规范"）：只读扫描现有清单与通用文件，列出缺失或不符合规范的内容；不修改文件。
   - **初始化/补全模式**（用户要求"初始化/新建/补全"）：读取现有清单（无则从规范示例骨架开始），比对必备字段、打包配置与通用文件缺口。
7. **收集真实信息**
   - 每个字段的值必须反映当前项目真实信息；禁止照抄参考文件中的项目名、域名、仓库地址、许可证或维护者。
   - 缺失且无法从项目推断的信息（如 `homepage`、`repository`、`maintainer`、文档站点域名、端口与环境变量）必须逐项列出请用户提供；用户明确接受后才可使用可识别的占位值，并在结果中注明需替换。
   - Rust 项目是否属于桌面环境（需要 deb/rpm 打包）需向用户确认；非桌面项目不强制添加打包元数据。
   - `llms.txt` 链接依赖文档站点 URL：域名未知时必须先向用户确认入口文档 URL 再生成，禁止臆造域名。
8. **展示变更并写入**
   - 写入前向用户展示将新增或修改的文件与内容。
   - 仅做最小化修改：保留已有 `[dependencies]`、自定义段、注释、字段顺序及已有通用文件内容；不得删除无关配置；不自动执行 git 提交或推送。
   - 复制模板后必须替换模板占位符，不得保留示例项目名、域名、端口或仓库地址。
9. **复查**：写入后重新读取清单、`prek.toml` 与通用文件，确认必备项完整且其余配置未被破坏。

## prek.toml（所有项目必备）

所有项目须在仓库根目录包含 `prek.toml`，基础配置使用 `builtin` 仓库通用钩子；完整模板见 [references/common-files.md](references/common-files.md)，语言专属钩子见对应语言参考。已有配置只补缺失项，不删除或重排。

## 通用规则

- 清单字段为语义性元数据，必须由用户确认真实取值，不用脚本臆造。
- 通用项目文件（`LICENSE`、`justfile`、`.env`/`.envrc`、可选 `docs/`/`zensical.toml`/`llms.txt`、`docker/`/`.dockerignore`、`.github/workflows/`）按 `references/common-files.md` 与对应可选参考创建或补全；已有文件不覆盖。
- 文档站点、`llms.txt`、Docker 部署与 GitHub Actions/发布流水线均为可选项，必须提示用户逐项确认后才创建；未确认时不创建对应文件、工作流或 justfile 任务。
- 模板全部位于 skill 内 `assets/ci/`（离线可用），由 AI 直接读取并适配写入目标项目；不依赖交互脚本，执行后必须核对写入结果与占位符替换。
- 只读检查不改文件；写入需经用户确认。
- 模板中的占位符（`<项目名>`、`<bin>`、`<port>`、`<owner>`、`APP`、`APP_PATH`、`APP_NAME`、`BUNDLE_ID`、`APP_ICON`、`ORG`、`REPO`、`myapp`、`__APP_*` 等）必须替换为项目真实信息；所有示例包名、连接串变量名与不需要的平台 job 必须按项目实际裁剪。

## 扩展新语言

新增语言支持时按以下步骤扩展，通用流程无需修改：

1. 新建 `references/<语言>.md`，参照 [references/rust.md](references/rust.md) 的结构写明清单文件、必备字段表、完整示例、可选打包配置、语言专属配置与核对清单。
2. 在本文件「参考文件索引」表格中登记该语言参考文件与加载条件。
3. 如需支持该语言的工作流/Docker 模板，将 CI/release 模板放入 `assets/ci/<语言>/`（如 `ci.yml`），Docker 模板放入 `assets/ci/docker/<语言>.1.Dockerfile`（及 `CN` 变体、可选 `<语言>.2.Dockerfile` 运行时层），并在 `references/ci-scaffold.md` 登记选型。
