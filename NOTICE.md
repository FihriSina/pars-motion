# Credits and licensing

Pars Motion's original Python and QML code is provided under GPL-3.0-or-later, subject to the copyright and license notices of any upstream source to which the patches are applied. The project does not include KDE's full QML packages or any third-party font.

The patch anchors target the KDE Plasma 6.3.6 sources below. Generated adaptations of KDE's installed default compact representation retain its original SPDX/copyright header. Do not remove upstream notices when redistributing modified packages.

- [KDE plasma-desktop, v6.3.6](https://invent.kde.org/plasma/plasma-desktop/-/tree/v6.3.6): task manager and default compact representation (GPL-2.0-or-later).
- [KDE plasma-workspace, v6.3.6](https://invent.kde.org/plasma/plasma-workspace/-/tree/v6.3.6): clipboard and clock (GPL-2.0-or-later).
- [KDE plasma-pa, v6.3.6](https://invent.kde.org/plasma/plasma-pa/-/tree/v6.3.6): volume (GPL-2.0-only OR GPL-3.0-only OR KDE-accepted GPL).
- [KDE plasma-nm, v6.3.6](https://invent.kde.org/plasma/plasma-nm/-/tree/v6.3.6) and [BlueDevil, v6.3.6](https://invent.kde.org/plasma/bluedevil/-/tree/v6.3.6): network and Bluetooth (LGPL-2.1-only OR LGPL-3.0-only OR KDE-accepted LGPL).
- [KDE Control Station](https://github.com/EliverLara/kde-control-station/tree/plasma6), by EliverLara and contributors: optional integration with an already-installed package; not bundled or required. Glass skin modifies only local, compatible visual QML anchors; original license and attribution remain in the installed widget.
- [KDE Plasma widget documentation](https://develop.kde.org/docs/plasma/widget/) and [Plasma scripting documentation](https://develop.kde.org/docs/plasma/scripting/).

Google Sans is an optional user-installed font. Its availability is detected with Fontconfig; no font files are included. Pars Motion is an independent project, not an official KDE, Pardus, Google or Apple product. Names are used to identify compatibility and integrations.

## Capsule Scroll native component

The independent KWin 6.3.6 effect is bundled as source under `pars_motion/capsule_native/` with its GPL-2.0-or-later license notice. It is built and installed only on explicit request, and links against KWin. The manager remains GPL-3.0-or-later.

## Fast Shake Vector native component

The bundled `pars_motion/shake_native` source is the GPL-2.0-or-later Fast Shake Vector 0.1.3 component (0.1.2 artwork and rendering, updated trigger detector) for KWin 6.3.6. A copy of its license is included. The optional asset generator retrieves Material Cursors SVG/config data from the upstream varlesh/material-cursors repository without executing upstream build scripts. Upstream LICENSE/AUTHORS are copied to the generated private cursor set when present. No external cursor art is bundled in this package.

## Settings artwork references (v0.1.12)

The three selectable designs are vector reconstructions of the previously approved Pars Motion V2 preview, visually inspired by the following Flaticon references (not the original downloaded PNGs). The referenced artwork retains its respective attribution/licensing terms; verify any redistribution terms before a public release.

- [Gear](https://www.flaticon.com/free-icon/gear_4360914) — IconMarketPK / Flaticon.
- [Cogwheel](https://www.flaticon.com/free-icon/cogwheel_3953226) — Flaticon (see source page for author).
- [Settings](https://www.flaticon.com/free-icon/settings_9461943) — Pop Vectors / Flaticon.

## Panel Wave (0.1.21)

Original generic overlay code uses the native KDE Plasma 6.3.6 panel and system tray structure; no additional icon artwork is copied. References: https://invent.kde.org/plasma/plasma-desktop/-/tree/v6.3.6/containments/panel and https://invent.kde.org/plasma/plasma-workspace/-/tree/v6.3.6/applets/systemtray ; Qt Quick ShaderEffectSource and Item.grabToImage documentation.

## Panel Wave V2 (0.1.22)

Native applet container hover observers and explicit screen geometry follow the Plasma 6.3.6 panel containment API. The geometry/observer simulation in docs/panel-wave-v2-simulation.cjs is a snapshot of the tested QML JavaScript functions, with mock applets; it is not a KDE or Qt integration test.

## Bundled sound collections (v0.1.36)

The original upstream archives are included verbatim under `pars_motion/sound_packs/` as separately licensed works, not GPL relicensed:

- Dream Sounds: Harmony 2 2.0.5 — Gianmarco Gargiulo, CC BY-SA 4.0 International. https://www.pling.com/p/2134858/ . Original README and license are included inside the archive.
- FreeDawn White 1.25 — Spiral Flute, CC0 1.0 Universal. Original ReadMe and license are included inside the archive.
- Modern Minimal UI 1.2 — cadecomposer, CC BY-SA 4.0 International. https://github.com/cadecomposer/modern-minimal-ui-sounds . Original README and license are included inside the archive.

Enchanted and Smooth are NOT bundled: their redistribution permissions were not established. Users can import their own copies, retaining documentation. The manager does not download or redistribute other themes. Personal themes are created locally from the user's selected sound files; source licenses remain applicable to those files. The app itself remains GPL-3.0-or-later.

The bundled Pars SDDM themes and original generated design assets are the previously supplied Pars SDDM Collection 1.0.2. They are included for this project without changes to the theme QML or artwork.

The v0.1.103 `white-eyes`, `white-head-pure` and `white-side-cheetah` assets are original project-specific mascot illustrations prepared for Pars Motion. They are not official Pardus logos, are not copied from an upstream Pardus brand package, and should not be presented as official brand artwork. The existing user-supplied mascot variants remain unchanged.
The GRUB V8 distribution glyphs are original geometric pictograms generated by `tools/generate_grub_v4.py`; they are not reproductions of official Pardus, Linux, GNU, Debian or Windows logo artwork. No external logo or font assets were added for this revision.

## Japanese Wave Collection (v0.1.56)

Blue Breaker, Foam Twins and Kanagawa Crest are original vector redraws informed by the three user-supplied wave references. Only the wave silhouettes and foam/color vocabulary are interpreted. The reference photographs, background scenery, typography and other elements are not embedded in the distribution. The artwork is expressed as the shared vector/palette source in `pars_motion/wind_native/` under its existing license.

## Modular Glass V13

The Default layout adaptation and original test fixture excerpts are derived from KDE Control Station 2.11.0 by Eliver Lara and contributors, GPLv3 (https://github.com/EliverLara/kde-control-station). The fixtures contain source only, not installed user configuration. The complete upstream applet is not redistributed.

## Frame-clock panel scheduling (0.1.92)

Uses Qt Quick FrameAnimation (Qt 6.4+) for active imperative panel motion, and existing Kirigami.Icon source properties for the optional direct native-icon mirror. References: https://doc.qt.io/qt-6/qml-qtquick-frameanimation.html and https://doc.qt.io/qt-6/qml-qtquick-shadereffectsource.html . No new third-party artwork or runtime service is bundled.

## Pars Progress (0.1.95)

Three bundled Parsu artwork variants and the nine Galaxy-style boot mascot variants are based on images supplied for this project. The nine supplied mascot images are converted to transparent RGBA PNG assets for the selector and Plymouth preview; no unrelated product artwork is fetched from the Galaxy Store. A user-selected custom image is copied to the user configuration directory, converted to RGBA PNG by Qt, and processed locally. The 61 progress frames are generated with the Python standard library; no Pillow or CairoSVG runtime dependency is introduced. Native Plymouth two-step and its dialog artwork are used from the locally installed distribution packages; they are not redistributed in this archive. The preview is illustrative; verify the final theme on the target machine before persistent activation.

The GRUB V9 revision changes only generated theme geometry and locally generated PF2 terminal metrics. It introduces no external fonts, logos, or runtime services. V8 artwork remains unchanged and is retained as a separately managed revision.


## User-provided GRUB reference artwork (v0.1.107)

The Pars Motion and Pars Motion Secure GRUB theme header/background/footer compositions are derived from screenshots supplied by the project user for this project. No third-party logo/font artwork was introduced for these two compositions.
