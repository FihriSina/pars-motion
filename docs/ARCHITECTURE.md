# Architecture

Pars Motion is a Python/Qt desktop frontend and a deterministic patch engine, not a replacement plasmoid. The source of truth is the installed Plasma package on the user's machine. No full upstream packages are bundled.

```
Qt6 GUI / CLI
  -> version + source-anchor preflight
  -> immutable patch plan (read-only)
  -> fixed path allowlist, hash checks, staged files + journal
  -> interactive sudo for system QML, user-level layout edits
  -> Plasma user service restart and log verification
  -> committed manifest or recovery snapshot
```

| File | Responsibility |
|---|---|
| `pars_motion/gui.py` | Five-page QtWidgets frontend, Turkish/English controls, staged selection, review, recovery |
| `pars_motion/ui_model.py` | Pure presentation status and feature metadata |
| `pars_motion/preview.py` | Independent non-system Qt animation previews |
| `pars_motion/gui_runner.py` | Atomic completion result from the hidden worker; GUI logs and graphical askpass |
| `pars_motion/__main__.py` | CLI commands and explicit confirmation |
| `pars_motion/patches.py` | Pure, version-specific QML transformations; selected modules and fixed target allowlist |
| `pars_motion/engine.py` | Baselines, SHA-256 drift detection, transaction snapshots, pending recovery, restore and undo |
| `pars_motion/panel.py` | Narrow panel config edits for optional pinning, legacy widget removal and experimental tray configuration |
| `pars_motion/qml/` | Reusable artwork, model-level state, accent/palette polling and clock digits |

Task animations use the existing KDE task model rather than process-name polling. The state is owned by each task manager so window/launcher delegate replacement need not reset the animation. Tray patches preserve the installed native compact click/keyboard handlers; audio retains the original MouseArea and wheel handling. The network overlay is used only for an ordinary connected wireless icon and a valid active-network signal percentage. Clipboard observes the existing applet popup expanded state only, not the clipboard data or history model. The clock falls back to the original label when its format or available space is unsuitable.

Configuration: `pars-motionrc`, group `Folder`, key `Palette`. QML reads that setting and the KDE custom accent through local `kreadconfig6` commands. Wi-Fi reads cached active-network strength via NetworkManager, every 2.5 seconds while visible. No service listens on the network; no cloud dependency is involved. The optional existing Control Station is patched at user scope. All standard KDE QML patches are system-scope.

## State and transaction format

`${XDG_STATE_HOME:-$HOME/.local/state}/pars-motion/manifest.json` tracks feature IDs and original/installed SHA-256 digests. `base/` stores original files. `transactions/<timestamp>-<id>/` stores before/after files, transaction metadata, previous manifest and optional full layout snapshots. `pending.json` marks an incomplete transaction; the lock prevents overlapping manager operations. Newly created QML components have a null baseline and are removed on restore. Original KDE package files are not shipped in releases.

Runtime status is not a guarantee of visual correctness. Exact source anchors and the accepted Plasma version are intentionally narrow. Add a tested version adapter before supporting any new version. Avoid broad regex matches, never overwrite unknown modifications, and test with separate panels/screens and user accounts.
