"""Webhook addresses must be public HTTPS hosts, never the server's own network."""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

from fastapi import HTTPException

from app.config import settings


def check_webhook_url(url: str) -> None:
    if settings.allow_private_webhooks:
        return
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise HTTPException(status_code=422, detail="Webhook address must start with https://")
    try:
        found = socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)
    except (socket.gaierror, ValueError):
        raise HTTPException(status_code=422, detail="Webhook address could not be found")
    if not all(ipaddress.ip_address(item[4][0]).is_global for item in found):
        raise HTTPException(status_code=422, detail="Webhook address must be a public server")
