# Migrating the earlier manual PARS scripts

The original scripts used local backup directories in the user's home. This release detects markers such as `PARS_DOCK_V7`, `PARS_SOFT_GEAR`, `PARS_DYNAMIC_TRAY_V1` and the old `AccentPanelIcon` integration. It searches only the known previous backup patterns:

| Earlier modification | Expected clean backup |
|---|---|
| Task manager | `~/KDE-Dock-Fix-*/Task.qml.original` and `main.qml.original` |
| Tray and clock | `~/KDE-DynamicTray-Yedek-*/original/<package>/contents/ui/...` |
| Control Station | An original `CompactRepresentation.qml` within `~/KDE-Animasyon-Yedek-*` |

The manager does not assume that a newer backup is pristine: recognized legacy markers are excluded. It checks the required anchors before writing anything. Keep earlier backup directories. Unknown local overrides or missing baseline files must be resolved before applying. If Control Station cannot be migrated, deselect it; its earlier animation will remain unchanged. If the old palette was configured in `pars-dockrc`, select the same palette in the new application; the old configuration is not silently overwritten.

Use **Review changes** first. Select migration, all desired components, and automatic System Settings pinning when one target task manager is identifiable. The actual previous working files are saved in the transaction snapshot; the clean originals are stored as managed baselines. Old, unreferenced helper QML files may remain from previous scripts; the manager deliberately does not delete unknown files. The standalone legacy widget package also remains available, but its panel entry is removed only as part of a successful eligible migration. If the new gear is not observed in the journal, the operation rolls back.

CLI equivalent:

```bash
pars-motion plan --features folder,terminal,settings,hover,wifi,sound,bluetooth,clipboard,clock,control --migrate-legacy --pin-settings
pars-motion apply --features folder,terminal,settings,hover,wifi,sound,bluetooth,clipboard,clock,control --migrate-legacy --pin-settings
```

Omit `control` if not installed. To return to the exact earlier files after a successful migration, `pars-motion undo` (with `--restore-panel` only if the earlier layout is also desired). **Restore originals** instead restores the clean baseline for the managed files; it is not the same as returning to the earlier hand-patched state.

## After an unsupported KDE upgrade

Do not force-copy old QML backups. If the manager reports drift, use the distribution's package manager to inspect and, if necessary, restore the *current-version* package files; e.g. `dpkg -S /usr/share/plasma/plasmoids/org.kde.plasma.taskmanager/contents/ui/Task.qml` can identify the owner on Debian-family systems. Seek help if you are uncertain. Only after confirming the current package files are clean and no transaction is pending should you archive the Pars Motion state directory and start with a new supported adapter. This release does not automate post-upgrade repair.
