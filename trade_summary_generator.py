#!/usr/bin/env python3
"""
Trade Summary Generator (minimal, safe)
- Provides a stubbed summary generator to avoid blocking UI startup
- Stores summary to an isolated table with WAL + timeouts
"""

import logging
import sqlite3
from typing import Dict, List, Optional

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("trade-summary")


class TradeSummaryGenerator:
    def __init__(self, db_file: str = "trading.db"):
        self.db_file = db_file
        self._init_db_with_retry()

    def _connect(self):
        conn = sqlite3.connect(self.db_file, timeout=10.0, isolation_level=None)
        cur = conn.cursor()
        try:
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute("PRAGMA busy_timeout=10000")
        except Exception:
            pass
        return conn, cur

    def _init_db_with_retry(self):
        import time as _t

        attempts = 0
        while attempts < 5:
            try:
                conn, cur = self._connect()
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS trade_summary (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        total_trades INTEGER NOT NULL,
                        total_profit REAL NOT NULL,
                        win_rate REAL NOT NULL,
                        total_wins INTEGER NOT NULL,
                        total_losses INTEGER NOT NULL,
                        avg_win REAL NOT NULL,
                        avg_loss REAL NOT NULL,
                        risk_reward_ratio REAL NOT NULL,
                        max_drawdown REAL NOT NULL,
                        best_trade REAL NOT NULL,
                        worst_trade REAL NOT NULL,
                        profit_factor REAL NOT NULL,
                        recovery_factor REAL NOT NULL,
                        summary_text TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                conn.commit()
                conn.close()
                log.info("✅ Trade summary database ready")
                return
            except sqlite3.OperationalError as e:
                if "locked" in str(e).lower() or "busy" in str(e).lower():
                    attempts += 1
                    _t.sleep(0.5 * attempts)
                    continue
                else:
                    log.error(f"❌ DB init error: {e}")
                    try:
                        conn.close()
                    except Exception:
                        pass
                    return
            except Exception as e:
                log.error(f"❌ DB init error: {e}")
                try:
                    conn.close()
                except Exception:
                    pass
                return

    def analyze_trades(self, trades: List[Dict]) -> Dict:
        total_trades = len(trades) if trades else 0
        total_profit = sum(t.get("pnl", 0) for t in trades) if trades else 0.0
        wins = [t for t in (trades or []) if t.get("pnl", 0) > 0]
        losses = [t for t in (trades or []) if t.get("pnl", 0) < 0]
        total_wins = len(wins)
        total_losses = len(losses)
        win_rate = (total_wins / total_trades * 100.0) if total_trades else 0.0
        avg_win = (sum(t.get("pnl", 0) for t in wins) / len(wins)) if wins else 0.0
        avg_loss = (sum(t.get("pnl", 0) for t in losses) / len(losses)) if losses else 0.0
        risk_reward_ratio = abs(avg_win / avg_loss) if avg_loss != 0 else 0.0
        best_trade = max((t.get("pnl", 0) for t in trades), default=0.0)
        worst_trade = min((t.get("pnl", 0) for t in trades), default=0.0)
        max_drawdown = self._calc_drawdown(trades or [])
        profit_factor = (
            (sum(t.get("pnl", 0) for t in wins) / abs(sum(t.get("pnl", 0) for t in losses)))
            if losses
            else 0.0
        )
        recovery_factor = (total_profit / abs(max_drawdown)) if max_drawdown != 0 else 0.0
        return {
            "total_trades": total_trades,
            "total_profit": round(total_profit, 6),
            "win_rate": round(win_rate, 2),
            "total_wins": total_wins,
            "total_losses": total_losses,
            "avg_win": round(avg_win, 6),
            "avg_loss": round(avg_loss, 6),
            "risk_reward_ratio": round(risk_reward_ratio, 2),
            "max_drawdown": round(max_drawdown, 6),
            "best_trade": round(best_trade, 6),
            "worst_trade": round(worst_trade, 6),
            "profit_factor": round(profit_factor, 2),
            "recovery_factor": round(recovery_factor, 2),
        }

    def _calc_drawdown(self, trades: List[Dict]) -> float:
        cum = 0.0
        peak = 0.0
        mdd = 0.0
        for t in trades:
            cum += t.get("pnl", 0.0)
            if cum > peak:
                peak = cum
            dd = peak - cum
            if dd > mdd:
                mdd = dd
        return mdd

    def generate_summary_text(self, m: Dict) -> str:
        return (
            f"Trading Performance Summary:\n"
            f"• Total Trades: {m['total_trades']}\n"
            f"• Total Profit: {m['total_profit']} USDT\n"
            f"• Win Rate: {m['win_rate']}%\n"
            f"• Winning Trades: {m['total_wins']}\n"
            f"• Losing Trades: {m['total_losses']}\n"
            f"• Average Win: {m['avg_win']} USDT\n"
            f"• Average Loss: {m['avg_loss']} USDT\n"
            f"• Risk:Reward Ratio: {m['risk_reward_ratio']}\n"
            f"• Max Drawdown: {m['max_drawdown']} USDT\n"
            f"• Best Trade: {m['best_trade']} USDT\n"
            f"• Worst Trade: {m['worst_trade']} USDT\n"
            f"• Profit Factor: {m['profit_factor']}\n"
            f"• Recovery Factor: {m['recovery_factor']}"
        )

    def store_summary(self, session_id: str, metrics: Dict, summary_text: str) -> None:
        try:
            conn, cur = self._connect()
            cur.execute("DELETE FROM trade_summary WHERE session_id = ?", (session_id,))
            cur.execute(
                """
                INSERT INTO trade_summary (
                    session_id, total_trades, total_profit, win_rate, total_wins, total_losses,
                    avg_win, avg_loss, risk_reward_ratio, max_drawdown, best_trade, worst_trade,
                    profit_factor, recovery_factor, summary_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    metrics["total_trades"],
                    metrics["total_profit"],
                    metrics["win_rate"],
                    metrics["total_wins"],
                    metrics["total_losses"],
                    metrics["avg_win"],
                    metrics["avg_loss"],
                    metrics["risk_reward_ratio"],
                    metrics["max_drawdown"],
                    metrics["best_trade"],
                    metrics["worst_trade"],
                    metrics["profit_factor"],
                    metrics["recovery_factor"],
                    summary_text,
                ),
            )
            conn.commit()
            conn.close()
            log.info(f"✅ Trade summary stored for session: {session_id}")
        except Exception as e:
            log.error(f"❌ Failed to store summary: {e}")

    def get_summary(self, session_id: str) -> Optional[Dict]:
        try:
            conn, cur = self._connect()
            cur.execute(
                """
                SELECT * FROM trade_summary WHERE session_id = ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (session_id,),
            )
            row = cur.fetchone()
            conn.close()
            if not row:
                return None
            return {
                "id": row[0],
                "session_id": row[1],
                "total_trades": row[2],
                "total_profit": row[3],
                "win_rate": row[4],
                "total_wins": row[5],
                "total_losses": row[6],
                "avg_win": row[7],
                "avg_loss": row[8],
                "risk_reward_ratio": row[9],
                "max_drawdown": row[10],
                "best_trade": row[11],
                "worst_trade": row[12],
                "profit_factor": row[13],
                "recovery_factor": row[14],
                "summary_text": row[15],
                "created_at": row[16],
            }
        except Exception as e:
            log.error(f"❌ Failed to retrieve summary: {e}")
            return None

    def generate_summary_from_trades(self, trades: List[Dict], session_id: str = "default"):
        metrics = self.analyze_trades(trades)
        text = self.generate_summary_text(metrics)
        self.store_summary(session_id, metrics, text)
        return metrics, text
