# Changelog

## 0.1.5 — localized, direct settings experience

- Three-tab gallery, search, responsive cards, explicit On/Off state, shared save/review/discard.
- Five interface languages with a persistent in-app selector and localized graphical password dialog; existing drafts survive a language switch.
- Fresh installation starts with no chosen effects; existing selections are retained.
- Palette changes are reversible transactions and can be saved together with toggles. Ordinary saves do not prepare unselected modules that appear later.
- QML artwork unchanged from 0.1.4. Normal tray repair and terminal-free authorization retained.
- 60 automated headless tests passed; six Qt smoke tests skipped (PyQt6 unavailable). Live KDE verification remains necessary.

## 0.1.4 — Live preferences and panel sizing (alpha)

- The GUI runs a hidden worker and uses a graphical, unprivileged sudo askpass dialog only for privileged file changes. Passwords are not retained; sudo policy remains unchanged.
- The first Apply prepares available native components together (optional Control Station only when selected). Subsequent changes to prepared features and Google Sans (when available) write per-user settings, without root or restarting Plasma. QML reads these settings every 2.5 seconds.
- Existing native icon/clock appearance is restored when a feature is disabled, while its patch remains prepared. Restore originals removes the prepared patches. Undo includes live preference changes.
- Ordering no longer changes tray icon sizing. A separate normal-size action disables full-height scaling in existing KDE system trays without replacing applet groups, icon visibility, or order. The panel restarts for this explicit repair.
- Compatibility remains Plasma 6.3.6 only; live KDE verification is still needed. Existing legacy migration requires clean backups.

## 0.1.3 — Usability update (alpha)

- Reorganized the manager into Overview, App icons, System tray, Colors & clock, and Backup & help.
- Added individual animated previews, Wi-Fi/volume demonstration sliders, installed/staged status, selection counts, localized review and confirmation, and a terminal-result bridge.
- Exposed undo, restore, recovery, and backup folder actions. Fixed preservation of a deliberately empty managed selection.
- Clipboard documents now spread while the history popup is open and fold on close. No clipboard content is accessed by the animation.
- Re-read panel configuration after stopping Plasma. Automatic layout options are explicit and opt-in. Plasma still controls actual tray ordering.
- Preserved the version gate (Plasma 6.3.6), hash checks, backups, and all other artwork. 39 headless tests passed; 3 optional GUI tests skipped locally. Real Plasma/Qt visual verification remains pending.

## 0.1.2 — Tray update (alpha)

- Increased tray artwork scale and added a preferred tray layout configuration option.
- Revised clipboard history artwork.

## 0.1.1 — Clipboard update (alpha)

- Added layered document animation and a separate preview.

## 0.1.0 — Initial alpha

- Selective task, system tray, clock, and Control Station animations; five folder palettes; Qt manager and CLI; reversible QML transactions.
