#!/usr/bin/env python3
"""pi → kilo CLI 同步（V1 结构，合并式 / --replace / --dry-run）。

kilo CLI 是 opencode v1.18.x 的 fork，配置必须用 V1 结构：
`provider`（单数）/ `npm`（无 `aisdk:` 前缀）/ `options` / 模型 `id` /
`variants` 对象 / `plugin`（单数）。opencode V2 的 `providers` / `plugins` /
`package` / `settings` / `modelID` 会被 kilo 拒绝（`kilo config check` 报
`Unrecognized keys`），脚本检测到 V2 时自动迁移为 V1。

用法:
    python3 scripts/sync-pi-to-kilo.py
    python3 scripts/sync-pi-to-kilo.py --replace     # 完全替换（删渠道/模型，自动新建）
    python3 scripts/sync-pi-to-kilo.py --dry-run     # 只打印计划，不写文件
    KILO_CONFIG=<副本路径> python3 scripts/sync-pi-to-kilo.py   # 副本试运行

密钥保留 `{env:VAR}` 占位符（pi 的 `!echo -n "$VAR"` 转 `{env:VAR}`，不解析明文，
与 mimocode 明文策略相反）。幂等可重复执行；写前自动备份
（`.bak-YYYYMMDD-HHMMSS`）；断言校验只允许 V2→V1 迁移、models 新增、限制字段
同步与 npm 空值补充；密钥不回显。
"""
import argparse
import copy
import datetime
import json
import os
import re
import shutil
import sys

sys.dont_write_bytecode = True  # 不生成 __pycache__
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_cache

NPM_DEFAULT = '@ai-sdk/openai-compatible'  # kilo V1：无 aisdk: 前缀
KILO_SCHEMA = 'https://app.kilo.ai/config.json'
ALIAS = {'cloudflare-workers-ai': 'cloudflare-workers-ai'}  # 与 pi 同名，保留可扩展
KEEP_CHANNELS = {'magpie'}
_ENV_ECHO_RE = re.compile(r'^!echo -n "\$([A-Z0-9_]+)"$')
_ENV_BRACE_RE = re.compile(r'^\{env:([A-Z0-9_]+)\}$')


def strip_jsonc(text):
    """去掉 // 与 /* */ 注释和尾逗号，返回可 json.loads 的文本。字符串字面量内的内容不动。"""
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
    return json.loads(re.sub(r',(\s*[}\]])', r'\1', ''.join(out)))


def load_json(path):
    text = open(path, encoding='utf-8').read()
    if path.endswith('.jsonc') or text.lstrip().startswith('//') or '/*' in text[:200]:
        try:
            return strip_jsonc(text)
        except json.JSONDecodeError:
            pass
    return json.loads(text)


def resolve_kilo_path():
    """KILO_CONFIG > 已有 kilo.jsonc > 已有 opencode.json > 默认新建 kilo.jsonc。"""
    env = os.environ.get('KILO_CONFIG')
    if env:
        return os.path.expanduser(env)
    for p in (os.path.expanduser('~/.config/kilo/kilo.jsonc'),
              os.path.expanduser('~/.config/kilo/opencode.json')):
        if os.path.isfile(p):
            return p
    return os.path.expanduser('~/.config/kilo/kilo.jsonc')


def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def pi_key_to_env(value):
    """pi 的 `!echo -n "$VAR"` → `{env:VAR}`；已是占位符/明文原样返回。"""
    value = value or ''
    m = _ENV_ECHO_RE.match(value)
    return '{env:' + m.group(1) + '}' if m else value


def ensure_npm(prov):
    """provider 缺失/为空时补 npm 默认适配器，插在 options 之前；已有值不动。返回是否补入。"""
    if prov.get('npm'):
        return False
    items = list(prov.items())
    prov.clear()
    inserted = False
    for k, v in items:
        if k == 'options' and not inserted:
            prov['npm'] = NPM_DEFAULT
            inserted = True
        prov[k] = v
    if not inserted:
        prov['npm'] = NPM_DEFAULT
    return True


def oc_v2_to_kilo(providers):
    """opencode V2 provider 块 → kilo V1 形状。

    复用 sync-opencode-to-mimocode.py:oc_v2_to_mimo 的映射，并补充 V1 专属：
    package→npm（去 aisdk: 前缀）、settings→options、modelID→id、
    variants 数组→对象、capabilities.tools→tool_call。settings 内 `{env:VAR}`
    原样保留，绝不解析明文。
    """
    out = {}
    for pid, cfg in providers.items():
        if not isinstance(cfg, dict):
            out[pid] = cfg
            continue
        nc = {}
        for k, v in cfg.items():
            if k == 'package':
                nc['npm'] = v[len('aisdk:'):] if isinstance(v, str) and v.startswith('aisdk:') else v
            elif k == 'settings':
                nc['options'] = v
            elif k == 'models':
                nm = {}
                for mk, mv in (v or {}).items():
                    if not isinstance(mv, dict):
                        nm[mk] = mv
                        continue
                    m = copy.deepcopy(mv)
                    if 'modelID' in m:
                        m['id'] = m.pop('modelID')
                    if isinstance(m.get('variants'), list):
                        vmap = {}
                        for var in m['variants']:
                            if isinstance(var, dict) and var.get('id'):
                                vmap[var['id']] = {kk: vv for kk, vv in var.items() if kk != 'id'}
                        m['variants'] = vmap
                    caps = m.pop('capabilities', None)
                    if isinstance(caps, dict) and 'tools' in caps:
                        m['tool_call'] = bool(caps['tools'])
                    nm[mk] = m
                nc['models'] = nm
            else:
                nc[k] = v
        out[pid] = nc
    return out


def strip_context_only_limits(provider):
    """移除仅含 context 缺 output 的 limit（kilo V1 要求 limit 同时含 context+output，
    否则该模型被 `kilo config check` 判为 Skipped invalid model configuration）。
    返回移除条数。"""
    n = 0
    for cfg in provider.values():
        for m in ((cfg or {}).get('models') or {}).values():
            if not isinstance(m, dict):
                continue
            lim = m.get('limit')
            if isinstance(lim, dict) and 'context' in lim and 'output' not in lim:
                m.pop('limit', None)
                n += 1
    return n


def migrate_v2_to_kilo(cfg):
    """整份配置 V2 → kilo V1，返回 (new_cfg, notes)。已是 V1 则原样返回。"""
    need = isinstance(cfg.get('providers'), dict) or 'plugins' in cfg
    if not need:
        return cfg, []
    assert not ('provider' in cfg and 'providers' in cfg), \
        '同时存在 provider 与 providers，拒绝自动迁移（请人工核对）'
    notes, out = [], {}
    for k, v in cfg.items():
        if k == 'providers':
            out['provider'] = oc_v2_to_kilo(v)
            notes.append(f'providers → provider（{len(v)} 个渠道：package→npm / settings→options / modelID→id）')
        elif k == 'plugins':
            out['plugin'] = v
            notes.append(f'plugins → plugin（{len(v)} 个插件）')
        elif k == '$schema':
            out[k] = KILO_SCHEMA
            notes.append('$schema → ' + KILO_SCHEMA)
        else:
            out[k] = v  # model / mcp 等原样保留
    return out, notes


def verify(before, after, srclim_by_key, replace):
    """断言：V2 残留键清除、顶层非 provider 字段不变、仅 models 新增/限制同步/npm 空值补充、占位符保留。"""
    assert 'providers' not in after and 'plugins' not in after, 'V2 残留键未清除'
    assert after.get('$schema') == KILO_SCHEMA, '$schema 不是 kilo 地址'
    btop = {k: v for k, v in before.items() if k not in ('provider', 'plugin')}
    atop = {k: v for k, v in after.items() if k not in ('provider', 'plugin')}
    assert btop == atop, '非 provider/plugin 顶层字段被改动'
    assert before.get('plugin') == after.get('plugin'), 'plugin 字段被改动'
    bp = before.get('provider') or {}
    ap = after.get('provider') or {}
    assert isinstance(ap, dict), 'provider 段缺失或不是对象'
    if replace:
        keep = [k for k in bp if k in ap]
        assert [k for k in ap if k in bp] == keep, '保留 provider 键序被改动'
    else:
        assert set(bp) <= set(ap), '已有 provider 被删除'
        assert list(bp) == [k for k in ap if k in bp], 'provider 键序被改动'
    for k in ap:
        b, c = bp.get(k), ap[k]
        if b is None:
            # 新建 provider：apiKey 必须是占位符或空，不得为明文
            api = (c.get('options') or {}).get('apiKey', '')
            assert not api or _ENV_BRACE_RE.match(api), f'{k}: 新建 provider 密钥非占位符'
            continue
        bm, cm = b.get('models') or {}, c.get('models') or {}
        allow_all = srclim_by_key.get(k, {})
        for mk, mv in bm.items():
            if mk not in cm:
                continue
            assert {kk: vv for kk, vv in mv.items() if kk != 'limit'} == \
                   {kk: vv for kk, vv in cm[mk].items() if kk != 'limit'}, f'{k}: 现有模型条目 {mk} 被改动'
            allow = allow_all.get(mk, {})
            for lk, lv in ((mv.get('limit') or {}) if isinstance(mv, dict) else {}).items():
                if (cm[mk].get('limit') or {}).get(lk) != lv:
                    assert allow.get(lk) == (cm[mk].get('limit') or {}).get(lk), \
                        f'{k}: 现有模型条目 {mk} 的 limit.{lk} 被改动（无来源依据）'
        assert {kk: vv for kk, vv in b.items() if kk not in ('models', 'options', 'npm')} == \
               {kk: vv for kk, vv in c.items() if kk not in ('models', 'options', 'npm')}, \
               f'{k}: 非 models/options/npm 字段被改动'
        if b.get('npm'):
            assert c.get('npm') == b['npm'], f'{k}: npm 已有值被改动'
        else:
            assert c.get('npm') in (None, '', NPM_DEFAULT), f'{k}: npm 被非法改动'
        bo, co = b.get('options') or {}, c.get('options') or {}
        for kk, vv in bo.items():
            if kk == 'baseURL':
                assert co.get('baseURL') == vv or (not vv and co.get('baseURL')), \
                    f'{k}: baseURL 被改动（已有值）'
            else:
                assert co.get(kk) == vv, f'{k}: options.{kk} 被改动'


def main():
    ap = argparse.ArgumentParser(description='pi → kilo CLI 同步（V1 结构，占位符密钥）')
    ap.add_argument('--replace', action='store_true', help='以 pi 为基准完全替换渠道/模型')
    ap.add_argument('--dry-run', action='store_true', help='只打印计划，不写文件')
    args = ap.parse_args()

    path = resolve_kilo_path()
    raw = load_json(path) if os.path.isfile(path) else {}
    if not isinstance(raw, dict):
        sys.exit(f'目标配置不是对象: {path}')
    cfg, mig_notes = migrate_v2_to_kilo(raw)
    provider = cfg.setdefault('provider', {})
    if not isinstance(provider, dict):
        sys.exit(f'{path}: provider 段不是对象')
    cfg['$schema'] = KILO_SCHEMA
    stripped = strip_context_only_limits(provider)
    if stripped:
        out_note = f'省略 {stripped} 个仅含 context 的 limit（kilo V1 要求 limit 含 context+output）'
        mig_notes.append(out_note)

    pi = pi_cache.load()
    baseline = copy.deepcopy(cfg)  # 迁移后、同步前的快照（断言依据）
    out = list(mig_notes)
    srclim_by_key = {}

    if args.replace:
        pi_keys = {norm(k) for k in pi['providers']} | pi_cache.unavailable_keys(pi)
        removed_ch = []
        for k in list(provider):
            if norm(k) not in pi_keys and k not in KEEP_CHANNELS:
                removed_ch.append(k)
                del provider[k]
        if removed_ch:
            out.append('删除渠道（pi 基准无此渠道）: ' + '、'.join(removed_ch))
        removed_m = {}
        for pname, pdata in pi['providers'].items():
            key = pname if pname in provider else {norm(k): k for k in provider}.get(norm(pname))
            if key is None:
                continue
            pi_mids = {m['id'] for m in pdata.get('models', []) if isinstance(m, dict)}
            models = provider[key].get('models', {})
            gone = [mid for mid in models if mid not in pi_mids]
            provider[key]['models'] = {mid: mv for mid, mv in models.items() if mid in pi_mids}
            if gone:
                removed_m[key] = gone
        for k, gone in removed_m.items():
            out.append(f'{k}: 删除模型 {len(gone)} 个 {gone}')

    for pname, pdata in pi['providers'].items():
        if pname in provider:
            key = pname
        elif ALIAS.get(pname) in provider:
            key = ALIAS[pname]
        else:
            key = {norm(k): k for k in provider}.get(norm(pname))
        if key is None:
            # pi 存在但 kilo 无对应渠道 → 自动创建 provider（守卫 opencode/openrouter）
            if pi_cache.no_auto_add(pname):
                out.append(f'跳过 {pname}: 禁止自动新建渠道（opencode/openrouter 需显式声明）')
                continue
            prov = {
                'name': pname + ' Custom',
                'npm': NPM_DEFAULT,
                'options': {
                    'apiKey': pi_key_to_env(pdata.get('apiKey', '')),
                    'baseURL': pdata.get('baseUrl', ''),
                },
                'models': {},
            }
            provider[pname] = prov
            key = pname
            out.append(f'{pname}: 新建 provider（{NPM_DEFAULT}）')
        prov = provider[key]
        if ensure_npm(prov):
            out.append(f'{pname}: npm 空值补充（{NPM_DEFAULT}）')
        opts = prov.setdefault('options', {})
        if not opts.get('baseURL'):  # 不更新已有值，仅空值补充（占位符风格）
            m = re.match(r'\{env:([A-Z0-9_]+)\}', opts.get('apiKey', ''))
            env_base = (m.group(1)[:-8] + '_BASE_URL') if m and m.group(1).endswith('_API_KEY') else 'BASE_URL'
            opts['baseURL'] = '{env:' + env_base + '}'
            out.append(f'{pname}: baseURL 空值补充（{opts["baseURL"]}）')
        models = prov.setdefault('models', {})
        existing = set(models)
        added = []
        limupd = []
        srclim = {}
        # 模型失效过滤：/models 可读渠道剔除实时列表中已不存在的模型（no_models_api 渠道以 pi 列表为准）
        items, dropped = pi_cache.filter_models(pi, pname, pdata.get('models', []))
        note = pi_cache.dropped_note(pname, dropped)
        if note:
            out.append(note)
        for item in items:
            mid = item['id']
            lim = {}
            if item.get('contextWindow'):
                lim['context'] = item['contextWindow']
            if item.get('maxTokens'):
                lim['output'] = item['maxTokens']
            # kilo V1 要求 limit 同时含 context+output；context-only 不写入
            if len(lim) < 2:
                lim = {}
            if lim:
                srclim[mid] = lim
            if mid not in existing:
                family = mid.split('/')[0] if '/' in mid else key
                entry = {'id': mid, 'name': item.get('name', mid), 'family': family}
                if lim:
                    entry['limit'] = lim
                models[mid] = entry
                added.append(mid)
            elif lim:
                tl = models[mid].setdefault('limit', {})
                for lk, lv in lim.items():
                    if tl.get(lk) != lv:
                        limupd.append(f'{mid}.limit.{lk} {tl.get(lk)}→{lv}')
                        tl[lk] = lv
        srclim_by_key[key] = srclim
        if limupd:
            out.append(f'{pname}: 限制同步 {len(limupd)} 项 {limupd}')
        out.append(f'{pname}: 新增模型 {len(added)} 个 {added if added else ""}')

    verify(baseline, cfg, srclim_by_key, args.replace)  # 内存级断言，dry-run 也跑
    print(f'目标: {path}')
    print(f'策略: {"完全替换" if args.replace else "合并式（只增不删）"}；V1 结构；密钥保留 {{env:VAR}}')
    print('\n'.join(out) if out else '无变更（幂等）')

    if args.dry_run:
        print('[dry-run] 未写入')
        return
    if cfg == baseline:
        print('[幂等] 无变更，未写入')
        return

    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    if os.path.isfile(path):
        bak = f'{path}.bak-{stamp}'
        shutil.copy2(path, bak)
        print(f'备份: {bak}')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write('\n')
    verify(baseline, load_json(path), srclim_by_key, args.replace)  # 写后断言
    print('校验通过：V1 结构合法 / 仅 models 新增 / 限制同步 / npm 空值补充 / 占位符保留')
    print(f'完成: {len(provider)} 个渠道')


if __name__ == '__main__':
    main()
