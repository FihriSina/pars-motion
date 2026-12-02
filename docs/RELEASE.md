# Publishing v0.1.1

This is an experimental alpha, not a stable or universally compatible KDE release. Validate on a real Plasma 6.3.6 installation before recommending it to other users.

1. Create a GitHub repository (suggested name: `pars-motion`). Upload the contents of this source directory, including hidden files and the license. No account URL or author identity has been assumed.
2. Review the project name, README, license and upstream notices. Set your real public project maintainer metadata for Debian packages. Build with `PARS_MAINTAINER='Your project name <your-public-email>' bash build-deb.sh`.
3. Run the automatic tests and the [live KDE checklist](TESTING.md). Fix discovered QML compatibility problems before labeling the release stable.
4. Create tag `v0.1.1` and mark the GitHub release as a **pre-release**. Attach the source ZIP and optional `.deb`, together with their SHA-256 checksums. Clearly label Plasma 6.3.6 only.

Suggested GitHub description: **State-aware KDE Plasma 6 panel animations with a Qt desktop manager, live accent palettes, and reversible QML patches.**

Suggested topics: `kde`, `plasma`, `qml`, `qt6`, `linux`, `pardus`, `animations`, `desktop-customization`.

## v0.1.1 release notes

- Selective task manager, system tray, clock and optional Control Station animations.
- Automatic five-color Dolphin palette and manual selection.
- Turkish and English GUI with visual preview, dry-run review, application-menu entry and CLI.
- Original-source backups, hash-checked changes, rollback and legacy-script migration.
- Version-gated for Plasma 6.3.6; live visual validation pending.

## Clipboard update

- Two document layers slide together; the front sheet follows the live accent and draws a check.
- Observe top-row insertions, moves and updates, without reading copied content.
- Added an independent one-shot clipboard preview.
- Existing installations must reapply their current feature selection; installing the manager alone does not replace active QML.
