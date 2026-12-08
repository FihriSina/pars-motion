# v0.1.133 — theme-matched SDDM power confirmation panels

The nine Pars SDDM login themes previously shared one hard-coded power-confirmation surface. v0.1.133 gives each theme its own modal palette and geometry, matching its login card and background treatment. Shutdown, restart and suspend use their own existing SVG assets. The confirmation remains explicit; Cancel, Escape, keyboard focus and the SDDM power API paths are unchanged.

The app upgrade does not modify the active SDDM theme or restart SDDM. After upgrading the app, explicitly update the theme collection from Pars Motion's Login Screen page (or `pars-motion sddm-themes install --yes`). The installer runs the native/mock greeter preflight before any privileged write, backs up known previous QML files, preserves the active theme and user SDDM configuration, and does not restart the SDDM service. Rollback remains available through `pars-motion sddm-themes rollback --yes`.

Dock Wave, Control Station, launcher motion, Plymouth/GRUB, KWin native effects and user preferences are outside this change.
