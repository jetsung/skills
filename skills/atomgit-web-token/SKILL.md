---
name: atomgit-web-token
description: "获取 atomgit.com 网页登录态中的 GITCODE_ACCESS_TOKEN，并可通过 MirGit MCP 刷新 AtomGit 平台账号的网页令牌。流程：先确保 sctl MCP（ScriptCat）已连接、安装或复用 atomgit-web-token 后台脚本，再运行脚本从 GM_log 读取密钥，最后用 MirGit MCP (list_platforms + update_platform) 核对账号并在用户二次确认后同步 web_token。当用户要求获取/复制/刷新 atomgit 令牌、GITCODE_ACCESS_TOKEN，或要求把网页令牌同步到 MirGit 的 AtomGit 账号时使用。"
compatibility: "需 sctl daemon 与 ScriptCat 扩展在线（无需配对 sctl Browser）、MirGit MCP 可用，且可访问脚本 gist raw 地址与 atomgit.com"
metadata:
  version: "0.1.0"
---

# 获取 AtomGit 网页令牌（GITCODE_ACCESS_TOKEN）

分三步完成：**连接 sctl MCP 并就绪脚本 → 调用脚本获取密钥 → 用 MirGit MCP 核对账号并经用户二次确认后同步网页令牌**。

## 所需 MCP 配置（不含密钥值）

本 SKILL 使用两个 MCP 服务器，以下为 `mcpServers` 下的**脱敏配置模板**（具体路径、实例名、域名与令牌按部署环境填写，密钥只引用环境变量，不写明文）。

**1. `scriptcat`（sctl MCP）** — 提供 `mcp__scriptcat__*`，用于安装、运行脚本及读取日志。依赖本机 `sctl` CLI、已运行的 `sctl serve` 与通过 External Access 配对的 ScriptCat 扩展。官方文档：<https://docs.scriptcat.org/docs/use/sctl/#install>

```json
"scriptcat": {
  "type": "stdio",
  "command": "<sctl 绝对路径>",
  "args": ["mcp", "--name", "<实例名>"]
}
```

`command` 须为绝对路径（不要用 `~`）；`--name` 仅为审计标签，可按宿主自定义；不要用会向 stdout 打印内容的包装脚本启动 `sctl`，以免破坏 MCP 流量。

**2. `mirgit`** — 提供 `mcp__mirgit__list_platforms`，用于比对 AtomGit 平台账号的网页令牌。MCP 端点位于根路径 `/mcp`（不在 `/api` 下），使用 Bearer 令牌认证；本地默认 `http://127.0.0.1:18686/mcp`，公网部署经 TLS 反代暴露 `/mcp`。配置参考：<https://mirgit.gcli.cn/05-api/#_8>

```json
"mirgit": {
  "type": "http",
  "url": "<MirGit MCP 地址>",
  "headers": {
    "Authorization": "Bearer ${MIRGIT_TOKEN}"
  }
}
```

`MIRGIT_TOKEN` 由宿主环境注入（即 MirGit 设置页生成的访问令牌，与受保护 REST API 共用同一令牌）；长操作可能耗时数十秒，客户端超时需相应放宽。

## 前提与连接检查（不要误判）

本 SKILL 通过 sctl MCP 暴露的 `mcp__scriptcat__*` 与 `mcp__mirgit__*` 工具工作，不绑定特定宿主。若宿主采用延迟工具加载，先加载工具 schema 再调用（如 CodeBuddy 用 `ToolSearch` + `DeferExecuteTool`）。

1. 加载并探测：`mcp__scriptcat__scripts_list`、`scripts_install_request`、`scripts_run`、`scripts_logs`、`scripts_delete_request`、`scripts_edit_request`，先调用 `scripts_list`。
2. 若调用报连接错误，按顺序排查：
   - 在宿主 MCP 客户端重连 sctl MCP（CodeBuddy 中可执行 `/mcp`）；
   - `sctl status` 应显示 daemon 运行中且 `scriptcats: chrome-… online`；
   - MCP 配置中 sctl 的实例名（如 `--name`）与当前在线实例一致。
3. **关键区分**：`mcp__scriptcat__cookies` / `tabs_*` 需要配对 *sctl Browser* 扩展，返回 `NO_BROWSER_CONNECTED` 是正常现象；而 `scripts_*` 走已在线的 **ScriptCat** 实例，**不需要**配对 sctl Browser，也不应引导用户去装 sctl Browser 只为拿这个 token。浏览器 Cookie 数据库本身是 AES-256-GCM 加密，不要试图直接硬解。

## 第 1 步：确保脚本已安装且启用

脚本统一从 gist 地址安装/更新，**不写死本地路径，也不在 SKILL 中保存源码副本**：

- `SCRIPT_URL = <atomgit-web-token.user.js 的 gist raw URL>`
- `@name = atomgit-web-token`、`@version = 0.1.0`；`@namespace` 与已安装 uuid 以 `scripts_list` / gist 中的实际值为准，不在 SKILL 中写死实例标识。

在 `scripts_list` 结果中查找该脚本：
- 已存在且 `enabled: true`：记下 uuid，进入第 2 步；若版本与 `SCRIPT_URL` 中的版本不一致，用 `scripts_install_request({ url: SCRIPT_URL })` 更新（或依赖 `@updateURL` 自动更新）。
- 不存在：用 `scripts_install_request({ url: SCRIPT_URL })` 从上述地址安装。

脚本要点（以 `SCRIPT_URL` 的实际内容为准）：`@background` + `@connect atomgit.com` + `@grant GM_cookie / GM_log / GM_setClipboard / GM_registerMenuCommand`；通过 `GM_cookie.list` 读取 `GITCODE_ACCESS_TOKEN`，`GM_log` 输出完整值与脱敏信息，并提供菜单项「复制 atomgit GITCODE_ACCESS_TOKEN」手动复制。

安装/编辑陷阱（否则会报 `INTERNAL_ERROR`）：
- `@connect atomgit.com` 必须声明，否则 `GM_cookie.list` 报 `hostname must be in the definition of connect`。
- ScriptCat **不允许同一 `@name` + `@namespace` 在页面脚本与 `@background` 之间切换**（script type mismatch）。因此脚本必须保留 `@background`，手动复制入口通过 `GM_registerMenuCommand` 的菜单项提供，而不是页面浮窗按钮。
- 直接用 `scripts_install_request` 覆盖同名、但类型不同的脚本会报 `INTERNAL_ERROR`。同为 background 时可直接 upsert（或用 `url` 更新）；若需改类型，先 `scripts_delete_request` 再 `scripts_install_request`。
- 元数据小改动可用 `scripts_edit_request` 做精确文本替换（比整份覆盖更稳）。

## 第 2 步：调用脚本获取密钥

1. `scripts_run({ uuid, timeoutMs: 20000 })` 触发一次后台运行。由于脚本 `return new Promise(...)` 等到 `GM_cookie` 回调结束才 settle，返回的 `logs` 通常已直接包含 `GITCODE_ACCESS_TOKEN=<jwt>` 与 `TOKEN_INFO=...`。
2. 若 `scripts_run` 的 `logs` 中未出现该行，再用 `scripts_logs({ uuid, since: <startedAt - 2000>, limit: 50 })` 读取；`TOKEN_INFO=<前缀>***<尾号> (len=<长度>)` 用于快速核对，`TOKEN_ERROR=` / `TOKEN_NOT_FOUND` 表示失败或未登录 atomgit.com。
3. `GM_log` 由 service_worker 异步写入，日志可能稍晚落盘；首次没查到时再查一次即可，不要循环轮询。
4. 用户也可以手动在 ScriptCat 菜单点击「复制 atomgit GITCODE_ACCESS_TOKEN」复制完整密钥（复制动作也会写入 `TOKEN_COPIED=true`）。
5. 若 `TOKEN_NOT_FOUND`：请用户在浏览器打开 https://atomgit.com 完成登录，再重试第 2 步。

该令牌是 JWT（HS512），payload 中 `sub` 为账号名、`iat`/`exp` 为签发与过期时间（约 24 小时有效）。

安全要求：完整密钥属于凭据，只在用户明确要求查看时输出；不得写入仓库文件、提交记录或长期记忆。

## 第 3 步：用 MirGit MCP 同步网页令牌

按宿主方式加载并调用 `mcp__mirgit__list_platforms`，找到 `platform_type == "atomgit"` 或 `web_url == "https://atomgit.com"` 的平台条目，读取其 `id`、`username`、`has_web_token`。

判断与刷新：
1. 解出 JWT payload，核对 `sub` 与平台 `username` 是否同一账号；不同则提示账号不匹配，不要写入。
2. `masked_token` 是**平台 API 令牌**的脱敏尾号，不是网页令牌；MCP 不暴露网页令牌尾号，只能由 `has_web_token` 判断是否存在。因此**不要用 JWT 尾号与 `masked_token` 比对**来推断网页令牌是否一致。
3. **二次确认（写入前必须）**：即使用户先前要求刷新，也必须先向用户展示目标平台（名称、`id`、`username`）、`has_web_token` 与新令牌有效期，并明确询问是否确认用该令牌更新 MirGit 网页令牌（如使用 `AskUserQuestion` 或等价确认）。未收到明确同意前**不得**调用 `mcp__mirgit__update_platform`；用户拒绝或只要求查询时直接止步，不做任何写入。
4. 得到明确确认后，调用 `mcp__mirgit__update_platform`，只传 `{"id": <平台 id>, "web_token": <第 2 步获取的 GITCODE_ACCESS_TOKEN>}`：部分更新，`token` 与其他字段留空/省略即沿用原值；返回脱敏 `PlatformView`（`has_web_token: true`，不含明文令牌）。
5. 若用户只需要检查而不需要写入，报告账号匹配情况、`has_web_token` 与令牌有效期，不执行更新。

## 输出格式建议

简明给出：令牌来源与获取方式、完整密钥（仅在用户要求时）、`sub` 与有效期、MirGit AtomGit 平台账号匹配与网页令牌同步结果（含 `has_web_token`，不回显明文）。
