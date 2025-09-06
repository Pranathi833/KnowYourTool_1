import sqlite3
from datetime import datetime
from tools_data import INITIAL_TOOLS

DB_FILE = "knowyourtool.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS tools (
            name TEXT PRIMARY KEY,
            description TEXT,
            logo_url TEXT,
            source TEXT
        )
    ''')
    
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
    
    # Preload initial tools
    for name, desc in INITIAL_TOOLS.items():
        c.execute("INSERT OR IGNORE INTO tools (name, description, source) VALUES (?, ?, ?)", (name, desc, "Initial"))
    
    conn.commit()
    conn.close()

def get_tool(name):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, description, logo_url, source FROM tools WHERE name=?", (name,))
    row = c.fetchone()
    conn.close()
    if row:
        return {
            "name": row[0],
            "description": row[1],
            "logo_url": row[2],
            "source": row[3]
        }
    return None

def save_tool(name, description, logo_url, source):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO tools (name, description, logo_url, source) VALUES (?, ?, ?, ?)", 
              (name, description, logo_url, source))
    conn.commit()
    conn.close()

def add_history(name, description, logo_url=None, source="wiki"):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    ts = datetime.utcnow().isoformat()
    c.execute("INSERT INTO history (name, description, logo_url, source, timestamp) VALUES (?, ?, ?, ?, ?)", 
              (name, description, logo_url, source, ts))
    conn.commit()
    conn.close()

def get_recent(n=5):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, description, logo_url, source, timestamp FROM history ORDER BY id DESC LIMIT ?", (n,))
    rows = c.fetchall()
    conn.close()
    results = [
        {
            "name": row[0],
            "description": row[1],
            "logo_url": row[2],
            "source": row[3],
            "timestamp": row[4]
        } for row in rows
    ]
    return results

def get_recent(n=5):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, description, logo_url, source, timestamp FROM history ORDER BY id DESC LIMIT ?", (n,))
    rows = c.fetchall()
    conn.close()
    results = [
        {
            "name": row[0],
            "description": row[1],
            "logo_url": row[2],
            "source": row[3],
            "timestamp": row[4]
        } for row in rows
    ]
    return results

def get_history():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, description, logo_url, source, timestamp FROM history ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    return [
        {
            "name": row[0],
            "description": row[1],
            "logo_url": row[2],
            "source": row[3],
            "timestamp": row[4]
        } for row in rows
    ]