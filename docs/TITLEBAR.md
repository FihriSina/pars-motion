# Pars Reveal — Aurorae visual-only prototype (0.1.152)

The new experimental backend preserves the existing Aurorae SVG theme. It does not replace the decoration library or rewrite `kwinrc`. The original title bar background, SVG assets, button order, hit rectangle and reserved border dimensions remain in place. Only the original title text and buttons slide a short distance and fade. The application content therefore does not have to resize when Reveal changes state. **The empty titlebar background remains; this is not a true content-expanding fullscreen titlebar.**

Supported target: KWin 6.3.6 Wayland, an explicitly selected Aurorae SVG theme and the corresponding installed renderer files. Qt 6 `qmlformat` is required to parse the generated source before any override is created. The matching distribution package `qt6-declarative-dev-tools` provides it on Debian-based systems. No package or driver is installed by Pars Motion.

## Test and use

1. If the old native Reveal is active, disable/restore it first. The old native manager is retained for recovery, but new activation uses the Aurorae backend only.
2. Open Appearance → Pars Reveal → Check Aurorae compatibility, or run `/usr/bin/pars-motion titlebar install --yes`. This checks the installed source and runs the Qt syntax parser in a temporary directory. It does not install an override or modify the current theme.
3. Select duration, delay and maximized-only (recommended initially). Exceptions now match **window title text**, not window classes: KDecoration3 6.3.6 does not export windowClass as a QML property. Use e.g. `*Dolphin*;*Konsole*`; leave blank to include all eligible windows.
4. Explicitly choose Enable for next login. Save work, then log out and back in. This writes a user-local copy of the installed Aurorae renderer in `$XDG_DATA_HOME/kwin/aurorae` (defaults to `~/.local/share/kwin/aurorae`). KWin 6.3.6 looks up the SVG renderer using its standard data paths. It does not modify files under `/usr/share`, the theme's assets or any existing user-local override. If the installed file does not have the expected anchors or syntax parsing fails, it refuses activation. The status reports the on-disk configuration; live appearance is not measured.
5. Test hover, title controls, menus and dragging on a maximized Dolphin window. Test normal windows separately if maximized-only is disabled. Shaded, modal and small windows are excluded. App-drawn headers, browser tabs and Electron chrome are not managed. No continuous polling or compositor restart is performed.
6. Disable and log out/in to restore stock Aurorae. Disable before changing Reveal settings, updating KWin or uninstalling Pars Motion. When enabled, use disable then re-enable with new settings. Settings are not hot-reloaded because the SVG component may be cached inside KWin.

## Recovery

Run as your normal user, including from a TTY if necessary:

    /usr/bin/pars-motion titlebar off --yes

This verifies the user-local override against its receipt and moves only that directory out of the KWin lookup path into a backup in `~/.config/pars-motion-titlebar/` (or the configured XDG config directory). Log out and back in. A different theme, unrelated files or changed/unowned overrides are not overwritten or removed. If an external change prevents verified removal, inspect the error and manually move only the identified managed override directory out of the lookup path before logging in again. The app upgrade itself never enables the override. The old native binary and shared Qt plugin environment are not removed; the prior native configuration can still be recovered with `titlebar off`.

## Verification scope

Isolated Python tests validate source anchors, unchanged border bindings and original controls, safety checks, syntax-check failure handling, activation/disable, external drift and legacy recovery. The installed Aurorae source shared during development passed a structural transformation with all original lines preserved. The development environment has no Qt 6 QML runtime or formatter, so parser validation on the actual machine and live hover/animation/button behavior remain required. The test formatter is mocked, not a real Qt parse. This remains experimental; no claim of zero stutter or a successful live animation is made. Window layout, GPU, GRUB, Plymouth and other effects are unchanged.
