#!/bin/sh
# Start the office, then open http://localhost:8765
cd "$(dirname "$0")" || exit 1
# Use the Mesa copy next to this folder if there is one
if [ -x ../mesa/.venv/bin/python ]; then
  PYTHONPATH=../mesa exec ../mesa/.venv/bin/python server.py
fi
exec python3 server.py
