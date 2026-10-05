from shared.config import Settings


def test_settings_parse_allowed_origins_from_env(monkeypatch):
    monkeypatch.setenv(
        "ALLOWED_ORIGINS",
        "http://localhost:3000, https://*.vercel.app, https://example.com",
    )

    settings = Settings()

    assert settings.parsed_allowed_origins == [
        "http://localhost:3000",
        "https://*.vercel.app",
        "https://example.com",
    ]
