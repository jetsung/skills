---
name: nginx-site
description: 管理 Nginx 站点配置的增删改查时使用。涵盖：新增站点（反向代理/静态目录/PHP/路径前缀路由）、查询站点列表与详情、修改 upstream/证书/日志、删除站点、Docker 容器后端 IP 同步、nginx -t 校验与 reload。当用户提到 nginx 站点、反代配置、upstream、conf.d、新增/删除/修改站点、ssl 证书配置、acme 证书时加载。
license: MIT
compatibility: Requires nginx; docker for container-backed upstreams
metadata:
  author: jetsung
  version: "1.1"
---

# Nginx 站点配置管理指南（通用）

管理 Nginx 站点配置的通用流程：**先检测环境，再按本环境约定操作**。任何修改后必须 `nginx -t` 通过再 reload，失败必须回滚。

## 第一步：环境检测（每次会话必做）

```bash
nginx -t                                     # 确认主配置实际路径（输出中的 "configuration file ..."）
nginx -V 2>&1 | tr ' ' '\n' | grep conf      # 编译参数中的 conf 路径
```

然后确认该环境的布局约定（不同发行版/安装方式差异很大）：

- **站点目录**：通常是 `conf.d/*.conf` 或 `sites-available/` + `sites-enabled/`（Debian 系软链风格）。软链风格下增删站点要处理 `ln -s` / `unlink`，而不是只建文件。
- **include 方式**：读主配置（默认 `/etc/nginx/nginx.conf`）http 块内的 include，确认站点文件放哪里才会被加载、后缀要求（常见 `*.conf` 或 `*`）。
- **共享片段**：是否有 `extend/`、`snippets/`、`conf-available/` 之类的公共片段目录。
- **upstream 定义位置**：集中一个文件（如 `extend/upstreams.conf`），或分散在各站点内。
- **日志目录**：`/data/wwwlogs/`、`/var/log/nginx/` 等，以现有站点文件里的写法为准。
- **备份文件是否被加载**：如 include 通配是 `*.conf`，则 `*.conf.bak`/`.bak` 不会被加载，可安全用于停用站点；若通配是 `*`，备份必须移出目录。

后续步骤以检测结果为准；不要凭空创建检测中不存在的片段文件。

## 关键约定（通用原则）

1. **upstream 先行**：`proxy_pass http://<name>` 之前，`<name>` 必须已定义（在集中文件或站点内），命名用小写下划线。
2. **证书引用**：优先复用环境已有的证书引用方式——集中引用文件（如每主域一个 `wildcard/<主域>.conf`）、单站点内直接写 `ssl_certificate`、或 snippets。新证书路径按该环境 ACME/签发工具的输出目录写。
3. **一站点一文件**：文件名即域名，便于增删改查与备份。
4. **日志**：每站点独立 access/error 日志，格式沿用现有站点写法。
5. **改后必验**：`nginx -t` → 通过后 `nginx -s reload` 或 `systemctl reload nginx`；失败回滚本次修改（编辑前先留原文件内容）。

## 操作手册

### 查（默认先做）

- 列出所有站点：`ls <站点目录>/*.conf`（注意排除/识别 `.bak` 与软链失效项）
- 站点详情：读 `conf.d/<域名>.conf`
- 域名 → 后端映射：grep 该站点文件的 `proxy_pass`，再找对应 `upstream <name>` 的 `server` 行
- 全部反代映射：`grep -E "upstream|server " <upstream 文件>`
- 生效域名清单：`nginx -T 2>/dev/null | grep server_name`（nginx -T 输出合并后的完整配置，最准确）
- 配置校验：`nginx -t`

### 增（新增站点）

1. 若需新后端：在 upstream 定义处追加 `upstream <name> { server <ip>:<port>; }`
2. 若主域尚无证书引用：按环境约定创建（引用文件或站点内直接写）
3. 创建 `conf.d/<域名>.conf`，按站点类型选模板（见下）：
4. `nginx -t` → 通过后 reload；失败回滚本次修改

**模板 A：HTTPS 反向代理（含 WebSocket 支持）**

```nginx
server {
    listen 80;
    listen [::]:80;
    server_name <域名>;
    # HTTP → HTTPS 跳转（软链风格环境常由 redirect server 统一处理，则省略此块）
    if ($scheme = http) {
        return 301 https://$host$request_uri;
    }
}

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    http2 on;
    server_name <域名>;

    ssl_certificate     <证书路径>;
    ssl_certificate_key <私钥路径>;

    access_log <日志目录>/<域名>_access.log combined;
    error_log  <日志目录>/<域名>_error.log;
    charset utf-8;

    location / {
        proxy_pass http://<name>;

        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_http_version 1.1;

        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Host $http_host;
    }
}
```

- 无 WebSocket 需求的后端可省略 Upgrade/Connection 头。
- 监听参数、TLS 参数若环境有共享片段（ssl.conf / snippets/ssl-*），优先 include 共享片段而不是重复写。

**模板 B：静态站点**

```nginx
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    http2 on;
    server_name <域名>;

    ssl_certificate     <证书路径>;
    ssl_certificate_key <私钥路径>;

    root /<站点根目录>;
    index index.html index.htm;

    access_log <日志目录>/<域名>_access.log combined;
    error_log  <日志目录>/<域名>_error.log;
    charset utf-8;

    # 需要列目录时打开
    # autoindex on;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

**模板 C：PHP 站点（fastcgi）**

```nginx
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    http2 on;
    server_name <域名>;

    ssl_certificate     <证书路径>;
    ssl_certificate_key <私钥路径>;

    root /<站点根目录>;
    index index.php index.html;

    access_log <日志目录>/<域名>_access.log combined;
    error_log  <日志目录>/<域名>_error.log;
    charset utf-8;

    location / {
        try_files $uri $uri/ /index.php?$query_string;
    }

    location ~ [^/]\.php(/|$) {
        fastcgi_pass unix:<php-fpm sock 路径>;   # 或 127.0.0.1:9000，以环境为准
        fastcgi_index index.php;
        include fastcgi_params;                  # 有 fastcgi.conf 的环境优先 include fastcgi.conf
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
    }
}
```

- php-fpm sock/端口：查 `php-fpm` 的 pool 配置（`www.conf` 中 `listen =`）。Debian 系常见 `unix:/run/php/php-fpm.sock`，编译安装常见 `unix:/usr/local/php/var/run/php-fpm.sock` 或 `127.0.0.1:9000`。
- 环境已有 PHP 共享片段（如 `extend/php.conf`、`snippets/php*`、`enable-php.conf`）时，直接 include 它。

**变体：路径前缀路由**

同一 server 内多个后端：`location /<前缀> { proxy_pass http://<name>; + proxy 头 }`，与 `location /` 并存。

### 改

- 改后端地址：只改 upstream 的 `server` 行（集中式）或对应站点 `proxy_pass`
- 改域名：重命名站点文件，并改文件内所有 `server_name`、日志路径、证书引用（若主域变化）
- 加 location/路由：在 server 块内追加，缩进与 proxy 头写法沿用该文件现状
- 改完 `nginx -t` → reload

### 删

1. 备份式停用：`mv <站点文件> <站点文件>.bak`（include 为 `*.conf` 时）或 `rm sites-enabled/<域名>` 软链（软链风格）
2. 若 upstream 仅该站点使用：注释掉对应段（不删，便于恢复）
3. `nginx -t` → reload；确认正常后保留备份作为存档
4. 不主动删除共用资源：证书文件、共享片段、日志

## ACME 自动证书（nginx acme 模块环境）

仅在环境已部署 nginx-acme 模块时适用（检测：`nginx -V` 有该模块、或主配置有 `load_module .../ngx_http_acme_module.so`）：

- 启用：http 块内 `include <acme issuer 定义片段>;`（如 `extend/acme.conf`，定义 letsencrypt/zerossl/google 等 issuer 与状态目录）
- 站点自动签发：server 块内 `acme_certificate <issuer名>;`（替代静态 ssl_certificate）
- issuer 邮箱/EAB 由初始化脚本生成（如 nginx-init.sh `-p <provider> --eab-id/--eab-key`）
- 编译安装模块：nginx-acme.sh（`--with-compat` 动态编译，源码见 https://git.asfd.cn/jetsung/sh/raw/branch/main/shell/nginx-acme.sh）

## Docker 容器后端（upstream 与容器联动）

站点后端若是 Docker 容器，upstream 的 IP 即容器在该网络的 IP。**新增/修改 upstream 时优先从容器实时读取 IP，而不是手写猜测**。

配套脚本：`scripts/nginx-upstream.sh`（相对本 SKILL 目录）

```bash
# 查容器 IP（-n 指定网络；容器仅一个网络时可省略）
scripts/nginx-upstream.sh ip <容器名> [-n <网络>]

# 列出运行容器及其 IP
scripts/nginx-upstream.sh list [-n <网络>]

# 生成 upstream 块追加到 extend/upstreams.conf（已存在同名则跳过；追加后自动 nginx -t）
scripts/nginx-upstream.sh add <容器名> <upstream名> <端口> [-n <网络>]

# 校验 upstreams.conf 中与容器同名的 IP 是否漂移（容器重建后 IP 可能变化）
scripts/nginx-upstream.sh sync [-f <upstreams文件>]
```

操作要点：
- **增**：新站点后端为容器时，`add` 一步完成 upstream 创建 + `nginx -t`；upstream 名建议直接用容器名（便于 `sync` 校验）。
- **查**：域名 → `proxy_pass` 名 → 容器名 → `docker inspect` 实际 IP，核对配置是否一致。
- **改**：容器重建/迁移导致 IP 变化时，先 `sync` 找出漂移项，再编辑 upstreams.conf 中对应 `server` 行。
- **命名不对应**：upstream 名与容器名不同（如 `acme_dns` ↔ 容器 `acmedns`）时，`sync` 会自动跳过，需人工核对。
- 容器端口是**容器内部端口**，非宿主机映射端口（本机上游直连 docker 网络内网 IP）。

## 环境专属约定

当前环境（/etc/nginx）的实测布局、本机站点模板差异、nginx-init.sh / nginx-acme.sh 用法，见 [references/local-environment.md](references/local-environment.md)。管理本机配置前先读该文件。
