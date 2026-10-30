#!/usr/bin/env python3
"""KeyPaste — tek dosya (PyInstaller) uygulama girişi.

Çalıştırınca yerel sunucuyu 127.0.0.1:8789'da açar ve paneli tarayıcıda gösterir.
Kasa: ~/.config/keypaste/anahtarlar.kasa.json (AES-256-GCM + Argon2id)
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import webbrowser
from pathlib import Path


def _port() -> int:
    return int(os.environ.get("KEYPASTE_PORT", "8789"))


def _dolu(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main() -> int:
    port = _port()
    adres = f"http://127.0.0.1:{port}"
    if _dolu(port):
        print(f"• KeyPaste zaten çalışıyor → {adres}")
        webbrowser.open(adres)
        return 0

    # sunucu.py'yi bulunduğu yerden içe al (pakette _MEIPASS, kaynakta bu dosyanın yanı)
    kok = Path(getattr(sys, "_MEIPASS", "") or Path(__file__).resolve().parent)
    if str(kok) not in sys.path:
        sys.path.insert(0, str(kok))

    import uvicorn  # noqa: PLC0415
    from sunucu import app  # noqa: PLC0415

    print(f"• KeyPaste açılıyor → {adres}   (kapatmak için Ctrl+C)")
    threading.Timer(1.0, lambda: webbrowser.open(adres)).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
