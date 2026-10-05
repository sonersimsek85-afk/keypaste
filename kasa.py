#!/usr/bin/env python3
"""KeyPaste — şifreli kasa modülü (v0.3).

Tasarım: ZARF ŞİFRELEME (envelope encryption)
  master parola ──Argon2id(salt)──> KEK (32 bayt, yalnız bellekte)
  rastgele DEK (32 bayt) ──AES-256-GCM(KEK ile sarmalanır)──> kasada saklanır
  içerik (JSON) ──AES-256-GCM(DEK ile)──> kasada saklanır

Neden: parola değişince yalnız DEK yeniden sarmalanır — tüm veri yeniden şifrelenmez.

Dosyalar (izinler 700 dizin / 600 dosya):
  ~/.config/keypaste/anahtarlar.kasa.json   şifreli kasa (KDF parametreleri + sarmalı DEK + içerik)
  ~/.config/keypaste/ayarlar.json           ayarlar (otomatik kilit süresi; SIR İÇERMEZ)
  ~/.config/keypaste/olaylar.log            denetim kaydı (SIR İÇERMEZ)

GÜVENLİK KURALLARI (ihlal edilmemeli):
  - Anahtar değerleri ve parola hiçbir HTTP yanıtına, günlüğe veya deneme kaydına yazılmaz.
  - Kasa kilitliyken oku()/yaz() KasaKilitli yükseltir; sır sızmaz.
  - Kurcalanmış şifreli metin (GCM etiketi tutmaz) çözülemez — açma reddedilir.
"""
from __future__ import annotations

import base64
import json
import os
import secrets
import stat
import threading
import time
from datetime import datetime
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

BICIM_SURUM = 1

# Argon2id parametreleri — bu makinede ÖLÇÜLEREK seçildi (hedef aralık 100-500 ms, SC-009).
# Ölçümler (20 tekrar, bozulma = aynı girdiyle farklı sonuç; makinede kararsız bellek var):
#   t=10 m=128MB -> 549 ms · %5 bozulma   (REDDEDİLDİ: hem yavaş hem güvenilmez)
#   t= 5 m= 64MB -> 142 ms · %5 bozulma   (REDDEDİLDİ)
#   t= 3 m=128MB -> 193 ms · %0 bozulma   (SEÇİLDİ)
#   t= 2 m=256MB -> 291 ms · %0 bozulma   (yedek seçenek)
# Bellek izi küçüldükçe kararsız donanımda başarısızlık olasılığı da düşer;
# yine de kasa yazma-sonrası doğrulama + tekrar deneme ile korunur.
KDF_T = 3            # time cost
KDF_M = 131072       # bellek maliyeti (KiB) = 128 MB
KDF_P = 4            # paralellik
TUZ_UZUN = 16        # salt
ANAHTAR_UZUN = 32    # 32 bayt = AES-256

PAROLA_ASGARI = 8                 # öneri: 8 karakter (zayıfsa uyarılır, engellenmez)
YAZ_DENEME = 3                    # yazma + doğrulama denemesi (donanım hatasına karşı)
AC_DENEME = 3                     # açma denemesi: bozuk türetme ile yanlış parolayı ayırt eder
VARSAYILAN_KILIT_DK = 10          # otomatik kilit (dakika)

AAD_SARMALAMA = b"keypaste/dek/v1"
AAD_ICERIK = b"keypaste/icerik/v1"

# artan gecikme: yanlış parola denemeleri (oran sınırı)
GECIKME_BASLANGIC = 1.0
GECIKME_AZAMI = 8.0

SIFIRLAMA_IFADESI = "SIFIRLA"


class KasaKilitli(Exception):
    """Kasa kilitliyken sır istendi."""


class KasaHatasi(Exception):
    """Kullanıcıya gösterilebilir kasa hatası."""


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def _b64c(s: str) -> bytes:
    return base64.b64decode(s.encode("ascii"))


def parola_guclu_mu(parola: str) -> tuple[bool, str]:
    """Zayıf parola uyarısı (engellemez — kullanıcı kararı, Anayasa VII)."""
    p = parola or ""
    if len(p) < PAROLA_ASGARI:
        return False, f"en az {PAROLA_ASGARI} karakter olmalı"
    cesit = sum([any(c.islower() for c in p), any(c.isupper() for c in p),
                 any(c.isdigit() for c in p), any(not c.isalnum() for c in p)])
    if len(p) < 12 and cesit < 3:
        return True, "parola biraz zayıf — en az 12 karakter veya 3+ karakter türü önerilir"
    return True, ""


class Kasa:
    """Şifreli kasa: kur, aç, kilitle, oku, yaz, göç, sıfırla."""

    def __init__(self, dizin: Path | None = None) -> None:
        self.dizin = Path(dizin) if dizin else Path.home() / ".config/keypaste"
        self.dosya = self.dizin / "anahtarlar.kasa.json"
        self.duz_dosya = self.dizin / "anahtarlar.json"      # v0.2 düz metin deposu
        self.ayar_dosya = self.dizin / "ayarlar.json"
        self.olay_dosya = self.dizin / "olaylar.log"

        self._dek: bytearray | None = None          # yalnız bellekte, kilitte sıfırlanır
        self._son_etkinlik = 0.0
        self._sonraki_gecikme = GECIKME_BASLANGIC
        self._kilit = threading.Lock()

    # ---------- durum ----------

    def kurulu(self) -> bool:
        return self.dosya.exists()

    def kilitli(self) -> bool:
        return self._dek is None

    def durum(self) -> dict:
        duz_var = self.duz_dosya.exists() and self.duz_dosya.stat().st_size > 3
        return {
            "kurulu": self.kurulu(),
            "kilitli": self.kilitli(),
            "sifreli": self.kurulu(),
            "duz_metin_kalan": duz_var,        # göç edilmemiş düz metin var mı
            "otomatik_kilit_dk": self.ayar("otomatik_kilit_dk", VARSAYILAN_KILIT_DK),
            "kalan_sn": self.kalan_sn(),
            "bicim": BICIM_SURUM,
        }

    def kalan_sn(self) -> int:
        if self.kilitli():
            return 0
        dk = int(self.ayar("otomatik_kilit_dk", VARSAYILAN_KILIT_DK) or 0)
        if dk <= 0:
            return -1            # otomatik kilit kapalı
        gecen = time.time() - self._son_etkinlik
        return max(0, int(dk * 60 - gecen))

    # ---------- ayarlar / olay kaydı ----------

    def ayar(self, ad: str, varsayilan=None):
        try:
            return json.loads(self.ayar_dosya.read_text(encoding="utf-8")).get(ad, varsayilan)
        except Exception:
            return varsayilan

    def ayar_yaz(self, ad: str, deger) -> None:
        self.dizin.mkdir(parents=True, exist_ok=True)
        os.chmod(self.dizin, stat.S_IRWXU)
        try:
            d = json.loads(self.ayar_dosya.read_text(encoding="utf-8"))
        except Exception:
            d = {}
        d[ad] = deger
        self._atomik(self.ayar_dosya, json.dumps(d, indent=2, ensure_ascii=False).encode())

    def olay(self, tur: str, ayrinti: str = "") -> None:
        """Denetim kaydı — SIR İÇERMEZ (yalnız olay türü ve zaman)."""
        try:
            self.dizin.mkdir(parents=True, exist_ok=True)
            satir = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\t{tur}\t{ayrinti[:120]}\n"
            with self.olay_dosya.open("a", encoding="utf-8") as f:
                f.write(satir)
            os.chmod(self.olay_dosya, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass

    # ---------- dosya yazımı (atomik, 600) ----------

    def _atomik(self, hedef: Path, veri: bytes) -> None:
        hedef.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(hedef.parent, stat.S_IRWXU)               # 700
        gecici = hedef.with_suffix(hedef.suffix + ".tmp")
        with gecici.open("wb") as f:
            f.write(veri)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(gecici, stat.S_IRUSR | stat.S_IWUSR)      # 600
        gecici.replace(hedef)

    # ---------- yazma doğrulama (kararsız donanıma karşı) ----------

    def _govde_dogrula(self, parola: str, govde: dict) -> bool:
        """Taze türetmeyle kasa gerçekten açılabiliyor mu? (yazma sonrası kontrol)"""
        try:
            kdf = govde["kdf"]
            kek = self._kek(parola, _b64c(kdf["tuz"]), int(kdf["t"]), int(kdf["m"]), int(kdf["p"]))
            dek = AESGCM(kek).decrypt(_b64c(govde["sarmalama"]["nonce"]),
                                      _b64c(govde["sarmalama"]["ct"]), AAD_SARMALAMA)
            ham = AESGCM(dek).decrypt(_b64c(govde["icerik"]["nonce"]),
                                      _b64c(govde["icerik"]["ct"]), AAD_ICERIK)
            json.loads(ham.decode("utf-8"))
            return True
        except Exception:
            return False

    def _icerik_dogrula(self, veri: dict) -> bool:
        """DİSKTEN geri okuyup çözerek yazılan içeriğin birebir olduğunu doğrular."""
        try:
            govde = json.loads(self.dosya.read_text(encoding="utf-8"))
            return self._icerik_coz(govde) == veri
        except Exception:
            return False

    # ---------- anahtar türetme ----------

    @staticmethod
    def _kek(parola: str, tuz: bytes, t: int, m: int, p: int) -> bytes:
        kdf = Argon2id(salt=tuz, length=ANAHTAR_UZUN, iterations=t,
                       lanes=p, memory_cost=m)
        return kdf.derive(parola.encode("utf-8"))

    # ---------- kur / aç / kilitle ----------

    def olustur(self, parola: str, ilk_veri: dict | None = None, goc: bool = True) -> dict:
        """Yeni şifreli kasa kurar. Mevcut düz metin depo varsa (goc=True) içe aktarır."""
        if self.kurulu():
            raise KasaHatasi("kasa zaten kurulu — sıfırlamadan yeniden kurulamaz")
        gecerli, uyari = parola_guclu_mu(parola)
        if not gecerli:
            raise KasaHatasi(uyari)

        # içerik: düz metin depodan göç (varsa)
        veri = dict(ilk_veri or {})
        kaynak = None
        if goc and self.duz_dosya.exists():
            try:
                eski = json.loads(self.duz_dosya.read_text(encoding="utf-8"))
                if isinstance(eski, dict) and eski:
                    veri = {**eski, **veri}
                    kaynak = self.duz_dosya
            except Exception:
                pass

        # YAZMA + DOĞRULAMA: kararsız donanımda bozuk bir türetme kasa oluşturup onu
        # açılamaz hale getirebilir (sessiz veri kaybı). Yazdıktan sonra taze türetmeyle
        # açılabildiğini doğrularız; olmazsa yeni tuzla yeniden yazarız.
        dek = None
        for deneme in range(YAZ_DENEME):
            tuz = secrets.token_bytes(TUZ_UZUN)
            kek = self._kek(parola, tuz, KDF_T, KDF_M, KDF_P)
            dek = bytearray(secrets.token_bytes(ANAHTAR_UZUN))
            sarmalama_nonce = secrets.token_bytes(12)
            sarmali = AESGCM(bytes(kek)).encrypt(sarmalama_nonce, bytes(dek), AAD_SARMALAMA)
            govde = {
                "bicim": BICIM_SURUM,
                "kdf": {"ad": "argon2id", "t": KDF_T, "m": KDF_M, "p": KDF_P, "tuz": _b64(tuz)},
                "sarmalama": {"nonce": _b64(sarmalama_nonce), "ct": _b64(sarmali)},
                "icerik": self._icerik_sifrele(dek, veri),
                "meta": {"olusturma": datetime.now().isoformat(timespec="seconds"),
                         "guncelleme": datetime.now().isoformat(timespec="seconds"),
                         "kayit": len(veri)},
            }
            self._atomik(self.dosya, json.dumps(govde, ensure_ascii=False).encode("utf-8"))
            if self._govde_dogrula(parola, govde):
                break
            self.olay("yazma_dogrulama_basarisiz", f"kurulum deneme {deneme + 1}")
        else:
            self.dosya.unlink(missing_ok=True)
            raise KasaHatasi("kasa yazılamadı — yazma doğrulaması 3 denemede başarısız "
                             "(bu makinede hesap hatası olabilir)")

        # göç yedeği: düz metin DİSKE YEDEKLENİR, otomatik SİLİNMEZ (FR-011)
        yedek = ""
        if kaynak is not None:
            yedek_yol = self.duz_dosya.with_suffix(".json.yedek-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
            try:
                yedek_yol.write_bytes(kaynak.read_bytes())
                os.chmod(yedek_yol, stat.S_IRUSR | stat.S_IWUSR)
                yedek = str(yedek_yol)
            except OSError:
                yedek = ""

        self._dek = dek
        self.dokun()
        self.olay("kasa_kuruldu", f"goc={'var' if kaynak else 'yok'}")
        return {"ok": True, "uyari": uyari, "goc": bool(kaynak), "yedek": yedek,
                "kayit": len(veri), "mesaj": "şifreli kasa kuruldu"}

    def ac(self, parola: str) -> dict:
        if not self.kurulu():
            raise KasaHatasi("kasa kurulu değil — önce master parola belirle")
        govde = json.loads(self.dosya.read_text(encoding="utf-8"))
        kdf = govde["kdf"]
        tuz = _b64c(kdf["tuz"])

        # artan gecikme (kuvvet denemesi yavaşlatma)
        if self._sonraki_gecikme > GECIKME_BASLANGIC:
            time.sleep(self._sonraki_gecikme)

        # "Bozuk türetme" ile "yanlış parola" yazılım tarafından AYIRT EDİLEMEZ. Bu makinede
        # bozuk türetme ~%10 oranında görüldüğü için AC_DENEME kez denenir; kullanıcı
        # gereksiz "parola yanlış" hatası görmez. Kaba kuvvet maliyeti değişmez.
        dek = None
        for _ in range(AC_DENEME):
            kek = self._kek(parola, tuz, int(kdf["t"]), int(kdf["m"]), int(kdf["p"]))
            try:
                dek = AESGCM(kek).decrypt(_b64c(govde["sarmalama"]["nonce"]),
                                          _b64c(govde["sarmalama"]["ct"]), AAD_SARMALAMA)
                break
            except InvalidTag:
                continue
        if dek is None:
            self._sonraki_gecikme = min(GECIKME_AZAMI, self._sonraki_gecikme * 2)
            self.olay("acma_reddedildi", "hatalı parola veya kurcalanmış kasa")
            # parola hakkında ipucu VERME
            raise KasaHatasi("kasa açılamadı — parola yanlış veya kasa zarar görmüş")

        with self._kilit:
            self._dek = bytearray(dek)
        self._sonraki_gecikme = GECIKME_BASLANGIC
        self.dokun()
        self.olay("kasa_acildi")
        return {"ok": True, "mesaj": "kasa açıldı", "kayit": len(self._icerik_coz(govde))}

    def kilit(self) -> dict:
        with self._kilit:
            if self._dek is not None:
                for i in range(len(self._dek)):       # bellek içi anahtar materyalini sıfırla
                    self._dek[i] = 0
                self._dek = None
        self.olay("kasa_kilitlendi")
        return {"ok": True, "mesaj": "kasa kilitlendi"}

    def dokun(self) -> None:
        self._son_etkinlik = time.time()

    def denetle_otomatik_kilit(self) -> bool:
        """Süre dolduysa kilitler; kilitlediyse True döner."""
        if self.kilitli():
            return False
        kalan = self.kalan_sn()
        if kalan == 0:
            self.kilit()
            self.olay("otomatik_kilit")
            return True
        return False

    # ---------- içerik oku/yaz ----------

    def _icerik_sifrele(self, dek: bytes | bytearray, veri: dict) -> dict:
        nonce = secrets.token_bytes(12)
        ham = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        return {"nonce": _b64(nonce), "ct": _b64(AESGCM(bytes(dek)).encrypt(nonce, ham, AAD_ICERIK))}

    def _icerik_coz(self, govde: dict) -> dict:
        if self._dek is None:
            raise KasaKilitli()
        try:
            ham = AESGCM(bytes(self._dek)).decrypt(_b64c(govde["icerik"]["nonce"]),
                                                   _b64c(govde["icerik"]["ct"]), AAD_ICERIK)
            return json.loads(ham.decode("utf-8"))
        except InvalidTag:
            raise KasaHatasi("kasa içeriği kurcalanmış — çözülemedi")

    def oku(self) -> dict:
        """Şifreli içeriği döndürür. Kilitliyse KasaKilitli yükseltir."""
        if not self.kurulu():
            return {}
        if self._dek is None:
            raise KasaKilitli()
        govde = json.loads(self.dosya.read_text(encoding="utf-8"))
        return self._icerik_coz(govde)

    def yaz(self, veri: dict) -> None:
        if self._dek is None:
            raise KasaKilitli()
        # YAZMA + GERİ OKUMA DOĞRULAMASI: yazılan içerik diskten çözülüp birebir
        # karşılaştırılır; bozuk yazım (hesap hatası) varsa yeniden yazılır.
        for deneme in range(YAZ_DENEME):
            govde = json.loads(self.dosya.read_text(encoding="utf-8"))
            govde["icerik"] = self._icerik_sifrele(self._dek, veri)
            govde.setdefault("meta", {})["guncelleme"] = datetime.now().isoformat(timespec="seconds")
            govde["meta"]["kayit"] = len(veri)
            self._atomik(self.dosya, json.dumps(govde, ensure_ascii=False).encode("utf-8"))
            if self._icerik_dogrula(veri):
                self.dokun()
                return
            self.olay("yazma_dogrulama_basarisiz", f"kayıt deneme {deneme + 1}")
        raise KasaHatasi("kasa yazılamadı — yazma doğrulaması başarısız "
                         "(bu makinede hesap hatası olabilir)")

    # ---------- parola değiştir / sıfırla ----------

    def parola_degistir(self, eski: str, yeni: str) -> dict:
        """Yalnız DEK yeniden sarmalanır — içerik yeniden şifrelenmez."""
        gecerli, uyari = parola_guclu_mu(yeni)
        if not gecerli:
            raise KasaHatasi(uyari)
        govde = json.loads(self.dosya.read_text(encoding="utf-8"))
        kdf = govde["kdf"]
        kek_eski = self._kek(eski, _b64c(kdf["tuz"]), int(kdf["t"]), int(kdf["m"]), int(kdf["p"]))
        try:
            dek = AESGCM(kek_eski).decrypt(_b64c(govde["sarmalama"]["nonce"]),
                                           _b64c(govde["sarmalama"]["ct"]), AAD_SARMALAMA)
        except InvalidTag:
            self.olay("parola_degistir_reddedildi", "eski parola yanlış")
            raise KasaHatasi("eski parola yanlış")

        # Sarmalama DOĞRULANMADAN yazılmaz: yeni KEK gerçekten DEK'i açabiliyor mu?
        for _deneme in range(YAZ_DENEME):
            tuz = secrets.token_bytes(TUZ_UZUN)
            kek_yeni = self._kek(yeni, tuz, KDF_T, KDF_M, KDF_P)
            nonce = secrets.token_bytes(12)
            ct = AESGCM(kek_yeni).encrypt(nonce, dek, AAD_SARMALAMA)
            try:
                if AESGCM(kek_yeni).decrypt(nonce, ct, AAD_SARMALAMA) != dek:
                    self.olay("sarmalama_dogrulama_basarisiz", "parola değişimi")
                    continue
            except Exception:
                self.olay("sarmalama_dogrulama_basarisiz", "parola değişimi")
                continue
            govde["kdf"] = {"ad": "argon2id", "t": KDF_T, "m": KDF_M, "p": KDF_P, "tuz": _b64(tuz)}
            govde["sarmalama"] = {"nonce": _b64(nonce), "ct": _b64(ct)}
            govde["meta"]["parola_degisim"] = datetime.now().isoformat(timespec="seconds")
            self._atomik(self.dosya, json.dumps(govde, ensure_ascii=False).encode("utf-8"))
            self.olay("parola_degisti")
            return {"ok": True, "uyari": uyari, "mesaj": "master parola değiştirildi"}
        raise KasaHatasi("parola değiştirilemedi — sarmalama doğrulanamadı "
                         "(bu makinede hesap hatası olabilir)")

    def sifirla(self, onay: str) -> dict:
        """Geri döndürülemez: kayıtları siler, kasayı boşaltır. Açık onay ifadesi şart."""
        if (onay or "").strip().upper() != SIFIRLAMA_IFADESI:
            raise KasaHatasi(f"onay ifadesi hatalı — '{SIFIRLAMA_IFADESI}' yazman gerekiyor")
        if not self.kurulu():
            raise KasaHatasi("kasa kurulu değil")
        arsiv = self.dosya.with_suffix(".kasa.json.sifirlandi-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
        try:
            self.dosya.replace(arsiv)
            os.chmod(arsiv, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            self.dosya.unlink(missing_ok=True)
        with self._kilit:
            self._dek = None
        self.olay("kasa_sifirlandi")
        return {"ok": True, "mesaj": "kasa sıfırlandı — yeniden kurulum gerekiyor (kayıtlar silindi)",
                "arsiv": str(arsiv)}

    def yedekten_don(self) -> dict:
        """Göç öncesi düz metin yedeği varsa içe aktarmayı dener (yeni kurulumda)."""
        adaylar = sorted(self.dizin.glob("anahtarlar.json.yedek-*"))
        if not adaylar:
            raise KasaHatasi("düz metin yedeği bulunamadı")
        en_yeni = adaylar[-1]
        try:
            veri = json.loads(en_yeni.read_text(encoding="utf-8"))
        except Exception:
            raise KasaHatasi("yedek dosyası okunamadı")
        if not isinstance(veri, dict) or not veri:
            raise KasaHatasi("yedek boş")
        return {"ok": True, "kayit": len(veri), "yedek": str(en_yeni), "veri_anahtarlari": list(veri)}
