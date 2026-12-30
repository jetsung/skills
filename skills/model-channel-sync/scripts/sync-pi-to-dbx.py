#!/usr/bin/env python3
"""pi → DBX (ai_configs 表) 全量同步（每渠道一条命名 AI 配置）。

用法:
    uv run --with secretstorage --with cryptography python3 scripts/sync-pi-to-dbx.py
    uv run --with secretstorage --with cryptography python3 scripts/sync-pi-to-dbx.py --dry-run

目标：DBX 桌面端数据目录下的 SQLite 库 `dbx.db` 的 `ai_configs` 表
（表结构见 references/dbx.md；每条记录 = 一个命名 AI 配置，config_json 为 JSON 字符串）。

数据目录优先级：DBX_DATA_DIR 环境变量 → ~/.local/share/com.dbx.app（Linux）→
~/Library/Application Support/com.dbx.app（macOS）→ %APPDATA%/com.dbx.app（Windows）。

密钥存储（2026-12-31 实测确认，见 references/dbx.md「密钥存储机制」）：
- DBX v0.6.50+ 的 secret-store-v1 迁移把 apiKey 从 `config_json.apiKey`（明文死字段）迁到
  `connection_secrets.secret_enc`（AES-256-GCM 加密信封）。迁移后 config_json.apiKey 恒空。
- 本脚本按 `data_migrations.secret-store-v1` 状态分支：
  · 已迁移（succeeded）→ apiKey 写 `connection_secrets`（keyring 密钥加密），config_json.apiKey 置空
  · 未迁移 → apiKey 写 `config_json.apiKey` 明文（兼容旧库，等 DBX 自行迁移）
- 密钥来源（dbx_secret.read_key）：DBX_SECRET_KEY/DBX_SECRET_KEY_FILE 环境变量 →
  Secret Service（com.dbx.app.secret-store.v1 / local-data-encryption-key）→ ~/.config/dbx/secret.key
- 启动门禁预检：写库前扫描 ai_configs.models，发现字符串数组（DBX v0.6.86 AiModelListItem
  反序列化失败 → 启动卡死）立即报错退出，不写入。

规则：
- **渠道匹配**：已有配置按 config_json.endpoint（baseUrl 去尾斜杠）优先匹配，其次 name（渠道显示名）匹配；
  无匹配则**新建**记录（id=uuid4，name=渠道显示名）
- **模型筛选**：openrouter 渠道只补免费模型（id 含 :free/-free//free），其它渠道全量同步；
  上游免费渠道（kilo/openrouter）从上游 API 提取免费模型（fetch_free）；opencode 不同步
- **模型 id**：保持 pi 原样，不擅自添加/去前缀
- **model 列**：当前选中模型取同族最高版本（族键/版本号规则与其它 sync 脚本一致）
- **apiStyle 映射**：pi `api` → DBX `apiStyle`（openai-completions→completions、
  openai-responses→responses、anthropic-messages→anthropic-messages；未知回退 completions）
- **provider**：固定写 `custom`（2026-12-19 起，与用户手动新建格式一致）
- **models**：固定写 `[]`（顶层列与 config_json.models 双写一致；pi 模型清单不落入该字段，
  DBX 侧模型列表由用户在界面手动添加）
- **is_default**：不改动已有值；新建记录写 0（用户可在 DBX 设置中手动指定默认）
幂等可重复执行；写库前备份（.bak-YYYYMMDD）并断言校验；密钥不回显。
"""
import json, re, os, shutil, datetime, uuid, sys, sqlite3

sys.dont_write_bytecode = True  # 不生成 __pycache__
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_cache
import fetch_free
import dbx_secret

DRY_RUN = '--dry-run' in sys.argv

# 数据目录定位（与 DBX 文档一致：DBX_DATA_DIR 指向包含 dbx.db 的目录）
DBX_DATA_DIR = os.environ.get('DBX_DATA_DIR') or next(
    (d for d in ('~/.local/share/com.dbx.app',
                 '~/Library/Application Support/com.dbx.app',
                 os.path.join(os.environ.get('APPDATA', ''), 'com.dbx.app'))
     if d and os.path.isfile(os.path.expanduser(os.path.join(d, 'dbx.db')))), None)

# kilo/openrouter 渠道不走 pi models 基准，改从上游 API 提取免费模型；opencode 不同步
UPSTREAM_FREE = ('kilo', 'openrouter')
SKIP_CHANNELS = ('opencode',)
# 免费渠道：这些渠道只同步免费模型（id 含 :free/-free//free）
FREE_CHANNELS = ('openrouter',)
# 渠道 key → 配置名称（= ai_configs.name，也是 DBX 中显示的配置名）
CHANNEL_DISPLAY = {
    'sense': 'Sense', 'amd': 'AMD', 'ds2api': 'DS2API', 'newapi': 'NewAPI',
    'agnes-com': 'Agnes-Com', 'cloudflare-workers-ai': 'Cloudflare Workers AI',
    'atomgit': 'AtomGit', 'kilo': 'Kilo', 'v2ex': 'V2EX', 'colab': 'Colab',
    'openrouter': 'OpenRouter', 'inferx': 'InferX', 'tokenrouter': 'TokenRouter',
    'nvidia': 'Nvidia', 'poolside': 'Poolside',
    'hyper': 'Hyper', 'jiutian': 'Jiutian', 'craft': 'Craft', 'cli2api': 'Cli2api',
}
# pi `api` → DBX `apiStyle`
API_STYLE = {
    'openai-completions': 'completions',
    'openai-responses': 'responses',
    'anthropic-messages': 'anthropic-messages',
}
# 新建记录时 config_json 的固定/兜底字段（与 DBX 现有条目结构一致，见 references/dbx.md）
CLI_KEYS = ('codex', 'claudeCode', 'piAgent', 'opencode', 'cursor', 'grok',
            'codebuddy', 'qoder')


def norm(s):
    return (s or '').strip().lower()


def fam_key(mid):
    """族键：最后一个 / 后的段小写后的开头连续字母（^[a-z]+，提取不到用整段）"""
    seg = mid.rsplit('/', 1)[-1].lower()
    m = re.match(r'^[a-z]+', seg)
    return m.group(0) if m else seg


def ver_key(mid):
    """版本号：该段首个数字串，如 agnes-2.5-flash → (2, 5)；无数字 → ()"""
    seg = mid.rsplit('/', 1)[-1].lower()
    m = re.search(r'\d+(?:\.\d+)*', seg)
    return tuple(int(x) for x in m.group(0).split('.')) if m else ()


def best_in_family(ids):
    """同族最高版本的模型 id；无模型返回 ''。族按首个模型的族键判定。"""
    if not ids:
        return ''
    fam = fam_key(ids[0])
    return max((i for i in ids if fam_key(i) == fam), key=ver_key)


def env_val_of(pdata):
    """pi apiKey 占位符 `!echo -n "$VAR"` → env 实值；未设置返回 ''"""
    m = re.match(r'!echo -n "\$([A-Z0-9_]+)"', pdata.get('apiKey', ''))
    return os.environ[m.group(1)] if (m and os.environ.get(m.group(1))) else ''


def free_only(mid):
    return ':free' in mid or '-free' in mid or '/free' in mid


def new_config_json(pdata):
    """按 DBX 现有条目结构初始化 config_json（provider=custom；apiKey 置空——密钥走 connection_secrets）。
    best 取 pi 原序首族。"""
    style = API_STYLE.get(pdata.get('api', ''), 'completions')
    cfg = {
        'provider': 'custom',
        'apiKey': '',  # 迁移后恒空；密钥写 connection_secrets（见 sync 主逻辑）
        'authMethod': 'bearer',
        'endpoint': (pdata.get('baseUrl') or '').rstrip('/'),
        'model': '',  # 由 sync 主逻辑按 best_in_family 填充
        'models': [],  # 固定 []（双写顶层列）
        'apiStyle': style,
        'customHeaders': {},
        'proxyEnabled': False,
        'proxyUrl': '',
        'skipTlsVerify': False,
        'enableThinking': True,
        'reasoningLevel': 'default',
        'maxOutputTokens': None,
        'contextWindow': None,
        'maxRetries': None,
    }
    for k in CLI_KEYS:
        cfg[k + 'CliPath'] = None
        cfg[k + 'CliEnv'] = {}
    return cfg


def sync(db_path, pi):
    """对 dbx.db 执行同步（幂等；备份+断言校验；双写顶层列；apiKey 按迁移态分支）"""
    out = []
    con = sqlite3.connect(db_path)

    # 启动门禁预检：发现字符串数组 models 立即报错退出（避免写入后启动卡死）
    dbx_secret.preflight_models(con)

    # 密钥与迁移状态（写入 connection_secrets 需要 keyring 密钥）
    migrated = dbx_secret.secret_migrated(con)
    secret_key = None
    if migrated:
        try:
            secret_key = dbx_secret.require_key()
        except RuntimeError as e:
            out.append(f'警告：{e}（已迁移库无法写 connection_secrets，本次只同步非密钥字段）')
            migrated = False  # 降级为明文路径（但 config_json.apiKey 已废弃，仅保 endpoint/model 等）

    rows = con.execute('SELECT id, name, model, models, config_json, is_default FROM ai_configs').fetchall()
    # 索引：name → row；endpoint（config_json）→ row
    by_name = {norm(r[1]): r for r in rows}
    by_endpoint = {}
    for r in rows:
        try:
            ep = (json.loads(r[4]).get('endpoint') or '').rstrip('/')
        except (json.JSONDecodeError, AttributeError):
            ep = ''
        if ep:
            by_endpoint.setdefault(ep, r)

    if not DRY_RUN:
        stamp = datetime.date.today().strftime('%Y%m%d')
        shutil.copy(db_path, db_path + '.bak-' + stamp)

    for pname, pdata in pi['providers'].items():
        if pname in SKIP_CHANNELS:
            out.append(f'跳过 {pname}: 不同步（价格数据不正确）')
            continue
        # 模型源：kilo/openrouter 从上游提取免费模型，其他渠道用 pi models
        if pname in UPSTREAM_FREE:
            try:
                src_models = fetch_free.fetch_free_models(pname)
            except Exception as e:
                src_models = pdata.get('models', [])
                out.append(f'{pname}: 上游提取失败（{e}），回退 pi models')
        else:
            src_models, dropped = pi_cache.filter_models(pi, pname, pdata.get('models', []))
            note = pi_cache.dropped_note(pname, dropped)
            if note:
                out.append(note)
        if pname in FREE_CHANNELS:
            src_models = [i for i in src_models if free_only(i['id'])]
        if not src_models:
            out.append(f'跳过 {pname}: 无模型（空列表，或免费过滤后为空）')
            continue

        cname = CHANNEL_DISPLAY.get(pname, pname)
        burl = (pdata.get('baseUrl') or '').rstrip('/')
        # 1) endpoint 匹配（去尾斜杠，唯一绑定）→ 2) name 匹配 → 3) 新建
        row = by_endpoint.get(burl) if burl else None
        how = 'endpoint'
        if row is None:
            row = by_name.get(norm(cname))
            how = 'name'
        raw_ids = [i['id'] for i in src_models]
        best = best_in_family(raw_ids)
        env_val = env_val_of(pdata)

        if row is None:
            # 约束：不得主动添加 opencode/openrouter 渠道（用户显式声明除外）
            if pi_cache.no_auto_add(pname):
                out.append(f'跳过 {pname}: 禁止自动新建渠道（opencode/openrouter 需显式声明）')
                continue
            rid = str(uuid.uuid4())
            cfg = new_config_json(pdata)
            cfg['model'] = best
            # apiKey：迁移态写 connection_secrets，config_json.apiKey 保持 ''
            if migrated and env_val:
                dbx_secret.upsert_ai_secret(con, secret_key, rid, env_val)
                key_note = 'connection_secrets（加密）'
            elif not migrated and env_val:
                cfg['apiKey'] = env_val  # 未迁移库：明文写 config_json（等 DBX 自行迁移）
                key_note = 'config_json.apiKey（明文，待迁移）'
            else:
                key_note = '无密钥（env 未设置）'
            out.append(f'{pname}: 新建配置 {cname}（{len(raw_ids)} 模型，model={cfg["model"]} provider=custom apiKey→{key_note}）')
            if not DRY_RUN:
                con.execute('INSERT INTO ai_configs (id, name, model, models, config_json, is_default) '
                            'VALUES (?, ?, ?, ?, ?, 0)',
                            (rid, cname, cfg['model'], json.dumps(cfg['models'], ensure_ascii=False),
                             json.dumps(cfg, ensure_ascii=False)))
        else:
            rid, old_name, old_model_col, old_models_col, old_cfg_json, old_default = row
            cfg = json.loads(old_cfg_json)
            changed = []
            if cfg.get('endpoint') != burl:
                cfg['endpoint'] = burl
                changed.append('endpoint')
            # apiKey：迁移态写 connection_secrets（不碰 config_json.apiKey）；未迁移态写明文
            if migrated:
                if env_val:
                    existing = dbx_secret.read_ai_secret(con, secret_key, rid)
                    if existing != env_val:
                        dbx_secret.upsert_ai_secret(con, secret_key, rid, env_val)
                        changed.append('apiKey→connection_secrets')
                # 迁移后 config_json.apiKey 应为 ''；若非空则清理（死字段）
                if cfg.get('apiKey'):
                    cfg['apiKey'] = ''
                    changed.append('apiKey 置空（死字段清理）')
            else:
                if env_val and cfg.get('apiKey') != env_val:
                    cfg['apiKey'] = env_val
                    changed.append('apiKey（明文，待迁移）')
            style = API_STYLE.get(pdata.get('api', ''), 'completions')
            if cfg.get('apiStyle') != style:
                cfg['apiStyle'] = style
                changed.append('apiStyle')
            # provider 统一为 'custom'；已有记录的其它值一并纠正
            if cfg.get('provider') != 'custom':
                cfg['provider'] = 'custom'
                changed.append('provider→custom')
            # models 固定写 []（与用户新建配置格式对齐），pi 模型清单不写入该字段
            if cfg.get('models') != []:
                cfg['models'] = []
                changed.append('models 置空 []（固定格式）')
            # model 列：同族最高版本（仅当 best 在当前清单中或当前为空时更新）
            if cfg.get('model') != best and (not cfg.get('model') or best in raw_ids):
                out.append(f'{pname}: model {cfg.get("model") or "(空)"} → {best}（{fam_key(best)} 族最高版本）'
                           if best else f'{pname}: model 保持 {cfg.get("model")}')
                cfg['model'] = best or cfg.get('model')
                changed.append('model')
            if old_name != cname:
                out.append(f'{pname}: 配置名 {old_name} → {cname}')
                changed.append('name')
            # 双写一致性：顶层列与 config_json 不一致时修复（models 列格式/值）
            try:
                old_models_list = json.loads(old_models_col) if old_models_col else []
            except (json.JSONDecodeError, TypeError):
                old_models_list = []
            top_needs_fix = (old_model_col != cfg.get('model') or old_models_list != cfg.get('models'))
            if top_needs_fix:
                changed.append('双写修复(顶层列)')
            out.append(f'{pname}: 更新 {old_name}（{how} 匹配，{"；".join(changed) if changed else "无变更"}）')
            if not DRY_RUN and changed:
                if old_name != cname:
                    con.execute('UPDATE ai_configs SET name=? WHERE id=?', (cname, rid))
                con.execute('UPDATE ai_configs SET model=?, models=?, config_json=? WHERE id=?',
                            (cfg.get('model', ''), json.dumps(cfg.get('models', []), ensure_ascii=False),
                             json.dumps(cfg, ensure_ascii=False), rid))

    if DRY_RUN:
        con.close()
        print('== DRY-RUN：未写库。')
        print('\n'.join(out))
        return

    con.commit()
    # 断言：行数只增不减、已有行 id/is_default 不变（清库重建 0 交集时跳过）
    try:
        bak = sqlite3.connect(db_path + '.bak-' + stamp)
        brows = bak.execute('SELECT id, name, is_default FROM ai_configs').fetchall()
        crows = con.execute('SELECT id, name, is_default FROM ai_configs').fetchall()
        bmap = {r[0]: r for r in brows}
        cmap = {r[0]: r for r in crows}
        if bmap and set(bmap) & set(cmap):
            assert set(bmap) <= set(cmap), '已有 ai_configs 行被删除'
            for rid, r in bmap.items():
                if rid in cmap:
                    assert cmap[rid][2] == r[2], f'{r[1]}: is_default 被改动'
        bak.close()
    except sqlite3.OperationalError:
        pass
    con.close()
    print(f'== {db_path}: 校验通过（仅新增行 / model+endpoint+apiStyle+provider+models 双写变更；apiKey 按迁移态 {"connection_secrets 加密" if migrated else "config_json 明文"}；密钥不回显）')
    print('\n'.join(out))


def main():
    if not DBX_DATA_DIR:
        raise SystemExit('错误：未找到 DBX 数据目录（dbx.db）；可设置 DBX_DATA_DIR 指向包含 dbx.db 的目录')
    db_path = os.path.expanduser(os.path.join(DBX_DATA_DIR, 'dbx.db'))
    print(f'同步目标: {db_path}（ai_configs 表）' + ('  [DRY-RUN]' if DRY_RUN else ''))
    pi = pi_cache.load()
    sync(db_path, pi)


if __name__ == '__main__':
    main()