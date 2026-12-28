#!/data/data/com.termux/files/usr/bin/bash
set -e
if [ -f .env ]; then
  set -a
  source .env
  set +a
fi
echo "Starting EGO-GITBOT v6.0..."
python bot.py
