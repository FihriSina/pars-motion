# Pars Motion

**Mevcut KDE paneli için animasyon yöneticisi** · v0.1.1 · Deneysel ön sürüm

[English README](README.md)

Dolphin'in katmanlı klasör animasyonu, Konsole imleci, Soft Gear, genel uygulama hareketleri, Control Station, Wi-Fi, ses, Bluetooth, pano ve saat animasyonlarını tek bir Qt6 masaüstü uygulamasında toplar. Başlatıcıya ve Panel Colorizer'a dokunmaz; yeni widget veya ikinci dock eklemez.

## Kurulum

Bu sürüm yalnızca **Plasma 6.3.6** için hazırlanmıştır. Pardus/Debian üzerinde gerekli paketler eksikse:

```bash
sudo apt install python3-pyqt6 konsole fontconfig
```

ZIP dosyasını çıkart, proje klasöründe terminal aç:

```bash
bash install.sh
```

Uygulama menüsünden **Pars Motion**'ı aç veya `~/.local/bin/pars-motion gui --lang tr` komutunu kullan. Alternatif olarak sunulan `.deb` paketini paket yöneticisiyle kurabilirsin; iki kurulum yönteminden yalnızca birini seç.

Kurulum betiği animasyonları etkinleştirmez. Uygulamayı kullanıcı hesabına kurar; sistem QML dosyaları ancak **Animasyonları uygula** onayıyla değişir.

## Kullanım

- İstediğin animasyonları işaretle. Her biri ayrı seçilebilir.
- Dolphin için otomatik renk eşleştirmesi veya Turkuaz, Nord Blue, Sage Green, Ocean Blue ve Soft Grey paletlerinden birini seç. **Yalnız rengi kaydet** seçeneği kurulu klasörün rengini birkaç saniye içinde değiştirmeyi hedefler.
- Saatte kuruluysa Google Sans Regular 11 pt kullan; yoksa mevcut font korunur. Yatay standart saat-dakika biçiminde kayan rakamlar gösterilir.
- **Değişiklikleri incele** ile kurulumu önceden denetle. Bu işlem hiçbir sistem dosyasını yazmaz.
- Sistem Ayarları'nın mevcut görev yöneticisine otomatik sabitlenmesini seçebilirsin. Birden fazla hedef panel belirsizliği varsa uygulama durur; otomatik sabitlemeyi kapatıp mevcut simgeyi elle sabitleyebilirsin.
- **Animasyonları uygula** düğmesine bas. Konsole'da sudo parolanı gir; Plasma kısa süreliğine yeniden başlatılır. Sonuç terminalini kapatınca arayüzü yenile.

Otomatik renk modu: HSV tonu 65–155° yeşil; 155–190° turkuaz; 190–260° mavi (doygunluk %52'nin altındaysa Nord Blue, değilse Ocean Blue); düşük doygunluk ve diğer renk aileleri gri. Diğer aktif simgeler sistemin gerçek vurgu rengini kullanır.

## Daha önceki terminal betiklerinden geçiş

Önceki PARS V2–V7, Soft Gear ve Dynamic Tray kurulumları algılanırsa **Önceki PARS betiklerini orijinal yedeklerden taşı** seçeneğini kullan. Uygulama bilinen yedek klasörlerinden temiz dosyaları arar. Bulamazsa değişiklik yapmaz. İlk bağımsız Animated System Settings widget'ı hedef panelde bulunuyorsa, taşıma ve otomatik sabitleme açıkken panelden kaldırılır; dosyaları ve panel yedeği kurtarma için korunur. Seçilmeyen eski bileşenler olduğu gibi kalır. [Ayrıntılı geçiş kılavuzu](docs/MIGRATION.md).

## Geri alma ve sınırlar

- **Orijinalleri geri yükle:** Yönetilen QML dosyalarını eski durumuna getirir. Sonradan yaptığın panel yerleşimini ve sabitlenmiş uygulamaları değiştirmez.
- `pars-motion undo`: Son başarılı işlemi geri alır. İşlem panel düzenini değiştirdiyse `--restore-panel` ayrıca gerekir; sonraki panel değişikliklerini de geri alabilir.
- `pars-motion recover`: Yarım kalan işlemi kurtarır. Gerektiğinde `--restore-panel` ile kaydedilen panel düzeni geri yüklenir.
- `pars-motion palette nord` ve `pars-motion palette auto`: Terminalden renk seçimi.
- `pars-motion status`: Durum ve uyumluluk bilgileri.

**Önemli:** Sistem dosyaları üzerinde çalıştığı için sudo gereklidir ve değişiklikler bilgisayardaki diğer Plasma kullanıcılarını da etkileyebilir. Uygulama yalnızca bilinen QML dosyalarını yazar, yedek alır ve özetleri doğrular. Plasma'yı yükseltmeden önce orijinalleri geri yükle. Dışarıdan değişmiş dosya tespit edilirse program yazmayı reddeder. Önceki betikler gerçek bilgisayarda çalıştırılmış olsa da bu birleştirilmiş uygulama henüz canlı KDE oturumunda denenmemiştir. 22 otomatik test sentetik örnek dosyalar ve simüle edilmiş dosya sistemi üzerinde çalıştırılmıştır. [Canlı test listesi](docs/TESTING.md).

Kaldırmadan önce orijinalleri geri yükle; sonra `bash uninstall.sh` ya da `.deb` kullandıysan paket yöneticisini kullan. Yedekler ve tercihler silinmez.

[Kaynak kodu ve mimari](docs/ARCHITECTURE.md) · [Lisans](LICENSE) · [Upstream katkıları](NOTICE.md)

### v0.1.1 pano animasyonu

Yeni pano geçmişi kaydı veya en üst kaydın değişmesiyle belgeler merkeze kayar, vurgu rengi ve çizilen onay belirir, ardından geri döner. Pano içeriği animasyon için okunmaz. Pano simgesi görünür olmalıdır; aynı içeriğin tekrar kopyalanması KDE yeni bir olay üretmezse animasyonu tetiklemeyebilir. Güncellemeden sonra mevcut animasyon seçiminizi yeniden uygulayın.
