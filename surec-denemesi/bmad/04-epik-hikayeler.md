# KeyPaste v0.3 — Epikler ve Hikâyeler

> Her hikâye: kabul kriterli, bağımlılıklı, tahminli. Tahminler "ideal gün / aktif geliştirme" (tek ajan + Soner onayı).
> Sıra: bağımlılık sırasına göre. İlk geliştirilecek hikâye: **E1-S1** (planı `05-ilk-hikaye-plani.md`).

## Epik Özeti

| Epik | Başlık | Hikâyeler | Öncelik |
|------|--------|-----------|---------|
| E1 | Şifreli kasa çekirdeği (crypto engine) | E1-S1 … E1-S4 | M |
| E2 | Panel kilit/aç UX ve oturum | E2-S1 … E2-S4 | M |
| E3 | OS kasası (libsecret) entegrasyonu | E3-S1 … E3-S3 | S |
| E4 | Göç ve geri dönüş | E4-S1 … E4-S3 | M |
| E5 | Kurtarma/sıfırlama ve dokümantasyon | E5-S1 … E5-S3 | M |

---

## E1 — Şifreli Kasa Çekirdeği

**Hedef:** Sunucudan ve arayüzden bağımsız, test edilebilir kripto modülü (`kasa.py`).

### E1-S1 (M) — `kasa.py`: KDF + AES-256-GCM + dosya formatı + atomik yazım
**Hikâye:** Bir geliştirici olarak, veriyi güvenle şifreleyip açabilen ve diske atomik yazan bir çekirdek
modüle sahip olmak istiyorum; böylece üst katmanlar kripto ayrıntısı bilmeden onu kullanır.

**Kabul kriterleri:**
- **AC1:** `turet(parola, tuz, params=None) -> bytes(32)` Argon2id ile deterministik çıktı verir.
- **AC2:** `kasa_olustur(parola, veri) -> zarf` bir zarf üretir; `kasa_ac(parola, zarf) -> veri` onu geri çözer (roundtrip).
- **AC3:** Yanlış parola `ParolaHatasi` fırlatır; hiçbir kısmi veri dönmez.
- **AC4:** `sifreli` alanı (veya nonce/tag) tek bit değişirse çözme `ParolaHatasi`/`KasaBozuk` verir (AEAD doğrulaması).
- **AC5:** `kasa_yaz(yol, zarf)` atomik yazar (geçici → fsync → chmod 600 → rename); yazma sırasında hata olursa hedef dosya bozulmaz.
- **AC6:** Format `03-mimari.md §3` ile birebir; `surum=1`, `kdf`, `sifreleme` alanları zorunlu ve şema doğrulanır.
- **AC7:** Veri biçimi v0.2 ile aynı (`{hizmet:{alanlar,guncelleme}}`) ve Unicode (Türkçe) anahtarları korur.
- **AC8:** Testler yeşil (roundtrip, yanlış parola, tampering, atomic yazım, unicode, format şeması).

**Bağımlılık:** Yok (ilk hikâye) · **Tahmin:** 1–1,5 gün

### E1-S2 (M) — Parola değiştirme (DEK rewrap) ve DEK rotasyonu
**Hikâye:** Kullanıcı olarak master parolamı değiştirmek istiyorum; tüm veri yeniden şifrelenmesin.

**Kabul kriterleri:**
- **AC1:** `parola_degistir(zarf, eski, yeni) -> zarf2` eski parolayı doğrular; yanlışsa değişmez.
- **AC2:** `zarf2.sifreleme.veri.sifreli == zarf.sifreleme.veri.sifreli` (veri bloğu bit-birebir aynı kalır).
- **AC3:** `zarf2.kdf.tuz` ve `sarmali_anahtar.nonce` **yenidir** (eski tuz/nonce tekrar kullanılmaz).
- **AC4:** Yeni parola açabilir, eski parola `ParolaHatasi` verir.
- **AC5:** Diske yazım atomik; kesintide eski zarf geçerli kalır.

**Bağımlılık:** E1-S1 · **Tahmin:** 0,5 gün

### E1-S3 (M) — Kilit/aç durum makinesi ve bellek hijyeni
**Hikâye:** Sistem olarak, DEK'i yalnız açık durumda bellekte tutmak ve kilitte temizlemek istiyorum.

**Kabul kriterleri:**
- **AC1:** Durumlar `YOK/KILITLI/ACIK`; izinli geçişler tanımlı, geçersiz geçiş reddedilir.
- **AC2:** `KILITLI`'da DEK referansı yok; `kilit()` çağrısı bayt dizisini üzerine yazar (best-effort) ve referansı düşürür.
- **AC3:** Durum yalnız RAM'de; diske "açık kalmayı sürdür" bilgisi yazılmaz.
- **AC4:** Sunucu yeniden başladığında durum `YOK` veya `KILITLI` (asla `ACIK`).

**Bağımlılık:** E1-S1 · **Tahmin:** 0,5 gün

### E1-S4 (S) — Ayarlar deposu (idle eşiği vb.)
**Hikâye:** Kullanıcı olarak otomatik kilit süresini ayarlamak istiyorum.

**Kabul kriterleri:**
- **AC1:** `ayarlar.json` (600) okunur/yazılır; şema: `{idle_dk:int, otomatik_ac:bool}`.
- **AC2:** Geçersiz değer aralığa kırpılır (idle 0–120).
- **AC3:** Ayar dosyası yoksa varsayılanlar döner.

**Bağımlılık:** E1-S1 · **Tahmin:** 0,25 gün

---

## E2 — Panel Kilit/Aç UX ve Oturum

**Hedef:** Geliştirici olmayan kullanıcı için tek ekranlı, anlaşılır kilit deneyimi.

### E2-S1 (M) — Kilit ekranı: oluştur / aç / kilitle
**Hikâye:** Kullanıcı olarak panelden master parola belirleyip kasamı açmak ve kilitlemek istiyorum.

**Kabul kriterleri:**
- **AC1:** Durum `YOK` → "kasa oluştur" ekranı (parola + tekrar, min 12 karakter uyarısı, zayıf parola onayı).
- **AC2:** Durum `KILITLI` → "aç" ekranı; `ACIK` → mevcut kart görünümü + "Kilitle" düğmesi.
- **AC3:** Parola alanı `autocomplete="new-password"`, değer tarayıcıda saklanmaz, ekrandan temizlenir.
- **AC4:** Açma/kilit başarısızsa ekran durum değiştirmez; hata gösterilir.
- **AC5:** Klavye ile tümü (Tab/Enter) kullanılabilir.

**Bağımlılık:** E1-S1, E1-S3 · **Tahmin:** 1 gün

### E2-S2 (M) — Yanlış parola + deneme gecikmesi
**Hikâye:** Kullanıcı olarak, yanlış parola denemelerinin kısıtlanmasını istiyorum.

**Kabul kriterleri:**
- **AC1:** 5. yanlış denemeden sonra ≥2 sn, 10.'dan sonra ≥5 sn gecikme.
- **AC2:** 15. yanlışta 60 sn kilit; sayaç RAM'de.
- **AC3:** Hata mesajı H1/H2'yi ayırt etmez (oracle yok).
- **AC4:** Doğru parola her zaman açılır (yalnız gecikmeye tabi), kalıcı blok yok.
- **AC5:** Gecikme/limit için birim + entegrasyon testi.

**Bağımlılık:** E1-S1, E1-S3, E2-S1 · **Tahmin:** 0,5 gün

### E2-S3 (M) — Otomatik kilit + manuel kilitle
**Hikâye:** Kullanıcı olarak, uzaklaşınca kasanın kendiliğinden kilitlenmesini istiyorum.

**Kabul kriterleri:**
- **AC1:** Her uç `son_etkinlik`'i günceller; eşik aşılınca `kilit()`.
- **AC2:** Varsayılan 15 dk; `ayarlar.json`'dan değişir; 0 = kapalı.
- **AC3:** Kilit anında panel açık formları temizler ve kilit ekranına döner.
- **AC4:** Manuel "Kilitle" düğmesi anında kilitler.
- **AC5:** Kilit sonrası uçlar 423 döner; anahtar değeri hiç dönmez.

**Bağımlılık:** E1-S3, E1-S4, E2-S1 · **Tahmin:** 0,5 gün

### E2-S4 (M) — Kilitli durumda uçların 423 dönmesi
**Hikâye:** Kullanıcı olarak, kilitliyken hiçbir ucun veri sızdırmamasını istiyorum.

**Kabul kriterleri:**
- **AC1:** `KILITLI`'da veri uçları HTTP 423 döner; gövdede anahtar yok.
- **AC2:** `/` paneli kilit ekranı döner (kart HTML'i üretilmez).
- **AC3:** Negatif test: kilitli durumda tüm uçlar çağrılır, sızıntı yok.
- **AC4:** `ACIK` durumda v0.2 davranışı aynen korunur (regresyon testi).

**Bağımlılık:** E1-S3, E2-S1 · **Tahmin:** 0,5 gün

---

## E3 — OS Kasası (libsecret) Entegrasyonu

### E3-S1 (S) — `keyring.py`: libsecret algıla/oku/yaz/sil
**Hikâye:** Sistem olarak, master parolayı işletim sistemi kasasında güvenle saklamak istiyorum.

**Kabul kriterleri:**
- **AC1:** `var_mi()` → `secret-tool` PATH'te mi.
- **AC2:** `yaz(parola)` değeri **stdin**'den verir (komut satırına/`ps`'e sızmaz).
- **AC3:** `oku()` verir veya yoksa `None`; `sil()` kaydı temizler.
- **AC4:** `secret-tool` yoksa tüm fonksiyonlar güvenli şekilde "yok" davranır.
- **AC5:** Hata durumunda istisna sızdırmaz, çağırana `None/False` döner.

**Bağımlılık:** E1-S1 · **Tahmin:** 0,5 gün

### E3-S2 (S) — Otomatik açma (opt-in)
**Hikâye:** Kullanıcı olarak, izin verdiysem parola yazmadan kasanın açılmasını istiyorum.

**Kabul kriterleri:**
- **AC1:** Varsayılan **kapalı**; panelden açılır.
- **AC2:** Açıkken parola keyring'e yazılır; sunucu başlangıcında okunup kasa açılır.
- **AC3:** Kapalıyken keyring kaydı silinir.
- **AC4:** Keyring kilitli/yok → parola ekranına düşer, çökmez.
- **AC5:** Güvenlik uyarısı gösterilir ("bu cihazdaki hesabınıza erişen biri anahtarlarınıza erişebilir").

**Bağımlılık:** E3-S1, E2-S1, E1-S3 · **Tahmin:** 0,5 gün

### E3-S3 (S) — OS kasası durum göstergesi
**Hikâye:** Kullanıcı olarak otomatik açmanın açık/kapalı olduğunu görmek istiyorum.

**Kabul kriterleri:**
- **AC1:** Panel durum çubuğunda "OS kasası: var/yok · otomatik açma: açık/kapalı".
- **AC2:** `secret-tool` yoksa seçenek gizli/devre dışı işaretlenir.

**Bağımlılık:** E3-S1, E3-S2 · **Tahmin:** 0,25 gün

---

## E4 — Göç ve Geri Dönüş

### E4-S1 (M) — Düz metin tespiti + göç sihirbazı
**Hikâye:** Kullanıcı olarak v0.2 anahtarlarımı kaybetmeden şifreli kasaya geçmek istiyorum.

**Kabul kriterleri:**
- **AC1:** `anahtarlar.json` var + `kasa.json` yok → sihirbaz gösterilir (onay şart; otomatik değil).
- **AC2:** Göç `03-mimari.md §5` adımlarını uygular; doğrulama başarısızsa düz metin dokunulmaz.
- **AC3:** Başarıda düz metin `yedek/anahtarlar.json.yedek-<zaman>` (600) altına taşınır.
- **AC4:** Göç sonrası tüm eski hizmetler kasadan okunur (sayı + içerik karşılaştırması).
- **AC5:** Göç log'unda **anahtar değeri** yok; yalnız hizmet adları/sayılar.

**Bağımlılık:** E1-S1, E1-S3, E2-S1 · **Tahmin:** 1 gün

### E4-S2 (M) — Göç geri dönüş yolu + belge
**Hikâye:** Kullanıcı olarak bir sorun olursa düz metin sürümüme dönebilmek istiyorum.

**Kabul kriterleri:**
- **AC1:** README'de adım adım geri dönüş bölümü (kopyala → kasa.json sil → yeniden başlat).
- **AC2:** `yedek/` dizini 700, yedek dosyaları 600.
- **AC3:** Geri dönüş sonrası sistem düz metni yeniden tanır ve sihirbazı tekrar teklif eder.
- **AC4:** Kullanıcının yedeği elle silmesi güvenli (sistem yedeğe bağımlı çalışmaz).

**Bağımlılık:** E4-S1 · **Tahmin:** 0,5 gün

### E4-S3 (M) — `keypaste-al` şifreli kasa okuma
**Hikâye:** Bir yerel araç olarak, şifreli kasadan anahtarı güvenle okumak istiyorum.

**Kabul kriterleri:**
- **AC1:** Öncelik sırası: (1) çalışan sunucunun `/api/al/<hizmet>` ucu (açıkken), (2) yoksa yerel çözme (keyring parolası veya etkileşimli parola).
- **AC2:** Sunucu erişilebilir ve kasa `ACIK` → mevcut çıktı biçimi (`KEY=VALUE`, `--alan`, `--json`) korunur.
- **AC3:** Kilitliyken değer **basmaz**; net hata + yönlendirme.
- **AC4:** Mevcut `--liste` ve argüman imzası bozulmaz (geri uyumluluk).
- **AC5:** Değer stdout'a yazılır, günlüğe/dosyaya değil.

**Bağımlılık:** E1-S1, E2-S4, E4-S1 · **Tahmin:** 0,75 gün

---

## E5 — Kurtarma/Sıfırlama ve Dokümantasyon

### E5-S1 (M) — Kasa sıfırlama (parola unutuldu)
**Hikâye:** Kullanıcı olarak parolamı unuttuğumda güvenli ve net bir sıfırlama istiyorum.

**Kabul kriterleri:**
- **AC1:** Akış "veri kurtarılamaz" uyarısını açıkça gösterir; iki adımlı onay ("SIFIRLA" yaz).
- **AC2:** Sıfırlama mevcut `kasa.json`'u `yedek/kasa.json.birincil-kayip-<zaman>` (600) olarak saklar.
- **AC3:** Mevcut düz metin yedeğine **dokunmaz**.
- **AC4:** Yeni boş kasa kurulur; kullanıcı yeniden anahtar girebilir.
- **AC5:** Sıfırlama log'unda anahtar değeri yok.

**Bağımlılık:** E1-S1, E1-S3, E2-S1 · **Tahmin:** 0,5 gün

### E5-S2 (M) — README/ROADMAP: tehdit modeli + güvenlik notları
**Hikâye:** Kullanıcı olarak neyin korunup neyin korunmadığını anlamak istiyorum.

**Kabul kriterleri:**
- **AC1:** README'ye "Güvenlik modeli v0.3" bölümü: Argon2id/AES-256-GCM, kapsam ve kapsam dışı tehditler.
- **AC2:** ROADMAP v0.3 maddeleri işaretlenir; v0.4'e taşınanlar belirtilir.
- **AC3:** "Master parolayı kaybedersen ne olur" uyarısı görünür.
- **AC4:** `03-mimari.md §8` tehdit tablosuna çapraz bağlantı.

**Bağımlılık:** E1, E3, E4 · **Tahmin:** 0,5 gün

### E5-S3 (M) — Test planı ve regresyon paketi
**Hikâye:** Geliştirici olarak, her sürümde kripto ve akışların doğrulanmasını istiyorum.

**Kabul kriterleri:**
- **AC1:** Birim testleri: KDF determinizm, roundtrip, yanlış parola, tampering, format şeması, atomic yazım.
- **AC2:** Entegrasyon testleri: oluştur→aç→kaydet→dene→sil; idle kilit; 423 negatif; göç.
- **AC3:** Sızıntı testi: `grep -rE '(sk-|AIza|gsk_|r8_|xai-|sk-ant)' ~/.config/keypaste/` düz metin **bulmamalı**.
- **AC4:** v0.2 uçlarının regresyon testleri geçer.
- **AC5:** Test komutu README'de; tek komutla çalışır.

**Bağımlılık:** E1-S1 (kısmi), tüm hikâyeler tamamlandıkça genişler · **Tahmin:** sürekli (1 gün toplam)

---

## Bağımlılık Sırası (topolojik)

```
E1-S1 ──► E1-S2
   │  └─► E1-S3 ──► E1-S4
   │        │
   │        ├─► E2-S1 ──► E2-S2
   │        │     │  └──► E2-S3 ──► E2-S4
   │        │     └─────► E4-S1 ──► E4-S2
   │        │                          │
   │        └──────────────────────────┼─► E4-S3
   │                                   │
   ├─► E3-S1 ──► E3-S2 ──► E3-S3        │
   │                                    │
   └────────────────────────────────────┴─► E5-S1
                                            E5-S2 (E1+E3+E4 sonrası)
                                            E5-S3 (sürekli)
```

**Önerilen yürütme sırası (MVP yolu):**
E1-S1 → E1-S2 → E1-S3 → E1-S4 → E2-S1 → E2-S4 → E2-S2 → E2-S3 → E4-S1 → E4-S2 → E4-S3 → E5-S1 → E3-S1 → E3-S2 → E3-S3 → E5-S2 → E5-S3

**MVP (en dar değerli kesit):** E1-S1, E1-S3, E2-S1, E2-S4, E4-S1 →
kullanıcı şifreli kasa kurabilir, göç edebilir ve kilitli/açık çalışabilir.
