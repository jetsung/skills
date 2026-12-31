# Komodo CLI 安装、配置与认证

官方文档：<https://komo.do/docs/ecosystem/cli>（本地副本：`komodo/docsite/docs/ecosystem/cli.mdx`）。本文以 komodo-cli 2.4.x 为基准。

## 安装与引导

优先级：已有 `km` 直接使用；缺失时再按用户环境选择安装方式。

1. **Linux 二进制**（x86_64 / aarch64）
   ```bash
   # root，安装到 /usr/local/bin/km
   curl -sSL https://raw.githubusercontent.com/moghtech/komodo/main/scripts/install-cli.py | python3

   # 非 root，安装到 ~/.local/bin/km
   curl -sSL https://raw.githubusercontent.com/moghtech/komodo/main/scripts/install-cli.py | python3 - --user
   ```
   中国网络环境下若直连 GitHub 失败，先按仓库 `AGENTS.md` 的网络规则使用代理前缀或本地代理。

2. **macOS（Homebrew）**
   ```bash
   brew tap moghtech/komodo && brew install km
   ```

3. **容器镜像**（distroless Debian 13，含 CA 证书）
   ```bash
   alias km='docker run --rm -v $HOME/.config/komodo:/config ghcr.io/moghtech/komodo-cli:2 km'
   ```
   私有 CA 签发的 Core 证书需把根证书挂载到容器内 `/usr/local/share/ca-certificates`。

4. **Core 容器内置 CLI**
   Komodo Core 镜像自带 `km`，可在容器内操作（如 `docker exec -it komodo-core-1 km db backup -y`）。
   注意：容器内数据库工具读取 `/config` 配置文件与容器 `KOMODO_DATABASE_*` 环境变量，不读取 Core 的 `cicada://` 配置路径；若 Core 用 Cicada 获取数据库配置，应改走 Core 执行 `km x backup-core-database` 或对应 Procedure。

检查版本：`km --version`。

## 配置加载规则

配置来源优先级：**CLI 参数 > 环境变量 > 配置文件**。随时用 `km config` 查看最终生效配置（输出默认脱敏）。

### 配置文件自动发现

- 默认扫描 **当前工作目录** 与 `${HOME}/.config/komodo` 中匹配通配符 **`*komodo.cli*.*`** 的文件，解析为统一结构后合并。
- 支持 **TOML / YAML / JSON**（字段示例见下）。
- 合并顺序：`${HOME}/.config/komodo` 中的配置先加载（**低优先级**），当前目录配置后加载（**高优先级**）；后合并者在冲突字段上覆盖先合并者。
- `-c /path/to/file` 或 `-c ./dir` 可多次指定，覆盖默认扫描路径；路径可以是 `cicada://` 来源（以设备身份连接 Cicada，需 `CICADA_*` 变量，设备密钥默认 `/config/keys/cicada.key`，可用 `CICADA_PRIVATE_KEY=file:${HOME}/.config/komodo/cicada.key` 指定）。
- `-m <keyword>` 可多次指定，用于收窄目录中匹配的配置文件名关键词（支持通配符）。
- 配置目录内的 `.kminclude` 可列出额外引入文件/目录（每行一个，支持注释与相对/绝对路径，**不支持通配符**）；引入项在该目录自身配置之后加载并覆盖之，按列出顺序递归应用，后列出者优先；行尾注释的 `#` 前需有空白。

### Profiles

- `[[profile]]` 可配置多个 profile，含 `name` 与 `aliases`；用 `km -p <profile>` 选择（可用别名）。
- 顶层 `default_profile = "Default"` 指定未传 `-p` 时的默认 profile。
- 顶层字段作为所有 profile 的默认值，profile 内同名字段覆盖。
- `km config --all-profiles` 可查看额外识别到的 profile；`--unsanitized` 会打印含敏感凭据的完整配置，**不要使用**，也不要把其输出写入回复、日志或文件。

### 常用配置字段

```toml
default_profile = "Default"
max_backups = 7                  # 0 表示不清理
table_borders = "Horizontal"     # Horizontal | Vertical | Outside | Inside | All

[[profile]]
name = "Default"
aliases = ["d"]
host = "https://komodo.example.com"

# API key 认证（二选一）
key = "K-..."                    # 或 KOMODO_CLI_KEY
# secret = "S-..."               # 或 KOMODO_CLI_SECRET / KOMODO_CLI_SECRET_FILE；可写 "file:/path"

# 或 signing key 认证（存在时优先于 key/secret）
# signing_key = "file:/path/to/komodo.key"   # 或 KOMODO_CLI_SIGNING_KEY / KOMODO_CLI_SIGNING_KEY_FILE

backups_folder = "/backups"      # 或 KOMODO_CLI_BACKUPS_FOLDER
max_backups = 14                 # 或 KOMODO_CLI_MAX_BACKUPS

# 数据库工具（km database backup/restore/prune 使用）
database.uri = ""                # 或 KOMODO_DATABASE_URI / KOMODO_DATABASE_URI_FILE
database.address = "localhost:27017"
database.username = ""
database.password = ""
database.db_name = "komodo"      # 默认 komodo

# 目标数据库（km database copy 使用）
database_target.uri = ""
database_target.address = ""
database_target.username = ""
database_target.password = ""
database_target.db_name = "komodo"
```

### 环境变量速查

| 用途 | 变量 |
| --- | --- |
| 配置文件路径 / 关键词 | `KOMODO_CLI_CONFIG_PATHS`（别名 `KOMODO_CLI_CONFIG_PATH`）、`KOMODO_CLI_CONFIG_KEYWORDS`（别名 `KOMODO_CLI_CONFIG_KEYWORD`） |
| 默认 profile | `KOMODO_CLI_DEFAULT_PROFILE` |
| 连接地址 | `KOMODO_CLI_HOST` > `KOMODO_HOST` |
| API key / secret | `KOMODO_CLI_KEY`、`KOMODO_CLI_SECRET` 或 `KOMODO_CLI_SECRET_FILE` |
| signing key | `KOMODO_CLI_SIGNING_KEY` 或 `KOMODO_CLI_SIGNING_KEY_FILE` |
| 备份 | `KOMODO_CLI_BACKUPS_FOLDER`、`KOMODO_CLI_MAX_BACKUPS` |
| 源数据库 | `KOMODO_DATABASE_URI(_FILE)` 或 `KOMODO_DATABASE_ADDRESS/USERNAME(_FILE)/PASSWORD(_FILE)/DB_NAME` |
| 目标数据库 | `KOMODO_CLI_DATABASE_TARGET_URI(_FILE)` 或 `KOMODO_CLI_DATABASE_TARGET_ADDRESS/USERNAME/PASSWORD(_FILE)/DB_NAME`（兼容旧别名 `KOMODO_CLI_DATABASE_COPY_*`） |
| 日志 | `KOMODO_CLI_LOGGING_LEVEL`、`KOMODO_CLI_LOGGING_STDIO`、`KOMODO_CLI_LOGGING_PRETTY` 等 |
| CLI 顶层参数 | `-p/--profile`、`-c/--config-path`、`-m/--config-keyword`、`-d/--debug-startup` |

`km execute` 支持运行时连接覆盖参数（放在 `execute` 与子命令之间，如 `km execute -s file:/path deploy-stack my-stack`）：`-a/--host`、`-k/--key`、`-s/--secret`（`-` 或 `file:`）、`--signing-key`（`-` 或 `file:`）、`-y/--yes`。其他子命令的连接通过 `-p`/环境变量/配置文件解析。

## 认证方式

1. **API key + secret**（常见）：Core UI 的 Settings 页面或 `km create api-key` 创建，配置 `key` / `secret` 或 `KOMODO_CLI_*`；REST 请求使用 `X-Api-Key`、`X-Api-Secret` 头。
2. **Signing key**（Ed25519 私钥，支持后量子签名指纹）：配置 `signing_key = "file:/path"`（或 `KOMODO_CLI_SIGNING_KEY`），用 `km create signing-key` 创建。请求用签名头（`X-Api-Public-Key`、`X-Api-Signature`、`X-Api-Host`、`X-Api-Timestamp`、`X-Api-Nonce`，启用后量子时另含 `X-Api-Pq-Public-Key`），私钥不发送。同时配置 key/secret 与 signing_key 时，**signing key 优先**。

拿不到 host/凭据时的处理：先运行 `km config` 与 `km core-info` 定位（无凭据会报 `No credentials: provide cli_key and cli_secret ... or cli_signing_key`）。若确实缺失，停止操作并请用户提供地址与凭据，不猜测、不写入仓库；可请用户通过环境变量或 `file:` 路径提供。

## Passing Secrets（敏感值传递规则）

`km` **不接受敏感值直接作为命令行参数值**；适用于：用户密码、secret 变量的值、swarm secret 数据、`km database copy` 的目标数据库密码/URI、onboarding 私钥、加密密钥、以及配置中的 webhook secret 等。只能通过配置、stdin 或 `file:` 传入：

```bash
# 用户密码：stdin（隐藏输入或管道）或文件
km update user admin password -y < password.txt
km update user admin password file:/path/to/password -y

# secret 变量：省略 VALUE 或传 "-" 交互/管道输入
km update variable MY_SECRET --secret true -y < value.txt

# km update 配置更新串中包含秘密字段：用 - 从 stdin 读更新串
printf 'webhook_secret=%s' "$WEBHOOK_SECRET" | km update stack app - -y

# execute 的连接覆盖 secret 与 signing key（选项在 execute 与子命令之间）
km execute -s file:/path/to/secret deploy-stack my-stack      # 或 -s - 从 stdin 读
km execute --signing-key file:/path/to/key deploy-stack my-stack # 或 --signing-key - 从 stdin 读
```

- 更新串含复杂字符（如 URL、base64、含 `&`/`=` 的值）需做 URL 编码，避免被 `serde_qs` 误解析。
- 不要使用含真实密钥的 shell 历史命令；优先环境变量、stdin 或仅本人可读文件（`chmod 600`）。

## 凭据脱敏与排障

- 回复、报告、文档、提交记录中只出现占位符（`<api-secret>`、`<signing-key>`），绝不回显 `key`、`secret`、`signing_key`、密码、secret 变量值或 `--unsanitized` 输出。
- `km config` 默认已脱敏；若需排查配置来源，只引用文件路径、profile 名、字段是否存在，不打印敏感字段值。
- `km core-info` 用于确认 Core 版本/连接信息；连接失败时依次检查：`km --version`、`km config`、host/profile 是否选对、凭据环境变量是否生效、网络可达性与 Core 证书链。
- 配置文件多来源冲突时，遵守“cwd 高于 `~/.config/komodo`、后加载覆盖先加载、`.kminclude` 在其目录配置之后”的顺序，并用 `km -d true config` 观察加载过程。