# Appearance manager

Pars Motion changes appearance preferences for the current user only. It does not install a Plasma Global Theme and does not replace panel layout, pinned launchers, or desktop containment settings.

## Recommended profile

| Component | Recommendation | Source |
|---|---|---|
| Icon theme | Tela | KDE Store item #1279924 |
| Cursor theme | Material Cursors | KDE Store item #1346778 |
| Window decoration | User-selected item | KDE Store item #2132516 |
| Plasma style | Ant-Dark | KDE Store item #1464321 |
| Qt application style | Darkly | GitHub: Bali10050/Darkly |
| GTK theme | Graphite-Blue-Light-Compact | GitHub: vinceliuice/Graphite-gtk-theme |
| KDE color scheme | Any installed `.colors` scheme | Local discovery |

The window-decoration page title for #2132516 could not be independently verified in the build environment. Pars Motion preserves the exact user-supplied URL and displays the item ID rather than inventing a name. Ant-Dark is identified as the Plasma style at #1464321. After the user installs the window decoration from KDE Store, the Refresh action scans installed Aurorae window decorations; the KCM Manage button opens KDE System Settings for decorations not exposed as Aurorae packages.

## Icon theme and animation overlays

The active icon theme remains the source for application icons. Pars Motion does not replace the Dolphin, Konsole, or System Settings application artwork. It adds small motion overlays: a folder/document accent, a terminal cursor, and a rotating accent gear detail. This allows Tela or another selected icon theme to remain visible.

## GTK theme installation

The one-click user-level installer installs Tela, Tela Circle (required/recommended by Graphite GTK), and Graphite Blue Light Compact. The Graphite installer supports destination, blue color variant, light color variant, compact size, and optional libadwaita integration. Before enabling the libadwaita link, Pars Motion backs up the existing GTK4 CSS/assets paths in the reversible appearance backup.

Graphite GTK build requirements include GTK 3.20+, `gnome-themes-extra`, the Murrine engine, and `sassc`. The app does not install OS packages or use sudo for these user-level theme installs. If a dependency is missing, installation reports the missing command and stops.

## Custom animation accent

`pars-motionrc` → `[Appearance]` → `AccentColor` stores either `auto` or a `#RRGGBB` value. `auto` follows the KDE accent color. A custom value affects Pars Motion animation overlays only; the Dolphin folder palette remains separately selectable. The KDE color scheme selector changes the actual KDE color scheme.

## Cursor scroll indicator

Material Cursors remains the base cursor theme. Capsule Scroll Smooth Morph uses the native KWin 6.3.6 Wayland effect, not an ordinary application hook. Appearance controls detect existing effects, verify their loaded state over D-Bus, and enable/disable them without rewriting the cursor theme. Login activation is separate and opt-in. The capsule retains the approved grey/turquoise design and 220 ms transition. Disable it before upgrading KWin. The optional local build is separate from installing the app.

## User-level and privileged operations

- Selecting installed themes, applying user appearance preferences, custom accent changes, and controlling an already installed Capsule Scroll effect do not use sudo.
- Installing Tela/Tela Circle/Graphite uses Git and writes only into the user's XDG theme directories.
- Installing KDE Store assets is handled by KDE Store/System Settings and is not silently downloaded by Pars Motion.
- System package installation, if needed for build dependencies or Darkly, remains a separate administrator action.
