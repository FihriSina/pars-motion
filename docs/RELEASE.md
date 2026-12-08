# v0.1.132 — render-synchronised Control Station click motion

The Control Station compact icon previously used a generic `NumberAnimation` to advance its open/close progress. Dock Wave already uses a render-synchronised `FrameAnimation`, while the Control Station icon's own click transition did not. v0.1.132 moves only that icon timeline to `FrameAnimation`.

The new clock runs only while the icon is opening or closing. It interpolates from the last presented progress value to the requested endpoint using the existing duration scaling and linear progress timeline. Rapid reversals therefore continue from the current phase rather than restarting. The existing geometry equations, styles, colors, custom artwork, and reduced-motion preference are unchanged. A single `PARS_MOTION_CONTROL_MOTION` journal record is emitted at transition completion with the frame count, elapsed duration, and smoothed frame interval; there is no per-frame logging.

Dock Wave is not modified by this release. Its 144 Hz clock, placement logic, panel layout, and launcher morph remain unchanged. The Control Station's application/popup open behavior is also unchanged; only the icon artwork's transition clock is changed.

Verification in this build environment is limited to the targeted Python tests, source checks, Python compilation, shell syntax, and package/archive integrity. PyQt6/Qt Quick is not installed in the build environment, so native QML compilation and live Plasma visual verification must be completed on the target Pardus system.
