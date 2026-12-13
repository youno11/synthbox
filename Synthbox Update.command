#!/bin/bash
# Double-click: takes the newest synthbox-X.Y.Z-files.zip from Downloads or Desktop, puts it into
# this project, saves it to GitHub, and installs it on the card if the card is in the Mac.
cd "$(dirname "$0")" || exit 1
HERE="$(pwd)"
echo "Synthbox: обновление"
echo
version_of() { grep -m1 '^VERSION = ' "$1" 2>/dev/null | sed 's/VERSION = "\(.*\)"/\1/'; }
CUR="$(version_of card/synthbox/app/synthbox_sampler.py)"
echo "Сейчас в проекте: $CUR"

ZIP="$(ls -t "$HOME"/Downloads/synthbox-*-files*.zip "$HOME"/Desktop/synthbox-*-files*.zip 2>/dev/null | head -1)"
if [ -n "$ZIP" ]; then
    TMP="$(mktemp -d)"
    unzip -oq "$ZIP" -d "$TMP"
    SRC="$(find "$TMP" -maxdepth 1 -type d -name 'synthbox-*' | head -1)"
    NEW="$(version_of "$SRC/card/synthbox/app/synthbox_sampler.py")"
    if [ -n "$NEW" ] && [ "$NEW" != "$CUR" ]; then
        echo "Нашёл $NEW в $(basename "$ZIP"), переношу в проект"
        cp -R "$SRC/." "$HERE/"
        CUR="$NEW"
        if git rev-parse --git-dir >/dev/null 2>&1; then
            git add -A
            git commit -q -m "Synthbox $NEW" && echo "Версия сохранена"
            git tag -a "v$NEW" -m "Synthbox $NEW" 2>/dev/null
            if git push -q --follow-tags; then echo "Отправлено на GitHub"; else echo "Не получилось отправить на GitHub, пришли это окно Claude"; fi
        fi
    else
        echo "Новых архивов нет (последний: $(basename "$ZIP"), $NEW)"
    fi
    rm -rf "$TMP"
else
    echo "Архивов synthbox-*-files.zip в Загрузках и на Рабочем столе нет"
fi
echo
bash "$HERE/scripts/sbx-install.sh"
echo
read -r -p "Нажми Enter, чтобы закрыть"
