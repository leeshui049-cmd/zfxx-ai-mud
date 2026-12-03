"""BYO-key 密钥存储：按账号保存玩家自己的厂商 API key。

落盘位置
--------
默认 ``%LOCALAPPDATA%/zfxx_ai/keys.json``（Windows）或
``~/.local/share/zfxx_ai/keys.json``；环境变量 ``ZFXX_AI_KEYS_FILE`` 可覆盖。
文件永远在仓库外。

加密
----
Windows 用 DPAPI（``crypt32.CryptProtectData`` / ``CryptUnprotectData``，
``ctypes`` 零依赖）加密，密文绑当前 Windows 用户。拿不到 DPAPI（非 Windows、
调用失败）时**拒绝明文落盘**：key 只留在进程内存，重启后需要玩家重新输入，
并发一条 ``RuntimeWarning`` + 日志提示。

泄漏防线
--------
日志、异常消息、``repr`` 只出现 :func:`mask_key` 的掩码（前 4 后 4）；明文只经
:func:`get_key` 返回给调用方立刻使用，绝不写盘。
"""

from __future__ import annotations

import base64
import json
import logging
import os
import sys
import tempfile
import threading
import warnings
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger("zfxx_ai.keys")

MODES = ("auto", "text", "tools")
ENV_KEYS_FILE = "ZFXX_AI_KEYS_FILE"

# ponytail: 进程内锁；多进程同时写时靠 os.replace 的原子性，后写覆盖先写。
# 出现「同一账号多开」的需求再加文件锁（msvcrt.locking / fcntl.flock）。
_LOCK = threading.RLock()
_MEMORY_PLAINTEXT: dict[str, str] = {}
_WARNED_MEMORY_ONLY = False
_IS_WIN = sys.platform == "win32"


class KeysError(RuntimeError):
    """密钥库读写失败；消息只含路径，不含任何密钥内容。"""


def mask_key(key: Optional[str]) -> str:
    """只保留前 4 后 4；短 key 全掩码。用于所有日志与 ``repr``。"""
    if not key:
        return "****"
    text = str(key)
    if len(text) <= 8:
        return "****"
    return f"{text[:4]}****{text[-4:]}"


# ---------------------------------------------------------------------- DPAPI


if _IS_WIN:
    import ctypes
    from ctypes import wintypes

    class _DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_char)),
        ]

    _crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB),
        wintypes.LPCWSTR,
        ctypes.POINTER(_DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB),
    ]
    _crypt32.CryptProtectData.restype = wintypes.BOOL
    _crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB),
    ]
    _crypt32.CryptUnprotectData.restype = wintypes.BOOL
    _kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    _kernel32.LocalFree.restype = ctypes.c_void_p

    def _blob_in(data: bytes) -> tuple[_DATA_BLOB, object]:
        # ``keep`` 持有底层缓冲区，函数返回前不会被回收。
        buf = ctypes.create_string_buffer(data, len(data) or 1)
        return (
            _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))),
            buf,
        )

    def _take_blob(blob: _DATA_BLOB) -> bytes:
        try:
            if not blob.pbData:
                return b""
            return ctypes.string_at(blob.pbData, blob.cbData)
        finally:
            _kernel32.LocalFree(ctypes.cast(blob.pbData, ctypes.c_void_p))

    def _dpapi_encrypt(plaintext: str) -> str:
        data = plaintext.encode("utf-8")
        blob_in, keep = _blob_in(data)  # noqa: F841 - 保持缓冲区存活
        blob_out = _DATA_BLOB()
        ok = _crypt32.CryptProtectData(
            ctypes.byref(blob_in),
            "zfxx_ai",
            None,
            None,
            None,
            0,
            ctypes.byref(blob_out),
        )
        if not ok:
            raise OSError(ctypes.get_last_error(), "DPAPI CryptProtectData 失败")
        return base64.b64encode(_take_blob(blob_out)).decode("ascii")

    def _dpapi_decrypt(ciphertext: str) -> Optional[str]:
        try:
            raw = base64.b64decode(ciphertext.encode("ascii"), validate=True)
        except (ValueError, UnicodeEncodeError):
            return None
        blob_in, keep = _blob_in(raw)  # noqa: F841 - 保持缓冲区存活
        blob_out = _DATA_BLOB()
        ok = _crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
        )
        if not ok:
            return None
        try:
            return _take_blob(blob_out).decode("utf-8")
        except UnicodeDecodeError:
            return None

else:  # pragma: no cover - 非 Windows 一律内存模式

    def _dpapi_encrypt(plaintext: str) -> str:
        raise OSError("DPAPI 不可用")

    def _dpapi_decrypt(ciphertext: str) -> Optional[str]:
        return None


def dpapi_available() -> bool:
    """当前进程能否使用 DPAPI。"""
    return _IS_WIN


def storage_backend() -> str:
    """``dpapi``（密文落盘）或 ``memory-only``（重启需重新输入）。"""
    return "dpapi" if dpapi_available() else "memory-only"


# ---------------------------------------------------------------------- 记录


@dataclass
class KeyRecord:
    """一条账号记录；明文 key 不在此对象里。"""

    account: str
    base_url: str
    model: str
    secret_ciphertext: Optional[str] = None
    mode: str = "auto"
    created_at: str = ""
    last_used_at: Optional[str] = None

    @property
    def has_secret(self) -> bool:
        return bool(self.secret_ciphertext)

    def __repr__(self) -> str:
        secret = "ciphertext" if self.secret_ciphertext else "none"
        return (
            f"KeyRecord(account={self.account!r}, base_url={self.base_url!r}, "
            f"model={self.model!r}, mode={self.mode!r}, secret={secret})"
        )

    def to_dict(self) -> dict:
        return {
            "account": self.account,
            "base_url": self.base_url,
            "model": self.model,
            "secret_ciphertext": self.secret_ciphertext,
            "mode": self.mode,
            "created_at": self.created_at,
            "last_used_at": self.last_used_at,
        }


def keys_path() -> Path:
    """密钥库路径；每次调用重新解析，便于测试用环境变量覆盖。"""
    override = (os.environ.get(ENV_KEYS_FILE) or "").strip()
    if override:
        return Path(override).expanduser()
    if _IS_WIN:
        base = (os.environ.get("LOCALAPPDATA") or "").strip()
        root = Path(base) if base else Path.home() / "AppData" / "Local"
        return root / "zfxx_ai" / "keys.json"
    base = (os.environ.get("XDG_DATA_HOME") or "").strip()
    root = Path(base) if base else Path.home() / ".local" / "share"
    return root / "zfxx_ai" / "keys.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _warn_memory_only() -> None:
    global _WARNED_MEMORY_ONLY
    if _WARNED_MEMORY_ONLY:
        return
    _WARNED_MEMORY_ONLY = True
    message = "没有可用的 DPAPI：API key 只在内存中保存，进程重启后需要玩家重新输入。"
    warnings.warn(message, RuntimeWarning, stacklevel=3)
    logger.warning(message)


# ---------------------------------------------------------------------- 读写


def _load_locked() -> dict[str, KeyRecord]:
    path = keys_path()
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise KeysError(f"密钥库不可读：{path}（{type(exc).__name__}）") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise KeysError(f"密钥库不是合法 JSON：{path}") from exc
    accounts = data.get("accounts") if isinstance(data, dict) else None
    if not isinstance(accounts, dict):
        raise KeysError(f"密钥库结构错误：{path}")
    records: dict[str, KeyRecord] = {}
    for account, raw in accounts.items():
        if not isinstance(raw, dict):
            continue
        records[str(account)] = KeyRecord(
            account=str(raw.get("account") or account),
            base_url=str(raw.get("base_url") or ""),
            model=str(raw.get("model") or ""),
            secret_ciphertext=raw.get("secret_ciphertext") or None,
            mode=str(raw.get("mode") or "auto"),
            created_at=str(raw.get("created_at") or ""),
            last_used_at=raw.get("last_used_at") or None,
        )
    return records


def _save_locked(records: dict[str, KeyRecord]) -> None:
    path = keys_path()
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)
    if not _IS_WIN:
        try:
            os.chmod(parent, 0o700)
        except OSError:
            pass
    payload = {
        "version": 1,
        "accounts": {name: record.to_dict() for name, record in records.items()},
    }
    fd, tmp_name = tempfile.mkstemp(prefix=".keys-", suffix=".tmp", dir=str(parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        if not _IS_WIN:
            try:
                os.chmod(tmp_name, 0o600)
            except OSError:
                pass
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------- 对外接口


def set_key(
    account: str,
    key: str,
    base_url: str,
    model: str,
    mode: str = "auto",
) -> KeyRecord:
    """保存/更新账号记录。Windows 上 key 加密后落盘；否则仅内存。"""
    name = (account or "").strip()
    secret = (key or "").strip()
    url = (base_url or "").strip()
    model_name = (model or "").strip()
    if not name:
        raise ValueError("account 不能为空")
    if not secret:
        raise ValueError("key 不能为空")
    if not url:
        raise ValueError("base_url 不能为空")
    if not model_name:
        raise ValueError("model 不能为空")
    if mode not in MODES:
        raise ValueError(f"mode 必须是 {MODES} 之一：{mode!r}")

    ciphertext: Optional[str] = None
    if dpapi_available():
        try:
            ciphertext = _dpapi_encrypt(secret)
        except Exception as exc:  # noqa: BLE001 - 退化到内存，绝不写明文
            logger.warning("DPAPI 加密失败（%s），key 仅保存在内存", type(exc).__name__)
    if ciphertext is None:
        _MEMORY_PLAINTEXT[name] = secret
        _warn_memory_only()
    else:
        _MEMORY_PLAINTEXT.pop(name, None)

    with _LOCK:
        records = _load_locked()
        previous = records.get(name)
        record = KeyRecord(
            account=name,
            base_url=url,
            model=model_name,
            secret_ciphertext=ciphertext,
            mode=mode,
            created_at=(
                previous.created_at if previous and previous.created_at else _now()
            ),
            last_used_at=previous.last_used_at if previous else None,
        )
        records[name] = record
        _save_locked(records)
    logger.info("已保存账号 %s 的密钥（%s）", name, mask_key(secret))
    return record


def get_record(account: str) -> Optional[KeyRecord]:
    """只读元数据（base_url/model/mode 等），不触发解密、不写盘。"""
    name = (account or "").strip()
    if not name:
        return None
    with _LOCK:
        return _load_locked().get(name)


def get_key(account: str) -> Optional[str]:
    """返回解密后的明文供调用方立刻使用；同时刷新 ``last_used_at``。"""
    name = (account or "").strip()
    if not name:
        return None
    with _LOCK:
        records = _load_locked()
        record = records.get(name)
        if record is None:
            return None
        if record.secret_ciphertext:
            secret = _dpapi_decrypt(record.secret_ciphertext)
            if not secret:
                logger.warning(
                    "账号 %s 的密钥解密失败（DPAPI 绑定用户可能已变化），需要重新输入",
                    name,
                )
                return None
        else:
            secret = _MEMORY_PLAINTEXT.get(name)
        if not secret:
            return None
        record.last_used_at = _now()
        try:
            _save_locked(records)
        except OSError as exc:
            logger.warning("刷新 last_used_at 失败（%s）", type(exc).__name__)
        return secret


def delete_key(account: str) -> bool:
    """删除账号记录；返回之前是否存在。"""
    name = (account or "").strip()
    if not name:
        return False
    with _LOCK:
        records = _load_locked()
        existed = records.pop(name, None) is not None
        if existed:
            _save_locked(records)
    _MEMORY_PLAINTEXT.pop(name, None)
    return existed


def list_accounts() -> list[str]:
    """已保存 key 的账号名（排序）。"""
    with _LOCK:
        return sorted(_load_locked())
