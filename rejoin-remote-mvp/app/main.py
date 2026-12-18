import os, secrets, hashlib, json
from datetime import datetime, timezone
from typing import Optional
from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row

DATABASE_URL = os.environ["DATABASE_URL"].replace("postgres://", "postgresql://", 1)
ADMIN_TOKEN = os.environ["ADMIN_TOKEN"]
pool = ConnectionPool(DATABASE_URL, kwargs={"row_factory": dict_row}, open=True)
app = FastAPI(title="Rejoin Remote API", version="0.1.0")

def init_db():
    with pool.connection() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS devices(
          id TEXT PRIMARY KEY, name TEXT NOT NULL, secret_hash TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'offline', last_seen TIMESTAMPTZ,
          app_version TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE TABLE IF NOT EXISTS commands(
          id BIGSERIAL PRIMARY KEY, device_id TEXT NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
          kind TEXT NOT NULL, payload JSONB NOT NULL DEFAULT '{}'::jsonb,
          status TEXT NOT NULL DEFAULT 'queued', result JSONB,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(), finished_at TIMESTAMPTZ
        );
        """)
init_db()

class Enroll(BaseModel):
    device_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(min_length=1, max_length=100)
    enroll_token: str

class Heartbeat(BaseModel):
    app_version: str = "0.1.0"

class CommandIn(BaseModel):
    device_id: str
    kind: str
    payload: dict = {}

class ResultIn(BaseModel):
    status: str
    result: dict = {}

def admin(x_admin_token: str = Header(default="")):
    if not secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
        raise HTTPException(401, "Invalid admin token")

def agent_auth(device_id: str, x_device_token: str = Header(default="")):
    with pool.connection() as c:
        d = c.execute("SELECT secret_hash FROM devices WHERE id=%s", (device_id,)).fetchone()
    if not d or not secrets.compare_digest(d["secret_hash"], hashlib.sha256(x_device_token.encode()).hexdigest()):
        raise HTTPException(401, "Invalid device credentials")
    return True

@app.get("/health")
def health(): return {"ok": True}

@app.post("/api/devices/enroll")
def enroll(body: Enroll, _: None = Depends(admin)):
    # Admin-protected enrollment: generate a unique agent token and keep only its hash.
    token = secrets.token_urlsafe(32)
    with pool.connection() as c:
        c.execute("""INSERT INTO devices(id,name,secret_hash,status,last_seen)
        VALUES(%s,%s,%s,'online',now())
        ON CONFLICT(id) DO UPDATE SET name=EXCLUDED.name,secret_hash=EXCLUDED.secret_hash,status='online',last_seen=now()""",
        (body.device_id, body.name, hashlib.sha256(token.encode()).hexdigest()))
    return {"device_id": body.device_id, "device_token": token}

@app.get("/api/devices")
def devices(_: None = Depends(admin)):
    with pool.connection() as c:
        return c.execute("SELECT id,name,status,last_seen,app_version FROM devices ORDER BY name").fetchall()

@app.post("/api/devices/{device_id}/heartbeat")
def heartbeat(device_id: str, body: Heartbeat, _: bool = Depends(agent_auth)):
    with pool.connection() as c:
        c.execute("UPDATE devices SET status='online',last_seen=now(),app_version=%s WHERE id=%s",
                  (body.app_version, device_id))
    return {"ok": True}

@app.post("/api/commands")
def create_command(body: CommandIn, _: None = Depends(admin)):
    if body.kind not in {"rejoin", "open_game"}:
        raise HTTPException(400, "Unsupported command")
    if body.kind in {"rejoin", "open_game"}:
        link = body.payload.get("url", "")
        if not isinstance(link, str) or not (link.startswith("https://www.roblox.com/") or link.startswith("roblox://")):
            raise HTTPException(400, "Use an official Roblox URL or roblox:// deep link")
    with pool.connection() as c:
        exists = c.execute("SELECT 1 FROM devices WHERE id=%s", (body.device_id,)).fetchone()
        if not exists: raise HTTPException(404, "Device not found")
        row = c.execute("INSERT INTO commands(device_id,kind,payload) VALUES(%s,%s,%s) RETURNING id",
                        (body.device_id, body.kind, json.dumps(body.payload))).fetchone()
    return {"command_id": row["id"], "status": "queued"}

@app.get("/api/agent/{device_id}/commands")
def next_commands(device_id: str, _: bool = Depends(agent_auth)):
    with pool.connection() as c:
        rows = c.execute("""UPDATE commands SET status='running'
          WHERE id IN (SELECT id FROM commands WHERE device_id=%s AND status='queued'
          ORDER BY id LIMIT 5) RETURNING id,kind,payload""", (device_id,)).fetchall()
    return rows

@app.post("/api/agent/{device_id}/commands/{command_id}/result")
def command_result(device_id: str, command_id: int, body: ResultIn, _: bool = Depends(agent_auth)):
    if body.status not in {"done","failed"}: raise HTTPException(400, "Invalid status")
    with pool.connection() as c:
        cur = c.execute("""UPDATE commands SET status=%s,result=%s,finished_at=now()
          WHERE id=%s AND device_id=%s AND status='running'""",
          (body.status, json.dumps(body.result), command_id, device_id))
        if cur.rowcount == 0: raise HTTPException(404, "Command not found")
    return {"ok": True}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return HTMLResponse(open(os.path.join(os.path.dirname(__file__),"dashboard.html"),encoding="utf-8").read())
