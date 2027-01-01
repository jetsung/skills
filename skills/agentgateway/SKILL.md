---
name: agentgateway
description: 配置、排查和扩展 agentgateway（MCP/LLM/A2A 网关）时使用。涵盖：新增带认证头的 MCP 上游服务器（顶层简化 mcp 块 + endpoints）、入站 API Key 认证、存储模式与 UI 配置持久化、启动报错排查（binds 弃用、host/path 校验、OIDC_COOKIE_SECRET、route not found 等）。当用户提到 agentgateway、MCP 网关、mcp targets、endpoints、requestHeaderModifier、/srv/agentgateway 或 /etc/komodo/stacks/agentgateway 时加载。
license: MIT
compatibility: 需要 docker + compose plugin；面向本机既有部署（/etc/komodo/stacks/agentgateway 与 /srv/agentgateway 挂载、sharenet 网络、容器名 agentgateway）；curl 用于端点连通性验证。
metadata:
  author: jetsung
  version: "1.0.0"
  upstream: https://github.com/agentgateway/agentgateway
  docs: https://agentgateway.dev/docs/standalone/latest/
---

# agentgateway 配置指南

本机部署：Docker Compose，项目目录 `/etc/komodo/stacks/agentgateway`（komodo stack），网关数据/配置挂载 `/srv/agentgateway` → 容器 `/config`。

- 完整教程（由 awesome-compose README 维护）：`/root/data/awesome-compose/agentgateway/README.md`
- 官方文档：https://agentgateway.dev/docs/standalone/latest/ ；schema：https://agentgateway.dev/schema/config
- 访问地址：MCP `http://172.19.0.219:3000/<端点路径>`，LLM/UI `http://172.19.0.219:4000`（sharenet，固定 IP，无宿主机端口映射）；后台 UI：`http://172.19.0.219:4000/ui`（OIDC 登录）
- 存储模式：`file`（默认）—— UI 修改直接写回 config.yaml，改完即生效无需重启

## 关键文件

| 文件 | 作用 |
|---|---|
| `/srv/agentgateway/config.yaml` | 生效的网关配置（gateways/llm/ui/mcp）；MCP 入站密钥与各上游令牌均明文写在此处，可直接改、也可通过后台 UI 修改（file 模式自动保存） |
| `/etc/komodo/stacks/agentgateway/.env` | 仅基础环境变量（OIDC_COOKIE_SECRET、TZ 等），不再存放 MCP 密钥或上游令牌 |
| `/etc/komodo/stacks/agentgateway/compose.override.yaml` | 挂载 /srv/agentgateway，ports 已 reset，接入 sharenet |

## 新增带认证的 MCP 上游（以 flarum 为例）

MCP 使用顶层简化 `mcp:` 块 + `endpoints`（每上游一个独立路径），**不用 `routes` 路由级配置**——后台 UI 的 MCP Servers 页面管理的就是简化块，改完可直接在 UI 里维护（file 模式自动保存）。

1. `config.yaml` 的 `mcp.endpoints` 追加一个端点（参照现有 `/flarum`），上游令牌直接写明文：

```yaml
mcp:
  gateways: mcp               # 挂到 3000 端口的 mcp 网关（endpoints 必须有 gateways）
  endpoints:
  - path: /xxx                 # 每个上游独立路径，客户端连 http://172.19.0.219:3000/xxx
    targets:
    - name: xxx
      mcp:
        host: https://example.com/mcp   # 必须完整 URL，含路径
    policies:
      requestHeaderModifier:
        set:
          Authorization: Bearer <令牌>  # 转发前覆盖认证头；每端点仅一个 target，令牌互不串用
```

   **endpoints 验证规则**（源码核实）：
   - 必须设置 `mcp.gateways`（否则启动报错 `mcp.endpoints requires mcp.gateways`）
   - path 必须是 URL 路径，以 `/` 开头，不能是 `/`
   - 路径不能重复、不能重叠、不能与内置路径（如 `/mcp`、`/sse`）冲突

   本机 sharenet 网络内的 docker 上游直接用容器别名（同网免 TLS），如 mirgit：`host: http://mirgit:18686/mcp`。

2. 验证（返回 200 即成功）：

```bash
curl -sS -w '\nHTTP %{http_code}\n' -X POST http://172.19.0.219:3000/<端点路径> \
  -H "Authorization: Bearer <入站密钥，见 config.yaml gateways.mcp.apiKey>" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"test","version":"0"}}}'
```

   **注意**：file 模式下 UI 保存会自动重载配置，无需手动重启；手动改文件后如需立即生效，执行 `docker compose up -d --force-recreate`（热重载不覆盖环境变量，但当前配置已无 `${VAR}` 引用）。

## 入站认证（保护 MCP 端点）

3000 端口 `mcp` 网关已启用 apiKey strict 模式，客户端必须携带 `Authorization: Bearer <入站密钥>`（密钥在 `config.yaml` 的 `gateways.mcp.apiKey`，可直接改或通过后台 UI 修改）。多客户端可追加 `keys` 列表项。入站密钥与上游令牌互不干扰：端点级 `requestHeaderModifier.set` 转发前覆盖 `Authorization` 头。

## MCP 会话管理

Agentgateway 自动管理 stateful MCP 会话（streamable HTTP）：
- 首次 `initialize` 返回 `Mcp-Session-Id` 头，会话绑定到特定后端
- 后续请求携带 session ID 自动路由到同一后端
- Session ID 使用 AES-256-GCM 加密（密钥来源优先级：`SESSION_KEY` 环境变量 > `config.session.key` > 自动生成保存到 config.yaml）
- 会话 TTL 默认 30 分钟（`config.mcp.sessionTtl`），过期后携带 session ID 的请求会尝试从上游恢复会话

如需无状态模式（每个请求独立、不返回 session ID），在 `mcp` 块设置 `statefulMode: stateless`。

## 存储模式与配置持久化

当前部署使用 `file` 模式（默认）：
- UI 和配置资源 API 的修改直接写回 `/srv/agentgateway/config.yaml`
- 写回时保留 schema 注释和手动添加的注释（in-place 编辑）
- 启动时若无 session key，会自动生成并写入 `config.session.key` 字段

其他模式（如需切换）：
- `hybrid`：配置文件只读基线，UI 修改存入数据库（`config.database.url`），读取时合并——适合配置纳入版本控制的场景
- `readOnly`：拒绝所有写入（UI 返回 403 `UI is configured as read-only`）

切换模式需修改 `config.storage.mode` 并重启容器（`config` 段启动时应用）。

## 硬性规则与常见坑（踩过的）

- **`binds` 已弃用且与 `gateways:` 共存时被静默忽略**——只用各配置块的 `gateways:` 字段挂接网关；
- **MCP 只用顶层简化 `mcp:` 块（`endpoints` 提供独立路径）**——不要往 `routes` 加 MCP 路由：后台 UI 只管理简化块，且端点级 `policies.requestHeaderModifier` 支持注入认证头（每端点单 target 时令牌不会串用）；
- **`mcp.endpoints` 必须设置 `gateways`**——否则启动报错 `mcp.endpoints requires mcp.gateways`；
- **endpoint path 验证**——必须以 `/` 开头、不能是 `/`、不能重复/重叠/与内置路径冲突；
- **`mcp.host` 必须是完整 URL**（含路径）。拆成 `host` + `path` 会报 `if port or path is set, both must be set; otherwise, use only host`；
- **`${VAR}` 引用的环境变量缺失即启动失败**（`error looking key 'VAR' up`），反复重启；改 `.env` 后必须 `--force-recreate`（热重载不覆盖环境变量）。当前 config.yaml 已无 `${VAR}` 引用，密钥均为明文；
- **`ui.policies.oidc` 存在时必须有 `OIDC_COOKIE_SECRET`**（`openssl rand -hex 32`）；
- **`404 route not found`** 多为容器读的不是你以为的配置文件——先 `docker inspect agentgateway --format '{{json .Mounts}}'` 确认挂载源，再用容器内 admin API 核对：`docker run --rm --network container:agentgateway curlimages/curl -s http://127.0.0.1:15000/config_dump`；
- `401 invalid_token` = 路由和头注入已生效，但上游令牌无效/过期，检查 `config.yaml` 对应 endpoint 的 `Authorization`；
- `503 no backends available` = 路由的 `backends: - backend: <名称>` 引用了不存在的后端（UI 可能写出这种不完整路由），补全为内联 `mcp.targets` 即可；
- **UI 修改配置失败时**——file 模式下若配置验证不通过，保存会失败但文件不变；UI 显示 `Configuration reload failed` 横幅，运行时继续使用上一个有效配置，修复文件后自动重试；
- MCP 客户端连接 `http://172.19.0.219:3000/<端点路径>` 时需带 `Authorization: Bearer <入站密钥>`（见 config.yaml `gateways.mcp.apiKey`），且 POST 请求的 `Accept` 头必须同时包含 `application/json` 和 `text/event-stream`（否则返回 406）。

## LLM 部分（4000 端口）

配置在 `llm` 块（models/providers/policies），OpenAI 兼容接口 `/v1/chat/completions`，客户端密钥在 `llm.policies.apiKey`（strict 模式）。UI 见上文访问地址（OIDC 登录）。

## 运维命令速查

```bash
# 查看运行时状态（含存储模式）
docker run --rm --network container:agentgateway curlimages/curl -s http://127.0.0.1:15000/api/runtime | python3 -m json.tool

# 查看生效配置（含数据库覆盖层）
docker run --rm --network container:agentgateway curlimages/curl -s http://127.0.0.1:15000/api/config/effective | python3 -m json.tool

# 查看配置 dump（调试用）
docker run --rm --network container:agentgateway curlimages/curl -s http://127.0.0.1:15000/config_dump

# 重启容器（配置变更或环境变量变更后）
cd /etc/komodo/stacks/agentgateway && docker compose up -d --force-recreate

# 查看启动日志（排查配置加载错误）
docker logs --tail 50 agentgateway

# 验证 MCP 端点连通性
curl -sS -w '\nHTTP %{http_code}\n' -X POST http://172.19.0.219:3000/<端点路径> \
  -H "Authorization: Bearer <入站密钥>" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"test","version":"0"}}}'
```