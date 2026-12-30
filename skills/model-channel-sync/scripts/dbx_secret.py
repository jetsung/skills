#!/usr/bin/env python3
"""DBX secret-store 共享模块：keyring 密钥读取、AES-256-GCM 加解密、迁移状态检测、启动门禁预检。

背景（2026-12-31 实测确认）：
- DBX v0.6.50+ 的 secret-store-v1 迁移把 apiKey 从 `ai_configs.config_json.apiKey`（明文死字段）
  迁到 `connection_secrets.secret_enc`（AES-256-GCM 加密信封）。迁移后 `config_json.apiKey` 恒空，
  DBX 只从 connection_secrets 读密钥。
- 加密信封格式：`dbxenc1.{base64url_nonce}.{base64url_ciphertext}`，nonce 12 字节，
  AAD = `dbx-secret-v1\0{namespace}\0{key}`（namespace=connection_id，key 如 `config`）。
- 密钥来源（按优先级）：`DBX_SECRET_KEY` / `DBX_SECRET_KEY_FILE` 环境变量 →
  Secret Service（keyring，service=`com.dbx.app.secret-store.v1`，username=`local-data-encryption-key`）
  → `~/.config/dbx/secret.key` 兼容文件。密钥值支持 base64url(32B) 或 64 位 hex。
- 启动门禁：`ai_configs.models` 列与 `config_json.models` 若为**字符串数组**，DBX v0.6.86 的
  `AiModelListItem` 反序列化失败 → `inspect_data_migration` 抛异常 → 前端 `statusFailed` →
  启动卡死（worker.log 每 2 秒告警 `expected struct AiModelListItem`）。`[]` 与对象数组安全。

依赖（必须，用 uv 加载）：
    uv run --with secretstorage --with cryptography python3 scripts/sync-pi-to-dbx.py
- secretstorage：Secret Service D-Bus 绑定（读 keyring 密钥）
- cryptography：AESGCM（加解密）

用法（被 sync-pi-to-dbx.py / update-channel-key.py import）：
    import dbx_secret
    key = dbx_secret.read_key()                 # bytes | None（32 字节）
    env = dbx_secret.encrypt(key, "ai_config.{id}", "config", '{"apiKey":"sk-..."}')
    migrated = dbx_secret.secret_migrated(conn) # bool
    dbx_secret.preflight_models(conn)           # 发现字符串数组 models 抛 RuntimeError
    dbx_secret.upsert_ai_secret(conn, key, ai_id, api_key)  # 写 connection_secrets（加密）
"""
import base64
import json
import os
import sqlite3

PREFIX = "dbxenc1"
KEYRING_SERVICE = "com.dbx.app.secret-store.v1"
KEYRING_USER = "local-data-encryption-key"
AAD_PREFIX = "dbx-secret-v1"
MIGRATION_ID = "secret-store-v1"


def _require_deps():
    """确保 secretstorage + cryptography 已加载（uv --with 注入）。"""
    try:
        import secretstorage  # noqa: F401
        import cryptography.hazmat.primitives.ciphers.aead  # noqa: F401
    except ImportError as e:
        raise RuntimeError(
            f"缺少依赖：{e}。请用 uv 运行：\n"
            f"  uv run --with secretstorage --with cryptography python3 <script>"
        ) from e


# ---------- base64url（无填充） ----------

def _b64url_encode(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64url_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ---------- 密钥来源 ----------

def _key_from_material(value: str):
    """复刻 DBX SecretCodec::from_key_material：base64url(32B) 或 64 位 hex → 32 字节。"""
    if not value:
        return None
    v = value.strip()
    try:
        raw = _b64url_decode(v)
        if len(raw) == 32:
            return raw
    except Exception:
        pass
    if v.isascii() and len(v) == 64:
        try:
            return bytes(int(v[i * 2: i * 2 + 2], 16) for i in range(32))
        except ValueError:
            return None
    return None


def _key_from_env():
    """DBX_SECRET_KEY / DBX_SECRET_KEY_FILE 环境变量（与 DBX 一致，最高优先级）。"""
    v = os.environ.get("DBX_SECRET_KEY")
    if v:
        k = _key_from_material(v)
        if k:
            return k
    f = os.environ.get("DBX_SECRET_KEY_FILE")
    if f and os.path.isfile(f):
        try:
            with open(f) as fh:
                k = _key_from_material(fh.read())
            if k:
                return k
        except OSError:
            pass
    return None


def _key_from_keyfile():
    """~/.config/dbx/secret.key 兼容文件（DBX 的 default_key_path，Linux）。"""
    p = os.path.expanduser("~/.config/dbx/secret.key")
    if os.path.isfile(p):
        try:
            with open(p) as fh:
                k = _key_from_material(fh.read())
            if k:
                return k
        except OSError:
            pass
    return None


def _key_from_secretstorage():
    """secretstorage 库读 Secret Service（主路径）。"""
    import secretstorage
    conn = secretstorage.dbus_init()
    collections = [secretstorage.get_default_collection(conn)]
    collections += list(secretstorage.get_all_collections(conn))
    for coll in collections:
        try:
            items = coll.search_items({"service": KEYRING_SERVICE, "username": KEYRING_USER})
        except Exception:
            continue
        for item in items:
            try:
                secret = item.get_secret()
            except Exception:
                continue
            if isinstance(secret, bytes):
                secret = secret.decode("utf-8", "replace")
            k = _key_from_material(secret)
            if k:
                return k
    return None


def read_key():
    """按优先级读取 DBX secret-store 密钥：env → Secret Service → keyfile。返回 32 字节或 None。"""
    _require_deps()
    return _key_from_env() or _key_from_secretstorage() or _key_from_keyfile()


def require_key():
    """读取密钥，失败抛 RuntimeError（供写入路径调用）。"""
    k = read_key()
    if not k:
        raise RuntimeError(
            "无法读取 DBX secret-store 密钥：未找到 DBX_SECRET_KEY/DBX_SECRET_KEY_FILE，"
            "Secret Service 中无 com.dbx.app.secret-store.v1 条目，且无 ~/.config/dbx/secret.key。"
            "请先启动 DBX 完成密钥初始化，或用 DBX_SECRET_KEY_FILE 指定密钥文件。"
        )
    return k


# ---------- AES-256-GCM 加解密 ----------

def _aad(namespace: str, key: str) -> bytes:
    return f"{AAD_PREFIX}\0{namespace}\0{key}".encode()


def encrypt(key: bytes, namespace: str, key_name: str, plaintext: str) -> str:
    """加密明文为 dbxenc1 信封（AAD 绑定 namespace+key_name）。"""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode(), _aad(namespace, key_name))
    return f"{PREFIX}.{_b64url_encode(nonce)}.{_b64url_encode(ct)}"


def decrypt(key: bytes, namespace: str, key_name: str, envelope: str) -> str:
    """解密 dbxenc1 信封；格式错误/密钥不匹配抛 ValueError。"""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    parts = envelope.split(".")
    if len(parts) != 3 or parts[0] != PREFIX:
        raise ValueError("invalid secret envelope")
    nonce = _b64url_decode(parts[1])
    ct = _b64url_decode(parts[2])
    if len(nonce) != 12 or len(ct) < 16:
        raise ValueError("invalid secret envelope lengths")
    pt = AESGCM(key).decrypt(nonce, ct, _aad(namespace, key_name))
    return pt.decode("utf-8")


# ---------- 迁移状态 / 门禁预检 ----------

def secret_migrated(conn) -> bool:
    """检测 secret-store-v1 迁移是否完成。

    判定（任一满足即视为已迁移）：
    1. data_migrations.secret-store-v1 = succeeded（DBX 正常迁移后的权威标记）
    2. connection_secrets 存在 secret_enc 非空的 ai_config.* 记录（DBX 已把密钥迁入加密表，
       即使 data_migrations 表为空——如清库重建后 DBX 尚未重写迁移标记的场景）
    表不存在时回退到 connection_secrets 探测。
    """
    # 1. data_migrations 权威标记
    try:
        row = conn.execute(
            "SELECT state FROM data_migrations WHERE migration_id=?", (MIGRATION_ID,)
        ).fetchone()
        if row and row[0] == "succeeded":
            return True
    except sqlite3.OperationalError:
        pass  # 表不存在，继续探测 connection_secrets
    # 2. connection_secrets 加密记录探测（ai_config.* 且 secret_enc 非空）
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM connection_secrets "
            "WHERE connection_id LIKE 'ai_config.%' AND secret_enc IS NOT NULL AND secret_enc <> ''"
        ).fetchone()
        return bool(row and row[0] > 0)
    except sqlite3.OperationalError:
        return False


def preflight_models(conn):
    """启动门禁预检：扫描 ai_configs.models 与 config_json.models，发现字符串数组抛 RuntimeError。

    DBX v0.6.86 的 AiModelListItem 只接受对象数组（{name,...}）或 []；字符串数组会让
    inspect_data_migration 反序列化失败 → 启动卡死。写入前必须确认无此问题。
    """
    bad = []
    try:
        rows = conn.execute("SELECT id, name, models, config_json FROM ai_configs").fetchall()
    except sqlite3.OperationalError:
        return  # 表不存在（空库），无需预检
    for rid, name, models_col, cfg_json in rows:
        try:
            m = json.loads(models_col) if models_col else []
        except (json.JSONDecodeError, TypeError):
            m = None
        if isinstance(m, list) and m and isinstance(m[0], str):
            bad.append((name, "顶层 models 列"))
        try:
            cfg = json.loads(cfg_json) if cfg_json else {}
            cm = cfg.get("models")
            if isinstance(cm, list) and cm and isinstance(cm[0], str):
                bad.append((name, "config_json.models"))
        except (json.JSONDecodeError, TypeError, AttributeError):
            pass
    if bad:
        detail = "; ".join(f"{n}({src})" for n, src in bad)
        raise RuntimeError(
            f"启动门禁预检失败：{detail} 的 models 为字符串数组。"
            f"DBX v0.6.86 的 AiModelListItem 只接受对象数组 {{\"name\":...}} 或 []，"
            f"字符串数组会导致启动卡死（worker.log: expected struct AiModelListItem）。"
            f"请先修复：把字符串数组转为 [] 或对象数组后再同步。"
        )


def to_object_models(models_json: str) -> str:
    """把 models JSON 字符串数组安全转换为对象数组 [{"name":...}]；已是对象数组或 [] 原样返回。"""
    try:
        arr = json.loads(models_json) if models_json else []
    except (json.JSONDecodeError, TypeError):
        return models_json
    if not isinstance(arr, list) or not arr:
        return models_json
    if isinstance(arr[0], dict):
        return models_json  # 已是对象数组
    out = [{"name": m} if isinstance(m, str) else m for m in arr]
    return json.dumps(out, ensure_ascii=False)


# ---------- connection_secrets 写入辅助 ----------

def upsert_ai_secret(conn, key: bytes, ai_config_id: str, api_key: str):
    """写 connection_secrets（ai_config.{id} / config）：secret_enc 加密信封，secret 置空。

    迁移后 DBX 只读 connection_secrets；config_json.apiKey 保持 ''。
    """
    namespace = f"ai_config.{ai_config_id}"
    envelope = encrypt(key, namespace, "config", json.dumps({"apiKey": api_key}, ensure_ascii=False))
    conn.execute(
        "INSERT OR REPLACE INTO connection_secrets (connection_id, key, secret, secret_enc) "
        "VALUES (?, 'config', '', ?)",
        (namespace, envelope),
    )


def read_ai_secret(conn, key: bytes, ai_config_id: str):
    """读 connection_secrets 的 apiKey（迁移后路径）。无记录或解密失败返回 None。"""
    namespace = f"ai_config.{ai_config_id}"
    try:
        row = conn.execute(
            "SELECT secret_enc FROM connection_secrets WHERE connection_id=? AND key='config'",
            (namespace,),
        ).fetchone()
    except sqlite3.OperationalError:
        return None
    if not row or not row[0]:
        return None
    try:
        d = json.loads(decrypt(key, namespace, "config", row[0]))
        return d.get("apiKey")
    except Exception:
        return None