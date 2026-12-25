import pytest


@pytest.fixture
def listener(monkeypatch, tmp_path):
    monkeypatch.setenv("BINANCE_API_KEY", "test-key-not-real")
    import listener_precise

    monkeypatch.setattr(listener_precise, "DB_FILE", tmp_path / "trading.db")
    listener_precise.init_database()
    return listener_precise


def test_listen_key_is_redacted(listener):
    error = Exception("GET wss://example/ws/abc123secret failed")
    assert "abc123secret" not in listener.redact(error, "abc123secret")
