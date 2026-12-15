#!/usr/bin/env python3
"""Silksong save codec.

Converts between the two on-disk representations used by the supported ports:

  * encrypted .dat  - PC (Wine/RUNE) and the nx2android phone port's shared.dat
  * plain JSON      - Switch (Atmosphere) slot files and nx2android userN.dat

Both representations decode to the same Python dict, so the sync engine can
work on one canonical object and re-encode per endpoint.
"""
from __future__ import annotations

import base64
import copy
import json
import os
from typing import Any, Dict, Optional, Tuple

from Crypto.Cipher import AES

DEFAULT_KEY = b"UKu52ePUBwetZ9wNX88o54dnfKRu0T1l"
SAVE_HEADER = bytes([
    0, 1, 0, 0, 0, 255, 255, 255, 255, 1, 0, 0, 0, 0, 0, 0, 0, 6, 1, 0, 0, 0,
])
TRAILER = b"\x0b"
PLAIN = "plain"
ENCRYPTED = "encrypted"


def save_key() -> bytes:
    """AES key. Override with SAVE_KEY env var for other games/ports."""
    raw = os.getenv("SAVE_KEY", "")
    return raw.encode("utf-8") if raw else DEFAULT_KEY


def is_encrypted(data: bytes) -> bool:
    return data.startswith(SAVE_HEADER)


def detect_format(data: bytes) -> str:
    if is_encrypted(data):
        return ENCRYPTED
    stripped = data.lstrip()[:1]
    if stripped == b"{" or stripped == b"[":
        return PLAIN
    raise ValueError("unknown save format (neither SAVE_HEADER nor JSON)")


def _length_prefix(n: int) -> bytes:
    out = bytearray()
    while n >= 0x80:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    out.append(n & 0x7F)
    return bytes(out)


def _read_length(data: bytes, pos: int) -> Tuple[int, int]:
    value = 0
    shift = 0
    while pos < len(data):
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, pos
        shift += 7
        if shift > 35:
            break
    raise ValueError("bad save length prefix")


def decrypt(data: bytes) -> bytes:
    if not is_encrypted(data):
        raise ValueError("not an encrypted save")
    n, pos = _read_length(data, len(SAVE_HEADER))
    b64 = data[pos:-1]
    if len(b64) != n:
        raise ValueError(f"save length mismatch: {len(b64)} != {n}")
    cipher = base64.b64decode(b64)
    raw = AES.new(save_key(), AES.MODE_ECB).decrypt(cipher)
    pad = raw[-1]
    if pad < 1 or pad > 16 or raw[-pad:] != bytes([pad]) * pad:
        raise ValueError("bad PKCS#7 padding")
    return raw[:-pad]


def encrypt(raw: bytes) -> bytes:
    pad = 16 - (len(raw) % 16)
    padded = raw + bytes([pad]) * pad
    cipher = AES.new(save_key(), AES.MODE_ECB).encrypt(padded)
    b64 = base64.b64encode(cipher)
    return SAVE_HEADER + _length_prefix(len(b64)) + b64 + TRAILER


def decode_save(data: bytes) -> Dict[str, Any]:
    """Decode either format into a canonical dict."""
    raw = decrypt(data) if is_encrypted(data) else data
    obj = json.loads(raw.decode("utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("save root is not a JSON object")
    return obj


def encode_save(obj: Dict[str, Any], fmt: str = ENCRYPTED) -> bytes:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if fmt == PLAIN:
        return raw
    if fmt == ENCRYPTED:
        return encrypt(raw)
    raise ValueError(f"unknown format: {fmt}")


def player(obj: Dict[str, Any]) -> Dict[str, Any]:
    p = obj.get("playerData")
    return p if isinstance(p, dict) else {}


def pair_map(obj: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    pairs = obj.get("pairs")
    if not isinstance(pairs, list):
        return {}
    return {p.get("Key"): p for p in pairs if isinstance(p, dict) and "Key" in p}


def slot_id(obj: Dict[str, Any]) -> Optional[str]:
    return player(obj).get("profileID")


def play_time(obj: Dict[str, Any]) -> float:
    try:
        return float(player(obj).get("playTime", 0))
    except (TypeError, ValueError):
        return 0.0


def slot_version(obj: Dict[str, Any]) -> Optional[str]:
    v = player(obj).get("version")
    return str(v) if v is not None else None


def adapt(obj: Dict[str, Any], *, slot: Optional[int] = None,
          version: Optional[str] = None) -> Dict[str, Any]:
    """Return a copy adjusted for the target endpoint."""
    out = copy.deepcopy(obj)
    p = player(out)
    if slot is not None and "profileID" in p:
        p["profileID"] = slot
    if version is not None and "version" in p:
        p["version"] = version
    return out


LANG_KEYS = ("GameLang", "M2H_lastLanguage", "GameLangSet", "Language")


def read_language(obj: Dict[str, Any]) -> Dict[str, str]:
    m = pair_map(obj)
    return {k: m[k].get("Value") for k in LANG_KEYS if k in m}


def set_language(obj: Dict[str, Any], *, game_lang: str = "199",
                 last_language: str = "ZH") -> Dict[str, Any]:
    """Force Simplified Chinese on a shared.dat object, preserving other pairs."""
    out = copy.deepcopy(obj)
    m = pair_map(out)
    if "GameLang" in m:
        m["GameLang"]["Value"] = game_lang
    if "M2H_lastLanguage" in m:
        m["M2H_lastLanguage"]["Value"] = last_language
    return out


def describe(obj: Dict[str, Any], fmt: str = "") -> str:
    p = player(obj)
    if p:
        return (f"fmt={fmt or '?'} playTime={play_time(obj):.1f} "
                f"version={slot_version(obj)} slot={slot_id(obj)}")
    m = pair_map(obj)
    lang = read_language(obj)
    return (f"fmt={fmt or '?'} pairs={len(m)} GameLang={lang.get('GameLang')} "
            f"M2H={lang.get('M2H_lastLanguage')}")
