# v0.1.126 — active pointer and geometry discovery overhead

The v0.1.125 target report showed plasmashell CPU rising during continuous
panel hover while KWin CPU remained approximately flat. v0.1.126 avoids
allocating `Qt.callLater` work for pointer events while the render-clock
`FrameAnimation` is already active. Moving-pointer full-panel geometry scans
are spaced at 96 ms instead of 64 ms; the render clock is unchanged, held-click
recovery remains 32 ms, and settled/slow-frame scan intervals are preserved.
Panel child and tray delegate topology changes invalidate geometry caches
immediately. This is a conservative scheduling change, not a promise of a
specific CPU/FPS improvement. See `VERIFICATION-v0.1.126.txt` for the target
measurement and build-environment test limits.

## v0.1.123 — safe tray observer lifecycle and lower scan overhead

The target v0.1.122 trace repeatedly entered `syncTrayObservers` at the stale-handler cleanup line while Plasma replaced system-tray delegates. A `HoverHandler` is parented to its native delegate and may already have been destroyed by Qt when the coordinator next removes the stale observer. Cleanup is now centralized and exception-safe for handlers, mouse-signal bridges and transform effects; a stale QObject no longer aborts the complete observer synchronization pass. The recursive MouseArea walk is skipped while the visible delegate topology is unchanged, retried at a bounded interval, and run immediately when the delegate list changes. Observer polling is reduced to 750 ms while active and 2500 ms while idle. Native pointer events and the existing frame-clock animation remain intact. This is a targeted QML lifecycle/performance correction; it does not change GPU drivers, display modes, panel layout, or other animation preferences.

Focused verification: 252 tests across panel lifecycle/performance, panel transactions, frame motion, general motion/wave, window layout, launcher motion, GRUB and verification modules passed. The 282/282 mixed-panel JavaScript checks passed. Python compilation passed. Full `verify.sh` and Qt/QML engine compilation could not run in this build container because PyQt6 is unavailable; real Plasma/Wayland performance and QML lifecycle validation remain required on the target machine.

## v0.1.122 — bounded recovery for disappearing panel delegates

The target v0.1.121 report showed repeated `PARS_MOTION_PANEL_WAVE_RESET native item disappeared` events shortly after the overflow surface was presented. The previous path called `stop("")`, which restored the native panel but did not set the existing `blockedUntilExit` guard. If Plasma continued replacing the delegate while the pointer stayed over the same region, Dock Wave could immediately recreate the overlay. The new path includes the applet/plugin identifier and replica index, uses the existing reasoned fallback, and waits until the pointer leaves before retrying. No timer, background service, GPU setting, or panel-layout mutation is added. This is a targeted mitigation; it does not by itself establish the cause of the separate KWin OpenGL errors.

Focused verification: 10 panel-idle tests, 37 panel-wave tests and 282/282 mixed-panel JavaScript checks passed. Python compilation and Bash syntax checks passed. The full core runner timed out in this build environment and PyQt6 is unavailable, so no full-suite or GUI pass is claimed for this candidate.

## v0.1.121 — panel diagnostics and frame-health reporting

The panel observer fallback now logs the actual bounded QML exception stack. Active Dock Wave reports measured frame gaps when the existing frame-health guard enters adaptive mode, restores the native panel after a severe/sustained delay, or recovers after 120 healthy frames. This adds no timer, background service, or idle polling. `docs/diagnose-panel.sh` is a read-only target report: it samples Plasma/KWin process CPU/RSS for six seconds, records display/DRM/GPU and compositor details when available, and collects filtered recent user/kernel journal diagnostics. It writes only the requested report file and does not change panel preferences, GRUB, Plymouth, SDDM, KWin rules, or window layout.

## v0.1.117 — exclude the Pars Motion window from snapshots

- The Pars Motion GUI is excluded from captured windows, preventing it from appearing as an extra saved application when users save from the Window Layout page.
- The KWin probe uses the same shared exclusion list as the Python status output.
- Both one-shot session restoration and optional persistent KWin Remember rules remain available.

## v0.1.115 — session-scoped window layout

- Replaces the incorrect v0.1.114 per-app KWin Remember-rule approach.
- Saves only a snapshot and installs a KDE autostart phase-2 entry, which runs after KSMServer restores the previous session.
- Applies geometry once to windows already restored by KDE; later manual app launches are untouched.
- KWin 6 frameGeometry assignment uses a plain `{x,y,width,height}` object; no `Qt.rect()` dependency.
- Next save migrates v0.1.114 state and removes only Pars Motion-owned Remember rules, restoring the original KWin rules file if unchanged and preserving external edits otherwise.
- Excludes Flameshot/Spectacle-style capture tools.
- Live target testing is still required on KDE Plasma 6.3.6 Wayland.

## v0.1.114 — Wayland window-layout save/restore

- Captures KWin normal windows on Wayland using desktop-file ID, resource class, role, frame geometry, virtual-desktop UUID and output.
- Generates reversible KWin Remember rules (position, size, desktops, screen); no Force rules are used, so users can move/resize after launch.
- Adds `window-layout save|apply|status|restore` CLI and a GUI page.
- Preserves existing KWin rules, stores the pre-change file, and removes only Pars Motion rules on restore while retaining external edits.
- Does not launch or close apps or change session restore policy. KDE is still responsible for reopening applications.
- Live target QEMU is not applicable; the KWin rule behaviour must be verified on the user's actual Plasma 6.3.6 Wayland session before reboot.

## v0.1.113 — reversible lock-screen wallpaper synchronization

- Added a user-scoped `LockScreenWallpaperManager` for all nine Pars SDDM profiles.
- Theme backgrounds are verified against the bundled SDDM payload manifest and copied into the user's local data directory under a content-addressed filename.
- Only the KDE lock-screen wallpaper plugin/image/preview keys are managed. Password authentication, lock grace, idle timeout, suspend behavior, user avatar, clock, and KDE system QML remain untouched.
- The original three KConfig values are backed up on first sync. Subsequent theme switches retain the original backup and capture later external changes to managed keys as the new restore target.
- SDDM activation triggers lock-screen sync only after the privileged SDDM operation succeeds. SDDM restore/rollback restores the prior managed lock-screen settings.
- Added `lockscreen-theme status|sync|restore` CLI commands and UI guidance.
- Automated tests cover all nine assets, checksum validation, switching, exact restore, external edits, symlinks, and SDDM operation ordering.
- No real user lock screen is launched by the installer; the new wallpaper takes effect the next time KDE opens the lock screen.

## v0.1.112 — terminal-only text-free wallpaper for Pars Motion profiles

- User-confirmed scope: only `pars-motion` and `pars-motion-secure`; other ten theme profiles remain untouched.
- Added four native-size `terminal-background.png` assets: two profiles × Standard/Full HD. The source `background.png` assets remain unchanged for the normal themed boot menu.
- QEMU `preview.cfg` and the disposable ISO use `terminal-background.png` only for the two reference themes.
- The managed `/etc/grub.d/06_pars_motion_terminal_colors` helper emits `insmod png` and the text-free wallpaper command only when one of those two V9 profiles is selected.
- The activation validator requires that exact terminal wallpaper command for those two profiles.
- Exact migration is supported from the v0.1.111 helper and from a byte-matching v0.1.111 staged reference-theme directory.
- No EFI, boot-entry, saved-default, or unrelated theme changes are introduced.
- Automated tests and syntax checks are required before delivery. Live QEMU must still be confirmed by the user on the target machine.

## v0.1.111 candidate status — restore theme artwork in `c`/`e` terminal views

- The target QEMU screenshots showed the main theme correctly, but `c` and `e` switched to a plain black gfxterm screen.
- Root cause in the disposable test path: the generated ISO loaded the theme `desktop-image` for gfxmenu but did not load the same wallpaper as the active `gfxterm` background. When the menu view was dismissed, the terminal had no background image.
- The QEMU script and temporary preview config now explicitly load `gfxmenu`, `png`, and the selected theme's `background.png` into gfxterm before the menu is displayed.
- `c` uses the existing theme `terminal-box` and palette. `e` receives the same background and readable terminal colors; GRUB's built-in entry editor does not expose the gfxmenu widget layer, so it cannot display the full nine-slice terminal panel.
- Main menu artwork/layout and persistent boot configuration are unchanged. No QEMU/live target run has been performed in the build environment; the user should re-run the two affected QEMU screens before any persistent change.

## v0.1.110 candidate status — sharp artwork and all-theme terminal views

- Reference screenshot inpainting is now ROI-only at full source resolution. Header, logo, footer and untouched wallpaper pixels are preserved without a whole-image downscale/upscale pass.
- All 12 themes in Standard and Full HD now carry a theme-palette terminal-box and use a centered 6% / 88% / 6% terminal viewport.
- `color_normal` uses a transparent black terminal background so the theme artwork and terminal-box remain visible in gfxterm `c` and `e` views.
- The QEMU harness uses the same theme-specific terminal palette as native activation.
- v0.1.109 managed drop-ins and its exact terminal helper are accepted for safe upgrade.
- QEMU/GRUB native integration still requires live validation on the target system.

## v0.1.109 candidate status — compact reference themes and blue-glass terminal

The Pars Motion and Pars Motion Secure designs now use a 10%-narrower centered menu panel (Standard: 70%/74%; Full HD: 52%/56%) with equal left/right margins. The screenshot-derived outer panel and normal/selected rows are native GRUB nine-slice widgets; the old panel is removed from the wallpaper so the live menu and its artwork scale together. The header, logo, background and footer remain from the exact supplied screenshots.

The `c` command line and `e` editor use a centered 88%-by-88% terminal window with a blue-glass nine-slice border/fill, local PF2 terminal font and white-on-blue/highlight colors. The color commands are inserted only into the GRUB visual theme section; `nonvisual()` continues to compare all boot entries and non-visual commands byte-for-byte. The managed drop-in records the same colors for regeneration. Existing Azure Modern V9 and other themes remain unchanged unless explicitly selected. Installation does not activate GRUB or reboot.

Focused GRUB preview/native/gallery/localization tests passed: **67 tests and 24 subtests**. Python compilation and Bash syntax checks passed. This build environment has no QEMU, GRUB native tools or xorriso, so no QEMU/live-GRUB result is claimed. Re-test both reference themes with the target's `pars-grub-vm-test.sh` before persistent activation.

## v0.1.108 candidate status — GRUB integer-percentage parser fix

The target QEMU run of v0.1.107 showed `error: unrecognized number` for the Pars Motion reference theme and a plain GRUB fallback for Pars Motion Secure. The generated theme files contained decimal percentage tokens (for example `10.4%`); GRUB theme geometry requires integer percentage tokens. The generator now rounds the four geometry values (`left`, `top`, `width`, `height`) to integer percentages for both screenshot-derived themes and both resolutions. A regression test checks all four files for integer-only geometry and required local artwork. The user's screenshots, theme assets, live GRUB menu behavior and existing V9/Azure theme are otherwise unchanged.

Focused GRUB gallery/native/preview regression tests passed: 53 tests and 24 subtests. Python compilation and Bash syntax checks passed. The build environment has no QEMU, GRUB native tools or xorriso, so the corrected themes have not been boot-tested here. Re-run both QEMU profiles on the target before persistent activation. No host GRUB configuration or reboot is performed by installation.

## v0.1.107 candidate status — two reference-matched GRUB themes

- Add **Pars Motion** and **Pars Motion Secure** as two separate gallery themes, preserving the previous ten themes and the active Azure Modern V9 selection.
- Use the two user-provided screenshots as the exact background composition, including their header, logo, outer menu panel, row surfaces and keyboard-help strip. Clear only the example menu labels and selected-row sample, then use the screenshot-derived selected-row texture; kernel/recovery entries, live selection, scrolling and keyboard behavior remain native GRUB widgets.
- Generate Standard 1024 × 768 and Full HD 1920 × 1080 assets, offline gallery previews, browser preview data and the SHA-256 asset manifest together.
- Add exact-layout regression coverage, retain existing theme migration/restore behavior, and do not activate or alter the host GRUB during application installation.
- Developer-only reference asset generation uses Pillow, NumPy and OpenCV; no OpenCV runtime dependency is added to Pars Motion.

## v0.1.106 candidate status — exact V6 drop-in migration

The target reported a V6 Azure Modern Full HD managed drop-in with the exact mode list `1920x1080,1024x768,800x600,640x480,auto`. Earlier releases expected a different V6 graphics-mode list and therefore correctly stopped with “Unrecognized GRUB drop-in”. This candidate recognizes only the byte-exact observed marker, theme path, mode list and background path. All other unknown drop-ins remain rejected. Regression coverage exercises exact recognition, one-byte near-miss rejection, failed-candidate rollback, V9 migration, and restore. The focused GRUB-native suite passed 34 tests; GRUB preview passed 17 tests and 20 subtests; localization passed 11 tests; Plymouth artwork passed 8 tests and 16 subtests; Plymouth progress passed 24 tests. These files passed in separate runs because the combined invocation exceeded the 120-second execution limit. Python compilation and Bash syntax checks passed. QEMU and native GRUB binaries are unavailable in the build environment. No real target activation or reboot has been performed by this build; apply only after installing this candidate and confirming the activation output.

## v0.1.105 candidate status — first system keyboard layout in QEMU

The QEMU helper reads the first enabled layout and matching variant from the active user's KDE `kxkbrc`, falling back to `/etc/default/keyboard`. It generates a temporary GRUB keymap and selects an available GRUB AT/USB keyboard input driver inside the disposable VM; if neither driver is available, the firmware console remains the fallback. No live host GRUB, EFI, or keyboard configuration is changed. If the XKB layout or compiler tools are unavailable, the helper stops with an explicit error or uses the firmware default only when no layout is configured.

The focused GRUB keyboard/parser/native/preview suite passed: **68 tests and 20 subtests** (including localization). Python compilation and Bash syntax checks passed. The build environment does not provide GRUB keymap compiler tools or QEMU, so the real VM key-translation test must be run on the target system. This is a development candidate, not a stable-release claim.

## v0.1.104 candidate status — centered GRUB V9 and terminal readability

All ten themes now use centered horizontal bounds: Standard left 16% / width 68%; Full HD left 20% / width 60%. The same geometry is generated into the native themes, `resolutions.json`, browser preview and gallery. V9 is a separate managed revision; V8 through V4 remain recognized for migration and rollback.

The terminal PF2 font is 16 px in Standard and 20 px in Full HD, with an additional descender and line-cell reserve. Azure Modern uses white terminal message text on a dark navy background. The menu/title/caption typography and existing menu geometry are otherwise retained. The installer retains the QEMU helper beside the app. It builds a disposable ISO and includes long recovery entries and `c`/`e` checks; it never reboots the host or uses host disks.

The supplied `journalctl` output did not include system-level boot/kernel records because the invoking account could not read the system journal. `/proc/cmdline` confirms `quiet splash`, `loglevel=3`, `systemd.show_status=auto`, and `rd.systemd.show_status=auto`. The brief post-splash text cannot yet be attributed safely; no kernel arguments or error visibility were changed.

Focused regression tests passed individually: GRUB native/preview (50 tests, 20 subtests), Plymouth artwork (8 tests, 16 subtests), Plymouth progress (24), Plymouth splash safety (25), and localization (11). Total: **118 tests and 36 subtests passed**. Python `compileall` and Bash syntax checks passed. A combined Plymouth test invocation exceeded the execution time limit, so the successful counts are from separate runs. QEMU, `grub-mkfont`, `grub-script-check` and `grub-mkrescue` are unavailable in this build environment; no QEMU or native GRUB visual pass is claimed. PyQt6/GUI and the full project suite were not run.

## v0.1.103 candidate status — D4 artwork and GRUB V8

This is a source candidate, not a claim of target-device completion. It preserves the 392 × 296 Plymouth frame geometry, 61 frames, progress-bar behavior, glow progression and existing mascot/custom-image choices. Premultiplied-alpha bilinear resampling replaces straight-channel interpolation; the default 61-frame set and manifest are regenerated. Three additional mascot variants are bundled as separate choices.

GRUB V8 synchronizes the theme generator, runtime mode metadata, native staging, offline preview and 20 gallery images. Full HD starts with 1920 × 1080 and falls back only to lower bundled-compatible modes. Standard uses a 68% panel and 16 px menu font; Full HD uses 60% and 26 px. The menu keeps three visible rows and the scrollbar. V7/V6/V5/V4 drop-in formats remain recognized with their historical graphics-mode strings for safe migration and restore.

The installer does not activate GRUB, Plymouth or initramfs changes. Plymouth boot arguments remain unchanged until the target's post-progress messages are identified from the current boot journal. The V7 terminal font metrics are retained; `c`/`e` descender clipping is not considered resolved until a real target GRUB preview is checked.

Focused test files passed in isolated invocations: `test_boot_artwork.py` (8 tests, 16 subtests), `test_boot_progress.py` (24), `test_grub_native.py` (31), `test_grub_preview.py` (14 tests, 20 subtests), and `test_i18n.py` (11). Total: 88 tests and 36 subtests. `compileall` passed. A combined/multi-file invocation exceeded the 120-second execution window; the mascot-staging test and later a boot-progress test were not shown to fail, but the multi-file run did not complete. The broader `verify.py --core-only` run was not completed within the available execution window. The build environment lacks PyQt6, `grub-mkfont`, `grub-script-check`, and a live Plymouth/GRUB boot path. Do not label this candidate stable or production-ready before target validation.

## v0.1.102 release status

Accessible UI color and interaction-state update. Dark and light palettes are selected from the active Qt window brightness. Dropdowns, spin boxes, checkboxes, radio buttons, sliders, lists, popup menus, scrollbars, navigation and buttons receive explicit visual states. The palette is designed around WCAG 2.2 contrast guidance (4.5:1 text; 3:1 meaningful UI indicators) and visible focus. Five standalone UI-theme tests and Python compilation passed. The full non-GUI suite exceeded the 120-second build window after partial progress; PyQt6 is unavailable here, so Qt rendering and interaction must be checked on the target Plasma desktop. No new timers, background services or continuous effects were added.

## v0.1.37 release status

Candidate: SDDM collection 1.0.2, independent icon colors, full-height tray overflow and idle resource release. 221 core tests and JavaScript simulations passed. Target Qt/Wayland verification and memory measurement remain outstanding.

## v0.1.36 release status

System Sounds candidate. Core and audio file tests pass; full Qt/KDE integration is outstanding. See `VERIFICATION-v0.1.36.txt` and `SYSTEM-SOUNDS.md`.

## v0.1.35 release status

Experimental performance candidate. Core and JS simulation checks passed; Qt GUI/QML preflight and target Plasma/Wayland validation were unavailable in the build environment. Verify on Plasma 6.3.6 before applying. Do not present simulated frame delays as measured FPS.

## v0.1.34 release status

The Launcher Motion Canvas now uses the full logical item viewport. The previous DPR-multiplied canvasSize could leave the default canvasWindow at the smaller item dimensions and clip the glyph. Regression coverage checks the full viewport and Anadolu Ufku geometry. Run the full verification and validate live Plasma/Wayland rendering before promotion.

# Publishing v0.1.16

This is an experimental alpha, not a stable or universally compatible KDE release. Validate on a real Plasma 6.3.6 installation before recommending it to other users.

1. Create a GitHub repository (suggested name: `pars-motion`). Upload the contents of this source directory, including hidden files and the license. No account URL or author identity has been assumed.
2. Review the project name, README, license and upstream notices. Set your real public project maintainer metadata for Debian packages. Build with `PARS_MAINTAINER='Your project name <your-public-email>' bash build-deb.sh`.
3. Run `bash verify.sh` (zero skips required) and the [live KDE checklist](TESTING.md). Fix discovered QML compatibility problems before labeling the release stable.
4. Create tag `v0.1.16` and mark the GitHub release as a **pre-release**. Attach the source ZIP and optional `.deb`, together with their SHA-256 checksums. Clearly label Plasma 6.3.6 only.

Suggested GitHub description: **State-aware KDE Plasma 6 panel animations with a Qt desktop manager, live accent palettes, and reversible QML patches.**

Suggested topics: `kde`, `plasma`, `qml`, `qt6`, `linux`, `pardus`, `animations`, `desktop-customization`.

## v0.1.8 release notes

- Five interface languages, direct gallery with search, responsive layout, a shared save action, and isolated maintenance tools.
- Existing QML artwork from v0.1.4 remains unchanged. Prepared modules retain the native icon when disabled. No terminal is launched; graphical authorization is used only for privileged changes.
- Palette changes can be undone, and normal tray-size repair remains available without administrator authorization.
- Appearance manager: Tela icons, Material Cursors, Ant-Dark Plasma style, user-selected window decoration #2132516, Darkly Qt style, Graphite GTK, installed theme discovery, KDE color schemes, and custom animation accent.
- Application icons remain from the selected icon theme; Pars Motion adds overlays. Capsule Scroll Smooth Morph replaces the Firefox-only experiment with a native KWin 6.3.6 Wayland effect; live loading, startup and fresh installation need real-session validation.
- 79 headless tests passed; six Qt smoke tests skipped (PyQt6 unavailable). Live KDE, GUI, theme installer and authorization tests remain necessary. Publish as an alpha/pre-release for Plasma 6.3.6 only.

## v0.1.11 release notes

Restore the original full-size layered Dolphin folder and include it in targeted transactional artwork refresh. The gear, Konsole and clipboard refinements are retained. Live rendering requires verification.

## v0.1.13 release notes

All four selectable Settings styles and all existing panel and cursor effects. Unified Save & apply with transactional gear/palette undo, automatic refresh of managed artwork through bulk enable, and compact navigation. Existing native libraries and panel layout are preserved.

## v0.1.14 release status

Candidate only: core tests passed, Qt test execution and real Plasma validation remain blocked. Do not mark the full suite or stable release as passed until verified.

## v0.1.15 release status

120 core tests passed; 17 Qt GUI tests blocked. Run `bash verify.sh --install-deps` on a provisioned Debian/Pardus environment. Live Plasma validation remains outstanding.

## v0.1.16 release status

129 core tests and 20,000 JavaScript geometry cases passed. Run all 147 tests (including 18 GUI tests) and the real desktop checklist before promoting beyond experimental. Dock Wave adapts to fixed native panel cells rather than expanding the panel outside its surface.

## v0.1.17 release status

Experimental overflow implementation, not a stable release. 131 core tests passed; run 18 GUI tests and the live Wayland checklist. Idle icon size is preserved, overlay uses Plasma 6.3.6 tooltip-role dialog and Qt transparent input. Native click regions stay fixed.

## v0.1.18 release status

Experimental click-continuity update. 136 core tests and 12 JavaScript transition simulations passed; 18 GUI tests and live Wayland integration remain outstanding.

## v0.1.19 release status

Experimental independent overflow artwork instances. 139 core tests and 23 JavaScript checks passed; 18 GUI tests require PyQt6, and real Plasma/Wayland click continuity still needs validation.
