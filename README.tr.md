# Pars Motion

**Mevcut KDE paneli için animasyon yöneticisi** · v0.1.4 · Deneysel ön sürüm

[English README](README.md)

Dolphin'in katmanlı klasör animasyonu, Konsole imleci, Soft Gear, genel uygulama hareketleri, Control Station, Wi-Fi, ses, Bluetooth, pano ve saat animasyonlarını tek bir Qt6 masaüstü uygulamasında toplar. Başlatıcıya ve Panel Colorizer'a dokunmaz; yeni widget veya ikinci dock eklemez.

## v0.1.4: parola ve boyut düzeltmesi

Yeni paketi eski sürümün üzerine kur. Pars Motion'u yeniden aç. **Sistem tepsisi > Normal simge boyutuna dön** düğmesi önceki sürümün tam yüksekliğe göre ölçeklendirmesini kapatır. Bu işlem animasyonları, sabit uygulamaları ve sıralamayı değiştirmez. Plasma yeniden başlar, yönetici parolası gerekmez.

Mevcut animasyonları seçip bir kez **Uygula**. Uygun yerleşik KDE modülleri birlikte hazırlanır. Control Station yalnızca seçilirse hazırlanır. Sistem dosyaları ilk kez veya yeni sürümde değişecekse grafiksel parola penceresi açılabilir; Konsole açılmaz. Hazır modüllerde sonraki aç/kapat ve renk seçimleri yalnızca kullanıcı ayarlarına yazılır ve yaklaşık 2,5 saniyede yansır. Yönetici parolası saklanmaz, sudo güvenlik ayarları değiştirilmez. Orijinal sistem dosyalarına tam dönüş veya yeni QML güncellemesi yine izin gerektirebilir.

## Kurulum

Bu sürüm yalnızca **Plasma 6.3.6** için hazırlanmıştır. Pardus/Debian üzerinde gerekli paketler eksikse:

```bash
sudo apt install python3-pyqt6 fontconfig sudo
```

ZIP dosyasını çıkart, proje klasöründe terminal aç:

```bash
bash install.sh
```

Uygulama menüsünden **Pars Motion**'ı aç veya `~/.local/bin/pars-motion gui --lang tr` komutunu kullan. Alternatif olarak sunulan `.deb` paketini paket yöneticisiyle kurabilirsin; iki kurulum yönteminden yalnızca birini seç.

Kurulum betiği animasyonları etkinleştirmez. Uygulamayı kullanıcı hesabına kurar; sistem QML dosyaları ancak **Animasyonları uygula** onayıyla değişir.

## Yeni arayüz: 3 adımda kullan

1. **Seç:** Soldaki kategorilerden istediğin animasyonları işaretle. İlk açılışta kullanılabilir animasyonlar önerilir; seçili olmak kurulu olmak değildir. Önceden yönetilen seçimlerin korunur.
2. **Dene:** Her animasyonun kendi önizlemesi vardır. Wi-Fi ve ses kaydırıcıları sadece örnek seviyeleri değiştirir; gerçek bağlantıya veya ses ayarına dokunmaz.
3. **Uygula:** Alt bölümdeki **Değişiklikleri incele** ile kurulacak, kaldırılacak ve korunacak animasyonları gör. **Değişiklikleri uygula** seçeneğini onayla. Sistem dosyaları ilk kez hazırlanırken grafiksel yönetici izni istenebilir. Sonraki aç/kapat ve renk değişiklikleri parola veya Plasma yeniden başlatması gerektirmez. Sonuç uygulamada gösterilir.

| Bölüm | İçerik |
|---|---|
| Genel bakış | Kullanılabilir / kurulu / seçili sayıları, kısa başlangıç kılavuzu |
| Uygulama simgeleri | Dolphin, Konsole, Soft Gear, genel simge hareketleri ve isteğe bağlı Control Station |
| Sistem tepsisi | Wi-Fi, ses, Bluetooth, pano geçmişi ve isteğe bağlı tepsi düzeni |
| Renkler ve saat | Beş Dolphin paleti ve otomatik renk; Google Sans Regular 11 pt ve kayan saat rakamları |
| Yedekleme ve yardım | Eski betiklerden geçiş, son işlemi geri alma, orijinal simgeler, kurtarma ve teknik bilgiler |

Pano animasyonu artık pano geçmişi penceresinin açılıp kapanmasını takip eder. Pencere açıldığında belge katmanları ayrılır; kapanınca toparlanır. Kopyalama gerçekleştirmez veya pano içeriğini okumaz.

**Tepsi yerleşimi:** Wi-Fi → Ses → Bluetooth → Pano → diğer uygulamalar hedefi deneysel bir yapılandırma seçeneğidir. Mevcut uygun temel simgeleri görünür yapar; boyutları değiştirmez, ancak KDE'nin kendi sıralaması nedeniyle bu kesin dizilimi veya Pardus Güncelleyici'nin konumunu garanti etmez. Mevcut düzenini korumak için bu seçeneği kapalı bırakabilirsin. Otomatik Sistem Ayarları sabitleme de isteğe bağlıdır; eski betik algılandığında önerilebilir.

Renkler ve saat bölümündeki **Yalnızca rengi kaydet** düğmesi, uygulamanın yönettiği Dolphin animasyonu varsa yeniden başlatmadan paleti değiştirir. Google Sans yoksa mevcut saat fontu korunur.

Otomatik renk modu: HSV tonu 65–155° yeşil; 155–190° turkuaz; 190–260° mavi (doygunluk %52'nin altındaysa Nord Blue, değilse Ocean Blue); düşük doygunluk ve diğer renk aileleri gri. Diğer aktif simgeler sistemin gerçek vurgu rengini kullanır.

## Daha önceki terminal betiklerinden geçiş

Önceki PARS V2–V7, Soft Gear ve Dynamic Tray kurulumları algılanırsa **Eski betikleri orijinal yedeklerden bu uygulamaya taşı** seçeneğini kullan. Uygulama bilinen yedek klasörlerinden temiz dosyaları arar. Bulamazsa değişiklik yapmaz. İlk bağımsız Animated System Settings widget'ı hedef panelde bulunuyorsa, taşıma ve otomatik sabitleme açıkken panelden kaldırılır; dosyaları ve panel yedeği kurtarma için korunur. Seçilmeyen eski bileşenler olduğu gibi kalır. [Ayrıntılı geçiş kılavuzu](docs/MIGRATION.md).

## Geri alma ve sınırlar

- **Orijinal simgeleri geri yükle:** Yönetilen QML dosyalarını eski durumuna getirir. Sonradan yaptığın panel yerleşimini ve sabitlenmiş uygulamaları değiştirmez.
- `pars-motion undo`: Son başarılı işlemi geri alır. İşlem panel düzenini değiştirdiyse `--restore-panel` ayrıca gerekir; sonraki panel değişikliklerini de geri alabilir.
- `pars-motion recover`: Yarım kalan işlemi kurtarır. Gerektiğinde `--restore-panel` ile kaydedilen panel düzeni geri yüklenir.
- `pars-motion palette nord` ve `pars-motion palette auto`: Terminalden renk seçimi.
- `pars-motion status`: Durum ve uyumluluk bilgileri.

**Önemli:** Sistem dosyaları üzerinde çalıştığı için sudo gereklidir ve değişiklikler bilgisayardaki diğer Plasma kullanıcılarını da etkileyebilir. Uygulama yalnızca bilinen QML dosyalarını yazar, yedek alır ve özetleri doğrular. Plasma'yı yükseltmeden önce orijinalleri geri yükle. Dışarıdan değişmiş dosya tespit edilirse program yazmayı reddeder. Önceki betikler gerçek bilgisayarda çalıştırılmış olsa da bu birleştirilmiş uygulama henüz canlı KDE oturumunda denenmemiştir. 46 otomatik test başarılıdır. PyQt6 bulunmadığı için 3 ek grafik arayüz testi atlanmıştır; gerçek KDE oturumunda görsel doğrulama yapılmamıştır. [Canlı test listesi](docs/TESTING.md).

Kaldırmadan önce orijinalleri geri yükle; sonra `bash uninstall.sh` ya da `.deb` kullandıysan paket yöneticisini kullan. Yedekler ve tercihler silinmez.

[Kaynak kodu ve mimari](docs/ARCHITECTURE.md) · [Lisans](LICENSE) · [Upstream katkıları](NOTICE.md)

### v0.1.3 sürüm notları

Yeni kategorili arayüz, bağımsız önizlemeler, seçili/kurulu ayrımı, anlaşılır işlem özeti ve doğrudan son işlemi geri alma. Pano simgesi gerçek geçmiş penceresinin açılış/kapanışına bağlıdır. Güncel QML dosyalarını etkinleştirmek için mevcut animasyon seçimini yeniden uygula. Eski sürümü kaldırmadan üzerine güncelleyebilirsin (aynı kurulum yöntemiyle).
