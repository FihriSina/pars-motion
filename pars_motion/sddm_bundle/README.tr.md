# Pars SDDM 1.0.11 — Tema uyumlu güç onay panelleri

Dokuz temanın kapatma, yeniden başlatma ve askıya alma onay pencereleri artık ilgili temanın kart rengi, kenarlığı, köşe yarıçapı, vurgu rengi ve düğme dilini kullanır. İşleme göre kapatma, yeniden başlatma veya uyku SVG simgesi gösterilir. Onay ve vazgeç davranışı, klavye odağı ve gerçek SDDM güç çağrıları korunur. `pars-motion sddm-themes install --yes` önce 18 yerel Qt greeter testi (SVG yükleme ve güç onay akışı dahil) çalıştırır. Etkin tema, servis, PAM ve oturum ayarları değişmez. Güncelleme öncesi bilinen QML dosyaları `.pars-sddm-1.0.11.bak` olarak saklanır. `pars-motion sddm-themes rollback --yes` önceki bilinen QML dosyalarını geri yükler; yeni kullanılmayan SVG dosyaları güvenli biçimde kalır. SDDM servisi yeniden başlatılmaz.

# Pars SDDM 1.0.6 — Dokuz tema

Pardus Flow Pure Slim 1.0.6 ayrı tema; özgün Pure 1.0.5 artık 1.0.7 olarak yalnızca kompakt parola alanıyla yerinde güncellenir. Pure yedekleri `.pars-sddm-1.0.7.bak`; diğer temaların mevcut yedekleri değişmez. Diğer yedi tema yerinde modernleştirildi. `pars-motion sddm-themes install --yes` önce 18 yerel greeter testi çalıştırır; onay olmadan sistem dosyaları değiştirilmez. Etkin tema, InputMethod, PAM ve oturum ayarları korunur. Güncellenen bilinen dosyaların yedeği `.pars-sddm-1.0.6.bak`; `pars-motion sddm-themes rollback --yes` bu dosyaları geri yükler, yeni temaları silmez ve seçili temayı değiştirmez. `restore --yes` önceki Pars dışı temayı seçer. Statik ön izlemeler tasarım görselleridir; gerçek greeter görüntüsü değildir.

# Pars SDDM 1.0.5 — Sekiz tema

Pardus Flow Signature ve Pardus Flow Pure eklendi. Mevcut alti tema aynen korunur. `pars-motion sddm-themes install --yes` oncesinde 16 yerel greeter testi. Alt+K klavye, Alt+S oturum, Alt+U diger kullanici. Aktif tema ve SDDM servisi degistirilmez. Canli on izleme ve onceki temaya donme secenegi korunur.

# Pars SDDM 1.0.4 — Altı tema

Pardus Fluent ve Pardus Flow eklendi. Dört eski tema dosyası değişmedi. Kurulum için `pars-motion sddm-themes install`; önce 12 yerel Qt greeter testi. Etkin tema değişmez. Flow klavye menüsü: Alt+K. Geri dönüş: önce eski temayı seç veya `pars-motion sddm-themes restore --yes`. Yeni temalar geri dönüş sırasında silinmez. Statik ön izlemeler tasarım konseptidir.

# Pars SDDM 1.0.3 — Klavye seçimi ve Pardus markalaması

Dört tema güncellendi. SDDM tarafından sunuluyorsa başlangıçta Türkçe Q, yoksa mevcut Türkçe düzen tercih edilir. Kullanıcının elle seçimi korunur. Satırlar fareyle seçilebilir; görünür Seç düğmesi ve klavye ile seçim desteklenir. Ekranda Pardus markası kullanılır. Greeter klavye arka ucu düzen değiştirmeyi desteklemiyorsa tema bunu etkinleştiremez; sistem ayarlarına dokunulmaz. Pars Motion içinden `pars-motion sddm-themes install` ile ön kontrol ve kurulum, `pars-motion sddm-themes rollback` ile bilinen önceki dosyaların geri yüklenmesi yapılabilir. Yedek eki `.pars-sddm-1.0.3.bak` olur. SDDM servisinin yeniden başlatılması gerekmez. Aşağıdaki 1.0.2 açıklaması tarihsel referanstır; eski kurulum komutlarını bu sürüm için kullanmayın.

# Pars SDDM 1.0.2 — Dört tema için kararlılık güncellemesi

Bu paket Pars Glass, Pars Neon, Anadolu Ufku ve Pars Minimal temalarının bilinen 1.0 / 1.0.1 sürümlerini günceller. Yeni tema tasarımı yüklemez; mevcut arka planlar, tema seçimleri ve Pars Motion dosyaları korunur.

## Düzeltmeler

- SDDM kullanıcısının fotoğrafı en-boy oranı korunarak ortadan kareye kırpılır ve gerçek dairesel maske ile çizilir. Yüklenemeyen fotoğrafta genel simge görünür. Canvas yalnızca kaynak veya boyut değiştiğinde yeniden çizilir; GPU shader veya yeni QML modülü gerekmez.
- Kullanıcı, oturum ve klavye seçim listeleri tema ile aynı koordinat uzayında, koyu renkli ve sınırlı boyutta açılır. Aşağıda yer yoksa yukarı açılır. Fare, kaydırma, yön tuşları, Enter ve Esc desteklenir.
- Klavye etiketi doğrudan SDDM'nin currentLayout değerinden türetilir. QML artık ComboBox içindeki geçici seçimi gerçek klavye durumu olarak göstermez. Desteklenmeyen klavye seçimi gizlenir. İngilizce veya Türkçe zorla seçilmez. Türkçe Q/F gibi farklı düzenler birbirine dönüştürülmez.
- Gerçek kullanıcı adı ve görünen ad ayrıdır. Oturum, saat, tarih ve Caps Lock bilgisi sistemden gelmeye devam eder. Kullanıcı değişince parola temizlenir. Başarısız giriş mesajı, parola temizlendikten sonra gösterilir. Güç işlemlerinde ayrı onay korunur.
- SDDM 0.21.0+git20250502.4fe234b-2 ile ilişkili upstream API (4fe234b) incelenmiştir. Bu sürümün Wayland greeter klavye arka ucu düzen değiştirmeyi desteklemez; oturum türünün Wayland olması ile greeter'ın Wayland çalışması farklıdır. Bu durumda temada sahte seçim gösterilmez. SDDM'nin sunduğu mevcut düzenler dışında yeni düzen eklenmez.

## Tek komut, yeniden başlatmadan

ZIP'i İndirilenler klasörüne kaydedin ve masaüstü terminalinde çalıştırın:

```bash
cd "$(xdg-user-dir DOWNLOAD)" && \
tmp=$(mktemp -d) && \
unzip -q Pars-SDDM-1.0.2.zip -d "$tmp" && \
cd "$tmp/Pars-SDDM-1.0.2" && \
bash install.sh
```

Kurucu önce mevcut dört dosyanın SHA256 değerlerini kontrol eder. Ardından kurulu `sddm-greeter-qt6` ile her temada iki ayrı test modu koşusu yürütür: yerel model yükleme ve sahte kullanıcı/klavye/oturum/giriş/güç modelleri. Bunlar ekran dışında (offscreen, yazılımsal çizim) yürütülür ve kullanılmayan, özel geçici bir soket adresine bağlanır. Gerçek parola, gerçek PAM doğrulaması veya gerçek güç işlemleri kullanılmaz. Testler başarı işareti vermeden hiçbir sistem dosyası değiştirilmez; zaman aşımı veya SDDM'nin gömülü temaya düşmesi başarı sayılmaz. Son aşamada yalnızca dört Main.qml dosyasını yazmak için sudo istenir.

Her dosyanın önceki hali `.pars-sddm-1.0.2.bak` olarak kendi tema dizininde saklanır. Bilinmeyen/değiştirilmiş sürümler, eksik dosyalar ve çakışan yedekler reddedilir. Yazma hatasında tamamlanmış değişiklikler geri alınır. Aktif tema seçimi, SDDM servisi, PAM, Wayland/X11, mevcut InputMethod= ayarı ve ses/animasyon uygulaması değiştirilmez. Otomatik oturum kapatma veya yeniden başlatma yapılmaz.

Otomatik kontroller başarılı olduğunda sonraki olağan oturum açma ekranı yeni kodu kullanır. İsteğe bağlı olarak, gerçek SDDM girişini değiştirmeden `bash preview.sh pars-anadolu` ile önizleme açılabilir. Bu gerekli değildir. Önizlemede gerçek parolanızı girmeyin.

## Geri dönüş

Paketi yeniden açıp içindeki `bash rollback.sh` komutunu çalıştırın. Önceki bilinen 1.0 veya 1.0.1 dosyaları geri yüklenir; yedekler korunur. SDDM servisi yeniden başlatılmaz. Acil durumda TTY (Ctrl+Alt+F3) üzerinden aynı işlem yapılabilir.

## Test kapsamı ve sınırları

Geliştirme ortamında Qt 6 ve SDDM greeter bulunmadığı, Debian/PyPI ağ erişimi olmadığı için burada gerçek Qt yürütmesi yapılmamıştır. 15 yerel test ve 540 hesaplanmış menü boyutlandırma/ekran kombinasyonu başarıyla geçmiştir. QML testleri pakette yer alır; bunların sonucu kurulumdan önce yerel bilgisayarda alınacaktır. Offscreen testler gerçek Wayland/X11 klavye kısayolları, fiziksel GPU veya PAM oturum açma davranışının kesin kanıtı değildir. PrtScr tuşuna özel herhangi bir işlem bu temalarda yoktur; klavye düzenini değiştiren gerçek sistem kısayolu ayrıca doğrulanmamıştır. Kullanıcının daha önce eklediği `InputMethod=` dosyası korunur. Bu ayarın etkin greeter üzerinde sonucu burada doğrulanmamıştır.

Kaynaklar: https://github.com/sddm/sddm/wiki/Theming ; https://github.com/sddm/sddm/blob/4fe234b/src/greeter/KeyboardModel.h ; https://github.com/sddm/sddm/blob/4fe234b/src/greeter/waylandkeyboardbackend.cpp ; https://doc.qt.io/qt-6.8/qml-qtquick-controls-popup.html ; https://doc.qt.io/qt-6/qml-qtquick-context2d.html
