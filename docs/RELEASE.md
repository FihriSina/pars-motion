# v0.1.127 — active panel profiling and lower geometry synchronization overhead

The v0.1.126 live measurement showed that idle recovery is low, but Plasma CPU rises during continuous panel hover. v0.1.127 adds bounded QML timing counters so the next real-session report can distinguish pointer sampling, group discovery, and placement work. It does not write per-frame journal messages.

Moving-pointer group discovery is spaced at 128 ms, settled discovery at 256 ms, and task-copy synchronization at 96 ms. The native FrameAnimation clock and pointer sampling remain unchanged, preserving the existing 144 Hz motion path. Tray-focus and pointer-observer diagnostics are less chatty.

The new measurements are diagnostic, not proof of a CPU improvement. Verify with the included three-phase panel performance sampler on the target Plasma 6.3.6 Wayland session.
