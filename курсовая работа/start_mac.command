#!/bin/bash
# Двойной щелчок в Finder запускает сайт BondML Analytics (macOS).
cd "$(dirname "$0")" || exit 1
if ! command -v php >/dev/null 2>&1; then
  echo "PHP не найден. Установите: brew install php (см. README.md)."
  echo "Запускаю без PHP через Python (список облигаций читается из data/bonds.json)..."
  ( sleep 1; open "http://localhost:8000" ) &
  exec python3 -m http.server 8000 -d public
fi
PORT=8000
while lsof -i :"$PORT" >/dev/null 2>&1; do PORT=$((PORT+1)); done
echo "BondML Analytics: http://localhost:$PORT  (остановить — Ctrl+C или закрыть окно)"
( sleep 1; open "http://localhost:$PORT" ) &
exec php -S "localhost:$PORT" -t public
