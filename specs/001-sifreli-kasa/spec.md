# Özellik Belirtimi: Şifreli Kasa (KeyPaste v0.3)

**Özellik Dalı (Branch)**: `001-sifreli-kasa`

**Oluşturulma**: 2026-10-04

**Durum**: Taslak

**Girdi**: Kullanıcı tanımı — "KeyPaste v0.3 şifreli kasa: master parola ile kilit/aç, Argon2id ile
parola türetme, AES-256-GCM ile şifreleme, OS kasası (libsecret/secret-tool) entegrasyonu, panelde
kilit/aç ekranı ve yanlış parola davranışı, hareketsizlikte otomatik kilit, düz metin anahtarların
şifreli formata göçü (geri dönüş yolu ile), kurtarma/sıfırlama yolu, tehdit modeli ve test planı."

> **Kapsam sınırı**: Bu belirtim, mevcut çalışan v0.2 kasasının (`anahtarlar.json`, düz metin)
> korunmasını ve şifreli biçime güvenli geçişini tanımlar. Anahtar değerleri bu belgede yer almaz;
> hiçbir örnek gerçek bir sır içermez.

## Kullanıcı Senaryoları ve Test *(zorunlu)*

Kullanıcı hikâyeleri önem sırasına göre (P1 en kritik) önceliklendirilmiştir. Her hikâye tek başına
uygulanabilir, test edilebilir ve gösterilebilir olmalıdır; P1 tek başına uygulandığında bile
anlamlı bir MVP (çalışan şifreli kasa) ortaya çıkmalıdır.

### Kullanıcı Hikâyesi 1 — Master parola ile kilit/aç ve panel kilit ekranı (Öncelik: P1)

Kullanıcı paneli ilk kez şifreli kasayla açar. Kasa kilitlidir; kullanıcı bir master parola belirler.
Bundan sonra panel her açılışta kilitli başlar ve yalnız doğru master parola ile açılır. Parola
yanlışsa kasa açılmaz ve kullanıcı ne olduğunu anlar.

**Bu önceliğin gerekçesi**: Şifreli kasanın çekirdeği budur. Kilit/aç ve parola türetme olmadan
diğer tüm özelliklerin (göç, otomatik kilit, OS kasası) anlamı yoktur. Tek başına teslim edilse
bile kullanıcı anahtarlarını şifreli saklayabilir — MVP budur.

**Bağımsız Test**: Yeni (boş) bir depoyla panel açılır, master parola belirlenir, panel kapatılıp
yeniden açılır, yanlış parola reddedilir, doğru parola ile paneldaki kayıtlar görünür.

**Kabul Senaryoları**:

1. **Verilen** şifreli kasa henüz kurulmamış boş bir kurulum, **ne zaman** kullanıcı paneli açıp
   master parola belirlerse, **o zaman** kasa Argon2id ile türetilmiş anahtarla şifrelenerek
   oluşturulur ve oturum açık başlar.
2. **Verilen** kilitli bir kasa, **ne zaman** kullanıcı doğru master parolayı girerse, **o zaman**
   kasa açılır ve kayıtlı hizmetler maskeli olarak listelenir.
3. **Verilen** kilitli bir kasa, **ne zaman** kullanıcı yanlış parola girerse, **o zaman** kasa
   açılmaz, panelde anlaşılır bir hata görünür ve parolanın doğruluğuna dair hiçbir ipucu verilmez.
4. **Verilen** açık bir oturum, **ne zaman** kullanıcı "Kilitle" derse, **o zaman** kasa kilitlenir
   ve panel kilit ekranına döner.

---

### Kullanıcı Hikâyesi 2 — Düz metin anahtarların şifreli biçime göçü (Öncelik: P2)

Mevcut kullanıcının `~/.config/keypaste/anahtarlar.json` içinde düz metin anahtarları vardır.
Kullanıcı master parolayı belirlediğinde, bu anahtarlar şifreli kasaya taşınır. Göç öncesi yedek
alınır ve göç başarısız olursa özgün düz metin depo korunur (geri dönüş yolu).

**Bu önceliğin gerekçesi**: Mevcut kullanıcıların verisi kaybolmadan şifreli biçime geçmesi gerekir.
Bu olmadan v0.3, v0.2 kullanıcılarının anahtarlarını riske atar.

**Bağımsız Test**: Doldurulmuş bir düz metin depoyla başlanır; göç çalıştırılır; kayıt sayısı ve
alanlar birebir korunur; şifreli dosyada hiçbir değer düz metin bulunmaz; yedek dosya oluşur.

**Kabul Senaryoları**:

1. **Verilen** dolu bir düz metin depo, **ne zaman** kullanıcı master parola belirleyip göçü
   onaylarsa, **o zaman** tüm hizmetler ve alanlar şifreli kasaya taşınır ve kayıt sayısı değişmez.
2. **Verilen** göç işlemi, **ne zaman** şifreleme/yazma sırasında hata oluşursa, **o zaman**
   özgün `anahtarlar.json` aynen korunur ve göç geri alınır.
3. **Verilen** tamamlanmış bir göç, **ne zaman** kullanıcı henüz doğrulamadıysa, **o zaman** eski
   düz metin yedek otomatik silinmez; kullanıcı onayından sonra silme teklif edilir.

---

### Kullanıcı Hikâyesi 3 — Hareketsizlikte otomatik kilit ve bellek/pano temizliği (Öncelik: P3)

Kullanıcı kasayı açık bırakır ve bilgisayardan uzaklaşır. Belirlenen hareketsizlik süresi sonunda
kasa kendiliğinden kilitlenir; bellek içi anahtar materyali temizlenir; panelden kopyalanan bir
anahtar varsa pano temizlenir.

**Bu önceliğin gerekçesi**: Kilitli bırakılmayan açık oturum, gerçek dünyadaki en yaygın sızıntı
senaryosudur ("kasa açık kaldı"). Otomatik kilit, şifrelemenin pratikte işe yaramasını sağlar.

**Bağımsız Test**: Kasa açılır, hareketsizlik süresi aşılır, kasa kilitli duruma geçer ve bellek
temizliği doğrulanır; pano içeriği temizlenir.

**Kabul Senaryoları**:

1. **Verilen** açık bir oturum, **ne zaman** yapılandırılan süre boyunca etkinlik olmazsa,
   **o zaman** kasa otomatik kilitlenir ve panel kilit ekranına döner.
2. **Verilen** açık bir kasa, **ne zaman** otomatik kilit tetiklenirse, **o zaman** bellek içi
   anahtar materyali sıfırlanır ve sonraki istekler kilitli yanıtı alır.
3. **Verilen** panelden kopyalanmış bir anahtar, **ne zaman** kasa kilitlenirse (elle veya
   otomatik), **o zaman** pano temizlenir.

---

### Kullanıcı Hikâyesi 4 — OS kasası (libsecret/secret-tool) entegrasyonu (Öncelik: P4)

Kullanıcı, her açılışta parola yazmak istemez. Sistemde `libsecret`/`secret-tool` varsa, kullanıcı
OS kasasında saklanan bir "açma anahtarı" ile kasayı parola yazmadan açabilir. Master parola asla
OS kasasına yazılmaz. `secret-tool` yoksa uygulama sorunsuz şekilde parola ile çalışmaya devam eder.

**Bu önceliğin gerekçesi**: Parola yorgunluğu, kullanıcıyı zayıf parola seçmeye veya özelliği
bırakmaya iter. OS kasası entegrasyonu güvenliği bozmadan kolaylık sağlar — ama çekirdek değildir.

**Bağımsız Test**: `secret-tool` bulunan bir sistemde OS kasası açılır, kasa parolasız açılır;
`secret-tool` bulunmayan bir sistemde uygulama parolayla sorunsuz çalışır.

**Kabul Senaryoları**:

1. **Verilen** `secret-tool` mevcut ve kullanıcı OS kasası entegrasyonunu etkinleştirmiş,
   **ne zaman** panel yeniden açılırsa, **o zaman** kasa parola yazmadan açılabilir.
2. **Verilen** bir sistemde `secret-tool` yok, **ne zaman** kullanıcı paneli açarsa, **o zaman**
   uygulama hata vermez ve parolayla çalışmaya devam eder.
3. **Verilen** OS kasası entegrasyonu, **ne zaman** kullanıcı devre dışı bırakırsa, **o zaman**
   OS kasasındaki girdi kaldırılır ve yalnız parola ile açma kalır.

---

### Kullanıcı Hikâyesi 5 — Kurtarma ve sıfırlama yolu (Öncelik: P5)

Kullanıcı parolasını unutur. Kasa sıfırlanabilir (tüm kayıtlar silinir, açık uyarı + onay ifadesi)
veya varsa göç öncesi düz metin yedekten geri yüklenebilir. Kullanıcı asla "kilitli kalmaz".

**Bu önceliğin gerekçesi**: Hedef kullanıcı geliştirici değildir; parola unutma yaygındır. Kurtarma
yolu olmayan şifreli kasa, kullanıcı için veri kaybı tuzağıdır.

**Bağımsız Test**: Parola "kaybedilir" (bilinmez); sıfırlama akışı çalıştırılır; kasa temiz kurulur;
varsa düz metin yedekten geri yükleme çalışır.

**Kabul Senaryoları**:

1. **Verilen** kilitli ve parolası bilinmeyen bir kasa, **ne zaman** kullanıcı sıfırlamayı onay
   ifadesiyle tetiklerse, **o zaman** kasa boş olarak yeniden kurulur (kayıtlar silinir, uyarılmıştır).
2. **Verilen** göç öncesi düz metin yedeği olan bir kurulum, **ne zaman** kullanıcı yedekten
   geri yüklemeyi seçerse, **o zaman** eski kayıtlar geri getirilir ve yeniden şifreleme istenir.

---

### Sınır Durumları (Edge Cases)

- Hareketsizlik süresi tam sınırında bir istek gelirse (kilit ile istek yarışı) ne olur? → Kilit
  kazanır; istek kilitli yanıtı alır.
- Şifreli dosya kurcalanmışsa (bit değişimi) ne olur? → GCM etiketi doğrulanmaz; açma reddedilir,
  veri okunmaz.
- Master parola çok kısa/zayıfsa? → Sistem asgari uzunluk ister ve zayıf parolayı uyarır ama
  engellemez (kullanıcı kararı, anayasa VII).
- `secret-tool` çağrısı zaman aşımına uğrar veya hata verirse? → Entegrasyon devre dışı kabul
  edilir; parolayla açma akışı bozulmaz.
- Göç sırasında disk dolarsa? → Yazma atomik olduğundan özgün dosya korunur; hata bildirilir.
- Aynı anda iki panel bir açma denemesi yaparsa? → Oturum durumu tekil tutulur; ikinci istek
  tutarlı yanıt alır (kilitli/açık).
- Kasa kilitliyken `keypaste-al` çağrılırsa? → Anahtar döndürülmez; kullanıcıya kasa kilitli
  olduğu bildirilir (sır sızmaz).

## Gereksinimler *(zorunlu)*

### İşlevsel Gereksinimler

- **FR-001**: Sistem, ilk kurulumda master parola belirleme akışı sunmak ZORUNDADIR.
- **FR-002**: Parola türetimi Argon2id ile yapılmalıdır; parametreler yapılandırılabilir ve makul
  güvenli varsayılanlara sahip olmalıdır.
- **FR-003**: Kasa içeriği AES-256-GCM ile şifrelenmelidir; her yazımda taze ve benzersiz nonce
  kullanılmalıdır.
- **FR-004**: Şifreli metin bütünlüğü doğrulanmalıdır; kurcalanmış içerik çözülemez.
- **FR-005**: Panel, açılışta kilitli başlamalıdır; açmak için master parola gereklidir.
- **FR-006**: Yanlış parola reddedilmeli; deneme oranı sınırlanmalıdır (artan gecikme/oran sınırı)
  ve hata mesajı parola hakkında bilgi sızdırmamalıdır.
- **FR-007**: Anahtar ve parola değerleri hiçbir HTTP yanıtında dönmemelidir; panelde yalnız maskeli
  gösterilmelidir.
- **FR-008**: Anahtar değerleri yalnız sunucu belleğinde çözülmelidir; tarayıcıya, günlüğe veya
  deneme kaydına asla yazılmamalıdır.
- **FR-009**: Sistem, mevcut düz metin depoyu (`anahtarlar.json`) kullanıcı onayıyla şifreli biçime
  göç ettirmelidir.
- **FR-010**: Göç öncesi yedek alınmalı ve göç başarısız olursa özgün düz metin depo korunmalıdır
  (atomik yazım + geri dönüş).
- **FR-011**: Göç tamamlandıktan sonra kullanıcı doğrulamadıkça eski düz metin yedek otomatik
  silinmemelidir.
- **FR-012**: Hareketsizlik süresi yapılandırılabilir olmalıdır; süre dolduğunda kasa otomatik
  kilitlenmelidir.
- **FR-013**: Oturum kilitlendiğinde (elle, otomatik veya çıkış) bellek içi anahtar materyali
  sıfırlanmalıdır.
- **FR-014**: Kasa kilitlendiğinde, varsa panelden kopyalanan anahtar panodan temizlenmelidir.
- **FR-015**: Sistem, `libsecret`/`secret-tool` mevcutsa parola yazmadan açmayı sağlayan bir açma
  anahtarını OS kasasında saklayabilmelidir; master parola asla OS kasasına yazılmamalıdır.
- **FR-016**: `secret-tool` yoksa veya hata verirse uygulama parolayla sorunsuz çalışmaya devam
  etmelidir (sert bağımlılık olmamalıdır).
- **FR-017**: Kullanıcı parola unuttuğunda sıfırlama yolu sunulmalıdır; sıfırlama geri döndürülemez
  olduğundan açık uyarı ve yazılı onay ifadesi gerektirmelidir.
- **FR-018**: Varsa göç öncesi düz metin yedekten geri yükleme yolu sunulmalıdır.
- **FR-019**: Tüm veri uçları, kasa kilitliyken veri döndürmemelidir (kilitli yanıtı).
- **FR-020**: Kilit durumu ve kasa sürümü bir durum ucundan bildirilmelidir (kilitli/açık/şifreli).
- **FR-021**: Sunucu yalnız `127.0.0.1` üzerinde dinlemelidir; ağa açılmamalıdır.
- **FR-022**: Şifreli depo dosyası ve dizini en az `600`/`700` izinleriyle korunmalı, atomik
  yazılmalıdır.
- **FR-023**: Kilit/aç/göç/sıfırlama olayları, sır içermeyen bir olay/denetim kaydına yazılmalıdır.
- **FR-024**: Kasa kilitliyken `keypaste-al` gibi okuyucu araçlar anlamlı bir "kasa kilitli" hatası
  vermelidir; anahtar döndürmemelidir.

### Anahtar Varlıklar (Entities)

- **Kasa (Vault)**: Şifrelenmiş depo dosyası. Nitelikler: biçim sürümü, KDF parametreleri (salt,
  t/m/p), sarmalanmış anahtar bloğu, şifreli içerik bloğu, doğrulama meta verisi.
- **Veri Anahtarı (DEK)**: İçeriği şifreleyen rastgele simetrik anahtar; master parola ile
  sarmalanır (ilişki: Kasa'nın sarmalama bloğunda saklanır).
- **Anahtar Sarmalama Anahtarı (KEK)**: Master paroladan Argon2id ile türetilen anahtar; DEK'i
  sarmalar/sarmadan çıkarır. **Parola hiçbir yerde saklanmaz.**
- **Anahtar Kaydı (KeyRecord)**: Bir hizmet ve alanları. Nitelikler: hizmet kimliği, alan adları
  ve değerleri (yalnız şifreli içerik içinde düz metin olarak bulunur), güncelleme zamanı.
- **Oturum (Session)**: Bellek içi açık-kasa durumu. Nitelikler: çözülmüş DEK, açılma zamanı, son
  etkinlik zamanı, otomatik kilit süresi. Kalıcı DEĞİLDİR.
- **OS Kasası Girdisi (Vault Entry)**: OS kasasında saklanan açma anahtarı referansı. Nitelikler:
  etiket, tür. **Master parolayı içermez.**

## Başarı Ölçütleri *(zorunlu)*

Teknoloji-bağımsız ve ölçülebilir olmalıdır.

### Ölçülebilir Sonuçlar

- **SC-001**: Yeni kullanıcı, ilk açılışta 60 saniye içinde master parola belirleyip kasayı
  kilitleyebilir.
- **SC-002**: Doğru parola ile kasa 1 saniye içinde açılır.
- **SC-003**: Yanlış parola denemelerinin %100'ü reddedilir; hiçbirinde kasaya erişim verilmez.
- **SC-004**: Göç sonrası kayıtlı hizmet ve alan sayısı birebir korunur (veri kaybı = 0).
- **SC-005**: Şifreli depo dosyasında hiçbir anahtar değeri düz metin olarak bulunmaz (otomatik
  tarama ile doğrulanır, sızıntı = 0).
- **SC-006**: Hareketsizlik süresi aşıldığında kasa en çok 5 saniye içinde otomatik kilitlenir.
- **SC-007**: `secret-tool` bulunmayan bir sistemde uygulama tüm işlevleriyle hatasız çalışır
  (başarısız başlatma = 0).
- **SC-008**: Kasa kilitliyken anahtar veren uçlardan dönen yanıtların %100'ü veri içermez (sızıntı = 0).
- **SC-009**: Parola türetme süresi hedef aralıkta kalır (tipik donanımda ~100–500 ms); çok hızlı
  (<50 ms) veya kullanılamaz yavaş (>2 s) parametreler reddedilir.
- **SC-010**: Göç veya sıfırlama sonrası kullanıcı her durumda ya kasaya erişebilir ya da veri
  geri yükleme yoluyla erişebilir; "erişilemez kalma" durumu = 0.

## Varsayımlar

- **Hedef kullanıcı**: Geliştirici olmayan, tek kullanıcılı bir masaüstü Linux kullanıcısı; kod
  yazmaz, paneli kullanır.
- **Platform**: Linux-first (masaüstü). Windows/macOS bu özellik kapsamında DEĞİLDİR; kod yolu
  onları bozmayacak şekilde yazılır ama test edilmez.
- **Donanım**: GPU yok; parola türetme CPU üzerinde yapılır ve makul sürede tamamlanır.
- **Çalışma bağlamı**: Tek kullanıcılı oturum; aynı anda tek panel/tek istemci varsayılır.
- **Mevcut altyapı**: FastAPI sunucu, `arayuz.html` tek panel, `katalog.json` hizmet kataloğu,
  `keypaste-al` okuyucu ve `keypaste.service` systemd kullanıcı servisi olduğu gibi yeniden
  kullanılır.
- **Depo yeri**: Mevcut `~/.config/keypaste/` dizini ve `700`/`600` izin modeli korunur.
- **Kripto bağımlılığı**: Olgun bir Python kripto kütüphanesi (Argon2id + AES-256-GCM sağlayan)
  eklenecektir; kriptografi elle yazılmaz.
- **Master parola**: Kullanıcının seçtiği, en az asgari uzunlukta bir parola; sistem parolayı
  hiçbir yerde saklamaz. Parola kaybı, sıfırlama/kurtarma yoluna düşer.
- **OS kasası**: `libsecret`/`secret-tool` mevcut olabilir veya olmayabilir; entegrasyon opsiyoneldir
  ve yokluğunda uygulama parolayla çalışır.
- **Göç onayı**: Kullanıcı, göç ve geri dönüş adımlarında panelden onay verir; otomatik yedek
  silme yalnız açık kullanıcı onayıyla olur.
- **Sırların gizliliği**: Bu belirtim, planlama, görev listesi ve test planı hiçbir gerçek anahtar
  veya parola içermez; tüm örnekler yer tutucudur.
