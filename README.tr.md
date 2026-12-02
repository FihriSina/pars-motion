# Pars Motion

**Mevcut KDE paneli için animasyon yöneticisi** · v0.1.5 · Deneysel ön sürüm · Plasma **6.3.6**

[English](README.md) · [Türkçe](README.tr.md) · [Deutsch](docs/QUICKSTART.md#deutsch) · [Français](docs/QUICKSTART.md#français) · [Español](docs/QUICKSTART.md#español)

Dolphin klasörü, Konsole imleci, Soft Gear, görev simgeleri, Wi-Fi, ses, Bluetooth, pano geçmişi, saat ve isteğe bağlı Control Station animasyonlarını yönetir. Başlatıcıya ve Panel Colorizer'a dokunmaz; yeni dock veya widget eklemez.

## v0.1.5 yenilikleri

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

- **DEB:** Paket yöneticisinden dosyayı aç veya dosyanın klasöründe `sudo apt install ./pars-motion_0.1.5_all.deb` çalıştır.
- **ZIP:** Dosyayı çıkartıp `pars-motion` klasöründe normal kullanıcı olarak `bash install.sh` çalıştır.

Uygulama menüsünden **Pars Motion**'ı aç. Güncellemeden önce eski uygulamayı kapat; aynı kurulum yöntemini kullan. v0.1.4 ile hazırlanmış animasyonlar aynı QML bileşenlerini kullanır; yalnızca yeni arayüzü açman yeterlidir. Sistem dosyaları ancak açıkça uygularsan değişir.

## Nasıl kullanılır?

1. **Animasyonlar:** İstediğin simgeleri Açık konuma getir. Dene düğmeleri ve Wi-Fi/ses kaydırıcıları sadece örnek gösterir; gerçek sistem ayarlarını değiştirmez. Pano animasyonu gerçek pano geçmişi açılış/kapanışını takip eder ve kopyalama yapmaz.
2. **Görünüm:** Beş klasör renginden birini veya Otomatik'i seç. Google Sans Regular 11 pt kuruluysa saat için seçilebilir. Diğer simgeler sistem vurgu rengini kullanır.
3. **Animasyonları kur / Değişiklikleri kaydet:** İlk kurulumda uygun yerleşik modüller birlikte hazırlanır; grafiksel yönetici izni ve Plasma yeniden başlatması gerekebilir. Hazırlanmış modüllerde sonraki aç/kapat, renk ve font seçimleri yaklaşık 2,5 saniyede yansır; parola istemez. İncele düğmesi kesin planı gösterir. Yeni bir modül, QML güncellemesi veya açıkça seçilen panel düzeni değişikliği ayrıca izin/yeniden başlatma gerektirebilir.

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

**Test ve sınırlar:** 60 otomatik test başarılı, altı grafik arayüz testi PyQt6 eksikliği nedeniyle atlandı. Canlı KDE ortamında arayüz ve QML çizimi doğrulanmadı. İlk kurulumda sistem QML dosyaları değiştiği için bilgisayardaki diğer kullanıcı hesapları da etkilenebilir. Sürüm Alpha'dır; şifresiz sudo ayarı veya saklanan parola yoktur. Control Station ayrıca kurulu olmalıdır. Google Sans pakete dahil değildir. [Test listesi](docs/TESTING.md) · [Lisans](LICENSE) · [Yayın kılavuzu](docs/RELEASE.md).
