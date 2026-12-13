#!/bin/bash
# Installs the Synthbox theme and sampler on top of a stock ArkOS card.
# Run from EmulationStation: Options > Tools (or Ports) > "Synthbox Install".
mkdir -p /roms/synthbox
sudo chmod 666 /dev/tty1 2>/dev/null
printf "\033c" > /dev/tty1 2>/dev/null
exec > >(tee -a /roms/synthbox/log.txt > /dev/tty1) 2>&1
echo "== $(basename "$0") $(date) =="
SRC=/roms/synthbox
THEMES=/etc/emulationstation/themes
APP=/home/ark/synthbox

say() { echo "$1"; sleep 1; }

if [ ! -d "$SRC/theme/synthbox" ]; then
  say "Folder $SRC not found. Copy the synthbox folder to the ROMS card first."
  sleep 4; exit 1
fi
if [ ! -d "$THEMES" ]; then
  say "Theme folder $THEMES not found. This build keeps themes elsewhere. Nothing changed."
  sleep 4; exit 1
fi

say "Installing theme..."
sudo mkdir -p "$THEMES/synthbox"
sudo cp -r "$SRC/theme/synthbox/." "$THEMES/synthbox/"

say "Installing sampler..."
mkdir -p "$APP" "$SRC/samples"
cp "$SRC/app/synthbox_sampler.py" "$SRC/app/synthbox_song.py" "$APP/"
cp "$SRC"/app/libsynthbox_*.so "$APP/" 2>/dev/null
[ -f "$APP/buttons.json" ] || cp "$SRC/app/buttons.json" "$APP/"
if [ -f /etc/systemd/system/emulationstation.service.d/synthbox.conf ]; then
  cp "$SRC/boot/synthbox_boot.sh" "$APP/" && chmod +x "$APP/synthbox_boot.sh"
fi

if ! python3 "$APP/synthbox_sampler.py" --selftest; then
  say "SDL2 check failed. Run Synthbox Check and send report.txt."
  sleep 4; exit 1
fi

say "Done. In EmulationStation: START > UI Settings > Theme set > synthbox."
say "Put .wav files into the synthbox/samples folder on the ROMS card."
sleep 3
