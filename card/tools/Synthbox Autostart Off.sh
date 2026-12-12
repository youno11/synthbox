#!/bin/bash
mkdir -p /roms/synthbox
sudo chmod 666 /dev/tty1 2>/dev/null
printf "\033c" > /dev/tty1 2>/dev/null
exec > >(tee -a /roms/synthbox/log.txt > /dev/tty1) 2>&1
echo "== $(basename "$0") $(date) =="
sudo rm -f /etc/systemd/system/emulationstation.service.d/synthbox.conf
sudo systemctl disable synthbox-boot.service 2>/dev/null
sudo rm -f /etc/systemd/system/synthbox-boot.service
sudo systemctl daemon-reload
touch /roms/synthbox/DISABLE_AUTOSTART
echo "Autostart is off. The normal menu starts after the next reboot."
sleep 3
