# 🔑 KeyPaste

**AI API anahtarlarını dosya düzenlemeden, tek ekrandan yönet.** Anahtarı yapıştır — hangi servis olduğunu kendisi bulur, doğrular, araçlarına bağlar.

> KeyPaste, geliştirici olmayanlar için tasarlanmış **yerel** bir anahtar kasasıdır.
> Bulut yok, hesap yok, takım kavramı yok: yalnız kendi bilgisayarında çalışır (`127.0.0.1`).

---

## Hızlı başlangıç

### 1. Kurulum (venv + bağımlılıklar)

```bash
git clone https://github.com/sonersimsek85-afk/keypaste.git
cd keypaste
python3 -m venv .venv
.venv/bin/python -m pip install fastapi uvicorn cryptography
```

### 2. Servisi başlatma

```bash
.venv/bin/python -m uvicorn sunucu:app --host 127.0.0.1 --port 8789
# Kurulu düzende (~/.local/share/keypaste altından): ./baslat.sh
```

Panel yalnız yerelde açılır: <http://127.0.0.1:8789>.

### 3. Kasa kurulumu ve ilk anahtarı kaydetme

Panelde ilk açılışta en az 8 karakterlik **master parola** belirleyip anahtarını hızlı ekle kutusundan kaydedebilirsin; terminalden aynı adımlar:

```bash
curl -sS -X POST http://127.0.0.1:8789/api/kasa/kur \
  -H "Content-Type: application/json" \
  -d '{"parola":"<master-parolan>","goc":true}'

curl -sS -X POST http://127.0.0.1:8789/api/hizli-ekle \
  -H "Content-Type: application/json" \
  -d '{"hizmet":"openai","deger":"<api-anahtarin>"}'
```

### 4. Anahtarı okuma (`keypaste-al`)

```bash
./keypaste-al --liste
./keypaste-al openai
./keypaste-al openai --alan api_key
```

`keypaste-al`, `127.0.0.1:8789` sunucusuna `~/.config/keypaste/arac.token` (`0600`) ile bağlanır.

### 5. Kasa kilidi ve parola notu

- Varsayılan hareketsizlik kilidi **10 dakikadır**; elle kilitlemek için paneli veya `POST /api/kasa/kilitle` ucunu kullan.
- Kasa kilitliyken `keypaste-al` ve veri uçları `423` (*kasa kilitli*) döner, sır döndürmez; açmak için panelden veya `POST /api/kasa/ac` ile master parolanı gir.
- Master parola hiçbir dosyada saklanmaz; kaybedilirse kayıtlar açılamaz (yalnız `SIFIRLA` onayıyla kasa sıfırlanabilir).

---

## Neden KeyPaste?

Piyasadaki araçlar ya kurumsal (Vault, Infisical, Doppler, Bitwarden Secrets Manager — takım/deploy
odaklı, CLI/SDK ağırlıklı), ya salt terminal (`pass`, `secretctl`), ya da işletim sistemi kasaları
(GNOME Keyring, Windows Credential Manager) ki bunlar anahtarı saklar ama **hiçbir rehberlik,
doğrulama veya otomatik bağlama** sunmaz.

KeyPaste'in farkı — dört şey, tek akışta:

| # | Özellik | Ne yapar |
|---|---------|----------|
| 1 | **Yapıştır, tanısın** | Anahtarın biçiminden servisi otomatik tanır (`sk-…` OpenAI, `sk-ant-…` Anthropic, `AIza…` Google, `gsk_…` Groq, `r8_…` Replicate…). Hiç seçim yapmazsın. |
| 2 | **Rehberli katalog** | Marka **veya model** adı yazarsın (`Kling 3.0`, `Sora`, `Veo`) → hangi servis üzerinden gittiğini bulup **doğrudan anahtar sayfası linkini** verir |
| 3 | **Ücretsiz doğrulama** | "Test et" servisin ücretsiz ucunu kullanır → anahtar geçerli mi öğrenirsin, **kredi harcamaz** |
| 4 | **Kendiliğinden bağlama** | Araçlar anahtarı `keypaste-al <hizmet>` ile okur; kopyala-yapıştır yok |
| 5 | **Şifreli kasa** (v0.3) | Master parola + Argon2id + AES-256-GCM; otomatik kilit, kurcalama tespiti, göç ve kurtarma yolu |

Ek olarak **`.env` taraması**: bilgisayarındaki mevcut anahtarları bulur ve kasaya taşır —
değerler tarayıcıya hiç gönderilmez, aktarım sunucu tarafında yapılır.

## Akış

```
Anahtarı yapıştır → otomatik tanındı → kaydet → Test et (ücretsiz) → araçlar kullanır
Bilgisayarımı tara → .env'lerdeki anahtarlar bulundu → seç → kasaya aktar
Marka/model ara → doğru hizmet kartı + anahtar sayfası linki + maliyet notu
```

## Şifreli kasa (v0.3) 🔐

Panel ilk açıldığında **master parola** belirlersin; kayıtlar bu paroladan türetilen anahtarla
şifrelenir ve diskte şifreli durur:

- **Argon2id** (bellek-yoğun KDF, parametreler ölçülerek seçildi: t=3, m=128 MB, p=4 ≈ 190 ms)
- **AES-256-GCM** + zarflı şifreleme: rastgele bir veri anahtarı (DEK) parola anahtarıyla sarmalanır —
  parola değiştirince tüm kayıtlar yeniden şifrelenmez
- **Kurcalama tespiti**: dosyada tek bit değişse kasa açılmaz (GCM etiketi)
- **Otomatik kilit**: hareketsizlikte (varsayılan 10 dk) kasa kendini kilitler, bellek içi anahtar sıfırlanır
- **Göç**: kasada düz metin kayıt varsa ilk kurulumda şifreli kasaya taşınır; öncesinde yedek alınır,
  düz metin dosya **otomatik silinmez**
- **Kurtarma**: parolayı unutursan panelden `SIFIRLA` yazarak sıfırlayabilirsin (kayıtlar silinir) veya
  göç yedeğinden geri yükleyebilirsin

Parolayı kaybedersen kayıtlar açılamaz — bu tasarım gereği. Parola hiçbir yerde saklanmaz.

> **Kararsız donanım notu:** Kasa yazıldıktan sonra **doğrulanır** ve açma işlemi birkaç kez denenir.
> Nedeni: bellek-yoğun KDF, arızalı RAM/zamanlamalarda ara sıra bozuk sonuç üretebiliyor; doğrulama
> bozuk bir kasayı sessizce bırakmak yerine hata verir (veri kaybı yok, tekrar denemek yeterli).
> Kendi makineni sınamak için: `kdf-kontrol`.

## Kurulum

**Tek dosya (önerilen, Python gerekmez)**

```bash
# Linux — Releases'ten indirip servise bağlar
curl -fsSL https://raw.githubusercontent.com/sonersimsek85-afk/keypaste/main/paket/kur.sh | bash

# Windows — Releases'ten keypaste.exe indir, çift tıkla (tarayıcıda panel açılır)
```

**Kaynaktan (geliştirme)**

```bash
git clone https://github.com/<kullanıcı>/keypaste.git
cd keypaste
./baslat.sh          # http://127.0.0.1:8789
```

**Kendi binary'ni derleme**

```bash
uv pip install pyinstaller fastapi "uvicorn[standard]" cryptography
python -m PyInstaller paket/keypaste.spec --noconfirm   # → dist/keypaste
```

> `.github/workflows/paket.yml` Linux + Windows binary'lerini derler; `git tag vX.Y.Z` ile
> Release'e de yükler.

## Kasa yedekleme ve yeni makine

Kasa dosyası AES-256-GCM ile şifreli olduğu için **özel (private) bir depoda** saklanabilir;
depoda düz metin sır bulunmaz. Araç token'ı (`~/.config/keypaste/arac.token`) asla yedeklenmez.

```bash
./kasa-yedek     # şifreli kasayı ~/Belgeler/keypaste-lilit deposuna commit + push
./kasa-gel       # yeni makinede: depoyu klonlar, kasayı yerine koyar, servisi yeniler
```

Yeni makinede tek gereken **master parolan** — panelden girince anahtarlar açılır.

## Araçlardan anahtar okuma

```bash
keypaste-al higgsfield                 # tüm alanlar
keypaste-al higgsfield --alan secret    # tek alan
keypaste-al openai --json              # JSON
keypaste-al --liste                    # kayıtlı hizmetler
```

> Kasa kilitliyken bu komut **"kasa kilitli"** hatası verir ve anahtar döndürmez — önce panelden
> master parolanı gir: <http://127.0.0.1:8789>

## Desteklenen servisler

Higgsfield (Kling / MiniMax H3 / Seedance / Genjutsu), OpenAI, Anthropic, Google AI (Gemini/Veo),
fal.ai, Replicate, ElevenLabs, Cartesia, Groq, OpenRouter, xAI (Grok), Mistral, Deepgram + serbest kayıt.

Yeni servis eklemek için `katalog.json` içine bir nesne ekle (ad, eşleşme sözcükleri, anahtar deseni,
alanlar, anahtar sayfası linki, ücretsiz doğrulama tanımı, maliyet notu) — **kod değişikliği gerekmez**.

## Güvenlik modeli

- Panel yalnız `127.0.0.1:8789` üzerinde dinler; ağa açılmaz.
- Depo (v0.3): `~/.config/keypaste/anahtarlar.kasa.json` — Argon2id + AES-256-GCM ile şifreli;
  dizin **700**, dosya **600**, atomik yazım. Düz metin `anahtarlar.json` yalnız göç öncesi bulunur.
- Anahtar değerleri **hiçbir HTTP yanıtında dönmez**; panelde maskeli gösterilir (`sk••••••cdef`).
- Değerleri okuyabilen tek uç `/api/al/<hizmet>`'tir: yalnız `127.0.0.1` + **600 izinli yerel token**
  (`~/.config/keypaste/arac.token`) ile çalışır ve **kasa kilitliyken 423** döner.
- Kasa kilitliyken tüm veri uçları 423 verir; parola denemeleri artan gecikmeyle sınırlanır.
- `.env` aktarımında değerler dosyadan sunucu tarafında okunur, tarayıcıya hiç gitmez.
- Günlüğe anahtar yazılmaz. Doğrulama çağrıları servisin ücretsiz uçlarına gider.
- Tarama yalnız ev dizininde, atlanan dizinlerle (`node_modules`, `.git`, `venv`, `.cache`…) ve
  boyut/dosya sınırıyla çalışır.

## Yol haritası

- **v0.1** — panel + katalog + model yönlendirme + ücretsiz doğrulama + `keypaste-al`
- **v0.2** (bu sürüm) — otomatik sağlayıcı tanıma + `.env` tarama/içe aktarma + KeyPaste adı
- **v0.3** (bu sürüm) — **şifreli kasa** (Argon2id + AES-256-GCM + zarflı şifreleme), master parola,
  panel kilit ekranı, otomatik kilit, düz metin→şifreli göç, kurtarma/sıfırlama, token'li yerel araç köprüsü
- **v0.4** — OS kasası ile parolasız açma (libsecret/DPAPI) + global kısayol + panodan anahtar yakalama + sistem tepsisi
- **v1.0** — OpenAI-uyumlu yerel proxy + anahtar rotasyonu, MCP sunucusu, şifreli yedek, Windows `.exe`, CI

## Lisans

MIT — bkz. [LICENSE](LICENSE)

---

### English (short)

**KeyPaste** is a local-first API key vault for people who are not developers: paste a key and it
detects the provider, gives you the exact key page, verifies it for free, imports keys already lying
around in `.env` files, and lets your tools read them via `keypaste-al`. Loopback-only, no cloud,
no account. MIT licensed.
