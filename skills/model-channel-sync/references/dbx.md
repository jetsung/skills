# DBX 配置参考（`dbx.db` 的 `ai_configs` 表）

DBX 桌面端把 AI 模型配置存在数据目录下的 SQLite 库 `dbx.db` 的 `ai_configs` 表中，密钥（v0.6.50+）单独存在 `connection_secrets` 表（AES-256-GCM 加密）。本文档覆盖表结构、密钥存储机制、写入规则与故障排查。

## 数据目录定位

优先级：`DBX_DATA_DIR` 环境变量（指向包含 dbx.db 的**目录**，不是文件本身）→ 平台默认：

| 平台 | 默认数据目录 |
|------|-------------|
| Linux | `~/.local/share/com.dbx.app` |
| macOS | `~/Library/Application Support/com.dbx.app` |
| Windows | `%APPDATA%\com.dbx.app` |

## 表结构（DDL）

```sql
CREATE TABLE ai_configs (
    id          TEXT PRIMARY KEY,            -- UUID v4
    name        TEXT NOT NULL UNIQUE,        -- 配置名称（渠道显示名）
    model       TEXT NOT NULL DEFAULT '',    -- 当前选中模型（冗余列，与 config_json.model 双写一致）
    models      TEXT NOT NULL DEFAULT '[]',  -- 固定写空数组 '[]'（见下方「models 格式」）
    config_json TEXT NOT NULL,               -- 完整配置（JSON 字符串，真正 schema 在这里）
    is_default  INTEGER NOT NULL DEFAULT 0   -- 默认配置标记，全局最多 1 个（部分唯一索引）
);
CREATE UNIQUE INDEX idx_ai_configs_default ON ai_configs(is_default) WHERE is_default = 1;

CREATE TABLE connection_secrets (
    connection_id TEXT NOT NULL,        -- AI 配置为 'ai_config.{ai_configs.id}'
    key         TEXT NOT NULL,          -- AI 配置固定 'config'
    secret      TEXT NOT NULL,          -- 迁移后恒空 ''（历史明文列，已废弃）
    secret_enc  TEXT,                   -- AES-256-GCM 加密信封（dbxenc1.{nonce}.{ciphertext}）
    PRIMARY KEY (connection_id, key)
);

CREATE TABLE data_migrations (
    migration_id TEXT PRIMARY KEY,     -- 'secret-store-v1'
    state        TEXT NOT NULL,        -- succeeded / pending / running / failed / not_required
    ...
);
```

> **双写约束（重要）**：DBX 同时使用顶层列 `model`/`models` 与 `config_json.model`/`config_json.models`。新版 DBX 在 UI 读取时以 `config_json` 为主，但列表/搜索可能读顶层列，**写入时必须双写保持一致**：`model` 列 = `config_json.model`，`models` 列 = `JSON.stringify(config_json.models)`。只写一处会导致模型列表在 DBX 界面显示为空。

> **models 格式（2026-12-31 实测修正）**：`models` 列与 `config_json.models` 只接受两种形态——**空数组 `[]`** 或 **对象数组 `[{"name": "...", "label": "...", "supportedEffortLevels": [...]}]`**（`AiModelListItem` 结构，`name` 必填，其余可选）。**字符串数组 `["a","b"]` 是启动杀手**：DBX v0.6.86 的 `AiModelListItem` 反序列化失败 → `inspect_data_migration` 抛异常 → 前端 `statusFailed` → 启动门禁卡死（`worker.log` 每 2 秒告警 `expected struct AiModelListItem`）。同步脚本**固定写 `[]`**（pi 模型清单不落入该字段，DBX 侧模型列表由用户在界面手动添加）；遇历史字符串数组一律转换为 `[]` 或对象数组。

## 密钥存储机制（v0.6.50+ secret-store-v1 迁移）

**`config_json.apiKey` 是死字段**：迁移完成后 DBX 只从 `connection_secrets` 读密钥，`config_json.apiKey` 恒为空字符串。写入时**不要**把明文密钥写进 `config_json.apiKey`（DBX 不读它，且明文落盘有安全风险）。

### 迁移状态判定

`data_migrations` 表的 `secret-store-v1` 行 `state = 'succeeded'` 是权威标记。但清库重建等场景下该表可能为空而 `connection_secrets` 已有加密记录——**两者任一满足即视为已迁移**（`dbx_secret.secret_migrated()` 实现此双重判定）。

### connection_secrets 加密信封格式

```
dbxenc1.{base64url_nonce}.{base64url_ciphertext}
```

- `nonce`：12 字节随机数（base64url 无填充编码）
- `ciphertext`：AES-256-GCM 密文（含 16 字节认证标签）
- `AAD`（附加认证数据）：`dbx-secret-v1\0{namespace}\0{key}`，其中 `namespace = connection_id`（如 `ai_config.{uuid}`），`key = 'config'`
- 明文：`{"apiKey": "sk-..."}`（JSON 字符串）

### 密钥来源（按优先级，`dbx_secret.read_key()` 实现）

1. `DBX_SECRET_KEY` 环境变量（base64url 32B 或 64 位 hex）
2. `DBX_SECRET_KEY_FILE` 环境变量（指向密钥文件）
3. Secret Service（keyring）：service=`com.dbx.app.secret-store.v1`，username=`local-data-encryption-key`，target=`default`
4. `~/.config/dbx/secret.key` 兼容文件（Linux 的 `default_key_path`）

密钥值格式：base64url 编码的 32 字节，或 64 位 hex 字符串。`dbx_secret._key_from_material()` 复刻 DBX 的 `SecretCodec::from_key_material` 解析逻辑。

### 脚本依赖

`dbx_secret.py` 依赖 `secretstorage`（Secret Service D-Bus 绑定）与 `cryptography`（AESGCM）。系统 Python 通常未装，**用 uv 运行**：

```bash
uv run --with secretstorage --with cryptography python3 scripts/sync-pi-to-dbx.py
uv run --with secretstorage --with cryptography python3 scripts/update-channel-key.py --channel <名> --host <主机> --targets dbx
```

## config_json 字段说明

真正的 schema 在 `config_json` JSON 列里。

| 字段 | 类型 | 示例值 | 说明 |
| --- | --- | --- | --- |
| `provider` | string | `"custom"` | 供应商预设：claude / openai / gemini / deepseek / qwen / minimax / ollama / openai-compatible / anthropic-compatible / custom（**同步脚本固定写 `custom`**，与用户手动新建格式一致；新版 DBX 新建默认 `openai-compatible`，旧 `custom` 仍兼容） |
| `apiKey` | string | `""` | **死字段（迁移后恒空）**——真实密钥在 `connection_secrets.secret_enc`（见上方「密钥存储机制」）。未迁移的旧库才写明文 |
| `authMethod` | string | `"bearer"` | 认证方式 |
| `endpoint` | string | `https://token.sensenova.cn/v1` | API 端点（baseUrl 去尾斜杠） |
| `model` | string | `"sensenova-6.8-flash-lite"` | 当前模型（与顶层 `model` 列**双写一致**） |
| `models` | array | `[]` | 同步脚本固定写**空数组**（见上方「models 格式」）；与顶层 `models` 列**双写一致** |
| `apiStyle` | string | `"completions"` | API 风格：completions / responses / anthropic-messages |
| `customHeaders` | object | `{}` | 自定义 HTTP 请求头（值敏感） |
| `proxyEnabled` / `proxyUrl` | bool / string | `false` / `""` | 代理设置 |
| `skipTlsVerify` | bool | `false` | 跳过 TLS 校验 |
| `enableThinking` | bool | `true` | 是否开启 thinking |
| `reasoningLevel` | string | `"default"` | 推理强度 |
| `maxOutputTokens` | number\|null | `null` | 最大输出 token |
| `contextWindow` | number\|null | `null` | 上下文窗口 |
| `maxRetries` | number\|null | `null` | API 重试次数（默认 2，范围 0–10） |
| `{codex,claudeCode,piAgent,opencode,cursor,grok,codebuddy,qoder}CliPath` | string\|null | `null` | 本地 CLI Agent 可执行文件路径 |
| 同名 `CliEnv` | object | `{}` | 本地 CLI Agent 额外环境变量 |

## 写入规则（sync-pi-to-dbx.py）

- **渠道匹配**：已有配置按 `config_json.endpoint`（baseUrl 去尾斜杠）优先匹配，其次 `name`（渠道显示名）；无匹配则新建（`id=uuid4`，`name=渠道显示名`）
- **模型筛选**：openrouter 渠道只补免费模型（id 含 `:free`/`-free`/`/free`），其它渠道全量同步；kilo/openrouter 从上游 API 提取免费模型（`fetch_free.py`）；opencode 不同步
- **模型清单**：pi 的模型列表**不写入** `ai_configs.models`（固定 `[]`）；仅同步渠道连接信息与当前选中 `model`
- **model 选取**：同族最高版本（族键 = 最后一段的开头连续字母，版本号 = 首个数字串，与其它 sync 脚本一致；`best` 取 pi 原序首族，避免排序错族）
- **models 列表**：固定 `[]`（顶层列与 `config_json.models` 双写）；同步时发现非空一律置空并记录变更
- **字段映射**：pi `api` → `apiStyle`（openai-completions→completions、openai-responses→responses、anthropic-messages→anthropic-messages）；`provider` **固定写 `custom`**；`baseUrl` → `endpoint`（去尾斜杠）
- **apiKey（按迁移态分支）**：
  - **已迁移**（`secret_migrated=True`）→ 写 `connection_secrets`（`dbx_secret.upsert_ai_secret()`：keyring 密钥 AES-256-GCM 加密，AAD 绑定 `ai_config.{id}`/`config`），`config_json.apiKey` 保持 `''`（死字段清理）
  - **未迁移** → 写 `config_json.apiKey` 明文（兼容旧库，等 DBX 自行迁移）
- **provider 统一**：已有记录 `provider` 为其它值（`openai-compatible`/`anthropic-compatible` 等）同步时一律纠正为 `custom`
- **只动这些字段**：`model` / `apiKey`（或 connection_secrets）/ `endpoint` / `apiStyle` / `provider` / `models` / `name`（新建时初始化完整结构）；已有记录的 `customHeaders`、代理、推理强度、CLI 路径等字段**不更新**
- **is_default 不改动**；新建记录写 0，默认配置由用户在 DBX 设置中手动指定
- **启动门禁预检**：写库前 `dbx_secret.preflight_models()` 扫描 `ai_configs.models`，发现字符串数组立即报错退出（避免写入后启动卡死）
- **写库前备份** `dbx.db.bak-YYYYMMDD`，写库后断言校验（行数只增不减、已有行 `id`/`is_default` 不变）
- **密钥不回显**：报告只写长度/变化状态（`dbx_secret.fingerprint` 风格：len + sha256 前 12 位），绝不输出 apiKey 内容

## 故障排查

### 启动卡死（migration wizard 不消失）

**症状**：DBX 启动后停在「数据安全升级」对话框，点重试无效；`worker.log` 反复告警。

**排查**：

```bash
tail -20 ~/.local/share/com.dbx.app/database-backups/worker.log | grep -E "invalid ai_configs|missing field|expected struct"
```

| 日志关键词 | 含义 | 修复 |
|---------|------|------|
| `string "..." expected struct AiModelListItem` | `models` 列为字符串数组（`["a","b"]`） | 转换为 `[]` 或对象数组 `[{"name":"a"}]` |
| `missing field 'name'` | 对象数组元素缺 `name` 字段 | 补 `name` 或转为 `[]` |
| `KEYRING_ACCESS_FAILED` | keyring 密钥不可读（ACL 拒绝/locked/条目缺失） | 见下方「密钥不可读」 |
| `SECRET_KEY_MISMATCH` | 密钥与密文不匹配（密钥被替换/损坏） | 需原密钥；无原密钥则走 credential reset（会丢失已存密码） |

**字符串数组 models 修复**（同步脚本的 `preflight_models` 会在写入前拦截，但历史数据需手动修复）：

```bash
# 把字符串数组转为 []（DBX 侧模型列表由用户手动添加）
sqlite3 ~/.local/share/com.dbx.app/dbx.db "
  UPDATE ai_configs SET models='[]', config_json=json_set(config_json,'$.models',json('[]'))
  WHERE json_array_length(models)>0 AND json_type(models,'$[0]' )='text';
"
```

### 密钥不可读（KEYRING_ACCESS_FAILED）

**症状**：diagnostic 显示 `keyProviderAvailable: false`、`keyStatus: "unavailable"`、`errorCode: "KEYRING_ACCESS_FAILED"`。

**排查**：

```bash
# 1. 确认 keyring 中 DBX 密钥条目存在且 unlocked
dbus-send --session --print-reply --dest=org.freedesktop.secrets \
  /org/freedesktop/secrets/collection/login org.freedesktop.DBus.Properties.Get \
  string:org.freedesktop.Secret.Collection string:Locked
# 应返回 boolean false

# 2. 用 dbx_secret 测试密钥读取
uv run --with secretstorage --with cryptography python3 -c "
import sys; sys.path.insert(0,'scripts'); import dbx_secret
k = dbx_secret.read_key()
print('密钥读取:', 'OK' if k else 'FAIL')
"
```

**修复**：
- keyring 条目缺失 → 启动 DBX 让它重新创建（首次会弹授权框，选「始终允许」）
- 条目 locked → 解锁 login keyring（`secret-tool unlock` 或桌面环境钥匙串管理）
- 无 D-Bus session bus（headless/SSH）→ 设 `DBX_SECRET_KEY_FILE` 指向密钥文件，或 `DBX_SECRET_KEY` 环境变量

### 双写校验

```bash
python3 -c "
import sqlite3, json, os
db = os.path.expanduser('~/.local/share/com.dbx.app/dbx.db')
con = sqlite3.connect(db)
for r in con.execute('SELECT name, model, models, config_json FROM ai_configs'):
    name, mcol, modelscol, cfgj = r
    cfg = json.loads(cfgj)
    ok_model = mcol == cfg.get('model','')
    ok_models = modelscol == json.dumps(cfg.get('models',[]), ensure_ascii=False) or json.loads(modelscol)==cfg.get('models',[])
    print(f'{name}: model双写={ok_model} models双写={ok_models} models格式={type(cfg.get(\"models\")).__name__}')
con.close()
"
```

### 查看配置与密钥

```bash
# 只读查看（不触发写锁）
sqlite3 ~/.local/share/com.dbx.app/dbx.db "SELECT name, model, is_default FROM ai_configs"

# 查看 connection_secrets 加密记录数（不显示内容）
sqlite3 ~/.local/share/com.dbx.app/dbx.db "SELECT connection_id, length(secret_enc) FROM connection_secrets WHERE connection_id LIKE 'ai_config.%'"

# 检查 config_json.apiKey 是否已清空（迁移后应为 0）
sqlite3 ~/.local/share/com.dbx.app/dbx.db "SELECT name, length(json_extract(config_json,'$.apiKey')) FROM ai_configs"
```

## 操作注意

- 写库前先退出 DBX 应用（避免 SQLite 写锁与运行时覆盖）；只读查看可直接 `sqlite3 dbx.db`
- **同步脚本用 uv 运行**（依赖 secretstorage + cryptography）：`uv run --with secretstorage --with cryptography python3 scripts/sync-pi-to-dbx.py`
- `dbx.db` 是敏感文件（`connection_secrets` 含加密密钥，`config_json` 未迁移库含明文 apiKey），切勿提交到版本库或外发；备份文件同样设 `0600`
- `is_default` 一律不改动，默认配置由用户在 DBX 设置中手动指定
- 密钥轮换用 `update-channel-key.py --targets dbx`（自动按迁移态分支写 connection_secrets 或 config_json 明文），不要靠 `sync-pi-to-dbx.py`（它是全量同步）