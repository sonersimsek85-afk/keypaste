#!/usr/bin/env python3
"""KeyPaste v0.3 — API testleri (kilit davranışı, sır sızmaması).

Çalıştırma:  ~/.local/share/keypaste/venv/bin/python -m pytest test/ -v
"""
from __future__ import annotations

import json
import sys
import runpy
import urllib.error
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

import sunucu
from kasa import Kasa

PAROLA = "api-test-parola-1234"
SIR = "sk-ant-gizli-api-anahtari-9876543210"


@pytest.fixture()
def istemci(tmp_path: Path, monkeypatch):
    # kasayı ve depoları geçici dizine yönlendir (gerçek kasaya dokunulmaz)
    kasa = Kasa(dizin=tmp_path)
    monkeypatch.setattr(sunucu, "KASA", kasa)
    monkeypatch.setattr(sunucu, "DEPO", tmp_path / "anahtarlar.json")
    monkeypatch.setattr(sunucu, "KATALOG", KOK / "katalog.json")
    with TestClient(sunucu.app) as c:
        yield c, kasa


def kur(c, kasa, sifreli=True):
    r = c.post("/api/kasa/kur", json={"parola": PAROLA, "goc": True})
    assert r.status_code == 200 and r.json()["ok"], r.text
    return r.json()


# ---------- kilit/aç akışı ----------

def test_kasa_durum_baslangicta_kurulu_degil(istemci):
    c, _ = istemci
    d = c.get("/api/kasa/durum").json()
    assert d["ok"] and d["kurulu"] is False


def test_kurulum_sonrasi_veri_doner(istemci):
    c, kasa = istemci
    kur(c, kasa)
    assert c.get("/api/hizmetler").status_code == 200


def test_kilitliyken_katalog_gelir_sir_gelmez(istemci):
    """Kasa kilitliyken KATALOG listelenir (panel boş görünmesin) ama sır/önizleme gelmez,
    veri yazan uçlar 423 döner."""
    c, kasa = istemci
    kur(c, kasa)
    c.post("/api/hizmetler")           # dokunma
    assert c.post("/api/kasa/kilitle").json()["ok"]
    r = c.get("/api/hizmetler")
    assert r.status_code == 200, r.text
    g = r.json()
    assert g["hizmetler"], "kilitliyken katalog boş dönmemeli"
    assert all(h["onizleme"] == {} and h["kayitli"] is False for h in g["hizmetler"])
    assert SIR not in r.text
    assert c.post("/api/kaydet", json={"hizmet": "anthropic", "alanlar": {"api_key": SIR}}).status_code == 423


def test_yanlis_parola_kasayi_acmaz(istemci):
    c, kasa = istemci
    kur(c, kasa)
    c.post("/api/kasa/kilitle")
    r = c.post("/api/kasa/ac", json={"parola": "yanlis-parola-000"}).json()
    assert r["ok"] is False
    assert c.get("/api/kasa/durum").json()["kilitli"] is True          # hâlâ kilitli
    assert c.post("/api/kaydet", json={"hizmet": "anthropic", "alanlar": {"api_key": SIR}}).status_code == 423


def test_dogru_parola_acar(istemci):
    c, kasa = istemci
    kur(c, kasa)
    c.post("/api/kasa/kilitle")
    assert c.post("/api/kasa/ac", json={"parola": PAROLA}).json()["ok"]
    assert c.get("/api/hizmetler").status_code == 200


def test_kasa_kurulu_degilken_eski_davranis(istemci):
    """v0.2 uyumluluğu: kasa yokken uçlar düz metin depoyla çalışır."""
    c, kasa = istemci
    assert kasa.kurulu() is False
    assert c.get("/api/hizmetler").status_code == 200
    assert c.get("/api/durum").json()["kasa"]["kurulu"] is False


# ---------- sır sızıntısı (SC-005 / SC-008) ----------

def test_yanitlarda_sir_gecmez(istemci):
    c, kasa = istemci
    kur(c, kasa)
    kaydet = c.post("/api/hizli-ekle", json={"hizmet": "anthropic", "deger": SIR}).json()
    assert kaydet["ok"], kaydet

    for yol in ("/api/hizmetler", "/api/durum"):
        govde = c.get(yol).text
        assert SIR not in govde, f"{yol} sır sızdırdı!"
    # maskeli önizleme dönmeli
    assert "•" in c.get("/api/hizmetler").text


def test_kasa_dosyasinda_duz_metin_yok(istemci):
    c, kasa = istemci
    kur(c, kasa)
    c.post("/api/hizli-ekle", json={"hizmet": "anthropic", "deger": SIR})
    assert SIR.encode() not in kasa.dosya.read_bytes()


# ---------- otomatik kilit / ayarlar ----------

def test_kilit_suresi_ayarlanir(istemci):
    c, _ = istemci
    assert c.post("/api/kasa/kilit-suresi", json={"dk": 1}).json()["otomatik_kilit_dk"] == 1


def test_otomatik_kilit_api(istemci):
    c, kasa = istemci
    kur(c, kasa)
    c.post("/api/kasa/kilit-suresi", json={"dk": 1})
    kasa._son_etkinlik -= 120          # 2 dakika hareketsizlik simülasyonu
    assert c.get("/api/kasa/durum").json()["kilitli"] is True, "otomatik kilit tetiklenmedi"
    assert c.post("/api/kaydet", json={"hizmet": "anthropic", "alanlar": {"api_key": SIR}}).status_code == 423


# ---------- sıfırlama ----------

def test_sifirlama_onay_ister(istemci):
    c, kasa = istemci
    kur(c, kasa)
    assert c.post("/api/kasa/sifirla", json={"onay": "evet"}).json()["ok"] is False
    assert c.post("/api/kasa/sifirla", json={"onay": "SIFIRLA"}).json()["ok"] is True
    assert c.get("/api/kasa/durum").json()["kurulu"] is False


# ---------- parola değiştirme ----------

def test_parola_degistirme_api(istemci):
    c, kasa = istemci
    kur(c, kasa)
    assert c.post("/api/kasa/parola", json={"eski": PAROLA, "yeni": "yeni-api-parola-9"}).json()["ok"]
    c.post("/api/kasa/kilitle")
    assert c.post("/api/kasa/ac", json={"parola": PAROLA}).json()["ok"] is False
    assert c.post("/api/kasa/ac", json={"parola": "yeni-api-parola-9"}).json()["ok"] is True


# ---------- panel UX: otomatik tanıma + arama sıralaması ----------

def test_hizmetler_eslesme_alanini_dondurur(istemci):
    """Arama sıralaması tarayıcıda yapıldığı için eşleşme anahtarları API'de olmalı."""
    c, kasa = istemci
    kur(c, kasa)
    d = c.get("/api/hizmetler").json()
    gh = [h for h in d["hizmetler"] if h["anahtar"] == "github"]
    assert gh, "github katalogda yok"
    assert gh[0]["eslesme"], "eslesme alanı boş döndü"


@pytest.mark.parametrize("deger,beklenen", [
    ("ghp_" + "A" * 36, "github"),
    ("hf_" + "B" * 25, "huggingface"),
    ("sk-" + "C" * 32, "openai"),
])
def test_tanima_ayirt_edici_onekte_yuksek_guven(istemci, deger, beklenen):
    """Servise özgü önek (ghp_/hf_/sk-) → aday ilk sırada ve 'yüksek' güven."""
    c, kasa = istemci
    kur(c, kasa)
    d = c.post("/api/tani", json={"deger": deger}).json()
    assert d["adaylar"], d
    assert d["adaylar"][0]["anahtar"] == beklenen, d["adaylar"]
    assert d["adaylar"][0]["guven"] == "yüksek", d["adaylar"]


def test_tanima_bilinmeyen_degeri_bos_dondurur(istemci):
    c, kasa = istemci
    kur(c, kasa)
    d = c.post("/api/tani", json={"deger": "bu-bir-anahtar-bicimi-degil"}).json()
    assert d["adaylar"] == [] and d["not"]


def test_eslesmeyen_anahtar_deseni_kabul_etmez(istemci):
    c, kasa = istemci
    kur(c, kasa)
    for deger in ("ghp_cok-kisa", "github_pat_kisa"):
        d = c.post("/api/tani", json={"deger": deger}).json()
        assert d["adaylar"] == []


def test_ara_servis_adi_anahtar_sayfasina_yonlendirir(istemci):
    """Kutuda servis adı yazılınca yönlendirme için bağlantı dönmeli (anahtar sayfası)."""
    c, kasa = istemci
    kur(c, kasa)
    d = c.get("/api/ara?q=kling").json()
    assert d["sonuclar"], d
    ilk = d["sonuclar"][0]
    assert ilk["baglanti"].startswith("http") and ilk["sebep"]


def test_panel_tek_kutu_ve_ek_bolumu(istemci):
    """Ana akış tek kutucuk olmalı; diğer her şey kapalı duran 'Ek' bölümünde."""
    c, kasa = istemci
    kur(c, kasa)
    html = c.get("/").text
    assert 'class="kahraman"' in html and 'id="hizli"' in html
    assert 'Anahtarı yapıştır ya da servis adı yaz' in html
    # kutu iki işli: anahtar → kaydet, servis adı → anahtar sayfasına yönlendir
    assert 'anahtarGibiMi' in html and 'yonlendirCiz' in html and 'data-ac' in html
    assert 'id="ekKat"' in html
    assert 'class="kat"' in html and 'class="kat-ic"' in html
    assert 'id="ekKat" open' not in html          # varsayılan: kapalı
    # katalog, tarama ve arama artık Ek'in içinde olmalı (kahraman bloğundan sonra gelir)
    assert html.index('id="ekKat"') < html.index('id="liste"')
    assert html.index('id="ekKat"') < html.index('id="ara"')


def test_panel_bes_tema_ve_secici_icerir(istemci):
    """Panelde tema seçici + 5 temanın jeton blokları + kalıcı seçim olmalı."""
    c, kasa = istemci
    kur(c, kasa)
    html = c.get("/").text
    assert 'id="temaSec"' in html and "temaUygula" in html
    for t in ["murekkep", "gece", "kagit", "fume", "orman"]:
        assert f'value="{t}"' in html, t
    for t in ["gece", "kagit", "fume", "orman"]:
        assert f'data-tema="{t}"' in html, t
    assert "keypaste-tema" in html          # seçim tarayıcıda hatırlanır


def test_panel_hedef_kutusu_ve_otomatik_tanima_icerir(istemci):
    """Panelde: en üstte tek tık kaydet kutusu + yapıştırınca kendiliğinden tanıma."""
    c, kasa = istemci
    kur(c, kasa)
    html = c.get("/").text
    assert 'id="hedef"' in html
    assert "hedef-kutu" in html
    assert "taniCalistir" in html
    assert "kartaGit" in html


def test_keypaste_al_kilitli_kasada_okuma_reddeder(monkeypatch):
    """keypaste-al HTTP 423 yanıtını kilitli kasa hatasına dönüştürmeli."""
    cli = runpy.run_path(str(KOK / "keypaste-al"))

    def kilitli_urlopen(*args, **kwargs):
        raise urllib.error.HTTPError("http://127.0.0.1:8789/api/al/github",
                                     423, "Locked", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", kilitli_urlopen)
    with pytest.raises(SystemExit) as e:
        cli["cagir"]("/api/al/github")
    assert "kasa kilitli" in str(e.value)


# ---------- güvenlik: token ve .env yol sınırı (sprint 2) ----------

def test_al_yanlis_token_reddeder_dogru_token_kabul_eder(istemci, monkeypatch):
    """Araç ucu yalnız doğru token'la sır verir; yanlış/eksik token 403 döner."""
    c, kasa = istemci
    kur(c, kasa)
    assert c.post("/api/hizli-ekle", json={"hizmet": "anthropic", "deger": SIR}).json()["ok"]
    monkeypatch.setattr(sunucu, "TOKEN", "test-arac-tokeni")

    for basliklar in ({}, {"x-keypaste-token": "yanlis-token"},
                      {"x-keypaste-token": "test-arac-tokeni-fazla"}):
        r = c.get("/api/al/anthropic", headers=basliklar)
        assert r.status_code == 403, (basliklar, r.text)
        assert SIR not in r.text

    r = c.get("/api/al/anthropic", headers={"x-keypaste-token": "test-arac-tokeni"})
    assert r.status_code == 200, r.text
    assert r.json()["alanlar"]["api_key"] == SIR


def test_env_deger_yalniz_ev_altindaki_env_dosyasini_okur(tmp_path, monkeypatch):
    """İstemciden gelen kaynak yolu ev dışına çıkamaz; .env adı ve ev sınırı şart."""
    ev = tmp_path / "ev"
    disari = tmp_path / "disari"
    ev.mkdir()
    disari.mkdir()
    (ev / ".env").write_text("OPENAI_API_KEY=sk-ev-ici\n", encoding="utf-8")
    (disari / ".env").write_text("OPENAI_API_KEY=sk-ev-disi\n", encoding="utf-8")
    (ev / "notlar.txt").write_text("OPENAI_API_KEY=sk-duz-metin\n", encoding="utf-8")
    (ev / ".env.local").symlink_to(disari / ".env")      # ev içinden dışarı kaçış
    monkeypatch.setattr(sunucu, "_ev_dizini", lambda: ev.resolve())

    assert sunucu.env_deger(str(ev / ".env"), "OPENAI_API_KEY") == "sk-ev-ici"
    assert sunucu.env_deger(str(disari / ".env"), "OPENAI_API_KEY") is None
    assert sunucu.env_deger(str(ev / "notlar.txt"), "OPENAI_API_KEY") is None
    assert sunucu.env_deger(str(ev / ".env.local"), "OPENAI_API_KEY") is None
    assert sunucu.env_deger("/etc/passwd", "root") is None
    assert sunucu.env_deger(str(ev / ".env"), "YOK_BOYLE_BIR_DEGISKEN") is None
    assert sunucu.env_deger("", "OPENAI_API_KEY") is None


def test_env_aktar_ev_disindaki_kaynaktan_sir_almaz(istemci, tmp_path):
    """`/api/env-aktar` istemcinin verdiği dosyayı keyfî okumamalı."""
    disari = tmp_path / "gizli.env"
    disari.write_text("OPENAI_API_KEY=sk-ev-disi\n", encoding="utf-8")
    c, kasa = istemci
    kur(c, kasa)
    d = c.post("/api/env-aktar", json={"kayitlar": [
        {"hizmet": "anthropic", "alan": "api_key", "kaynak": str(disari),
         "degisken": "OPENAI_API_KEY"},
    ]}).json()
    assert d["aktarilan"] == 0 and d["hatali"], d
    assert not kasa.kilitli()

