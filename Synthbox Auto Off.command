#!/bin/bash
# Double-click: turns the automatic install on card insert off again.
PLIST="$HOME/Library/LaunchAgents/com.synthbox.autoinstall.plist"
launchctl unload "$PLIST" 2>/dev/null
rm -f "$PLIST"
echo "Автоустановка выключена. Ставить обновления можно двойным щелчком по Synthbox Update.command."
echo
read -r -p "Нажми Enter, чтобы закрыть"
