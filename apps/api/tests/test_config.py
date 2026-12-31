import pytest

from app import config


def test_production_refuses_the_development_secrets(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET", config.DEV_JWT_SECRET)
    monkeypatch.setenv("SERVICE_API_KEY", config.DEV_SERVICE_KEY)
    with pytest.raises(RuntimeError):
        config.get_settings()


def test_production_starts_with_its_own_secrets(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET", "a-long-test-value-for-tokens-only")
    monkeypatch.setenv("SERVICE_API_KEY", "a-long-test-value-for-the-worker")
    assert config.get_settings().production


@pytest.mark.parametrize("prefix", ["postgres://", "postgresql://"])
def test_database_address_uses_the_installed_driver(monkeypatch, prefix):
    monkeypatch.setenv("DATABASE_URL", f"{prefix}user@localhost/app")
    assert config.get_settings().database_url == "postgresql+psycopg://user@localhost/app"
