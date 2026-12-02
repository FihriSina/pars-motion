# Publishing v0.1.4

This is an experimental alpha, not a stable or universally compatible KDE release. Validate on a real Plasma 6.3.6 installation before recommending it to other users.

1. Create a GitHub repository (suggested name: `pars-motion`). Upload the contents of this source directory, including hidden files and the license. No account URL or author identity has been assumed.
2. Review the project name, README, license and upstream notices. Set your real public project maintainer metadata for Debian packages. Build with `PARS_MAINTAINER='Your project name <your-public-email>' bash build-deb.sh`.
3. Run the automatic tests and the [live KDE checklist](TESTING.md). Fix discovered QML compatibility problems before labeling the release stable.
4. Create tag `v0.1.4` and mark the GitHub release as a **pre-release**. Attach the source ZIP and optional `.deb`, together with their SHA-256 checksums. Clearly label Plasma 6.3.6 only.

Suggested GitHub description: **State-aware KDE Plasma 6 panel animations with a Qt desktop manager, live accent palettes, and reversible QML patches.**

Suggested topics: `kde`, `plasma`, `qml`, `qt6`, `linux`, `pardus`, `animations`, `desktop-customization`.

## v0.1.4 release notes

- No external terminal is launched by the graphical manager; privileged file changes use a short-lived graphical sudo askpass dialog. No password is stored and sudoers is unchanged.
- Prepare available native components together on the first Apply. Later toggles, Google Sans selection (when available), and colors are user-level preferences; prepared toggles require no sudo or Plasma restart.
- Normal tray size repair disables only full-height scaling. Experimental ordering does not change icon size.
- Prepared modules retain the original icon when disabled. Undo includes per-user live preferences. Complete restore removes the system patches and may require administrator authorization.
- 46 headless tests passed; 3 Qt smoke tests are skipped in this build environment (PyQt6 unavailable). Real KDE/QML and graphical authorization testing are still required. This is an alpha release for Plasma 6.3.6 only.
