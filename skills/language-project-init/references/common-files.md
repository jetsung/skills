# 通用项目文件初始化规范

适用于所有语言项目。初始化模式创建以下文件；检查模式只读报告缺失项；已有文件一律保留、仅补缺失内容，不删除或重排用户已有配置。

| 文件 | 必要性 | 说明 |
| --- | --- | --- |
| `LICENSE` | 必备 | Apache-2.0 全文，模板见 `assets/LICENSE` |
| `justfile` | 必备 | 项目管理任务入口 |
| `.env` | 必备 | 本地开发环境变量文件，加入 `.gitignore` |
| `.envrc` | 必备 | direnv 配置，初始仅 `dotenv_if_exists` |
| `docs/`、`zensical.toml` | 可选 | 初始化时询问用户，确认后才创建；工作流与配置模板见 `assets/ci/docs/` |
| `docs/llms.txt` 或 zensical `llmstxt` 插件配置 | 可选 | 仅 API 项目且启用文档站点时询问用户，确认后由 AI 按真实文档内容生成 |
| `docker/`（`Dockerfile`、`CN.Dockerfile`、`compose.yaml`）、根 `.dockerignore` | 可选 | 初始化时询问用户，确认后才创建 |
| `.github/workflows/` | 可选 | 初始化时逐项询问（CI、文档部署、Docker、原生发布），由 AI 按 `references/ci-scaffold.md` 选模板并适配，仅创建确认项 |
| `.gitignore` | 必备 | 必含 `.env` 与语言参考要求的条目 |

## LICENSE（所有项目必备）

- 仓库根创建 `LICENSE`，内容直接复制本技能 `assets/LICENSE` 模板（Apache-2.0 全文，版权行为 `Copyright 2027 Jetsung Chan <i@jetsung.com>`）。
- 版权年份固定使用 `2027`；用户明确要求其他版权人时才替换版权行，否则保持模板原样。
- 已有 `LICENSE` 不覆盖，仅在检查报告中说明现状。

## prek.toml（所有项目必备）

所有项目须在仓库根目录包含 `prek.toml`（prek 用于替代 pre-commit）。基础配置使用 `builtin` 仓库声明以下通用钩子，缺项需补齐；项目已有额外钩子或仓库时保留并合并，不覆盖：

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

语言专属钩子（如 Rust 的 cargo 检查、Python 的 ruff 钩子、Shell 的 shellcheck）按对应 `references/<语言>.md` 追加。已有 `prek.toml` 只做缺失项补全，不删除或重排用户现有配置。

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

## 可选 Docker 部署

初始化流程 MUST 询问用户是否添加 Docker 部署；只有用户明确确认时才创建，未确认时不创建 `docker/` 与 `.dockerignore`。完整规范、模板占位符与检查项见 `references/docker.md`，模板位于 `assets/ci/docker/`。

确认后由 AI 直接读取 `assets/ci/docker/` 模板生成并写入目标项目：

- `.github/workflows/docker-dev.yml`、`.github/workflows/docker-release.yml`
- `docker/docker-bake.hcl`、`docker/compose.yaml`、根 `.dockerignore`
- `docker/Dockerfile`：编译层（`rust.1.Dockerfile` / `python.1.Dockerfile`）+ 运行时层（`<lang>.2.Dockerfile` 或 `cc-debian13.Dockerfile`）拼接
- `docker/CN.Dockerfile`：编译层换成 `<lang>.1.CN.Dockerfile`（国内镜像源：apt 阿里云、cargo/rustup rsproxy、pip/uv 清华源），运行时层与 `Dockerfile` 一致
- 可选 `README.md`：复制 `assets/ci/docker/readme-deploy.md` 并内嵌 compose 内容

必须替换全部占位符：`myapp`、`__APP_NAME__`、`__APP_IMAGE__`、`__APP_CONTAINER__`、`__APP_HOST__`、`ORG`/`REPO` 及 `<project>`、`<port>` 等为项目真实信息；若 compose 挂载仓库根 `data/`，确保 `.gitignore` 忽略 `/data`。

## 可选文档站点

初始化流程 MUST 提示询问用户是否添加文档站点，只有用户明确确认时才创建以下内容；未确认时不创建 `docs/` 与 `zensical.toml`，也不向 `justfile` 添加文档任务。

确认后可复制 `assets/ci/docs/docs.yml` 到 `.github/workflows/docs.yml` 并下发 `zensical.toml`（模板位于 `assets/ci/docs/`，替换 `ORG`/`REPO` 占位符），同时在 `.gitignore` 追加 `/site/`；也可按下列最小骨架手动创建（两者择一，已有 `zensical.toml` 不覆盖）。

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

### 可选 llms.txt（仅 API 项目）

仅当项目为 API 项目（提供 REST API、OpenAPI、MCP 等对外接口）且已启用文档站点时，MUST 在文档站点询问之后进一步询问用户是否生成 `llms.txt`；未确认时不生成，非 API 项目不主动询问。`llms.txt` 必须随文档站点部署到站点根 `/llms.txt`（放在 `docs/` 下或由构建插件输出到站点产物，不能只放在仓库根）。

`llms.txt` 由 AI 在初始化时根据项目实际内容（README、docs 页面、OpenAPI/MCP 端点、真实路由等）生成，**不得提供或套用写死的固定模板**；内容需包含项目摘要、文档分节索引与 API 资源链接，链接与标题必须与当前项目真实文档一致。

生成前必须确认文档站点 URL（`site_url` / 入口文档地址）：域名未知时向用户询问，禁止臆造。确认后二选一：

- **AI 生成文件（默认）**：由 AI 根据项目真实文档内容生成 `docs/llms.txt` 并写入 `docs/` 目录，随 zensical 构建复制到站点根，经文档部署工作流发布为 `/llms.txt`。文档页面或 `nav` 变化时同步更新链接；不得从固定示例复制占位内容。
- **构建时自动生成（可选）**：在 `zensical.toml` 设置真实 `site_url = "https://<文档域名>"`，并添加 `[project.plugins.llmstxt]` 插件配置（参考 mirgit），构建时在站点根生成 `llms.txt` 与 `llms-full.txt`，随文档部署发布：

```toml
# AI 入口文档：构建时在站点根生成 llms.txt（分节索引）与 llms-full.txt（全文单文件），
# 页面链接基于 site_url，部署后经 /llms.txt 访问。
[project.plugins.llmstxt]
full_output = "llms-full.txt"

[project.plugins.llmstxt.sections]
"指南" = ["index.md"]
"API 参考" = ["05-api.md"]
```

采用插件自动生成时不再手写 `docs/llms.txt`；未确认生成 `llms.txt` 时不配置该插件。

## .gitignore 通用要求

- 所有项目确保忽略 `.env`（`.env` 或 `/.env`）。
- 启用文档站点时确保忽略 `/site`（docs 构建产物与插件生成的 `llms.txt` 均位于其中）。
- 启用 Docker 时，若 compose 数据卷挂载仓库根 `data/` 则确保忽略 `/data`；存在 `docker/.env` 时确保忽略。
- 语言专属条目见对应 `references/<语言>.md`。
- 已有 `.gitignore` 仅追加缺失行，不删除、不重排原有规则。

## 检查核对清单

1. 根目录是否存在 `LICENSE`，且为 Apache-2.0 全文、版权年份为 `2027`。
2. 根目录是否存在 `justfile`，且包含 `default` 与 `check` 任务；启用文档时包含 `docs-build`、`docs-serve`。
3. 是否存在 `.env` 且 `.gitignore` 已忽略 `.env`；`.envrc` 是否为 `dotenv_if_exists` 后跟一个空行。
4. 是否已询问用户添加文档：确认时 `docs/index.md`、`docs/stylesheets/extra.css`、`zensical.toml` 存在且使用真实项目信息；未确认时不存在这些文件与文档任务。
5. 若为 API 项目且已启用文档：是否询问过 `llms.txt`；确认时是否存在 `docs/llms.txt`（或 zensical `llmstxt` 插件配置与真实 `site_url`），且随文档站点部署到 `/llms.txt`；未确认时不存在相关文件与插件配置；非 API 项目不应主动生成。
6. 是否已询问用户添加 Docker：确认时 `docker/Dockerfile`、`docker/CN.Dockerfile`、`docker/compose.yaml`、根 `.dockerignore` 存在，占位符已替换，`CN.Dockerfile` 具备国内镜像源且与 `Dockerfile` 仅镜像源不同；未确认时不存在这些文件。
7. 是否已逐项询问用户添加 GitHub Actions：仅创建确认项（CI、文档部署、Docker、原生发布工作流），按项目类型选对模板（Rust 单平台/跨平台 CLI/桌面/workspace）并完成占位符替换，未确认类别不创建。
8. `.gitignore` 是否包含通用条目与语言参考要求的条目（启用 Docker 且挂载 `data/` 时含 `/data`）。
9. 写入时是否保留已有文件内容与任务，仅补缺失项。
