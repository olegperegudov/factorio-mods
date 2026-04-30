#!/usr/bin/env bash
# deploy.sh — синхронизирует репу мода в Factorio mods folder.
# Симлинк/junction между WSL и Windows ненадёжен; вместо него — копия
# через rsync с --delete (удаляет всё лишнее в целевой папке, чтобы
# переименованные/удалённые файлы не оставались мусором).
#
# Запуск: ./scripts/deploy.sh   (из корня репы или откуда угодно)
# После запуска — внутри Factorio: правки в data.lua требуют рестарт
# игры, правки в control.lua подхватываются `/c game.reload_mods()`.

set -euo pipefail

MOD_NAME="underore"
VERSION="$(python3 -c 'import json; print(json.load(open("'"$(dirname "$0")"'/../info.json"))["version"])')"
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DST="/mnt/c/Users/olegp/AppData/Roaming/Factorio/mods/${MOD_NAME}_${VERSION}"

# Кладём только то, что игра реально читает. Скрипты/raw-картинки/служебка
# остаются в репе, в Factorio mods folder не уезжают.
mkdir -p "$DST"
# Кладём всю graphics/ кроме *-raw / *-cropped / oleg-source* (это исходники
# для генерации, игре не нужны и весят много). Logic / locale — целиком.
rsync -a --delete --delete-excluded \
    --exclude='scripts/' \
    --exclude='.git/' \
    --exclude='*-raw.*' \
    --exclude='*-clean.*' \
    --exclude='*-pre.*' \
    --exclude='*-halo-*' \
    --exclude='*-dither-*' \
    --exclude='*-shadow-*' \
    --exclude='*-padded.*' \
    --exclude='*-320.*' \
    --exclude='oleg-source*' \
    --exclude='cave-entrance-ref.*' \
    --exclude='cave-entrance-128.png' \
    --exclude='graphics/tiles/' \
    "$SRC/" "$DST/"

echo "deployed: $DST"
find "$DST" -type f | sort
