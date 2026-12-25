#!/usr/bin/env python3
"""
Live P&L Tracker for Real-Time Trading System
- Fetches current prices from Binance public API
- Calculates live P&L for open positions
- Displays real-time profit/loss status
"""

import logging
import sqlite3
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk
from typing import Dict, List

import requests

# Setup logging
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("live-pnl-tracker")


class LivePnLTracker:
    def __init__(self):
        self.db_file = "trading.db"
        self.binance_api = "https://fapi.binance.com/fapi/v1/ticker/price"
        self.running = False
        self.update_interval = 2  # seconds
        self.current_prices = {}

        # Create GUI
        self.root = tk.Tk()
        self.root.title("Live P&L Tracker")
        self.root.geometry("800x600")
        self.setup_gui()

    def setup_gui(self):
        """Setup the GUI interface"""
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Title
        title_label = ttk.Label(main_frame, text="📊 Live P&L Tracker", font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))

        # Control buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=1, column=0, columnspan=2, pady=(0, 10))

        self.start_button = ttk.Button(button_frame, text="🚀 Start Tracking", command=self.start_tracking)
        self.start_button.grid(row=0, column=0, padx=(0, 10))

        self.stop_button = ttk.Button(
            button_frame, text="🛑 Stop Tracking", command=self.stop_tracking, state="disabled"
        )
        self.stop_button.grid(row=0, column=1, padx=(0, 10))

        self.refresh_button = ttk.Button(button_frame, text="🔄 Refresh Now", command=self.refresh_prices)
        self.refresh_button.grid(row=0, column=2)

        # Status label
        self.status_var = tk.StringVar(value="Ready to start tracking")
        status_label = ttk.Label(main_frame, textvariable=self.status_var)
        status_label.grid(row=2, column=0, columnspan=2, pady=(0, 10))

        # Positions treeview
        columns = (
            "Symbol",
            "Side",
            "Entry Price",
            "Quantity",
            "Current Price",
            "P&L",
            "Status",
            "Last Update",
        )
        self.positions_tree = ttk.Treeview(main_frame, columns=columns, show="headings", height=15)

        # Configure columns
        for col in columns:
            self.positions_tree.heading(col, text=col)
            self.positions_tree.column(col, width=100)

        # Scrollbar
        scrollbar = ttk.Scrollbar(main_frame, orient=tk.VERTICAL, command=self.positions_tree.yview)
        self.positions_tree.configure(yscrollcommand=scrollbar.set)

        # Grid layout
        self.positions_tree.grid(row=3, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=3, column=1, sticky=(tk.N, tk.S))

        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(3, weight=1)

    def get_open_positions(self) -> List[Dict]:
        """Get all open positions from database"""
        try:
            with sqlite3.connect(self.db_file) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT id, symbol, side, entry_price, remaining_quantity, status, total_pnl
                    FROM positions
                    WHERE status IN ('OPEN', 'PARTIAL')
                    ORDER BY opened_at DESC
                """)

                positions = []
                for row in cursor.fetchall():
                    positions.append(
                        {
                            "id": row[0],
                            "symbol": row[1],
                            "side": row[2],
                            "entry_price": row[3],
                            "quantity": row[4],
                            "status": row[5],
                            "total_pnl": row[6] or 0,
                        }
                    )

                return positions
        except Exception as e:
            log.error(f"Error getting open positions: {e}")
            return []

    def fetch_current_prices(self) -> Dict[str, float]:
        """Fetch current prices from Binance API"""
        try:
            response = requests.get(self.binance_api, timeout=5)
            response.raise_for_status()

            prices = {}
            for item in response.json():
                symbol = item["symbol"]
                price = float(item["price"])
                prices[symbol] = price

            return prices
        except Exception as e:
            log.error(f"Error fetching prices: {e}")
            return {}

    def calculate_live_pnl(self, position: Dict, current_price: float) -> float:
        """Calculate live P&L for a position"""
        try:
            entry_price = float(position["entry_price"])
            quantity = float(position["quantity"])
            side = position["side"]

            if side == "BUY":
                # Long position: profit when current > entry
                pnl = (current_price - entry_price) * quantity
            else:
                # Short position: profit when current < entry
                pnl = (entry_price - current_price) * quantity

            return pnl
        except Exception as e:
            log.error(f"Error calculating P&L: {e}")
            return 0.0

    def update_positions_display(self):
        """Read positions and fetch prices. Call from the Tk thread."""
        positions = self.get_open_positions()
        self.render_positions(positions, self.fetch_current_prices() if positions else {})

    def render_positions(self, positions: List[Dict], current_prices: Dict[str, float]):
        """Show the positions with their live P&L"""
        try:
            # Clear existing items
            for item in self.positions_tree.get_children():
                self.positions_tree.delete(item)

            if not positions:
                self.positions_tree.insert(
                    "", "end", values=("No open positions", "", "", "", "", "", "", "")
                )
                return

            self.current_prices = current_prices

            # Update each position
            for position in positions:
                symbol = position["symbol"]
                current_price = current_prices.get(symbol)
                if current_price is None:
                    # No price: show that, rather than a P&L computed against zero.
                    self.positions_tree.insert(
                        "",
                        "end",
                        values=(
                            symbol,
                            position["side"],
                            f"{position['entry_price']:.6f}",
                            f"{position['quantity']:.6f}",
                            "n/a",
                            "n/a",
                            "NO PRICE",
                            datetime.now().strftime("%H:%M:%S"),
                        ),
                    )
                    continue
                live_pnl = self.calculate_live_pnl(position, current_price)

                # Determine status color and text
                if live_pnl > 0:
                    pnl_text = f"+{live_pnl:.6f}"
                    status_text = "PROFIT"
                elif live_pnl < 0:
                    pnl_text = f"{live_pnl:.6f}"
                    status_text = "LOSS"
                else:
                    pnl_text = "0.000000"
                    status_text = "BREAKEVEN"

                # Insert into treeview
                self.positions_tree.insert(
                    "",
                    "end",
                    values=(
                        symbol,
                        position["side"],
                        f"{position['entry_price']:.6f}",
                        f"{position['quantity']:.6f}",
                        f"{current_price:.6f}",
                        pnl_text,
                        status_text,
                        datetime.now().strftime("%H:%M:%S"),
                    ),
                )

            # Update status
            self.status_var.set(
                f"Tracking {len(positions)} positions - Last update: {datetime.now().strftime('%H:%M:%S')}"
            )

        except Exception as e:
            log.error(f"Error updating display: {e}")
            self.status_var.set(f"Error: {e}")

    def refresh_prices(self):
        """Manually refresh prices"""
        self.update_positions_display()

    def start_tracking(self):
        """Start the live tracking"""
        self.running = True
        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")

        # Start tracking thread
        self.tracking_thread = threading.Thread(target=self.tracking_loop, daemon=True)
        self.tracking_thread.start()

        self.status_var.set("Live tracking started...")

    def stop_tracking(self):
        """Stop the live tracking"""
        self.running = False
        self.start_button.config(state="normal")
        self.stop_button.config(state="disabled")
        self.status_var.set("Tracking stopped")

    def tracking_loop(self):
        """Fetch in this background thread; draw on the Tk thread."""
        while self.running:
            try:
                positions = self.get_open_positions()
                prices = self.fetch_current_prices() if positions else {}
                self.root.after(0, self.render_positions, positions, prices)
                time.sleep(self.update_interval)
            except Exception as e:
                log.error(f"Error in tracking loop: {e}")
                time.sleep(5)  # Wait before retrying

    def run(self):
        """Run the application"""
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self.stop_tracking()
            self.root.quit()


def main():
    """Main function"""
    try:
        tracker = LivePnLTracker()
        tracker.run()
    except Exception as e:
        log.error(f"Error starting tracker: {e}")
        messagebox.showerror("Error", f"Failed to start Live P&L Tracker: {e}")


if __name__ == "__main__":
    main()
