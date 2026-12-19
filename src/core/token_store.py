#!/usr/bin/env python3
"""Shared dashboard token storage/helpers (used by CLI and web app)."""
from __future__ import annotations

import os
import secrets
from pathlib import Path


def default_token_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "openhmm" / "dashboard.token"


def configured_token_file() -> Path:
    env_file = os.environ.get("OPENHMM_TOKEN_FILE", "").strip()
    if env_file:
        return Path(env_file).expanduser()
    return default_token_file()


def read_token_file(path: Path, *, strict: bool = False) -> str:
    try:
        st = path.stat()
    except FileNotFoundError:
        if strict:
            raise ValueError(f"token file not found: {path}")
        return ""
    except Exception as e:
        if strict:
            raise ValueError(f"token file unreadable: {path}: {e}")
        return ""
    try:
        if not path.is_file():
            if strict:
                raise ValueError(f"token file is not a regular file: {path}")
            return ""
        if st.st_size > 4096:
            if strict:
                raise ValueError(f"token file too large (>4096 bytes): {path}")
            return ""
        if st.st_size == 0:
            if strict:
                raise ValueError(f"token file is empty: {path}")
            return ""
        # Best-effort permission warning; do not refuse on weird filesystems.
        if st.st_mode & 0o077:
            print(
                f"[!] WARNING: token file {path} has permissive mode {oct(st.st_mode & 0o777)}; use chmod 600.",
                flush=True,
            )
        tok = path.read_text(encoding="utf-8").strip()
        if not tok:
            if strict:
                raise ValueError(f"token file is empty: {path}")
            return ""
        return tok
    except ValueError:
        raise
    except Exception as e:
        if strict:
            raise ValueError(f"token file unreadable: {path}: {e}")
        return ""


def resolve_openhmm_token() -> tuple[str, str]:
    env_token = os.environ.get("OPENHMM_TOKEN", "").strip()
    if env_token:
        return env_token, "env:OPENHMM_TOKEN"
    file_env = os.environ.get("OPENHMM_TOKEN_FILE", "").strip()
    if file_env:
        p = Path(file_env).expanduser()
        tok = read_token_file(p, strict=True)
        return tok, f"file:{p}"
    p = default_token_file()
    tok = read_token_file(p, strict=False)
    if tok:
        return tok, f"file:{p}"
    return "", "none"


def generate_token_file(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(32)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(token + "\n")
    except Exception:
        try:
            os.close(fd)
        except Exception:
            pass
        raise
    os.chmod(path, 0o600)
    return token
