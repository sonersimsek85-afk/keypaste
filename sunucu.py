#!/usr/bin/env python3
"""KeyPaste — yerel AI API anahtarı kasası (yalnız 127.0.0.1:8789).

Sürüm 0.2: anahtar yapıştır → servisi kendiliğinden tanı → kaydet; ayrıca .env tarama/içe aktarma.

Depo:    ~/.config/keypaste/anahtarlar.json   (chmod 600, atomik yazım)
Katalog: ~/.local/share/keypaste/katalog.json
Güvenlik: anahtar değeri hiçbir HTTP yanıtında dönmez; panelde maskeli gösterilir.
"""
from __future__ import annotations
import hmac, json, os, re, secrets, stat, sys, urllib.error, urllib.request
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from kasa import Kasa, KasaHatasi, KasaKilitli, parola_guclu_mu

KOK = Path.home() / ".local/share/keypaste"


def _kaynak_dir() -> Path:
    """arayuz.html/katalog.json nerede? Tek dosya (PyInstaller) pakette _MEIPASS,
    kaynak ağacında dosyanın yanı, kurulu düzende ~/.local/share/keypaste."""
    adaylar = [Path(getattr(sys, "_MEIPASS", "")) if getattr(sys, "_MEIPASS", "") else None,
               Path(__file__).resolve().parent, KOK]
    for d in adaylar:
        if d and (d / "katalog.json").exists():
            return d
    return KOK


KATALOG = _kaynak_dir() / "katalog.json"
DEPO = Path.home() / ".config/keypaste/anahtarlar.json"
# Şifreli kasa (v0.3). KEYPASTE_DIZIN ile test/çoklu kurulum için dizin değiştirilebilir.
KASA = Kasa(dizin=os.environ.get("KEYPASTE_DIZIN"))
SURUM = "0.3.2"

# .env taramasında atlanacak dizinler
ATLA = {"node_modules", ".git", "venv", ".venv", "site-packages", "__pycache__", ".cache", "snap",
        ".local/share", ".npm", ".cargo", ".rustup", ".mozilla", ".config", "proc", "sys", "dev"}
ENV_ADLARI = {".env", ".env.local", ".env.dev", ".env.development", ".env.production", "env", ".env.example"}
AZAMI_DOSYA = 4000
AZAMI_BOYUT = 262144

app = FastAPI(title="KeyPaste")


@app.exception_handler(KasaKilitli)
def _kilitli_yanit(_req: Request, _hata: KasaKilitli):
    """Kasa kilitliyken SIR DÖNDÜRÜLMEZ: 423 Locked."""
    return JSONResponse(status_code=423, content={
        "ok": False, "kilitli": True,
        "hata": "kasa kilitli — panelden master parola ile aç"})


@app.middleware("http")
async def _etkinlik(request: Request, call_next):
    """Her istekte son etkinlik zamanını tazeler; süre dolduysa otomatik kilitler."""
    if KASA.kurulu() and not KASA.kilitli():
        KASA.denetle_otomatik_kilit()      # ÖNCE süre doldu mu? (dokunmak süreyi sıfırlar)
        if not KASA.kilitli():
            KASA.dokun()                   # sonra etkinliği tazele
    return await call_next(request)


def katalog_oku() -> dict:
    return json.loads(KATALOG.read_text(encoding="utf-8"))


def hizmetler() -> dict:
    return {h["anahtar"]: h for h in katalog_oku()["hizmetler"]}


def depo_oku() -> dict:
    """Şifreli kasa kuruluysa oradan okur; kilitliyse KasaKilitli yükseltir (sır sızmaz)."""
    if KASA.kurulu():
        return KASA.oku()
    if DEPO.exists():
        try:
            return json.loads(DEPO.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def depo_yaz(d: dict) -> None:
    """Şifreli kasaya yazar (kuruluysa); değilse v0.2 düz metin davranışı aynen korunur."""
    if KASA.kurulu():
        KASA.yaz(d)
        return
    DEPO.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(DEPO.parent, stat.S_IRWXU)  # 700
    gecici = DEPO.with_suffix(".tmp")
    gecici.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    os.chmod(gecici, stat.S_IRUSR | stat.S_IWUSR)
    gecici.replace(DEPO)


def maskele(deger: str) -> str:
    d = str(deger or "")
    if not d:
        return ""
    return ("•" * len(d)) if len(d) <= 6 else f"{d[:2]}{'•' * 6}{d[-4:]}"


import re, json, urllib.request, urllib.error

def _json_yolu(veri, yol):
    for p in yol:
        try:
            veri = veri[p] if isinstance(p, int) else veri.get(p)
        except (KeyError, IndexError, TypeError):
            return None
        if veri is None:
            return None
    return veri


def _oto_dene(kaynak: dict, alanlar: dict, basliklar_ham: dict):
    """Tek bir kaynaktan değer okumayı dener. Dönüş: (deger|None, hata|None)."""
    try:
        url = (kaynak.get("url") or "").format(**alanlar)
        basliklar = {k: str(v).format(**alanlar) for k, v in (basliklar_ham or {}).items()}
    except (KeyError, IndexError):
        return None, "eksik alan"
    try:
        istek = urllib.request.Request(url, headers=basliklar)
        with urllib.request.urlopen(istek, timeout=10) as y:
            veri = json.loads(y.read().decode("utf-8", "ignore"))
    except urllib.error.HTTPError as h:
        try:
            govde = json.loads(h.read().decode("utf-8", "ignore"))
            msj = "; ".join(x.get("message", "") for x in (govde.get("errors") or [])) or f"HTTP {h.code}"
        except Exception:
            msj = f"HTTP {h.code}"
        if "Invalid access token" in msj:
            msj = "token geçersiz (Cloudflare reddetti) — panelden yeni token oluştur"
        elif "Invalid request headers" in msj:
            msj = "anahtar başlığı bozuk — token'ı Copy butonuyla yeniden kopyala"
        elif "Authentication error" in msj or "10000" in msj:
            msj = "kimlik doğrulanamadı — token geçersiz"
        return None, msj
    except Exception as h:
        return None, str(h) or h.__class__.__name__
    deger = _json_yolu(veri, kaynak.get("yol") or [])
    return (str(deger) if deger else None), None


def _otomatik_tamamla(tanim: dict, alanlar: dict) -> tuple[dict, dict]:
    """Katalogdaki 'otomatik' alanları sağlayıcıdan kendisi bulur (ör. Cloudflare account_id).

    Alan boşsa tanımdaki uç(lar)a token'la gidilir; ilk değer bulunan kaynak kullanılır.
    Dönüş: (alanlar, {alan: neden_bulunamadi})
    """
    hatalar: dict = {}
    for oto in tanim.get("otomatik") or []:
        alan = oto.get("alan")
        if not alan or alanlar.get(alan):
            continue
        ham_anahtar = str(alanlar.get(oto.get("kaynak_alan") or "api_key") or "")
        if oto.get("uzunluk") and len(ham_anahtar) != oto["uzunluk"]:
            hatalar[alan] = f"anahtar {oto['uzunluk']} karakter olmalı, {len(ham_anahtar)} geldi"
            continue
        if oto.get("desen") and not re.search(oto["desen"], ham_anahtar):
            hatalar[alan] = "anahtar biçimi tanınmadı — eksik kopyalanmış olabilir"
            continue
        if ham_anahtar.startswith("cfk_"):
            hatalar[alan] = ("Global API Key (cfk_) olmaz — API Tokens → 'Workers AI' şablonuyla "
                             "scoped token (cfut_) oluştur")
            continue
        kaynaklar = oto.get("kaynaklar") or [{"url": oto.get("url"), "yol": oto.get("yol")}]
        son_hata = None
        for kaynak in kaynaklar:
            deger, hata = _oto_dene(kaynak, alanlar, oto.get("basliklar") or {})
            if deger:
                alanlar[alan] = deger
                son_hata = None
                break
            son_hata = hata or "hesap bulunamadı"
        if alan not in alanlar:
            ipucu = oto.get("ipucu")
            hatalar[alan] = f"{son_hata}" + (f" — {ipucu}" if ipucu else "")
    return alanlar, hatalar


def kaydet_ic(hizmet: str, alanlar: dict) -> tuple[bool, str]:
    tanim = hizmetler().get(hizmet)
    if not tanim:
        return False, "bilinmeyen hizmet"
    gecerli = [a["ad"] for a in tanim["alanlar"]]
    temiz = {a: str(v).strip() for a, v in alanlar.items() if a in gecerli and str(v).strip()}
    # Anahtar alanlarında boşluk/satır sonu olmaz: kopyalamadan gelen gizli satır kırıkları
    # Authorization başlığını bozup "Invalid request headers" hatasına yol açıyor.
    temiz = {a: re.sub(r"\s+", "", v) if ("key" in a or "token" in a) else v for a, v in temiz.items()}
    if not temiz:
        return False, "boş kayıt"
    temiz, oto_hata = _otomatik_tamamla(tanim, temiz)
    d = depo_oku()
    mevcut = (d.get(hizmet) or {}).get("alanlar") or {}
    mevcut.update(temiz)
    # Kısmi kayıt: kullanıcı alanları tek tek girebilsin (ID'yi gir-kaydet, sonra anahtarı gir-kaydet).
    d[hizmet] = {"alanlar": mevcut, "guncelleme": datetime.now().strftime("%Y-%m-%d %H:%M")}
    depo_yaz(d)
    eksik = [a for a in gecerli if a not in mevcut]
    if eksik:
        neden = "; ".join(f"{a}: {oto_hata[a]}" for a in eksik if oto_hata.get(a))
        return True, f"kısmen kaydedildi — eksik: {', '.join(eksik)}" + (f" ({neden})" if neden else "")
    return True, "kaydedildi"


# ---------------- tanıma ----------------

def _ayirt_edici_onek(desen: str) -> bool:
    """Desen ayırt edici sabit bir önekle mi başlıyor?

    `^ghp_`, `^hf_`, `^github_pat_`, `^sk-` gibi önekler o servise özgüdür →
    bu durumda tahmin "yüksek" güven sayılır. Genel karakter sınıfıyla başlayan
    (`^[A-Za-z0-9]{40}$` gibi) desenler ayırt edici değildir.
    """
    if re.match(r"^\^(sk-|sk_|AIza|gsk_|xai-|r8_|sk-or-|sk_car)", desen):
        return True
    m = re.match(r"^\^([A-Za-z0-9]{2,}[-_])", desen)   # örn. ^ghp_ / ^hf_ / ^github_pat_
    return bool(m and len(m.group(1).rstrip("-_")) >= 2)


def tani(deger: str) -> dict:
    """Anahtarın biçimine göre servisi tahmin eder (birden çok aday olabilir)."""
    deger = (deger or "").strip().strip('"').strip("'")
    if not deger:
        return {"adaylar": [], "not": "boş değer"}
    adaylar = []
    for h in katalog_oku()["hizmetler"]:
        for desen in h.get("desen", []):
            try:
                if re.match(desen, deger):
                    ozel = _ayirt_edici_onek(desen)
                    # servis, kendi anahtarının ayırt edici öneğini 'kesin_desen' ile bildirebilir
                    if h.get("kesin_desen"):
                        try:
                            ozel = ozel or bool(re.match(h["kesin_desen"], deger))
                        except re.error:
                            pass
                    iki_parcali = ":" in deger
                    adaylar.append({"anahtar": h["anahtar"], "etiket": h["etiket"],
                                    "guven": "yüksek" if ozel else ("orta" if iki_parcali else "düşük"),
                                    "alanlar": [a["ad"] for a in h["alanlar"]],
                                    "baglanti": h.get("baglanti", ""), "maliyet": h.get("maliyet", ""),
                                    "oncelik": h.get("oncelik", 0)})
                    break
            except re.error:
                continue
    # Aynı biçimi paylaşan servislerde (ör. 40 karakterlik py.md / eski Cloudflare token'ı)
    # katalogda 'oncelik' yüksek olan öne gelir; yine de kullanıcı seçer.
    adaylar.sort(key=lambda x: (0 if x["guven"] == "yüksek" else 1, -x.get("oncelik", 0)))
    not_ = ""
    if len(adaylar) > 1:
        not_ = "Birden çok servis bu biçimi kullanıyor — hangisi olduğunu sen seç."
    elif not adaylar:
        not_ = "Tanınmadı — 'Özel / listede olmayan servis' kartından kaydedebilirsin."
    return {"adaylar": adaylar, "not": not_}


# ---------------- .env tarama ----------------

def env_dosyalari(kok: Path):
    sayac = 0
    for yol, dizinler, dosyalar in os.walk(kok, followlinks=False):
        dizinler[:] = [x for x in dizinler if x not in ATLA and not x.startswith(".")]
        for ad in dosyalar:
            if ad in ENV_ADLARI or ad.endswith(".env"):
                p = Path(yol) / ad
                try:
                    if p.stat().st_size <= AZAMI_BOYUT:
                        yield p
                except OSError:
                    continue
                sayac += 1
                if sayac >= AZAMI_DOSYA:
                    return


def env_tara(kok: Path) -> list[dict]:
    esleme = katalog_oku().get("ortam_esleme", {})
    bulunan = []
    for yol in env_dosyalari(kok):
        try:
            satirlar = yol.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for i, satir in enumerate(satirlar, 1):
            satir = satir.strip()
            if not satir or satir.startswith("#") or "=" not in satir:
                continue
            ad, _, ham = satir.partition("=")
            ad = ad.strip().removeprefix("export ").strip()
            ham = ham.strip().strip('"').strip("'")
            if not ham or len(ham) < 12 or ham.startswith("$"):
                continue
            hizmet = alan = None
            if ad.upper() in esleme:
                hizmet, alan = esleme[ad.upper()]
            else:
                t = tani(ham)
                if t["adaylar"] and t["adaylar"][0]["guven"] == "yüksek":
                    a = t["adaylar"][0]
                    hizmet, alan = a["anahtar"], (a["alanlar"][0] if a["alanlar"] else "api_key")
            if hizmet:
                bulunan.append({"kaynak": str(yol), "satir": i, "degisken": ad,
                                "hizmet": hizmet, "alan": alan, "onizleme": maskele(ham)})
    # aynı hizmet+alan için ilk kaydı tut
    gorulen, tekil = set(), []
    for b in bulunan:
        anahtar = (b["hizmet"], b["alan"])
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        tekil.append(b)
    return tekil


# ---------------- uçlar ----------------

@app.get("/", response_class=HTMLResponse)
def kok():
    return (_kaynak_dir() / "arayuz.html").read_text(encoding="utf-8")


@app.get("/api/hizmetler")
def api_hizmetler():
    # Kasa kilitliyken de KATALOG gösterilir: kayıt/önizleme alanları boş gelir, sır sızmaz.
    try:
        d = depo_oku()
    except KasaKilitli:
        d = {}
    cikti = []
    for h in katalog_oku()["hizmetler"]:
        kayit = (d.get(h["anahtar"]) or {}).get("alanlar") or {}
        cikti.append({
            "anahtar": h["anahtar"], "etiket": h["etiket"], "kategoriler": h.get("kategoriler", []),
            "alanlar": h["alanlar"], "baglanti": h.get("baglanti", ""), "adimlar": h.get("adimlar", []),
            "maliyet": h.get("maliyet", ""), "modeller": h.get("modeller", []),
            "eslesme": h.get("eslesme", []),
            "kayitli": bool(kayit), "onizleme": {a: maskele(v) for a, v in kayit.items()},
            "otomatik": [o.get("alan") for o in (h.get("otomatik") or []) if o.get("alan")],
            "guncelleme": (d.get(h["anahtar"]) or {}).get("guncelleme", ""),
            "test_var": (h.get("dogrulama") or {}).get("tip", "yok") != "yok",
            "tanima_var": bool(h.get("desen")),
        })
    return {"surum": SURUM, "hizmetler": cikti}


@app.get("/api/ara")
def api_ara(q: str = ""):
    q = (q or "").strip().lower()
    if not q:
        return {"sonuclar": []}
    sonuc = []
    for h in katalog_oku()["hizmetler"]:
        sebep, puan = "", 0
        for m in h.get("modeller", []):
            if q in m.lower() or m.lower() in q:
                sebep, puan = f"model: {m}", 100
                break
        if not puan:
            for e in h.get("eslesme", []):
                if q == e.lower():
                    sebep, puan = "tam ad eşleşmesi", 90
                    break
                if q in e.lower() or e.lower() in q:
                    sebep, puan = "ad benzerliği", 60
        if not puan and q in h["etiket"].lower():
            sebep, puan = "hizmet adı", 50
        if puan:
            sonuc.append({"anahtar": h["anahtar"], "etiket": h["etiket"], "sebep": sebep, "puan": puan,
                          "baglanti": h.get("baglanti", ""), "maliyet": h.get("maliyet", "")})
    sonuc.sort(key=lambda x: -x["puan"])
    return {"sorgu": q, "sonuclar": sonuc[:6]}


class Deger(BaseModel):
    deger: str


@app.post("/api/tani")
def api_tani(d: Deger):
    return tani(d.deger)


class HizliEkle(BaseModel):
    hizmet: str
    deger: str


@app.post("/api/hizli-ekle")
def api_hizli_ekle(h: HizliEkle):
    tanim = hizmetler().get(h.hizmet)
    if not tanim:
        return {"ok": False, "hata": "bilinmeyen hizmet"}
    alanlar_ad = [a["ad"] for a in tanim["alanlar"]]
    deger = h.deger.strip()
    alanlar: dict = {}
    if len(alanlar_ad) == 2 and ":" in deger:
        parcalar = deger.split(":", 1)
        alanlar[alanlar_ad[0]] = parcalar[0].strip()
        alanlar[alanlar_ad[1]] = parcalar[1].strip()
    else:
        alanlar[alanlar_ad[0]] = deger
    basarili, mesaj = kaydet_ic(h.hizmet, alanlar)
    onizleme = {a: maskele(v) for a, v in alanlar.items()}
    return {"ok": basarili, "mesaj": f"{tanim['etiket']} · {mesaj}", "onizleme": onizleme}


class Tarama(BaseModel):
    dizin: str | None = None


@app.post("/api/env-tara")
def api_env_tara(t: Tarama):
    kok = Path(t.dizin).expanduser() if t.dizin else Path.home()
    try:
        kok = kok.resolve()
    except OSError:
        return {"ok": False, "hata": "dizin bulunamadı"}
    ev = Path.home().resolve()
    if ev not in kok.parents and kok != ev:
        return {"ok": False, "hata": "yalnız ev dizini taranabilir (güvenlik)"}
    bulunanlar = env_tara(kok)
    return {"ok": True, "kok": str(kok), "bulunanlar": bulunanlar}


def _ev_dizini() -> Path:
    return Path.home().resolve()


def _env_dosyasi(kaynak: str) -> Path | None:
    """Yalnız ev dizini altındaki gerçek .env dosyalarını kabul eder.

    `kaynak` istemciden gelir; ham `Path(kaynak)` okumak `/etc/passwd` gibi
    dosyalara ve ev dışına işaret eden sembolik bağlara yol açıyordu. Burada
    yol çözülür (sembolik bağlar dahil), ev dizini dışındaysa, adı bilinen
    .env adlarından biri değilse veya boyut sınırını aşıyorsa reddedilir.
    """
    if not kaynak:
        return None
    try:
        yol = Path(kaynak).expanduser().resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    ev = _ev_dizini()
    if yol != ev and ev not in yol.parents:
        return None
    if yol.name not in ENV_ADLARI:
        return None
    try:
        if not yol.is_file() or yol.stat().st_size > AZAMI_BOYUT:
            return None
    except OSError:
        return None
    return yol


def env_deger(kaynak: str, degisken: str) -> str | None:
    """Değeri dosyadan sunucu tarafında okur — anahtar hiç tarayıcıya gitmez."""
    yol = _env_dosyasi(kaynak)
    if yol is None:
        return None
    try:
        for satir in yol.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = satir.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            ad, _, ham = s.partition("=")
            if ad.strip().removeprefix("export ").strip() == degisken:
                return ham.strip().strip('"').strip("'")
    except OSError:
        return None
    return None


class Aktarim(BaseModel):
    kayitlar: list[dict]


@app.post("/api/env-aktar")
def api_env_aktar(a: Aktarim):
    basarili, hatali = [], []
    for k in a.kayitlar:
        hizmet, alan = k.get("hizmet"), k.get("alan")
        deger = k.get("deger") or env_deger(k.get("kaynak", ""), k.get("degisken", ""))
        if not (hizmet and alan and deger):
            hatali.append({"kaynak": k.get("kaynak", "?"), "hata": "eksik alan"})
            continue
        ok, mesaj = kaydet_ic(hizmet, {alan: deger})
        (basarili if ok else hatali).append({"kaynak": k.get("kaynak", "?"), "mesaj": mesaj})
    return {"ok": True, "aktarilan": len(basarili), "hatali": hatali,
            "mesaj": f"{len(basarili)} anahtar kasaya aktarıldı"}


class Kayit(BaseModel):
    hizmet: str
    alanlar: dict


@app.post("/api/kaydet")
def api_kaydet(k: Kayit):
    basarili, mesaj = kaydet_ic(k.hizmet, k.alanlar)
    tanim = hizmetler().get(k.hizmet) or {"etiket": k.hizmet}
    onizleme = {a: maskele(v) for a, v in k.alanlar.items()}
    return {"ok": basarili, "mesaj": f"{tanim['etiket']} · {mesaj}", "onizleme": onizleme}


class Hedef(BaseModel):
    hizmet: str


@app.post("/api/sil")
def api_sil(h: Hedef):
    d = depo_oku()
    d.pop(h.hizmet, None)
    depo_yaz(d)
    return {"ok": True, "mesaj": "silindi"}


@app.post("/api/dene")
def api_dene(h: Hedef):
    kayit = (depo_oku().get(h.hizmet) or {}).get("alanlar") or {}
    if not kayit:
        return {"ok": False, "mesaj": "önce kaydet"}
    tanim = hizmetler().get(h.hizmet) or {}
    dog = tanim.get("dogrulama") or {}
    tip = dog.get("tip", "yok")
    if tip == "higgsfield":
        basarili, mesaj = _higgsfield_dogrula(kayit)
    elif tip == "http":
        basarili, mesaj = _http_dogrula(dog, kayit)
    else:
        return {"ok": True, "mesaj": "kayıtlı — bu hizmet için otomatik test tanımlı değil"}
    return {"ok": basarili, "mesaj": mesaj}


def _http_dogrula(tanim: dict, alanlar: dict) -> tuple[bool, str]:
    url = tanim["url"]
    for ad, deger in alanlar.items():
        url = url.replace("{" + ad + "}", str(deger))
    basliklar = {}
    for k, v in (tanim.get("basliklar") or {}).items():
        for ad, deger in alanlar.items():
            v = v.replace("{" + ad + "}", str(deger))
        basliklar[k] = v
    r = urllib.request.Request(url, headers=basliklar, method=tanim.get("yontem", "GET"))
    try:
        with urllib.request.urlopen(r, timeout=25) as y:
            y.read(2048)
        return True, "anahtar geçerli ✓"
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return False, f"{e.code} — anahtar reddedildi"
        return False, f"HTTP {e.code}: {e.read().decode()[:110]}"
    except Exception as e:
        return False, f"bağlantı hatası: {e}"


def _higgsfield_dogrula(alanlar: dict) -> tuple[bool, str]:
    veri = json.dumps({"content_type": "image/jpeg"}).encode()
    r = urllib.request.Request(
        "https://api.higgsfield.ai/files/generate-upload-url", data=veri, method="POST",
        headers={"Authorization": f"Key {alanlar.get('key_id','')}:{alanlar.get('secret','')}",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=30) as y:
            d = json.loads(y.read().decode() or "{}")
        return (True, "anahtar geçerli ✓ (ücretsiz doğrulama)") if d.get("upload_url") \
            else (False, f"beklenmeyen yanıt: {str(d)[:110]}")
    except urllib.error.HTTPError as e:
        return (False, "401 — anahtar geçersiz") if e.code == 401 else (False, f"HTTP {e.code}")
    except Exception as e:
        return False, f"bağlantı hatası: {e}"


# ---------------- şifreli kasa uçları (v0.3) ----------------
# KURAL: parola ve anahtar değerleri hiçbir yanıtta dönmez; yalnız maskeli önizleme.

class MasterParola(BaseModel):
    parola: str
    goc: bool = True


class ParolaDegisimi(BaseModel):
    eski: str
    yeni: str


class KilitSuresi(BaseModel):
    dk: int


class Onay(BaseModel):
    onay: str


@app.get("/api/kasa/durum")
def api_kasa_durum():
    d = {"ok": True, **KASA.durum()}
    if not KASA.kilitli():
        d["kayit"] = len(KASA.oku())
    return d


@app.post("/api/kasa/kur")
def api_kasa_kur(m: MasterParola):
    try:
        return KASA.olustur(m.parola, goc=m.goc)
    except KasaHatasi as e:
        return {"ok": False, "hata": str(e)}


@app.post("/api/kasa/ac")
def api_kasa_ac(m: MasterParola):
    try:
        return KASA.ac(m.parola)
    except KasaHatasi as e:
        return {"ok": False, "hata": str(e)}          # parola hakkında ipucu YOK


@app.post("/api/kasa/kilitle")
def api_kasa_kilitle():
    return KASA.kilit()


@app.post("/api/kasa/parola")
def api_kasa_parola(p: ParolaDegisimi):
    try:
        return KASA.parola_degistir(p.eski, p.yeni)
    except KasaHatasi as e:
        return {"ok": False, "hata": str(e)}


@app.post("/api/kasa/kilit-suresi")
def api_kasa_kilit_suresi(k: KilitSuresi):
    KASA.ayar_yaz("otomatik_kilit_dk", max(0, int(k.dk)))
    return {"ok": True, "otomatik_kilit_dk": KASA.ayar("otomatik_kilit_dk", 10)}


@app.post("/api/kasa/sifirla")
def api_kasa_sifirla(o: Onay):
    try:
        return KASA.sifirla(o.onay)
    except KasaHatasi as e:
        return {"ok": False, "hata": str(e)}


# ---------------- yerel araç köprüsü (keypaste-al) ----------------
# Anahtar DEĞERLERİ yalnız bu uçtan ve yalnız 600 izinli token ile verilir; token
# dosyasını aynı kullanıcı okuyabilir. Kasa kilitliyken 423 döner (sır verilmez).

ARAC_TOKEN = Path(os.environ.get("KEYPASTE_TOKEN")
                  or (Path.home() / ".config/keypaste/arac.token"))


def _token_yukle() -> str:
    try:
        if ARAC_TOKEN.exists():
            t = ARAC_TOKEN.read_text(encoding="utf-8").strip()
            if t:
                return t
    except OSError:
        pass
    ARAC_TOKEN.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(ARAC_TOKEN.parent, stat.S_IRWXU)
    t = secrets.token_urlsafe(32)
    ARAC_TOKEN.write_text(t, encoding="utf-8")
    os.chmod(ARAC_TOKEN, stat.S_IRUSR | stat.S_IWUSR)
    return t


TOKEN = _token_yukle()


def _token_gecerli(verilen: str | None) -> bool:
    """Token karşılaştırması sabit zamanlı olmalı (timing attack)."""
    return hmac.compare_digest((verilen or "").encode("utf-8"), TOKEN.encode("utf-8"))


@app.get("/api/al/{hizmet}")
def api_al(hizmet: str, request: Request):
    if not _token_gecerli(request.headers.get("x-keypaste-token")):
        return JSONResponse(status_code=403, content={"ok": False, "hata": "yerel araç yetkisi yok"})
    alanlar = (depo_oku().get(hizmet) or {}).get("alanlar") or {}
    if not alanlar:
        return {"ok": False, "hata": f"'{hizmet}' için anahtar kayıtlı değil"}
    return {"ok": True, "hizmet": hizmet, "alanlar": alanlar}


class Goster(BaseModel):
    hizmet: str
    alan: str


@app.post("/api/goster")
def api_goster(g: Goster, request: Request):
    """Panelde 'göster' — sır YALNIZ 127.0.0.1'den ve kasa açıkken döner (KeePass davranışı)."""
    if (request.client.host if request.client else "") not in ("127.0.0.1", "::1"):
        return JSONResponse(status_code=403, content={"ok": False, "hata": "yalnız yerel panel"})
    alanlar = (depo_oku().get(g.hizmet) or {}).get("alanlar") or {}
    if g.alan not in alanlar:
        return {"ok": False, "hata": "bu alan kayıtlı değil"}
    return {"ok": True, "deger": alanlar[g.alan]}


@app.get("/api/durum")
def api_durum():
    kd = KASA.durum()
    d = {} if KASA.kilitli() else depo_oku()
    return {"surum": SURUM, "depo": str(KASA.dosya if KASA.kurulu() else DEPO),
            "depo_var": KASA.kurulu() or DEPO.exists(), "kasa": kd,
            "kayitli_hizmet": [k for k, v in d.items() if (v or {}).get("alanlar")],
            "katalog": len(katalog_oku()["hizmetler"])}
