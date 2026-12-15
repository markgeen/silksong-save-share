#!/usr/bin/env python3
"""Configuration for the Silksong multi-device save share server.

Defaults are set to the original deployment environment (Arch PC + K20 Docker
+ OnePlus 15 nx2android). Every value can be overridden by an environment
variable, so the same image works on other players' LANs.
"""
from __future__ import annotations

import os
from pathlib import Path


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default)


def env_list(name: str, default: str) -> list[str]:
    return [x for x in env(name, default).replace(",", " ").split() if x]


# ---------------- endpoints ----------------
PC_HOST = env("ARCH_HOST", "192.168.3.123")
PC_HOSTS = env_list("ARCH_CANDIDATES", "192.168.3.123 192.168.3.215")
if PC_HOST not in PC_HOSTS:
    PC_HOSTS.insert(0, PC_HOST)
PC_PORT = env("ARCH_PORT", "2222")
PC_USER = env("ARCH_USER", "mark")
SSH_KEY = env("SSH_KEY", "/root/.ssh/id_ed25519")
PC_SAVE_DIR = env(
    "PC_SAVE_DIR",
    "/home/mark/.wine/drive_c/users/mark/AppData/LocalLow/"
    "Team Cherry/Hollow Knight Silksong/6144",
)
PC_GAME_PROC = env("PC_GAME_PROC", "[H]ollow Knight Silksong.exe")

PHONE = env("PHONE", "192.168.3.130:6666")
PHONES = env_list("PHONE_CANDIDATES", "192.168.3.130:6666 192.168.3.131:6666")
if PHONE not in PHONES:
    PHONES.insert(0, PHONE)
PHONE_SAVE_DIR = env(
    "PHONE_SAVE_DIR", "/data/data/org.nx2a.hollowknightsilksong/files/save"
)
PHONE_PACKAGE = env("PHONE_PACKAGE", "org.nx2a.hollowknightsilksong")
# Phone nx2android stores userN.dat as plain JSON but shared.dat encrypted.
PHONE_SLOT_FORMAT = env("PHONE_SLOT_FORMAT", "plain")
PHONE_SHARED_FORMAT = env("PHONE_SHARED_FORMAT", "encrypted")

SWITCH_DIR = Path(env("SWITCH_DIR", "/data/endpoints/switch"))
# Switch (Atmosphere) saves are plain JSON for both slot and shared files.
SWITCH_SLOT_FORMAT = env("SWITCH_SLOT_FORMAT", "plain")
SWITCH_SHARED_FORMAT = env("SWITCH_SHARED_FORMAT", "plain")

# Format of each file on PC: encrypted both.
PC_SLOT_FORMAT = env("PC_SLOT_FORMAT", "encrypted")
PC_SHARED_FORMAT = env("PC_SHARED_FORMAT", "encrypted")

SLOT_FILE = env("SLOT_FILE", "user4.dat")
SHARED_FILE = env("SHARED_FILE", "shared.dat")
SLOT_NUMBER = int(env("SLOT_NUMBER", "4"))

# Game version written into the target slot file. When empty, the target's
# existing version is preserved; "auto" copies the source version.
# Default matches the Sea of Sorrow release (1.1.33339); update it if your ROM
# is on a newer patch.
SLOT_VERSION = env("SLOT_VERSION", "1.1.33339")
SWITCH_SLOT_VERSION = env("SWITCH_SLOT_VERSION", "1.0.0.0")

# ---------------- service ----------------
INTERVAL = int(env("INTERVAL", "300"))
DATA = Path(env("DATA_DIR", "/data"))
KEEP_BACKUPS = int(env("KEEP_BACKUPS", "30"))
PRIORITY = env("PRIORITY", "latest")  # latest | pc-first | phone-first | switch-first
ENABLE_PC = env("ENABLE_PC", "1") == "1"
ENABLE_PHONE = env("ENABLE_PHONE", "1") == "1"
ENABLE_SWITCH_FLAG = env("ENABLE_SWITCH", "1") == "1"

PANEL_PORT = int(env("PANEL_PORT", "8093"))
PANEL_USER = env("PANEL_USER", "silksong")
PANEL_PASSWORD = env("PANEL_PASSWORD", "12345678")

DATA.mkdir(parents=True, exist_ok=True)
STATE_FILE = DATA / "state.json"
LOG_FILE = DATA / "sync.log"
CONFIG_FILE = DATA / "config.json"
BACKUP_DIR = DATA / "backups"
LOCK_FILE = DATA / ".cycle.lock"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
if ENABLE_SWITCH_FLAG:
    try:
        SWITCH_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
ENABLE_SWITCH = ENABLE_SWITCH_FLAG and SWITCH_DIR.is_dir()
