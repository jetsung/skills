---
name: update-gh-action-version
description: 自动更新 GitHub Actions 工作流文件中使用的 Action 版本，替换为具体的版本 tag（仓库无任何 tag 时使用最新 commit id）。使用场景：用户需要更新 GitHub Actions workflow 文件中的 action 版本，或者要求升级到最新版本。
compatibility: Requires curl, GNU sed, GNU sort, and access to the GitHub API. Optionally set GITHUB_TOKEN to avoid rate limits
allowed-tools: Bash(scripts/update_action.sh:*)
metadata:
  version: "1.1.0"
---

# Update GitHub Actions Versions

## Instructions

Run `scripts/update_action.sh` (relative to this skill directory) to update Action versions in workflow files.

**Parameters:**
- `dir` (optional): Target directory containing workflow files (default: `.github/workflows`)
- `action` (optional): Specific Action to update (e.g., `actions/checkout`)

**Usage examples:**

```bash
# Update all Actions in .github/workflows
scripts/update_action.sh

# Update all Actions in a specific directory
scripts/update_action.sh .test/test/

# Update only actions/checkout in a specific directory
scripts/update_action.sh .test/test/ actions/checkout
```

## Rate Limits & GITHUB_TOKEN

The script queries the GitHub API for each Action. Without authentication, GitHub allows only 60 requests per hour per IP, which can be quickly exhausted when updating many Actions.

Set the `GITHUB_TOKEN` environment variable to raise the limit to 5000 requests per hour:

```bash
export GITHUB_TOKEN=ghp_xxx
# 或使用 GitHub CLI 获取 token
export GITHUB_TOKEN=$(gh auth token)
```

When `GITHUB_TOKEN` is set, the script sends it as a `Bearer` token in the `Authorization` header. If the rate limit is hit, the script exits with a clear error message.

## How it works

1. Finds all `.yml`/`.yaml` files in the target directory
2. Queries the GitHub API to resolve each Action's latest version, in order:
   - The latest release tag (e.g. `v4.2.2`)
   - If the repository has no release: the newest tag (version-sorted)
   - If the repository has no tag at all: the latest commit SHA (full 40 characters)
3. Uses `sed` to replace version references with the exact tag or commit SHA
4. Existing full commit SHA references and branch references (e.g. `@main`) are left untouched
