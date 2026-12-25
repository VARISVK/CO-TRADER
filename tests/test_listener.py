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


def rows(listener, sql):
    with listener.sqlite3.connect(listener.DB_FILE) as conn:
        return conn.execute(sql).fetchall()


def test_partial_then_full_close(listener):
    listener.log_trade_event("BTCUSDT", "BUY", 100, 2, "NEW_POSITION", 100, 1)
    listener.log_trade_event("BTCUSDT", "SELL", 110, 1, "TP", 110, 2)
    listener.log_trade_event("BTCUSDT", "SELL", 110, 1, "TP", 110, 2)  # redelivered

    sql = "SELECT status, remaining_quantity, total_pnl FROM positions"
    assert rows(listener, sql) == [("PARTIAL", 1.0, 10.0)]

    listener.log_trade_event("BTCUSDT", "SELL", 90, 1, "SL", 90, 3)
    assert rows(listener, sql) == [("CLOSED", 0.0, 0.0)]
    closed_at = rows(listener, "SELECT closed_at FROM positions")[0][0]
    assert closed_at[:2] == "20"
