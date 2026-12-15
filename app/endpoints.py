#!/usr/bin/env python3
"""Transport adapters for PC (SSH), nx2android phone (adb) and Switch (local dir).

Each adapter exposes the same small interface so the sync engine does not need
to know how the bytes are actually moved.
"""
from __future__ import annotations

import base64
import os
import shlex
import subprocess
from pathlib import Path
from typing import Optional

from . import config as cfg


def q(value: object) -> str:
    return shlex.quote(str(value))


def run(cmd: str, timeout: int = 45, stdin: Optional[bytes] = None):
    proc = subprocess.run(
        cmd, shell=True, capture_output=True, input=stdin, timeout=timeout
    )
    return proc.returncode, proc.stdout, proc.stderr


class Endpoint:
    name = "endpoint"
    running = False

    def __init__(self, formats: dict[str, str]):
        self.formats = formats

    def fmt(self, filename: str) -> str:
        return self.formats.get(filename, "plain")

    def exists(self, filename: str) -> bool:
        raise NotImplementedError

    def read(self, filename: str) -> bytes:
        raise NotImplementedError

    def write(self, filename: str, data: bytes) -> None:
        raise NotImplementedError

    def mtime(self, filename: str) -> int:
        raise NotImplementedError

    def check(self) -> bool:
        """Return True when the endpoint is reachable."""
        return True

    def game_running(self) -> bool:
        return False

    def label(self) -> str:
        return self.name


class PCEndpoint(Endpoint):
    name = "pc"

    def __init__(self):
        super().__init__({
            cfg.SLOT_FILE: cfg.PC_SLOT_FORMAT,
            cfg.SHARED_FILE: cfg.PC_SHARED_FORMAT,
        })
        self.host = cfg.PC_HOST

    def _ssh(self, remote: str, timeout: int = 45):
        cmd = (
            f"ssh -p {cfg.PC_PORT} -i {q(cfg.SSH_KEY)} -o IdentitiesOnly=yes "
            f"-o StrictHostKeyChecking=no -o ConnectTimeout=8 "
            f"{cfg.PC_USER}@{self.host} {q(remote)}"
        )
        return run(cmd, timeout=timeout)

    def _reachable(self, host: str) -> bool:
        rc, out, _ = run(
            f"ssh -p {cfg.PC_PORT} -i {q(cfg.SSH_KEY)} -o IdentitiesOnly=yes "
            f"-o StrictHostKeyChecking=no -o ConnectTimeout=5 "
            f"{cfg.PC_USER}@{host} echo OK",
            timeout=10,
        )
        return rc == 0 and b"OK" in out

    def check(self) -> bool:
        if self._reachable(self.host):
            return True
        for host in cfg.PC_HOSTS:
            if self._reachable(host):
                self.host = host
                return True
        return False

    def _path(self, filename: str) -> str:
        return str(Path(cfg.PC_SAVE_DIR) / filename)

    def exists(self, filename: str) -> bool:
        rc, out, _ = self._ssh(f"test -f {q(self._path(filename))} && echo YES || echo NO")
        return rc == 0 and b"YES" in out

    def read(self, filename: str) -> bytes:
        rc, out, err = self._ssh(f"base64 -w0 {q(self._path(filename))}")
        if rc != 0:
            raise RuntimeError(f"PC read {filename} failed: {err.decode(errors='replace')[:160]}")
        return base64.b64decode(out)

    def mtime(self, filename: str) -> int:
        rc, out, _ = self._ssh(f"stat -c %Y {q(self._path(filename))}")
        if rc != 0:
            return 0
        try:
            return int(out.decode().strip().splitlines()[-1])
        except (ValueError, IndexError):
            return 0

    def write(self, filename: str, data: bytes) -> None:
        local = cfg.DATA / f".push_pc_{filename}"
        local.write_bytes(data)
        remote_tmp = f"/tmp/.silksong_{filename}.{os.getpid()}"
        rc, _, err = run(
            f"scp -P {cfg.PC_PORT} -i {q(cfg.SSH_KEY)} -o StrictHostKeyChecking=no "
            f"{q(str(local))} {cfg.PC_USER}@{self.host}:{q(remote_tmp)}"
        )
        if rc != 0:
            local.unlink(missing_ok=True)
            raise RuntimeError(f"scp failed: {err.decode(errors='replace')[:160]}")
        rc, _, err = self._ssh(f"mv -f {q(remote_tmp)} {q(self._path(filename))}")
        local.unlink(missing_ok=True)
        if rc != 0:
            raise RuntimeError(f"PC write failed: {err.decode(errors='replace')[:160]}")

    def game_running(self) -> bool:
        rc, out, _ = self._ssh(f"ps -eo args= | grep -c {q(cfg.PC_GAME_PROC)} || true")
        if rc != 0:
            return True  # fail-safe
        try:
            return int(out.decode().strip().splitlines()[-1]) > 0
        except (ValueError, IndexError):
            return True

    def label(self) -> str:
        return f"PC {cfg.PC_USER}@{self.host}:{cfg.PC_PORT}"


class PhoneEndpoint(Endpoint):
    name = "phone"

    def __init__(self):
        super().__init__({
            cfg.SLOT_FILE: cfg.PHONE_SLOT_FORMAT,
            cfg.SHARED_FILE: cfg.PHONE_SHARED_FORMAT,
        })
        self.serial = cfg.PHONE
        self._uid_cache = ""

    def _adb(self, args: str, timeout: int = 45, stdin: Optional[bytes] = None):
        return run(f"adb -s {q(self.serial)} {args}", timeout=timeout, stdin=stdin)

    def _attached(self, serial: str) -> bool:
        rc, out, _ = run("adb devices", timeout=10)
        if rc != 0:
            return False
        for line in out.decode(errors="replace").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == serial and parts[1] == "device":
                return True
        return False

    def check(self) -> bool:
        if self._attached(self.serial):
            return True
        for cand in cfg.PHONES:
            rc, _, _ = run(f"adb connect {q(cand)}", timeout=12)
            if rc == 0 and self._attached(cand):
                if cand != self.serial:
                    self.serial = cand
                return True
        return False

    def _path(self, filename: str) -> str:
        return f"{cfg.PHONE_SAVE_DIR}/{filename}"

    def exists(self, filename: str) -> bool:
        cmd = f"su -c 'test -f {self._path(filename)} && echo YES || echo NO'"
        rc, out, _ = self._adb(f"shell {q(cmd)}")
        return rc == 0 and b"YES" in out

    def read(self, filename: str) -> bytes:
        rc, out, err = self._adb(f"exec-out {q(f'su -c \'cat {self._path(filename)}\'')}")
        if rc != 0:
            raise RuntimeError(f"phone read {filename} failed: {err.decode(errors='replace')[:160]}")
        return out

    def mtime(self, filename: str) -> int:
        rc, out, _ = self._adb(f"shell {q(f'su -c \'stat -c %Y {self._path(filename)}\'')}")
        if rc != 0:
            return 0
        try:
            return int(out.decode().strip().splitlines()[-1])
        except (ValueError, IndexError):
            return 0

    def _uid(self) -> str:
        if self._uid_cache:
            return self._uid_cache
        rc, out, _ = self._adb(
            f"shell {q(f'su -c \'stat -c %u {cfg.PHONE_SAVE_DIR}/shared.dat\'')}"
        )
        uid = out.decode().strip().splitlines()[-1] if rc == 0 else ""
        self._uid_cache = uid or "10566"
        return self._uid_cache

    def write(self, filename: str, data: bytes) -> None:
        local = cfg.DATA / f".push_phone_{filename}"
        local.write_bytes(data)
        remote_tmp = f"/data/local/tmp/.silksong_{filename}.{os.getpid()}"
        rc, _, err = self._adb(f"push {q(str(local))} {q(remote_tmp)}")
        if rc != 0:
            local.unlink(missing_ok=True)
            raise RuntimeError(f"adb push failed: {err.decode(errors='replace')[:160]}")
        uid = self._uid()
        cmd = (
            f"su -c 'cat {remote_tmp} > {self._path(filename)} && "
            f"chown {uid}:{uid} {self._path(filename)} && "
            f"chmod 600 {self._path(filename)} && rm -f {remote_tmp}'"
        )
        rc, _, err = self._adb(f"shell {q(cmd)}")
        local.unlink(missing_ok=True)
        if rc != 0:
            raise RuntimeError(f"phone write failed: {err.decode(errors='replace')[:160]}")

    def game_running(self) -> bool:
        rc, out, _ = self._adb(f"shell {q(f'pidof {cfg.PHONE_PACKAGE}')}")
        return rc == 0 and bool(out.decode().strip())

    def label(self) -> str:
        return f"Phone {self.serial}"


class SwitchEndpoint(Endpoint):
    """Local directory fed from the Switch by scripts/switch-export.sh.

    Keeping the Switch as a plain directory avoids mounting GVFS/MTP inside the
    Docker container, which is unreliable on K20/DroidSpace.
    """

    name = "switch"

    def __init__(self):
        super().__init__({
            cfg.SLOT_FILE: cfg.SWITCH_SLOT_FORMAT,
            cfg.SHARED_FILE: cfg.SWITCH_SHARED_FORMAT,
        })
        self.root = cfg.SWITCH_DIR
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, filename: str) -> Path:
        return self.root / filename

    def exists(self, filename: str) -> bool:
        p = self._path(filename)
        return p.is_file() and p.stat().st_size > 0

    def read(self, filename: str) -> bytes:
        return self._path(filename).read_bytes()

    def mtime(self, filename: str) -> int:
        p = self._path(filename)
        return int(p.stat().st_mtime) if p.is_file() else 0

    def write(self, filename: str, data: bytes) -> None:
        tmp = self.root / f".{filename}.tmp"
        tmp.write_bytes(data)
        tmp.replace(self._path(filename))

    def available(self) -> bool:
        return any(self.exists(f) for f in (cfg.SLOT_FILE, cfg.SHARED_FILE))

    def label(self) -> str:
        return f"Switch dir {self.root}"


def build_endpoints():
    endpoints = []
    if cfg.ENABLE_PC:
        endpoints.append(PCEndpoint())
    if cfg.ENABLE_PHONE:
        endpoints.append(PhoneEndpoint())
    if cfg.ENABLE_SWITCH:
        endpoints.append(SwitchEndpoint())
    return endpoints
