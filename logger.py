"""SQLite audit logger. Uses UTC timestamps and WAL mode for local concurrency."""
from __future__ import annotations
import sqlite3, datetime as dt, json
from contextlib import contextmanager
from config import FORENSICS_DB, HONEYPOT_DB

@contextmanager
def _conn(path):
    c=sqlite3.connect(str(path),timeout=20)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    try:
        yield c
        c.commit()
    finally:
        c.close()

def init_logger():
    with _conn(FORENSICS_DB) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS audit_logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, client_ip TEXT,
            session_id TEXT, query TEXT NOT NULL, status TEXT NOT NULL,
            confidence_score REAL NOT NULL, canary_token TEXT, detector_mode TEXT,
            syntax_score REAL, semantic_score REAL, routing_reason TEXT,
            evidence_id TEXT, processing_status TEXT)""")
        audit_columns={row[1] for row in c.execute("PRAGMA table_info(audit_logs)")}
        for name in ("syntax_score","semantic_score","routing_reason","evidence_id","processing_status"):
            if name not in audit_columns:
                typ="REAL" if name in ("syntax_score","semantic_score") else "TEXT"
                c.execute(f"ALTER TABLE audit_logs ADD COLUMN {name} {typ}")
    with _conn(HONEYPOT_DB) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS honeypot_activity(
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, attacker_ip TEXT,
            service TEXT NOT NULL, method TEXT, path TEXT, canary_token TEXT,
            action TEXT, request_body TEXT, response_code INTEGER,
            session_id TEXT, interaction_type TEXT, validation_outcome TEXT,
            credential_fingerprint TEXT, related_issuance_id TEXT)""")
        columns={row[1] for row in c.execute("PRAGMA table_info(honeypot_activity)")}
        for name in ("session_id","interaction_type","validation_outcome","credential_fingerprint","related_issuance_id"):
            if name not in columns:
                c.execute(f"ALTER TABLE honeypot_activity ADD COLUMN {name} TEXT")

def log_event(client_ip:str, session_id:str, query:str, status:str, score:float, canary:str|None=None,
              detector_mode:str|None=None, syntax_score:float|None=None, semantic_score:float|None=None,
              routing_reason:str|None=None, evidence_id:str|None=None, processing_status:str|None=None):
    init_logger(); now=dt.datetime.now(dt.timezone.utc).isoformat()
    with _conn(FORENSICS_DB) as c:
        c.execute("""INSERT INTO audit_logs(timestamp,client_ip,session_id,query,status,confidence_score,
            canary_token,detector_mode,syntax_score,semantic_score,routing_reason,evidence_id,processing_status)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (now,client_ip,session_id,str(query)[:12000],status,float(score),canary,detector_mode,
             syntax_score,semantic_score,routing_reason,evidence_id,processing_status))

def log_honeypot(service:str, attacker_ip:str, method:str, path:str, action:str, request_body:str="", canary_token:str|None=None, response_code:int=200,
                  session_id:str|None=None, interaction_type:str="portal_interaction",
                  validation_outcome:str="recorded", credential_fingerprint:str|None=None,
                  related_issuance_id:str|None=None):
    init_logger(); now=dt.datetime.now(dt.timezone.utc).isoformat()
    with _conn(HONEYPOT_DB) as c:
        c.execute("""INSERT INTO honeypot_activity(
            timestamp,attacker_ip,service,method,path,canary_token,action,request_body,response_code,
            session_id,interaction_type,validation_outcome,credential_fingerprint,related_issuance_id)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (now,attacker_ip,service,method,path,canary_token,action,request_body[:1000],response_code,
             session_id,interaction_type,validation_outcome,credential_fingerprint,related_issuance_id))

def fetch_logs(limit:int=100):
    init_logger()
    with _conn(FORENSICS_DB) as c: return [dict(x) for x in c.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?",(limit,))]

def fetch_honeypot_activity(limit:int=100):
    init_logger()
    with _conn(HONEYPOT_DB) as c: return [dict(x) for x in c.execute("SELECT * FROM honeypot_activity ORDER BY id DESC LIMIT ?",(limit,))]


def count_audit_events() -> int:
    init_logger()
    with _conn(FORENSICS_DB) as c:
        return int(c.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0])


def count_honeypot_events() -> int:
    init_logger()
    with _conn(HONEYPOT_DB) as c:
        return int(c.execute("SELECT COUNT(*) FROM honeypot_activity").fetchone()[0])
