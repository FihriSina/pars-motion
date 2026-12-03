# Pars Motion

**KDE paneli ve imleç efektleri için tek kontrol merkezi** · v0.1.12 · Deneysel ön sürüm · Plasma **6.3.6**

[English](README.md) · [Türkçe](README.tr.md) · [Deutsch](docs/QUICKSTART.md#deutsch) · [Français](docs/QUICKSTART.md#français) · [Español](docs/QUICKSTART.md#español)

Dolphin klasörü, Konsole imleci, Soft Gear, görev simgeleri, Wi-Fi, ses, Bluetooth, pano geçmişi, saat ve isteğe bağlı Control Station animasyonlarını yönetir. Başlatıcıya ve Panel Colorizer'a dokunmaz; yeni dock veya widget eklemez.

## Ayarlar simgesi tasarımları (v0.1.12)

Efektler > Ayarlar kartında Soft Gear (klasik), Gear, Cogwheel ve Settings arasında seçim yap. **Dene** ile önizle, **Simgeyi uygula** ile kaydet. Yeni üç stil sabit kare içinde tam merkezden döner (90°, 180°, 90°); 1250 ms açılış/kapanış, KDE animasyon hızıyla uyumlu. Boşta dönmez. Yeni stillerde simgeye özgü hover ölçeklemesi ve yukarı kaydırma uygulanmaz. Seçim `~/.config/pars-motion-gear.rc` dosyasında saklanır (XDG_CONFIG_HOME varsa orada). Kurulu önceki sürümden geçişte bir kez **Simgeleri güncelle** veya `pars-motion refresh-icons --yes` gerekir. CLI: `pars-motion gear-style gear` (veya `classic`, `cogwheel`, `settings`). Diğer efektlerin seçimi ve panel yerleşimi korunur.

## Panel simgeleri (v0.1.11)

V6/V7 katmanlı Dolphin klasörü tam boyutlu olarak geri getirildi. Dolphin açılırken kapak açılır ve belge yükselir; son pencere kapanırken belge geri çekilir (normal hızda 480/380 ms). Efekt açıkken başlatıcı ve çalışan pencere aynı özel çizimi kullanır. Ayarlar, Konsole ve Pano değişmedi. **Simgeleri güncelle** veya `pars-motion refresh-icons --yes` komutuyla uygula. Panel kısa süreli yeniden başlar; tercihler korunur.

## v0.1.8 yenilikleri

- **Efektler:** Fare ve imleç, uygulamalar, sistem tepsisi ve saat için küçük önizlemeli kartlar; arama, bölüm kısayolları ve sabit toplu işlem düğmeleri. Açıklamalar araç ipuçlarında.
- **Fast Shake Vector 0.1.2:** Kurulu çalışan eklentiye dokunulmaz. Eksikse paket içindeki C++ kaynaklarıyla kurulabilir. Material Cursors için özel 256 px SVG tabanlı görseller hazırlanabilir; uygulamaya göre imleç şekli değişimi korunur. Ayarlar penceresinde sallama eşiği, büyüme/küçülme süresi, büyük kalma süresi ve büyütme oranı düzenlenir.
- **Tümünü kur ve aç / Tümünü kapat:** Uyumlu panel ve imleç efektleri birlikte yönetilir. Tema ve panel yerleşimi değişmez. Eksik yerel eklenti derlenebilir; ilk kurulumda yeniden giriş gerekebilir. Yeni yerel efektlerde oturum açılışı ayrıca seçilir; var olan başlangıç tercihleri korunur, toplu kapatma bunları kapatır. Kısmi hatalar bildirilir.

### Günlük kullanım

Uygulamayı aç. Efektler sekmesinde imleç kartlarındaki anahtarlar anında çalışır. Panel kartlarındaki seçimler için **Paneli uygula** düğmesine bas. Bütün uyumlu efektleri birlikte kullanmak için üstteki **Tümünü kur ve aç** düğmesini seç. Ayarlar ve görünüm birbirinden ayrıdır. Yeni yerel kurulumdan sonra gerekirse oturumu kapatıp aç ve yeniden etkinleştir. Kurulu Vector eklentisi ve özel görseller güncelleme sırasında yeniden kurulmaz.


- **Capsule Scroll – Smooth Morph:** KWin 6.3.6 Wayland sistem geneli efekti, 220 ms geçiş, gri kapsül ve turkuaz yön çizgisi. Efektler bölümünde anında Aç/Kapat ve isteğe bağlı oturum açılışı kontrolü. Mevcut eklenti değiştirilmez.

- Açılışta doğrudan animasyon kartları gösterilir. Her kartın kendi önizlemesi, kısa açıklaması, Açık/Kapalı düğmesi ve kayıtlı/bekleyen durum bilgisi vardır.
- Arama, pencere genişliğine uyarlanan bir veya iki sütun ve üç bölüm: **Animasyonlar, Görünüm, Bakım**.
- **Türkçe, İngilizce, Almanca, Fransızca ve İspanyolca.** Üst çubuktan dili anında değiştir; seçimin kaydedilir. Varsayılan sistem dilidir. Desteklenmeyen dillerde İngilizce kullanılır. Teknik günlükler özgün dilindedir.
- Tek Kur/Kaydet düğmesi. Kaydedilecek değişiklik yoksa düğme pasiftir. Mevcut seçimlerin korunur; temiz kurulumda hiçbir animasyon otomatik seçilmez. İstersen Tümünü seç düğmesini kullan.
- Klasör rengi, saat fontu ve animasyonlar tek işlemle kaydedilebilir. Renk değişikliği de geri alınabilir. Sonradan bulunan, seçilmemiş modüller günlük ayar kaydında yüklenmez.
- Terminal açılmaz; parola kaydedilmez, sudoers düzenlenmez. Hazırlanmış animasyonlarda günlük değişiklikler parola veya Plasma yeniden başlatması gerektirmez.

## Kurulum / güncelleme

Yalnızca **Plasma 6.3.6** ile uyumludur. Farklı sürümlerde kurulum engellenir; önizlemeler kullanılabilir. Pardus/Debian'da eksikse bağımlılıkları kur:

```bash
sudo apt install python3-pyqt6 sudo fontconfig
```

İki yöntemden birini seç:

- **DEB:** Paket yöneticisinden dosyayı aç veya dosyanın klasöründe `sudo apt install ./pars-motion_0.1.12_all.deb` çalıştır.
- **ZIP:** Dosyayı çıkartıp `pars-motion` klasöründe normal kullanıcı olarak `bash install.sh` çalıştır.

Uygulama menüsünden **Pars Motion**'ı aç. Güncellemeden önce eski uygulamayı kapat; aynı kurulum yöntemini kullan. v0.1.4 ile hazırlanmış animasyonlar aynı QML bileşenlerini kullanır; yalnızca yeni arayüzü açman yeterlidir. Sistem dosyaları ancak açıkça uygularsan değişir.

## Nasıl kullanılır?

1. **Animasyonlar:** İstediğin simgeleri Açık konuma getir. Dene düğmeleri ve Wi-Fi/ses kaydırıcıları sadece örnek gösterir; gerçek sistem ayarlarını değiştirmez. Pano animasyonu gerçek pano geçmişi açılış/kapanışını takip eder ve kopyalama yapmaz.
2. **Görünüm:** Beş klasör renginden birini veya Otomatik'i seç. Google Sans Regular 11 pt kuruluysa saat için seçilebilir. Diğer animasyon katmanları KDE vurgu rengini veya Görünüm bölümünde seçtiğin özel rengi kullanır.
3. **Animasyonları kur / Değişiklikleri kaydet:** İlk kurulumda uygun yerleşik modüller birlikte hazırlanır; grafiksel yönetici izni ve Plasma yeniden başlatması gerekebilir. Hazırlanmış modüllerde sonraki aç/kapat, renk ve font seçimleri yaklaşık 2,5 saniyede yansır; parola istemez. İncele düğmesi kesin planı gösterir. Yeni bir modül, QML güncellemesi veya açıkça seçilen panel düzeni değişikliği ayrıca izin/yeniden başlatma gerektirebilir.

## Görünüm temaları (v0.1.8)

Görünüm bölümünde kurulu seçenekler otomatik listelenir; simge teması, imleç, pencere dekorasyonu, Plasma biçemi, Qt uygulama biçemi ve GTK teması ayrı ayrı seçilebilir. Önerilen profil:

- Simge teması: **Tela** (KDE Store #1279924)
- İmleç: **Material Cursors** (KDE Store #1346778); Capsule Scroll – Smooth Morph, KWin 6.3.6 Wayland için sistem geneli kaydırma efektidir. Efektler sekmesinden yönetilir; kurulu eklenti yeniden kullanılmaktadır.
- Pencere dekorasyonu: kullanıcının seçtiği KDE Store #2132516 bağlantısı
- Plasma biçemi: Ant-Dark Plasma biçemi (KDE Store #1464321)
- Qt uygulama biçemi: **Darkly** (kurulu Qt biçemleri arasından seçilir)
- GNOME/GTK: **Graphite-Blue-Light-Compact**
- KDE renk şeması: sistemde kurulu tüm `.colors` şemalarından seçilebilir.
- Animasyon vurgu rengi: KDE rengini otomatik takip edebilir veya kullanıcı özel HEX rengi / önerilen turkuaz, Nord mavi, adaçayı yeşili, okyanus mavisi ve gri paletlerinden birini seçebilir. Bu vurgu Dolphin, Konsole, Soft Gear, Wi-Fi, ses, Bluetooth ve pano katmanlarında kullanılır; Dolphin klasör paleti ayrıca seçilebilir.

Tela, Graphite GTK’nin gereksinimi olan Tela Circle ve Graphite GTK GitHub'dan yalnızca kullanıcı hesabına kurulabilir. Graphite'ın libadwaita bağlantısı kurulmadan önce mevcut GTK4 özelleştirmeleri yedeklenir. KDE Store #2132516 pencere dekorasyonunun başlığı bu derleme ortamında doğrulanamadığından uygulama verilen bağlantıyı ürün numarasıyla gösterir; Ant-Dark (#1464321) Plasma biçemi olarak doğrulanmıştır; kurulumdan sonra kurulu temalar listesine ekler. Global tema uygulaması kullanılmaz; panel ve masaüstü yerleşimi değiştirilmez.

Dolphin ve Konsole, seçili temanın asıl uygulama simgelerini kullanır. Soft Gear açıkken Sistem Ayarları için merkezlenmiş gri dişli çizilir; efekt kapalıyken tema simgesi geri gelir. Simge teması dosyaları değiştirilmez. Uygulama simgesi hicolor PNG/SVG boyutlarında kaydedilir ve KDE uygulama önbelleği paket kurulumunda yenilenir.

## Capsule Scroll

Efektler → Fare ve imleç → Capsule Scroll kartından Açık/Kapalı seç. Test ettikten sonra istersen oturum açılışında etkinleştir. Kapatınca otomatik başlangıç da kapatılır. Bu özellik panel Kaydet/Geri Al işlemlerinden bağımsızdır. Kurulu eklenti bulunursa yeniden derleme yapılmaz. Yeni kurulumda isteğe bağlı Kur düğmesi, eşleşen `kwin-dev`, `qt6-base-dev`, Qt6 Quick geliştirme başlıkları, `extra-cmake-modules`, `libepoxy-dev`, CMake ve C++ derleyicisi ile paket içindeki kaynağı derler. Kullanıcı hesabına kurar, otomatik etkinleştirmez; yeniden giriş gerekebilir. KWin yükseltmesinden veya yöneticiyi kaldırmadan önce efekti kapat.

## Bakım

- **Normal tepsi boyutuna dön:** Tam yüksekliğe göre ölçeklendirmeyi kapatır. Animasyonları ve diğer panel ayarlarını korur. Plasma yeniden başlatılabilir; yönetici parolası gerekmez.
- **Tercih edilen tepsi sırasını dene:** Wi-Fi, ses, Bluetooth, pano ve diğer uygulamalar için deneysel ayardır. Son sırayı Plasma belirler; Pardus Güncelleyici veya arka plan uygulamalarının kesin konumu garanti değildir. Simge boyutu değişmez.
- **Sistem Ayarları'nı sabitle:** İsteğe bağlı panel düzeni işlemi. Eski betikten geçişle birlikte ayrı ayarlar aracı kaldırılabilir; dosyaları kurtarma için korunur.
- **Eski betik kurulumundan geçiş:** Orijinal yedekleri kullanır. Yedekleri silme. [Geçiş kılavuzu](docs/MIGRATION.md).
- **Son işlemi geri al:** Kaydedilen önceki işlem durumuna döner; ilgili işlemdeki renk de geri alınır. Panel düzeni işlemlerinde daha sonraki panel değişiklikleri kaybolabilir; uygulama ayrıca uyarır.
- **Orijinal KDE simgelerini geri yükle:** Yönetilen sistem yamalarını kaldırır. Mevcut panel yerleşimi korunur. Yönetici izni gerekebilir. Plasma yükseltmesi veya uygulamayı kaldırmadan önce kullan.
- **Yarım kalan işlemi kurtar:** İşlem öncesi dosyaları geri getirir. Teknik bilgiler yerel olarak görüntülenebilir.

Yedekler `${XDG_STATE_HOME:-$HOME/.local/state}/pars-motion` klasöründe tutulur. Dil tercihi `${XDG_CONFIG_HOME:-$HOME/.config}/pars-motion-ui.json` dosyasındadır. Uygulama, dosya bütünlüğünü ve yedekleri kontrol eder; dışarıdan değiştirilmiş dosyaların üzerine yazmaz.

## İsteğe bağlı terminal komutları

```bash
pars-motion gui --lang tr
pars-motion status
pars-motion palette nord --transaction
pars-motion normal-tray-size
pars-motion undo
pars-motion restore
```

**Test ve sınırlar:** 79 otomatik test başarılı, altı grafik arayüz testi PyQt6 eksikliği nedeniyle atlandı. Canlı KDE ortamında arayüz ve QML çizimi doğrulanmadı. İlk kurulumda sistem QML dosyaları değiştiği için bilgisayardaki diğer kullanıcı hesapları da etkilenebilir. Sürüm Alpha'dır; şifresiz sudo ayarı veya saklanan parola yoktur. Control Station ayrıca kurulu olmalıdır. Google Sans pakete dahil değildir. [Test listesi](docs/TESTING.md) · [Lisans](LICENSE) · [Yayın kılavuzu](docs/RELEASE.md).
