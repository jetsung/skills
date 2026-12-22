#!/usr/bin/env bash
#============================================================
# File: nginx-upstream.sh
# Description: 从 Docker 容器读取网络 IP，维护 nginx upstream
#   - add  : 按容器名查询 IP，生成 upstream 块追加到 extend/upstreams.conf
#   - ip   : 仅打印容器 IP
#   - list : 列出运行中容器及其 IP
#   - sync : 校验 upstreams.conf 中与容器同名的 IP 是否漂移
# Usage:
#   nginx-upstream.sh add <容器名> <upstream名> <端口> [-n 网络名]
#   nginx-upstream.sh ip <容器名> [-n 网络名]
#   nginx-upstream.sh list [-n 网络名]
#   nginx-upstream.sh sync [-f upstreams.conf]
# Author: AtomCode
# Version: 0.1.1
#============================================================

set -euo pipefail

UPSTREAMS_FILE="/etc/nginx/extend/upstreams.conf"
NETWORK=""
POSITIONAL=()

usage() { grep '^#   ' "$0" | sed 's/^#   //'; exit 0; }
die() { echo "错误: $*" >&2; exit 1; }

need_docker() {
  command -v docker >/dev/null 2>&1 || die "docker 未安装"
  docker info >/dev/null 2>&1 || die "无法连接 docker daemon"
}

# 取容器 IP：指定 -n 时直接按网络键取，否则要求容器只在一个网络
container_ip() {
  local name="$1"
  docker inspect "$name" >/dev/null 2>&1 || die "容器 $name 不存在"
  if [[ -n "$NETWORK" ]]; then
    local ip
    ip=$(docker inspect -f "{{.NetworkSettings.Networks.${NETWORK}.IPAddress}}" "$name")
    [[ -n "$ip" && "$ip" != "<no value>" ]] || die "容器 $name 不在网络 $NETWORK 中"
    echo "$ip"
  else
    local n
    n=$(docker inspect -f '{{len .NetworkSettings.Networks}}' "$name")
    [[ "$n" -eq 1 ]] || die "容器 $name 在 $n 个网络中，请用 -n 指定网络"
    docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$name"
  fi
}

cmd_add() {
  local container="$1" name="$2" port="$3"
  local ip
  ip=$(container_ip "$container")
  if grep -q "^upstream ${name} {" "$UPSTREAMS_FILE" 2>/dev/null; then
    echo "upstream ${name} 已存在，跳过（如需修改请编辑 $UPSTREAMS_FILE）"
    return 0
  fi
  cat <<EOF >> "$UPSTREAMS_FILE"

upstream ${name} {
    server ${ip}:${port};
}
EOF
  echo "已添加: upstream ${name} -> ${ip}:${port}（容器 ${container}）"
  if command -v nginx >/dev/null 2>&1; then
    nginx -t && echo "nginx -t 校验通过（记得 reload）"
  fi
}

cmd_list() {
  docker ps --format '{{.Names}}' | while read -r n; do
    local ip
    ip=$(docker inspect -f "{{.NetworkSettings.Networks.${NETWORK:-sharenet}.IPAddress}}" "$n" 2>/dev/null || true)
    [[ -n "$ip" && "$ip" != "<no value>" ]] || ip="-"
    printf '%-30s %s\n' "$n" "$ip"
  done
}

cmd_sync() {
  local file="$1" drift=0 name ip actual
  while read -r name ip; do
    [[ -z "$name" ]] && continue
    if docker inspect "$name" >/dev/null 2>&1; then
      actual=$(container_ip "$name" 2>/dev/null || echo "")
      if [[ -n "$actual" && "$actual" != "$ip" ]]; then
        echo "漂移: $name 配置=$ip 实际=$actual"
        drift=1
      fi
    fi
  done < <(awk '/^upstream .* {/ { n=$2; getline; if ($1=="server") { split($2, a, ":"); print n, a[1] } }' "$file")
  [[ "$drift" -eq 0 ]] && echo "所有可对应容器的 upstream IP 均无漂移"
}

cmd_ip() { container_ip "$1"; }

# 解析参数：收集 -n 网络名 与位置参数（顺序无关）
parse_args() {
  local positional=()
  while [[ $# -gt 0 ]]; do
    case "$1" in
      -n) NETWORK="$2"; shift 2;;
      -f) UPSTREAMS_FILE="$2"; shift 2;;
      *) positional+=("$1"); shift;;
    esac
  done
  POSITIONAL=("${positional[@]}")
}

[[ $# -lt 1 ]] && usage

case "$1" in
  -h|--help) usage ;;
  add) shift; need_docker; parse_args "$@"
       [[ ${#POSITIONAL[@]} -eq 3 ]] || die "用法: $0 add <容器名> <upstream名> <端口> [-n 网络名]"
       cmd_add "${POSITIONAL[0]}" "${POSITIONAL[1]}" "${POSITIONAL[2]}";;
  ip) shift; need_docker; parse_args "$@"
      [[ ${#POSITIONAL[@]} -eq 1 ]] || die "用法: $0 ip <容器名> [-n 网络名]"
      cmd_ip "${POSITIONAL[0]}";;
  list) shift; need_docker; parse_args "$@"; cmd_list;;
  sync) shift; need_docker; parse_args "$@"; cmd_sync "$UPSTREAMS_FILE";;
  *) usage;;
esac
