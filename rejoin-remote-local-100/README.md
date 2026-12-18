# Rejoin Remote — Local Backend Edition

Local-first manager for up to 100 Android cloud phones.

## Architecture
- Backend + dashboard run on your Windows/Linux PC.
- SQLite database stored locally in `backend/data/remote.db`.
- Each Android cloud phone runs the lightweight Python agent in Termux.
- Devices must be able to reach the PC backend over the network.

## Important network note
A backend on `127.0.0.1` is reachable only from the same computer. For cloud phones hosted by a provider, use a secure VPN/private network (recommended) or a carefully configured HTTPS tunnel. Do not expose the dashboard/admin API directly to the public internet without HTTPS and firewall rules.

## Windows quick start
1. Install Python 3.11+.
2. Extract this ZIP.
3. Open PowerShell in the extracted folder:
   ```powershell
   py -m venv .venv
   .\\.venv\\Scripts\\Activate.ps1
   pip install -r requirements.txt
   $env:RR_ADMIN_TOKEN = "make-a-long-random-secret"
   $env:RR_ENROLL_TOKEN = "another-long-random-secret"
   python run.py
   ```
4. Open `http://127.0.0.1:8765`.
5. Dashboard access requires `RR_ADMIN_TOKEN`.

## Linux / macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export RR_ADMIN_TOKEN="make-a-long-random-secret"
export RR_ENROLL_TOKEN="another-long-random-secret"
python run.py
```

## Enroll a device
From each cloud phone, use the agent:
```bash
export RR_SERVER="http://YOUR_PC_LAN_IP:8765"
export RR_ENROLL_TOKEN="the-enrollment-secret"
export RR_DEVICE_NAME="cloud-001"
python agent.py
```
The agent enrolls itself on first launch and saves its device token locally. Use a unique `RR_DEVICE_NAME` for each phone.

## Capacity
The local SQLite backend is configured for 100 devices. For sustained high command throughput or multiple backend workers, migrate to PostgreSQL.

## MVP capabilities
- Dashboard: device status and last heartbeat.
- Per-device commands: open Roblox game/private-server URLs.
- Agent heartbeat, command polling, result reporting.
- Device token authentication and enrollment token.
- SQLite persistence.

## Limitations
The agent opens an official Roblox URL through Android's VIEW intent. It does not guarantee that Roblox completes joining; login prompts, updates, verification, game restrictions, and Android dialogs may require user action. Auto-detection of disconnects, exact same-server rejoin, server hopping, remote shell, and file manager are not implemented in this MVP.
