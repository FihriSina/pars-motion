# Pars Capsule Scroll

A KWin 6.3.6 Wayland effect that temporarily morphs the visible pointer into a compact, animated capsule while vertical scrolling is active.

## Compatibility

- KDE Plasma / KWin 6.3.6
- Wayland session
- OpenGL compositing
- Debian/Pardus amd64 package layout
- `kwin-dev` must match the installed `kwin-wayland` version exactly

## Build and install

```bash
./install.sh
```

The installer builds the effect against the installed KWin development package, installs it under the user's `~/.local` plugin directory, enables it in `kwinrc`, and adds a Plasma environment snippet for `QT_PLUGIN_PATH`. Log out and log back in once to load the plugin.

No `sudo` is used by the installer. The KWin development package must already be installed.

## Uninstall

```bash
bash ~/.local/share/pars-capsule-scroll/uninstall.sh
```

## Behaviour

- Watches vertical pointer-axis events using `InputEventSpy`; it does not filter or consume scroll events.
- Hides the platform cursor only while the capsule overlay is rendered.
- Cross-fades from the current platform cursor image to the capsule and back.
- Restores the original platform cursor after 250 ms without a vertical scroll event.
- Restores the cursor on effect unload.
- Uses a 24-frame, 420 ms capsule animation and a 150 ms morph transition.

## Notes

This is an experimental KWin effect, compiled for the exact KWin ABI version installed on the target system. It is not part of Pars Motion yet. The first release is intentionally limited to KWin 6.3.6 and OpenGL compositing.
