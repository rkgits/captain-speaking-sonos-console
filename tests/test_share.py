"""
Unit tests for the Share page: the addresses it offers and the page itself.
No speakers and no running server needed.

    pytest tests/test_share.py
"""
import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import app as A  # noqa: E402


def test_share_info_lists_the_addresses_other_devices_can_use(monkeypatch):
    monkeypatch.setattr(A, "get_local_ip", lambda: "192.168.1.20")
    monkeypatch.setattr(A, "PUBLIC_HTTP_PORT", 8787)
    monkeypatch.setattr(A, "HTTPS_PORT", 8443)
    info = TestClient(A.app).get("/share/info").json()
    assert info["ip"] == "192.168.1.20"
    assert info["urls"]["control"] == "http://192.168.1.20:8787"
    assert info["urls"]["record"] == "https://192.168.1.20:8443"
    assert info["urls"]["dashboard"] == "http://192.168.1.20:8787/dashboard"
    assert info["urls"]["computer"] == "http://localhost:8787"
    assert info["version"] == A.VERSION


def test_share_info_reports_how_the_app_is_doing(monkeypatch):
    monkeypatch.setattr(A, "get_local_ip", lambda: "192.168.1.20")
    monkeypatch.setattr(A, "_net_cache", (0.0, {}))
    monkeypatch.setattr(A, "get_network_info", lambda: {"connection": "wifi", "ssid": None, "subnet": "192.168.1.0/24", "ip": "192.168.1.20"})
    A.STATE.devices = {"R1": {"uuid": "R1", "name": "Kitchen", "ip": "192.168.1.30"}, "R2": {"uuid": "R2", "name": "Bedroom", "ip": "192.168.1.31"}}
    A.STATE.last_error = None
    try:
        info = TestClient(A.app).get("/share/info").json()
    finally:
        A._reset_discovery()
    assert info["speakers"] == ["Bedroom", "Kitchen"]
    assert info["error"] is None
    assert info["uptime_seconds"] >= 0
    assert info["network"] == {"connection": "wifi", "ssid": None, "subnet": "192.168.1.0/24"}


def test_share_info_has_no_secure_address_when_https_is_off(monkeypatch):
    monkeypatch.setattr(A, "get_local_ip", lambda: "192.168.1.20")
    monkeypatch.setattr(A, "HTTPS_PORT", 0)
    assert TestClient(A.app).get("/share/info").json()["urls"]["record"] is None


def test_share_info_copes_with_no_network(monkeypatch):
    monkeypatch.setattr(A, "get_local_ip", lambda: None)
    info = TestClient(A.app).get("/share/info").json()
    assert info["ip"] is None
    assert info["urls"]["control"].startswith("http://localhost:")


def test_share_page_and_qr_library_are_served():
    client = TestClient(A.app)
    page = client.get("/share")
    assert page.status_code == 200
    assert "Share this address" in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert client.get("/static/vendor/qrcode.js").status_code == 200
    assert os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static", "vendor", "QRCODE-LICENSE.txt"))
