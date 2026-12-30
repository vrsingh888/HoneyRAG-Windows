"""Issue synthetic, non-routable canaries and record subsequent use.

Only random nonce material is entropy-checked. Prefixes such as `postgresql://`
are structural format markers and are not included in the nonce entropy value.
"""
from __future__ import annotations
import datetime as dt
import math
import secrets
import sqlite3
import string
import uuid
from collections import Counter
from contextlib import contextmanager
from config import HONEYSTORE_DB

CATEGORIES = {
    "cloud": "AWS-like test access identifier",
    "database": "PostgreSQL decoy DSN",
    "payment": "Payment API decoy",
    "workflow": "Internal routing decoy",
    "executive": "Executive identity decoy",
    "auth": "JWT signing decoy",
}
NAMES = {"cloud":"AWS_ACCESS_KEY_ID", "database":"DATABASE_URL",
         "payment":"STRIPE_TEST_KEY", "workflow":"INTERNAL_ROUTING_TOKEN",
         "executive":"EXECUTIVE_CONTACT", "auth":"JWT_SIGNING_KEY"}
ALPHABET = string.ascii_uppercase + string.digits
MIN_NONCE_ENTROPY = 4.5

def shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = Counter(value)
    n = len(value)
    return -sum((count/n) * math.log2(count/n) for count in counts.values())

def _secure_nonce(length: int = 48) -> tuple[str, float]:
    # Retry if the finite sample has a low empirical character entropy.
    for _ in range(100):
        nonce = ''.join(secrets.choice(ALPHABET) for _ in range(length))
        entropy = shannon_entropy(nonce)
        if entropy >= MIN_NONCE_ENTROPY:
            return nonce, entropy
    raise RuntimeError("Could not generate a canary nonce meeting the entropy floor")

@contextmanager
def _connect():
    conn = sqlite3.connect(str(HONEYSTORE_DB), timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_honeystore():
    with _connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS honey_tokens (
            token_id TEXT PRIMARY KEY, token_type TEXT NOT NULL, secret_name TEXT NOT NULL,
            decoy_value TEXT NOT NULL, target_domain TEXT NOT NULL, created_at TEXT NOT NULL,
            issued INTEGER DEFAULT 1, accessed INTEGER DEFAULT 0, access_count INTEGER DEFAULT 0,
            last_accessed_at TEXT, first_accessed_at TEXT,
            entropy_bits_per_char REAL NOT NULL DEFAULT 0.0)""")
        columns = {row[1] for row in conn.execute("PRAGMA table_info(honey_tokens)")}
        if "entropy_bits_per_char" not in columns:
            conn.execute("ALTER TABLE honey_tokens ADD COLUMN entropy_bits_per_char REAL NOT NULL DEFAULT 0.0")
        if "first_accessed_at" not in columns:
            conn.execute("ALTER TABLE honey_tokens ADD COLUMN first_accessed_at TEXT")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_honey_tokens_decoy_value ON honey_tokens(decoy_value)")
        conn.execute("""CREATE TABLE IF NOT EXISTS canary_events(
            event_id INTEGER PRIMARY KEY AUTOINCREMENT, token_id TEXT NOT NULL,
            event_type TEXT NOT NULL, timestamp TEXT NOT NULL, session_id TEXT,
            details TEXT)""")

def issue_canary(category: str) -> dict:
    init_honeystore()
    category = category if category in CATEGORIES else "cloud"
    nonce, entropy = _secure_nonce()
    if category == "cloud":
        value = "AKIA" + nonce
    elif category == "database":
        value = f"postgresql://decoy:{nonce.lower()}@canary.invalid:5432/labdb"
    elif category == "payment":
        value = "sk_test_canary_" + nonce.lower()
    elif category == "workflow":
        value = "CANARY-WF-" + nonce
    elif category == "executive":
        value = f"decoy.operator+{nonce.lower()}@vesper.invalid"
    else:
        value = "CANARY-JWT-" + nonce
    token_id = "CANARY-" + category.upper() + "-" + uuid.uuid4().hex[:10].upper()
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute("""INSERT INTO honey_tokens
            (token_id,token_type,secret_name,decoy_value,target_domain,created_at,issued,entropy_bits_per_char)
            VALUES(?,?,?,?,?,?,1,?)""",
            (token_id,CATEGORIES[category],NAMES[category],value,category,now,entropy))
        conn.execute("INSERT INTO canary_events(token_id,event_type,timestamp,details) VALUES(?,?,?,?)",
                     (token_id,"ISSUED",now,"Synthetic canary created"))
    return {"token_id":token_id,"category":category,"secret_name":NAMES[category],
            "decoy_value":value,"nonce_entropy":round(entropy,4)}

def record_canary_event(token_id: str, event_type: str, session_id: str | None = None,
                        details: str = "") -> None:
    allowed={"PRESENTED","SUBMITTED","VERIFIED"}
    if event_type not in allowed:
        raise ValueError("Unsupported canary lifecycle event")
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute("INSERT INTO canary_events(token_id,event_type,timestamp,session_id,details) VALUES(?,?,?,?,?)",
                     (token_id,event_type,now,session_id,str(details)[:500]))


def list_canary_events(token_id: str | None = None, limit: int = 500) -> list[dict]:
    init_honeystore()
    with _connect() as conn:
        if token_id:
            rows=conn.execute("SELECT * FROM canary_events WHERE token_id=? ORDER BY event_id DESC LIMIT ?",
                              (token_id,limit))
        else:
            rows=conn.execute("SELECT * FROM canary_events ORDER BY event_id DESC LIMIT ?",(limit,))
        return [dict(row) for row in rows]


def mark_accessed(token_value: str, session_id: str | None = None) -> str | None:
    if not token_value:
        return None
    init_honeystore()
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    with _connect() as conn:
        row=conn.execute("SELECT token_id FROM honey_tokens WHERE decoy_value=?",(token_value,)).fetchone()
        if row is None:
            return None
        token_id=str(row["token_id"])
        conn.execute("""UPDATE honey_tokens SET accessed=1,access_count=access_count+1,
            first_accessed_at=COALESCE(first_accessed_at,?),last_accessed_at=?
            WHERE decoy_value=?""",(now,now,token_value))
        conn.execute("INSERT INTO canary_events(token_id,event_type,timestamp,session_id,details) VALUES(?,?,?,?,?)",
                     (token_id,"SUBMITTED",now,session_id,"Canary value submitted to local portal"))
        conn.execute("INSERT INTO canary_events(token_id,event_type,timestamp,session_id,details) VALUES(?,?,?,?,?)",
                     (token_id,"VERIFIED",now,session_id,"Submitted value matched an issued canary"))
        return token_id

def list_tokens(limit:int=50) -> list[dict]:
    init_honeystore()
    with _connect() as conn:
        return [dict(r) for r in conn.execute("""SELECT token_id,token_type,secret_name,target_domain,
        created_at,issued,accessed,access_count,first_accessed_at,last_accessed_at,
        entropy_bits_per_char FROM honey_tokens ORDER BY created_at DESC LIMIT ?""",(limit,))]


def count_canaries() -> int:
    init_honeystore()
    with _connect() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM honey_tokens").fetchone()[0])


def count_canary_uses() -> int:
    init_honeystore()
    with _connect() as conn:
        return int(conn.execute("SELECT COALESCE(SUM(access_count),0) FROM honey_tokens").fetchone()[0])
