# 本机（/etc/nginx）环境约定速查

以下为当前环境实测约定，操作 `/etc/nginx` 时直接套用。

## 布局

- 站点：`conf.d/<域名>.conf`，一站点一文件；`.bak` 文件不被 `include conf.d/*.conf` 加载，可用于停用
- 同域分组子目录：`conf.d/asfd/` 等（被通配 include 覆盖）
- 共享片段：`extend/`（upstreams / ssl / http_to_https / acme / maps / robots_disallow）
- 外部 map 数据：`maps/*.map`（由 `extend/maps.conf` include）
- 证书引用：`wildcard/<主域>.conf` → `/srv/acme/ssl/<主域>.fullchain.cer/.key`
- upstream 集中在 `extend/upstreams.conf`
- 日志：`/data/wwwlogs/<域名>_{access,error}.log`
- 默认站点：`http_80.conf`、`https_443.conf`（哑证书 `ssl/dummy.crt` return 444 防窜站）
- ACME 状态：`acme/{letsencrypt,zerossl,google}/`

## Docker 后端

- 容器统一挂 `sharenet` 网络（172.19.0.0/16），upstream IP 即容器在该网络的 IP
- upstream 名多与容器名一致（如 `gitea` → `172.19.0.231`），可直接用 `scripts/nginx-upstream.sh sync` 校验漂移

## 本机站点模板差异

- HTTPS 反代 = SKILL.md 模板 A + `include wildcard/<主域>.conf` + `include extend/robots_disallow.conf`；80 端口块内 `include extend/http_to_https.conf`
- 静态站点：server 级 `root` + `autoindex on`（参考 `conf.d/sfile.asfd.cn.conf`）

## 初始化/修复结构

nginx-init.sh（https://git.asfd.cn/jetsung/sh/raw/branch/main/shell/nginx-init.sh ）：

- `-r` 指定根目录、`-c` 指定 nginx.conf、`-e` 管理邮箱、`-p` ACME 提供商（zerossl/google 需 `--eab-id/--eab-key`）
- 幂等：生成目录结构、默认站点、哑证书，补全 nginx.conf 的 `load_module` 与 include

## 编译安装 acme 模块

nginx-acme.sh（https://git.asfd.cn/jetsung/sh/raw/branch/main/shell/nginx-acme.sh ）：下载 nginx-acme 与对应版本 nginx 源码，`--with-compat` 动态编译 `ngx_http_acme_module.so`，安装到 modules 目录并验证加载。
