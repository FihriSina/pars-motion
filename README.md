# Pars Motion

**One control centre for KDE panel and pointer effects** · v0.1.16 · Alpha · Plasma **6.3.6**

[![Python checks](https://img.shields.io/badge/Python-3.10%2B-blue)](pyproject.toml) [![License](https://img.shields.io/badge/License-GPL--3.0--or--later-green)](LICENSE)

[English](README.md) · [Türkçe](README.tr.md) · [Deutsch](docs/QUICKSTART.md#deutsch) · [Français](docs/QUICKSTART.md#français) · [Español](docs/QUICKSTART.md#español)

Pars Motion animates Dolphin, Konsole, System Settings (Soft Gear), task icons, Wi-Fi, audio, Bluetooth, clipboard history, the clock and an existing optional Control Station. It preserves your existing dock, launcher and Panel Colorizer. No additional widgets or dock are required.

## v0.1.16 — Dock Wave

The existing task-icon motion is now **Dock Wave**; the saved `hover` feature ID stays compatible. In Effects, use the interactive preview or Try, then enable Dock Wave and Save & apply. The passive mouse observer follows nearby icons with a cosine falloff over three icon pitches and a 140 ms eased transition. The maximum magnification is 70% relative to the reserved idle size when space permits. Native horizontal single-row Icons-only Task Manager cells are fixed: the artwork grows upward and shifts within each cell, without moving click targets or changing panel height. Small panels reduce magnification automatically; idle icons may be slightly smaller to reserve room. Vertical, multi-row or text task managers and reduced-motion settings retain normal artwork. There is no separate dock or out-of-panel surface: the full floating macOS-style panel expansion is not reproduced. Other animation artwork and preferences remain intact.

After installing the update, run `pars-motion dock-wave on --yes` (or `~/.local/bin/pars-motion` for a user installation). This persists the selection using the existing reversible transaction system. `dock-wave off --yes` disables just this effect; `dock-wave status` reports the saved selection, not proof of rendering. Run the full strict test suite before installing. The build environment passed 129 core tests and 20,000 JavaScript geometry cases; 18 Qt GUI tests remain blocked here by missing PyQt6, and live Plasma 6.3.6 validation is outstanding.

## v0.1.15 — Prepare and execute mandatory Qt tests

Run `bash verify.sh --install-deps` from the source directory on Pardus/Debian as your regular desktop user. If the real Qt rendering/click preflight fails, the runner offers to install `python3-pyqt6` via APT, then retries and executes the full suite. `--gui-only` runs only the 17 GUI tests; `--probe-qt` checks Qt without running application tests. Set `PARS_TEST_PYTHON` to an already provisioned Python interpreter if needed.

120 core tests passed, including seven new runner tests. The 17 actual Qt GUI tests remain blocked in this build environment (no PyQt6 and inaccessible package servers). Full verification is incomplete. Tests run with temporary home/config/runtime directories, offscreen Qt, and no real desktop configuration changes. Existing UI and animation code is unchanged. Live Plasma integration is separate.

## v0.1.14 — Navigation and strict verification

A persistent sidebar separates Effects, Appearance and Maintenance. Category filtering, four clickable gear thumbnails, a responsive card grid and contextual folder/clock choices reduce clutter. A single page-aware Save & apply action and keyboard shortcuts keep panel and theme choices distinct. Existing artwork, QML and native effects are unchanged. Installed theme choices are read correctly and never replaced implicitly.

`bash verify.sh` requires the Qt runtime and fails on any skipped or failed test; `--core-only` is explicitly partial. Build validation: 113 core tests passed, 17 Qt tests blocked by missing PyQt6. Full verification is not passed. Live KDE 6.3.6 integration remains separate.

## v0.1.13 — Unified controls

All ten panel effects and both cursor effects remain available. The Settings card offers Soft Gear, Gear, Cogwheel and Settings with the approved V2 colours and fixed-centre animation. Selecting a design previews it; **Save & apply** saves the design and panel choices together, with transactional undo. Install & enable all updates older artwork even if all effects are already selected and saves the pending gear and folder palette. Cursor startup remains an explicit per-card opt-in after testing. Theme changes are separate and are never applied implicitly. Search and category navigation share a compact row, and optional update and diagnostic actions remain available.

## Panel icon update (v0.1.11)

The original V6/V7 layered Dolphin folder is restored at full size. The folder opens as its document rises when Dolphin starts, and closes when the last window exits (480/380 ms at normal motion speed). Both launcher and window states use the same custom artwork when the effect is enabled. The centered gear and enlarged Konsole and clipboard are unchanged. Use **Update icons** or `pars-motion refresh-icons --yes` to update managed artwork without changing settings. The panel briefly restarts.

## What's new in v0.1.8

- **Compact Effects screen:** mouse, application, system tray and clock sections; animated previews, search, category shortcuts and fixed bulk buttons. Long explanations are in tooltips or dialogs.
- **Fast Shake Vector 0.1.2:** reuse the tested native library, or optionally build the bundled exact C++ source and private 256 px SVG-derived Material Cursors set. Dynamic application cursor tracking is preserved. Configure sensitivity, grow/shrink/hold times and magnification in a small dialog. The original KDE Shake Cursor is disabled when needed to prevent conflicts; its previous preference is restored only if Pars Motion changed it.
- **Install & enable all / Disable all:** operate on compatible panel and native effects, without selecting themes or changing panel layout. Missing compatible native effects are built if possible. A new login may be necessary before a fresh plugin is discoverable. Native login activation remains a separate choice; an existing preference is preserved when enabling and cleared when disabling. Each operation reports partial failures.

- **Capsule Scroll – Smooth Morph:** system-wide native KWin effect with a 220 ms cursor transition, a grey capsule and turquoise direction bar. Existing installed effect binaries are reused, not replaced. Independent instant On/Off control and opt-in login activation under Effects → Mouse & cursor.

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

- **Debian package:** open the `.deb` in your package manager, or run `sudo apt install ./pars-motion_0.1.16_all.deb` from its directory.
- **Source ZIP:** extract, open a terminal inside `pars-motion`, and run `bash install.sh` as your normal user. The manager is installed in your user account.

Open **Pars Motion** from the application menu. The manager does not patch Plasma until you explicitly apply changes. Update using the same installation method as before; keep your backups. Close the older app before updating. An existing v0.1.4 prepared installation uses the same QML components; simply open the new UI.

## Use the app

1. **Animations:** turn on the effects you want. The preview button, signal slider and volume slider are demonstrations only; they never change system data. The clipboard icon opens with the real clipboard history popup; it does not copy anything or read clipboard content.
2. **Appearance:** select one of five folder colors or Automatic, and optionally Google Sans Regular 11 pt (if installed). All animation overlays follow the KDE accent or your custom Pars Motion accent.
3. **Set up animations / Save changes:** the first setup prepares available native modules together. A graphical authorization dialog and Plasma restart may be needed. Once modules are prepared, regular toggles and palette/font changes save without a password or restart. Settings update within approximately 2.5 seconds. Select Review to inspect the exact plan. A newly selected unprepared component, changed QML files or an explicit layout request may require additional setup.

## Appearance themes

The **Appearance** page discovers installed options and lets you choose each layer independently:

- **Icon theme:** Tela (KDE Store #1279924). Dolphin uses the layered folder when its effect is enabled; Konsole uses the theme icon with a cursor overlay. System Settings uses the selected one of four gear designs when enabled. Disabled effects fall back to the theme icons. No icon-theme files are modified.
- **Cursor theme:** Material Cursors (KDE Store #1346778). Capsule Scroll – Smooth Morph is now a native system-wide KWin 6.3.6 Wayland effect, controlled from Effects → Mouse & cursor. Existing installations are detected and reused. No cursor theme files are changed.
- **Window decoration:** the supplied KDE Store item #2132516. Its title could not be independently verified in the build environment, so the app preserves the exact link and lists installed Aurorae decorations after refresh.
- **Plasma style:** Ant-Dark (KDE Store #1464321).
- **Qt application style:** Darkly, when its Qt style plugin is installed.
- **GNOME/GTK:** Graphite-Blue-Light-Compact.
- **KDE color scheme:** any installed `.colors` scheme.

The user-level installer can install Tela, Tela Circle (a Graphite dependency), and Graphite GTK without sudo. Existing GTK4/libadwaita CSS and assets are backed up before Graphite creates its optional links. KDE Store items are opened in the browser/System Settings; Pars Motion does not silently install an unverified archive.

The animation accent can follow KDE automatically or use a custom HEX color and the built-in turquoise, Nord blue, sage green, ocean blue, or grey presets. The Dolphin folder palette remains independently configurable. Appearance changes are user-scoped and backed up; no Plasma Global Theme is applied, so the panel layout and pinned launchers are preserved.

## Capsule Scroll

Open Effects → Mouse & cursor → Capsule Scroll. Switch On to load the existing effect, test scrolling in applications, then optionally enable startup. Switch Off to unload it and clear the startup preference. The control is independent of the panel Save/Undo workflow. If the library is missing, the optional install action builds the bundled C++ source using `kwin-dev` matching `kwin-wayland`, `qt6-base-dev`, Qt6 Quick development headers, `extra-cmake-modules`, `libepoxy-dev`, CMake and a C++ compiler. It writes only a user plugin and a Plasma environment script, refuses to overwrite existing installations, and may require logging out and back in before KWin discovers it. No automatic activation on app update. Disable the effect before a KWin upgrade or removal of the manager.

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
pars-motion capsule status
pars-motion capsule on
pars-motion capsule off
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

**Validation for v0.1.15:** see docs/TESTING.md and the packaged release test log. Real KWin rendering and PyQt6 GUI execution still require a compatible desktop.

License: GPL-3.0-or-later. See [NOTICE.md](NOTICE.md) for upstream context. No official KDE or Pardus affiliation is implied.
