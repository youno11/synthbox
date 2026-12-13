#!/bin/bash
# Launched from the Synthbox entry in the main menu.
mkdir -p /roms/synthbox
exec >> /roms/synthbox/log_sampler.txt 2>&1
echo "== menu launch $(date) =="
PY=/home/ark/synthbox/synthbox_sampler.py
[ -f /roms/synthbox/app/synthbox_sampler.py ] && PY=/roms/synthbox/app/synthbox_sampler.py
cd /home/ark/synthbox 2>/dev/null || cd /roms/synthbox
[ -f /roms/synthbox/app/link_chain.sh ] && CHAIN="bash /roms/synthbox/app/link_chain.sh" || CHAIN=python3
$CHAIN "$PY"
