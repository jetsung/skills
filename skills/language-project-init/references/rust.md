# Rust 项目初始化规范

适用于 Rust crate 与可执行项目的 `Cargo.toml`。下方所有项目名、域名、仓库地址、维护者与版本均来自示例项目，**必须替换为当前项目的真实信息**。

## [package] 必备字段

`[package]` 段必须包含以下十个字段：

| 字段 | 含义与取值要求 |
| --- | --- |
| `name` | crate 名称，小写字母/数字/连字符，与项目目录名一致 |
| `version` | 遵循 SemVer 的版本号，按项目当前阶段取值（如 `0.1.0`、`0.4.0-preview.1`） |
| `edition` | 使用的 Rust edition，新项目默认 `2024` |
| `description` | 一句话说明项目用途，避免“A Rust project”类空泛描述 |
| `license` | SPDX 许可证标识（如 `Apache-2.0`、`MIT`），须与仓库 LICENSE 一致 |
| `homepage` | 项目主页或文档入口 URL |
| `repository` | 源码仓库 URL |
| `readme` | README 文件名，通常为 `README.md`，须与仓库文件对应 |
| `keywords` | 3–5 个检索关键词数组 |
| `categories` | crates.io 标准分类数组（如 `command-line-utilities`、`development-tools`） |

### 示例（替换为真实项目信息）

```toml
[package]
name = "xskill"
version = "0.4.0-preview.1"
edition = "2024"
description = "A skills management tool for discovering, installing, and managing reusable agent skill packs."
license = "Apache-2.0"
homepage = "https://xskill.gcli.cn"
repository = "https://github.com/jetsung/xskill"
readme = "README.md"
keywords = ["skills", "agent", "cli", "skill-pack", "management"]
categories = ["command-line-utilities"]
```

示例中的 `xskill`、`https://xskill.gcli.cn`、`https://github.com/jetsung/xskill` 等均为占位示意，禁止直接保留到其他项目。

## 桌面环境 deb/rpm 打包配置

若项目是桌面环境应用（需要发布 deb/rpm 包），`Cargo.toml` 必须同时添加 `[package.metadata.deb]` 与 `[package.metadata.generate-rpm]`，各自包含 `maintainer` 与 `assets`。

- `deb` 的 `assets` 为数组的数组：`["源路径", "目标路径", "权限"]`。
- `generate-rpm` 的 `assets` 为对象数组：`{ source = "...", dest = "...", mode = "..." }`。
- 可执行文件权限为 `755`，desktop 文件与图标等资源权限为 `644`。
- 安装布局分两种：命令行工具使用 `/usr/bin/<name>`；桌面应用使用 `/opt/<app>/<name>`。

### 布局一：/usr/bin（命令行工具）

```toml
[package.metadata.deb]
maintainer = "Jetsung Chan <i@jetsung.com>"
assets = [
    ["target/release/xskill", "usr/bin/xskill", "755"],
]

[package.metadata.generate-rpm]
maintainer = "Jetsung Chan <i@jetsung.com>"
assets = [
    { source = "target/release/xskill", dest = "/usr/bin/xskill", mode = "755" },
]
```

注意 deb 的 `assets` 目标路径不带前导 `/`（相对根目录），rpm 的 `dest` 带前导 `/`。

### 布局二：/opt/<app>（桌面应用）

包含维护脚本、desktop 文件与 hicolor 图标时：

```toml
[package.metadata.deb]
maintainer = "Jetsung Chan <i@jetsung.com>"
# 维护脚本目录（postrm：卸载后清理 /opt/<app> 空目录，cargo-deb 自动 chmod 755）
maintainer-scripts = "assets/debian"
assets = [
    ["target/release/quota-watch", "opt/quota-watch/quota-watch", "755"],
    ["assets/linux/quota-watch.desktop", "usr/share/applications/quota-watch.desktop", "644"],
    ["assets/icons/quota-watch.svg", "usr/share/icons/hicolor/scalable/apps/quota-watch.svg", "644"],
    ["assets/icons/quota-watch-256.png", "usr/share/icons/hicolor/256x256/apps/quota-watch.png", "644"],
]

[package.metadata.generate-rpm]
maintainer = "Jetsung Chan <i@jetsung.com>"
assets = [
    { source = "target/release/quota-watch", dest = "/opt/quota-watch/quota-watch", mode = "755" },
    { source = "assets/linux/quota-watch.desktop", dest = "/usr/share/applications/quota-watch.desktop", mode = "644" },
    { source = "assets/icons/quota-watch.svg", dest = "/usr/share/icons/hicolor/scalable/apps/quota-watch.svg", mode = "644" },
    { source = "assets/icons/quota-watch-256.png", dest = "/usr/share/icons/hicolor/256x256/apps/quota-watch.png", mode = "644" },
]
```

- `maintainer-scripts = "assets/debian"` 仅在需要维护脚本时添加；对应目录放置 `postrm`（卸载后清理 `/opt/<app>` 空目录）等脚本，cargo-deb 会处理权限。
- desktop 文件安装到 `/usr/share/applications/`，SVG 图标安装到 `/usr/share/icons/hicolor/scalable/apps/`，位图图标按尺寸安装在 `/usr/share/icons/hicolor/<尺寸>x<尺寸>/apps/`。
- deb 与 rpm 的 `assets` 必须覆盖同一组文件（可执行文件、desktop 文件、图标），保持两种包内容一致。

## prek.toml 配置（Rust）

Rust 项目须包含上述通用 `builtin` 钩子，并追加 shellcheck（存在 shell 脚本时）与本地 cargo 钩子。参考配置（来自 `quota-watch/prek.toml`）：

```toml
[[repos]]
repo = "builtin"
hooks = [
  { id = "trailing-whitespace" },
  { id = "end-of-file-fixer" },
  { id = "check-added-large-files" },
  { id = "check-merge-conflict" },
  { id = "check-toml" },
  { id = "check-yaml" },
  { id = "check-json" },
  { id = "mixed-line-ending" },
  { id = "check-case-conflict" },
  { id = "detect-private-key" },
]

[[repos]]
repo = "https://github.com/koalaman/shellcheck-precommit"
rev = "v0.11.0"
hooks = [
  { id = "shellcheck" },
]

[[repos]]
repo = "local"
hooks = [
    { id = "cargo-test", name = "cargo test", entry = "cargo test", language = "system", pass_filenames = false },
    { id = "cargo-clippy", name = "cargo clippy", entry = "cargo clippy --all-targets -- -D warnings", language = "system", pass_filenames = false },
    { id = "cargo-fmt", name = "cargo fmt", entry = "cargo fmt", language = "system", pass_filenames = false },
    { id = "cargo-doc", name = "cargo doc", entry = "cargo doc --no-deps", language = "system", pass_filenames = false },
    { id = "cargo-publish", name = "cargo publish", entry = "cargo publish --dry-run --registry crates-io --allow-dirty", language = "system", pass_filenames = false },
]
```

- 项目不含 shell 脚本时可省略 shellcheck 仓库。
- cargo 钩子均为 `language = "system"`、`pass_filenames = false`，分别执行测试、clippy 严格检查、格式化、文档构建与发布预检。
- 已有 `prek.toml` 时仅补缺失钩子，保留现有配置。

## .gitignore 配置（Rust）

Rust 项目的仓库根 `.gitignore` 须包含以下基础忽略条目（参考 `mirgit` 与 `unidns` 项目）：

```gitignore
/target
/.env
/data
/site
__pycache__/
*.py[cod]
.venv/
```

- `/target`：Rust 构建产物目录。
- `/.env`：本地开发环境变量文件（由 direnv 配置加载）。
- `/data`、`/site`：运行时数据与文档站构建产物目录。
- `__pycache__/`、`*.py[cod]`、`.venv/`：辅助脚本的 Python 缓存与虚拟环境。

若项目包含前端，按需补充（参考 `mirgit`）：

```gitignore
**/node_modules/
**/dist/
frontend/.astro/
```

已有 `.gitignore` 仅追加缺失条目，不删除、不重排原有规则。

## justfile 任务（Rust）

Rust 项目的 `justfile` 在通用基础模板之外，须提供与 `prek.toml` 钩子对齐的本地任务：

```just
# 默认：列出全部任务
default:
    @just --list

# 自动修复 Rust 代码格式
fmt:
    cargo fmt --all

# 全量检查：格式检查 + clippy + 测试
check:
    cargo fmt --all -- --check
    cargo clippy --all-targets -- -D warnings
    cargo test
```

- workspace 项目可在对应命令加 `--workspace`（如 `cargo clippy --workspace --all-targets -- -D warnings`）。
- `check` 覆盖通用模板中的 `check`，不重复定义两个 `check` 任务；`prek.toml` 中的 `cargo-test` / `cargo-clippy` / `cargo-fmt` 保持一致。
- 已有 `justfile` 时仅补缺失任务，保留已有任务与注释。

## 非桌面项目

普通命令行工具或库若明确不需要 deb/rpm 发布，不强制添加 `[package.metadata.deb]` 与 `[package.metadata.generate-rpm]`；用户要求发布桌面安装包时再补充。

## GitHub Actions 模板选择（按项目类型）

Rust 工作流模板位于 `assets/ci/rust/`，由 AI 按项目类型选择并裁剪，不要全量复制（选择策略与踩坑详见 `references/ci-scaffold.md`）：

| 项目场景 | CI 模板 | 发布模板 | 关键适配 |
| --- | --- | --- | --- |
| 仅 Linux 单平台 CLI/服务 | `ci.yml` | `release-linux-only.yml` | 仅构建 Linux x86_64，无 macOS/Windows/arm64 矩阵；需要 deb/rpm 时取消模板注释步骤 |
| 跨平台 CLI（标准） | `ci.yml` | `release.yml` + `release-extra.yml`（需 loongarch64/riscv64 时） | 替换 `APP` 为真实包名；三平台 + Linux gnu/musl + deb/rpm |
| 跨平台 CLI（矩阵加速） | `ci.yml` | `release-matrix.yml` | 仅 Linux 双原生 runner 矩阵 + macOS/Windows |
| Cargo workspace 子目录二进制 | `ci.yml` | `release-workspace.yml` | 替换 `APP`、`APP_PATH`；遵循 workspace 打包踩坑 |
| 桌面软件（GUI） | `ci.yml`（补 Linux GUI 系统依赖） | `release-desktop.yml` | 替换 `APP`、`APP_NAME`、`BUNDLE_ID`、`APP_ICON`；Linux 只产 gnu 的 deb/rpm/tar.xz，macOS 产 Universal .app（ad-hoc 签名），Windows 产 zip；按框架补系统依赖 |
| Web 服务 | `ci.yml` | 通常不需要原生发布（用 Docker 工作流） | 需要裸机分发时再选单平台或跨平台模板 |
| 多方言 ORM | `ci.yml` + `ci-integration-dialect.yml` | 按上述交付类型选一个 | 修改测试文件名与连接串 env 变量名 |

- 一个项目只启用一个 release 工作流；`release-extra.yml` 必须与 `release.yml` 成对复制。
- 桌面项目不要套用 CLI 跨平台模板（GUI 依赖系统库，不构建 musl）；单平台项目不要为了“齐全”添加 macOS/Windows job。
- `ci.yml` 为精简基线（fmt/clippy/build/test）；前端、文档、cargo-deny、Java 测试依赖、桌面系统依赖等均按项目实际增删。

## 检查核对清单

检查或补全 `Cargo.toml` 时逐项核对：

1. `[package]` 是否存在且包含全部十个必备字段（name、version、edition、description、license、homepage、repository、readme、keywords、categories）。
2. 字段值是否为项目真实信息而非示例占位值；缺失的真实信息是否已向用户确认。
3. 桌面项目是否同时包含 `[package.metadata.deb]` 与 `[package.metadata.generate-rpm]`，且都含 `maintainer` 与 `assets`。
4. deb `assets` 是否为三元组数组且目标路径无前导 `/`；rpm `assets` 是否为对象数组且 `dest` 带前导 `/`。
5. 可执行文件权限是否为 `755`，desktop 与图标是否为 `644`；desktop 路径是否在 `usr/share/applications/`，图标是否在 `usr/share/icons/hicolor/` 对应目录。
6. 若采用 `/opt/<app>` 布局且需要卸载清理，是否设置 `maintainer-scripts = "assets/debian"` 并提供对应脚本。
7. 写入时是否保留原有 `[dependencies]`、自定义段与注释。
8. 仓库根目录是否存在 `prek.toml`，是否包含通用 `builtin` 钩子、Rust 本地 cargo 钩子及按需的 shellcheck 钩子；现有额外钩子是否保留。
9. 仓库根目录 `.gitignore` 是否包含 `/target`、`/.env`、`/data`、`/site`、`__pycache__/`、`*.py[cod]`、`.venv/`；前端项目按需条目是否补充；已有规则是否保留。
10. 仓库根目录 `justfile` 是否包含 `default`、`fmt`、`check` 任务且 `check` 与 `prek.toml` 的 cargo 钩子一致；已有任务是否保留。
11. 若生成 GitHub Actions：是否按项目类型选择了正确的 CI/发布模板（单平台 Linux / 跨平台 CLI / 桌面 / workspace），替换全部 `APP` 等占位符并删除不适用的平台 job；桌面项目是否补充系统依赖与 `APP_NAME`/`BUNDLE_ID`/`APP_ICON`。
