#!/bin/bash
# Runs inside emulationstation.service, right before the menu, with the same user, screen and
# sound settings the menu gets. Starts the sampler once per boot; when it exits, the menu starts.
# Skip it: put an empty file named DISABLE_AUTOSTART into the synthbox folder on the ROMS card.
ONCE=/dev/shm/synthbox_ran
if [ -f "$ONCE" ]; then exec "$@"; fi
touch "$ONCE" 2>/dev/null

# wait up to 15 s for the ROMS card to be mounted
for _ in $(seq 1 30); do
  [ -d /roms/synthbox ] && break
  sleep 0.5
done
FLAG=/roms/synthbox/DISABLE_AUTOSTART
LOG=/roms/synthbox/log_sampler.txt
[ -d /roms/synthbox ] || LOG=/home/ark/synthbox/log_sampler.txt
if [ -f "$FLAG" ]; then exec "$@"; fi

{
  echo "== boot autostart $(date) user=$(id -un) =="
  # the boot splash (plymouth) owns the screen until it quits; free it before the sampler draws
  if pgrep -x plymouthd > /dev/null 2>&1; then
    echo "plymouth running, asking it to quit"
    sudo plymouth quit 2>/dev/null || plymouth quit 2>/dev/null
    for _ in $(seq 1 20); do
      pgrep -x plymouthd > /dev/null 2>&1 || break
      sleep 0.25
    done
    pgrep -x plymouthd > /dev/null 2>&1 && echo "plymouth still running" || echo "plymouth gone"
  fi
  ls -l /dev/dri 2>&1 | head -4
  PY=/home/ark/synthbox/synthbox_sampler.py
  [ -f /roms/synthbox/app/synthbox_sampler.py ] && PY=/roms/synthbox/app/synthbox_sampler.py
  cd /home/ark/synthbox 2>/dev/null
  [ -f /roms/synthbox/app/link_chain.sh ] && CHAIN="bash /roms/synthbox/app/link_chain.sh" || CHAIN=python3
  $CHAIN "$PY" --boot
  echo "sampler exit code $?"
} >> "$LOG" 2>&1
exec "$@"
