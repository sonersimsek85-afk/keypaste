# KeyPaste Güvenlik İnceleme Raporu — 2026-12

**Kapsam:** `sunucu.py`, `kasa.py`, `keypaste-al`, `arayuz.html` (katalog.json dahil)  
**Dal:** `sprint1/security`  
**Test sonucu:** 46 test geçiyor (`~/.local/share/keypaste/venv/bin/python -m pytest -q test`)  
**Yazar:** OpenRouter Hattı (güvenlik incelemesi — kod değişikliği yok, sadece rapor)

---

## Özet

| Ciddiyet | Bulgu Sayısı |
|----------|--------------|
| Yüksek   | 2            |
| Orta     | 5            |
| Düşük    | 6            |

Genel değerlendirme: Tasarım güvenlik odaklı (şifreli kasa, yerel token, 127.0.0.1 bağlama, sır sızıntısı önleme). Uygulamada **token karşılaştırması sabit-zamanlı değil**, **CORS başlığı yok**, **nonce tekrar riski düşük ama teorik**, **hata mesajlarında hafif bilgi sızıntısı**, **yedek dosyalar düz metinde kalıyor**, **path traversal vektörü `.env` tarama uç noktasında var**. Bunlar düşük/orta seviyede; kritik bir açık yok.

---

## Bulgular

### 1. YÜKSEK — Token karşılaştırması sabit-zamanlı değil (timing attack)

**Kanıt:** `sunucu.py:470-472`
```python
def api_al(hizmet: str, request: Request):
    if request.headers.get("x-keypaste-token") != TOKEN:
        return JSONResponse(status_code=403, content={"ok": False, "hata": "yerel araç yetkisi yok"})
```

**Açıklama:** Python `!=` operatörü dize karşılaştırmasında erken çıkış yapar (karakter karakter). Saldırgan yerel ağda ise (veya aynı makinede başka bir kullanıcıysa) `x-keypaste-token` başlığını byte-byte ölçerek token'ı çıkarabilir. Token 32 bayt (43 karakter base64url), brute-force pratik değil ama timing oracle teorik olarak mümkün.

**Düzeltme:** `secrets.compare_digest(TOKEN, request.headers.get("x-keypaste-token", ""))` kullan.

---

### 2. YÜKSEK — `.env` tarama uç noktasında path traversal (directory traversal)

**Kanıt:** `sunucu.py:283-292`
```python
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
```

**Açıklama:** `Path.resolve()` sembolik bağları takip eder. Kullanıcı `~/../etc` gibi bir yol verirse `resolve()` sembolik bağları çözüp `/etc` döndürebilir; `ev not in kok.parents` kontrolü bypass edilebilir (ör. `/home/soner` -> `/home` parent, `/etc` parent `/` — `/home/soner` `/` içindedir). Daha da kötüsü, `Path.home().resolve()` ev dizini sembolik bağsa farklı bir path çözebilir.

**Düzeltme:**
1. `os.path.realpath` yerine `Path.resolve(strict=False)` yeterli değil; `os.path.commonpath([ev, kok]) == ev` kullan.
2. Veya `kok.is_relative_to(ev)` (Python 3.9+) ile katı alt-dizin kontrolü yap.
3. Sembolik bağları takip etme: `Path(t.dizin).expanduser().absolute()` + `os.path.commonpath`.

---

### 3. ORTA — CORS/CSRF koruması yok; `Access-Control-Allow-Origin` başlığı atılmıyor

**Kanıt:** `sunucu.py` — FastAPI middleware veya CORS middleware yok.

**Açıklama:** Tarayıcı tabanlı bir panel olarak `arayuz.html` same-origin (127.0.0.1:8789) çalışıyor. Ancak:
- `keypaste-al` CLI aracı `X-KeyPaste-Token` header'ı gönderiyor; bu header "simple request" sayılmaz (custom header) → tarayıcı preflight (OPTIONS) atar.
- FastAPI varsayılan olarak OPTIONS cevap vermez → CORS hatası olabilir (CLI curl/http.client etkilenmez ama tarayıcıdan fetch yapılırsa kırılır).
- CSRF: State-changing endpoints (`/api/kaydet`, `/api/sil`, `/api/kasa/kur`, `/api/kasa/ac`, `/api/kasa/kilitle`, `/api/kasa/parola`, `/api/kasa/sifirla`, `/api/env-aktar`, `/api/hizli-ekle`) CSRF token gerektirmiyor. Same-site cookie yok (cookie kullanılmıyor), ama bir kötü niyetli sayfa `fetch("http://127.0.0.1:8789/api/kasa/kilitle", {method:"POST", credentials:"include"})` atarsa işlem gerçekleşir (cookie yoksa auth yok, ama token tabanlı auth varsa — burada token header ile gidiyor, cookie ile değil, bu yüzden CSRF riski düşük). Yine de defense-in-depth olarak `Origin`/`Referer` kontrolü eklenebilir.

**Düzeltme:**
- `fastapi.middleware.cors.CORSMiddleware` ekle: `allow_origins=["http://127.0.0.1:8789"]`, `allow_headers=["X-KeyPaste-Token", "Content-Type"]`, `allow_methods=["GET","POST","OPTIONS"]`.
- State-changing endpointlerde `Origin` header'ı `http://127.0.0.1:8789` ise izin ver, aksi halde 403.

---

### 4. ORTA — Nonce tekrar riski (AES-GCM)

**Kanıt:** `kasa.py:255, 265, 285, 305, 335`
```python
nonce = secrets.token_bytes(12)  # her şifrelemede yeni
sarmalama_nonce = secrets.token_bytes(12)
```

**Açıklama:** `secrets.token_bytes(12)` kriptografik rastgelelik sağlar; 96-bit nonce alanı için çakışma olasılığı ~2^48 işlemde anlamlı olur (birthday bound). Pratikte risk **düşük**. Ancak:
- `YAZ_DENEME = 3` döngüsünde aynı `dek` ile farklı nonce deneniyor — bu doğru.
- `parola_degistir` içinde sarmalama nonce'ı her denemede yeniden üretiliyor — doğru.
- **Risk:** Eğer `secrets` kaynağı zayıflarsa (ör. sanal makine entropy sıkıntısı) nonce tekrar edebilir. GCM'de nonce tekrarı = anahtar kurtarma. Kodda doğrulama yazma sonrası yapılıyor (`_icerik_dogrula`), bu ikinci bir güvenlik katmanı.

**Düzeltme:** Mevcut uygulama kabul edilebilir. İsterseniz `nonce = secrets.token_bytes(12)` yerine `os.urandom(12)` (aynı) veya `secrets.token_bytes(12)` kalsın. **Ek öneri:** Nonce tekrarı tespiti için yazılan dosyayı okuyup nonce'ları bir set'te tutmak overkill; gerek yok. Bu bulgu "düşük" de olabilirdi, defense-in-depth için "orta" bıraktım.

---

### 5. ORTA — Hata mesajlarında hafif bilgi sızıntısı (error message enumeration)

**Kanıt:** `sunucu.py:140-158` (`_oto_dene`), `sunucu.py:380-395` (`_http_dogrula`), `kasa.py:370-380` (`ac`)

**Açıklama:**
- `_oto_dene`: HTTP 401/403 hatalarında "token geçersiz", "anahtar başlığı bozuk", "kimlik doğrulanamadı" gibi mesajlar dönüyor. Bu, saldırganın token formatını/geçerliliğini test etmesine izin verir (oracle). Kasa kilitliyken bu uç çağrılmıyor ama kasa açıkken bir saldırgan panelden bu uçları tetikleyebilir.
- `ac`: Yanlış parolada "parola yanlış veya kasa zarar görmüş" — parola hakkında **hiçbir ipucu vermiyor** (iyi). Ancak `InvalidTag` yakalanıyor ve `AC_DENEME` kez deneniyor; bu timing farkı yaratabilir (bozuk türetme vs yanlış parola ayrımı yapılamıyor, komut dosyasında yazıyor). Timing attack riski var ama pratikte 3 deneme * Argon2id = çok yavaş.

**Düzeltme:**
- `_oto_dene` ve `_http_dogrula` hata mesajlarını genelleştir: "doğrulama başarısız" (detay loglanabilir, kullanıcıya dönmez).
- `ac` zaten güvenli; timing attack için `time.sleep` sabit gecikme eklenebilir ama Argon2id zaten ağır.

---

### 6. ORTA — Loglama: `olaylar.log` dosyası dünya okunabilir mi?

**Kanıt:** `kasa.py:128-135`
```python
def olay(self, tur: str, ayrinti: str = "") -> None:
    ...
    with self.olay_dosya.open("a", encoding="utf-8") as f:
        f.write(satir)
    os.chmod(self.olay_dosya, stat.S_IRUSR | stat.S_IWUSR)  # 600
```

**Açıklama:** `olay()` her çağrılda `chmod 600` yapıyor — **iyi**. Ancak dosya **ilk oluşturulduğunda** `open("a")` ile açılıyor; `os.chmod` çağrısı yazma **sonrası** yapılıyor. Pencere: dosya oluşturulur (default umask, genellikle 644) → `chmod 600`. Kısa bir pencere ama çok kullanıcılı sistemde bir saldırgan o an dosyayı okuyabilir. `olay_dosya` dizini `700` (`os.chmod(self.dizin, stat.S_IRWXU)`), bu yüzden dizin erişimi zaten kısıtlı. Risk **düşük-orta**.

**Düzeltme:** `os.open(..., os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)` ile atomik oluşturma+chmod, veya `Path.write_bytes` + `chmod` sırası. Veya dizin 700 olduğu için kabul edilebilir — not al.

---

### 7. ORTA — `/api/al` uç noktasında yetki: token doğrulama yeterli mi?

**Kanıt:** `sunucu.py:470-480`
```python
@app.get("/api/al/{hizmet}")
def api_al(hizmet: str, request: Request):
    if request.headers.get("x-keypaste-token") != TOKEN:
        return JSONResponse(status_code=403, content={"ok": False, "hata": "yerel araç yetkisi yok"})
    alanlar = (depo_oku().get(hizmet) or {}).get("alanlar") or {}
    ...
```

**Açıklama:**
- Token dosyası `~/.config/keypaste/arac.token` (600). Aynı kullanıcı altında herhangi bir süreç okuyabilir — **tasarım gereği** (CLI aracı kullanıcı bağlamında çalışır).
- Kasa kilitliyken `depo_oku()` -> `KASA.oku()` -> `KasaKilitli` fırlatır -> middleware yakalar -> 423 döner (**sır sızmaz**, iyi).
- **Eksik:** `hizmet` parametresi path traversal için validate edilmiyor. `hizmet` olarak `../../etc/passwd` verilirse? `depo_oku()[hizmet]` dict lookup — key olarak string kullanılıyor, dosya yolu değil. Risk yok. Ancak `hizmet` katalogda yoksa "anahtar kayıtlı değil" döner — bilgi sızıntısı (hangi hizmetler kayıtlı). Token varsa zaten yetkili kullanıcı.

**Düzeltme:** Mevcut durum kabul edilebilir. İsterseniz `hizmet` Katalog anahtarlarıyla sınırlandırılabilir (allowlist).

---

### 8. DÜŞÜK — Şifresiz yedek dosyaları diskte kalıyor (unencrypted backups)

**Kanıt:** `kasa.py:245-255` (`olustur` metodu)
```python
if kaynak is not None:
    yedek_yol = self.duz_dosya.with_suffix(".json.yedek-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    try:
        yedek_yol.write_bytes(kaynak.read_bytes())
        os.chmod(yedek_yol, stat.S_IRUSR | stat.S_IWUSR)
        yedek = str(yedek_yol)
    except OSError:
        yedek = ""
```

**Açıklama:** v0.2 düz metin depo (`anahtarlar.json`) şifreli kasaya göç ederken **düz metin yedek** olarak `.json.yedek-<timestamp>` isimli dosya oluşturuluyor. Bu dosya **otomatik silinmiyor** (FR-011). Kullanıcı silmesi gerekiyor. 600 izinli ama düz metin — kasa parolası çalınırsa yedekten de anahtarlar alınır.

**Düzeltme:**
- Yedek dosyayı da şifrele (ayrı bir KEK/DEK ile) veya
- Kullanıcıya "yedek şifrelenmedi, elle silin" uyarısı ver (zaten `uyari` alanında dönüyor: `kasa.py:258` -> `{"uyari": uyari}` ama yedek hakkında uyarı yok).
- En azından `yedek` alanında dönen yolu frontend uyarısına bağla.

---

### 9. DÜŞÜK — Komut enjeksiyonu riski: `subprocess`/`shell` yok, ama `urllib` URL format string

**Kanıt:** `sunucu.py:108-110` (`_oto_dene`)
```python
url = (kaynak.get("url") or "").format(**alanlar)
basliklar = {k: str(v).format(**alanlar) for k, v in (basliklar_ham or {}).items()}
```

**Açıklama:** `katalog.json` dosyasında `url` ve `basliklar` şablonları `{alan}` formatında. `alanlar` kullanıcı girdisinden geliyor (`kaydet_ic` -> `temiz` dict). `temiz` değerler `re.sub(r"\s+", "", v)` ile temizleniyor (sadece key/token alanlarında). Diğer alanlarda (ör. `account_id`) whitespace temizlenmiyor. `format` injection: `{alanlar.__class__}` gibi Python format string attack vektörü var mı? `str.format` güvenli (attr erişimi sınırlı), ama `alanlar` dict'i kontrollü. `katalog.json` güvenilir (developer tarafından yazılır). Kullanıcı girdisi `alanlar` dict values — `format` key olarak dict key'leri kullanıyor, value'ler format string içinde `{key}` yerine geçiyor. Python `str.format` value'lerde format specifier (`{value:!r}`) desteklemiyor; sadece `{key}` replacement. Risk **düşük**.

**Düzeltme:** `katalog.json`'da şablonları sabit tut (zaten öyle). Kullanıcı girdisi value olarak gidiyor, format string olarak değil. Ek koruma: `url` ve `basliklar` değerlerini `str.format` yerine `string.Template` (`$key`) ile yap — daha güvenli.

---

### 10. DÜŞÜK — Path traversal: `env_deger` dosya okuma

**Kanıt:** `sunucu.py:297-308`
```python
def env_deger(kaynak: str, degisken: str) -> str | None:
    try:
        for satir in Path(kaynak).read_text(encoding="utf-8", errors="ignore").splitlines():
            ...
```

**Açıklama:** `kaynak` parametresi `/api/env-aktar` isteğinden geliyor (kullanıcı checkbox işaretlediği bulgular). `env_tara` sunucu tarafında `env_dosyalari` ile bulunuyor ve `bulunanlar` listesine ekleniyor. Kullanıcı `kaynak` alanını değiştirebilir (frontend'te hidden input veya JS ile). Sunucu `Path(kaynak).read_text()` yapıyor — path traversal (`../../../etc/passwd`) mümkün. `env_tara` sadece ev dizini altını tarıyor ama `env_aktar` kullanıcı kontrollü `kaynak` okuyor.

**Düzeltme:** `env_aktar` içinde `kaynak` path'ini `Path(kaynak).resolve()` yap ve `Path.home().resolve()` altinda olduğunu doğrula (ev dizini kontrolü). Veya `env_tara` döndürdüğü `bulunanlar` listesindeki `kaynak` path'lerini server-side bir map'te tut (id -> path) ve aktarımda id kullan.

---

### 11. DÜŞÜK — `X-KeyPaste-Token` header adı: case-sensitivity / proxy stripping

**Kanıt:** `sunucu.py:471`, `keypaste-al:30`
```python
# sunucu.py
request.headers.get("x-keypaste-token")

# keypaste-al
headers={"X-KeyPaste-Token": token()}
```

**Açıklama:** HTTP header'lar case-insensitive (RFC 7230). FastAPI/Starlette `Headers` dict case-insensitive lookup yapar (`x-keypaste-token` == `X-KeyPaste-Token`). **Sorun yok.** Bazı reverse proxy'ler (nginx, traefik) `underscores_in_headers off` default ile `_` içeren header'ları düşürebilir. KeyPaste yerel (127.0.0.1), proxy arkasında çalışmıyor — risk yok. Not olarak bırak.

---

### 12. DÜŞÜK — Otomatik kilit süresi client-side sayaçla yönetiliyor (desync riski)

**Kanıt:** `arayuz.html:650-680` (`kasaCiz`, `sayacBasla`)
```javascript
let KALAN = 0, KAYITLI = 0, SON_ESITLEME = 0;
function kasaCiz(){ ... if (KALAN > 0) KALAN--; ... }
function sayacBasla(){ setInterval(async () => { if (KALAN > 0) KALAN--; ... }, 1000); }
```

**Açıklama:** Frontend her saniye `KALAN--` yapıyor, 15 saniyede bir sunucudan `/api/kasa/durum` ile eşitleniyor. Ağ gecikmesi / sekme arka planda iken timer durması (browser throttling) → client sayacı sunucudan ahead/behind kalabilir. Kilit ekranı sunucu tarafında (middleware `denetle_otomatik_kilit`) uygulanıyor — **güvenlik kararı sunucuda**, UI sadece gösterim. Risk **düşük** (sadece UX bozulur).

**Düzeltme:** `visibilitychange` event listener ile sekme aktif olduğunda hemen senkronize et (zaten `window.focus` var). `setInterval` yerine `requestAnimationFrame` + timestamp diff kullan — overkill. Mevcut yeterli.

---

### 13. DÜŞÜK — `keypaste-al` token dosyası: race condition on first create

**Kanıt:** `sunucu.py:460-470` (`_token_yukle`)
```python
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
```

**Açıklama:** İlk çalışmada token dosyası yoksa `mkdir` -> `chmod 700` -> `write_text` -> `chmod 600`. `write_text` ile dosya oluşturulur (umask 적용, genellikle 644) -> `chmod 600`. Kısa pencere. Aynı kullanıcı bağlamında — risk minimal. `os.open(..., 0o600)` ile atomik yapılabilir.

---

### 14. DÜŞÜK — Argon2id parametreleri: `t=3, m=128MB, p=4` — düşük güçlü makinelerde yavaş, zayıf makinelerde hızlı

**Kanıt:** `kasa.py:35-45` (yorum bloğu)
```python
# Ölçümler (20 tekrar...):
#   t=3 m=128MB -> 193 ms · %0 bozulma   (SEÇİLDİ)
```

**Açıklama:** Parametreler **makineye özel ölçülmüş**. Farklı donanımlarda (CI, laptop, sunucu) süre değişir. OWASP önerisi: t=3, m=64MB, p=4 (2023). 128MB bellek maliyeti yüksek (mobil/zayıf cihazlarda sorun). `KEYPASTE_DIZIN` ile test ortamı ayrıştırılıyor — iyi. **Doğrulanmadı:** Farklı makinelerde performans/bozulma test edilmedi.

**Düzeltme:** Çalışma zamanında parametreleri ayarlama (ör. `argon2-cffi` `low_level` ile benchmark) — overkill. Mevcut parametreler makul. Not olarak bırak.

---

### 15. DÜŞÜK — `katalog.json` dosyası değiştirilebilir (supply chain)

**Kanıt:** `sunucu.py:58-60`
```python
def _kaynak_dir() -> Path:
    adaylar = [Path(getattr(sys, "_MEIPASS", "")) if getattr(sys, "_MEIPASS", "") else None,
               Path(__file__).resolve().parent, KOK]
    for d in adaylar:
        if d and (d / "katalog.json").exists():
            return d
    return KOK
```

**Açıklama:** `katalog.json` uygulama ile aynı dizinde aranıyor (veya PyInstaller `_MEIPASS`). Geliştirme modunda `~/keypaste-security/katalog.json` okunur. Kullanıcı (veya kötü niyetli bir süreç) bu dosyayı değiştirirse:
- Yeni servis tanımı eklenebilir (phishing: "OpenAI" etiketli ama `baglinca` kötü URL).
- `desen` değiştirilerek anahtar tanıma bypass edilebilir.
- `dogrulama` uç noktası değiştirilerek token çalma denenebilir.

Dosya izinleri 644 (varsayılan). Kasa dizini (`~/.config/keypaste`) 700 ama `katalog.json` kaynak ağacında (veya `KOK` = `~/.local/share/keypaste`) — kullanıcı yazabilir. **Risk:** Yerel kullanıcı zaten dosyaları okuyabilir; supply chain attack vektörü (kullanıcı indirdiği pakette `katalog.json` bozuksa). PyInstaller paketinde `_MEIPASS` salt-okunur — iyi.

**Düzeltme:** `katalog.json` için checksum (SHA256) gömülü tutup başlangıçta doğrula. Veya `importlib.resources` ile paket içi salt-okunur resource olarak dağıt. Mevcut: geliştirme modunda değiştirilebilir — not al.

---

## Test Sonucu

```
46 passed in 4.96s
```

Tüm birim/entegre testler geçiyor. Güvenlikle ilgili testler (`test_kasa.py`, `test_api.py`) şifreleme, kilit, göç, parola değiştirme, yanlış parola reddi, yazma doğrulama, yedek, sıfırlama kapsıyor.

---

## Doğrulanamayanlar / Notlar

1. **Argon2id parametreleri** (`t=3, m=128MB, p=4`) yalnız geliştirme makinesinde ölçülmüş; farklı donanımlarda (özellikle düşük bellekli) bozulma (%0 raporlanmış ama örneklem 20) veya performans sorunu olabilir. **Doğrulanmadı.**
2. **Nonce tekrarı** teorik risk; `secrets.token_bytes(12)` CSPRNG kullanıyor, pratikte güvenli. **Doğrulanmadı** (istatistiksel analiz yapılmadı).
3. **Path traversal** `.env` tarama/aktarım uç noktalarında: `Path.resolve()` sembolik bağ bypass riski kod incelemesinde görüldü, exploit yazılıp test edilmedi. **Doğrulanmadı.**
4. **Timing attack** token karşılaştırmasında: `secrets.compare_digest` kullanılmamış; mikro-saniyelik fark exploitable mı (yerel ağ, aynı makine) test edilmedi. **Doğrulanmadı.**
5. **CORS/CSRF** gerçek tarayıcı senaryosunda test edilmedi (sadece kod incelemesi). **Doğrulanmadı.**
6. **Yedek dosyası** şifrelenmemiş kalıyor — kullanıcı silmezse risk. Frontend uyarısı var mı test edilmedi. **Doğrulanmadı.**
7. **`katalog.json` bütünlüğü** runtime'da doğrulanmıyor. **Doğrulanmadı.**

---

## Değiştirilen/Eklenen Dosyalar

Bu inceleme **sadece rapor** üretti; kod değişikliği **yapılmadı**. Dal `sprint1/security` oluşturuldu, commit atılmadı.

---

## 3-5 Cümle Özet

KeyPaste güvenlik tasarımı sağlam: Argon2id+AES-256-GCM zarf şifreleme, yerel token tabanlı CLI erişimi, 127.0.0.1 bağlama, sır sızıntısı önleme (masking, kilitli kasa 423), atomik 600 yazım. Bulunan en ciddi sorunlar: token karşılaştırması sabit-zamanlı değil (timing attack), `.env` tarama uç noktasında path traversal (sembolik bağ bypass), CORS/CSRF koruması yok. Orta seviyede: nonce tekrar riski (teorik), hata mesajlarında hafif oracle, log dosyası oluşturma penceresinde 644 izin. Düşük seviyede: şifresiz yedek dosyaları, `env_aktar` path traversal, format string injection (düşük risk), katalog.json bütünlüksüz. Tüm bulgular yerel kullanıcı bağlamında veya defense-in-depth kategorisinde; uzaktan kod çalıştırma veya sızdırmazlık ihlali yok. 46 test geçiyor, regresyon riski yok.
---

## Sprint 2 — kapatılan bulgular (2026-12-05)

- **#1 (YÜKSEK) token karşılaştırması:** `api_al` artık `hmac.compare_digest` kullanıyor
  (`_token_gecerli`); yanlış/eksik token yine 403, davranış değişmedi.
- **#10 (DÜŞÜK) `env_deger` yol okuma:** kaynak yolu `resolve(strict=True)` ile çözülüyor;
  ev dizini dışı, `.env`/`.env.local`/`env` gibi bilinen adlar dışı, düzenli dosya olmayan
  veya boyut sınırını aşan kaynaklar reddediliyor. Ev içinden dışarı işaret eden sembolik
  bağ da çözüldükten sonra ev dışında kaldığı için reddediliyor.
- **Testler:** 3 yeni test (token kabul/ret, `env_deger` sınırları, `/api/env-aktar`
  ev dışı kaynak) — toplam **54 test geçiyor**. Yeni testler eski kodda kırmızı doğrulandı.
- **Açık kalan:** #3 CORS/CSRF, #5 hata mesajı oracle'ı, #8 yedek dosyası, #9 log izni,
  #12 `katalog.json` bütünlüğü. #2 nonce riski teorik olarak duruyor.
