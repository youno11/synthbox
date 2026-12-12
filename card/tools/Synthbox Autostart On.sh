#!/bin/bash
# Makes the console start in the sampler. It runs inside the menu's own service, right before
# the menu, so it gets the same screen and sound. Start in the sampler then opens the menu.
# Undo: run "Synthbox Autostart Off", or put an empty file named DISABLE_AUTOSTART into the
# synthbox folder on the ROMS card.
mkdir -p /roms/synthbox
sudo chmod 666 /dev/tty1 2>/dev/null
printf "\033c" > /dev/tty1 2>/dev/null
exec > >(tee -a /roms/synthbox/log.txt > /dev/tty1) 2>&1
echo "== $(basename "$0") $(date) =="
SRC=/roms/synthbox
APP=/home/ark/synthbox
DROPIN_DIR=/etc/systemd/system/emulationstation.service.d
if [ ! -f "$APP/synthbox_sampler.py" ]; then
  echo "Run Synthbox Install first."; sleep 4; exit 1
fi
ORIG=$(systemctl cat emulationstation.service 2>/dev/null | grep '^ExecStart=.' | grep -v synthbox_boot.sh | tail -1 | cut -d= -f2-)
ORIG="${ORIG#[-@+!]}"
if [ -z "$ORIG" ]; then
  echo "Could not read the menu service. Autostart not set."; sleep 5; exit 1
fi
echo "menu command: $ORIG"
# remove the old separate service from earlier versions
sudo systemctl disable synthbox-boot.service 2>/dev/null
sudo rm -f /etc/systemd/system/synthbox-boot.service
mkdir -p "$APP"
cp "$SRC/boot/synthbox_boot.sh" "$APP/" && chmod +x "$APP/synthbox_boot.sh"
sudo mkdir -p "$DROPIN_DIR"
printf '[Service]\nExecStart=\nExecStart=%s %s\n' "$APP/synthbox_boot.sh" "$ORIG" | sudo tee "$DROPIN_DIR/synthbox.conf" > /dev/null
sudo systemctl daemon-reload
rm -f /roms/synthbox/DISABLE_AUTOSTART
echo "Autostart is on. Reboot to start in the sampler."
sleep 4
