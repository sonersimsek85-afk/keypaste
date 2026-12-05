# KeyPaste — Yol Haritası

## v0.1 (tamamlandı)
- [x] Yerel panel (FastAPI + tek dosya arayüz), 127.0.0.1:8789
- [x] Hizmet kataloğu (katalog.json) — marka + model eşleşmesi
- [x] Arama → otomatik öneri → doğru karta atlama
- [x] Model → kanal yönlendirme (Kling 3.0 → Higgsfield)
- [x] Ücretsiz doğrulama (Higgsfield yükleme adresi, HTTP /models uçları)
- [x] Maskeli gösterim, 600 izinli depo, atomik yazım
- [x] `keypaste-al` okuyucu

## v0.2 (tamamlandı)
- [x] Otomatik sağlayıcı tanıma (13 servis için anahtar deseni; `sk-ant-`/`sk-or-` ayrımı dahil)
- [x] Hızlı ekle akışı: yapıştır → tanı → kaydet (iki parçalı `key_id:secret` desteği)
- [x] `.env` / `.env.local` tarama + içe aktarma (değerler tarayıcıya gitmez)
- [x] İsim/isim alanı geçişi: KeyBox → KeyPaste

## v0.3 (teslim edildi)
- [x] Şifreli kasa: master parola + Argon2id (t=3, m=128MB, ölçülerek seçildi) + AES-256-GCM, zarflı şifreleme
- [x] Panel kilit ekranı + otomatik kilit (varsayılan 10 dk) + kurcalama tespiti (GCM etiketi)
- [x] Düz metin → şifreli göç (yedekli, geri dönüşlü) + sıfırlama / yedekten kurtarma
- [x] Kasa açıkken yerel araç köprüsü (600 izinli token) — `keypaste-al` şifreli kasadan okur
- [x] Yazma-sonrası doğrulama + tekrar deneme (kararsız donanıma karşı; `kdf-kontrol` ile sınanır)
- [x] Güvenlik yamaları: sabit zamanlı token karşılaştırması, `.env` aktarımında ev dizini + dosya adı sınırı (sprint 2)
- [ ] Master anahtarı OS kasasında (libsecret / DPAPI / Keychain) → v0.4'e taşındı (bu makinede secret-tool yok)
- [ ] Panoyu otomatik temizleme → panel değerleri kopyalamadığı için gerekmiyor
- [ ] Daha çok servis doğrulaması + bakiye sorgusu (düşük/sıfır bakiye uyarısı)

## v0.4
- [ ] Global kısayol + panodan anahtar yakalama ("kopyaladın, kaydedeyim mi?")
- [ ] Sistem tepsisi + TR/EN arayüz
- [ ] Şifreli yedek / içe-dışa aktarma

## v1.0
- [ ] OpenAI-uyumlu yerel proxy + anahtar rotasyonu + 429 yönetimi
- [ ] MCP sunucusu (Claude Code / Cursor doğrudan kasaya bağlanır)
- [ ] Windows `.exe` (tek dosya) + Linux AppImage
- [ ] GitHub Releases + CI, katkı rehberi, topluluk katalog katkısı
