# Python 项目初始化规范

适用于使用 `pyproject.toml` 与 `uv` 管理依赖的 Python 项目（参考 `pypush` 与 `predeldomain`）。下方所有项目名、描述、URL、维护者、依赖与版本均来自示例，**必须替换为当前项目的真实信息**。

## pyproject.toml 必备字段

`[project]` 段必须包含以下字段：

| 字段 | 含义与取值要求 |
| --- | --- |
| `name` | 包名，使用小写字母/数字/连字符/下划线；安装名与分发名保持一致 |
| `version` | 遵循 SemVer 的版本号，按项目当前阶段取值（如 `0.1.0`、`1.0.0`） |
| `description` | 一句话说明项目用途，避免空泛描述 |
| `authors` | 维护者真实姓名与邮箱数组 |
| `dependencies` | 运行时依赖数组（无依赖时为空数组），使用 PEP 508 版本约束 |
| `readme` | README 文件名，通常为 `README.md`，须与仓库文件对应 |
| `keywords` | 3–6 个检索关键词数组 |
| `requires-python` | 最低 Python 版本约束（如 `>=3.10`），与 classifiers 列表一致 |
| `license` | 许可证标识（如 `{ text = "Apache-2.0" }`），须与仓库 `LICENSE` 一致 |
| `classifiers` | PyPI 标准分类数组，至少包含许可证、Python 3 与受支持版本条目 |

同时须包含以下配置段：

- `[project.urls]`：`Homepage`、`Documentation`、`Repository`（发布源时可加 `Download`）；无法确定的 URL 请用户确认。
- `[build-system]`：`requires = ["hatchling"]`、`build-backend = "hatchling.build"`。
- `[dependency-groups]` 的 `dev` 组：包含 `ruff` 与 `pytest`。
- `[tool.hatch.metadata]`：`allow-direct-references = true`。
- `[tool.hatch.build.targets.wheel]`：`packages = ["src/<包名>"]`，与项目 `src/` 布局对应。
- `[tool.pytest.ini_options]`：`testpaths = ["tests"]`、`filterwarnings = ["error"]`。
- `[tool.ruff]`、`[tool.ruff.format]`、`[tool.ruff.lint]`、`[tool.ruff.lint.isort]`：按下方示例配置。

### 完整示例（替换为真实项目信息）

```toml
[project]
name = "example-app"
version = "0.1.0"
description = "一句话说明项目用途"
authors = [
    { name = "Jetsung Chan", email = "i@jetsung.com" },
]
dependencies = [
    "requests>=2.31.0",
]
readme = "README.md"
keywords = ["keyword1", "keyword2", "keyword3"]
requires-python = ">=3.10"
license = { text = "Apache-2.0" }
classifiers = [
    "Development Status :: 4 - Beta",
    "Environment :: Console",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: Apache Software License",
    "Natural Language :: Chinese (Simplified)",
    "Operating System :: OS Independent",
    "Programming Language :: Python",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Programming Language :: Python :: 3 :: Only",
    "Programming Language :: Python :: Implementation :: CPython",
]

[project.urls]
Homepage = "https://example.com"
Documentation = "https://example.com/docs/"
Repository = "https://github.com/example/example-app"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[dependency-groups]
dev = [
    "ruff>=0.11.0",
    "pytest>=8.0.0",
]

[tool.hatch.metadata]
allow-direct-references = true

[tool.hatch.build.targets.wheel]
packages = ["src/example_app"]

[tool.pytest.ini_options]
testpaths = ["tests"]
filterwarnings = [
    "error",
]

[tool.ruff]
src = ["src"]
fix = true
show-fixes = true

[tool.ruff.format]
quote-style = "single"
docstring-code-format = true

[tool.ruff.lint]
select = [
    "B",  # flake8-bugbear
    "E",  # pycodestyle error
    "F",  # pyflakes
    "I",  # isort
    "UP", # pyupgrade
    "W",  # pycodestyle warning
]
ignore = ["E501"]

[tool.ruff.lint.isort]
force-single-line = true
order-by-type = false
```

### 可选配置

- `[project.scripts]`：命令行项目登记入口，例如 `example-app = "example_app:main"`（参考 `predeldomain`）。
- `[project.optional-dependencies]`：按需声明可选依赖组（如 `redis = ["redis>=5.0"]`）。
- `[tool.pytest.ini_options].markers`：存在联网集成测试等项目专属标记时补充。
- `uv.lock` 由 `uv sync` / `uv lock` 生成并纳入版本控制，不手工编辑。

## prek.toml 配置（Python）

Python 项目须包含 SKILL.md 规定的通用 `builtin` 钩子，并追加 ruff 与 pre-commit 钩子（参考 `pypush` 与 `predeldomain`）：

```toml
[[repos]]
repo = "https://github.com/astral-sh/ruff-pre-commit"
rev = "v0.11.6"
hooks = [
  { id = "ruff" },
  { id = "ruff-format" },
]

[[repos]]
repo = "https://github.com/pre-commit/pre-commit-hooks"
rev = "v5.0.0"
hooks = [
  { id = "debug-statements" },
  { id = "fix-byte-order-marker" },
]
```

- `rev` 可按项目当前工具版本调整，但同一仓库内保持固定版本。
- 已有的额外钩子或仓库保留并合并，仅补缺失项。

## .gitignore 配置（Python）

Python 项目的仓库根 `.gitignore` 须包含以下忽略条目（参考 `pypush` 与 `predeldomain`）：

```gitignore
__pycache__/
*.py[cod]
.venv/
.env
.env.*
/site
build/
dist/
*.egg-info/
.ruff_cache/
.pytest_cache/
.mypy_cache/
```

- 若项目包含前端或其他语言产物，按需追加对应条目。
- 已有 `.gitignore` 仅追加缺失条目，不删除、不重排原有规则。

## justfile 任务（Python）

Python 项目的 `justfile` 在通用基础模板之外，须提供与 `prek.toml` 对齐的本地任务（参考 `pypush` 与 `predeldomain`）：

```just
# 默认：列出全部任务
default:
    @just --list

# 安装依赖（首次使用或 uv.lock 变更后）
sync:
    uv sync

# 自动修复 lint 问题并格式化
fix:
    uv run ruff check . --fix
    uv run ruff format .

# 全量检查：lint + 格式检查 + 测试
check:
    uv run ruff check . --no-fix
    uv run ruff format --check .
    uv run pytest

# 构建发行包到 dist/
build:
    uv build
```

- `check` 覆盖通用模板中的 `check`，不重复定义两个同名任务。
- 需要严格按锁文件安装依赖时使用 `uv sync --frozen`；需要安装全部可选依赖时加 `--all-extras`。
- 项目存在联网集成测试时，可按需在 `check` 中使用 `pytest -m "not integration"` 排除。
- 文档任务（`docs-build`、`docs-serve`）仅在用户确认添加文档站点时按 `references/common-files.md` 追加。
- 已有 `justfile` 时仅补缺失任务，保留已有任务与注释。

## 检查核对清单

检查或补全 Python 项目时逐项核对：

1. `pyproject.toml` 是否存在且 `[project]` 包含全部十个必备字段（name、version、description、authors、dependencies、readme、keywords、requires-python、license、classifiers）。
2. 字段值是否为项目真实信息而非示例占位值；缺失的真实信息是否已向用户确认。
3. `license` 与 `LICENSE` 文件是否一致（默认 Apache-2.0）；`requires-python` 与 classifiers 的最低/最高 Python 版本是否一致。
4. `[project.urls]` 是否包含 Homepage、Documentation、Repository（或已确认的占位策略）。
5. 是否包含 `[build-system]` 的 hatchling 配置、`[dependency-groups].dev`、`[tool.hatch.build.targets.wheel]` 的 `packages = ["src/<包名>"]`。
6. `[tool.pytest.ini_options]` 与 `[tool.ruff]` 相关配置是否按示例齐全。
7. 项目为 CLI 工具时是否按需配置 `[project.scripts]` 入口。
8. 仓库根 `.gitignore` 是否包含 `__pycache__/`、`*.py[cod]`、`.venv/`、`.env`、`/site`、`.ruff_cache/`、`.pytest_cache/`、`build/`、`dist/`、`*.egg-info/` 等条目；已有规则是否保留。
9. 仓库根 `prek.toml` 是否包含通用 `builtin` 钩子、ruff 钩子与 pre-commit-hooks 钩子；已有额外钩子是否保留。
10. 仓库根 `justfile` 是否包含 `default`、`sync`、`fix`、`check`、`build` 任务（启用文档时含文档任务），且 `check` 与 `prek.toml` 的 ruff 配置一致；已有任务是否保留。
11. 写入时是否保留原有 `[project]` 其他字段、依赖、自定义段与注释。
