# Komodo Core HTTP API 兜底

当 `km` 子命令未覆盖（variables、users、user groups、tags、alerts、permissions、文件内容写入等），或需要精确确认字段/请求结构时，使用 Komodo Core HTTP API。依据：`komodo/client/core/rs/src/api/mod.rs`、`komodo/client/core/rs/src/api/{read,write,execute}` 与 `komodo.json`（OpenAPI 3.1，2.4.0）。

## 协议规则

- **方法**：除 `/auth/external/{slug}/callback` 等带 `GET` 的登录流程外，API 操作统一 `POST`。
- **路径**：`{host}/{tag}/{Operation}`，其中 `tag` ∈ `read`、`write`、`execute`（`auth` 用于登录/会话；部分鉴权相关管理操作在 `/auth/manage/...`）。
  - 例：`POST https://komodo.example.com/read/ListStacks`、`POST .../write/UpdateStack`、`POST .../execute/RunProcedure`。
- **Content-Type**：`application/json`。
- **请求体**：JSON 对象，字段为该 Operation schema 的 properties（`komodo.json` 中 `components.schemas.<Operation>` 或 `<Operation>Request`）。没有必需字段时传 `{}`。
- **响应**：直接返回操作结果；错误为 HTTP 4xx/5xx + JSON：
  ```json
  { "error": "top level error message", "trace": ["first traceback message", "second traceback message"] }
  ```
- **认证头**（任选其一）：
  - API key/secret：`X-Api-Key: <key>` + `X-Api-Secret: <secret>`。
  - JWT：`Authorization: Bearer <jwt>`（通过 auth 登录流程获取）。
  - Signing key 签名：`X-Api-Public-Key`、`X-Api-Signature`、`X-Api-Host`、`X-Api-Timestamp`、`X-Api-Nonce`（启用后量子签名时另带 `X-Api-Pq-Public-Key`）。手工构造签名较复杂，优先用 `km` 命令或 API key。
- **凭据取值**：优先使用已配置在环境变量中的 `KOMODO_CLI_HOST`、`KOMODO_CLI_KEY`、`KOMODO_CLI_SECRET`（或 `KOMODO_HOST`）；若凭据只在配置文件里，请让用户通过环境变量注入或仅在本地受限文件中读取，**不要把密钥写进命令行、日志或回复**。以下示例用环境变量占位。

```bash
# 查询变量列表（admin 可见 secret 值；非 admin 的 secret 值会被遮挡）
curl -sS -X POST "$KOMODO_CLI_HOST/read/ListVariables" \
  -H 'Content-Type: application/json' \
  -H "X-Api-Key: $KOMODO_CLI_KEY" \
  -H "X-Api-Secret: $KOMODO_CLI_SECRET" \
  -d '{}'

# 更新变量值（写操作前按 SKILL.md 的确认规则处理；secret 值避免出现在 shell 历史）
curl -sS -X POST "$KOMODO_CLI_HOST/write/UpdateVariableValue" \
  -H 'Content-Type: application/json' \
  -H "X-Api-Key: $KOMODO_CLI_KEY" \
  -H "X-Api-Secret: $KOMODO_CLI_SECRET" \
  -d '{"name":"MY_VAR","value":"new-value"}'
```

## 请求示例

### 只读查询

| 操作 | 路径 | 请求体示例 |
| --- | --- | --- |
| GetVersion | `/read/GetVersion` | `{}` |
| GetCoreInfo | `/read/GetCoreInfo` | `{}` |
| ListStacks | `/read/ListStacks` | `{"limit":0,"page":0,"query":{...},"sort_by":"Name"}`（字段均可省，`{}` 即默认分页） |
| GetStack | `/read/GetStack` | `{"stack":"app"}`（`stack` 可为 id 或名称） |
| ListDeployments | `/read/ListDeployments` | `{}` 或带 `query`/`limit`/`page`/`sort_by` |
| GetDeployment | `/read/GetDeployment` | `{"deployment":"api"}` |
| ListServers | `/read/ListServers` | `{}` |
| GetServer | `/read/GetServer` | `{"server":"prod-1"}` |
| ListVariables | `/read/ListVariables` | `{}` |
| GetVariable | `/read/GetVariable` | `{"name":"MY_VAR"}` |
| ListUsers | `/read/ListUsers` | `{}`；可选 `{"service_users":"include|exclude|only"}` |
| ListTags | `/read/ListTags` | `{}`；可选 `{"query":{...}}`（Mongo 风格） |
| ListAlerts | `/read/ListAlerts` | `{"query":{},"page":0}`（`query` 必填；示例见下） |
| ListUserGroups | `/read/ListUserGroups` | `{}` |
| ListUpdates | `/read/ListUpdates` | `{}`（可按资源过滤，字段查 schema） |

ListStacks/ListDeployments 等资源列表说明：
- `limit: 0` 返回全部结果；未设置时使用 Core 配置 `default_pagination_limit`（默认 50）。
- API 的 `page` 从 `0` 开始（注意 `km list --page` 从 1 开始）。
- `sort_by` 取资源对应的枚举（如 `Name`，非 Name 排序在内存中处理）。

`ListAlerts` 的 `query` 示例（过滤未解决、级别 CRITICAL、指定 Server）：

```json
{
  "resolved": "false",
  "level": "CRITICAL",
  "$or": [
    { "target": { "type": "Server", "id": "<server-id>" } },
    { "target": { "type": "Server", "id": "<another-server-id>" } }
  ]
}
```

Mongo 风格 `query` 对非管理员仅允许值匹配操作（`$and`、`$or`、`$in`、`$regex`、`$elemMatch` 等）；`$expr`、`$where`、`$function` 等会被拒绝（400）。

### 写入与执行

| 操作 | 路径 | 请求体示例 |
| --- | --- | --- |
| UpdateStack | `/write/UpdateStack` | `{"id":"app","config":{"branch":"main","auto_pull":true}}`（`config` 为 partial config） |
| CreateStack | `/write/CreateStack` | `{"name":"app","config":{...}}`（`config` 可省） |
| DeleteStack | `/write/DeleteStack` | `{"stack":"app"}` |
| WriteStackFileContents | `/write/WriteStackFileContents` | `{"stack":"app","file_path":"compose.yaml","contents":"..."}` |
| DeployStack | `/execute/DeployStack` | `{"stack":"app"}`（可选 `services` 等，查 schema） |
| CreateVariable | `/write/CreateVariable` | `{"name":"ENV","value":"...","description":"","is_secret":false}`（`name` 必填） |
| UpdateVariableValue | `/write/UpdateVariableValue` | `{"name":"ENV","value":"..."}` |
| UpdateVariableDescription | `/write/UpdateVariableDescription` | `{"name":"ENV","description":"..."}` |
| UpdateVariableIsSecret | `/write/UpdateVariableIsSecret` | `{"name":"ENV","is_secret":true}` |
| DeleteVariable | `/write/DeleteVariable` | `{"name":"ENV"}` |
| CreateLocalUser | `/write/CreateLocalUser` | `{"username":"alice","password":"..."}`（密码不要回显/落盘） |
| UpdateUserAdmin | `/write/UpdateUserAdmin` | `{"user_id":"<id-or-username>","admin":true}` |
| DeleteUser | `/write/DeleteUser` | `{"user":"alice"}` |
| CreateTag | `/write/CreateTag` | `{"name":"prod","color":"Slate"}`（`color` 可选） |
| CloseAlert | `/write/CloseAlert` | `{"id":"<alert-id>"}` |
| RunProcedure | `/execute/RunProcedure` | `{"procedure":"nightly"}` |
| RunAction | `/execute/RunAction` | `{"action":"cleanup","args":{"VAR1":"val1"}}` |

说明：
- `/write/Update<Resource>` 的 `config` 只更新传入字段（partial 合并）；返回更新后的资源。若更换 Stack/Deployment 所属 Server，会在旧服务器清理资源。
- `/write/Create<Resource>` 通常 `name` 必填、`config` 可选；`Partial*Config` 的可用字段见 [resources.md](resources.md)。
- 修改用户密码、secret 变量等敏感数据时，避免在 shell 间明文传递；使用 stdin/环境变量/受保护文件构造请求体，并在输出中脱敏。
- 具体字段名与 required 列表以 `komodo.json` 的 `components.schemas` 为准；某些操作（如 UpdateUserBasePermissions、UpdatePermissionOnTarget、CreateServiceUser）字段较多，先查 schema 再构造。

## km 未覆盖资源速查

| 资源 | 常用操作 |
| --- | --- |
| Variables | `read/ListVariables`、`read/GetVariable`、`write/CreateVariable`、`write/UpdateVariableValue`、`write/UpdateVariableDescription`、`write/UpdateVariableIsSecret`、`write/DeleteVariable` |
| Users | `read/ListUsers`、`read/FindUser`、`read/GetUsername`、`write/CreateLocalUser`、`write/CreateServiceUser`、`write/UpdateUserAdmin`、`write/UpdateUserBasePermissions`、`write/EndUserSessions`、`write/DeleteUser` |
| User Groups | `read/ListUserGroups`、`read/GetUserGroup`、`write/CreateUserGroup`、`write/RenameUserGroup`、`write/DeleteUserGroup`、`write/AddUserToUserGroup`、`write/RemoveUserFromUserGroup`、`write/SetUsersInUserGroup`、`write/SetEveryoneUserGroup` |
| Permissions | `read/ListPermissions`、`read/GetPermission`、`read/ListUserTargetPermissions`、`write/UpdatePermissionOnResourceType`、`write/UpdatePermissionOnTarget` |
| Tags | `read/ListTags`、`read/GetTag`、`write/CreateTag`、`write/RenameTag`、`write/UpdateTagColor`、`write/DeleteTag` |
| Alerts | `read/ListAlerts`、`read/GetAlert`、`write/CloseAlert` |
| Docker 资源 | `read/ListContainers`、`read/ListAllContainers`、`read/InspectContainer`、`read/ListImages`、`read/ListVolumes`、`read/ListNetworks`、`read/ListSwarmServices` 等；写操作多在 `execute/*` 或 `/write/CreateNetwork` |
| 文件内容 | `write/WriteStackFileContents`、`write/WriteBuildFileContents`、`write/WriteSyncFileContents` |
| 终端管理 | `read/ListTerminals`、`write/CreateTerminal`、`write/DeleteTerminal`、`write/DeleteAllTerminals`、`write/BatchDeleteAllTerminals` |

## 端点目录摘要（基于 komodo.json OpenAPI 2.4.0）

完整路径为 `/read/<Operation>`、`/write/<Operation>`、`/execute/<Operation>`，即下列操作名前缀对应 tag。可在 `komodo.json` 中检索对应路径与 schema。

### read 146
- **Export**：ExportAllResourcesToToml, ExportResourcesToToml
- **Find**：FindUser
- **Get**：GetAction, GetActionActionState, GetActionsSummary, GetAlert, GetAlerter, GetAlertersSummary, GetBuild, GetBuildActionState, GetBuildMonthlyStats, GetBuilder, GetBuildersSummary, GetBuildsSummary, GetContainerLog, GetContainersSummary, GetCoreInfo, GetDeployment, GetDeploymentActionState, GetDeploymentContainer, GetDeploymentLog, GetDeploymentStats, GetDeploymentsSummary, GetGitProviderAccount, GetHistoricalServerStats, GetImageRegistryAccount, GetPeripheryInformation, GetPermission, GetProcedure, GetProcedureActionState, GetProceduresSummary, GetRepo, GetRepoActionState, GetReposSummary, GetResourceMatchingContainer, GetResourceSync, GetResourceSyncActionState, GetResourceSyncsSummary, GetServer, GetServerActionState, GetServerResourceCounts, GetServerState, GetServersSummary, GetStack, GetStackActionState, GetStackLog, GetStacksSummary, GetSwarm, GetSwarmActionState, GetSwarmServiceLog, GetSwarmsSummary, GetSystemInformation, GetSystemStats, GetTag, GetUpdate, GetUserGroup, GetUsername, GetVariable, GetVersion
- **Inspect**：InspectContainer, InspectDeploymentContainer, InspectDeploymentSwarmService, InspectImage, InspectNetwork, InspectStackContainer, InspectStackSwarmInfo, InspectStackSwarmService, InspectSwarm, InspectSwarmConfig, InspectSwarmNode, InspectSwarmSecret, InspectSwarmService, InspectSwarmStack, InspectSwarmTask, InspectVolume
- **List**：ListActions, ListActiveResources, ListAlerters, ListAlerts, ListAllContainers, ListAllStackServices, ListApiKeys, ListApiKeysForServiceUser, ListBuildVersions, ListBuilders, ListBuilds, ListCommonBuildExtraArgs, ListCommonDeploymentExtraArgs, ListCommonStackBuildExtraArgs, ListCommonStackExtraArgs, ListComposeProjects, ListContainers, ListDeployments, ListGitProviderAccounts, ListGitProvidersFromConfig, ListImageHistory, ListImageRegistriesFromConfig, ListImageRegistryAccounts, ListImages, ListLoginRecords, ListNetworks, ListOnboardingKeys, ListPermissions, ListProcedures, ListRepos, ListResourceSyncs, ListSchedules, ListSecrets, ListServers, ListSigningKeys, ListSigningKeysForServiceUser, ListStackServices, ListStacks, ListSwarmConfigs, ListSwarmNetworks, ListSwarmNodes, ListSwarmSecrets, ListSwarmServices, ListSwarmStacks, ListSwarmTasks, ListSwarms, ListSystemProcesses, ListTags, ListTerminals, ListUpdates, ListUserGroups, ListUserTargetPermissions, ListUsers, ListVariables, ListVolumes
- **ListFull**：ListFullActions, ListFullAlerters, ListFullBuilders, ListFullBuilds, ListFullDeployments, ListFullProcedures, ListFullRepos, ListFullResourceSyncs, ListFullServers, ListFullStacks, ListFullSwarms
- **Search**：SearchContainerLog, SearchDeploymentLog, SearchStackLog, SearchSwarmServiceLog
### write 119
- **Add**：AddUserToUserGroup
- **Batch**：BatchCheckDeploymentForUpdate, BatchCheckStackForUpdate, BatchDeleteAllTerminals
- **Close**：CloseAlert
- **Commit**：CommitSync
- **Copy**：CopyAction, CopyAlerter, CopyBuild, CopyBuilder, CopyDeployment, CopyProcedure, CopyRepo, CopyResourceSync, CopyServer, CopyStack, CopySwarm
- **Create**：CreateAction, CreateAlerter, CreateApiKeyForServiceUser, CreateBuild, CreateBuilder, CreateDeployment, CreateDeploymentFromContainer, CreateGitProviderAccount, CreateImageRegistryAccount, CreateLocalUser, CreateNetwork, CreateOnboardingKey, CreateProcedure, CreateRepo, CreateResourceSync, CreateServer, CreateServiceUser, CreateSigningKeyForServiceUser, CreateStack, CreateSwarm, CreateTag, CreateTerminal, CreateUserGroup, CreateVariable
- **Delete**：DeleteAction, DeleteAlerter, DeleteAllTerminals, DeleteApiKeyForServiceUser, DeleteBuild, DeleteBuilder, DeleteDeployment, DeleteGitProviderAccount, DeleteImageRegistryAccount, DeleteOnboardingKey, DeleteProcedure, DeleteRepo, DeleteResourceSync, DeleteServer, DeleteSigningKeyForServiceUser, DeleteStack, DeleteSwarm, DeleteTag, DeleteTerminal, DeleteUser, DeleteUserGroup, DeleteVariable
- **Other**：CheckDeploymentForUpdate, CheckStackForUpdate, EndUserSessions
- **Push**：PushRecentlyViewed
- **Refresh**：RefreshBuildCache, RefreshRepoCache, RefreshResourceSyncPending, RefreshStackCache
- **Remove**：RemoveUserFromUserGroup
- **Rename**：RenameAction, RenameAlerter, RenameBuild, RenameBuilder, RenameDeployment, RenameProcedure, RenameRepo, RenameResourceSync, RenameServer, RenameStack, RenameSwarm, RenameTag, RenameUserGroup
- **Rotate**：RotateServerKeys
- **Set**：SetEveryoneUserGroup, SetLastSeenUpdate, SetUsersInUserGroup
- **Update**：UpdateAction, UpdateAlerter, UpdateApiKey, UpdateBuild, UpdateBuilder, UpdateDeployment, UpdateGitProviderAccount, UpdateImageRegistryAccount, UpdateOnboardingKey, UpdatePermissionOnResourceType, UpdatePermissionOnTarget, UpdateProcedure, UpdateRepo, UpdateResourceMeta, UpdateResourceSync, UpdateServer, UpdateServerPublicKey, UpdateServiceUserDescription, UpdateSigningKey, UpdateStack, UpdateSwarm, UpdateTagColor, UpdateUserAdmin, UpdateUserBasePermissions, UpdateVariableDescription, UpdateVariableIsSecret, UpdateVariableValue
- **Write**：WriteBuildFileContents, WriteStackFileContents, WriteSyncFileContents
### execute 82
- **Backup**：BackupCoreDatabase
- **Batch**：BatchBuildRepo, BatchCloneRepo, BatchDeploy, BatchDeployStack, BatchDeployStackIfChanged, BatchDestroyDeployment, BatchDestroyStack, BatchPullRepo, BatchPullStack, BatchRunAction, BatchRunBuild, BatchRunProcedure
- **Build**：BuildRepo
- **Cancel**：CancelAction, CancelBuild, CancelDeploy, CancelProcedure, CancelRepoBuild, CancelStackDeploy
- **Clear**：ClearRepoCache
- **Clone**：CloneRepo
- **Create**：CreateSwarmConfig, CreateSwarmSecret
- **Delete**：DeleteImage, DeleteNetwork, DeleteVolume
- **Deploy**：Deploy, DeployStack, DeployStackIfChanged
- **Destroy**：DestroyContainer, DestroyDeployment, DestroyStack
- **Global**：GlobalAutoUpdate
- **Pause**：PauseAllContainers, PauseContainer, PauseDeployment, PauseStack
- **Prune**：PruneBuildx, PruneContainers, PruneDockerBuilders, PruneImages, PruneNetworks, PruneSystem, PruneVolumes
- **Pull**：PullDeployment, PullRepo, PullStack
- **Remove**：RemoveSwarmConfigs, RemoveSwarmNodes, RemoveSwarmSecrets, RemoveSwarmServices, RemoveSwarmStacks
- **Restart**：RestartAllContainers, RestartContainer, RestartDeployment, RestartStack
- **Rotate**：RotateAllServerKeys, RotateCoreKeys, RotateEncryptionKey, RotateSwarmConfig, RotateSwarmSecret
- **Run**：RunAction, RunBuild, RunProcedure, RunStackService, RunSync
- **Send**：SendAlert
- **Start**：StartAllContainers, StartContainer, StartDeployment, StartStack
- **Stop**：StopAllContainers, StopContainer, StopDeployment, StopStack
- **Test**：TestAlerter
- **Unpause**：UnpauseAllContainers, UnpauseContainer, UnpauseDeployment, UnpauseStack
- **Update**：UpdateSwarmNode

