# Komodo 资源字段与更新参考

字段提炼自 `komodo/client/core/rs/src/entities/`（2.4.0）与 `komodo.json`（OpenAPI 2.4.0）。字段名使用 snake_case；部分字段有 serde 别名（例如 `server` ↔ `server_id`、`swarm` ↔ `swarm_id`、`servers` ↔ `server_ids`、`build` ↔ `build_id`），两种写法任选其一。

更新方式：
- 标量/简单字段：`km update <resource> <name> "field=value&field2=value2"`（`serde_qs` 语法，值需 URL 编码）。
- 列表/嵌套对象（如 `stages`、`ports`、`volumes`、`environment`、`file_paths`、`image` 等）：更新串不易表达，优先用 HTTP API `POST /write/Update<Resource>`，请求体 `{"id": "<name-or-id>", "config": { ... }}`（见 [api-fallback.md](api-fallback.md)），或查阅 `komodo.json` 的 schema 与 `serde_qs` 语法。不要把不完整/猜测的结构写入。
- 含秘密的字段（`webhook_secret` 等）用 stdin 传更新串（`km update <res> <name> - -y`），不要作为命令行值。
- 更新后使用 `km list <resource> --format json` 或 `km inspect` 等验证结果。

## Server

常用字段：`address`（Periphery 地址）、`insecure_tls`、`external_address`、`region`、`enabled`（禁用后无法对其执行操作/查看部署状态）、`auto_rotate_keys`、`ignore_mounts`、`auto_prune`、`links`、`stats_monitoring`、`send_unreachable_alerts`、`send_cpu_alerts`、`send_mem_alerts`、`send_disk_alerts`、`send_version_mismatch_alerts`、`cpu_warning`、`cpu_critical`、`mem_warning`、`mem_critical`、`disk_warning`、`disk_critical`、`maintenance_windows`。

```bash
km update server prod-1 "enabled=true&region=cn&cpu_warning=80&cpu_critical=95"
```

## Swarm

常用字段：`server_ids`（别名 `servers`，Swarm manager 节点所在 Server 列表）、`links`、`send_unhealthy_alerts`、`maintenance_windows`。

## Stack（`km update stack`，别名 `stk`）

常用字段：
- 部署目标：`server`（或 `server_id`，Compose 模式）、`swarm`（或 `swarm_id`，Swarm 模式；同时设置时 swarm 优先）。
- 行为：`project_name`、`auto_pull`、`run_build`、`poll_for_updates`、`auto_update`、`auto_update_all_services`、`auto_update_skip_services`、`force_recreate`、`destroy_before_deploy`、`skip_secret_interp`、`compose_cmd_wrapper`、`compose_cmd_wrapper_include`、`extra_args`、`build_extra_args`、`ignore_services`、`pre_deploy`、`post_deploy`。
- 文件来源：`linked_repo`、`git_provider`、`git_https`、`git_account`、`repo`、`branch`、`commit`、`clone_path`、`reclone`、`files_on_host`、`run_directory`、`file_paths`、`env_file_path`、`additional_env_files`、`config_files`、`file_contents`、`environment`。
- Webhook（秘密请走 stdin）：`webhook_enabled`、`webhook_secret`、`webhook_force_deploy`。
- 告警与镜像仓库：`send_alerts`、`send_unhealthy_alerts`、`registry_provider`、`registry_account`、`links`。

```bash
km update stack app "branch=main&auto_pull=true&poll_for_updates=true"
km update stack app "server=prod-1&force_recreate=true"
printf 'webhook_secret=%s' "$WEBHOOK_SECRET" | km update stack app - -y
# 提交 compose 文件内容（复杂字段建议走 /write/UpdateStack 或 write file contents 端点）
```

## Deployment（`km update deployment`，别名 `dep`）

常用字段：
- 目标：`server`（或 `server_id`）、`swarm`（或 `swarm_id`）、`custom_name`、`image`（`DeploymentImage` 枚举：`{"type":"Image","params":{"image":"..."}}` 或 `{"type":"Build","params":{"build_id":"...","version":"..."}}`）。`image` 为嵌套结构，建议通过 API JSON 更新。
- 行为：`image_registry_account`、`skip_secret_interp`、`redeploy_on_build`、`poll_for_updates`、`auto_update`、`network`（默认 host）、`restart`（`RestartMode`）、`command`、`replicas`（Swarm）、`termination_signal`、`termination_timeout`、`extra_args`、`term_signal_labels`。
- 容器配置：`ports`、`volumes`、`environment`、`labels`（均支持 multiline / pairs 反序列化，复杂时走 API）。
- 告警与链接：`send_alerts`、`send_unhealthy_alerts`、`links`。

```bash
km update deployment api "auto_update=true&poll_for_updates=true"
km update deployment api "server=prod-1&network=bridge"
km update deployment api "termination_timeout=30"
```

## Build（`km update build`，别名 `bld`）

常用字段：`builder_id`、`version`、`auto_increment_version`、`image_name`、`image_tag`、`include_latest_tag`、`include_version_tags`、`include_commit_tag`、`linked_repo`、`git_provider`、`git_https`、`git_account`、`repo`、`branch`、`commit`、`webhook_enabled`、`webhook_secret`、`files_on_host`、`build_path`、`dockerfile_path`、`image_registry`、`skip_secret_interp`、`use_buildx`、`extra_args`、`pre_build`、`dockerfile`、`build_args`、`secret_args`、`labels`、`links`。

```bash
km update build web "version=1.19.0&branch=release"
km update build web "use_buildx=true&dockerfile_path=Dockerfile"
```

## Repo

常用字段：`server_id`、`builder_id`、`git_provider`、`git_https`、`git_account`、`repo`、`branch`、`commit`、`path`、`webhook_enabled`、`webhook_secret`、`on_clone`、`on_pull`、`links`、`environment`、`env_file_path`、`skip_secret_interp`。

```bash
km update repo app-repo "branch=main&on_pull=echo pulled"
```

## Procedure

常用字段：`stages`（`ProcedureStage[]`：`name`、`enabled`、`executions[]`，每个执行含 `execution` 请求对象与 `enabled`；复杂结构建议通过 UI 或 API JSON 更新）、`schedule_format`（cron 或英文解析）、`schedule`、`schedule_enabled`、`schedule_timezone`（TZ 标识）、`schedule_alert`、`failure_alert`、`webhook_enabled`、`webhook_secret`。

```bash
km update procedure nightly "schedule_enabled=false&failure_alert=true"
```

## Action

常用字段：`run_at_startup`、`schedule_format`、`schedule`、`schedule_enabled`、`schedule_timezone`、`schedule_alert`、`failure_alert`、`webhook_enabled`、`webhook_secret`、`reload_deno_deps`、`file_contents`（TypeScript 脚本，预初始化 `komodo` client）、`arguments_format`、`arguments`（默认参数，脚本内通过 `ARGS` 使用）。

运行时可传覆盖参数：`km execute run-action <action> "VAR1=val1&VAR2=val2"`。

## Resource Sync（`km update sync`）

常用字段：`linked_repo`、`git_provider`、`git_https`、`repo`、`branch`、`commit`、`git_account`、`webhook_enabled`、`webhook_secret`、`files_on_host`、`resource_path`、`managed`、`delete`、`allow_empty_delete`、`include_resources`、`match_tags`、`include_variables`、`include_user_groups`、`pending_alert`、`file_contents`。

```bash
km update sync infra "branch=main&managed=true"
```

## Builder

`BuilderConfig` 为枚举：`UrlBuilderConfig`（`address`、`periphery_public_key`、`insecure_tls`）、`ServerBuilderConfig`（`server_ids`）、`AwsBuilderConfig`。`km update` 没有 builder 子命令，新建/修改通过 API `POST /write/CreateBuilder` 或 `/write/UpdateBuilder`（JSON config）。

## Alerter

常用字段：`enabled`、`endpoint`（枚举：`Custom` / `Slack` / `Discord` / `Ntfy` / `Pushover`，JSON 为 `{"type":"Custom","params":{...}}` 这类形式，`type` 取枚举名）、`alert_types`、`resources`、`except_resources`、`maintenance_windows`。`km update` 无 alerter 子命令，通过 API `/write/CreateAlerter`、`/write/UpdateAlerter` 操作。

## Variable 与 User

- Variable：`name`、`description`、`value`、`is_secret`。CLI：`km update variable <NAME> [VALUE] [--secret true|false] [-y]`。创建/删除走 API `/write/CreateVariable`、`/write/DeleteVariable`。
- User：`username`、`enabled`、`super_admin`、`admin`、`create_server_permissions`、`create_build_permissions`、`config`（登录方式）、`all`（按资源类型授予权限）等。CLI 支持 `km update user <USERNAME> password|super-admin|clear2fa`；其余用户/权限修改走 API（`/write/UpdateUserAdmin`、`/write/UpdateUserBasePermissions`、`/write/UpdatePermissionOn*` 等）。
- 用户列表、权限、user group、tag、alert 等使用 [api-fallback.md](api-fallback.md)。

## 字段核对

字段不确定时优先查：
- `komodo/client/core/rs/src/entities/<resource>.rs` 的 `<Resource>Config` 结构（字段注释、serde 别名与默认值）。
- `komodo.json` 的 `components.schemas`（如 `CreateStack`、`UpdateStack`、`StackConfig`）与 `paths["/write/Update..."]`。
- 版本差异：本文基于 2.4.0；不同版本以已安装 `km` 与实际 API 返回为准。
