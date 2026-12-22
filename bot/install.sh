#!/bin/bash
set -euo pipefail
umask 077
if (( EUID == 0 )); then echo 'Run as your normal SSH user.'; exit 1; fi
cd "$(dirname "$0")"
test -f reviewer.py
test -f configure.py
if ! python3 -m venv .venv; then
 sudo apt-get update
 sudo apt-get install -y python3-venv
 python3 -m venv .venv
fi
.venv/bin/python -m pip install -q 'discord.py==2.7.1'
.venv/bin/python configure.py "$@"
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/aidan-review.service <<'UNIT'
[Unit]
Description=Minecraft application reviewer
[Service]
ExecStart=%h/.aidan-review/.venv/bin/python -u %h/.aidan-review/reviewer.py
Restart=always
RestartSec=30
UMask=0077
NoNewPrivileges=yes
[Install]
WantedBy=default.target
UNIT
sudo loginctl enable-linger "$(id -un)"
systemctl --user daemon-reload
systemctl --user enable aidan-review.service
systemctl --user restart aidan-review.service
sleep 5
journalctl --user -u aidan-review.service --no-pager -n 8
