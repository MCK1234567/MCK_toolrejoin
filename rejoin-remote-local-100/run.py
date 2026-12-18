import os, uvicorn
if not os.environ.get("RR_ADMIN_TOKEN") or not os.environ.get("RR_ENROLL_TOKEN"):
    raise SystemExit("Set RR_ADMIN_TOKEN and RR_ENROLL_TOKEN before starting.")
uvicorn.run("backend.app:app", host=os.getenv("RR_HOST","0.0.0.0"),
            port=int(os.getenv("RR_PORT","8765")), reload=False)
