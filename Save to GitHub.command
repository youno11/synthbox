#!/bin/bash
# Двойной щелчок: сохраняет все изменения проекта Synthbox на GitHub.
cd "$(dirname "$0")" || exit 1
echo "Synthbox: сохранение на GitHub"
echo
if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "Этот файл должен лежать в папке проекта synthbox."
  read -r -p "Нажми Enter, чтобы закрыть"
  exit 1
fi
git add -A
if git diff --cached --quiet; then
  echo "Новых изменений нет."
else
  git status --short
  echo
  read -r -p "Что изменил? (можно оставить пустым и нажать Enter): " MSG
  [ -z "$MSG" ] && MSG="Обновление $(date '+%Y-%m-%d %H:%M')"
  git commit -q -m "$MSG" && echo "Версия сохранена: $MSG"
fi
echo
echo "Отправляю на GitHub..."
if git pull --rebase --autostash -q && git push -q --follow-tags; then
  echo "Готово. Всё на GitHub."
else
  echo "Не получилось отправить. Сфотографируй это окно и пришли Claude."
fi
echo
read -r -p "Нажми Enter, чтобы закрыть"
