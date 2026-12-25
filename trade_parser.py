"""Parse Binance exports into trades and analyse them. No GUI code."""

import os
from typing import Dict, List, Optional

import pandas as pd


def find_column(df: pd.DataFrame, possible_names: List[str]) -> Optional[str]:
    """Find a column name from a list of possible names (case-insensitive)"""
    for name in possible_names:
        for col in df.columns:
            if col.lower() == name.lower():
                return col
    return None


def load_tabular_file(path: str) -> pd.DataFrame:
    """Load CSV or Excel file into a DataFrame based on file extension.

    Supports .csv, .xlsx, .xls. Raises ValueError for unsupported types.
    """
    ext = os.path.splitext(path)[1].lower()
    if ext == ".csv":
        return pd.read_csv(path)
    if ext in (".xlsx", ".xls"):
        # openpyxl for .xlsx; xlrd no longer supports xls by default, but pandas may use openpyxl/odfpy depending on install
        return pd.read_excel(path)
    raise ValueError(f"Unsupported file type: {ext}")


def parse_trades_from_trade_history(df: pd.DataFrame) -> List[Dict]:
    """Parse trades directly from trade history data (with Realized Profit column)"""
    trades = []

    print("🔍 Parsing trades directly from trade history data...")
    print("Available columns:", df.columns.tolist())

    # Find columns
    date_col = find_column(df, ["Date(UTC)", "Date", "date", "timestamp", "Timestamp"])
    symbol_col = find_column(df, ["Symbol", "symbol", "Pair", "pair"])
    side_col = find_column(df, ["Side", "side", "Type", "type"])
    price_col = find_column(df, ["Price", "price", "Trading Price", "trading_price", "AvgTrading Price"])
    quantity_col = find_column(df, ["Quantity", "quantity", "Amount", "amount", "Order Amount", "Filled"])
    realized_profit_col = find_column(df, ["Realized Profit", "realized_profit", "PnL", "pnl"])

    print(f"Found columns - Date: {date_col}, Symbol: {symbol_col}, Side: {side_col}")
    print(f"Price: {price_col}, Quantity: {quantity_col}, Realized Profit: {realized_profit_col}")

    # Group by symbol and process trades
    symbol_data = {}
    for _, row in df.iterrows():
        try:
            symbol = str(row.get(symbol_col, "")).replace(".P", "") if symbol_col else ""
            if not symbol or symbol == "nan":
                continue

            if symbol not in symbol_data:
                symbol_data[symbol] = []

            symbol_data[symbol].append(row)
        except Exception as e:
            print(f"Error processing row: {e}")
            continue

    # Process each symbol to reconstruct trades
    for symbol, rows in symbol_data.items():
        print(f"\n🔍 Processing {symbol} with {len(rows)} records...")

        # Sort by timestamp
        rows.sort(key=lambda x: pd.to_datetime(x[date_col]) if date_col else 0)

        # Track positions and find completed trades
        position = None

        for row in rows:
            try:
                timestamp = pd.to_datetime(row[date_col], utc=True)
                side = str(row.get(side_col, "")).upper() if side_col else ""
                price = float(row.get(price_col, 0)) if price_col and not pd.isna(row.get(price_col)) else 0
                quantity = (
                    float(row.get(quantity_col, 0))
                    if quantity_col and not pd.isna(row.get(quantity_col))
                    else 0
                )
                realized_profit = (
                    float(row.get(realized_profit_col, 0))
                    if realized_profit_col and not pd.isna(row.get(realized_profit_col))
                    else 0
                )

                if price == 0 or quantity == 0:
                    continue

                # Only process closing trades (those with non-zero realized profit)
                if realized_profit != 0:
                    # This is a closing trade - create a trade record
                    if position is not None:
                        trade = {
                            "symbol": symbol,
                            "entry_price": position["avg_entry_price"],
                            "exit_price": price,
                            "entry_time": position["entry_time"],
                            "exit_time": timestamp,
                            "position_size": position["total_quantity"],
                            "pnl": realized_profit,  # Use the actual realized profit
                            "type": position["side"],
                            "entry_orders": position["entry_orders"],
                            "exit_order": {
                                "timestamp": timestamp,
                                "side": side,
                                "price": price,
                                "quantity": quantity,
                                "realized_profit": realized_profit,
                            },
                            "status": "Closed",
                            "avg_entry_price": position["avg_entry_price"],
                        }

                        trades.append(trade)
                        print(f"✅ Created trade: {symbol} {position['side']} - PnL: {realized_profit:.2f}")

                        # Reset position
                        position = None
                    else:
                        print(
                            f"⚠️  Found closing trade without open position: {symbol} {side} PnL: {realized_profit:.2f}"
                        )

                # Track opening positions
                elif side == "BUY":
                    if position is None or position["side"] == "LONG":
                        # Start or add to LONG position
                        if position is None:
                            position = {
                                "symbol": symbol,
                                "side": "LONG",
                                "entry_orders": [],
                                "entry_time": timestamp,
                                "total_quantity": 0,
                                "total_cost": 0,
                                "avg_entry_price": 0,
                            }

                        position["entry_orders"].append(
                            {
                                "timestamp": timestamp,
                                "side": side,
                                "price": price,
                                "quantity": quantity,
                                "amount": price * quantity,
                            }
                        )
                        position["total_quantity"] += quantity
                        position["total_cost"] += price * quantity
                        position["avg_entry_price"] = position["total_cost"] / position["total_quantity"]

                    elif position["side"] == "SHORT":
                        # Close SHORT position
                        trade = {
                            "symbol": symbol,
                            "entry_price": position["avg_entry_price"],
                            "exit_price": price,
                            "entry_time": position["entry_time"],
                            "exit_time": timestamp,
                            "position_size": position["total_quantity"],
                            "pnl": 0.0,  # Will be updated when we find the realized profit
                            "type": position["side"],
                            "entry_orders": position["entry_orders"],
                            "exit_order": {
                                "timestamp": timestamp,
                                "side": side,
                                "price": price,
                                "quantity": quantity,
                                "amount": price * quantity,
                            },
                            "status": "Closed",
                            "avg_entry_price": position["avg_entry_price"],
                        }
                        trades.append(trade)
                        position = None

                elif side == "SELL":
                    if position is None or position["side"] == "SHORT":
                        # Start or add to SHORT position
                        if position is None:
                            position = {
                                "symbol": symbol,
                                "side": "SHORT",
                                "entry_orders": [],
                                "entry_time": timestamp,
                                "total_quantity": 0,
                                "total_cost": 0,
                                "avg_entry_price": 0,
                            }

                        position["entry_orders"].append(
                            {
                                "timestamp": timestamp,
                                "side": side,
                                "price": price,
                                "quantity": quantity,
                                "amount": price * quantity,
                            }
                        )
                        position["total_quantity"] += quantity
                        position["total_cost"] += price * quantity
                        position["avg_entry_price"] = position["total_cost"] / position["total_quantity"]

                    elif position["side"] == "LONG":
                        # Close LONG position
                        trade = {
                            "symbol": symbol,
                            "entry_price": position["avg_entry_price"],
                            "exit_price": price,
                            "entry_time": position["entry_time"],
                            "exit_time": timestamp,
                            "position_size": position["total_quantity"],
                            "pnl": 0.0,  # Will be updated when we find the realized profit
                            "type": position["side"],
                            "entry_orders": position["entry_orders"],
                            "exit_order": {
                                "timestamp": timestamp,
                                "side": side,
                                "price": price,
                                "quantity": quantity,
                                "amount": price * quantity,
                            },
                            "status": "Closed",
                            "avg_entry_price": position["avg_entry_price"],
                        }
                        trades.append(trade)
                        position = None

            except Exception as e:
                print(f"Error processing trade row: {e}")
                continue

    print(f"\n✅ Parsed {len(trades)} trades directly from trade history")
    return trades


def parse_order_history(df: pd.DataFrame) -> List[Dict]:
    """Parse order history from Excel/CSV with proper timestamp handling"""
    orders = []

    print("Available columns:", df.columns.tolist())
    print("First few rows:")
    print(df.head())

    # Find columns based on order history structure
    date_col = find_column(df, ["Date(UTC)", "Date", "date", "timestamp", "Timestamp"])
    symbol_col = find_column(df, ["Symbol", "symbol", "Pair", "pair"])
    side_col = find_column(df, ["Side", "side", "Type", "type"])
    price_col = find_column(df, ["Price", "price", "Trading Price", "trading_price", "AvgTrading Price"])
    quantity_col = find_column(df, ["Quantity", "quantity", "Amount", "amount", "Order Amount", "Filled"])
    fee_col = find_column(df, ["Fee", "fee"])
    realized_profit_col = find_column(df, ["Realized Profit", "realized_profit", "PnL", "pnl"])
    status_col = find_column(df, ["status", "Status"])

    print(f"Found columns - Date: {date_col}, Symbol: {symbol_col}, Side: {side_col}")
    print(f"Price: {price_col}, Quantity: {quantity_col}, Status: {status_col}")

    for _, row in df.iterrows():
        try:
            # Skip rows with NaN values in key columns
            if pd.isna(row.get(date_col)) or pd.isna(row.get(symbol_col)):
                continue

            # Parse timestamp
            date_str = str(row.get(date_col, "")) if date_col else ""
            if not date_str or date_str == "nan" or date_str == "NaN":
                continue

            # Parse datetime
            try:
                timestamp = pd.to_datetime(date_str, utc=True)
            except (TypeError, ValueError):
                continue

            # Extract symbol and remove .P suffix if present
            symbol = str(row.get(symbol_col, "")).replace(".P", "") if symbol_col else ""
            if not symbol or symbol == "nan" or symbol == "NaN":
                continue

            # Parse order details
            side = str(row.get(side_col, "")).upper() if side_col else ""
            if side not in ["BUY", "SELL"]:
                continue

            # Try different price columns
            price = 0
            if price_col and not pd.isna(row.get(price_col)):
                try:
                    price = float(row.get(price_col, 0))
                except (TypeError, ValueError):
                    pass

            # Try different quantity columns
            quantity = 0
            if quantity_col and not pd.isna(row.get(quantity_col)):
                try:
                    quantity = float(row.get(quantity_col, 0))
                except (TypeError, ValueError):
                    pass

            # Check status - only process FILLED orders
            status = str(row.get(status_col, "")).upper() if status_col else ""
            if status and status not in ["FILLED", ""]:
                continue

            fee = float(row.get(fee_col, 0)) if fee_col and not pd.isna(row.get(fee_col)) else 0
            realized_profit = (
                float(row.get(realized_profit_col, 0))
                if realized_profit_col and not pd.isna(row.get(realized_profit_col))
                else 0
            )

            # Only process orders with valid price and quantity
            if price <= 0 or quantity <= 0:
                continue

            order = {
                "timestamp": timestamp,
                "symbol": symbol,
                "side": side,
                "price": price,
                "quantity": quantity,
                "fee": fee,
                "realized_profit": realized_profit,
                "amount": price * quantity,
                "status": status,
            }

            orders.append(order)
            print(f"Added order: {symbol} {side} {quantity} @ {price} on {timestamp}")
        except Exception as e:
            print(f"Error parsing order row: {e}")
            continue

    print(f"Total orders parsed: {len(orders)}")
    return orders


def parse_trade_history(df: pd.DataFrame) -> List[Dict]:
    """Parse trade history for validation purposes"""
    trades = []

    print("🔍 Parsing Trade History data...")
    print("Available columns:", df.columns.tolist())

    # Find columns based on trade history structure
    date_col = find_column(df, ["Date(UTC)", "Date", "date", "timestamp", "Timestamp"])
    symbol_col = find_column(df, ["Symbol", "symbol", "Pair", "pair"])
    side_col = find_column(df, ["Side", "side", "Type", "type"])
    price_col = find_column(df, ["Price", "price", "Trading Price", "trading_price"])
    quantity_col = find_column(df, ["Quantity", "quantity", "Amount", "amount"])
    realized_profit_col = find_column(df, ["Realized Profit", "realized_profit", "PnL", "pnl"])

    print(f"Trade history columns - Date: {date_col}, Symbol: {symbol_col}, Side: {side_col}")
    print(f"Price: {price_col}, Quantity: {quantity_col}, Realized Profit: {realized_profit_col}")

    if not realized_profit_col:
        print("❌ ERROR: No 'Realized Profit' column found in Trade History data!")
        return []

    for _, row in df.iterrows():
        try:
            # Skip rows with NaN values
            if pd.isna(row.get(date_col)) or pd.isna(row.get(symbol_col)):
                continue

            date_str = str(row.get(date_col, "")) if date_col else ""
            if not date_str or date_str == "nan" or date_str == "NaN":
                continue

            timestamp = pd.to_datetime(date_str, utc=True)
            symbol = str(row.get(symbol_col, "")).replace(".P", "") if symbol_col else ""

            if not symbol or symbol == "nan" or symbol == "NaN":
                continue

            side = str(row.get(side_col, "")).upper() if side_col else ""
            price = float(row.get(price_col, 0)) if price_col and not pd.isna(row.get(price_col)) else 0
            quantity = (
                float(row.get(quantity_col, 0)) if quantity_col and not pd.isna(row.get(quantity_col)) else 0
            )
            realized_profit = (
                float(row.get(realized_profit_col, 0))
                if realized_profit_col and not pd.isna(row.get(realized_profit_col))
                else 0
            )

            if price == 0 or quantity == 0:
                continue

            trade = {
                "timestamp": timestamp,
                "symbol": symbol,
                "side": side,
                "price": price,
                "quantity": quantity,
                "realized_profit": realized_profit,
            }

            trades.append(trade)
            if realized_profit != 0:  # Only print non-zero PnL for clarity
                print(
                    f"Added trade history: {symbol} {side} {quantity} @ {price} on {timestamp} - PnL: {realized_profit:.2f}"
                )

        except Exception as e:
            print(f"Error parsing trade row: {e}")
            continue

    print(f"✅ Total trade history records parsed: {len(trades)}")
    non_zero_pnl = [t for t in trades if t["realized_profit"] != 0]
    print(f"📊 Records with non-zero PnL: {len(non_zero_pnl)}")
    return trades


def reconstruct_trades_from_orders(order_history: List[Dict]) -> List[Dict]:
    """Reconstruct complete trades from order history with average entry tracking"""
    trades = []

    print(f"Reconstructing trades from {len(order_history)} orders...")

    # Group orders by symbol
    symbol_orders = {}
    for order in order_history:
        symbol = order["symbol"]
        if symbol not in symbol_orders:
            symbol_orders[symbol] = []
        symbol_orders[symbol].append(order)

    print(f"Found {len(symbol_orders)} symbols: {list(symbol_orders.keys())}")

    # Process each symbol
    for symbol, orders in symbol_orders.items():
        print(f"\n🔍 Processing {symbol} with {len(orders)} orders...")

        # Sort orders chronologically
        orders.sort(key=lambda x: x["timestamp"])

        # Track positions and reconstruct trades
        position = None

        for i, order in enumerate(orders):
            print(
                f"  Order {i + 1}: {order['side']} {order['quantity']} @ {order['price']} on {order['timestamp']}"
            )

            if order["side"] == "BUY":
                if position is None:
                    # Start new long position
                    position = {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_orders": [order],
                        "entry_time": order["timestamp"],
                        "total_quantity": order["quantity"],
                        "total_cost": order["amount"],
                        "avg_entry_price": order["price"],
                    }
                    print("    Started new LONG position")
                elif position["side"] == "LONG":
                    # Add to existing LONG position
                    position["entry_orders"].append(order)
                    position["total_quantity"] += order["quantity"]
                    position["total_cost"] += order["amount"]
                    position["avg_entry_price"] = position["total_cost"] / position["total_quantity"]
                    print(f"    Added to position. New avg: {position['avg_entry_price']:.4f}")
                elif position["side"] == "SHORT":
                    # Close SHORT position with BUY
                    trade = {
                        "symbol": symbol,
                        "entry_price": position["avg_entry_price"],
                        "exit_price": order["price"],
                        "entry_time": position["entry_time"],
                        "exit_time": order["timestamp"],
                        "position_size": position["total_quantity"],
                        "pnl": 0.0,  # Will be corrected by trade history validation
                        "type": position["side"],
                        "entry_orders": position["entry_orders"],
                        "exit_order": order,
                        "status": "Closed",
                        "avg_entry_price": position["avg_entry_price"],
                    }

                    trades.append(trade)
                    print(
                        f"    Closed SHORT position: Entry {position['avg_entry_price']:.4f} -> Exit {order['price']:.4f}, PnL: Will be corrected from trade history"
                    )
                    position = None

            elif order["side"] == "SELL":
                if position is not None:
                    if position["side"] == "LONG":
                        # Close LONG position with SELL
                        trade = {
                            "symbol": symbol,
                            "entry_price": position["avg_entry_price"],
                            "exit_price": order["price"],
                            "entry_time": position["entry_time"],
                            "exit_time": order["timestamp"],
                            "position_size": position["total_quantity"],
                            "pnl": 0.0,  # Will be corrected by trade history validation
                            "type": position["side"],
                            "entry_orders": position["entry_orders"],
                            "exit_order": order,
                            "status": "Closed",
                            "avg_entry_price": position["avg_entry_price"],
                        }

                        trades.append(trade)
                        print(
                            f"    Closed LONG position: Entry {position['avg_entry_price']:.4f} -> Exit {order['price']:.4f}, PnL: Will be corrected from trade history"
                        )
                        position = None
                    elif position["side"] == "SHORT":
                        # Add to existing SHORT position
                        position["entry_orders"].append(order)
                        position["total_quantity"] += order["quantity"]
                        position["total_cost"] += order["amount"]
                        position["avg_entry_price"] = position["total_cost"] / position["total_quantity"]
                        print(f"    Added to SHORT position. New avg: {position['avg_entry_price']:.4f}")
                else:
                    # SELL order without open position - start SHORT position
                    position = {
                        "symbol": symbol,
                        "side": "SHORT",
                        "entry_orders": [order],
                        "entry_time": order["timestamp"],
                        "total_quantity": order["quantity"],
                        "total_cost": order["amount"],
                        "avg_entry_price": order["price"],
                    }
                    print("    Started new SHORT position")

    print(f"\nReconstructed {len(trades)} trades total")
    return trades


def validate_trades_with_history(trades: List[Dict], trade_history: List[Dict]):
    """Validate and correct reconstructed trades with trade history data"""
    print(f"Validating {len(trades)} reconstructed trades with {len(trade_history)} trade history records")

    # Create a lookup dictionary for faster matching
    trade_history_lookup = {}
    for hist_trade in trade_history:
        symbol = hist_trade["symbol"]
        if symbol not in trade_history_lookup:
            trade_history_lookup[symbol] = []
        trade_history_lookup[symbol].append(hist_trade)

    # Use trade history data to correct PnL values
    corrected_count = 0
    for trade in trades:
        symbol = trade["symbol"]
        symbol_trades = trade_history_lookup.get(symbol, [])

        if symbol_trades:
            print(f"\n🔍 Looking for matches for {symbol} trade ending at {trade['exit_time']}")
            print(f"   Available trade history records: {len(symbol_trades)}")

            # Find matching trade by timestamp proximity with more flexible matching
            best_match = None
            min_time_diff = float("inf")

            for hist_trade in symbol_trades:
                time_diff = abs((trade["exit_time"] - hist_trade["timestamp"]).total_seconds())
                print(
                    f"   Checking: {hist_trade['timestamp']} (diff: {time_diff:.0f}s, PnL: {hist_trade['realized_profit']:.2f})"
                )

                # Increased tolerance to 7 days (604800 seconds) for better matching
                if time_diff < min_time_diff and time_diff < 604800:  # 7 days tolerance
                    min_time_diff = time_diff
                    best_match = hist_trade

            if best_match:
                # Use the realized profit from trade history (this is the correct PnL)
                old_pnl = trade["pnl"]
                trade["pnl"] = best_match["realized_profit"]
                trade["validated"] = True
                corrected_count += 1
                print(
                    f"✅ Corrected PnL for {symbol}: {old_pnl:.2f} -> {trade['pnl']:.2f} (from trade history, time diff: {min_time_diff:.0f}s)"
                )
            else:
                trade["validated"] = False
                print(
                    f"⚠️  No matching trade history found for {symbol} at {trade['exit_time']} (tried {len(symbol_trades)} records)"
                )
        else:
            trade["validated"] = False
            print(f"⚠️  No trade history records found for symbol {symbol}")

    print(f"\n📊 Summary: Corrected PnL for {corrected_count}/{len(trades)} trades using Trade History data")


def analyze_trades(trades: List[Dict]):
    """Calculate enhanced trade analysis with multi-level SL/TP tracking and dynamic risk/reward"""
    for trade in trades:
        entry_price = trade["entry_price"]
        exit_price = trade["exit_price"]
        pnl = trade["pnl"]
        trade_type = trade["type"]

        # Initialize multi-level SL/TP tracking
        sl_levels = []
        tp_levels = []

        # Determine what was hit based on PnL
        if pnl < 0:
            # Negative PnL = Hit Stop Loss, TP is missing
            sl_hit = True
            tp_hit = False
            primary_sl = exit_price  # Actual exit price is the final SL

            # Add primary SL level
            sl_levels.append(
                {"price": primary_sl, "level": "Primary", "hit": True, "timestamp": trade["exit_time"]}
            )

            if trade_type == "LONG":
                # For LONG: SL below entry, project TP above
                risk_distance = entry_price - primary_sl
                # Dynamic R/R based on actual risk
                reward_distance = risk_distance * 2  # Default 1:2 ratio
                projected_tp = entry_price + reward_distance
            else:
                # For SHORT: SL above entry, project TP below
                risk_distance = primary_sl - entry_price
                reward_distance = risk_distance * 2  # Default 1:2 ratio
                projected_tp = entry_price - reward_distance

            # Add projected TP level
            tp_levels.append({"price": projected_tp, "level": "Projected", "hit": False, "timestamp": None})

        else:
            # Positive PnL = Hit Take Profit, SL is missing
            sl_hit = False
            tp_hit = True
            primary_tp = exit_price  # Actual exit price is the final TP

            # Add primary TP level
            tp_levels.append(
                {"price": primary_tp, "level": "Primary", "hit": True, "timestamp": trade["exit_time"]}
            )

            if trade_type == "LONG":
                # For LONG: TP above entry, project SL below
                reward_distance = primary_tp - entry_price
                risk_distance = reward_distance / 2  # Default 1:2 ratio
                projected_sl = entry_price - risk_distance
            else:
                # For SHORT: TP below entry, project SL above
                reward_distance = entry_price - primary_tp
                risk_distance = reward_distance / 2  # Default 1:2 ratio
                projected_sl = entry_price + risk_distance

            # Add projected SL level
            sl_levels.append({"price": projected_sl, "level": "Projected", "hit": False, "timestamp": None})

        # Calculate dynamic risk/reward ratio
        if sl_levels and tp_levels:
            primary_sl_price = sl_levels[0]["price"]
            primary_tp_price = tp_levels[0]["price"]

            if trade_type == "LONG":
                risk_distance = entry_price - primary_sl_price
                reward_distance = primary_tp_price - entry_price
            else:
                risk_distance = primary_sl_price - entry_price
                reward_distance = entry_price - primary_tp_price

            rr_ratio = reward_distance / risk_distance if risk_distance > 0 else 0
        else:
            rr_ratio = 0
            risk_distance = 0
            reward_distance = 0

        # Track average entry price changes
        avg_entry_changes = []
        if "entry_orders" in trade and len(trade["entry_orders"]) > 1:
            for i, order in enumerate(trade["entry_orders"]):
                if i == 0:
                    continue  # Skip first entry

                # Calculate running average up to this point
                running_quantity = sum(o["quantity"] for o in trade["entry_orders"][: i + 1])
                running_cost = sum(o["amount"] for o in trade["entry_orders"][: i + 1])
                running_avg = running_cost / running_quantity

                avg_entry_changes.append(
                    {
                        "timestamp": order["timestamp"],
                        "new_avg_price": running_avg,
                        "quantity_added": order["quantity"],
                        "level": f"Entry {i + 1}",
                    }
                )

        # Update trade with enhanced analysis
        trade.update(
            {
                "sl_levels": sl_levels,
                "tp_levels": tp_levels,
                "sl_hit": sl_hit,
                "tp_hit": tp_hit,
                "rr_ratio": rr_ratio,
                "risk_distance": risk_distance,
                "reward_distance": reward_distance,
                "avg_entry_changes": avg_entry_changes,
                "primary_sl": sl_levels[0]["price"] if sl_levels else None,
                "primary_tp": tp_levels[0]["price"] if tp_levels else None,
            }
        )


def drop_timezones(df: pd.DataFrame) -> pd.DataFrame:
    """Excel cannot store timezone-aware datetimes. Times stay in UTC."""
    for column in df.columns:
        if isinstance(df[column].dtype, pd.DatetimeTZDtype):
            df[column] = df[column].dt.tz_localize(None)
    return df
