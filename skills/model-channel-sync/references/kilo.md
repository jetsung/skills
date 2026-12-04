# kilo CLI 配置参考（V1 结构，`~/.config/kilo/`）

官方文档：https://kilo.ai/docs/code-with-ai/agents/custom-models
配置 schema：https://app.kilo.ai/config.json
CLI 主文档：https://kilo.ai/docs/cli

> **术语区分**：本技能中"渠道 kilo"指模型提供商（`fetch_free.py` 提取上游免费模型的那个渠道），
> "kilo CLI"指 Kilo Code 的命令行工具（本文件描述的目标平台）。二者无关。

## 与 opencode 的关系（版本锚点）

kilo CLI 是 opencode 的**长期 fork**：仓库保留 `packages/opencode/` 上游布局，通过
`script/upstream/` 持续从 `anomalyco/opencode` 合并改动（改动处标 `// kilocode_change`），
并叠加自有能力（Kilo Gateway、agents、sandbox、TUI 等）。

- 上游锚点：kilo 7.8.40 仍停在 opencode **v1.18.x**；opencode 自身已到 **V2（2.0.x）**。
- **kilo 不支持 opencode V2 配置**：V2 的 `providers` / `plugins` / `package` / `settings` /
  `modelID` 会被 `kilo config check` 判为 `Unrecognized keys`（整块 provider 被静默忽略）。
- kilo 的 V2 移植在独立 `kilo-v2` 分支（跟踪 issue 未完成验收），当前稳定版请按 V1 写。
- `https://app.kilo.ai/config.json` 是云端 overlay（抓取 `https://opencode.ai/config.json`
  后合并 Kilo 增项），不是 Kilo 手写 schema；编辑器提示与运行时接受度可能有偏差，以
  `kilo config check` 为准。

## 配置文件位置与优先级

| 路径 | 优先级 | 说明 |
|------|--------|------|
| `KILO_CONFIG` | — | 本同步脚本的目标路径覆盖（用于副本试运行）；**kilo CLI 本身不读此变量** |
| `~/.config/kilo/kilo.jsonc` | 高 | 官方主推，支持注释/尾逗号；与 `opencode.json` 并存时 kilo 优先读它 |
| `~/.config/kilo/opencode.json` | legacy | 仍可读 V1 结构；脚本按现状沿用已有文件（默认目标） |
| 不存在时 | — | 脚本默认新建 `kilo.jsonc` |

> 脚本的 `resolve_kilo_path()` 顺序：`KILO_CONFIG` > 已有 `kilo.jsonc` > 已有
> `opencode.json` > 新建 `kilo.jsonc`。写回用 `json.dump`，`kilo.jsonc` 原有注释与尾逗号
> 会丢失（写前有 `.bak-YYYYMMDD-HHMMSS` 备份可恢复）。

## V1 字段说明

顶层：`$schema` / `model` / `provider` / `plugin`（单数）/ `mcp` 等。

- **`provider.{渠道}.models`**：对象 map，key 为模型 id；value 字段：
  - `id`：发给上游的真实模型 id（默认取配置 key；**V2 的 `modelID` 在 V1 叫 `id`**）
  - `name`：模型选择器显示名
  - `family`：模型族（用于分组）
  - `limit`：`{ context, output?, input? }`；**必须同时含 `context` 与 `output`**，
    仅有 `context` 会被 `kilo config check` 判为 `Skipped invalid model configuration`（该模型被跳过）
  - `tool_call`：是否支持工具调用（布尔；V2 的 `capabilities.tools` 对应此字段）
  - `variants`：**对象** map（`{变体名: {...}}`；V2 为数组）
  - 其它：`reasoning` / `temperature` / `attachment` / `options` / `headers` / `cost`
- **provider 级**：
  - `npm`：适配器包名，如 `@ai-sdk/openai-compatible`（**无** `aisdk:` 前缀，那是 V2 `package` 的写法）
  - `options`：`apiKey` / `baseURL` / `timeout` / `headers` 等（V2 叫 `settings`）
  - `models`：上述对象 map；另可含 `whitelist` / `blacklist` 过滤模型
- **`plugin`**：插件数组（V2 叫 `plugins`）。
- **模型引用格式**：`provider_id/model_id`；启动加载优先级：
  `--model` > 配置 `model` > 上次会话 > 内部优先级。

## V2 → V1 对照表

| opencode V2 | kilo V1 | 转换（`sync-pi-to-kilo.py` 自动完成） |
|-------------|---------|----------------------------------------|
| `providers` | `provider` | 顶层改名 |
| `plugins` | `plugin` | 顶层改名，数组原样 |
| `package: aisdk:@ai-sdk/openai-compatible` | `npm: @ai-sdk/openai-compatible` | 去 `aisdk:` 前缀 |
| `settings` | `options` | 改名，`{env:VAR}` 原样保留 |
| `modelID` | `id` | 改名 |
| `variants: [{id, ...}]` | `variants: {id: {...}}` | 数组→对象 |
| `capabilities.tools` | `tool_call` | 转布尔 |
| `limit: {context}` | （省略整个 limit） | 缺 `output` 时省略，避免模型被跳过 |
| `model` / `mcp` / `$schema` | 同名 | `model`/`mcp` 原样；`$schema` 规范为 kilo 地址 |

## 密钥占位符

kilo V1 原生支持 `{env:VAR}`（仅受信配置解析：全局 `~/.config/kilo/` 与环境变量注入；
提交到仓库的项目级配置不解析以防密钥窃取）。

- 脚本保留 `{env:VAR}`，把 pi 的 `!echo -n "$VAR"` 转为 `{env:VAR}`，**不解析明文**
  （与 mimocode 的明文策略相反）。
- 渠道密钥更新后只需更新环境变量，kilo 侧自动生效，无需 `update-channel-key.py`。

## 完整配置示例（V1）

```jsonc
{
  "$schema": "https://app.kilo.ai/config.json",
  "model": "sense/deepseek-v4-flash",
  "plugin": ["superpowers@git+https://github.com/obra/superpowers.git"],
  "provider": {
    "sense": {
      "name": "sense Custom",
      "npm": "@ai-sdk/openai-compatible",
      "options": {
        "apiKey": "{env:SENSE_API_KEY}",
        "baseURL": "{env:SENSE_BASE_URL}"
      },
      "models": {
        "deepseek-flash": {
          "id": "deepseek-flash",
          "name": "Sense DeepSeek Flash",
          "family": "sense",
          "limit": { "context": 1048576, "output": 65536 }
        }
      }
    }
  },
  "mcp": {}
}
```

## 全量同步脚本

```bash
python3 scripts/sync-pi-to-kilo.py             # 合并式（只增不删）；自动检测并迁移 V2 配置
python3 scripts/sync-pi-to-kilo.py --replace    # 完全替换（删渠道/模型，自动新建）
python3 scripts/sync-pi-to-kilo.py --dry-run    # 只打印计划与断言，不写文件
KILO_CONFIG=<副本路径> python3 scripts/sync-pi-to-kilo.py   # 副本试运行（不碰真实配置）
```

模型以 pi 缓存（`~/.cache/model-channel-sync/pi-models.json`）为基准，经
`pi_cache.filter_models()` 做失效/非文本/系列/时间窗过滤；新建渠道走
`pi_cache.no_auto_add()` 守卫（opencode/openrouter 需显式声明）。

## 写入后校验

```bash
kilo config check          # 必须通过且无 Unrecognized keys / Skipped invalid model
kilo debug config          # 确认 provider 被解析、模型数正确
python3 -m json.tool ~/.config/kilo/kilo.jsonc > /dev/null
```

## 注意事项

- V2→V1 迁移仅在检测到 `providers`/`plugins` 时触发；同时存在 `provider` 与 `providers`
  时脚本拒绝自动迁移，需人工核对。
- 迁移会移除 context-only 的 `limit`（kilo V1 要求 `limit` 同时含 `context`/`output`），
  报告中会注明条数；这些模型改由 kilo 内置 catalog 或默认值提供限制。
- 写回 `kilo.jsonc` 丢失注释/尾逗号；写前备份可恢复。
- 若 `kilo.jsonc` 与 `opencode.json` 并存，kilo 优先读 `kilo.jsonc`；脚本默认沿用已有
  文件，必要时用 `KILO_CONFIG` 显式指定。
- "上游免费渠道 kilo"规则（`fetch_free.py`）与本平台无关，见 `SKILL.md`。
