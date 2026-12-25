import pandas as pd

from market_data import aggregate_timeframe
from trade_parser import (
    drop_timezones,
    parse_trades_from_trade_history,
    validate_trades_with_history,
)


def test_long_trade_from_history():
    df = pd.DataFrame(
        {
            "Date(UTC)": ["2025-01-01 00:00", "2025-01-01 01:00", "2025-01-01 02:00"],
            "Symbol": ["BTCUSDT.P"] * 3,
            "Side": ["BUY", "BUY", "SELL"],
            "Price": [100.0, 110.0, 120.0],
            "Quantity": [1.0, 1.0, 2.0],
            "Realized Profit": [0.0, 0.0, 30.0],
        }
    )
    [trade] = parse_trades_from_trade_history(df)
    assert (trade["symbol"], trade["type"], trade["entry_price"], trade["pnl"]) == (
        "BTCUSDT",
        "LONG",
        105.0,
        30.0,
    )


def test_unrelated_history_record_is_not_used_to_validate():
    trades = [{"symbol": "BTCUSDT", "exit_time": pd.Timestamp("2025-03-01", tz="UTC"), "pnl": 0.0}]
    history = [
        {"symbol": "BTCUSDT", "timestamp": pd.Timestamp("2025-01-01", tz="UTC"), "realized_profit": 5}
    ]
    validate_trades_with_history(trades, history)
    assert trades[0]["pnl"] == 0.0 and not trades[0]["validated"]


def test_every_offered_timeframe_resamples():
    index = pd.date_range("2025-01-01", periods=2880, freq="1min", tz="UTC")
    data = pd.DataFrame({c: 1.0 for c in ["open", "high", "low", "close", "volume"]}, index=index)
    for timeframe in ["3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"]:
        assert len(aggregate_timeframe(data, timeframe)) < len(data), timeframe


def test_timezone_aware_times_can_be_exported(tmp_path):
    df = pd.DataFrame({"Entry Time": [pd.Timestamp("2025-01-01 05:00", tz="UTC")]})
    drop_timezones(df).to_excel(tmp_path / "out.xlsx", index=False)
