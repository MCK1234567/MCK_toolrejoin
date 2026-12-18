#!/usr/bin/env python3
"""Termux agent. Enrolls once, polls commands, and opens official Roblox links."""
import os,json,time,urllib.request,subprocess
from pathlib import Path
CFG=Path.home()/".rejoin_remote_agent.json"
def req(base,path,token=None,body=None):
    data=None if body is None else json.dumps(body).encode()
    h={"Content-Type":"application/json"}
    if token:h["X-Device-Token"]=token
    q=urllib.request.Request(base.rstrip("/")+path,data=data,headers=h)
    with urllib.request.urlopen(q,timeout=20) as r:return json.loads(r.read())
def open_game(url):
    if not(url.startswith("https://www.roblox.com/") or url.startswith("roblox://")):raise ValueError("URL không phải Roblox chính thức")
    subprocess.run(["am","start","-a","android.intent.action.VIEW","-d",url],check=True,timeout=20)
def main():
    base=os.getenv("RR_SERVER","").strip()
    if not base:raise SystemExit("Thiếu RR_SERVER, ví dụ http://192.168.1.10:8765")
    if CFG.exists():cfg=json.loads(CFG.read_text())
    else:
        name=os.getenv("RR_DEVICE_NAME","cloud-phone")
        enroll=os.getenv("RR_ENROLL_TOKEN","")
        if not enroll:raise SystemExit("Thiếu RR_ENROLL_TOKEN")
        cfg=req(base,"/api/enroll",body={"name":name,"enroll_token":enroll})
        cfg["server"]=base;CFG.write_text(json.dumps(cfg));os.chmod(CFG,0o600)
        print("Đã đăng ký:",cfg["device_id"],"— lưu token tại",CFG)
    token=cfg["device_token"];did=cfg["device_id"]
    print("Agent đang chạy:",did)
    while True:
        try:
            req(base,f"/api/agent/{did}/heartbeat?app_version=0.2.0",token,{"app_version":"0.2.0"})
            for cmd in req(base,f"/api/agent/{did}/commands",token):
                status="done";result={}
                try:
                    open_game(cmd["payload"]["url"])
                    result={"message":"Đã gửi Android intent mở Roblox"}
                except Exception as e:status="failed";result={"error":str(e)}
                req(base,f"/api/agent/{did}/commands/{cmd['id']}/result",token,{"status":status,"result":result})
        except Exception as e:print("Agent/network:",e)
        time.sleep(3)
if __name__=="__main__":main()
