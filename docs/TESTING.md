## v0.1.116 selectable window-layout modes

- Verify the Window Layout page offers Session-based (recommended) and Persistent application rules, with Session-based selected by default.
- Verify `window-layout save --mode session` creates only the phase-2 autostart and no new per-app Remember rules.
- Verify `window-layout save --mode rules` creates KWin Remember rules and no Pars Motion session autostart.
- Verify switching from rules to session removes only Pars Motion-owned rules and preserves user KWin rules. Verify switching from session to rules removes only the owned autostart entry.
- Verify `window-layout restore` reverses either mode and preserves external edits.
- Verify `restore-session` does nothing when the active mode is `rules`.
- Verify Flameshot/Spectacle are excluded from capture.
- On target Plasma 6.3.6 Wayland, test Session mode across a real logout/login after KDE restores the previous session. Then manually launch Dolphin and confirm it is not moved. Separately test Rules mode by opening a matching app and confirm it uses the saved geometry each time.
- Session mode captures when the user clicks Save; after changing the desktop arrangement, save again before the next login.

## v0.1.115 window-layout session restore

- Verify `window-layout save` creates the snapshot and `~/.config/autostart/pars-motion-window-layout.desktop` with `X-KDE-autostart-phase=2`.
- Verify saving creates no new `[KWin]` per-app Remember rules and does not alter unrelated KWin rules.
- Verify the restore script uses `frameGeometry = {x,y,width,height}` and never `Qt.rect()`.
- Verify `restore-session` applies once per XDG session and skips a second call in the same session.
- Verify `restore` removes only the Pars Motion autostart entry and managed legacy rules.
- On target KDE Wayland, log out/reboot with KDE's normal “restore previous session” setting. Confirm apps reopen first, then geometry/desktops are corrected once. Manually open Dolphin after login and verify it opens at its own normal position, not the saved one.
- Test with Flameshot closed/open; it must not enter the saved layout.

## v0.1.114 window-layout tests

- Unit tests cover KWin window capture filtering, desktop-ID rule generation, existing rule preservation, repeated saves, reversible restore and external-edit preservation.
- On the target Plasma 6.3.6 Wayland session, capture a layout with unique application classes, run `pars-motion window-layout save`, then `status`.
- Close/reopen one saved app only after saving its work; verify it opens on the saved virtual desktop and at the saved position/size. Do not reboot until this test succeeds.
- `apply` moves only currently open matching windows. `restore` removes only Pars Motion's rules.
- The feature does not launch apps; KDE session restore remains responsible for reopening them.

## v0.1.113 lock-screen wallpaper synchronization

- Run `python3 -m pytest -q tests/test_lockscreen.py tests/test_customization.py tests/test_i18n.py`.
- Verify all nine `assets/background.jpg` files match `sddm_bundle/payload.json` before synchronization.
- Verify only `[Greeter] WallpaperPlugin` and `[Greeter][Wallpaper][org.kde.image][General] Image/PreviewImage` change.
- Verify `[Daemon] Autolock`, `Timeout`, `LockGrace`, `LockOnResume`, and all other unrelated config values remain unchanged.
- Verify first-sync backup, theme switching, restore, and externally edited values.
- Verify SDDM activation failure does not trigger lock-screen synchronization; successful activation does.
- On a target Plasma 6.3.6 Wayland session, run `pars-motion lockscreen-theme sync` and inspect the next lock screen. Do not type the password in a test-only greeter.

## v0.1.112 terminal wallpaper checks

- Verify that only `pars-motion` and `pars-motion-secure` contain `terminal-background.png`, at 1024×768 and 1920×1080.
- Verify `background.png` remains unchanged and is still the normal menu wallpaper.
- In `preview.cfg` and the QEMU ISO, the two reference themes must load `terminal-background.png`; the other ten themes must continue loading `background.png`.
- The managed live helper must emit the terminal-only image command only for the two reference profiles.
- Test both reference themes in QEMU: inspect the normal menu, then press `c` and `e`; the header and footer wallpaper lettering must be absent from both terminal views.
- No host reboot or persistent GRUB change is needed for this QEMU test.

## v0.1.111 GRUB terminal wallpaper regression

- QEMU config must load `gfxmenu` and the selected theme's `background.png` into `gfxterm` before `set theme`.
- `c` should show the theme background plus its existing `terminal-box` nine-slice and palette.
- `e` should show the theme background and readable terminal text colors. Do not expect the native GRUB editor to render gfxmenu widgets.
- Test the affected themes first, then run `all standard` if those pass. QEMU uses a disposable ISO and NVRAM copy; it does not reboot or write to host GRUB/EFI.

## v0.1.45 Dock Wave

Run `node tests/check_wave_geometry.js` for 30,000 exact comparisons against v0.1.44 and `node tests/check_panel_wave.js` for stationary, motion, topology, capture and fallback behavior. `bash verify.sh --panel-qml` remains the mandatory target preflight. Compare real hover-to-first-frame latency and Plasma CPU/GPU load on the same screen, power profile and panel configuration; simulated JS timing is not FPS. New journal readiness markers are panel v11 and task v9.

## v0.1.37 customization checks

`verify.py --core-only`: color isolation, migration compatibility, SDDM payload hashes, staged install, theme selection, recovery, drift refusal and rollback on failure. `node tests/check_panel_wave.js`: native and full-height tray paths; existing frame watchdog and native-click coordination. `node tests/check_wave_click.js` and `node tests/check_bridge.js`: transition and geometry checks. `verify.sh --install-deps --panel-qml`: target Qt GUI and panel QML checks, without reboot; new SDDM installation separately runs eight isolated greeter tests. Simulation is not proof of live Wayland rendering or measured memory savings.

## v0.1.36 sound tests

Run `python verify.py --core-only` for backend tests. Run full `bash verify.sh --install-deps --panel-qml` on the target Plasma system. The test report separates file decoding, mocked config writes, and real GUI/playback.

## v0.1.35 adaptive Dock Wave checks

Run `bash verify.sh --install-deps --panel-qml` on the target KDE system before applying. Run `node tests/check_panel_wave.js` for the serial readback, stale callback, refresh budget, fallback, launcher endpoint and rebuild-loop regressions. Compare battery versus AC with the same power profile, testing moving and stationary pointer, all task/tray entries, fixed/follow shadow, launcher opening and closing, and responsiveness after a fallback. Watch for `PARS_MOTION_PANEL_WAVE_PERFORMANCE_ENGINE`, `PERFORMANCE` and `FALLBACK` diagnostics. These simulated checks do not certify actual GPU performance.

## v0.1.34 Launcher Motion viewport regression

- [ ] With Anadolu Ufku selected, confirm the entire sun and both mountain layers are visible inside the launcher icon.
- [ ] Repeat with Pars Paw, Pars Iris, Pars Pixel and one geometric design; none should be clipped at any edge.
- [ ] Test 100%, 125%, 150% and 200% display scaling. Canvas logical size must match the visible QML item; ShaderEffectSource capture remains DPR-aware.
- [ ] Open/close the launcher repeatedly while hovering; Dock Wave magnification, system tray transforms, fixed marker and native click target remain intact.

# Test status and live validation checklist

Current v0.1.34 build: see the release-specific verification report. The 0.1.34 regression covers the full logical Launcher Motion Canvas viewport and Anadolu Ufku geometry. The build also executed the actual QML JavaScript geometry functions for 20,000 seeded cases against the Python reference, all within bounds. **18 mandatory GUI tests could not run** in the build environment (no PyQt6). Full verification returns exit status 2; do not report a full pass. The target user previously passed all 137 tests of v0.1.15; that does not certify this release. Live KDE/KWin tests remain separate.

Run from the extracted source directory as the ordinary desktop user:

```bash
bash verify.sh --install-deps
```

This performs a genuine Qt offscreen rendering/click preflight. If it fails, explicit `--install-deps` allows APT to install `python3-pyqt6` with administrator approval and retry. `bash verify.sh --install-deps --gui-only` runs the 18 GUI tests only; `bash verify.sh --probe-qt` tests just the Qt runtime. `--core-only` explicitly limits verification to the 129 non-GUI tests. These partial modes never report a full application pass. `PARS_TEST_PYTHON` can select an already prepared interpreter; automatic APT installation requires system Python.

The runner uses isolated temporary home/config/cache/state/runtime paths, simulated desktop objects and offscreen Fusion Qt. It fails on missing Qt, insufficient test discovery, incomplete execution, errors, failures, skipped tests and expected failures. It never applies live desktop patches. System Qt installation is the only opt-in privileged operation. The full CI suite provisions PyQt6 separately.

Coverage includes source anchor matching, duplicate/missing anchors, click/wheel preservation at the source level, optional font fallback, panel pinning and legacy removal, dry-run purity, applying/restoring all modules, reapplying a subset, migration backups, SHA-256 drift protection, symlink/target allowlist, rollback on an injected write error, undo, clipboard popup-state source wiring, and upgrading a clipboard component without changing the other selected features.

## GRUB v0.1.110 visual regression checks

- `python3 -m pytest -q tests/test_grub_native.py tests/test_grub_preview.py tests/test_grub_keyboard.py tests/test_grub_gallery.py tests/test_i18n.py`
- `bash -n pars-grub-vm-test.sh`
- Run the disposable VM for a selected theme: `bash pars-grub-vm-test.sh pars-motion standard`; repeat with `pars-motion-secure`, `azure-modern`, or another profile. `all` runs all twelve profiles sequentially.
- In each VM, inspect the main menu, then `c` and `e`. The terminal should retain the selected theme's background and centered glass terminal frame; text should remain crisp and readable.
- QEMU uses a temporary ISO and temporary UEFI variables only. It does not reboot the host or write to the host's EFI/GRUB configuration.
- The source-resolution regression test verifies that the reference-theme header and footer pixels outside the masked menu panel are unchanged by inpainting.

## Before public stable release — real KDE 6.3.6 test account/VM

- [ ] All three GUI sections open in Turkish and English, including native light and dark themes, 100% and fractional display scaling. Verify selection/status labels, previews, in-app completion reporting without opening a terminal, and backup buttons.
- [ ] Optional preferred tray configuration: inspect final visibility and order on the actual Plasma model. It does not guarantee a visual order.
- [ ] Dry run lists only selected components and writes nothing. Test fresh and earlier manual installations separately.
- [ ] Apply a subset, then all available modules; graphical sudo prompt and panel restart succeed.
- [ ] Verify Dolphin, Konsole, Soft Gear on first open, last close, minimize, multiple windows and rapid open/close. No duplicate System Settings icon.
- [ ] Confirm custom task manager hover behavior; click, drag, tooltips and native context menu still work.
- [ ] Test Control Station popup and custom icon preference; skip if not installed.
- [ ] Wi-Fi signal steps, disconnected/airplane/VPN/Ethernet fallback; no new scans. Test audio at 0, 1, 34, 35, 68, 69, 100% and above 100%, mute and wheel/secondary click.
- [ ] Bluetooth enabled/disabled/connected/disconnected; native tray interaction works.
- [ ] Clipboard history popup open/close, rapid popup toggles, item selection and normal clipboard behavior, hidden/visible tray states, and reduced-motion settings. No copy action is triggered by opening, and no clipboard content is read by the animation.
- [ ] Clock minute rollover, 23:59 -> 00:00, date display, horizontal vs vertical, seconds/12-hour fallback; Google Sans 11 pt if available.
- [ ] Five palette presets, HSV auto ranges, KDE accent and global reduced-motion settings.
- [ ] Panel Colorizer and the existing application launcher unaffected.
- [ ] Restore originals, undo, and failure recovery. Verify checksums and current panel layout. Simulate unsupported version and external file edits.
- [ ] Debian package and user-level installer launch correctly; restore before removing.

Useful local logs (redact paths, usernames and other private information before posting):

```bash
journalctl --user -u plasma-plasmashell.service -n 160 --no-pager | grep -E 'PARS_MOTION|ParsMotion|QML|Error'
pars-motion status --json
```

Absence of fatal errors or presence of a READY marker alone does not prove correct visual behavior.

## Live preferences and authorization (v0.1.4)

- [ ] Install the new manager over a prior managed v0.1.3 installation. Apply once: only a graphical password dialog may appear; no Konsole window. Cancel it and verify no files change.
- [ ] Disable/re-enable each prepared module independently, including all disabled at once. Native icon fallback works; no privileged commands or shell restart; changes appear within a few seconds.
- [ ] Turn Google Sans on/off and verify actual font and digit rolling. Change folder palette.
- [ ] Use Restore normal tray size after previous full-height scaling; ensure order, visibility, pinned apps, task height, other settings and active animation choices remain.
- [ ] Undo a preference-only change (no restart), undo the explicit size repair, and restore originals. Verify no unexpected authorization after cancellation.

## v0.1.6 appearance manager checklist

- [ ] Scan and select installed icon, cursor, Aurorae decoration, Plasma style, Qt style and GTK theme choices.
- [ ] Open KDE Store links for Material Cursors, user-selected decoration #2132516 and Ant-Dark Plasma Style #1464321; install them through KDE Store and refresh the list.
- [ ] Install Tela, Tela Circle and Graphite GTK to user directories only; verify pre-existing GTK4/libadwaita CSS/assets are backed up and can be restored.
- [ ] Apply Tela icons and confirm Dolphin/Konsole retain theme artwork, while the centered gear is visible only with Soft Gear enabled.
- [ ] Apply Darkly only when the Qt style plugin is installed; verify existing applications may need restart.
- [ ] Apply Graphite-Blue-Light-Compact to GTK3/GTK4 settings and verify libadwaita apps after optional link.
- [ ] Change custom accent and KDE color scheme; verify all animation overlays update while the folder palette can remain independently fixed.
- [ ] On a real KWin 6.3.6 Wayland desktop with Smooth Morph already installed, open Appearance, verify the actual loaded state, toggle Off/On without restarting Plasma, test scroll in multiple applications, opt in to login activation, then turn Off and confirm both runtime and startup are disabled. Check missing/unsupported and optional fresh compile paths.
- [ ] Verify Pars Motion app icon appears in the application menu/task manager; if previously pinned, unpin/re-pin after cache refresh.

## v0.1.5 interface checklist

- Test opening the gallery in all five languages and at both 720px and wide window sizes; no clipped titles or controls.
- Change language while selections and color are unsaved; verify choices and active tab persist. Close/reopen to verify the saved language.
- Select a prepared toggle; Save must not show a password dialog, terminal, or restart the panel. Verify the saved state changes within a few seconds.
- Save a color only; Undo should restore the previous color without touching QML files or restarting Plasma.
- Select a missing optional component; installation must not be allowed. Search, filter, and clear selection without changing the actual panel until Save.
- Test Cancel in the graphical authorization dialog and verify the user preferences and backups remain intact.

## 0.1.8 integration checklist

- Update an existing 0.1.7 app without replacing the installed `capsulescroll.so` or `parsfastshake.so`.
- Both native cards reflect actual D-Bus state on first launch; startup checkboxes reflect kwinrc.
- Switch both effects on; scroll while the pointer is magnified; verify one cursor, live shape tracking, and return to normal.
- Change Fast Shake settings and verify only that effect is reconfigured. Confirm the approved Vector artwork is unchanged.
- Use Install & enable all, then Disable all. Verify available panel effects and both native states; check that the panel layout and selected themes remain unchanged. If a fresh plugin is not discovered, log in again and retry.
- Test category navigation, search and keyboard focus at 720×520 and 1110×810 in all five languages.
- New native plugins remain disabled at login until the user explicitly enables startup.

## 0.1.9 icon refinement

- [x] 96 headless tests passed; 9 optional PyQt6 tests skipped. Geometry, targeted update, rollback and external-file drift checks passed.
- [ ] Verify gear concentricity and rotation, Konsole alignment and clipboard size on a live Plasma 6.3.6 panel.
- [ ] Verify the conditional icon update shortcut and that other cursor effects stay loaded.

## 0.1.10 Dolphin hotfix

- 97 headless tests passed; 9 optional GUI tests skipped. Static regression checks verify the direct icon layout and Dolphin theme fallback.
- Live verification: ensure the Dolphin icon remains visible with the folder effect enabled and disabled; open/close Dolphin and check its animation. Confirm gear, Konsole and clipboard geometry, and both native cursor effects.

## 0.1.11 layered Dolphin restoration

- The full-size layered folder artwork is identical to the original 0.1.0 QML. The existing task model tracks Dolphin startup, window and group state; the 480/380 ms transition and palette are retained.
- Automated regression tests cover loader geometry, original icon visibility, palette and timing bindings, transactional folder-art updates and undo, plus existing behavior.
- [ ] Real Plasma 6.3.6: confirm closed pinned folder and running folder have the same custom base, document rises and retracts, no corner badge or question mark while the effect is enabled, and rapid reopening works.
- [ ] Confirm disabled folder effect returns to theme art; test other icons and cursor effects.

## 0.1.12 selectable Settings artwork

- Pure Python and simulated managed-file tests: 112 discovered, 102 passed, 10 optional GUI tests skipped (PyQt6 absent). Added persistent style reload, invalid/symlinked preference protection, and managed refresh coverage.
- Browser Canvas comparison: the three new QML drawing functions were evaluated as JavaScript using Chromium Canvas, compared with the bundled V2 preview art and checked at six angles per design. No clipping, centre drift or meaningful filled-area change was found. This is not a Qt/QML runtime test.
- Live KDE Plasma 6.3.6 Wayland rendering and the PyQt6 settings selector require validation on the target desktop.

## 0.1.13 unified workflow

- 121 tests discovered: 110 passed, 11 optional PyQt6 smoke tests skipped (runtime absent). New tests cover saving and undoing a gear preference, combined gear/palette/effect transactions, drift refusal, preference failure recovery, pending UI state, and bulk artwork refresh.
- QML, gear artwork, Capsule Scroll and Fast Shake native source are unchanged from 0.1.12; verified by directory comparison.
- [ ] Real desktop: check the compact gallery at minimum and wide sizes in all five languages, select each gear and preview, save multiple changes together, and reopen the app after login. Check actual rendered panel animations and graphical authorization.
- [ ] Verify bulk enable after upgrading from older artwork, and per-card cursor startup opt-ins after testing.

## 0.1.14 GUI acceptance

- [ ] Run all 147 automated tests with PyQt6 and no skipped tests.
- [ ] On the target desktop, inspect the three pages at narrow and wide sizes, dark/light palette and fractional DPI.
- [ ] Test category and search, four clickable gear designs, folder colour and clock font, and the shared save action.
- [ ] Ensure pending effect choices survive appearance navigation, and vice versa; confirm no unrequested appearance changes.
- [ ] Verify the unchanged native and QML effects on actual Plasma 6.3.6 Wayland after restart/login.


## v0.1.17 Dock Wave live validation

- [ ] Run `bash verify.sh --install-deps` (149 tests; zero skips).
- [ ] Upgrade v0.1.16 using the same installation method. Run `pars-motion dock-wave on --yes`; verify existing folder and gear artwork preferences, other effects, pinned apps and panel configuration remain intact.
- [ ] Test single horizontal icon-only panel: slow/fast pointer movement, first/last icon, click/drag/context menu, tooltips, group popups, leaving the panel and rapid re-entry. Confirm no QML warnings and no wrong click targets.
- [ ] Verify smaller panel height and 100%/fractional display scale; idle icons must retain their previous size. Hover should enlarge the artwork beyond the panel, preserve proportions and keep the native panel height. Verify no duplicate or misplaced surface. Check artwork of Dolphin, Konsole and all four gears, with and without Dock Wave.
- [ ] Test top panel, vertical/multi-row and global reduced-motion settings; normal artwork should remain in unsupported configurations. Verify icon state after logout/login.
- [ ] Verify click-through outside the panel, no focus stealing or wrong activation, and inspect `journalctl --user -u plasma-plasmashell.service -b --no-pager | grep -E "PARS_MOTION|ParsMotion"`. Turn Dock Wave off and on without touching other features; undo the last transaction and check existing settings remain intact.

## v0.1.18 continuous activation validation

- Run all 154 automated tests using `bash verify.sh --install-deps` with zero skips. The separate developer simulation `node tests/check_wave_click.js` exercises the extracted QML JavaScript (not a Qt runtime test).
- Hover a closed Dolphin, Konsole and System Settings launcher, press and release without moving the mouse. Verify size and overflow position do not reset and custom art begins on the enlarged icon.
- Test a slow or unsuccessful launch, a canceled click, quick pointer departure, a native startup-to-window delegate replacement, and other applications with loading indicators. Check native fallback, dragging, right click and group popups.
- Apply the update using both CLI and GUI Update icons, confirm preferences and panel layout unchanged, and test transaction undo.

## v0.1.19 stable artwork handoff

- Run `bash verify.sh --install-deps` (157 tests; zero skips). Run `node tests/check_wave_click.js` when Node is available: exercises the actual extracted QML JavaScript with simulated native delegates, not a real compositor.
- Check repeated cold starts of Dolphin, Konsole, Settings and ordinary pinned apps with the pointer held in place. Verify no one-frame idle-size icon, duplicate icon, neighbour jump or loading indicator on the native layer.
- Check rapid pointer movement, cancellation, genuine pointer departure, grouped tasks, identical app identities, drag, right-click, top panel, multiple rows and external surface loss.
- If the problem persists, collect `journalctl --user -u plasma-plasmashell.service -b --no-pager | grep -E 'PARS_MOTION_WAVE|Dock Wave|ParsMotionState.qml|ParsMotionTask.qml' | tail -n 80`.
## GRUB QEMU keyboard-layout check

The disposable `pars-grub-vm-test.sh` reads the first enabled KDE XKB layout from the current user's `~/.config/kxkbrc`, or falls back to `/etc/default/keyboard`. It builds a temporary `.gkb` file and tests it only inside QEMU. This does not alter the host GRUB configuration or keyboard settings. Check the script's printed `QEMU first system keyboard` label before typing in the GRUB `c`/`e` screens.

