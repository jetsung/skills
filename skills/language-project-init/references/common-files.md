# 通用项目文件初始化规范

适用于所有语言项目。初始化模式创建以下文件；检查模式只读报告缺失项；已有文件一律保留、仅补缺失内容，不删除或重排用户已有配置。

| 文件 | 必要性 | 说明 |
| --- | --- | --- |
| `LICENSE` | 必备 | Apache-2.0 全文，模板见 `assets/LICENSE` |
| `justfile` | 必备 | 项目管理任务入口 |
| `.env` | 必备 | 本地开发环境变量文件，加入 `.gitignore` |
| `.envrc` | 必备 | direnv 配置，初始仅 `dotenv_if_exists` |
| `docs/`、`zensical.toml` | 可选 | 初始化时询问用户，确认后才创建 |
| `.gitignore` | 必备 | 必含 `.env` 与语言参考要求的条目 |

## LICENSE（所有项目必备）

- 仓库根创建 `LICENSE`，内容直接复制本技能 `assets/LICENSE` 模板（Apache-2.0 全文，版权行为 `Copyright 2027 Jetsung Chan <i@jetsung.com>`）。
- 版权年份固定使用 `2027`；用户明确要求其他版权人时才替换版权行，否则保持模板原样。
- 已有 `LICENSE` 不覆盖，仅在检查报告中说明现状。

## justfile（所有项目必备）

基础模板：

```just
# 默认：列出全部任务
default:
    @just --list

# 全量检查（提交前执行）
check:
    prek run --all-files
```

- `default` 固定为 `@just --list`。
- `check` 为项目检查入口。语言参考定义了语言专属检查任务时，以语言参考的 `check` 为准（不叠加 `prek run --all-files`）；未定义时使用上面的 `prek run --all-files`。
- 启用文档站点时，追加以下任务：

```just
# 构建文档站点
docs-build *args:
    zensical build --clean {{ args }}

# 本地预览文档站点
docs-serve *args:
    zensical serve {{ args }}
```

- 未启用文档站点时不添加文档任务。
- 已有 `justfile` 仅追加缺失任务，保留原有任务、注释与顺序。

## direnv 文件（所有项目必备）

- `.env`：创建空文件，作为本地开发环境变量；确保 `.gitignore` 包含 `.env`（或 `/.env`）。已有 `.env` 不覆盖。
- `.envrc`：初始内容仅为 `dotenv_if_exists` 且其后保留一个空行，即文件内容精确为 `dotenv_if_exists` 后跟两个换行（`dotenv_if_exists\n\n`）。已有 `.envrc` 不覆盖，保留用户自定义内容。

## 可选文档站点

初始化流程 MUST 提示询问用户是否添加文档站点，只有用户明确确认时才创建以下内容；未确认时不创建 `docs/` 与 `zensical.toml`，也不向 `justfile` 添加文档任务。

创建内容：

- `docs/index.md`：最小首页骨架：

```markdown
# <项目名>

<一句话说明项目用途>
```

- `docs/stylesheets/extra.css`：

```css
/* 拓宽正文列：zensical/Material 默认 .md-grid 限 61rem，表格类页面过窄。 */
.md-grid {
  max-width: 75rem;
}
```

- `zensical.toml`（参考 `mirgit`/`unidns` 精简；`site_name`、`site_description`、`repo_url`、`repo_name`、`copyright` 等必须替换为项目真实信息，禁止照抄示例）：

```toml
# zensical 文档站点配置：https://zensical.org/docs/
# 文档源为 docs/，构建产物输出到 site/（已在 .gitignore 中忽略）。

[project]
site_name = "<项目名>"
site_description = "<一句话描述项目用途>"
# site_url 待文档站点有正式域名后再填，留空不影响本地构建与预览。
repo_url = "<仓库 URL>"
repo_name = "<owner>/<repo>"
edit_uri = "edit/main/docs/"
copyright = "Copyright &copy; 2027 Jetsung Chan"
extra_css = ["stylesheets/extra.css"]

nav = [
  { "首页" = "index.md" },
]

[project.theme]
language = "zh"
features = [
  "content.code.copy",
  "navigation.footer",
  "navigation.instant",
  "navigation.path",
  "navigation.top",
  "search.highlight",
]

[[project.theme.palette]]
media = "(prefers-color-scheme)"
toggle.icon = "lucide/sun-moon"
toggle.name = "切换到浅色模式"

[[project.theme.palette]]
media = "(prefers-color-scheme: light)"
scheme = "default"
toggle.icon = "lucide/sun"
toggle.name = "切换到深色模式"

[[project.theme.palette]]
media = "(prefers-color-scheme: dark)"
scheme = "slate"
toggle.icon = "lucide/moon"
toggle.name = "切换到跟随系统"

[project.markdown_extensions]
admonition = {}
attr_list = {}
def_list = {}
footnotes = {}
toc.permalink = true
pymdownx.highlight = {}
pymdownx.superfences = {}
```

`edit_uri` 中的默认分支按项目实际默认分支调整；`nav` 按实际文档页面更新。

## .gitignore 通用要求

- 所有项目确保忽略 `.env`（`.env` 或 `/.env`）。
- 启用文档站点时确保忽略 `/site`。
- 语言专属条目见对应 `references/<语言>.md`。
- 已有 `.gitignore` 仅追加缺失行，不删除、不重排原有规则。

## 检查核对清单

1. 根目录是否存在 `LICENSE`，且为 Apache-2.0 全文、版权年份为 `2027`。
2. 根目录是否存在 `justfile`，且包含 `default` 与 `check` 任务；启用文档时包含 `docs-build`、`docs-serve`。
3. 是否存在 `.env` 且 `.gitignore` 已忽略 `.env`；`.envrc` 是否为 `dotenv_if_exists` 后跟一个空行。
4. 是否已询问用户添加文档：确认时 `docs/index.md`、`docs/stylesheets/extra.css`、`zensical.toml` 存在且使用真实项目信息；未确认时不存在这些文件与文档任务。
5. `.gitignore` 是否包含通用条目与语言参考要求的条目。
6. 写入时是否保留已有文件内容与任务，仅补缺失项。
