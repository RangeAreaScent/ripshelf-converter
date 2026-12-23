#!/bin/bash
# .app 없이 실행. 처음이면 setup.command를 먼저 돌린다.
cd "$(dirname "$0")" || exit 1
[ -x .venv/bin/python ] || ./setup.command || exit 1
exec .venv/bin/python app.py
