#!/bin/sh
# Start the office, then open http://localhost:8765
cd "$(dirname "$0")" || exit 1
PYTHONPATH=../mesa exec ../mesa/.venv/bin/python server.py
