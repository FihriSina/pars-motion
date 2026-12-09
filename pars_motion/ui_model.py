"""Presentation state shared by the GUI and headless tests."""
from . import patches

# English and Turkish: short labels, followed by a description of the real effect.
FEATURES = {
    'folder': ('Dolphin', 'Dolphin', 'The folder opens and a document rises when Dolphin starts; both reverse when its last window closes.', 'Dolphin açılınca klasör kapağı açılır ve belge yükselir. Son pencere kapanınca eski haline döner.'),
    'terminal': ('Konsole', 'Konsole', 'Six selectable terminal icon designs plus the classic cursor.', 'Altı yeni Konsole animasyonu ve klasik imleç efekti.'),
    'settings': ('System Settings', 'Sistem Ayarları', 'Choose one of four centered gear designs that rotate when Settings opens or closes.', 'Ayarlar açılıp kapanırken dönen dört merkezlenmiş dişli tasarımından birini seç.'),
    'hover': ('Dock Wave', 'Dock Wave', 'Normal idle size; smooth neighbouring magnification beyond the horizontal panel, up to 70%. Native click areas stay fixed.', 'Normal simge boyutu korunur. Fareyle panel dışına doğru %70 büyüyen dalga; tıklama alanları sabit kalır.'),
    'launcher': ('Launcher Motion', 'Launcher Motion', 'Morph the native Kickoff or Kicker launcher icon while its menu opens and closes. Choose from 28 designs; the original icon and click area are preserved.', 'KDE uygulama başlatıcısı menüsü açılıp kapanırken özgün simgeyi 28 tasarımdan biriyle dönüştür. Özgün simge ve tıklama alanı korunur.'),
    'control': ('Control Station', 'Control Station', 'Choose from six new reversible Control Station icon animations or the original slide. The optional widget must be installed.', 'Control Station açılıp kapanırken altı yeni animasyondan birini veya özgün kayma efektini kullan. Araç ayrıca kurulu olmalıdır.'),
    'wifi': ('Wi-Fi signal', 'Wi-Fi sinyali', 'Four signal levels follow the active wireless connection. Other network states retain the original icon.', 'Dört sinyal kademesi gerçek kablosuz bağlantıyı takip eder. Diğer ağ durumlarında özgün simge korunur.'),
    'sound': ('Volume', 'Ses seviyesi', 'Three waves respond to the output volume. Muting reveals the silent-state icon; wheel and middle-click controls remain.', 'Üç ses dalgası gerçek ses seviyesine göre değişir. Sessiz mod gösterilir; fare tekerleği ve orta tıklama korunur.'),
    'bluetooth': ('Bluetooth', 'Bluetooth', 'The icon gains accent color and two dots when a device connects; the color fades when it disconnects.', 'Cihaz bağlanınca simge renklenir ve iki nokta belirir. Bağlantı kesildiğinde renk geri çekilir.'),
    'clipboard': ('Clipboard history', 'Pano geçmişi', 'The document stack opens and takes the accent color when the history popup opens. Closing the popup reverses the motion; opening never copies anything.', 'Pano geçmişi açılınca belge katmanları ayrılır ve renklenir; pencere kapanınca toparlanır. Simgeye tıklamak kopyalama yapmaz.'),
    'clock': ('Digital clock', 'Dijital saat', 'Only changed digits roll in a horizontal hour-and-minute clock. Optional Google Sans Regular, 11 pt.', 'Yatay saat-dakika gösteriminde yalnızca değişen rakamlar kayar. İsteğe bağlı Google Sans Regular 11 pt.')
}
GROUPS = {
    'apps': ('folder','terminal','settings','hover','launcher','control'),
    'tray': ('wifi','sound','bluetooth','clipboard'),
    'appearance': ('clock',),
}


def initial_selection(info):
    """An existing empty installation is different from a first launch."""
    available = {key for key in patches.FEATURES if info.get('available', {}).get(key)}
    if info.get('managed') or info.get('features'):
        return available.intersection(info.get('features', ()))
    return available


def legacy_affects(key, info):
    sources = info.get('legacy', ())
    if key in patches.TASK_FEATURES:
        return any(p.startswith('system/'+patches.TASK) for p in sources)
    if key in patches.TRAY:
        return any(p.startswith('system/'+patches.TRAY[key]+'/') for p in sources)
    prefix = 'system/'+patches.CLOCK if key=='clock' else 'user/'+patches.CONTROL
    return any(p.startswith(prefix) for p in sources)


def feature_status(key, info, selected):
    """Do not confuse selected, managed, detected-legacy, and missing features."""
    if not info.get('available', {}).get(key):
        return 'unavailable'
    if key in info.get('features', ()):
        return 'installed' if key in selected else 'remove'
    if legacy_affects(key, info):
        return 'legacy_selected' if key in selected else 'legacy'
    return 'selected' if key in selected else 'off'


def changes(info, selected):
    installed = set(info.get('features', ()))
    return set(selected)-installed, installed-set(selected), set(selected)&installed


def draft_state(info, selected, palette, google, *, pin=False, arrange=False, migrate=False, gear_style=None, wave_style=None, launcher_style=None, control_style=None,terminal_style=None):
    """Describe pending user choices independently of Qt. A staged toggle isn't active.

    Setup still has to be explicitly confirmed; maintenance requests are never
    inferred from ordinary selections.
    """
    selected=set(selected)
    active=set(info.get('features', ()))
    prepared=set(info.get('prepared', ()))
    available={k for k,v in info.get('available', {}).items() if v}
    selected &= available
    google=bool(google and 'clock' in selected and info.get('google_available'))
    palette_changed=palette!=info.get('palette','auto')
    gear_changed=gear_style is not None and gear_style!=info.get('gear_style','classic')
    wave_changed=wave_style is not None and wave_style!=info.get('wave_style','follow')
    launcher_changed=launcher_style is not None and launcher_style!=info.get('launcher_style','pars-paw')
    control_changed=control_style is not None and control_style!=info.get('control_style',patches.CONTROL_DEFAULT)
    terminal_changed=terminal_style is not None and terminal_style!=info.get('terminal_style',patches.TERMINAL_DEFAULT)
    font_changed=google!=bool(info.get('google'))
    layout=bool((pin and 'settings' in selected) or arrange)
    migration=bool(migrate and info.get('legacy') and selected)
    setup=bool(selected and (not info.get('live') or not selected<=prepared))
    feature_changes=len(selected ^ active)
    count=feature_changes+int(palette_changed)+int(gear_changed)+int(wave_changed)+int(launcher_changed)+int(control_changed)+int(terminal_changed)+int(font_changed)+int(layout)+int(migration)
    preferences_only=bool((palette_changed or gear_changed or wave_changed or launcher_changed or control_changed or terminal_changed) and not (feature_changes or font_changed or layout or migration or setup or ((gear_changed or wave_changed or launcher_changed or control_changed or terminal_changed) and info.get('icon_update_available'))))
    return {'selected':selected, 'setup':setup, 'count':count,
            'dirty':bool(count or setup), 'palette_changed':palette_changed, 'gear_changed':gear_changed, 'wave_changed':wave_changed, 'launcher_changed':launcher_changed, 'control_changed':control_changed,'terminal_changed':terminal_changed,
            'font_changed':font_changed, 'layout':layout, 'migration':migration,
            'preferences_only':preferences_only, 'palette_only':preferences_only and not gear_changed and not wave_changed and not launcher_changed and not control_changed and not terminal_changed}


GALLERY_CATEGORIES = ('all','apps','tray','mouse','desktop','clock_section')

def gallery_columns(width):
    """Two comfortable cards at desktop widths; one at narrow sizes."""
    columns=2 if width>=760 else 1
    return columns,columns

def matches_gallery(group, category, searchable, query):
    return (category in (None,'all',group)) and all(word in searchable.casefold() for word in query.casefold().split())

def appearance_changes(current, selections):
    """Never apply an untouched theme or an explicit keep-current item."""
    return {k:v for k,v in selections.items() if v and v!='__keep__' and v!=current.get(k)}


def footer_choices(page, panel, *, appearance_changes=0, grub_changed=False,
                   inline_colors=0, glass_changed=False, busy=False, safe=True):
    """Describe pending settings on the visible effects/appearance/maintenance page.

    Other pages supply their own validated draft. System actions on hidden
    pages must never be committed by an unrelated footer click.
    """
    if page == 1:
        count = appearance_changes
        return count, bool(count), bool(not busy and count)
    if page == 7:
        count = int(grub_changed)
        return count, bool(count), bool(not busy and count)
    colors = inline_colors if page == 0 else 0
    glass = bool(glass_changed and page == 0)
    count = panel['count'] + colors + int(glass)
    # Setup-only transactions can be dirty even without a setting difference.
    if panel['dirty'] and panel['count'] == 0:
        count += 1
    dirty = bool(panel['dirty'] or colors or glass)
    enabled = dirty and not busy and (safe or not (panel['dirty'] or glass))
    return count, dirty, enabled


def reveal_draft_action(state, desired):
    """Return a single explicit next-login action, or None for an unchanged draft.

    Keep recovery available even if a renderer update or legacy plugin blocks
    normal activation. Never overwrite unverified files; the manager rechecks.
    """
    configured = bool(state.get('configured') or state.get('legacy') or state.get('recoverable'))
    if not desired['enabled']:
        return 'off' if configured else None
    if not state.get('compatible') or state.get('error') or state.get('legacy') or not state.get('installed'):
        return None
    if not configured:
        return 'on'
    if state.get('needs_update') or desired['settings'] != state.get('settings'):
        return 'configure'
    return None


def apply_appearance_footer(window, *, reveal_changed=False):
    """Apply visible appearance settings, including an explicit Reveal draft."""
    if window.theme_dirty() and not window.apply_appearance():
        return
    if reveal_changed:
        window.titlebarPage.apply()


def apply_grub_footer(window):
    """GRUB page uses the same explicit, confirmed action as its card."""
    if window.grub_dirty():
        window.grub_action('activate')


def apply_effects_footer(window):
    """Panel transaction precedes independent inline settings, if required."""
    if window.draft()['dirty']:
        window.apply()
        # No continuation after cancellation, refusal or worker start failure.
        window._footer_effect_followup = window.process is not None
    else:
        window.apply_inline_effects()
