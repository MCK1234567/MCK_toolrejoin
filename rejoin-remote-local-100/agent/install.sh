#!/data/data/com.termux/files/usr/bin/bash
set -e
pkg update -y
pkg install -y python
mkdir -p "$HOME/rejoin-remote"
cp agent.py "$HOME/rejoin-remote/agent.py"
echo "Agent copied to ~/rejoin-remote/agent.py"
echo "Set RR_SERVER, RR_ENROLL_TOKEN, RR_DEVICE_NAME, then run python ~/rejoin-remote/agent.py"
