# Pars Motion 0.1.164 - sinirli coklu pencere acilis kontrolu

0.1.163 canli kaydinda iki Zen Browser penceresi 1. masaustunde ayni genel baslikla bekliyordu; son yayinlanan rapor 2,176. saniyedeydi, son envanter degildi. Kesin baslik ve tek kalan genel baslikli aday eslestirmesi korunur. Yalniz eslesmemis coklu pencere hedefleri varsa, acilista bir kez 8. saniyede calisan tek atisli KWin zamanlayicisi kullanilir. Ayni gozlemcinin kullanilmis ve takip disi birakilmis pencereleri korunur; yerlestirilen pencereye yeniden konum uygulanmaz. Surekli zamanlayici, geometri dayatmasi, ek otomatik oturum geri yukleme veya iki belirsiz pencere arasinda tahmin yoktur. Bekleyen adaylarda baslik, hazirlik veya ekran bilgisi degismisse geometri, etkinlik ve ekran sinyalleri de yeniden degerlendirmeyi tetikleyebilir. Rapora gecen sure, kontrol durumu ve hazirlik bilgileri eklenir. Mevcut 30 saniyelik sure, elle Apply, orantili ekran donusumu, KDE uygulama baslatma sorumlulugu, kullanici hareket korumasi ve kalici kural davranisi korunur. Iki pencere de genel baslikta kalirsa eslestirme yine tamamlanmayabilir. Canli KDE/Zen testi gereklidir; gecici acilis hareketinin tamamen kalkmasi garanti edilmez.

# Pars Motion 0.1.163 - kalan tarayici penceresi ve eszamansiz geometri dogrulamasi

Diger hedeflerin her biri kesin baslikla eslesmisse, tek eslesmemis aday kaliyor ve basligi tum kayitli basliklarin ortak uygulama son ekiyle (ornegin Zen Browser) ayniysa, pencere kayitli kardes/hedef masaustu ve dogru ekran uzerindeyken tek seferlik hedef masaustu ve geometri atamasi yapilabilir. Harici masaustu degisikligi ve elle tasima korumalari ile 0.1.162 uyumlu masaustu yedek eslestirmesi korunur. Acikca hazir olmayan coklu pencereler hazir olma sinyalini bekler. Mevcut 30 saniyelik surede eszamansiz geometri sinyalleri salt okunur izlenir; geometri tekrar yazilmaz. `geometry_status` ve `unverified_geometry`, istek gonderilmesiyle dogrulanan yerlesimi ayirir. Orantili ekran geometrisi, KDE uygulama baslatma sorumlulugu ve kayitli duzen korunur. Genel baslikli elle acilan bir pencere, acilis gozlemi sirasinda tek kalan kayitli pencereyle karisabilir. Surekli zamanlayici, ek yerlestirme denemesi, kalici kural veya tarayici verisi degisikligi yoktur. Gecici pencere hareketini KDE/Wayland davranisi nedeniyle tamamen onleme garantisi yoktur. Canli test gereklidir.

# Pars Motion 0.1.162 - masaüstüyle uyumlu çoklu pencere eşleştirmesi

Kayıtlı benzersiz masaüstüne dışarıdan atanan çoklu uygulama penceresi hemen takip dışı bırakılmaz. Önce kesin başlıklar eşleştirilir. Diğer hedefler başarıyla yerleşmişse ve doğru masaüstü/ekranda tek eşleşmemiş aday kalmışsa, pencereye yalnızca bir kez geometri uygulanabilir. Elle taşıma/boyutlandırma ve uyumsuz ya da sonradan farklı masaüstüne atama korunur. KWin sinyali atamayı kimin yaptığını belirtmez; açılış gözlemi sırasında elle doğru kayıtlı masaüstüne gönderilen pencereye de bir kez geometri uygulanabilir. Masaüstü değiştirilmez. Mevcut orantılı geometri dönüşümü ve 30 saniyelik süre korunur. Günlüğe kayıtlı/güncel ekran ve kayıtlı/hesaplanan/anlık pencere geometrileri eklenir. Tarayıcı sekmeleri geri yüklenmez, yeni pencere açılmaz. Canlı KDE/Zen testi gereklidir.

# Pars Motion 0.1.161 - geç açılan pencereler ve teşhis

Yalnızca oturum açılışındaki gözlem süresi 8 saniyeden 30 saniyeye çıkarıldı. Aynı uygulamanın ayrı pencereleri benzersiz başlıkla eşleştirilir. Hazır olma, görünürlük, rol ve uygunluk sinyalleri henüz eşleşmemiş pencerelerin yeniden değerlendirilmesini sağlar. `observed_windows` alanında kayıtlı uygulamalara ait sınırlı yerel teşhis bilgileri yer alır. Yerleştirilen veya kullanıcı tarafından hareket ettirilen pencerelere yeniden müdahale edilmez; harici masaüstü değişiklikleri de korunur. KWin zamanlayıcısı, geometri döngüsü, ek yerleştirme denemesi, uygulama başlatma veya kalıcı kural eklenmedi. Elle Apply tek geçiştir. Eksik tarayıcı pencerelerinin açılması KDE ve tarayıcının sorumluluğundadır. Tarayıcı verisi, kayıtlı düzen, otomatik başlatma dosyası ve ilgisiz özellikler değişmez. Canlı KDE/Zen testi gereklidir.

# 0.1.160 - olay tabanli oturum yerlesimi

KDE otomatik baslatma dosyasindaki hatali satir sonlari duzeltildi. Mevcut kurulumda `pars-motion window-layout repair-autostart --yes` komutu kayitli duzeni koruyarak dosyayi ve dogrulama ozetini onarir. Sekiz saniyelik acilis gozleminde KWin pencere ve kimlik olaylariyla her eslesen pencere en fazla bir kez yerlestirilir. KWin zamanlayicisi, tekrarlanan konum dayatmasi, uygulama baslatma veya kalici kural yoktur. Bekleme ayri Python surecindedir. Belirsiz coklu pencere basliklari atlanir. Bu kisa sure icinde elle acilan eslesen pencereler de tasinabilir; sonrasinda tasinmaz. Tarayici oturum icerigi tarayicinin sorumlulugundadir. Canli test gereklidir.

# 0.1.159 - tek geçişli oturum yerleşimi

Oturum modu KDE açılışında yalnızca bir kez yerleştirir; ek zamanlayıcı, yeniden deneme ve uygulama başlatma yoktur. Zaten doğru masaüstü/ekran atamaları tekrar yazılmaz. KWin betiği işi biter bitmez kaldırılır. Geç açılan pencereler gerekirse `pars-motion window-layout apply --yes` ile elle yerleştirilebilir. Kayıtlı yerleşim ve Pars Reveal korunur. Uygulamalar kendi oturum içeriklerini geri yükler. Canlı KDE testi gereklidir.

# 0.1.158 - toplu güncelleme

0.1.157 sürümünde çalışan Pars Reveal uygulaması davranış değişikliği olmadan korunmuştur. Serbest kenarlıksız pencerelerde içerik sabit kalır; uygun döşenmiş, büyütülmüş veya ekran köşesine oturan pencereler başlığın boşalttığı alanı kullanır. Orijinal Aurorae teması ve düğmeleri korunur. Paket güncellemesi mevcut doğrulanmış uyarlamayı yeniden derlemez veya değiştirmez; pencere kayıtlarına, grafik ve açılış ayarlarına dokunmaz. Yalnızca bu güncelleme için ayarları tekrar uygulamak veya oturumu kapatmak gerekmez. Pars Reveal deneysel bir özelliktir; ayrıntılar `docs/TITLEBAR.md` dosyasındadır.

# 0.1.157 - Pars Reveal köşe teması

Ekranın iki dik kenarına oturan kenarlıksız Wayland pencereleri, gerçek KWin döşeme kaydı olmasa da başlığın boşalttığı alanı kullanabilir. Serbest pencerelerin içerik alanı sabit kalır. Yalnızca geometriyi okuyan Qt yardımcı modülü, Kaydet ve uygula sırasında yerel olarak derlenir ve ayrı bir QML denetiminden geçer. Derleme başarısız olursa önceki uyarlama korunur. Pencere yerleşimi değişmez. Oturumu kapatıp açmak gerekir. Ayrıntılar: `docs/TITLEBAR.md`.

# 0.1.156 - Reveal bulanıklık maskesi ve kenar teşhisi

Kenarlıksız normal pencerelerde başlık gizlendiğinde dekorasyonun bulanıklık maskesi temizlenir. `pars-motion titlebar inspect` gerçek KWin döşeme durumunu ve kenar temasını yalnızca okur. Görünüm bölümünden Kaydet ve uygula ile güncelle, ardından oturumu kapatıp aç. Ayrıntılar: `docs/TITLEBAR.md`.

# 0.1.155 - uyarlanabilir Reveal ve sade arayüz

Serbest duran kenarlıksız pencerelerde başlık animasyonla gizlenir; içerik alanı sabit kalır. Kenara sabitlenmiş veya büyütülmüş pencereler boşalan alanı kullanabilir. Görünüm bölümünde tek etkinleştirme kutusu ve Kaydet ve uygula düğmesi kullanılır. Uyumluluk ve QML söz dizimi otomatik denetlenir; eski doğrulanmış uyarlama yedeklenir. Oturumu kapatıp açmak gerekir. Ayrıntılar: [docs/TITLEBAR.md](docs/TITLEBAR.md).

# 0.1.154 - Reveal ayarlari ve oturum yerlesimi

Etkin Aurorae uyarlamasinin ayarlari sonraki oturum icin degistirilebilir. Yalnizca buyutulmus pencere secenegi kaldirildiginda uygun kenarliksiz normal pencerelerde de tam gizleme denenebilir. KDE uygulamalari baslatir; 3,5 saniyelik sinirli ek yerlesim daha once yerlestirilen pencereyi yeniden tasimaz. Canli masaustu testi gereklidir.

# 0.1.153 - deneysel tam başlık gizleme

Görünüm > Pars Reveal: büyütülmüş Aurorae pencerelerinde orijinal düğmeler ve tema korunarak başlığın tamamı gizlenebilir. 3 mantıksal piksel fare algılama alanı kalır; içerik her geçişte bir kez yeniden boyutlanır. Sabit yükseklikli mod da seçilebilir. Yerel QML denetimi ve oturum kapatıp açma gerekir. [docs/TITLEBAR.md](docs/TITLEBAR.md).

# 0.1.152 — Aurorae görsel başlık animasyonu (deneysel)

Görünüm → Pars Reveal, mevcut Aurorae SVG temasını korur. Pencere içeriğinin yeniden boyutlanmaması için başlık yüksekliği sabittir; yalnızca metin ve düğmeler kayarak saydamlaşır, boş arka plan şeridi kalır. Yerel QML söz dizimi denetimi gereklidir. Etkinleştirme ve kapatma sonraki oturumda geçerli olur. Ayrıntılar: [docs/TITLEBAR.md](docs/TITLEBAR.md). Güncelleme kendiliğinden temayı değiştirmez.

# 0.1.151 — daha güvenli oturum yerleşimi

Uygulamaları ve web uygulamalarını yalnızca KDE/uygulama oturum mekanizması açar. Pars Motion konumu bir kez uygular; kısa ek süre yalnızca yeni açılan pencereler içindir. Kayıtlı yerleşim güncel ekran ölçeğine uyarlanır. Eski kayıtlar korunur. Kapatılan pencereyi unutmak için düzeni yeniden kaydet. Çift açılmaları önlemek için eksik uygulamaları başlatma seçeneği kapatıldı. Pars Reveal, KWin işlem ortamına erişim engellendiğinde oturum eklenti yolunu kontrol eder; açık onayla etkinleştirme sırasında gerçek dekorasyonu doğrular. Deneyseldir.

# Pars Reveal (0.1.150, deneysel)

Görünüm → Pars Reveal: KWin tarafından çizilen pencere başlıklarında kayarak ve saydamlaşarak gizlenme. Modül ayrıca derlenir; varsayılan kapalıdır. İlk testte yalnızca büyütülmüş pencerelerde gizleme seçilidir. Eski dekorasyon bilgisi yedeklenir ve kapatınca geri getirilir. Uygulama kendi başlığını çiziyorsa müdahale edilmez. Ayrıntılar: [docs/TITLEBAR.md](docs/TITLEBAR.md).

# Pencere yerleşimi — güvenli çoklu pencere geri yükleme (0.1.149)

Session mode now matches restored windows one-to-one. Exact window titles and desktop-entry identities are preferred; saved instance order is stronger than temporary startup geometry. A single restored browser window is no longer moved into another saved window's slot.

- Multiple windows from the same app remain separate. Distinct PWA desktop entries remain separate from their parent browser.
- If the optional missing-app launch is enabled, Pars Motion starts an app only when KDE restored none of its windows, and starts it once. It never launches a second copy just because one of several windows is missing. The app itself must restore its additional windows, tabs and documents.
- No KWin keyboard shortcuts, Super-key bindings, virtual desktop definitions, GRUB, Plymouth, initramfs or browser profile settings are changed.

# Pencere yerleşimi — tüm uygulamalarda çoklu pencere geri yükleme (0.1.148)

Oturum modu, KWin üzerinden tarayıcılar, ayrılmış sekmeler, yüklenmiş web uygulamaları/PWA'lar ve diğer normal KDE uygulamalarının pencerelerini uygulamadan bağımsız biçimde kaydeder. Öncelikle masaüstü dosyası kimliği, yoksa pencere sınıfı/kaynak adı kullanılır. Aynı uygulamanın birden fazla penceresi ayrı ayrı saklanır.

- **Önceki oturumu geri yükle:** Kaydet düğmesi, o anda açık pencerelerle önceki kaydın yerini alır. Konum, boyut, ekran ve sanal masaüstü KDE oturumundan sonra bir kez uygulanır.
- **Aynı uygulamanın ayrı pencerelerini kaydet:** Varsayılan olarak açıktır. Ayrılmış tarayıcı sekmeleri ve aynı uygulamanın diğer pencereleri ayrı kaydedilir.
- **KDE'nin geri açmadığı uygulamaları başlat:** İsteğe bağlıdır. Açık olduğunda eksik uygulamalar XDG masaüstü başlatıcılarıyla açılır ve KWin pencereleri beklenir. Zen/Brave'e özel kod kullanılmaz. `gtk-launch` yoksa doğrulanmış masaüstü `Exec` komutu kabuk kullanmadan çalıştırılır.
- **Uygulama içeriği:** Pars Motion yalnızca pencere geometrisini yönetir. Belgeler, tarayıcı sekmeleri, URL'ler ve PWA durumu için ilgili uygulamanın kendi önceki oturumu geri yükleme ayarı açık olmalıdır.
- **Kapatılan pencereleri unut:** Geri gelmesini istemediğin pencereleri kapat, ardından Kaydet düğmesine yeniden bas. Yeni kayıt eski listenin yerini alır. Tek seferlik oturum modu sonradan elle açılan pencerelere eski konumu uygulamaz.
- **Kalıcı KWin kuralları:** Tekil uygulama kimlikleri için ayrı ve isteğe bağlı bir moddur. Aynı uygulamanın birden fazla penceresi için önerilmez.
- Uygulama açılışı sınırlı süre beklenir; geri açılamayan uygulama/pencereler giriş işlemini süresiz bekletmek yerine raporlanır. Sürekli arka plan izleme servisi kurulmaz.

# Pars Motion 0.1.140 — sessiz açılış ve kapanış denetimi

- 0.1.138 döneminde kurulan V9'a özgü terminal renk yardımcısının V10 tema etkinleştirmesini engellemesine neden olan geçiş hatasını düzeltir. Yalnızca bilinen 1.401 baytlık dosyanın birebir eşleşmesi kabul edilir; değiştirilmiş veya bilinmeyen dosyalar reddedilir.
- Standart / Full HD açılır listesindeki seçili satırın hem koyu hem açık arayüzde okunmasını sağlar; seçili ve üzerine gelinmiş durumlar için ön plan/arka plan kontrastı açıkça tanımlanır.
- Uygulama yükseltmesi mevcut GRUB temasını ve Plymouth simgesini değiştirmez. V10 temasını uygulamak kullanıcı tarafından ayrıca başlatılır; otomatik yeniden başlatma yapılmaz.

# Pars Motion 0.1.138 — GRUB geri sayım çubuğu ve sessiz açılış/kapanış

- Standart ve Full HD çözünürlüklerdeki 12 tema profilinin (10 ana tema ve iki referans tema) tamamına yerel `__timeout__` ilerleme çubuğu eklendi. Çubuk mevcut beş saniyelik otomatik başlatma süresince dolar; süre ve açılış girdileri değiştirilmez.
- Değişmez V10 tema varlıkları ve denetimli V9→V10 geçişi eklendi. Geri alma için V9 temaları diskte korunur; uygulama yükseltmesi etkin temayı kendiliğinden değiştirmez.
- Pars Progress çekirdek parametreleri normal systemd durum satırlarını gizleyip yalnızca hataları gösterecek şekilde düzenlendi (`systemd.show_status=error`, `rd.systemd.show_status=error`). Çekirdek hata görünürlüğü ve Plymouth açılış ekranı korunur; önceki `auto` parametreleri güvenli geri alma için tanınmaya devam eder.
- Daha önce benimsenmiş tam Plymouth yapılandırma dosyası için yedekli sessiz durum yardımcısı eklendi. GRUB farkını doğrular, seçili temayı ve Türkçe dili korur, geri alma SHA-256 kaydını günceller; initramfs'e veya yeniden başlatmaya dokunmaz.
- Uygulama yükseltmesi seçili Plymouth simgesini, initramfs'i, GRUB zaman aşımını, SDDM'yi, panel efektlerini veya GPU ayarlarını değiştirmez. V10 GRUB teması ve sessiz durum yardımcısı kullanıcı tarafından ayrıca uygulanır.

# Pars Motion 0.1.137 — mevcut Plymouth GRUB dosyasını güvenli benimseme

- Açılış simgesi etkinleştirilirken önceden mevcut olan Pars Motion uyumluluk dosyasının, kurtarma sırasında oluşturulan tek satırlı biçimi dâhil, güvenli biçimde tanınmasını sağlar.
- Yalnızca bayt düzeyinde birebir eşleşen bilinen güncel veya eski dosyalar kabul edilir; değiştirilmiş ya da bilinmeyen dosyalar işlemi durdurur.
- İşlem günlüğü dosyanın önceden var olup olmadığını ve SHA-256 değerini kaydeder; geri alma önceden var olan açılış parametrelerini ve sonradan yapılan GRUB tema değişikliklerini korur.
- Uygulama yükseltmesi tek başına GRUB, initramfs veya Plymouth dosyalarını değiştirmez.

# Pars Motion 0.1.121 — Panel tanılama ve kare sağlığı

- Tepsi gözlemcisi hataları artık genel mesaj yerine sınırlı QML hata yığınıyla kaydedilir.
- Dock Wave yalnızca hareket sırasında ölçülen kare aralıklarını ve ciddi gecikmede yerel panele geri dönüşü günlüğe yazar. Yeni zamanlayıcı veya sürekli boşta tarama eklenmedi.
- Gerçek Plasma hedefinde panel, GPU/sürücü, ekran modu, kısa CPU/RSS örneklemesi ve filtrelenmiş günlükleri tek raporda toplayan salt okunur tanılama betiği eklendi.
- Betik panel tercihlerini, GRUB, Plymouth, SDDM, KWin kurallarını veya pencere yerleşimini değiştirmez.

Kurulu paketten rapor almak için açık çalışmalarınızı kaydedin; panel QML kaynağı güncellendikten sonra `bash /usr/share/doc/pars-motion/docs/diagnose-panel.sh` komutunu çalıştırın. Rapor dosyası ana dizine kaydedilir; dosyayı inceleyip paylaşabilirsiniz.

# Pencere Yerleşimi — çoklu pencere ve oturum geri yükleme (0.1.147)

Oturum modu, kaydedilen normal pencerelerin konumunu KDE önceki oturumu geri yükledikten sonra yalnızca bir kez uygular. Aynı tarayıcıdan ayrılmış sekmeler ayrı üst düzey pencereler olarak kaydedilir; pencere başlığı, uygulama kimliği ve örnek sırası kullanılarak birbirleriyle eşleştirilir. Böylece aynı sınıfa sahip iki veya daha fazla tarayıcı penceresi birbirinin konumuna karıştırılmaz.

- **Oturum modu:** Yalnızca KDE veya uygulamanın sonraki oturum açılışında geri açtığı pencerelerin konumu düzeltilir. Pars Motion kapatılmış pencereleri başlatmaz; oturum açıldıktan sonra elle açılan yeni pencerelere eski konum uygulanmaz.
- **Aynı uygulamanın ayrı pencerelerini kaydet:** Varsayılan olarak açık. Aynı tarayıcının ayrılmış sekmelerini ayrı pencereler olarak kaydeder. İstenirse bu seçenek kapatılabilir.
- **Uygulama bazlı kalıcı kurallar:** Eşleşen her yeni pencereye kayıtlı konumu uygular. Pencereyi kapatmak bu kuralı silmez; bir tarayıcının birden fazla penceresini ayrı ayrı yönetmek için uygun değildir.
- Tarayıcı sekmelerinin URL ve içerik geri yüklemesi tarayıcının kendi "önceki oturumu aç" ayarıyla yapılır. Pars Motion yalnızca pencere konumu, boyutu, ekranı ve sanal masaüstünü yönetir.
- Şimdi uygula: yalnızca o anda açık eşleşen pencerelere bir kez uygular.
- Otomatik geri yüklemeyi kapat: Pars Motion başlangıç girdisini ve kayıtlı düzeni kaldırır.
- Flameshot, Spectacle ve benzeri ekran yakalama araçları yerleşime dahil edilmez.
- Kullanıcıya ait diğer KWin kuralları korunur.

# Pars Motion 0.1.113 — KDE kilit ekranı duvar kâğıdının otomatik eşitlenmesi

Pars Motion üzerinden bir Pars SDDM oturum açma teması uygulandığında, temanın paket içindeki arka plan görseli KDE Plasma kilit ekranına da eşitlenir. Dokuz Pars SDDM temasının tamamı desteklenir. Görsel kullanıcının yerel veri dizinine kopyalanır ve `kscreenlockerrc` üzerinden seçilir. KDE kilit ekranı QML dosyaları, parola doğrulaması, kullanıcı fotoğrafı, saat, kilitlenme süresi ve güç işlemleri değiştirilmez. İlk eşitlemede yalnızca duvar kâğıdıyla ilgili üç KConfig değeri yedeklenir. Önceki SDDM temasına dönüldüğünde bu değerler geri yüklenir; ilgisiz veya sonradan kullanıcı tarafından değiştirilmiş ayarlar korunur.

Kullanışlı komutlar:
- `pars-motion lockscreen-theme status`
- `pars-motion lockscreen-theme sync` (etkin Pars SDDM temasını kullanır)
- `pars-motion lockscreen-theme sync pars-flow-pure`
- `pars-motion lockscreen-theme restore`

Pars Motion Oturum Açma Ekranı sayfasından Pars teması uygulandığında kilit ekranı arka planı otomatik eşitlenir. Tema koleksiyonu kurulurken etkin Pars teması da eşitlenir. SDDM temasını Pars Motion dışından değiştirirsen mevcut temayı eşitlemek için `pars-motion lockscreen-theme sync` komutunu çalıştır. SDDM servisini yeniden başlatmak, oturumu kapatmak, bilgisayarı yeniden başlatmak veya parola güvenliği ayarlarını değiştirmek gerekmez. Yeni görsel bir sonraki kilit ekranı açılışında kullanılır.

# Pars Motion 0.1.112 — yalnızca terminal için yazısız arka plan

Bu bakım sürümü yalnızca ekran görüntüsü referanslı iki temaya yönelik dar kapsamlı bir düzeltmedir.

- `Pars Motion` ve `Pars Motion Secure` için Standart ve Full HD çözünürlüklerinde, gömülü logo, başlık/alt başlık ve klavye yardım yazıları kaldırılmış ayrı `terminal-background.png` dosyaları eklendi.
- Normal açılış menüleri hiçbir görsel değişiklik olmadan mevcut markalı `background.png` dosyalarını kullanmaya devam eder.
- Bu iki temanın `c` ve `e` terminal ekranlarında yazısız görsel kullanılır; böylece komut metinleri duvar kâğıdına gömülü yazılarla çakışmaz.
- Diğer on GRUB teması değiştirilmedi.
- Canlı GRUB yardımcısı ve QEMU önizlemesi terminal arka planını yalnızca bu iki tema için seçer.
- Daha önce hazırlanmış v0.1.111 tema klasörleri yalnızca dosyaları birebir doğrulanırsa güvenli biçimde güncellenir; tanınmayan veya değiştirilmiş dosyaların üzerine yazılmaz.

# Pars Motion 0.1.111 — GRUB terminal arka plan düzeltmesi

Bu bakım sürümü, ana menü tasarımlarına dokunmadan geçici GRUB terminal testlerinde tema arka planının kaybolması sorununu giderir.

- QEMU test ISO'su artık seçilen temanın arka planını açıkça `gfxterm` üzerine yükler ve menüden önce `gfxmenu` modülünü yükler.
- Geçici `preview.cfg` dosyaları da aynı yapılandırmayı kullanır.
- `c` komut penceresi mevcut temanın terminal kutusunu ve renk paletini kullanabilir. `e` düzenleyicisi aynı duvar kâğıdını ve okunabilir metin renklerini kullanır; GRUB'un yerleşik giriş düzenleyicisi tam gfxmenu bileşenlerini desteklemez.
- Mevcut menü görselleri, menü ölçüleri, önyükleme girdileri, etkin Azure Modern V9 teması ve kalıcı GRUB ayarları korunur.

# Pars Motion 0.1.110 — net GRUB görselleri ve temalı terminal ekranları

Bu bakım sürümü, etkilenmeyen açılış menülerini yeniden tasarlamadan bildirilen iki GRUB sorununu giderir.

- Referans temalarının arka plan temizliği artık yalnızca maskelenen panel bölgesinde, tam kaynak çözünürlüğünde yapılır. Logo, başlık, alt başlık, alt yardım paneli ve dokunulmayan arka plan alanları artık tüm görselin küçültülüp büyütülmesinden kaynaklanan bulanıklığı yaşamaz.
- 12 GRUB temasının tamamına Standart ve Full HD çözünürlüklerinde, temanın renk paletiyle uyumlu terminal kutusu eklendi. Bu kutu `c` komut satırı ve `e` düzenleme ekranlarında kullanılır.
- gfxterm metin katmanının siyah arka planı şeffaf bırakılır; böylece tema görseli ve cam terminal paneli metnin arkasında görünür.
- QEMU test aracı, gerçek etkinleştirme süreciyle aynı temaya özel terminal renklerini kullanır.
- Mevcut menü yerleşimleri, önyükleme girdileri, Azure Modern V9 seçimi ve önceki tema varlıkları kullanıcı açıkça başka tema seçmedikçe korunur.

# Pars Motion 0.1.106 — Gözlenen V6 GRUB yapılandırmasından güvenli geçiş

Bu bakım adayı, hedef sistemde gözlenen V6 Azure Modern Full HD GRUB drop-in dosyasını yalnızca bayt düzeyinde tam eşleştiğinde tanır. Diğer bilinmeyen yapılandırmalar için güvenlik denetimini gevşetmez. Önceden QEMU’da doğrulanan V9 temasının yedek, aday yapılandırma, görsel olmayan satır karşılaştırması ve geri alma korumalarıyla açıkça etkinleştirilmesini sağlar.

# Pars Motion 0.1.105 — QEMU GRUB testinde ilk sistem klavyesi

QEMU GRUB testi artık KDE'de etkin olan ilk klavye düzenini (`~/.config/kxkbrc`) okur; KDE düzeni etkin değilse `/etc/default/keyboard` dosyasına döner. Seçilen XKB düzeni geçici bir GRUB `.gkb` dosyasına çevrilir ve yalnızca sanal makinede yüklenir. Ana bilgisayarın GRUB yapılandırması, EFI değişkenleri ve klavye ayarları değiştirilmez. Düzen veya derleme araçları bulunamazsa test bunu açıkça bildirir.

Kurulumdan sonra dizüstü ekranına daha rahat sığan test için `bash "${XDG_DATA_HOME:-$HOME/.local/share}/pars-motion/app/pars-grub-vm-test.sh" azure-modern standard` komutunu çalıştır. 1920 × 1080 görünüm için `fullhd` kullan. QEMU, GRUB derleme araçları, xorriso ve mtools gerekir; klavye eşlemesi için ayrıca `grub-kbdcomp`, `ckbcomp` ve `grub-mklayout` gerekir.

---


Bu geliştirme adayı GRUB başlığını, alt başlığını ve menüsünü yatay eksende gerçek ekran merkezine alır; `c/e` terminal yazı tipini büyütür, alt uzantı payını artırır ve Azure terminal arka planını koyulaştırır. V9 ayrı dizinde hazırlanır; V8/V7/V6/V5/V4 geçiş ve geri alma desteği korunur. QEMU test betiği menüyü, uzun kurtarma girdilerini, düzenleyiciyi ve komut satırını ana bilgisayarı yeniden başlatmadan sınar. Uygulama kurulumu GRUB/Plymouth etkinleştirmesi yapmaz. Gerçek donanım doğrulaması henüz tamamlanmadığından bu sürüm kararlı değildir.

Kurulumdan sonra yeniden başlatmadan sanal test için `bash "${XDG_DATA_HOME:-$HOME/.local/share}/pars-motion/app/pars-grub-vm-test.sh" azure-modern fullhd` çalıştır. QEMU, GRUB derleme araçları, xorriso ve mtools gerekir.

---

# Pars Motion 0.1.102 — GRUB dil ayarlarını koruma

Plymouth etkinleştirmesi sırasında C.UTF-8 ortamında eksilen mevcut GRUB dil bloğu korunur. Bunun dışındaki tüm değişiklikler işlemi durdurur. Otomatik yeniden başlatma yapılmaz.

# Pars Motion 0.1.100 — Erişilebilir ve tutarlı arayüz renkleri

Arayüzde koyu/açık sistem görünümüne uyumlu kontrol renkleri, belirgin açılır menü okları, görünür klavye odağı, daha net seçili/üzerine gelindi/devre dışı durumları ve ayrıştırılmış birincil/ikincil düğmeler bulunur. Renk tek başına durum anlatmak için kullanılmaz; seçili öğeler ayrıca çerçeve, işaret veya metinle belirtilir. Arayüz stilleri statiktir; yeni zamanlayıcı, arka plan işlemi veya sürekli animasyon eklenmemiştir.

WCAG 2.2 erişilebilirlik rehberindeki metin için 4.5:1, anlamlı kontrol göstergeleri için 3:1 kontrast hedefleri ve görünür klavye odağı ilkeleri esas alınmıştır. Bunlar arayüz renklerinin tasarım hedefleridir; hedef bilgisayardaki gerçek Qt/Plasma görüntüsü ayrıca doğrulanmalıdır.

# Pars Motion 0.1.99 — Daha kolay GRUB kullanımı

Uygulamayı normal kullanıcı hesabınla `bash install.sh` komutuyla kur veya güncelle. Kurulum tek başına GRUB, Plymouth, initramfs ya da EFI ayarlarını değiştirmez.

## Pencere yerleşimi (KDE Wayland)

Oturum modu, KWin üzerinden tarayıcılar, ayrılmış sekmeler, yüklenmiş web uygulamaları/PWA'lar ve diğer normal KDE uygulamalarının pencerelerini uygulamadan bağımsız biçimde kaydeder. Öncelikle masaüstü dosyası kimliği, yoksa pencere sınıfı/kaynak adı kullanılır. Aynı uygulamanın birden fazla penceresi ayrı ayrı saklanır.

- **Önceki oturumu geri yükle:** Kaydet düğmesi, o anda açık pencerelerle önceki kaydın yerini alır. Konum, boyut, ekran ve sanal masaüstü KDE oturumundan sonra bir kez uygulanır.
- **Aynı uygulamanın ayrı pencerelerini kaydet:** Varsayılan olarak açıktır. Ayrılmış tarayıcı sekmeleri ve aynı uygulamanın diğer pencereleri ayrı kaydedilir.
- **KDE'nin geri açmadığı uygulamaları başlat:** İsteğe bağlıdır. Açık olduğunda eksik uygulamalar XDG masaüstü başlatıcılarıyla açılır ve KWin pencereleri beklenir. Zen/Brave'e özel kod kullanılmaz. `gtk-launch` yoksa doğrulanmış masaüstü `Exec` komutu kabuk kullanmadan çalıştırılır.
- **Uygulama içeriği:** Pars Motion yalnızca pencere geometrisini yönetir. Belgeler, tarayıcı sekmeleri, URL'ler ve PWA durumu için ilgili uygulamanın kendi önceki oturumu geri yükleme ayarı açık olmalıdır.
- **Kapatılan pencereleri unut:** Geri gelmesini istemediğin pencereleri kapat, ardından Kaydet düğmesine yeniden bas. Yeni kayıt eski listenin yerini alır. Tek seferlik oturum modu sonradan elle açılan pencerelere eski konumu uygulamaz.
- **Kalıcı KWin kuralları:** Tekil uygulama kimlikleri için ayrı ve isteğe bağlı bir moddur. Aynı uygulamanın birden fazla penceresi için önerilmez.
- Uygulama açılışı sınırlı süre beklenir; geri açılamayan uygulama/pencereler giriş işlemini süresiz bekletmek yerine raporlanır. Sürekli arka plan izleme servisi kurulmaz.

## Açılış menüsü (GRUB)

**Açılış menüsü (GRUB)** bölümünde beğendiğin tasarım kartına tıkla. Kartın altındaki **Büyük önizleme** yalnızca büyük örneği açar; sistem ayarlarını değiştirmez. Seçtiğin kartta **Seçildi** işareti görünür. Ekranın altındaki **Seçili tasarımı uygula** düğmesi mevcut ayarları önce yedekler ve tasarımı bir sonraki açılış için kaydeder. Bilgisayar kendiliğinden yeniden başlamaz. Seçimi iptal etmek için **Seçimi temizle** düğmesini kullan.

**Diğer seçenekler** bölümünde ekran çözünürlüğü, kalıcı ayarı değiştirmeyen tek seferlik deneme ve önceki GRUB görünümüne dönme bulunur. Emin değilsen önerilen Standart çözünürlük ayarını değiştirme. Tek seferlik deneme hazırlanınca bilgisayarı yeniden başlat, GRUB menüsünde `c` tuşuna bas, gösterilen `source` komutunu girip Enter'a bas. Menüye dönmek için Esc tuşunu kullan. Sonuç penceresinde komutu kopyalama düğmesi de bulunur.

## Açılış animasyonu

Beyaz çizgi, altın veya krem Parsu simgesini seçebilir ya da kendi PNG/JPG/WebP/BMP görselini yükleyebilirsin. Önizleme, görselden algılanan parlama rengini gösterir. Bu renkteki parlama, 61 karelik açılış ilerlemesi boyunca güçlenir. **Açılış ekranını etkinleştir** (etkinse **Seçili simgeyi güncelle**) düğmesi animasyonu hazırlar ve doğrular. Yeni ekran bilgisayarın bir sonraki açılışında görünür; otomatik yeniden başlatma yapılmaz. Yönetilen bir yedek varsa **Önceki açılış ekranına dön** düğmesi gösterilir. Pars Motion 0.1.143 ve sonrasında üretilen temalar, 61 kareli animasyonun ilerleme aralığını korumak için `ShowAnimationPercent=1.0` kullanır. Uygulama güncellemesi etkin açılış yapılandırmasını kendiliğinden değiştirmez; mevcut temayı bu düzeltmeye geçirmek için **Seçili simgeyi güncelle** işlemini açıkça çalıştır.

Temel uyumluluk otomatik kontrol edilir. İsteğe bağlı durum yenileme ve tema/çekirdek bilgileri **Gelişmiş bilgiler ve işlemler** bölümündedir. Sistem dosyaları değiştirilmeden önce tam güvenlik denetimi yine otomatik yapılır. Kurtarma girdileri, yedek çekirdekler, doğrulanmış geri alma kaydı, yerel Plymouth iletişim pencereleri ve GRUB/Plymouth güvenlik kontrolleri korunur. Hiçbir özellik kaldırılmadı; seyrek kullanılan işlemler Gelişmiş bölümlerde toplandı.

Galeri önizlemeleri temsilîdir; gerçek açılış ekranı görüntüsü değildir. Qt arayüz etkileşimi ve gerçek GRUB/Plymouth görüntüsü hedef bilgisayarda doğrulanmalıdır.

---

# Pars Motion 0.1.96 — Seçilebilir, renk uyumlu Plymouth simgesi ve GRUB V7

Normal kullanıcıyla `bash install.sh` çalıştırın. Kurulum kendi başına açılış ayarlarını değiştirmez. Pars Motion'u yeniden açın; GRUB Temaları bölümünde istediğiniz temayı ve Full HD çözünürlüğü seçip V7'yi açıkça uygulayın. İsteğe bağlı sanal GRUB testi: `bash pars-grub-vm-test.sh azure-modern fullhd` (GTK, OpenGL kapalı). `c` ve `e` ekranlarında özellikle g, p, q, y, j harflerinin altını kontrol edin. V6 menü tasarımı korunur, ayrı terminal PF2 dosyasının alt satır payı ve hücre yüksekliği artırılır.

GRUB Temaları → Açılış Animasyonu bölümünde beyaz çizgi, altın veya krem Parsu simgesini seçebilir ya da kendi PNG/JPG/WebP/BMP görselini yükleyebilirsin. Önizleme, görselin baskın rengini gösterir; bu renkteki yumuşak parlama Plymouth ilerledikçe güçlenir. Seçim kullanıcı ayarlarında saklanır. 61 kareli tema görsel seçimine göre hazırlanır; her seçim ayrı ve doğrulanabilir tema dizinine yazılır. Pars ilerleme ekranını etkinleştir. Siyah zemin, dolan ilerleme çubuğu ve Plymouth'un tahminî açılış ilerlemesi korunur; Plymouth durum metinleri simgenin altında gösterilmez. Gerçek çekirdek/firmware hata mesajları ve parola istemleri gizlenmez. Zorunlu bekleme veya dönen simge eklenmez. İlk etkinleştirmede `/proc/cmdline` içinde başarıyla geçici denenen `plymouth.ignore-udev` bulunmalıdır. Yoksa önce GRUB'da geçici deneme gerekir; `plymouth.debug` kalıcı ayara eklenmez. Uyumluluk ve sessiz açılış parametreleri eski çekirdekler dahil normal GRUB Linux girdilerine eklenir; kurtarma girdileri ve diğer initramfs dosyaları korunur. Çekirdekten önceki GRUB/firmware mesajları veya gerçek hatalar kısa süreli görünebilir.

Önceki doğrulanmış spinner yedeği silinmez; Progress ayrı bir geri alma katmanıdır. Önceki animasyona dön seçeneği önceki initramfs ve yapılandırmayı geri getirir, yalnızca Progress'in eklediği GRUB parametrelerini kaldırır. Dosyalar haricen değişmişse eski yedek zorla yazılmaz. İki işlem de başarıyla tamamlanmadan yeniden başlatmayın. Tanılama: `~/.local/bin/pars-motion boot-splash diagnose`. Görsel işleme, Plymouth, GRUB ve dil için 91 hedefli regresyon testi geçti. Tam proje test paketi bu çalışma ortamındaki beş dakikalık sınır içinde tamamlanamadı. Gerçek Plymouth/GRUB görüntüsü, `c`/`e` terminal yazı tipi ve Qt arayüzü hedef bilgisayarda doğrulanmalıdır. Önizleme temsilîdir. SDDM ve diğer masaüstü özellikleri değişmedi.

# Pars Motion 0.1.93 — GRUB V6 ve Plymouth tanılama

Normal kullanıcıyla `bash install.sh` çalıştırın. Kurulum açılış yapılandırmasını otomatik değiştirmez. V5'teki `terminal-border: 24` sözdizimi tüm 20 varyantta düzeltildi. Tema dosyası ve 8 bit RGB/RGBA PNG'ler hazırlama sırasında kontrol edilir. V6 aynı doğrulanmış arka planı ikincil GRUB arka planı olarak seçer. Eski V4/V5 dosyaları silinmez; çekirdek girdileri ve EFI değiştirilmez.

Kalıcı uygulama öncesi `bash pars-grub-vm-test.sh azure-modern fullhd` ile bağımsız sanal makinede menüyü kontrol edin. Bu komut gerçek GRUB veya diskleri değiştirmez. Başarılı olursa uygulamadaki GRUB Temaları sayfasında temayı yeniden seçip uygulayın. Gerekirse Bilge'ye dönün.

Plymouth için `~/.local/bin/pars-motion boot-splash diagnose` komutu yönetici onayıyla mevcut durumu okur; hiçbir initramfs veya GRUB dosyasını değiştirmez. Çıktı çalışan çekirdekteki animasyon dosyalarını, grafik işleyicilerini, açılış parametrelerini ve etkinleştirme ön kontrollerini gösterir. Plymouth animasyonu çekirdek başladıktan sonra çalışır; görünürlük donanım ve açılış süresine bağlıdır. Doğrudan çekirdek/ekran sürücüsü değişikliği yapılmadı. 494 çekirdek testi başarılı; gerçek GRUB ve Plymouth görüntüsü bu ortamda doğrulanamadı.

# Pars Motion 0.1.92 — Akıcı panel animasyonları

Normal kullanıcı olarak `bash verify.sh --panel-qml` çalıştırın. Başarılıysa `bash install.sh` ve `~/.local/bin/pars-motion refresh-icons --yes` (veya uygulamada **Simgeleri güncelle**) ile mevcut yönetilen panel kaynaklarını güncelleyin. Plasma kısa süreli yeniden başlar; önce açık işlerinizi kaydedin. Panel düzeni, etkin efektler, renk ve simge seçimleri korunur.

- Aktif panel ve görev çubuğu dalga hareketi, sabit 16 ms zamanlayıcı yerine Qt kare saatini kullanır. Sabit hover bakım aralığı 64 ms, boşta 500 ms. Yerel fare sinyalleri hareketi uyandırır; bilerek seyrek yapılan bakım kontrolleri yavaş kare sayılmaz.
- Başlatıcı simgesi, yerel açılma sinyalinden gecikmeden yön değiştirir. Desteklenen simgeler için doğrudan Kirigami çizimi, diğerleri için önceki güvenli yakalama yolu kullanılır. Geçiş sırasında ağır görüntü yakalama ve gereksiz geometri/renk taramaları ertelenir. Tüm 28 simge stili ve mevcut animasyon süreleri korunur.
- Klasik ayarlar dişlisi her karede yeniden çizilmez; sadece renk katmanının opaklığı değişir. Mevcut diğer efektler, sistem animasyon hızı tercihi ve güvenli geri dönüş korunur. GRUB, Plymouth, SDDM ve yerel KWin bileşenlerine dokunulmaz.

487 çekirdek testi ve 282 panel JavaScript simülasyon kontrolü başarılı. 60–240 Hz testleri simüle edilmiş kare çağrılarıdır, gerçek FPS ölçümü değildir. Qt/Wayland görüntüsü, donanım akıcılığı ve güç tüketimi hedef bilgisayarda henüz doğrulanmamıştır.

## Önceki sürüm notları (tarihsel)

# Pars Motion 0.1.91 — Panel akıcılığı ve boşta güç optimizasyonu

Normal kullanıcı olarak kurulumdan önce `bash verify.sh --panel-qml` çalıştırın. Başarılıysa `bash install.sh`, ardından `~/.local/bin/pars-motion refresh-icons --yes` (veya uygulamadaki **Simgeleri güncelle**) ile mevcut yönetilen panel kaynaklarını güncelleyin. Bu işlem paneli kısa süreli yeniden başlatır; açık işlerinizi kaydedin. Mevcut panel düzeni, etkin efektler ve renk seçimleri korunur. GRUB, Plymouth, SDDM ve KWin yerel eklentilerine dokunulmaz.

- Boşta panel dalgası denetimi 160 ms yerine 500 ms, başlatıcı denetimi 50 ms yerine 250 ms, tepsi gözlemci taraması 500 ms yerine 1500 ms. Fare etkileşiminde 16 ms hareket hedefi ve anlık genişleme/hover sinyalleri korunur. Olmayan başlatıcı saniyede bir aranır.
- Yinelenen kare ve gözlemci çağrıları sınırlandırılır; sabit hover durumunda geometri taraması seyrekleştirilir. Gerçek hareket sırasında 64 ms, tıklama toleransında 32 ms geometri taraması korunur. GPU görüntü geri okumaları seyrekleşir; ilk görüntünün yakalanması ve canlı görev simgeleri korunur.
- Wi-Fi bağlantısı görünür ve etkinse periyodik sorgu 2,5 yerine 5 saniyede bir yapılır; yerel simge değişimi sorguyu tetikler. Görev modeli değişimleri 40 ms içinde birleştirilir; sürekli sinyaller taramayı sonsuza kadar ertelemez.
- 481 çekirdek testi ve 280 karışık panel JavaScript simülasyon kontrolü başarılı. Gerçek Qt/Wayland, GPU/CPU kullanımı ve FPS ölçümü hedef bilgisayarda doğrulanmalıdır. Takılmanın kaynağı yalnız kod incelemesiyle kesinleştirilemez. Yeni servis veya sürekli arka plan işlemi yoktur.

## Önceki sürüm notları (tarihsel)

# Pars Motion 0.1.90 — Plymouth açılış animasyonu

Normal kullanıcı olarak `bash install.sh` çalıştırın. Kurulum GRUB, SDDM, EFI veya initramfs üzerinde değişiklik yapmaz. GRUB V5 ve SDDM 1.0.11 aynen korunur.

**GRUB temaları → Açılış animasyonu · Plymouth → Kontrol et → Dönen simgeyi etkinleştir.** Uygulama, Pardus/Debian paketindeki yerel `spinner` temasını kullanır: koyu zemin ve dönen simge. Bu, GRUB tema seçiminden ayrı ve yönetici onayı gerektiren işlemdir. Çalışan en yeni normal GRUB çekirdeğinin initramfs dosyası için geçerlidir; diğer çekirdeklerin dosyaları değiştirilmez. Paket eksikse işlem durur; paketler otomatik kurulmaz. `quiet splash` / grafik desteği mevcut olmalıdır; çekirdek parametreleri değiştirilmez. Eksik bileşenler varsa önce `pars-motion boot-splash status` çıktısını inceleyin. Distro paketinin adı `plymouth-themes` (ve `plymouth`).

Uygulama, initramfs'i özel mount namespace içinde ayrı dosyada üretir. Eski arşivin görsel olmayan dosya adları, yerel spinner dosyaları, ana çekirdeğin modülleri ve adayın içindeki Plymouth ayarı kontrol edilir. Aday doğrulanmadan mevcut initramfs değiştirilmez. Önceki initramfs ve yapılandırma `/boot/.pars-motion-plymouth` altında root erişimli olarak saklanır. Eksik veya desteklenmeyen koşullarda işlem reddedilir. İşlem sırasında bilgisayarı kapatmayın veya yeniden başlatmayın. Bu denetimler açılış garantisi değildir. Kurtarma gerektiğinde GRUB'un gelişmiş seçeneklerinden önceki çekirdeği açabilirsiniz. Grafik yükleme sırasında Esc ile metin görüntüsüne geçilebilir.

**Önceki animasyona dön** aynı çekirdek ve değişmemiş dosyalar için doğrulanmış yedeği geri yükler. Çekirdek/sistem güncellemesi sonucu farklı bir initramfs oluştuysa eski yedek otomatik yazılmaz; dağıtım aracından yeni çekirdek için tema yeniden seçilmelidir. CLI: `pars-motion boot-splash status`, `pars-motion boot-splash activate --yes`, `pars-motion boot-splash restore --yes`. Uygulama içi işlemden sonra çıktıyı inceleyin; yeniden başlatma otomatik değildir.

GRUB içindeki Linux/initrd yükleme süresi Plymouth başlamadan öncedir. Bu kısa bölüm V5'in tam ekran tanılama geçişi olarak kalır; dönen simge ancak çekirdek ve Plymouth başladıktan sonra görüntülenebilir. Donanım/ekran sürücüsü görüntünün ne zaman başlayacağını etkiler. Yeni servis veya masaüstü arka plan animasyonu eklenmedi.

475 çekirdek testi geçti. 22 Plymouth fixture testi ile ayrıca gerçek lsinitramfs/unmkinitramfs kullanılarak geçici CPIO arşivi doğrulandı. Gerçek mkinitramfs üretimi, Pardus üzerinde etkinleştirme, görsel açılış ve Qt tıklama testi bu ortamda çalıştırılmadı.

## Önceki sürüm notları (tarihsel)

# Pars Motion 0.1.89 — GRUB V5

Normal kullanıcıyla `bash install.sh` çalıştırın. Kurulum mevcut GRUB, SDDM, EFI veya initramfs yapılandırmasını değiştirmez. SDDM 1.0.11 aynen korunur; yeniden kurmak gerekmez.

GRUB Temaları sayfasında çözünürlüğü ve temayı seçin. V4 kullanıyorsanız aynı temayı yeniden seçerek V5'e geçebilirsiniz. Önce **Denemeyi hazırla**, sonra GRUB ekranında `c` tuşu ve hazırlama çıktısındaki `source` komutu, ardından `Esc`. Geçici test başarılıysa uygulamadan kalıcı seçimi onaylayın. `Bilge'ye dön` işlemi ve mevcut otomatik geri alma kontrolleri korunur. V4 ve V5 ayrı dizinlerde saklanır; önceki tema silinmez.

Tüm 10 temada daha büyük ve orantılı yerel PF2 yazı tipleri, belirgin seçim satırı ve oran koruyan arka plan kullanılır. PF2 bitmap olduğu için mutlak pürüzsüzlük garanti edilmez. Yükleme ile komut satırı için tam ekran terminal geometrisi kullanılır; gerçek hata ve yükleme mesajları gizlenmez. Bu değişiklik dönen yükleme animasyonu değildir ve ekran koyu kalabilir. Plymouth veya initramfs değiştirilmez; animasyon çekirdek devraldıktan sonra ayrı bir bileşendir.

453 çekirdek testi başarılı. Yeni fontların gerçek GRUB'da üretimi/görünümü ve Qt arayüzü bu ortamda doğrulanamadı. Donanım önizlemesi gereklidir. Galeri görselleri örnektir.

## Önceki sürüm notları (tarihsel)

# Pars Motion 0.1.88 — GRUB galerisi ve SDDM net simgeler

Kurulum: normal kullanıcıyla `bash install.sh`. Ardından SDDM dosyalarını güncellemek için `~/.local/bin/pars-motion sddm-themes install --yes`. Uygulama kurucusu tek başına GRUB veya SDDM ayarlarını değiştirmez; SDDM güncellemesi mevcut seçimi ve servisi korur. Dokuz temanın 18 yerel Qt testi, SVG dosyalarının okunabilirliği dahil, başarılı olmadan SDDM yazma işlemi başlamaz. Geri alma: `~/.local/bin/pars-motion sddm-themes rollback --yes` (bilinen önceki QML; yeni ve kullanılmayan SVG dosyaları kalabilir).

Sol menüde **GRUB temaları** ayrı sayfadır. Çözünürlük seçin; her temanın kartındaki Önizle düğmesi seçimi değiştirmeden büyük bir temsilî görsel açar. Kartın adına tıklamak taslak seçimi değiştirir; Kaydet ve uygula veya Temayı uygula açık onayla gerçek işlemi başlatır. Önizlemeler gerçek GRUB ekran görüntüsü değildir; örnek Pardus menüsü ve yaklaşık fontlarla mevcut tema görsellerinden hazırlanmıştır. Eski tarayıcı önizlemesi ve geçici donanım denemesi korunur. İlk kalıcı uygulamadan önce donanım denemesini yapın. Yerel Bilge fontları, gerçek açılış girdileri, güvenlik kontrolleri ve otomatik yedekleme değişmedi.

SDDM'de güç, yeniden başlatma, uyku, parola, klavye, oturum ve avatar yer tutucusu SVG tabanlıdır. İmleç yalnız simgeyi belirginleştirir. Oturum açılıyor metninin arka plan kutusu kaldırıldı. Sürekli yeni animasyon, shader veya zamanlayıcı yoktur. Qt arayüz ve fiziksel greeter görüntüsü bu geliştirme ortamında çalıştırılmadı; 449 çekirdek testi geçti.

## Önceki sürüm notları (tarihsel)

# Pars Motion 0.1.87 — Uygula düğmesi ve GRUB düzeltmesi

Görünüm sayfasında GRUB tema ve çözünürlük seçimi alt düğmeye bağlandı. Tema henüz hazırlanmamışsa doğrulanmış dosyalar uygulama sırasında hazırlanır. Denemeyi hazırla bağımsız, kalıcı olmayan testtir; ilk kalıcı uygulama öncesinde önerilir. Efektler sayfasında kontrol merkezi ve terminal renkleri ile değiştirilen cam profili de alt düğmeye dahildir. Alt düğme açık sayfadaki seçimleri uygular; diğer sayfaların taslaklarını, deneme/kurulum/geri alma gibi ayrı işlemleri otomatik tetiklemez. Ayrı işlemler sırayla tamamlanır, toplu atomik işlem değildir.

# Pars Motion 0.1.86 — SDDM simge parlaklığı

Dokuz SDDM temasında güç, yeniden başlatma, uyku, parola gösterme, oturum/klavye seçicileri ve giriş oklarının hover davranışı güncellendi. Simge kendi renginde belirginleşir; kutu dolgusu değişmez. Klavye odağı için ayrı kenarlık korunur. Yeni shader, timer veya sürekli animasyon yoktur. GRUB V4 ve diğer özellikler aynen korunur.

Mevcut uygulamayı normal kullanıcıyla `bash install.sh` komutuyla güncelleyin. Bu komut GRUB/SDDM ayarlarına veya çalışan efektlere dokunmaz. Önceki uygulama otomatik olarak saklanır. SDDM düzeltmesini ayrıca `~/.local/bin/pars-motion sddm-themes install --yes` ile uygulayın. Bu işlem gerçek hedefte dokuz temanın native ve mock Qt testlerini tamamlamadan kurulum yapmaz; etkin SDDM teması, kullanıcı tercihleri ve servis durumu korunur. Geri alma: `pars-motion sddm-themes rollback --yes`.

## GRUB V4 — on tema

Ice Glass, Azure Modern, Pars Glass, Graphite Black; yeni Forest Mist, Violet Haze, Amber Dawn, Ember Night, Lunar Shore ve Crystal Blue. Yeni temaların beşi mevcut proje duvar kâğıtlarından, biri soyut statik çizimlerden üretilmiştir. İki çözünürlük seçeneği vardır. Mevcut Bilge temasından **Terminus Regular 16, Terminus Regular 14 ve Ashbury TR Regular 54** yerel olarak kopyalanır; font dosyaları bu pakette yoktur. Varsayılan 1024×768 mevcut Bilge boyutudur; 1920×1080 aynı yerel fontları kullanır ve yazılar göreli olarak daha küçük görünebilir. GRUB yazısının fiziksel görüntüdeki netliği hedef donanımda doğrulanmalıdır.

1. Görünüm > GRUB temaları > Önizlemeyi aç. Tarayıcı yalnızca temsilî fontlar gösterir.
2. Tema ve çözünürlük seçin, Denemeyi hazırla düğmesine basın. CLI: `pars-motion grub-theme stage pars-glass --resolution standard --yes`. Yalnız seçili tema yeni klasöre kopyalanır; mevcut GRUB ayarları değişmez.
3. Başarılı çıktıdaki komutu yeniden başlatıp GRUB'da `c` tuşuyla açılan komut satırına yazın, ardından Esc. Örnek: `source $prefix/themes/pars-motion-v4/pars-glass-standard/preview.cfg`. Geçici deneme; yeniden başlatınca etkin kalıcı ayarlar geri gelir. Normal Pardus seçeneğini başlatıp çalıştığını doğrulayın.
4. Yalnız başarılı gerçek donanım denemesinden sonra Temayı uygula düğmesini kullanın. CLI: `pars-motion grub-theme activate pars-glass --resolution standard --yes`. Mevcut cfg, yazı tipleri, aday cfg ve menülerin tüm görsel olmayan satırları denetlenir. Fark varsa işlem durur. `/etc/default/grub` dosyası, önyükleyici, EFI, varsayılan işletim sistemi ve gerçek açılış girdileri değiştirilmez; yönetilen görsel drop-in ve doğrulanan cfg ayrı tutulur. Full HD, `GRUB_GFXPAYLOAD_LINUX=keep` varsa erken açılış görüntüsünü de etkileyebilir. Hiçbir aşama otomatik yeniden başlatmaz.
5. Bilge'ye dön düğmesi ya da `pars-motion grub-theme restore --yes` ile yönetilen görsel ayarlar kaldırılır. Aday yapılandırma doğrulanamazsa mevcut dosya korunur. Önceki cfg otomatik olarak `/boot/grub/pars-motion-v4-before.cfg` ve son işlem yedeği `/var/lib/pars-motion-grub/` içinde saklanır. Acil durumda ve yalnız ilgili kernel dosyaları hâlâ mevcutsa GRUB komut satırından `configfile $prefix/pars-motion-v4-before.cfg` ile önceki cfg denenebilir. Bu bir kurtarma garantisi değildir. Yarım kalan işlemler sonraki yönetim komutunda yalnız bilinen hash durumlarında kurtarılır.

İsteğe bağlı QEMU testi: `bash pars-grub-vm-test.sh all standard` veya `bash pars-grub-vm-test.sh all fullhd`. Mevcut Bilge fontlarına okuma erişimi gerekir; gerçek disk veya EFI kullanılmaz. Önceki v0.1.84 V3 donanım testi başarılıydı; V4 gerçek GRUB ve SDDM testi henüz yapılmadı. Yerel fontlar ve gerçek grub-mkconfig çıktısı yalnız hedefte doğrulanabilir. Yeni arka plan ve giriş durumu statiktir; yeni sürekli timer, shader, blur veya arka plan süreci eklenmedi. Güç tüketimi ölçülmedi.

## Arşiv: GRUB görsel testi V3 (0.1.84)

`bash pars-grub-vm-test.sh all fullhd` dört temayı 1920×1080 olarak istemektedir. Sanal firmware bu modu desteklemiyorsa `bash pars-grub-vm-test.sh all standard` ile 1024×768 sürümlerini kullanın. Temalar daha ince ve kompakt; OLED Black artık Graphite Black (`oled-black` kodu korunur). Ana menü girdileri sabit görseller değildir; kalabalık menülerde kaydırma kullanılır. PF2 bitmap fontları yerel olarak oluşturulur; yazı pürüzsüzlüğü gerçek grafik moda bağlıdır. Bunlar yalnızca QEMU görsel testleridir; gerçek GRUB, EFI ve disk ayarları değişmez.

## GRUB görsel testi V2 (0.1.83)

Paket klasöründe `bash pars-grub-vm-test.sh pars-glass` veya `bash pars-grub-vm-test.sh all` çalıştırın. QEMU yalnızca geçici ISO ve sanal firmware kopyası kullanır. GRUB yazı tipleri yerel sistemde geçici PF2 dosyalarına dönüştürülür. Gerçek GRUB, EFI, disk ve açılış girdileri değiştirilmez. 1024×768 hedeflenmiştir; diğer çözünürlükler ve canlı açılış doğrulanmamıştır.

## GRUB tema önizlemesi (0.1.82)

Görünüm → GRUB temaları (yalnızca önizleme) veya kurulum yapmadan `pars_motion/grub_preview/index.html` dosyasını tarayıcıda aç. Dört tema çevrimdışıdır. `themes/*/theme.txt` dosyaları gerçek GRUB için aday temalardır; Pars Motion bunları hiçbir şekilde etkinleştirmez. Gerçek GRUB, mevcut menüsündeki girdileri gösterir. Tema kurulu işletim sistemlerini bağımsız olarak algılamaz ve eski menü girdilerini temizlemez. Örnek liste temsili, isteğe bağlı yerel yapılandırma dosyası okuma ise statik aday başlıklarla sınırlıdır; koşullar ve alt menüler doğrulanmaz. Dosyalar gönderilmez, komutlar çalıştırılmaz. Gerçek GRUB ve Qt doğrulaması yapılmadı. Sanal makine testi ve denenmiş kurtarma planı olmadan gerçek bilgisayarda etkinleştirme yapılmamalıdır.

# Pars Motion

## v0.1.81 - Dolphin ozellestirmesinin kaldirilmasi

Dolphin ve Pars Motion pencerelerini kapatin. `bash upgrade.sh` komutuyla guncelleyin; ilgisiz panel ve native guncelleme sorularina h cevabi verin. Onceki Pars Sidebar baslaticisi, ozel tema tercihleri ve olusturulan stil dosyalari temizlenir. Dolphin'i ozgun uygulama simgesinden acin. Control Station V17 ve diger efektler korunur.

## v0.1.78 - Rounded Glass V17 (dogrulama adayi)

Yalniz Control Station 2.11.0 icin 34 mantiksal piksel kose maskesi ve uyumlu native KDE golgesi. V16 kartlari, yerlesimi, kontrolleri ve diger profiller korunur. `bash upgrade.sh` ile Rounded Glass V17 sorusuna e. Qt6 Quick/QML ve KF6WindowSystem gelistirme dosyalari gerekir. Kurulumdan once yerel derleme ve KSvg/modul on kontrolu zorunludur; canli sahiplik/geometri uyumsuzlugunda tema cercevesi kullanilir. Yeni KWin efekti veya timer yok. Geri donus: `pars-motion control-glass on --profile modular --yes`. Gercek KDE goruntusu ve enerji henuz dogrulanmadi.

## v0.1.77 - Modular Glass V16 (dogrulama adayi)

Secili Wi-Fi/Bluetooth simgelerinin ozgun renk baglari geri getirildi. Daha saydam kart dolgusu, hafif yonlu isik gecisi ve belirgin tek ince kenar. V15 guvenli guncellenir. V14 yerlesim/surgu olculeri, diger profiller, Dock Wave ve ayarlar korunur. Dis koseler Plasma temasina aittir. Yeni efekt, katman veya timer yok; canli goruntu ve enerji henuz dogrulanmadi.

## v0.1.76 - Modular Glass V15 (dogrulama adayi)

V14 yerlesimi ve surgu olculeri korunur. Daha acik saydam kartlar, ince kenarliklar, yumusak kart koseleri ve sistem vurgusuyla secili simgeler. Dis zemin rengi azaltildi; fiziksel dis kose, golge ve blur maskesi Plasma temasina aittir. Yeni maske, shader, ek blur veya native eklenti yok. V14 guvenli guncellenir; onceki profiller, tercihler ve Dock Wave korunur. Canli Qt/KDE goruntu ve enerji dogrulanmadi.

## v0.1.75 - Modular Glass V14 (dogrulama adayi)

V13 ses ve parlaklik surgu kesilmesi icin: ozgun 2.11.0 QML Loader sarmalayicilari gercek icerik yuksekligini aktarir. Sadece Modular Default bu boyutlandirmayi kullanir. V13 guncelleme adayi olarak taninir; onceki profiller ve diger duzenler korunur. Yeni timer, katman, blur veya native derleme yok. Canli Qt/KDE goruntu dogrulamasi hedefte gerekir.

## v0.1.74 - Modular Glass V13 (doğrulama adayı)

Control Station 2.11.0 özgün kaynaklarından Default düzeni yeniden tasarlandı. `pars-motion control-glass on --profile modular --yes` ile uygulanır. Layout seçimi Default olarak kalmalı. Diğer dört düzen, tercihler ve önceki profiller korunur. V12 dönüşü: `pars-motion control-glass on --profile cupertino --yes`. Fiziksel dış pencere köşeleri Plasma temasına aittir.


## v0.1.73 - Cupertino Glass V12 (dogrulama adayi)

Control Station'in kurulu QML bilesenlerinden uretilen secilebilir moduler cam profili. `pars-motion control-glass on --profile cupertino --yes` veya Control Station kartindaki Cupertino Glass V12 secenegiyle uygula. `upgrade.sh` gorunum degisikligi icin onay ister. Mevcut yerlesim otomatik degismez; referanslardaki moduler duzene en yakin mevcut yerlesim Tahoe'dur. Deneysel kirilmayi kapat: `pars-motion glass-refraction off --yes`. Kartlarda antialiasing, tek native gradient, tema vurgusuna uyumlu acik renk, ince surgu ve kapsul tutamac kullanilir. Ara saydamliklarda dis cercevenin opakligi azaltildi; %0/%100 uclari korunur. Fiziksel dis kose yaricapi, maske, golge ve blur Plasma temasina aittir; birebir macOS veya bagimsiz kart bazli optik kirilma degildir. V11 (`--profile native`), V10 (`--profile v10`) ve orijinal widget (`control-glass off --yes`) geri alinabilir. Bes duzen, kisisel ayarlar ve Dock Wave V15 korunur. Hedef Qt/QML on kontrolu zorunlu; canli goruntu ve enerji olcumu yapilmadi. Yeni native kutuphane gerekmez.

## v0.1.72 — Native Glass V11 (doğrulama adayı)

Varsayılan cam profili artık Control Station’ın mevcut QML bileşenlerini doğrudan düzenler. V4 saydamlık bağını ve beş yerleşimi korur; dış pencere maskesi ve gölgesi Plasma temasına bırakılır. Kartlarda Qt Quick antialiasing ve daha hafif tek kenarlık kullanılır. V11 özel KSvg maskesi, Canvas, qsb veya deneysel native kırılma gerektirmez. Önce `pars-motion glass-refraction off --yes`, sonra `pars-motion control-glass on --profile native --yes`. `--profile v10` önceki görünüme dönmek için kullanılabilir. D5 kütüphanesi/yedekleri değiştirilmez. Dış köşe yarıçapı temaya bağlıdır; gerçek Qt/KDE doğrulaması hedefte yapılmalıdır. Dock Wave V15 aynen korunur.

## v0.1.70 — Düşük Güç Tüketimli Optical Glass (doğrulama adayı)

V10 yalnızca Control Station için 52 mantıksal piksel köşe maskesi, daha ince cam kenarları ve sürgüler sağlar; taşan dış dekorasyon kaldırılır. Native bulanıklık, saydamlık, beş yerleşim ve kişisel ayarlar korunur. Deneysel KWin kırılma eklentisi ayrı kaynak kodudur; varsayılan olarak kapalıdır. Ek blur veya sürekli çizim döngüsü yoktur; tek RGBA8 doku en fazla 1 MiB, yalnızca uygun mevcut çizim karelerinin dört kenar bandında işlem yapılır. Gerçek derleme ve güç tüketimi hedef sistemde doğrulanmalıdır. Kullanım ve geri alma: [deneysel kırılma](docs/glass-refraction.md).

## v0.1.69 — Native Rounded Glass (doğrulama adayı)

V9 yalnızca Control Station için 36 mantıksal piksel köşeli ve 16 piksel içerik boşluklu KSvg çerçevesi ekler. Hedefte gerçek KSvg maskesi kurulmadan önce test edilir. V4 saydamlık ve beş düzen korunur. İsteğe bağlı qsb aracı analitik GPU kenar gölgelendiricisini derler; yoksa statik Canvas kullanılır. Shader gerçek masaüstü kırılması yapmaz; bunun için compositor düzeyinde entegrasyon gerekir. Mevcut KWin bulanıklığı ve diğer araç takımları korunur.

## v0.1.68 — Optical Glass (doğrulama adayı)

Glass V8, sınırlı boyutlu statik Canvas dokularıyla yönlü kenar yansımaları, yalnız simge tercihini koruyan ağ/Bluetooth başlıkları ve yuvarlak medya oynat/duraklat zemini ekler. Sürgüler inceltilir. V4 pencere bağları, beş düzen, kişisel renkler, saydamlık uç değerleri, işlevler ve geri alma korunur. Kenar çizimi geometri değişince veya görünür hale gelince yenilenir; saydamlık/fare için yalnızca opaklık değişir. Dış dekorasyon iki köşe parıltısıdır, ikinci kapalı çerçeve değildir. Gerçek native pencere maskesini değiştirmez ve arka planı fiziksel olarak kırmaz. Hedef sistemde QML/KWin doğrulaması gereklidir.

## v0.1.67 — Adaptive Liquid Glass (doğrulama adayı)

Glass V7 yalnızca renkleri değil, ortak kart ve düğme geometrisini de değiştirir. Kompakt kartlarda kısa kenarın %35'i, özel yuvarlak kartlarda %43'ü, uzun kapsüllerde ve yuvarlak simge kontrollerinde %50'si köşe yarıçapıdır. Düğmelerin kompakt ve yatay yerleşim hücreleri belirlenir; simge için ayrılan alan metin satırlarından bağımsız kalır. Yeterli yükseklikte başlık ile durum satırı birlikte görünür, uygun kısa kart etiketleri iki satıra bölünebilir. Beş özgün layout, ölçek, kişisel Custom sıralaması, işlevler, renkler ve native sürgü seçeneği korunur. Normal dolgulu kartlarda daha yumuşak, nötr cam yüzey ve daha küçük görsel iç boşluk kullanılır; Flat/dolgusuz kartlar ve komut durum renkleri korunur. V4'te çalışan pencere tanıma, backgroundHints ve opaklık bağları ile V6 açılış hareketi değişmez (yalnızca log sürümü V7 olur). %100 saydamlıkta normal dolgu ve yansıma sıfırdır. Ek blur katmanı, render katmanı, sürekli zamanlayıcı veya genel tema değişikliği yoktur. Dış pencerenin fiziksel köşesi ve blur maskesi hâlâ Plasma'ya aittir; konsept görselle birebir eşleşme garanti değildir. `bash upgrade.sh` ile cam güncellemesini onaylayıp V7 ve beş layout'u gerçek masaüstünde kontrol edin. Cam dokusu için %75–85 önerilir. Hedef sistemin QML ve KWin doğrulaması gereklidir.

## v0.1.66 — Radiant Glass (doğrulama adayı)

Cam V6, çalışan V4/V5 native pencere tanıma, bulanıklık ve geri alınabilir opaklık bağlarını korur. İkinci iç çerçeve kaldırıldı; ortak kartlarda ara saydamlıkta daha belirgin dolgu, yumuşak kavisli ışık yansıması ve tek ince kenarlık kullanılır. %100 saydamlıkta normal dolgu ve yansıma sıfırdır. Sert yazı konturları kaldırıldı. Simge durumları, kişisel renkler ve sürgü renk tercihleri korunur; özel sürgülerde parlak dolgu ve yuvarlak tutamaç vardır. Native sürgü seçeneği ve beş yerleşim korunur. Cam yüzeyler için önerilen saydamlık %75–85; dolgusuz görünüm için %100. `pars-motion control-glass on --yes` ile güncelle, V6 durumunu kontrol et. Dış pencerenin fiziksel köşeleri ve bulanıklık maskesi Plasma temasına bağlı; gerçek KWin görünümü burada doğrulanmamıştır.

## v0.1.64 — Açılır pencere tanıma düzeltmesi (doğrulama adayı)

Cam V4, Qt tarafından türetilen pencere sınıfı adına tek başına güvenmez. Control Station sahibi ve `popupWindow` adı, ana içerik ilişkisi ve tek native zemin doğrulanır. Beş yerleşim ve tam saydamlık aralığı korunur. Yalnızca doğrulanan pencere için saydamlık açıkken standart tema zemini tercih edilir; eski bağlantı geri yüklenir. `PARS_MOTION_CONTROL_GLASS_FRAME` kayıtları eşleşme türünü, opaklık okumasını veya kesin tanıma başarısızlığı nedenini bildirir. Genel ayarlar değiştirilmez; gerçek bulanıklık tema ve KWin desteğine bağlıdır.

## v0.1.63 — Tüm yerleşimlerde canlı saydamlık (doğrulama adayı)

Cam V3, widget'ın kendi Appearance / Görünüm bölümündeki saydamlık kutusuna ve %0–100 sürgüsünün tamamına bağlıdır. Ekranda gösterilen saydamlık, içeride saklanan opaklığın tersidir (`100 - değer`); eski tercihler değiştirilmez. %100 saydamlıkta kart dolgusu ve tanınan native pencere zemini tamamen saydam olur. %0'da dolu kartlar opaktır. Kutuyu kapatınca native pencere zemini geri yüklenir ve dolu kartlar opak olur. Metin, simgeler, komut durum renkleri ve isteğe bağlı kenarlıklar bağımsız kalır. Default, Control Center, Flat, Tahoe ve Custom ortak cam bileşenlerini kullanır; yerleşim dosyaları ve kişisel Custom düzeni değiştirilmez. Kurulum beş yerleşimi de ön kontrolden geçirir. Disk güncellemesi sonrası `pars-motion control-glass status` V3 göstermelidir. Açılır pencereyi açtıktan sonra `journalctl --user -b -u plasma-plasmashell.service | grep PARS_MOTION_CONTROL_GLASS_FRAME` ile MATCH/UNMATCHED durumunu kontrol edebilirsin. Gerçek bulanıklık KWin ve Plasma temasına bağlıdır. Genel ayarlar değiştirilmez. `pars-motion control-glass off --yes` eski widget dosyalarına döndürür.

## v0.1.62 — Buzlu cam kontrol merkezi (doğrulama adayı)

Cam V2 yalnızca tanınan Plasma 6.3.6 açılır pencere zeminini varsayılan %42 opaklığa indirir; metin ve simgelerin opaklığına dokunmaz. Native bulanıklık maskesi ve gölge korunur, içteki ikinci kenarlık kaldırılır ve kartlar daha saydam olur. Mevcut widget saydamlık ayarı korunur. Farklı pencere veya çerçeve sınıflarında yerel zemin değiştirilmez. Gerçek bulanıklık için KWin Bulanıklaştırma açık olmalı ve seçili Plasma teması bulanıklık istemelidir. Genel KDE ayarları değiştirilmez. 0.1.61 üzerinde `pars-motion control-glass on --yes` veya **Cam görünümünü güncelle** düğmesi kullanılır. `pars-motion control-glass status` başarılı disk güncellemesinden sonra `revision: V2` göstermelidir. Açılır pencereyi açtıktan sonra `journalctl --user -b -u plasma-plasmashell.service | grep PARS_MOTION_CONTROL_GLASS_FRAME_MATCH` komutu ile native çerçevenin tanınıp tanınmadığını kontrol edebilirsin; eşleşme, gerçek bulanıklığın kanıtı değildir. `pars-motion control-glass off --yes` orijinal dosyalara döndürür.

## v0.1.61 — Cam kontrol merkezi (doğrulama adayı)

Control Station kartındaki **Cam kontrol merkezini etkinleştir** düğmesini veya `pars-motion control-glass on --yes` komutunu kullan. `pars-motion control-glass off --yes` yalnızca beş özgün açılır pencere dosyasını geri yükler. Mevcut widget kurulu olmalı ve yerel QML yapısı uyumlu olmalıdır. Kapsül biçimli saydam kartlar, yumuşak yansıma, yuvarlak simgeler ve ince özel sürgüler eklenir; özgün yerleşim, Wi-Fi/Bluetooth, pil, ses, parlaklık, medya, KDE Connect, kullanıcı profili ve diğer mevcut işlevler korunur. AirDrop veya yeni servis eklenmez. Native Plasma popup penceresinin gerçek arka plan bulanıklığı seçili Plasma temasına ve KWin Bulanıklaştırma efektine bağlıdır; genel tema ve KWin ayarları değiştirilmez. Onay sonrası Plasma paneli kısa süre yeniden yüklenir. `pars-motion control-glass status` disk durumunu gösterir, canlı görünümü değil. Uyumsuz kaynaklarda işlem yazmadan durur. 0.1.61 öncesine uygulama geri alması yapmadan önce cam görünümünü kapat.

## v0.1.60 — Özel simgeler (doğrulama adayı)

Dokuz yönetilen simge alanının her birinde kendi görselini efekt kartından veya Simge Renkleri → Özel simgeler bölümünden seçebilirsin. Her alan ayrı kaydedilir ve sıfırlanır. Başlatıcı seçilen görsele dönüşür; görev ve tepsi simgelerinde özgün hareket/durum küçük bir rozet olarak kalır. Özel simge yoksa önceki tasarım aynen çalışır. PNG/JPEG/WebP/BMP/ICO/GIF/SVG dosyaları kurulu Qt çözücüleri desteklediğinde en fazla 512 px statik PNG olarak kopyalanır; SVG yalnız bağımsız, statik çizim olabilir. Aynı görsel tek kopya olarak `~/.config/pars-motion-artwork` (veya `XDG_CONFIG_HOME`) altında saklanır. Var olan renk okuması kullanılır; yeni polling yoktur. Saat, imleç, SDDM ve yönetilmeyen uygulama simgelerine müdahale edilmez. Güncellemede yönetilen panel kodlarını yenile; native kütüphaneler değişmedi. Gerçek Qt/KDE kabul testi gereklidir.

## v0.1.59 — Akıcı başlatıcı ve Türk simgeleri (doğrulama adayı)

Launcher Motion artık 28 tasarım sunar. Açılış 520 ms, kapanış 420 ms nominal süreyle, KDE animasyon hızına uyumlu tek ve tersine dönebilen zaman çizelgesinde gerçekleşir. Dock Wave aynı hareketi paylaşır. Hilal, Hilal ve Yıldız, Ters Hilal ve Türk Bayrağı eklendi. Hilaller seçili simge rengini kullanabilir; bayrak kırmızı-beyaz kalır. Mevcut 24 seçenek ve tercihler korunur. `upgrade.sh` sırasında yönetilen panel kodları güncellemesine onay verin; yalnız uygulamayı güncellemek kurulu QML'yi değiştirmez. Gerçek FPS ve KDE görünümü hedefte doğrulanmalıdır.

## v0.1.58 — Doğal dalga kenarları ve kompakt Pure (doğrulama adayı)

Blue Breaker, Foam Twins ve Kanagawa Crest çizimlerine kıvrımlı, yumuşak saydam kıyı ve uç geçişleri eklendi; her iki animasyon modunda geçerli. 12 stil, 1.350 ms süre, organik biçim değişimi ve mevcut ayarlar korunur. Native Wind Shift artwork revision 4 gerekir. `bash upgrade.sh` ile güncelle, native güncellemeyi onayla ve gerekiyorsa yeniden oturum aç. Pardus Flow Pure 1.0.7: yalnızca parola alanı 260×40 ve giriş düğmesi 30×30 mantıksal piksele küçültüldü; profil ve diğer sekiz tema korunur. `pars-motion sddm-themes install --yes` ile yerel greeter ön kontrolünden sonra mevcut temayı güncelle. Aktif tema ve SDDM ayarları değişmez. Pure 1.0.5 yedeği `.pars-sddm-1.0.7.bak`; eski yedekler korunur. Gerçek Qt/KWin/SDDM ve performans doğrulaması hedefte gereklidir.

## v0.1.57 — Organik rüzgâr animasyonu (doğrulama adayı)

12 Wind Shift stilinin tamamına hareketli vektör biçim değişimi eklendi. Ayarlarda Tam organik animasyon kutucuğunu aç veya `pars-motion wind configure --organic` çalıştır. Kapalıyken (`--no-organic`) eski hafif animasyon aynen kullanılır. 1350 ms zamanlama, konum, boyut, renk ve diğer tercihler korunur. Native organik revision 1 gerekir; native kütüphaneyi güncelle ve yeni oturum aç. Gerçek Qt/KWin doğrulaması hedefte gereklidir.

## v0.1.56 — Japon Dalgaları Koleksiyonu (validation candidate / doğrulama adayı)

Blue Breaker, Foam Twins ve Kanagawa Crest: referanslardaki dalgalardan yeniden çizilen, arka plansız kobalt, turkuaz ve çivit mavisi katmanlı üç yeni stil. Önceki dokuz stil korunur. Ice White özgün tonları korur; özel renk tüm paleti renklendirir. Wind Shift native kütüphanesini güncelle (artwork revision 3), oturumu kapat/aç ve stil seç veya `pars-motion wind demo --direction right` çalıştır. Gerçek hedef GUI/KWin doğrulaması gereklidir.

## v0.1.55 — GUI doğrulama düzeltmesi (doğrulama adayı)

Dokuz SDDM temasının seçimini ve Fast Shake kalıcı başlangıç davranışını doğrulayan iki eski GUI test beklentisi düzeltildi. Animasyon, native kod ve tema dosyaları değiştirilmedi. Zorunlu hedef Qt/QML ön doğrulaması korunur; başarılı olduktan sonra `bash upgrade.sh` içinde önceki native değişiklikler henüz kurulmadıysa native güncellemeyi onaylayın.

## v0.1.54 — Native doğrulama ve belirgin rüzgâr (doğrulama adayı)

`bash upgrade.sh` ile güncelle, native güncelleme sorusunu onayla. Uygulama ve kurulu native kütüphaneler ayrı sürümlerdir; `pars-motion native-report` gerçek uygulama yolunu, dokuz stil kimliğini, disk/oturum sürümlerini ve olay/çizim sayaçlarını gösterir. `pars-motion native-update --yes` mevcut kullanıcı kütüphanelerini tercihleri değiştirmeden günceller. Eski uygulamayı kapat; native değişiklikten sonra bir kez oturumu kapat/aç. Gerçek rüzgâr denemesi için stil seç, Wind Shift'i etkinleştir ve `pars-motion wind demo --direction right` çalıştır. Büyük scroll ve jestten önce/sonra sayaçlara bak. Anime Gust Arc, Tidal Crest ve Silk Current iki/üç önbellekli katmanla daha belirgin dalgalar sunar; eski altı stil ve 1350 ms süre korunur. Yakın plan ön izleme yalnız ayar penceresini etkiler. Gerçek Qt/KWin ve performans doğrulaması hedef bilgisayarda gereklidir.

## v0.1.53 — Büyük scroll kapsülü ve yeni rüzgâr stilleri (doğrulama adayı)

Fast Shake ve Capsule Scroll birlikte etkinken dikey kaydırma, imleci mevcut büyütme ölçeğinde hareketli kapsüle dönüştürür; kaydırma bitince canlı imleç aynı ölçekte geri gelir. Normal boyutlu scroll korunur. Anime Wind, Anime Waves ve Wave Flow mevcut üç stile eklenir. 1350 ms zamanlama ve kişisel tercihler korunur. Uygulamayı `bash upgrade.sh` ile güncelle; normal kullanıcı olarak `pars-motion upgrade-cursor-scroll --yes` ve `pars-motion install-wind --yes` çalıştır. Bir kez oturumu kapat/aç; gerekirse eksik efektleri etkinleştir. `pars-motion cursor-scroll-status` ve `pars-motion wind status` ile diskteki ve çalışan sürümü kontrol et. Native güncelleme başlangıç tercihini korur ve doğrulanmış yedek alır. Gerçek KWin derleme/ABI, görsel ve performans doğrulaması hedef cihazda gereklidir.

## v0.1.52 — İnce giriş ekranları ve kalıcı etkinleştirme (doğrulama adayı)

SDDM 1.0.6 koleksiyonuna Pardus Flow Pure Slim eklendi; özgün Pure 1.0.5 birebir korundu. Diğer yedi tema daha hafif kontroller ve yeni tasarım ön izlemeleriyle güncellendi. Koleksiyonu yerel greeter ön kontrolünden sonra ayrıca kur; seçili tema değiştirilmez. GUI, CLI ve toplu açma/kapatma artık doğrulanan native efektlerin KWin başlangıç ayarını kaydeder. Yeni kurulan veya yükseltilen native eklenti önce yeni oturumda doğrulanmalı; gerekirse Tümünü Etkinleştir bir kez daha kullanılmalı. GUI otomatik başlatılmaz, yeni arka plan servisi yoktur. Tema geri alma bilinen önceki dosyaları geri yükler; yeni temaları silmez.

## v0.1.51 — Wind Shift uzun ve akıcı rüzgâr (doğrulama adayı)

- Normal KDE animasyon hızında 1350 ms bağımsız rüzgâr animasyonu. Hızlı başarılı jestler animasyonu kesmez veya ileri sıçratmaz; iptal normal hızda en fazla 220 ms içinde söner. KDE masaüstü geçiş hızı değişmez.
- v0.1.50 konum destekli eklenti dahil native güncelleme gerekli: `pars-motion install-wind --yes`, oturumu kapatıp aç, ardından `pars-motion wind status` ve `pars-motion wind on`. Rüzgâr tercihleri değişmez.
- Tek aktif zaman çizelgesi, önbellekli çizgi geometrisi ve küçük sprite; yeni boşta döngü yok. Gerçek Qt/KWin doğrulaması hedefte gerekli.

## v0.1.50 — Wind Shift 3×3 konum ve toplu efektler (doğrulama adayı)

- Efektler → Masaüstü Efektleri → Pars Wind Shift → Ayarlar: 1–9 konum, varsayılan alt orta (8), küçük/orta boyut, renk, stil, yoğunluk ve iki yönlü ön izleme. Eski INI tercihleri korunur. `pars-motion wind configure --position 8 --size medium`.
- Tümünü Etkinleştir, Wind Shift dahil uyumlu panel, imleç ve masaüstü efektlerini işler. Hızlı Kurulum menüsü panel-only, desktop-only ve ayrı önerilen ayarlar seçeneklerini sunar. Kişisel renkler, temalar ve yerleşim korunur. Eksik/uyumsuz bileşenler sonuçta bildirilir.
- Native Wind Shift güncellemesi: `pars-motion install-wind --yes`. Mevcut kullanıcı .so dosyasının doğrulanmış yedeğini alır, eski efekti kapatır (başlangıç tercihini değiştirmez), atomik değiştirir. Yeni oturumdan sonra `pars-motion wind status`, ardından `pars-motion wind on`. Yedeğe dönüş: `pars-motion rollback-wind --yes` (yeniden oturum gerekir). Panel ve native işlemler bağımsızdır; `undo` yalnız son panel/tercih işlemini geri alır.
- DEB paketi kaynak galerisini `/usr/share/pars-motion/wallpapers` altında taşır; normal kullanıcı olarak uygulamadan içe aktarabilirsin. Aktif duvar kâğıdı değiştirilmez.
- Bu paket kaynak/otomatik test doğrulama adayıdır. Gerçek Pardus/Plasma 6.3.6 Wayland, Qt/QML ve native ABI doğrulaması için hedefte `bash verify.sh --panel-qml` ve native kurulum kontrolleri zorunludur. `upgrade.sh` hedef preflight'ını atlamaz.

## v0.1.49 — Scroll sirasinda buyuk imleci koruma

Fast Shake ile buyutulmus imlec, kaydirma sirasinda guncel boyutunu ve canli imlec seklini korur. Son kaydirmadan sonra ayarlanmis bekleme suresi (en az 550 ms) dolunca normal boyuta doner. Normal boyutlu imlecte Capsule Scroll degismez.

Mevcut kurulum icin kaynak klasorunde `bash upgrade-cursor-scroll.sh` calistirin ve onay verin. Betik kurulu kullanici-yerel Fast Shake ve Capsule Scroll eklentilerini derler, her iki derleme tamamlanmadan dosyalari degistirmez, yedekleri kaydeder. Uygulama, panel, tema veya acilis ayarlari degismez. Eklentilerin yeni surumu icin oturumu kapatip yeniden acin. KWin 6.3.6 Wayland ve eslesen kwin-dev gereklidir. Uygulamanin surumunu da guncellemek icin ayrica `bash upgrade.sh` kullanin.


**KDE paneli, imleç efektleri ve sistem sesleri için tek kontrol merkezi** · v0.1.69 · Deneysel ön sürüm · Plasma **6.3.6**

[English](README.md) · [Türkçe](README.tr.md) · [Deutsch](docs/QUICKSTART.md#deutsch) · [Français](docs/QUICKSTART.md#français) · [Español](docs/QUICKSTART.md#español)

## v0.1.48 — Konsole ve merkezî Wind Shift (deneysel)

Altı yeni Konsole vektör animasyonu ve klasik Cursor Reveal; varsayılan Cursor Dock. Konsole kartında yedi önerilen renk ve özel renk seçimi. Uygulamayı güncellemek tek başına yeterli değildir: yönetilen panel kodlarının yenilenmesini onayla. Wind Shift, yalnızca yatay masaüstü kaydırması sırasında ekranın orta karesinde küçük rüzgâr çizgileri gösterir. Efektler > Masaüstü Efektleri bölümünden ayrı olarak kur ve etkinleştir. KWin 6.3.6 Wayland ve eşleşen geliştirme başlıkları gerekir. Hedef Qt/QML doğrulaması zorunludur; gerçek KWin derleme ve performans testi bu ortamda yapılmamıştır.

## v0.1.47 — Control Station akıcılık ve renkler

Dock Wave sırasında Control Station simgesi ekran görüntüsü yerine canlı vektör olarak çizilir. Control Station kartında yedi önerilen renk, özel RGB/HEX, otomatik renk ve sıfırlama bulunur. **Rengi uygula** sadece bu simgenin rengini kaydeder; diğer ayarlar ve seçili animasyon korunur. `bash upgrade.sh` ile güncelle ve yönetilen panel kodlarının yenilenmesini onayla. Gerçek hedef Qt/QML ön doğrulaması zorunludur. Rapor: `docs/VERIFICATION-v0.1.47.txt`.

## v0.1.46 — Control Station simge animasyonları

Altı onaylanan animasyon ve özgün Switch Slide seçeneği eklendi. Magnetic Lock varsayılandır; kayıtlı tercihler, özel widget simgesi ve tıklama alanı korunur. Control Station kartından seçip ön izle ve Uygula ile bağımsız kaydet. `bash upgrade.sh` hedef Qt/QML ön doğrulamasını zorunlu tutar. Rapor: `docs/VERIFICATION-v0.1.46.txt`.

## v0.1.45 — Panel dalgalanması optimizasyonu

Panel ve görev çubuğu yedek dalgasının geometrisi, büyütme oranı, easing, yerel tıklama alanları ve görsel kalitesi korunur. Sabit imleçte gereksiz yerleşim hesaplamaları atlanır; hareket ve tıklamada önceki kontrol aralığına dönülür. `bash upgrade.sh` ile güncelle ve panel yenilemesini onayla. Gerçek Qt/Plasma doğrulaması hedef bilgisayarda yapılmalıdır. Rapor: `docs/VERIFICATION-v0.1.45.txt`.

## v0.1.44 — Görsel aktarımı önbellek düzeltmesi

v0.1.43 sürümündeki aynı zaman damgasından kaynaklanabilen aktarım hatasını giderir. Yeni değişen dosyalar yeniden doğrulanır; kararlı dosyalar için önbellek korunur. Mevcut görseller ve tercihler korunur. Tam yerel doğrulama zorunludur. Rapor: `docs/VERIFICATION-v0.1.44.txt`.

## v0.1.43 — Performans ve akıcılık

Arka plan taraması, ön izleme, dosya aktarımı ve Plasma yapılandırma/okuma işlemleri Qt işçi iş parçacıklarında yapılır. Küçük ön izlemeler dosya değişimini algılayan, 12 MiB tahmini görüntü verisi / 180 giriş sınırına sahip LRU önbellekte tutulur; asıl görseller değiştirilmez. Aynı oturumdaki yinelenen aktarımlar değişmeyen kütüphane dosyalarının özetini yeniden hesaplamaz. Uygulama açılırken KDE önbelleği yeniden oluşturulmaz. Değişmeyen renk seçenekleri ve galeri yerleşimi tekrar oluşturulmaz. Panel başlatıcısının boşta pahalı geometri taraması 50 ms yerine 250 ms aralıkla yapılır; 50 ms açılış kontrolü ve native açılış sinyalleri korunur. Animasyonların süresi, çözünürlüğü, stilleri ve SDDM temaları değiştirilmez.

`bash upgrade.sh` gerçek Qt ve panel QML ön kontrolünü çalıştırır. Panel optimizasyonunu etkinleştirmek için güncellemede sorulduğunda onaylayın veya **Simgeleri güncelle** düğmesini kullanın; panel kısa süre yeniden yüklenir. Mevcut galeriye tekrar görsel kopyalamayın. Performans raporu: `docs/VERIFICATION-v0.1.43.txt`. Gerçek Plasma FPS ve bellek kullanımı henüz ölçülmedi.

## v0.1.42 — Pardus Flow Signature ve Pure

Son iki onaylanan tasarim, mevcut alti temaya ek olarak iki ayri tema olarak sunulur. Signature sol ustte kucuk Pardus amblemi ve yazisi tasir; Pure dekoratif logo ve marka yazisi icermez. Her ikisinde ayni temiz mavi arka plan, gercek kullanici adi/fotografi, parola alani ve sag ust guc dugmeleri vardir. Alt+K klavye, Alt+S oturum, Alt+U diger kullanici secimi icindir. Tasarim on izlemeleri konsepttir; gercek greeter icin canli on izlemeyi kullanin. `bash upgrade.sh` ile guncelleyin, sekiz temanin kurulmasini onaylayin veya uygulamadan Oturum Acma Ekrani > Koleksiyonu kur secin. Etkin tema, galeri, slayt gosterisi ve panel ayarlari degismez. SDDM kurulumundan once 16 yerel greeter testi gerekir.

## v0.1.41 — Arka Planlar

Yeni **Arka Planlar** sayfası masaüstü duvar kâğıtlarını tek görsel veya KDE'nin yerleşik slayt gösterisi olarak yönetir. Hazır süreler: 30, 60, 120 saniye; 5, 10, 15, 30 dakika; 1 ve 24 saat. Özel süre 5–86.400 saniye. Karışık veya ada göre A–Z / Z–A, ekranı doldur/sığdır/esnet/ortala ve ekran seçimi vardır. Seçimler arama ve galeri sayfalarında korunur. Uygula öncesi masaüstüne yazılmaz; yerel oturum D-Bus üzerinden değiştirilir ve okunarak doğrulanır. Slayt gösterisi Pars Motion kapalıyken de KDE tarafından sürdürülür.

### Görselleri nereye koyacağım?

1. ZIP'i çıkar ve `pars-motion-0.1.41/wallpapers/` klasörüne PNG, JPG, JPEG, WebP veya BMP dosyalarını kopyala (alt klasörler de taranır). ZIP yeni galeri görsellerini içermez; önceki SDDM tema varlıkları korunmuştur.
2. Pars Motion'u kapat; çıkarılan proje klasöründe `bash upgrade.sh` komutunu normal kullanıcı olarak çalıştır. Kurulum Qt testlerini yapar ve kaynak görsellerini kalıcı `~/.local/share/pars-motion/wallpapers/` kütüphanesine aktarır (XDG_DATA_HOME varsa onun altındaki `pars-motion/wallpapers/`).
3. **Arka Planlar** sayfasından görsel seç, slayt için en az iki tanesini işaretle, süre/sıralama seç ve **Uygula**.

Sonradan eklemek için Arka Planlar > **Görsel ekle** veya **Klasör ekle** kullan. Bunlar kaynağı değiştirmez, kopyaları SHA-256 ile ayıklar. Kütüphaneyi doğrudan açıp dosyaları oraya da kopyalayabilirsin; doğrudan kopyalanan dosyaların disk adı değiştirilmez, arayüzde temiz ad gösterilir. Tanınan 80 görselin içerik özeti ve dostça Türkçe adı pakettedir; diğer yapay zekâ/otomatik dosya adları numaralı nötr adlara dönüşür. Görsellerin tamamı yeniden kodlanmadan aktarılır. Kaynak klasörden aktarım ikinci bir disk kopyası oluşturur; yer kısıtlıysa doğrudan kütüphaneye kopyalama yöntemini tercih et.

Arka plan kütüphanesi ve slayt bağlantıları uygulama dizininin dışındadır. Uygulama güncellemelerinde, geri dönüşte ve kaldırmada korunur. Etkin bir slaytın kaynak dosyasını silme veya taşıma. Slaytı durdurmak için tek görsel moduna geç. Bu özellik yalnızca açık KDE etkinliğindeki seçili ekranları değiştirir; SDDM giriş ekranı ve panel ayrı kalır. Çoklu ekranlarda KDE her ekranın slayt sıralamasını kendi yönetebilir. Yerel Plasma zamanlayıcısının ilk geçişi tam aralık dolmadan gerçekleşebilir.

KDE Plasma 6.3.6 kaynakları: `wallpapers/image/imagepackage/contents/config/main.xml`, `wallpapers/image/plugin/imagebackend.cpp`, `wallpapers/image/plugin/slidemodel.cpp` ve Plasma scripting API. D-Bus / Qt çalışma testi gerçek KDE oturumunda yapılmalıdır; bu sürümün doğrulama raporu `docs/VERIFICATION-v0.1.41.txt` içindedir.

## v0.1.40 — Pardus Fluent ve Pardus Flow

İki yeni SDDM teması eklendi; mevcut dört tema korunur. Oturum Açma Ekranı > Koleksiyonu kur > tema seç > Uygula. İlk cam kartlı tema Pardus Fluent, son sade tema Pardus Flow. Flow’da klavye menüsü Alt+K ile açılır; oturum ve güç işlemleri sağ üsttedir. Tasarım görseli gerçek greeter ekran görüntüsü değildir; canlı ön izlemeyi kullan. `bash upgrade.sh` yerel GUI testini ve isteğe bağlı 12 SDDM greeter testini çalıştırır; 0.1.38/39 üzerinden Plasma yeniden yüklenmez. SDDM servisi yeniden başlatılmaz.

## v0.1.39 — Etkin simge renkleri

Simge Renkleri sayfasi kayitli ozel rengi veya yapilandirmadan okunan otomatik animasyon rengini gosterir. Her secicide onceki bes renk onerisi, ozel renk ve bagimsiz sifirlama bulunur. Okunamayan otomatik renk tahmin edilmez. v0.1.38 kullanicilari uygulamayi kapatip `bash upgrade.sh` ile guncelleyebilir; yerel Qt arayuz testleri gecerse yalnizca uygulama guncellenir. Plasma yeniden baslatilmaz. Geri donus: `bash install.sh --rollback`.

## v0.1.38 — Dock Wave / Launcher Motion / SDDM

ZIP dosyasini cikardiktan sonra masaustu kullanicisi olarak `bash upgrade.sh` calistir. Qt ve panel on kontrolleri gecerse uygulama ve yonetilen panel bilesenleri guncellenir; kullanici tercihleri korunur. SDDM 1.0.3 guncellemesi ayrica onay ve yonetici yetkisi ister; aktif temayi degistirmez, SDDM servisini yeniden baslatmaz. Test sinirlari ve geri donus icin `docs/VERIFICATION-v0.1.38.txt` dosyasina bak.

## v0.1.37 — SDDM / Independent colors / Dock Wave

**Simge Renkleri** sayfasında 11 animasyonun rengini ayrı ayrı seç veya sıfırla. Otomatik seçenek eski görünümü korur; KDE vurgu rengi değiştirilmez. **Oturum Açma Ekranı** bölümünde dört Pars SDDM 1.0.2 teması seçilebilir, bağımsız test modunda ön izlenebilir ve önceki tema geri alınabilir. Kurulu koleksiyon yeniden kurulmaz; yeni kurulum için sekiz yerel Qt greeter testi zorunludur. Tam boyutlu tepsi simgeleri geçici taşma katmanında büyür; boşta katman ve görüntü kaynakları serbest bırakılır. Mevcut animasyonlar ve sesler korunur. Canlı Qt/Wayland ve bellek ölçümü hedef bilgisayarda yapılmalıdır.

## v0.1.36 — Sistem Sesleri

Sol menüden **Sistem Sesleri** bölümünü aç. Kurulu KDE ses temaları otomatik listelenir. **Koleksiyonu kur** düğmesi paketle gelen Harmony 2, FreeDawn White ve Modern Minimal UI temalarını kurar; Enchanted ve Smooth arşivlerini İndirilenler klasöründe arar. Eksik arşivleri **Arşiv ekle** ile seçebilirsin. Tema ve sesler uygulama içinden dinlenebilir (`paplay` veya `ffplay`). **Olay seslerini düzenle** ile farklı temalardan ses seçip ayrı bir kişisel tema oluşturabilirsin. Uygula, KDE'nin ses teması ve bildirim sesi ayarlarını kaydeder; mevcut animasyonlara dokunmaz. Sadece KDE ve uygulamaların desteklediği olaylar otomatik çalar. GUI ve gerçek KDE oturum testi hedef bilgisayarda yapılmalıdır.

## v0.1.35 — Uyarlamalı Dock Wave performansı

GPU görüntü yakalamaları tek bekleyen istekle sınırlanır. Panel geometrisi önbelleğe alınır; sabit görseller seyrek yenilenir ve görünmeyen gölgeler çizilmez. Gecikme artarsa 16 ms yerine 33 ms güncelleme aralığına geçilir. Aşırı gecikmede özgün KDE paneli geri yüklenir ve tekrarlı taşma penceresi oluşturma döngüsü engellenir. Mevcut tercihler, 24 başlatıcı tasarımı, tepsi dönüşümleri ve dalga geometrisi korunur. Gerçek Qt/Plasma/Wayland doğrulaması gereklidir.

## v0.1.34 — Başlatıcı çizim alanı kırpılma düzeltmesi

Canvas artık QML öğesinin tam mantıksal çizim alanını kullanıyor. Önceki DPR çarpanlı canvasSize, görünür alanı çizim yüzeyinden küçük bırakıp Anadolu Ufku güneşini ve diğer simgeleri kırpıyordu. Yerel yüksek çözünürlüklü ShaderEffectSource yakalaması korunuyor. 24 tasarım ve Dock Wave V8 değişmedi. Canlı Wayland görünümü hedef sistemde doğrulanmalıdır.

## v0.1.33 — Daha akıcı ve yüksek çözünürlüklü Launcher Motion

Cihaz piksel oranına uyumlu vektör çizimi, yönlü easing, kare başına gereksiz Canvas yenilemesinin kaldırılması, daha net başlatıcı/widget yakalamaları ve daha yumuşak 170 ms Dock Wave tepkisi. Yerel tıklama alanları ve 24 tasarım korunur. Canlı Wayland görünümü hedef sistemde doğrulanmalıdır.

Dolphin klasörü, Konsole imleci, Soft Gear, görev simgeleri, yerel KDE Kickoff/Kicker başlatıcısı, Wi-Fi, ses, Bluetooth, pano geçmişi, saat ve isteğe bağlı Control Station animasyonlarını yönetir. Launcher Motion 24 başlatıcı dönüşümü sunar; yerel simgeyi ve tıklama alanını korur. Mevcut dock ve Panel Colorizer korunur; yeni dock veya widget gerekmez.

## v0.1.31 — Launcher Motion / Dock Wave uyumu

Launcher Motion etkin olduğunda yerel Kickoff/Kicker simgesinin kaynak katmanı gizlenir. Dock Wave artık gizlenen kompakt simgeyi değil, Launcher Motion dönüşümünü çizen görsel katmanı yakalar. Böylece başlatıcı ortak dalga büyütmesine katılır; gerçek KDE tıklama alanı korunur. Dalga yüzeyi kapandığında yerel dönüşüm katmanı geri yüklenir. Sistem tepsisi canlı dönüşümleri ve sabit çizgi gölgesi değiştirilmedi. Hedef Wayland oturumunda canlı görünüm ayrıca doğrulanmalıdır.

## v0.1.30 — Launcher Motion + Dock Wave V8

Launcher Motion, KDE uygulama başlatıcısı menüsü açılıp kapanırken özgün simgeyi 28 tasarımdan biriyle dönüştürür. Pars Paw, Iris, Pixel, Fold, Nova, Cascade, Bloom, Eclipse, Flux, Prism, Helix, Compass, Lift, Linkage, Pulse, Portal, Signature ve Pardus/Anadolu temalı tasarımlar arasından seçim yapılabilir. Tercih kalıcıdır ve geri alınabilir. Canlı QML/Wayland görünümü hedef sistemde doğrulanmalıdır.

Sabit çizgi modunda gölge gerçek simge çizim boyutunu kullanır ve simgenin altına kısa bir mesafe girer. Sabitlenmiş kapalı uygulamalar ve KDE uygulama menüsü için görünmez taban noktası kullanılır; sahte açık pencere göstergesi çizilmez. Hareketli çizgi modu ve V7 sistem tepsisi dönüşümleri korunmuştur. Canlı tema çizimi hedef sistemde doğrulanmalıdır.

## v0.1.28 — Dock Wave V7

Görünür sistem tepsisi simgeleri artık resim kopyalamak yerine canlı yerel QML dönüşümleri kullanır. Taşma yüzeyi başarısız olduğunda bağımsız yerel dalga devreye girer; panel yüksekliği büyümeyi sınırlayabilir. **Sabit çizgi + bağlantı gölgesi** seçeneği, sabit göstergenin iki ucunu hareketli simgenin alt köşelerine düz kenarlarla bağlar. `pars-motion wave-style fixed` veya Dock Wave kartından seçilebilir. Varsayılan hareketli çizgi değişmedi. Hedef ön kontrolünde gerçek Qt dönüşümü ve geri dönüş ayrı bir test sahnesinde sınanır; canlı Wayland görünümü ve tıklama davranışı hedef sistemde kontrol edilmelidir.

## v0.1.27 — Dock Wave V6

Dock Wave kartında **Hareketli çizgi + gölge** (varsayılan) ve **Sabit çizgi + gölge** seçenekleri bulunur. Uygula ile kaydet veya `pars-motion wave-style fixed` / `pars-motion wave-style follow` kullan. Tercih tek başına Plasma yeniden başlatılmadan kaydedilir ve geri alınabilir. Görünür sistem tepsisi simgelerine ayrı pasif gözlemci eklendi; uygulamanın ses/sessiz rozeti büyüyen simgeye taşınır, yerel tıklama alanı korunur. Gerçek çizim hedef Wayland oturumunda doğrulanmalıdır.

## v0.1.26 — Birlesik Dock Wave V5

Gorev simgeleri ve uyumlu panel widget'lari ayni geometriyi ve tek tiklama-gecirgen tasma yuzeyini kullanir. Gorev simgeleri canli cizimdir; diger gorunur widget'lar sinirli bellek ici yakalama kullanir. Acik uygulama isareti simgeyle birlikte hareket eder; etkin pencerede vurgu rengi, simge durumuna kucultulmus pencerede soluk renk, dikkat gerektiren pencerede amber kullanilir. Buyutme ile yumusak golge belirginlesir. Yerel tiklama alanlari korunur. Dock Wave kapatildiginda yerel cizgi geri gelir; uyumsuz satirlar ve yakalama hatalari yerel gosterime doner. Qt on kontrolu artik gorev cizimini ve denetleyicisini de derler; kurulum V5 hazir mesajlarini kontrol eder. Gercek Wayland cizimi ve ucuncu taraf widget'lar hedef bilgisayarda denenmelidir.

## v0.1.25 — Plasma bağlamına duyarlı Panel Wave ön kontrolü

KDE, `org.kde.plasma.plasmoid` türlerini kendi çalışma ortamında kaydeder. Bağımsız Qt motoru, değiştirilmemiş paneli bile derleyemeyebilir. `bash verify.sh --install-deps --panel-qml` denetleyiciyi ve gerçek eklenen QML parçalarını (yerel QtQuick sürümü; yalnızca testte Plasmoid yerine QtObject) derler, sözdizimini denetler ve özgün/yamalı paneli karşılaştırır. Yalnızca birebir aynı tek çalışma zamanı import hatası yerel panel derlemesini erteler; diğer hatalar engeller. Tam otomatik test paketi yine çalışır. Başarılı olursa `bash install.sh` ve `~/.local/bin/pars-motion dock-wave on --yes` ile uygula. Canlı hazır mesajı ve otomatik geri alma zorunludur; görsel davranış ayrı doğrulanır.

## v0.1.22 — Panel Wave V2

Her panel widget kapsayıcısına ayrı pasif fare gözlemcisi eklendi. Denetleyici gerçek panel ekran geometrisini kullanır; bir widget yakalama hatası diğerlerinin dalgasını iptal etmez. Görsel katmana sınırlı taşma alanı bırakılır. Normal simgeler ve yerel tıklama alanları değişmez; görev simgesi dalgası ve Fast Shake kaynakları korunur. Sıkışık panelde görsel katman komşu gruba taşabilir. Günlükte denetleyici durumu, algılanan bileşenler, çizim ve hata nedenleri ayrıştırılır. Gerçek Wayland görünümü hedef bilgisayarda doğrulanmalıdır.

## v0.1.21 — Panel Wave

Dock Wave artık uyumlu yatay Plasma 6.3.6 panellerindeki görünür widget'ları otomatik tanır: uygulama başlatıcı, saat, masaüstünü göster ve diğer bileşenler. Tek sıralı sistem tepsisinde Wi-Fi, Bluetooth, ses ve pano gibi simgeler ayrı büyür; çok sıralı tepsi bütün olarak ele alınır. Çalışan görev simgesi Dock Wave V4 ayrı bir dalga grubu olarak aynen korunur. Büyütme %70'e kadar olup ekran kenarlarında ve sıkışık alanlarda sınırlanır. Normal boyutlar, panel düzeni ve yerel tıklama alanları korunur. Genel katman küçük widget görsellerini yalnızca bellekte yakalar ve sınırlı sıklıkla yeniler; desteklenmeyen bileşenlerde veya çizim hatasında yerel gösterime dönülür. Gizli açılır pencere içerikleri yakalanmaz. Üçüncü taraf widget'lar ve canlı Wayland görünümü hedef sistemde doğrulanmalıdır.

Mevcut Dock Wave anahtarı veya güncelleme sonrası `pars-motion dock-wave on --yes` kullanılır. `pars-motion dock-wave status` panel desteğinin hazır olup olmadığını gösterir. Kurulum yeni denetleyicinin günlükte hazır olmasını kontrol eder; QML hatasında veya hazır işaretinin gelmemesi halinde geri alır. Kapatmak için `pars-motion dock-wave off --yes` kullan.

## v0.1.20 — İmleç sallama tetikleme süresi

**Efektler → Fare ve imleç → Fast Shake Vector → Ayarlar** bölümünde **Tetikleme süresi** kaydırıcısı bulunur (50–600 ms, varsayılan 120 ms). Bu değer büyüme animasyonu süresi değil, gereken en kısa uygun sallama süresidir. Hızlı ve yeterince geniş yön değişimi şartı devam eder; kesin tetikleme anı harekete bağlıdır.

Eski 0.1.2 eklentisi kuruluysa Ayarlar içindeki **Fast Shake’i güncelle** düğmesini kullan veya masaüstü kullanıcısı olarak `pars-motion upgrade-shake --yes` çalıştır. Eşleşen `kwin-dev`, Qt6 geliştirme paketleri, CMake ve C++ derleyicisi gerekir. Eski kullanıcı eklentisi yedeklenir; derleme başarısızsa dosya değiştirilmez. Bir kez oturumu kapatıp aç; KWin otomatik yeniden başlatılmaz. Başlangıç tercihlerin korunur. Yeni eklenti kurulduktan sonra `pars-motion shake trigger-ms 120` yalnızca bu değeri kaydeder. Efekt oturum başlangıcına ayarlı değilse yeniden etkinleştir. Değeri okumak için `pars-motion shake trigger-ms` kullan. Mevcut `vector-0.1.2` HD görsel dizini korunur.

Tam doğrulama için gerçek C++ algılayıcı testi ve Qt testleri zorunludur; derleyici yoksa `build-essential` kur. Canlı KWin 6.3.6 Wayland doğrulaması ayrıca gerekir. Dock Wave V4 ve tüm panel QML dosyaları aynen korunmuştur.

## v0.1.19 — Kalici Dock Wave cizimleri

Tasima katmani artik KDE baslaticisi, yukleme ogesi veya pencere ogesi degistiginde yeniden olusturulmayan bagimsiz cizimler kullaniyor. Uygulama kimligi ve konumuyla eslestirerek ayni buyutulmus simgeyi korur; kisa model boslugunda komsular da yerlerini korur. Gecersiz fare koordinatlari ve gecici satir degisiklikleri sinirli sureyle koprulenir. Surukleme, sag tik ve desteklenmeyen duzenlerde normal simgeler geri gelir. Tiklama sonrasi tolerans 450 ms, kabul edilen etkinlestirme toleransi en fazla 1200 ms. Panel boyutu, tercihler ve yerel tiklama alanlari degismez.

139 çekirdek testi ve 23 QML JavaScript simülasyon kontrolü başarılı. 18 GUI testi için PyQt6 gerekli; gerçek Wayland görsel geçişi henüz doğrulanmadı. Güncelleme: `bash verify.sh --install-deps`, `bash install.sh`, `~/.local/bin/pars-motion dock-wave on --yes`.

## v0.1.18 — Kesintisiz Dock Wave

Normal simge boyutu, panel dışına doğru %70'e kadar büyütme ve dalga aralıkları korunur. Sol tıklama artık büyütmeyi sıfırlamaz. Geçici fare yakalamaları için en fazla 220 ms bırakma toleransı ve 1500 ms basılı tutma toleransı kullanılır. Dolphin, Konsole ve Ayarlar'ın etkin özel animasyonu kabul edilen başlatıcı tıklamasıyla başlar. Gerçek başlatma durumu devralır; 1800 ms içinde doğrulama gelmezse ön animasyon geri döner. Diğer uygulamaların yerel yükleme göstergesi büyütülen çizimle birlikte görünür. Sağ tık, sürükleme ve desteklenmeyen panel durumlarında normal simgeler geri gelir. Panel ve yerel tıklama bölgeleri değişmez.

Güncelleme: `~/.local/bin/pars-motion dock-wave on --yes` veya uygulamadaki **Simgeleri güncelle**. İkisi de yerel tıklama kancalarını ve QML çizimlerini birlikte günceller; mevcut tercihler ve panel düzeni korunur. Kurulumdan önce `bash verify.sh --install-deps` çalıştırın. 136 çekirdek testi ve 12 QML JavaScript simülasyon kontrolü başarılı; 18 GUI testi bu ortamda PyQt6 olmadığı için çalıştırılamadı. Canlı Plasma/Wayland doğrulaması ayrıca gerekli.

## v0.1.15 — Qt testlerini hazırlama ve çalıştırma

Pardus/Debian üzerinde kaynak klasöründe normal kullanıcı olarak `bash verify.sh --install-deps` çalıştırın. Gerçek Qt çizim ve tıklama ön kontrolü başarısızsa APT ile `python3-pyqt6` kurulumu teklif edilir; ardından ön kontrol ve tüm testler çalışır. Yalnızca 17 grafik testi için `bash verify.sh --install-deps --gui-only`, yalnızca Qt ön kontrolü için `bash verify.sh --probe-qt` kullanılabilir. `PARS_TEST_PYTHON` ile önceden hazırlanmış bir Python ortamı seçilebilir.

120 çekirdek test başarılı (7 yeni doğrulama testi dahil). 17 gerçek GUI testi bu derleme ortamında PyQt6 olmadığı ve paket sunucularına erişilemediği için henüz çalıştırılamadı. Tam test sonucu başarılı değildir. Grafik testleri izole geçici kullanıcı dizinlerinde, offscreen Qt ile çalışır; gerçek Plasma oturumu ve ayarları değiştirilmez. Mevcut animasyon ve arayüz kodları değiştirilmemiştir. Canlı Plasma entegrasyon testi ayrıca gerekir.

## v0.1.14 — Yeni arayüz ve zorunlu testler

- Sol menü: Efektler, Görünüm ve Bakım. Efektler kategori ve arama ile süzülür; dar pencerelerde bir, geniş pencerelerde iki kart sütunu kullanılır.
- Ayarlar kartındaki dört görsel seçeneğe tıklayarak animasyonu önizle. Dolphin rengi ve saat yazı tipi ilgili kartlara taşındı. Mevcut 10 panel ve iki imleç efekti, çizimler ve kalıcı tercihler korunur.
- Seçili sayfaya göre ortak **Kaydet ve uygula** düğmesi çalışır. Görünüm temaları yalnızca değiştirilen tercihler için uygulanır. Ctrl+S kaydet, Ctrl+F efekt ara.
- Qt testleri artık zorunlu: `bash verify.sh` eksik bağımlılık, hata veya atlanan test durumunda başarısız olur. `--core-only` yalnızca açıkça sınırlı doğrulama içindir.
- Derleme doğrulaması: 113 çekirdek test başarılı, 17 Qt testi PyQt6 yokluğu nedeniyle çalıştırılamadı; tam doğrulama başarısız/engellenmiş durumdadır. Gerçek KDE denemesi ayrıca gereklidir. Bu paket deneysel ön sürümdür.

## v0.1.13 — Tek uygulama, ortak kaydetme

- **Efektler:** 10 panel animasyonu ve Capsule Scroll ile Fast Shake Vector. Arama, bölüm seçici, Dene ve Aç/Kapat kartları; desteklenmeyen bileşenler etkinleştirilemez.
- **Sistem Ayarları:** Soft Gear, Gear, Cogwheel ve Settings seçenekleri. Seçince örnek oynar; **Dene** ile tekrar göster. Dört seçenek ve diğer panel efektleri **Kaydet ve uygula** ile birlikte kaydedilir. Yeni üç stilin orijinal V2 renkleri, merkezlenmiş kare çizimi ve 1250 ms dönüşü korunur.
- **Tümünü kur ve aç:** Mevcut efektleri ve gerekiyorsa yeni çizimleri uygular; bekleyen dişli ve klasör rengini de kaydeder. Uyumlu imleç eklentilerini mevcut kurulumlarından kullanır. Yeni eklentide yeniden giriş gerekebilir; testten sonra karttan **Oturum açılışında** seçilir. Görünüm temaları kendiliğinden değiştirilmez.
- **Bakım:** Son panel/tercih işlemi geri alınabilir. Dişli rengi ve panel seçimi aynı işlemde kaydedildiyse birlikte geri döner. Hazır bileşenlerde yalnızca tercih değişimi için yeniden başlatma veya yönetici izni gerekmez. Simgeleri güncelle kısayolu mevcut kurulum eski çizimleri içerdiğinde görünür.

Seçimler XDG kullanıcı yapılandırma dizininde (`~/.config/pars-motion-live.rc`, `~/.config/pars-motion-gear.rc`, `~/.config/pars-motionrc`) saklanır. Temalar ayrı Görünüm bölümünden bilinçli olarak uygulanır. Kurulum veya güncelleme panel düzenini kendiliğinden değiştirmez.

## Panel simgeleri (v0.1.11)

V6/V7 katmanlı Dolphin klasörü tam boyutlu olarak geri getirildi. Dolphin açılırken kapak açılır ve belge yükselir; son pencere kapanırken belge geri çekilir (normal hızda 480/380 ms). Efekt açıkken başlatıcı ve çalışan pencere aynı özel çizimi kullanır. Ayarlar, Konsole ve Pano değişmedi. **Simgeleri güncelle** veya `pars-motion refresh-icons --yes` komutuyla uygula. Panel kısa süreli yeniden başlar; tercihler korunur.

## v0.1.8 yenilikleri

- **Efektler:** Fare ve imleç, uygulamalar, sistem tepsisi ve saat için küçük önizlemeli kartlar; arama, bölüm kısayolları ve sabit toplu işlem düğmeleri. Açıklamalar araç ipuçlarında.
- **Fast Shake Vector 0.1.3:** Kurulu çalışan eklenti yalnızca açık güncelleme isteğiyle değiştirilir. Eksikse paket içindeki C++ kaynaklarıyla kurulabilir. Material Cursors için özel 256 px SVG tabanlı görseller hazırlanabilir; uygulamaya göre imleç şekli değişimi korunur. Ayarlar penceresinde sallama eşiği, büyüme/küçülme süresi, büyük kalma süresi ve büyütme oranı düzenlenir.
- **Tümünü kur ve aç / Tümünü kapat:** Uyumlu panel ve imleç efektleri birlikte yönetilir. Tema ve panel yerleşimi değişmez. Eksik yerel eklenti derlenebilir; ilk kurulumda yeniden giriş gerekebilir. Yeni yerel efektlerde oturum açılışı ayrıca seçilir; var olan başlangıç tercihleri korunur, toplu kapatma bunları kapatır. Kısmi hatalar bildirilir.

### Günlük kullanım

Uygulamayı aç. Efektler sekmesinde imleç kartlarındaki anahtarlar anında çalışır. Panel kartları ve dişli tasarımı için **Kaydet ve uygula** düğmesine bas. Bütün uyumlu efektleri birlikte kullanmak için üstteki **Tümünü kur ve aç** düğmesini seç. Ayarlar ve görünüm birbirinden ayrıdır. Yeni yerel kurulumdan sonra gerekirse oturumu kapatıp aç ve yeniden etkinleştir. Kurulu Vector eklentisi ve özel görseller güncelleme sırasında yeniden kurulmaz.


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

- **DEB:** Paket yöneticisinden dosyayı aç veya dosyanın klasöründe `sudo apt install ./pars-motion_0.1.17_all.deb` çalıştır.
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

Dolphin animasyonu açıkken özel katmanlı klasör çizimi kullanılır; efekt kapalıyken seçili tema simgesi geri gelir. Konsole tema simgesini ve özel imleç katmanını kullanır. Sistem Ayarları açık efektte seçilen dört dişli tasarımından birini, efekt kapalıyken tema simgesini kullanır. Simge teması dosyaları değiştirilmez. Uygulama simgesi hicolor PNG/SVG boyutlarında kaydedilir ve KDE uygulama önbelleği paket kurulumunda yenilenir.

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

**Test ve sınırlar:** Güncel test sonuçları docs/TESTING.md ve sürüm test günlüğündedir. Grafik arayüz testlerinde Qt eksikliği tam doğrulamayı engeller; atlamaya izin verilmez. Canlı KDE ortamında arayüz ve QML çizimi doğrulanmadı. İlk kurulumda sistem QML dosyaları değiştiği için bilgisayardaki diğer kullanıcı hesapları da etkilenebilir. Sürüm Alpha'dır; şifresiz sudo ayarı veya saklanan parola yoktur. Control Station ayrıca kurulu olmalıdır. Google Sans pakete dahil değildir. [Test listesi](docs/TESTING.md) · [Lisans](LICENSE) · [Yayın kılavuzu](docs/RELEASE.md).


### 0.1.71

Dock Wave v15: 16 ms hedef hareket aralığı, tıklama sırasında birleştirilmiş panel taramaları, yüke göre seyrekleşen yedek görsel yenilemeleri, korunan çözünürlük ve yerel güvenlik mekanizması. Deneysel D5 cam kırılması ayrı bir oturum denemesidir; bu güncelleme kurulu cam kütüphanesini değiştirmez.
