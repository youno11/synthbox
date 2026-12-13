#!/bin/bash
# Launches the Synthbox sampler. Add --learn to see raw button numbers.
mkdir -p /roms/synthbox
exec >> /roms/synthbox/log_sampler.txt 2>&1
echo "== $(basename "$0") $(date) =="
cd /home/ark/synthbox || exit 1
PY=/home/ark/synthbox/synthbox_sampler.py
[ -f /roms/synthbox/app/synthbox_sampler.py ] && PY=/roms/synthbox/app/synthbox_sampler.py
[ -f /roms/synthbox/app/link_chain.sh ] && CHAIN="bash /roms/synthbox/app/link_chain.sh" || CHAIN=python3
$CHAIN "$PY" "$@"
