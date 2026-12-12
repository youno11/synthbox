#!/bin/bash
# One step: installs the theme and sampler, then turns on boot-into-sampler.
# Runs button learning first if the buttons are not learned yet, so Start can always quit.
mkdir -p /roms/synthbox
sudo chmod 666 /dev/tty1 2>/dev/null
printf "\033c" > /dev/tty1 2>/dev/null
exec > >(tee -a /roms/synthbox/log.txt > /dev/tty1) 2>&1
echo "== $(basename "$0") $(date) =="
cd /roms/tools || exit 1
bash "./Synthbox Install.sh" || exit 1
if [ ! -f /roms/synthbox/buttons.json ]; then
  echo "Now press the buttons the screen asks for."
  sleep 2
  python3 /home/ark/synthbox/synthbox_sampler.py --learn >> /roms/synthbox/log_sampler.txt 2>&1
fi
if [ ! -f /roms/synthbox/buttons.json ]; then
  echo "Buttons were not learned, so autostart was NOT turned on."
  echo "Run Synthbox Setup again."
  sleep 6; exit 1
fi
bash "./Synthbox Autostart On.sh" || exit 1
bash "./Synthbox Icon On.sh"
echo "Done. Reboot the console: it will start in the sampler."
sleep 5
