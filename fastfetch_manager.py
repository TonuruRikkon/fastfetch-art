"""Fastfetch configuration manager (JSONC-safe with backup and restore)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


FASTFETCH_DIR = Path.home() / ".config" / "fastfetch"
CONFIG_PATH = FASTFETCH_DIR / "config.jsonc"
BACKUP_PATH = FASTFETCH_DIR / "config.jsonc.bak"
DEFAULT_LOGO_PATH = FASTFETCH_DIR / "logo.txt"


DEFAULT_CONFIG: Dict[str, Any] = {
    "$schema": "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json",
    "logo": {
        "type": "file-raw",
        "source": str(DEFAULT_LOGO_PATH),
        "padding": {"top": 1, "left": 1, "right": 2},
    },
    "modules": [
        "title",
        "separator",
        "os",
        "host",
        "kernel",
        "uptime",
        "packages",
        "shell",
        "display",
        "de",
        "wm",
        "terminal",
        "cpu",
        "gpu",
        "memory",
        "disk",
        "break",
        "colors",
    ],
}


@dataclass
class ApplyResult:
    logo_path: Path
    config_path: Path
    backup_created: bool
    logo_type: str


def strip_jsonc(text: str) -> str:
    """Strip // and /* */ comments and trailing commas from JSONC text."""
    out = []
    i = 0
    n = len(text)
    in_string = False
    escape = False

    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue

        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
        else:
            out.append(ch)
            i += 1

    cleaned = "".join(out)
    # Remove trailing commas before } or ]
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    return cleaned


def load_config(config_path: Path = CONFIG_PATH) -> Dict[str, Any]:
    """Load existing fastfetch config.jsonc or return a copy of DEFAULT_CONFIG."""
    if not config_path.exists():
        return json.loads(json.dumps(DEFAULT_CONFIG))

    raw = config_path.read_text(encoding="utf-8")
    if not raw.strip():
        return json.loads(json.dumps(DEFAULT_CONFIG))

    parsed = json.loads(strip_jsonc(raw))
    if not isinstance(parsed, dict):
        raise ValueError("File config.jsonc không phải là JSON object hợp lệ.")
    return parsed


def is_fastfetch_installed() -> bool:
    return shutil.which("fastfetch") is not None


def apply_to_fastfetch(
    text_art: str,
    uses_ansi: bool,
    padding_top: int = 1,
    padding_left: int = 1,
    padding_right: int = 2,
    logo_path: Optional[Path] = None,
    config_path: Path = CONFIG_PATH,
    force_raw: bool = True,
) -> ApplyResult:
    """Save text art and update fastfetch config.jsonc safely with backup."""
    target_dir = config_path.parent
    target_dir.mkdir(parents=True, exist_ok=True)

    target_logo = logo_path or DEFAULT_LOGO_PATH
    target_logo.parent.mkdir(parents=True, exist_ok=True)
    # Ensure trailing newline so fastfetch renders cleanly
    content = text_art if text_art.endswith("\n") else text_art + "\n"
    target_logo.write_text(content, encoding="utf-8")

    backup_created = False
    if config_path.exists():
        backup_path = config_path.with_suffix(config_path.suffix + ".bak")
        shutil.copy2(config_path, backup_path)
        backup_created = True
        try:
            config = load_config(config_path)
        except Exception:
            # Keep backup and rebuild clean default config if existing file was invalid
            config = json.loads(json.dumps(DEFAULT_CONFIG))
    else:
        config = json.loads(json.dumps(DEFAULT_CONFIG))

    logo_type = "file-raw" if (uses_ansi or force_raw) else "file"

    existing_logo = config.get("logo")
    if not isinstance(existing_logo, dict):
        existing_logo = {}

    existing_logo["type"] = logo_type
    existing_logo["source"] = str(target_logo)
    existing_logo["padding"] = {
        "top": max(0, int(padding_top)),
        "left": max(0, int(padding_left)),
        "right": max(0, int(padding_right)),
    }
    config["logo"] = existing_logo

    config_path.write_text(
        json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    return ApplyResult(
        logo_path=target_logo,
        config_path=config_path,
        backup_created=backup_created,
        logo_type=logo_type,
    )


def has_backup(config_path: Path = CONFIG_PATH) -> bool:
    backup_path = config_path.with_suffix(config_path.suffix + ".bak")
    return backup_path.exists()


def restore_backup(config_path: Path = CONFIG_PATH) -> Path:
    backup_path = config_path.with_suffix(config_path.suffix + ".bak")
    if not backup_path.exists():
        raise FileNotFoundError("Không tìm thấy bản sao lưu config.jsonc.bak.")
    shutil.copy2(backup_path, config_path)
    return config_path


def find_terminal() -> Optional[Tuple[str, list[str]]]:
    """Find an available terminal emulator to preview fastfetch live."""
    candidates = [
        ("kitty", ["kitty", "--hold", "fastfetch"]),
        ("alacritty", ["alacritty", "--hold", "-e", "fastfetch"]),
        ("foot", ["foot", "--hold", "fastfetch"]),
        ("wezterm", ["wezterm", "start", "--", "sh", "-c", "fastfetch; read -p '' _"]),
        ("ghostty", ["ghostty", "-e", "sh", "-c", "fastfetch; read -p '' _"]),
        ("gnome-terminal", ["gnome-terminal", "--", "sh", "-c", "fastfetch; read -p '' _"]),
        ("konsole", ["konsole", "--hold", "-e", "fastfetch"]),
        ("xfce4-terminal", ["xfce4-terminal", "--hold", "-e", "fastfetch"]),
        ("xterm", ["xterm", "-hold", "-e", "fastfetch"]),
    ]
    for binary, cmd in candidates:
        if shutil.which(binary):
            return binary, cmd
    return None


def launch_fastfetch_terminal() -> str:
    """Open a terminal emulator showing the live fastfetch output."""
    if not is_fastfetch_installed():
        raise RuntimeError("Chưa cài đặt fastfetch trên máy.")
    found = find_terminal()
    if found is None:
        raise RuntimeError("Không tìm thấy terminal emulator để mở xem thử.")
    binary, cmd = found
    subprocess.Popen(
        cmd,
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=os.environ.copy(),
    )
    return binary
