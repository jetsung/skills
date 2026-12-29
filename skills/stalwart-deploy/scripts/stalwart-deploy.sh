#!/usr/bin/env bash
#============================================================
# File: stalwart-deploy.sh
# Description: Stalwart 邮件服务器快速部署脚本
#   - interactive : 交互式引导部署
#   - deploy      : 全参数一步部署
#   - status      : 检查部署状态
#   - add-user     : 创建邮箱账户
#   - send-test    : 发送测试邮件验证
#   - destroy      : 停止并清理
# Usage:
#   bash stalwart-deploy.sh interactive
#   bash stalwart-deploy.sh deploy --hostname mail.example.com --domain example.com \
#     --public-ip 1.2.3.4 --cert /path/fullchain.pem --key /path/key.pem \
#     --cf-token <token> --cf-zone-id <id> [--sharenet-name sharenet] [--container-ip 172.19.0.200]
#============================================================
set -euo pipefail

# ---- 默认值 ----
DEPLOY_DIR="${DEPLOY_DIR:-/srv/dockers/stalwart}"
SHARENET_NAME="${SHARENET_NAME:-sharenet}"
CONTAINER_IP="${CONTAINER_IP:-172.19.0.200}"
NGINX_CONF_DIR="${NGINX_CONF_DIR:-/etc/nginx/conf.d}"
NGINX_UPSTREAM_FILE="${NGINX_UPSTREAM_FILE:-/etc/nginx/extend/upstreams.conf}"
JMAP_URL="http://127.0.0.1:8080/jmap/"

# ---- 工具函数 ----
log()  { echo -e "\033[1;32m[stalwart-deploy]\033[0m $*"; }
warn() { echo -e "\033[1;33m[WARN]\033[0m $*"; }
err()  { echo -e "\033[1;31m[ERROR]\033[0m $*" >&2; }
die()  { err "$@"; exit 1; }

need_cmd() { command -v "$1" >/dev/null 2>&1 || die "缺少命令: $1"; }

json_escape() { python3 -c "import json,sys; print(json.dumps(sys.argv[1]))" "$1"; }

jmap_call() {
  # $1=user:pass  $2=method  $3=args-json  $4=callId
  local auth="$1" method="$2" args="$3" cid="${4:-c1}"
  python3 -c "
import json,sys
body = {'using':['urn:ietf:params:jmap:core','urn:stalwart:jmap'],
        'methodCalls':[[sys.argv[1], json.loads(sys.argv[2]), sys.argv[3]]]}
print(json.dumps(body))
" "$method" "$args" "$cid" | curl -s -X POST "$JMAP_URL" -u "$auth" -H 'Content-Type: application/json' -d @-
}

# ---- 阶段 1：容器启动与 bootstrap ----
stage_bootstrap() {
  local hostname="$1" domain="$2"
  log "阶段 1：启动容器（bootstrap 模式）"

  mkdir -p "$DEPLOY_DIR/data"
  cd "$DEPLOY_DIR"

  # 生成 compose.override.yaml
  cat > compose.override.yaml <<YAMLEOF
services:
  stalwart:
    environment:
      STALWART_PUBLIC_URL: https://${hostname}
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
      - ${CERT_DIR:-/dev/null}:${CERT_DIR:-/dev/null}:ro
    networks:
      ${SHARENET_NAME}:
        ipv4_address: ${CONTAINER_IP}

networks:
  ${SHARENET_NAME}:
    external: true

volumes:
  stalwart-etc:
  stalwart-data:
YAMLEOF

  # 确保 sharenet 网络存在
  docker network inspect "$SHARENET_NAME" >/dev/null 2>&1 || {
    warn "网络 $SHARENET_NAME 不存在，尝试创建"
    docker network create --driver bridge "$SHARENET_NAME" 2>/dev/null || true
  }

  docker compose up -d 2>&1 | tail -2
  log "等待容器启动..."
  sleep 10

  # 提取临时密码
  local tmp_pass
  tmp_pass=$(docker logs stalwart 2>&1 | grep -oP 'password: \K\S+' | head -1)
  [ -n "$tmp_pass" ] || die "无法提取临时管理员密码，请检查 docker logs stalwart"
  log "临时管理员密码: $tmp_pass"

  # 提交 Bootstrap
  log "提交 Bootstrap 配置（hostname=$hostname, domain=$domain）"
  local bs_resp
  bs_resp=$(jmap_call "admin:$tmp_pass" "x:Bootstrap/set" \
    "{\"accountId\":\"admin\",\"update\":{\"singleton\":{\"defaultHostname\":\"$hostname\",\"defaultDomain\":\"$domain\",\"requestTlsCertificate\":true,\"generateDkimKeys\":true}}}")
  echo "$bs_resp" | python3 -c "import json,sys; d=json.load(sys.stdin); r=d['methodResponses'][0][1]; print('  admin:', r.get('created',{}).get('singleton',{}).get('username','?')); print('  secret:', r.get('created',{}).get('singleton',{}).get('secret','?'))" 2>/dev/null || warn "Bootstrap 响应解析失败: $bs_resp"

  # 提取永久凭据
  local admin_user admin_pass
  admin_user=$(echo "$bs_resp" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['methodResponses'][0][1].get('created',{}).get('singleton',{}).get('username','admin@$domain'))" 2>/dev/null || echo "admin@$domain")
  admin_pass=$(echo "$bs_resp" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['methodResponses'][0][1].get('created',{}).get('singleton',{}).get('secret',''))" 2>/dev/null || echo "")
  [ -n "$admin_pass" ] || die "无法提取永久管理员密码"
  log "永久管理员: $admin_user"
  log "永久管理员密码: $admin_pass（请妥善保存！）"

  # 重启退出 bootstrap
  log "重启容器退出 bootstrap 模式"
  docker compose restart 2>&1 | tail -1
  sleep 15

  # 配置 clientIpSource
  log "配置 clientIpSource=xForwardedFor"
  jmap_call "$admin_user:$admin_pass" "x:Http/set" \
    '{"accountId":"admin","update":{"singleton":{"clientIpSource":"xForwardedFor","forwardedHops":1}}}' >/dev/null

  echo "$admin_user" > "$DEPLOY_DIR/data/.admin_user"
  echo "$admin_pass" > "$DEPLOY_DIR/data/.admin_pass"
  chmod 600 "$DEPLOY_DIR/data/.admin_user" "$DEPLOY_DIR/data/.admin_pass"
  log "凭据已保存至 $DEPLOY_DIR/data/.admin_{user,pass}"
}

# ---- 阶段 2：nginx 反代 ----
stage_nginx() {
  local hostname="$1"
  log "阶段 2：配置 nginx 反向代理"

  # upstream
  if [ -n "$NGINX_UPSTREAM_FILE" ] && [ -d "$(dirname "$NGINX_UPSTREAM_FILE")" ]; then
    if ! grep -q "upstream stalwart " "$NGINX_UPSTREAM_FILE" 2>/dev/null; then
      cat >> "$NGINX_UPSTREAM_FILE" <<EOF

upstream stalwart {
    server ${CONTAINER_IP}:8080;
}
EOF
      log "已添加 upstream stalwart -> ${CONTAINER_IP}:8080"
    else
      log "upstream stalwart 已存在，跳过"
    fi
  fi

  # 站点配置
  local site_file="$NGINX_CONF_DIR/${hostname}.conf"
  cat > "$site_file" <<NGINXEOF
server {
    listen 80;
    listen [::]:80;
    server_name ${hostname};

    location ^~ /.well-known/acme-challenge/ {
        proxy_pass http://stalwart;
        proxy_set_header Host \$http_host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location / {
        return 301 https://\$host\$request_uri;
    }
}

server {
    server_name ${hostname};
    include wildcard/$(echo "$hostname" | awk -F. '{print $(NF-1)"."$NF}').conf;

    access_log /var/log/nginx/${hostname}_access.log combined;
    error_log  /var/log/nginx/${hostname}_error.log;
    charset utf-8;

    location / {
        proxy_pass http://stalwart;
        proxy_redirect off;
        proxy_http_version 1.1;
        proxy_buffering off;
        chunked_transfer_encoding off;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header X-Forwarded-Host \$host;
        proxy_set_header Host \$http_host;
        client_max_body_size 50m;
        proxy_read_timeout 90s;
    }
}
NGINXEOF
  log "已创建站点配置: $site_file"

  nginx -t 2>&1 | tail -1 && nginx -s reload && log "nginx reload 成功" || die "nginx 配置校验失败，请检查 $site_file"
}

# ---- 阶段 3：TLS 证书 ----
stage_cert() {
  local hostname="$1" cert="$2" key="$3"
  log "阶段 3：安装 TLS 证书"

  [ -f "$cert" ] || die "证书文件不存在: $cert"
  [ -f "$key" ]  || die "私钥文件不存在: $key"

  local cert_dir; cert_dir=$(dirname "$cert")
  local key_file; key_file=$(basename "$key")

  # 私钥权限
  chown 2000:2000 "$key" 2>/dev/null || warn "无法 chown $key（可能非 root）"
  chmod 600 "$key"

  local admin_user admin_pass
  admin_user=$(cat "$DEPLOY_DIR/data/.admin_user" 2>/dev/null || die "管理员凭据不存在")
  admin_pass=$(cat "$DEPLOY_DIR/data/.admin_pass" 2>/dev/null || die "管理员密码不存在")

  # 创建 Certificate 对象（File 引用）
  local cert_resp
  cert_resp=$(jmap_call "$admin_user:$admin_pass" "x:Certificate/set" \
    "{\"accountId\":\"admin\",\"create\":{\"manual-cert\":{\"certificate\":{\"@type\":\"File\",\"filePath\":\"$cert\"},\"privateKey\":{\"@type\":\"File\",\"filePath\":\"$key\"}}}}")
  local cert_id
  cert_id=$(echo "$cert_resp" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['methodResponses'][0][1].get('created',{}).get('manual-cert',{}).get('id',''))" 2>/dev/null || echo "")
  [ -n "$cert_id" ] && log "Certificate 对象已创建: $cert_id" || warn "Certificate 创建响应: $cert_resp"

  # 查 domainId
  local domain_resp domain_id
  domain_resp=$(jmap_call "$admin_user:$admin_pass" "x:Domain/query" '{"accountId":"admin","filter":{}}')
  domain_id=$(echo "$domain_resp" | python3 -c "import json,sys; d=json.load(sys.stdin); ids=d['methodResponses'][0][1].get('ids',[]); print(ids[0] if ids else '')" 2>/dev/null || echo "")
  [ -n "$domain_id" ] || die "无法获取 domainId"
  log "domainId: $domain_id"

  # 切换 Manual 证书管理
  jmap_call "$admin_user:$admin_pass" "x:Domain/set" \
    "{\"accountId\":\"admin\",\"update\":{\"$domain_id\":{\"certificateManagement\":{\"@type\":\"Manual\"}}}}" >/dev/null
  log "域名证书管理已切换为 Manual"

  # 重载证书
  jmap_call "$admin_user:$admin_pass" "x:Action/set" \
    '{"accountId":"admin","create":{"reload-tls":{"@type":"ReloadTlsCertificates"}}}' >/dev/null
  log "证书重载已触发"
  sleep 5

  # 验证
  local subj
  subj=$(echo | timeout 8 openssl s_client -connect 127.0.0.1:993 -servername "$hostname" 2>/dev/null | openssl x509 -noout -subject 2>/dev/null || echo "(验证失败)")
  log "TLS 证书验证: $subj"
}

# ---- 阶段 4：DNS 记录 ----
stage_dns() {
  local hostname="$1" domain="$2" public_ip="$3" cf_token="$4" cf_zone_id="$5"
  log "阶段 4：配置 DNS 记录"

  [ -n "$cf_token" ] && [ -n "$cf_zone_id" ] || { warn "未提供 Cloudflare token/zone-id，跳过自动 DNS"; return 0; }

  local admin_user admin_pass
  admin_user=$(cat "$DEPLOY_DIR/data/.admin_user")
  admin_pass=$(cat "$DEPLOY_DIR/data/.admin_pass")

  # 读取 dnsZoneFile
  local domain_resp zone_file
  domain_resp=$(jmap_call "$admin_user:$admin_pass" "x:Domain/query" '{"accountId":"admin","filter":{}}')
  local domain_id
  domain_id=$(echo "$domain_resp" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['methodResponses'][0][1]['ids'][0])" 2>/dev/null)
  local dom_get
  dom_get=$(jmap_call "$admin_user:$admin_pass" "x:Domain/get" "{\"accountId\":\"admin\",\"ids\":[\"$domain_id\"],\"accountId\":\"admin\"}")
  zone_file=$(echo "$dom_get" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['methodResponses'][0][1]['list'][0].get('dnsZoneFile',''))" 2>/dev/null || echo "")

  if [ -n "$zone_file" ]; then
    echo "$zone_file" > "$DEPLOY_DIR/data/dns-zone.${domain}.txt"
    log "DNS zone 文件已保存: $DEPLOY_DIR/data/dns-zone.${domain}.txt"
  else
    warn "无法读取 dnsZoneFile，将手动创建基础记录"
  fi

  # A 记录（DNS-only）
  log "创建 A 记录: $hostname -> $public_ip (DNS-only)"
  curl -s -X POST "https://api.cloudflare.com/client/v4/zones/$cf_zone_id/dns_records" \
    -H "Authorization: Bearer $cf_token" -H 'Content-Type: application/json' \
    -d "{\"type\":\"A\",\"name\":\"$hostname\",\"content\":\"$public_ip\",\"ttl\":120,\"proxied\":false}" \
    | python3 -c "import json,sys; d=json.load(sys.stdin); print('  A:', 'OK' if d.get('success') else d.get('errors'))" 2>/dev/null

  # 从 zone 文件解析并创建其余记录
  if [ -n "$zone_file" ]; then
    python3 <<PYEOF
import json, re, urllib.request, sys

token = "$cf_token"
zone_id = "$cf_zone_id"
api = f"https://api.cloudflare.com/client/v4/zones/{zone_id}/dns_records"

def cf_create(body):
    data = json.dumps(body).encode()
    r = urllib.request.Request(api, data=data, method='POST')
    r.add_header('Authorization', f'Bearer {token}')
    r.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(r) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        return json.load(e)

zone = open("$DEPLOY_DIR/data/dns-zone.${domain}.txt").read()
lines = []
buf = ""
for raw in zone.splitlines():
    line = raw.strip()
    if not line or line.startswith(";"): continue
    buf = (buf + " " + line) if buf else line
    if "(" in line and ")" not in line: continue
    if ")" in line: buf = buf.replace("(", "").replace(")", "")
    lines.append(buf); buf = ""

ok = fail = skip = 0
for ln in lines:
    m = re.match(r'^(\S+)\.\s+IN\s+(\S+)\s+(.*)$', ln)
    if not m: continue
    name, rtype, rest = m.group(1), m.group(2), m.group(3).strip()
    body = {"name": name, "ttl": 120}
    if rtype == "TXT":
        body["type"] = "TXT"; body["content"] = rest.strip('"')
    elif rtype == "MX":
        parts = rest.split()
        body["type"] = "MX"; body["content"] = parts[1]; body["priority"] = int(parts[0])
    elif rtype == "CNAME":
        body["type"] = "CNAME"; body["content"] = rest
    elif rtype == "SRV":
        parts = rest.split()
        svc = name.split(".")[0].lstrip("_")
        body["type"] = "SRV"
        body["data"] = {"priority": int(parts[0], "weight": int(parts[1]), "port": int(parts[2]), "target": parts[3].rstrip(".")}
    elif rtype == "CAA":
        m2 = re.match(r'^(\d+)\s+(\S+)\s+"(.*)"$', rest)
        if not m2: skip += 1; continue
        body["type"] = "CAA"
        body["data"] = {"flags": int(m2.group(1)), "tag": m2.group(2), "value": m2.group(3)}
    else:
        skip += 1; continue
    r = cf_create(body)
    if r.get("success"): ok += 1
    else:
        fail += 1
        errs = "; ".join(e.get("message","")[:60] for e in r.get("errors",[]))
        print(f"  FAIL {rtype} {name}: {errs}")

print(f"  DNS 记录: {ok} ok, {fail} fail, {skip} skip")
PYEOF
  fi

  log "DNS 配置完成。请手动确认 PTR 反向解析（在 IP 服务商处）"
}

# ---- 阶段 5：验证 ----
stage_verify() {
  local hostname="$1" domain="$2"
  log "阶段 5：端到端验证"

  # 端口连通性
  for p in 25 465 993 995 4190 8080; do
    timeout 3 bash -c "echo > /dev/tcp/127.0.0.1/$p" 2>/dev/null && log "  端口 $p: OPEN" || warn "  端口 $p: CLOSED"
  done

  # DNS 验证
  log "DNS 解析验证:"
  dig +short @1.1.1.1 MX "$domain" 2>/dev/null | head -1 | sed 's/^/  MX: /'
  dig +short @1.1.1.1 TXT "$domain" 2>/dev/null | head -1 | sed 's/^/  SPF: /'
  dig +short @1.1.1.1 A "$hostname" 2>/dev/null | head -1 | sed 's/^/  A: /'

  # TLS 证书
  local subj
  subj=$(echo | timeout 8 openssl s_client -connect 127.0.0.1:993 -servername "$hostname" 2>/dev/null | openssl x509 -noout -subject 2>/dev/null || echo "(失败)")
  log "TLS 证书: $subj"

  # 587 监听器提示（默认不创建；如客户端需 STARTTLS 提交，按 SKILL「添加 587 监听器」添加并重启）
  if timeout 2 bash -c "echo > /dev/tcp/127.0.0.1/587" 2>/dev/null; then
    log "  587 (STARTTLS 提交): 可用"
  else
    warn "  587: 未监听（默认无此监听器；如需 STARTTLS 提交，见 SKILL 添加方法，添加后需重启容器）"
  fi

  log "部署完成！管理界面: https://$hostname/admin"
}

# ---- status ----
cmd_status() {
  log "检查部署状态..."
  docker ps --filter name=stalwart --format '  容器: {{.Names}} {{.Status}}' 2>/dev/null || warn "  容器未运行"
  for p in 25 465 587 993 995 4190 8080; do
    timeout 2 bash -c "echo > /dev/tcp/127.0.0.1/$p" 2>/dev/null && echo "  端口 $p: OPEN" || echo "  端口 $p: CLOSED"
  done
  [ -f "$DEPLOY_DIR/data/.admin_user" ] && log "  管理员: $(cat "$DEPLOY_DIR/data/.admin_user")" || warn "  管理员凭据不存在"
}

# ---- add-user ----
cmd_add_user() {
  local username="$1" domain="$2" password="$3"
  local admin_user admin_pass
  admin_user=$(cat "$DEPLOY_DIR/data/.admin_user" 2>/dev/null || die "管理员凭据不存在")
  admin_pass=$(cat "$DEPLOY_DIR/data/.admin_pass" 2>/dev/null || die "管理员密码不存在")

  # 查 domainId
  local domain_resp domain_id
  domain_resp=$(jmap_call "$admin_user:$admin_pass" "x:Domain/query" '{"accountId":"admin","filter":{}}')
  domain_id=$(echo "$domain_resp" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['methodResponses'][0][1]['ids'][0])" 2>/dev/null || die "无法获取 domainId")

  local resp
  resp=$(jmap_call "$admin_user:$admin_pass" "x:Account/set" \
    "{\"accountId\":\"admin\",\"create\":{\"$username\":{\"@type\":\"User\",\"name\":\"$username\",\"domainId\":\"$domain_id\",\"credentials\":{\"0\":{\"@type\":\"Password\",\"secret\":\"$password\"}},\"roles\":{\"@type\":\"User\"}}}}")
  echo "$resp" | python3 -c "import json,sys; d=json.load(sys.stdin); r=d['methodResponses'][0][1]; print('  创建:', 'OK' if r.get('created') else r)" 2>/dev/null || echo "$resp"
  log "账户 $username@$domain 已创建"
}

# ---- send-test ----
cmd_send_test() {
  local from_addr="$1" password="$2" to_addr="${3:-$1}"
  log "发送测试邮件: $from_addr -> $to_addr"
  python3 <<PYEOF
import smtplib, ssl
from email.message import EmailMessage
ctx = ssl.create_default_context()
msg = EmailMessage()
msg['From'] = '$from_addr'
msg['To'] = '$to_addr'
msg['Subject'] = 'Stalwart deploy test'
msg.set_content('Deployment verification test email.')
try:
    with smtplib.SMTP_SSL('127.0.0.1', 465, timeout=20, context=ctx) as s:
        s.ehlo(); s.login('$from_addr', '$password'); s.send_message(msg)
    print('  SEND OK')
except Exception as e:
    print(f'  SEND FAIL: {e}')
PYEOF
}

# ---- destroy ----
cmd_destroy() {
  warn "将停止并移除 stalwart 容器（数据卷保留，需手动清理）"
  read -r -p "确认？(yes/no) " confirm
  [ "$confirm" = "yes" ] || die "已取消"
  cd "$DEPLOY_DIR" 2>/dev/null && docker compose down 2>&1 | tail -2 || warn "compose 目录不存在"
  log "容器已停止。数据卷 stalwart_stalwart-etc / stalwart_stalwart-data 保留，如需清理: docker volume rm ..."
}

# ---- 参数解析 ----
cmd="${1:-interactive}"; shift 2>/dev/null || true

HOSTNAME="" DOMAIN="" PUBLIC_IP="" CERT="" KEY="" CF_TOKEN="" CF_ZONE_ID=""
CERT_DIR=""
while [ $# -gt 0 ]; do
  case "$1" in
    --hostname) HOSTNAME="$2"; shift 2;;
    --domain) DOMAIN="$2"; shift 2;;
    --public-ip) PUBLIC_IP="$2"; shift 2;;
    --cert) CERT="$2"; shift 2;;
    --key) KEY="$2"; shift 2;;
    --cf-token) CF_TOKEN="$2"; shift 2;;
    --cf-zone-id) CF_ZONE_ID="$2"; shift 2;;
    --sharenet-name) SHARENET_NAME="$2"; shift 2;;
    --container-ip) CONTAINER_IP="$2"; shift 2;;
    --deploy-dir) DEPLOY_DIR="$2"; shift 2;;
    *) warn "未知参数: $1"; shift;;
  esac
done

need_cmd docker
need_cmd python3
need_cmd curl

case "$cmd" in
  interactive)
    log "=== Stalwart 交互式部署 ==="
    read -r -p "邮件主机名 (如 mail.example.com): " HOSTNAME
    read -r -p "邮件域 (如 example.com): " DOMAIN
    read -r -p "公网 IP: " PUBLIC_IP
    read -r -p "证书文件路径 (fullchain.pem): " CERT
    read -r -p "私钥文件路径 (privkey.pem): " KEY
    read -r -p "Cloudflare API token (留空跳过): " CF_TOKEN
    read -r -p "Cloudflare Zone ID (留空跳过): " CF_ZONE_ID
    read -r -p "sharenet 网络名 [sharenet]: " input_net; SHARENET_NAME="${input_net:-sharenet}"
    read -r -p "容器固定 IP [172.19.0.200]: " input_ip; CONTAINER_IP="${input_ip:-172.19.0.200}"
    CERT_DIR=$(dirname "$CERT" 2>/dev/null || echo "")
    stage_bootstrap "$HOSTNAME" "$DOMAIN"
    stage_nginx "$HOSTNAME"
    [ -n "$CERT" ] && stage_cert "$HOSTNAME" "$CERT" "$KEY"
    stage_dns "$HOSTNAME" "$DOMAIN" "$PUBLIC_IP" "$CF_TOKEN" "$CF_ZONE_ID"
    stage_verify "$HOSTNAME" "$DOMAIN"
    ;;
  deploy)
    [ -n "$HOSTNAME" ] && [ -n "$DOMAIN" ] && [ -n "$PUBLIC_IP" ] || die "deploy 需要 --hostname --domain --public-ip"
    CERT_DIR=$(dirname "$CERT" 2>/dev/null || echo "")
    stage_bootstrap "$HOSTNAME" "$DOMAIN"
    stage_nginx "$HOSTNAME"
    [ -n "$CERT" ] && stage_cert "$HOSTNAME" "$CERT" "$KEY"
    stage_dns "$HOSTNAME" "$DOMAIN" "$PUBLIC_IP" "$CF_TOKEN" "$CF_ZONE_ID"
    stage_verify "$HOSTNAME" "$DOMAIN"
    ;;
  status) cmd_status;;
  add-user)
    [ $# -ge 2 ] || die "用法: add-user <username> <domain> <password>"
    cmd_add_user "$1" "$2" "$3"
    ;;
  send-test)
    [ $# -ge 2 ] || die "用法: send-test <from-addr> <password> [to-addr]"
    cmd_send_test "$1" "$2" "${3:-}"
    ;;
  destroy) cmd_destroy;;
  *) die "未知命令: $cmd（可用: interactive deploy status add-user send-test destroy）";;
esac