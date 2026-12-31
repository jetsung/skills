# km CLI 参考

基于已安装的 komodo-cli 2.4.0。官方 CLI 文档：<https://komo.do/docs/ecosystem/cli>；配置与认证见 [config-and-auth.md](config-and-auth.md)，字段与更新串示例见 [resources.md](resources.md)。

## 全局选项

```text
km [OPTIONS] <COMMAND>
  -p, --profile <PROFILE>       选择配置文件中 [[profile]] 的名字/别名
  -c, --config-path <PATH>      指定配置路径（可多次；文件/目录/cicada://）
  -m, --config-keyword <WORD>   目录中匹配配置文件名关键词（可多次，支持通配符）
  -d, --debug-startup <bool>    启动时调试配置加载
  -h, --help / -V, --version
```

`km execute`、`km create` 等运行时命令支持连接覆盖（位置在子命令之前）：`-a/--host`、`-k/--key`、`-s/--secret <-|file:>`、`--signing-key <-|file:>`、`-y/--yes`。
注意：`km list`、`km container` 的 `-p` 是 `--page`，全局 profile 参数需放在 `km` 与子命令之间，如 `km -p prod ls stacks`。

命令别名：`config`（`cfg`、`cf`）、`core-info`（`core`）、`list`（`ls`、`resources`）、`execute`（`x`、`run`、`deploy`、`dep`、`send`）、`create`（`new`、`cr`）、`update`（`set`）、`container`（`ps`、`cn`、`containers`）、`inspect`（`i`）、`connect`（`ssh`）、`key`（`k`）、`database`（`db`）、`encryption-key`（`ek`）。

## 1. 查询与只读

### config / core-info

- `km config [--all-profiles] [--unsanitized]`：打印当前生效配置（默认脱敏）。排查时看来源/profile/字段是否存在，**不要使用 `--unsanitized`**。
- `km core-info`：打印所连接 Komodo Core 的信息；无凭据时会报错提示缺少 `cli_key/cli_secret` 或 `cli_signing_key`。

### list

`km list <RESOURCE> [OPTIONS]`（别名 `ls`、`resources`）。资源子命令与别名：

| 资源 | 子命令别名 |
| --- | --- |
| servers | `server`、`sv` |
| swarms | `swarm`、`sw` |
| stacks | `stack`、`st` |
| deployments | `deployment`、`dp` |
| builds | `build`、`bd` |
| repos | `repo`、`rp` |
| procedures | `procedure`、`pr` |
| actions | `action`、`ac` |
| syncs | `sync`、`sn` |
| terminals | `term`、`tm` |
| schedules | `sched`、`sc`（定时 Procedure / Action） |
| builders | `builder`、`bldr` |
| alerters | `alerter`、`alrt` |

通用选项：

| 选项 | 说明 |
| --- | --- |
| `-a, --all` | 包含 down 状态的资源 |
| `-r, --reverse` | 反向排序（配合 `--all` 时非运行容器优先） |
| `-d, --down` | 仅列出非运行/非正常资源 |
| `-i, --in-progress`（`pending`） | 仅列出进行中/待处理资源 |
| `-l, --links` | 输出链接列（表格会很大） |
| `-m, --templates <include\|exclude\|only>` | 是否包含模板资源（默认 `exclude`） |
| `-n, --name <NAME>` | 按名字过滤，支持通配符，可多次 |
| `-t, --tag <TAG>` | 按标签过滤，可多次 |
| `-s, --server <SERVER>` | 按服务器过滤，支持通配符，可多次 |
| `-w, --swarm <SWARM>` | 按 swarm 过滤，可多次 |
| `-b, --builder <BUILDER>` | 按 builder 过滤，可多次 |
| `-f, --format <table\|json>` | 输出格式（别名 `t`/`j`） |
| `-p, --page <PAGE>` | 页码，从 1 开始（默认 1） |

示例：

```bash
km ls stacks -d                      # 查看非正常 stack
km ls deployments --format json      # 结构化输出供脚本/AI 处理
km ls stacks --all --page 2 -f json  # 分页
km ls servers --name 'prod-*' -s s1  # 过滤
```

`km list` 未直接支持 variable、user、user group、tag、alert、permission 等查询；需要时用 [api-fallback.md](api-fallback.md) 中的 `/read/List*` 端点。

### container 与 inspect

- `km container [OPTIONS]`（别名 `ps`、`cn`、`containers`）：`-a/--all`、`-r/--reverse`、`-d/--down`、`-l/--links`、`-s/--server`、`-c/--container`、`-i/--image`、`-n/--network`（别名 `--net`）、`-f/--format table|json`、`-p/--page`；过滤项均支持通配符并可多次指定。
- `km container inspect [OPTIONS] <CONTAINER>`：与 `km inspect` 相同。
- `km inspect [OPTIONS] <CONTAINER>`（别名 `i`）：`-s/--server`；可选片段 `-u/--state`、`-m/--mounts`、`-f/--host-config`、`-c/--config`、`-n/--network-settings`。若同名容器存在于多个服务器且未指定 `--server`，会输出每个匹配项的 inspect 信息。

### 官方文档 Examples 对照

| 官方示例 | 说明 |
| --- | --- |
| `km --help` | 命令总览 |
| `km ls stacks -d` | 查询异常 stack |
| `km deploy stack my-stack` | 部署 stack（`deploy` 是 `execute` 别名） |
| `km run action my-action -y` | 运行 action 并跳过确认 |
| `km database backup` / `km db restore` | 数据库备份/恢复 |
| `km set var MY_VAR my_value -y` | 更新变量（`set` 是 `update` 别名） |
| `km update build my-build "version=1.19.0&branch=release"` | 更新构建配置 |
| `km x commit my-sync` | 提交 resource sync |
| `km set user mbecks super-admin true` | 设置超级管理员 |
| `km create signing-key terraform --for mbecks` | 创建 signing key |
| `km ssh my-server`、`km connect my-server bash -n my-session` | 服务器终端 |
| `km exec my-container bash`、`km attach my-container -s my-server` | 容器终端 |
| `km encryption-key generate --out encryption.key` | 生成数据库加密密钥 |
| `km key gen` / `km key compute file:/config/keys/core.key` | 生成/计算公私钥 |

## 2. 执行（km execute）

```text
km execute [OPTIONS] <COMMAND>
  选项（在子命令之前）：-a/--host、-k/--key、-s/--secret <- | file:>、--signing-key <- | file:>、-y/--yes
```

批量命令接受 `<PATTERN> [TAGS]...`：PATTERN 支持 wildcard/regex 语法，TAGS 可按标签进一步筛选。

### 空操作与等待

- `none`：空执行，不做任何事。
- `sleep <DURATION_MS>`：休眠指定毫秒数。

### Stack

| 命令 | 用法 |
| --- | --- |
| `deploy-stack` | `<STACK> [SERVICES]... [-s/--stop-time] [-p/--auto-pull [true\|false]] [-f/--force-recreate [true\|false]] [-d/--destroy-before-deploy [true\|false]]` |
| `batch-deploy-stack` | `<PATTERN> [TAGS]... [--auto-pull] [--force-recreate] [--destroy-before-deploy]` |
| `deploy-stack-if-changed` | `<STACK> [STOP_TIME] [--auto-pull] [--force-recreate] [--destroy-before-deploy]`（仅内容有变才 `compose up`） |
| `batch-deploy-stack-if-changed` | `<PATTERN> [TAGS]... [同上述选项]` |
| `cancel-stack-deploy` | `<STACK>`（仅当 stack 处于 deploying） |
| `pull-stack` / `batch-pull-stack` | `<STACK> [SERVICES]...` / `<PATTERN> [TAGS]...` |
| `start-stack` / `restart-stack` / `pause-stack` / `unpause-stack` | `<STACK> [SERVICES]...` |
| `stop-stack` | `<STACK> [STOP_TIME] [SERVICES]...` |
| `destroy-stack` / `batch-destroy-stack` | `[-r/--remove-orphans] [-s/--stop-time] <STACK> [SERVICES]...` / `<PATTERN> [TAGS]...` |
| `run-stack-service` | `<STACK> <SERVICE> [COMMAND]... [--no-tty] [--no-deps] [--detach] [--service-ports] [-e/--env <-|file:|KEY=VALUE&...>]` |

### Deployment

| 命令 | 用法 |
| --- | --- |
| `deploy` / `batch-deploy` | `<DEPLOYMENT> [STOP_SIGNAL] [STOP_TIME]` / `<PATTERN> [TAGS]...` |
| `cancel-deploy` | `<DEPLOYMENT>` |
| `pull-deployment` | `<DEPLOYMENT>` |
| `start-deployment` / `restart-deployment` / `pause-deployment` / `unpause-deployment` | `<DEPLOYMENT>` |
| `stop-deployment` / `destroy-deployment` | `<DEPLOYMENT> [SIGNAL] [TIME]` |
| `batch-destroy-deployment` | `<PATTERN> [TAGS]...` |

### Build 与 Repo

- Build：`run-build <BUILD>`（别名 `build`、`bd`）、`batch-run-build <PATTERN> [TAGS]...`、`cancel-build <BUILD>`。
- Repo：`clone-repo <REPO>`、`batch-clone-repo`、`pull-repo`、`batch-pull-repo`、`build-repo`、`batch-build-repo`、`cancel-repo-build`（后三者以 `<PATTERN> [TAGS]...` 接收批量参数；单资源命令接收 `<REPO>`）。

### Procedure 与 Action

- Procedure：`run-procedure <PROCEDURE>`（别名 `procedure`、`pr`）、`batch-run-procedure <PATTERN> [TAGS]...`、`cancel-procedure [-u/--update-id <UPDATE_ID>] <PROCEDURE>`（须提供 action 或 update_id 之一）。
- Action：`run-action <ACTION> [ARGS]`（别名 `action`、`ac`；ARGS 为 `VAR1=val1&VAR2=val2` 格式，合并到默认参数上）、`batch-run-action <PATTERN> [TAGS]...`、`cancel-action <ACTION> [UPDATE_ID]`。

### Resource Sync

- `run-sync <SYNC> [RESOURCE_TYPE] [RESOURCES]...`（别名 `sync`）：执行资源同步，可限定资源类型与资源列表。
- `commit-sync <SYNC>`（别名 `commit`）：提交资源同步。

### Alerter

- `test-alerter <ALERTER>`。
- `send-alert [OPTIONS] <MESSAGE>`（别名 `alert`）：`-l/--level <LEVEL>`（默认 low）、`-d/--details <DETAILS>`、`-a/--alerters <ALERTERS>`（空则发送给所有允许 Custom 告警的 alerter）。

### 容器与 Docker 维护（按 Server）

- 单个容器：`start-container`、`restart-container`、`pause-container`、`unpause-container`、`stop-container`、`destroy-container`，用法 `<SERVER> <CONTAINER> [SIGNAL] [TIME]`。
- 全部容器：`start-all-containers`、`restart-all-containers`、`pause-all-containers`、`unpause-all-containers`、`stop-all-containers`，用法 `<SERVER>`。
- 清理与删除：`prune-containers <SERVER>`、`delete-network <SERVER> <NAME>`、`prune-networks <SERVER>`、`delete-image <SERVER> <NAME>`、`prune-images <SERVER>`、`delete-volume <SERVER> <NAME>`、`prune-volumes <SERVER>`、`prune-docker-builders <SERVER>`、`prune-buildx <SERVER>`、`prune-system <SERVER>`。

### Swarm

- 节点：`remove-swarm-nodes [-f/--force] <SWARM> [NODES]...`、`update-swarm-node [-a/--availability] [-l/--label-add] [--label-rm] [-r/--role] <SWARM> <NODE>`。
- Stacks/Services：`remove-swarm-stacks [-d/--detach] <SWARM> [STACKS]...`、`remove-swarm-services <SWARM> [SERVICES]...`。
- Configs：`create-swarm-config [-t/--template-driver] <SWARM> <NAME> <DATA> [LABELS]...`、`rotate-swarm-config <SWARM> <CONFIG> <DATA>`、`remove-swarm-configs <SWARM> [CONFIGS]...`。
- Secrets：`create-swarm-secret [-d/--driver] [-t/--template-driver] <SWARM> <NAME> [DATA] [LABELS]...`、`rotate-swarm-secret <SWARM> <SECRET> [DATA]`、`remove-swarm-secrets <SWARM> [SECRETS]...`。敏感 DATA 遵循 Passing Secrets 规则（stdin/file，不走命令行值）。

### 管理维护（Admin 相关）

- `clear-repo-cache`：清空 Core 仓库缓存。
- `backup-core-database`（别名 `backup-database`、`backup-db`、`backup`）：由 Core 备份数据库（当 Core 使用 Cicada 数据库配置时用此方式）。
- `global-auto-update [--skip-auto-update]`（别名 `auto-update`）：触发所有 stack/deployment 的镜像更新轮询。
- `rotate-all-server-keys`（`rotate-keys`）、`rotate-core-keys [--force]`（`force` 允许在 Periphery 较旧/异常时继续切换）、`rotate-encryption-key`。

## 3. 更新配置（km update / km set）

通用形式：

```text
km update <build|deployment|repo|server|stack|sync> [OPTIONS] <RESOURCE> <UPDATE>
  UPDATE 为 serde_qs 语法的更新串，需加引号；复杂字符（URL、含 &/= 的值）需 URL 编码
  传 "-" 可从 stdin 读取更新串（适合含秘密字段，避免出现在命令行历史）
  选项：-y/--yes 跳过确认提示（仅在用户已确认或明确授权时使用）
```

资源子命令别名：build（`bld`）、deployment（`dep`）、server（`srv`）、stack（`stk`）、variable（`var`）。

```bash
km update build example-build "branch=testing"
km update stack app "auto_pull=true&poll_for_updates=true"
printf 'webhook_secret=%s' "$WEBHOOK_SECRET" | km update stack app - -y   # 含秘密字段
```

变量与用户：

```text
km update variable [OPTIONS] <NAME> [VALUE]
  VALUE 省略或传 "-" 时隐藏输入/从 stdin 读取（secret 变量必须如此）
  -s, --secret <true|false>  设置/取消 secret 属性
  -y, --yes

km update user <USERNAME> <COMMAND>
  password [OPTIONS] [SOURCE]      重置本地用户密码；SOURCE 默认 "-"（隐藏输入或 stdin）或 file:/path
  super-admin [OPTIONS] [ENABLED]  设置/取消 super admin（默认 yes；可选 yes/no）
  clear2fa [OPTIONS]               清除用户 2FA 因子
```

字段名、类型与更多更新示例见 [resources.md](resources.md)；`komodo.json` 的 `/write/Update*` schema 是最终依据。更新后建议用 `km list <resource> --format json` 或按名称查询核对。

## 4. 容器与终端

| 命令 | 用法 | 说明 |
| --- | --- | --- |
| `km connect`（`ssh`） | `[OPTIONS] <SERVER> [COMMAND]`，`-n/--name <NAME>`（默认 `ssh`）、`-r/--recreate` | 打开或重连服务器终端；`COMMAND` 可指定 shell（默认 Periphery 默认） |
| `km exec` | `[OPTIONS] <CONTAINER> <SHELL>`，`-s/--server`、`-r/--recreate` | 容器内交互 shell（类似 `docker exec`）；多服务器同名容器时必须指定 `--server` |
| `km attach` | `[OPTIONS] <CONTAINER>`，`-s/--server`、`-r/--recreate` | 附加到容器主进程 stdio（类似 `docker attach`） |

- 所有终端命令断开快捷键为 **Alt+Q**；会话在断开后继续运行并保留历史，可重连或从其他设备连接。
- 在无交互 TTY 的 agent 环境中，不要直接调用 `km connect/exec/attach`（会阻塞或失败）；改用 `km list`、`km container`、`km inspect`、日志查询 API，或请用户在真实终端中执行连接命令。

## 5. 密钥、凭据与数据库工具

### km create

- `km create api-key [OPTIONS] [NAME]`（别名 `ak`）：`-f/--for <FOR_USER>`（必填）、`-e/--expires <DAYS>`、`-a/--use-api`（通过 API 而非直连数据库，需已有凭据；此时只能为 service user 创建）。
- `km create signing-key [OPTIONS] [NAME]`（别名 `sk`）：`-f/--for <FOR_USER>`（必填）、`-e/--expires <DAYS>`、`-k/--public-key <PUB>[/fingerprint]`（使用已有公钥，私钥不离开本机；带指纹为已注册后量子签名）、`--enrolled <true|false>`（默认 true）、`-a/--use-api`。
- `km create onboarding-key [OPTIONS] [NAME]`（别名 `ok`）：`-e/--expires`、`-k/--private-key <- | file:>`、`-t/--tag`、`-p/--privileged`、`-s/--copy-server`、`-b/--create-builder`。

创建 api-key/signing-key 返回的 secret 或私钥只显示一次：报告中仅确认已创建并提醒用户妥善保存，不要写入日志、仓库或回复正文。

### km key 与 encryption-key

- `km key generate [-f/--format standard|json|json-pretty]`（别名 `gen`、`g`）：生成 X25519 公私钥并打印（不写文件）。
- `km key compute [-f/--format ...] [PRIVATE_KEY]`（别名 `comp`、`c`）：从私钥计算公钥；`PRIVATE_KEY` 默认 `-`（stdin）或 `file:/path`，**拒绝直接传私钥值**。
- `km encryption-key generate [-o/--out <FILE>]`（别名 `gen`）：生成数据库加密密钥并打印，或写入文件（0600）。
- `km encryption-key id [KEY]`：打印密钥 ID；KEY 为 `file:/path` 或 `-`（默认）。

### km database（别名 db）

| 子命令 | 用法与选项 |
| --- | --- |
| `backup`（`bkp`） | `[-f/--backups-folder <DIR>] [-y]`，备份为压缩文件并按时间分目录；默认文件夹 `/backups` |
| `restore`（`rst`） | `[-f/--backups-folder <DIR>] [-r/--restore-folder <NAME>] [-i/--index <true\|false>] [-y]`；未指定恢复目录时使用最近一次完整备份 |
| `prune` | `[-f/--backups-folder <DIR>] [-y]`，按 `max_backups` 保留最新完整/失败备份（`0` 不清理）；只处理 `YYYY-MM-DD_HH-MM-SS` 备份目录 |
| `copy`（`cp`） | `[--uri <-|file:>] / [-a/--address] [-u/--username] [-p/--password <-|file:>] [-d/--db-name] [-i/--index] [-y]`，复制到另一运行中的数据库 |
| `v1-downgrade` | `[-y]`，将数据库降级为 V1 兼容结构（破坏性） |

数据库工具从配置（或 `KOMODO_DATABASE_*` / `KOMODO_CLI_DATABASE_TARGET_*`）读取连接信息；含凭据的 URI 与密码只允许 stdin/`file:`。
