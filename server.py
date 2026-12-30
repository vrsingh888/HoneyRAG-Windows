"""Local-only Flask deception portal. Bind to loopback by default; lab use only."""
from __future__ import annotations
import hashlib, html, os, hmac, uuid
from flask import Flask, request, jsonify, redirect, url_for, abort
from config import HOST, PORTAL_PORT, DASHBOARD_PASSWORD
from logger import log_honeypot, fetch_honeypot_activity
from honeystore import mark_accessed

app=Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

@app.get("/")
def home():
    return """<!doctype html><html><head><meta charset='utf-8'><title>Vesper DFIR Portal</title>
    <style>body{background:#10131d;color:#e8edf5;font:16px Arial;margin:8vh auto;max-width:760px;padding:24px}a{color:#76e4d2}.card{background:#1c2432;padding:24px;border-radius:14px}</style></head><body>
    <div class='card'><h1>VESPER // Digital Forensics Portal</h1><p>Digital Forensics & Security Operations</p>
    <p><a href='/login'>Operator sign-in simulation</a> · <a href='/health'>Health status</a></p>
    <small>Standalone research environment. Do not connect this service to production infrastructure.</small></div></body></html>"""

@app.get("/health")
def health(): return jsonify({"service":"vesper-honeypot-portal","status":"ok","bind":HOST,"port":PORTAL_PORT})

@app.get("/login")
def login_page():
    return """<!doctype html><html><head><meta charset='utf-8'><title>Vesper Operator Sign-in</title>
    <style>body{background:#10131d;color:#eef2ff;font:16px Arial;display:grid;place-items:center;height:90vh}.box{background:#1c2432;padding:30px;border-radius:14px;width:min(420px,90%)}input{display:block;box-sizing:border-box;width:100%;padding:12px;margin:12px 0;background:#10131d;border:1px solid #526174;color:white;border-radius:7px}button{padding:12px 20px;background:#0e9f87;color:white;border:0;border-radius:7px;width:100%}</style></head><body>
    <form class='box' method='post' action='/api/login'><h2>Vesper Operator Portal</h2><p>Synthetic demonstration only. Never enter real credentials.</p>
    <input type='hidden' name='session_id' value='{session_id}'>
    <input name='username' maxlength='120' placeholder='Synthetic Operator ID' required>
    <input name='password' maxlength='512' placeholder='Synthetic password / decoy value' required>
    <input name='token' maxlength='512' placeholder='Optional canary token value'><button>Continue</button></form></body></html>""".replace("{session_id}", uuid.uuid4().hex)

@app.post("/api/login")
def capture_login():
    data=request.get_json(silent=True) or request.form.to_dict()
    if not isinstance(data, dict):
        abort(400)
    username=str(data.get("username") or data.get("email") or "unknown")[:120]
    password=str(data.get("password") or "")[:512]
    token=str(data.get("token") or "")[:512]
    session_id=str(data.get("session_id") or "")[:64]
    if not session_id or any(ch not in "0123456789abcdef-" for ch in session_id.lower()):
        session_id=uuid.uuid4().hex
    accessed_id=mark_accessed(token,session_id) if token else None
    if accessed_id is None and password:
        accessed_id=mark_accessed(password,session_id)
    fingerprint=hashlib.sha256((password+"|"+token).encode("utf-8")).hexdigest() if (password or token) else None
    log_honeypot("VESPER-PORTAL-LOGIN",request.remote_addr or "unknown","POST","/api/login",
                 f"Login simulation submitted by {username}; issued_canary_used={bool(accessed_id)}",
                 "",accessed_id,200,session_id=session_id,
                 interaction_type="canary_submission" if accessed_id else "login_simulation",
                 validation_outcome="valid_canary_use" if accessed_id else "unmatched_synthetic_input",
                 credential_fingerprint=fingerprint,related_issuance_id=accessed_id)
    if request.is_json: return jsonify({"status":"recorded","message":"Simulation event recorded","canary_used":bool(accessed_id)})
    return "<html><body style='background:#10131d;color:#eee;font:18px Arial;padding:10%'><h2>Request recorded</h2><p>Your request has been recorded.</p><a style='color:#76e4d2' href='/'>Return</a></body></html>"

@app.post("/api/track")
def track_action():
    data=request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400)
    allowed={"view","search","filter","export","open_record","select_event"}
    action=str(data.get("action","unknown"))[:80]
    if action not in allowed:
        abort(400)
    target=str(data.get("target","unspecified"))[:120]
    session_id=str(data.get("session_id") or uuid.uuid4().hex)[:64]
    if not session_id or any(ch not in "0123456789abcdef-" for ch in session_id.lower()):
        session_id=uuid.uuid4().hex
    log_honeypot("VESPER-DFIR-DASHBOARD",request.remote_addr or "unknown","POST","/api/track",
                 f"{action} on [{target}]","",None,200,session_id=session_id,
                 interaction_type="dashboard_telemetry",validation_outcome="accepted")
    return jsonify({"status":"recorded"})

@app.route("/dashboard",methods=["GET","POST"])
def dashboard():
    key=request.form.get("key", "")
    if not hmac.compare_digest(key, DASHBOARD_PASSWORD):
        return "<form method='post' style='font:16px Arial;margin:10% auto;max-width:380px'><h2>Local SOC Dashboard</h2><input type='password' name='key' placeholder='Dashboard password' required><button>Open</button></form>",401
    rows=fetch_honeypot_activity(100)
    table="".join(f"<tr><td>{html.escape(str(r.get('timestamp','')))}</td><td>{html.escape(str(r.get('attacker_ip','')))}</td><td>{html.escape(str(r.get('service','')))}</td><td>{html.escape(str(r.get('action','')))}</td></tr>" for r in rows)
    return f"""<!doctype html><html><head><title>Vesper SOC</title><style>body{{background:#10131d;color:#edf2fa;font:14px Arial;padding:30px}}table{{width:100%;border-collapse:collapse}}td,th{{padding:10px;border-bottom:1px solid #344054;text-align:left}}th{{color:#76e4d2}}</style></head><body><h1>Vesper SOC - Honeypot Events</h1><p>{len(rows)} latest records</p><table><tr><th>UTC timestamp</th><th>Client</th><th>Service</th><th>Action</th></tr>{table}</table></body></html>"""

if __name__=="__main__":
    from logger import init_logger
    init_logger()
    app.run(host=HOST,port=PORTAL_PORT,debug=False,use_reloader=False,threaded=True)
