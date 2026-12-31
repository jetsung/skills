# Skills 集合

通用的 AI 编程助手 Skills 集合，适用于支持 Skills 的 AI 工具或自定义 Agent 框架。

## 目录
- [项目简介](#项目简介)
- [Skills 列表](#skills-列表)
  - [atomgit-web-token](#atomgit-web-token)
  - [atuin](#atuin)
  - [flarum-publish](#flarum-publish)
  - [git-commit-me](#git-commit-me)
  - [google-rust-styleguide](#google-rust-styleguide)
  - [huawei-deveco-studio-fetch](#huawei-deveco-studio-fetch)
  - [incremental-translate](#incremental-translate)
  - [incremental-translation](#incremental-translation)
  - [just](#just)
  - [komodo](#komodo)
  - [language-project-init](#language-project-init)
  - [model-channel-sync](#model-channel-sync)
  - [model-update](#model-update)
  - [navi](#navi)
  - [nginx-site](#nginx-site)
  - [stalwart-deploy](#stalwart-deploy)
  - [update-gh-action-version](#update-gh-action-version)
- [安装](#安装)
- [添加新 Skill](#添加新-skill)
- [许可证](#许可证)

## 项目简介

本项目收录了日常开发中常用的 Agent Skills，每个 Skill 包含一份 `SKILL.md`（描述触发条件与使用规范）以及可选的辅助脚本。AI 助手加载后可根据指令自动执行对应任务。

## Skills 列表

### atomgit-web-token

> 获取 atomgit.com 网页登录态中的 `GITCODE_ACCESS_TOKEN`，并可通过 MirGit MCP 刷新 AtomGit 平台账号的网页令牌。

- **触发场景**：获取/复制/刷新 atomgit 令牌、`GITCODE_ACCESS_TOKEN`；把网页令牌同步到 MirGit 的 AtomGit 账号
- **路径**：`skills/atomgit-web-token/`
- **依赖**：sctl MCP（daemon 与 ScriptCat 扩展在线，无需配对 sctl Browser）、MirGit MCP；脚本从 gist 地址安装，不存本地副本

**特性：**

- 三步流程：连接 sctl MCP 并安装/复用后台脚本 → `scripts_run` 触发运行并从 `GM_log` 读取密钥 → MirGit MCP `list_platforms` 核对账号、用户二次确认后 `update_platform` 同步 `web_token`
- 令牌为 JWT（HS512），payload 的 `sub` 用于核对 MirGit 平台账号是否同一人；约 24 小时有效
- 写入 MirGit 前强制二次确认；完整密钥属凭据，仅在用户明确要求时输出，不落仓库、不写日志
- 明确区分 ScriptCat 实例（`scripts_*` 可用）与 sctl Browser（`NO_BROWSER_CONNECTED` 属正常），不误引导安装

---

### atuin

> 安装、配置、使用与排障 Atuin —— 用 SQLite 数据库替换 shell 内置历史的工具（记录 cwd、退出码、耗时、主机与会话），支持端到端加密同步与常驻 daemon。

- **触发场景**：安装 Atuin、配置 shell 插件、注册/登录/同步账号、导入旧历史、搜索/过滤/删除历史、调整 `config.toml` 或快捷键、排除敏感命令、安装 AI agent hooks（claude-code / codex / opencode / pi）、编写 `.atuin/skills`、自建同步服务、运行 `atuin doctor`
- **路径**：`skills/atuin/`
- **依赖**：任意 POSIX shell；文档基于 Atuin >= 18.18；`cargo`/`gh` 仅自建服务时需要

**特性：**

- 覆盖完整使用路径：安装 → shell 集成 → 账号与同步 → 历史管理 → 配置调优
- 按需加载 `references/`（cli / config / daemon / agent-hooks / excluding / mcp / self-hosting）
- 含 AI agent hooks 与 `.atuin/skills` 集成指引

**用法：**

```bash
# 安装后挂到 shell（zsh 示例）
eval "$(atuin init zsh)"

# 搜索历史 / 同步
atuin search "关键词"
atuin sync

# 体检排障
atuin doctor
```

---

### git-commit-me

> 生成符合 [Conventional Commits](https://www.conventionalcommits.org/) 规范的 git 提交信息，描述部分使用简体中文。

- **触发场景**：提交代码、生成 commit message
- **路径**：`skills/git-commit-me/`

**特性：**

- 自动分析暂存区变更（`git diff --staged`）
- 根据变更类型选择合适的 commit type（`feat`、`fix`、`docs`、`refactor` 等）
- 多个功能修改时自动使用列表形式描述
- 禁止添加 `Co-Authored-By` 尾行
- 仅执行本地 commit，不会推送到远程仓库

**示例输出：**

```
feat(utils): 添加常用工具函数
- 添加日期格式化函数
- 添加字符串截断函数
- 添加深拷贝函数
```

---

### flarum-publish

> 发布文章（主题）到 Flarum 论坛：通过 REST API 创建讨论，支持按名称匹配标签；也可将 GitHub 项目链接整理为中文论坛文章后发布。

- **触发场景**：发布/投稿文章到 Flarum 论坛、同步内容到论坛、把 GitHub 项目整理成论坛文章、转存图片到论坛图床；文章发布后以关键词（如「整理教程」）触发教程回帖
- **路径**：`skills/flarum-publish/`
- **依赖**：`uv`（`uv run --script` 自动装 `requests`）；图片压缩可选 `oxipng`/`rimage`/`resvg`；环境变量 `FLARUM_URL`、`FLARUM_TOKEN`（可选 `FLARUM_USER_ID`）

**特性：**

- 脚本内联声明依赖（PEP 723），`uv run --script` 直接运行，无需手动建 venv
- 支持两种认证方式：API Key（`Token <key>; userId=<id>`）与 Access Token（`/api/token` 换取）
- 标签按名称或 slug 自动匹配 ID，二级标签自动补全父级，匹配失败时列出可用标签
- 正文支持 Markdown，通过 JSON:API 规范的 `POST /api/discussions` 创建
- 提供 GitHub 项目 → 中文文章工作流（`docs/github-article.md`）与文章模板（`examples/demo.md`）
- 可选「项目教程回帖」：用户以关键词触发后整理为基础使用教程，经确认用 `scripts/reply.py` 回帖到原文下（agent 不主动触发）
- 发布前须经用户确认，发布成功后返回讨论链接

**用法：**

```bash
# 基本用法（无标签）
uv run --script skills/flarum-publish/scripts/publish.py "标题" /path/to/article.md

# 带标签（名称或 ID，多个用逗号分隔）
uv run --script skills/flarum-publish/scripts/publish.py "标题" /path/to/article.md "55,57,21"

# 正文从 stdin 读入
cat article.md | uv run --script skills/flarum-publish/scripts/publish.py "标题" -
```

**一句话安装提示词：**

```
从 https://github.com/jetsung/skills 安装 flarum-publish SKILL（skills/flarum-publish），并按 references/image-compression.md 用 fx4.cn 短链安装图片压缩工具 oxipng、rimage、resvg。
```

---

### google-rust-styleguide

> 按 Google Rust 风格指南（[rustguide](https://google.github.io/styleguide/rustguide.html)）编写、修改与评审 Rust 代码：覆盖代码组织、导入规则、所有权与 API 设计、类型与 trait、命名、文档注释、unsafe 与实现细节。

- **触发场景**：编写/修改/重构 Rust 代码、评审 Rust PR/diff、设计 Rust API、配置 rustfmt/clippy、讨论 Rust 风格分歧
- **路径**：`skills/google-rust-styleguide/`
- **依赖**：无外部依赖（纯指令型 skill）

**特性：**

- `SKILL.md` 提供核心原则、规则速览与评审对照清单
- 六个主题参考文件按需加载：code-organization / ownership-and-apis / types-and-traits / naming-and-docs / language-features / implementation-concerns
- 区分库代码与应用代码的 API 设计规则强度；含 rustfmt 推荐配置与 `#[rustfmt::skip]` 使用边界

---

### huawei-deveco-studio-fetch

> 提取华为 DevEco Studio / Command Line Tools 的下载地址与 SHA-256 校验值。不真正下载文件，仅读取响应头 `x-amz-content-sha256`。

- **触发场景**：从华为开发者联盟下载中心获取 DevEco Studio / Command Line Tools 的签名下载链接与校验和
- **路径**：`skills/huawei-deveco-studio-fetch/`
- **依赖**：`chrome-devtools` MCP（浏览器需以真正 headless 模式运行）

**特性：**

- 按「最新版本」页卡片顺序提取 DevEco Studio Release/Beta（Mac x86）与 Command Line Tools Release/Beta（Linux x86）的下载地址与 SHA-256
- 通过触发下载请求读取响应头获取哈希，文件不落盘
- 结果回显并保存至 `/tmp/deveco.txt`

---

### incremental-translate

> 对中文文档项目做「段落级增量翻译」：只提取源文档相对上次提交的变更段落交给内置 LLM 翻译，未改动部分复用已有译文，并自动清理已删除文档对应的中文译文。

- **触发场景**：上游文档小幅更新（尤其 changelog 等超大文件）时避免整篇重翻、节省 token
- **路径**：`skills/incremental-translate/`
- **依赖**：内置 LLM（本工具）、git；不依赖第三方翻译工具

**特性：**

- 通过环境变量（`PROJECT_ROOT`、`DOCS_DIR`、`ZH_DIR`、`BASE_REF`）适配任意项目，零配置自动探测常见目录
- 提供 `sync-source.sh` / `prepare.sh` / `apply.sh` 三阶段工作流
- 自动清理上游已删除文档对应的中文译文

---

### incremental-translation

> 通用中文文档项目的增量更新与 AI 翻译工作流：拉取上游最新文档、对比改动、生成待翻译列表并执行增量翻译。

- **触发场景**：基于 `deploy.sh` 约定的文档项目需要整体增量更新与翻译
- **路径**：`skills/incremental-translation/`
- **依赖**：项目根目录的 `deploy.sh`（约定 `UPSTREAM_URL`、`BRANCH` 等环境变量）、`aitr` CLI 工具

**特性：**

- 不绑定特定项目，通过环境变量适配任意文档仓库，同一 skill 可复用于多个项目
- 一键完成「拉取上游 → 清理已删除文档 → 识别新增/修改文件 → 增量翻译」
- 翻译环节可配合 `incremental-translate` skill 进一步节省 token

---

### language-project-init

> 按编程语言规范初始化或检查项目清单文件：首版覆盖 Rust 项目 `Cargo.toml` 必备元数据字段，以及桌面环境 deb/rpm 打包配置。

- **触发场景**：初始化 Rust 项目、新建项目并配置 `Cargo.toml`、检查项目清单规范、补全 `Cargo.toml` 元数据、添加 deb/rpm 打包配置、添加/检查 `prek.toml`
- **路径**：`skills/language-project-init/`
- **依赖**：无外部依赖（纯指令型 skill）

**特性：**

- `SKILL.md` 承载语言识别、只读检查、信息确认与最小化补全流程，按语言索引 `references/`
- `references/rust.md` 定义 `[package]` 十个必备字段与完整示例（需替换为真实项目信息）
- 桌面项目提供 `[package.metadata.deb]` 与 `[package.metadata.generate-rpm]` 的 `/usr/bin` 与 `/opt/<app>` 两种布局示例，含 `maintainer-scripts`、desktop 文件与 hicolor 图标约定
- 所有项目要求仓库根目录包含 `prek.toml`（pre-commit 替代工具），统一 `builtin` 通用钩子；Rust 参考提供 shellcheck 与本地 cargo 钩子完整示例
- 支持后续按“新增 `references/<语言>.md` + 登记索引”的方式扩展新语言

---

### model-channel-sync

> 管理 AI 模型渠道配置：①提取真正可用的免费/零价模型；②以 pi 等平台配置为基准，将渠道、模型、APIKEY 同步到多个 agent 工具的配置文件。

- **触发场景**：查询渠道免费模型、测试模型可用性、把模型/密钥同步到 pi、omp、opencode、mimocode、kilo CLI、dsh、zcode、qoder、codebuddy、dbx、atomcode 等工具
- **路径**：`skills/model-channel-sync/`
- **依赖**：`curl`、`python3`（含 PyYAML）、目标渠道的 `baseUrl` 与 `apiKey`；dbx 同步另需 `uv`（临时注入 secretstorage + cryptography）

**特性：**

- 支持 openrouter、kilo、opencode、newapi、nvidia、atomgit 等所有 OpenAI 兼容渠道
- 「抓取 → 筛选（按价格=0 / free 标签 / 关键词）→ 连通性实测 → 剔除不可用」完整闭环
- 按各工具配置文件结构（pi / omp / opencode / mimocode / kilo CLI / dsh / zcode / qoder / codebuddy / dbx / atomcode）分别匹配渠道、合并模型、更新密钥并写回校验
- `pi_cache.py` 统一缓存与渠道两段式实测（端点探测 + chat 实测，429 视为可用），同步脚本只读缓存不重复探测
- 渠道密钥轮换 `update-channel-key.py`：把写死明文平台的 `apiKey` 更新为环境变量现值，密钥不回显、自动备份与断言校验
- 全平台对齐校验 `verify_alignment.py`：以 pi 为基准核对各平台渠道集合与模型列表

---

### model-update

> 从上游渠道获取模型列表并新增/更新到目标 AI 平台配置：读取 `<CHANNEL>_BASE_URL` 与 `<CHANNEL>_API_KEY`，请求 OpenAI 兼容 `/models`，缓存到 `~/.cache/models/<渠道>.jsonc`，由 AI 依据目标平台格式生成字段映射，再按模型 id 幂等合并、备份并校验写入。

- **触发场景**：「添加/更新 <渠道> 渠道到 <平台>」「把 XX 渠道的模型更新到 pi」「给 pi 加 XX 渠道」或要求从上游渠道同步模型到某平台
- **路径**：`skills/model-update/`
- **依赖**：`python3`、能访问上游渠道 `/models` 接口的网络；`<CHANNEL>_BASE_URL` / `<CHANNEL>_API_KEY` 环境变量

**特性：**

- 目标平台格式是转换权威，字段映射由 AI 依据语义生成；脚本只负责确定性的抓取、缓存与批量复制
- `references/` 收录各目标平台配置格式（写入前按需渐进加载）与渠道 API 参数 schema
- 完整闭环：环境变量检查 → `/models` 抓取 → 源缓存 → 可用性实测（429 可用/404 生图判定）→ AI 映射 → 备份合并 → 写后验证

**用法：**

```bash
# 抓取上游模型并实测可用性
python3 skills/model-update/scripts/fetch_models.py
python3 skills/model-update/scripts/test_models.py

# 按映射批量转换后合并写入目标平台
python3 skills/model-update/scripts/apply_mapping.py
```

---

### navi

> 创建和管理 navi 交互式 cheatsheet（.cheat/.cheat.md）：支持变量 `<var>`、动态候选 `$ var:`、依赖继承 `@`、多行 snippet 与 fzf 选项定制。

- **触发场景**：创建、修改、验证、分享 cheatsheet；为 CLI/工具生成可交互命令模板
- **路径**：`skills/navi/`
- **依赖**：`python3`（校验）；`navi` + `fzf`/`skim`（预览/交互）

**特性：**

- 完整 cheatsheet 语法（`%` tags / `#` 描述 / `$` 变量 / `@` 继承 / `;` 元注释 / Markdown 代码块）与 `src/parser.rs` 解析规则对齐
- `scripts/validate.py` 校验：tags/描述/命令完整性、`<var>` 与 `$` 一致性（含 `@` 继承）、`---` 选项合法性、续行与 Markdown 块闭合、重复去重
- 按需加载 `references/`（syntax / variables / paths / examples）与 `assets/templates/` 模板

**用法：**

```bash
# 从模板新建
cp skills/navi/assets/templates/basic.cheat /tmp/my.cheat
# 编辑后校验
python3 skills/navi/scripts/validate.py /tmp/my.cheat
# 预览（需 navi）
navi --path "/tmp" --query "关键词"
```

---

### just

> `just` 命令运行器：基于 `justfile` 管理项目级配方（recipes），支持参数、依赖、导入/模块、环境与 dotenv、shell/shebang/script 及完整 CLI。

- **触发场景**：编写或执行 `justfile`、管理配方与依赖、配置 shell/环境变量、使用模块与导入、查询 `just` CLI/设置/属性/函数
- **路径**：`skills/just/`
- **依赖**：`just` 二进制（`cargo install just` 等）；`python3`（仅更新文档时）

**特性：**

- `SKILL.md` 精简指令 + 按需加载 `references/`（syntax / expressions / execution / organization / cli-and-settings）
- 去噪后的上游快照 `references/raw.md`（保留更新 URL），配合 `scripts/update.py` 一键刷新（直连 → GitHub API → `https://filetas.asfd.cn` 代理，`IS_CHINA=1` 自动走代理）
- 覆盖配方、参数、依赖、属性、设置、函数、缓存、信号、格式化等完整能力

**用法：**

```bash
# 列出/执行配方
just --list
just <recipe> [args]

# 格式化
just --fmt

# 更新上游文档快照
python3 skills/just/scripts/update.py --check
python3 skills/just/scripts/update.py
```

---

### komodo

> 通过已安装的 `km`（Komodo CLI）管理 Komodo 平台：资源查询、部署与生命周期操作、构建/仓库/Procedure/Action/Sync 执行、配置更新、容器与终端、数据库与密钥工具，以及 OpenAPI 兜底。

- **触发场景**：Komodo 平台管理、`km` 命令、查看/部署/重启 stack 或 deployment、查看服务器与容器、更新资源配置与变量、运行 procedure/action、数据库备份、连接服务器或容器终端
- **路径**：`skills/komodo/`
- **依赖**：`km`（komodo-cli 2.4.x，可用 `curl -L fx4.cn/komo | bash` 安装）；可用的 Komodo Core 凭据（环境变量 `KOMODO_CLI_HOST`、`KOMODO_CLI_KEY`、`KOMODO_CLI_SECRET`，或 `komodo.cli.toml` profile）；交互终端需要 TTY

**特性：**

- `SKILL.md` 精简主流程 + 按需加载 `references/`（cli / resources / config-and-auth / api-fallback）
- 以 `km` 为优先入口，覆盖查询过滤、execute 全量操作与批量变体、serde_qs 配置更新、容器/终端、database/key/encryption-key/create 工具
- `km` 未覆盖的 variables/users/tags/alerts 等提供 Core HTTP API 兜底与端点目录（依据 OpenAPI 2.4.0 与 Rust 实体定义）
- 安全分级（只读/状态变更/破坏性）、Passing Secrets（stdin/`file:`）与凭据脱敏规则

**用法：**

```bash
# 安装 km 并配置环境变量（必需）
curl -L fx4.cn/komo | bash
export KOMODO_CLI_HOST=https://komodo.example.com
export KOMODO_CLI_KEY=K-xxxx
export KOMODO_CLI_SECRET=S-xxxx

km ls stacks -d
km x deploy-stack my-stack
km update stack my-stack "auto_pull=true&branch=main"
km inspect my-container -s prod-1 -u
```

**示例教程：拉取最新镜像并重新部署服务**

```bash
# 1. 查看 Komodo 服务列表，确认目标 stack（示例：mirgit）
km ls stacks
km ls stacks --name mirgit --format json

# 2. 拉取 mirgit stack 的最新镜像（docker compose pull）
km execute -y pull-stack mirgit

# 3. 重新部署服务（用新镜像重建容器）
km execute -y deploy-stack mirgit

# 4. 验证状态
km ls stacks --name mirgit
km container --container mirgit
```

> 以上命令均需先配置 `KOMODO_CLI_HOST`、`KOMODO_CLI_KEY`、`KOMODO_CLI_SECRET`；如已安装 `km` 可直接执行。

---

### nginx-site

> 管理 Nginx 站点配置的增删改查：新增站点（反向代理/静态目录/PHP/路径前缀路由）、查询站点列表与详情、修改 upstream/证书/日志、删除站点、Docker 容器后端 IP 同步、`nginx -t` 校验与 reload。

- **触发场景**：nginx 站点、反代配置、upstream、conf.d、新增/删除/修改站点、ssl 证书配置、acme 证书
- **路径**：`skills/nginx-site/`
- **依赖**：`nginx`；Docker 容器后端时需要 `docker`

**特性：**

- 环境检测优先：每次会话先确认站点目录、include 方式、upstream 定义位置等布局约定，再按本环境约定操作
- 三类站点模板（HTTPS 反代含 WebSocket / 静态 / PHP fastcgi）与路径前缀路由变体
- 配套脚本 `scripts/nginx-upstream.sh`：从 Docker 容器实时读取 IP 维护 upstream（`add` / `ip` / `list` / `sync`），`sync` 可检测容器重建后的 IP 漂移
- 本机 /etc/nginx 布局与初始化脚本用法见 `references/local-environment.md`

**用法：**

```bash
# 查容器 IP 并追加 upstream（已存在则跳过，自动 nginx -t）
skills/nginx-site/scripts/nginx-upstream.sh add <容器名> <upstream名> <端口> [-n <网络>]

# 校验 upstreams.conf 与容器 IP 是否漂移
skills/nginx-site/scripts/nginx-upstream.sh sync
```

---

### stalwart-deploy

> 快速部署 Stalwart 邮件服务器（Docker Compose + nginx 反代 + DNS + 证书 + 账户）并管理运行中的部署：bootstrap 初始化、TLS 证书安装、Cloudflare DNS 记录写入、邮箱账户创建与端到端收发验证。

- **触发场景**：部署邮件服务器、stalwart、邮件服务搭建、JMAP 服务器、自建邮箱、SMTP/IMAP 服务、邮件服务器收发异常排查
- **路径**：`skills/stalwart-deploy/`
- **依赖**：Docker Engine + Compose 插件；nginx（反代）；`curl` + `python3`（JMAP API）；Cloudflare API token（自动 DNS，可选）

**特性：**

- 五个阶段全自动：容器启动与 bootstrap → nginx 反代 → TLS 证书（File 引用，私钥不经过 API）→ DNS 记录（MX/SPF/DKIM/DMARC/SRV/CAA）→ 账户与验证
- 六个子命令：`interactive` / `deploy` / `status` / `add-user` / `send-test` / `destroy`
- 实测 gotchas 内置：反代 clientIpSource 必改、587/143/110 默认无监听器需手动添加并重启、监听器变更不动态生效等
- 详细 API 操作按需加载：`references/jmap-api.md`（方法速查、587 监听器、多域名登录修复）、`references/cloudflare-dns.md`（记录格式与权限）

**用法：**

```bash
# 交互式引导部署
bash skills/stalwart-deploy/scripts/stalwart-deploy.sh interactive

# 全参数一步部署
bash skills/stalwart-deploy/scripts/stalwart-deploy.sh deploy \
  --hostname mail.example.com --domain example.com --public-ip 1.2.3.4 \
  --cert /path/fullchain.pem --key /path/privkey.pem \
  --cf-token <token> --cf-zone-id <zone-id>

# 检查部署状态 / 创建账户 / 测试收发
bash skills/stalwart-deploy/scripts/stalwart-deploy.sh status
bash skills/stalwart-deploy/scripts/stalwart-deploy.sh add-user <用户名> <域名> <密码>
```

---

### update-gh-action-version

> 自动更新 GitHub Actions 工作流文件中使用的 Action 版本，替换为具体的版本 tag（仓库无任何 tag 时使用最新 commit id）。

- **触发场景**：需要更新或升级 workflow 中的 action 版本
- **路径**：`skills/update-gh-action-version/`
- **依赖**：`curl`、GNU `sed`/`sort`、GitHub API 访问（可设置 `GITHUB_TOKEN` 提高速率限制）

**用法：**

```bash
# 更新 .github/workflows 下所有 Action 版本
skills/update-gh-action-version/scripts/update_action.sh

# 更新指定目录下的所有 Action 版本
skills/update-gh-action-version/scripts/update_action.sh .test/test/

# 仅更新指定 Action（如 actions/checkout）的版本
skills/update-gh-action-version/scripts/update_action.sh .test/test/ actions/checkout
```

**工作原理：**

1. 扫描目标目录下的 `.yml` / `.yaml` 文件，跨文件去重收集 action，避免重复请求 API
2. 通过 GitHub API 按序解析最新版本：最新 release tag → 最新 tag（无 release 时按版本排序）→ 最新 commit id（仓库无 tag 时）
3. 使用 `sed` 将版本引用替换为具体版本 tag 或完整 40 位 commit SHA
4. 已有完整 commit SHA 与分支引用（如 `@main`）保持不动，不被误替换

---

## 安装

```bash
git clone https://github.com/jetsung/skills.git
```

将本仓库放置在 AI 助手可识别的 skills 目录中即可。具体路径请参考对应 AI 工具的 Skills 文档。

## 添加新 Skill

遵循 [Agent Skills](https://agentskills.io/) 官方规范（详见 [AGENTS.md](AGENTS.md) 的「SKILL 规范」一节），在 `skills/` 目录下创建新的 skill 文件夹：

```
skills/skill-name/
├── SKILL.md          # 必须：YAML frontmatter + Markdown 正文
├── references/       # 可选：按需加载的详细文档
├── scripts/          # 可选：辅助脚本
└── assets/           # 可选：模板与静态资源
```

`SKILL.md` 头部需包含 YAML frontmatter：

```yaml
---
name: skill-name        # 小写字母/数字/连字符，与目录名一致，≤64 字符
description: 简要描述 skill 的功能与使用场景（≤1024 字符）
metadata:
  version: "1.0.0"
---
```

正文建议不超过 500 行，详细内容拆分到 `references/` 等目录按需加载。

提交前运行校验：

```bash
# 官方规范校验（单个 skill）
uvx --from skills-ref agentskills validate ./skills/skill-name

# frontmatter 严格校验（全部 skill）
uv run --with pyyaml python scripts/validate-frontmatter.py
```

## 许可证

[Apache License 2.0](LICENSE) © 2026 [Jetsung Chan](mailto:i@jetsung.com)

## 仓库镜像

[MyCode](https://git.jetsung.com/jetsung/skills) ● [AtomGit](https://atomgit.com/jetsung/skills) ● [GitHub](https://github.com/jetsung/skills)
