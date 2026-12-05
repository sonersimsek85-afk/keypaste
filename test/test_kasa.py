#!/usr/bin/env python3
"""KeyPaste v0.3 — şifreli kasa testleri (pytest).

Kapsam: spec.md'deki kabul senaryoları ve başarı ölçütleri.
Çalıştırma:  ~/.local/share/keypaste/venv/bin/python -m pytest test/ -v
"""
from __future__ import annotations

import json
import os
import stat
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasa import (Kasa, KasaHatasi, KasaKilitli, PAROLA_ASGARI,
                  SIFIRLAMA_IFADESI, VARSAYILAN_KILIT_DK)

PAROLA = "test-parola-1234"
YENI = "yeni-parola-5678"


@pytest.fixture()
def kasa(tmp_path: Path) -> Kasa:
    return Kasa(dizin=tmp_path)


# ---------- P1: kur / aç / kilitle ----------

def test_kurulum_ve_acma(kasa: Kasa):
    assert not kasa.kurulu() and kasa.kilitli()
    s = kasa.olustur(PAROLA)
    assert s["ok"] and kasa.kurulu() and not kasa.kilitli()

    kasa.kilit()
    assert kasa.kilitli()
    kasa.ac(PAROLA)
    assert not kasa.kilitli()


def test_yanlis_parola_reddedilir(kasa: Kasa):
    kasa.olustur(PAROLA)
    kasa.kilit()
    with pytest.raises(KasaHatasi) as e:
        kasa.ac("yanlis-parola-9999")
    assert "parola" in str(e.value).lower() or "açılamadı" in str(e.value).lower()
    assert kasa.kilitli()          # kasa açılmamalı


def test_hatalı_master_parola_bellekteki_dek_anahtarini_kaldirmamalı(kasa: Kasa):
    """Hatalı parola denemesi kasayı açmamalı ve bellekteki DEK'ı bırakmamalı."""
    kasa.olustur(PAROLA)
    kasa.kilit()
    with pytest.raises(KasaHatasi):
        kasa.ac("tamamen-hatali-master-parola")
    assert kasa.kilitli()
    assert kasa._dek is None


def test_kisa_parola_reddedilir(kasa: Kasa):
    with pytest.raises(KasaHatasi):
        kasa.olustur("kisa")


def test_ikinci_kurulum_engellenir(kasa: Kasa):
    kasa.olustur(PAROLA)
    with pytest.raises(KasaHatasi):
        kasa.olustur("baska-parola-123")


def test_kilitliyken_okuma_sizmaz(kasa: Kasa):
    kasa.olustur(PAROLA)
    kasa.yaz({"hizmet-a": {"alanlar": {"api_key": "gizli-deger"}}})
    kasa.kilit()
    with pytest.raises(KasaKilitli):
        kasa.oku()
    with pytest.raises(KasaKilitli):
        kasa.yaz({"x": 1})


def test_kurulu_degilse_bos_doner(kasa: Kasa):
    assert kasa.oku() == {}


# ---------- SC-005: düz metin sızıntısı yok ----------

def test_sifreli_dosyada_duz_metin_yok(kasa: Kasa):
    sir = "sk-ant-super-gizli-anahtar-degeri-1234567890"
    kasa.olustur(PAROLA)
    kasa.yaz({"anthropic": {"alanlar": {"api_key": sir}}})
    ham = kasa.dosya.read_bytes()
    assert sir.encode() not in ham
    assert PAROLA.encode() not in ham
    # JSON yapısı okunabilir ama sırlar şifreli
    govde = json.loads(ham)
    assert govde["bicim"] == 1 and "icerik" in govde and "salt" not in json.dumps(govde)


def test_dosya_ve_dizin_izinleri(kasa: Kasa):
    kasa.olustur(PAROLA)
    assert stat.S_IMODE(kasa.dosya.stat().st_mode) == 0o600
    assert stat.S_IMODE(kasa.dizin.stat().st_mode) == 0o700


# ---------- kurcalama (GCM etiketi) ----------

def test_kurcalanmis_icerik_cozulemez(kasa: Kasa):
    kasa.olustur(PAROLA)
    kasa.yaz({"a": {"alanlar": {"api_key": "deger1"}}})
    govde = json.loads(kasa.dosya.read_text(encoding="utf-8"))

    import base64
    ct = bytearray(base64.b64decode(govde["icerik"]["ct"]))
    ct[0] ^= 0x01                                  # tek bit değişimi
    govde["icerik"]["ct"] = base64.b64encode(bytes(ct)).decode()
    kasa.dosya.write_text(json.dumps(govde), encoding="utf-8")

    with pytest.raises(KasaHatasi):
        kasa.oku()


def test_kurcalanmis_sarmalama_acilamaz(kasa: Kasa):
    kasa.olustur(PAROLA)
    govde = json.loads(kasa.dosya.read_text(encoding="utf-8"))
    import base64
    ct = bytearray(base64.b64decode(govde["sarmalama"]["ct"]))
    ct[0] ^= 0x01
    govde["sarmalama"]["ct"] = base64.b64encode(bytes(ct)).decode()
    kasa.dosya.write_text(json.dumps(govde), encoding="utf-8")
    kasa.kilit()
    with pytest.raises(KasaHatasi):
        kasa.ac(PAROLA)


def test_gcm_etiketi_bozuk_icerik_okunamaz(kasa: Kasa):
    """İçerik bloku son baytındaki GCM etiketi değişirse çözüm hatası vermeli."""
    kasa.olustur(PAROLA)
    kasa.yaz({"a": {"alanlar": {"api_key": "deger"}}})
    govde = json.loads(kasa.dosya.read_text(encoding="utf-8"))

    import base64
    ct = bytearray(base64.b64decode(govde["icerik"]["ct"]))
    ct[-1] ^= 0x80
    govde["icerik"]["ct"] = base64.b64encode(bytes(ct)).decode()
    kasa.dosya.write_text(json.dumps(govde), encoding="utf-8")

    with pytest.raises(KasaHatasi):
        kasa.oku()


# ---------- P2: göç ----------

def test_goc_kayitlari_korur_ve_yedek_birakir(kasa: Kasa):
    kayitlar = {"openai": {"alanlar": {"api_key": "sk-test-1"}},
                "anthropic": {"alanlar": {"api_key": "sk-ant-test-2"}}}
    kasa.duz_dosya.write_text(json.dumps(kayitlar), encoding="utf-8")

    s = kasa.olustur(PAROLA, goc=True)
    assert s["goc"] is True and s["kayit"] == 2 and s["yedek"]
    assert kasa.oku() == kayitlar                             # birebir korunur (SC-004)
    assert Path(s["yedek"]).exists()                          # yedek duruyor
    assert kasa.duz_dosya.exists()                            # düz metin OTOMATİK SİLİNMEZ (FR-011)


def test_goc_yedegi_okunabilir(kasa: Kasa):
    kasa.duz_dosya.write_text(json.dumps({"a": {"alanlar": {"api_key": "x"}}}), encoding="utf-8")
    kasa.olustur(PAROLA, goc=True)
    r = kasa.yedekten_don()
    assert r["ok"] and r["kayit"] == 1


def test_goc_kapali(kasa: Kasa):
    kasa.duz_dosya.write_text(json.dumps({"a": {"alanlar": {"api_key": "x"}}}), encoding="utf-8")
    s = kasa.olustur(PAROLA, goc=False)
    assert s["goc"] is False and kasa.oku() == {}


# ---------- parola değiştirme (zarf şifreleme avantajı) ----------

def test_parola_degistirme(kasa: Kasa):
    kasa.olustur(PAROLA)
    veri = {"a": {"alanlar": {"api_key": "deger"}}}
    kasa.yaz(veri)
    icerik_once = kasa.dosya.read_text(encoding="utf-8")

    kasa.parola_degistir(PAROLA, YENI)
    assert kasa.oku() == veri                       # içerik yeniden şifrelenmedi ama okunuyor
    kasa.kilit()
    with pytest.raises(KasaHatasi):
        kasa.ac(PAROLA)
    kasa.ac(YENI)
    assert kasa.oku() == veri
    # içerik bloğu değişmemeli (yalnız sarmalama + KDF tuzu değişti)
    govde_once = json.loads(icerik_once)["icerik"]["ct"]
    govde_sonra = json.loads(kasa.dosya.read_text(encoding="utf-8"))["icerik"]["ct"]
    assert govde_once == govde_sonra


def test_yanlis_eski_parola_ile_degistirilemez(kasa: Kasa):
    kasa.olustur(PAROLA)
    with pytest.raises(KasaHatasi):
        kasa.parola_degistir("yanlis-1234", YENI)


# ---------- P3: otomatik kilit ----------

def test_otomatik_kilit(kasa: Kasa):
    kasa.olustur(PAROLA)
    kasa.ayar_yaz("otomatik_kilit_dk", 1)
    kasa._son_etkinlik = time.time() - 61          # 1 dakikadan fazla hareketsiz
    assert kasa.denetle_otomatik_kilit() is True
    assert kasa.kilitli()
    with pytest.raises(KasaKilitli):
        kasa.oku()


def test_otomatik_kilit_kapali(kasa: Kasa):
    kasa.olustur(PAROLA)
    kasa.ayar_yaz("otomatik_kilit_dk", 0)
    kasa._son_etkinlik = time.time() - 99999
    assert kasa.denetle_otomatik_kilit() is False
    assert not kasa.kilitli()


def test_otomatik_kilit_sure_bittiğinde_kalan_sure_0_olur(kasa: Kasa):
    kasa.olustur(PAROLA)
    kasa.ayar_yaz("otomatik_kilit_dk", 1)
    kasa._son_etkinlik = time.time() - 61
    assert kasa.kalan_sn() == 0
    assert kasa.denetle_otomatik_kilit() is True
    assert kasa.kilitli()


def test_kalan_sure_bildirilir(kasa: Kasa):
    kasa.olustur(PAROLA)
    kasa.ayar_yaz("otomatik_kilit_dk", VARSAYILAN_KILIT_DK)
    kalan = kasa.kalan_sn()
    assert 0 < kalan <= VARSAYILAN_KILIT_DK * 60


# ---------- P5: sıfırlama / kurtarma ----------

def test_sifirlama_onay_ifadesi_ister(kasa: Kasa):
    kasa.olustur(PAROLA)
    with pytest.raises(KasaHatasi):
        kasa.sifirla("evet")
    assert kasa.kurulu()


def test_sifirlama_arsivler(kasa: Kasa):
    kasa.olustur(PAROLA)
    r = kasa.sifirla(SIFIRLAMA_IFADESI)
    assert r["ok"] and not kasa.kurulu() and kasa.kilitli()
    assert Path(r["arsiv"]).exists()


# ---------- SC-009: KDF süresi makul ----------

def test_kdf_suresi_makul(kasa: Kasa, monkeypatch):
    """ÜRETİM parametreleriyle ölçüm (SC-009: hedef ~100-500 ms)."""
    import kasa as km
    monkeypatch.setattr(km, "KDF_T", 3, raising=False)
    monkeypatch.setattr(km, "KDF_M", 131072, raising=False)
    monkeypatch.setattr(km, "KDF_P", 4, raising=False)
    t0 = time.time()
    kasa.olustur(PAROLA)
    sure = time.time() - t0
    assert 0.05 < sure < 5.0, f"Argon2id süresi hedef dışı: {sure:.2f} sn"
    # dosyaya üretim parametreleri yazılmalı
    govde = json.loads(kasa.dosya.read_text(encoding="utf-8"))
    assert govde["kdf"]["t"] == 3 and govde["kdf"]["m"] == 131072


# ---------- kararsız donanım dayanıklılığı ----------

def test_bozuk_turetme_acmayi_engellemez(kasa: Kasa, monkeypatch):
    """Bozuk bir türetme (bu makinede ~%10 görülüyor) tekrar denemeyle aşılmalı."""
    kasa.olustur(PAROLA)
    veri = {"a": {"alanlar": {"api_key": "v"}}}
    kasa.yaz(veri)
    kasa.kilit()

    gercek = Kasa._kek
    sayac = {"n": 0}

    def hatali(parola, tuz, t, m, p):
        sayac["n"] += 1
        return bytes(32) if sayac["n"] % 3 == 1 else gercek(parola, tuz, t, m, p)

    monkeypatch.setattr(Kasa, "_kek", staticmethod(hatali))
    kasa.ac(PAROLA)                       # ilk deneme bozuk → ikinci tutmalı
    assert not kasa.kilitli() and kasa.oku() == veri


def test_yazma_dogrulanamazsa_hata_verir(kasa: Kasa, monkeypatch):
    kasa.olustur(PAROLA)
    monkeypatch.setattr(Kasa, "_icerik_dogrula", lambda self, veri: False)
    with pytest.raises(KasaHatasi):
        kasa.yaz({"a": {"alanlar": {"api_key": "v"}}})
    kayit = kasa.olay_dosya.read_text(encoding="utf-8")
    assert "yazma_dogrulama_basarisiz" in kayit


def test_kurulum_dogrulanamazsa_kasa_birakmaz(kasa: Kasa, monkeypatch):
    monkeypatch.setattr(Kasa, "_govde_dogrula", lambda self, parola, govde: False)
    with pytest.raises(KasaHatasi):
        kasa.olustur(PAROLA)
    assert not kasa.kurulu()              # yarım/bozuk kasa bırakılmaz


# ---------- olay kaydı sır içermez ----------

def test_olay_kaydi_sir_icermez(kasa: Kasa):
    kasa.olustur(PAROLA)
    kasa.yaz({"a": {"alanlar": {"api_key": "cok-gizli-deger-xyz"}}})
    kasa.kilit()
    try:
        kasa.ac("yanlis-parola-000")
    except KasaHatasi:
        pass
    kayit = kasa.olay_dosya.read_text(encoding="utf-8")
    assert "cok-gizli-deger-xyz" not in kayit and PAROLA not in kayit
    assert "kasa_kuruldu" in kayit and "kasa_kilitlendi" in kayit
