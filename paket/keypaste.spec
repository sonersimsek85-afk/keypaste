# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller derleme tanımı — Linux ve Windows için tek dosya KeyPaste.

Kullanım (depo kökünde):
    pyinstaller paket/keypaste.spec --noconfirm
Çıktı: dist/keypaste (Linux) veya dist/keypaste.exe (Windows)
"""
from pathlib import Path

KOK = Path(SPECPATH).resolve().parent          # depo kökü
AD = "keypaste"

a = Analysis(
    [str(KOK / "keypaste_app.py")],
    pathex=[str(KOK)],
    binaries=[],
    datas=[
        (str(KOK / "arayuz.html"), "."),
        (str(KOK / "katalog.json"), "."),
    ],
    hiddenimports=[
        "uvicorn.logging", "uvicorn.loops", "uvicorn.loops.auto",
        "uvicorn.protocols", "uvicorn.protocols.http", "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets", "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan", "uvicorn.lifespan.on",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=AD,
    debug=False,
    strip=False,
    upx=False,
    console=True,
    icon=None,
)
