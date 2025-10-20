import sqlite3
import pathlib
from datetime import datetime

DB_FILE = pathlib.Path("trading.db")

def init_enhanced_database():
    """Initialize enhanced database with position lifecycle tracking"""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Drop old tables if they exist
    cursor.execute("DROP TABLE IF EXISTS events")
    cursor.execute("DROP TABLE IF EXISTS positions")
    
    # Create enhanced positions table
    cursor.execute("""
        CREATE TABLE positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            position_type TEXT NOT NULL,  -- LONG or SHORT
            status TEXT NOT NULL,         -- OPEN, PARTIAL, CLOSED
            entry_price REAL NOT NULL,
            current_price REAL,
            total_quantity REAL NOT NULL,
            remaining_quantity REAL NOT NULL,
            realized_pnl REAL DEFAULT 0.0,
            unrealized_pnl REAL DEFAULT 0.0,
            opened_at TIMESTAMP NOT NULL,
            closed_at TIMESTAMP,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            entry_orders TEXT,           -- JSON array of entry order IDs
            exit_orders TEXT,            -- JSON array of exit order IDs
            notes TEXT
        )
    """)
    
    # Create position events table
    cursor.execute("""
        CREATE TABLE position_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            position_id INTEGER NOT NULL,
            event_type TEXT NOT NULL,    -- POSITION_OPENED, POSITION_ADDED, POSITION_PARTIAL_CLOSE, POSITION_CLOSED
            order_id TEXT NOT NULL,
            order_side TEXT NOT NULL,    -- BUY or SELL
            order_price REAL NOT NULL,
            order_quantity REAL NOT NULL,
            order_amount REAL NOT NULL,
            realized_pnl REAL DEFAULT 0.0,
            triggered_at TIMESTAMP NOT NULL,
            notes TEXT,
            FOREIGN KEY (position_id) REFERENCES positions (id)
        )
    """)
    
    # Create order tracking table
    cursor.execute("""
        CREATE TABLE order_tracking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT UNIQUE NOT NULL,
            symbol TEXT NOT NULL,
            side TEXT NOT NULL,
            order_type TEXT NOT NULL,
            price REAL NOT NULL,
            quantity REAL NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            filled_at TIMESTAMP,
            position_id INTEGER,
            is_entry BOOLEAN DEFAULT FALSE,
            is_exit BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (position_id) REFERENCES positions (id)
        )
    """)
    
    # Create indexes for better performance
    cursor.execute("CREATE INDEX idx_positions_symbol ON positions(symbol)")
    cursor.execute("CREATE INDEX idx_positions_status ON positions(status)")
    cursor.execute("CREATE INDEX idx_position_events_position_id ON position_events(position_id)")
    cursor.execute("CREATE INDEX idx_order_tracking_order_id ON order_tracking(order_id)")
    cursor.execute("CREATE INDEX idx_order_tracking_symbol ON order_tracking(symbol)")
    
    conn.commit()
    conn.close()
    print("✅ Enhanced database schema initialized successfully!")

if __name__ == "__main__":
    init_enhanced_database()













