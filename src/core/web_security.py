#!/usr/bin/env python3
"""Small web-security helpers for OpenHMM dashboard (no Flask app binding)."""
from __future__ import annotations

import hmac
import logging
import re
from urllib.parse import urlsplit

TOKEN_COOKIE = "openhmm_token"


class RedactTokenFilter(logging.Filter):
    def filter(self, record):
        try:
            msg = record.getMessage()
            if "token=" in msg.lower():
                record.msg = re.sub(r"([?&]token=)[^&\s]+", r"\1[REDACTED]", msg)
                record.args = ()
        except Exception:
            pass
        return True


def token_ok(provided: str | None, expected: str) -> bool:
    if not expected:
        return True
    if not provided:
        return False
    return hmac.compare_digest(provided, expected)


def same_origin_request(headers: dict | object, host: str) -> bool:
    # Browser CSRF hardening: prefer Sec-Fetch-Site, then Origin.
    get = headers.get if hasattr(headers, "get") else (lambda k, d=None: d)
    sfs = (get("Sec-Fetch-Site") or "").lower().strip()
    if sfs:
        return sfs in ("same-origin", "same-site", "none")
    origin = (get("Origin") or "").strip()
    if origin:
        try:
            o = urlsplit(origin)
            req_host = (host or "").lower()
            origin_host = (o.hostname or "").lower()
            if o.port:
                origin_host = f"{origin_host}:{o.port}"
            # If Origin omits explicit port, compare hostnames only.
            if origin_host != req_host and (o.port or origin_host != req_host.split(":", 1)[0]):
                return False
            return o.scheme in ("http", "https")
        except Exception:
            return False
    return True


def is_local_host_header(host_header: str) -> bool:
    # Accept localhost/loopback Host headers (with optional port).
    h = (host_header or "").strip().lower()
    if not h:
        return False
    if h.startswith("["):
        # [::1]:8080
        m = re.match(r"^\[([^\]]+)\](?::\d+)?$", h)
        host = m.group(1) if m else ""
    else:
        # hostname[:port] (IPv6 without brackets is uncommon in Host)
        host = h.rsplit(":", 1)[0] if ":" in h else h
    return host in ("localhost", "127.0.0.1", "::1")
