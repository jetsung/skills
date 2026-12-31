---
name: language-project-init
description: >-
  按编程语言规范初始化或检查项目清单文件：首版覆盖 Rust 项目 Cargo.toml 必备
  [package] 元数据字段，以及桌面环境 deb/rpm 打包配置（[package.metadata.deb]、
  [package.metadata.generate-rpm]）。当用户说「初始化 Rust 项目」「新建项目并配置
  Cargo.toml」「检查项目清单规范」「补全 Cargo.toml 元数据」「添加 deb/rpm 打包配置」
  「添加/检查 prek.toml」时使用。
license: Apache-2.0
metadata:
  version: "1.1.0"
---

# 编程语言项目初始化规范

按编程语言规范初始化新项目或检查已有项目的清单文件，确保必备元数据完整、跨项目一致，并为桌面应用补齐 deb/rpm 打包配置。

## 何时使用

- 初始化新的编程语言项目（首版支持 Rust）
- 检查已有项目的清单文件是否符合初始化规范
- 补全 `Cargo.toml` 缺失的 `[package]` 元数据或桌面打包元数据
- 为项目添加或检查 `prek.toml`（prek 是 pre-commit 的替代工具）
- 用户要求"初始化项目规范""补全项目清单字段""添加 deb/rpm 打包配置""添加 prek.toml"

## 语言与参考文件索引

| 语言 | 清单文件 | 附加配置 | 规范参考 |
| --- | --- | --- | --- |
| Rust | `Cargo.toml` | `prek.toml` | `references/rust.md` |

各项目均需包含 `prek.toml`，通用基础配置见下方「prek.toml」节，语言专属钩子见对应参考文件。

识别到目标语言后，**先读取对应参考文件**再执行检查或生成。只有已登记的语言才使用本技能规范；遇到未支持的语言时说明当前支持范围并询问是否继续通用初始化。

## 工作流程

1. **识别语言与项目目录**
   - 从用户请求中的语言名，或项目目录中已有的清单文件（如 `Cargo.toml`）判断目标语言。
   - 无法识别语言或项目目录时，先向用户确认，不要套用错误语言的规范。
2. **加载规范**：读取 `references/<语言>.md`，取得必备字段表、完整示例与打包配置约定。
3. **检查 prek.toml**：按「prek.toml」节与对应语言参考核对基线钩子与语言钩子是否齐全。
4. **确定模式**
   - **检查模式**（用户要求"检查/校验/是否符合规范"）：只读扫描现有清单，列出缺失或不符合规范的字段；不修改文件。
   - **初始化/补全模式**（用户要求"初始化/新建/补全"）：读取现有清单（无则从规范示例骨架开始），比对必备字段与打包配置缺口。
5. **收集真实信息**
   - 每个字段的值必须反映当前项目真实信息；禁止照抄参考文件中的项目名、域名、仓库地址、许可证或维护者。
   - 缺失且无法从项目推断的信息（如 `homepage`、`repository`、`maintainer`）必须逐项列出请用户提供；用户明确接受后才可使用可识别的占位值，并在结果中注明需替换。
   - 是否属于桌面环境（需要 deb/rpm 打包）需向用户确认；非桌面项目不强制添加打包元数据。
6. **展示变更并写入**
   - 写入前向用户展示将新增或修改的字段内容。
   - 仅做最小化文本修改：保留已有 `[dependencies]`、自定义段、注释与字段顺序；不得删除无关配置；不自动执行 git 提交或推送。
7. **复查**：写入后重新读取清单与 `prek.toml`，确认必备字段完整且其余配置未被破坏。

## prek.toml（所有项目必备）

所有项目均须在仓库根目录包含 `prek.toml`（prek 用于替代 pre-commit）。基础配置使用 `builtin` 仓库声明以下通用钩子，缺项需补齐；项目已有额外钩子或仓库时保留并合并，不覆盖：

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
```

语言专属钩子（如 Rust 的 cargo 检查、Shell 的 shellcheck）按对应 `references/<语言>.md` 追加。已有 `prek.toml` 只做缺失项补全，不删除或重排用户现有配置。

## 通用规则

- 清单字段为语义性元数据，必须由用户确认真实取值，不用脚本臆造。
- 只读检查不改文件；写入需经用户确认。
- 不承担构建、发布流水线编排或 CI 配置的生成。

## 扩展新语言

新增语言支持时只需两步，通用流程无需修改：

1. 新建 `references/<语言>.md`，参照 `references/rust.md` 的结构写明清单文件、必备字段表、完整示例、可选打包配置与核对清单。
2. 在本文件「语言与参考文件索引」表格中登记该语言的清单文件与参考文件路径。
