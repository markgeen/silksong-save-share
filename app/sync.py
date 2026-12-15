#!/usr/bin/env python3
"""Three-endpoint Silksong save sync engine.

Canonical flow:

  endpoint bytes -> codec.decode_save -> canonical dict -> adapt ->
  codec.encode_save(target format) -> endpoint bytes

Slot files are compared by playerData.playTime; shared.dat by mtime + hash.
Writes are skipped while that endpoint's game is running. Every write is
snapshotted into /data/backups first.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import re
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from . import codec, config as cfg
from .endpoints import Endpoint, build_endpoints


# ---------------- persistence / logging ----------------
def log(message: str) -> None:
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}"
    print(line, flush=True)
    with cfg.LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    try:
        if cfg.LOG_FILE.stat().st_size > 1_000_000:
            text = cfg.LOG_FILE.read_text(encoding="utf-8", errors="replace")
            cfg.LOG_FILE.write_text(text[-500_000:], encoding="utf-8")
    except OSError:
        pass


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_state() -> dict:
    try:
        return json.loads(cfg.STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    state["last_cycle"] = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    tmp = cfg.STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(cfg.STATE_FILE)


def load_config() -> dict:
    try:
        value = json.loads(cfg.CONFIG_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        value = {}
    priority = value.get("priority", cfg.PRIORITY)
    if priority not in ("latest", "pc-first", "phone-first", "switch-first"):
        priority = "latest"
    value["priority"] = priority
    return value


def save_config(value: dict) -> None:
    tmp = cfg.CONFIG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(cfg.CONFIG_FILE)


def is_paused() -> bool:
    """Auto-sync paused flag, persisted in config.json so the panel and the
    sync loop agree. Manual "sync now" / force always bypass this flag."""
    return bool(load_config().get("paused", False))


def set_paused(value: bool) -> None:
    conf = load_config()
    conf["paused"] = bool(value)
    save_config(conf)
    log(f"[panel] auto-sync {'PAUSED' if value else 'RESUMED'}")


def backup_before_write(ep: Endpoint, filename: str) -> None:
    try:
        if not ep.exists(filename):
            return
        data = ep.read(filename)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = cfg.BACKUP_DIR / f"{ep.name}.{filename}.{stamp}.dat"
        target.write_bytes(data)
        log(f"[backup] {ep.name}/{filename} -> {target.name} ({len(data)} bytes)")
        old = sorted(
            cfg.BACKUP_DIR.glob(f"{ep.name}.{filename}.*.dat"),
            key=lambda p: p.stat().st_mtime,
        )
        for item in old[:-cfg.KEEP_BACKUPS]:
            item.unlink(missing_ok=True)
    except Exception as exc:
        log(f"[backup] FAILED {ep.name}/{filename}: {type(exc).__name__}: {exc}")


# ---------------- sync core ----------------
class Candidate:
    def __init__(self, ep: Endpoint, raw: bytes, obj: dict, fmt: str, mtime: int,
                 filename: str):
        self.ep = ep
        self.raw = raw
        self.obj = obj
        self.fmt = fmt
        self.mtime = mtime
        self.filename = filename

    def score(self, priority: str) -> float:
        forced = {
            "pc-first": "pc",
            "phone-first": "phone",
            "switch-first": "switch",
        }.get(priority)
        if forced and self.ep.name == forced:
            return float("inf")
        if self.filename == cfg.SLOT_FILE:
            return codec.play_time(self.obj)
        return float(self.mtime)


def target_version(ep: Endpoint) -> Optional[str]:
    if ep.name == "switch":
        return cfg.SWITCH_SLOT_VERSION or None
    if cfg.SLOT_VERSION == "auto":
        return None
    return cfg.SLOT_VERSION or None


def prepare_payload(source: Candidate, dest: Endpoint, filename: str) -> bytes:
    obj = source.obj
    if filename == cfg.SLOT_FILE:
        version = target_version(dest) or codec.slot_version(source.obj)
        obj = codec.adapt(obj, slot=cfg.SLOT_NUMBER, version=version)
    else:
        obj = codec.set_language(obj)
    return codec.encode_save(obj, dest.fmt(filename))


def sync_file(filename: str, endpoints: List[Endpoint], priority: str,
              state: dict) -> None:
    rec = state.setdefault(filename, {})
    candidates: List[Candidate] = []
    current: Dict[str, bytes] = {}

    for ep in endpoints:
        if not ep.exists(filename):
            continue
        try:
            raw = ep.read(filename)
            current[ep.name] = raw
            obj = codec.decode_save(raw)
            candidate = Candidate(ep, raw, obj, ep.fmt(filename), ep.mtime(filename), filename)
            candidates.append(candidate)
            if filename == cfg.SLOT_FILE:
                rec[f"{ep.name}_playtime"] = codec.play_time(obj)
            rec[f"{ep.name}_hash"] = sha(raw)
        except Exception as exc:
            log(f"[{filename}] {ep.name} decode FAILED: {type(exc).__name__}: {exc}")

    if not candidates:
        log(f"[{filename}] missing on all endpoints - skip")
        return

    winner = max(candidates, key=lambda c: c.score(priority))
    log(f"[{filename}] winner={winner.ep.name} score={winner.score(priority):.1f}")

    for ep in endpoints:
        if ep.name == winner.ep.name:
            continue
        if ep.game_running():
            log(f"[{filename}] {ep.name}: game running - defer write")
            continue
        try:
            payload = prepare_payload(winner, ep, filename)
            if ep.name in current and sha(current[ep.name]) == sha(payload):
                log(f"[{filename}] {ep.name}: already in sync - no-op")
                continue
            backup_before_write(ep, filename)
            ep.write(filename, payload)
            log(f"[{filename}] {winner.ep.name} -> {ep.name} "
                f"(priority={priority})")
            rec[f"{ep.name}_hash"] = sha(payload)
        except Exception as exc:
            log(f"[{filename}] {ep.name} write FAILED: {type(exc).__name__}: {exc}")


def cycle() -> None:
    endpoints = build_endpoints()
    if not endpoints:
        log("no endpoints enabled - nothing to do")
        return
    log("--- cycle start ---")
    state = load_state()
    priority = load_config()["priority"]

    for ep in endpoints:
        try:
            ok = ep.check()
            state[f"reachable_{ep.name}"] = ok
            log(f"[link] {ep.name} {'OK' if ok else 'UNREACHABLE'} -> {ep.label()}")
        except Exception as exc:
            state[f"reachable_{ep.name}"] = False
            log(f"[link] {ep.name} check error: {type(exc).__name__}: {exc}")
        try:
            state[f"running_{ep.name}"] = ep.game_running()
        except Exception:
            state[f"running_{ep.name}"] = True

    online = [ep for ep in endpoints if state.get(f"reachable_{ep.name}")]
    if not online:
        log("no endpoint reachable - skip this cycle")
    else:
        for filename in (cfg.SLOT_FILE, cfg.SHARED_FILE):
            try:
                sync_file(filename, online, priority, state)
            except Exception as exc:
                log(f"[{filename}] ERROR {type(exc).__name__}: {exc}")

    save_state(state)
    log("--- cycle end ---")


def run_cycle(manual: bool = False) -> None:
    """Run one sync cycle.

    Automatic calls (from the loop) are skipped while paused so no adb/ssh
    probe runs at all. Explicit panel actions pass manual=True and always run.
    """
    if not manual and is_paused():
        return
    with cfg.LOCK_FILE.open("a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            cycle()
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def force_sync(source_name: str, dest_name: str) -> None:
    """One-shot overwrite; still respects the destination game lock."""
    if source_name == dest_name:
        raise ValueError("source and destination must differ")
    with cfg.LOCK_FILE.open("a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            endpoints = {ep.name: ep for ep in build_endpoints()}
            src = endpoints.get(source_name)
            dst = endpoints.get(dest_name)
            if src is None or dst is None:
                raise ValueError(f"unknown endpoint: {source_name}/{dest_name}")
            if not src.check():
                raise RuntimeError(f"{source_name} unreachable")
            if not dst.check():
                raise RuntimeError(f"{dest_name} unreachable")
            if dst.game_running():
                raise RuntimeError(f"{dst.name} game running - refusing force write")
            for filename in (cfg.SLOT_FILE, cfg.SHARED_FILE):
                if not src.exists(filename):
                    continue
                raw = src.read(filename)
                obj = codec.decode_save(raw)
                candidate = Candidate(src, raw, obj, src.fmt(filename),
                                      src.mtime(filename), filename)
                payload = prepare_payload(candidate, dst, filename)
                backup_before_write(dst, filename)
                dst.write(filename, payload)
                log(f"[force] {source_name} -> {dest_name} {filename}")
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def restore_backup(filename: str, target_name: str) -> None:
    pattern = r"(pc|phone|switch)\.(user\d+\.dat|shared\.dat)\.\d{8}-\d{6}\.dat"
    if not re.fullmatch(pattern, filename):
        raise ValueError("invalid backup filename")
    endpoints = {ep.name: ep for ep in build_endpoints()}
    ep = endpoints.get(target_name)
    if ep is None:
        raise ValueError("unknown target")
    if ep.game_running():
        raise RuntimeError(f"{target_name} game running - refusing restore")
    data = (cfg.BACKUP_DIR / filename).read_bytes()
    match = re.match(r"(?:pc|phone|switch)\.((?:user\d+|shared)\.dat)\.", filename)
    save_name = match.group(1)
    with cfg.LOCK_FILE.open("a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            backup_before_write(ep, save_name)
            ep.write(save_name, data)
            log(f"[restore] {filename} -> {target_name}/{save_name}")
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def endpoints_status() -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for ep in build_endpoints():
        info: Dict[str, Any] = {"label": ep.label(), "files": {}}
        try:
            info["reachable"] = ep.check()
        except Exception:
            info["reachable"] = False
        try:
            info["running"] = ep.game_running()
        except Exception:
            info["running"] = True
        for filename in (cfg.SLOT_FILE, cfg.SHARED_FILE):
            if not ep.exists(filename):
                info["files"][filename] = None
                continue
            try:
                obj = codec.decode_save(ep.read(filename))
                if filename == cfg.SLOT_FILE:
                    info["files"][filename] = {
                        "playTime": codec.play_time(obj),
                        "version": codec.slot_version(obj),
                        "slot": codec.slot_id(obj),
                        "fmt": ep.fmt(filename),
                    }
                else:
                    info["files"][filename] = {
                        "pairs": len(codec.pair_map(obj)),
                        "lang": codec.read_language(obj),
                        "fmt": ep.fmt(filename),
                    }
            except Exception as exc:
                info["files"][filename] = {"error": str(exc)[:120]}
        out[ep.name] = info
    return out


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "once":
        run_cycle()
        return
    log(f"silksong-save-share started interval={cfg.INTERVAL}s "
        f"pc={cfg.ENABLE_PC} phone={cfg.ENABLE_PHONE} switch={cfg.ENABLE_SWITCH}")
    while True:
        try:
            run_cycle()
        except Exception as exc:
            log(f"CYCLE ERROR {type(exc).__name__}: {exc}")
        time.sleep(cfg.INTERVAL)


if __name__ == "__main__":
    main()
