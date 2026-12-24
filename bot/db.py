"""SQLite: videolar tahlili, suhbatlar tarixi, qayta ishlangan xabarlar, qo'shimcha qonunlar."""
import json
import os
import sqlite3
import threading
import time

from . import config

_lock = threading.Lock()
os.makedirs(os.path.dirname(config.DB_PATH) or ".", exist_ok=True)
_conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
_conn.row_factory = sqlite3.Row

_conn.executescript(
    """
CREATE TABLE IF NOT EXISTS media (
    media_id TEXT PRIMARY KEY,
    media_type TEXT, caption TEXT, permalink TEXT, timestamp TEXT,
    transcript TEXT, analysis TEXT, status TEXT, updated REAL
);
CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, ts REAL);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread TEXT, role TEXT, text TEXT, ts REAL
);
CREATE INDEX IF NOT EXISTS history_thread ON history(thread, id);
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, channel TEXT, username TEXT, media_id TEXT,
    question TEXT, reply TEXT, temperature TEXT, phone TEXT, note TEXT
);
CREATE TABLE IF NOT EXISTS rules (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS sent (mid TEXT PRIMARY KEY, ts REAL);
CREATE TABLE IF NOT EXISTS takeover (thread TEXT PRIMARY KEY, until REAL);
"""
)
_conn.commit()


def q(sql, args=()):
    with _lock:
        cur = _conn.execute(sql, args)
        _conn.commit()
        return cur.fetchall()


# --- dedupe ---
def first_time(key: str) -> bool:
    """True faqat birinchi marta ko'rilganda (bir xabarga ikki marta javob bermaslik)."""
    with _lock:
        try:
            _conn.execute("INSERT INTO seen(key, ts) VALUES(?, ?)", (key, time.time()))
            _conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False


# --- media ---
def get_media(media_id: str):
    rows = q("SELECT * FROM media WHERE media_id=?", (media_id,))
    return dict(rows[0]) if rows else None


def upsert_media(media_id: str, **fields):
    fields["updated"] = time.time()
    existing = get_media(media_id)
    if existing is None:
        cols = ["media_id"] + list(fields)
        q(
            f"INSERT INTO media({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
            [media_id] + list(fields.values()),
        )
    else:
        sets = ",".join(f"{k}=?" for k in fields)
        q(f"UPDATE media SET {sets} WHERE media_id=?", list(fields.values()) + [media_id])


def recent_media(limit=15):
    return [dict(r) for r in q(
        "SELECT * FROM media WHERE status='done' ORDER BY timestamp DESC LIMIT ?", (limit,))]


# --- history ---
def add_history(thread: str, role: str, text: str):
    q("INSERT INTO history(thread, role, text, ts) VALUES(?,?,?,?)", (thread, role, text, time.time()))


def get_history(thread: str, limit=14):
    rows = q("SELECT role, text, ts FROM history WHERE thread=? ORDER BY id DESC LIMIT ?", (thread, limit))
    return [dict(r) for r in reversed(rows)]


# --- leads log ---
def log_lead(**kw):
    cols = list(kw)
    q(f"INSERT INTO leads(ts,{','.join(cols)}) VALUES(?,{','.join('?' * len(cols))})",
      [time.time()] + list(kw.values()))


def leads_since(ts: float):
    return [dict(r) for r in q("SELECT * FROM leads WHERE ts>=? ORDER BY ts", (ts,))]


# --- owner rules ---
def add_rule(text: str):
    q("INSERT INTO rules(text, ts) VALUES(?,?)", (text, time.time()))


def list_rules():
    return [dict(r) for r in q("SELECT id, text FROM rules ORDER BY id")]


def delete_rule(rule_id: int):
    q("DELETE FROM rules WHERE id=?", (rule_id,))


# --- kv ---
def kv_get(k, default=None):
    rows = q("SELECT v FROM kv WHERE k=?", (k,))
    return json.loads(rows[0]["v"]) if rows else default


def kv_set(k, v):
    q("INSERT INTO kv(k, v) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, json.dumps(v)))


# --- bot o'zi yuborgan Direct xabarlar va egasi aralashuvi ---
def mark_sent(mid: str):
    q("INSERT OR IGNORE INTO sent(mid, ts) VALUES(?,?)", (mid, time.time()))


def was_sent_by_bot(mid: str) -> bool:
    return bool(q("SELECT 1 FROM sent WHERE mid=?", (mid,)))


def set_takeover(thread: str, hours: int):
    q("INSERT INTO takeover(thread, until) VALUES(?,?) ON CONFLICT(thread) DO UPDATE SET until=MAX(until, excluded.until)",
      (thread, time.time() + hours * 3600))


def owner_took_over(thread: str) -> bool:
    rows = q("SELECT until FROM takeover WHERE thread=?", (thread,))
    return bool(rows) and rows[0]["until"] > time.time()
