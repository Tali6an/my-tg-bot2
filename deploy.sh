#!/usr/bin/env bash
set -e

REPO_DIR="/home/ubuntu/my-tg-bot2/Tali6an"
BRANCH="main"

# Перейти в каталог репозитория
cd "$REPO_DIR"

# Обновить код
git fetch origin
git checkout "$BRANCH"
git pull origin "$BRANCH"

# Подготовить виртуальное окружение
if [ ! -d venv ]; then
  python3 -m venv venv
fi
source venv/bin/activate
pip install --upgrade pip
# Установим зависимости из requirements.txt если он есть, иначе установим aiogram
if [ -f requirements.txt ]; then
  pip install -r requirements.txt
else
  pip install aiogram==3.13.1
fi

# Применить systemd unit (предполагается, что .service файлы уже скопированы в /etc/systemd/system/)
# Обновить конфигурацию systemd и перезапустить сервисы
sudo systemctl daemon-reload
sudo systemctl restart tg-bot
sudo systemctl restart admin-web || true

echo "Deploy finished. Check 'sudo journalctl -u tg-bot -f' for bot logs."