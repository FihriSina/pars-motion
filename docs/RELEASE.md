## v0.1.101 release status

Targeted GRUB locale-preservation fix for the Plymouth progress activation. 55 focused Plymouth/artwork tests and 6 subtests passed; source compilation passed. Native GRUB syntax checking remains part of the target activation; real boot is not verified here. No UI or runtime animation changes.

## v0.1.100 release status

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
