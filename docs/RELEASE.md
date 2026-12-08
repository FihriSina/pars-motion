# v0.1.131 — reduce insignificant Dock Wave replica updates

The v0.1.130 target report showed that the placement solver was a small part of placement time, while applying replica properties accounted for most of the measured placement duration. v0.1.131 therefore adds a very small subpixel deadband for animated X and scale properties and reports per-property write counts. Y remains exact so panel geometry changes are not hidden. The 144 Hz FrameAnimation clock and placement equations are unchanged.

The solver also avoids filling cached crowded-layout metadata arrays unless a crowded fit retry is actually needed. This is a common-path allocation/write reduction; it does not alter the fit equations.

The new counters are diagnostic. Verify the actual CPU effect and visual smoothness on the target Plasma 6.3.6 Wayland session with the included read-only three-phase sampler.
