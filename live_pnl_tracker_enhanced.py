#!/usr/bin/env python3
"""
Minimal Live P&L Tracker (legacy DB path)
- Reads positions table (legacy schema: positions + events)
- Calculates unrealized P&L using Binance mark price (premiumIndex)
- Updates every 5 seconds
"""

import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import requests
import time
from datetime import datetime
from typing import Dict, List

DB_PATH = "trading.db"

class MinimalLivePNLTracker:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Live P&L Tracker")
        self.root.geometry("1000x600")

        self.is_tracking = False
        self.tracking_job = None

        self._build_ui()
        self.refresh_now()
        self.start_tracking()

    def _build_ui(self) -> None:
        title = tk.Label(self.root, text="Live P&L Tracker (Legacy)", font=("Arial", 16, "bold"))
        title.pack(pady=8)

        controls = tk.Frame(self.root)
        controls.pack(fill="x", padx=10, pady=5)

        self.start_btn = tk.Button(controls, text="Start Tracking", bg="green", fg="white", command=self.start_tracking)
        self.start_btn.pack(side="left", padx=4)

        self.stop_btn = tk.Button(controls, text="Stop Tracking", bg="red", fg="white", state="disabled", command=self.stop_tracking)
        self.stop_btn.pack(side="left", padx=4)

        self.refresh_btn = tk.Button(controls, text="Refresh Now", bg="blue", fg="white", command=self.refresh_now)
        self.refresh_btn.pack(side="left", padx=4)

        self.status_label = tk.Label(controls, text="Tracking stopped", fg="red")
        self.status_label.pack(side="left", padx=12)

        columns = ("Symbol", "Type", "Status", "Entry", "Qty", "Mark", "Unrealized", "Time")
        self.tree = ttk.Treeview(self.root, columns=columns, show="headings", height=18)
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=110, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=10, pady=8)

        self.summary = tk.Label(self.root, text="", font=("Arial", 12, "bold"))
        self.summary.pack(pady=4)

    def start_tracking(self) -> None:
        if self.is_tracking:
            return
        self.is_tracking = True
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status_label.config(text="Tracking active", fg="green")
        self._schedule()

    def stop_tracking(self) -> None:
        self.is_tracking = False
        if self.tracking_job is not None:
            try:
                self.root.after_cancel(self.tracking_job)
            except Exception:
                pass
            self.tracking_job = None
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.status_label.config(text="Tracking stopped", fg="red")

    def _schedule(self) -> None:
        if not self.is_tracking:
            return
        try:
            self.refresh_now()
        finally:
            self.tracking_job = self.root.after(5000, self._schedule)

    def refresh_now(self) -> None:
        try:
            positions = self._read_legacy_open_positions()
            positions = self._consolidate(positions)
            for item in self.tree.get_children():
                self.tree.delete(item)
            total_unreal = 0.0
            shown = 0
            for p in positions:
                symbol = p["symbol"]
                mark = self._get_mark_price(symbol)
                if mark <= 0:
                    continue
                unreal = self._calc_unrealized(p, mark)
                total_unreal += unreal
                self.tree.insert("", "end", values=(
                    symbol,
                    p["type"],
                    p["status"],
                    f"{p['entry']:.6f}",
                    f"{p['qty']:.6f}",
                    f"{mark:.6f}",
                    f"{unreal:.6f}",
                    datetime.now().strftime("%H:%M:%S"),
                ))
                shown += 1
            self.summary.config(text=f"Positions: {shown} | Total Unrealized: {total_unreal:.6f} USDT")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to refresh: {e}")

    def _read_legacy_open_positions(self) -> List[Dict]:
        rows: List[Dict] = []
        try:
            with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT symbol, side, entry_price, remaining_quantity, status
                    FROM positions
                    WHERE status IN ('OPEN','PARTIAL') AND (remaining_quantity IS NULL OR remaining_quantity > 0)
                    """
                )
                for sym, side, entry, rem_qty, status in cur.fetchall():
                    rows.append({
                        "symbol": sym,
                        "type": "LONG" if side == "BUY" else "SHORT",
                        "status": status,
                        "entry": float(entry or 0.0),
                        "qty": float(rem_qty or 0.0),
                    })
        except Exception:
            # If legacy missing, try enhanced minimal fallback
            try:
                with sqlite3.connect(DB_PATH, timeout=5.0) as conn:
                    cur = conn.cursor()
                    cur.execute(
                        """
                        SELECT symbol, position_type, entry_price, remaining_quantity, status
                        FROM positions
                        WHERE status IN ('OPEN','PARTIAL')
                        """
                    )
                    for sym, ptype, entry, rem_qty, status in cur.fetchall():
                        rows.append({
                            "symbol": sym,
                            "type": ptype,
                            "status": status,
                            "entry": float(entry or 0.0),
                            "qty": float(rem_qty or 0.0),
                        })
            except Exception:
                pass
        return rows

    def _consolidate(self, positions: List[Dict]) -> List[Dict]:
        merged: Dict[tuple, Dict] = {}
        for p in positions:
            key = (p["symbol"], p["type"])
            if key not in merged:
                merged[key] = dict(p)
            else:
                a = merged[key]
                total_qty = a["qty"] + p["qty"]
                if total_qty > 0:
                    a["entry"] = (a["entry"] * a["qty"] + p["entry"] * p["qty"]) / total_qty
                a["qty"] = total_qty
                if p.get("status") == "PARTIAL":
                    a["status"] = "PARTIAL"
        return list(merged.values())

    def _get_mark_price(self, symbol: str) -> float:
        try:
            r = requests.get(f"https://fapi.binance.com/fapi/v1/premiumIndex?symbol={symbol}", timeout=5)
            if r.status_code == 200:
                j = r.json()
                if "markPrice" in j:
                    return float(j["markPrice"])
        except Exception:
            pass
        try:
            r = requests.get(f"https://fapi.binance.com/fapi/v1/ticker/price?symbol={symbol}", timeout=5)
            if r.status_code == 200:
                return float(r.json()["price"])
        except Exception:
            pass
        return 0.0

    def _calc_unrealized(self, p: Dict, mark: float) -> float:
        if p["type"] == "LONG":
            return (mark - p["entry"]) * p["qty"]
        return (p["entry"] - mark) * p["qty"]

    def run(self) -> None:
        self.root.mainloop()

if __name__ == "__main__":
    app = MinimalLivePNLTracker()
    app.run()
