<!--
Sync Impact Report
==================
Sürüm değişimi: yok → 1.0.0 (ilk kabul)
Değişen ilkeler: — (yeni dosya)
Eklenen bölümler: Temel İlkeler (I–VII), Güvenlik Gereksinimleri, Geliştirme İş Akışı ve Kalite Kapıları, Yönetişim
Kaldırılan bölümler: —
Deferred TODO'lar: yok
Sonraki komut: /speckit-specify (şifreli kasa özelliği)
-->

# KeyPaste Anayasası

Bu anayasa KeyPaste projesinin (yerel, açık kaynak AI API anahtarı kasası) tüm özellikleri ve
değişiklikleri için bağlayıcı ilkeleri tanımlar. Çelişki durumunda bu dosya diğer tüm belge ve
alışkanlıkların üzerindedir; `spec.md`, `plan.md`, `tasks.md` ve kod bu ilkelere uymak ZORUNDADIR.

## Temel İlkeler

### I. Yerel-Öncelikli ve Kapalı Devre (Local-First, Loopback-Only)

KeyPaste yalnız kullanıcının kendi bilgisayarında çalışır; bulut, hesap, takım ve uzak sunucu
kavramı yoktur.

- Sunucu YALNIZ `127.0.0.1` üzerinde dinlemelidir; `0.0.0.0` veya LAN adresine bağlanma YASAKTIR.
- Tüm veri kullanıcının makinesinde kalmalıdır; hiçbir anahtar, telemetri veya kullanım verisi
  uzak bir uca gönderilmemelidir (kullanıcının açıkça tetiklediği "Test et" doğrulaması hariç —
  o da yalnız ilgili servisin ücretsiz ucuna gider).
- Offline çalışabilirlik temeldir: ağ yokken kasa açılmalı, kayıt okuma/yazma çalışmalıdır.

**Gerekçe**: Kullanıcının en değerli varlığı API anahtarlarıdır; saldırı yüzeyini "yerel makine +
kullanıcı" ile sınırlamak, tasarımın geri kalanının dayandığı temel güvenlik varsayımıdır.

### II. Sırlar Asla Açığa Çıkmaz (No Plaintext Secrets)

Anahtar ve parola değerleri, var oldukları en dar kapsam dışında hiçbir yerde düz metin olarak
bulunmamalıdır.

- Anahtar değeri HİÇBİR HTTP yanıtında dönmez; panelde yalnız maskeli gösterilir (`sk••••••cdef`).
- Değer çözme/okuma işlemleri sunucu tarafında yapılır; değer tarayıcıya, günlüğe (log), sohbete
  veya commit'lenen bir dosyaya asla yazılmaz.
- Günlüklerde, hata mesajlarında ve deneme (audit) kayıtlarında yalnız hizmet adı, alan adı ve
  olay türü bulunur; sır bulunmaz.
- Master parola hiçbir yerde saklanmaz (ne dosyada ne OS kasasında); yalnız bellek içi türetme
  girdisi olarak kullanılır.

**Gerekçe**: Sızıntıların çoğu, sırrın "olması gereken yerde" değil, log/yanıt/yedek gibi ikincil
kanallarda açığa çıkmasıyla olur. Bu ilke, sırrın yolculuğunu en aza indirir.

### III. Şifreleme Varsayılan (Encryption At Rest By Default)

Durağan (at-rest) veri, kullanıcı parolasıyla türetilmiş anahtarla şifrelenmiş olmalıdır.

- Parola türetimi Argon2id ile yapılmalıdır; parametreler (t, m, p) yapılandırılabilir ve makul
  güvenli varsayılanlara sahip olmalıdır.
- İçerik şifrelemesi AES-256-GCM ile yapılmalıdır; her yazımda taze (benzersiz) nonce kullanılmalı,
  aynı nonce+anahtar çifti asla yeniden kullanılmamalıdır.
- Bütünlük doğrulanmalıdır: kurcalanmış şifreli metin çözme denemesinde reddedilmeli (GCM etiketi).
- Anahtar sarmalama (envelope encryption) tercih edilmelidir: parola → KEK → DEK → içerik. Bu,
  parola değişiminin tüm veriyi yeniden şifrelemeyi gerektirmemesini sağlar.
- Depo dosyası ve dizini en az `600`/`700` izinlerine sahip olmalı ve atomik yazılmalıdır.

**Gerekçe**: Disk hırsızlığı, yedek sızıntısı ve izinsiz okuma, yerel kasa için birincil tehdittir;
şifreleme bunun için tek anlamlı savunmadır.

### IV. Geri Dönüş ve Kurtarılabilirlik (Reversibility & Recoverability)

Her yıkıcı veya biçim değiştiren işlem geri alınabilir olmalı ve kullanıcı asla kilitli kalmamalıdır.

- Düz metinden şifreli biçime göç, öncesinde yedek almalı ve başarısızlıkta özgün veriyi
  korumalıdır (atomik yazım + geri dönüş yolu).
- Göç tamamlandıktan sonra bile, kullanıcı doğrulamadıkça eski/düz metin yedek otomatik
  silinmemelidir.
- Parola unutulduğunda bir sıfırlama (reset) yolu bulunmalı; sıfırlama geri döndürülemez olduğundan
  açık uyarı ve yazılı onay ifadesi gerektirmelidir.
- Kilitli durum, hiçbir veriyi geri döndürülemez biçimde kaybettirmemelidir.

**Gerekçe**: Hedef kullanıcı geliştirici değildir; veri kaybı veya "kasadan çıkamama" kabul
edilemez bir kullanıcı deneyimi hatasıdır.

### V. Basitlik ve Teknoloji Disiplini (Simplicity & YAGNI)

Çözüm, mevcut mimariye oturmalı; gereksiz karmaşıklık ve bağımlılık eklenmemelidir.

- Linux-first: birincil hedef platform Linux'tur (masaüstü/sunucu, GPU yok). Diğer platformlar
  geriye dönük bozulmadan opsiyoneldir, kapsam dışıdır.
- Sunucu Python'dur; mevcut FastAPI + tek dosyalı yapı korunmalı, gereksiz çatı/oran katmanı
  eklenmemelidir.
- Yeni bağımlılık yalnız gerekçesi yazılarak eklenir; alternatifi standart kütüphaneyle
  çözülebiliyorsa bağımlılık eklenmez.
- Kriptografi asla "evde yapılmaz": yalnız olgun, denetlenmiş kütüphaneler kullanılır.

**Gerekçe**: Küçük, denetlenebilir bir kod tabanı hem güvenliği hem de bakımı kolaylaştırır;
gereksiz soyutlama, güvenlik açıklarının saklandığı yerdir.

### VI. Test Edilebilir Güvenlik (Testable Security)

Her güvenlik iddiası, otomatik veya tekrarlanabilir bir testle doğrulanabilir olmalıdır.

- Her gereksinim için test planı, ilgili testi ve beklenen sonucu belirtir.
- "Şifreli dosyada düz metin yok", "yanlış parola reddedilir", "kilitliyken hiçbir uç veri
  döndürmez" gibi iddialar otomatik testlerle kanıtlanmalıdır.
- Tehdit modeli açıkça yazılmalı; kapsam içi ve kapsam dışı tehditler ayrılmalıdır.
- Güvenlik düzeltmeleri, hatayı önce ortaya koyan test (fail-first) ile desteklenmelidir.

**Gerekçe**: Kanıtlanmamış güvenlik iddiası, güvenlik değildir. Test edilebilirlik, anayasayı
uygulanabilir kılar.

### VII. Kod Yazmayan Kullanıcı (Non-Developer First)

Ürün, geliştirici olmayan bir kullanıcı tarafından kod yazmadan kullanılabilmelidir.

- Kilit/aç, göç ve sıfırlama akışları panelden (tek tık/tek form) yapılabilmelidir.
- Hata mesajları Türkçe ve eyleme dönüktür; kullanıcıya ne yapacağını söyler.
- Kurulum, elle kripto yapılandırması veya komut satırı zorunluluğu gerektirmemelidir (CLI
  opsiyonel kolaylıktır, zorunluluk değildir).

**Gerekçe**: Ürünün varlık nedeni budur; güvenlik özelliği eklenirken bu kitle kaybedilmemelidir.

## Güvenlik Gereksinimleri

- **Kimlik doğrulama**: Panel, master parola ile oturum açar; kassa kilidi oturumun temelidir.
- **Oturum & otomatik kilit**: Hareketsizlik süresi yapılandırılabilir olmalı; süre dolduğunda
  kasa otomatik kilitlenmeli ve bellek içi anahtar materyali sıfırlanmalıdır.
- **OS kasası entegrasyonu (opsiyonel)**: `libsecret`/`secret-tool` varsa, kullanıcı parola
  yazmadan açma (unlock token) saklayabilmelidir. **Master parola asla OS kasasına yazılmaz.**
  `secret-tool` yoksa uygulama parolayla sorunsuz çalışmaya devam ETMELİDİR (sert bağımlılık yok).
- **Yanlış parola davranışı**: Denemeler sınırlandırılmalı (artan gecikme / oran sınırı); hata
  mesajı parolanın "yakın" olduğuna dair hiçbir bilgi sızdırmamalıdır.
- **Denetim (audit)**: Kilit/aç/göç/sıfırlama olayları sır içermeyen bir olay kaydına yazılmalıdır.
- **Kapsam dışı (açıkça belirtilir)**: Root/superuser erişimi, çalışırken bellek dökümü (memory
  forensics), keylogger, ele geçirilmiş OS, kripto kütüphanelerinin tedarik zinciri riskleri.

## Geliştirme İş Akışı ve Kalite Kapıları

- Değişiklikler Spec-Driven Development akışını izler: **constitution → specify → plan → tasks →
  implement**. Her görev ve plan maddesi, hizmet ettiği gereksinimi (FR-xxx) veya başarı ölçütünü
  (SC-xxx) belirtir (izlenebilirlik zorunludur).
- Kalite kapıları:
  - **Kapı 1 (Anayasa Uyumu)**: Plan, `Constitution Check` bölümünde bu ilkelerin her birini
    karşıladığını göstermelidir; ihlal varsa `Complexity Tracking` tablosunda gerekçelendirilmelidir.
  - **Kapı 2 (Test)**: Tehdit modeli ve test planı yazılmadan uygulamaya geçilmez. Güvenlikle
    ilgili görevler için test önce yazılır.
  - **Kapı 3 (Sır Denetimi)**: Hiçbir commit/log/yanıt düz metin sır içermemelidir; otomatik
    tarama (grep/CI kontrolü) bunu doğrular.
  - **Kapı 4 (Geri Dönüş)**: Göç/kilit ile ilgili her özellik, geri dönüş veya kurtarma yoluyla
    birlikte teslim edilir.
- Lisans MIT olarak korunur; proje açık kaynak kalır.

## Yönetişim

- Bu anayasa diğer tüm uygulama ve belgelerin üzerindedir; çatışmada anayasa kazanır.
- Değişiklik usulü: öneri → gerekçe → etkilenen ilkelerin/özelliklerin gözden geçirilmesi →
  sürüm artırımı → `Sync Impact Report` ile belgeleme. Sürüm numaralandırması anlamsaldır
  (MAJOR: geriye dönük uyumsuz ilke kaldırma/yeniden tanımlama; MINOR: yeni ilke/bölüm veya
  maddi genişleme; PATCH: anlam değiştirmeyen düzeltme).
- Uyum incelemesi: her plan ve her kod incelemesi, ilgili gereksinimlerin bu ilkelere uyduğunu
  doğrulamalıdır. İhlaller gerekçelendirilmedikçe kabul edilmez.
- Gerekçelendirme, `plan.md` içindeki `Complexity Tracking` tablosunda yazılı olmalıdır; tablo
  boşsa "ihlal yok" varsayılır.
- Çalışma zamanı rehberi ve mimari ayrıntılar `plan.md` ve `research` kararlarında tutulur; bu
  anayasa yalnız ilkeleri ve yönetişimi tanımlar.

**Sürüm**: 1.0.0 | **Kabul**: 2026-10-04 | **Son Değişiklik**: 2026-10-04
