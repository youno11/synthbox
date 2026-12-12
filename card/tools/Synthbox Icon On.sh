#!/bin/bash
# Adds a Synthbox entry with its own icon to the main menu.
mkdir -p /roms/synthbox
sudo chmod 666 /dev/tty1 2>/dev/null
printf "\033c" > /dev/tty1 2>/dev/null
exec > >(tee -a /roms/synthbox/log.txt > /dev/tty1) 2>&1
echo "== $(basename "$0") $(date) =="
sudo python3 /roms/synthbox/app/es_system.py on
echo "Reboot the console to see the change."
sleep 6
