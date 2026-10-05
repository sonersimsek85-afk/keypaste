#!/usr/bin/env bash
# KeyPaste başlatıcı — yalnız 127.0.0.1:8789
set -e
KOK="$HOME/.local/share/keypaste"
# v0.3: KeyPaste kendi venv'ini kullanır (fastapi, uvicorn, cryptography, argon2-cffi)
PY="$HOME/.local/share/keypaste/venv/bin/python"
[ -x "$PY" ] || PY="$HOME/.hermes/hermes-agent/venv/bin/python"
[ -x "$PY" ] || PY="python3"
exec "$PY" -m uvicorn sunucu:app --host 127.0.0.1 --port 8789 --app-dir "$KOK"
