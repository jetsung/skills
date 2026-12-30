#!/bin/bash
# 自动更新 GitHub Action 版本脚本
# 用法:
#   update_action.sh                       # 更新 .github/workflows 下所有 Action 版本
#   update_action.sh <dir>                 # 更新指定目录下所有 yaml/yml 中所有 Action 版本
#   update_action.sh <dir> <action>        # 更新指定目录下所有 yaml/yml 中指定 Action 版本
#
# 版本解析顺序: 最新 release 的 tag → 最新 tag → 最新 commit id（仓库无任何 tag 时）

# 获取第一个参数（目录）
TARGET_DIR="$1"

# 获取第二个参数（action 名称，可选）
ACTION_NAME="$2"

# 如果未指定目录，默认使用 .github/workflows
if [ -z "$TARGET_DIR" ]; then
    TARGET_DIR=".github/workflows"
fi

# 如果目录不存在，报错退出
if [ ! -d "$TARGET_DIR" ]; then
    echo "错误: 目录不存在: $TARGET_DIR"
    exit 1
fi

# 收集所有要更新的 yaml/yml 文件
mapfile -t FILES < <(find "$TARGET_DIR" -type f \( -name "*.yml" -o -name "*.yaml" \))

if [ ${#FILES[@]} -eq 0 ]; then
    echo "在 $TARGET_DIR 目录下未找到 yaml/yml 文件"
    exit 1
fi

echo "找到 ${#FILES[@]} 个文件"

# 未设置 GITHUB_TOKEN 时提示，避免匿名访问触发 GitHub API 速率限制
if [ -z "$GITHUB_TOKEN" ]; then
    echo "提示: 未检测到 GITHUB_TOKEN 环境变量，GitHub API 匿名访问速率限制为 60 次/小时。"
    echo "      建议设置 GITHUB_TOKEN 以避免触发速率限制。"
fi

# 调用 GitHub API，输出"响应体\nHTTP 状态码"，便于上层区分错误类型
gh_api() {
    local path="$1"
    local curl_args=(-s -w $'\n%{http_code}' -H "Accept: application/vnd.github+json")

    # 使用 GITHUB_TOKEN 进行认证可将速率限制提升到 5000 次/小时
    if [ -n "$GITHUB_TOKEN" ]; then
        curl_args+=(-H "Authorization: Bearer $GITHUB_TOKEN")
    fi

    curl "${curl_args[@]}" "https://api.github.com$path"
}

# 速率限制检测：命中时输出错误并返回 0
check_rate_limit() {
    local body="$1" code="$2"
    if [ "$code" = "403" ] && echo "$body" | grep -q "API rate limit"; then
        echo "错误: GitHub API 速率限制已耗尽，请设置 GITHUB_TOKEN 环境变量后重试" >&2
        return 0
    fi
    return 1
}

# 解析 action 的最新版本引用，输出 "<类型> <值>"（类型: tag / commit）
# 解析顺序: 最新 release 的 tag → 最新 tag（按版本号排序取最大）→ 最新 commit id（无任何 tag 时）
resolve_latest_ref() {
    local action="$1" response body code ref

    response=$(gh_api "/repos/$action/releases/latest")
    body="${response%$'\n'*}"
    code="${response##*$'\n'}"

    check_rate_limit "$body" "$code" && return 1

    if [ "$code" = "000" ]; then
        echo "错误: 无法连接 GitHub API，请检查网络" >&2
        return 1
    fi

    if [ "$code" = "200" ]; then
        ref=$(echo "$body" | grep -oE '"tag_name": *"[^"]+"' | head -1 | sed -E 's/.*"([^"]+)"$/\1/')
        if [ -n "$ref" ]; then
            printf 'tag %s\n' "$ref"
            return 0
        fi
    fi

    # 无 release：从 tag 列表取版本号最大的 tag
    response=$(gh_api "/repos/$action/tags?per_page=100")
    body="${response%$'\n'*}"
    code="${response##*$'\n'}"

    check_rate_limit "$body" "$code" && return 1

    if [ "$code" = "200" ]; then
        ref=$(echo "$body" | grep -oE '"name": *"[^"]+"' | sed -E 's/.*"([^"]+)"$/\1/' | sort -V | tail -1)
        if [ -n "$ref" ]; then
            printf 'tag %s\n' "$ref"
            return 0
        fi
    fi

    # 无任何 tag：使用最新 commit id（完整 40 位 sha，GitHub Actions 要求完整 sha）
    response=$(gh_api "/repos/$action/commits?per_page=1")
    body="${response%$'\n'*}"
    code="${response##*$'\n'}"

    check_rate_limit "$body" "$code" && return 1

    if [ "$code" = "200" ]; then
        ref=$(echo "$body" | grep -oE '"sha": *"[0-9a-f]{40}"' | head -1 | sed -E 's/.*"([^"]+)"$/\1/')
        if [ -n "$ref" ]; then
            printf 'commit %s\n' "$ref"
            return 0
        fi
    fi

    echo "错误: 无法获取 $action 的版本信息（HTTP $code）" >&2
    return 1
}

# 将文件中 action 的版本引用替换为新引用（具体 tag 或 commit id）
# 先给 40 位 commit id 引用加临时标记保护，避免其开头数字被当作短版本号破坏，替换后还原
replace_ref() {
    local action="$1" new_ref="$2" file="$3"
    sed -i -E \
        -e "s/@([0-9a-fA-F]{40})/@__PIN_SHA__\1/g" \
        -e "s|($action)@[vV]?[0-9]+(\.[0-9]+)*|\1@$new_ref|g" \
        -e "s/@__PIN_SHA__/@/g" \
        "$file"
}

# 解析指定 action 的最新版本引用并更新所有文件
update_action() {
    local action="$1" result ref_type ref_value

    if ! result=$(resolve_latest_ref "$action"); then
        exit 1
    fi

    read -r ref_type ref_value <<< "$result"

    if [ "$ref_type" = "commit" ]; then
        echo "将 $action 更新为最新 commit $ref_value（该仓库没有任何 tag）"
    else
        echo "将 $action 更新为 $ref_value"
    fi

    for FILE in "${FILES[@]}"; do
        # 检查文件是否包含该 action
        if grep -q "$action@" "$FILE" 2>/dev/null; then
            echo "更新文件: $FILE"
            replace_ref "$action" "$ref_value" "$FILE"
        fi
    done
}

# 如果指定了 action，只处理该 action；否则处理所有 action
if [ -n "$ACTION_NAME" ]; then
    update_action "$ACTION_NAME"
else
    echo "扫描所有 Action 版本..."

    # 跨文件收集所有以版本号引用的 action（去重，避免重复请求 API）
    declare -A ACTIONS=()
    for FILE in "${FILES[@]}"; do
        while read -r action; do
            [ -n "$action" ] && ACTIONS["$action"]=1
        done < <(grep -oE 'uses:[[:space:]]*[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+@[vV]?[0-9.]+' "$FILE" 2>/dev/null | \
            sed -E 's/uses:[[:space:]]*//; s/@.*//')
    done

    for action in "${!ACTIONS[@]}"; do
        update_action "$action"
    done
fi

echo "完成！"
