import socket

import pytest
from fastapi import HTTPException

from app.services import safe_url


def resolve_to(monkeypatch, *addresses):
    found = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443)) for address in addresses]
    monkeypatch.setattr(safe_url.socket, "getaddrinfo", lambda *args, **kwargs: found)


def test_public_https_address_is_accepted(monkeypatch):
    resolve_to(monkeypatch, "93.184.216.34")
    safe_url.check_webhook_url("https://example.com/hook")


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.5", "192.168.1.4", "169.254.169.254"])
def test_private_address_is_refused(monkeypatch, address):
    resolve_to(monkeypatch, address)
    with pytest.raises(HTTPException) as refused:
        safe_url.check_webhook_url("https://example.com/hook")
    assert refused.value.status_code == 422


def test_one_private_address_among_public_ones_is_refused(monkeypatch):
    resolve_to(monkeypatch, "93.184.216.34", "10.0.0.5")
    with pytest.raises(HTTPException):
        safe_url.check_webhook_url("https://example.com/hook")


@pytest.mark.parametrize("url", ["http://example.com", "ftp://example.com", "https://", "hook"])
def test_only_https_is_accepted(url):
    with pytest.raises(HTTPException):
        safe_url.check_webhook_url(url)
