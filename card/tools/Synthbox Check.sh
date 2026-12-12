#!/bin/bash
# Writes a short report about this system to the ROMS card so it can be read on a computer.
mkdir -p /roms/synthbox
sudo chmod 666 /dev/tty1 2>/dev/null
printf "\033c" > /dev/tty1 2>/dev/null
exec > >(tee -a /roms/synthbox/log.txt > /dev/tty1) 2>&1
echo "== $(basename "$0") $(date) =="
OUT=/roms/synthbox/report.txt
mkdir -p /roms/synthbox
{
  echo "date: $(date)"
  echo "arch: $(uname -m)"
  echo "kernel: $(uname -r)"
  grep -E '^(PRETTY_NAME|VERSION_ID|VERSION_CODENAME)=' /etc/os-release
  echo "python: $(python3 --version 2>&1)"
  echo -n "sdl2: "; python3 /roms/synthbox/app/synthbox_sampler.py --selftest 2>&1 | tail -1
  echo "sdl2 libs: $(ls /usr/lib/aarch64-linux-gnu/libSDL2* 2>&1 | head -3)"
  echo "es themes dir: $(ls -d /etc/emulationstation/themes 2>&1)"
  echo "es service: $(systemctl list-unit-files 2>/dev/null | grep -i emulationstation | head -3)"
  echo "audio: $(aplay -l 2>&1 | head -3)"
  echo "boot files:"; ls /boot 2>&1 | head -40
} > "$OUT" 2>&1
echo "Report saved to the synthbox folder on the ROMS card (report.txt)."
sleep 8
