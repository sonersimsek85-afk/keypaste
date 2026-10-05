"""Test ortamı: KDF parametrelerini ucuzlatır.

Neden: üretim parametreleri (t=10, m=128 MB) bu makinede hem yavaş (her türetme ~0,25 s)
hem de kararsız donanım nedeniyle ara sıra bozuk sonuç veriyor. Testte KDF'yi
küçültmek testleri hızlı ve tekrarlanabilir yapar — şifreleme yolu aynı kalır.
Üretim doğrulaması: `kdf-kontrol` ve SC-009 ölçümü ayrıca yapılır.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import kasa as kasa_mod


@pytest.fixture(autouse=True)
def hizli_kdf(monkeypatch):
    monkeypatch.setattr(kasa_mod, "KDF_T", 1, raising=False)
    monkeypatch.setattr(kasa_mod, "KDF_M", 1024, raising=False)
    monkeypatch.setattr(kasa_mod, "KDF_P", 1, raising=False)
    yield
