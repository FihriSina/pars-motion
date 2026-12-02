# Test status and live validation checklist

Automated test suite: **39 passing** headless tests and **3 skipped** optional PyQt6 smoke tests as built. No real KDE session, Qt GUI runtime or privileged QML installation was available in the build environment. The individual earlier manual scripts were exercised on a Plasma 6.3.6 desktop, which is not a substitute for validating the combined application.

Run:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q pars_motion
```

Coverage includes source anchor matching, duplicate/missing anchors, click/wheel preservation at the source level, optional font fallback, panel pinning and legacy removal, dry-run purity, applying/restoring all modules, reapplying a subset, migration backups, SHA-256 drift protection, symlink/target allowlist, rollback on an injected write error, undo, clipboard popup-state source wiring, and upgrading a clipboard component without changing the other selected features.

## Before public stable release — real KDE 6.3.6 test account/VM

- [ ] All five GUI sections open in Turkish and English, including native light and dark themes, 100% and fractional display scaling. Verify selection/status labels, previews, completion reporting before terminal close, and backup buttons.
- [ ] Optional preferred tray configuration: inspect final visibility and order on the actual Plasma model. It does not guarantee a visual order.
- [ ] Dry run lists only selected components and writes nothing. Test fresh and earlier manual installations separately.
- [ ] Apply a subset, then all available modules; Konsole sudo prompt and panel restart succeed.
- [ ] Verify Dolphin, Konsole, Soft Gear on first open, last close, minimize, multiple windows and rapid open/close. No duplicate System Settings icon.
- [ ] Confirm custom task manager hover behavior; click, drag, tooltips and native context menu still work.
- [ ] Test Control Station popup and custom icon preference; skip if not installed.
- [ ] Wi-Fi signal steps, disconnected/airplane/VPN/Ethernet fallback; no new scans. Test audio at 0, 1, 34, 35, 68, 69, 100% and above 100%, mute and wheel/secondary click.
- [ ] Bluetooth enabled/disabled/connected/disconnected; native tray interaction works.
- [ ] Clipboard history popup open/close, rapid popup toggles, item selection and normal clipboard behavior, hidden/visible tray states, and reduced-motion settings. No copy action is triggered by opening, and no clipboard content is read by the animation.
- [ ] Clock minute rollover, 23:59 -> 00:00, date display, horizontal vs vertical, seconds/12-hour fallback; Google Sans 11 pt if available.
- [ ] Five palette presets, HSV auto ranges, KDE accent and global reduced-motion settings.
- [ ] Panel Colorizer and the existing application launcher unaffected.
- [ ] Restore originals, undo, and failure recovery. Verify checksums and current panel layout. Simulate unsupported version and external file edits.
- [ ] Debian package and user-level installer launch correctly; restore before removing.

Useful local logs (redact paths, usernames and other private information before posting):

```bash
journalctl --user -u plasma-plasmashell.service -n 160 --no-pager | grep -E 'PARS_MOTION|ParsMotion|QML|Error'
pars-motion status --json
```

Absence of fatal errors or presence of a READY marker alone does not prove correct visual behavior.
