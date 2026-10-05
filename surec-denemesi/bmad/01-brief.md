# KeyPaste v0.3 — Ürün Brief'i: Şifreli Kasa (Encrypted Vault)

> Durum: Deneme/taslak (surec-denemesi) · Kapsam sürümü: v0.3 · Dil: TR (teknik terimler EN)
> Kaynak kod: `/home/soner/.local/share/keypaste/` · Depo: `/home/soner/Belgeler/keypaste/` · Panel: `http://127.0.0.1:8789`

## 1. Ne (Ne yapıyoruz)

v0.2'de KeyPaste anahtarları `~/.config/keypaste/anahtarlar.json` içinde **düz metin (plaintext)** saklıyor;
koruma yalnızca dizin izni (700) ve dosya izni (600). v0.3'te bu dosya, **master parola** ile açılan
**şifreli bir kasaya** dönüşür:

- Master parola → **Argon2id** ile anahtar türetme (key derivation, KDF)
- Veri → **AES-256-GCM** ile kimlik doğrulamalı şifreleme (AEAD)
- Kasa **kilitli/açık** durumuna sahiptir; kilitliyken panel ve API hiçbir anahtar değeri sunmaz
- Master parola, istenirse **OS kasasında** (Linux'ta libsecret / `secret-tool`) saklanır → isteğe bağlı otomatik açma
- Hareketsizlik sonrası **otomatik kilit**
- v0.2'nin düz metin anahtarları **kayıpsız göç** (migration) ile şifreli formata taşınır; geri dönüş yolu korunur

## 2. Neden (Problem)

Bugün diskten (veya buluta senkronlanan bir yedekten) `anahtarlar.json` okunabilen biri, kasadaki
tüm API anahtarlarını **düz metin** olarak ele geçirir. Kullanıcı profili "geliştirici olmayan, kod
yazmayan, bakımı ajanın yaptığı" bir kişi; yani tehdit, gelişmiş bir saldırgandan çok:

- Dizüstünün kaybolması/çalınması,
- Bir `.env`/yedek klasörünün yanlışlıkla paylaşılması veya bulut diske senkronlanması,
- Aynı makinede başka bir yerel kullanıcının `/home` dizinine erişmesi,
- Anahtarların bir yedek/USB üzerinde açıkta kalması.

Bunlar "at-rest" (duran veri) tehditleridir ve **şifreleme + master parola** ile büyük ölçüde kapatılır.
KeyPaste'in mevcut değer önerisi (yapıştır → tanı → ücretsiz doğrula → araçlara ver) değişmez; sadece
duran veri katmanı güvenli hâle gelir.

## 3. Kullanıcı

Tek persona: **Soner / "geliştirici olmayan yerel kullanıcı"**.
- Kod yazmaz; panelden ve `keypaste-al` CLI'ından kullanır.
- Birden çok AI servisinin anahtarını tek yerde tutar (Higgsfield, OpenAI, Anthropic, Google, Groq, fal, Replicate…).
- Köprüler (ComfyUI, `higgsfield-uret`) anahtarları `keypaste-al <hizmet>` ile okur.
- Güvenlik beklentisi: "laptopu kaybetsem anahtarlarım açıkta olmasın" + "her seferinde uzun bir parola yazmak zahmet olmasın".

## 4. Kapsam İçi (v0.3)

| # | Yetenek |
|---|---------|
| K1 | Kasa çekirdeği: Argon2id KDF + AES-256-GCM şifreleme/çözme + sürümlü dosya formatı |
| K2 | Panelde kilit/aç ekranı (master parola belirleme, açma, kilitleme) |
| K3 | Kilitliyken tüm anahtar uçları erişilemez (HTTP 423 Locked) |
| K4 | Yanlış parola davranışı: sabit/geciktirmeli hata, deneme sınırı, oraclesız mesaj |
| K5 | Hareketsizlik sonrası otomatik kilit (idle timeout) |
| K6 | OS kasası entegrasyonu (libsecret / `secret-tool`) ile isteğe bağlı otomatik açma |
| K7 | Düz metin → şifreli göç, kayıpsız, doğrulamalı, geri dönüş yollu |
| K8 | `keypaste-al` CLI'ının şifreli kasayı okuyabilmesi |
| K9 | Kurtarma/sıfırlama yolu (parola unutuldu) + net uyarı |
| K10 | Tehdit modeli, hata senaryoları ve test planı dokümantasyonu |

## 5. Kapsam Dışı (v0.3'te YOK)

- Bulut senkronizasyonu, hesap, çok kullanıcı/takım, uzaktan erişim (127.0.0.1-only kalır).
- Windows/macOS OS-kasası (DPAPI/Keychain) — v0.4+; arayüz soyut kalır ama uygulanmaz.
- Şifreli **yedek dışa aktarma** / `keypaste export` (v0.4).
- Panodan otomatik anahtar yakalama, global kısayol, sistem tepsisi (v0.4).
- Anahtar rotasyonu, OpenAI-uyumlu proxy, MCP sunucusu (v1.0).
- Donanım anahtarı / FIDO2 / passkey (değerlendirilebilir, kapsam dışı).
- Çoklu cihaz arasında parola paylaşımı.
- Kriptografik imza ile dosya bütünlüğü kanıtı (aynı-kullanıcı zaten dosyayı silebilir; AEAD yeterli).

## 6. Başarı Ölçütleri (v0.3 kabulü)

1. Disk üzerinde `~/.config/keypaste/` altında hiçbir dosyada okunabilir bir API anahtarı kalmaz (grep ile doğrulanabilir).
2. Doğru parola ile kasa < 1,5 sn'de açılır (CPU-only, tipik masaüstü).
3. Yanlış parola kasa verisine **hiçbir** erişim vermez; ayırt edilebilir bir "bozuk dosya" oracle'ı sızdırmaz.
4. v0.2'den v0.3'e göç, veri kaybı olmadan tamamlanır ve göç öncesi düz metin **yedeklenir** (geri dönüş mümkün).
5. Panel yeniden başlatıldığında kasa **kilitli** başlar; kilitliyken hiçbir uç anahtar döndürmez.
6. `keypaste-al <hizmet>` kilitli/açık durumda tutarlı davranır ve anahtarı yalnız yerelde çözer.
7. Otomatik kilit, tanımlı süre hareketsizlikten sonra kasayı kilitler ve bellekteki anahtarı temizler (best-effort).
8. Mevcut v0.2 özellikleri (tanıma, .env tarama/aktarma, doğrulama, maskeleme) regresyona uğramaz.

## 7. Varsayımlar (brief düzeyi)

- Tek kullanıcılı, tek makineli, Linux-first (Ubuntu/Zorin) kullanım.
- Sunucu ve CLI aynı işletim sistemi kullanıcısı altında çalışır (`~/.config/keypaste/` paylaşılır).
- Anahtar değeri hiçbir HTTP yanıtında tarayıcıya dönmez kuralı korunur (mevcut README sözü).
- GPU yok; Argon2id CPU'da çalışacak şekilde ayarlanır.
- `cryptography` (50.0.0) zaten kurulu; `argon2-cffi` **eklenecek** bir bağımlılıktır.
- `secret-tool` (libsecret-tools) kurulu olmayabilir → OS kasası **isteğe bağlı**dır, yokluğu engel değildir.

## 8. Riskler ve Azaltma

| Risk | Etki | Azaltma |
|------|------|---------|
| Master parolanın unutulması | Veri erişilemez | Açık uyarı + kontrollü sıfırlama; ileride kurtarma kiti (v0.4) |
| Python'da bellekten anahtar silmenin garanti olmaması | Açık oturumda bellek sızıntısı | Kısa açık süre, auto-lock, kopyaları minimize et (bytearray overwrite, best-effort) |
| Göç sırasında veri kaybı | Anahtarlar kaybolur | Doğrulamalı göç, yedek dosya, geçici dosya + atomik rename |
| Argon2id parametrelerinin kullanıcı makinesinde yavaş olması | Kötü UX | Kalibrasyon, header'da parametre saklama, t/m düşürme yolu |
| OS kasası yok/kilitli | Otomatik açma çalışmaz | Zarif geri düşüş: parola isteme |
| Aynı-kullanıcı malware / keylogger | Anahtar sızıntısı | Kapsam dışı kabul; tehdit modelinde açıkça belirtilir |

## 9. Açık Sorular

1. Otomatik kilitten sonra açık `.env` aktarma işlemleri ne olacak? (Öneri: kilit anında devam eden işler iptal.)
2. `keypaste-al` kilitliyken: hata mı dönsün, yoksa parola mı sorsun? (Öneri: önce çalışan sunucudan iste; yoksa parola sor.)
3. Idle timeout varsayılanı kaç dakika? (Öneri: 15 dk; ayarlanabilir.)
4. OS kasasında parola mı, yoksa sarmalanmış DEK mi saklanmalı? (Öneri: parola; DEK saklamak güvenlik kazandırmaz.)
