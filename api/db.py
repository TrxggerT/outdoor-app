"""MySQL helpers. Reads the same env vars your PHP db.php used."""
import os

import mysql.connector


def _ssl_options():
    """Cloud databases like TiDB require an encrypted connection.
    Set DB_SSL=true to turn it on (leave it off for local MySQL/XAMPP)."""
    if os.getenv("DB_SSL", "").strip().lower() not in ("1", "true", "yes"):
        return {}
    import certifi

    return {
        "ssl_disabled": False,
        # Uses certifi's trusted CA list unless you point DB_SSL_CA at a file
        "ssl_ca": os.getenv("DB_SSL_CA") or certifi.where(),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }


def get_conn():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "logindb"),
        **_ssl_options(),
    )


def fetch_all(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()


def fetch_one(sql, params=()):
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    """Run an INSERT/UPDATE/DELETE. Returns (lastrowid, rowcount)."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid, cur.rowcount
    finally:
        conn.close()