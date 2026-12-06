# Optical Glass V10: low-power experimental compositor refraction

The standard Control Station skin is independent of this experimental effect. It uses the previous native blur and opacity bindings, a scoped 52 logical-pixel rounded KSvg asset, and narrower highlights. It preserves all five layout files, native shadows, user preferences, and standard transaction rollback. The outer decorative layer no longer extends outside the content. The physical shadow is still managed by Plasma; exact corner/shadow alignment must be checked on the target. Optional qsb bevel and the static Canvas fallback remain available.

The separate KWin plugin `parsglassrefraction` is **disabled and not built by default**. It is a source-only experimental effect for KWin 6.3.6, Wayland, desktop OpenGL 3.1+, with stock Blur enabled. It does not replace Blur, modify the stock library, or change other windows' settings. It selects only the live V10 owned popup title, Plasma applet popup type and class, and verified local rounded Wayland blur region. Title propagation and actual compositor behavior require live testing. The renderer requests chain position 21, after the stock Blur's position 20; it copies the already rendered framebuffer into one small GPU texture and samples displaced colors near the inner rim. This is not a second blur or a CPU screenshot. It is not a full optical simulation.

## Budget and fallback

- No continuous timer, frame loop, repaint request or CPU pixel readback. Nothing is drawn when the popup is closed. The loaded effect checks eligibility on existing compositor frames.
- A qualifying frame copies at most 512 x 512 RGBA8 texels (1 MiB texture allocation; not a bound on total GPU memory). Half logical resolution, max 1024 logical pixels per side. Four rectangular scissor bands at most, with a narrow inward 1.5-12 pixel edge shader; the center is untouched. The rounded mask must contain a conservative pixel guard before drawing.
- Unsupported output formats/transforms, fractional scaling, software rendering, fullscreen effects, partially damaged popup, or unexpected masks skip the refraction. The working QML skin remains available. Actual draws may be zero. One extra framebuffer blit and rim draw can still increase GPU work when visible; no wattage/FPS measurements are available.

## Optional trial (not needed for the normal upgrade)

Install the standard V10 skin, check `pars-motion control-glass status`, and save your work. If you deliberately want to test compositor code, use the same KWin development packages as the existing native effects (exactly matching installed `kwin-wayland` and `kwin-dev`; Qt 6.8, ECM, CMake, C++ compiler). No root is needed for the plugin installation itself.

```
pars-motion glass-refraction install
pars-motion glass-refraction status
```

Log out and back in if KWin has not discovered the library. Installation never enables it. Start a session-only trial:

```
pars-motion glass-refraction on
# Open, close, and reopen Control Station.
pars-motion glass-refraction status
```

Check `rendered_rims` is greater than zero and `shader_failed` is false. If zero, the conservative eligibility conditions may not be satisfied; do not force activation. If the result is stable and the measured power acceptable, `pars-motion glass-refraction startup-on` enables persistence. It refuses startup until a live draw was reported. The safest battery setting is to leave it off.

```
pars-motion glass-refraction off --yes
```

Disabling clears its own KWin startup key and unloads the effect. If a trial crashes the compositor, use a TTY and run `kwriteconfig6 --file kwinrc --group Plugins --key parsglassrefractionEnabled false` as your normal account, then log in again. Session-only trials do not enable startup. Keep the previous V9 package. The normal skin is reversible via `pars-motion undo --yes` **only if the skin update is the latest transaction**; `pars-motion control-glass off --yes` restores the original widget instead. Neither should be used to remove unrelated modifications. Disable experimental refraction before reverting the skin.

## Verification limits

The native C++ geometry/budget helper can be compiled without KDE. The actual KWin plugin, native KSvg rendering, real QML, GPU driver behavior and power consumption must be checked on the target. This is a validation candidate, not a verified compositor release.
