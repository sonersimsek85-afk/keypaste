# KeyPaste v0.3 — PRD (Ürün Gereksinim Belgesi): Şifreli Kasa

> İlgili belgeler: `01-brief.md` (ne/neden), `03-mimari.md` (teknik tasarım), `04-epik-hikayeler.md` (iş kalemleri)

## 1. Amaç ve Hedefler

**Amaç:** KeyPaste'in duran verisini (at-rest) master parola ile şifreleyerek, disk/yedek hırsızlığı
durumunda anahtarların açığa çıkmasını engellemek; bunu geliştirici olmayan kullanıcı için tek ekranda,
zahmetsiz bir akışla sunmak.

**Ölçülebilir hedefler (v0.3):**
- G1: `~/.config/keypaste/` altındaki hiçbir dosyada düz metin anahtar değeri bulunmaması (otomatik grep testi).
- G2: Kasa açma süresi < 1,5 sn (CPU-only, Argon2id varsayılan parametrelerle).
- G3: v0.2 deposundan göç: %100 kayıpsız, geri dönüşü mümkün.
- G4: Kilitli durumda hiçbir API/CLI yolu anahtar değeri döndürmemesi (negatif testlerle doğrulanır).
- G5: v0.2'nin tüm mevcut uçları ve akışları regresyonsuz çalışmaya devam etmesi.

## 2. Persona

- **P1 — Yerel kullanıcı (Soner):** Kod yazmaz. Panelden anahtar girer, `keypaste-al` ile araçlara verir.
  Master parolayı belirler, çoğu zaman kasa açıkken çalışır, otomatik kilit bekler.
- **P2 — Yerel köprü/araç (ComfyUI, `higgsfield-uret`):** Kullanıcının oturumunda `keypaste-al` çağırır.
  İnsan arayüzü yoktur; hızlı ve garantili çıktı bekler.

## 3. Kullanıcı Hikâyeleri ve Kabul Kriterleri

Kabul kriterleri Gherkin benzeri verilmiştir. Öncelikler: **M**=zorunlu (must), **S**=olmalı (should), **C**=olabilir (could).

### US-1 (M) — İlk kurulumda master parola belirleme
Bir kullanıcı olarak, kasanın şifrelenmesi için bir master parola belirlemek istiyorum.

Kabul kriterleri:
- **AC1:** Kasa yokken panel bir "kasa oluştur" ekranı gösterir; iki alan ister (parola + tekrar).
- **AC2:** Parola < 12 karakter ise uyarı verilir (bloklamaz ama "zayıf parola" onayı ister).
- **AC3:** İki alan eşleşmezse kayıt yapılmaz, hata gösterilir.
- **AC4:** Başarılı oluşturmada `~/.config/keypaste/kasa.json` yazılır; dizin 700, dosya 600.
- **AC5:** Oluşturma sonrası kasa **açık** durumdadır ve mevcut anahtarlar listelenebilir.
- **AC6:** Parola hiçbir yerde (günlük, HTTP yanıtı, dosya) düz metin saklanmaz.

### US-2 (M) — Mevcut düz metin anahtarların göçü
Bir kullanıcı olarak, v0.2'deki anahtarlarımı kaybetmeden şifreli kasaya taşımak istiyorum.

Kabul kriterleri:
- **AC1:** `anahtarlar.json` var + `kasa.json` yok ise panel "şifreli kasaya geç" sihirbazı gösterir.
- **AC2:** Kullanıcı parola belirler → sistem kasayı oluşturur → **çöz-ve-karşılaştır** ile doğrular → ancak sonra düz metni `yedek/anahtarlar.json.yedek-<zaman>` altına taşır.
- **AC3:** Göç sonrası `keypaste-al` tüm eski hizmetleri okuyabilir (kayıpsız).
- **AC4:** Herhangi bir adım başarısızsa düz metin dosyası **olduğu yerde kalır**; kısmi/yetim şifreli dosya bırakılmaz.
- **AC5:** Kullanıcıya "yedek nerede" bilgisi gösterilir ve yedek 600 izinli olur.

### US-3 (M) — Kasayı açma
Bir kullanıcı olarak, master parolamı girip kasama erişmek istiyorum.

Kabul kriterleri:
- **AC1:** Soğuk başlangıçta kasa **kilitli**dir; panel kilit ekranı gösterir.
- **AC2:** Doğru parola → kasa açılır, anahtarlar (maskeli) listelenir.
- **AC3:** Yanlış parola → hata mesajı, açılmaz; hiçbir kısmi veri gösterilmez.
- **AC4:** Açma süresi < 1,5 sn (G2).
- **AC5:** Açma denemesi günlüğe parola yazmaz.

### US-4 (M) — Yanlış parola / kaba kuvvet (brute-force) davranışı
Bir kullanıcı olarak, birinin parolamı deneyerek kırmasını zorlaştırmak istiyorum.

Kabul kriterleri:
- **AC1:** Ardışık yanlış denemelerde artan gecikme uygulanır (örn. 5 denemeden sonra 2 sn, 10'dan sonra 5 sn).
- **AC2:** Çok sayıda denemede kısa süreli kilit (örn. 15 deneme → 60 sn bekleme) devreye girer.
- **AC3:** Hata mesajı "parola yanlış" ile "dosya bozuk" arasında **ayırt edici bilgi sızdırmaz**.
- **AC4:** Deneme sayacı bellek içi tutulur; sunucu yeniden başlayınca sıfırlanır.
- **AC5:** Gecikme, doğru parolayı da kısmen etkiler ama doğru parola asla bloklanmaz (yalnız bekleme).

### US-5 (M) — Otomatik kilit (idle timeout)
Bir kullanıcı olarak, bilgisayardan uzaklaştığımda kasanın kendiliğinden kilitlenmesini istiyorum.

Kabul kriterleri:
- **AC1:** Varsayılan 15 dk hareketsizlikten sonra kasa kilitlenir (ayarlanabilir: 1–120 dk / kapalı).
- **AC2:** Her API çağrısı (panel veya CLI) "son etkinlik" zamanını günceller.
- **AC3:** Kilit anında bellekteki DEK/KEK temizlenir (best-effort) ve tüm uçlar 423 döndürür.
- **AC4:** Panel otomatik kilitlendiğinde kilit ekranına döner; açık formlardaki değerler tarayıcıdan temizlenir.
- **AC5:** Kullanıcı elle "Kilitle" düğmesiyle de kilitleyebilir.

### US-6 (S) — OS kasası ile otomatik açma
Bir kullanıcı olarak, istersem master parolayı tekrar yazmadan kasanın açılmasını istiyorum.

Kabul kriterleri:
- **AC1:** `secret-tool` varsa panel "bu cihazda otomatik aç" seçeneği sunar (varsayılan **kapalı**).
- **AC2:** Açıkken master parola libsecret'a `service=keypaste` etiketiyle yazılır.
- **AC3:** Sunucu başlangıcında keyring'de parola varsa ve kullanıcı izin verdiyse kasa otomatik açılır.
- **AC4:** Keyring yok/kilitli ise sistem çökmeden parola ekranına düşer.
- **AC5:** Otomatik açma kapatıldığında keyring kaydı silinir.

### US-7 (M) — Kilitliyken anahtar sızdırmama
Bir kullanıcı olarak, kasa kilitliyken hiçbir yolun anahtar değeri vermediğinden emin olmak istiyorum.

Kabul kriterleri:
- **AC1:** Kilitliyken `/api/hizmetler`, `/api/durum`, `/api/dene`, `/api/kaydet`, `/api/sil`, `/api/env-*` uçları ya 423 döner ya da yalnız "kilitli" bilgisi içerir.
- **AC2:** Hiçbir yanıt gövdesinde maskeleme dışı anahtar parçası bulunmaz.
- **AC3:** `/` (panel) kilit ekranını döner; kart listesi oluşturulmaz.
- **AC4:** Kilitliyken `keypaste-al <hizmet>` değer basmaz (hata/parola ister).

### US-8 (M) — Parola değiştirme
Bir kullanıcı olarak, master parolamı değiştirmek istiyorum; veriler yeniden şifrelenmesin.

Kabul kriterleri:
- **AC1:** Panelden eski + yeni parola girilir.
- **AC2:** Eski parola doğrulanır; yanlışsa değişmez.
- **AC3:** Yalnız sarmalanmış anahtar (wrapped DEK) yeniden yazılır; veri şifreli metni aynı kalır (kanıtlanabilir).
- **AC4:** Değişiklik atomik yazılır; başarısızlıkta eski parola geçerli kalır.
- **AC5:** Yeni parola ile açılır, eski parola ile açılmaz.

### US-9 (M) — Kurtarma/sıfırlama (parola unutuldu)
Bir kullanıcı olarak, parolamı unuttuğumda ne olacağını bilmek ve güvenli sıfırlayabilmek istiyorum.

Kabul kriterleri:
- **AC1:** "Parolamı unuttum" akışı, **verinin kurtarılamayacağını** açıkça ve onay isteyerek söyler.
- **AC2:** Sıfırlama, şifreli dosyayı `yedek/kasa.json.birincil-kayip-<zaman>` olarak saklar ve yeni boş kasa kurar.
- **AC3:** Sıfırlama, mevcut düz metin yedeği varsa ona **dokunmaz** (kullanıcı isterse geri dönebilir).
- **AC4:** Sıfırlama iki kez onay ister (yazılı "SIFIRLA" ifadesi).

### US-10 (S) — Kişisel .env tarama göçü etkilemez
Bir kullanıcı olarak, şifreli kasaya geçtikten sonra `.env` tarama/aktarma özelliğinin çalışmaya devam etmesini istiyorum.

Kabul kriterleri:
- **AC1:** Tarama (bulgu, maskeleme) kilitliyken çalışmaz (US-7); açıkken aynen v0.2 gibi çalışır.
- **AC2:** Aktarma, değerleri sunucu tarafında okuyup şifreli kasaya yazar; değer tarayıcıya gitmez.

## 4. Fonksiyonel Gereksinimler (FR)

| Kod | Gereksinim | Öncelik |
|-----|------------|---------|
| FR-1 | Argon2id ile master paroladan 32 baytlık anahtar türetme (parametreler dosya header'ında) | M |
| FR-2 | AES-256-GCM ile veri şifreleme; zarf (envelope) modeli: rastgele DEK, KEK ile sarmalı | M |
| FR-3 | Sürümlü kasa dosyası formatı (`surum`, `kdf`, `sifreleme` bölümleri) | M |
| FR-4 | Atomik yazım (geçici dosya + fsync + rename), 600 izin | M |
| FR-5 | Kasa kilit/aç durum makinesi; kilitliyken uçlar 423 döner | M |
| FR-6 | Master parola belirleme ve değiştirme uçları | M |
| FR-7 | Düz metin tespiti + göç uçları (oluştur, doğrula, yedekle) | M |
| FR-8 | Yanlış parola deneme sayacı + artan gecikme | M |
| FR-9 | Hareketsizlik zamanlayıcısı + otomatik kilit | M |
| FR-10 | libsecret entegrasyonu (algılama, yaz, oku, sil) | S |
| FR-11 | `keypaste-al` şifreli kasa okuma (sunucu öncelikli, parola fallback) | M |
| FR-12 | Kasa sıfırlama akışı | M |
| FR-13 | Mevcut uçların (hizmetler/ara/dene/kaydet/sil/env) şifreli depoyla çalışması | M |

## 5. Fonksiyonel Olmayan Gereksinimler (NFR)

| Kod | Kategori | Gereksinim |
|-----|----------|------------|
| NFR-1 | Güvenlik | KDF çıktısı ve düz anahtarlar günlüğe/HTTP yanıtına/diske asla yazılmaz |
| NFR-2 | Güvenlik | Şifreleme anahtarları yalnız bellek içi tutulur; kilit anında temizlenir (best-effort) |
| NFR-3 | Güvenlik | Panel yalnız `127.0.0.1:8789`; kasa başına kimlik gerektiren uçlar aynı origin ile sınırlı |
| NFR-4 | Performans | Açma < 1,5 sn; anahtar listesi < 200 ms; kaydetme < 300 ms (CPU-only) |
| NFR-5 | Dayanıklılık | Bozuk/kesik yazma kasayı bozmaz; atomik yazım geri alınabilir |
| NFR-6 | Taşınabilirlik | Python 3.12, Linux-first; OS kasası yoksa çekirdek özellikler çalışır |
| NFR-7 | Geri uyumluluk | v0.2 uçları ve `keypaste-al` imzası korunur |
| NFR-8 | Bakım | Kripto mantığı tek modülde (`kasa.py`) toplanır; sunucu/arayüz ince kalır |
| NFR-9 | Test edilebilirlik | Çekirdek modül arayüzden bağımsız test edilebilir; negatif testler dahil |
| NFR-10 | Kullanılabilirlik | Panel Türkçe; klavye ile gezilebilir; parola alanı `autocomplete="new-password"` |
| NFR-11 | Uyum | MIT lisansı korunur; yeni bağımlılıklar (`argon2-cffi`) MIT/Apache uyumlu |

## 6. Kapsam Dışı (v0.3)

Bulut/hesap/uzaktan erişim · Windows/macOS OS kasası · şifreli dışa aktarma/yedek arşivi ·
panodan yakalama, global kısayol, sistem tepsisi · proxy, rotasyon, MCP · donanım anahtarı/FIDO2 ·
imza tabanlı bütünlük kanıtı · çoklu cihaz senkronizasyonu.

## 7. Bağımlılıklar

- Python paketleri: `cryptography` (kurulu, 50.0.0), `argon2-cffi` (eklenecek), mevcut `fastapi`/`uvicorn`/`pydantic`.
- Sistem: opsiyonel `libsecret-tools` (`secret-tool`); yoksa OS-kasası özellikleri devre dışı.
- Mevcut v0.2 deposu: `~/.config/keypaste/anahtarlar.json` (göç girdisi).
- Köprüler: `keypaste-al` (imza korunacak), `higgsfield-uret` (değişmeyecek).

## 8. Açık Sorular

- Bakınız `01-brief.md §9` — idle varsayılanı, CLI kilit davranışı, keyring içeriği.

## 9. Sürümleme Notu

- v0.3 tamamlanınca: `sunucu.py` `SURUM = "0.3.0"`, README yol haritası işaretlenir, ROADMAP güncellenir.
- Kasa dosyası format sürümü bağımsız ilerler (`kasa.json` içindeki `surum` alanı).
