import sqlite3
import bcrypt
from datetime import datetime

DB_NAME = "cybersafe.db"

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # Users table with Brute Force Protection & RBAC
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'family',
            failed_attempts INTEGER DEFAULT 0,
            lockout_until TEXT DEFAULT NULL
        )
    """)

    # Sensor Data table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sensor_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            temperature REAL,
            gas_level INTEGER,
            pir_motion INTEGER,
            door_status TEXT,
            timestamp TEXT
        )
    """)

    # Device States & Security Mode table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS device_states (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            light TEXT DEFAULT 'OFF',
            fan TEXT DEFAULT 'OFF',
            smart_lock TEXT DEFAULT 'LOCKED',
            security_mode TEXT DEFAULT 'HOME'
        )
    """)

    # Security Alerts & Logs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS security_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            message TEXT NOT NULL,
            severity TEXT DEFAULT 'INFO',
            timestamp TEXT NOT NULL
        )
    """)

    # Default Device State row
    cursor.execute("""
        INSERT OR IGNORE INTO device_states (id, light, fan, smart_lock, security_mode)
        VALUES (1, 'OFF', 'OFF', 'LOCKED', 'HOME')
    """)

    # Default Users (admin / admin123 and family / family123)
    default_users = [
        ("admin", "admin123", "admin"),
        ("family", "family123", "family")
    ]
    for username, plain_pw, role in default_users:
        pw_hash = bcrypt.hashpw(plain_pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        cursor.execute("""
            INSERT OR IGNORE INTO users (username, password_hash, role)
            VALUES (?, ?, ?)
        """, (username, pw_hash, role))

    conn.commit()
    conn.close()

def log_event(event_type, message, severity="INFO"):
    conn = get_db()
    cursor = conn.cursor()
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO security_logs (event_type, message, severity, timestamp)
        VALUES (?, ?, ?, ?)
    """, (event_type, message, severity, ts))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully with default users (admin/admin123, family/family123).")
