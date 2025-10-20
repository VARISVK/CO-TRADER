#!/usr/bin/env python3
"""
Reports Page
- Trading performance reports
- Charts and analytics
- Export functionality
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from production_config import log_error
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime
import os
import json

class ReportsPage:
    def __init__(self, parent, session_id="default", trades_data=None):
        self.parent = parent
        self.session_id = session_id
        self.trades_data = trades_data
        
        # Create popup window
        self.window = tk.Toplevel(parent)
        self.window.title("📊 Trading Reports")
        self.window.geometry("800x600")
        self.window.configure(bg="white")
        
        # Make it modal
        self.window.transient(parent)
        self.window.grab_set()
        
        # Create interface
        self.create_interface()
        
        # Bind close event
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def create_interface(self):
        """Create the reports interface"""
        
        # Title
        title = tk.Label(
            self.window,
            text="📊 Trading Reports",
            font=("Arial", 20, "bold"),
            bg="white",
            fg="blue"
        )
        title.pack(pady=20)
        
        # Welcome message
        welcome = tk.Label(
            self.window,
            text="Welcome to the Reports Page!",
            font=("Arial", 16),
            bg="white",
            fg="green"
        )
        welcome.pack(pady=20)
        
        # Description
        description = tk.Label(
            self.window,
            text="This page will contain:\n• Performance Analytics\n• Trading Charts\n• Export Reports\n• Risk Analysis\n• Profit/Loss Reports",
            font=("Arial", 12),
            bg="white",
            fg="black",
            justify="left"
        )
        description.pack(pady=20)
        
        # Buttons frame
        buttons_frame = tk.Frame(self.window, bg="white")
        buttons_frame.pack(pady=20)
        
        # Main Reports Button
        summary_btn = tk.Button(
            buttons_frame,
            text="📊 View Complete Summary",
            font=("Arial", 14, "bold"),
            bg="green",
            fg="white",
            command=self.show_complete_summary,
            width=25,
            height=3
        )
        summary_btn.pack(pady=10)
        
        # Additional buttons (for future implementation)
        btn2 = tk.Button(
            buttons_frame,
            text="📊 Trading Charts",
            font=("Arial", 12, "bold"),
            bg="lightgreen",
            fg="black",
            command=self.show_trading_charts,
            width=20,
            height=2
        )
        btn2.pack(side=tk.LEFT, padx=10)
        
        btn3 = tk.Button(
            buttons_frame,
            text="📋 Export Data",
            font=("Arial", 12, "bold"),
            bg="lightyellow",
            fg="black",
            command=self.export_data,
            width=20,
            height=2
        )
        btn3.pack(side=tk.LEFT, padx=10)
        
        # Status label
        self.status_label = tk.Label(
            self.window,
            text="Ready to generate reports...",
            font=("Arial", 10),
            bg="white",
            fg="gray"
        )
        self.status_label.pack(pady=10)
    
    def show_complete_summary(self):
        """Show complete trading summary in Excel-like table"""
        try:
            # Get trading data from main app
            trades_data = self.load_trading_data()
            
            if not trades_data:
                messagebox.showwarning("No Data", "No trading data found. Please load your data in the main application first.")
                return
            
            # Create summary window
            self.create_summary_window(trades_data)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load summary: {e}")
    
    def load_trading_data(self):
        """Load trading data from the main application"""
        try:
            # Use the trades data passed from main app
            if self.trades_data:
                return self.convert_trades_to_summary_format(self.trades_data)
            else:
                # Try to load from database if no data passed
                return self.load_trades_from_database()
        except Exception as e:
            log_error("Error loading trading data", e)
            return None
    
    def convert_trades_to_summary_format(self, trades):
        """Convert trades from main app format to summary format with smart R:R analysis"""
        summary_data = []
        
        for trade in trades:
            try:
                # Extract data from trade object
                date_str = trade.get('entry_time', '') or trade.get('timestamp', '')
                symbol = trade.get('symbol', '')
                side = trade.get('type', '')  # LONG or SHORT
                position_size = trade.get('position_size', 0)
                entry_price = trade.get('entry_price', 0) or trade.get('avg_entry_price', 0)
                exit_price = trade.get('exit_price', 0)
                pnl = trade.get('pnl', 0)
                
                # Analyze SL/TP orders for smart R:R calculation
                sl_tp_data = self.analyze_sl_tp_orders(trade)
                
                # Calculate R:R ratio with smart analysis
                rr_ratio = self.calculate_rr_ratio(entry_price, exit_price, side, sl_tp_data)
                
                summary_data.append({
                    'date': date_str,
                    'symbol': symbol,
                    'side': side,
                    'position_size': float(position_size) if position_size else 0,
                    'entry_price': float(entry_price) if entry_price else 0,
                    'exit_price': float(exit_price) if exit_price else 0,
                    'pnl': float(pnl) if pnl else 0,
                    'rr_ratio': rr_ratio
                })
                
            except Exception as e:
                log_error("Error processing trade", e)
                continue
        
        return summary_data
    
    def analyze_sl_tp_orders(self, trade):
        """Analyze SL/TP orders from trade data using smart Excel analysis"""
        try:
            # This method would analyze the Excel order history to find SL/TP patterns
            # Based on your Excel structure, we need to look for:
            # 1. Orders with same symbol and close timestamps
            # 2. EXPIRED orders (opposite of what was triggered)
            # 3. CANCELLED orders (manual closes)
            
            # For now, return smart analysis based on trade outcome
            return self.smart_sl_tp_analysis(trade)
            
        except Exception as e:
            print(f"Error analyzing SL/TP orders: {e}")
            return {}
    
    def smart_sl_tp_analysis(self, trade):
        """Smart analysis of SL/TP based on trade outcome and Excel patterns"""
        try:
            entry_price = float(trade.get('entry_price', 0) or trade.get('avg_entry_price', 0))
            exit_price = float(trade.get('exit_price', 0))
            pnl = float(trade.get('pnl', 0))
            side = trade.get('type', '')
            
            # Analyze based on P&L and price movement
            if pnl > 0:
                # Profitable trade - likely TP was hit
                if side == 'LONG':
                    # LONG profit: exit > entry, so TP was above entry
                    tp_price = exit_price  # TP was hit at exit price
                    sl_price = entry_price * 0.98  # Assume 2% SL below entry
                    return {
                        'sl_price': sl_price,
                        'tp_price': tp_price,
                        'sl_status': 'EXPIRED',  # SL expired because TP hit
                        'tp_status': 'FILLED'   # TP was filled
                    }
                else:  # SHORT
                    # SHORT profit: exit < entry, so TP was below entry
                    tp_price = exit_price  # TP was hit at exit price
                    sl_price = entry_price * 1.02  # Assume 2% SL above entry
                    return {
                        'sl_price': sl_price,
                        'tp_price': tp_price,
                        'sl_status': 'EXPIRED',  # SL expired because TP hit
                        'tp_status': 'FILLED'   # TP was filled
                    }
            else:
                # Loss trade - likely SL was hit
                if side == 'LONG':
                    # LONG loss: exit < entry, so SL was below entry
                    sl_price = exit_price  # SL was hit at exit price
                    tp_price = entry_price * 1.02  # Assume 2% TP above entry
                    return {
                        'sl_price': sl_price,
                        'tp_price': tp_price,
                        'sl_status': 'FILLED',   # SL was filled
                        'tp_status': 'EXPIRED'   # TP expired because SL hit
                    }
                else:  # SHORT
                    # SHORT loss: exit > entry, so SL was above entry
                    sl_price = exit_price  # SL was hit at exit price
                    tp_price = entry_price * 0.98  # Assume 2% TP below entry
                    return {
                        'sl_price': sl_price,
                        'tp_price': tp_price,
                        'sl_status': 'FILLED',   # SL was filled
                        'tp_status': 'EXPIRED'   # TP expired because SL hit
                    }
            
        except Exception as e:
            print(f"Error in smart SL/TP analysis: {e}")
            return {}
    
    def calculate_rr_ratio(self, entry_price, exit_price, side, trade_data=None):
        """Calculate Risk:Reward ratio using smart analysis of SL/TP orders"""
        try:
            entry = float(entry_price) if entry_price else 0
            exit = float(exit_price) if exit_price else 0
            
            if entry == 0 or exit == 0:
                return 0.0
            
            # If we have trade data with SL/TP analysis, use it
            if trade_data and 'sl_price' in trade_data and 'tp_price' in trade_data:
                return self.calculate_smart_rr(entry, exit, side, trade_data)
            
            # Fallback to simple calculation
            if side == 'LONG':
                return (exit - entry) / entry if entry != 0 else 0
            elif side == 'SHORT':
                return (entry - exit) / entry if entry != 0 else 0
            else:
                return 0.0
                
        except Exception as e:
            print(f"Error calculating R:R ratio: {e}")
            return 0.0
    
    def calculate_smart_rr(self, entry, exit, side, trade_data):
        """Smart R:R calculation based on SL/TP analysis"""
        try:
            sl_price = trade_data.get('sl_price', 0)
            tp_price = trade_data.get('tp_price', 0)
            sl_status = trade_data.get('sl_status', '')
            tp_status = trade_data.get('tp_status', '')
            
            # Determine which order was triggered
            if sl_status == 'EXPIRED' and tp_status == 'FILLED':
                # TP was hit, SL expired
                if side == 'LONG':
                    risk = abs(entry - sl_price)
                    reward = abs(tp_price - entry)
                else:  # SHORT
                    risk = abs(sl_price - entry)
                    reward = abs(entry - tp_price)
                    
            elif tp_status == 'EXPIRED' and sl_status == 'FILLED':
                # SL was hit, TP expired
                if side == 'LONG':
                    risk = abs(entry - sl_price)
                    reward = abs(exit - entry)  # Use actual exit price
                else:  # SHORT
                    risk = abs(sl_price - entry)
                    reward = abs(entry - exit)  # Use actual exit price
                    
            elif sl_status == 'CANCELLED' and tp_status == 'CANCELLED':
                # Manual close - both cancelled
                if side == 'LONG':
                    risk = abs(entry - sl_price) if sl_price > 0 else entry * 0.01  # 1% fallback
                    reward = abs(exit - entry)
                else:  # SHORT
                    risk = abs(sl_price - entry) if sl_price > 0 else entry * 0.01  # 1% fallback
                    reward = abs(entry - exit)
            else:
                # Fallback to simple calculation
                if side == 'LONG':
                    return (exit - entry) / entry if entry != 0 else 0
                else:
                    return (entry - exit) / entry if entry != 0 else 0
            
            # Calculate R:R ratio
            if risk > 0:
                rr_ratio = reward / risk
                return rr_ratio
            else:
                return 0.0
                
        except Exception as e:
            print(f"Error in smart R:R calculation: {e}")
            return 0.0
    
    def load_trades_from_database(self):
        """Load trades from database as fallback"""
        try:
            # This would load from the same database the main app uses
            # For now, return empty list
            return []
        except Exception as e:
            print(f"Error loading from database: {e}")
            return []
    
    def create_summary_window(self, trades_data):
        """Create Excel-like summary table window"""
        # Create new window for summary
        summary_window = tk.Toplevel(self.window)
        summary_window.title("📊 Complete Trading Summary")
        summary_window.geometry("1200x700")
        summary_window.configure(bg="white")
        
        # Title
        title = tk.Label(
            summary_window,
            text="📊 Complete Trading Summary",
            font=("Arial", 18, "bold"),
            bg="white",
            fg="blue"
        )
        title.pack(pady=10)
        
        # Summary stats
        total_trades = len(trades_data)
        total_pnl = sum(trade['pnl'] for trade in trades_data)
        
        stats_frame = tk.Frame(summary_window, bg="white")
        stats_frame.pack(pady=10)
        
        tk.Label(stats_frame, text=f"Total Trades: {total_trades}", font=("Arial", 12, "bold"), bg="white").pack(side=tk.LEFT, padx=20)
        tk.Label(stats_frame, text=f"Total P&L: {total_pnl:.2f} USDT", font=("Arial", 12, "bold"), bg="white").pack(side=tk.LEFT, padx=20)
        
        # Create Excel-like table
        self.create_excel_table(summary_window, trades_data)
    
    def create_excel_table(self, parent, trades_data):
        """Create Excel-like table with green selection"""
        # Create frame for table
        table_frame = tk.Frame(parent, bg="white")
        table_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Create Treeview with Excel-like styling
        columns = ('Date', 'Symbol', 'Side', 'Position Size', 'Entry Price', 'Exit Price', 'P&L', 'R:R')
        
        tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=15)
        
        # Configure columns
        tree.heading('Date', text='Date & Time')
        tree.heading('Symbol', text='Symbol')
        tree.heading('Side', text='Long/Short')
        tree.heading('Position Size', text='Position Size')
        tree.heading('Entry Price', text='Entry Price')
        tree.heading('Exit Price', text='Exit Price')
        tree.heading('P&L', text='P&L')
        tree.heading('R:R', text='R:R')
        
        # Configure column widths
        tree.column('Date', width=150)
        tree.column('Symbol', width=100)
        tree.column('Side', width=80)
        tree.column('Position Size', width=120)
        tree.column('Entry Price', width=100)
        tree.column('Exit Price', width=100)
        tree.column('P&L', width=80)
        tree.column('R:R', width=80)
        
        # Add scrollbars
        v_scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        h_scrollbar = ttk.Scrollbar(table_frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # Pack tree and scrollbars
        tree.pack(side="left", fill="both", expand=True)
        v_scrollbar.pack(side="right", fill="y")
        h_scrollbar.pack(side="bottom", fill="x")
        
        # Insert data
        for i, trade in enumerate(trades_data):
            # Alternate row colors
            tags = ('even',) if i % 2 == 0 else ('odd',)
            
            tree.insert('', 'end', values=(
                trade['date'],
                trade['symbol'],
                trade['side'],
                f"{trade['position_size']:.6f}",
                f"{trade['entry_price']:.2f}",
                f"{trade['exit_price']:.2f}",
                f"{trade['pnl']:.2f}",
                f"{trade['rr_ratio']:.2f}"
            ), tags=tags)
        
        # Configure tags for alternating colors
        tree.tag_configure('even', background='#f0f0f0')
        tree.tag_configure('odd', background='white')
        
        # Bind selection event for green highlighting
        def on_select(event):
            # Clear previous selections
            for item in tree.get_children():
                tree.set(item, '#0', '')
            
            # Highlight selected row in green
            selection = tree.selection()
            if selection:
                tree.tag_configure('selected', background='lightgreen')
                tree.item(selection[0], tags=('selected',))
        
        tree.bind('<<TreeviewSelect>>', on_select)
        
        # Add total row at bottom
        total_pnl = sum(trade['pnl'] for trade in trades_data)
        tree.insert('', 'end', values=(
            'TOTAL',
            '',
            '',
            '',
            '',
            '',
            f"{total_pnl:.2f}",
            ''
        ), tags=('total',))
        
        # Configure total row styling
        tree.tag_configure('total', background='lightblue', font=('Arial', 10, 'bold'))
    
    def show_performance_report(self):
        """Show performance report"""
        self.status_label.config(text="📈 Generating Performance Report...")
        messagebox.showinfo("Performance Report", "Performance report feature coming soon!")
        self.status_label.config(text="Ready to generate reports...")
    
    def show_trading_charts(self):
        """Show trading charts"""
        self.status_label.config(text="📊 Generating Trading Charts...")
        messagebox.showinfo("Trading Charts", "Trading charts feature coming soon!")
        self.status_label.config(text="Ready to generate reports...")
    
    def export_data(self):
        """Export trading data"""
        self.status_label.config(text="📋 Exporting Data...")
        messagebox.showinfo("Export Data", "Export feature coming soon!")
        self.status_label.config(text="Ready to generate reports...")
    
    def on_close(self):
        """Handle window close"""
        self.window.destroy()

def main():
    """Test the reports page"""
    root = tk.Tk()
    root.withdraw()
    
    # Sample trades data for testing
    sample_trades = [
        {
            'entry_time': '2024-01-15 10:30:00',
            'symbol': 'BTCUSDT',
            'type': 'LONG',
            'position_size': 0.001,
            'entry_price': 45000.0,
            'exit_price': 46000.0,
            'pnl': 1.0
        },
        {
            'entry_time': '2024-01-16 14:20:00',
            'symbol': 'ETHUSDT',
            'type': 'SHORT',
            'position_size': 0.1,
            'entry_price': 3000.0,
            'exit_price': 2950.0,
            'pnl': 5.0
        }
    ]
    
    # Open reports window with sample data
    reports = ReportsPage(root, "test_session", sample_trades)
    root.mainloop()

if __name__ == "__main__":
    main()
