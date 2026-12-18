#!/usr/bin/env python3
"""Termux Android agent. Uses Android intent to open official Roblox links."""
import json, os, subprocess, time, urllib.request, urllib.error
from pathlib import Path

CONFIG = Path.home()/".rejoin-remote.json"
def load():
    if not CONFIG.exists():
        print("Chưa có cấu hình. Chạy: python agent.py setup")
        raise SystemExit(1)
    return json.loads(CONFIG.read_text())
def request(base,path,token=None,body=None):
    data=None if body is None else json.dumps(body).encode()
    headers={"Content-Type":"application/json"}
    if token: headers["X-Device-Token"]=token
    req=urllib.request.Request(base.rstrip("/") + path,data=data,headers=headers)
    with urllib.request.urlopen(req,timeout=20) as r: return json.loads(r.read())
def setup():
    base=input("Backend URL (https://...onrender.com): ").strip()
    device=input("Device ID (vd cloud-001): ").strip()
    token=input("Device token: ").strip()
    CONFIG.write_text(json.dumps({"backend":base,"device_id":device,"token":token},indent=2))
    os.chmod(CONFIG,0o600); print("Đã lưu",CONFIG)
def open_roblox(url):
    if not (url.startswith("https://www.roblox.com/") or url.startswith("roblox://")):
        raise ValueError("Chỉ chấp nhận URL Roblox chính thức")
    subprocess.run(["am","start","-a","android.intent.action.VIEW","-d",url],check=True,timeout=20)
def main():
    import sys
    if len(sys.argv)>1 and sys.argv[1]=="setup": return setup()
    cfg=load(); base=cfg["backend"]; did=cfg["device_id"]; token=cfg["token"]
    print("Rejoin Remote Agent:",did)
    while True:
        try:
            request(base,f"/api/devices/{did}/heartbeat",token,{"app_version":"0.1.0"})
            cmds=request(base,f"/api/agent/{did}/commands",token)
            for cmd in cmds:
                status="done"; result={}
                try:
                    if cmd["kind"] in ("rejoin","open_game"): open_roblox(cmd["payload"]["url"])
                    else: raise ValueError("Unsupported command")
                    result={"message":"Đã gửi Android intent mở Roblox"}
                except Exception as e:
                    status="failed"; result={"error":str(e)}
                request(base,f"/api/agent/{did}/commands/{cmd['id']}/result",token,{"status":status,"result":result})
        except Exception as e: print("Network/agent error:",e)
        time.sleep(3)
if __name__=="__main__": main()
