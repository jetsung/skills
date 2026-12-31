---
name: komodo
description: 通过已安装的 km CLI 管理 Komodo 平台（构建与部署系统），覆盖资源查询、部署/启动/停止/重启/销毁、构建与仓库操作、配置更新、容器与终端、数据库与密钥备份以及 OpenAPI 兜底。当用户提到 Komodo、km、Komodo Core、部署/重启 stack 或 deployment、查看服务器与容器、更新资源配置、运行 procedure/action、数据库备份或连接 Komodo 终端时使用。
license: GPL-3.0-or-later
compatibility: 需要已安装的 km（komodo-cli 2.4.x）与可用的 Komodo Core 凭据（API key/secret 或 signing key）；交互式终端需要 TTY。
metadata:
  version: "1.0.0"
  upstream: https://github.com/moghtech/komodo
  docs: https://komo.do/docs/ecosystem/cli
---

# Komodo 平台管理

通过 `km`（Komodo CLI，komodo-cli 2.4.x）管理 Komodo 平台资源。官方文档：<https://komo.do/docs/ecosystem/cli>；API 定义参考 `komodo.json`（OpenAPI 3.1，2.4.0）与 `komodo/client/core/rs`。

## 参考索引（按需加载）

| 文件 | 内容 |
| --- | --- |
| [references/cli.md](references/cli.md) | 全部 `km` 子命令、参数、别名与示例（查询、执行、更新、容器终端、密钥、数据库） |
| [references/resources.md](references/resources.md) | 各资源实体配置字段、`km update` 更新串示例、字段核对来源 |
| [references/config-and-auth.md](references/config-and-auth.md) | 安装方式、配置发现与 profile、环境变量、两种认证、Passing Secrets、排障与脱敏 |
| [references/api-fallback.md](references/api-fallback.md) | Core HTTP API 协议、请求示例、variables/users/tags/alerts 等兜底操作、端点目录摘要 |
| 官方 CLI 文档 | <https://komo.do/docs/ecosystem/cli> |

只在需要时读取对应 reference；执行不熟悉的子命令或更新字段前先查阅。

## 前置检查

1. 确认命令可用：`km --version`。缺失时按 [config-and-auth.md](references/config-and-auth.md) 的安装方式引导用户（Linux 脚本 / Homebrew / 容器镜像 / Core 容器内置）。
2. 检查连接与配置：`km config`（默认脱敏）与 `km core-info`。无凭据时 `core-info` 会报缺少 `cli_key/cli_secret` 或 `cli_signing_key`。
3. 凭据不足时停止操作，向用户索取 host 与凭据（建议通过环境变量或 `file:` 路径提供）；禁止猜测、禁止把凭据写入仓库/日志/回复。
4. 切换环境用 `km -p <profile> ...`；临时覆盖用 `KOMODO_CLI_*` 环境变量或命令行运行时参数（`-a/--host`、`-k/--key`、`-s/--secret`、`--signing-key`）。不修改用户全局配置文件。

认证摘要（详见 [config-and-auth.md](references/config-and-auth.md)）：
- 配置优先级：CLI 参数 > 环境变量 > 配置文件。
- 认证方式：API key + secret（`KOMODO_CLI_KEY` / `KOMODO_CLI_SECRET` 或 `X-Api-Key` / `X-Api-Secret`）或 signing key（`KOMODO_CLI_SIGNING_KEY` 或 `file:` 路径），signing key 优先。
- 敏感值（密码、secret 变量、webhook secret、数据库密码/URI、私钥）只允许通过配置、stdin（`-`）或 `file:` 传入，不得作为普通命令行值。

## 核心工作流

```text
确认 km 与连接 → 只读查询/定位资源 → 评估操作级别 → 必要时确认 → 执行 → 验证结果
```

1. **查询/定位**：优先 `km list <resource> [filters] --format json`、`km container`、`km inspect`。列表默认排除 templates、只显示正常资源，必要时加 `--all` / `--down` / `--tag` / `--name` / `--page`。
2. **确认目标**：核对资源名称/ID、所属 Server/Swarm，以及本次操作影响范围。模式匹配/批量命令先列出匹配结果。
3. **按级别处理确认**（见下方安全规则）。
4. **执行**：单资源操作用对应 `km execute` / `km update` / `km create` 命令；`km` 未覆盖的资源走 HTTP API（[api-fallback.md](references/api-fallback.md)）。
5. **验证**：执行后重新查询资源状态/JSON，或查看 `km list` 中对应 Update；更新配置后核对字段已生效。报告实际结果，失败时附错误信息与 trace，不伪造成功。

## 常见任务速查

### 查看

```bash
km ls servers;  km ls swarms;  km ls stacks;  km ls deployments   # 支持 sv/sw/st/dp 等别名
km ls stacks -d                                # 仅异常资源
km ls deployments --format json                # 结构化输出
km ls stacks --all --name 'prod-*' -t web -f json
km container -s prod-1 --format json           # 容器列表（-a 含已停止）
km inspect my-container -s prod-1 -u           # 容器 State 片段
```

### 部署与生命周期

```bash
km x deploy-stack my-stack                     # 部署 stack；可附服务过滤/选项
km x deploy-stack-if-changed my-stack          # 仅内容变化时部署
km x deploy my-deployment                      # 部署 deployment（alias dp）
km x run-build my-build                        # 运行构建
km x build-repo my-repo                        # 构建 repo
km x run-procedure nightly                     # 运行 procedure
km x run-action cleanup "VAR1=val1&VAR2=val2"   # 运行 action 并传自定义参数
km x run-sync infra                            # 执行 resource sync
km x commit-sync infra                         # 提交 resource sync
km x restart-stack my-stack
km x stop-deployment my-deployment
km x batch-pull-stack 'api-*' prod             # 批量 + 标签过滤
```

所有操作及批量变体、参数含义见 [references/cli.md](references/cli.md) 的「执行」章节。

### 更新配置与变量

```bash
km update stack my-stack "auto_pull=true&branch=main"
km update build my-build "version=1.19.0&branch=release"
km update deployment my-dep "auto_update=true"
km update server prod-1 "enabled=true"
printf 'webhook_secret=%s' "$WEBHOOK_SECRET" | km update stack my-stack - -y   # 含秘密字段从 stdin
km update variable MY_VAR new-value
km update variable MY_SECRET --secret true -y < value.txt                     # secret 值从 stdin
km update user alice super-admin true
km update user alice password -y < password.txt
```

更新串使用 `serde_qs` 语法（加引号、复杂值 URL 编码）；字段说明与示例见 [references/resources.md](references/resources.md)。

### 终端与容器

```bash
km connect prod-1 bash -n my-session           # 服务器终端（alias ssh）
km exec my-container bash -s prod-1            # 容器内 shell（多服务器同名时需 -s）
km attach my-container -s prod-1               # 附加容器主进程
```

交互终端断开用 **Alt+Q**，会话保持并保留历史。无 TTY 的 agent 环境不要直接调用这些命令；改用只读查询或请用户在真实终端执行。

### 数据库、密钥与账户

```bash
km database backup -y                          # 备份数据库（默认 /backups）；Cicada 场景用 km x backup-core-database
km database restore -r 2025-08-01_05-04-53 -y  # 从指定备份恢复
km db prune -y                                 # 按 max_backups 清理备份
km key generate                                # 生成 X25519 密钥对并打印
km key compute file:/path/to/core.key          # 由私钥计算公钥
km encryption-key generate --out encryption.key
km create api-key devops --for alice
km create signing-key terraform --for alice
km create onboarding-key --privileged
```

创建返回的 secret/私钥只显示一次：提醒用户保存，不写入日志/仓库/回复。

### km 未覆盖的资源（API 兜底）

variables、users、user groups、permissions、tags、alerts、完整 config 更新、文件内容写入等，使用 `POST /read|/write|/execute/{Operation}`：

```bash
# 查询变量列表
curl -sS -X POST "$KOMODO_CLI_HOST/read/ListVariables" \
  -H 'Content-Type: application/json' \
  -H "X-Api-Key: $KOMODO_CLI_KEY" -H "X-Api-Secret: $KOMODO_CLI_SECRET" \
  -d '{}'
```

请求体是 Operation schema 的字段（不是 `type/params` 包裹）；路径、示例与端点目录见 [references/api-fallback.md](references/api-fallback.md)。

## 安全与确认规则

| 级别 | 示例 | 要求 |
| --- | --- | --- |
| 只读 | `list`、`container`、`inspect`、`config`、`core-info`、`key generate/compute`、`/read/*` | 可直接执行 |
| 状态变更 | `execute` 的 deploy/start/stop/restart/build/run-*、`update`、`create`、`/write/*`、`/execute/*` | 用户已明确指定目标时执行；模式匹配或批量操作先展示匹配范围并确认 |
| 破坏性/不可逆 | destroy、prune、database restore/v1-downgrade/copy、rotate-*-key、用户密码/权限修改、发送告警、备份 | 先列出影响范围并获得用户确认 |

- `-y/--yes` 仅在用户已确认或明确授权自动化时使用；不得为了绕过提示而添加。
- 含秘密的命令必须使用 stdin（`-` / `< file`）或 `file:/path` 传入；不要将真实密钥写进命令行参数、日志或回复。
- 回复与报告中用占位符（`<api-secret>`、`<signing-key>`）代替敏感值；不要执行 `km config --unsanitized`。
- 非交互环境不调用 `km connect/exec/attach` 或会等待输入的选项（如省略密码来源）；说明限制并给出替代。
- 版本差异、字段不确定时，以 `km <cmd> --help` 实际输出与 `komodo.json` schema 为准，不凭空构造参数或字段。

## 参考

- 官方 CLI 文档：<https://komo.do/docs/ecosystem/cli>（安装、配置文件发现、Profiles、Passing Secrets、Terminals、Examples）
- 资源字段来源：`komodo/client/core/rs/src/entities/` 与 `komodo.json`（OpenAPI 2.4.0）
- 仓库规范：`AGENTS.md`（SKILL 规范、Python 不使用 `__pycache__`）、`README.md`（Skills 列表登记）
- 本 SKILL 版本：`metadata.version = "1.0.0"`（komodo-cli / OpenAPI 2.4.0 基准）
