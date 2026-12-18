#!/data/data/com.termux/files/usr/bin/bash
set -e
pkg update -y
pkg install -y python
mkdir -p "$HOME/rejoin-remote"
cp agent.py "$HOME/rejoin-remote/agent.py"
chmod +x "$HOME/rejoin-remote/agent.py"
echo "Cài xong. Chạy: python ~/rejoin-remote/agent.py setup"
echo "Sau đó: python ~/rejoin-remote/agent.py"
