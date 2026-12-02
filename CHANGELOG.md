# Changelog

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
