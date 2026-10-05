# KeyPaste v0.3 — Mimari Tasarım: Şifreli Kasa

> Gerçek koda dayanır: `sunucu.py` (FastAPI, 398 satır), `arayuz.html`, `katalog.json`, `keypaste-al`.
> Tasarım ilkesi: **kripto mantığı tek modülde** (`kasa.py`), sunucu ve arayüz ince kalır.

## 1. Genel Bakış ve Bileşenler

```
┌──────────────────────────────────────────────────────────────────────┐
│  Panel (arayuz.html)  ── 127.0.0.1:8789 ──►  FastAPI (sunucu.py)       │
│    • Kilit/aç ekranı                          • Oturum durumu (RAM)     │
│    • Anahtar kartları (maskeli)               • Idle zamanlayıcı        │
│    • Göç sihirbazı                            • Deneme sayacı (RAM)     │
└───────────────┬───────────────────────────────────────┬───────────────┘
                │ HTTP (yalnız loopback)                │ fonksiyon çağrısı
                ▼                                        ▼
        ┌────────────────┐                      ┌───────────────────────┐
        │  kasa.py (YENİ) │  ◄── kripto çekirdeği │  anahtarlar.json      │
        │  Argon2id + AES │                      │  (v0.2 düz metin,     │
        │  -GCM + format  │                      │   yalnız göç girdisi) │
        └───────┬─────────┘                      └───────────────────────┘
                │ AES-256-GCM zarf
                ▼
        ┌────────────────────────┐        ┌──────────────────────────┐
        │ ~/.config/keypaste/    │        │ libsecret (secret-tool)   │
        │   kasa.json (600)      │        │ opsiyonel: master parola  │
        │   yedek/*.yedek-*      │        └──────────────────────────┘
        └────────────────────────┘
                ▲
                │ doğrudan okuma (fallback)
        ┌────────────────────────┐
        │  keypaste-al (CLI)     │ ──► öncelik: çalışan sunucu /api/al/<hizmet>
        └────────────────────────┘
```

**Bileşenler**

| Bileşen | Tür | Sorumluluk |
|---------|-----|-----------|
| `kasa.py` | Yeni modül | KDF, AEAD zarf, format (de)serileştirme, atomik yazım, parola değiştir |
| `sunucu.py` | Değişir (ince) | Durum makinesi (kilitli/açık), HTTP uçları, idle zamanlayıcı, deneme sayacı |
| `arayuz.html` | Değişir | Kilit ekranı, göç sihirbazı, kilit düğmesi, kilitli durum yönlendirmesi |
| `keyring.py` | Yeni (opsiyonel) | libsecret soyutlaması: algıla/oku/yaz/sil |
| `keypaste-al` | Değişir | Sunucu öncelikli okuma; fallback'te parola ile yerel çözme |
| `kasa-format.md` | Yeni (doküman) | Dosya formatı spesifikasyonu (bu belgenin §3'ü) |

## 2. Anahtar Yönetimi Akışı (Envelope Encryption)

İki katmanlı anahtar: **DEK** (veri anahtarı) ve **KEK** (anahtar şifreleme anahtarı).

```
master parola ──Argon2id(salt, params)──► KEK (32 B)
                                            │  AES-256-GCM (AAD="keypaste/v1/kek")
rastgele DEK (32 B, kasa kurulumunda) ─────► sarmalı_DEK  ──► kasa.json
                                            │  AES-256-GCM (AAD="keypaste/v1/veri")
veri (JSON: {hizmet: {alanlar, guncelleme}}) ─► veri_sifreli ──► kasa.json
```

- **Neden zarf (envelope)?** Parola değiştirmek için tüm veriyi yeniden şifrelemek gerekmez; yalnız `sarmalı_DEK` yeniden yazılır (US-8, AC3). DEK rotasyonu da mümkün olur.
- **Neden KEK'i OS kasasına değil de parolayı koyuyoruz?** Keyring'e zaten parola yazan sistemler (GNOME Keyring) bunu yapar; DEK saklamak güvenlik kazandırmaz, çünkü keyring'i okuyan biri zaten DEK'i alır. Parola → her açılışta Argon2id → tutarlı davranış.

### Durum makinesi (RAM)

| Durum | Anlamı | Uçlar |
|-------|--------|-------|
| `YOK` | Kasa dosyası yok (ilk kurulum) | Yalnız kurulum/göç uçları |
| `KILITLI` | Kasa var, açık değil | Yalnız kilit/aç/sıfırla uçları → diğerleri **423** |
| `ACIK` | DEK bellekte | Tüm uçlar |

`ACIK` durumunda bellekte tutulanlar: `DEK` (32 B), `son_etkinlik` (zaman damgası), `yanlis_deneme` (sayaç).
`KILITLI`'ya geçişte DEK bayt dizisi üzerine yazılır (`bytearray` + üzerine `0`), referanslar düşürülür.

## 3. Dosya Formatı (`kasa.json`, v1)

JSON zarfı — başlık insan-okur, şifreli metin base64. Amaç: göç ve hata ayıklamada şeffaflık.

```json
{
  "tur": "keypaste-kasa",
  "surum": 1,
  "olusturma": "2026-10-04T15:30:00+03:00",
  "guncelleme": "2026-10-04T15:30:00+03:00",
  "kdf": {
    "algo": "argon2id",
    "tuz": "<base64, 16 B rastgele>",
    "bellek_kib": 65536,
    "zaman": 3,
    "paralellik": 4,
    "hash_uzunluk": 32
  },
  "sifreleme": {
    "algo": "AES-256-GCM",
    "sarmali_anahtar": {
      "nonce": "<base64, 12 B>",
      "sifreli": "<base64, sarmalı DEK + 16 B tag>",
      "aad": "keypaste/v1/kek"
    },
    "veri": {
      "nonce": "<base64, 12 B>",
      "sifreli": "<base64, veri JSON + 16 B tag>",
      "aad": "keypaste/v1/veri"
    }
  }
}
```

**Kurallar**
- `tuz` ve her iki `nonce` **rastgele** ve **tek kullanımlık** (GCM nonce'u KEK başına; parola değişiminde yeni tuz+nonce).
- `aad` (Additional Authenticated Data) alanı **sabit** ve sürüme bağlı; yanlış/yabanci sürüm veya tampering GCM doğrulamasını düşürür.
- `sifreli` alanları base64 (standard, padding'li). Plaintext veri biçimi **v0.2 ile aynı**: `{"hizmet": {"alanlar": {...}, "guncelleme": "..."}}` → göç ve `keypaste-al` uyumu kolay.
- Sürüm ilerlediğinde (`surum: 2`), eski sürümler okunmaya devam eder (ileri/geri uyumluluk yolu başlıkta saklı).
- **Verifier alanı yok:** GCM authentication tag başarısızlığı yanlış parolayı zaten gösterir; ayrı bir "doğrulama" alanı gereksiz bir oracle yüzeyi olur.

## 4. Argon2id Parametreleri ve Gerekçesi

| Parametre | Değer (v0.3) | Gerekçe |
|-----------|--------------|---------|
| `algo` | Argon2id | Hem yan-kanal hem GPU/ASIC dirençli; RFC 9106 ve OWASP önerisi |
| `tuz` | 16 B rastgele | Çakışma/birthday sınırı yeterli; rainbow tablo engeli |
| `bellek_kib` | 65536 (64 MiB) | OWASP min. 19 MiB'in üzerinde; tek-kullanıcı masaüstü için uygun maliyet |
| `zaman` | 3 (iterasyon) | CPU-only ~0,3–0,8 sn; UX ile güvenlik dengesi |
| `paralellik` | 4 (şerit) | Tipik 4+ çekirdek; tek çekirdekte bile çalışır, yalnız yavaşlar |
| `hash_uzunluk` | 32 B | AES-256 anahtarı için tam boy |

**Gerekçe ve kalibrasyon:** OWASP'ın tabanı (m=19 MiB, t=2, p=1) düşük donanım içindir. KeyPaste tek
kullanıcılı, açılışta bir kez KDF çalıştırır; bu yüzden maliyeti ~2–3× yükseltmek makul.
Hedef: **açma < 1,5 sn**. Kullanıcı makinesinde (CPU-only) ölçülür; > 1,5 sn ise önce `zaman`=2,
gerekirse `bellek_kib`=47104 (46 MiB) düşürülür. Parametreler **header'da** saklandığı için eski
kasalar kendi parametreleriyle açılmaya devam eder; yeni kasa oluştururken güncel varsayılanlar kullanılır.

**Not (GPU yok):** Argon2id CPU'ya bağlı; GPU bulunmadığından GPU hızlandırması olan saldırı avantajı
söz konusu değildir — bellek sertliği (memory-hardness) asıl savunmadır.

## 5. Göç Stratejisi (Plaintext → Encrypted)

Tetikleyici: `anahtarlar.json` var **ve** `kasa.json` yok **ve** kullanıcı göç sihirbazını onayladı.

```
1. Düz metni oku ve JSON şema doğrulaması yap (bozuksa: dur, kullanıcıya bildir)
2. DEK = rastgele(32)          # bu kasaya özel
3. Kullanıcıdan master parola al → KEK = Argon2id(parola, yeni tuz, params)
4. zarf = {sarmalı_DEK, veri_sifreli(DEK, duz_metin)}
5. kasa.json'u ATOMİK yaz (geçici dosya → fsync → 600 → rename)
6. DOĞRULA: kasa.json'u oku → KEK ile aç → DEK → veri çöz
   → çözülen JSON == adım-1'deki JSON ?  (kanonik karşılaştırma)
   ├── Eşit değil / hata  → geçici/şifreli dosyayı SİL, düz metin DOKUNULMAZ, hata bildir
   └── Eşit                → devam
7. yedek/ dizinini kur (700); anahtarlar.json → yedek/anahtarlar.json.yedek-<YYYYmmddHHMMSS> taşı (600)
8. Düz metin artık yok; bundan sonra tek gerçek kaynak kasa.json
9. Kullanıcıya: "Yedek: <yol> — istersen ${temizle} ile silebilirsin" (v0.3'te elle; silme v0.4)
```

**Geri dönüş (rollback) yolu**
- Otomatik: Adım 6 başarısızsa sistem kendini adım-1 hâline bırakır (düz metin yerinde, yetim şifreli dosya yok).
- Elle: `yedek/anahtarlar.json.yedek-*` → `anahtarlar.json` kopyala, `kasa.json` sil → sunucu yeniden başlat. `bulunan=KILITLI`/`YOK` makinesi bunu otomatik algılar.
- Belge: README'ye "geri dönüş" bölümü (US-4 / E4-S2).

**Kenar durumlar:** Düz metin zaten boş (`{}`) → yine de şifreli boş kasa kurulur (tutarlılık).
Kısmi göç imkânsız: göç tek atomik "commit" noktasına (adım 5+7) sahiptir.

## 6. OS Kasası Entegrasyonu (libsecret)

- **Algılama:** `shutil.which("secret-tool")` — yoksa özellik gizlenir.
- **Yaz:** `secret-tool store --label="KeyPaste master" service keypaste kullanici <kullanıcı>` (değer stdin'den → komut satırına/`ps`'e sızmaz).
- **Oku:** `secret-tool lookup service keypaste kullanici <kullanıcı>` (stdout'tan alınır).
- **Sil:** `secret-tool clear --service keypaste kullanici <kullanıcı>`.
- **Varsayılan kapalı**; kullanıcı panelden opt-in yapar (US-6). Kilitli/açık bağımsız: keyring'i açmak parola gerektirir.
- **Tehdit notu:** Parolayı keyring'de tutmak, parolayı "hiç yazmama" konforu ile "aynı-kullanıcı biri okuyabilir"
- riskini takas eder; bu yüzden kapalı varsayılan.

## 7. Otomatik Kilit (Idle Lock)

- `son_etkinlik` her kimlik doğrulamalı istekte güncellenir.
- Basit bir arka plan görevi (asyncio task) veya istek-öncesi kontrol: `simdi - son_etkinlik > esik` ise kilitle.
- Eşik varsayılanı **15 dk**, ayarlanabilir (1–120 dk; 0=kapalı). Ayar `~/.config/keypaste/ayarlar.json` (600) içinde.
- Kilit, DEK'i temizler; sonraki istek 423 alır. Panel 423 görünce kilit ekranına döner.
- **Sınır:** Python GC/bellek takası garantisi yok; temizleme "best-effort"tur ve tehdit modelinde böyle belirtilir.

## 8. Tehdit Modeli

**Varlıklar:** API anahtarları (kasadaki değerler), master parola, türetilmiş anahtarlar.
**Güven sınırı:** tek yerel kullanıcı hesabı; panel loopback-only.

| # | Tehdit | ST | Korunuyor? | Mekanizma / Not |
|---|--------|----|-----------|-----------------|
| T1 | Disk/yedek/USB hırsızlığı (offline) | Info Disclosure | **Evet** | Argon2id + AES-256-GCM; dosya düz metin değil |
| T2 | Bulut diske senkronlanan yedek | Info Disclosure | **Evet** | T1 ile aynı |
| T3 | Aynı makinede başka yerel kullanıcı | Info Disclosure | **Kısmen** | 700/600 izin + şifreleme; yetki yükseltme kapsam dışı |
| T4 | Aynı-kullanıcı malware / keylogger | Info Disclosure | **Hayır** | Açık kapsam dışı; tehdit modelinde açıkça yazılır |
| T5 | root / evil-maid | Tampering | **Hayır** | Aynı-kullanıcı/kök varsayımı dışı |
| T6 | Dosya kurcalama (bit flip) | Tampering | **Kısmen** | GCM tag + sabit AAD tespit eder; imza yok (aynı-kullanıcı zaten siler) |
| T7 | Yanlış parola brute-force | Spoofing | **Kısmen** | Argon2id maliyeti + deneme gecikmesi; parola zayıfsa risk |
| T8 | Açık oturumdan sızma | Info Disclosure | **Kısmen** | Auto-lock + RAM'de minimal tutma |
| T9 | Omuz üstünden okuma (shoulder) | Info Disclosure | **Evet** | Maskeli gösterim; değer hiç gösterilmez |
| T10 | Panel'e yerel web'den erişim | Spoofing/CSRF | **Kısmen** | Loopback-only; gelecekte token (v0.4) |
| T11 | Günlük/log sızıntısı | Info Disclosure | **Evet** | Anahtar/parola günlüğe yazılmaz |
| T12 | Yedek dosya unutulması | Info Disclosure | **Kısmen** | Yedek de düz metin; kullanıcı temizleme bilgilendirmesi (v0.4 arşivleme) |

**Kapsam dışı kabul edilenler:** aynı-kullanıcı kod çalıştıran saldırgan, root, donanım tabanlı saldırı,
soğuk RAM saldırısı, sosyal mühendislik.

## 9. Hata Senaryoları

| Kod | Senaryo | Davranış |
|-----|---------|----------|
| H1 | Yanlış master parola | 401; sabit/geciktirmeli mesaj; açılmaz; sayacı artır |
| H2 | Doğru parola ama GCM tag hatası (bozuk dosya) | H1 ile **aynı** mesaj ("parola yanlış veya dosya bozulmuş") — oracle yok |
| H3 | `kasa.json` şema hatası (eksik `surum`/`kdf`) | `KasaBozuk`; panel "bozuk kasa" ekranı + yedekten dönüş önerisi |
| H4 | Disk dolu / yazma hatası | Atomik yazım geri alınır; eski dosya bozulmaz; hata döner |
| H5 | Eşzamanlı iki yazma (panel + CLI) | `flock` dosya kilidi; ikinci işlem bekler/reddeder |
| H6 | `argon2-cffi` kurulu değil | Başlangıçta net hata: "argon2-cffi gerekli"; kurulum komutu önerilir |
| H7 | `secret-tool` yok | OS-kasası özelliği gizlenir; parola akışı çalışır |
| H8 | Keyring kilitli | Otomatik açma başarısız → parola ekranı (çökmez) |
| H9 | v0.2 düz metin var, kasa yok | Göç sihirbazı (US-2); otomatik şifreleme **yapılmaz** (onay şart) |
| H10 | Parola unutuldu | Sıfırlama akışı; veri kaybı açık uyarısı; yedek korunur |
| H11 | Saat/idle eşiği ayarsız | Aralığa kırp (1–120); geçersiz ayar → varsayılan |
| H12 | Kilitliyken anahtar isteği | 423 Locked; panel kilit ekranına yönlenir |

## 10. Dosya/Kod Yerleşimi (hedef)

```
~/.local/share/keypaste/          # çalışan kopya (kaynak)
├── sunucu.py          # değişir: durum makinesi + uçlar
├── kasa.py            # YENİ: kripto çekirdeği (KDF/AEAD/format/yazım)
├── keyring.py         # YENİ (opsiyonel): libsecret sarmalayıcı
├── arayuz.html        # değişir: kilit ekranı + göç sihirbazı
├── katalog.json       # değişmez
└── baslat.sh          # değişmez (venv python)

~/.config/keypaste/               # kullanıcı verisi (700)
├── kasa.json          # YENİ: şifreli kasa (600)
├── ayarlar.json       # YENİ: idle eşiği vb. (600)
├── yedek/             # YENİ: göç yedekleri (700)
│   └── anahtarlar.json.yedek-<zaman>
└── anahtarlar.json    # v0.2 düz metin — göç sonrası yedek/ altına taşınır
```
