#!/usr/bin/env python3
"""
Binance Futures user-data stream listener (precise version).
- Connects to user data stream
- Detects TP, SL, and Manual market orders
- Writes trigger.json with the event type
- Enhanced with manual market order detection and profit-based popups
"""

import asyncio
import json
import logging
import os
import pathlib
import signal
import sqlite3
from typing import Optional

import aiohttp
import websockets

from env_file import load_env

load_env()

# ========= Configuration =========
API_KEY = os.getenv("BINANCE_API_KEY")
BASE_REST = os.getenv("BASE_REST_URL", "https://fapi.binance.com")
BASE_WS = os.getenv("BASE_WS_URL", "wss://fstream.binance.com/ws")
KEEPALIVE_INTERVAL = int(os.getenv("KEEPALIVE_INTERVAL", str(30 * 60)))  # default 30 min
RECONNECT_HOURS = float(os.getenv("RECONNECT_HOURS", "23"))
RECONNECT_SECONDS = int(RECONNECT_HOURS * 3600)
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

if not API_KEY:
    raise SystemExit("BINANCE_API_KEY must be set in .env")

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=getattr(logging, LOG_LEVEL),
)
log = logging.getLogger("binance-listener")

EXIT_EVENTS = ("SL", "TP", "MANUAL_LOSS", "MANUAL_PROFIT")

shutdown_event = asyncio.Event()
TRIGGER_FILE = pathlib.Path("trigger.json")
DB_FILE = pathlib.Path("trading.db")


def _handle_signal(signame):
    log.info("Received signal %s → shutting down…", signame)
    shutdown_event.set()


def init_database():
    """Initialize the trading database"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()

            # Create positions table with enhanced schema
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS positions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    entry_price REAL NOT NULL,
                    quantity REAL NOT NULL,
                    original_quantity REAL NOT NULL,
                    remaining_quantity REAL NOT NULL,
                    opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    closed_at TIMESTAMP,
                    status TEXT DEFAULT 'OPEN',
                    total_pnl REAL DEFAULT 0.0
                )
            """)

            # Create events table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT,
                    position_id INTEGER,
                    event_type TEXT NOT NULL,
                    trigger_price REAL NOT NULL,
                    triggered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (position_id) REFERENCES positions (id)
                )
            """)

            conn.commit()
            log.info("Database initialized successfully")

    except Exception as e:
        log.error(f"Failed to initialize database: {e}")


def log_trade_event(symbol, side, entry_price, quantity, event_type, trigger_price, order_id):
    """Log trade event to database with enhanced position tracking"""
    log.info(
        f"🔍 Attempting to log: {symbol} {side} @ {entry_price} qty={quantity} -> {event_type} @ {trigger_price} (order: {order_id})"
    )
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()

            # For TP/SL/Manual events, we need to find the position to close
            if event_type in EXIT_EVENTS:
                cursor.execute(
                    f"SELECT 1 FROM events WHERE order_id = ? "
                    f"AND event_type IN ({','.join('?' * len(EXIT_EVENTS))})",
                    (order_id, *EXIT_EVENTS),
                )
                if cursor.fetchone():
                    log.warning(f"⚠️ Order {order_id} already logged. Skipping duplicate.")
                    return

                cursor.execute(
                    """
                    SELECT id, side, entry_price, remaining_quantity, total_pnl FROM positions
                    WHERE symbol = ? AND status IN ('OPEN', 'PARTIAL')
                    ORDER BY opened_at DESC, id DESC LIMIT 1
                """,
                    (symbol,),
                )

                position = cursor.fetchone()
                if position:
                    position_id, position_side, pos_entry_price, open_qty, total_pnl = position
                    log.info(
                        f"🔍 Found open position: ID={position_id}, {position_side} @ {pos_entry_price}, qty={open_qty}"
                    )

                    cursor.execute(
                        """
                        INSERT INTO events (position_id, event_type, trigger_price, order_id, triggered_at)
                        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                    """,
                        (position_id, event_type, trigger_price, order_id),
                    )

                    closed_qty = min(float(quantity), float(open_qty))
                    remaining_qty = float(open_qty) - closed_qty
                    if remaining_qty <= 1e-9:
                        new_status, remaining_qty = "CLOSED", 0
                    else:
                        new_status = "PARTIAL"

                    direction = 1 if position_side == "BUY" else -1
                    pnl = direction * (float(trigger_price) - float(pos_entry_price)) * closed_qty

                    cursor.execute(
                        """
                        UPDATE positions
                        SET status = ?, remaining_quantity = ?, total_pnl = ?,
                            closed_at = CASE WHEN ? = 'CLOSED' THEN CURRENT_TIMESTAMP END
                        WHERE id = ?
                    """,
                        (new_status, remaining_qty, (total_pnl or 0) + pnl, new_status, position_id),
                    )

                    conn.commit()
                    log.info(f"✅ Successfully logged {event_type} event for position {position_id}")
                    log.info(f"💰 P&L: {pnl:.4f} USDT")

                else:
                    log.warning(f"⚠️ No open position found for {symbol} to close with {event_type}")
                    # Create a new position record for this event
                    cursor.execute(
                        """
                        INSERT INTO positions (symbol, side, entry_price, quantity, original_quantity, remaining_quantity, status, opened_at)
                        VALUES (?, ?, ?, ?, ?, ?, 'CLOSED', CURRENT_TIMESTAMP)
                    """,
                        (symbol, side, entry_price, quantity, quantity, 0),
                    )

                    position_id = cursor.lastrowid

                    cursor.execute(
                        """
                        INSERT INTO events (position_id, event_type, trigger_price, order_id, triggered_at)
                        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                    """,
                        (position_id, event_type, trigger_price, order_id),
                    )

                    conn.commit()
                    log.info(f"✅ Created new closed position for {event_type} event")
            else:
                # For other events, create new position
                cursor.execute(
                    """
                    INSERT INTO positions (symbol, side, entry_price, quantity, original_quantity, remaining_quantity, status, opened_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'OPEN', CURRENT_TIMESTAMP)
                """,
                    (symbol, side, entry_price, quantity, quantity, quantity),
                )

                position_id = cursor.lastrowid

                cursor.execute(
                    """
                    INSERT INTO events (position_id, event_type, trigger_price, order_id, triggered_at)
                    VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                    (position_id, event_type, trigger_price, order_id),
                )

                conn.commit()
                log.info(f"✅ Created new position for {event_type} event")

    except Exception as e:
        log.error(f"❌ Failed to log trade event: {e}")
        import traceback

        log.error(f"❌ Traceback: {traceback.format_exc()}")


def redact(value: object, listen_key: str) -> str:
    """The listenKey grants access to the account stream, so keep it out of logs."""
    return str(value).replace(listen_key, "<listenKey>")


HEADERS = {"X-MBX-APIKEY": API_KEY, "Accept": "application/json"}


# ---------- REST helpers ----------
async def create_listen_key(session: aiohttp.ClientSession) -> Optional[str]:
    url = f"{BASE_REST}/fapi/v1/listenKey"
    try:
        async with session.post(url, headers=HEADERS, timeout=20) as resp:
            if resp.status == 200:
                data = await resp.json()
                lk = data.get("listenKey")
                log.info("Created listenKey (len=%d)", len(lk) if lk else 0)
                return lk
            else:
                text = await resp.text()
                log.warning("listenKey create failed (%s): %s", resp.status, text)
    except Exception as e:
        log.exception("listenKey create failed: %s", e)
    return None


async def keepalive_loop(session: aiohttp.ClientSession, listen_key: str, exit_event: asyncio.Event):
    url = f"{BASE_REST}/fapi/v1/listenKey"
    params = {"listenKey": listen_key}
    while not exit_event.is_set() and not shutdown_event.is_set():
        try:
            await asyncio.sleep(KEEPALIVE_INTERVAL)
            async with session.put(url, headers=HEADERS, params=params, timeout=20) as resp:
                if resp.status == 200:
                    log.debug("Keepalive OK")
                else:
                    data = await resp.json(content_type=None)
                    if data.get("code") == -1125:
                        log.warning("listenKey expired (-1125)")
                        return False
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.error("Keepalive error: %s", redact(e, listen_key))
            await asyncio.sleep(5)
    return True


# ---------- WebSocket ----------
async def ws_listener(listen_key: str, exit_event: asyncio.Event):
    url = f"{BASE_WS}/{listen_key}"
    backoff = 1
    while not exit_event.is_set() and not shutdown_event.is_set():
        try:
            async with websockets.connect(
                url, ping_interval=min(KEEPALIVE_INTERVAL // 2, 20), ping_timeout=10, max_size=None
            ) as ws:
                log.info("WebSocket connected")
                async for msg in ws:
                    if exit_event.is_set() or shutdown_event.is_set():
                        break

                    try:
                        data = json.loads(msg)
                    except json.JSONDecodeError:
                        log.warning("Non-JSON message: %s", msg)
                        continue

                    if data.get("e") == "ORDER_TRADE_UPDATE":
                        o = data["o"]
                        log.debug("ORDER_TRADE_UPDATE: %s", json.dumps(o))

                        # Detect TP/SL orders when filled
                        if o.get("X") == "FILLED":  # order filled
                            order_type = o.get("o", "")
                            original_type = o.get("ot", "")  # Original order type
                            side = o.get("S", "")  # BUY or SELL
                            symbol = o.get("s", "")
                            price = o.get("ap", 0)  # Average price
                            quantity = o.get("q", 0)  # Quantity
                            order_id = o.get("i", "")

                            # Check if this is a SL/TP order (either current type or original type)
                            is_sl = order_type == "STOP_MARKET" or original_type == "STOP_MARKET"
                            is_tp = (
                                order_type == "TAKE_PROFIT_MARKET" or original_type == "TAKE_PROFIT_MARKET"
                            )
                            is_manual_market = order_type == "MARKET" and original_type == "MARKET"

                            if is_sl:
                                import time

                                trigger_data = {
                                    "event": "SL",
                                    "timestamp": time.time(),
                                    "order_id": order_id,
                                    "symbol": symbol,
                                    "price": price,
                                    "order_type": order_type,
                                    "original_type": original_type,
                                }
                                TRIGGER_FILE.write_text(json.dumps(trigger_data))

                                log_trade_event(symbol, side, price, quantity, "SL", price, order_id)
                                log.info("🛑 SL triggered (STOP_MARKET)")

                            elif is_tp:
                                import time

                                trigger_data = {
                                    "event": "TP",
                                    "timestamp": time.time(),
                                    "order_id": order_id,
                                    "symbol": symbol,
                                    "price": price,
                                    "order_type": order_type,
                                    "original_type": original_type,
                                }
                                TRIGGER_FILE.write_text(json.dumps(trigger_data))

                                log_trade_event(symbol, side, price, quantity, "TP", price, order_id)
                                log.info("🚀 TP triggered (TAKE_PROFIT_MARKET)")

                            elif is_manual_market:
                                # Manual market order close - determine if it's profit/loss
                                log.info(f"🔍 Manual market order detected: {side} {symbol} @ {price}")

                                # Find open position to calculate P&L
                                try:
                                    with sqlite3.connect(DB_FILE) as conn:
                                        cursor = conn.cursor()

                                        # Find open position for this symbol
                                        cursor.execute(
                                            """
                                            SELECT id, side, entry_price, remaining_quantity FROM positions
                                            WHERE symbol = ? AND status IN ('OPEN', 'PARTIAL')
                                            ORDER BY opened_at DESC LIMIT 1
                                        """,
                                            (symbol,),
                                        )

                                        position = cursor.fetchone()
                                        if position:
                                            pos_id, pos_side, pos_entry_price, pos_quantity = position

                                            # Calculate P&L based on position side
                                            if pos_side == "BUY" and side == "SELL":
                                                # Closing a long position
                                                pnl = (float(price) - float(pos_entry_price)) * float(
                                                    pos_quantity
                                                )
                                                close_type = "PROFIT" if pnl > 0 else "LOSS"
                                            elif pos_side == "SELL" and side == "BUY":
                                                # Closing a short position
                                                pnl = (float(pos_entry_price) - float(price)) * float(
                                                    pos_quantity
                                                )
                                                close_type = "PROFIT" if pnl > 0 else "LOSS"
                                            else:
                                                # Same side - opening new position
                                                pnl = 0
                                                close_type = "NEW_POSITION"

                                            log.info(f"💰 Manual close: {close_type} - P&L: {pnl:.6f} USDT")

                                            # Create trigger data for popup
                                            import time

                                            trigger_data = {
                                                "event": f"MANUAL_{close_type}",
                                                "timestamp": time.time(),
                                                "order_id": order_id,
                                                "symbol": symbol,
                                                "price": price,
                                                "order_type": order_type,
                                                "original_type": original_type,
                                                "pnl": pnl,
                                                "close_type": close_type,
                                            }
                                            TRIGGER_FILE.write_text(json.dumps(trigger_data))

                                            # Log to database
                                            log_trade_event(
                                                symbol,
                                                side,
                                                price,
                                                quantity,
                                                f"MANUAL_{close_type}",
                                                price,
                                                order_id,
                                            )

                                        else:
                                            log.info(
                                                f"ℹ️ No open position found for {symbol} - treating as new position"
                                            )

                                            # Create trigger for new position (no popup)
                                            import time

                                            trigger_data = {
                                                "event": "MANUAL_NEW_POSITION",
                                                "timestamp": time.time(),
                                                "order_id": order_id,
                                                "symbol": symbol,
                                                "price": price,
                                                "order_type": order_type,
                                                "original_type": original_type,
                                            }
                                            TRIGGER_FILE.write_text(json.dumps(trigger_data))

                                            # Log to database
                                            log_trade_event(
                                                symbol, side, price, quantity, "NEW_POSITION", price, order_id
                                            )

                                except Exception as e:
                                    log.error(f"❌ Error processing manual market order: {e}")
                            else:
                                log.debug(
                                    "Order filled but not SL/TP/Manual: %s (orig: %s)",
                                    order_type,
                                    original_type,
                                )

                    elif data.get("e") == "ACCOUNT_UPDATE":
                        log.debug("ACCOUNT_UPDATE: %s", json.dumps(data.get("a", {})))
        except websockets.ConnectionClosed:
            log.warning("WebSocket closed, reconnecting…")
        except Exception as e:
            log.error("WebSocket error: %s", redact(e, listen_key))
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 30)


# ---------- Orchestration ----------
async def run_forever():
    loop = asyncio.get_running_loop()
    for s in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(s, lambda sig=s: _handle_signal(sig))
        except NotImplementedError:
            pass  # Windows fallback

    # Initialize database
    init_database()

    async with aiohttp.ClientSession() as session:
        while not shutdown_event.is_set():
            listen_key = await create_listen_key(session)
            if not listen_key:
                log.error("Unable to obtain listenKey.")
                return

            exit_event = asyncio.Event()
            keepalive_task = asyncio.create_task(keepalive_loop(session, listen_key, exit_event))
            ws_task = asyncio.create_task(ws_listener(listen_key, exit_event))
            rotation_task = asyncio.create_task(asyncio.sleep(RECONNECT_SECONDS))

            log.info("Tasks started, will rotate in %dh", RECONNECT_HOURS)

            done, _ = await asyncio.wait(
                [
                    rotation_task,
                    ws_task,
                    keepalive_task,
                    asyncio.create_task(shutdown_event.wait()),
                ],
                return_when=asyncio.FIRST_COMPLETED,
            )

            recreate = False
            if keepalive_task in done:
                try:
                    if await keepalive_task is False:
                        recreate = True
                except Exception:
                    recreate = True
            if ws_task in done or rotation_task in done:
                recreate = True
            if shutdown_event.is_set():
                recreate = False

            exit_event.set()
            await asyncio.sleep(1)
            for t in (keepalive_task, ws_task, rotation_task):
                if not t.done():
                    t.cancel()

            # Delete listenKey (best effort)
            try:
                del_url = f"{BASE_REST}/fapi/v1/listenKey"
                async with session.delete(
                    del_url, headers=HEADERS, params={"listenKey": listen_key}, timeout=10
                ) as r:
                    if r.status in (200, 204):
                        log.info("Deleted listenKey.")
            except Exception as e:
                log.warning("Delete listenKey error: %s", redact(e, listen_key))

            if not recreate or shutdown_event.is_set():
                break
            await asyncio.sleep(2)

    log.info("run_forever() exiting")


if __name__ == "__main__":
    try:
        asyncio.run(run_forever())
    except KeyboardInterrupt:
        log.info("KeyboardInterrupt – exiting")
    except Exception as e:
        log.exception("Unhandled exception: %s", e)
