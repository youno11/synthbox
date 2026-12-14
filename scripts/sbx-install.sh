#!/bin/bash
# Installs Synthbox from this project onto the console's SD card when the card is in the Mac.
# Usage: scripts/sbx-install.sh [--auto]
#   --auto  quiet mode for the background helper: does nothing unless the card is there and
#           holds an older version, shows a notification, ejects the card when done.
# The card is found at $SBX_VOLUMES/EASYROMS (default /Volumes/EASYROMS).
set -u
AUTO=0
[ "${1:-}" = "--auto" ] && AUTO=1
HERE="$(cd "$(dirname "$0")/.." && pwd)"
VOLUMES="${SBX_VOLUMES:-/Volumes}"
CARD="$VOLUMES/EASYROMS"
LOG="$HOME/Library/Logs/synthbox-install.log"
mkdir -p "$(dirname "$LOG")" 2>/dev/null

say() { echo "$*"; echo "$(date '+%F %T') $*" >> "$LOG" 2>/dev/null; }
notify() {
    say "$1"
    if [ "$AUTO" = 1 ] && command -v osascript >/dev/null 2>&1; then
        osascript -e "display notification \"$1\" with title \"Synthbox\"" >/dev/null 2>&1
    fi
}
version_of() { grep -m1 '^VERSION = ' "$1" 2>/dev/null | sed 's/VERSION = "\(.*\)"/\1/'; }

LOCK="${TMPDIR:-/tmp}/synthbox-install.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
    [ "$AUTO" = 1 ] && exit 0                     # another run is already copying (the card mounts twice)
    say "Установка уже идёт в другом окне."
    exit 1
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

if [ ! -d "$CARD/synthbox" ]; then
    [ "$AUTO" = 1 ] && exit 0
    say "Карта не найдена: вставь её в Mac и подожди, пока появится EASYROMS."
    exit 1
fi
NEW="$(version_of "$HERE/card/synthbox/app/synthbox_sampler.py")"
OLD="$(version_of "$CARD/synthbox/app/synthbox_sampler.py")"
if [ -z "$NEW" ]; then
    say "В проекте не найден семплер: $HERE"
    exit 1
fi
# sound folders the card lacks, or holds fewer files of
LIB_TODO=""
for d in "$HERE"/card/synthbox/library/*/; do
    [ -d "$d" ] || continue
    n=$(basename "$d")
    a=$(find "$d" -name '*.wav' 2>/dev/null | wc -l | tr -d ' ')
    b=$(find "$CARD/synthbox/library/$n" -name '*.wav' 2>/dev/null | wc -l | tr -d ' ')
    [ "$a" -gt "$b" ] && LIB_TODO="$LIB_TODO|$n"
done
SONGS_DIFF=0
if [ -d "$HERE/card/synthbox/songs" ]; then
    diff -rq "$HERE/card/synthbox/songs" "$CARD/synthbox/songs" >/dev/null 2>&1 || SONGS_DIFF=1
fi
if [ "$NEW" = "$OLD" ] && [ -z "$LIB_TODO" ] && [ "$SONGS_DIFF" = 0 ]; then
    [ "$AUTO" = 1 ] && exit 0
    say "На карте уже стоит $NEW, ставить нечего."
    exit 0
fi

say "Ставлю Synthbox $NEW на карту (было: ${OLD:-нет})"
mkdir -p "$CARD/synthbox/app" "$CARD/synthbox/icon" "$CARD/synthbox/splash" || exit 1
cp -R "$HERE/card/synthbox/app/." "$CARD/synthbox/app/" || { notify "Ошибка: не удалось скопировать семплер"; exit 1; }
cp -R "$HERE/card/synthbox/icon/." "$CARD/synthbox/icon/" 2>/dev/null
cp -R "$HERE/card/synthbox/splash/." "$CARD/synthbox/splash/" 2>/dev/null
for f in "$HERE"/card/tools/*.sh; do
    [ -f "$f" ] && cp "$f" "$CARD/tools/" 2>/dev/null
done
if [ -n "$LIB_TODO" ]; then
    mkdir -p "$CARD/synthbox/library"
    IFS='|'
    for n in $LIB_TODO; do
        [ -n "$n" ] || continue
        say "Копирую звуки: $n"
        cp -R "$HERE/card/synthbox/library/$n" "$CARD/synthbox/library/" || { notify "Ошибка при копировании звуков $n"; exit 1; }
    done
    unset IFS
fi
if [ -d "$HERE/card/synthbox/songs" ]; then
    mkdir -p "$CARD/synthbox/songs"
    for f in "$HERE"/card/synthbox/songs/*/*.json; do      # songs moved into folders: drop the old loose copies
        [ -f "$f" ] && rm -f "$CARD/synthbox/songs/$(basename "$f")"
    done
    cp -R "$HERE/card/synthbox/songs/." "$CARD/synthbox/songs/"
fi
rm -rf "$CARD/synthbox/app/__pycache__" 2>/dev/null
command -v dot_clean >/dev/null 2>&1 && dot_clean -m "$CARD" >/dev/null 2>&1
sync
GOT="$(version_of "$CARD/synthbox/app/synthbox_sampler.py")"
if [ "$GOT" != "$NEW" ]; then
    notify "Ошибка: на карте $GOT вместо $NEW"
    exit 1
fi
if command -v diskutil >/dev/null 2>&1; then
    if diskutil eject "$CARD" >/dev/null 2>&1; then
        notify "Synthbox $NEW на карте. Карту можно вынимать."
    else
        notify "Synthbox $NEW на карте. Извлеки карту значком ⏏."
    fi
else
    notify "Synthbox $NEW на карте."
fi
exit 0
