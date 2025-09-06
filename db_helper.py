# backend/db_helper.py
import sqlite3
from datetime import datetime

DB_FILE = "knowyourtool.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(''' 
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            description TEXT,
            logo_url TEXT,
            source TEXT,
            timestamp TEXT
        )
    ''')
    conn.commit()
    conn.close()

def add_history(name, description, logo_url=None, source="wiki"):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    ts = datetime.utcnow().isoformat()
    c.execute(
        "INSERT INTO history (name, description, logo_url, source, timestamp) VALUES (?, ?, ?, ?, ?)",
        (name, description, logo_url, source, ts)
    )
    conn.commit()
    conn.close()

def get_recent(n=5):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, description, logo_url, source, timestamp FROM history ORDER BY id DESC LIMIT ?", (n,))
    rows = c.fetchall()
    conn.close()
    return [
        {"name": row[0], "description": row[1], "logo": row[2], "source": row[3], "timestamp": row[4]}
        for row in rows
    ]

def get_history():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, description, logo_url, source, timestamp FROM history ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    return [
        {"name": row[0], "description": row[1], "logo": row[2], "source": row[3], "timestamp": row[4]}
        for row in rows
    ]

def clear_history():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM history")
    conn.commit()
    conn.close()
