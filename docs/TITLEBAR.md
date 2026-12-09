# Pars Reveal - Aurorae titlebar prototype (0.1.158)

In 0.1.156 the non-maximized decoration mask is cleared when a borderless title is fully hidden, independently of the global blur effect. The stock Aurorae C++ renderer ignores that mask for maximized windows, so a 3px collapsed maximized hover strip can still be blurred. The `titlebar inspect` command reads current tile/padding and frame/client geometry without changing the layout or saving any snapshot. A window placed at a screen edge via stored coordinates is not necessarily tiled. 0.1.157 adds an optional read-only Qt bridge for Wayland toplevels: two perpendicular physical output-edge contacts (2 logical pixel tolerance) qualify for reclamation, alongside real tile flags/maximization. A single touching edge does not qualify. The bridge reads QObject geometry notifications from the decoration owner, does not change window placement or KWin rules, and treats unknown geometry as floating. It does not infer an X11/Xwayland corner or reserved-panel work-area contact; actual KWin tiles still use their native flags.

The experimental backend preserves the existing Aurorae SVG theme and its native buttons. It does not replace the decoration library or rewrite `kwinrc`.

- **Floating borderless windows:** the original background, caption and controls slide/fade together; the original reserved header height remains transparent and the application content never moves or resizes during the reveal. The invisible header strip remains a hover target.
- **Snapped or maximized borderless windows:** when reclaim-space is checked, the header collapses to 3 logical pixels after hiding and restores its full size before showing. One content resize per transition remains unavoidable. KDecoration3 flags, maximization, or verified perpendicular output-edge contact determine eligibility. If edge state cannot be determined, the content stays fixed. Unsnapping clears the collapsed state.
- **Bordered windows:** retain the frame and fixed geometry; only the original caption and buttons animate. Disabling reclaim-space uses fixed client geometry in all windows. The pre-0.1.155 collapse setting now controls reclamation, not whether a borderless background fades.

Supported target: KWin 6.3.6 Wayland, an explicitly selected Aurorae SVG theme and the corresponding installed renderer files. Qt 6 `qmlformat` is required to parse the generated source before any override is created. The matching distribution package `qt6-declarative-dev-tools` provides it on Debian-based systems. For corner detection (reclaim-space enabled and maximized-only disabled), matching Qt 6 Qml development files (`qt6-declarative-dev`), CMake and a C++ compiler are needed. A local build and separate QML import/geometry probe must pass before replacing the overlay. No package or driver is installed by Pars Motion.

## Test and use

1. Open Appearance → Pars Reveal. A single enable checkbox and the existing **Save and apply** footer replace the five separate action buttons. Select duration, delay, maximized-only and reclaim-space options. Exceptions match window title text (e.g. `*Dolphin*;*Konsole*`).
2. Check the master switch and click Save and apply. Compatibility and local QML parsing are automatic before staging a user-local override. Existing verified overrides are updated with a backup; older revisions are flagged for explicit application. No automatic activation during a package upgrade. A previous native module must be disabled first using the same checkbox or recovery command.
3. Save work, then log out and back in. The override is in `$XDG_DATA_HOME/kwin/aurorae` (defaults to `~/.local/share/kwin/aurorae`). System renderer files, theme assets and unrelated overrides are not modified. The status describes configuration, not live behavior.
4. Test floating borderless Dolphin, then snap it left/right and maximize it. Verify that only snapped/maximized windows reclaim space and that native buttons, hover, dragging and unsnapping work. Test other apps separately. Shaded, modal and small windows are excluded. Client-drawn headers remain unchanged.
5. Uncheck the master switch and Save and apply, then log out/in to restore stock Aurorae. Disable before updating KWin or uninstalling. Editing the settings while enabled and applying stages the verified replacement for next login. CLI `titlebar install`, `on`, `configure`, `off`, `status` remain available for diagnostics/recovery.

## Recovery

Run as your normal user, including from a TTY if necessary:

    /usr/bin/pars-motion titlebar off --yes

This verifies the user-local override against its receipt and moves only that directory out of the KWin lookup path into a backup in `~/.config/pars-motion-titlebar/` (or the configured XDG config directory). Log out and back in. A different theme, unrelated files or changed/unowned overrides are not overwritten or removed. If an external change prevents verified removal, inspect the error and manually move only the identified managed override directory out of the lookup path before logging in again. The app upgrade itself never enables the override. The old native binary and shared Qt plugin environment are not removed; the prior native configuration can still be recovered with `titlebar off`.

## Verification scope

The 0.1.158 consolidation retains the 0.1.157 implementation. The user of the development desktop reported the final corner-contact behavior working; additional combinations of themes, applications, monitors and configurations remain unverified.

Isolated Python tests validate source anchors, fixed floating geometry and discrete snapped/maximized top-border changes and original controls, safety checks, syntax-check failure handling, activation/disable, external drift and legacy recovery. The installed Aurorae source shared during development passed a structural transformation against the supported anchor structure. The development environment has no Qt 6 QML runtime or formatter, so parser validation on the actual machine and live hover/animation/button behavior remain required. The test formatter is mocked, not a real Qt parse. This remains experimental; no claim of zero stutter or universal live compatibility is made. GPU, GRUB, Plymouth and other effects are unchanged. Window-layout changes are separately described in the changelog.
