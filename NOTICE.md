# Credits and licensing

Pars Motion's original Python and QML code is provided under GPL-3.0-or-later, subject to the copyright and license notices of any upstream source to which the patches are applied. The project does not include KDE's full QML packages or any third-party font.

The patch anchors target the KDE Plasma 6.3.6 sources below. Generated adaptations of KDE's installed default compact representation retain its original SPDX/copyright header. Do not remove upstream notices when redistributing modified packages.

- [KDE plasma-desktop, v6.3.6](https://invent.kde.org/plasma/plasma-desktop/-/tree/v6.3.6): task manager and default compact representation (GPL-2.0-or-later).
- [KDE plasma-workspace, v6.3.6](https://invent.kde.org/plasma/plasma-workspace/-/tree/v6.3.6): clipboard and clock (GPL-2.0-or-later).
- [KDE plasma-pa, v6.3.6](https://invent.kde.org/plasma/plasma-pa/-/tree/v6.3.6): volume (GPL-2.0-only OR GPL-3.0-only OR KDE-accepted GPL).
- [KDE plasma-nm, v6.3.6](https://invent.kde.org/plasma/plasma-nm/-/tree/v6.3.6) and [BlueDevil, v6.3.6](https://invent.kde.org/plasma/bluedevil/-/tree/v6.3.6): network and Bluetooth (LGPL-2.1-only OR LGPL-3.0-only OR KDE-accepted LGPL).
- [KDE Control Station](https://github.com/EliverLara/kde-control-station/tree/plasma6), by EliverLara and contributors: optional integration with an already-installed package; not bundled or required.
- [KDE Plasma widget documentation](https://develop.kde.org/docs/plasma/widget/) and [Plasma scripting documentation](https://develop.kde.org/docs/plasma/scripting/).

Google Sans is an optional user-installed font. Its availability is detected with Fontconfig; no font files are included. Pars Motion is an independent project, not an official KDE, Pardus, Google or Apple product. Names are used to identify compatibility and integrations.

## Capsule Scroll native component

The independent KWin 6.3.6 effect is bundled as source under `pars_motion/capsule_native/` with its GPL-2.0-or-later license notice. It is built and installed only on explicit request, and links against KWin. The manager remains GPL-3.0-or-later.
