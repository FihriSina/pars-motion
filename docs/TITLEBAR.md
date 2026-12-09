# Pars Reveal — experimental title-bar decoration (0.1.151)

This is an **optional, separately compiled KDecoration3 decoration**, not a new KWin GL effect. Installing the app does not compile, enable or switch the window decoration. It targets Plasma/KWin 6.3.6 on Wayland and uses QPainter, with snapped native border dimensions. The preview inside Appearance is illustrative, not a live compositor test.

## First trial (save open work)

1. Open Appearance → Pars Reveal. Hover over the preview. Initial settings are 240 ms duration, 750 ms idle delay, hide only maximized windows.
2. Choose **Build and install module**. The process runs as the desktop user; CMake builds against locally installed Qt 6.8+, KF6 CoreAddons, and matching KDecoration3 development/runtime libraries. Requires CMake, C++ compiler, qt6-base-dev, libkf6coreaddons-dev, libkdecorations3-dev and dpkg-dev. No package is installed automatically; do not mix distribution versions. A separate Qt process checks the plugin factory before installation. Failure leaves the active theme unchanged.
3. Run `pars-motion titlebar status`. If `pending_login` is true, log out and back in before enabling. Since 0.1.151, permission-denied access to the KWin process environment is distinguished from an absent path. If `plugin_path_verification` is `session-environment-only`, the user session path is present but the compositor path cannot be read directly. Explicit activation still requires KWin runtime readback and rollback on failure. Check `installed: true`, `configured: false`, `active: false` first. Installation only adds the user-local decoration and a dedicated Qt plugin-path environment script.
4. Explicitly click Enable. This replaces the KWin server-side decoration, including its appearance/buttons, while active. The previous effective decoration library is recorded before switching; the other KWin keys are not edited. The native setting is read back from KWin support information. Confirm visual behavior separately.
5. Test a single maximized Dolphin window, then a normal window, clicking and dragging, menus, resizing, and Super shortcuts; verify 120% scaling and session layout. Uncheck the maximized-only option later if appropriate. In small, modal, shaded, non-resizable or excluded windows the title bar remains visible. Exceptions use case-insensitive wildcard patterns for the KDecoration3 window class, separated by semicolons (e.g. `*org.kde.dolphin*;*konsole*`).

## Animation and limits

Slide/fade runs on a single-shot hover delay with cubic easing. No continuous polling or custom OpenGL drawing. At the end of the hide animation the reserved native top border collapses to 6 logical pixels; on reveal it expands before the animation. Therefore the app content can resize or move once at the endpoints (actual KWin behavior needs testing). The strip is intentionally retained for pointer recovery. Native controls use the configured KDE button ordering; traffic-light colors are used for the three common buttons. This is a new minimalist decoration, not a modification of the existing theme. Client-side decorations (browser tabs, app-drawn toolbars, Electron chrome, etc.) are not controlled by this feature. Fullscreen apps normally have no KWin decoration.

## Recovery

Click **Disable / restore previous decoration**, or run as the ordinary desktop user:

    /usr/bin/pars-motion titlebar off --yes

If KWin is unavailable, the same command from a TTY restores the previous effective library without starting a compositor. If a different decoration was selected manually, the feature will not overwrite that external choice. If no recovery record exists, select a known decoration in KDE System Settings. The feature does not write window placement, virtual desktop, key binding, GPU, GRUB, Plymouth or effect configurations. No reboot is requested by installation.

## Verification scope

Python transaction tests, existing window-layout tests and locale tests are automated. The build container lacked Qt6 development libraries and PyQt6: actual C++ compilation, GUI rendering and live KWin behavior have not been verified there. Local compilation and the factory probe must pass before activation. Keep this feature experimental until actual desktop testing succeeds.
