from core.foundation.config import get_config


def test_gecko_enabled_when_one(monkeypatch):
    monkeypatch.setenv("SIGNALX_GECKO_TERMINAL_ENABLED", "1")
    assert get_config()["gecko_terminal_enabled"] is True


def test_gecko_disabled(monkeypatch):
    monkeypatch.setenv("SIGNALX_GECKO_TERMINAL_ENABLED", "0")
    assert get_config()["gecko_terminal_enabled"] is False
