#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/pattern.txt" ]; then
    cp "$SCRIPT_DIR/pattern.txt" "$1/"
elif [ -f "$SCRIPT_DIR/monitor.py" ]; then
    cp "$SCRIPT_DIR/monitor.py" "$1/"
fi
