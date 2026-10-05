# KeyPaste v0.3 — İlk Hikâye Uygulama Planı: E1-S1

**Hikâye:** `kasa.py` — KDF (Argon2id) + AES-256-GCM + sürümlü dosya formatı + atomik yazım
**Kapsam:** Yalnız kripto çekirdeği. **Sunucu ve arayüz bu hikâyede DEĞİŞMEZ.**
**Hedef çıktı:** Arayüzden bağımsız, test edilebilir bir modül; sonraki hikâyeler (E1-S2, E2-*, E4-*) bunu kullanır.

---

## 0. Ön koşullar ve kurulum

Mevcut çalışma ortamı: `~/.local/share/keypaste/` kaynağı `~/.hermes/hermes-agent/venv/bin/python` ile çalışıyor
(bkz. `baslat.sh`). `cryptography 50.0.0` **kurulu**; `argon2-cffi` **kurulu değil**.

**Adım 0.1 — bağımlılık bildirimi (yeni dosya): `~/.local/share/keypaste/gereksinimler.txt`**
```
fastapi
uvicorn
pydantic
cryptography>=42
argon2-cffi>=23
```

**Adım 0.2 — argon2-cffi kurulumu (projenin venv'ine, uv ile):**
```bash
uv pip install --python ~/.hermes/hermes-agent/venv/bin/python "argon2-cffi>=23"
```
Doğrulama:
```bash
~/.hermes/hermes-agent/venv/bin/python -c "import argon2; print(argon2.__version__)"
```
**Not (H6):** Sunucu başlarken `import argon2` başarısızsa net hata mesajı verilecek (E2 kapsamında); bu hikâyede
modül başında yakalanır ve açıklayıcı `RuntimeError` fırlatılır.

---

## 1. Dosya: `kasa.py` (YENİ — çekirdek modül)

Konum: `~/.local/share/keypaste/kasa.py`

### 1.1 Skeleton ve sabitler

```python
#!/usr/bin/env python3
"""kasa.py — KeyPaste şifreli kasa çekirdeği (v1 format).

Sorumluluk: Argon2id KDF + AES-256-GCM zarf şifrelemesi + sürümlü JSON format +
atomik yazım. HTTP/arayüz bilmez; yalnız saf işlevler ve bir istisna hiyerarşisi sunar.

Format spesifikasyonu: surec-denemesi/bmad/03-mimari.md §3
"""
from __future__ import annotations

import base64, json, os, stat, time
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from argon2.low_level import hash_secret_raw, Type  # argon2id

TUR = "keypaste-kasa"
SURUM = 1
AAD_KEK = b"keypaste/v1/kek"
AAD_VERI = b"keypaste/v1/veri"
VARSAYILAN_KDF = {
    "algo": "argon2id",
    "bellek_kib": 65536,   # 64 MiB
    "zaman": 3,            # iterasyon
    "paralellik": 4,       # şerit
    "hash_uzunluk": 32,
}
TUZ_UZUNLUK = 16
NONCE_UZUNLUK = 12
DEK_UZUNLUK = 32


class KasaHatasi(Exception): ...
class ParolaHatasi(KasaHatasi): ...      # yanlış parola VEYA kurcalama (ayırt edilmez)
class KasaBozuk(KasaHatasi): ...         # şema/format hatası
```

### 1.2 Yardımcılar

```python
def _b64e(b: bytes) -> str: return base64.b64encode(b).decode("ascii")
def _b64d(s: str) -> bytes: return base64.b64decode(s)
def _simdi() -> str: return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
```

### 1.3 KDF

```python
def turet(parola: str, tuz: bytes, params: dict | None = None) -> bytes:
    """Master paroladan 32 baytlık KEK türetir (Argon2id)."""
    p = {**VARSAYILAN_KDF, **(params or {})}
    if p["algo"] != "argon2id":
        raise KasaBozuk(f"desteklenmeyen KDF: {p['algo']}")
    return hash_secret_raw(
        secret=parola.encode("utf-8"),
        salt=tuz[:TUZ_UZUNLUK],
        time_cost=p["zaman"],
        memory_cost=p["bellek_kib"],
        parallelism=p["paralellik"],
        hash_len=p["hash_uzunluk"],
        type=Type.ID,
    )
```
**Not:** `tuz` her zaman tam 16 B. Eski/uzun tuzlar kırpılır; kısa tuz → `KasaBozuk` (şema kontrolünde).

### 1.4 Zarf oluştur / çöz

```python
def kasa_olustur(parola: str, veri: dict, params: dict | None = None) -> dict:
    p = {**VARSAYILAN_KDF, **(params or {})}
    tuz = os.urandom(TUZ_UZUNLUK)
    kek = turet(parola, tuz, p)
    dek = os.urandom(DEK_UZUNLUK)
    n_kek, n_veri = os.urandom(NONCE_UZUNLUK), os.urandom(NONCE_UZUNLUK)
    sarmali = AESGCM(kek).encrypt(n_kek, dek, AAD_KEK)
    veri_json = json.dumps(veri, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    veri_sifreli = AESGCM(dek).encrypt(n_veri, veri_json, AAD_VERI)
    now = _simdi()
    return {
        "tur": TUR, "surum": SURUM, "olusturma": now, "guncelleme": now,
        "kdf": {"algo": p["algo"], "tuz": _b64e(tuz),
                "bellek_kib": p["bellek_kib"], "zaman": p["zaman"],
                "paralellik": p["paralellik"], "hash_uzunluk": p["hash_uzunluk"]},
        "sifreleme": {
            "algo": "AES-256-GCM",
            "sarmali_anahtar": {"nonce": _b64e(n_kek), "sifreli": _b64e(sarmali), "aad": AAD_KEK.decode()},
            "veri": {"nonce": _b64e(n_veri), "sifreli": _b64e(veri_sifreli), "aad": AAD_VERI.decode()},
        },
    }


def kasa_ac(parola: str, zarf: dict) -> dict:
    dogrula(zarf)
    kdf = zarf["kdf"]
    kek = turet(parola, _b64d(kdf["tuz"]), kdf)
    try:
        dek = AESGCM(kek).decrypt(_b64d(zarf["sifreleme"]["sarmali_anahtar"]["nonce"]),
                                  _b64d(zarf["sifreleme"]["sarmali_anahtar"]["sifreli"]), AAD_KEK)
        veri_json = AESGCM(dek).decrypt(_b64d(zarf["sifreleme"]["veri"]["nonce"]),
                                        _b64d(zarf["sifreleme"]["veri"]["sifreli"]), AAD_VERI)
    except Exception as e:  # InvalidTag dahil
        raise ParolaHatasi("parola yanlış veya kasa bozuk") from e
    try:
        return json.loads(veri_json.decode("utf-8"))
    except Exception as e:
        raise KasaBozuk("çözülen içerik JSON değil") from e
```

### 1.5 Şema doğrulama

```python
def dogrula(zarf: dict) -> None:
    if not isinstance(zarf, dict) or zarf.get("tur") != TUR:
        raise KasaBozuk("bu bir KeyPaste kasası değil")
    if zarf.get("surum") != SURUM:
        raise KasaBozuk(f"desteklenmeyen kasa sürümü: {zarf.get('surum')}")
    try:
        k = zarf["kdf"]; s = zarf["sifreleme"]
        assert k["algo"] == "argon2id"
        assert len(_b64d(k["tuz"])) == TUZ_UZUNLUK
        for bol in ("sarmali_anahtar", "veri"):
            assert len(_b64d(s[bol]["nonce"])) == NONCE_UZUNLUK
            assert len(_b64d(s[bol]["sifreli"])) >= 16  # en az tag
        assert s["algo"] == "AES-256-GCM"
    except (KeyError, AssertionError, Exception) as e:
        raise KasaBozuk(f"kasa şeması geçersiz: {e}") from e
```

### 1.6 Atomik yazım / okuma

```python
def kasa_yaz(yol: str | Path, zarf: dict) -> None:
    yol = Path(yol)
    dogrula(zarf)
    yol.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(yol.parent, stat.S_IRWXU)                      # 700
    gecici = yol.with_suffix(yol.suffix + ".tmp")
    with open(gecici, "w", encoding="utf-8") as f:
        f.write(json.dumps(zarf, ensure_ascii=False, indent=2))
        f.flush(); os.fsync(f.fileno())
    os.chmod(gecici, stat.S_IRUSR | stat.S_IWUSR)           # 600
    gecici.replace(yol)                                     # atomik


def kasa_oku(yol: str | Path) -> dict:
    return json.loads(Path(yol).read_text(encoding="utf-8"))
```

### 1.7 (Hikâye kapsamı dışı, E1-S2'ye bırakılır)
`parola_degistir()` — planlanan imza: `parola_degistir(zarf, eski, yeni) -> zarf2`.

---

## 2. Dosya: `test_kasa.py` (YENİ — birim testleri)

Konum: `~/.local/share/keypaste/test_kasa.py` (pytest; yoksa `unittest`).

```
T1 test_turet_deterministik        # aynı parola+tuz+params → aynı 32 B
T2 test_roundtrip                  # kasa_olustur → kasa_ac == orijinal veri
T3 test_yanlis_parola              # ParolaHatasi; hiç veri dönmez
T4 test_tamper_sifreli             # sifreli[0] ^= 1 → ParolaHatasi (AEAD)
T5 test_tamper_aad_uyumsuz         # aad alanı değişince KasaBozuk/ParolaHatasi
T6 test_unicode_anahtarlar         # {"özel servis": {"alanlar": {"anahtar": "değer-çğü"}}} roundtrip
T7 test_atomik_yazim_izni          # yazılan dosya 600, dizin 700; .tmp kalmaz
T8 test_atomik_yazim_hata_mevcut_korunur  # yazma sırasında hata → eski dosya bozulmaz (mock)
T9 test_sema_hatalari              # eksik kdf/sifreleme/surum → KasaBozuk
T10 test_parametre_uzun_tuz_kirpilir  # kdf.tuz > 16 B → KasaBozuk (şema)
```

**Test çalıştırma:**
```bash
cd ~/.local/share/keypaste && ~/.hermes/hermes-agent/venv/bin/python -m pytest -q test_kasa.py
# pytest yoksa:
~/.hermes/hermes-agent/venv/bin/python -m unittest test_kasa -v
```

**Kritik test notu (T3/T4 ayrımı):** Yanlış parola ve kurcalama **aynı** `ParolaHatasi`'yı vermeli;
bu, tehdit modelindeki "oracle yok" (H2) kuralının testidir.

---

## 3. Doğrulama / kabul adımları (Definition of Done)

1. **Bağımlılık:** `gereksinimler.txt` yazıldı, `argon2-cffi` kurulu ve import ediliyor.
2. **Format uyumu:** Bir örnek zarf `03-mimari.md §3` ile alan-alan eşleşiyor (elle göz + `dogrula`).
3. **Test yeşili:** T1–T10 geçer (`pytest -q` çıktısı temiz).
4. **Atomiklik kanıtı:** T7/T8 ile 600/700 izni ve geçici dosya bırakmama doğrulanır.
5. **Sızıntı testi (ön):** `grep -rE 'sk-|AIza|gsk_|r8_|xai-|sk-ant' <geçici test dosyası>` yalnız şifreli metin bulur.
6. **Regresyon yok:** `sunucu.py` ve `arayuz.html` bu hikâyede değişmedi; mevcut panel v0.2 gibi çalışır.
7. **Onay:** Soner'e özet + test çıktısı gösterilir; **Kural 0** gereği sonraki hikâyeye geçmeden onay alınır.

**Manuel deneme (isteğe bağlı):**
```bash
~/.hermes/hermes-agent/venv/bin/python - <<'PY'
import kasa
z = kasa.kasa_olustur("cok-guclu-parola-123", {"openai": {"alanlar": {"api_key": "sk-test"}}})
print("sifreli:", z["sifreleme"]["veri"]["sifreli"][:40], "...")
print("cozuldu:", kasa.kasa_ac("cok-guclu-parola-123", z)["openai"]["alanlar"]["api_key"])
try: kasa.kasa_ac("yanlis", z)
except kasa.ParolaHatasi as e: print("dogru davranis:", e)
PY
```

---

## 4. Dosya değişiklik özeti (E1-S1)

| Dosya | İşlem | İçerik |
|-------|-------|--------|
| `~/.local/share/keypaste/kasa.py` | **Yeni** | Çekirdek kripto modülü (~150 satır) |
| `~/.local/share/keypaste/test_kasa.py` | **Yeni** | T1–T10 birim testleri |
| `~/.local/share/keypaste/gereksinimler.txt` | **Yeni** | Bağımlılık bildirimi |
| `sunucu.py`, `arayuz.html`, `katalog.json`, `keypaste-al` | **Değişmez** | Sonraki hikâyelerde ele alınır |

---

## 5. Riskler ve geri alınabilirlik

- **R1 — Python bellek hijyeni:** Bu hikâyede DEK/KEK yerel değişkendir; temizleme E1-S3'ün işidir. Risk kabul.
- **R2 — Argon2id yavaşlığı:** Parametreler `params` ile geçilebilir; T-testleri hız için `bellek_kib=8192, zaman=1`
  override kullanır → CI/dizüstü hızlı test. Üretim varsayılanları yüksek kalır.
- **R3 — Format değişikliği:** İleride `surum=2` gerekirse `surum` alanı ve `dogrula` sürüm dallanması zaten var.
- **Geri alma:** Hikâye tek başına yeni dosyalar ekler; sorun olursa `kasa.py`/`test_kasa.py` silinir, sistem v0.2 gibi çalışır.
