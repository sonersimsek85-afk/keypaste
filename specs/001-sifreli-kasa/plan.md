# Uygulama Planı: Şifreli Kasa (KeyPaste v0.3)

**Dal (Branch)**: `001-sifreli-kasa` | **Tarih**: 2026-10-04 | **Belirtim**: [spec.md](./spec.md)

**Girdi**: `/home/soner/Belgeler/keypaste/surec-denemesi/spec-kit/specs/001-sifreli-kasa/spec.md`

**Not**: Bu plan `/speckit-plan` iş akışının çıktısıdır; aşağıdaki "Faz 0/1" bölümleri normalde ayrı
`research.md`, `data-model.md`, `contracts/`, `quickstart.md` dosyalarına yazılır. Bu teslimatta
istenen dört belgeye (`constitution.md`, `spec.md`, `plan.md`, `tasks.md`) odaklanmak için bu
tasarım çıktıları plan.md içine bölüm olarak gömülmüştür.

## Özet

**Birincil gereksinim**: Mevcut düz metin AI anahtarı kasasını (`~/.config/keypaste/anahtarlar.json`)
master parola tabanlı şifreli bir kasaya dönüştürmek; kilit/aç, göç, otomatik kilit, opsiyonel OS
kasası entegrasyonu ve kurtarma yolu ile birlikte — hiçbir anahtar değeri tarayıcıya, günlüğe veya
düz metne sızmadan.

**Teknik yaklaşım (araştırma sonucu)**: Zarf şifreleme (envelope encryption). Master parola
Argon2id ile bir KEK'e türetilir; rastgele bir DEK içeriği AES-256-GCM ile şifreler; KEK yalnız DEK'i
sarmalar. Bu, parola değişimini tüm veriyi yeniden şifrelemeden mümkün kılar. Mevcut tek dosyalı
FastAPI mimarisi korunur; kripto ve kasa mantığı yeni `kasa.py` modülüne alınır, `sunucu.py` bu
modülü çağırır. `depo_oku()`/`depo_yaz()` imzaları korunarak içleri şifreli kasaya bağlanır — böylece
mevcut uçlar ve `keypaste-al` en az değişiklikle çalışmaya devam eder.

## Teknik Bağlam

**Dil/Sürüm**: Python 3.12 (mevcut çalışma ortamı: 3.12.3; PEP 668 nedeniyle bağımlılıklar venv içine kurulur).

**Birincil Bağımlılıklar**: Mevcut — FastAPI, Pydantic, Uvicorn (sunucu); Yeni — olgun bir kripto
kütüphanesi: `cryptography` (Argon2id KDF + AES-256-GCM sağlar) **tercih edilir**; alternatif
`argon2-cffi` (yalnız KDF için). OS kasası için `secret-tool` (libsecret) harici komut olarak
`subprocess` ile çağrılır — Python bağımlılığı eklenmez.

**Depolama**: Dosya tabanlı, mevcut `~/.config/keypaste/` dizini. Yeni şifreli dosya:
`anahtarlar.kasa.json` (biçim sürümü, KDF parametreleri, sarmalanmış DEK, şifreli içerik, meta).
Mevcut `anahtarlar.json` göç sırasında yedeğe dönüşür. Veritabanı yoktur.

**Test**: `pytest` (mevcut projede yok; `test/` altında eklenecek). Birim (KDF/AES-GCM/göç), uç
(API kilit davranışı) ve güvenlik (düz metin taraması, sızıntı) testleri.

**Hedef Platform**: Linux masaüstü (birincil). Windows/macOS kapsam dışı; kod yolu korunur, test edilmez.

**Proje Türü**: Tek proje — yerel web servisi (FastAPI arka uç) + tek sayfa panel + küçük CLI.

**Performans Hedefleri**: Kasa açma < 1 s (SC-002); Argon2id türetme tipik donanımda ~100–500 ms
(SC-009); otomatik kilitleme gecikmesi ≤ 5 s (SC-006). Yerel, tek kullanıcı — eşzamanlılık hedefi düşük.

**Kısıtlar**: GPU yok (parola türetme CPU'da); anahtar değerleri tarayıcıya gitmez; kullanıcı kod
yazmaz (panelden yönetim); sırlar sohbete/dosyaya açık yazılmaz; sunucu yalnız `127.0.0.1`.

**Ölçek/Kapsam**: Tek kullanıcı, onlarca hizmet kaydı; ~1 yeni modül (`kasa.py`), `sunucu.py`'de
sınırlı değişiklik, `arayuz.html`'e kilit ekranı, `keypaste-al`'e kilit kontrolü, `test/` dizini.

## Anayasa Uyumu (Constitution Check)

*KAPI: Faz 0 araştırmasından önce geçmeli; Faz 1 tasarımından sonra yeniden kontrol edilir.*

| İlke | Uyum | Dayanak |
|------|------|---------|
| I. Yerel-Öncelikli, Loopback-Only | ✅ | Mevcut `127.0.0.1:8789` modeli korunur (FR-021); bulut/hesap eklenmez. |
| II. Sırlar Asla Açığa Çıkmaz | ✅ | Maskeleme korunur (FR-007, FR-008); çözme sunucu tarafında; log/denetim sır içermez (FR-023). |
| III. Şifreleme Varsayılan | ✅ | Argon2id (FR-002) + AES-256-GCM + taze nonce (FR-003) + bütünlük (FR-004) + 600/700 (FR-022). |
| IV. Geri Dönüş ve Kurtarılabilirlik | ✅ | Göç yedeği + geri dönüş (FR-010); yedek onayla silme (FR-011); sıfırlama/kurtarma (FR-017, FR-018). |
| V. Basitlik ve YAGNI | ✅ | Tek dosyalı mimari korunur; tek yeni modül + tek yeni bağımlılık; kripto elle yazılmaz. |
| VI. Test Edilebilir Güvenlik | ✅ | Tehdit modeli ve test planı bu planda; her FR için test eşlemesi var (bkz. Test Planı). |
| VII. Kod Yazmayan Kullanıcı | ✅ | Tüm akışlar panelden (FR-001, FR-005, FR-009, FR-017); OS kasası opsiyonel (FR-016). |

**Kapı sonucu**: İhlal yok. `Complexity Tracking` boş.

## Proje Yapısı

### Dokümantasyon (bu özellik)

```text
specs/001-sifreli-kasa/
├── plan.md                 # Bu dosya
├── spec.md                 # Özellik belirtimi
├── tasks.md                # Görev listesi (speckit-tasks çıktısı)
└── checklists/
    └── requirements.md     # Belirtim kalite kontrol listesi
```

> Faz 0/1 çıktıları (`research.md`, `data-model.md`, `contracts/`, `quickstart.md`) bu planda
> gömülü bölümler olarak verilmiştir (bkz. "Faz 0: Araştırma", "Faz 1: Tasarım").

### Kaynak Kod (depo kökü — `/home/soner/Belgeler/keypaste/`)

```text
keypaste/
├── sunucu.py            # FastAPI uygulaması (mevcut) — kilit durumu, yeni uçlar, depo_oku/yaz delegasyonu
├── kasa.py              # YENİ — kripto (Argon2id/AES-GCM), zarf şifreleme, oturum, göç, OS kasası
├── arayuz.html          # Panel (mevcut) — kilit/aç ekranı, otomatik kilit zamanlayıcısı, göç/sıfırlama akışları
├── katalog.json         # Hizmet kataloğu (mevcut) — değişmez
├── keypaste-al          # Okuyucu CLI (mevcut) — kilitliyken "kasa kilitli" hatası (FR-024)
├── baslat.sh            # Başlatma betiği (mevcut)
└── test/                # YENİ — pytest testleri
    ├── test_kasa.py       # KDF, AES-GCM, sarmalama, kurcalama
    ├── test_kilit_api.py  # kilit/aç uçları, yanlış parola, hız sınırı
    ├── test_goc.py        # düz metin → şifreli göç ve geri dönüş
    ├── test_os_kasasi.py  # secret-tool var/yok davranışı
    └── test_guvenlik.py   # düz metin sızıntısı taraması, kilitli uçların veri döndürmemesi
```

**Yapı Kararı**: Mevcut düz (flat) tek-dosya mimarisi korunur (Anayasa V). Karmaşıklığı izole etmek
için yalnız kripto/kasa mantığı ayrı bir `kasa.py` modülüne taşınır; `sunucu.py` mevcut
`depo_oku()`/`depo_yaz()` arayüzünü koruyarak `kasa.py`'ye delege eder. Böylece `api_hizmetler`,
`api_kaydet`, `api_sil`, `api_dene`, `api_env_aktar` gibi mevcut uçlar en az değişiklikle çalışır.

## Faz 0: Araştırma (Kararlar)

Format — **Karar / Gerekçe / Değerlendirilen alternatifler**.

- **K-01 — Kripto kütüphanesi: `cryptography`.**
  *Gerekçe*: Argon2id (KDF) ve AES-256-GCM'i tek, olgun, denetlenmiş pakette sunar; Python 3.12 ile
  uyumlu; saf Python kripto yazma riskini ortadan kaldırır (Anayasa V).
  *Alternatifler*: `argon2-cffi` + `pycryptodome` (iki bağımlılık, gereksiz); elle `hashlib.scrypt`
  (AES-GCM sağlamaz, evde yapılmış kripto — anayasaya aykırı).

- **K-02 — Anahtar hiyerarşisi: Zarf şifreleme (KEK → DEK → içerik).**
  *Gerekçe*: Parola değişimi yalnız DEK'in yeniden sarmalanmasını gerektirir; tüm kayıtların
  yeniden şifrelenmesi gerekmez. İçerik her zaman rastgele bir DEK ile şifrelenir.
  *Alternatifler*: Doğrudan parola türeviyle içeriği şifrelemek (parola değişiminde tüm veriyi
  yeniden şifrelemek gerekir; ayrıca OS kasası entegrasyonu zorlaşır).

- **K-03 — Argon2id parametreleri (varsayılan).**
  *Karar*: `time_cost (t) = 3`, `memory_cost (m) = 64 MiB (65536 KiB)`, `parallelism (p) = 4`,
  16 baytlık rastgele `salt`, 32 baytlık türev anahtar. Hedef: tipik CPU'da ~100–500 ms (SC-009).
  *Gerekçe*: OWASP önerileriyle uyumlu, GPU'suz masaüstünde kabul edilebilir gecikme.
  *Alternatifler*: Daha yüksek bellek (m=256 MiB) eski donanımda yavaş; parametreler yapılandırılabilir
  bırakılarak ileride yükseltilebilir (FR-002).

- **K-04 — İçerik şifreleme: AES-256-GCM, her yazımda taze 12 baytlık nonce.**
  *Gerekçe*: Kimliği doğrulanmış şifreleme (AEAD) bütünlüğü de garanti eder (FR-004); 12 bayt
  standart GCM nonce uzunluğu. Nonce, veriyle birlikte saklanır; anahtar+nonce çifti asla yinelenmez.
  *Alternatifler*: ChaCha20-Poly1305 (donanım AES hızlandırması olan x86'da AES-GCM daha yaygın ve
  yeterli); CBC+HMAC (daha karmaşık, AEAD tercih edilir).

- **K-05 — OS kasası entegrasyonu: `secret-tool` alt süreci, master parola DEĞİL açma anahtarı saklanır.**
  *Karar*: Rastgele bir "açma sırrı" üretilir; bu sırla ikinci bir KEK türetilir ve DEK'in bir kopyası
  sarmalanır. Yalnız bu açma sırrı `secret-tool store` ile OS kasasına yazılır; başlangıçta
  `secret-tool lookup` ile okunur ve kasa parola yazmadan açılır.
  *Gerekçe*: Master parola hiçbir zaman diskte/OS kasasında bulunmaz (Anayasa III, FR-015).
  *Alternatifler*: Master parolayı OS kasasına yazmak (anayasaya aykırı); yalnız DEK'i OS kasasına
  yazmak (kasa dosyası taşınırsa kilitlenemez hale gelir).

- **K-06 — Oturum ve otomatik kilit mekanizması.**
  *Karar*: Oturum yalnız bellekte (çözülmüş DEK + zaman damgaları) tutulur. Son etkinlik zamanı her
  istekte güncellenir; arka plan görevi veya istek-içi kontrol, süre aşıldığında kilidi tetikler.
  *Gerekçe*: Mevcut FastAPI tek süreçte çalışır; ek altyapı (Redis vb.) gerekmez (Anayasa V).
  *Alternatifler*: Jeton tabanlı oturum (kalıcılık → sır riski); işletim sistemi kilidi (kapsam dışı).

- **K-07 — Göç stratejisi: Yedek → şifrele → doğrula → onayla → yedek sil.**
  *Karar*: `anahtarlar.json` → `anahtarlar.json.yedek-<zaman>` (600) kopyalanır; şifreli kasa yazılır;
  geri çözülerek kayıt sayısı doğrulanır; ancak bu doğrulama geçince şifreli dosya "etkin" sayılır;
  kullanıcı onaylayınca yedek silinir. Her adım atomik yazım kullanır.
  *Gerekçe*: FR-009/010/011; veri kaybı = 0 (SC-004) ve "erişilemez kalma" = 0 (SC-010).
  *Alternatifler*: Yerinde şifreleme (geri dönüş yolu zayıf); yedeksiz göç (reddedildi — Anayasa IV).

- **K-08 — `keypaste-al` uyumu.**
  *Karar*: CLI, şifreli kasa dosyasını görürse anahtarı çözmek için parola/açma anahtarı gerektiğini
  fark eder; oturum yoksa "kasa kilitli" hatası döndürür (FR-024). Sır sızdırmaz.
  *Gerekçe*: Mevcut araç bozulmadan güvenli davranır; gizli veriyi sessizce döndürmez.

## Faz 1: Tasarım

### Veri Modeli (data-model)

**Şifreli kasa dosyası — `~/.config/keypaste/anahtarlar.kasa.json`** (izin 600, dizin 700):

```jsonc
{
  "surum": 3,                         // Biçim sürümü
  "kdf": {
    "ad": "argon2id",
    "salt": "<base64, 16 bayt>",
    "t": 3, "m": 65536, "p": 4, "uzunluk": 32
  },
  "sarmalama": {                      // DEK, parola-KEK ile sarmalanmış
    "algo": "AES-256-GCM",
    "nonce": "<base64, 12 bayt>",
    "veri": "<base64 şifreli DEK>"
  },
  "os_kasasi": {                       // Opsiyonel; yalnız açma sırrı OS kasasında, burada yalnız referans
    "etkin": false,
    "etiket": "keypaste-acma",
    "sarmalama": { "algo": "AES-256-GCM", "nonce": "<base64>", "veri": "<base64 şifreli DEK kopyası>" }
  },
  "kasa": {                            // İçerik, DEK ile şifrelenmiş
    "algo": "AES-256-GCM",
    "nonce": "<base64, 12 bayt>",
    "veri": "<base64; çözülünce aşağıdaki yük JSON'u>"
  },
  "meta": { "kayit_sayisi": 0, "guncelleme": "YYYY-MM-DD HH:MM" }
}
```

**Çözülen yük (payload)** — mevcut düz metin depo yapısıyla **birebir uyumlu** (göç = 0 dönüşüm):

```jsonc
{
  "openai":   { "alanlar": { "api_key": "<sır>" }, "guncelleme": "YYYY-MM-DD HH:MM" },
  "anthropic":{ "alanlar": { "api_key": "<sır>" }, "guncelleme": "YYYY-MM-DD HH:MM" }
}
```

> Mevcut kodda `DEPO = ~/.config/keypaste/anahtarlar.json` ve içerik `{hizmet: {"alanlar": {...},
> "guncelleme": "..."}}`. Şifreli yük bu yapıyı aynen taşır; `depo_oku()` çözünce aynı sözlüğü
> döndürür, `depo_yaz()` sözlüğü şifreleyip yazar. Böylece tüm çağıranlar (uçlar, tanıma, .env
> aktarımı) değişmeden çalışır.

**Yeni modül `kasa.py` — arayüz (fonksiyon imzaları)**:

- `kasa_var() -> bool` — şifreli dosya mevcut mu?
- `kur(parola: str) -> None` — Argon2id→KEK, rastgele DEK, boş/yük ile şifreli kasa oluşturur.
- `ac(parola: str) -> bool` — KEK türetir, DEK'i sarmadan çıkarır, yükü çözer; oturumu açar.
- `kilitle() -> None` — bellek içi DEK/zaman damgalarını sıfırlar.
- `kilitli() -> bool` / `kalan_saniye() -> int` — oturum durumu.
- `yuk_al() -> dict` / `yuk_yaz(d: dict) -> None` — kilitliyse hata; açıkken çöz/şifrele.
- `goc_et(parola: str) -> dict` — düz metin depoyu şifreliye taşır (yedek + doğrulama + geri dönüş).
- `sifirla(onay: str) -> dict` — kasa sıfırlama (FR-017).
- `os_kasasi_etkinlestir(parola) -> bool` / `os_kasasi_kapat() -> None` — libsecret entegrasyonu.
- `os_kasasi_var() -> bool` — `secret-tool` mevcut mu (FR-016).

**Oturum (Session) — bellek içi, kalıcı değil**:

| Alan | Açıklama | Kaynak FR |
|------|----------|-----------|
| `dek` | Çözülmüş veri anahtarı (bayt dizisi) | FR-013 |
| `acilma_zamani` | Oturum açılış zamanı | İzleme |
| `son_etkinlik` | Son istekte güncellenen zaman damgası | FR-012 |
| `bekleme_sn` | Yapılandırılan hareketsizlik süresi | FR-012 |
| `yanlis_deneme` | Başarısız açma sayacı (hız sınırı) | FR-006 |

### Sözleşmeler (contracts — HTTP uçları)

Mevcut uçlar korunur; **kasa kilitliyken veri uçları `423 Locked` döner** (FR-019).

**Mevcut uçlar (davranış değişikliği)**:
- `GET /api/hizmetler`, `GET /api/ara`, `POST /api/tani`, `POST /api/hizli-ekle`,
  `POST /api/env-tara`, `POST /api/env-aktar`, `POST /api/kaydet`, `POST /api/sil`, `POST /api/dene`
  → kasa kilitliyken `423` + `{"ok": false, "hata": "kasa kilitli"}`.

**Yeni uçlar**:

| Uç | Girdi | Çıktı (başarı) | FR |
|----|-------|----------------|-----|
| `GET  /api/kasa-durum` | — | `{kasa_var, kilitli, sifreli, os_kasasi_var, bekleme_sn, kalan_sn}` | FR-020, FR-016 |
| `POST /api/kasa-kur` | `{parola}` | `{ok: true, mesaj}` | FR-001, FR-002, FR-003 |
| `POST /api/kasa-ac` | `{parola}` | `{ok: true, kalan_sn}` | FR-005, FR-006 |
| `POST /api/kasa-kilitle` | — | `{ok: true}` | FR-013, FR-014 |
| `POST /api/goc` | `{onay: true, parola}` | `{ok, aktarilan, kayit_sayisi, yedek}` | FR-009, FR-010, FR-011 |
| `POST /api/kasa-sifirla` | `{onay_ifadesi}` | `{ok, mesaj}` | FR-017 |
| `POST /api/kasa-geri-yukle` | `{onay: true, parola}` | `{ok, kayit_sayisi}` | FR-018 |
| `POST /api/os-kasasi` | `{etkin: bool, parola?}` | `{ok, etkin}` | FR-015, FR-016 |

**Örnek — kilitli uç yanıtı** (sır içermez):

```json
{ "ok": false, "hata": "kasa kilitli", "kod": "KASA_KILITLI" }
```

**Örnek — yanlış parola** (bilgi sızdırmaz):

```json
{ "ok": false, "hata": "parola yanlış", "kod": "PAROLA_HATALI", "bekle_sn": 2 }
```

**Örnek — durum**:

```json
{ "kasa_var": true, "kilitli": true, "sifreli": true, "os_kasasi_var": true,
  "bekleme_sn": 600, "kalan_sn": 0 }
```

### Hızlı Doğrulama (quickstart)

Bu bölüm, özelliğin uçtan uca çalıştığını kanıtlayan çalıştırılabilir doğrulama senaryolarını
tanımlar (ayrıntılı testler `tasks.md` ve `test/` altındadır).

**Ön koşullar**: Boş bir test deposu dizini; venv içine `cryptography` ve `pytest` kurulu;
`KEYPASTE_KOK` benzeri bir ortam değişkeniyle test deposu ana dizine yönlendirilir (gerçek
`~/.config/keypaste` bozulmaz).

1. **Kur + Kilitle + Aç (US1)**: Boş depo ile panel aç → master parola belirle → kayıt ekle →
   kilitle → yanlış parola dene (reddedilmeli) → doğru parola ile aç (kayıt görünmeli). *(SC-001/002/003)*
2. **Göç (US2)**: Düz metin `anahtarlar.json` (2 hizmet, 2 alan) ile başla → göç et → kayıt sayısı
   korunmalı → `anahtarlar.kasa.json` içinde düz metin sır **bulunmamalı** (`grep`) → yedek var. *(SC-004/005)*
3. **Otomatik kilit (US3)**: Kasa açık → bekleme süresini 2 s'ye ayarla → hareketsiz kal → kasa
   ≤ 5 s içinde kilitlenmeli. *(SC-006)*
4. **OS kasası yok (US4)**: `secret-tool` yokmuş gibi davran (PATH'ten çıkar) → uygulama parolayla
   sorunsuz çalışmalı. *(SC-007)*
5. **Sıfırlama (US5)**: Parolayı "kaybet" → sıfırla (onay ifadesi) → boş kasa kurulmalı → varsa
   düz metin yedekten geri yükleme çalışmalı. *(SC-010)*

**Beklenen sonuç**: Beş senaryo da geçer; `anahtarlar.kasa.json` hiçbir testte düz metin sır
içermez; kilitliyken hiçbir uç veri döndürmez.

## Tehdit Modeli

**Kapsam İÇİ tehditler (bu özellik savunur)**:

| Tehdit | Vektör | Karşı önlem | FR |
|--------|--------|-------------|-----|
| Durağan veri hırsızlığı | Disk/yedek ele geçirme | AES-256-GCM + Argon2id (III) | FR-002/003 |
| Düz metin sızıntısı | Dosyada/logda/yanıtta açık sır | Maskeli yanıtlar, sunucu tarafı çözme, sırsız log | FR-007/008/023 |
| Zayıf parola kırma | Çevrimdışı sözlük saldırısı | Argon2id yavaşlatma, güçlü parola uyarısı | FR-002/006 |
| Kaba kuvvet (çevrimiçi) | Panelde deneme | Oran sınırı / artan gecikme | FR-006 |
| Kurcalama | Şifreli dosyada bit değişimi | GCM bütünlük etiketi | FR-004 |
| Açık bırakılan oturum | Kullanıcı uzaklaşır | Otomatik kilit + bellek sıfırlama | FR-012/013 |
| Pano sızıntısı | Kopyalanan anahtar panoda kalır | Pano temizleme | FR-014 |
| İzinsiz dosya okuma (diğer yerel kullanıcı) | Geniş izinler | 600/700 + atomik yazım | FR-022 |
| Ağ üzerinden erişim | LAN'a açık servis | Yalnız loopback | FR-021 |

**Kapsam DIŞI tehditler (açıkça kabul edilir)**:

- Root/superuser erişimi veya `ptrace`/bellek dökümü (kasa açıkken).
- Keylogger, ele geçirilmiş OS, kötü amaçlı süreç.
- Kripto kütüphanesinin tedarik zinciri (bağımlılık denetimi genel proje sorumluluğu).
- Donanım saldırıları (cold-boot, DMA).
- Kullanıcının parolayı başka yerde açıkça yazması (kullanıcı sorumluluğu).

## Test Planı (özet)

| Katman | Kapsam | Örnek testler | FR / SC |
|--------|--------|---------------|---------|
| Birim (`test_kasa.py`) | KDF determinizmi, AES-GCM gidiş-dönüş, kurcalama tespiti, boş/yanlış parola | aynı parola+salt → aynı KEK; kurcalanmış kasa çözülmez | FR-002/003/004, SC-003 |
| Uç (`test_kilit_api.py`) | kur/aç/kilitle uçları, 423 davranışı, hız sınırı | kilitliyken `/api/hizmetler` → 423; 5 yanlış deneme → gecikme artar | FR-005/006/019, SC-003/008 |
| Göç (`test_goc.py`) | düz metin → şifreli, kayıt koruma, geri dönüş | N kayıt göç sonrası N; hata enjeksiyonunda yedek korunur | FR-009/010/011, SC-004/010 |
| OS kasası (`test_os_kasasi.py`) | secret-tool var/yok/hata | yokken uygulama çalışır; etkinleştir/devre dışı bırak | FR-015/016, SC-007 |
| Güvenlik (`test_guvenlik.py`) | düz metin tarama, sızıntı | `anahtarlar.kasa.json` içinde sır yok; hiçbir yanıt sır içermez | FR-007/008, SC-005/008 |
| Elle (quickstart) | 5 senaryo | bkz. Hızlı Doğrulama | SC-001…010 |

**Kapı**: Test planı ve tehdit modeli yazılmadan uygulamaya geçilmez (Anayasa VI, Kalite Kapısı 2).

## İzlenebilirlik (Gereksinim → Plan)

| Gereksinim | Plan bölümü / kararı |
|------------|----------------------|
| FR-001, FR-005 | Faz 1 uçları (`/api/kasa-kur`, `/api/kasa-ac`), `arayuz.html` kilit ekranı |
| FR-002, FR-009 | K-01, K-03, K-07 |
| FR-003, FR-004 | K-04, `kasa.py` (AES-GCM), test_kasa |
| FR-006 | Oturum tablosu (`yanlis_deneme`), uç hız sınırı |
| FR-007, FR-008 | Mevcut `maskele()`, sunucu tarafı çözme, sırsız log (FR-023) |
| FR-009, FR-010, FR-011 | K-07, `/api/goc` |
| FR-012, FR-013 | K-06, Oturum tablosu, `/api/kasa-kilitle` |
| FR-014 | Pano temizleme (arayuz + kilit) |
| FR-015, FR-016 | K-05, `/api/os-kasasi`, `os_kasasi_var()` |
| FR-017, FR-018 | `/api/kasa-sifirla`, `/api/kasa-geri-yukle` |
| FR-019, FR-020 | Uç kapısı (423), `/api/kasa-durum` |
| FR-021, FR-022 | Mevcut loopback + izin modeli korunur |
| FR-023 | Denetim kaydı (sırsız) |
| FR-024 | `keypaste-al` kilit kontrolü |

## Karmaşıklık Takibi (Complexity Tracking)

> Anayasa Uyumu'nda ihlal yok; tablo boş.

| İhlal | Neden Gerekli | Reddedilen Basit Alternatif |
|-------|---------------|-----------------------------|
| — (yok) | — | — |
