#!/bin/bash
# Double-click once: from now on, inserting the console's card into this Mac installs the newest
# Synthbox from this project onto it by itself, then ejects the card and shows a notification.
cd "$(dirname "$0")" || exit 1
HERE="$(pwd)"
LABEL="com.synthbox.autoinstall"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>$HERE/scripts/sbx-install.sh</string>
    <string>--auto</string>
  </array>
  <key>WatchPaths</key><array><string>/Volumes</string></array>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/synthbox-install.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/synthbox-install.log</string>
</dict>
</plist>
EOF
launchctl unload "$PLIST" 2>/dev/null
if launchctl load "$PLIST"; then
    echo "Автоустановка включена."
    echo "Теперь просто вставь карту консоли в Mac: Synthbox встанет сам, а карта извлечётся."
    echo "Если macOS спросит доступ к съёмным дискам для bash, нажми «Разрешить»."
else
    echo "Не получилось включить автоустановку. Пришли это окно Claude."
fi
echo
read -r -p "Нажми Enter, чтобы закрыть"
