# Stalwart JMAP API 与监听器操作参考

> 加载时机：需要手动操作 Stalwart 管理 API 时（添加监听器、多域名登录修复、查配置等），先读本文再拼请求。

## 通用请求格式

所有请求：`POST http://127.0.0.1:8080/jmap/`，Basic 认证，`Content-Type: application/json`，body 含 `"using": ["urn:ietf:params:jmap:core", "urn:stalwart:jmap"]`。

## 方法速查表

| 操作 | 方法 | 关键参数 |
|---|---|---|
| 提交初始化 | `x:Bootstrap/set` | defaultHostname, defaultDomain |
| 查域名 | `x:Domain/query` / `x:Domain/get` | dnsZoneFile 含全部 DNS 记录 |
| 创建证书 | `x:Certificate/set` | certificate/privateKey 用 `{"@type":"File","filePath":...}` |
| 切换 Manual 证书 | `x:Domain/set` | certificateManagement: `{"@type":"Manual"}` |
| 重载证书 | `x:Action/set` | `{"@type":"ReloadTlsCertificates"}` |
| 设 clientIpSource | `x:Http/set` | clientIpSource: "xForwardedFor" |
| 创建账户 | `x:Account/set` | @type: "User", credentials 对象编码 |
| 查监听器 | `x:NetworkListener/query` | bind/protocol/implicitTls |
| 添加监听器 | `x:NetworkListener/set` (create) | 587 等；implicitTls: false；**需重启容器生效** |
| 重载配置 | `x:Action/set` | `{"@type":"ReloadSettings"}`（SystemSettings 等运行时配置变更需触发） |

## 添加 587 监听器（STARTTLS 提交，实测验证）

部分客户端/企业策略强制 587。JMAP API 添加（**监听器变更不动态生效，必须重启容器**）：

```bash
curl -s -X POST http://127.0.0.1:8080/jmap/ -u "admin@example.com:<密码>" \
  -H 'Content-Type: application/json' -d '{
  "using": ["urn:ietf:params:jmap:core", "urn:stalwart:jmap"],
  "methodCalls": [[
    "x:NetworkListener/set",
    {"accountId": "admin", "create": {
      "submission587": {
        "name": "submission587",
        "bind": {"[::]:587": true},
        "protocol": "smtp",
        "useTls": true,
        "implicitTls": false,
        "tlsClientAuth": {"@type": "Disabled"}
      }
    }, "c1"]
  }]
}'
# 关键：implicitTls: false（STARTTLS，区别于 465 的 true）；bind 用 [::]:587
docker compose restart   # 必须重启，约 15s 中断
# 验证：220 banner → swaks --tls 完整会话（235 Auth → 250 queued）
```

> 143/110 同理：protocol 改 `imap`/`pop3`，implicitTls: false。

## 多域名管理后台登录（受信主机名，实测结论）

WebUI 的 `oauth-client.json` 仅在**受信主机名**下返回 200（受信 = `STALWART_PUBLIC_URL` 主机 + `services` 协议槽位主机）。新域名反代后报「无法验证该应用的注册信息」的修复：

```bash
# 1. 写入槽位（单值字符串，不支持数组）
curl -s -X POST http://127.0.0.1:8080/jmap/ -u "admin@example.com:<密码>" \
  -H 'Content-Type: application/json' -d '{"using":["urn:ietf:params:jmap:core","urn:stalwart:jmap"],"methodCalls":[["x:SystemSettings/set",{"accountId":"admin","update":{"singleton":{"services":{"jmap":{"hostname":"<新域名>","cleartext":false}}}}},"c1"]]}'
# 2. 必须触发 ReloadSettings 才生效（容器启动时构建受信列表，运行时变更需重载）
curl -s -X POST http://127.0.0.1:8080/jmap/ -u "admin@example.com:<密码>" \
  -H 'Content-Type: application/json' -d '{"using":["urn:ietf:params:jmap:core","urn:stalwart:jmap"],"methodCalls":[["x:Action/set",{"accountId":"admin","create":{"r":{"@type":"ReloadSettings"}}},"c1"]]}'
```

> **局限（实测）**：`STALWART_PUBLIC_URL` 全局唯一决定发现文档 issuer，第二域名即使受信，其 WebUI 仍拿主域名的 authorize/token 端点（跨域，issuer 不自洽）。**推荐替代**：nginx 反代新域名时改写 `proxy_set_header Host <主域名>`，Stalwart 视角全部来自主域名，全链路天然自洽，无需任何 Stalwart 配置。
>
> 注册 OAuthClient（full scope + URL clientId）方案**无效**——oauth-client.json 的 200/404 由受信主机名决定，与 OAuthClient 注册无关（已实测验证并清理）。