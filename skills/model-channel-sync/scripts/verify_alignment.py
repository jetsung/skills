#!/usr/bin/env python3
"""全平台渠道/模型对齐校验（以 pi 平台为基准）。

用法:
    python3 scripts/verify_alignment.py            # 渠道级对齐 + 模型级抽查（newapi / agllm）
    python3 scripts/verify_alignment.py --full     # 模型级校验扩展到全部渠道

校验内容:
  1. 渠道级：各平台的渠道集合（按 baseUrl 主机匹配）是否与 pi 的 providers 一致
  2. 模型级：各平台各渠道的模型 id 列表是否与 pi 一致

说明:
  - opencode / kilo CLI 部分渠道的 baseURL 是 {env:XXX_BASE_URL} 占位符，主机无法
    字面比对，脚本按「渠道 key 存在即对齐」处理。
  - atomcode 的 AtomGit 为用户要求保留的内置账号，视为豁免项（EXEMPT_EXTRA）。
"""
import json
import os
import re
import sqlite3
import sys

import yaml

HOME = os.path.expanduser('~')
PATHS = {
    'pi': f'{HOME}/.pi/agent/models.json',
    'omp': f'{HOME}/.omp/agent/models.yml',
    'opencode': f'{HOME}/.config/opencode/opencode.json',
    'kilo': f'{HOME}/.config/kilo/opencode.json',
    'mimocode': f'{HOME}/.config/mimocode/mimocode.jsonc',
    'codebuddy': f'{HOME}/.codebuddy/models.json',
    'zcode': f'{HOME}/.zcode/v2/provider_config.json',
    'qoder': f'{HOME}/.qoder/settings.json',
    'qoder-cn': f'{HOME}/.qoder-cn/settings.json',
    'dsh-web': f'{HOME}/.dsh/profiles/web/cordis.patch.yml',
    'dsh-desktop': f'{HOME}/.dsh/profiles/desktop/cordis.patch.yml',
    'atomcode': f'{HOME}/.atomcode/config.toml',
    'dbx': f'{HOME}/.local/share/com.dbx.app/dbx.db',
}
# 不在 pi 基准内、但明确保留的额外渠道/账号
EXEMPT_EXTRA = {('atomcode', 'AtomGit')}
# 渠道 key -> 各平台的本地渠道名映射（渠道级/模型级比对时使用）
DBX_NAME = {'newapi': 'NewAPI', 'agllm': 'agllm', 'sense': 'Sense', 'moss': 'moss', 'amd-cn': 'AMD CN'}


def load_jsonc(path):
    s = open(path).read()
    out, i, n, in_str, esc = [], 0, len(s), False, False
    while i < n:
        c = s[i]
        if in_str:
            out.append(c)
            if esc:
                esc = False
            elif c == '\\':
                esc = True
            elif c == '"':
                in_str = False
            i += 1
        else:
            if c == '"':
                in_str = True
                out.append(c)
                i += 1
            elif c == '/' and i + 1 < n and s[i + 1] == '/':
                while i < n and s[i] != '\n':
                    i += 1
            elif c == '/' and i + 1 < n and s[i + 1] == '*':
                i += 2
                while i + 1 < n and not (s[i] == '*' and s[i + 1] == '/'):
                    i += 1
                i += 2
            else:
                out.append(c)
                i += 1
    return json.loads(re.sub(r',\s*([}\]])', r'\1', ''.join(out)), strict=False)


def hosts(s):
    return set(re.findall(r'https?://([^/\s"\']+)', str(s or '')))


def pick_url(v):
    """从 opencode/kilo/mimocode 的 provider 条目中取 baseURL（兼容 settings/options 两级）。"""
    for sub in ('settings', 'options'):
        u = (v.get(sub) or {}).get('baseURL', '') or (v.get(sub) or {}).get('baseUrl', '')
        if u:
            return u
    return v.get('baseUrl', '') or v.get('baseURL', '')


# ---------------- 各平台渠道收集：{渠道key: {主机集合, 模型id列表}} ----------------

def collect_omp():
    d = yaml.safe_load(open(PATHS['omp']))
    return {k: {'hosts': hosts(v.get('baseUrl', '')),
                'models': sorted(m['id'] for m in v.get('models', []))}
            for k, v in d.get('providers', {}).items()}


def collect_opencode():
    d = load_jsonc(PATHS['opencode'])
    return {k: {'hosts': hosts(pick_url(v)), 'models': sorted(v.get('models', {}).keys())}
            for k, v in d.get('providers', {}).items()}


def collect_kilo():
    d = load_jsonc(PATHS['kilo'])
    return {k: {'hosts': hosts(pick_url(v)), 'models': sorted(v.get('models', {}).keys())}
            for k, v in d.get('provider', {}).items()}


def collect_mimocode():
    d = load_jsonc(PATHS['mimocode'])
    return {k: {'hosts': hosts(pick_url(v)), 'models': sorted(v.get('models', {}).keys())}
            for k, v in d.get('provider', {}).items()}


def collect_codebuddy():
    """扁平 models 数组：按 url 主机拆成多个伪渠道，便于逐渠道比对。"""
    d = json.load(open(PATHS['codebuddy']))
    groups = {}
    for m in d.get('models', []):
        mid = m.get('id')
        # Sense AI 渠道模型 id 按结构约定加 sense-ai/ 前缀（避免与 Sense 的 id 冲突），校验时还原
        if m.get('vendor') == 'Sense AI' and isinstance(mid, str) and mid.startswith('sense-ai/'):
            mid = mid[len('sense-ai/'):]
        for h in hosts(m.get('url', '')):
            groups.setdefault(h, {'hosts': {h}, 'models': []})
            groups[h]['models'].append(mid)
    for g in groups.values():
        g['models'] = sorted(g['models'])
    return groups


def collect_zcode():
    d = json.load(open(PATHS['zcode']))
    out = {}
    for r in d['config']['providerConfigRules']['providerRules']:
        out[r.get('providerName')] = {
            'hosts': hosts(r.get('config', {}).get('api', {}).get('baseUrl', '')),
            'models': sorted(r.get('config', {}).get('personalModelIds', []))}
    return out


def collect_qoder(path):
    d = json.load(open(path))
    out = {}
    for k, v in d.get('providers', {}).items():
        out[k] = {'hosts': hosts(v.get('baseUrl', '')),
                  'models': sorted(m.get('model') for m in v.get('models', []))}
    return out


def collect_dsh(path):
    d = yaml.safe_load(open(path))
    out = {}
    for item in (d if isinstance(d, list) else []):
        if isinstance(item, dict) and item.get('id') == 'llm-pi-ai':
            for k, v in (item.get('config', {}).get('providers') or {}).items():
                out[k] = {'hosts': hosts(v.get('baseURL', '')),
                          'models': sorted(x['id'] for x in v.get('models', []))}
    return out


def collect_atomcode():
    s = open(PATHS['atomcode']).read()
    accounts = {}
    for m in re.finditer(r'\[provider_accounts\.(?:"([^"]+)"|([A-Za-z0-9_]+))\]\n(?:(?!\[).)*?base_url = "([^"]+)"', s, re.S):
        accounts[m.group(1) or m.group(2)] = m.group(3)
    # 模型段 key 为 "<账号>/<渠道模型id>"（模型 id 内可含 "/"）
    models = {}
    for m in re.finditer(r'\[models\."([^"]+)"\]\naccount = "([^"]+)"\nmodel = "([^"]+)"', s):
        models.setdefault(m.group(2), []).append(m.group(3))
    return {k: {'hosts': {u}, 'models': sorted(models.get(k, []))} for k, u in accounts.items()}


def collect_dbx():
    con = sqlite3.connect(PATHS['dbx'])
    out = {}
    for n, c in con.execute('SELECT name, config_json FROM ai_configs'):
        cfg = json.loads(c)
        models = [x['id'] if isinstance(x, dict) else x for x in cfg.get('models', [])]
        out[n] = {'hosts': hosts(cfg.get('endpoint', '')), 'models': sorted(models)}
    con.close()
    return out


def main():
    full = '--full' in sys.argv
    pi = json.load(open(PATHS['pi']))['providers']
    pi_map = {k: hosts(v.get('baseUrl', '')) for k, v in pi.items()}
    pi_models = {k: sorted(m['id'] for m in v.get('models', [])) for k, v in pi.items()}
    pi_hosts_all = set().union(*pi_map.values())
    print('pi 渠道基准:', ', '.join(f'{k}({len(pi_models[k])})' for k in pi_map))
    print()

    collectors = {
        'omp': collect_omp,
        'opencode': collect_opencode,
        'kilo CLI': collect_kilo,
        'mimocode': collect_mimocode,
        'codebuddy': collect_codebuddy,
        'zcode': collect_zcode,
        'qoder': lambda: collect_qoder(PATHS['qoder']),
        'qoder-cn': lambda: collect_qoder(PATHS['qoder-cn']),
        'dsh(web)': lambda: collect_dsh(PATHS['dsh-web']),
        'dsh(desktop)': lambda: collect_dsh(PATHS['dsh-desktop']),
        'atomcode': collect_atomcode,
        'dbx': collect_dbx,
    }

    # 渠道 key 与 pi 渠道的对应关系（各平台命名不同）
    def find_channel(name, plat, plat_map):
        """返回 pi 渠道 key -> 平台渠道 key 的映射。"""
        mapping = {}
        for pk, ph in pi_map.items():
            hit = next((k for k, v in plat_map.items() if v['hosts'] & ph), None)
            if not hit and name in ('opencode', 'kilo CLI'):  # {env:XXX_BASE_URL} 占位符：按 key 近似匹配
                hit = next((k for k in plat_map if pk.lower() in k.lower().replace('-', '').replace('_', '') or
                            k.lower() in pk.lower()), None)
            if not hit and name == 'atomcode':
                hit = {'sense': 'Sense', 'newapi': 'NewAPI',
                       'sense-ai': 'SenseAI', 'moss': 'Moss', 'agllm': 'Agllm'}.get(pk)
            if not hit and name == 'dbx':
                hit = DBX_NAME.get(pk)
            if not hit and name == 'zcode':  # zcode 的 providerName 与 pi 渠道 key 近似
                hit = {'amd-cn': 'amd', 'moss': 'Moss'}.get(pk, pk)
            if hit:
                mapping[pk] = hit
        return mapping

    print('渠道级对齐:')
    all_ok = True
    mappings = {}
    for name, fn in collectors.items():
        plat = fn()
        mapping = find_channel(name, name, plat)
        mappings[name] = (plat, mapping)
        missing = [pk for pk in pi_map if pk not in mapping]
        rev = {v: k for k, v in mapping.items()}
        extra = sorted(k for k in plat if k not in rev and (name, k) not in EXEMPT_EXTRA)
        if missing or extra:
            all_ok = False
            print(f'  {name:14s} ({len(plat)} 个) 缺少: {missing} 多出: {extra}')
        else:
            print(f'  {name:14s} ({len(plat)} 个) ✓ 对齐')

    print()
    print('模型级校验:')
    for pk in pi_map:
        print(f'  [{pk}] 基准 {len(pi_models[pk])} 个')
        for name, (plat, mapping) in mappings.items():
            key = mapping.get(pk)
            ids = plat.get(key, {}).get('models') if key else None
            if ids is None:
                print(f'    {name:14s} ⚠ 未匹配到渠道')
                all_ok = False
                continue
            if ids == pi_models[pk]:
                if full or pk in ('newapi', 'agllm'):
                    print(f'    {name:14s} ✓ {len(ids)} 个一致')
            else:
                all_ok = False
                diff = set(ids) ^ set(pi_models[pk])
                print(f'    {name:14s} ✗ 差异: {sorted(diff)}')

    print()
    print('总结论:', '全平台对齐，无差异' if all_ok else '存在差异，见上')
    return 0 if all_ok else 1


if __name__ == '__main__':
    sys.exit(main())
