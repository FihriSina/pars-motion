# Pars Motion

**State-aware animations for your existing KDE panel** · v0.1.5 · Alpha · Plasma **6.3.6**

[![Python checks](https://img.shields.io/badge/Python-3.10%2B-blue)](pyproject.toml) [![License](https://img.shields.io/badge/License-GPL--3.0--or--later-green)](LICENSE)

[English](README.md) · [Türkçe](README.tr.md) · [Deutsch](docs/QUICKSTART.md#deutsch) · [Français](docs/QUICKSTART.md#français) · [Español](docs/QUICKSTART.md#español)

Pars Motion animates Dolphin, Konsole, System Settings (Soft Gear), task icons, Wi-Fi, audio, Bluetooth, clipboard history, the clock and an existing optional Control Station. It preserves your existing dock, launcher and Panel Colorizer. No additional widgets or dock are required.

## What's new in v0.1.5

- Open directly to the animation gallery. Each card has an independent preview, a clear On/Off control, a description and the saved or pending state.
- Search and a responsive one/two-column layout; separate Appearance and Maintenance tabs.
- Five interface languages: English, Turkish, German, French and Spanish. Choose the language in the header, without restarting. Your selection persists. System language is the default; unsupported locales fall back to English. Technical logs remain in their original language.
- A single setup/save button, disabled when there are no pending changes. Existing selections are retained; a clean installation starts with no selected animations. Select all is optional.
- One Save action includes folder color, clock font and selected animations. Color-only saves are reversible user-level transactions. Newly available, unselected modules are not installed during ordinary updates.
- No terminal, stored administrator password, or sudoers changes. Existing prepared animation changes do not require administrator authorization or a Plasma restart.

## Install / update

**Plasma 6.3.6 only.** Other versions can use the previews, but installation is blocked. On Pardus or Debian, install missing dependencies if needed:

```sh
sudo apt install python3-pyqt6 sudo fontconfig
```

Choose one installation method:

- **Debian package:** open the `.deb` in your package manager, or run `sudo apt install ./pars-motion_0.1.5_all.deb` from its directory.
- **Source ZIP:** extract, open a terminal inside `pars-motion`, and run `bash install.sh` as your normal user. The manager is installed in your user account.

Open **Pars Motion** from the application menu. The manager does not patch Plasma until you explicitly apply changes. Update using the same installation method as before; keep your backups. Close the older app before updating. An existing v0.1.4 prepared installation uses the same QML components; simply open the new UI.

## Use the app

1. **Animations:** turn on the effects you want. The preview button, signal slider and volume slider are demonstrations only; they never change system data. The clipboard icon opens with the real clipboard history popup; it does not copy anything or read clipboard content.
2. **Appearance:** select one of five folder colors or Automatic, and optionally Google Sans Regular 11 pt (if installed). All other active icons follow the KDE accent color.
3. **Set up animations / Save changes:** the first setup prepares available native modules together. A graphical authorization dialog and Plasma restart may be needed. Once modules are prepared, regular toggles and palette/font changes save without a password or restart. Settings update within approximately 2.5 seconds. Select Review to inspect the exact plan. A newly selected unprepared component, changed QML files or an explicit layout request may require additional setup.

## Maintenance (optional)

- **Restore normal tray size:** disables full-height tray scaling. It does not change animations or other panel settings; Plasma may restart, without administrator authorization.
- **Preferred tray order:** experimental configuration request (Wi-Fi, volume, Bluetooth, clipboard, then other applications). Actual ordering is controlled by Plasma; exact placement of the Pardus updater or background apps is not guaranteed. The option does not resize icons.
- **Pin System Settings:** explicit layout edit. With migration, the old separate settings widget can be removed from the target panel, while its package is kept for recovery.
- **Import previous script installation:** uses original backups from earlier PARS scripts. Keep those directories. If the original source is missing or incompatible, setup stops. See [migration guide](docs/MIGRATION.md).
- **Undo last operation:** restore the previous transaction, including animation choices and palette when included. An operation that changed panel layout may restore that saved layout, so later panel edits can be lost; a warning is shown.
- **Restore original KDE icons:** remove managed QML patches while retaining current panel layout. This may require authorization. Restore originals before upgrading Plasma or uninstalling Pars Motion.
- **Recover interrupted operation:** restore the pre-operation snapshot. Technical details are available locally.

The user-level state and backup folder is `${XDG_STATE_HOME:-$HOME/.local/state}/pars-motion`. The language choice is stored in `${XDG_CONFIG_HOME:-$HOME/.config}/pars-motion-ui.json`. Backup files, installed-file hashes and transaction journals are checked before writing. The application refuses external modifications rather than overwriting an upgraded file.

## CLI (optional)

```sh
pars-motion gui --lang tr  # auto, en, tr, de, fr, es
pars-motion status
pars-motion plan --live --features folder,wifi,sound
pars-motion apply --live --features folder,wifi,sound --palette nord
pars-motion palette auto --transaction
pars-motion normal-tray-size
pars-motion undo
pars-motion restore
```

For a transaction with panel layout changes, `undo --restore-panel` or `recover --restore-panel` explicitly permits restoring the saved entire layout. CLI diagnostics are English. See [architecture](docs/ARCHITECTURE.md), [testing](docs/TESTING.md) and [release guide](docs/RELEASE.md).

## Compatibility and safety

This is an **alpha** release, not a universal Plasma theme. System QML patches may affect other user accounts. Authorization is requested only for actual privileged file operations; passwords are never stored. The desktop session must provide the Plasma user systemd service and KDE configuration commands. Wi-Fi needs NetworkManager/nmcli. Control Station is optional and must already be installed. Google Sans is not bundled. Exact tray order and every live animation still need real-session testing.

**Validation for v0.1.5:** 60 automated headless tests passed; six Qt smoke tests were skipped because PyQt6 was unavailable in the build environment. The language catalog and placeholder coverage, draft-state logic, reversible transactions, palette undo, and source package integrity were checked. The actual GUI and KDE/QML rendering were not run in this environment. Use [the live checklist](docs/TESTING.md) before publishing as stable.

License: GPL-3.0-or-later. See [NOTICE.md](NOTICE.md) for upstream context. No official KDE or Pardus affiliation is implied.
