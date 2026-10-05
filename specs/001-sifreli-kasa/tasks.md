# Görev Listesi: Şifreli Kasa (KeyPaste v0.3)

**Dal**: `001-sifreli-kasa` · **Belirtim**: [spec.md](./spec.md) · **Plan**: [plan.md](./plan.md)
**Durum**: P1/P2/P3/P5 TESLİM EDİLDİ · P4 ve iki ek madde açık (aşağıda)

Doğrulama: `~/.local/share/keypaste/venv/bin/python -m pytest test/ -q` → **37 test geçiyor**
(canlı uçtan uca test de yapıldı: kurulum → kayıt → kilitle → 423 → aç → araçla okuma).

## Faz 1 — Kurulum / kurulum (P1: master parola ile kilit/aç) ✅

- [x] T001 `kasa.py` modülü: zarflı şifreleme (Argon2id → KEK, rastgele DEK, AES-256-GCM)
- [x] T002 Argon2id parametrelerini makinede **ölçerek** seç (hedef 100-500 ms) → t=3, m=128 MB, p=4 ≈ 193 ms
- [x] T003 Atomik yazım + 700/600 izinleri (mevcut v0.2 modeli korundu)
- [x] T004 `olustur()` / `ac()` / `kilit()` + bellek içi anahtarın sıfırlanması
- [x] T005 Yanlış parola: reddet + **artan gecikme** (1→8 sn) + bilgi sızdırmayan hata metni
- [x] T006 Panel kilit ekranı: kurulum modu, açma modu, hata gösterimi (`arayuz.html`)
- [x] T007 Uçlar: `/api/kasa/{durum,kur,ac,kilitle,parola,kilit-suresi,sifirla}`
- [x] T008 Kasa kilitliyken veri uçları **423** döner (FastAPI istisna işleyicisi)
- [x] T009 Anahtar değerleri hiçbir yanıtta dönmez; panelde maskeli (otomatik test: sır taraması)

## Faz 2 — Göç (P2: düz metin → şifreli) ✅

- [x] T010 `olustur(goc=True)`: mevcut `anahtarlar.json` içeriğini şifreli kasaya taşır
- [x] T011 Göç öncesi **yedek** alınır (`anahtarlar.json.yedek-<tarih>`, 600); düz metin **otomatik silinmez**
- [x] T012 Yazma doğrulanamazsa özgün depo korunur (atomik yazım + geri dönüş)
- [x] T013 `yedekten_don()`: göç öncesi yedekten geri yükleme yolu
- [x] T014 Göç testleri: kayıt sayısı birebir, yedek duruyor, düz metin yerinde

## Faz 3 — Otomatik kilit (P3) ✅

- [x] T015 Hareketsizlik süresi ayarı (0 = kapalı, varsayılan 10 dk); panelden seçilebilir
- [x] T016 Süre dolunca otomatik kilit + bellek içi anahtarın sıfırlanması
- [x] T017 Panelde geri sayım göstergesi; 423 alan arayüz kilit ekranına döner
- [x] T018 Panodan kopyalanan anahtarın temizlenmesi → **uygulanabilir değil**: panel değerleri
      tarayıcıya hiç göndermediği için kopyalama yapılmıyor (FR-014 ertelendi, kopyalama özelliği eklenirse gerekli)

## Faz 4 — OS kasası (P4) ⏳ AÇIK

- [ ] T019 `secret-tool` (libsecret) ile parolasız açma: açma anahtarı OS kasasında, master parola **asla**
- [ ] T020 `secret-tool` yoksa/hata verirse parolayla çalışmaya devam (sert bağımlılık yok)
- [ ] T021 Panelde "OS kasası ile aç" anahtarı + devre dışı bırakma
- Not: bu makinede `secret-tool` **kurulu değil**; özellik opsiyonel bırakıldı (spec FR-015/016)

## Faz 5 — Kurtarma / sıfırlama (P5) ✅

- [x] T022 `sifirla(onay)`: geri dönüşü olmayan sıfırlama, `SIFIRLA` yazılı onayı şart
- [x] T023 Sıfırlama öncesi dosya arşive alınır (`.kasa.json.sifirlandi-<tarih>`)
- [x] T024 Panelde "Parolamı unuttum" akışı + uyarı

## Faz 6 — Kararsız donanıma karşı dayanıklılık (belirtimde yoktu, ölçüm sonrası eklendi) ✅

- [x] T025 Kasa **yazıldıktan sonra doğrulanır**: taze türetmeyle gerçekten açılabiliyor mu?
      (bozuk türetme kasa oluşturup onu açılamaz bırakabiliyordu → sessiz veri kaybı riski kapandı)
- [x] T026 `yaz()`: geri okuma doğrulaması — diskten çözülen içerik yazılanla birebir mi?
- [x] T027 `ac()`: `AC_DENEME=3` deneme; bozuk türetme ile yanlış parola ayırt edilemediği için
      tekrar denenir (kaba kuvvet maliyeti değişmez)
- [x] T028 `parola_degistir()`: yeni sarmalama yazılmadan önce doğrulanır
- [x] T029 Testler: `test_bozuk_turetme_acmayi_engellemez`, `test_yazma_dogrulanamazsa_hata_verir`,
      `test_kurulum_dogrulanamazsa_kasa_birakmaz`
- [x] T030 Teşhis araçları: `kdf-kontrol` (hesap doğruluğu), `bellek-testi` (bit hatası taraması),
      `isi-testi` (soğutucu yeterliliği)

## Açık maddeler (v0.3 kapsamı dışında kalan / sonraki sürüm)

- [ ] Balans/bakiye sorgusu ile "düşük bakiye" uyarısı (v0.3'ün 4. maddesi)
- [ ] Daha çok servis için ücretsiz doğrulama ucu
- [ ] OS kasası entegrasyonu (P4)
- [ ] Windows/macOS yolları: kod korunur ama test edilmedi (spec varsayımı)
