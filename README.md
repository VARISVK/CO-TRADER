# CO-TRADER

A desktop trading journal for Binance futures traders. It rebuilds trades from your exported history,
charts them with stop-loss and take-profit levels, watches your account for SL/TP fills, and can answer
questions about your results with Gemini.

The app never places orders.

## Setup

Needs Python 3.10 or newer with Tkinter. It is developed for Windows.

```bash
pip install -r requirements.txt
python main.py
```

## API keys

Loading and analysing exported files needs no keys. For live tracing, copy `.env.example` to `.env`
and fill it in, or use the 🔑 button in the app.

| Variable | Needed for | Notes |
| --- | --- | --- |
| `BINANCE_API_KEY` | Live SL/TP tracing | Give the key read access only. Never enable withdrawals. |
| `BINANCE_API_SECRET` | Nothing yet | The key window asks for it, but the app does not use it. You can leave it empty in `.env`. |
| `GEMINI_API_KEY` | "Ask AI" | Optional. |
| `LOG_LEVEL` | Debugging | `DEBUG` logs full order and account updates, including balances. |

If Binance refuses the live stream for a read-only key, grant futures access and restrict the key to
your IP address.

## Using it

1. Choose a trade history CSV or XLSX that has a `Realized Profit` column, then **Load & Analyze Data**.
2. Pick a symbol, **Download Current Symbol Data**, then **Generate Chart**.
3. **Trace Realtime Trades** starts the Binance listener and the SL/TP popups.
4. **Live P&L Tracker** shows open positions recorded by the listener.

## Your data

`trading.db`, `trigger.json`, exports and `.env` are written to the folder you run the app from. They
are personal and listed in `.gitignore`. Using **Ask AI** sends your trade summary and question to Google.

## Test

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
ruff format --check .
```

The tests use no network and no real keys.

## Build the Windows exe

Run `build_exe.bat`. The result is `dist\CO-TRADER.exe`. Publish builds as GitHub Release assets;
do not commit them.

## Known limits

- Trade reconstruction treats any opposite-side fill as closing the whole position.
- The listener only opens a tracked position from a market order.
- Projected SL/TP levels and report R:R values are estimates (they assume 1:2, or a 2% stop), not your real orders.
- Chart candles come from Binance spot, so futures-only symbols cannot be charted.
