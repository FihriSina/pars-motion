# Publishing v0.1.3

This is an experimental alpha, not a stable or universally compatible KDE release. Validate on a real Plasma 6.3.6 installation before recommending it to other users.

1. Create a GitHub repository (suggested name: `pars-motion`). Upload the contents of this source directory, including hidden files and the license. No account URL or author identity has been assumed.
2. Review the project name, README, license and upstream notices. Set your real public project maintainer metadata for Debian packages. Build with `PARS_MAINTAINER='Your project name <your-public-email>' bash build-deb.sh`.
3. Run the automatic tests and the [live KDE checklist](TESTING.md). Fix discovered QML compatibility problems before labeling the release stable.
4. Create tag `v0.1.3` and mark the GitHub release as a **pre-release**. Attach the source ZIP and optional `.deb`, together with their SHA-256 checksums. Clearly label Plasma 6.3.6 only.

Suggested GitHub description: **State-aware KDE Plasma 6 panel animations with a Qt desktop manager, live accent palettes, and reversible QML patches.**

Suggested topics: `kde`, `plasma`, `qml`, `qt6`, `linux`, `pardus`, `animations`, `desktop-customization`.

## v0.1.3 release notes

- Categorized five-page manager with Turkish and English copy, independent preview controls and explicit installed versus staged status.
- Clear review/confirmation, terminal completion notification, accessible backup and undo actions.
- Clipboard follows the open/closed history popup. Existing larger tray artwork and palette choices are preserved.
- Optional panel layout configuration, with no claim of guaranteed icon ordering.
- 39 headless tests passed; 3 Qt smoke tests are provided but skipped in the build environment (PyQt6 absent). Live visual validation is pending. Reapply selected animations after upgrading the manager.
