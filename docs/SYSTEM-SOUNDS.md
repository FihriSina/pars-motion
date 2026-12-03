# System Sounds / Sistem Sesleri

1. Open Pars Motion → Sistem Sesleri.
2. Click Koleksiyonu kur if themes are missing. The original 3 licensed archives are bundled; Enchanted and Smooth are imported from the Downloads folder. Other installed system themes appear automatically. Arşiv ekle accepts ZIP and TAR archives with a valid index.theme.
3. Choose a base theme. In Dinle ve karşılaştır select any available theme, search events, and play one with Dinle or double click. Tema demosu plays the theme's demo when available, or its login sound if present.
4. To mix events, enable Olay seslerini düzenle. Select a sound in the preview area, choose a target event, and click Seçili sesi ata. To change the whole base theme, choose another base (clears custom assignments). Apply creates a separate versioned personal theme, preserving originals. Discard cancels staged edits.
5. Uygula saves the KDE sound theme and notification toggle via kwriteconfig6 --notify. Select the previous theme and apply to revert. Settings can also be changed from KDE's native System Sounds panel.

The preview uses paplay (pulseaudio-utils) or ffplay (ffmpeg) only when clicked. No permanent daemon, global mouse tracking, or keyboard recording is added. Some KDE applications have their own per-event settings, may require reopening, or never emit a particular event; this feature does not enable those events automatically. Personal themes store their source IDs and event assignments locally. No sound quality adjustments or audio generation were performed.

Known test limitation: Qt GUI and live KDE/PipeWire playback were not available in the build environment. The local imports and decoding were validated separately.
