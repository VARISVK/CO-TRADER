import sqlite3
from datetime import datetime
from typing import Optional, Tuple

DB_FILE = "trading.db"

def init_db():
    """Initialize database with proper schema for position and order tracking"""
    with sqlite3.connect(DB_FILE) as conn:
        cur = conn.cursor()
        
        # Positions table - tracks open positions
        cur.execute("""
            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                entry_price REAL NOT NULL,
                quantity REAL NOT NULL,
                opened_at TEXT NOT NULL,
                closed_at TEXT,
                status TEXT DEFAULT 'OPEN'
            )
        """)
        
        # Orders table - tracks all orders and their relationships
        cur.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER UNIQUE NOT NULL,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                order_type TEXT NOT NULL,
                price REAL,
                quantity REAL NOT NULL,
                status TEXT NOT NULL,
                position_id INTEGER,
                order_relationship TEXT,  -- 'ENTRY', 'STOP_LOSS', 'TAKE_PROFIT'
                stop_price REAL,
                created_at TEXT NOT NULL,
                filled_at TEXT,
                filled_price REAL,
                FOREIGN KEY (position_id) REFERENCES positions (id)
            )
        """)
        
        # Events table - tracks SL/TP triggers
        cur.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                position_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,  -- 'STOP_LOSS', 'TAKE_PROFIT'
                trigger_price REAL NOT NULL,
                triggered_at TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders (id),
                FOREIGN KEY (position_id) REFERENCES positions (id)
            )
        """)
        
        conn.commit()

def insert_position(symbol: str, side: str, entry_price: float, quantity: float) -> int:
    """Insert a new position and return its ID"""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.execute("""
            INSERT INTO positions (symbol, side, entry_price, quantity, opened_at) 
            VALUES (?, ?, ?, ?, ?)
        """, (symbol, side, entry_price, quantity, datetime.utcnow().isoformat()))
        conn.commit()
        return cursor.lastrowid

def insert_order(order_id: int, symbol: str, side: str, order_type: str, 
                price: float, quantity: float, status: str, 
                position_id: Optional[int] = None, order_relationship: Optional[str] = None,
                stop_price: Optional[float] = None) -> int:
    """Insert a new order and return its ID"""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.execute("""
            INSERT INTO orders (order_id, symbol, side, order_type, price, quantity, status, 
                              position_id, order_relationship, stop_price, created_at) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (order_id, symbol, side, order_type, price, quantity, status, 
               position_id, order_relationship, stop_price, datetime.utcnow().isoformat()))
        conn.commit()
        return cursor.lastrowid

def update_order_fill(order_id: int, filled_price: float):
    """Update order when it gets filled"""
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            UPDATE orders 
            SET status = 'FILLED', filled_at = ?, filled_price = ?
            WHERE order_id = ?
        """, (datetime.utcnow().isoformat(), filled_price, order_id))
        conn.commit()

def get_open_position(symbol: str) -> Optional[Tuple[int, str, float, float]]:
    """Get the current open position for a symbol. Returns (position_id, side, entry_price, quantity) or None"""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.execute("""
            SELECT id, side, entry_price, quantity 
            FROM positions 
            WHERE symbol = ? AND status = 'OPEN'
            ORDER BY opened_at DESC 
            LIMIT 1
        """, (symbol,))
        return cursor.fetchone()

def get_orders_for_position(position_id: int) -> list:
    """Get all orders for a specific position"""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.execute("""
            SELECT order_id, side, order_type, order_relationship, stop_price, status
            FROM orders 
            WHERE position_id = ?
            ORDER BY created_at
        """, (position_id,))
        return cursor.fetchall()

def detect_event_type(symbol: str, side: str, fill_price: float, order_relationship: str) -> str:
    """Determine if this is a SL or TP based on order relationship"""
    if order_relationship == "STOP_LOSS":
        return "STOP_LOSS"
    elif order_relationship == "TAKE_PROFIT":
        return "TAKE_PROFIT"
    else:
        return "UNKNOWN"

def insert_event(order_id: int, position_id: int, event_type: str, trigger_price: float):
    """Insert a new event (SL/TP trigger)"""
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            INSERT INTO events (order_id, position_id, event_type, trigger_price, triggered_at)
            VALUES (?, ?, ?, ?, ?)
        """, (order_id, position_id, event_type, trigger_price, datetime.utcnow().isoformat()))
        conn.commit()

def close_position(position_id: int):
    """Mark a position as closed"""
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            UPDATE positions 
            SET status = 'CLOSED', closed_at = ?
            WHERE id = ?
        """, (datetime.utcnow().isoformat(), position_id))
        conn.commit()
