---
name: stalwart-deploy
description: 快速部署 Stalwart 邮件服务器（Docker Compose + nginx 反代 + DNS + 证书 + 账户）并管理运行中的部署（添加监听器、邮箱账户、测试收发、排障）。当用户提到部署邮件服务器、stalwart、邮件服务搭建、JMAP 服务器、自建邮箱、SMTP/IMAP 服务，或邮件服务器收发异常排查时使用。
license: MIT
compatibility: Requires docker + compose plugin; nginx for reverse proxy; curl + python3 for JMAP API
metadata:
  author: jetsung
  version: "1.2"
---

# Stalwart 邮件服务器快速部署

一键部署 Stalwart 邮件服务器：Docker 容器 → bootstrap 初始化 → nginx 反代 → DNS 记录 → TLS 证书 → 用户账户 → 端到端验证。

配套脚本（相对本 SKILL 目录）：`scripts/stalwart-deploy.sh`

## 前置条件

| 项目 | 要求 |
|---|---|
| Docker | Docker Engine + Compose 插件 |
| 公网 IP | 静态 IP，25 端口双向放行 |
| 域名 | 邮件域（`example.com`）+ 主机名（`mail.example.com`）解析到本机 |
| DNS API | Cloudflare API token（Zone/DNS/Edit 权限）或其他 DNS 托管 |
| TLS 证书 | 通配符或单域名证书（fullchain + key），或走 ACME |
| nginx | 用于反向代理（可选，也可直连） |

## 快速开始（交互式）

```bash
bash scripts/stalwart-deploy.sh interactive
```

脚本会逐步引导：输入域名/IP/证书路径 → 自动完成全部部署。

## 快速开始（一行命令，全参数）

```bash
bash scripts/stalwart-deploy.sh deploy \
  --hostname mail.example.com \
  --domain example.com \
  --public-ip 1.2.3.4 \
  --cert /path/to/fullchain.pem \
  --key /path/to/privkey.pem \
  --cf-token <cloudflare-api-token> \
  --cf-zone-id <zone-id> \
  --sharenet-name sharenet \
  --container-ip 172.19.0.200
```

脚本环境变量默认值（可覆盖）：`DEPLOY_DIR=/srv/dockers/stalwart`（部署目录，`--deploy-dir`）、`SHARENET_NAME=sharenet`（外部 Docker 网络，不存在会尝试创建）、`CONTAINER_IP=172.19.0.200`（容器固定 IP）、`NGINX_CONF_DIR=/etc/nginx/conf.d`、`NGINX_UPSTREAM_FILE=/etc/nginx/extend/upstreams.conf`。

## 脚本子命令

| 命令 | 作用 |
|---|---|
| `interactive` | 交互式引导部署（推荐首次使用） |
| `deploy` | 全参数一步部署（CI/自动化） |
| `status` | 检查当前部署状态（容器/端口/DNS/证书） |
| `add-user <用户名> <域名> <密码>` | 创建邮箱账户 |
| `send-test <发件地址> <密码> [收件地址]` | 发送测试邮件验证（默认自发自收） |
| `destroy` | 停止并清理部署（数据卷保留，需确认） |

## 部署流程详解

### 阶段 1：容器启动与 bootstrap 初始化

1. 生成 `compose.override.yaml`（命名卷持久化 + sharenet 网络 + 固定 IP + `STALWART_PUBLIC_URL`）
2. `docker compose up -d` 启动 bootstrap 模式
3. 从 `docker logs` 提取临时管理员密码
4. 通过 JMAP API `x:Bootstrap/set` 提交 hostname / 默认域 / DKIM 密钥生成
5. 保存返回的永久管理员凭据（`admin@<domain>` + 生成的密码）至 `$DEPLOY_DIR/data/.admin_{user,pass}`（chmod 600）
6. `docker compose restart` 退出 bootstrap 模式，并配置 `clientIpSource=xForwardedFor`

### 阶段 2：nginx 反向代理

1. 在 `extend/upstreams.conf` 添加 `upstream stalwart { server <container-ip>:8080; }`
2. 创建 `conf.d/<hostname>.conf`：
   - 80 端口：ACME 质询路径 `location ^~ /.well-known/acme-challenge/` 代理到后端 + 其余 301 跳转
   - 443 端口：全量反代（WebSocket / 大附件 / X-Forwarded-* 头）
3. `nginx -t && nginx -s reload`

### 阶段 3：TLS 证书安装

1. 证书目录只读挂载进容器（compose volumes）
2. 私钥权限：`chown 2000:2000` + `chmod 600`（容器内 stalwart 用户 uid=2000）
3. JMAP API `x:Certificate/set` 创建 Certificate 对象（**File 引用，私钥不经过 API**）
4. 域名 `certificateManagement` 切换为 `Manual`（避免 ACME 冲突）
5. `x:Action/set` 创建 `ReloadTlsCertificates` 触发重载
6. 验证：`openssl s_client` 确认真实证书

### 阶段 4：DNS 记录

1. 从 Stalwart `x:Domain/get` 读取 `dnsZoneFile`（含 MX/SPF/DKIM/DMARC/SRV/CAA 全部记录）
2. 通过 Cloudflare API 逐条写入（A 记录 **proxied=false / DNS-only**；MX/SPF/DKIM/DMARC/SRV/CAA）
3. 各记录类型的 Cloudflare API 格式与权限要求见 [references/cloudflare-dns.md](references/cloudflare-dns.md)
4. 验证：`dig +short @1.1.1.1` 逐条确认；PTR 需在 IP 服务商处手动配置

### 阶段 5：用户账户与验证

1. JMAP API `x:Account/set` 创建用户（credentials 用对象编码 `{"0": {...}}`）
2. SMTPS 465 发测试邮件（自发自收）
3. IMAPS 993 收件箱确认投递
4. 端口连通性检查（25/465/993/995/4190/8080）

## 关键配置说明

### compose.override.yaml 模板

```yaml
services:
  stalwart:
    environment:
      STALWART_PUBLIC_URL: https://<hostname>
    ports:
      - 8080:8080
      - 25:25
      - 465:465
      - 993:993
      - 995:995
      - 4190:4190
    volumes:
      - stalwart-etc:/etc/stalwart
      - stalwart-data:/var/lib/stalwart
      - <cert-dir>:<cert-dir>:ro
    networks:
      sharenet:
        ipv4_address: <container-ip>

networks:
  sharenet:
    external: true

volumes:
  stalwart-etc:
  stalwart-data:
```

### 反代客户端 IP（必做）

Stalwart 默认 `clientIpSource=peer`，反代后所有请求显示为代理 IP。必须改为：

```json
{"clientIpSource": "xForwardedFor", "forwardedHops": 1}
```

> 此模式下 Stalwart 拒绝回环地址（127.0.0.1）的 XFF，返回 400。本机测试需用非回环源 IP：`curl --interface <public-ip> ...`

### 监听器端口

| 端口 | 协议 | TLS | 说明 |
|---|---|---|---|
| 25 | SMTP | STARTTLS | 对外收信 |
| 465 | SMTPS | implicit TLS | 提交（AUTH） |
| 587 | SMTP | STARTTLS | 提交（AUTH，**需手动添加**，见下） |
| 993 | IMAPS | implicit TLS | IMAP 收信 |
| 995 | POP3S | implicit TLS | POP3 收信 |
| 4190 | ManageSieve | STARTTLS | 过滤脚本 |
| 8080 | HTTP | - | Web 管理 / JMAP（反代后端） |

> 587/143/110 默认不创建监听器——compose 映射了端口但容器内无服务，连接被拒。部分客户端/企业策略强制 587，需通过 JMAP API 添加监听器并**重启容器**（约 15s 中断）；完整命令与验证方法见 [references/jmap-api.md](references/jmap-api.md)。

### JMAP API 手动操作

部署脚本已覆盖主要 API 调用。需要手动操作（查/改配置、添加监听器、创建账户、多域名登录修复等）时，先读 [references/jmap-api.md](references/jmap-api.md)（方法速查表 + 实测命令）。

## 故障排查

| 现象 | 原因 | 解决 |
|---|---|---|
| 8080 返回 401 | 临时密码失效（容器重建后重新生成） | `docker logs stalwart` 取新密码 |
| 经反代 400 | `xForwardedFor` 拒绝回环地址 XFF | 用非回环源 IP 测试 |
| ACME NXDOMAIN | DNS 未生效时申请 | 先配 DNS 或用手动证书 |
| ACME 速率限制 | 多次失败耗尽配额 | 等待 ~1h 或用手动证书 |
| 证书仍 rcgen self signed | 未重载 / 私钥不可读 | 检查 uid 2000 可读 + ReloadTlsCertificates |
| 外域邮件拒收 | PTR 缺失 | 在 IP 服务商处配 PTR → hostname |
| Cloudflare API 10000 | token 缺 DNS 权限 | 添加 Zone/DNS/Edit |
| 容器日志 stdout 空 | 正式模式日志走 RocksDB | 用 JMAP `x:Log/query` 或 WebUI |
| 587/143 连接被拒 | 默认无监听器（compose 映射了但容器内无服务） | JMAP 添加监听器 + **重启容器**（命令见 references/jmap-api.md） |
| SystemSettings 改了不生效 | 受信列表等启动时构建 | 触发 `ReloadSettings` 动作 |
| 新域名登录报「无法验证该应用的注册信息」 | 非受信主机名 + issuer 全局固定主域名 | 反代改写 Host 为主域名（推荐）或加槽位+ReloadSettings（见 references/jmap-api.md） |

## 安全提醒

- 管理员密码与用户密码**不要写入配置文件或脚本**，通过环境变量或交互式输入（脚本自动保存的凭据文件已 chmod 600）
- 私钥文件权限 `600`，属主 uid 2000（容器内 stalwart 用户）
- 证书目录只读挂载（`:ro`）
- Cloudflare API token 限定 Zone 资源 + 最小权限（DNS Edit）
- 邮件协议端口（25/465/993/995）直接发布在宿主，确保防火墙规则正确
- A 记录必须 **DNS-only（灰云）**，邮件协议不走 Cloudflare 代理