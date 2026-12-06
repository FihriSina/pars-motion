# Dolphin Sidebar V1 - target validation candidate

Six sidebar-only profiles: Apple Light Pastel, Apple Dark Graphite, Fluent
Light Acrylic, Fluent Dark Acrylic, Apple Aqua Colorful and Hybrid Modern
Glass. System appearance remains available. Selection accent is independent:
16 named Apple-inspired, Fluent and Pars colors plus the profile's own color.
The underlying native icons remain as installed; this is not a per-place icon
replacement or a claim of exact Apple rendering.

In Pars Motion, Appearance > Dolphin sidebar: choose the profile and accent,
press Save sidebar, then Open saved Dolphin. The application menu also has
**Dolphin - Pars Sidebar** (separate desktop entry). It uses the actual installed
Dolphin executable. The original launcher, default file manager, DBus service,
bookmarks, dolphinrc, global Qt/KDE theme, icon theme, other effects and the
back/forward/view toolbar are not edited. No open window is interrupted.

```sh
pars-motion dolphin-sidebar list
pars-motion dolphin-sidebar set apple-graphite --accent apple-blue
pars-motion dolphin-sidebar launch
pars-motion dolphin-sidebar status
pars-motion dolphin-sidebar off
```

The --new-window flag prevents reuse of an old unstyled process and skips
Dolphin's automatic saved-session restoration for that launch. The original
launcher retains ordinary session behavior. Off removes the style argument
from future launches. No Plasma/KWin restart is needed.

Dolphin 24.12.3, 25.04.0/25.04.3 and 25.08.3 expose PlacesPanel, a
KFilePlacesView subclass. The 25.04.3 main window constructs it inside placesDock;
Qt supports -stylesheet at QApplication startup. Generated QSS targets only
PlacesPanel, never QListView globally or the toolbar. One static gradient,
rounded frame and native palette. Native KIO's custom delegate can use the
base style for selection painting, so exact row appearance and compatibility
with Nordic/Darkly depend on live Qt/KIO. Existing compositor translucency is
required to see the real backdrop; no independent acrylic blur is added.
No new GPU effect, capture, timer, background daemon or compiled module.

Preferences live in XDG_CONFIG_HOME/pars-motion-dolphin-sidebar/profile.json;
generated digest-named QSS files live in the styles subdirectory. Unknown
profile, accent, linked/oversized/corrupt files, unexpected style content and
unreviewed Dolphin versions are refused. No root or extra dependency needed.

Reviewed source URLs:
- https://github.com/KDE/dolphin/blob/v25.04.3/src/panels/places/placespanel.h
- https://github.com/KDE/dolphin/blob/v25.04.3/src/dolphinmainwindow.cpp
- https://github.com/KDE/dolphin/blob/v25.04.3/src/main.cpp
- https://github.com/KDE/kio/blob/v6.13.0/src/filewidgets/kfileplacesview.cpp
- https://github.com/qt/qtbase/blob/v6.8.2/src/widgets/styles/qstylesheetstyle.cpp

Core tests cover profile persistence, scope, contrast, argument and filesystem
safety. Added GUI tests exercise a Qt fixture, not actual Dolphin. Target visual
verification and measured power are outstanding.
