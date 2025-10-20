import json
import pandas as pd
try:
    import mplfinance as mpf
    MPLFINANCE_AVAILABLE = True
except ImportError:
    print("Warning: mplfinance not available. Chart plotting will be disabled.")
    MPLFINANCE_AVAILABLE = False
    mpf = None
import numpy as np
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import os
import subprocess
import sys
import requests
import time
import threading
import sqlite3
from typing import Dict, List, Tuple, Optional
from dotenv import load_dotenv

# Production configuration
from production_config import is_production, log_error, log_info, monitor_performance, memory_optimizer

# AI Integration imports
from trade_summary_generator import TradeSummaryGenerator
from ai_chat_simple import SimpleAIChat
from gemini_ai_integration import GeminiAIIntegration
from reports import ReportsPage

class EnhancedTradeJournalV2:
    def __init__(self):
        # Initialize production optimizations
        if is_production():
            memory_optimizer.clear_matplotlib_cache()
        
        self.trades = []
        self.order_history = []
        self.symbols = []
        self.current_symbol_index = 0
        self.market_data = {}
        self.current_timeframe = '1h'
        self.root = tk.Tk()
        self.root.title("CO-TRADER - AI-Enhanced Trading Journal")
        self.root.geometry("1500x1000")
        
        # Initialize AI components
        self.summary_generator = TradeSummaryGenerator()
        self.session_id = f"session_{int(time.time())}"

        # Real-time trading process tracking
        self.listener_process = None
        self.ui_process = None

        # Create main interface
        self.create_interface()

        # Ensure environment is loaded (for reading existing keys)
        try:
            load_dotenv()
        except Exception as e:
            log_error("Failed to load environment variables", e)

    def open_key_setup(self):
        """Open a window to set BINANCE API keys and save to .env when confirmed."""
        import os
        from tkinter import Toplevel

        # Prefill from current environment
        current_key = os.getenv("BINANCE_API_KEY", "") or ""
        current_secret = os.getenv("BINANCE_API_SECRET", "") or ""

        win = Toplevel(self.root)
        win.title("🔑 Setup Binance API Keys")
        win.geometry("480x260")
        try:
            win.configure(bg="white")
        except Exception:
            pass
        win.transient(self.root)
        win.grab_set()

        frame = ttk.Frame(win, padding="12")
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="BINANCE API KEY").grid(row=0, column=0, sticky=tk.W, pady=(0,6))
        key_var = tk.StringVar(value=current_key)
        key_entry = ttk.Entry(frame, textvariable=key_var, width=52, show="*")
        key_entry.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E))

        ttk.Label(frame, text="BINANCE SECRET KEY").grid(row=2, column=0, sticky=tk.W, pady=(12,6))
        secret_var = tk.StringVar(value=current_secret)
        secret_entry = ttk.Entry(frame, textvariable=secret_var, width=52, show="*")
        secret_entry.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E))

        status_var = tk.StringVar(value="")
        status_lbl = ttk.Label(frame, textvariable=status_var, foreground="green")
        status_lbl.grid(row=4, column=0, columnspan=2, sticky=tk.W, pady=(10,0))

        def validate_keys(k: str, s: str) -> Optional[str]:
            if not k or not s:
                return "Keys cannot be empty."
            if len(k.strip()) < 16 or len(s.strip()) < 16:
                return "Both keys must be at least 16 characters."
            return None

        def write_env(path: str, updates: Dict[str, str]) -> None:
            # Read existing content if any
            lines = []
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        lines = f.readlines()
                except Exception:
                    lines = []
            else:
                # Create template when file doesn't exist
                lines = [
                    "# CO-TRADER Configuration File\n",
                    "# Add your API keys below\n",
                    "\n",
                    "# Binance API Keys (Required for trading features)\n",
                    "BINANCE_API_KEY=\n",
                    "BINANCE_API_SECRET=\n",
                    "\n",
                    "# Gemini AI API Key (Optional - for AI features)\n",
                    "GEMINI_API_KEY=\n",
                    "\n",
                    "# Advanced Settings (Optional)\n",
                    "# BASE_REST_URL=https://fapi.binance.com\n",
                    "# BASE_WS_URL=wss://fstream.binance.com/ws\n",
                    "\n"
                ]

            keys_to_update = set(updates.keys())
            out_lines = []
            for line in lines:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    out_lines.append(line)
                    continue
                name, sep, value = line.partition("=")
                name = name.strip()
                if name in updates:
                    out_lines.append(f'{name}="{updates[name]}"\n')
                    keys_to_update.discard(name)
                else:
                    out_lines.append(line)
            for name in keys_to_update:
                out_lines.append(f'\n{name}="{updates[name]}"\n')

            with open(path, "w", encoding="utf-8") as f:
                f.writelines(out_lines)

        def on_save():
            k = key_var.get().strip()
            s = secret_var.get().strip()
            err = validate_keys(k, s)
            if err:
                messagebox.showerror("Invalid Keys", err)
                return
            try:
                # Decide .env target path (project root)
                env_path = os.path.join(os.getcwd(), ".env")
                write_env(env_path, {"BINANCE_API_KEY": k, "BINANCE_API_SECRET": s})
                try:
                    load_dotenv(override=True)
                except Exception:
                    pass
                status_var.set("✅ Keys saved. You may need to restart for all features.")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save keys: {e}")

        btn = ttk.Button(frame, text="Setup the keys", command=on_save)
        btn.grid(row=5, column=0, sticky=tk.W, pady=(14,0))

        close_btn = ttk.Button(frame, text="Close", command=win.destroy)
        close_btn.grid(row=5, column=1, sticky=tk.E, pady=(14,0))

    def create_interface(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # File selection section
        file_frame = ttk.LabelFrame(main_frame, text="Data Files", padding="10")
        file_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        try:
            file_frame.columnconfigure(0, weight=1)
            file_frame.columnconfigure(1, weight=0)
            file_frame.columnconfigure(2, weight=0)
        except Exception:
            pass

        # File 1: Trade History (Primary PnL) preferred here
        ttk.Label(file_frame, text="1. Trade History CSV/XLSX (with 'Realized Profit' column) - Primary:").grid(row=0, column=0, sticky=tk.W, pady=5)
        # Key setup button (top-right)
        ttk.Button(file_frame, text="🔑", width=3, command=self.open_key_setup).grid(row=0, column=2, sticky=tk.E)
        self.order_file_path_var = tk.StringVar()
        ttk.Entry(file_frame, textvariable=self.order_file_path_var, width=50).grid(row=1, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Button(file_frame, text="Browse File", command=self.select_order_file).grid(row=1, column=1, padx=5)

        # File 2: Order History (Optional) used for reconstruction/extra context
        ttk.Label(file_frame, text="2. Order History CSV/XLSX (Optional - for reconstruction/validation):").grid(row=2, column=0, sticky=tk.W, pady=(10, 5))
        self.trade_file_path_var = tk.StringVar()
        ttk.Entry(file_frame, textvariable=self.trade_file_path_var, width=50).grid(row=3, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Button(file_frame, text="Browse Order History", command=self.select_trade_file).grid(row=3, column=1, padx=5)

        # Timeframe selection
        timeframe_frame = ttk.LabelFrame(main_frame, text="Chart Settings", padding="10")
        timeframe_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)

        ttk.Label(timeframe_frame, text="Select Timeframe:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.timeframe_var = tk.StringVar(value="1h")
        timeframe_combo = ttk.Combobox(timeframe_frame, textvariable=self.timeframe_var,
                                       values=['1m', '3m', '5m', '15m', '30m', '1h', '2h', '4h', '6h', '8h', '12h', '1d'])
        timeframe_combo.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=5)

        # Symbol selection
        symbol_frame = ttk.LabelFrame(main_frame, text="Symbol Selection", padding="10")
        symbol_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)

        ttk.Label(symbol_frame, text="Current Symbol:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.symbol_var = tk.StringVar(value="No symbol selected")
        ttk.Label(symbol_frame, textvariable=self.symbol_var, font=('Arial', 12, 'bold')).grid(row=0, column=1, sticky=tk.W, padx=(0, 20))

        ttk.Button(symbol_frame, text="◀ Previous", command=self.previous_symbol).grid(row=0, column=2, padx=5)
        ttk.Button(symbol_frame, text="Next ▶", command=self.next_symbol).grid(row=0, column=3, padx=5)

        # Buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, columnspan=2, pady=20)

        ttk.Button(button_frame, text="Load & Analyze Data", command=self.load_and_analyze).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Download Current Symbol Data", command=self.download_current_data).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Generate Chart (Enhanced)", command=self.generate_chart_enhanced).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Export Analysis", command=self.export_analysis).pack(side=tk.LEFT, padx=5)
        
        # AI Integration buttons
        ai_button_frame = ttk.Frame(main_frame)
        ai_button_frame.grid(row=4, column=0, columnspan=2, pady=10)
        
        ttk.Button(ai_button_frame, text="🤖 Ask AI", command=self.open_ai_chat).pack(side=tk.LEFT, padx=5)
        ttk.Button(ai_button_frame, text="📊 Deep Analysis", command=self.open_deep_analysis).pack(side=tk.LEFT, padx=5)
        ttk.Button(ai_button_frame, text="📋 Reports", command=self.open_reports).pack(side=tk.LEFT, padx=5)
        
        # NEW: Real-time Trading Button
        ttk.Button(button_frame, text="⚡ Trace Realtime Trades", command=self.open_realtime_trading).pack(side=tk.LEFT, padx=5)
        
        # NEW: Live P&L Tracker Button
        ttk.Button(button_frame, text="📊 Live P&L Tracker", command=self.open_live_pnl_tracker).pack(side=tk.LEFT, padx=5)

        # Status
        self.status_var = tk.StringVar(value="Ready to load order and trade history")
        ttk.Label(main_frame, textvariable=self.status_var).grid(row=4, column=0, sticky=tk.W, pady=10)

        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)

        # Trade summary for current symbol
        summary_frame = ttk.LabelFrame(main_frame, text="Current Symbol Trade Summary", padding="10")
        summary_frame.grid(row=6, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)

        # Create treeview for current symbol trades with enhanced columns
        columns = ('#', 'Entry Price', 'Avg Entry', 'Exit Price', 'PnL', 'Type', 'SL Levels', 'TP Levels', 'R/R Ratio', 'Status')
        self.trades_tree = ttk.Treeview(summary_frame, columns=columns, show='headings', height=6)

        for col in columns:
            self.trades_tree.heading(col, text=col)
            self.trades_tree.column(col, width=100)

        # Scrollbar for treeview
        scrollbar = ttk.Scrollbar(summary_frame, orient=tk.VERTICAL, command=self.trades_tree.yview)
        self.trades_tree.configure(yscrollcommand=scrollbar.set)

        self.trades_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))

        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(8, weight=1)
        summary_frame.columnconfigure(0, weight=1)
        summary_frame.rowconfigure(0, weight=1)

    def select_order_file(self):
        """Select CSV/XLSX file with order history"""
        file_path = filedialog.askopenfilename(
            title="Select Order History File",
            filetypes=[("CSV/XLSX files", "*.csv;*.xlsx;*.xls"), ("CSV files", "*.csv"), ("Excel files", "*.xlsx;*.xls"), ("All files", "*.*")]
        )
        if file_path:
            self.order_file_path_var.set(file_path)

    def select_trade_file(self):
        """Select CSV/XLSX file with trade history"""
        file_path = filedialog.askopenfilename(
            title="Select Trade History File",
            filetypes=[("CSV/XLSX files", "*.csv;*.xlsx;*.xls"), ("CSV files", "*.csv"), ("Excel files", "*.xlsx;*.xls"), ("All files", "*.*")]
        )
        if file_path:
            self.trade_file_path_var.set(file_path)

    @monitor_performance
    def load_and_analyze(self):
        """Load and analyze data from order history and trade history files"""
        if not self.order_file_path_var.get():
            messagebox.showerror("Error", "Please select an order history file first")
            return

        try:
            self.status_var.set("Loading and analyzing data...")
            self.root.update()

            # Load File 1 (prefer this to be Trade History with PnL)
            file1_path = self.order_file_path_var.get()
            file1_df = self._load_tabular_file(file1_path)

            # Always prioritize Trade History file for PnL data
            trade_history = []
            if self.trade_file_path_var.get():
                log_info("🔍 Loading File 2 (expected Order History) for context/validation...")
                file2_path = self.trade_file_path_var.get()
                file2_df = self._load_tabular_file(file2_path)
                # Detect whether file2 is actually trade history (fallback)
                file2_has_realized = any('realized profit' in str(col).lower() for col in file2_df.columns)
                if file2_has_realized:
                    trade_history = self.parse_trade_history(file2_df)
                    log_info(f"✅ Loaded {len(trade_history)} trade history records with PnL data from File 2")
                else:
                    # Keep as order history context; will parse later if needed
                    trade_history = []
            
            # Check if Order History file looks like trade history data
            has_realized_profit = any('realized profit' in str(col).lower() for col in file1_df.columns)
            
            if has_realized_profit:
                log_info("🔍 File 1 contains 'Realized Profit' - using direct trade parsing (Trade History primary)")
                self.trades = self.parse_trades_from_trade_history(file1_df)
            else:
                print("🔍 File 1 looks like Order History - reconstructing trades from orders")
                # Parse order history from File 1
                self.order_history = self.parse_order_history(file1_df)

                # Reconstruct trades from order history
                self.trades = self.reconstruct_trades_from_orders()

                # Always use trade history for PnL correction if available
                if trade_history:
                    print("🔍 Correcting PnL values using Trade History data (from File 2 if provided)...")
                    self.validate_trades_with_history(trade_history)
                else:
                    print("ℹ️  No separate Trade History detected in File 2. If your Trade History is in File 2, ensure it contains 'Realized Profit'.")

            # Group by symbol and sort chronologically
            self.group_and_sort_trades()

            # Calculate enhanced trade analysis with multi-level SL/TP
            self.calculate_enhanced_trade_analysis()

            # Update symbol selection
            self.update_symbol_selection()
            
            # Generate trade summary for AI analysis
            self.generate_trade_summary()

            self.status_var.set(f"Loaded and analyzed {len(self.trades)} trades across {len(self.symbols)} symbols")
            messagebox.showinfo("Success", f"Loaded {len(self.trades)} trades across {len(self.symbols)} symbols")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load data: {str(e)}")
            import traceback
            traceback.print_exc()

    def _load_tabular_file(self, path: str) -> pd.DataFrame:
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

    def parse_trades_from_trade_history(self, df: pd.DataFrame) -> List[Dict]:
        """Parse trades directly from trade history data (with Realized Profit column)"""
        trades = []
        
        print("🔍 Parsing trades directly from trade history data...")
        print("Available columns:", df.columns.tolist())
        
        # Find columns
        date_col = self.find_column(df, ['Date(UTC)', 'Date', 'date', 'timestamp', 'Timestamp'])
        symbol_col = self.find_column(df, ['Symbol', 'symbol', 'Pair', 'pair'])
        side_col = self.find_column(df, ['Side', 'side', 'Type', 'type'])
        price_col = self.find_column(df, ['Price', 'price', 'Trading Price', 'trading_price', 'AvgTrading Price'])
        quantity_col = self.find_column(df, ['Quantity', 'quantity', 'Amount', 'amount', 'Order Amount', 'Filled'])
        realized_profit_col = self.find_column(df, ['Realized Profit', 'realized_profit', 'PnL', 'pnl'])
        
        print(f"Found columns - Date: {date_col}, Symbol: {symbol_col}, Side: {side_col}")
        print(f"Price: {price_col}, Quantity: {quantity_col}, Realized Profit: {realized_profit_col}")
        
        # Group by symbol and process trades
        symbol_data = {}
        for _, row in df.iterrows():
            try:
                symbol = str(row.get(symbol_col, '')).replace('.P', '') if symbol_col else ''
                if not symbol or symbol == 'nan':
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
            entry_orders = []
            
            for row in rows:
                try:
                    timestamp = pd.to_datetime(row[date_col], utc=True)
                    side = str(row.get(side_col, '')).upper() if side_col else ''
                    price = float(row.get(price_col, 0)) if price_col and not pd.isna(row.get(price_col)) else 0
                    quantity = float(row.get(quantity_col, 0)) if quantity_col and not pd.isna(row.get(quantity_col)) else 0
                    realized_profit = float(row.get(realized_profit_col, 0)) if realized_profit_col and not pd.isna(row.get(realized_profit_col)) else 0
                    
                    if price == 0 or quantity == 0:
                        continue
                    
                    # Only process closing trades (those with non-zero realized profit)
                    if realized_profit != 0:
                        # This is a closing trade - create a trade record
                        if position is not None:
                            trade = {
                                'symbol': symbol,
                                'entry_price': position['avg_entry_price'],
                                'exit_price': price,
                                'entry_time': position['entry_time'],
                                'exit_time': timestamp,
                                'position_size': position['total_quantity'],
                                'pnl': realized_profit,  # Use the actual realized profit
                                'type': position['side'],
                                'entry_orders': position['entry_orders'],
                                'exit_order': {
                                    'timestamp': timestamp,
                                    'side': side,
                                    'price': price,
                                    'quantity': quantity,
                                    'realized_profit': realized_profit
                                },
                                'status': 'Closed',
                                'avg_entry_price': position['avg_entry_price']
                            }
                            
                            trades.append(trade)
                            print(f"✅ Created trade: {symbol} {position['side']} - PnL: {realized_profit:.2f}")
                            
                            # Reset position
                            position = None
                            entry_orders = []
                        else:
                            print(f"⚠️  Found closing trade without open position: {symbol} {side} PnL: {realized_profit:.2f}")
                    
                    # Track opening positions
                    elif side == 'BUY':
                        if position is None or position['side'] == 'LONG':
                            # Start or add to LONG position
                            if position is None:
                                position = {
                                    'symbol': symbol,
                                    'side': 'LONG',
                                    'entry_orders': [],
                                    'entry_time': timestamp,
                                    'total_quantity': 0,
                                    'total_cost': 0,
                                    'avg_entry_price': 0
                                }
                            
                            position['entry_orders'].append({
                                'timestamp': timestamp,
                                'side': side,
                                'price': price,
                                'quantity': quantity,
                                'amount': price * quantity
                            })
                            position['total_quantity'] += quantity
                            position['total_cost'] += price * quantity
                            position['avg_entry_price'] = position['total_cost'] / position['total_quantity']
                            
                        elif position['side'] == 'SHORT':
                            # Close SHORT position
                            trade = {
                                'symbol': symbol,
                                'entry_price': position['avg_entry_price'],
                                'exit_price': price,
                                'entry_time': position['entry_time'],
                                'exit_time': timestamp,
                                'position_size': position['total_quantity'],
                                'pnl': 0.0,  # Will be updated when we find the realized profit
                                'type': position['side'],
                                'entry_orders': position['entry_orders'],
                                'exit_order': {
                                    'timestamp': timestamp,
                                    'side': side,
                                    'price': price,
                                    'quantity': quantity,
                                    'amount': price * quantity
                                },
                                'status': 'Closed',
                                'avg_entry_price': position['avg_entry_price']
                            }
                            trades.append(trade)
                            position = None
                            entry_orders = []
                    
                    elif side == 'SELL':
                        if position is None or position['side'] == 'SHORT':
                            # Start or add to SHORT position
                            if position is None:
                                position = {
                                    'symbol': symbol,
                                    'side': 'SHORT',
                                    'entry_orders': [],
                                    'entry_time': timestamp,
                                    'total_quantity': 0,
                                    'total_cost': 0,
                                    'avg_entry_price': 0
                                }
                            
                            position['entry_orders'].append({
                                'timestamp': timestamp,
                                'side': side,
                                'price': price,
                                'quantity': quantity,
                                'amount': price * quantity
                            })
                            position['total_quantity'] += quantity
                            position['total_cost'] += price * quantity
                            position['avg_entry_price'] = position['total_cost'] / position['total_quantity']
                            
                        elif position['side'] == 'LONG':
                            # Close LONG position
                            trade = {
                                'symbol': symbol,
                                'entry_price': position['avg_entry_price'],
                                'exit_price': price,
                                'entry_time': position['entry_time'],
                                'exit_time': timestamp,
                                'position_size': position['total_quantity'],
                                'pnl': 0.0,  # Will be updated when we find the realized profit
                                'type': position['side'],
                                'entry_orders': position['entry_orders'],
                                'exit_order': {
                                    'timestamp': timestamp,
                                    'side': side,
                                    'price': price,
                                    'quantity': quantity,
                                    'amount': price * quantity
                                },
                                'status': 'Closed',
                                'avg_entry_price': position['avg_entry_price']
                            }
                            trades.append(trade)
                            position = None
                            entry_orders = []
                
                except Exception as e:
                    print(f"Error processing trade row: {e}")
                    continue
        
        print(f"\n✅ Parsed {len(trades)} trades directly from trade history")
        return trades

    def parse_order_history(self, df: pd.DataFrame) -> List[Dict]:
        """Parse order history from Excel/CSV with proper timestamp handling"""
        orders = []

        print("Available columns:", df.columns.tolist())
        print("First few rows:")
        print(df.head())

        # Find columns based on order history structure
        date_col = self.find_column(df, ['Date(UTC)', 'Date', 'date', 'timestamp', 'Timestamp'])
        symbol_col = self.find_column(df, ['Symbol', 'symbol', 'Pair', 'pair'])
        side_col = self.find_column(df, ['Side', 'side', 'Type', 'type'])
        price_col = self.find_column(df, ['Price', 'price', 'Trading Price', 'trading_price', 'AvgTrading Price'])
        quantity_col = self.find_column(df, ['Quantity', 'quantity', 'Amount', 'amount', 'Order Amount', 'Filled'])
        fee_col = self.find_column(df, ['Fee', 'fee'])
        realized_profit_col = self.find_column(df, ['Realized Profit', 'realized_profit', 'PnL', 'pnl'])
        status_col = self.find_column(df, ['status', 'Status'])

        print(f"Found columns - Date: {date_col}, Symbol: {symbol_col}, Side: {side_col}")
        print(f"Price: {price_col}, Quantity: {quantity_col}, Status: {status_col}")

        for _, row in df.iterrows():
            try:
                # Skip rows with NaN values in key columns
                if pd.isna(row.get(date_col)) or pd.isna(row.get(symbol_col)):
                    continue

                # Parse timestamp
                date_str = str(row.get(date_col, '')) if date_col else ''
                if not date_str or date_str == 'nan' or date_str == 'NaN':
                    continue

                # Parse datetime
                try:
                    timestamp = pd.to_datetime(date_str, utc=True)
                except:
                    continue

                # Extract symbol and remove .P suffix if present
                symbol = str(row.get(symbol_col, '')).replace('.P', '') if symbol_col else ''
                if not symbol or symbol == 'nan' or symbol == 'NaN':
                    continue

                # Parse order details
                side = str(row.get(side_col, '')).upper() if side_col else ''
                if side not in ['BUY', 'SELL']:
                    continue

                # Try different price columns
                price = 0
                if price_col and not pd.isna(row.get(price_col)):
                    try:
                        price = float(row.get(price_col, 0))
                    except:
                        pass

                # Try different quantity columns
                quantity = 0
                if quantity_col and not pd.isna(row.get(quantity_col)):
                    try:
                        quantity = float(row.get(quantity_col, 0))
                    except:
                        pass

                # Check status - only process FILLED orders
                status = str(row.get(status_col, '')).upper() if status_col else ''
                if status and status not in ['FILLED', '']:
                    continue

                fee = float(row.get(fee_col, 0)) if fee_col and not pd.isna(row.get(fee_col)) else 0
                realized_profit = float(row.get(realized_profit_col, 0)) if realized_profit_col and not pd.isna(row.get(realized_profit_col)) else 0

                # Only process orders with valid price and quantity
                if price <= 0 or quantity <= 0:
                    continue

                order = {
                    'timestamp': timestamp,
                    'symbol': symbol,
                    'side': side,
                    'price': price,
                    'quantity': quantity,
                    'fee': fee,
                    'realized_profit': realized_profit,
                    'amount': price * quantity,
                    'status': status
                }

                orders.append(order)
                print(f"Added order: {symbol} {side} {quantity} @ {price} on {timestamp}")
            except Exception as e:
                print(f"Error parsing order row: {e}")
                continue

        print(f"Total orders parsed: {len(orders)}")
        return orders

    def parse_trade_history(self, df: pd.DataFrame) -> List[Dict]:
        """Parse trade history for validation purposes"""
        trades = []

        print("🔍 Parsing Trade History data...")
        print("Available columns:", df.columns.tolist())

        # Find columns based on trade history structure
        date_col = self.find_column(df, ['Date(UTC)', 'Date', 'date', 'timestamp', 'Timestamp'])
        symbol_col = self.find_column(df, ['Symbol', 'symbol', 'Pair', 'pair'])
        side_col = self.find_column(df, ['Side', 'side', 'Type', 'type'])
        price_col = self.find_column(df, ['Price', 'price', 'Trading Price', 'trading_price'])
        quantity_col = self.find_column(df, ['Quantity', 'quantity', 'Amount', 'amount'])
        realized_profit_col = self.find_column(df, ['Realized Profit', 'realized_profit', 'PnL', 'pnl'])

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

                date_str = str(row.get(date_col, '')) if date_col else ''
                if not date_str or date_str == 'nan' or date_str == 'NaN':
                    continue

                timestamp = pd.to_datetime(date_str, utc=True)
                symbol = str(row.get(symbol_col, '')).replace('.P', '') if symbol_col else ''

                if not symbol or symbol == 'nan' or symbol == 'NaN':
                    continue

                side = str(row.get(side_col, '')).upper() if side_col else ''
                price = float(row.get(price_col, 0)) if price_col and not pd.isna(row.get(price_col)) else 0
                quantity = float(row.get(quantity_col, 0)) if quantity_col and not pd.isna(row.get(quantity_col)) else 0
                realized_profit = float(row.get(realized_profit_col, 0)) if realized_profit_col and not pd.isna(row.get(realized_profit_col)) else 0

                if price == 0 or quantity == 0:
                    continue

                trade = {
                    'timestamp': timestamp,
                    'symbol': symbol,
                    'side': side,
                    'price': price,
                    'quantity': quantity,
                    'realized_profit': realized_profit
                }

                trades.append(trade)
                if realized_profit != 0:  # Only print non-zero PnL for clarity
                    print(f"Added trade history: {symbol} {side} {quantity} @ {price} on {timestamp} - PnL: {realized_profit:.2f}")

            except Exception as e:
                print(f"Error parsing trade row: {e}")
                continue

        print(f"✅ Total trade history records parsed: {len(trades)}")
        non_zero_pnl = [t for t in trades if t['realized_profit'] != 0]
        print(f"📊 Records with non-zero PnL: {len(non_zero_pnl)}")
        return trades

    def reconstruct_trades_from_orders(self) -> List[Dict]:
        """Reconstruct complete trades from order history with average entry tracking"""
        trades = []

        print(f"Reconstructing trades from {len(self.order_history)} orders...")

        # Group orders by symbol
        symbol_orders = {}
        for order in self.order_history:
            symbol = order['symbol']
            if symbol not in symbol_orders:
                symbol_orders[symbol] = []
            symbol_orders[symbol].append(order)

        print(f"Found {len(symbol_orders)} symbols: {list(symbol_orders.keys())}")
        print(f"🔍 DEBUG: All symbols found: {[s for s in symbol_orders.keys()]}")

        # Process each symbol
        for symbol, orders in symbol_orders.items():
            print(f"\n🔍 Processing {symbol} with {len(orders)} orders...")
            print(f"🔍 DEBUG: First few orders for {symbol}:")
            for i, order in enumerate(orders[:3]):  # Show first 3 orders
                print(f"  Order {i+1}: {order['side']} {order['quantity']} @ {order['price']} on {order['timestamp']}")

            # Sort orders chronologically
            orders.sort(key=lambda x: x['timestamp'])

            # Track positions and reconstruct trades
            position = None
            entry_orders = []

            for i, order in enumerate(orders):
                print(f"  Order {i+1}: {order['side']} {order['quantity']} @ {order['price']} on {order['timestamp']}")

                if order['side'] == 'BUY':
                    if position is None:
                        # Start new long position
                        position = {
                            'symbol': symbol,
                            'side': 'LONG',
                            'entry_orders': [order],
                            'entry_time': order['timestamp'],
                            'total_quantity': order['quantity'],
                            'total_cost': order['amount'],
                            'avg_entry_price': order['price']
                        }
                        print(f"    Started new LONG position")
                    elif position['side'] == 'LONG':
                        # Add to existing LONG position
                        position['entry_orders'].append(order)
                        position['total_quantity'] += order['quantity']
                        position['total_cost'] += order['amount']
                        position['avg_entry_price'] = position['total_cost'] / position['total_quantity']
                        print(f"    Added to position. New avg: {position['avg_entry_price']:.4f}")
                    elif position['side'] == 'SHORT':
                        # Close SHORT position with BUY
                        trade = {
                            'symbol': symbol,
                            'entry_price': position['avg_entry_price'],
                            'exit_price': order['price'],
                            'entry_time': position['entry_time'],
                            'exit_time': order['timestamp'],
                            'position_size': position['total_quantity'],
                            'pnl': 0.0,  # Will be corrected by trade history validation
                            'type': position['side'],
                            'entry_orders': position['entry_orders'],
                            'exit_order': order,
                            'status': 'Closed',
                            'avg_entry_price': position['avg_entry_price']
                        }

                        trades.append(trade)
                        print(f"    Closed SHORT position: Entry {position['avg_entry_price']:.4f} -> Exit {order['price']:.4f}, PnL: Will be corrected from trade history")
                        position = None

                elif order['side'] == 'SELL':
                    if position is not None:
                        if position['side'] == 'LONG':
                            # Close LONG position with SELL
                            trade = {
                                'symbol': symbol,
                                'entry_price': position['avg_entry_price'],
                                'exit_price': order['price'],
                                'entry_time': position['entry_time'],
                                'exit_time': order['timestamp'],
                                'position_size': position['total_quantity'],
                                'pnl': 0.0,  # Will be corrected by trade history validation
                                'type': position['side'],
                                'entry_orders': position['entry_orders'],
                                'exit_order': order,
                                'status': 'Closed',
                                'avg_entry_price': position['avg_entry_price']
                            }

                            trades.append(trade)
                            print(f"    Closed LONG position: Entry {position['avg_entry_price']:.4f} -> Exit {order['price']:.4f}, PnL: Will be corrected from trade history")
                            position = None
                        elif position['side'] == 'SHORT':
                            # Add to existing SHORT position
                            position['entry_orders'].append(order)
                            position['total_quantity'] += order['quantity']
                            position['total_cost'] += order['amount']
                            position['avg_entry_price'] = position['total_cost'] / position['total_quantity']
                            print(f"    Added to SHORT position. New avg: {position['avg_entry_price']:.4f}")
                    else:
                        # SELL order without open position - start SHORT position
                        position = {
                            'symbol': symbol,
                            'side': 'SHORT',
                            'entry_orders': [order],
                            'entry_time': order['timestamp'],
                            'total_quantity': order['quantity'],
                            'total_cost': order['amount'],
                            'avg_entry_price': order['price']
                        }
                        print(f"    Started new SHORT position")

        print(f"\nReconstructed {len(trades)} trades total")
        return trades

    def validate_trades_with_history(self, trade_history: List[Dict]):
        """Validate and correct reconstructed trades with trade history data"""
        print(f"Validating {len(self.trades)} reconstructed trades with {len(trade_history)} trade history records")

        # Create a lookup dictionary for faster matching
        trade_history_lookup = {}
        for hist_trade in trade_history:
            symbol = hist_trade['symbol']
            if symbol not in trade_history_lookup:
                trade_history_lookup[symbol] = []
            trade_history_lookup[symbol].append(hist_trade)

        # Use trade history data to correct PnL values
        corrected_count = 0
        for trade in self.trades:
            symbol = trade['symbol']
            symbol_trades = trade_history_lookup.get(symbol, [])
            
            if symbol_trades:
                print(f"\n🔍 Looking for matches for {symbol} trade ending at {trade['exit_time']}")
                print(f"   Available trade history records: {len(symbol_trades)}")
                
                # Find matching trade by timestamp proximity with more flexible matching
                best_match = None
                min_time_diff = float('inf')
                
                for hist_trade in symbol_trades:
                    time_diff = abs((trade['exit_time'] - hist_trade['timestamp']).total_seconds())
                    print(f"   Checking: {hist_trade['timestamp']} (diff: {time_diff:.0f}s, PnL: {hist_trade['realized_profit']:.2f})")
                    
                    # Increased tolerance to 7 days (604800 seconds) for better matching
                    if time_diff < min_time_diff and time_diff < 604800:  # 7 days tolerance
                        min_time_diff = time_diff
                        best_match = hist_trade
                
                # Fallback: if still no match within tolerance, pick the nearest record (any direction)
                if best_match is None:
                    symbol_trades.sort(key=lambda h: abs((trade['exit_time'] - h['timestamp']).total_seconds()))
                    best_match = symbol_trades[0]
                    min_time_diff = abs((trade['exit_time'] - best_match['timestamp']).total_seconds())
                    print(f"   ⚠️ Using nearest record outside tolerance: {best_match['timestamp']} (diff: {min_time_diff:.0f}s)")

                if best_match:
                    # Use the realized profit from trade history (this is the correct PnL)
                    old_pnl = trade['pnl']
                    trade['pnl'] = best_match['realized_profit']
                    trade['validated'] = True
                    corrected_count += 1
                    print(f"✅ Corrected PnL for {symbol}: {old_pnl:.2f} -> {trade['pnl']:.2f} (from trade history, time diff: {min_time_diff:.0f}s)")
                else:
                    trade['validated'] = False
                    print(f"⚠️  No matching trade history found for {symbol} at {trade['exit_time']} (tried {len(symbol_trades)} records)")
            else:
                trade['validated'] = False
                print(f"⚠️  No trade history records found for symbol {symbol}")
        
        print(f"\n📊 Summary: Corrected PnL for {corrected_count}/{len(self.trades)} trades using Trade History data")

    def parse_trades_from_excel(self, df: pd.DataFrame) -> List[Dict]:
        """Parse trades from Excel sheet with the structure you described"""
        trades = []

        # Debug: Print available columns
        print("Available columns:", df.columns.tolist())
        print("First few rows:")
        print(df.head())

        # Try to find the correct column names based on your Excel structure
        symbol_col = self.find_column(df, ['symbol', 'Symbol', 'SYMBOL', 'pair', 'Pair'])
        entry_price_col = self.find_column(df, ['Entry Price', 'entry price', 'Entry_Price', 'entry_price'])
        exit_price_col = self.find_column(df, ['Avg. Close Price', 'Avg. Close Pirce', 'close price', 'Exit_Price', 'exit_price', 'Close Price', 'Exit Price'])
        opened_col = self.find_column(df, ['Opened', 'opened', 'Entry_Time', 'entry_time', 'Entry Time'])
        closed_col = self.find_column(df, ['Closed', 'closed', 'Exit_Time', 'exit_time', 'Exit Time'])
        position_side_col = self.find_column(df, ['Position Side', 'position_side', 'Position_Side', 'Side', 'side'])
        pnl_col = self.find_column(df, ['Closing PNL', 'Closing PN', 'pnl', 'PnL', 'P&L', 'Profit', 'profit'])
        volume_col = self.find_column(df, ['Max Open Interest', 'Max Open', 'max_open', 'Volume', 'volume', 'Size', 'size'])

        print(f"Found columns - Symbol: {symbol_col}, Entry: {entry_price_col}, Exit: {exit_price_col}")

        for _, row in df.iterrows():
            try:
                # Extract symbol and remove .P suffix if present
                symbol = str(row.get(symbol_col, '')).replace('.P', '') if symbol_col else ''
                if not symbol or symbol == 'nan':
                    continue

                # Parse entry and exit prices
                entry_price = float(row.get(entry_price_col, 0)) if entry_price_col else 0
                exit_price = float(row.get(exit_price_col, 0)) if exit_price_col else 0

                if entry_price == 0 or exit_price == 0:
                    continue

                # Parse timestamps - handle the MM:SS.ms format
                opened_time = str(row.get(opened_col, '')) if opened_col else ''
                closed_time = str(row.get(closed_col, '')) if closed_col else ''

                # For now, we'll use current date with the time portion
                base_date = datetime.now().date()

                # Parse time strings like "59:11.5" or "07:53.1"
                entry_time = self.parse_time_string(opened_time, base_date)
                exit_time = self.parse_time_string(closed_time, base_date)

                # Determine trade type
                position_side = str(row.get(position_side_col, 'Long')).lower() if position_side_col else 'long'
                trade_type = 'LONG' if 'long' in position_side else 'SHORT'

                # Calculate PnL
                pnl = float(row.get(pnl_col, 0)) if pnl_col else 0

                trade = {
                    'symbol': symbol,
                    'entry_price': entry_price,
                    'exit_price': exit_price,
                    'entry_time': entry_time,
                    'exit_time': exit_time,
                    'position_size': float(row.get(volume_col, 0)) if volume_col else 0,
                    'pnl': pnl,
                    'type': trade_type,
                    'status': str(row.get('Status', 'Closed')),
                    'margin_mode': str(row.get('Margin Mode', 'Cross'))
                }

                trades.append(trade)

            except Exception as e:
                print(f"Error parsing row: {e}")
                continue

        return trades

    def parse_time_string(self, time_str: str, base_date) -> datetime:
        """Parse time string like '59:11.5' or '07:53.1' into datetime"""
        try:
            if ':' in time_str:
                parts = time_str.split(':')
                if len(parts) == 2:
                    minutes = int(parts[0])
                    seconds = float(parts[1])
                    total_seconds = minutes * 60 + seconds

                    # Convert to time of day
                    hours = int(total_seconds // 3600)
                    minutes = int((total_seconds % 3600) // 60)
                    seconds = int(total_seconds % 60)

                    return datetime.combine(base_date, datetime.min.time().replace(
                        hour=hours, minute=minutes, second=seconds
                    ))
            return datetime.now()
        except:
            return datetime.now()

    def group_and_sort_trades(self):
        """Group trades by symbol and sort chronologically (oldest to newest)"""
        print(f"🔍 DEBUG: group_and_sort_trades called with {len(self.trades)} trades")
        print(f"🔍 DEBUG: Sample trades: {[{'symbol': t['symbol'], 'pnl': t['pnl']} for t in self.trades[:3]]}")
        
        # Group by symbol
        symbol_groups = {}
        for trade in self.trades:
            symbol = trade['symbol']
            print(f"🔍 DEBUG: Processing trade for symbol: {symbol}")
            if symbol not in symbol_groups:
                symbol_groups[symbol] = []
            symbol_groups[symbol].append(trade)
        
        print(f"🔍 DEBUG: Symbol groups created: {list(symbol_groups.keys())}")
        for symbol, trades in symbol_groups.items():
            print(f"🔍 DEBUG: {symbol}: {len(trades)} trades")

        # Sort each group chronologically by entry time (oldest to newest)
        for symbol in symbol_groups:
            symbol_groups[symbol].sort(key=lambda x: x['entry_time'])

            # Print chronological order for this symbol
            print(f"\n=== {symbol} trades (chronological order) ===")
            for i, trade in enumerate(symbol_groups[symbol]):
                print(f"  {i+1}. Entry: {trade['entry_time']} | Exit: {trade['exit_time']} | PnL: {trade['pnl']}")

        # Update symbols list
        self.symbols = list(symbol_groups.keys())
        self.symbols.sort()

        print(f"\n=== Summary ===")
        print(f"Found {len(self.symbols)} symbols: {self.symbols}")
        for symbol in self.symbols:
            trades = symbol_groups[symbol]
            first_trade = trades[0]['entry_time']
            last_trade = trades[-1]['exit_time']
            print(f"{symbol}: {len(trades)} trades | Range: {first_trade} to {last_trade}")

    def calculate_enhanced_trade_analysis(self):
        """Calculate enhanced trade analysis with multi-level SL/TP tracking and dynamic risk/reward"""
        for trade in self.trades:
            entry_price = trade['entry_price']
            exit_price = trade['exit_price']
            pnl = trade['pnl']
            trade_type = trade['type']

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
                sl_levels.append({
                    'price': primary_sl,
                    'level': 'Primary',
                    'hit': True,
                    'timestamp': trade['exit_time']
                })

                if trade_type == 'LONG':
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
                tp_levels.append({
                    'price': projected_tp,
                    'level': 'Projected',
                    'hit': False,
                    'timestamp': None
                })

            else:
                # Positive PnL = Hit Take Profit, SL is missing
                sl_hit = False
                tp_hit = True
                primary_tp = exit_price  # Actual exit price is the final TP

                # Add primary TP level
                tp_levels.append({
                    'price': primary_tp,
                    'level': 'Primary',
                    'hit': True,
                    'timestamp': trade['exit_time']
                })

                if trade_type == 'LONG':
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
                sl_levels.append({
                    'price': projected_sl,
                    'level': 'Projected',
                    'hit': False,
                    'timestamp': None
                })

            # Calculate dynamic risk/reward ratio
            if sl_levels and tp_levels:
                primary_sl_price = sl_levels[0]['price']
                primary_tp_price = tp_levels[0]['price']

                if trade_type == 'LONG':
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
            if 'entry_orders' in trade and len(trade['entry_orders']) > 1:
                for i, order in enumerate(trade['entry_orders']):
                    if i == 0:
                        continue  # Skip first entry

                    # Calculate running average up to this point
                    running_quantity = sum(o['quantity'] for o in trade['entry_orders'][:i+1])
                    running_cost = sum(o['amount'] for o in trade['entry_orders'][:i+1])
                    running_avg = running_cost / running_quantity

                    avg_entry_changes.append({
                        'timestamp': order['timestamp'],
                        'new_avg_price': running_avg,
                        'quantity_added': order['quantity'],
                        'level': f'Entry {i+1}'
                    })

            # Update trade with enhanced analysis
            trade.update({
                'sl_levels': sl_levels,
                'tp_levels': tp_levels,
                'sl_hit': sl_hit,
                'tp_hit': tp_hit,
                'rr_ratio': rr_ratio,
                'risk_distance': risk_distance,
                'reward_distance': reward_distance,
                'avg_entry_changes': avg_entry_changes,
                'primary_sl': sl_levels[0]['price'] if sl_levels else None,
                'primary_tp': tp_levels[0]['price'] if tp_levels else None
            })

    def calculate_trade_analysis(self):
        """Legacy method - kept for backward compatibility"""
        self.calculate_enhanced_trade_analysis()

    def update_symbol_selection(self):
        """Update symbol selection interface"""
        print(f"🔍 DEBUG: update_symbol_selection called")
        print(f"🔍 DEBUG: self.symbols = {self.symbols}")
        print(f"🔍 DEBUG: len(self.symbols) = {len(self.symbols) if self.symbols else 0}")
        
        if self.symbols:
            self.current_symbol_index = 0
            current_symbol = self.symbols[self.current_symbol_index]
            trades_count = self.get_current_trades_count()
            print(f"🔍 DEBUG: Current symbol: {current_symbol}, Trades count: {trades_count}")
            self.symbol_var.set(f"{current_symbol} ({trades_count} trades)")
            self.update_trades_display()
        else:
            print("🔍 DEBUG: No symbols found")
            self.symbol_var.set("No symbols found")

    def get_current_trades_count(self):
        """Get number of trades for current symbol"""
        if not self.symbols:
            return 0
        current_symbol = self.symbols[self.current_symbol_index]
        return len([t for t in self.trades if t['symbol'] == current_symbol])

    def update_trades_display(self):
        """Update trades display for current symbol"""
        # Clear existing items
        for item in self.trades_tree.get_children():
            self.trades_tree.delete(item)

        if not self.symbols:
            return

        current_symbol = self.symbols[self.current_symbol_index]
        symbol_trades = [t for t in self.trades if t['symbol'] == current_symbol]

        # Add trade data with enhanced information
        for i, trade in enumerate(symbol_trades):
            # Format SL levels
            sl_levels_str = ""
            if 'sl_levels' in trade:
                for sl in trade['sl_levels']:
                    status = "✓" if sl['hit'] else "✗"
                    sl_levels_str += f"{sl['level']}: {sl['price']:.4f} {status}\n"

            # Format TP levels
            tp_levels_str = ""
            if 'tp_levels' in trade:
                for tp in trade['tp_levels']:
                    status = "✓" if tp['hit'] else "✗"
                    tp_levels_str += f"{tp['level']}: {tp['price']:.4f} {status}\n"

            # Get average entry price
            avg_entry = trade.get('avg_entry_price', trade['entry_price'])

            # Get status
            status = "Validated" if trade.get('validated', False) else "Reconstructed"

            self.trades_tree.insert('', 'end', values=(
                i + 1,
                f"{trade['entry_price']:.4f}",
                f"{avg_entry:.4f}",
                f"{trade['exit_price']:.4f}",
                f"{trade['pnl']:.2f}",
                trade['type'],
                sl_levels_str.strip(),
                tp_levels_str.strip(),
                f"{trade['rr_ratio']:.2f}",
                status
            ))

    def previous_symbol(self):
        """Go to previous symbol"""
        if self.symbols and self.current_symbol_index > 0:
            self.current_symbol_index -= 1
            self.symbol_var.set(f"{self.symbols[self.current_symbol_index]} ({self.get_current_trades_count()} trades)")
            self.update_trades_display()

    def next_symbol(self):
        """Go to next symbol"""
        print(f"🔍 DEBUG: next_symbol called")
        print(f"🔍 DEBUG: self.symbols = {self.symbols}")
        print(f"🔍 DEBUG: len(self.symbols) = {len(self.symbols) if self.symbols else 0}")
        print(f"🔍 DEBUG: current_symbol_index = {self.current_symbol_index}")
        
        if self.symbols and self.current_symbol_index < len(self.symbols) - 1:
            self.current_symbol_index += 1
            current_symbol = self.symbols[self.current_symbol_index]
            trades_count = self.get_current_trades_count()
            print(f"🔍 DEBUG: Moving to next symbol: {current_symbol} ({trades_count} trades)")
            self.symbol_var.set(f"{current_symbol} ({trades_count} trades)")
            self.update_trades_display()
        else:
            print(f"🔍 DEBUG: Cannot move to next symbol - no more symbols or no symbols loaded")
            if not self.symbols:
                print(f"🔍 DEBUG: No symbols available")
            else:
                print(f"🔍 DEBUG: Already at last symbol (index {self.current_symbol_index} of {len(self.symbols)-1})")

    def download_current_data(self):
        """Download market data for current symbol with proper date range"""
        if not self.symbols:
            messagebox.showerror("Error", "No symbols loaded")
            return

        current_symbol = self.symbols[self.current_symbol_index]
        symbol_trades = [t for t in self.trades if t['symbol'] == current_symbol]

        if not symbol_trades:
            messagebox.showerror("Error", f"No trades found for {current_symbol}")
            return

        try:
            # Sort trades chronologically for this symbol
            symbol_trades.sort(key=lambda x: x['entry_time'])

            # Get date range from this symbol's trades (oldest to newest)
            start_date = min(trade['entry_time'] for trade in symbol_trades)
            end_date = max(trade['exit_time'] for trade in symbol_trades)

            print(f"\n=== Downloading data for {current_symbol} ===")
            print(f"Symbol has {len(symbol_trades)} trades")
            print(f"First trade: {start_date}")
            print(f"Last trade: {end_date}")

            # Add buffer (7 days before first trade, 7 days after last trade)
            start_date = start_date - timedelta(days=7)
            end_date = end_date + timedelta(days=7)

            print(f"Download range: {start_date} to {end_date}")
            print(f"Timeframe: {self.timeframe_var.get()}")

            self.status_var.set(f"Downloading data for {current_symbol}...")
            self.progress_var.set(20)
            self.root.update()

            # Download data - always get 1-minute data first
            data = self.fetch_binance_data(current_symbol, '1m', start_date, end_date)

            if data:
                # Convert to DataFrame
                df = pd.DataFrame(data)
                df['time'] = pd.to_datetime(df['openTime'], unit='ms', utc=True)
                df.set_index('time', inplace=True)

                # Convert to numeric
                for col in ['open', 'high', 'low', 'close', 'volume']:
                    df[col] = pd.to_numeric(df[col])

                # Aggregate to selected timeframe if not 1m
                selected_tf = self.timeframe_var.get()
                if selected_tf != '1m':
                    print(f"Aggregating 1-minute data to {selected_tf} timeframe...")
                    df = self.aggregate_timeframe(df, selected_tf)
                    print(f"Created {len(df)} {selected_tf} candles")

                # Rename for mplfinance
                df.rename(columns={
                    'open': 'Open', 'high': 'High', 'low': 'Low', 
                    'close': 'Close', 'volume': 'Volume'
                }, inplace=True)

                self.market_data[current_symbol] = df
                self.progress_var.set(100)
                self.status_var.set(f"Downloaded {len(df)} data points for {current_symbol}")

            else:
                messagebox.showerror("Error", f"Failed to download data for {current_symbol}")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to download data: {str(e)}")

    def fetch_binance_data(self, symbol: str, interval: str, start_date: datetime, end_date: datetime) -> List[Dict]:
        """Fetch 1-minute data and aggregate to desired timeframe"""
        try:
            # Always fetch 1-minute data first
            start_time = int(start_date.timestamp() * 1000)
            end_time = int(end_date.timestamp() * 1000)

            print(f"Fetching 1-minute data for {symbol} from {start_date} to {end_date}")

            # Calculate how many 1-minute candles we need
            total_seconds = (end_time - start_time) / 1000
            total_1m_candles = int(total_seconds / 60)  # 60 seconds per 1-minute candle

            # Calculate number of API calls needed (1000 candles per call)
            limit = 1000
            num_calls = max(1, (total_1m_candles + limit - 1) // limit)

            print(f"Need {total_1m_candles} 1-minute candles in {num_calls} API calls...")

            # Divide the time range into chunks
            time_chunks = self.divide_time_range(start_time, end_time, num_calls)

            all_1m_data = []

            for i in range(len(time_chunks) - 1):
                chunk_start = time_chunks[i]
                chunk_end = time_chunks[i + 1]

                url = "https://api.binance.com/api/v3/klines"
                params = {
                    'symbol': symbol,
                    'interval': '1m',  # Always fetch 1-minute data
                    'startTime': chunk_start,
                    'endTime': chunk_end,
                    'limit': limit
                }

                response = requests.get(url, params=params)
                response.raise_for_status()

                chunk_data = response.json()

                # Convert to our format
                for kline in chunk_data:
                    all_1m_data.append({
                        'openTime': kline[0],
                        'open': float(kline[1]),
                        'high': float(kline[2]),
                        'low': float(kline[3]),
                        'close': float(kline[4]),
                        'volume': float(kline[5]),
                        'closeTime': kline[6],
                        'quoteAssetVolume': float(kline[7]),
                        'trades': kline[8],
                        'takerBaseAssetVolume': float(kline[9]),
                        'takerQuoteAssetVolume': float(kline[10]),
                        'ignored': kline[11]
                    })

                # Small delay to respect rate limits
                time.sleep(0.1)

            print(f"Fetched {len(all_1m_data)} 1-minute candles")

            # If user wants 1-minute data, return as-is
            if interval == '1m':
                return all_1m_data

            # Otherwise, aggregate to desired timeframe
            print(f"Aggregating 1-minute data to {interval} timeframe...")
            aggregated_data = self.aggregate_to_timeframe(all_1m_data, interval)
            print(f"Created {len(aggregated_data)} {interval} candles")

            return aggregated_data

        except Exception as e:
            print(f"Error fetching Binance data: {e}")
            return []

    def interval_to_seconds(self, interval: str) -> int:
        """Convert interval string to seconds"""
        interval_map = {
            '1m': 60, '3m': 180, '5m': 300, '15m': 900, '30m': 1800,
            '1h': 3600, '2h': 7200, '4h': 14400, '6h': 21600, '8h': 28800,
            '12h': 43200, '1d': 86400, '3d': 259200, '1w': 604800
        }
        return interval_map.get(interval, 3600)

    def divide_time_range(self, start_time: int, end_time: int, num_divisions: int) -> List[int]:
        """Divide time range into equal chunks"""
        if num_divisions <= 1:
            return [start_time, end_time]

        interval = (end_time - start_time) / num_divisions
        divisions = []

        for i in range(num_divisions + 1):
            divisions.append(int(start_time + interval * i))

        return divisions

    def aggregate_timeframe(self, df: pd.DataFrame, target_tf: str) -> pd.DataFrame:
        """Aggregate 1-minute data to target timeframe"""
        try:
            # Define timeframe mapping
            tf_mapping = {
                '5m': '5T',   # 5 minutes
                '15m': '15T',  # 15 minutes
                '1h': '1H',    # 1 hour
                '4h': '4H',    # 4 hours
                '1d': '1D'     # 1 day
            }

            if target_tf not in tf_mapping:
                print(f"Unknown timeframe: {target_tf}, using 1m")
                return df

            freq = tf_mapping[target_tf]

            # Resample the data
            resampled = df.resample(freq).agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            }).dropna()

            return resampled

        except Exception as e:
            print(f"Error aggregating timeframe: {e}")
            return df

    def aggregate_to_timeframe(self, data_1m: List[Dict], target_interval: str) -> List[Dict]:
        """Aggregate 1-minute data to target timeframe"""
        # Get the number of 1-minute candles per target interval
        candles_per_interval = self.get_candles_per_interval(target_interval)

        aggregated_data = []

        # Group 1-minute candles into target intervals
        for i in range(0, len(data_1m), candles_per_interval):
            group = data_1m[i:i + candles_per_interval]

            if not group:
                continue

            # Create aggregated candle
            aggregated_candle = {
                'openTime': group[0]['openTime'],
                'open': group[0]['open'],
                'high': max(candle['high'] for candle in group),
                'low': min(candle['low'] for candle in group),
                'close': group[-1]['close'],
                'volume': sum(candle['volume'] for candle in group),
                'closeTime': group[-1]['closeTime'],
                'quoteAssetVolume': sum(candle['quoteAssetVolume'] for candle in group),
                'trades': sum(candle['trades'] for candle in group),
                'takerBaseAssetVolume': sum(candle['takerBaseAssetVolume'] for candle in group),
                'takerQuoteAssetVolume': sum(candle['takerQuoteAssetVolume'] for candle in group),
                'ignored': group[-1]['ignored']
            }

            aggregated_data.append(aggregated_candle)

        return aggregated_data

    def get_candles_per_interval(self, interval: str) -> int:
        """Get number of 1-minute candles needed for target interval"""
        interval_map = {
            '1m': 1, '3m': 3, '5m': 5, '15m': 15, '30m': 30,
            '1h': 60, '2h': 120, '4h': 240, '6h': 360, '8h': 480,
            '12h': 720, '1d': 1440, '3d': 4320, '1w': 10080
        }
        return interval_map.get(interval, 60)  # Default to 1 hour

    def generate_chart(self):
        """Generate chart for current symbol with position size tools"""
        if not self.symbols:
            messagebox.showerror("Error", "No symbols loaded")
            return

        current_symbol = self.symbols[self.current_symbol_index]

        if current_symbol not in self.market_data:
            messagebox.showerror("Error", f"Please download data for {current_symbol} first")
            return

        try:
            data = self.market_data[current_symbol]
            symbol_trades = [t for t in self.trades if t['symbol'] == current_symbol]

            if not MPLFINANCE_AVAILABLE:
                messagebox.showwarning("Chart Unavailable", 
                                     "mplfinance library is not available. Charts cannot be displayed.\n" +
                                     "The application will continue with limited functionality.")
                return

            # Create the plot with custom styling
            fig, axes = mpf.plot(
                data,
                type='candle',
                style='charles',
                title=f"{current_symbol} - Trade Analysis with Position Size Tools",
                ylabel="Price (USDT)",
                volume=True,
                returnfig=True,
                figsize=(16, 10),
                tight_layout=False
            )

            # Get the main axis (candlestick chart)
            main_ax = axes[0] if isinstance(axes, (list, tuple)) else axes

            # Add position size tools for each trade
            for i, trade in enumerate(symbol_trades):
                self.add_position_size_tool_v2(main_ax, trade, i, data)

            plt.tight_layout()
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate chart: {str(e)}")

    def generate_chart_alternative(self):
        """Alternative chart generation using matplotlib directly for better control"""
        if not self.symbols:
            messagebox.showerror("Error", "No symbols loaded")
            return

        current_symbol = self.symbols[self.current_symbol_index]

        if current_symbol not in self.market_data:
            messagebox.showerror("Error", f"Please download data for {current_symbol} first")
            return

        try:
            data = self.market_data[current_symbol]
            symbol_trades = [t for t in self.trades if t['symbol'] == current_symbol]

            # Create figure with subplots
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 10),
                                           gridspec_kw={'height_ratios': [3, 1]})

            # Plot candlesticks manually with proper indexing
            x_indices = range(len(data))

            for i, (timestamp, row) in enumerate(data.iterrows()):
                open_price = row['Open']
                high_price = row['High']
                low_price = row['Low']
                close_price = row['Close']

                # Determine color
                color = 'green' if close_price >= open_price else 'red'

                # Draw the candlestick
                ax1.plot([i, i], [low_price, high_price], color='black', linewidth=1)
                ax1.plot([i, i], [open_price, close_price], color=color, linewidth=3)

            # Set labels and title
            ax1.set_title(f"{current_symbol} - Trade Analysis with Position Size Tools")
            ax1.set_ylabel("Price (USDT)")
            ax1.set_xlabel("Time Index")
            ax1.grid(True, alpha=0.3)

            # Plot volume
            ax2.bar(x_indices, data['Volume'], color='lightblue', alpha=0.7)
            ax2.set_ylabel("Volume")
            ax2.set_xlabel("Time Index")
            ax2.grid(True, alpha=0.3)

            # Add position size tools for each trade
            for i, trade in enumerate(symbol_trades):
                self.add_position_size_tool_v4(ax1, trade, i, data, x_indices)

            plt.tight_layout()
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate chart: {str(e)}")

    def calculate_optimal_timeframe(self, trades):
        """Calculate optimal timeframe based on trade duration"""
        if not trades:
            return '1h'  # Default
        
        # Calculate shortest trade duration in minutes
        min_duration_minutes = min([
            (trade['exit_time'] - trade['entry_time']).total_seconds() / 60
            for trade in trades
        ])
        
        # Select timeframe based on trade duration
        if min_duration_minutes < 5:      # < 5 minutes
            return '1m'
        elif min_duration_minutes < 30:    # < 30 minutes  
            return '5m'
        elif min_duration_minutes < 240:   # < 4 hours
            return '15m'
        elif min_duration_minutes < 1440: # < 1 day
            return '1h'
        else:                             # > 1 day
            return '4h'
    
    def validate_timeframe_for_trades(self, trades, selected_tf):
        """Validate if selected timeframe is appropriate for trade duration"""
        if not trades:
            return True, ""
        
        # Calculate shortest trade duration
        min_duration_minutes = min([
            (trade['exit_time'] - trade['entry_time']).total_seconds() / 60
            for trade in trades
        ])
        
        # Define timeframe limits (in minutes)
        tf_limits = {
            '1m': 1,
            '5m': 5,
            '15m': 15,
            '1h': 60,
            '4h': 240,
            '1d': 1440
        }
        
        selected_limit = tf_limits.get(selected_tf, 60)
        
        if min_duration_minutes < selected_limit:
            optimal_tf = self.calculate_optimal_timeframe(trades)
            warning_msg = f"⚠️ TIMEFRAME TOO WIDE!\n\n" \
                         f"Your trades last only {min_duration_minutes:.1f} minutes,\n" \
                         f"but you selected {selected_tf} timeframe.\n\n" \
                         f"Recommended: {optimal_tf}\n\n" \
                         f"Trades will appear compressed and hard to see."
            return False, warning_msg
        
        return True, ""

    def generate_chart_enhanced(self):
        """Enhanced chart generation with multi-level SL/TP and average entry tracking"""
        if not self.symbols:
            messagebox.showerror("Error", "No symbols loaded")
            return
            
        current_symbol = self.symbols[self.current_symbol_index]
        
        if current_symbol not in self.market_data:
            messagebox.showerror("Error", f"Please download data for {current_symbol} first")
            return

        try:
            data = self.market_data[current_symbol]
            symbol_trades = [t for t in self.trades if t['symbol'] == current_symbol]
            
            # Validate timeframe for trade duration
            selected_tf = self.timeframe_var.get()
            is_valid, warning_msg = self.validate_timeframe_for_trades(symbol_trades, selected_tf)
            
            if not is_valid:
                # Show warning but allow user to proceed
                result = messagebox.askyesno(
                    "Timeframe Warning", 
                    warning_msg + "\n\nDo you want to continue anyway?",
                    icon='warning'
                )
                if not result:
                    return
            
            # Create figure with subplots and timeframe selector
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(18, 12),
                                           gridspec_kw={'height_ratios': [4, 1]})

            # Add timeframe selector
            from matplotlib.widgets import Button
            ax_timeframe = plt.axes([0.02, 0.95, 0.15, 0.04])
            btn_timeframe = Button(ax_timeframe, f'TF: {self.timeframe_var.get()}')

            def change_timeframe(event):
                # Cycle through timeframes
                timeframes = ['1m', '5m', '15m', '1h', '4h', '1d']
                current_tf = self.timeframe_var.get()
                current_index = timeframes.index(current_tf) if current_tf in timeframes else 0
                next_index = (current_index + 1) % len(timeframes)
                new_tf = timeframes[next_index]

                # Update the timeframe
                self.timeframe_var.set(new_tf)
                btn_timeframe.label.set_text(f'TF: {new_tf}')

                # Re-download data with new timeframe
                self.download_data_for_symbols()

                # Refresh the chart
                plt.close(fig)
                self.generate_chart_enhanced()

            btn_timeframe.on_clicked(change_timeframe)

            # Plot candlesticks manually with proper indexing
            x_indices = range(len(data))

            for i, (timestamp, row) in enumerate(data.iterrows()):
                open_price = row['Open']
                high_price = row['High']
                low_price = row['Low']
                close_price = row['Close']

                # Determine color
                color = 'green' if close_price >= open_price else 'red'

                # Draw the candlestick
                ax1.plot([i, i], [low_price, high_price], color='black', linewidth=1)
                ax1.plot([i, i], [open_price, close_price], color=color, linewidth=3)

            # Set labels and title with window/tf metadata
            selected_tf = self.timeframe_var.get()
            # Retrieve last download window for this symbol if available
            try:
                start_idx = data.index.min()
                end_idx = data.index.max()
                subtitle = f"Window: {start_idx} → {end_idx} | TF: {selected_tf} (base: 1m)"
            except Exception:
                subtitle = f"TF: {selected_tf} (base: 1m)"
            
            # Add timeframe warning to title if applicable
            if not is_valid:
                optimal_tf = self.calculate_optimal_timeframe(symbol_trades)
                min_duration = min([(t['exit_time'] - t['entry_time']).total_seconds() / 60 for t in symbol_trades])
                warning_text = f"⚠️ TOO WIDE! Trades: {min_duration:.1f}min → Use: {optimal_tf}"
                subtitle += f"\n{warning_text}"
            
            ax1.set_title(f"{current_symbol} - Enhanced Trade Analysis with Multi-Level SL/TP\n{subtitle}", fontsize=16, fontweight='bold')
            ax1.set_ylabel("Price (USDT)", fontsize=12)
            ax1.set_xlabel("Time Index", fontsize=12)
            ax1.grid(True, alpha=0.3)

            # Plot volume
            ax2.bar(x_indices, data['Volume'], color='lightblue', alpha=0.7)
            ax2.set_ylabel("Volume", fontsize=12)
            ax2.set_xlabel("Time Index", fontsize=12)
            ax2.grid(True, alpha=0.3)

            # Add enhanced position size tools for each trade
            for i, trade in enumerate(symbol_trades):
                self.add_enhanced_position_size_tool(ax1, trade, i, data, x_indices)

            plt.tight_layout()
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate enhanced chart: {str(e)}")

    def add_enhanced_position_size_tool(self, ax, trade: Dict, trade_num: int, data, x_indices):
        """Add enhanced position size tool with multi-level SL/TP and average entry tracking"""
        try:
            entry_price = trade['entry_price']
            trade_type = trade['type']

            print(f"Adding position size tool for Trade {trade_num+1}: {trade_type} @ {entry_price}")

            # Find the closest time indices for the trade
            entry_time = trade['entry_time']
            exit_time = trade.get('exit_time', None)

            # Convert entry_time to pandas Timestamp (UTC)
            if not isinstance(entry_time, pd.Timestamp):
                entry_time = pd.Timestamp(entry_time, tz='UTC')
            else:
                if entry_time.tzinfo is None:
                    entry_time = entry_time.tz_localize('UTC')
            # Convert exit_time to pandas Timestamp (UTC)
            if exit_time is not None and not isinstance(exit_time, pd.Timestamp):
                exit_time = pd.Timestamp(exit_time, tz='UTC')
            elif exit_time is not None and exit_time.tzinfo is None:
                exit_time = exit_time.tz_localize('UTC')

            # Ensure market data index is tz-aware UTC
            data.index = pd.to_datetime(data.index, utc=True)
            data_times = data.index

            # Use searchsorted to map trade time to x index precisely
            try:
                x_pos = int(data_times.searchsorted(entry_time, side='left'))
                if x_pos >= len(data):
                    x_pos = len(data) - 1
                if exit_time is not None:
                    x_exit = int(data_times.searchsorted(exit_time, side='left'))
                    if x_exit >= len(data):
                        x_exit = len(data) - 1
                else:
                    # If no explicit exit_time, use next candle or entry as fallback
                    x_exit = min(x_pos + 1, len(data) - 1)
            except Exception as e:
                print(f"searchsorted failed, falling back to simple positioning: {e}")
                total_trades = len([t for t in self.trades if t['symbol'] == trade['symbol']])
                x_pos = (trade_num + 1) * (len(data) // (total_trades + 1))
                x_exit = min(x_pos + 1, len(data) - 1)

            # Simple approach: use trade number as position
            # This ensures trades are visible and properly spaced
            total_trades = len([t for t in self.trades if t['symbol'] == trade['symbol']])
            x_pos = (trade_num + 1) * (len(data) // (total_trades + 1))
            print(f"Using simple positioning: {x_pos} for Trade {trade_num+1}")

            # Add vertical lines at entry and exit
            ax.axvline(x=x_pos, color='blue', linestyle='-', alpha=0.8, linewidth=2, label='Entry' if trade_num == 0 else "")
            ax.axvline(x=x_exit, color='black', linestyle='--', alpha=0.6, linewidth=1.5, label='Exit' if trade_num == 0 else "")

            # Plot average entry price changes (dotted lines) - using searchsorted
            if 'avg_entry_changes' in trade and trade['avg_entry_changes']:
                for i, change in enumerate(trade['avg_entry_changes']):
                    change_time = change.get('timestamp')
                    try:
                        if not isinstance(change_time, pd.Timestamp):
                            change_time = pd.Timestamp(change_time, tz='UTC')
                        else:
                            if change_time.tzinfo is None:
                                change_time = change_time.tz_localize('UTC')
                        change_x_pos = int(data_times.searchsorted(change_time, side='left'))
                        if change_x_pos >= len(data):
                            change_x_pos = len(data) - 1
                        ax.axhline(y=change['new_avg_price'], color='orange', linestyle=':',
                                   alpha=0.6, linewidth=1, label=f'Trade {trade_num+1} Avg Entry Change')
                        ax.axvline(x=change_x_pos, color='orange', linestyle=':', alpha=0.6, linewidth=1)
                        print(f"Added avg entry change at x={change_x_pos}, price={change['new_avg_price']}")
                    except Exception as e:
                        print(f"Failed to plot avg entry change: {e}")

            # Plot multi-level SL levels (span only entry->exit)
            if 'sl_levels' in trade:
                colors = ['red', 'darkred', 'maroon']
                for i, sl in enumerate(trade['sl_levels']):
                    color = colors[i % len(colors)]
                    style = '-' if sl['hit'] else '--'
                    alpha = 0.9 if sl['hit'] else 0.6

                    ax.hlines(y=sl['price'], xmin=x_pos, xmax=x_exit, color=color, linestyle=style,
                               alpha=alpha, linewidth=2,
                               label=f'Trade {trade_num+1} SL {sl["level"]} ({"HIT" if sl["hit"] else "PROJECTED"})' if trade_num == 0 else "")

            # Plot multi-level TP levels (span only entry->exit)
            if 'tp_levels' in trade:
                colors = ['green', 'darkgreen', 'lime']
                for i, tp in enumerate(trade['tp_levels']):
                    color = colors[i % len(colors)]
                    style = '-' if tp['hit'] else '--'
                    alpha = 0.9 if tp['hit'] else 0.6

                    ax.hlines(y=tp['price'], xmin=x_pos, xmax=x_exit, color=color, linestyle=style,
                               alpha=alpha, linewidth=2,
                               label=f'Trade {trade_num+1} TP {tp["level"]} ({"HIT" if tp["hit"] else "PROJECTED"})' if trade_num == 0 else "")

            # Add TradingView-style risk/reward zones (clipped to entry->exit)
            if 'primary_sl' in trade and 'primary_tp' in trade:
                primary_sl = trade['primary_sl']
                primary_tp = trade['primary_tp']

                # Calculate zone boundaries
                if trade_type == 'LONG':
                    # LONG: Risk zone below entry, Reward zone above entry
                    risk_start = primary_sl
                    risk_end = entry_price
                    reward_start = entry_price
                    reward_end = primary_tp
                else:
                    # SHORT: Risk zone above entry, Reward zone below entry (flipped)
                    risk_start = entry_price
                    risk_end = primary_sl
                    reward_start = primary_tp
                    reward_end = entry_price

                # Add risk zone (red shaded area), clipped between x_pos and x_exit
                ax.fill_betweenx([risk_start, risk_end], x_pos, x_exit, color='red', alpha=0.2,
                                 label=f'Trade {trade_num+1} Risk Zone' if trade_num == 0 else "")

                # Add reward zone (green shaded area), clipped between x_pos and x_exit
                ax.fill_betweenx([reward_start, reward_end], x_pos, x_exit, color='green', alpha=0.2,
                                 label=f'Trade {trade_num+1} Reward Zone' if trade_num == 0 else "")

                print(f"Added risk/reward zones for Trade {trade_num+1}: Risk({risk_start:.2f}-{risk_end:.2f}), Reward({reward_start:.2f}-{reward_end:.2f})")

            # Highlight final SL/TP distinctly (thicker lines and labels)
            try:
                if trade.get('sl_levels'):
                    final_sl = trade['sl_levels'][-1]
                    ax.hlines(y=final_sl['price'], xmin=x_pos, xmax=x_exit, color='red', linewidth=3,
                               label='Final SL' if trade_num == 0 else "")
                if trade.get('tp_levels'):
                    final_tp = trade['tp_levels'][-1]
                    ax.hlines(y=final_tp['price'], xmin=x_pos, xmax=x_exit, color='green', linewidth=3,
                               label='Final TP' if trade_num == 0 else "")
            except Exception as e:
                print(f"Failed to draw final SL/TP: {e}")

            # Add comprehensive annotation
            hit_status = "SL HIT" if trade['sl_hit'] else "TP HIT" if trade['tp_hit'] else "UNKNOWN"
            validation_status = "✓ Validated" if trade.get('validated', False) else "⚠ Reconstructed"

            # Build annotation text
            annotation_text = f"Trade {trade_num+1} ({trade_type})\n"
            annotation_text += f"Entry: {entry_price:.4f}\n"
            annotation_text += f"Exit: {trade['exit_price']:.4f}\n"
            annotation_text += f"PnL: {trade['pnl']:.2f}\n"
            annotation_text += f"R/R: {trade['rr_ratio']:.2f}\n"
            annotation_text += f"{hit_status}\n"
            annotation_text += f"{validation_status}"

            ax.annotate(
                annotation_text,
                xy=(x_pos, entry_price),
                xytext=(15, 15),
                textcoords='offset points',
                bbox=dict(boxstyle='round,pad=0.5',
                          facecolor='red' if trade['sl_hit'] else 'green' if trade['tp_hit'] else 'lightblue',
                          alpha=0.8),
                arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'),
                fontsize=9,
                fontweight='bold'
            )

            # Add legend for the first trade only
            if trade_num == 0:
                ax.legend(loc='upper left', fontsize=8)

        except Exception as e:
            print(f"Error adding enhanced position size tool: {e}")

    def add_position_size_tool(self, ax, trade: Dict, trade_num: int):
        """Add position size tool visualization to chart"""
        try:
            entry_price = trade['entry_price']
            stop_loss = trade['stop_loss']
            target = trade['target']
            trade_type = trade['type']
            sl_hit = trade['sl_hit']
            tp_hit = trade['tp_hit']

            # Find the time index for the trade
            entry_time = trade['entry_time']

            # Add horizontal lines for entry, stop loss, and target
            ax.axhline(y=entry_price, color='blue', linestyle='-', alpha=0.8, linewidth=2, label=f'Trade {trade_num+1} Entry')
            ax.axhline(y=stop_loss, color='red', linestyle='--', alpha=0.8, linewidth=2, label=f'Trade {trade_num+1} SL')
            ax.axhline(y=target, color='green', linestyle='--', alpha=0.8, linewidth=2, label=f'Trade {trade_num+1} TP')

            # Add risk/reward zones based on position type
            if trade_type == 'LONG':
                # LONG: Risk zone below entry, Reward zone above entry
                ax.axhspan(stop_loss, entry_price, alpha=0.2, color='red', label=f'Trade {trade_num+1} Risk Zone')
                ax.axhspan(entry_price, target, alpha=0.2, color='green', label=f'Trade {trade_num+1} Reward Zone')
            else:
                # SHORT: Risk zone above entry, Reward zone below entry (flipped)
                ax.axhspan(entry_price, stop_loss, alpha=0.2, color='red', label=f'Trade {trade_num+1} Risk Zone')
                ax.axhspan(target, entry_price, alpha=0.2, color='green', label=f'Trade {trade_num+1} Reward Zone')

            # Add annotation
            hit_status = "SL HIT" if sl_hit else "TP HIT" if tp_hit else "UNKNOWN"
            ax.annotate(
                f"Trade {trade_num+1} ({trade_type})\n{hit_status}\nR/R: {trade['rr_ratio']:.2f}\nPnL: {trade['pnl']:.2f}",
                xy=(entry_time, entry_price),
                xytext=(10, 10),
                textcoords='offset points',
                bbox=dict(boxstyle='round,pad=0.3',
                          facecolor='red' if sl_hit else 'green' if tp_hit else 'lightblue',
                          alpha=0.8),
                arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0')
            )

        except Exception as e:
            print(f"Error adding position size tool: {e}")

    def add_position_size_tool_v2(self, ax, trade: Dict, trade_num: int, data):
        """Add position size tool visualization properly overlaid on price data"""
        try:
            entry_price = trade['entry_price']
            stop_loss = trade['stop_loss']
            target = trade['target']
            trade_type = trade['type']
            sl_hit = trade['sl_hit']
            tp_hit = trade['tp_hit']

            # Find the closest time index for the trade
            entry_time = trade['entry_time']

            # Find the closest data point to the entry time
            time_diff = abs(data.index - entry_time)
            closest_time = time_diff.idxmin()
            closest_idx = data.index.get_loc(closest_time)

            # Get the actual price range for proper scaling
            price_min = data['Low'].min()
            price_max = data['High'].max()
            price_range = price_max - price_min

            # Calculate offset for multiple trades
            offset = trade_num * (price_range * 0.05)  # 5% of price range per trade

            # Adjust prices with offset to avoid overlap
            adjusted_entry = entry_price + offset
            adjusted_sl = stop_loss + offset
            adjusted_target = target + offset

            # Add horizontal lines for entry, stop loss, and target
            ax.axhline(y=adjusted_entry, color='blue', linestyle='-', alpha=0.8, linewidth=2)
            ax.axhline(y=adjusted_sl, color='red', linestyle='--', alpha=0.8, linewidth=2)
            ax.axhline(y=adjusted_target, color='green', linestyle='--', alpha=0.8, linewidth=2)

            # Add risk/reward zones based on position type
            if trade_type == 'LONG':
                # LONG: Risk zone below entry, Reward zone above entry
                ax.axhspan(adjusted_sl, adjusted_entry, alpha=0.2, color='red')
                ax.axhspan(adjusted_entry, adjusted_target, alpha=0.2, color='green')
            else:
                # SHORT: Risk zone above entry, Reward zone below entry (flipped)
                ax.axhspan(adjusted_entry, adjusted_sl, alpha=0.2, color='red')
                ax.axhspan(adjusted_target, adjusted_entry, alpha=0.2, color='green')

            # Add annotation at the entry point
            hit_status = "SL HIT" if sl_hit else "TP HIT" if tp_hit else "UNKNOWN"
            ax.annotate(
                f"T{trade_num+1} ({trade_type})\n{hit_status}\nR/R: {trade['rr_ratio']:.2f}\nPnL: {trade['pnl']:.2f}",
                xy=(closest_time, adjusted_entry),
                xytext=(10, 10),
                textcoords='offset points',
                bbox=dict(boxstyle='round,pad=0.3',
                          facecolor='red' if sl_hit else 'green' if tp_hit else 'lightblue',
                          alpha=0.8),
                arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'),
                fontsize=8
            )

        except Exception as e:
            print(f"Error adding position size tool v2: {e}")

    def add_position_size_tool_v3(self, ax, trade: Dict, trade_num: int, data):
        """Add position size tool visualization with proper time-based positioning"""
        try:
            entry_price = trade['entry_price']
            stop_loss = trade['stop_loss']
            target = trade['target']
            trade_type = trade['type']
            sl_hit = trade['sl_hit']
            tp_hit = trade['tp_hit']

            # Find the closest time index for the trade
            entry_time = trade['entry_time']

            # Find the closest data point to the entry time
            time_diff = abs(data.index - entry_time)
            closest_time = time_diff.idxmin()
            closest_idx = data.index.get_loc(closest_time)

            # Add horizontal lines for entry, stop loss, and target
            ax.axhline(y=entry_price, color='blue', linestyle='-', alpha=0.8, linewidth=2,
                       label=f'Trade {trade_num+1} Entry' if trade_num == 0 else "")
            ax.axhline(y=stop_loss, color='red', linestyle='--', alpha=0.8, linewidth=2,
                       label=f'Trade {trade_num+1} SL' if trade_num == 0 else "")
            ax.axhline(y=target, color='green', linestyle='--', alpha=0.8, linewidth=2,
                       label=f'Trade {trade_num+1} TP' if trade_num == 0 else "")

            # Add risk/reward zones based on position type
            if trade_type == 'LONG':
                # LONG: Risk zone below entry, Reward zone above entry
                ax.axhspan(stop_loss, entry_price, alpha=0.2, color='red')
                ax.axhspan(entry_price, target, alpha=0.2, color='green')
            else:
                # SHORT: Risk zone above entry, Reward zone below entry (flipped)
                ax.axhspan(entry_price, stop_loss, alpha=0.2, color='red')
                ax.axhspan(target, entry_price, alpha=0.2, color='green')

            # Add annotation at the entry point
            hit_status = "SL HIT" if sl_hit else "TP HIT" if tp_hit else "UNKNOWN"
            ax.annotate(
                f"T{trade_num+1} ({trade_type})\n{hit_status}\nR/R: {trade['rr_ratio']:.2f}\nPnL: {trade['pnl']:.2f}",
                xy=(closest_idx, entry_price),
                xytext=(10, 10),
                textcoords='offset points',
                bbox=dict(boxstyle='round,pad=0.3',
                          facecolor='red' if sl_hit else 'green' if tp_hit else 'lightblue',
                          alpha=0.8),
                arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'),
                fontsize=8
            )

        except Exception as e:
            print(f"Error adding position size tool v3: {e}")

    def add_position_size_tool_v4(self, ax, trade: Dict, trade_num: int, data, x_indices):
        """Add position size tool visualization with proper numeric indexing"""
        try:
            entry_price = trade['entry_price']
            stop_loss = trade['stop_loss']
            target = trade['target']
            trade_type = trade['type']
            sl_hit = trade['sl_hit']
            tp_hit = trade['tp_hit']

            # Find the closest time index for the trade
            entry_time = trade['entry_time']

            # Find the closest data point to the entry time
            time_diff = abs(data.index - entry_time)
            closest_time = time_diff.idxmin()
            closest_idx = data.index.get_loc(closest_time)

            # Use the numeric index for positioning
            x_pos = closest_idx

            # Add horizontal lines for entry, stop loss, and target
            ax.axhline(y=entry_price, color='blue', linestyle='-', alpha=0.8, linewidth=2,
                       label=f'Trade {trade_num+1} Entry' if trade_num == 0 else "")

            # SL line - solid if hit, dashed if projected
            sl_style = '-' if sl_hit else '--'
            sl_alpha = 0.9 if sl_hit else 0.6
            ax.axhline(y=stop_loss, color='red', linestyle=sl_style, alpha=sl_alpha, linewidth=2,
                       label=f'Trade {trade_num+1} SL ({"HIT" if sl_hit else "PROJECTED"})' if trade_num == 0 else "")

            # TP line - solid if hit, dashed if projected
            tp_style = '-' if tp_hit else '--'
            tp_alpha = 0.9 if tp_hit else 0.6
            ax.axhline(y=target, color='green', linestyle=tp_style, alpha=tp_alpha, linewidth=2,
                       label=f'Trade {trade_num+1} TP ({"HIT" if tp_hit else "PROJECTED"})' if trade_num == 0 else "")

            # Add risk/reward zones based on position type
            if trade_type == 'LONG':
                # LONG: Risk zone below entry, Reward zone above entry
                ax.axhspan(stop_loss, entry_price, alpha=0.2, color='red')
                ax.axhspan(entry_price, target, alpha=0.2, color='green')
            else:
                # SHORT: Risk zone above entry, Reward zone below entry (flipped)
                ax.axhspan(entry_price, stop_loss, alpha=0.2, color='red')
                ax.axhspan(target, entry_price, alpha=0.2, color='green')

            # Add vertical line at entry time
            ax.axvline(x=x_pos, color='blue', linestyle=':', alpha=0.6, linewidth=1)

            # Add annotation at the entry point
            hit_status = "SL HIT" if sl_hit else "TP HIT" if tp_hit else "UNKNOWN"
            projected_status = "TP PROJECTED" if sl_hit else "SL PROJECTED" if tp_hit else ""
            ax.annotate(
                f"T{trade_num+1} ({trade_type})\n{hit_status}\n{projected_status}\nR/R: {trade['rr_ratio']:.2f}\nPnL: {trade['pnl']:.2f}",
                xy=(x_pos, entry_price),
                xytext=(10, 10),
                textcoords='offset points',
                bbox=dict(boxstyle='round,pad=0.3',
                          facecolor='red' if sl_hit else 'green' if tp_hit else 'lightblue',
                          alpha=0.8),
                arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'),
                fontsize=8
            )

        except Exception as e:
            print(f"Error adding position size tool v4: {e}")

    def export_analysis(self):
        """Export enhanced analysis results to Excel"""
        if not self.trades:
            messagebox.showerror("Error", "No trades to export")
            return

        try:
            # Create DataFrame with enhanced analysis results
            export_data = []
            for trade in self.trades:
                # Format SL levels
                sl_levels_str = ""
                if 'sl_levels' in trade:
                    for sl in trade['sl_levels']:
                        status = "HIT" if sl['hit'] else "PROJECTED"
                        sl_levels_str += f"{sl['level']}: {sl['price']:.4f} ({status}); "

                # Format TP levels
                tp_levels_str = ""
                if 'tp_levels' in trade:
                    for tp in trade['tp_levels']:
                        status = "HIT" if tp['hit'] else "PROJECTED"
                        tp_levels_str += f"{tp['level']}: {tp['price']:.4f} ({status}); "

                # Format average entry changes
                avg_entry_changes_str = ""
                if 'avg_entry_changes' in trade and trade['avg_entry_changes']:
                    for change in trade['avg_entry_changes']:
                        avg_entry_changes_str += f"{change['level']}: {change['new_avg_price']:.4f}; "

                export_data.append({
                    'Symbol': trade['symbol'],
                    'Entry Price': trade['entry_price'],
                    'Avg Entry Price': trade.get('avg_entry_price', trade['entry_price']),
                    'Exit Price': trade['exit_price'],
                    'PnL': trade['pnl'],
                    'Type': trade['type'],
                    'SL Levels': sl_levels_str.strip(),
                    'TP Levels': tp_levels_str.strip(),
                    'Primary SL': trade.get('primary_sl', ''),
                    'Primary TP': trade.get('primary_tp', ''),
                    'R/R Ratio': trade['rr_ratio'],
                    'Risk Distance': trade['risk_distance'],
                    'Reward Distance': trade['reward_distance'],
                    'SL Hit': trade['sl_hit'],
                    'TP Hit': trade['tp_hit'],
                    'Avg Entry Changes': avg_entry_changes_str.strip(),
                    'Validated': trade.get('validated', False),
                    'Entry Time': trade['entry_time'],
                    'Exit Time': trade['exit_time'],
                    'Position Size': trade.get('position_size', 0)
                })

            df = pd.DataFrame(export_data)

            # Save to Excel with multiple sheets
            filename = f"enhanced_trade_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

            with pd.ExcelWriter(filename, engine='openpyxl') as writer:
                # Main analysis sheet
                df.to_excel(writer, sheet_name='Trade Analysis', index=False)

                # Order history sheet
                if self.order_history:
                    order_df = pd.DataFrame(self.order_history)
                    order_df.to_excel(writer, sheet_name='Order History', index=False)

                # Summary statistics
                summary_data = {
                    'Metric': ['Total Trades', 'Profitable Trades', 'Losing Trades', 'Win Rate', 'Average R/R Ratio', 'Total PnL'],
                    'Value': [
                        len(self.trades),
                        len([t for t in self.trades if t['pnl'] > 0]),
                        len([t for t in self.trades if t['pnl'] < 0]),
                        f"{len([t for t in self.trades if t['pnl'] > 0]) / len(self.trades) * 100:.1f}%" if self.trades else "0%",
                        f"{sum(t['rr_ratio'] for t in self.trades) / len(self.trades):.2f}" if self.trades else "0",
                        f"{sum(t['pnl'] for t in self.trades):.2f}"
                    ]
                }
                summary_df = pd.DataFrame(summary_data)
                summary_df.to_excel(writer, sheet_name='Summary', index=False)

            messagebox.showinfo("Success", f"Enhanced analysis exported to {filename}")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to export analysis: {str(e)}")

    def find_column(self, df: pd.DataFrame, possible_names: List[str]) -> Optional[str]:
        """Find a column name from a list of possible names (case-insensitive)"""
        for name in possible_names:
            for col in df.columns:
                if col.lower() == name.lower():
                    return col
        return None

    def open_realtime_trading(self):
        """Open the real-time trading window"""
        self.realtime_window = tk.Toplevel(self.root)
        self.realtime_window.title("Real-time Trade Tracing & Analysis")
        self.realtime_window.geometry("1000x700")
        self.realtime_window.configure(bg='white')
        
        # Make it modal
        self.realtime_window.transient(self.root)
        self.realtime_window.grab_set()
        
        self.setup_realtime_interface()

    def setup_realtime_interface(self):
        """Setup the real-time trading interface"""
        # Main frame
        main_frame = tk.Frame(self.realtime_window, bg='white')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Title
        title_label = tk.Label(
            main_frame,
            text="⚡ Real-time Trade Tracing & Analysis",
            font=('Arial', 20, 'bold'),
            fg='#2c3e50',
            bg='white'
        )
        title_label.pack(pady=(0, 20))
        
        # Status frame
        status_frame = tk.Frame(main_frame, bg='white')
        status_frame.pack(fill=tk.X, pady=(0, 20))
        
        # Status indicators
        self.status_label = tk.Label(
            status_frame,
            text="Status: Ready",
            font=('Arial', 14),
            fg='#27ae60',
            bg='white'
        )
        self.status_label.pack(side=tk.LEFT)
        
        # Control buttons frame
        buttons_frame = tk.Frame(main_frame, bg='white')
        buttons_frame.pack(fill=tk.X, pady=20)
        
        # Start Real-time Tracing button
        self.trace_btn = tk.Button(
            buttons_frame,
            text="⚡ Start Real-time Tracing",
            font=('Arial', 16, 'bold'),
            bg='#e74c3c',
            fg='white',
            command=self.start_realtime_tracing,
            width=25,
            height=3
        )
        self.trace_btn.pack(side=tk.LEFT, padx=(0, 20))
        
        # Stop Tracing button
        self.stop_btn = tk.Button(
            buttons_frame,
            text="🛑 Stop Tracing",
            font=('Arial', 16, 'bold'),
            bg='#95a5a6',
            fg='white',
            command=self.stop_realtime_tracing,
            width=20,
            height=3,
            state=tk.DISABLED
        )
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 20))
        
        # Analyze Your Trades button
        self.analyze_btn = tk.Button(
            buttons_frame,
            text="🔍 Analyze Your Trades",
            font=('Arial', 16, 'bold'),
            bg='#9b59b6',
            fg='white',
            command=self.analyze_trades,
            width=20,
            height=3
        )
        self.analyze_btn.pack(side=tk.LEFT)
        
        # Create notebook for tabs in real-time window
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True, pady=(20, 0))
        
        # Tab 1: Real-time Activity Log
        log_frame = tk.Frame(notebook, bg='white')
        notebook.add(log_frame, text="📡 Real-time Activity")
        self.setup_realtime_log_tab(log_frame)
        
        # Tab 2: Database Analysis
        analysis_frame = tk.Frame(notebook, bg='white')
        notebook.add(analysis_frame, text="📊 Database Analysis")
        self.setup_database_analysis_tab(analysis_frame)

    def setup_realtime_log_tab(self, parent):
        """Setup real-time activity log tab"""
        # Log display
        log_label = tk.Label(
            parent,
            text="Real-time Activity Log:",
            font=('Arial', 12, 'bold'),
            fg='#2c3e50',
            bg='white'
        )
        log_label.pack(anchor=tk.W, padx=20, pady=(20, 10))
        
        self.log_text = tk.Text(
            parent,
            height=20,
            font=('Consolas', 9),
            bg='white',
            fg='#2c3e50',
            wrap=tk.WORD,
            relief='solid',
            borderwidth=1
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))
        
        # Scrollbar for log
        scrollbar = tk.Scrollbar(parent)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.log_text.yview)

    def setup_database_analysis_tab(self, parent):
        """Setup database analysis tab"""
        # Analysis display
        analysis_label = tk.Label(
            parent,
            text="Trading Database Analysis:",
            font=('Arial', 12, 'bold'),
            fg='#2c3e50',
            bg='white'
        )
        analysis_label.pack(anchor=tk.W, padx=20, pady=(20, 10))
        
        self.analysis_text = tk.Text(
            parent,
            height=20,
            font=('Consolas', 10),
            bg='white',
            fg='#2c3e50',
            wrap=tk.WORD,
            relief='solid',
            borderwidth=1
        )
        self.analysis_text.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))
        
        # Analysis buttons
        analysis_buttons_frame = tk.Frame(parent, bg='white')
        analysis_buttons_frame.pack(fill=tk.X, padx=20, pady=(0, 20))
        
        # Refresh Analysis button
        refresh_analysis_btn = tk.Button(
            analysis_buttons_frame,
            text="🔄 Refresh Analysis",
            font=('Arial', 12, 'bold'),
            bg='#3498db',
            fg='white',
            command=self.refresh_database_analysis,
            width=20
        )
        refresh_analysis_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Export Analysis button
        export_btn = tk.Button(
            analysis_buttons_frame,
            text="📊 Export Analysis",
            font=('Arial', 12, 'bold'),
            bg='#f39c12',
            fg='white',
            command=self.export_database_analysis,
            width=20
        )
        export_btn.pack(side=tk.LEFT)

    def start_realtime_tracing(self):
        """Start real-time trade tracing"""
        try:
            self.log_text.delete(1.0, tk.END)
            self.log_text.insert(tk.END, "Starting real-time trade tracing...\n")
            self.log_text.update()
            
            # Start listener_precise.py
            self.log_text.insert(tk.END, "📡 Starting Binance WebSocket listener...\n")
            self.listener_process = subprocess.Popen(
                [sys.executable, "listener_precise.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,  # Line buffered
                universal_newlines=True,
                cwd=os.path.dirname(os.path.abspath(__file__)),
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
            )
            
            # Start ui.py
            self.log_text.insert(tk.END, "🎯 Starting popup notification system...\n")
            self.ui_process = subprocess.Popen(
                [sys.executable, "ui.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,  # Line buffered
                universal_newlines=True,
                cwd=os.path.dirname(os.path.abspath(__file__)),
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
            )
            
            # Give processes time to start
            time.sleep(2)
            
            # Check if processes started successfully
            if self.listener_process.poll() is not None:
                stdout, stderr = self.listener_process.communicate()
                self.log_text.insert(tk.END, f"❌ Listener failed to start:\n{stderr}\n")
                return
                
            if self.ui_process.poll() is not None:
                stdout, stderr = self.ui_process.communicate()
                self.log_text.insert(tk.END, f"❌ UI failed to start:\n{stderr}\n")
                return
            
            # Update UI
            self.trace_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
            self.status_label.config(text="Status: Tracing Active", fg='#e74c3c')
            
            self.log_text.insert(tk.END, "✅ Real-time tracing started successfully!\n")
            self.log_text.insert(tk.END, "📡 Listening for SL/TP triggers...\n")
            self.log_text.insert(tk.END, "🎯 Popup notifications will appear when triggers hit\n\n")
            
            # Start monitoring thread
            threading.Thread(target=self.monitor_processes, daemon=True).start()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start tracing: {e}")
            self.log_text.insert(tk.END, f"Error: {e}\n")
    
    def stop_realtime_tracing(self):
        """Stop real-time trade tracing"""
        try:
            self.log_text.insert(tk.END, "🛑 Stopping real-time tracing...\n")
            
            if self.listener_process:
                try:
                    self.listener_process.terminate()
                    self.listener_process.wait(timeout=5)
                    self.log_text.insert(tk.END, "✅ Listener process stopped\n")
                except subprocess.TimeoutExpired:
                    self.listener_process.kill()
                    self.log_text.insert(tk.END, "⚠️ Listener process killed\n")
                except Exception as e:
                    self.log_text.insert(tk.END, f"⚠️ Error stopping listener: {e}\n")
                finally:
                    self.listener_process = None
                
            if self.ui_process:
                try:
                    self.ui_process.terminate()
                    self.ui_process.wait(timeout=5)
                    self.log_text.insert(tk.END, "✅ UI process stopped\n")
                except subprocess.TimeoutExpired:
                    self.ui_process.kill()
                    self.log_text.insert(tk.END, "⚠️ UI process killed\n")
                except Exception as e:
                    self.log_text.insert(tk.END, f"⚠️ Error stopping UI: {e}\n")
                finally:
                    self.ui_process = None
            
            # Update UI
            self.trace_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
            self.status_label.config(text="Status: Ready", fg='#27ae60')
            
            self.log_text.insert(tk.END, "✅ Real-time tracing stopped successfully\n")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to stop tracing: {e}")
            self.log_text.insert(tk.END, f"Error: {e}\n")
    
    def monitor_processes(self):
        """Monitor the running processes and display their output"""
        import threading
        
        def read_listener_output():
            """Read output from listener process"""
            try:
                for line in iter(self.listener_process.stdout.readline, ''):
                    if line:
                        self.log_text.insert(tk.END, f"📡 {line}")
                        self.log_text.see(tk.END)
                        self.log_text.update()
            except:
                pass
        
        def read_ui_output():
            """Read output from UI process"""
            try:
                for line in iter(self.ui_process.stdout.readline, ''):
                    if line:
                        self.log_text.insert(tk.END, f"🎯 {line}")
                        self.log_text.see(tk.END)
                        self.log_text.update()
            except:
                pass
        
        # Start threads to read output
        listener_thread = threading.Thread(target=read_listener_output, daemon=True)
        ui_thread = threading.Thread(target=read_ui_output, daemon=True)
        
        listener_thread.start()
        ui_thread.start()
        
        # Monitor process status
        while self.listener_process and self.ui_process:
            try:
                # Check if processes are still running
                if self.listener_process.poll() is not None:
                    self.log_text.insert(tk.END, "⚠️ Listener process stopped\n")
                    break
                    
                if self.ui_process.poll() is not None:
                    self.log_text.insert(tk.END, "⚠️ UI process stopped\n")
                    break
                
                time.sleep(1)  # Check every second
                
            except Exception as e:
                self.log_text.insert(tk.END, f"Monitor error: {e}\n")
                break
    
    def open_live_pnl_tracker(self):
        """Open the Live P&L Tracker window"""
        try:
            import subprocess
            import sys
            import os
            
            # Start the Live P&L Tracker in a new process
            subprocess.Popen([sys.executable, "live_pnl_tracker.py"], 
                           cwd=os.path.dirname(os.path.abspath(__file__)))
            
            messagebox.showinfo("Live P&L Tracker", "Live P&L Tracker started in a new window!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start Live P&L Tracker: {e}")
    
    def open_ai_chat(self):
        """Open AI Chat window"""
        try:
            if not self.trades:
                messagebox.showwarning("No Data", "Please load and analyze your trading data first!")
                return
            
            # Generate trade summary if not exists
            self.generate_trade_summary()
            
            # Open simple AI chat window
            SimpleAIChat(self.root, self.session_id)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open AI Chat: {e}")
    
    def open_deep_analysis(self):
        """Open Deep Analysis with performance charts"""
        try:
            if not self.trades:
                messagebox.showwarning("No Data", "Please load and analyze your trading data first!")
                return
            
            # Generate performance charts
            self.generate_performance_charts()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open Deep Analysis: {e}")
    
    def open_reports(self):
        """Open Reports page"""
        try:
            # Check if trades data is available
            if not self.trades:
                messagebox.showwarning("No Data", "No trading data found. Please load and analyze your data first!")
                return
            
            # Open reports window with trades data
            reports_window = ReportsPage(self.root, self.session_id, self.trades)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open Reports: {e}")
    
    def generate_trade_summary(self):
        """Generate trade summary for AI analysis"""
        try:
            if not self.trades:
                print("⚠️ No trades available for summary generation")
                return
            
            # Convert trades to format expected by summary generator
            trade_data = []
            for trade in self.trades:
                trade_entry = {
                    'pnl': trade.get('pnl', 0),
                    'timestamp': trade.get('entry_time', datetime.now()),
                    'symbol': trade.get('symbol', ''),
                    'side': trade.get('type', ''),
                    'entry_price': trade.get('entry_price', 0),
                    'exit_price': trade.get('exit_price', 0)
                }
                trade_data.append(trade_entry)
            
            print(f"📊 Converting {len(trade_data)} trades for AI analysis...")
            print(f"📊 Sample trade: {trade_data[0] if trade_data else 'No trades'}")
            
            # Generate summary
            metrics, summary_text = self.summary_generator.generate_summary_from_trades(
                trade_data, self.session_id
            )
            
            if metrics:
                print(f"✅ Trade summary generated: {metrics['total_trades']} trades, {metrics['total_profit']} USDT profit")
                print(f"📊 Summary text: {summary_text[:200]}...")
            else:
                print("❌ Failed to generate trade summary metrics")
            
        except Exception as e:
            print(f"❌ Failed to generate trade summary: {e}")
            import traceback
            print(f"❌ Traceback: {traceback.format_exc()}")
    
    def generate_performance_charts(self):
        """Generate performance charts for deep analysis"""
        try:
            import matplotlib.pyplot as plt
            import numpy as np
            
            if not self.trades:
                return
            
            # Create performance chart
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))
            
            # Calculate cumulative P&L
            cumulative_pnl = []
            running_total = 0
            trade_numbers = []
            
            for i, trade in enumerate(self.trades):
                running_total += trade.get('pnl', 0)
                cumulative_pnl.append(running_total)
                trade_numbers.append(i + 1)
            
            # Plot cumulative P&L
            ax1.plot(trade_numbers, cumulative_pnl, 'b-', linewidth=2, label='Cumulative P&L')
            ax1.set_title('Cumulative Profit/Loss Over Time')
            ax1.set_xlabel('Trade Number')
            ax1.set_ylabel('Cumulative P&L (USDT)')
            ax1.grid(True, alpha=0.3)
            ax1.legend()
            
            # Plot individual trades
            pnl_values = [trade.get('pnl', 0) for trade in self.trades]
            colors = ['green' if pnl > 0 else 'red' for pnl in pnl_values]
            
            ax2.scatter(trade_numbers, pnl_values, c=colors, alpha=0.7, s=50)
            ax2.set_title('Individual Trade P&L')
            ax2.set_xlabel('Trade Number')
            ax2.set_ylabel('P&L (USDT)')
            ax2.grid(True, alpha=0.3)
            ax2.axhline(y=0, color='black', linestyle='-', alpha=0.5)
            
            plt.tight_layout()
            plt.show()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate performance charts: {e}")
    
    def analyze_trades(self):
        """Analyze trading patterns from database"""
        try:
            with sqlite3.connect("trading.db") as conn:
                cursor = conn.cursor()
                
                # Get detailed analysis
                cursor.execute("""
                    SELECT 
                        p.symbol,
                        p.side,
                        p.entry_price,
                        p.quantity,
                        p.opened_at,
                        p.status,
                        e.event_type,
                        e.trigger_price,
                        e.triggered_at
                    FROM positions p
                    LEFT JOIN events e ON p.id = e.position_id
                    ORDER BY p.opened_at DESC
                """)
                
                results = cursor.fetchall()
                
                # Display analysis in the analysis tab
                self.analysis_text.delete(1.0, tk.END)
                self.analysis_text.insert(tk.END, "🔍 TRADE ANALYSIS RESULTS\n")
                self.analysis_text.insert(tk.END, "=" * 60 + "\n\n")
                
                if results:
                    for row in results:
                        symbol, side, entry_price, quantity, opened_at, status, event_type, trigger_price, triggered_at = row
                        
                        self.analysis_text.insert(tk.END, f"Symbol: {symbol}\n")
                        self.analysis_text.insert(tk.END, f"Side: {side}\n")
                        self.analysis_text.insert(tk.END, f"Entry: {entry_price}\n")
                        self.analysis_text.insert(tk.END, f"Quantity: {quantity}\n")
                        self.analysis_text.insert(tk.END, f"Status: {status}\n")
                        
                        if event_type:
                            self.analysis_text.insert(tk.END, f"Exit: {event_type} @ {trigger_price}\n")
                            self.analysis_text.insert(tk.END, f"Triggered: {triggered_at}\n")
                            
                            # Calculate P&L
                            if side == "BUY":
                                pnl = (float(trigger_price) - float(entry_price)) * float(quantity)
                            else:
                                pnl = (float(entry_price) - float(trigger_price)) * float(quantity)
                            
                            self.analysis_text.insert(tk.END, f"P&L: {pnl:.2f} USDT\n")
                        
                        self.analysis_text.insert(tk.END, "-" * 40 + "\n")
                else:
                    self.analysis_text.insert(tk.END, "No trading data found.\n")
                    self.analysis_text.insert(tk.END, "Start trading to see analysis results.\n")
                
        except Exception as e:
            self.analysis_text.delete(1.0, tk.END)
            self.analysis_text.insert(tk.END, f"Error in analysis: {e}\n")
    
    def refresh_database_analysis(self):
        """Refresh database analysis"""
        self.analyze_trades()
    
    def export_database_analysis(self):
        """Export database analysis to file"""
        try:
            with sqlite3.connect("trading.db") as conn:
                cursor = conn.cursor()
                
                # Get comprehensive statistics
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total_positions,
                        SUM(CASE WHEN status = 'CLOSED' THEN 1 ELSE 0 END) as closed_positions,
                        SUM(CASE WHEN status = 'OPEN' THEN 1 ELSE 0 END) as open_positions
                    FROM positions
                """)
                stats = cursor.fetchone()
                
                # Get SL/TP events
                cursor.execute("""
                    SELECT 
                        event_type,
                        COUNT(*) as count
                    FROM events 
                    GROUP BY event_type
                """)
                events = cursor.fetchall()
                
                # Generate report
                report = f"""
📊 TRADING REPORT
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
{'='*50}

Trading Summary:
- Total Positions: {stats[0] if stats[0] else 0}
- Closed Positions: {stats[1] if stats[1] else 0}
- Open Positions: {stats[2] if stats[2] else 0}

SL/TP Events:
"""
                for event_type, count in events:
                    report += f"- {event_type}: {count}\n"
                
                report += f"""
Win Rate: {((stats[1] or 0) / (stats[0] or 1)) * 100:.1f}% if stats[0] else 0

Recommendations:
- Focus on risk management
- Analyze losing trades for patterns
- Track your emotional state during trades
"""
                
                # Save to file
                filename = f"trading_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                with open(filename, 'w') as f:
                    f.write(report)
                
                messagebox.showinfo("Success", f"Analysis exported to {filename}")
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export analysis: {e}")

    def run(self):
        """Start the application"""
        # Setup cleanup on window close
        def on_closing():
            if is_production():
                memory_optimizer.clear_matplotlib_cache()
                memory_optimizer.cleanup_temp_files()
            self.root.destroy()
        
        self.root.protocol("WM_DELETE_WINDOW", on_closing)
        self.root.mainloop()

if __name__ == "__main__":
    app = EnhancedTradeJournalV2()
    try:
        app.run()
    except Exception as e:
        log_error("Application error", e)
        if not is_production():
            raise