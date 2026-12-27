#!/bin/sh
# Start the slider screen, then open http://localhost:8765
cd "$(dirname "$0")" || exit 1
PYTHONPATH=../mesa exec ../mesa/.venv/bin/solara run app.py --host localhost --port 8765 "$@"
