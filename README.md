# Pars Motion

<img src="assets/pars-motion.svg" alt="Pars Motion logo" width="96" align="right" />

**State-aware animations for your existing KDE Plasma panel.**

`v0.1.2` · Experimental preview · Plasma 6.3.6 · Linux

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
| Clipboard | Short confirmation when KDE's clipboard history model changes; no clipboard data read or saved |
| Digital clock | Rolling changed digits in a horizontal `H:mm` / `HH:mm` clock; optional Google Sans Regular 11 pt if installed |

Dolphin supports five palettes: **Turquoise** `#00BFAE`, **Nord Blue** `#81A1C1`, **Sage Green** `#A3BE8C`, **Ocean Blue** `#38A9DB`, **Soft Grey** `#9CA3AF`. Automatic mode classifies the KDE accent by HSV. Other active artwork follows the actual system accent. No changes are made to Andromeda Launcher, Panel Colorizer, window effects or GTK themes.

## Requirements

- KDE Plasma **6.3.6**, with the standard system applet paths under `/usr/share/plasma/plasmoids` and `plasma-plasmashell.service` available in the user systemd session.
- Python 3.10+, PyQt6 for the GUI, Konsole for interactive administrator authorization.
- `sudo`, `kreadconfig6`, `kwriteconfig6`; NetworkManager's `nmcli` for Wi-Fi; Fontconfig for detecting Google Sans.
- The relevant KDE applet must already be installed and used in your panel/tray. Control Station is optional and only compatible with the recognized Plasma 6 compact representation. Its custom-image preference is preserved.
- Other versions and locally overridden applets are deliberately refused. A version number alone is insufficient: source anchors are checked too.

## Install the manager

On Pardus / Debian-family systems, install dependencies if needed (package names can vary):

```bash
sudo apt install python3-pyqt6 konsole fontconfig
```

Download and extract the source ZIP from Releases, or clone this repository. Open a terminal in the extracted project directory:

```bash
bash install.sh
```

Open **Pars Motion** in the application menu. Alternatively:

```bash
~/.local/bin/pars-motion gui
```

The installer only copies the manager to your user account. It does not modify Plasma. The optional Debian package installs the manager system-wide instead; choose **one** installation method. If a `.deb` release is supplied, open it with your package manager or run `sudo apt install ./pars-motion_0.1.2_all.deb` in its directory. Neither method activates animations until you apply them in the GUI.

## Apply animations

1. Check the desired animations. Unavailable components are disabled.
2. Select the folder palette and optional clock font. Use **Save color only** to change an already-managed folder without restarting Plasma.
3. Use **Review changes** to inspect the exact file operations. This is a read-only dry run.
4. Keep **Automatically pin System Settings** enabled if you have a single identifiable task manager. It preserves all other launchers. On ambiguous multi-panel layouts, disable this option and pin the app manually.
5. Select **Apply animations**. Confirm the operation, enter your sudo password in the Konsole window and review the output. Plasma restarts once. Close the result terminal to refresh the manager.
6. To change the feature selection later, deselect unwanted items and apply again; managed files for disabled components are restored.

No new desktop widgets are added. Existing hidden tray applets remain hidden until Plasma's normal settings make them visible. The preview is illustrative, not a live view of your actual panel.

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
- The GUI never runs as root. Only the fixed, allowlisted system QML targets are written through `sudo` in a terminal. All file changes are staged, hashed and backed up before use; user-level configuration changes are written without root.
- If a file has changed since the previous installation (e.g. a package upgrade), the manager refuses to overwrite it. Restore **before** upgrading KDE. Do not restore an old QML backup over a newer Plasma version.
- **Restore originals** restores managed QML files, leaving your current layout and pinned apps intact. Backups remain under `${XDG_STATE_HOME:-$HOME/.local/state}/pars-motion`.
- `pars-motion undo` undoes the most recent successful transaction, including a migration back to the earlier files. If the transaction also changed the panel layout, `--restore-panel` explicitly permits restoring the saved complete layout; this can discard later panel changes.
- If a transaction is interrupted, run `pars-motion recover` (or the GUI's **Recover** button). `recover --restore-panel` explicitly permits the previous layout to be restored. After checking recovery, `systemctl --user start plasma-plasmashell.service` can restart a stopped shell.
- Startup checks catch some fatal QML errors; they cannot prove that every applet is visible or every animation is correct. See the testing checklist.

## Uninstall

First use **Restore originals** (or `pars-motion restore`). Then run `bash uninstall.sh` from the extracted source folder. For a Debian-package installation, uninstall using your package manager after restoring. Removing the manager does not itself restore system QML. User preferences and backups are intentionally retained.

## Development and releases

```bash
python3 -m unittest discover -s tests -v
python3 -m pars_motion --version
python3 -m pars_motion gui --lang en
```

Use `bash build-deb.sh` to produce an architecture-independent Debian package of the manager. Set `PARS_MAINTAINER` to your public project maintainer name and email before publishing. The source archive and package contain no personal machine configuration or font files. See [release checklist](docs/RELEASE.md) and [license](LICENSE).

This is an independent GPL-3.0-or-later project; it is not affiliated with KDE or Pardus. See [NOTICE](NOTICE.md) for upstream components and licenses.

### v0.1.2 clipboard update

Top-row clipboard history insertions, moves and updates animate the two sheets toward the centre and draw a confirmation check in the accent color. No clipboard content is read by the animation. The tray icon must be visible; identical copies that do not generate a history event may not animate. After upgrading the manager, reapply the existing feature selection.
