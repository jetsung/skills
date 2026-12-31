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

## 非桌面项目

普通命令行工具或库若明确不需要 deb/rpm 发布，不强制添加 `[package.metadata.deb]` 与 `[package.metadata.generate-rpm]`；用户要求发布桌面安装包时再补充。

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
