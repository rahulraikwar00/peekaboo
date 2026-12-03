"""public_base_url honors PEEKABOO_SERVER_URL then PUBLIC_BASE_URL."""

import pytest

from server.config import public_base_url


def test_prefers_peekaboo_server_url(monkeypatch):
    monkeypatch.setenv("PEEKABOO_SERVER_URL", "https://peekaboo.example")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://compose.example")
    assert public_base_url(None) == "https://peekaboo.example"


def test_falls_back_to_public_base_url(monkeypatch):
    monkeypatch.delenv("PEEKABOO_SERVER_URL", raising=False)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://compose.example")
    assert public_base_url(None) == "https://compose.example"


def test_strips_trailing_slash(monkeypatch):
    monkeypatch.delenv("PEEKABOO_SERVER_URL", raising=False)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://compose.example/")
    assert public_base_url(None) == "https://compose.example"


def test_raises_when_nothing_configured(monkeypatch):
    monkeypatch.delenv("PEEKABOO_SERVER_URL", raising=False)
    monkeypatch.delenv("PUBLIC_BASE_URL", raising=False)
    with pytest.raises(RuntimeError):
        public_base_url(None)

def test_production_requires_encryption_key(monkeypatch):
    from server.config import validate_runtime_settings

    monkeypatch.setenv("ENV", "production")
    monkeypatch.delenv("ENCRYPTION_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ENCRYPTION_KEY"):
        validate_runtime_settings()


def test_production_requires_signing_secret(monkeypatch):
    import server.config as config

    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv(
        "ENCRYPTION_KEY",
        "M0gU7ZvT1wQ2fVz1rT2gB3jZ4lH5kL6mN7oP8qR9sT0=",
    )
    monkeypatch.setattr(config, "SIGNING_SECRET", b"")
    with pytest.raises(RuntimeError, match="signing secret"):
        config.validate_runtime_settings()


def test_development_only_warns(monkeypatch, caplog):
    import server.config as config

    monkeypatch.setenv("ENV", "development")
    monkeypatch.delenv("ENCRYPTION_KEY", raising=False)
    monkeypatch.setattr(config, "SIGNING_SECRET", b"")
    config.validate_runtime_settings()
    assert "ENCRYPTION_KEY is not set" in caplog.text
