#!/bin/bash
# Writes a short report about this system to the ROMS card so it can be read on a computer.
mkdir -p /roms/synthbox
sudo chmod 666 /dev/tty1 2>/dev/null
printf "\033c" > /dev/tty1 2>/dev/null
exec > >(tee -a /roms/synthbox/log.txt > /dev/tty1) 2>&1
echo "== $(basename "$0") $(date) =="
OUT=/roms/synthbox/report.txt
TMP=/roms/synthbox/report.txt.part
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
  echo
  echo "=== USB: can the console act as a USB device (MIDI / file transfer to a computer)? ==="
  echo "udc (device controllers): $(ls /sys/class/udc 2>&1)"
  echo "configfs: $(ls -d /sys/kernel/config/usb_gadget 2>&1) | mounted: $(mount | grep -c configfs)"
  echo "dr_mode in device tree:"
  for f in $(find /proc/device-tree -name dr_mode 2>/dev/null); do echo "  $f = $(tr -d '\0' < "$f")"; done
  echo "kernel config (USB gadget, MIDI, storage):"
  if [ -r /proc/config.gz ]; then
    zcat /proc/config.gz | grep -E "CONFIG_USB_(GADGET|CONFIGFS|LIBCOMPOSITE|F_|G_|DWC2|DWC3|OTG|MASS_STORAGE|MIDI|ROLE)" | head -60
  elif ls /boot/config-* >/dev/null 2>&1; then
    grep -hE "CONFIG_USB_(GADGET|CONFIGFS|LIBCOMPOSITE|F_|G_|DWC2|DWC3|OTG|MASS_STORAGE|MIDI|ROLE)" /boot/config-* | head -60
  else
    echo "  no kernel config available"
  fi
  echo "gadget modules on disk:"
  find /lib/modules/$(uname -r) -path '*gadget*' -name '*.ko*' 2>/dev/null | head -40
  echo "loaded modules: $(lsmod 2>/dev/null | grep -iE 'gadget|dwc|composite|midi|mass|f_' | awk '{print $1}' | tr '\n' ' ')"
  echo "usb controllers:"; ls /sys/bus/platform/drivers 2>/dev/null | grep -iE 'dwc|usb|otg|ehci|ohci' | head
  echo "role switch: $(ls /sys/class/usb_role 2>&1)"
  echo "otg mode files:"; find /sys/devices/platform -maxdepth 3 -iname '*otg*' 2>/dev/null | head
  echo "lsusb:"; lsusb 2>&1 | head
  echo "kernel log (usb/otg/gadget):"; sudo dmesg 2>/dev/null | grep -iE 'dwc2|dwc3|otg|gadget|udc' | tail -25
} > "$TMP" 2>&1
mv -f "$TMP" "$OUT"
sync    # write it to the card now, so a hard power-off cannot leave it empty
echo "Report saved to the synthbox folder on the ROMS card (report.txt)."
sleep 8
