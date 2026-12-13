#!/bin/bash
# Double-click: takes the newest synthbox-X.Y.Z-files.zip from Downloads or Desktop, puts it into
# this project, saves it to GitHub, and installs it on the card if the card is in the Mac.
cd "$(dirname "$0")" || exit 1
HERE="$(pwd)"
echo "Synthbox: обновление"
echo
version_of() { grep -m1 '^VERSION = ' "$1" 2>/dev/null | sed 's/VERSION = "\(.*\)"/\1/'; }
SRC=""
# started from a freshly downloaded folder (not the project): that folder is the update
if ! git -C "$HERE" rev-parse --git-dir >/dev/null 2>&1 && [ -d "$HOME/Projects/synthbox/.git" ]; then
    SRC="$HERE"
    HERE="$HOME/Projects/synthbox"
fi
cd "$HERE" || exit 1
CUR="$(version_of card/synthbox/app/synthbox_sampler.py)"
echo "Сейчас в проекте: $CUR"

TMP="$(mktemp -d)"
if [ -z "$SRC" ]; then
    # the newest download: a zip, or the folder Safari already unpacked
    ZIP="$(ls -t "$HOME"/Downloads/synthbox-*-files*.zip "$HOME"/Desktop/synthbox-*-files*.zip 2>/dev/null | head -1)"
    DIR="$(ls -td "$HOME"/Downloads/synthbox-[0-9]*/ "$HOME"/Desktop/synthbox-[0-9]*/ 2>/dev/null | head -1)"
    if [ -n "$ZIP" ] && { [ -z "$DIR" ] || [ "$ZIP" -nt "$DIR" ]; }; then
        unzip -oq "$ZIP" -d "$TMP"
        SRC="$(find "$TMP" -maxdepth 1 -type d -name 'synthbox-*' | head -1)"
    elif [ -n "$DIR" ]; then
        SRC="${DIR%/}"
    fi
fi
NEW="$(version_of "$SRC/card/synthbox/app/synthbox_sampler.py")"
if [ -n "$NEW" ] && [ "$NEW" != "$CUR" ]; then
    echo "Нашёл $NEW, переношу в проект"
    cp -R "$SRC/." "$HERE/"
    CUR="$NEW"
    if git rev-parse --git-dir >/dev/null 2>&1; then
        git add -A
        git commit -q -m "Synthbox $NEW" && echo "Версия сохранена"
        git tag -a "v$NEW" -m "Synthbox $NEW" 2>/dev/null
        if git push -q --follow-tags; then echo "Отправлено на GitHub"; else echo "Не получилось отправить на GitHub, пришли это окно Claude"; fi
    fi
elif [ -n "$NEW" ]; then
    echo "Версия $NEW уже в проекте"
else
    echo "Новых обновлений в Загрузках и на Рабочем столе нет"
fi
rm -rf "$TMP"
echo
bash "$HERE/scripts/sbx-install.sh"
echo
read -r -p "Нажми Enter, чтобы закрыть"
