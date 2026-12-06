"""Small dependency-free UI translation catalog and persistent locale choice.

Technical logs deliberately retain their original text for issue reporting.
Translations are authored together so all locales have identical message keys.
"""
from __future__ import annotations
import locale
import json
import os
from pathlib import Path
import tempfile

LANGUAGES = {'en':'English', 'tr':'Türkçe', 'de':'Deutsch', 'fr':'Français', 'es':'Español'}
MODES = ('auto', *LANGUAGES)

# English | Turkish | German | French | Spanish
MESSAGES = {
    'control_glass_profile': ('Popup glass profile', 'Kontrol merkezi cam profili', 'Glasprofil des Kontrollzentrums', 'Profil de verre du centre', 'Perfil de cristal del centro'),
    'control_glass_on': ('Enable Glass popup', 'Cam kontrol merkezini etkinleştir', 'Glas-Kontrollzentrum aktivieren', 'Activer le centre en verre', 'Activar centro de cristal'),
    'control_glass_update': ('Update Glass popup', 'Cam görünümünü güncelle', 'Glas-Ansicht aktualisieren', 'Mettre à jour le verre', 'Actualizar vista de cristal'),
    'control_glass_off': ('Restore original popup', 'Özgün kontrol merkezine dön', 'Originalansicht wiederherstellen', 'Restaurer le centre original', 'Restaurar centro original'),
    'control_glass_hint': ('Rounded translucent cards; native Plasma blur depends on your theme and KWin Blur setting.', 'Yuvarlak, saydam kartlar; gerçek bulanıklık Plasma temasına ve KWin Bulanıklaştırma ayarına bağlıdır.', 'Runde transparente Karten; Unschärfe hängt vom Plasma-Design und KWin ab.', 'Cartes arrondies translucides ; le flou dépend du thème Plasma et de KWin.', 'Tarjetas translúcidas redondeadas; el desenfoque depende del tema Plasma y KWin.'),
    'control_glass_confirm': ('Change only the Control Station popup appearance? Your controls, layout selection and preferences remain intact; Modular redesigns Default. Plasma briefly restarts.', 'Yalnızca Control Station açılır penceresinin görünümü değişsin mi? Kontroller, yerleşim seçimi ve tercihler korunur; Modular, Default düzenini yeniden tasarlar. Plasma kısa süre yeniden yüklenir.', 'Nur die Ansicht ändern? Bedienelemente, Layoutauswahl und Einstellungen bleiben erhalten; Modular gestaltet Default neu. Plasma wird kurz neu gestartet.', 'Modifier uniquement l’apparence ? Les commandes, le choix de disposition et les préférences sont conservés ; Modular redessine Default. Plasma redémarre brièvement.', '¿Cambiar solo la apariencia? Se conservan controles, selección de diseño y preferencias; Modular rediseña Default. Plasma se reinicia brevemente.'),
    'theme_short_refresh': ('Refresh','Yenile','Aktualisieren','Actualiser','Actualizar'),
    'theme_short_restore': ('Restore appearance','Görünümü geri al','Design wiederherstellen','Restaurer l’apparence','Restaurar apariencia'),
    'theme_short_install': ('Install themes','Temaları kur','Designs installieren','Installer les thèmes','Instalar temas'),
    'theme_short_custom': ('Custom color','Özel renk','Eigene Farbe','Couleur personnalisée','Color personalizado'),
    'all_categories': ('All categories','Tüm kategoriler','Alle Kategorien','Toutes les catégories','Todas las categorías'),
    'category_filter': ('Filter by category','Kategoriye göre filtrele','Nach Kategorie filtern','Filtrer par catégorie','Filtrar por categoría'),
    'jump_section': ('Jump to section','Bölüme git','Zum Abschnitt','Aller à la section','Ir a la sección'),
    'quick_pending_on': ('Pending effect toggles are replaced; chosen artwork and folder color are saved.','Bekleyen efekt seçimleri yerine tümü açılır; seçtiğin dişli ve klasör rengi kaydedilir.','Offene Effektauswahl wird ersetzt; Symbolstil und Ordnerfarbe werden gespeichert.','Les effets en attente sont remplacés ; le style et la couleur sont enregistrés.','Se sustituyen los efectos pendientes; se guardan el estilo y el color.'),
    'capsule_description': ('The pointer smoothly morphs into a grey capsule with a turquoise direction bar while scrolling, then returns to the current cursor.', 'Kaydırırken imleç, turkuaz yön çizgili gri kapsüle yumuşakça dönüşür; sonra mevcut imlece geri döner.', 'Beim Scrollen verwandelt sich der Zeiger sanft in eine graue Kapsel mit türkisem Richtungsbalken und anschließend zurück.', 'Au défilement, le pointeur se transforme en capsule grise avec un trait turquoise, puis reprend sa forme.', 'Al desplazarte, el puntero se transforma suavemente en una cápsula gris con una barra turquesa y luego vuelve.'),
    'capsule_note': ('System-wide KWin 6.3.6 Wayland effect · 220 ms transition · 250 ms idle delay. Changes here are immediate; your cursor theme and panel stay unchanged.', 'KWin 6.3.6 Wayland sistem geneli efekti · 220 ms geçiş · 250 ms bekleme. Buradaki değişiklikler anında uygulanır; imleç teması ve panel korunur.', 'Systemweiter KWin-6.3.6-Wayland-Effekt · 220 ms Übergang · 250 ms Wartezeit. Änderungen gelten sofort; Cursorthema und Leiste bleiben unverändert.', 'Effet KWin 6.3.6 Wayland global · transition 220 ms · délai 250 ms. Les changements sont immédiats ; thème et panneau conservés.', 'Efecto global KWin 6.3.6 Wayland · transición de 220 ms · espera de 250 ms. Los cambios son inmediatos; tema y panel intactos.'),
    'capsule_startup': ('Enable at login (after testing)', 'Oturum açılışında etkinleştir (testten sonra)', 'Bei Anmeldung aktivieren (nach Test)', 'Activer à la connexion (après test)', 'Activar al iniciar sesión (tras probar)'),
    'capsule_active': ('Loaded in KWin — active', 'KWin’e yüklü — açık', 'In KWin geladen — aktiv', 'Chargé dans KWin — actif', 'Cargado en KWin — activo'),
    'capsule_inactive': ('Installed — off', 'Kurulu — kapalı', 'Installiert — aus', 'Installé — désactivé', 'Instalado — desactivado'),
    'capsule_unknown': ('Could not verify KWin status. Hover here for details or refresh.', 'KWin durumu doğrulanamadı. Ayrıntı için üzerine gel veya yenile.', 'KWin-Status nicht bestätigt. Details per Mauszeiger oder aktualisieren.', 'État KWin non vérifié. Survolez pour les détails ou actualisez.', 'Estado de KWin sin verificar. Pasa el cursor para detalles o actualiza.'),
    'capsule_incompatible': ('Requires KWin 6.3.6 on Wayland.', 'KWin 6.3.6 ve Wayland gerekir.', 'Erfordert KWin 6.3.6 unter Wayland.', 'Requiert KWin 6.3.6 sous Wayland.', 'Requiere KWin 6.3.6 en Wayland.'),
    'capsule_relogin': ('Library installed, not discovered by KWin. Log out and back in, then refresh.', 'Eklenti kurulu, KWin henüz görmüyor. Oturumu kapatıp aç, ardından yenile.', 'Installiert, von KWin noch nicht erkannt. Erneut anmelden und aktualisieren.', 'Installé, non détecté par KWin. Reconnectez-vous puis actualisez.', 'Instalado, KWin aún no lo detecta. Vuelve a iniciar sesión y actualiza.'),
    'capsule_missing': ('Native effect not installed. Install only if you want to use it.', 'Yerel efekt kurulu değil. Kullanmak istersen kur.', 'Nativer Effekt fehlt. Nur bei Bedarf installieren.', 'Effet natif absent. Installez-le si souhaité.', 'Falta el efecto nativo. Instálalo si lo deseas.'),
    'capsule_install': ('Install Capsule Scroll', 'Capsule Scroll’ü kur', 'Capsule Scroll installieren', 'Installer Capsule Scroll', 'Instalar Capsule Scroll'),
    'capsule_install_note': ('Compile the bundled effect with matching kwin-dev and Qt6 development packages. Installation is user-only and does not enable the effect. A new login may be needed.', 'Paket içindeki efekt, eşleşen kwin-dev ve Qt6 geliştirme paketleriyle derlenir. Yalnızca kullanıcı hesabına kurulur, etkinleştirilmez. Yeniden giriş gerekebilir.', 'Effekt mit passendem kwin-dev und Qt6-Entwicklungspaketen bauen. Installation nur für den Benutzer, ohne Aktivierung. Neuanmeldung ggf. nötig.', 'Compiler avec kwin-dev correspondant et les paquets de développement Qt6. Installation utilisateur sans activation ; reconnexion possible.', 'Compilar con kwin-dev correspondiente y paquetes de desarrollo Qt6. Instalación de usuario sin activación; puede requerir nueva sesión.'),
    'language': ('Language','Dil','Sprache','Langue','Idioma'),
    'auto_language': ('System language','Sistem dili','Systemsprache','Langue du système','Idioma del sistema'),
    'subtitle': ('Make your KDE panel feel more alive.','KDE paneline hareket kat.','Mehr Leben für deine KDE-Leiste.','Animez votre panneau KDE.','Da vida a tu panel KDE.'),
    'animations': ('Effects','Efektler','Effekte','Effets','Efectos'),
    'appearance': ('Appearance','Görünüm','Darstellung','Apparence','Apariencia'),
    'maintenance': ('Maintenance','Bakım','Wartung','Maintenance','Mantenimiento'),
    'apps': ('Application icons','Uygulama simgeleri','Anwendungssymbole','Icônes des applications','Iconos de aplicaciones'),
    'tray': ('System tray','Sistem tepsisi','Systemabschnitt','Zone de notification','Bandeja del sistema'),
    'clock_section': ('Clock','Saat','Uhr','Horloge','Reloj'),
    'choose_intro': ('Choose what moves. Try any preview without changing your real panel.','Hareket etmesini istediğin simgeleri seç. Önizlemeler gerçek paneli değiştirmez.','Wähle die gewünschten Animationen. Vorschauen ändern deine Leiste nicht.','Choisissez les animations. Les aperçus ne modifient pas votre panneau.','Elige qué animar. Las vistas previas no cambian tu panel.'),
    'search': ('Find an animation…','Animasyon ara…','Animation suchen…','Rechercher une animation…','Buscar animación…'),
    'empty_search': ('No matching animations.','Eşleşen animasyon yok.','Keine passenden Animationen.','Aucune animation correspondante.','No hay animaciones coincidentes.'),
    'all_on': ('Select all','Tümünü seç','Alle auswählen','Tout sélectionner','Seleccionar todo'),
    'all_off': ('Turn all off','Tümünü kapat','Alle ausschalten','Tout désactiver','Desactivar todo'),
    'on': ('On','Açık','An','Activé','Activado'),
    'off': ('Off','Kapalı','Aus','Désactivé','Desactivado'),
    'unavailable': ('Component missing','Bileşen bulunamadı','Komponente fehlt','Composant absent','Falta el componente'),
    'enabled': ('Active on panel','Panelde etkin','In der Leiste aktiv','Actif sur le panneau','Activo en el panel'),
    'disabled': ('Inactive on panel','Panelde kapalı','In der Leiste inaktiv','Inactif sur le panneau','Inactivo en el panel'),
    'will_enable': ('Will turn on','Etkinleştirilecek','Wird aktiviert','Sera activé','Se activará'),
    'will_disable': ('Will turn off','Kapatılacak','Wird deaktiviert','Sera désactivé','Se desactivará'),
    'legacy': ('Earlier script detected','Eski betik algılandı','Früheres Skript erkannt','Ancien script détecté','Script anterior detectado'),
    'legacy_selected': ('Selected for migration','Geçiş için seçili','Für Übernahme gewählt','Sélectionné pour la migration','Seleccionado para migrar'),
    'try': ('Try','Dene','Testen','Essayer','Probar'),
    'next_minute': ('Next minute','Sonraki dakika','Nächste Minute','Minute suivante','Minuto siguiente'),
    'demo_level': ('Demo level','Örnek seviye','Testpegel','Niveau de démo','Nivel de prueba'),
    'demo_only': ('Preview only; does not change your panel or system settings.','Yalnızca önizleme; panelini veya sistem ayarlarını değiştirmez.','Nur Vorschau; ändert weder Leiste noch Systemeinstellungen.','Aperçu uniquement ; ne modifie pas le panneau ni les réglages système.','Solo vista previa; no cambia el panel ni los ajustes del sistema.'),
    'setup': ('Set up animations','Animasyonları kur','Animationen einrichten','Installer les animations','Instalar animaciones'),
    'save': ('Save changes','Değişiklikleri kaydet','Änderungen speichern','Enregistrer','Guardar cambios'),
    'review': ('Review','İncele','Prüfen','Vérifier','Revisar'),
    'discard': ('Discard changes','Değişiklikleri bırak','Änderungen verwerfen','Annuler les modifications','Descartar cambios'),
    'refresh': ('Refresh status','Durumu yenile','Status aktualisieren','Actualiser le statut','Actualizar estado'),
    'ready_title': ('Ready to customize','Özelleştirmeye hazır','Bereit zum Anpassen','Prêt à personnaliser','Listo para personalizar'),
    'ready_text': ('Ordinary changes are saved without a password or a Plasma restart once modules are prepared.','Modüller hazır olduğunda günlük ayarlar parola ve Plasma yeniden başlatması olmadan kaydedilir.','Nach der Einrichtung brauchen normale Änderungen weder Passwort noch Plasma-Neustart.','Une fois les modules préparés, les réglages courants ne nécessitent ni mot de passe ni redémarrage.','Con los módulos preparados, los cambios normales no requieren contraseña ni reiniciar Plasma.'),
    'first_title': ('One-time setup','İlk kurulum','Einmalige Einrichtung','Installation initiale','Configuración inicial'),
    'first_text': ('Pick animations, then set them up. System files are backed up; a graphical password dialog and panel restart may be needed once.','Animasyonları seçip kur. Sistem dosyaları yedeklenir; ilk seferde grafiksel parola penceresi ve panel yeniden başlatması gerekebilir.','Wähle Animationen und richte sie ein. Systemdateien werden gesichert; einmalig sind eventuell Passwort und Leistenneustart nötig.','Choisissez les animations, puis installez-les. Les fichiers sont sauvegardés ; une autorisation graphique et un redémarrage peuvent être nécessaires.','Elige las animaciones e instálalas. Se guardan copias de los archivos; puede requerirse una autorización gráfica y reiniciar el panel.'),
    'migration_title': ('Previous installation found','Önceki kurulum bulundu','Frühere Installation gefunden','Installation précédente détectée','Instalación anterior detectada'),
    'migration_text': ('Keep your original backups. Migration can reuse them. Review the migration option in Maintenance.','Orijinal yedeklerini sakla. Geçiş bunları kullanabilir. Bakım bölümündeki geçiş seçeneğini incele.','Bewahre die Originalsicherungen auf. Prüfe die Übernahme unter Wartung.','Conservez vos sauvegardes originales. Vérifiez la migration dans Maintenance.','Conserva las copias originales. Revisa la migración en Mantenimiento.'),
    'busy_title': ('Applying changes…','Değişiklikler uygulanıyor…','Änderungen werden angewendet…','Application des modifications…','Aplicando cambios…'),
    'busy_text': ('Respond to the graphical authorization dialog if it appears. The result will be shown here.','Grafiksel izin penceresi açılırsa onayla. İşlem sonucu burada gösterilecek.','Bestätige gegebenenfalls den grafischen Berechtigungsdialog. Das Ergebnis erscheint hier.','Répondez à la demande d’autorisation graphique si elle apparaît. Le résultat sera affiché ici.','Responde al diálogo gráfico de autorización si aparece. El resultado se mostrará aquí.'),
    'incompatible_title': ('Preview mode','Önizleme modu','Vorschaumodus','Mode aperçu','Modo de vista previa'),
    'incompatible_text': ('Plasma {version} detected. Installation requires {supported}; previews still work.','Plasma {version} algılandı. Kurulum için {supported} gerekli; önizlemeleri kullanabilirsin.','Plasma {version} erkannt. Installation erfordert {supported}; Vorschauen funktionieren weiterhin.','Plasma {version} détecté. L’installation nécessite {supported} ; les aperçus restent disponibles.','Se detectó Plasma {version}. La instalación requiere {supported}; puedes probar las vistas previas.'),
    'recovery_title': ('Recovery required','Kurtarma gerekli','Wiederherstellung erforderlich','Récupération requise','Recuperación necesaria'),
    'recovery_text': ('Recover the interrupted operation in Maintenance before applying more changes.','Yeni değişiklik yapmadan önce Bakım bölümünden yarım kalan işlemi kurtar.','Stelle den unterbrochenen Vorgang unter Wartung wieder her, bevor du fortfährst.','Récupérez l’opération interrompue dans Maintenance avant de poursuivre.','Recupera la operación interrumpida en Mantenimiento antes de continuar.'),
    'drift_title': ('System files have changed','Sistem dosyaları değişmiş','Systemdateien wurden geändert','Fichiers système modifiés','Archivos del sistema modificados'),
    'drift_text': ('Changes are blocked to protect KDE updates or external edits. See Maintenance for technical details.','KDE güncellemesini veya dış değişiklikleri korumak için işlem engellendi. Teknik ayrıntılar Bakım bölümünde.','Zum Schutz von KDE-Updates oder externen Änderungen ist die Bearbeitung gesperrt. Details unter Wartung.','Les modifications sont bloquées pour protéger les mises à jour KDE ou les modifications externes. Voir Maintenance.','Se bloquean los cambios para proteger actualizaciones de KDE o ediciones externas. Consulta Mantenimiento.'),
    'error_title': ('Could not read status','Durum okunamadı','Status nicht lesbar','Statut illisible','No se pudo leer el estado'),
    'error_text': ('See Maintenance for technical details.','Teknik ayrıntıları Bakım bölümünde incele.','Technische Details unter Wartung.','Consultez les détails dans Maintenance.','Consulta los detalles técnicos en Mantenimiento.'),
    'saved_title': ('Changes saved','Değişiklikler kaydedildi','Änderungen gespeichert','Modifications enregistrées','Cambios guardados'),
    'saved_text': ('Prepared animations update within a few seconds.','Hazır animasyonlar birkaç saniye içinde güncellenir.','Eingerichtete Animationen werden in wenigen Sekunden aktualisiert.','Les animations préparées sont mises à jour en quelques secondes.','Las animaciones preparadas se actualizan en unos segundos.'),
    'failed_title': ('Operation not completed','İşlem tamamlanamadı','Vorgang nicht abgeschlossen','Opération non terminée','Operación no completada'),
    'failed_text': ('The operation failed or was cancelled. See the details in Maintenance.','İşlem başarısız oldu veya iptal edildi. Ayrıntıları Bakım bölümünde incele.','Der Vorgang ist fehlgeschlagen oder wurde abgebrochen. Details unter Wartung.','L’opération a échoué ou a été annulée. Voir les détails dans Maintenance.','La operación falló o se canceló. Consulta los detalles en Mantenimiento.'),
    'active_count': ('{active} active · {available} available','{active} etkin · {available} kullanılabilir','{active} aktiv · {available} verfügbar','{active} actives · {available} disponibles','{active} activas · {available} disponibles'),
    'changes_count': ('{count} unsaved changes','{count} kaydedilmemiş değişiklik','{count} ungespeicherte Änderungen','{count} modifications non enregistrées','{count} cambios sin guardar'),
    'no_changes': ('All settings saved','Tüm ayarlar kaydedildi','Alle Einstellungen gespeichert','Tous les réglages enregistrés','Todos los ajustes guardados'),
    'setup_hint': ('First setup may require administrator authorization.','İlk kurulum yönetici izni gerektirebilir.','Die Ersteinrichtung kann Administratorrechte erfordern.','L’installation initiale peut nécessiter une autorisation.','La instalación inicial puede requerir autorización.'),
    'live_hint': ('Prepared modules need no password for everyday changes.','Hazır modüllerde günlük ayarlar parola istemez.','Alltagsänderungen benötigen bei eingerichteten Modulen kein Passwort.','Les modules préparés ne nécessitent pas de mot de passe pour les réglages courants.','Los módulos preparados no requieren contraseña para cambios cotidianos.'),
    'layout_hint': ('Layout changes may restart Plasma.','Yerleşim değişiklikleri Plasma’yı yeniden başlatabilir.','Layoutänderungen können Plasma neu starten.','Le changement de disposition peut redémarrer Plasma.','Los cambios de disposición pueden reiniciar Plasma.'),
    'appearance_intro': ('Choose folder colors and clock typography. Use Icon Colors for independent colors.','Klasör rengini ve saat yazı tipini seç. Bağımsız renkler için Simge Renkleri bölümünü kullan.','Wähle Ordnerfarben und Uhrschrift. Andere aktive Symbole nutzen die KDE-Akzentfarbe.','Choisissez la couleur du dossier et la police de l’horloge. Les autres icônes utilisent l’accent KDE.','Elige el color de carpeta y la tipografía del reloj. Los demás iconos usan el acento de KDE.'),
    'folder_palette': ('Dolphin folder palette','Dolphin klasör rengi','Dolphin-Ordnerfarbe','Couleur du dossier Dolphin','Color de carpeta Dolphin'),
    'palette_auto': ('Automatic','Otomatik','Automatisch','Automatique','Automático'),
    'palette_teal': ('Turquoise','Turkuaz','Türkis','Turquoise','Turquesa'),
    'palette_nord': ('Nord blue','Nord mavisi','Nordblau','Bleu Nord','Azul Nord'),
    'palette_green': ('Sage green','Adaçayı yeşili','Salbeigrün','Vert sauge','Verde salvia'),
    'palette_blue': ('Ocean blue','Okyanus mavisi','Ozeanblau','Bleu océan','Azul océano'),
    'palette_grey': ('Soft grey','Yumuşak gri','Sanftes Grau','Gris doux','Gris suave'),
    'palette_hint': ('Automatic picks the closest of the five palettes from the system accent.','Otomatik seçim, sistem vurgu rengine göre beş paletten birini kullanır.','Automatisch wählt eine der fünf Paletten anhand der Akzentfarbe.','Le mode automatique choisit une des cinq palettes selon l’accent système.','El modo automático elige una de las cinco paletas según el acento del sistema.'),
    'font_title': ('Clock font','Saat yazı tipi','Uhrschrift','Police de l’horloge','Fuente del reloj'),
    'font_choice': ('Google Sans Regular · 11 pt','Google Sans Regular · 11 pt','Google Sans Regular · 11 pt','Google Sans Regular · 11 pt','Google Sans Regular · 11 pt'),
    'font_present': ('Font available. Your date and time format stay unchanged.','Yazı tipi kurulu. Tarih ve saat biçimin korunur.','Schrift verfügbar. Datums- und Zeitformat bleiben erhalten.','Police disponible. Les formats de date et d’heure sont conservés.','Fuente disponible. Se conservan los formatos de fecha y hora.'),
    'font_missing': ('Google Sans is not installed; the existing clock font is kept.','Google Sans kurulu değil; mevcut saat fontu korunur.','Google Sans fehlt; die vorhandene Uhrschrift bleibt erhalten.','Google Sans est absente ; la police actuelle est conservée.','Google Sans no está instalada; se mantiene la fuente actual.'),
    'maintenance_intro': ('Optional layout tools, backups and troubleshooting. Everyday animation settings are separate.','İsteğe bağlı panel düzeni, yedekler ve sorun giderme. Günlük animasyon ayarlarından ayrıdır.','Optionale Layoutwerkzeuge, Sicherungen und Fehlerbehebung.','Outils de disposition, sauvegardes et dépannage.','Herramientas de disposición, copias y resolución de problemas.'),
    'layout_title': ('Panel layout','Panel düzeni','Leistenlayout','Disposition du panneau','Disposición del panel'),
    'pin': ('Pin System Settings in the task manager','Sistem Ayarları’nı görev yöneticisine sabitle','Systemeinstellungen in der Fensterleiste anheften','Épingler Configuration du système','Anclar Preferencias del sistema'),
    'pin_help': ('Optional. Migration can also remove the old separate settings widget.','İsteğe bağlı. Geçiş, eski bağımsız ayarlar aracını da kaldırabilir.','Optional. Die Übernahme kann auch das alte separate Miniprogramm entfernen.','Facultatif. La migration peut retirer l’ancien composant séparé.','Opcional. La migración también puede retirar el widget independiente anterior.'),
    'arrange': ('Try preferred tray order (experimental)','Tercih edilen tepsi sırasını dene (deneysel)','Bevorzugte Reihenfolge versuchen (experimentell)','Essayer l’ordre préféré (expérimental)','Probar orden preferido (experimental)'),
    'arrange_help': ('Wi-Fi, volume, Bluetooth, clipboard, then other apps. Plasma controls the final order. Icon sizes are not changed.','Wi-Fi, ses, Bluetooth, pano ve diğer uygulamalar. Son sırayı Plasma belirler; simge boyutları değişmez.','WLAN, Lautstärke, Bluetooth, Zwischenablage, dann andere Apps. Plasma bestimmt die Reihenfolge. Größen bleiben gleich.','Wi-Fi, volume, Bluetooth, presse-papiers, puis autres applications. Plasma décide de l’ordre final. Taille inchangée.','Wi-Fi, volumen, Bluetooth, portapapeles y demás aplicaciones. Plasma decide el orden final. No cambia el tamaño.'),
    'normal_size': ('Restore normal tray size','Normal tepsi boyutuna dön','Normale Symbolgröße wiederherstellen','Rétablir la taille normale','Restaurar tamaño normal'),
    'normal_size_help': ('Fix icons enlarged by full-height tray scaling. Keeps animations and other layout settings.','Tam yüksekliğe göre ölçeklenen büyük simgeleri düzelt. Animasyonlar ve diğer panel ayarları korunur.','Behebt zu große Symbole durch Skalierung auf Leistenhöhe. Animationen und andere Layoutoptionen bleiben.','Corrige les icônes agrandies par la mise à l’échelle. Conserve les animations et les autres réglages.','Corrige iconos agrandados por escalado a toda la altura. Conserva las animaciones y la disposición.'),
    'migration': ('Import previous script installation','Eski betik kurulumundan geçiş','Frühere Skriptinstallation übernehmen','Importer une installation par script','Importar instalación anterior por script'),
    'migration_help': ('Use the original backups. If a clean original is missing, setup stops rather than overwriting unknown files.','Orijinal yedekleri kullanır. Temiz dosya yoksa bilinmeyen dosyaların üzerine yazmak yerine durur.','Verwendet die Originalsicherungen. Fehlt eine saubere Datei, wird abgebrochen statt überschrieben.','Utilise les sauvegardes originales. Si un original manque, l’installation s’arrête au lieu d’écraser les fichiers.','Usa las copias originales. Si falta un original limpio, se detiene en vez de sobrescribir archivos.'),
    'backups': ('Backups and recovery','Yedekler ve kurtarma','Sicherungen und Wiederherstellung','Sauvegardes et récupération','Copias y recuperación'),
    'undo': ('Undo last operation','Son işlemi geri al','Letzten Vorgang rückgängig machen','Annuler la dernière opération','Deshacer última operación'),
    'undo_help': ('Return to the state before the last saved operation.','Son kaydedilen işlemden önceki duruma dön.','Zum Zustand vor dem letzten gespeicherten Vorgang zurückkehren.','Revenir à l’état avant la dernière opération enregistrée.','Vuelve al estado anterior a la última operación guardada.'),
    'restore': ('Restore original KDE icons','Orijinal KDE simgelerini geri yükle','Originale KDE-Symbole wiederherstellen','Restaurer les icônes KDE d’origine','Restaurar iconos originales de KDE'),
    'restore_help': ('Remove all managed QML patches. Current panel layout and pinned applications stay.','Yönetilen tüm QML yamalarını kaldır. Mevcut panel yerleşimi ve sabit uygulamalar kalır.','Alle verwalteten QML-Patches entfernen. Leistenlayout und angeheftete Apps bleiben.','Retire tous les correctifs QML gérés. Conserve la disposition et les applications épinglées.','Elimina todos los parches QML gestionados. Conserva la disposición y las aplicaciones ancladas.'),
    'recover': ('Recover interrupted operation','Yarım kalan işlemi kurtar','Unterbrochenen Vorgang wiederherstellen','Récupérer une opération interrompue','Recuperar operación interrumpida'),
    'recover_help': ('Use the saved transaction to restore the files before the interrupted operation.','Yarım kalan işlemden önceki dosyaları kayıtlı yedekten geri yükle.','Dateien vor dem unterbrochenen Vorgang aus der Sicherung wiederherstellen.','Restaure les fichiers précédant l’opération interrompue depuis la sauvegarde.','Restaura los archivos anteriores a la operación interrumpida desde la copia.'),
    'open_backups': ('Open backup folder','Yedek klasörünü aç','Sicherungsordner öffnen','Ouvrir le dossier de sauvegarde','Abrir carpeta de copias'),
    'diagnostics': ('Technical details','Teknik ayrıntılar','Technische Details','Détails techniques','Detalles técnicos'),
    'diagnostics_help': ('Experimental for Plasma 6.3.6. Restore originals before a Plasma upgrade. System patches may affect other accounts.','Plasma 6.3.6 için deneysel. Plasma’yı güncellemeden önce orijinalleri geri yükle. Sistem yamaları diğer hesapları etkileyebilir.','Experimentell für Plasma 6.3.6. Vor einem Plasma-Upgrade Originale wiederherstellen. Systempatches können andere Konten betreffen.','Expérimental pour Plasma 6.3.6. Restaurez les originaux avant une mise à niveau. Les correctifs peuvent affecter d’autres comptes.','Experimental para Plasma 6.3.6. Restaura los originales antes de actualizar Plasma. Los parches pueden afectar a otras cuentas.'),
    'review_title': ('Review changes','Değişiklikleri incele','Änderungen prüfen','Vérifier les modifications','Revisar cambios'),
    'review_intro': ('No files have been changed yet.','Henüz hiçbir dosya değiştirilmedi.','Noch wurden keine Dateien geändert.','Aucun fichier n’a encore été modifié.','Todavía no se ha modificado ningún archivo.'),
    'enable_list': ('Turn on: {items}','Etkinleştir: {items}','Aktivieren: {items}','Activer : {items}','Activar: {items}'),
    'disable_list': ('Turn off: {items}','Kapat: {items}','Deaktivieren: {items}','Désactiver : {items}','Desactivar: {items}'),
    'keep_list': ('Keep active: {items}','Etkin kalacak: {items}','Aktiv lassen: {items}','Garder actif : {items}','Mantener activas: {items}'),
    'file_count': ('System or widget files to change: {count}','Değişecek sistem veya araç dosyası: {count}','Zu ändernde System- oder Widget-Dateien: {count}','Fichiers système ou composants à modifier : {count}','Archivos del sistema o widgets a modificar: {count}'),
    'layout_change': ('Panel layout change: {value}','Panel düzeni değişikliği: {value}','Leistenlayoutänderung: {value}','Modification du panneau : {value}','Cambio de disposición: {value}'),
    'auth_need': ('Administrator authorization: {value}','Yönetici izni: {value}','Administratorberechtigung: {value}','Autorisation administrateur : {value}','Autorización de administrador: {value}'),
    'restart_need': ('Plasma restart: {value}','Plasma yeniden başlatma: {value}','Plasma-Neustart: {value}','Redémarrage de Plasma : {value}','Reinicio de Plasma: {value}'),
    'yes': ('Yes','Evet','Ja','Oui','Sí'),
    'no': ('No','Hayır','Nein','Non','No'),
    'may_need': ('May be requested','Gerekebilir','Kann erforderlich sein','Peut être demandée','Puede requerirse'),
    'none_needed': ('Not needed','Gerekmiyor','Nicht erforderlich','Non nécessaire','No necesaria'),
    'apply_confirm': ('Apply these changes?','Bu değişiklikler uygulansın mı?','Änderungen anwenden?','Appliquer ces modifications ?','¿Aplicar estos cambios?'),
    'apply_note': ('Original files are backed up. No external terminal opens. Authorize only if the graphical password dialog appears.','Orijinal dosyalar yedeklenir. Terminal açılmaz. Yalnızca grafiksel parola penceresi açılırsa izin ver.','Originaldateien werden gesichert. Kein externes Terminal. Erteile nur bei Bedarf die grafische Freigabe.','Les originaux sont sauvegardés. Aucun terminal externe. Autorisez uniquement si le dialogue graphique apparaît.','Se guardan copias de los originales. No se abre terminal. Autoriza solo si aparece el diálogo gráfico.'),
    'continue': ('Continue','Devam et','Fortfahren','Continuer','Continuar'),
    'cancel': ('Cancel','Vazgeç','Abbrechen','Annuler','Cancelar'),
    'close': ('Close','Kapat','Schließen','Fermer','Cerrar'),
    'details': ('Details','Ayrıntılar','Details','Détails','Detalles'),
    'normal_confirm': ('Only full-height tray scaling will be disabled. Plasma restarts; no administrator password is needed.','Yalnızca tam yükseklik ölçeklendirmesi kapatılır. Plasma yeniden başlar; yönetici parolası gerekmez.','Nur die Skalierung auf Leistenhöhe wird deaktiviert. Plasma startet neu; kein Administratorpasswort nötig.','Seule la mise à l’échelle sur toute la hauteur est désactivée. Plasma redémarre sans mot de passe administrateur.','Solo se desactiva el escalado a toda la altura. Plasma se reinicia sin contraseña de administrador.'),
    'undo_layout_warning': ('This also restores the saved panel layout. Later panel edits may be lost.','Kaydedilen panel düzeni de geri yüklenir. Sonraki panel değişiklikleri kaybolabilir.','Auch das gespeicherte Leistenlayout wird wiederhergestellt. Spätere Änderungen können verloren gehen.','La disposition sauvegardée est aussi restaurée. Les modifications ultérieures peuvent être perdues.','También se restaura la disposición guardada. Podrías perder cambios posteriores.'),
    'close_busy': ('An operation is running. Complete or cancel the authorization dialog first.','İşlem devam ediyor. Önce varsa izin penceresini tamamla veya iptal et.','Ein Vorgang läuft. Schließe oder bestätige zuerst den Berechtigungsdialog.','Une opération est en cours. Terminez ou annulez d’abord l’autorisation.','Hay una operación en curso. Completa o cancela primero el diálogo de autorización.'),
    'close_unsaved': ('Discard unsaved choices and close?','Kaydedilmemiş seçimler bırakılsın ve uygulama kapatılsın mı?','Ungespeicherte Auswahl verwerfen und schließen?','Abandonner les choix non enregistrés et fermer ?','¿Descartar los cambios sin guardar y cerrar?'),
    'backup_open_error': ('Could not open the backup folder.','Yedek klasörü açılamadı.','Sicherungsordner konnte nicht geöffnet werden.','Impossible d’ouvrir le dossier de sauvegarde.','No se pudo abrir la carpeta de copias.'),
    'error_generic': ('The operation could not be completed. Details are available below.','İşlem tamamlanamadı. Ayrıntıları aşağıdan inceleyebilirsin.','Der Vorgang konnte nicht abgeschlossen werden. Details findest du unten.','L’opération n’a pas pu être terminée. Détails ci-dessous.','No se pudo completar la operación. Consulta los detalles.'),
    'error_legacy': ('Enable migration in Maintenance and keep your original backups.','Bakım bölümünden eski kurulumdan geçişi etkinleştir ve orijinal yedeklerini sakla.','Aktiviere die Übernahme unter Wartung und bewahre die Originalsicherungen auf.','Activez la migration dans Maintenance et conservez vos sauvegardes originales.','Activa la migración en Mantenimiento y conserva las copias originales.'),
    'error_backup': ('An original backup is missing or invalid. No unknown system file will be overwritten.','Orijinal yedek eksik veya geçersiz. Bilinmeyen sistem dosyasının üzerine yazılmayacak.','Eine Originalsicherung fehlt oder ist ungültig. Unbekannte Systemdateien werden nicht überschrieben.','Une sauvegarde originale manque ou est invalide. Aucun fichier système inconnu ne sera écrasé.','Falta una copia original o no es válida. No se sobrescribirá ningún archivo desconocido.'),
    'error_layout': ('Turn off the optional layout changes in Maintenance and try again.','Bakım bölümündeki isteğe bağlı panel yerleşimi seçeneklerini kapatıp tekrar dene.','Deaktiviere die optionalen Layoutänderungen unter Wartung und versuche es erneut.','Désactivez les modifications facultatives de disposition dans Maintenance et réessayez.','Desactiva los cambios opcionales de disposición en Mantenimiento e inténtalo de nuevo.'),
    'error_source': ('This KDE component is not compatible. The original files are protected.','Bu KDE bileşeni uyumlu değil. Orijinal dosyalar korunuyor.','Diese KDE-Komponente ist nicht kompatibel. Die Originaldateien werden geschützt.','Ce composant KDE n’est pas compatible. Les fichiers originaux sont protégés.','Este componente de KDE no es compatible. Se protegen los archivos originales.'),
    'auth_title': ('Administrator authorization','Yönetici izni','Administratorberechtigung','Autorisation administrateur','Autorización de administrador'),
    'auth_prompt': ('Enter your administrator password to update KDE animation files. Your password is not stored.','KDE animasyon dosyalarını güncellemek için yönetici parolanı gir. Parolan saklanmaz.','Gib dein Administratorpasswort ein, um KDE-Animationsdateien zu aktualisieren. Das Passwort wird nicht gespeichert.','Saisissez votre mot de passe administrateur pour mettre à jour les fichiers d’animation KDE. Il n’est pas enregistré.','Introduce tu contraseña de administrador para actualizar los archivos de animación de KDE. No se almacena.'),
    'experimental': ('Experimental · Plasma {supported}','Deneysel · Plasma {supported}','Experimentell · Plasma {supported}','Expérimental · Plasma {supported}','Experimental · Plasma {supported}'),
    'palette_saved': ('The folder palette will be saved with your changes.','Klasör rengi değişikliklerinle birlikte kaydedilecek.','Die Ordnerfarbe wird mit deinen Änderungen gespeichert.','La palette sera enregistrée avec vos modifications.','La paleta se guardará con tus cambios.'),
    'select_all_help': ('Only available components are selected.','Yalnızca kullanılabilir bileşenler seçilir.','Nur verfügbare Komponenten werden ausgewählt.','Seuls les composants disponibles sont sélectionnés.','Solo se seleccionan componentes disponibles.'),
}


MESSAGES.update({
    'grub_preview_title': ('GRUB themes', 'GRUB temaları', 'GRUB-Themen', 'Thèmes GRUB', 'Temas GRUB'),
    'grub_preview_help': ('Ten offline designs. Native changes are always explicit.', 'On çevrimdışı tasarım. Gerçek GRUB değişiklikleri yalnızca açık seçimle yapılır.', 'Zehn Offline-Designs. Native Änderungen nur nach Bestätigung.', 'Dix thèmes hors ligne. Modifications natives uniquement sur confirmation.', 'Diez diseños sin conexión. Los cambios nativos requieren confirmación.'),
    'grub_mode': ('Display mode', 'Görüntü modu', 'Anzeigemodus', 'Mode d’affichage', 'Modo de pantalla'),
    'grub_standard': ('Bilge size · 1024 × 768', 'Bilge boyutu · 1024 × 768', 'Bilge-Größe · 1024 × 768', 'Taille Bilge · 1024 × 768', 'Tamaño Bilge · 1024 × 768'),
    'grub_stage': ('Prepare test', 'Denemeyi hazırla', 'Test vorbereiten', 'Préparer le test', 'Preparar prueba'),
    'grub_activate': ('Select theme', 'Temayı uygula', 'Thema auswählen', 'Choisir le thème', 'Elegir tema'),
    'grub_restore': ('Restore Bilge', 'Bilge’ye dön', 'Bilge wiederherstellen', 'Restaurer Bilge', 'Restaurar Bilge'),
    'grub_native_note': ('Uses local Bilge fonts; prepare and test before selecting. No automatic reboot.', 'Yerel Bilge yazı tipleri kullanılır. Uygulamadan önce geçici denemeyi yapın. Otomatik yeniden başlatma yok.', 'Lokale Bilge-Schriften. Vor Auswahl testen. Kein automatischer Neustart.', 'Polices Bilge locales. Testez avant de choisir. Aucun redémarrage automatique.', 'Fuentes Bilge locales. Prueba antes de elegir. Sin reinicio automático.'),
    'grub_stage_confirm': ('Copy only the selected theme and local fonts to a new GRUB directory? The active configuration stays unchanged.', 'Yalnız seçili tema ve yerel fontlar yeni GRUB klasörüne kopyalansın mı? Etkin yapılandırma değişmez.', 'Nur gewähltes Thema und lokale Schriften kopieren? Aktive Konfiguration bleibt unverändert.', 'Copier seulement le thème et les polices locales ? Configuration active inchangée.', '¿Copiar solo el tema y fuentes locales? La configuración activa no cambia.'),
    'grub_activate_confirm': ('Only proceed after the temporary hardware test. A candidate is checked against the current configuration; nonvisual differences stop the operation. Automatic backup, no reboot. Full HD may affect early boot graphics.', 'Yalnız geçici donanım testinden sonra devam edin. Aday yapılandırma mevcut dosyayla karşılaştırılır; görsel olmayan fark varsa işlem durur. Otomatik yedek alınır, yeniden başlatılmaz. Full HD erken açılış grafiğini etkileyebilir.', 'Erst nach temporärem Hardwaretest fortfahren. Nichtvisuelle Unterschiede stoppen die Auswahl. Automatische Sicherung, kein Neustart.', 'Après le test matériel seulement. Toute différence non visuelle bloque la sélection. Sauvegarde automatique, aucun redémarrage.', 'Solo después de la prueba temporal. Las diferencias no visuales bloquean la selección. Copia automática, sin reinicio.'),
    'grub_restore_confirm': ('Remove only the managed visual override and verify the regenerated Bilge configuration?', 'Yalnız yönetilen görsel ayarlar kaldırılsın ve yeniden üretilen Bilge yapılandırması doğrulansın mı?', 'Nur verwaltete Anzeigeeinstellungen entfernen und Bilge-Konfiguration prüfen?', 'Supprimer uniquement la surcharge visuelle et vérifier Bilge ?', '¿Quitar solo los ajustes visuales y verificar Bilge?'),
    'grub_result': ('GRUB operation finished. Read the verification output below.', 'GRUB işlemi tamamlandı. Aşağıdaki doğrulama çıktısını inceleyin.', 'GRUB-Vorgang abgeschlossen. Ausgabe prüfen.', 'Opération GRUB terminée. Consultez la sortie.', 'Operación GRUB terminada. Revise la salida.'),
    'grub_preview_open': ('Open preview','Önizlemeyi aç','Vorschau öffnen','Ouvrir l’aperçu','Abrir vista previa'),
    'grub_preview_error': ('Could not open the local preview.','Yerel önizleme açılamadı.','Die lokale Vorschau konnte nicht geöffnet werden.','Impossible d’ouvrir l’aperçu local.','No se pudo abrir la vista previa local.'),
    'theme_intro': ('Choose your desktop look. Pars Motion keeps your application icons and adds its animations on top.', 'Masaüstü görünümünü seç. Pars Motion uygulama simgelerini korur, animasyonlarını üzerine ekler.', 'Wähle das Erscheinungsbild. Pars Motion behält Anwendungssymbole bei und legt Animationen darüber.', 'Choisissez l’apparence du bureau. Pars Motion conserve les icônes et ajoute ses animations.', 'Elige el aspecto del escritorio. Pars Motion conserva los iconos y añade sus animaciones.'),
    'theme_recommendations': ('Recommended look', 'Önerilen görünüm', 'Empfohlenes Erscheinungsbild', 'Apparence recommandée', 'Aspecto recomendado'),
    'theme_components': ('Appearance components', 'Görünüm bileşenleri', 'Darstellungskomponenten', 'Composants d’apparence', 'Componentes de apariencia'),
    'theme_icons': ('Icon theme', 'Simge teması', 'Symbolthema', 'Thème d’icônes', 'Tema de iconos'),
    'theme_colorscheme': ('KDE color scheme', 'KDE renk şeması', 'KDE-Farbschema', 'Schéma de couleurs KDE', 'Esquema de colores KDE'),
    'theme_accent': ('Animation accent color', 'Animasyon vurgu rengi', 'Akzentfarbe der Animationen', 'Couleur d’accent des animations', 'Color de acento de las animaciones'),
    'theme_accent_auto': ('Follow KDE system accent', 'KDE sistem vurgu rengini kullan', 'KDE-Systemakzent übernehmen', 'Suivre la couleur d’accent KDE', 'Seguir el color de acento de KDE'),
    'theme_accent_help': ('Default for automatic colors. Set independent overrides under Icon Colors.', 'Otomatik renklerin varsayılanıdır. Simge Renkleri bölümünde her simgeye özel renk seçebilirsin.', 'Diese Farbe wird für Pars-Motion-Überlagerungen verwendet. Die Ordnerpalette bleibt separat einstellbar.', 'Cette couleur est utilisée par les animations Pars Motion. La palette du dossier reste indépendante.', 'Este color se usa en las animaciones de Pars Motion. La paleta de carpeta sigue siendo independiente.'),
    'theme_choose_color': ('Choose custom color', 'Özel renk seç', 'Benutzerdefinierte Farbe wählen', 'Choisir une couleur personnalisée', 'Elegir color personalizado'),
    'theme_cursor': ('Cursor theme', 'İmleç teması', 'Cursor-Design', 'Thème du curseur', 'Tema del cursor'),
    'theme_decoration': ('Window decoration', 'Pencere dekorasyonu', 'Fensterdekoration', 'Décoration des fenêtres', 'Decoración de ventanas'),
    'theme_plasma': ('Plasma style', 'Plasma biçemi', 'Plasma-Stil', 'Style Plasma', 'Estilo Plasma'),
    'theme_application': ('Application style', 'Uygulama biçemi', 'Anwendungsstil', 'Style des applications', 'Estilo de aplicaciones'),
    'theme_gtk': ('GNOME / GTK style', 'GNOME / GTK biçemi', 'GNOME- / GTK-Stil', 'Style GNOME / GTK', 'Estilo GNOME / GTK'),
    'theme_apply': ('Apply selected appearance', 'Seçili görünümü uygula', 'Ausgewähltes Erscheinungsbild anwenden', 'Appliquer l’apparence choisie', 'Aplicar apariencia seleccionada'),
    'theme_refresh': ('Refresh installed themes', 'Kurulu temaları yenile', 'Installierte Designs aktualisieren', 'Actualiser les thèmes installés', 'Actualizar temas instalados'),
    'theme_manage': ('Manage', 'Yönet', 'Verwalten', 'Gérer', 'Administrar'),
    'theme_install_assets': ('Install Tela + Tela Circle + Graphite GTK', 'Tela + Tela Circle + Graphite GTK kur', 'Tela + Tela Circle + Graphite GTK installieren', 'Installer Tela + Tela Circle + Graphite GTK', 'Instalar Tela + Tela Circle + Graphite GTK'),
    'theme_install_assets_help': ('Installs Tela, Tela Circle (Graphite dependency), and Graphite Blue Light Compact in your user account. Existing GTK4/libadwaita overrides are backed up first. No administrator password is used; Git and Graphite build dependencies are required.', 'Tela, Graphite bağımlılığı olan Tela Circle ve Graphite Blue Light Compact temalarını kullanıcı hesabına kurar. Mevcut GTK4/libadwaita ayarları önce yedeklenir. Yönetici parolası istemez; Git ve Graphite derleme bağımlılıkları gerekir.', 'Installiert Tela, Tela Circle (Graphite-Abhängigkeit) und Graphite Blue Light Compact nur für dein Konto. Vorhandene GTK4/libadwaita-Overrides werden gesichert. Kein Administratorkennwort; Git und Graphite-Build-Abhängigkeiten erforderlich.', 'Installe Tela, Tela Circle (dépendance de Graphite) et Graphite Blue Light Compact pour votre compte. Les personnalisations GTK4/libadwaita existantes sont sauvegardées. Aucun mot de passe administrateur ; Git et les dépendances Graphite sont requis.', 'Instala Tela, Tela Circle (dependencia de Graphite) y Graphite Blue Light Compact para tu usuario. Se respaldan las personalizaciones GTK4/libadwaita existentes. No requiere contraseña; se necesitan Git y dependencias de Graphite.'),
    'theme_not_installed': ('Not installed — install it first', 'Kurulu değil — önce yükle', 'Nicht installiert — zuerst installieren', 'Non installé — installez-le d’abord', 'No instalado — instálalo primero'),
    'theme_current': ('Current', 'Mevcut', 'Aktuell', 'Actuel', 'Actual'),
    'theme_keep_current': ('Keep current', 'Mevcut ayarı koru', 'Aktuelle Einstellung behalten', 'Conserver le réglage actuel', 'Mantener ajuste actual'),
    'theme_installed': ('Installed', 'Kurulu', 'Installiert', 'Installé', 'Instalado'),
    'theme_store_links': ('Recommended downloads', 'Önerilen indirmeler', 'Empfohlene Downloads', 'Téléchargements recommandés', 'Descargas recomendadas'),
    'theme_tela': ('Tela icons · KDE Store #1279924', 'Tela simgeleri · KDE Store #1279924', 'Tela-Symbole · KDE Store #1279924', 'Icônes Tela · KDE Store #1279924', 'Iconos Tela · KDE Store #1279924'),
    'theme_material': ('Material Cursors · KDE Store #1346778', 'Material Cursors · KDE Store #1346778', 'Material Cursors · KDE Store #1346778', 'Material Cursors · KDE Store #1346778', 'Material Cursors · KDE Store #1346778'),
    'theme_decoration_store': ('Window decoration · KDE Store #2132516', 'Pencere dekorasyonu · KDE Store #2132516', 'Fensterdekoration · KDE Store #2132516', 'Décoration de fenêtre · KDE Store #2132516', 'Decoración de ventana · KDE Store #2132516'),
    'theme_plasma_store': ('Ant-Dark Plasma style · KDE Store #1464321', 'Ant-Dark Plasma biçemi · KDE Store #1464321', 'Ant-Dark Plasma-Stil · KDE Store #1464321', 'Style Plasma Ant-Dark · KDE Store #1464321', 'Estilo Plasma Ant-Dark · KDE Store #1464321'),
    'theme_darkly_store': ('Darkly application style · GitHub', 'Darkly uygulama biçemi · GitHub', 'Darkly-Anwendungsstil · GitHub', 'Style d’application Darkly · GitHub', 'Estilo Darkly · GitHub'),
    'theme_graphite_store': ('Graphite Blue Light Compact · GitHub', 'Graphite Blue Light Compact · GitHub', 'Graphite Blue Light Compact · GitHub', 'Graphite Blue Light Compact · GitHub', 'Graphite Blue Light Compact · GitHub'),
    'theme_overlay_note': ('Dolphin uses a layered animated folder when enabled; Konsole uses the selected theme. Soft Gear draws a centered settings icon.', 'Dolphin efekti açıkken katmanlı animasyonlu klasör kullanır; Konsole seçili temayı kullanır. Soft Gear ortalanmış Ayarlar simgesini çizer.', 'Dolphin verwendet bei aktivem Effekt einen animierten Ordner; Konsole nutzt das gewählte Symbolthema. Soft Gear zeichnet ein zentriertes Einstellungssymbol.', 'Dolphin utilise un dossier animé lorsque son effet est actif ; Konsole utilise le thème choisi. Soft Gear dessine une icône centrée.', 'Dolphin usa una carpeta animada cuando su efecto está activo; Konsole usa el tema elegido. Soft Gear dibuja un icono centrado.'),
    'theme_apply_help': ('These settings affect your user account only. No panel layout or pinned launcher is changed. Existing applications may need to be restarted.', 'Bu ayarlar yalnızca kullanıcı hesabını etkiler. Panel düzeni ve sabitlenmiş uygulamalar değişmez. Açık uygulamaları yeniden başlatman gerekebilir.', 'Diese Einstellungen gelten nur für dein Benutzerkonto. Panel-Layout und angeheftete Apps bleiben unverändert.', 'Ces réglages concernent uniquement votre compte. La disposition du panneau et les lanceurs restent inchangés.', 'Estos ajustes solo afectan a tu usuario. No cambian el panel ni las aplicaciones fijadas.'),
    'theme_applied': ('Appearance settings applied. Your previous settings were backed up.', 'Görünüm ayarları uygulandı. Önceki ayarların yedeklendi.', 'Darstellung angewendet. Die vorherigen Einstellungen wurden gesichert.', 'Apparence appliquée. Les réglages précédents ont été sauvegardés.', 'Apariencia aplicada. Se guardó una copia de los ajustes anteriores.'),
    'theme_profile': ('Recommended profile', 'Önerilen profil', 'Empfohlenes Profil', 'Profil recommandé', 'Perfil recomendado'),
    'theme_use_recommended': ('Select recommended choices', 'Önerilen seçenekleri seç', 'Empfohlene Auswahl übernehmen', 'Sélectionner les choix recommandés', 'Seleccionar opciones recomendadas'),
    'theme_restore': ('Restore previous appearance', 'Önceki görünümü geri yükle', 'Vorheriges Erscheinungsbild wiederherstellen', 'Restaurer l’apparence précédente', 'Restaurar apariencia anterior'),
    'theme_restore_help': ('Restore the previous icon, cursor, color, application and GTK appearance settings from the last Pars Motion appearance backup.', 'Son Pars Motion görünüm yedeğindeki simge, imleç, renk, uygulama ve GTK ayarlarını geri yükler.', 'Stellt die vorherigen Symbol-, Cursor-, Farb-, Anwendungs- und GTK-Einstellungen aus der letzten Sicherung wieder her.', 'Restaure les réglages précédents des icônes, du curseur, des couleurs, des applications et de GTK.', 'Restaura los ajustes anteriores de iconos, cursor, color, aplicaciones y GTK desde la última copia de Pars Motion.'),
    'theme_unknown_store': ('The window-decoration page title for KDE Store #2132516 could not be verified here. Its exact link is preserved; install it from KDE Store, then refresh installed themes. Ant-Dark (#1464321) is identified as the Plasma style.', 'KDE Store #2132516 pencere dekorasyonu sayfasının başlığı burada doğrulanamadı. Bağlantı aynen korundu; KDE Store’dan kurduktan sonra kurulu temaları yenile. Ant-Dark (#1464321) Plasma biçemi olarak tanımlandı.', 'Der Titel der Fensterdekoration #2132516 konnte hier nicht geprüft werden. Der Link bleibt erhalten; nach der Installation aktualisieren. Ant-Dark (#1464321) ist als Plasma-Stil identifiziert.', 'Le titre de la décoration #2132516 n’a pas pu être vérifié. Le lien est conservé ; actualisez après installation. Ant-Dark (#1464321) est identifié comme style Plasma.', 'No se pudo verificar el título de la decoración #2132516. Se conserva el enlace; actualiza tras instalar. Ant-Dark (#1464321) está identificado como estilo Plasma.'),
})

LAUNCHER_STYLE_LABELS = {
    'pars-paw': ('Pars Paw', 'Pars Paw', 'Pars Paw', 'Pars Paw', 'Pars Paw'),
    'pars-iris': ('Pars Iris', 'Pars Iris', 'Pars Iris', 'Pars Iris', 'Pars Iris'),
    'pars-pixel': ('Pars Pixel', 'Pars Pixel', 'Pars Pixel', 'Pars Pixel', 'Pars Pixel'),
    'pars-fold': ('Pars Fold', 'Pars Fold', 'Pars Fold', 'Pars Fold', 'Pars Fold'),
    'pars-nova': ('Pars Nova', 'Pars Nova', 'Pars Nova', 'Pars Nova', 'Pars Nova'),
    'pars-cascade': ('Pars Cascade', 'Pars Cascade', 'Pars Cascade', 'Pars Cascade', 'Pars Cascade'),
    'pars-bloom': ('Pars Bloom', 'Pars Bloom', 'Pars Bloom', 'Pars Bloom', 'Pars Bloom'),
    'pars-eclipse': ('Pars Eclipse', 'Pars Eclipse', 'Pars Eclipse', 'Pars Eclipse', 'Pars Eclipse'),
    'pars-flux': ('Pars Flux', 'Pars Flux', 'Pars Flux', 'Pars Flux', 'Pars Flux'),
    'pars-prism': ('Pars Prism', 'Pars Prism', 'Pars Prism', 'Pars Prism', 'Pars Prism'),
    'pars-helix': ('Pars Helix', 'Pars Helix', 'Pars Helix', 'Pars Helix', 'Pars Helix'),
    'pars-compass': ('Pars Compass', 'Pars Compass', 'Pars Compass', 'Pars Compass', 'Pars Compass'),
    'pars-lift': ('Pars Lift', 'Pars Lift', 'Pars Lift', 'Pars Lift', 'Pars Lift'),
    'pars-linkage': ('Pars Linkage', 'Pars Linkage', 'Pars Linkage', 'Pars Linkage', 'Pars Linkage'),
    'pars-pulse': ('Pars Pulse', 'Pars Pulse', 'Pars Pulse', 'Pars Pulse', 'Pars Pulse'),
    'pars-portal': ('Pars Portal', 'Pars Portal', 'Pars Portal', 'Pars Portal', 'Pars Portal'),
    'pars-signature': ('Pars Signature', 'Pars Signature', 'Pars Signature', 'Pars Signature', 'Pars Signature'),
    'bilge-feneri': ('Bilge Feneri', 'Bilge Feneri', 'Bilge Feneri', 'Bilge Feneri', 'Bilge Feneri'),
    'anadolu-rozeti': ('Anadolu Rozeti', 'Anadolu Rozeti', 'Anadolu Rozeti', 'Anadolu Rozeti', 'Anadolu Rozeti'),
    'ozgur-kanat': ('Ozgur Kanat', 'Özgür Kanat', 'Ozgur Kanat', 'Ozgur Kanat', 'Ozgur Kanat'),
    'acik-kaynak-agi': ('Open Source Network', 'Açık Kaynak Ağı', 'Open Source Network', 'Open Source Network', 'Open Source Network'),
    'bilge-sayfalari': ('Bilge Sayfalari', 'Bilge Sayfaları', 'Bilge Sayfalari', 'Bilge Sayfalari', 'Bilge Sayfalari'),
    'pardus-kalkani': ('Pardus Kalkani', 'Pardus Kalkanı', 'Pardus Kalkani', 'Pardus Kalkani', 'Pardus Kalkani'),
    'anadolu-ufku': ('Anadolu Ufku', 'Anadolu Ufku', 'Anadolu Ufku', 'Anadolu Ufku', 'Anadolu Ufku'),
    'hilal': ('Crescent', 'Hilal', 'Halbmond', 'Croissant', 'Creciente'),
    'hilal-yildiz': ('Crescent and Star', 'Hilal ve Yıldız', 'Halbmond und Stern', 'Croissant et étoile', 'Creciente y estrella'),
    'ters-hilal': ('Reverse Crescent', 'Ters Hilal', 'Umgekehrter Halbmond', 'Croissant inversé', 'Creciente invertido'),
    'turk-bayragi': ('Turkish Flag', 'Türk Bayrağı', 'Türkische Flagge', 'Drapeau turc', 'Bandera turca'),
}

FEATURE_TEXT = {
    'folder': (('Dolphin','Dolphin','Dolphin','Dolphin','Dolphin'),('Folder opens and a document rises when the app starts.','Uygulama açılınca klasör kapağı açılır ve belge yükselir.','Beim Start öffnet sich der Ordner und ein Dokument erscheint.','À l’ouverture, le dossier s’ouvre et un document monte.','Al abrir, la carpeta se abre y sube un documento.')),
    'terminal': (('Konsole','Konsole','Konsole','Konsole','Konsole'),('Choose one of seven terminal icon motions.','Konsole için altı yeni hareket ve klasik animasyon arasından seçim yap.','Ein Cursor in Akzentfarbe gleitet ins Symbol.','Un curseur à la couleur d’accent apparaît en glissant.','Un cursor del color de acento aparece deslizándose.')),
    'settings': (('System Settings','Sistem Ayarları','Systemeinstellungen','Configuration du système','Preferencias del sistema'),('Choose one of four gear designs. The gear rotates when Settings opens or closes.','Dört dişli tasarımından birini seç. Ayarlar açılıp kapanırken dişli döner.','Wähle einen von vier Zahnradstilen. Das Zahnrad dreht sich beim Öffnen und Schließen.','Choisissez parmi quatre styles. L’engrenage tourne à l’ouverture et à la fermeture.','Elige uno de cuatro diseños. El engranaje gira al abrir y cerrar.')),
    'hover': (('Dock Wave','Dock Wave','Dock Wave','Dock Wave','Dock Wave'),('Normal size at rest; smooth magnification for task icons, panel widgets and visible tray items.','Normal boyut korunur; görev simgeleri, panel bileşenleri ve görünür sistem tepsisi simgeleri dalga şeklinde büyür.','Normale Größe in Ruhe; sanfte Vergrößerung für Aufgaben, Leisten-Miniprogramme und sichtbare Statussymbole.','Taille normale au repos ; agrandissement fluide des tâches, composants du panneau et icônes visibles de la boîte à miniatures.','Tamaño normal en reposo; ampliación fluida de tareas, widgets del panel e iconos visibles de la bandeja.')),
    'launcher': (('Launcher Motion','Launcher Motion','Launcher Motion','Launcher Motion','Launcher Motion'),('Morph the native Kickoff or Kicker launcher icon as its menu opens and closes. Choose from 28 designs.','KDE uygulama başlatıcısı menüsü açılıp kapanırken özgün simgeyi 28 tasarımdan biriyle dönüştür.','Das native Kickoff- oder Kicker-Symbol verwandelt sich beim Öffnen und Schließen des Menüs. 28 Designs stehen zur Wahl.','L’icône native Kickoff ou Kicker se transforme à l’ouverture et à la fermeture du menu. 28 styles au choix.','El icono nativo de Kickoff o Kicker se transforma al abrir y cerrar el menú. Hay 28 diseños.')) ,

    'control': (('Control Station','Control Station','Control Station','Control Station','Control Station'),('Six new reversible icon motions and the original slide. Requires the optional widget.','İsteğe bağlı araç açılıp kapanırken altı yeni animasyon veya özgün kayma efekti.','Die Schalter gleiten beim Öffnen und Schließen dieses optionalen Widgets.','Les interrupteurs glissent à l’ouverture et à la fermeture de ce composant facultatif.','Los interruptores se deslizan al abrir y cerrar este widget opcional.')),
    'wifi': (('Wi-Fi signal','Wi-Fi sinyali','WLAN-Signal','Signal Wi-Fi','Señal Wi-Fi'),('Waves follow the actual wireless signal strength.','Dalgalar gerçek kablosuz sinyal gücünü takip eder.','Wellen folgen der tatsächlichen WLAN-Signalstärke.','Les ondes suivent la puissance réelle du signal Wi-Fi.','Las ondas siguen la intensidad real de la señal Wi-Fi.')),
    'sound': (('Volume','Ses seviyesi','Lautstärke','Volume','Volumen'),('Waves react to volume; muting hides the waves.','Dalgalar ses seviyesine göre değişir, sessizde kaybolur.','Wellen folgen der Lautstärke; stummgeschaltet verschwinden sie.','Les ondes suivent le volume et disparaissent en mode muet.','Las ondas siguen el volumen y desaparecen al silenciar.')),
    'bluetooth': (('Bluetooth','Bluetooth','Bluetooth','Bluetooth','Bluetooth'),('Accent color and dots appear when a device connects.','Cihaz bağlandığında vurgu rengi ve iki nokta belirir.','Bei einer Geräteverbindung erscheinen Akzentfarbe und Punkte.','La couleur d’accent et deux points apparaissent à la connexion.','El color de acento y dos puntos aparecen al conectar un dispositivo.')),
    'clipboard': (('Clipboard history','Pano geçmişi','Zwischenablageverlauf','Historique du presse-papiers','Historial del portapapeles'),('Documents spread when history opens and fold back when it closes. No copying.','Geçmiş açılınca belgeler ayrılır, kapanınca toparlanır. Kopyalama yapmaz.','Dokumente fächern sich beim Öffnen auf und schließen sich wieder. Kein Kopieren.','Les documents s’écartent à l’ouverture de l’historique et se replient à la fermeture. Aucune copie.','Los documentos se separan al abrir el historial y se juntan al cerrar. No copia nada.')),
    'clock': (('Digital clock','Dijital saat','Digitaluhr','Horloge numérique','Reloj digital'),('Only changed digits roll in a horizontal hour-minute clock.','Yatay saat-dakika görünümünde yalnızca değişen rakamlar kayar.','Nur geänderte Ziffern rollen bei einer horizontalen Stunden-Minuten-Uhr.','Seuls les chiffres modifiés défilent sur l’horloge horizontale heures-minutes.','Solo giran los dígitos que cambian en el reloj horizontal de horas y minutos.')),
}

MESSAGES.update({
    'quick_all': ('Install & enable all', 'Tümünü kur ve aç', 'Alle installieren & aktivieren', 'Tout installer et activer', 'Instalar y activar todo'),
    'quick_off': ('Disable all', 'Tümünü kapat', 'Alle deaktivieren', 'Tout désactiver', 'Desactivar todo'),
    'quick_on_help': ('Enable all compatible effects. Missing cursor effects are compiled if possible. Panel changes may require authentication and a new login. Themes and panel layout are not changed.', 'Uyumlu tüm efektler açılır. Eksik imleç efektleri mümkünse derlenir. Panel için parola, yeni eklentiler için yeniden giriş gerekebilir. Tema ve panel düzeni korunur.', 'Alle kompatiblen Effekte aktivieren. Fehlende Zeigereffekte werden ggf. gebaut. Anmeldung oder Passwort kann nötig sein. Design und Leistenlayout bleiben erhalten.', 'Active tous les effets compatibles. Les effets de pointeur manquants sont compilés si possible. Authentification ou reconnexion possible. Thème et disposition conservés.', 'Activa todos los efectos compatibles. Compila los efectos de puntero que falten si es posible. Puede requerir contraseña o nueva sesión. Conserva tema y diseño.'),
    'quick_off_help': ('Turn off all Pars Motion effects, without uninstalling them. The previous KDE shake preference is restored if Pars Motion changed it.', 'Tüm Pars Motion efektleri kaldırılmadan kapatılır. Pars Motion değiştirdiyse KDE’nin önceki sallama tercihi geri yüklenir.', 'Alle Pars-Motion-Effekte deaktivieren, ohne sie zu deinstallieren. Die vorherige KDE-Schütteloption wird ggf. wiederhergestellt.', 'Désactive tous les effets Pars Motion sans les désinstaller. Restaure si nécessaire le réglage KDE précédent.', 'Desactiva todos los efectos sin desinstalarlos. Restaura la preferencia anterior de KDE si fue modificada.'),
    'quick_pending': ('This replaces pending panel selections.', 'Bu işlem bekleyen panel seçimlerinin yerine geçer.', 'Dies ersetzt ausstehende Leistenauswahlen.', 'Remplace les sélections en attente.', 'Sustituye las selecciones pendientes.'),
    'quick_partial': ('Some effects need attention. See the details, or log in again if requested.', 'Bazı efektler tamamlanamadı. Ayrıntıları kontrol et; gerekiyorsa yeniden giriş yap.', 'Einige Effekte benötigen Aufmerksamkeit. Details prüfen oder erneut anmelden.', 'Certains effets nécessitent une intervention. Vérifiez les détails ou reconnectez-vous.', 'Algunos efectos requieren atención. Consulta los detalles o vuelve a iniciar sesión.'),
    'mouse_section': ('Mouse & cursor', 'Fare ve imleç', 'Maus & Zeiger', 'Souris et pointeur', 'Ratón y puntero'),
    'mouse_scroll_short': ('Scroll to morph the pointer', 'Kaydırırken kapsüle dönüşür', 'Zeigerform beim Scrollen', 'Se transforme au défilement', 'Se transforma al desplazar'),
    'mouse_shake_short': ('Shake to magnify the pointer', 'Sallayınca imleç büyür', 'Schütteln zum Vergrößern', 'Secouer pour agrandir', 'Agitar para ampliar'),
    'cursor_startup': ('At login', 'Oturum açılışında', 'Bei Anmeldung', 'À la connexion', 'Al iniciar sesión'),
    'cursor_install_short': ('Install', 'Kur', 'Installieren', 'Installer', 'Instalar'),
    'cursor_settings': ('Settings', 'Ayarlar', 'Einstellungen', 'Réglages', 'Ajustes'),
    'cursor_ready': ('Ready', 'Hazır', 'Bereit', 'Prêt', 'Listo'),
    'cursor_missing': ('Not installed', 'Kurulu değil', 'Nicht installiert', 'Non installé', 'No instalado'),
    'cursor_relogin': ('Log in again', 'Yeniden giriş yap', 'Erneut anmelden', 'Reconnectez-vous', 'Vuelve a iniciar sesión'),
    'cursor_unsupported': ('Not compatible', 'Uyumsuz', 'Nicht kompatibel', 'Incompatible', 'No compatible'),
    'cursor_unknown': ('Check status', 'Durumu kontrol et', 'Status prüfen', 'Vérifier l’état', 'Comprueba el estado'),
    'shake_install_note': ('Build Fast Shake Vector for KWin 6.3.6. Private SVG assets are downloaded if the tools are present. Existing themes and effects are preserved.', 'Fast Shake Vector, KWin 6.3.6 için derlenir. Gerekli araçlar varsa özel SVG görselleri indirilir. Mevcut tema ve efektler korunur.', 'Fast Shake Vector für KWin 6.3.6 bauen. Private SVG-Daten werden bei vorhandenen Werkzeugen geladen. Design und Effekte bleiben erhalten.', 'Compiler Fast Shake Vector pour KWin 6.3.6. Les SVG privés sont téléchargés si les outils sont présents. Thème et effets conservés.', 'Compila Fast Shake Vector para KWin 6.3.6. Descarga SVG privados si están disponibles las herramientas. Conserva tema y efectos.'),
    'shake_vector': ('Prepare HD images', 'HD görselleri hazırla', 'HD-Bilder vorbereiten', 'Préparer les images HD', 'Preparar imágenes HD'),
    'shake_vector_ready': ('256 px · HD assets ready', '256 px · HD hazır', '256 px · HD bereit', '256 px · HD prêt', '256 px · HD listo'),
    'shake_vector_fallback': ('Smooth raster fallback', 'Yumuşak piksel ölçekleme', 'Geglättete Rasterbilder', 'Lissage matriciel', 'Suavizado de mapa de bits'),
    'shake_trigger': ('Trigger time', 'Tetikleme süresi', 'Auslösezeit', 'Temps de déclenchement', 'Tiempo de activación'),
    'shake_trigger_tip': ('Minimum fast back-and-forth motion before magnification. Shorter = faster response.', 'Büyümeden önce gereken en kısa hızlı ileri-geri hareket süresi. Düşük değer = daha hızlı tepki.', 'Minimale schnelle Hin-und-her-Bewegung vor der Vergrößerung. Kürzer = schnellere Reaktion.', 'Durée minimale du mouvement rapide de va-et-vient avant agrandissement. Plus court = plus rapide.', 'Tiempo mínimo de movimiento rápido de ida y vuelta antes de ampliar. Menor = respuesta más rápida.'),
    'shake_upgrade': ('Update Fast Shake', 'Fast Shake’i güncelle', 'Fast Shake aktualisieren', 'Mettre Fast Shake à jour', 'Actualizar Fast Shake'),
    'shake_upgrade_required': ('Update the native effect to use trigger time. The old library will be backed up.', 'Tetikleme süresi için yerel eklentiyi güncelle. Eski eklenti yedeklenir.', 'Für die Auslösezeit den nativen Effekt aktualisieren. Die alte Bibliothek wird gesichert.', 'Mettre à jour l’effet natif pour régler le déclenchement. L’ancienne bibliothèque sera sauvegardée.', 'Actualiza el efecto nativo para ajustar la activación. Se guardará una copia de la biblioteca anterior.'),
    'shake_upgrade_login': ('After updating Fast Shake, log out and back in once. Other effects and startup preferences are unchanged.', 'Fast Shake güncellemesinden sonra bir kez oturumu kapatıp aç. Diğer efektler ve başlangıç tercihleri değişmez.', 'Nach dem Update einmal ab- und wieder anmelden. Andere Effekte und Starteinstellungen bleiben unverändert.', 'Après la mise à jour, fermer puis rouvrir la session une fois. Les autres effets et préférences de démarrage restent inchangés.', 'Tras actualizar, cierra y vuelve a iniciar sesión una vez. Los demás efectos y preferencias de inicio no cambian.'),
    'shake_upgrade_manual': ('No upgradable user-local library found. Keep the existing installation until it can be updated safely.', 'Güncellenebilir kullanıcı eklentisi bulunamadı. Güvenle güncellenene kadar mevcut kurulumu koru.', 'Keine aktualisierbare Benutzerbibliothek gefunden. Bestehende Installation bis zur sicheren Aktualisierung behalten.', 'Aucune bibliothèque locale actualisable trouvée. Conserver l’installation actuelle jusqu’à une mise à jour sûre.', 'No se encontró una biblioteca local actualizable. Conserva la instalación hasta poder actualizarla de forma segura.'),
    'shake_sensitivity': ('Shake threshold', 'Sallama eşiği', 'Schüttelschwelle', 'Seuil de secousse', 'Umbral de agitación'),
    'shake_sensitivity_tip': ('Lower = easier to trigger.', 'Düşük değer = daha kolay tetiklenir.', 'Niedriger = leichter auszulösen.', 'Plus bas = déclenchement plus facile.', 'Menor = más fácil de activar.'),
    'shake_grow': ('Grow time', 'Büyüme süresi', 'Vergrößerungszeit', 'Temps d’agrandissement', 'Tiempo de ampliación'),
    'shake_shrink': ('Shrink time', 'Küçülme süresi', 'Verkleinerungszeit', 'Temps de réduction', 'Tiempo de reducción'),
    'shake_hold': ('Hold time', 'Büyük kalma süresi', 'Haltedauer', 'Durée de maintien', 'Tiempo de espera'),
    'shake_scale': ('Magnification', 'Büyütme oranı', 'Vergrößerung', 'Grossissement', 'Ampliación'),
    'defaults': ('Defaults', 'Varsayılan', 'Standard', 'Par défaut', 'Valores por defecto'),
    'panel_apply': ('Save & apply', 'Kaydet ve uygula', 'Speichern & anwenden', 'Enregistrer et appliquer', 'Guardar y aplicar'),
    'panel_setup': ('Install panel effects', 'Panel efektlerini kur', 'Leisteneffekte installieren', 'Installer les effets du panneau', 'Instalar efectos del panel'),
    'theme_stores': ('Theme stores', 'Tema mağazaları', 'Design-Shops', 'Boutiques de thèmes', 'Tiendas de temas'),
    'short_hint': ('Cursor effects apply instantly. Save panel effects and icon designs together.', 'İmleç efektleri anında çalışır. Panel efektleri ve simge tasarımlarını birlikte kaydet.', 'Zeigereffekte gelten sofort. Leisten- und Symbolwahl gemeinsam speichern.', 'Effets du pointeur immédiats. Enregistrez les effets du panneau et les icônes ensemble.', 'Efectos del puntero inmediatos. Guarda los efectos del panel y los iconos juntos.'),
    'icon_update': ('Update icons', 'Simgeleri güncelle', 'Symbole aktualisieren', 'Actualiser les icônes', 'Actualizar iconos'),
    'icon_update_tip': ('Update installed icon artwork and Dock Wave. The panel briefly restarts; selections and layout stay unchanged.', 'Kurulu simgeleri ve Dock Wave efektini güncelle. Panel kısa süreli yeniden başlar; seçimler ve yerleşim korunur.', 'Installierte Symbole und Dock Wave aktualisieren. Die Leiste startet kurz neu; Auswahl und Layout bleiben erhalten.', 'Actualiser les icônes et Dock Wave. Le panneau redémarre brièvement sans modifier les choix ni la disposition.', 'Actualiza los iconos y Dock Wave. El panel se reinicia brevemente sin cambiar la selección ni la disposición.'),
    'wave_style': ('Dock indicator','Dock göstergesi','Dock-Anzeige','Indicateur du dock','Indicador del dock'),
    'wave_style_tip': ('Choose how running indicators behave when icons magnify. Save with Apply.','Simgeler büyürken açık uygulama çizgilerinin davranışını seç. Uygula ile kaydet.','Verhalten der Markierungen beim Vergrößern wählen. Mit Anwenden speichern.','Choisissez le comportement des indicateurs. Enregistrez avec Appliquer.','Elige el comportamiento de los indicadores. Guarda con Aplicar.'),
    'wave_follow': ('Moving line + shadow','Hareketli çizgi + gölge','Bewegte Linie + Schatten','Ligne mobile + ombre','Línea móvil + sombra'),
    'wave_fixed': ('Fixed line + geometric shadow','Sabit çizgi + bağlantı gölgesi','Feste Linie + geometrischer Schatten','Ligne fixe + ombre géométrique','Línea fija + sombra geométrica'),
    'launcher_style': ('Launcher animation','Başlatıcı animasyonu','Launcher-Animation','Animation du lanceur','Animación del lanzador'),
    'control_style': ('Control Station animation','Control Station animasyonu','Control-Station-Animation','Animation Control Station','Animación de Control Station'),
    'terminal_style': ('Konsole animation','Konsole animasyonu','Terminal-Station-Animation','Animation Konsole','Animación de Konsole'),
    'control_style_tip': ('Choose an icon motion. Preview and save with Apply.','Simge animasyonunu seç. Ön izle ve Uygula ile kaydet.','Animation wählen, ansehen und anwenden.','Choisissez, prévisualisez et appliquez une animation.','Elige, previsualiza y aplica una animación.'),
    'terminal_style_tip': ('Choose an icon motion. Preview and save with Apply.','Simge animasyonunu seç. Ön izle ve Uygula ile kaydet.','Animation wählen, ansehen und anwenden.','Choisissez, prévisualisez et appliquez une animation.','Elige, previsualiza y aplica una animación.'),
    'launcher_style_tip': ('Choose one of 28 transformations for the native application launcher. Preview first, then save with Apply.','KDE uygulama başlatıcısı için 28 dönüşümden birini seç. Önce ön izle, ardından Uygula ile kaydet.','Wähle eine von 28 Transformationen für den nativen Anwendungsstarter. Erst ansehen, dann mit Anwenden speichern.','Choisissez une des 28 transformations du lanceur natif. Prévisualisez puis enregistrez avec Appliquer.','Elige una de las 28 transformaciones del lanzador nativo. Previsualiza y guarda con Aplicar.'),
    'gear_style': ('Settings icon style','Ayarlar simgesi tasarımı','Symbolstil der Einstellungen','Style de l’icône des paramètres','Estilo del icono de ajustes'),
    'gear_style_tip': ('Choose a design and try it. Save with the main Apply button; the Settings effect must be enabled to see it on the panel.','Tasarımı seç ve dene. Ana Uygula düğmesiyle kaydet; panelde görmek için Ayarlar efekti açık olmalı.','Stil wählen und testen. Mit Anwenden speichern; der Einstellungseffekt muss aktiv sein.','Choisissez et testez un style. Enregistrez avec Appliquer ; activez l’effet Paramètres.','Elige y prueba un estilo. Guarda con Aplicar; activa el efecto Ajustes.'),
    'gear_classic': ('Soft Gear (classic)','Soft Gear (klasik)','Soft Gear (klassisch)','Soft Gear (classique)','Soft Gear (clásico)'),
    'gear_apply': ('Apply icon','Simgeyi uygula','Symbol anwenden','Appliquer l’icône','Aplicar icono'),
    'effect_ready': ('Effects ready', 'Efektler hazır', 'Effekte bereit', 'Effets prêts', 'Efectos listos'),
})


def detect_language(value=None):
    if value is None:
        value=next((os.environ[k] for k in ('LC_ALL','LC_MESSAGES','LANGUAGE','LANG') if os.environ.get(k)),None)
        if not value:
            try:value=locale.getlocale()[0]
            except (ValueError,TypeError):value=None
    code=(value or 'en').split(':')[0].replace('-','_').split('_')[0].split('.')[0].lower()
    return code if code in LANGUAGES else 'en'


def resolve(mode, system=None):
    return mode if mode in LANGUAGES else detect_language(system)


MESSAGES.update({
 'sounds_page':('System sounds','Sistem Sesleri','Systemklänge','Sons système','Sonidos del sistema'),
 'sounds_current':('Active theme: {name}','Etkin tema: {name}','Aktives Thema: {name}','Thème actif : {name}','Tema activo: {name}'),
 'sounds_theme':('Sound theme','Ses teması','Klangthema','Thème sonore','Tema de sonido'),
 'sounds_enable':('Enable notification sounds','Bildirim seslerini etkinleştir','Benachrichtigungstöne aktivieren','Activer les sons de notification','Activar sonidos de notificación'),
 'sounds_collection':('Install collection','Koleksiyonu kur','Sammlung installieren','Installer la collection','Instalar colección'),
 'sounds_import':('Import archive…','Arşiv ekle…','Archiv importieren…','Importer une archive…','Importar archivo…'),
 'sounds_preview':('Listen & compare','Dinle ve karşılaştır','Anhören & vergleichen','Écouter et comparer','Escuchar y comparar'),
 'sounds_demo':('Theme demo','Tema demosu','Themen-Demo','Démo du thème','Demo del tema'),
 'sounds_play':('Play','Dinle','Abspielen','Écouter','Escuchar'),
 'sounds_stop':('Stop','Durdur','Stopp','Arrêter','Detener'),
 'sounds_search':('Find a sound…','Ses ara…','Klang suchen…','Chercher un son…','Buscar sonido…'),
 'sounds_mix':('Edit individual sounds','Olay seslerini düzenle','Einzelne Klänge anpassen','Personnaliser les sons','Personalizar sonidos'),
 'sounds_assign':('Assign selected sound','Seçili sesi ata','Gewählten Klang zuweisen','Attribuer le son','Asignar sonido'),
 'sounds_remove':('Remove assignment','Atamayı kaldır','Zuordnung entfernen','Retirer l’attribution','Quitar asignación'),
 'sounds_target':('System event','Sistem olayı','Systemereignis','Événement système','Evento del sistema'),
 'sounds_no_player':('No audio player found. Install pulseaudio-utils or ffmpeg.','Ses oynatıcı bulunamadı. pulseaudio-utils veya ffmpeg kur.','Kein Audioplayer gefunden. pulseaudio-utils oder ffmpeg installieren.','Aucun lecteur audio. Installez pulseaudio-utils ou ffmpeg.','No hay reproductor. Instala pulseaudio-utils o ffmpeg.'),
 'sounds_playing':('Playing: {name}','Çalıyor: {name}','Wiedergabe: {name}','Lecture : {name}','Reproduciendo: {name}'),
 'sounds_failed':('Audio could not be played.','Ses oynatılamadı.','Klang konnte nicht abgespielt werden.','Impossible de lire le son.','No se pudo reproducir el sonido.'),
 'sounds_count':('{count} sounds','{count} ses','{count} Klänge','{count} sons','{count} sonidos'),
 'sounds_empty':('Choose a theme or install the collection.','Bir tema seç veya koleksiyonu kur.','Thema auswählen oder Sammlung installieren.','Choisissez un thème ou installez la collection.','Elige un tema o instala la colección.'),
 'sounds_choose':('Select theme','Tema seç','Thema auswählen','Choisir un thème','Elegir tema'),
 'sounds_installed':('Installed / available: {count}','Kurulu / kullanılabilir: {count}','Installiert / verfügbar: {count}','Installés / disponibles : {count}','Instalados / disponibles: {count}'),
 'sounds_missing':('Not found in Downloads: {names}','İndirilenler klasöründe bulunamadı: {names}','Nicht in Downloads gefunden: {names}','Introuvables dans Téléchargements : {names}','No encontrados en Descargas: {names}'),
 'sounds_note':('Only events supported by KDE and applications play automatically.','Yalnızca KDE ve uygulamaların desteklediği olaylar otomatik ses çıkarır.','Nur von KDE und Apps unterstützte Ereignisse werden automatisch abgespielt.','Seuls les événements pris en charge par KDE et les applications sont automatiques.','Solo se reproducen automáticamente los eventos compatibles con KDE y las aplicaciones.'),
 'sounds_kde':('Open KDE sound settings','KDE ses ayarlarını aç','KDE-Klangeinstellungen öffnen','Ouvrir les réglages sonores KDE','Abrir ajustes de sonido KDE'),
 'sounds_applied':('Sound settings saved.','Ses ayarları kaydedildi.','Klangeinstellungen gespeichert.','Réglages sonores enregistrés.','Ajustes de sonido guardados.'),
 'sounds_collection_tip':('Install bundled themes and look for your other downloaded archives.','Paketle gelen temaları kurar, diğer arşivleri İndirilenler klasöründe arar.','Installiert mitgelieferte Themen und sucht andere Archive in Downloads.','Installe les thèmes fournis et recherche les autres archives.','Instala los temas incluidos y busca otros archivos descargados.'),
 'sounds_mix_tip':('Choose a sound above, then assign it to an event. Apply creates a separate personal theme.','Yukarıdan bir ses seç, ardından bir olaya ata. Uygula, ayrı bir kişisel tema oluşturur.','Oben einen Klang wählen und einem Ereignis zuweisen. Anwenden erstellt ein eigenes Thema.','Choisissez un son et attribuez-le à un événement. Appliquer crée un thème distinct.','Elige un sonido y asígnalo a un evento. Aplicar crea un tema personal.')})

MESSAGES.update({'colors_page': ('Icon Colors', 'Simge Renkleri', 'Symbolfarben', 'Couleurs des icônes', 'Colores de iconos'), 'colors_intro': ('Choose a separate color for each animation. Changes apply only to the selected item.', 'Her animasyona ayrı renk seç. Değişiklik yalnızca seçtiğin simgeye uygulanır.', 'Wähle für jede Animation eine eigene Farbe.', 'Choisissez une couleur propre à chaque animation.', 'Elige un color independiente para cada animación.'), 'colors_scope': ('Automatic uses the default animation color or original palette. Native third-party artwork keeps its own colors.', 'Otomatik, varsayılan animasyon rengini veya özgün paleti kullanır. Üçüncü tarafların özgün simgeleri kendi renklerini korur.', 'Automatisch nutzt die Standardfarbe oder Originalpalette. Fremde Symbole bleiben unverändert.', 'Le mode automatique utilise la couleur par défaut ou la palette d’origine. Les icônes tierces restent intactes.', 'Automático usa el color predeterminado o la paleta original. Los iconos de terceros no cambian.'), 'colors_wave': ('Dock Wave indicator', 'Dock Wave durum çizgisi', 'Dock-Wave-Anzeige', 'Indicateur Dock Wave', 'Indicador Dock Wave'), 'colors_auto': ('Automatic', 'Otomatik', 'Automatisch', 'Automatique', 'Automático'), 'colors_reset_all': ('Reset all colors', 'Tüm renkleri sıfırla', 'Alle Farben zurücksetzen', 'Réinitialiser les couleurs', 'Restablecer colores'), 'sddm_page': ('Login Screen', 'Oturum Açma Ekranı', 'Anmeldebildschirm', 'Écran de connexion', 'Pantalla de inicio de sesión'), 'sddm_keep': ('Keep current theme', 'Mevcut temayı koru', 'Aktuelles Design behalten', 'Conserver le thème actuel', 'Conservar tema actual'), 'sddm_default': ('SDDM default', 'SDDM varsayılanı', 'SDDM-Standard', 'Thème SDDM par défaut', 'Predeterminado SDDM'), 'sddm_active': ('Selected system theme: {name}', 'Seçili sistem teması: {name}', 'Aktuelles Systemdesign: {name}', 'Thème système sélectionné : {name}', 'Tema del sistema seleccionado: {name}'), 'sddm_install': ('Install collection', 'Koleksiyonu kur', 'Sammlung installieren', 'Installer la collection', 'Instalar colección'), 'sddm_preview': ('Preview login screen', 'Giriş ekranını ön izle', 'Anmeldung testen', 'Aperçu de connexion', 'Previsualizar inicio'), 'sddm_safety': ('Themes are changed only when you apply. No login service restart. You can restore your earlier theme.', 'Tema yalnızca Uygula dediğinde değişir. Giriş servisi yeniden başlatılmaz. Önceki temana dönebilirsin.', 'Änderungen erst beim Anwenden; kein Neustart des Anmeldedienstes.', 'Modification uniquement sur validation ; aucun redémarrage du service.', 'Solo cambia al aplicar; no se reinicia el servicio de inicio.'), 'sddm_restore': ('Restore previous theme', 'Önceki temaya dön', 'Vorheriges Design wiederherstellen', 'Restaurer le thème précédent', 'Restaurar tema anterior'), 'sddm_kde': ('KDE login settings', 'KDE giriş ayarları', 'KDE-Anmeldeeinstellungen', 'Réglages de connexion KDE', 'Ajustes de inicio KDE'), 'sddm_installed': ('Installed · ready to select', 'Kurulu · seçime hazır', 'Installiert · bereit', 'Installé · disponible', 'Instalado · disponible'), 'sddm_not_installed': ('Install or update the collection before applying.', 'Uygulamadan önce koleksiyonu kur veya güncelle.', 'Vor dem Anwenden installieren oder aktualisieren.', 'Installez ou actualisez la collection avant de l’appliquer.', 'Instala o actualiza la colección antes de aplicarla.'), 'sddm_choose': ('Select a Pars theme to preview.', 'Ön izlemek için bir Pars teması seç.', 'Pars-Design für die Vorschau auswählen.', 'Choisissez un thème Pars à prévisualiser.', 'Elige un tema Pars para previsualizar.'), 'sddm_install_confirm': ('Test all nine themes and install only if checks pass? Your current theme will not change.', 'Dokuz tema test edilip yalnızca başarılıysa kurulsun mu? Mevcut teman değişmez.', 'Alle neun Designs testen und nur bei Erfolg installieren?', 'Tester les neuf thèmes et installer uniquement en cas de succès ?', '¿Probar los nueve temas e instalar solo si pasan?'), 'sddm_apply_confirm': ('Select {name} for the next SDDM start? The current session continues.', 'Bir sonraki SDDM başlangıcı için {name} seçilsin mi? Mevcut oturum devam eder.', '{name} für den nächsten SDDM-Start auswählen?', 'Sélectionner {name} au prochain démarrage SDDM ?', '¿Elegir {name} para el próximo inicio de SDDM?'), 'sddm_restore_confirm': ('Restore the previous non-Pars login theme? No service restart.', 'Önceki Pars dışı giriş teması geri yüklensin mi? Servis yeniden başlatılmaz.', 'Vorheriges Anmeldedesign wiederherstellen?', 'Restaurer le thème de connexion précédent ?', '¿Restaurar el tema de inicio anterior?'), 'sddm_preview_note': ('Isolated test mode for 30 seconds. Do not type your real password.', '30 saniyelik bağımsız test modu. Gerçek parolanı yazma.', 'Isolierter Testmodus für 30 Sekunden. Kein echtes Passwort eingeben.', 'Mode de test isolé pendant 30 secondes. Ne saisissez pas votre vrai mot de passe.', 'Modo de prueba aislado durante 30 segundos. No escribas tu contraseña real.'), 'sddm_preview_failed': ('Preview could not start.', 'Ön izleme başlatılamadı.', 'Vorschau konnte nicht starten.', 'Impossible de lancer l’aperçu.', 'No se pudo iniciar la vista previa.')})

def message(lang,key,**kwargs):
    return MESSAGES[key][list(LANGUAGES).index(resolve(lang))].format(**kwargs)


MESSAGES.update({
    'colors_unknown': ('Color unavailable', 'Renk okunamadı', 'Farbe unbekannt', 'Couleur indisponible', 'Color no disponible'),
    'colors_recommended': ('Recommended colors', 'Önerilen renkler', 'Empfohlene Farben', 'Couleurs recommandées', 'Colores recomendados'),
    'colors_reset_one': ('Reset', 'Otomatiğe dön', 'Zurücksetzen', 'Réinitialiser', 'Restablecer'),
    'colors_choice_hint': ('Automatic shows the effective animation tint. Choose a recommended or custom color for this icon only.', 'Otomatik, geçerli animasyon rengini gösterir. Önerilen veya özel bir rengi yalnızca bu simge için seçebilirsin.', 'Automatisch zeigt die aktuelle Animationsfarbe. Wähle eine Farbe nur für dieses Symbol.', 'Automatique affiche la couleur actuelle. Choisissez une couleur pour cette icône uniquement.', 'Automático muestra el color actual. Elige un color solo para este icono.'),
})

def feature(lang,key):
    n=list(LANGUAGES).index(resolve(lang)); title,description=FEATURE_TEXT[key]
    return title[n],description[n]


def launcher_style(lang,key):
    labels=LAUNCHER_STYLE_LABELS.get(key)
    if labels is None:return key
    return labels[list(LANGUAGES).index(resolve(lang))]


def preference_path(config_dir=None):
    root=Path(config_dir) if config_dir is not None else Path(os.environ.get('XDG_CONFIG_HOME',str(Path.home()/'.config')))
    return root/'pars-motion-ui.json'


def load_mode(path):
    try:
        data=json.loads(Path(path).read_text(encoding='utf-8'))
        mode=data.get('language') if isinstance(data,dict) else None
        return mode if mode in MODES else 'auto'
    except (OSError,ValueError):return 'auto'


def save_mode(path,mode):
    if mode not in MODES:raise ValueError('Unknown language mode')
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.pars-motion-ui-',delete=False,mode='w',encoding='utf-8') as f:
        tmp=Path(f.name)
        try:
            json.dump({'language':mode},f);f.flush();os.fsync(f.fileno());os.replace(tmp,path)
        finally:tmp.unlink(missing_ok=True)

MESSAGES.update({"sddm_concept_preview": ("Design concept · use live preview for the actual theme.", "Tasarım görseli · gerçek tema için canlı ön izlemeyi kullan.", "Entwurf · Live-Vorschau für das tatsächliche Design.", "Concept visuel · utilisez l’aperçu réel du thème.", "Concepto visual · usa la vista previa real del tema.")})

# Wallpaper settings (English, Turkish, German, French, Spanish).
MESSAGES.update({
 'wallpaper_page': ('Wallpapers','Arka Planlar','Hintergründe','Fonds d’écran','Fondos de pantalla'),
 'wallpaper_intro': ('Choose a single wallpaper or rotate selected images. Nothing changes until you apply.','Tek bir duvar kâğıdı seç veya seçtiğin görseller arasında dönüşüm yap. Uygula demeden masaüstün değişmez.','Ein Hintergrundbild oder eine Diashow auswählen. Änderungen erst beim Anwenden.','Choisissez une image ou un diaporama. Rien ne change avant validation.','Elige una imagen o una presentación. Nada cambia hasta aplicar.'),
 'wallpaper_mode': ('Mode','Mod','Modus','Mode','Modo'),
 'wallpaper_single': ('Single image','Tek görsel','Einzelbild','Image unique','Una imagen'),
 'wallpaper_slideshow': ('Slideshow','Slayt gösterisi','Diashow','Diaporama','Presentación'),
 'wallpaper_display': ('Display','Ekran','Bildschirm','Écran','Pantalla'),
 'wallpaper_all_screens': ('All connected displays','Tüm bağlı ekranlar','Alle verbundenen Bildschirme','Tous les écrans connectés','Todas las pantallas conectadas'),
 'wallpaper_screen': ('Display {n}','Ekran {n}','Bildschirm {n}','Écran {n}','Pantalla {n}'),
 'wallpaper_position': ('Image positioning','Görsel yerleşimi','Bildposition','Position de l’image','Posición de imagen'),
 'wallpaper_crop': ('Fill (crop)','Ekranı doldur (kırp)','Füllen (zuschneiden)','Remplir (rogner)','Rellenar (recortar)'),
 'wallpaper_fit': ('Fit (keep proportions)','Sığdır (oranı koru)','Einpassen (Seitenverhältnis)','Ajuster (proportions)','Ajustar (proporciones)'),
 'wallpaper_stretch': ('Stretch','Esnet','Strecken','Étirer','Estirar'),
 'wallpaper_center': ('Center','Ortala','Zentrieren','Centrer','Centrar'),
 'wallpaper_interval': ('Change every','Değişim aralığı','Wechselintervall','Intervalle','Intervalo'),
 'wallpaper_seconds': ('{n} seconds','{n} saniye','{n} Sekunden','{n} secondes','{n} segundos'),
 'wallpaper_minutes': ('{n} minutes','{n} dakika','{n} Minuten','{n} minutes','{n} minutos'),
 'wallpaper_hours': ('{n} hours','{n} saat','{n} Stunden','{n} heures','{n} horas'),
 'wallpaper_seconds_unit': ('s','sn','s','s','s'),
 'wallpaper_custom': ('Custom duration','Özel süre','Eigene Dauer','Durée personnalisée','Duración personalizada'),
 'wallpaper_order': ('Order','Sıralama','Reihenfolge','Ordre','Orden'),
 'wallpaper_random': ('Shuffle','Karışık','Zufällig','Aléatoire','Aleatorio'),
 'wallpaper_ascending': ('Name A–Z','Ada göre A–Z','Name A–Z','Nom A–Z','Nombre A–Z'),
 'wallpaper_descending': ('Name Z–A','Ada göre Z–A','Name Z–A','Nom Z–A','Nombre Z–A'),
 'wallpaper_single_hint': ('Click an image to select it; double-click to preview.','Görseli seçmek için tıkla, büyük ön izleme için çift tıkla.','Bild anklicken; Doppelklick zur Vorschau.','Cliquez pour sélectionner, double-cliquez pour prévisualiser.','Clic para seleccionar; doble clic para previsualizar.'),
 'wallpaper_slide_hint': ('Check at least two images. Your selection is kept across gallery pages and searches.','En az iki görseli işaretle. Arama yaptığında veya sayfa değiştirdiğinde seçimlerin korunur.','Mindestens zwei Bilder markieren. Auswahl bleibt beim Suchen und Blättern erhalten.','Cochez au moins deux images. La sélection reste conservée.','Marca al menos dos imágenes. La selección se conserva.'),
 'wallpaper_library': ('Wallpaper library','Arka plan kütüphanesi','Hintergrundbibliothek','Bibliothèque de fonds','Biblioteca de fondos'),
 'wallpaper_search': ('Search wallpapers…','Arka plan ara…','Hintergründe suchen…','Rechercher un fond…','Buscar fondos…'),
 'wallpaper_add_files': ('Add images','Görsel ekle','Bilder hinzufügen','Ajouter des images','Añadir imágenes'),
 'wallpaper_add_folder': ('Add folder','Klasör ekle','Ordner hinzufügen','Ajouter un dossier','Añadir carpeta'),
 'wallpaper_open_library': ('Open library','Kütüphaneyi aç','Bibliothek öffnen','Ouvrir la bibliothèque','Abrir biblioteca'),
 'wallpaper_previous': ('Previous','Önceki','Zurück','Précédent','Anterior'),
 'wallpaper_next': ('Next','Sonraki','Weiter','Suivant','Siguiente'),
 'wallpaper_select_filtered': ('Select all results','Tüm sonuçları seç','Alle Treffer auswählen','Tout sélectionner','Seleccionar resultados'),
 'wallpaper_clear': ('Clear selection','Seçimi temizle','Auswahl leeren','Effacer la sélection','Limpiar selección'),
 'wallpaper_preview': ('Preview','Ön izle','Vorschau','Aperçu','Vista previa'),
 'wallpaper_empty': ('No wallpapers yet. Add images or open the library folder and copy your files there.','Henüz arka plan yok. Görsel ekle veya kütüphane klasörünü açıp dosyalarını oraya kopyala.','Noch keine Bilder. Bilder hinzufügen oder in den Bibliotheksordner kopieren.','Aucune image. Ajoutez ou copiez vos fichiers dans la bibliothèque.','No hay imágenes. Añade o copia archivos a la biblioteca.'),
 'wallpaper_no_match': ('No matching images.','Eşleşen görsel yok.','Keine passenden Bilder.','Aucune image correspondante.','No hay coincidencias.'),
 'wallpaper_count': ('{total} images · {selected} selected','{total} görsel · {selected} seçili','{total} Bilder · {selected} ausgewählt','{total} images · {selected} sélectionnées','{total} imágenes · {selected} seleccionadas'),
 'wallpaper_not_read': ('Current wallpaper not verified','Mevcut arka plan doğrulanamadı','Aktueller Hintergrund nicht bestätigt','Fond actuel non vérifié','Fondo actual no verificado'),
 'wallpaper_unavailable': ('Cannot connect to the KDE desktop. The library still works. Refresh to retry.','KDE masaüstüne bağlanılamadı. Kütüphaneyi kullanabilirsin; tekrar denemek için Yenile.','KDE-Verbindung nicht verfügbar. Bibliothek nutzbar; erneut aktualisieren.','Connexion KDE indisponible. Bibliothèque utilisable ; actualisez.','No hay conexión con KDE. La biblioteca funciona; actualiza.'),
 'wallpaper_native_note': ('Uses KDE’s native slideshow. It keeps running after you close Pars Motion.','KDE’nin yerleşik slayt gösterisi kullanılır. Pars Motion kapalıyken de devam eder.','Native KDE-Diashow läuft nach Schließen weiter.','Le diaporama KDE continue après fermeture de Pars Motion.','La presentación nativa de KDE continúa al cerrar Pars Motion.'),
 'wallpaper_active_slideshow': ('Active: slideshow · {n} s','Etkin: slayt gösterisi · {n} sn','Aktiv: Diashow · {n} s','Actif : diaporama · {n} s','Activa: presentación · {n} s'),
 'wallpaper_active_image': ('Active: {name}','Etkin: {name}','Aktiv: {name}','Actif : {name}','Activo: {name}'),
 'wallpaper_external': ('System wallpaper','Sistem duvar kâğıdı','Systemhintergrund','Fond système','Fondo del sistema'),
 'wallpaper_other': ('Active: other KDE wallpaper plugin','Etkin: başka bir KDE arka plan türü','Aktiv: anderes KDE-Hintergrundmodul','Actif : autre module KDE','Activo: otro módulo KDE'),
 'wallpaper_mixed': ('Different wallpapers on connected displays','Bağlı ekranlarda farklı arka planlar var','Unterschiedliche Hintergründe je Bildschirm','Fonds différents selon les écrans','Fondos diferentes por pantalla'),
 'wallpaper_import_result': ('{added} added · {duplicates} duplicates skipped · {errors} errors','{added} eklendi · {duplicates} yinelenen atlandı · {errors} hata','{added} hinzugefügt · {duplicates} Duplikate übersprungen · {errors} Fehler','{added} ajoutées · {duplicates} doublons ignorés · {errors} erreurs','{added} añadidas · {duplicates} duplicados omitidos · {errors} errores'),
 'wallpaper_invalid_image': ('Cannot read image: {name}','Görsel okunamıyor: {name}','Bild nicht lesbar: {name}','Image illisible : {name}','Imagen ilegible: {name}'),
 'wallpaper_applied': ('Wallpaper settings applied and verified.','Arka plan ayarları uygulandı ve yapılandırma doğrulandı.','Hintergrundeinstellungen angewendet und geprüft.','Réglages du fond appliqués et vérifiés.','Ajustes aplicados y verificados.'),
})

# Control Station independent palette controls.
MESSAGES.update({
    "control_color": ("Control Station icon color", "Control Station simge rengi", "Control Station Symbolfarbe", "Couleur de Control Station", "Color de Control Station"),
    "terminal_color": ("Konsole icon color", "Konsole simge rengi", "Konsole Symbolfarbe", "Couleur de Konsole", "Color de Konsole"),
    "control_color_apply": ("Apply color", "Rengi uygula", "Farbe anwenden", "Appliquer la couleur", "Aplicar color"),
    "terminal_color_apply": ("Apply color", "Rengi uygula", "Farbe anwenden", "Appliquer la couleur", "Aplicar color"),
    "palette_pars_gold": ("Pars Gold", "Pars Altını", "Pars-Gold", "Or Pars", "Oro Pars"),
    "palette_violet": ("Soft Violet", "Yumuşak Mor", "Sanftes Violett", "Violet doux", "Violeta suave"),
})

MESSAGES.update({
 'desktop_section': ('Desktop effects','Masaüstü Efektleri','Arbeitsflächeneffekte','Effets de bureau','Efectos de escritorio'),
 'wind_description': ('Small anime wind strokes in the center during horizontal desktop swipes.','Yatay masaüstü kaydırmalarında yalnızca ekranın merkezinde küçük anime rüzgâr çizgileri.','Kleine Anime-Windlinien in der Mitte beim horizontalen Desktop-Wechsel.','Petits traits de vent anime au centre pendant les gestes horizontaux.','Pequeñas ráfagas anime en el centro al deslizar entre escritorios.'),
 'wind_style': ('Wind style','Rüzgâr tasarımı','Windstil','Style du vent','Estilo de viento'),
 'wind_intensity': ('Intensity','Yoğunluk','Intensität','Intensité','Intensidad'),
 'wind_install_note': ('Build the optional KWin 6.3.6 Wayland plugin for your account. It stays off until enabled. A new login may be required.','İsteğe bağlı KWin 6.3.6 Wayland eklentisini hesabın için derle. Sen açana kadar kapalı kalır; yeniden oturum açman gerekebilir.','Optionales KWin-6.3.6-Wayland-Plugin bauen. Bleibt bis zur Aktivierung aus. Neue Anmeldung kann nötig sein.','Compiler le module facultatif KWin 6.3.6 Wayland. Il reste désactivé jusqu’à activation. Une reconnexion peut être nécessaire.','Compila el complemento opcional KWin 6.3.6 Wayland. No se activa automáticamente. Puede requerir nueva sesión.'),
})

# Wind Shift position and scoped quick setup (five locales).
MESSAGES.update({
 'quick_all': ('Enable All Effects','Tümünü Etkinleştir','Alle Effekte aktivieren','Activer tous les effets','Activar todos los efectos'),
 'quick_setup': ('Quick setup','Hızlı Kurulum','Schnelleinrichtung','Configuration rapide','Configuración rápida'),
 'quick_panel': ('Enable animations only','Sadece Animasyonları Aç','Nur Animationen aktivieren','Activer uniquement les animations','Activar solo animaciones'),
 'quick_desktop': ('Enable desktop effects only','Sadece Masaüstü Efektlerini Aç','Nur Arbeitsflächeneffekte aktivieren','Activer uniquement les effets de bureau','Activar solo efectos de escritorio'),
 'quick_recommended': ('Apply recommended settings','Önerilen Ayarları Uygula','Empfohlene Einstellungen anwenden','Appliquer les réglages recommandés','Aplicar ajustes recomendados'),
 'quick_recommended_help': ('Set Magnetic Lock, Cursor Dock, Aero Drift, bottom middle, medium size and 65% intensity. All colors and activation states are preserved.','Magnetic Lock, Cursor Dock, Aero Drift, alt orta, orta boyut ve %65 yoğunluk uygulanır. Tüm renkler ve etkinleştirme durumları korunur.','Magnetic Lock, Cursor Dock, Aero Drift, unten Mitte, mittlere Größe und 65 % Intensität setzen. Farben und Aktivierung bleiben erhalten.','Appliquer Magnetic Lock, Cursor Dock, Aero Drift, bas centre, taille moyenne et 65 % d’intensité. Couleurs et états conservés.','Aplicar Magnetic Lock, Cursor Dock, Aero Drift, centro inferior, tamaño medio e intensidad del 65 %. Se conservan colores y activación.'),
 'quick_panel_help': ('Enable compatible panel animations only. Native effects are unchanged. Panel changes may require authentication.','Yalnızca uyumlu panel animasyonları açılır. Native efektler değişmez. Panel için parola gerekebilir.','Nur kompatible Leistenanimationen aktivieren. Native Effekte bleiben unverändert. Authentifizierung ggf. nötig.','Activer les animations compatibles du panneau uniquement. Effets natifs inchangés. Authentification possible.','Activar solo animaciones compatibles del panel. Efectos nativos sin cambios. Puede requerir autenticación.'),
 'quick_desktop_help': ('Enable Wind Shift only; install or upgrade if required. Cursor and panel effects are unchanged. A new login may be required.','Yalnızca Wind Shift açılır; gerekirse kurulur veya güncellenir. İmleç ve panel efektleri değişmez. Yeniden giriş gerekebilir.','Nur Wind Shift aktivieren, ggf. installieren oder aktualisieren. Zeiger und Leiste bleiben unverändert. Neue Anmeldung ggf. nötig.','Activer Wind Shift uniquement, installer ou mettre à jour si nécessaire. Pointeur et panneau inchangés. Reconnexion possible.','Activar solo Wind Shift; instalar o actualizar si es necesario. Cursor y panel sin cambios. Puede requerir nueva sesión.'),
 'quick_done': ('Requested compatible effects processed. See details for skipped components.','İstenen uyumlu efektler işlendi. Atlanan bileşenler için ayrıntılara bak.','Kompatible Effekte verarbeitet. Übersprungene Komponenten siehe Details.','Effets compatibles traités. Voir les détails pour les éléments ignorés.','Efectos compatibles procesados. Consulta los detalles para los omitidos.'),
 'quick_on_help': ('Enable compatible panel, cursor and desktop effects, including Wind Shift. Missing libraries may be compiled or upgraded; panel changes may require authentication. A new login may be required. Verified native effects also start at login. Saved colors, themes and layout are preserved.','Wind Shift dahil uyumlu panel, imleç ve masaüstü efektleri açılır. Eksik kütüphaneler derlenebilir veya güncellenebilir; panel için parola, eklentiler için yeniden giriş gerekebilir. Doğrulanan native efektler oturum açılışında da başlar. Kayıtlı renkler, temalar ve düzen korunur.','Kompatible Leisten-, Zeiger- und Arbeitsflächeneffekte inklusive Wind Shift aktivieren. Bibliotheken ggf. bauen oder aktualisieren. Authentifizierung oder neue Anmeldung möglich. Geprüfte native Effekte starten auch bei der Anmeldung. Farben, Designs und Layout bleiben erhalten.','Activer les effets compatibles du panneau, du pointeur et du bureau, y compris Wind Shift. Modules à compiler ou mettre à jour. Authentification ou reconnexion possible. Les effets natifs vérifiés démarrent aussi à la connexion. Couleurs, thèmes et disposition conservés.','Activar efectos compatibles de panel, cursor y escritorio, incluido Wind Shift. Puede compilar o actualizar módulos y requerir autenticación o nueva sesión. Los efectos nativos verificados se inician también al entrar. Colores, temas y diseño conservados.'),
 'quick_pending_on': ('Pending panel toggles are replaced; explicitly selected artwork preferences are saved.','Bekleyen panel seçimleri yerine tümü açılır; açıkça seçtiğin simge tasarımları ve klasör rengi kaydedilir.','Offene Leistenauswahl wird ersetzt; gewählte Symbolstile werden gespeichert.','Les choix de panneau en attente sont remplacés ; les styles choisis sont enregistrés.','Se sustituyen las selecciones pendientes del panel; se guardan los estilos elegidos.'),
 'wind_description': ('Small anime wind strokes in the selected screen zone during horizontal desktop swipes.','Yatay masaüstü kaydırmalarında seçilen ekran bölgesinde küçük anime rüzgâr çizgileri.','Kleine Anime-Windlinien im ausgewählten Bildschirmbereich beim horizontalen Desktop-Wechsel.','Petits traits de vent anime dans la zone choisie lors du changement horizontal de bureau.','Pequeñas ráfagas anime en la zona elegida al deslizar entre escritorios.'),
 'wind_position': ('Screen position','Ekran konumu','Bildschirmposition','Position à l’écran','Posición en pantalla'),
 'wind_pos_1': ('Top left','Üst sol','Oben links','Haut gauche','Arriba izquierda'),
 'wind_pos_2': ('Top middle','Üst orta','Oben Mitte','Haut centre','Arriba centro'),
 'wind_pos_3': ('Top right','Üst sağ','Oben rechts','Haut droite','Arriba derecha'),
 'wind_pos_4': ('Middle left','Orta sol','Mitte links','Milieu gauche','Centro izquierda'),
 'wind_pos_5': ('Center','Tam merkez','Mitte','Centre','Centro'),
 'wind_pos_6': ('Middle right','Orta sağ','Mitte rechts','Milieu droite','Centro derecha'),
 'wind_pos_7': ('Bottom left','Alt sol','Unten links','Bas gauche','Abajo izquierda'),
 'wind_pos_8': ('Bottom middle','Alt orta','Unten Mitte','Bas centre','Abajo centro'),
 'wind_pos_9': ('Bottom right','Alt sağ','Unten rechts','Bas droite','Abajo derecha'),
 'wind_organic': ('Full organic animation','Tam organik animasyon','Volle organische Animation','Animation organique complète','Animación orgánica completa'),
 'wind_organic_short': ('Organic','Organik','Organisch','Organique','Orgánica'),
 'wind_organic_help': ('Animate the shape itself in all 12 styles. Off preserves the original lightweight animation.','12 stilin tamamında şeklin kendisi hareket eder. Kapalıyken mevcut hafif animasyon korunur.','Verformt alle 12 Stile. Aus behält die ursprüngliche leichte Animation bei.','Anime la forme des 12 styles. Désactivé conserve l’animation légère originale.','Anima la forma de los 12 estilos. Desactivado conserva la animación ligera original.'),
 'wind_size': ('Cluster size','Küme boyutu','Größe','Taille','Tamaño'),
 'wind_size_small': ('Small','Küçük','Klein','Petite','Pequeño'),
 'wind_size_medium': ('Medium','Orta','Mittel','Moyenne','Mediano'),
 'wind_try_left': ('Try left','Sola dene','Links testen','Tester à gauche','Probar izquierda'),
 'wind_try_right': ('Try right','Sağa dene','Rechts testen','Tester à droite','Probar derecha'),
 'wind_reset': ('Reset Wind settings','Rüzgâr ayarlarını sıfırla','Windeinstellungen zurücksetzen','Réinitialiser le vent','Restablecer viento'),
 'wind_upgrade': ('Native update required','Native güncelleme gerekli','Native Aktualisierung nötig','Mise à jour native requise','Actualización nativa requerida'),
 'wind_install_note': ('Build or safely update the user-local KWin 6.3.6 Wayland plugin. The startup preference is preserved. Log out and back in before testing.','KWin 6.3.6 Wayland eklentisini hesabın için derle veya güvenli güncelle. Başlangıç tercihi korunur. Denemeden önce oturumu kapatıp aç.','KWin-6.3.6-Wayland-Plugin für den Benutzer bauen oder sicher aktualisieren. Autostart bleibt erhalten. Vor dem Test erneut anmelden.','Compiler ou mettre à jour le module utilisateur KWin 6.3.6 Wayland. Le démarrage est conservé. Reconnectez-vous avant le test.','Compilar o actualizar el módulo de usuario KWin 6.3.6 Wayland. Se conserva el inicio automático. Vuelve a iniciar sesión antes de probar.'),
})

MESSAGES.update({'native_startup_tip': ('Enabling a verified effect saves its KWin login setting. Uncheck for this session only; disabling the effect clears startup.', 'Doğrulanan efekt açılınca KWin başlangıç ayarı kaydedilir. Yalnız bu oturum için işareti kaldır; efekti kapatmak başlangıcı da kapatır.', 'Beim Aktivieren wird der KWin-Anmeldestatus gespeichert. Häkchen für diese Sitzung entfernen; Ausschalten beendet auch den Autostart.', 'L’activation enregistre le démarrage KWin. Décochez pour cette session uniquement ; désactiver l’effet supprime le démarrage.', 'Al activar se guarda el inicio de KWin. Desmarca para esta sesión; desactivar el efecto elimina el inicio.')})

MESSAGES.update({
 'cursor_native_update': ('Update native','Native güncelle','Native aktualisieren','Mise à jour native','Actualizar nativo'),
 'cursor_native_update_note': ('Update existing cursor libraries together. Preferences remain unchanged; a new login is required.','Kurulu imleç kütüphanelerini birlikte güncelle. Tercihler korunur; yeniden oturum açmak gerekir.','Vorhandene Zeiger-Bibliotheken gemeinsam aktualisieren. Einstellungen bleiben; erneute Anmeldung nötig.','Mettre à jour les bibliothèques de curseur existantes ensemble. Préférences conservées ; reconnexion nécessaire.','Actualiza juntas las bibliotecas de cursor existentes. Conserva las preferencias; requiere nueva sesión.'),
 'wind_preview_only': ('The new styles and organic mode are available in preview, but the live effect needs a native update or new login.','Yeni stiller ve organik mod ön izlemede hazır; gerçek efekt için native güncelleme veya yeniden oturum açma gerekiyor.','Neue Stile und organischer Modus in der Vorschau; für den Live-Effekt Update oder Neuanmeldung nötig.','Nouveaux styles et mode organique en aperçu ; mise à jour native ou reconnexion nécessaire.','Los nuevos estilos y el modo orgánico están en vista previa; el efecto real requiere actualización nativa o nueva sesión.'),
})

MESSAGES.update({'wind_detail_preview': ('Magnified artwork preview (desktop size unchanged)','Yakın plan ön izleme (masaüstü boyutu değişmez)','Vergrößerte Vorschau (Desktopgröße unverändert)','Aperçu agrandi (taille du bureau inchangée)','Vista ampliada (sin cambiar el tamaño en el escritorio)')})

MESSAGES.update({
    'artwork_title': ('Custom icons', 'Özel simgeler', 'Eigene Symbole', 'Icônes personnalisées', 'Iconos personalizados'),
    'artwork_choose': ('Choose icon…', 'Simge seç…', 'Symbol wählen…', 'Choisir une icône…', 'Elegir icono…'),
    'artwork_custom': ('Custom icon ✓', 'Özel simge ✓', 'Eigenes Symbol ✓', 'Icône personnalisée ✓', 'Icono personalizado ✓'),
    'artwork_reset': ('Use built-in icon', 'Varsayılan simgeye dön', 'Standardsymbol verwenden', 'Utiliser l’icône intégrée', 'Usar icono integrado'),
    'artwork_hint': ('Choose a local image. Your selected animation and colors are retained; status artwork remains visible on a small badge. The launcher animates into your image.', 'Yerel bir görsel seç. Animasyon ve renk tercihin korunur; durum simgesi küçük bir rozet olarak görünür. Başlatıcı seçtiğin görsele dönüşür.', 'Wähle ein lokales Bild. Animation und Farben bleiben erhalten; Statussymbole erscheinen als kleines Abzeichen. Der Starter wechselt zu deinem Bild.', 'Choisissez une image locale. Animation et couleurs sont conservées ; les états restent visibles dans un petit badge. Le lanceur se transforme en votre image.', 'Elige una imagen local. Se conservan animación y colores; el estado sigue visible en una insignia pequeña. El lanzador se transforma en tu imagen.'),
    'artwork_formats': ('PNG, SVG, JPEG, WebP, BMP, ICO or GIF. Imported as a static, transparent PNG (up to 512 px); original file is untouched.', 'PNG, SVG, JPEG, WebP, BMP, ICO veya GIF. En fazla 512 px saydam PNG olarak kopyalanır; özgün dosya değişmez.', 'PNG, SVG, JPEG, WebP, BMP, ICO oder GIF. Import als statisches PNG (bis 512 px); Original bleibt unverändert.', 'PNG, SVG, JPEG, WebP, BMP, ICO ou GIF. Import en PNG statique (jusqu’à 512 px) ; original intact.', 'PNG, SVG, JPEG, WebP, BMP, ICO o GIF. Se importa como PNG estático (hasta 512 px); el original no cambia.'),
    'artwork_saved': ('Saved locally. The icon appears when this effect is enabled and its panel artwork is prepared.', 'Yerel olarak kaydedildi. Simge, ilgili efekt açık ve panel kodları güncel olduğunda görünür.', 'Lokal gespeichert. Das Symbol erscheint bei aktivem und vorbereitetem Effekt.', 'Enregistré localement. L’icône apparaît lorsque l’effet est activé et préparé.', 'Guardado localmente. El icono aparece cuando el efecto está habilitado y preparado.'),
    'artwork_missing': ('Image missing; built-in icon used', 'Görsel eksik; varsayılan simge kullanılıyor', 'Bild fehlt; Standardsymbol aktiv', 'Image manquante ; icône intégrée utilisée', 'Falta la imagen; se usa el icono integrado'),
    'artwork_save': ('Save icon', 'Simgeyi kaydet', 'Symbol speichern', 'Enregistrer l’icône', 'Guardar icono'),
})
