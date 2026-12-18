import os, sqlite3, secrets, hashlib, json, time
from pathlib import Path
from datetime import datetime, timezone
from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

ROOT=Path(__file__).resolve().parent
DATA=ROOT/"data"; DATA.mkdir(exist_ok=True)
DB=DATA/"remote.db"
ADMIN=os.environ["RR_ADMIN_TOKEN"]
ENROLL=os.environ["RR_ENROLL_TOKEN"]
MAX_DEVICES=int(os.getenv("RR_MAX_DEVICES","100"))
app=FastAPI(title="Rejoin Remote Local",version="0.2.0")

def connect():
    c=sqlite3.connect(DB,timeout=20)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS devices(
          id TEXT PRIMARY KEY,name TEXT NOT NULL,token_hash TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'offline',last_seen REAL,app_version TEXT);
        CREATE TABLE IF NOT EXISTS commands(
          id INTEGER PRIMARY KEY AUTOINCREMENT,device_id TEXT NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
          kind TEXT NOT NULL,payload TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'queued',
          result TEXT,created_at REAL NOT NULL,finished_at REAL);
        """)
init()

def sha(s): return hashlib.sha256(s.encode()).hexdigest()
def require_admin(x_admin_token:str=Header(default="")):
    if not secrets.compare_digest(x_admin_token,ADMIN): raise HTTPException(401,"Invalid admin token")
def require_device(device_id:str,x_device_token:str=Header(default="")):
    with connect() as c: row=c.execute("SELECT token_hash FROM devices WHERE id=?",(device_id,)).fetchone()
    if not row or not secrets.compare_digest(row["token_hash"],sha(x_device_token)):
        raise HTTPException(401,"Invalid device token")
    return True
def ts(v): return datetime.fromtimestamp(v,timezone.utc).isoformat() if v else None

class Enroll(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    enroll_token:str
    app_version:str="0.2.0"
class Command(BaseModel):
    device_id:str
    kind:str
    payload:dict={}
class Result(BaseModel):
    status:str
    result:dict={}

@app.get("/health")
def health(): return {"ok":True,"capacity":MAX_DEVICES}
@app.get("/",response_class=HTMLResponse)
def dashboard(): return HTMLResponse((ROOT/"static/index.html").read_text(encoding="utf-8"))

@app.post("/api/enroll")
def enroll(b:Enroll):
    if not secrets.compare_digest(b.enroll_token,ENROLL): raise HTTPException(403,"Invalid enrollment token")
    device_id=secrets.token_urlsafe(9); token=secrets.token_urlsafe(32)
    with connect() as c:
        count=c.execute("SELECT count(*) FROM devices").fetchone()[0]
        if count>=MAX_DEVICES: raise HTTPException(409,f"Device limit reached: {MAX_DEVICES}")
        c.execute("INSERT INTO devices VALUES(?,?,?,'online',?,?)",
                  (device_id,b.name,sha(token),time.time(),b.app_version))
    return {"device_id":device_id,"device_token":token}

@app.get("/api/devices")
def devices(_:None=Depends(require_admin)):
    with connect() as c: rows=c.execute("SELECT id,name,status,last_seen,app_version FROM devices ORDER BY name").fetchall()
    return [{**dict(r),"last_seen":ts(r["last_seen"])} for r in rows]

@app.delete("/api/devices/{device_id}")
def delete_device(device_id:str,_:None=Depends(require_admin)):
    with connect() as c: cur=c.execute("DELETE FROM devices WHERE id=?",(device_id,))
    if not cur.rowcount: raise HTTPException(404,"Device not found")
    return {"ok":True}

@app.post("/api/commands")
def command(b:Command,_:None=Depends(require_admin)):
    if b.kind not in {"rejoin","open_game"}: raise HTTPException(400,"Unsupported command")
    url=b.payload.get("url","")
    if not isinstance(url,str) or not (url.startswith("https://www.roblox.com/") or url.startswith("roblox://")):
        raise HTTPException(400,"Only official Roblox URLs or roblox:// links are accepted")
    with connect() as c:
        if not c.execute("SELECT 1 FROM devices WHERE id=?",(b.device_id,)).fetchone(): raise HTTPException(404,"Device not found")
        cur=c.execute("INSERT INTO commands(device_id,kind,payload,created_at) VALUES(?,?,?,?)",
                      (b.device_id,b.kind,json.dumps(b.payload),time.time()))
        return {"command_id":cur.lastrowid,"status":"queued"}

@app.post("/api/agent/{device_id}/heartbeat")
def heartbeat(device_id:str,app_version:str="0.2.0",_:bool=Depends(require_device)):
    with connect() as c: c.execute("UPDATE devices SET status='online',last_seen=?,app_version=? WHERE id=?",(time.time(),app_version,device_id))
    return {"ok":True}

@app.get("/api/agent/{device_id}/commands")
def poll(device_id:str,_:bool=Depends(require_device)):
    with connect() as c:
        rows=c.execute("SELECT id,kind,payload FROM commands WHERE device_id=? AND status='queued' ORDER BY id LIMIT 5",(device_id,)).fetchall()
        for r in rows: c.execute("UPDATE commands SET status='running' WHERE id=?",(r["id"],))
    return [{"id":r["id"],"kind":r["kind"],"payload":json.loads(r["payload"])} for r in rows]

@app.post("/api/agent/{device_id}/commands/{command_id}/result")
def result(device_id:str,command_id:int,b:Result,_:bool=Depends(require_device)):
    if b.status not in {"done","failed"}: raise HTTPException(400,"Invalid status")
    with connect() as c:
        cur=c.execute("UPDATE commands SET status=?,result=?,finished_at=? WHERE id=? AND device_id=? AND status='running'",
                      (b.status,json.dumps(b.result),time.time(),command_id,device_id))
    if not cur.rowcount: raise HTTPException(404,"Command not found")
    return {"ok":True}
