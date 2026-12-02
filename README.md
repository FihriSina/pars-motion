# Pars Motion

<img src="assets/pars-motion.svg" alt="Pars Motion logo" width="96" align="right" />

**State-aware animations for your existing KDE Plasma panel.**

`v0.1.4` · Experimental preview · Plasma 6.3.6 · Linux

[ Türkçe kullanım kılavuzu ](README.tr.md) · [Architecture](docs/ARCHITECTURE.md) · [Testing checklist](docs/TESTING.md) · [Credits](NOTICE.md)

Pars Motion is a Qt6 desktop application that manages the custom panel animations developed on Pardus/KDE Plasma 6.3.6. It retains the existing task manager and system tray rather than adding another dock or a separate launcher. Each component can be enabled independently, reviewed before installation, and restored from a verified backup.

> **Experimental software:** the individual earlier scripts were exercised on a Pardus Plasma 6.3.6 desktop, but this consolidated release has not yet been tested in a live KDE session. Automated tests use synthetic source fixtures and a simulated filesystem. System QML edits can affect all accounts on the machine. Use a test account/VM first, keep a terminal available, and restore the originals before upgrading Plasma.

## Features

| Component | Animation |
|---|---|
| Dolphin | Layered folder cover and document, animated on open/close |
| Konsole | Sliding, accent-colored cursor and subtle movement; native icon retained |
| System Settings | Soft Gear: rounded metallic gear with rotation and accent-color transition |
| Task manager | Optional 10% hover enlargement, subtle lift and press response |
| Control Station | Animated switches for an existing compatible KDE Control Station widget |
| Wi-Fi | Four levels, read from the active NetworkManager connection; stock icon for unsupported network states |
| Volume | Three waves driven by the default output volume, with mute transition |
| Bluetooth | Connected/disconnected color and indicator transition |
| Clipboard | Document layers spread as the history popup opens and fold as it closes; no clipboard content is read or copied by the animation |
| Digital clock | Rolling changed digits in a horizontal `H:mm` / `HH:mm` clock; optional Google Sans Regular 11 pt if installed |

Dolphin supports five palettes: **Turquoise** `#00BFAE`, **Nord Blue** `#81A1C1`, **Sage Green** `#A3BE8C`, **Ocean Blue** `#38A9DB`, **Soft Grey** `#9CA3AF`. Automatic mode classifies the KDE accent by HSV. Other active artwork follows the actual system accent. No changes are made to Andromeda Launcher, Panel Colorizer, window effects or GTK themes.

## Requirements

- KDE Plasma **6.3.6**, with the standard system applet paths under `/usr/share/plasma/plasmoids` and `plasma-plasmashell.service` available in the user systemd session.
- Python 3.10+, PyQt6 for the GUI, sudo for first-time system file preparation.
- `sudo`, `kreadconfig6`, `kwriteconfig6`; NetworkManager's `nmcli` for Wi-Fi; Fontconfig for detecting Google Sans.
- The relevant KDE applet must already be installed and used in your panel/tray. Control Station is optional and only compatible with the recognized Plasma 6 compact representation. Its custom-image preference is preserved.
- Other versions and locally overridden applets are deliberately refused. A version number alone is insufficient: source anchors are checked too.

## Install the manager

On Pardus / Debian-family systems, install dependencies if needed (package names can vary):

```bash
sudo apt install python3-pyqt6 fontconfig sudo
```

Download and extract the source ZIP from Releases, or clone this repository. Open a terminal in the extracted project directory:

```bash
bash install.sh
```

Open **Pars Motion** in the application menu. Alternatively:

```bash
~/.local/bin/pars-motion gui
```

The installer only copies the manager to your user account. It does not modify Plasma. The optional Debian package installs the manager system-wide instead; choose **one** installation method. If a `.deb` release is supplied, open it with your package manager or run `sudo apt install ./pars-motion_0.1.4_all.deb` in its directory. Neither method activates animations until you apply them in the GUI.

## v0.1.4: update and fix oversized tray icons

Install the newer package over the old one, reopen Pars Motion, and choose **System tray > Restore normal tray size** if the previous release enlarged the icons. This changes only KDE's full-height tray scaling and restarts Plasma, without sudo. It is separate from Apply and from experimental ordering.

Select your animations and Apply once to prepare the compatible native modules (optional Control Station is prepared only when selected). A graphical password request can appear for the initial setup, updating the QML, or fully restoring original system files. Prepared modules can subsequently be enabled or disabled by per-user preferences (about 2.5 seconds to refresh); no terminal, password or Plasma restart is needed. Sudo's security policy is not changed. No permanent passwordless sudo rule is installed. Full restoration still requires administrator authorization. Undo restores the prior preferences or files. The system QML edits can affect other users; test on a non-production Plasma 6.3.6 session first.

## Quick start — redesigned interface in v0.1.3

The Turkish/English desktop manager has five sections, with a persistent **Apply changes** button:

| Section | What you can do |
|---|---|
| Overview | See the counts of available, installed and selected animations, and the three-step guide. |
| App icons | Enable Dolphin, Konsole, Soft Gear, task icon motion and optional Control Station. Try each animation separately. |
| System tray | Try Wi-Fi and volume with demo sliders, or preview Bluetooth and clipboard independently. The demo does not change your real system. |
| Colors & clock | Select any of the five folder palettes or automatic accent mapping. Preview and save just the color. Enable rolling clock digits and optional Google Sans. |
| Backup & help | Migrate earlier scripts, undo the last operation, restore original QML, recover a failed operation, open backups and inspect technical information. |

1. Select the features you want. Available features are suggested on the first launch; a selection is **not** an installation. On later launches the managed selection is retained, even if empty.
2. Use the individual preview buttons or sliders. They are illustrative and safe to try on an unsupported Plasma version.
3. Use **Review changes**. The summary lists features to enable, remove or keep/update. Technical file details are separate.
4. Select **Apply changes**, confirm. On first-time system-file preparation a graphical administrator password dialog may appear. Routine toggles on prepared modules do not need sudo or a Plasma restart. The result appears inside the application.
5. To update a previous manager release, keep your existing selection and apply again. Deselecting a managed feature and applying restores that component's original QML.

Automatic System Settings pinning and the experimental tray layout are optional. The tray option requests visibility for known core entries in a preferred configuration (Wi-Fi, volume, Bluetooth, clipboard); the KDE model may still sort them by its own rules. It cannot guarantee the final visual order or the position of Pardus Updater and other background apps. These layout changes are off by default, except pinning may be suggested when a legacy installation is detected. The existing panel stays intact unless you explicitly choose a layout change. Icon sizes are not modified by ordering. Use System tray > Restore normal tray size to undo prior full-height scaling.

Clipboard motion now follows `main.expanded` in the existing Plasma clipboard applet. Opening the history popup does not copy anything. No new widgets are added and the launcher and Panel Colorizer are not modified.

### Earlier PARS scripts

If the earlier V2–V7/Soft Gear/Dynamic Tray scripts were used, select **Migrate earlier PARS scripts**. The manager recognizes their markers and searches the known backup directory patterns (`KDE-Dock-Fix-*`, `KDE-DynamicTray-Yedek-*`, `KDE-Animasyon-Yedek-*`) for clean source files. It refuses migration if a required baseline is missing. Unselected legacy components are left alone. If the old standalone Animated System Settings widget is present in the selected panel, migration + automatic pinning removes its panel entry, keeping the package files and the previous layout backup for recovery. The new gear must be observed in the journal before the transaction is committed. In a hidden panel this may require pinning manually instead.

See [migration and recovery](docs/MIGRATION.md). Do not delete your old backup directories until migration has been verified.

## Command-line interface

```bash
pars-motion status
pars-motion status --json
pars-motion plan --features folder,terminal,settings,hover,wifi,sound,bluetooth,clipboard,clock
pars-motion apply --features folder,terminal,settings,hover,wifi,sound,bluetooth,clipboard,clock --pin-settings
pars-motion palette nord
pars-motion palette auto
pars-motion restore
```

Use `--migrate-legacy` on `plan` and `apply` if appropriate. Add `control` only when the compatible third-party applet is present. Use `--no-google` to retain the current clock font. Run `pars-motion --help` for all options. From the source directory, replace `pars-motion` with `python3 -m pars_motion`.

## Safety and recovery

- No network services, telemetry, background daemon, or clipboard-content access. QML reads local KDE state and uses local configuration commands. Wi-Fi status uses `nmcli ... --rescan no`, not an active scan.
- The GUI never runs as root. Only the fixed, allowlisted system QML targets are written through `sudo` after graphical askpass authorization (or in a terminal for CLI use). All file changes are staged, hashed and backed up before use; user-level configuration changes are written without root.
- If a file has changed since the previous installation (e.g. a package upgrade), the manager refuses to overwrite it. Restore **before** upgrading KDE. Do not restore an old QML backup over a newer Plasma version.
- **Restore original icons** restores managed QML files, leaving your current layout and pinned apps intact. Backups remain under `${XDG_STATE_HOME:-$HOME/.local/state}/pars-motion`.
- `pars-motion undo` undoes the most recent successful transaction, including a migration back to the earlier files. If the transaction also changed the panel layout, `--restore-panel` explicitly permits restoring the saved complete layout; this can discard later panel changes.
- If a transaction is interrupted, run `pars-motion recover` (or the GUI's **Recover interrupted operation** action). `recover --restore-panel` explicitly permits the previous layout to be restored. After checking recovery, `systemctl --user start plasma-plasmashell.service` can restart a stopped shell.
- Startup checks catch some fatal QML errors; they cannot prove that every applet is visible or every animation is correct. See the testing checklist.

## Uninstall

First use **Restore original icons** (or `pars-motion restore`). Then run `bash uninstall.sh` from the extracted source folder. For a Debian-package installation, uninstall using your package manager after restoring. Removing the manager does not itself restore system QML. User preferences and backups are intentionally retained.

## Development and releases

```bash
python3 -m unittest discover -s tests -v
python3 -m pars_motion --version
python3 -m pars_motion gui --lang en
```

Use `bash build-deb.sh` to produce an architecture-independent Debian package of the manager. Set `PARS_MAINTAINER` to your public project maintainer name and email before publishing. The source archive and package contain no personal machine configuration or font files. See [release checklist](docs/RELEASE.md) and [license](LICENSE).

This is an independent GPL-3.0-or-later project; it is not affiliated with KDE or Pardus. See [NOTICE](NOTICE.md) for upstream components and licenses.

### v0.1.3 changes

- Five-page settings interface, per-feature previews, clear installed/selected status, staged-change summary, localized error guidance, and accessible controls.
- In-app undo and recovery, and result reporting from the terminal while its output remains open.
- Clipboard popup open/close animation, independent of copying or history mutation.
- Preserve the user's current panel configuration by rereading it after the shell stops. Preferred tray layout remains experimental and opt-in.
- Build verification: 46 headless tests passed; 3 optional Qt smoke tests were skipped because PyQt6 was unavailable. A live KDE test is still required.
