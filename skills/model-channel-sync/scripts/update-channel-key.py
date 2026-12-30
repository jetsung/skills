#!/usr/bin/env python3
"""渠道密钥轮换：把某个渠道在目标平台配置中**写死的明文密钥**更新为环境变量现值。

用法:
    python3 scripts/update-channel-key.py --channel moss --host mosi.cn
    python3 scripts/update-channel-key.py --channel moss --host mosi.cn --dry-run
    python3 scripts/update-channel-key.py --channel moss --host mosi.cn --targets qoder,codebuddy

背景：
- pi / omp / opencode / dsh 只写**密钥引用**（`!echo -n "$VAR"`、`{env:VAR}`、裸 env 名、`apiKeyEnv`），
  环境变量一改即自动生效，**不需要**本脚本。
- zcode / qoder / codebuddy / dbx / mimocode 写**明文实值**，环境变量变更后必须手动同步。

工作方式：
- 密钥来源：从 pi 的 `providers.{渠道}.apiKey`（`!echo -n "$VAR"` 形式）解析 env 名，取环境变量实值。
  密钥全程在进程内使用，**不出现在命令行参数、不写入日志、不回显**。
- 渠道定位：按渠道 baseUrl 主机（--host）在目标平台的渠道条目中匹配，**只改该渠道的 apiKey**。
- 目标条目里已是 `${VAR}` 变量引用的，一并解析为明文实值（与 codebuddy 同步脚本一致）。
- 写前备份（.bak-YYYYMMDD-HHMMSS），写后断言：**除 apiKey 字段外，配置结构与备份完全一致**。
- 幂等：新值与现值一致则不写文件。
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys

PI_PATH = os.path.expanduser('~/.pi/agent/models.json')

# 目标平台 → (配置文件, 说明)
TARGETS = {
    'qoder': ('~/.qoder/settings.json', '~/.qoder-cn/settings.json'),
    'codebuddy': ('~/.codebuddy/models.json',),
    'zcode': ('~/.zcode/v2/provider_config.json',),
    'mimocode': ('~/.config/mimocode/mimocode.jsonc',),
}

_ENV_BRACE = re.compile(r'^\{env:([A-Z0-9_]+)\}$')
_ENV_ECHO = re.compile(r'^!echo -n "\$([A-Z0-9_]+)"$')
_ENV_DOLLAR = re.compile(r'^\$\{?([A-Z0-9_]+)\}$')


def env_name_of(text):
    """占位符 → 环境变量名；非占位符返回 None。"""
    if not isinstance(text, str):
        return None
    for rx in (_ENV_ECHO, _ENV_BRACE, _ENV_DOLLAR):
        m = rx.match(text.strip())
        if m:
            return m.group(1)
    return None


def fingerprint(value):
    """密钥指纹（长度 + sha256 前 12 位），用于报告，不泄露内容。"""
    if not isinstance(value, str) or not value:
        return '空'
    return f'len={len(value)} sha={hashlib.sha256(value.encode()).hexdigest()[:12]}'


def strip_jsonc(text):
    """去掉 // 与 /* */ 注释和尾逗号；字符串字面量内的内容不动。"""
    out = []
    i, n = 0, len(text)
    in_str = esc = False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if esc:
                esc = False
            elif c == '\\':
                esc = True
            elif c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and text[i + 1] == '/':
            while i < n and text[i] != '\n':
                i += 1
            continue
        if c == '/' and i + 1 < n and text[i + 1] == '*':
            i += 2
            while i + 1 < n and not (text[i] == '*' and text[i + 1] == '/'):
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    text = ''.join(out)
    return re.sub(r',(\s*[}\]])', r'\1', text)


def load_json(path):
    raw = open(path, encoding='utf-8').read()
    if path.endswith('.jsonc'):
        return json.loads(strip_jsonc(raw))
    return json.loads(raw)


def resolve_new_key(channel, host):
    """从 pi 的渠道配置解析 env 名，取环境变量现值作为新密钥。"""
    pi = load_json(PI_PATH)
    prov = pi.get('providers', {}).get(channel)
    if not prov:
        # 回退：按 baseUrl 主机找渠道
        for name, p in pi.get('providers', {}).items():
            if host and host in str(p.get('baseUrl', '')):
                prov = p
                break
    if not prov:
        sys.exit(f'pi 配置中找不到渠道 {channel}')
    env = env_name_of(prov.get('apiKey'))
    if not env:
        sys.exit(f'渠道 {channel} 的 apiKey 不是占位符形式，无法解析环境变量名')
    value = os.environ.get(env)
    if not value:
        sys.exit(f'环境变量 {env} 未设置，无法取得新密钥')
    return env, value


def matches_host(url, host):
    return bool(url) and host in str(url)


def iter_qoder(data, host):
    """providers.{key}.apiKey —— 渠道以 baseUrl 匹配。"""
    for key, prov in (data.get('providers') or {}).items():
        if not isinstance(prov, dict):
            continue
        if matches_host(prov.get('baseUrl'), host) and 'apiKey' in prov:
            yield prov


def iter_codebuddy(data, host):
    """models[].apiKey —— 扁平条目，以 url 匹配。"""
    for entry in data.get('models') or []:
        if isinstance(entry, dict) and matches_host(entry.get('url'), host) and 'apiKey' in entry:
            yield entry


def iter_zcode(data, host):
    """config.providerConfigRules.providerRules[].config.access.apiKey。"""
    rules = ((data.get('config') or {}).get('providerConfigRules') or {}).get('providerRules') or []
    for rule in rules:
        cfg = (rule or {}).get('config') or {}
        api = cfg.get('api') or {}
        access = cfg.get('access') or {}
        if matches_host(api.get('baseUrl'), host) and 'apiKey' in access:
            yield access


def iter_mimocode(data, host):
    """provider.{key}.options.apiKey。"""
    for key, prov in (data.get('provider') or {}).items():
        if not isinstance(prov, dict):
            continue
        opts = prov.get('options') or {}
        if matches_host(opts.get('baseURL') or opts.get('baseUrl'), host) and 'apiKey' in opts:
            yield opts


HANDLERS = {
    'qoder': iter_qoder,
    'codebuddy': iter_codebuddy,
    'zcode': iter_zcode,
    'mimocode': iter_mimocode,
}


def strip_secrets(obj):
    """剥离所有 apiKey 字段，用于「除密钥外结构一致」的断言。"""
    if isinstance(obj, dict):
        return {k: strip_secrets(v) for k, v in obj.items() if k != 'apiKey'}
    if isinstance(obj, list):
        return [strip_secrets(v) for v in obj]
    return obj


def update_file(target, host, new_key, dry_run):
    """处理单个 JSON/JSONC 配置文件。返回 (是否改动, 报告行列表)。"""
    report = []
    changed = False
    for raw_path in TARGETS[target]:
        path = os.path.expanduser(raw_path)
        if not os.path.isfile(path):
            report.append(f'  {path}: 不存在，跳过')
            continue

        data = load_json(path)
        entries = list(HANDLERS[target](data, host))
        if not entries:
            report.append(f'  {path}: 未找到匹配 {host} 的渠道条目，跳过')
            continue

        touched = []
        for entry in entries:
            old = entry.get('apiKey')
            old_env = env_name_of(old)
            # 变量引用条目：按其自身变量名解析实值；解析不到则跳过该条目
            if old_env:
                resolved = os.environ.get(old_env)
                if resolved is None:
                    report.append(f'  {path}: 变量引用 {old_env} 未设置，跳过该条目')
                    continue
            entry['apiKey'] = new_key
            touched.append((old, old_env))

        if not touched:
            report.append(f'  {path}: 无可更新条目')
            continue

        same = all(old == new_key for old, _ in touched)
        if same:
            report.append(f'  {path}: {len(touched)} 处已是新值，无需写入')
            continue

        changed = True
        for old, old_env in touched:
            kind = f'变量引用 {old_env}' if old_env else '明文'
            report.append(f'  {path}: apiKey 更新（{kind} → 新值 {fingerprint(new_key)}；'
                          f'原 {fingerprint(old)}）')

        if dry_run:
            continue

        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        bak = f'{path}.bak-{stamp}'
        shutil.copy2(path, bak)
        bak_data = load_json(bak)
        report.append(f'  {path}: 备份 {bak}')

        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write('\n')

        written = load_json(path)
        assert strip_secrets(written) == strip_secrets(bak_data), \
            f'{path}: 除 apiKey 外结构发生变化，已中止'
        report.append(f'  {path}: 写入完成，结构断言通过')
    return changed, report


def update_dbx(host, new_key, dry_run):
    """dbx.db 的 ai_configs 表：按 endpoint 匹配渠道，更新 apiKey。

    密钥存储分支（2026-12-31 实测确认，见 references/dbx.md「密钥存储机制」）：
    - 已迁移（secret-store-v1）→ 写 connection_secrets（keyring 密钥 AES-256-GCM 加密），
      config_json.apiKey 保持 ''（死字段）
    - 未迁移 → 写 config_json.apiKey 明文（兼容旧库，等 DBX 自行迁移）
    迁移判定：dbx_secret.secret_migrated（data_migrations 标记 或 connection_secrets 有加密记录）。
    """
    import dbx_secret  # 同目录共享模块（keyring 读取 / AES-GCM 加解密 / 迁移检测）

    report = []
    changed = False
    data_dir = os.environ.get('DBX_DATA_DIR') or os.path.expanduser('~/.local/share/com.dbx.app')
    db = os.path.join(data_dir, 'dbx.db')
    if not os.path.isfile(db):
        report.append(f'  {db}: 不存在，跳过')
        return changed, report

    con = sqlite3.connect(db)
    try:
        migrated = dbx_secret.secret_migrated(con)
        secret_key = None
        if migrated:
            try:
                secret_key = dbx_secret.require_key()
            except RuntimeError as e:
                report.append(f'  dbx: 无法读取 keyring 密钥（{e}），跳过 connection_secrets 更新')
                return changed, report

        rows = con.execute('SELECT id, name, config_json FROM ai_configs').fetchall()
        updates = []  # (rid, name, old_desc, new_cfg_json | None, ai_secret_key | None)
        for rid, name, cfg_text in rows:
            try:
                cfg = json.loads(cfg_text)
            except Exception:
                continue
            if not matches_host(cfg.get('endpoint'), host):
                continue
            if migrated:
                # 迁移态：比对 connection_secrets 中的现值（不碰 config_json.apiKey 死字段）
                existing = dbx_secret.read_ai_secret(con, secret_key, rid)
                if existing == new_key:
                    report.append(f'  {name}: 已是新值（connection_secrets），无需写入')
                    continue
                # 同时清理 config_json.apiKey 死字段（若非空）
                if cfg.get('apiKey'):
                    cfg['apiKey'] = ''
                updates.append((rid, name, existing or '(空)', None, rid))
                report.append(f'  {name}: apiKey → connection_secrets（原 {fingerprint(existing) if existing else "(空)"} → 新值 {fingerprint(new_key)}）')
            else:
                # 未迁移：明文写 config_json.apiKey
                old = cfg.get('apiKey')
                if old == new_key:
                    report.append(f'  {name}: 已是新值，无需写入')
                    continue
                cfg['apiKey'] = new_key
                updates.append((rid, name, old, json.dumps(cfg, ensure_ascii=False), None))
                report.append(f'  {name}: apiKey 更新（原 {fingerprint(old)} → 新值 {fingerprint(new_key)}）')

        if not updates:
            report.append('  dbx: 无匹配条目')
            return changed, report
        if dry_run:
            return True, report

        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        bak = f'{db}.bak-{stamp}'
        shutil.copy2(db, bak)
        report.append(f'  {db}: 备份 {bak}')

        for rid, name, old_desc, new_cfg, ai_id in updates:
            if migrated:
                # 写 connection_secrets（加密），config_json 仅在死字段清理时更新
                dbx_secret.upsert_ai_secret(con, secret_key, ai_id, new_key)
                # 读取当前 config_json，清理 apiKey 死字段后写回
                cur = con.execute('SELECT config_json FROM ai_configs WHERE id=?', (rid,)).fetchone()[0]
                cfg = json.loads(cur)
                if cfg.get('apiKey'):
                    cfg['apiKey'] = ''
                    con.execute('UPDATE ai_configs SET config_json = ? WHERE id = ?',
                                (json.dumps(cfg, ensure_ascii=False), rid))
            else:
                con.execute('UPDATE ai_configs SET config_json = ? WHERE id = ?', (new_cfg, rid))
        con.commit()
        # 断言：ai_configs 行数不变
        rows_after = con.execute('SELECT id FROM ai_configs').fetchall()
        assert len(rows_after) == len(rows), 'dbx: ai_configs 行数发生变化'
        report.append(f'  dbx: 写入完成（{"connection_secrets 加密" if migrated else "config_json 明文"}），行数断言通过')
        changed = True
    finally:
        con.close()
    return changed, report


def main():
    ap = argparse.ArgumentParser(description='把某渠道写死的明文密钥更新为环境变量现值')
    ap.add_argument('--channel', required=True, help='pi 配置中的渠道名（如 moss）')
    ap.add_argument('--host', required=True, help='渠道 baseUrl 的主机片段（如 mosi.cn），用于在目标平台匹配渠道')
    ap.add_argument('--targets', default='qoder,codebuddy,zcode,mimocode,dbx',
                    help='逗号分隔的目标平台列表')
    ap.add_argument('--dry-run', action='store_true', help='只打印计划，不写文件')
    args = ap.parse_args()

    env, new_key = resolve_new_key(args.channel, args.host)
    print(f'渠道 {args.channel}: 主机 {args.host}，密钥来源环境变量 {env}')
    print(f'新密钥: {fingerprint(new_key)}')
    if args.dry_run:
        print('[dry-run] 未写入任何文件\n')

    any_change = False
    for target in [t.strip() for t in args.targets.split(',') if t.strip()]:
        print(f'== {target} ==')
        if target == 'dbx':
            changed, report = update_dbx(args.host, new_key, args.dry_run)
        elif target in HANDLERS:
            changed, report = update_file(target, args.host, new_key, args.dry_run)
        else:
            print(f'  未知目标平台 {target}')
            continue
        for line in report:
            print(line)
        any_change = any_change or changed
        print()

    print('结果：' + ('有更新' if any_change else '无需更新'))


if __name__ == '__main__':
    main()
