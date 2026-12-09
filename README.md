# Pars Motion 0.1.164 - bounded duplicate-window startup checkpoint

The 0.1.163 live log showed two pending Zen Browser windows with the same generic caption on desktop 1; the last emitted report was at 2.176 s, not a final inventory. Retain exact-title and uniquely remaining generic-caption matching. For unresolved duplicate targets only, add one non-repeating 8-second KWin startup checkpoint using a single-shot timer. It reuses the original observer's claimed/retired windows and applies at most one placement per window; it does not retry a placed window, start another automatic restore, poll geometry, or guess between indistinguishable generic captions. Pending duplicate windows can also be reconsidered on frame/client geometry, activation or output events when their caption, readiness or output changed. Log report elapsed time, checkpoint status and readiness. Existing 30-second observation budget, manual apply, proportional screen mapping, application launch ownership, user movement safeguards and persistent-rule behavior remain unchanged. If both captions remain generic or are not the recorded titles, placement can still remain unresolved. Live KDE/Zen validation is required; no guarantee of zero startup motion.

# Pars Motion 0.1.163 - remaining browser window and asynchronous geometry verification

Recover a uniquely remaining duplicate window whose caption is the shared application suffix of every saved title (for example, Zen Browser) when every sibling slot has been identified by an exact title, only one unmatched candidate remains on the correct output and a saved sibling/target desktop, and no external reassignment or interactive move has retired it. It may move to its saved desktop and receive a single geometry request. Existing desktop-aligned fallback remains intact. Duplicate windows with explicitly unready surfaces wait for readiness. Log asynchronous frame-geometry readbacks during the existing 30-second login interval, distinguishing pending, confirmed, changed-after-confirmation and user-controlled results; do not repeat geometry requests. The `unverified_geometry` field distinguishes an issued request from confirmed placement. Existing proportional screen mapping, KDE app-launch ownership, snapshots and autostart remain unchanged. A newly opened generic window during the observation interval could be mistaken for the sole remaining saved window; exact identity cannot be proven from a generic caption. No continuous timer, extra restore pass, persistent rule, or browser data change. Live KDE/Zen testing is required; a compositor/client can still cause transient movement.

# Pars Motion 0.1.162 - desktop-aligned duplicate-window recovery

A duplicate window assigned externally to its unique saved desktop is no longer automatically discarded. Exact titles win; an unmatched window may receive a single geometry-only placement only when all sibling slots are successfully claimed, one candidate remains, and its desktop/output match the saved slot. Interactive movement and incompatible or subsequent different desktop assignments still prevent placement. KWin does not identify the source of a desktop-change signal; a manual assignment to the saved desktop during the login interval may also allow this geometry-only placement. Existing relative geometry scaling is unchanged. Logs include saved/current screens and saved, requested and immediate assigned window geometry. This does not recover browser tabs or create windows. Live KDE/Zen validation is required.

# Pars Motion 0.1.161 - late-window observation and diagnostics

Extends the login-only observation budget from 8 to 30 seconds. Existing unique-title matching for duplicate application windows, per-window retirement, and external desktop/interactive-move protection are retained. Additional KWin readiness, visibility, role and eligibility signals can reconsider an unmatched window. The result includes bounded local `observed_windows` diagnostics for saved application identities (first/last seen time, title, eligibility and retirement reason). No geometry polling, KWin timer, additional restore attempt, persistent rule, or application launch is introduced. Manual Apply stays one-shot. A missing browser window must still be restored by KDE/the browser; this release does not manufacture new browser windows or alter browser data. Existing snapshots, autostart and all unrelated features are retained. Live KDE/Zen validation is required.

# 0.1.160 - event-based login placement

Fix literal escaped newlines in the managed KDE autostart file. Existing installations must run `pars-motion window-layout repair-autostart --yes` to repair the owned file and update its digest without recapturing the layout. During an eight-second login observation, KWin window and identity events can place a matching window at most once. No KWin timer, repeated geometry enforcement, application launch, or persistent rules. The observation wait is in a separate Python process; manual Apply is still one pass. Ambiguous duplicate titles are left alone. Matching manual launches inside this brief login interval may also be placed; after the interval they are not. Browser session restoration remains the browser/KDE responsibility. Live testing remains required.

# 0.1.159 - one-pass login placement

Session mode now runs a single synchronous placement pass at KDE phase 2, with no catch-up timer, no second automatic attempt and no application launching. Already correct desktop/output assignments are not rewritten. Temporary KWin scripts are unloaded immediately after evaluation; at most one short journal delivery retry follows. Late windows can be placed explicitly with `pars-motion window-layout apply --yes`. Existing layouts and the Reveal implementation are unchanged. Zen and other applications remain responsible for restoring their own windows and content. Live KDE validation is required.

# 0.1.158 - consolidated update

The working 0.1.157 implementation is carried forward unchanged. Floating borderless windows retain their content geometry; eligible snapped, maximized or corner-contact windows reclaim the hidden titlebar area. The existing Aurorae SVG theme and controls are retained. Updating the package alone does not rebuild or replace an active verified Reveal overlay, change saved window layouts, or modify graphics and boot settings. No reapply or session restart is needed solely for this update. The optional Reveal backend remains experimental; see `docs/TITLEBAR.md`.

# 0.1.157 - Pars Reveal corner contact

Borderless Wayland windows that meet two perpendicular output edges can reclaim the titlebar area even without a KWin tile association. Floating windows retain fixed geometry. The local Qt-only bridge is built and tested in a separate process before the verified override is replaced. See `docs/TITLEBAR.md`.

# 0.1.156 - Reveal blur mask and edge diagnostics

Hidden non-maximized borderless headers clear the decoration mask. `pars-motion titlebar inspect` reports actual KWin tiling and edge contact without changing windows. Upgrade the existing override with Appearance Save and apply, then log out and in. See `docs/TITLEBAR.md`.

# 0.1.155 - adaptive Reveal and simpler controls

Floating borderless windows retain their content geometry while the entire header fades/slides. Snapped or maximized windows may reclaim the titlebar space. In Appearance, use one enable checkbox and Save and apply; the previous staged version is backed up and local QML parsing is automatic. Logout/login required. See [docs/TITLEBAR.md](docs/TITLEBAR.md).

# 0.1.154 - Reveal settings and session placement

Active managed Aurorae settings can now be edited and staged for next login. Normal borderless windows can use full collapse when maximized-only is disabled. KDE owns launching applications; the short 3.5-second layout catch-up never moves an already placed window again. See docs/TITLEBAR.md and CHANGELOG.md. Live testing is required.

# 0.1.153 - experimental full titlebar collapse

Appearance > Pars Reveal adds a full-header option for maximized Aurorae windows, retaining original buttons and artwork. A 3 logical pixel hover strip remains, and content changes size once at each transition. The fixed-height mode remains available. Logout/login and local QML compatibility checks required. See [docs/TITLEBAR.md](docs/TITLEBAR.md).

# 0.1.152 — Aurorae visual-only Reveal prototype

Appearance → Pars Reveal now targets the existing Aurorae SVG theme. Only title text and buttons slide/fade; the reserved strip remains to prevent resizing the application. Explicit compatibility and local QML syntax check required; enable/disable takes effect after logout/login. See [docs/TITLEBAR.md](docs/TITLEBAR.md). No automatic theme change.

# 0.1.151 — safer session restore

KDE alone launches applications, including PWAs. Pars Motion applies geometry once with a brief late-window catch-up, adapting saved positions to current logical output sizes. Old snapshots are preserved. A closed window is forgotten when the layout is saved again. The previous launch-missing-apps flag is disabled to avoid duplicates. Reveal permits an explicit verified activation when KWin environment access is protected but the session plugin path is present. It remains experimental.

# Pars Reveal (0.1.150, experimental)

Optional animated titlebar: Appearance → Pars Reveal. Build and check the module before enabling; previous decoration is restorable. See [docs/TITLEBAR.md](docs/TITLEBAR.md). The normal application upgrade does not activate it.

# Window layout — safe multi-window session restoration (0.1.149)

Session mode now matches restored windows one-to-one. Exact window titles and desktop-entry identities are preferred; saved instance order is stronger than temporary startup geometry. A single restored browser window is no longer moved into another saved window's slot.

- Multiple windows from the same app remain separate. Distinct PWA desktop entries remain separate from their parent browser.
- If the optional missing-app launch is enabled, Pars Motion starts an app only when KDE restored none of its windows, and starts it once. It never launches a second copy just because one of several windows is missing. The app itself must restore its additional windows, tabs and documents.
- No KWin keyboard shortcuts, Super-key bindings, virtual desktop definitions, GRUB, Plymouth, initramfs or browser profile settings are changed.

# Pars Motion 0.1.140 — integrated quiet boot and shutdown display control

- Fixes the V9-only terminal helper migration that could block a V10 GRUB theme activation after the 0.1.138 theme staging step. Only the exact known 1,401-byte helper is adopted; edited or unknown files remain refused.
- Makes the selected Standard / Full HD dropdown row readable in both dark and light UI palettes with explicit foreground/background contrast for selected and hover states.
- Preserves the current GRUB theme and Plymouth mascot during app upgrade. Applying the new V10 theme remains explicit and does not trigger a reboot.

# Pars Motion 0.1.138 — GRUB timeout bar and quiet boot/shutdown status

- Adds the native GRUB `__timeout__` progress bar to all 12 available theme profiles (10 main themes and two reference themes) in Standard and Full HD layouts. It fills during the existing five-second automatic boot countdown; the timeout value and boot entries are unchanged.
- Introduces immutable V10 theme assets and a guarded V9-to-V10 migration. Existing V9 themes remain on disk for rollback; the active theme is not changed by the application upgrade.
- Changes Pars Progress kernel arguments to show only systemd errors (`systemd.show_status=error` and `rd.systemd.show_status=error`) while retaining kernel error visibility and the existing Plymouth splash. Previously issued `auto` arguments remain recognized for safe restore.
- Adds an explicit, rollback-backed quiet-status helper for the exact previously adopted Plymouth drop-in. It verifies the GRUB diff, preserves the selected theme and Turkish locale, updates the adopted rollback checksum, and never edits initramfs or reboots.
- Does not change the selected Plymouth mascot, initramfs, boot timeout, SDDM, panel effects or GPU configuration during app upgrade. The user explicitly applies the V10 GRUB theme and quiet-status helper.

# Window layout — generic multi-application session restoration (0.1.148)

Session mode captures all eligible normal KDE application windows through KWin. It is application-agnostic: browser windows, detached tabs, installed web apps/PWAs and ordinary desktop applications are identified by desktop-file ID, with window class/resource identity as a fallback. Multiple windows from the same application are saved separately.

- **Session mode:** replaces the previous snapshot with the windows open when Save is clicked, then applies their positions once after KDE session restoration.
- **Save separate windows from the same app:** enabled by default; detached browser tabs and other same-app windows are stored independently.
- **Launch applications missing from the restored KDE session:** optional. When enabled, Pars Motion starts missing applications through their XDG desktop entries and waits for their KWin windows. It uses no Zen/Brave-specific code. If `gtk-launch` is unavailable, a validated desktop `Exec` entry is used without a shell.
- **Application content:** Pars Motion restores window geometry only. Each application must have its own previous-session restore enabled to recover documents, browser tabs, URLs and PWA state.
- **Forget closed windows:** close windows you no longer want restored, then click Save again. The new snapshot replaces the old one. One-shot session mode does not apply old positions to later manual launches.
- **Persistent KWin rules:** remains a separate opt-in mode for unique app identities. It is not recommended for multiple detached windows from the same application.
- Restoration is bounded; missing applications/windows are reported rather than blocking login indefinitely. No continuous background polling service is installed.

# Pars Motion 0.1.114 — Wayland window layout

Save and restore application window position, size, virtual desktop and output on KDE Plasma 6.3.6 Wayland. The feature uses KWin's scripting API to capture current normal windows and reversible KWin Remember rules to place them when the matching applications open. It does not launch or close applications and does not change KDE's session restore policy.

# Pars Motion 0.1.113 — automatic KDE lock-screen wallpaper sync

When a Pars SDDM login theme is applied through Pars Motion, its bundled background is also synchronized to the KDE Plasma lock screen. All nine Pars SDDM themes are supported. The wallpaper is copied to the user's local data directory and selected through `kscreenlockerrc`; the KDE lock-screen QML, password authentication, user avatar, clock, lock timing, and power actions are not modified. The first managed sync records only the three wallpaper-related KConfig values. Restoring the previous SDDM theme restores those values, while preserving unrelated or externally changed settings.

Useful commands:
- `pars-motion lockscreen-theme status`
- `pars-motion lockscreen-theme sync` (uses the current Pars SDDM theme)
- `pars-motion lockscreen-theme sync pars-flow-pure`
- `pars-motion lockscreen-theme restore`

Changing a Pars theme from the Pars Motion Login Screen page synchronizes the lock-screen wallpaper automatically. Installing the theme collection also synchronizes the currently active Pars theme. If you change SDDM outside Pars Motion, run `pars-motion lockscreen-theme sync` to synchronize the current theme. No SDDM restart, logout, reboot, or authentication-policy change is required; the next lock-screen invocation reads the updated wallpaper setting.

# Pars Motion 0.1.112 — terminal-only text-free wallpaper

This maintenance release is intentionally limited to the two screenshot-reference themes.

- `Pars Motion` and `Pars Motion Secure` now ship separate Standard and Full HD `terminal-background.png` assets with the baked-in branding and keyboard hints removed.
- Their normal boot menus continue to use the original branded `background.png` without any visual change.
- Their `c` and `e` terminal modes use the text-free image so command text is not printed over the wallpaper's baked-in title or keyboard labels.
- The other ten GRUB themes are unchanged.
- The live helper and QEMU preview select the terminal wallpaper only for these two profiles.
- Exact v0.1.111 migration is supported for an already staged reference theme; unrelated or modified files are not overwritten.

# Pars Motion 0.1.111 — GRUB terminal background fix

This maintenance release fixes the missing theme background in the disposable GRUB terminal tests without changing the main menu artwork.

- The QEMU test ISO now explicitly loads the selected theme's background into `gfxterm` and loads `gfxmenu` before displaying the menu.
- Temporary `preview.cfg` files use the same setup.
- `c` can use the existing theme terminal-box and palette. `e` uses the same wallpaper and readable text colors; the built-in GRUB entry editor cannot host the full gfxmenu terminal widget.
- All existing menu artwork, menu geometry, boot entries, the active Azure Modern V9 theme and persistent host GRUB settings are preserved.

# Pars Motion 0.1.110 — sharp GRUB artwork and themed terminal views

This maintenance release fixes the two reported GRUB problems without redesigning unaffected boot menus.

- Reference-theme background cleanup now inpaints only the masked panel region at full source resolution. The supplied logo, title, subtitle, footer and untouched wallpaper pixels are no longer blurred by a whole-image downscale/upscale pass.
- All 12 GRUB themes, in Standard and Full HD, now include a palette-matched terminal-box for both `c` (command line) and `e` (edit) screens.
- The gfxterm text layer uses a transparent black background so the theme wallpaper and terminal glass panel remain visible behind the text.
- The QEMU test harness uses the same theme-specific terminal colors as native activation.
- Existing menu layouts, boot entries, Azure Modern V9 selection and prior theme assets are preserved unless explicitly selected by the user.

# Pars Motion 0.1.106 — Safe migration from the observed V6 GRUB state

This maintenance candidate recognizes the exact V6 Azure Modern Full HD GRUB drop-in observed on the target system. It does not relax validation for other overrides. It allows the already-QEMU-validated V9 theme to be explicitly activated with the existing transactional backup, candidate generation, non-visual comparison and rollback protections.

# Pars Motion 0.1.105 — First system keyboard layout in QEMU GRUB preview

The disposable QEMU GRUB test now imports the first enabled keyboard layout from KDE (`~/.config/kxkbrc`), falling back to `/etc/default/keyboard`. It compiles a GRUB `.gkb` keymap and loads it only inside the temporary VM. The host GRUB configuration, EFI variables and keyboard settings are not changed. If the layout/compiler is unavailable, the test reports that condition; it does not claim a successful remap.

After installation, run `bash "${XDG_DATA_HOME:-$HOME/.local/share}/pars-motion/app/pars-grub-vm-test.sh" azure-modern standard` for a disposable QEMU test that fits more laptop displays. Use `fullhd` if you want to inspect the 1920 × 1080 profile. The test requires QEMU, GRUB build tools, xorriso and mtools; keyboard remapping additionally requires `grub-kbdcomp`, `ckbcomp` and `grub-mklayout`.

---


This development candidate centers the GRUB title, subtitle and menu as one horizontal group, enlarges the separate `c`/`e` terminal font, adds a larger descender reserve, and darkens the Azure terminal message background. V9 is staged separately; V8/V7/V6/V5/V4 migration and restore paths remain recognized. The QEMU test script exercises the menu, long recovery entries, editor and command line without rebooting the host. No GRUB/Plymouth activation occurs during application installation. Target-native validation is still required; this is not a stable-release claim.

After installation, run `bash "${XDG_DATA_HOME:-$HOME/.local/share}/pars-motion/app/pars-grub-vm-test.sh" azure-modern fullhd` for a disposable QEMU test (no host reboot or disk writes). It requires QEMU, GRUB build tools, xorriso and mtools.

---

# Pars Motion 0.1.102 — Preserve GRUB locale

Plymouth activation preserves an existing native GRUB language block when C.UTF-8 generation omits it. Any unrelated change remains a hard error. No reboot is triggered.

# Pars Motion 0.1.100 — Accessible interaction colors

The desktop UI now uses a shared dark/light token palette, clearer dropdown chevrons, visible keyboard focus, and distinct hover, pressed, selected, disabled, primary, secondary, and destructive states. Color is not the only state cue: selected items also use borders, checks, or labels. The visual system is static and adds no timers or background work.

The palette targets WCAG guidance of 4.5:1 for text and 3:1 for meaningful control indicators. Actual Qt/Plasma rendering must still be checked on the target machine.

# Pars Motion 0.1.99 — Simpler GRUB workflow

Install or update as your normal desktop user with `bash install.sh`. Installing the application does not change GRUB, Plymouth, initramfs or EFI settings.

## Boot menu (GRUB)

Open **Boot menu (GRUB)** and click the card for the design you like. **Larger preview** opens a bigger sample only; it does not change system settings. The selected card shows a **Selected** marker. Use the fixed **Apply selected design** button at the bottom to back up the current settings and save the design for the next startup. Pars Motion does not restart the computer automatically. Use **Clear selection** to cancel a pending choice.

**More options** contains screen resolution, a one-time test that does not change the permanent theme, and restore to the previous GRUB appearance. Keep the recommended Standard resolution if unsure. After preparing the one-time test, restart, press `c` in the GRUB menu, enter the displayed `source` command and press Enter; use Esc to return. The result dialog includes a copy control for the command.

## Boot animation

Choose the white line-art, golden or cream Parsu, or upload your own PNG/JPG/WebP/BMP image. The preview shows its detected glow color. The matching glow strengthens across the 61 progress-linked frames. Select **Enable boot screen** (or **Update selected logo** when already active) to prepare and verify the boot animation. The new screen appears at the next startup; no automatic restart occurs. **Return to previous boot screen** is shown when a managed backup is available.

Basic compatibility is checked automatically. **Advanced information and actions** contains the optional status refresh and technical theme/kernel details. A complete safety check still runs before any system file is changed. Recovery entries, fallback kernels, the verified rollback journal, the native Plymouth dialogs and all previous GRUB/Plymouth safeguards remain in place. No feature was removed; infrequently used operations are simply grouped under Advanced options.

The gallery previews are illustrative, not screenshots of a live boot. Native GRUB/Plymouth rendering and Qt interaction still require verification on the target computer.

---

# Pars Motion 0.1.96 — Selectable Plymouth mascot and GRUB V7

Install with `bash install.sh` as the normal user. Installation itself does not activate boot changes. Reopen Pars Motion, choose your GRUB theme and Full HD, and explicitly apply V7 (a separate staged path). For an offline native GRUB check, run `bash pars-grub-vm-test.sh azure-modern fullhd`; its GTK backend uses `gl=off`. Inspect `c`/`e`, especially `g`, `p`, `q`, `y`, `j`. V7 keeps V6 menu artwork and adds padding to terminal PF2 metrics.

In GRUB Themes → Boot animation, choose the white line-art, golden or cream Parsu, or upload a PNG/JPG/WebP/BMP image. The preview reports the detected dominant color; the soft matching glow strengthens with Plymouth's estimated boot fraction. Your selection is saved per user, and each generated 61-frame theme is content-addressed and independently verified. Enable Pars Progress to use the black screen and native two-step module, with Plymouth status text hidden beneath the mascot; genuine kernel/firmware errors remain visible, and no boot delay or spinner is added. First activation requires the successful temporary `plymouth.ignore-udev` argument in `/proc/cmdline`. If it is absent, test the option temporarily in the normal GRUB entry before activating; do not include `plymouth.debug` in persistent arguments. Activation adds the tested compatibility argument and quiet error-only status parameters to normal Linux entries, including older normal kernels; recovery entries and fallback kernel images remain untouched. Critical errors, pre-kernel messages, and password prompts are not intentionally hidden. The original spinner option remains available via CLI after restoring Progress. An existing verified spinner journal is retained, with Progress as a separate reversible layer. Restore previous removes the managed parameters and restores the previous configuration and running-kernel image; if the kernel/image has changed externally, restoration refuses rather than writing stale files. Review any error before rebooting.

CLI: `pars-motion boot-splash progress --yes`, `pars-motion boot-splash diagnose`, `pars-motion boot-splash restore --yes`. 91 targeted artwork, Plymouth, GRUB and localization regression tests passed. The full project suite did not complete within the five-minute build-environment limit. Native boot visuals and Qt GUI have not been tested in this environment. The preview is illustrative. The installer, GRUB and Plymouth actions are separate; SDDM and desktop components are unchanged.

# Pars Motion 0.1.93 — GRUB V6 and Plymouth diagnostics

Install as a normal user with `bash install.sh`. The installer does not alter boot configuration. All 20 V6 themes quote global literal values and validate theme grammar and 8-bit RGB/RGBA PNG files before staging. The secondary GRUB background is explicitly set to the verified theme background. Existing V4/V5 files, boot entries, EFI and rollback mechanisms are retained. Run `bash pars-grub-vm-test.sh azure-modern fullhd` on a host with the GRUB/QEMU tools before persistent selection in the app.

Run `~/.local/bin/pars-motion boot-splash diagnose` for administrator-authorized read-only checks of the current initramfs, spinner assets, renderers, preflight and managed image state. Plymouth display/timing remains dependent on early graphics and hardware. 494 core tests passed; actual native GRUB and Plymouth rendering were not run in the build environment.

# Pars Motion 0.1.92 — Fluid panel motion

Before applying on Pardus, run `bash verify.sh --panel-qml`. If it passes, run `bash install.sh` and `~/.local/bin/pars-motion refresh-icons --yes` (or Update icons in the manager). Save your work before this brief Plasma restart. The update preserves settings, artwork, panel layout and boot/login components.

Active panel and task-fallback motion follows Qt's animation frame clock instead of the fixed 16 ms timer. A stopped clock uses 64 ms stationary-hover maintenance or 500 ms idle polling. Native pointer events resume it; idle gaps are excluded from overload measurements. The launcher uses direct expansion signals and a supported native icon mirror, with the prior snapshot path retained for other artwork. Nonessential GPU captures and geometry work are deferred while the launcher morph is in flight. Classic gear artwork is cached and only the hub tint changes per frame.

487 core tests and 282 mock-panel JavaScript checks passed. The 60–240 Hz callback tests are simulations, not measured FPS. Real Qt/Wayland render pacing, CPU/GPU usage and panel behavior still require the target preflight and live test. No new always-running animation or daemon is introduced. Existing GRUB, Plymouth, SDDM, native KWin effects and other features remain intact.

## Previous release notes (historical)

# Pars Motion 0.1.91 — Adaptive panel scheduling

Before applying, run `bash verify.sh --panel-qml` on the target desktop. If it passes, run `bash install.sh`, then `~/.local/bin/pars-motion refresh-icons --yes` (or Update icons in the manager). The latter updates managed sources and briefly restarts Plasma; save your work. The panel layout, selected effects, artwork, colors and native boot/login components are unchanged.

Idle wave, launcher and tray observer polling are reduced to 500, 250 and 1500 ms respectively. Motion retains its 16 ms target; native hover and expansion signals remain immediate. Duplicate wake/frame/discovery work is coalesced. Settled geometry and fallback GPU captures refresh less often; live task status and first captures remain supported. Wi-Fi polling runs only for the visible connected native icon and uses a 5-second fallback plus native icon changes. Task-model signal bursts coalesce into a bounded scan.

Verification: 481 core tests and 280 simulated panel JavaScript checks passed. Real Qt/Wayland rendering, power savings and frame timing on the target remain unverified. This is a load reduction, not a proven diagnosis of the reported stalls. No new background service, boot settings or native KWin changes.

## Previous release notes (historical)

# Pars Motion 0.1.90 — Optional native Plymouth spinner

Install as an ordinary user with `bash install.sh`. Installation itself changes no system boot or SDDM configuration. GRUB V5 and SDDM 1.0.11 are unchanged.

Open **GRUB themes → Boot animation · Plymouth → Check → Enable spinner**. This separate, administrator-authorized operation selects the distribution's installed dark `spinner` theme (native two-step plugin, including the password and message artwork). No new daemon, background process, custom animation engine, package installation, GRUB edit, EFI write, kernel argument change or reboot is performed. The native `plymouth` and `plymouth-themes` packages must already be installed, the running kernel must support splash, and a distinct recovery kernel must be available. See `pars-motion boot-splash status` for the initial check. Only the running kernel, which must be the first normal GRUB entry, is updated.

The candidate is generated by mkinitramfs in a private mount namespace with a staged Plymouth config. A real archive listing and extraction validate the spinner assets, kernel modules, configuration and retention of the previous non-theme member names. The original image and config are saved in root-only `/boot/.pars-motion-plymouth`. A validated candidate is atomically published; failures during commit trigger checked rollback. A different kernel or externally updated image is never overwritten with a stale backup. Restore from the original running kernel via **Restore previous** or `pars-motion boot-splash restore --yes`; use the distribution tool for later kernels. Keep a fallback kernel, do not power off during the operation, and inspect the result before rebooting. Structural checks do not prove that an initramfs can boot on the target hardware.

Plymouth starts only after the kernel begins to boot. GRUB's own pre-kernel Linux/initrd messages remain in the V5 diagnostic handoff; they cannot be replaced by this spinner. A display-mode transition may still occur. Use Esc to see Plymouth boot messages when needed.

Verification: 475 core tests, including 22 Plymouth fixture tests; actual lsinitramfs and unmkinitramfs checked with a disposable compressed CPIO fixture. Native initramfs generation, live Plymouth, target hardware and Qt interaction were not tested in this environment. Sources: https://manpages.debian.org/trixie/plymouth/plymouth-set-default-theme.1.en.html ; https://packages.debian.org/trixie/amd64/plymouth-themes ; https://manpages.debian.org/trixie/initramfs-tools/update-initramfs.8.en.html .

## Previous release notes (historical)

# Pars Motion 0.1.89 — GRUB V5

Run `bash install.sh` as the ordinary desktop user. Installation does not change the active GRUB or SDDM settings. SDDM 1.0.11 is unchanged and does not require reinstalling.

Open GRUB Themes, choose the native resolution and explicitly select a theme (including the same V4 theme to upgrade). Prepare the temporary test and use the printed GRUB console source command before permanent activation. V5 has separate staging directories and recognizes exact V4 overrides for safe migration and restoration. Existing real entries and all nonvisual configuration checks are retained.

Larger, proportional local PF2 fonts, crop-based backgrounds, stronger selection and updated gallery previews cover all ten themes. GRUB fonts remain bitmap-based. The native diagnostic terminal now uses full-screen geometry instead of a floating rectangle; messages remain visible, and the console may still be dark. This is not a spinner or Plymouth implementation. No kernel, initramfs, EFI or Plymouth changes. 453 core tests passed; real GRUB and Qt rendering remain unverified here.

## Historical release notes

# Pars Motion 0.1.88 — GRUB gallery and crisp SDDM glyphs

Run `bash install.sh` as the desktop user, then explicitly update login themes with `~/.local/bin/pars-motion sddm-themes install --yes`. The installer leaves boot and login settings untouched; SDDM preflight runs all 18 local native/mock tests, including SVG decoding, before privileged writes. Current theme and service remain unchanged. Rollback: `~/.local/bin/pars-motion sddm-themes rollback --yes`; unused new SVG assets may remain.

The sidebar now has a dedicated GRUB themes page. Ten cards can be previewed individually without changing selection. Choose a resolution, select a card, and use the page footer or the card Apply action. Enlarged previews are illustrative mockups using the actual theme textures and approximate fonts, not live GRUB captures. The offline browser preview and temporary hardware staging remain available. Native boot checks and actual entries are unchanged; test the selected theme temporarily before activation.

All nine SDDM variants use scalable SVG glyphs and a fixed unboxed status label. Existing icon-only hover and authentication behavior remain. No new continuous animation, shader, or timer. All 449 core tests passed; Qt interaction and live target rendering have not been verified in this environment.

## Historical release notes

# Pars Motion 0.1.87 — Apply routing and GRUB staging

The shared footer applies pending choices on the current page, including GRUB theme and resolution, inline effect colors and changed Control Station glass profiles. Explicit preview/install/restore actions are separate. Unstaged GRUB assets are prepared and validated during activation. The existing confirmation, syntax validation, nonvisual comparison and recovery checks remain in force. No automatic boot changes on app installation.

# Pars Motion 0.1.86 — SDDM icon-only hover

All nine SDDM themes now highlight interactive icons without changing the surrounding button fill. Keyboard focus keeps a distinct outline. Bitmap opacity and glyph color bindings require no shader, animation, or timer. GRUB V4 and all other features are unchanged.

Install the app as an ordinary user using `bash install.sh`. No GRUB or SDDM activation occurs automatically. Apply the SDDM fix separately with `~/.local/bin/pars-motion sddm-themes install --yes`; the existing greeter preflight runs all nine themes twice and refuses writes on failure. See README.tr.md for the full target workflow, recovery paths and limitations.

Ten static GRUB themes, with six new designs and two native asset resolutions. Local Bilge PF2 fonts are used without redistributing fonts. Standard (1024x768) is the default, Full HD is optional with the same bitmap font sizes. In Appearance, prepare a temporary test, test it on hardware, and only then explicitly activate. A strict visual-only candidate comparison, native syntax checks, backups, and interruption journal guard GRUB changes. The original `/etc/default/grub`, existing menu entries, EFI and bootloader installation are not changed. Restore Bilge is available. Live GRUB/SDDM and power consumption remain unverified for this revision.

## Archived: GRUB visual test V3 (0.1.84)

Run `bash pars-grub-vm-test.sh all fullhd` to request 1920x1080 in the disposable VM. If the virtual firmware does not provide this mode, use `bash pars-grub-vm-test.sh all standard` for 1024x768. Compact themes, lighter regular fonts, and native resolution assets; OLED Black is now Graphite Black (same slug). Real GRUB menu entries remain dynamic and can scroll. The VM generates and validates PF2 fonts locally. Host boot configuration and disks are never modified.

## GRUB visual test V2 (0.1.83)

Run `bash pars-grub-vm-test.sh pars-glass` or `bash pars-grub-vm-test.sh all` from the extracted package. Fonts are built locally into the disposable VM ISO. No host disks or boot configuration are modified. Targets 1024x768; live GRUB and fallback resolutions are unverified.

## GRUB preview (0.1.82)

Open Appearance → GRUB themes (preview only), or open `pars_motion/grub_preview/index.html` directly in a browser without installing Pars Motion. The preview is fully offline. The four `themes/*/theme.txt` candidates are **not activated** by the app or its installer. Real GRUB will display only entries in its existing menu; the theme cannot identify installed operating systems independently or remove stale entries. Sample menu entries are illustrative. Optional local configuration import lists static candidate titles, including nested and conditional entries; it never executes them or sends them anywhere. No real bootloader testing was performed. Do not activate on a real computer without VM validation and a tested recovery plan.

# Pars Motion

## v0.1.81 - Restore original Dolphin

Close Dolphin and Pars Motion. Run `bash upgrade.sh`; decline unrelated refresh/native update prompts. The user installer removes the previous Pars Sidebar launcher and its dedicated generated preferences and styles. Open Dolphin from its original menu entry. Control Station V17 and other effects remain unchanged.

## v0.1.78 - Rounded Glass V17 (target validation candidate)

Per-popup 34 logical px rounded frame and matching KDE native shadow for Control Station 2.11.0, preserving the V16 modular cards and layout. Run `bash upgrade.sh`, accept the Rounded Glass V17 prompt. The local Qt6 Quick/QML and KF6WindowSystem development dependencies are required. The helper and KSvg mask are checked before any live file update; incompatible runtime ownership/geometry falls back to the theme-owned frame. No new KWin effect or polling. Restore V16: `pars-motion control-glass on --profile modular --yes`. Actual KDE rendering and power have not been measured.

## v0.1.77 - Modular Glass V16 (target validation candidate)

Restores the native selected icon color pair, reduces the milky fill and improves the directional gradient and single border. V15 migrates transactionally. V14 layout/slider sizing, earlier profiles, Dock Wave and user settings are unchanged. Native theme owns the physical popup corners; no new effect, layer or timer. Live appearance and power remain unverified.

## v0.1.76 - Modular Glass V15 (target validation candidate)

Brighter native AA cards and quieter borders on the V14 layout. Native frame tint is reduced; physical outer corners remain owned by Plasma. No extra blur, mask, shader, native plugin or timer. V14 migrates transactionally; previous profiles, preferences and Dock Wave stay intact. Qt/KDE appearance and energy have not been measured.

## v0.1.75 - Modular Glass V14 (target validation candidate)

Fixes the V13 clipped brightness and volume controls by relaying the real slider size hint through their original 2.11.0 QML wrappers. Only Modular Default opts in. V13 is recognized as an update candidate; previous profiles and layouts are retained. No added timers, layers, blur or native builds. Live Qt/KDE rendering remains unverified.

## v0.1.74 - Modular Glass V13 (validation candidate)

On KDE Control Station 2.11.0, run `pars-motion control-glass on --profile modular --yes`. Choose the existing Default layout to see the redesigned arrangement. This uses the supplied original QML, not a third-party widget replacement. The other four layouts retain their original geometry. Restore V12 using `pars-motion control-glass on --profile cupertino --yes`. The physical popup corners remain theme-owned.


## v0.1.73 - Cupertino Glass V12 (validation candidate)

A selectable, modular glass profile based on the installed Control Station QML. Enable with `pars-motion control-glass on --profile cupertino --yes` or select Cupertino Glass V12 in the Control Station card. `upgrade.sh` asks before applying it. The original layout selection is never changed; the existing Tahoe layout is closest to the reference. For the trial disable experimental refraction (`pars-motion glass-refraction off --yes`). Cards use antialiased native rounded geometry, one native gradient, theme-accent tint, slimmer sliders and pill handles. The enclosing native frame is less dominant at intermediate transparency; 0/100 endpoints remain. Plasma owns the actual outside radius, mask, shadow and blur; this is not pixel-identical macOS, independent per-card compositor blur or true refraction. V11 (`--profile native`), V10 (`--profile v10`) and original (`control-glass off --yes`) remain reversible. All five layouts and user settings remain. Target QML preflight is mandatory; actual rendering and energy are unverified. No new native library is required; Dock Wave V15 unchanged.

## v0.1.72 — Native Glass V11 (validation candidate)

The default glass profile edits the installed original Control Station QML with the reversible transaction. It retains V4 opacity and all five layouts, but leaves the physical outer mask and shadow to the Plasma theme. Qt Quick antialiasing and a restrained native card border replace Canvas/qsb optical rims. Run `pars-motion glass-refraction off --yes`, then `pars-motion control-glass on --profile native --yes`. Use `--profile v10` for the prior optional look. D5 libraries and backups are untouched. Outer radius is theme-dependent; target Qt/KDE validation remains required. Dock Wave V15 is unchanged.

## v0.1.70 — Low Power Optical Glass (validation candidate)

V10 refines the scoped rounded popup to 52 logical pixels, removes outer artwork overflow and reduces rim and slider thickness, preserving the native blur, opacity and five layouts. A separate experimental compositor plugin is available as source, off by default; it reuses the rendered blurred background with a bounded GPU texture, no continuous repaint and conservative mask/output checks. See [experimental refraction and rollback](docs/glass-refraction.md). Real native build, visual and energy verification remain target-only.

## v0.1.69 - Native Rounded Glass (validation candidate)

V9 adds a widget-local KSvg rounded frame with a 36 logical-pixel radius and 16-pixel padding, verified by a real KSvg mask probe on the target before publishing. V4 opacity and existing five layouts remain. The optional qsb tool bakes an analytical GPU bevel shader; when absent, the static Canvas path remains. The shader does not perform actual backdrop refraction: that requires compositor-level integration. The existing KWin blur is preserved. Native shadows and other widgets are not changed.

## v0.1.68 - Optical Glass (validation candidate)

Glass V8 introduces directional optical edge artwork drawn into bounded static Canvas textures, separate connectivity headings (unless the native icon-only choice hides them), and a round native media play/pause background. Sliders are thinner and filled cards retain softer specular highlights. The existing V4 popup bindings, layouts, user colors, transparency endpoints, actions, and rollback remain. Geometry changes repaint the rim; hover/transparency change opacity. The outer decoration has two corner highlights, not a second closed frame. It does not change the actual native window mask or perform optical backdrop refraction. Actual installed QML/KWin rendering needs target validation.

## v0.1.67 — Adaptive Liquid Glass (validation candidate)

Glass V7 changes actual shared card and button geometry, not just tint. Compact cards use 35% corner radii, explicitly rounded cards 43%, and long capsules/rounded icon-only controls 50% of the short edge. The shared button grid uses explicit compact/long cells, reserves space for text, exposes a heading plus status when the compact height permits, and wraps suitable compact labels to two lines. The underlying five native layouts, scale, custom order, actions, user color choices and optional native slider mode remain. Filled cards have a softly lit neutral glass material and a slightly smaller visual inset; Flat/unfilled cards and command status overrides retain their semantics. The exact V4 native frame selector, backgroundHints and opacity bindings and V6 entry animation are preserved (only log revision labels change). Displayed 100% transparency still removes the normal fill and reflection. No extra blur passes, render layers, recurring timers or global theme edits. The physical popup shape/blur mask is still owned by Plasma; V7 does not guarantee the appearance of the design mockup. Upgrade via `bash upgrade.sh`, consent to the glass update, and verify V7 and all five layouts on the real desktop. Use 75–85% transparency to see the glass material. Actual installed QML and KWin rendering require target validation.

## v0.1.66 — Radiant Glass (validation candidate)

Glass V6 preserves the verified native V4/V5 popup recognition, blur and reversible opacity bindings. The duplicate inner rim is removed. Shared cards have a stronger intermediate tint, soft curved highlights, and a brighter single rim; at displayed 100% transparency the normal fill and reflection are still zero. Hard text outlines are removed. Icon state/custom colors and slider color choices remain; custom sliders have a glossy fill and round handle. Native slider mode, all five layouts and all user preferences are retained. Recommended transparency: 75–85% for visible glass surfaces; 100% for transparent fill. Run `pars-motion control-glass on --yes` to upgrade and check V6 status. The physical outer window corners and blur mask still depend on the Plasma theme; actual KWin rendering is not verified here.

## v0.1.64 — Owned popup recognition (validation candidate)

Glass V4 accepts the native QML-derived popup through its verified `appletInterface` owner and `popupWindow` name, then identifies the unique native background sibling or the standard/solid theme SVG wrapper. It preserves all five layouts, the full transparency range, and the native blur mask. A reversible per-popup standard-background preference is applied only while transparency is enabled. `PARS_MOTION_CONTROL_GLASS_FRAME` logs now include the failure reason or matched mode and opacity readback. No global settings are changed; actual compositor blur still depends on the theme and KWin.

## v0.1.63 — Live transparency across all layouts (validation candidate)

Glass V3 respects the original Appearance transparency checkbox and the full 0–100% **displayed transparency** slider. The original widget stores opacity (`100 - displayed transparency`); no saved values are changed. At 100% transparency, the shared card tint and recognized popup frame become fully clear; at 0%, filled surfaces are opaque. Disabled transparency restores the original native frame and solid card color. Selected icons, labels, command status colors and the optional border remain independent. Default, Control Center, Flat, Tahoe and Custom all use the common skin; their actual layout files and personal Custom model are unchanged. The installation stages and checks every layout and refuses incompatible/missing files. `pars-motion control-glass status` reports V3 after a successful disk update. Open the popup and use `journalctl --user -b -u plasma-plasmashell.service | grep PARS_MOTION_CONTROL_GLASS_FRAME` to see MATCH/UNMATCHED. Native blur still depends on KWin and the Plasma theme; no global settings are changed. `pars-motion control-glass off --yes` restores the original widget source.

## v0.1.62 — Frosted Control Station backdrop (validation candidate)

Glass V2 lowers only the identified native popup background opacity (42% by default), not the content opacity. It keeps the native Plasma blur mask and shadow, removes the extra inner rim and makes cards more translucent. Existing widget transparency settings remain available. The Plasma 6.3.6 internal popup/frame identification is conservative: other layouts/window classes retain their native background. Actual blur still requires the active theme to request blur and KWin Blur to be enabled. Global settings are not changed. From v0.1.61 run `pars-motion control-glass on --yes` (or the Update Glass popup action); `control-glass status` should report `revision: V2` after a successful disk update. Open the popup and check `journalctl --user -b -u plasma-plasmashell.service | grep PARS_MOTION_CONTROL_GLASS_FRAME_MATCH` for the runtime frame-match diagnostic. A match is not proof of visible compositor blur. `pars-motion control-glass off --yes` restores the original files.

## v0.1.61 — Control Station Glass (validation candidate)

Enable from the Control Station card, or run `pars-motion control-glass on --yes`. Restore exactly the original five popup files with `pars-motion control-glass off --yes`. The original widget must be installed; only compatible local QML anchors are accepted. The native popup frame supplies blur if the current Plasma theme and KWin Blur effect allow it. No global theme or blur settings are changed, no AirDrop or invented services are added. Existing layout, controls, media and custom icons are unchanged. The custom slider skin preserves native Plasma slider selection and thin-slider choices. The panel briefly reloads after explicit confirmation. Inspect `pars-motion control-glass status` (disk state, not live visual proof). If the widget structure differs, no patch is applied. Before downgrading the Pars Motion application below 0.1.61, restore the Glass popup first.

## v0.1.60 — Custom Icons (validation candidate)

All nine managed icon effects support a user-local image from the effect card or Icon Colors → Custom icons. Save or reset one slot independently. The launcher morphs into the chosen image; task and tray artwork keeps the original animation/status as a corner badge. Original icons, colors, styles and input handlers remain unchanged when no custom image is selected. Imported PNG/JPEG/WebP/BMP/ICO/GIF/SVG artwork is normalized to static PNG up to 512 px (subject to the installed Qt image decoders). Self-contained static SVG only. Files are content-addressed in `~/.config/pars-motion-artwork` (or `XDG_CONFIG_HOME`), and the preference uses the existing Colors read; no additional polling. The clock, cursor, SDDM and generic unmanaged app icons are not changed. Refresh managed panel artwork once during upgrade; native libraries are unchanged. Qt/KDE acceptance still required.

## v0.1.59 — Fluid Launcher & Turkish Emblems (validation candidate)

Launcher Motion now offers 28 designs, with a shared reversible transition for the real launcher and Dock Wave replica. Nominal open/close durations are 520/420 ms, scaled by KDE. Static artwork is cached; complex native icons retain a live transition fallback. The new Crescent, Crescent and Star, Reverse Crescent and Turkish Flag styles use transparent vector artwork; the flag uses fixed red and white. Existing preferences and all earlier designs remain valid. Accept the managed panel artwork refresh during `upgrade.sh` (or use `pars-motion refresh-icons --yes` after verification); merely updating the Python app does not replace installed QML. Live frame-rate and KDE rendering still require target verification.

## v0.1.58 — Soft wave edges and compact Pure (validation candidate)

Blue Breaker, Foam Twins and Kanagawa Crest now use a cached curved, feathered alpha mask in both motion modes. All 12 styles, organic deformation, 1350 ms timing and settings remain. Native Wind Shift artwork revision 4 is required; accept the native update in `bash upgrade.sh` and log in again if required. Pardus Flow Pure 1.0.7 reduces the password field to 260×40 and login button to 30×30 logical design pixels, preserving the avatar and other eight themes. Explicitly run `pars-motion sddm-themes install --yes` after application update; local greeter preflight and known-file backups remain mandatory. Active theme and SDDM settings are unchanged. The Pure update has its own `.pars-sddm-1.0.7.bak` backups; earlier theme backups remain usable. Actual Qt/KWin/SDDM and performance verification is required on the target.

## v0.1.57 — Organic Wind Motion (validation candidate)

All 12 Wind Shift styles now support opt-in full shape deformation. Enable Full organic animation in Wind Shift settings or `pars-motion wind configure --organic`. Disable with `--no-organic` to preserve the original lightweight sprites. The 1350 ms timeline, all settings and styles remain unchanged. Native organic revision 1 is required; update the installed native library and start a new session. Target Qt/KWin verification is still required.

## v0.1.56 — Japanese Wave Collection (validation candidate / doğrulama adayı)

Three new transparent layered wave styles, Blue Breaker, Foam Twins and Kanagawa Crest, use reference-inspired cobalt, teal and indigo palettes. The original nine styles remain. Ice White keeps the original tones; custom colors tint them. Install the updated Wind Shift library (artwork revision 3), log out and back in, then choose a style or run `pars-motion wind demo --direction right`. Target KWin and GUI verification are required.

## v0.1.55 — GUI verification hotfix (validation candidate)

Correct two outdated GUI test expectations for the nine-theme catalog and persistent Fast Shake startup. No animation, native code or theme changes. The full target Qt/QML preflight remains mandatory; after it passes, accept native maintenance in `bash upgrade.sh` if previous native changes have not been installed.

## v0.1.54 — Native verification & expressive wind (validation candidate)

Run `bash upgrade.sh` and approve the native update prompt. The app and installed libraries are separate; `pars-motion native-report` shows the app source, all nine style IDs, disk/live revisions and counters. `pars-motion native-update --yes` updates existing user-local libraries without changing preferences. Close the old app and log out/in once after a native replacement. For a real compositor test choose a style, enable Wind Shift, and run `pars-motion wind demo --direction right`. Check `magnifiedAxisEvents`, `magnifiedCapsuleFrames`, `windGestureCount`, `windPaintFrames` before/after actual input. Three new wave compositions use two or three cached layers; all previous styles and 1350 ms timing remain. No live KWin/Qt performance guarantee; target preflight remains mandatory.

## v0.1.53 — Magnified scroll and new wind styles (validation candidate)

Fast Shake and Capsule Scroll cooperate at the current magnification: vertical scrolling shows a large animated capsule and restores the live cursor at the same scale. Both effects must be enabled. Normal-size scroll remains unchanged. Anime Wind, Anime Waves and Wave Flow join the existing three styles. Settings and 1350 ms timing remain intact. Update the application with `bash upgrade.sh`, then run `pars-motion upgrade-cursor-scroll --yes` and `pars-motion install-wind --yes` as the normal desktop user. Log out/in once, enable missing effects if necessary, and check `pars-motion cursor-scroll-status` and `pars-motion wind status`. Native replacements retain startup settings and verified backups. Real KWin rendering/ABI and performance require the target system.

## v0.1.52 — Slim login collection and persistent activation (validation candidate)

SDDM collection 1.0.6 adds Pardus Flow Pure Slim while keeping original Pure 1.0.5 byte-identical. Seven existing themes receive lighter controls and updated design previews. Install the collection explicitly after the local greeter preflight; the selected theme is not changed. Native on/off in GUI, CLI and bulk now saves verified KWin startup state. Fresh or upgraded native plugins must first be discovered and verified after login; use Enable All once then. No GUI autostart or additional daemon. Theme rollback restores verified previous files; new themes remain installed.

## v0.1.51 — Wind Shift sustained motion (validation candidate)

- A 1350 ms independent wind burst at normal KDE animation speed. Fast successful gestures do not end or jump the burst; cancelled gestures fade within 220 ms. KDE desktop transition speed is unchanged.
- Native update required even from v0.1.50: `pars-motion install-wind --yes`, log out and back in, then `pars-motion wind status` and `pars-motion wind on`. All Wind settings remain unchanged.
- One active clock, cached stroke geometry and small sprite. No new idle loop; live Qt/KWin verification remains required.

## v0.1.50 — Wind Shift 3×3 position and bulk effects (validation candidate)

- Nine screen positions (default bottom middle / 8), small/medium size, localized controls and finite left/right previews. Legacy settings keep their style, color and intensity. `pars-motion wind configure --position 8 --size medium`.
- Enable All Effects includes Wind Shift; Quick setup offers panel-only, desktop-only and explicit recommended design settings. Existing colors, themes and panel layout are retained. Each skipped/failed component is reported.
- Native update: `pars-motion install-wind --yes`. A verified backup is kept, the old loaded effect is unloaded without altering startup, and the library is atomically replaced. Log out and back in, then `pars-motion wind status` and `pars-motion wind on`. Roll back with `pars-motion rollback-wind --yes` followed by a new login. Panel undo is independent of native operations.
- This is a validation candidate; real KDE 6.3.6 Wayland, Qt/QML and native ABI tests are required on target. `upgrade.sh` retains mandatory target preflight.

## v0.1.49 — Preserve cursor during scroll

Run `bash upgrade-cursor-scroll.sh` from this source folder to explicitly rebuild the existing user-local Fast Shake and optional Capsule Scroll native plugins, without reinstalling the application or touching panel QML, themes, or startup settings. Log out and back in after successful replacement. Both required builds must pass before either library is replaced. KWin 6.3.6 Wayland and matching development packages are required. The normal application update remains `bash upgrade.sh`.


**One control centre for KDE panel, pointer effects and system sounds** · v0.1.69 · Alpha · Plasma **6.3.6**

[![Python checks](https://img.shields.io/badge/Python-3.10%2B-blue)](pyproject.toml) [![License](https://img.shields.io/badge/License-GPL--3.0--or--later-green)](LICENSE)

[English](README.md) · [Türkçe](README.tr.md) · [Deutsch](docs/QUICKSTART.md#deutsch) · [Français](docs/QUICKSTART.md#français) · [Español](docs/QUICKSTART.md#español)

## v0.1.48 — Konsole and centered Wind Shift (experimental)

Six new Konsole vector motions and classic Cursor Reveal; Cursor Dock is the default. The terminal color picker uses seven independent recommendations and custom colors. Upgrade the managed panel artwork, not just the application. The optional Wind Shift KWin plugin must be compiled for KWin 6.3.6 and enabled separately in Desktop effects. It draws only inside a compact central region during horizontal desktop gestures, leaving the native slide untouched. Target Qt/QML preflight is mandatory; native compilation and live performance have not been verified in this build environment.

## v0.1.47 — Control Station live wave and colors

The Control Station artwork is mirrored live during Dock Wave instead of periodically captured. The icon card offers an independent color selector, seven recommended colors, custom RGB/HEX, automatic and reset. Use Apply color to save only that icon; the original animation selection and all other preferences remain intact. Upgrade with `bash upgrade.sh` and authorize the managed panel refresh. Real target Qt/QML preflight remains mandatory. See `docs/VERIFICATION-v0.1.47.txt`.

## v0.1.46 — Control Station icon motion

Six approved Control Station motions, plus the original Switch Slide. Magnetic Lock is the default; saved choices, the custom widget image and click target remain intact. Select and preview in the Control Station card; Apply saves the style independently. Upgrade with `bash upgrade.sh`, which requires the target Qt/QML preflight before changing files. See `docs/VERIFICATION-v0.1.46.txt`.

## v0.1.45 — Dock Wave optimization

The panel and task fallback preserve the same wave geometry, maximum zoom, easing, native input, adaptive safeguards and visual assets. Stable hover skips repeated layout solves; moving/clicking retains the original cadence. Upgrade with `bash upgrade.sh` and authorize the panel refresh. Full target preflight and real desktop performance checks are required. See `docs/VERIFICATION-v0.1.45.txt`.

## v0.1.44 — Import cache hotfix

Corrects the v0.1.43 same-timestamp import failure. Recently modified files are rehashed; stable files retain caching. Existing images and preferences remain untouched. Full local verification is still required. See `docs/VERIFICATION-v0.1.44.txt`.

## v0.1.43 — Responsiveness and performance

Wallpaper scanning, previews, imports and native Plasma status/apply calls run on Qt worker threads. Thumbnail cache: file-versioned LRU, 12 MiB estimated decoded data and 180 entries maximum; original images are not recompressed. Duplicate imports reuse unchanged library hashes within a manager session. Avoid a full KDE service-cache rebuild on launch and redundant theme/color/gallery layout work. Keep the launcher 50 ms expansion fallback and native signals while limiting closed idle geometry scans to 250 ms. Animation timing, resolution, styles and SDDM resources are unchanged.

`bash upgrade.sh` runs real local Qt and panel QML verification. Approve the separate managed panel refresh prompt or use **Update icons** to activate the optimized QML (brief panel restart). Existing wallpapers remain in the persistent library. See `docs/VERIFICATION-v0.1.43.txt` for measured scope and outstanding live Plasma checks.

## v0.1.42 — Pardus Flow Signature and Pure

Two separately selectable SDDM themes based on the approved concepts. Signature uses a small upper-left wordmark; Pure has no decorative branding. Both use native SDDM user, login and power controls. Alt+K keyboard, Alt+S session, Alt+U manual user. Upgrade with `bash upgrade.sh` and explicitly install the eight-theme collection. Six existing theme folders are byte-identical; the active theme, wallpaper gallery and panel preferences are unchanged. The 16 local greeter checks are required before privileged installation. Concept previews are not live screenshots.

## v0.1.41 — Wallpaper library and native slideshow

The Wallpapers page supports a single image or a selected slideshow, interval presets and custom seconds (5–86400), shuffle or name ordering, fit/crop/stretch/center, connected-display selection, search, paginated thumbnails and preview. The native Plasma plugin continues rotating with Pars Motion closed. Explicit Apply changes the current activity only and reads back the configuration; the login screen is not affected.

Place optional PNG/JPG/JPEG/WebP/BMP files (including subfolders) in the extracted project's `wallpapers/` directory before running `bash upgrade.sh`. They are copied, renamed and content-deduplicated into the persistent `~/.local/share/pars-motion/wallpapers/` library (respecting XDG_DATA_HOME). The optional gallery image archive is not included. Add files or folders from the app later, or copy files directly into the library and refresh; direct copies retain their disk filenames. The original files and the library survive application updates and rollback. Selected slides are linked, not duplicated. Do not delete files used by a running slideshow. The 0.1.51 DEB includes the source gallery in `/usr/share/pars-motion/wallpapers`; use the in-app import as your normal user. It does not alter the active wallpaper.

See `docs/VERIFICATION-v0.1.41.txt` for test scope and limitations.

## v0.1.40 — Pardus Fluent and Pardus Flow

Two Qt6 SDDM themes based on approved concepts; four earlier themes are unchanged. Login Screen > Install collection > select > Apply. Flow hides the keyboard selector (Alt+K), with session and power controls at the upper right. Static preview images are concepts; use live preview to inspect the actual theme. `bash upgrade.sh` performs local GUI checks and optionally twelve SDDM greeter tests. No Plasma restart when updating from 0.1.38/39; no SDDM restart.

## v0.1.39 — Effective icon colors

The Icon Colors page now shows the saved override or the resolved automatic animation tint. Each selector contains the original five recommendations, a custom color and a per-icon reset. If the active config color cannot be resolved, the UI marks it unavailable rather than reporting a guessed color. Upgrade from v0.1.38 using `bash upgrade.sh` after closing the old application; it verifies Qt GUI tests before installing and does not restart Plasma. Roll back the app with `bash install.sh --rollback`.

## v0.1.38 — Dock Wave / Launcher Motion / SDDM

Run `bash upgrade.sh` from the extracted source as the desktop user. It runs the full Qt and panel preflight before updating the local application and refreshing managed panel components, preserving user preferences. The SDDM 1.0.3 update is optional and needs administrator authorization; it never selects a theme or restarts SDDM. See `docs/VERIFICATION-v0.1.38.txt` for limitations and rollback.

## v0.1.37 — SDDM / Independent colors / Dock Wave

Choose **Icon Colors** to change any of the 11 custom artwork colors separately. Automatic values retain prior settings; KDE accent is never edited by individual color choices. **Login Screen** includes the four tested-by-user SDDM 1.0.2 themes, an isolated preview and explicit activation/recovery. Existing installations are recognized; new installations must pass local greeter tests. Tray icons filling their cells use a bounded temporary overflow layer. Idle textures and windows are released. Existing preferences and features remain. No live Qt/Wayland measurement was available in the build environment.

## v0.1.36 — System Sounds

A dedicated page discovers user and system FreeDesktop sound themes, imports archives, previews individual events and demos using `paplay` or `ffplay`, and creates optional personal themes with per-event assignments. The collection button installs bundled Harmony 2, FreeDawn White and Modern Minimal UI, and searches Downloads for the user's Enchanted and Smooth archives. Theme application writes only KDE's Sounds/Theme and Sounds/Enable keys with KConfig notifications. No global input capture, background daemon or QML changes. Only events emitted by compatible applications play automatically. GUI and live KDE verification remain outstanding.

## v0.1.35 — Adaptive Dock Wave performance

Serialise GPU readbacks across overlay lifetimes, cache native geometry, throttle static artwork refresh and avoid repainting hidden shadows. The frame timer adapts from 16 ms to 33 ms under sustained delay; a watchdog restores native icons and prevents immediate overflow rebuilds. Existing preferences, launcher styles, tray transforms and wave geometry are retained. This is an alpha candidate; real Qt/Plasma/Wayland tests are required.

## v0.1.34 — Fix clipped Launcher Motion artwork

The Canvas now uses its full logical item viewport. The previous DPR-multiplied canvasSize left the default visible window smaller than the drawing surface, clipping the Anadolu Ufku sun and other glyph artwork. Native high-DPI ShaderEffectSource capture remains enabled. All 24 designs and Dock Wave V8 are preserved. Live Wayland rendering still requires target verification.

## v0.1.33 — Smooth, high-DPI Launcher Motion

Device-pixel-ratio-aware vector rendering, directional easing, fewer per-frame canvas repaints, sharper launcher/widget captures and a smoother 170 ms Dock Wave response. Native click targets and the 24 designs are preserved. Live Wayland rendering still requires target verification.

Pars Motion animates Dolphin, Konsole, System Settings (Soft Gear), task icons, the native Kickoff/Kicker launcher, Wi-Fi, audio, Bluetooth, clipboard history, the clock and an existing optional Control Station. Launcher Motion offers 28 selectable icon morphs and preserves the native launcher click target. It preserves your existing dock and Panel Colorizer. No additional widgets or dock are required.

## v0.1.31 — Launcher Motion / Dock Wave integration fix

When Launcher Motion is active, the native Kickoff/Kicker compact icon is hidden by its shader-backed morph layer. Dock Wave now captures that visible morph layer instead of the hidden native compact item, so the launcher remains part of the shared magnification group. The real applet hit target is retained, and the morph layer is restored when the overflow surface stops. Live system-tray transforms and fixed-shadow geometry are unchanged. Live Wayland appearance still requires target verification.

## v0.1.30 — Launcher Motion + Dock Wave V8

Fixed-style shadows use painted icon sizes and overlap the icon edge. Pinned apps and KDE application launchers get a virtual anchor, without a false running indicator. Follow mode and V7 tray transforms are unchanged. The new shared bridge is covered by geometry and target Qt preflight checks; live theme rendering remains separate.

## v0.1.28 — Dock Wave V7

Visible tray icons now use live native QML transforms instead of captured pictures. The wave has an independent native fallback when the overflow surface is unavailable; tray height may constrain the zoom. **Fixed line + geometric shadow** connects both ends of the stationary marker to the moving icon corners with straight sides. Use `pars-motion wave-style fixed` or choose it in Dock Wave. The default moving line is unchanged. The target preflight also exercises real Qt scale and restoration in an isolated synthetic fixture; live Wayland appearance and interaction still need testing.

## v0.1.27 — Dock Wave V6

Choose Moving line + shadow (default) or Fixed line + shadow in the Dock Wave card and Apply, or use `pars-motion wave-style fixed` / `pars-motion wave-style follow`. Preference-only changes do not restart Plasma and can be undone. Visible tray items have individual passive observers with native mouse-area fallback. The playing/muted badge follows the moving application icon, while native input stays fixed. Live rendering must be verified on the target Wayland session.

## v0.1.26 — Unified Dock Wave V5

Task icons and compatible panel widgets now share one sorted geometry and one input-transparent overflow surface. Task copies use live artwork (not captured images); other visible widgets use bounded in-memory captures. A compact running indicator follows each application, accent for the active window, muted for minimized, amber for attention. Soft shadows increase with magnification. Native frame and native input remain intact when Dock Wave is disabled; incompatible rows or failed captures fall back. A small native icon margin is used for the indicator where available. Native Qt preflight now also compiles the task artwork and controller, and the journal must report the V5 readiness markers after upgrade. Actual compositor presentation and third-party applets require target Wayland testing.

## v0.1.25 — Plasma-context-aware Panel Wave preflight

KDE registers `org.kde.plasma.plasmoid` at runtime inside its native applet host. The standalone Qt engine cannot always compile the native containment, even when unmodified. `bash verify.sh --install-deps --panel-qml` compiles the controller and the exact injected fragments (native QtQuick version; attached Plasmoid replaced by a QtObject fixture only in the integration probe), checks syntax, and compares pristine and patched roots. Only the identical single runtime-registration error defers native compilation; other errors block. The full automated suite still runs. After success run `bash install.sh` and `~/.local/bin/pars-motion dock-wave on --yes`. Live readiness and rollback remain mandatory; visual validation is separate.

## v0.1.22 — Panel Wave V2

Native applet containers now have separate passive hover observers. The controller binds the actual panel screen geometry, isolates failed widget image captures, and gives visual replicas a bounded overflow margin outside their native group. Normal icons and native input remain unchanged. The task-manager wave and Fast Shake sources are unchanged. The journal reports controller state, detected widget groups, presentation and capture fallbacks. On a dense panel the overlay may visually extend toward a neighbouring group; the mouse input remains native. Live widget rendering must still be checked on the target Wayland session.

## v0.1.21 — Panel Wave

Dock Wave now also discovers visible applets automatically on compatible horizontal Plasma 6.3.6 panels: application launcher, clock, show desktop and other widgets. Visible single-row system tray entries (Wi-Fi, Bluetooth, volume, clipboard, etc.) are separate wave targets; a multi-row tray is treated as one widget. Native task-manager Dock Wave V4 remains unchanged and forms a separate wave group. Magnification is up to 70%; dense groups and screen edges constrain it automatically. Idle sizes, panel layout, and native click targets are unchanged. The generic overlay captures small widget images in memory and refreshes them at a limited rate; unsupported widgets or failed overlays fall back to native drawing. Third-party widgets and live Wayland rendering require target-system verification. No hidden popup contents are captured.

Use the existing Dock Wave toggle, or `pars-motion dock-wave on --yes` after installing the update. `pars-motion dock-wave status` reports whether panel support is prepared. Installation checks the new controller's journal readiness marker and rolls back on detected QML errors or missing readiness. Disable with `pars-motion dock-wave off --yes`.

## v0.1.20 — Faster shake-to-magnify response

In **Effects → Mouse & cursor → Fast Shake Vector → Settings**, set **Trigger time** with a slider (50–600 ms, default 120 ms). This is the minimum qualifying gesture duration, not the grow-animation duration or a guarantee of activation after an exact time. Motion must still be rapid and reverse direction over a sufficient distance. The remaining cursor artwork and animation settings stay unchanged.

Existing Vector 0.1.2 users: select **Update Fast Shake** in that dialog, or run `pars-motion upgrade-shake --yes` as the desktop user. Matching `kwin-dev`, Qt6 development libraries, CMake and a C++ compiler are needed. The previous local library is backed up; a failed build does not replace it. Log out/in once (no automatic compositor restart). Startup preferences are retained. After the upgrade `pars-motion shake trigger-ms 120` saves the setting independently; enable Fast Shake again if it was not set to start at login. To inspect the stored value use `pars-motion shake trigger-ms`. The old HD image directory remains `vector-0.1.2`.

The verification suite includes a compiled, dependency-free C++ detector test; install `build-essential` if the compiler is missing. Qt tests remain mandatory for a full pass. Native KWin integration requires real KWin 6.3.6 Wayland.

## v0.1.19 — Persistent Dock Wave artwork

The overflow surface now owns independent, stable artwork slots, rather than recreating its whole repeater when KDE replaces a launcher with a startup or window delegate. Reattach a matching application by identity and position; preserve valid artwork and the enlarged row during a bounded model gap. Brief invalid pointer coordinates and temporary row changes are bridged, while dragging, context menus and unsupported arrangements still restore native icons. The click hold is bounded (450 ms release, 1200 ms accepted activation); the surface geometry is held stable through activation. No changes to panel size, saved selections or native click targets.

139 core tests and 23 extracted-QML JavaScript checks passed. 18 GUI tests require PyQt6; the real Wayland visual handoff remains unverified. Update with `bash verify.sh --install-deps`, `bash install.sh`, and `pars-motion dock-wave on --yes`.

## v0.1.18 — Continuous Dock Wave

Keep exact idle geometry, overflow magnification up to 70%, and the existing wave spacing. Left-button presses no longer reset the wave. A short 220 ms release grace (and bounded 1500 ms press bridge) covers temporary hover loss. Enabled Dolphin, Konsole and System Settings opening artwork starts at an accepted launcher activation; the real startup/window state takes over, or the anticipation expires after 1800 ms. Native loading indicators for other applications travel with the enlarged artwork. Context menus, dragging, unsupported arrangements, reduced motion and overlay failures still restore native icons. Panel height and native click regions remain unchanged.

Update via `pars-motion dock-wave on --yes` or the GUI **Update icons** action. Native click hooks and artwork are upgraded together from verified backups. Existing selections and panel layout stay intact. Run `bash verify.sh --install-deps` before installation. 136 core tests and 12 simulated QML JavaScript transition checks passed. 18 GUI tests require PyQt6; real Plasma/Wayland verification remains outstanding.

## v0.1.15 — Prepare and execute mandatory Qt tests

Run `bash verify.sh --install-deps` from the source directory on Pardus/Debian as your regular desktop user. If the real Qt rendering/click preflight fails, the runner offers to install `python3-pyqt6` via APT, then retries and executes the full suite. `--gui-only` runs only the 17 GUI tests; `--probe-qt` checks Qt without running application tests. Set `PARS_TEST_PYTHON` to an already provisioned Python interpreter if needed.

120 core tests passed, including seven new runner tests. The 17 actual Qt GUI tests remain blocked in this build environment (no PyQt6 and inaccessible package servers). Full verification is incomplete. Tests run with temporary home/config/runtime directories, offscreen Qt, and no real desktop configuration changes. Existing UI and animation code is unchanged. Live Plasma integration is separate.

## v0.1.14 — Navigation and strict verification

A persistent sidebar separates Effects, Appearance and Maintenance. Category filtering, four clickable gear thumbnails, a responsive card grid and contextual folder/clock choices reduce clutter. A single page-aware Save & apply action and keyboard shortcuts keep panel and theme choices distinct. Existing artwork, QML and native effects are unchanged. Installed theme choices are read correctly and never replaced implicitly.

`bash verify.sh` requires the Qt runtime and fails on any skipped or failed test; `--core-only` is explicitly partial. Build validation: 113 core tests passed, 17 Qt tests blocked by missing PyQt6. Full verification is not passed. Live KDE 6.3.6 integration remains separate.

## v0.1.13 — Unified controls

All ten panel effects and both cursor effects remain available. The Settings card offers Soft Gear, Gear, Cogwheel and Settings with the approved V2 colours and fixed-centre animation. Selecting a design previews it; **Save & apply** saves the design and panel choices together, with transactional undo. Install & enable all updates older artwork even if all effects are already selected and saves the pending gear and folder palette. Cursor startup remains an explicit per-card opt-in after testing. Theme changes are separate and are never applied implicitly. Search and category navigation share a compact row, and optional update and diagnostic actions remain available.

## Panel icon update (v0.1.11)

The original V6/V7 layered Dolphin folder is restored at full size. The folder opens as its document rises when Dolphin starts, and closes when the last window exits (480/380 ms at normal motion speed). Both launcher and window states use the same custom artwork when the effect is enabled. The centered gear and enlarged Konsole and clipboard are unchanged. Use **Update icons** or `pars-motion refresh-icons --yes` to update managed artwork without changing settings. The panel briefly restarts.

## What's new in v0.1.8

- **Compact Effects screen:** mouse, application, system tray and clock sections; animated previews, search, category shortcuts and fixed bulk buttons. Long explanations are in tooltips or dialogs.
- **Fast Shake Vector 0.1.3:** reuse an existing native library until an explicit update, or optionally build the bundled C++ source and private 256 px SVG-derived Material Cursors set. Dynamic application cursor tracking is preserved. Configure sensitivity, grow/shrink/hold times and magnification in a small dialog. The original KDE Shake Cursor is disabled when needed to prevent conflicts; its previous preference is restored only if Pars Motion changed it.
- **Install & enable all / Disable all:** operate on compatible panel and native effects, without selecting themes or changing panel layout. Missing compatible native effects are built if possible. A new login may be necessary before a fresh plugin is discoverable. Native login activation remains a separate choice; an existing preference is preserved when enabling and cleared when disabling. Each operation reports partial failures.

- **Capsule Scroll – Smooth Morph:** system-wide native KWin effect with a 220 ms cursor transition, a grey capsule and turquoise direction bar. Existing installed effect binaries are reused, not replaced. Independent instant On/Off control and opt-in login activation under Effects → Mouse & cursor.

- Open directly to the animation gallery. Each card has an independent preview, a clear On/Off control, a description and the saved or pending state.
- Search and a responsive one/two-column layout; separate Appearance and Maintenance tabs.
- Five interface languages: English, Turkish, German, French and Spanish. Choose the language in the header, without restarting. Your selection persists. System language is the default; unsupported locales fall back to English. Technical logs remain in their original language.
- A single setup/save button, disabled when there are no pending changes. Existing selections are retained; a clean installation starts with no selected animations. Select all is optional.
- One Save action includes folder color, clock font and selected animations. Color-only saves are reversible user-level transactions. Newly available, unselected modules are not installed during ordinary updates.
- No terminal, stored administrator password, or sudoers changes. Existing prepared animation changes do not require administrator authorization or a Plasma restart.

## Install / update

**Plasma 6.3.6 only.** Other versions can use the previews, but installation is blocked. On Pardus or Debian, install missing dependencies if needed:

```sh
sudo apt install python3-pyqt6 sudo fontconfig
```

Choose one installation method:

- **Debian package:** open the `.deb` in your package manager, or run `sudo apt install ./pars-motion_0.1.17_all.deb` from its directory.
- **Source ZIP:** extract, open a terminal inside `pars-motion`, and run `bash install.sh` as your normal user. The manager is installed in your user account.

Open **Pars Motion** from the application menu. The manager does not patch Plasma until you explicitly apply changes. Update using the same installation method as before; keep your backups. Close the older app before updating. An existing v0.1.4 prepared installation uses the same QML components; simply open the new UI.

## Use the app

1. **Animations:** turn on the effects you want. The preview button, signal slider and volume slider are demonstrations only; they never change system data. The clipboard icon opens with the real clipboard history popup; it does not copy anything or read clipboard content.
2. **Appearance:** select one of five folder colors or Automatic, and optionally Google Sans Regular 11 pt (if installed). All animation overlays follow the KDE accent or your custom Pars Motion accent.
3. **Set up animations / Save changes:** the first setup prepares available native modules together. A graphical authorization dialog and Plasma restart may be needed. Once modules are prepared, regular toggles and palette/font changes save without a password or restart. Settings update within approximately 2.5 seconds. Select Review to inspect the exact plan. A newly selected unprepared component, changed QML files or an explicit layout request may require additional setup.

## Appearance themes

The **Appearance** page discovers installed options and lets you choose each layer independently:

- **Icon theme:** Tela (KDE Store #1279924). Dolphin uses the layered folder when its effect is enabled; Konsole uses the theme icon with a cursor overlay. System Settings uses the selected one of four gear designs when enabled. Disabled effects fall back to the theme icons. No icon-theme files are modified.
- **Cursor theme:** Material Cursors (KDE Store #1346778). Capsule Scroll – Smooth Morph is now a native system-wide KWin 6.3.6 Wayland effect, controlled from Effects → Mouse & cursor. Existing installations are detected and reused. No cursor theme files are changed.
- **Window decoration:** the supplied KDE Store item #2132516. Its title could not be independently verified in the build environment, so the app preserves the exact link and lists installed Aurorae decorations after refresh.
- **Plasma style:** Ant-Dark (KDE Store #1464321).
- **Qt application style:** Darkly, when its Qt style plugin is installed.
- **GNOME/GTK:** Graphite-Blue-Light-Compact.
- **KDE color scheme:** any installed `.colors` scheme.

The user-level installer can install Tela, Tela Circle (a Graphite dependency), and Graphite GTK without sudo. Existing GTK4/libadwaita CSS and assets are backed up before Graphite creates its optional links. KDE Store items are opened in the browser/System Settings; Pars Motion does not silently install an unverified archive.

The animation accent can follow KDE automatically or use a custom HEX color and the built-in turquoise, Nord blue, sage green, ocean blue, or grey presets. The Dolphin folder palette remains independently configurable. Appearance changes are user-scoped and backed up; no Plasma Global Theme is applied, so the panel layout and pinned launchers are preserved.

## Capsule Scroll

Open Effects → Mouse & cursor → Capsule Scroll. Switch On to load the existing effect, test scrolling in applications, then optionally enable startup. Switch Off to unload it and clear the startup preference. The control is independent of the panel Save/Undo workflow. If the library is missing, the optional install action builds the bundled C++ source using `kwin-dev` matching `kwin-wayland`, `qt6-base-dev`, Qt6 Quick development headers, `extra-cmake-modules`, `libepoxy-dev`, CMake and a C++ compiler. It writes only a user plugin and a Plasma environment script, refuses to overwrite existing installations, and may require logging out and back in before KWin discovers it. No automatic activation on app update. Disable the effect before a KWin upgrade or removal of the manager.

## Maintenance (optional)

- **Restore normal tray size:** disables full-height tray scaling. It does not change animations or other panel settings; Plasma may restart, without administrator authorization.
- **Preferred tray order:** experimental configuration request (Wi-Fi, volume, Bluetooth, clipboard, then other applications). Actual ordering is controlled by Plasma; exact placement of the Pardus updater or background apps is not guaranteed. The option does not resize icons.
- **Pin System Settings:** explicit layout edit. With migration, the old separate settings widget can be removed from the target panel, while its package is kept for recovery.
- **Import previous script installation:** uses original backups from earlier PARS scripts. Keep those directories. If the original source is missing or incompatible, setup stops. See [migration guide](docs/MIGRATION.md).
- **Undo last operation:** restore the previous transaction, including animation choices and palette when included. An operation that changed panel layout may restore that saved layout, so later panel edits can be lost; a warning is shown.
- **Restore original KDE icons:** remove managed QML patches while retaining current panel layout. This may require authorization. Restore originals before upgrading Plasma or uninstalling Pars Motion.
- **Recover interrupted operation:** restore the pre-operation snapshot. Technical details are available locally.

The user-level state and backup folder is `${XDG_STATE_HOME:-$HOME/.local/state}/pars-motion`. The language choice is stored in `${XDG_CONFIG_HOME:-$HOME/.config}/pars-motion-ui.json`. Backup files, installed-file hashes and transaction journals are checked before writing. The application refuses external modifications rather than overwriting an upgraded file.

## CLI (optional)

```sh
pars-motion gui --lang tr  # auto, en, tr, de, fr, es
pars-motion status
pars-motion capsule status
pars-motion capsule on
pars-motion capsule off
pars-motion plan --live --features folder,wifi,sound
pars-motion apply --live --features folder,wifi,sound --palette nord
pars-motion palette auto --transaction
pars-motion normal-tray-size
pars-motion undo
pars-motion restore
```

For a transaction with panel layout changes, `undo --restore-panel` or `recover --restore-panel` explicitly permits restoring the saved entire layout. CLI diagnostics are English. See [architecture](docs/ARCHITECTURE.md), [testing](docs/TESTING.md) and [release guide](docs/RELEASE.md).

## Compatibility and safety

This is an **alpha** release, not a universal Plasma theme. System QML patches may affect other user accounts. Authorization is requested only for actual privileged file operations; passwords are never stored. The desktop session must provide the Plasma user systemd service and KDE configuration commands. Wi-Fi needs NetworkManager/nmcli. Control Station is optional and must already be installed. Google Sans is not bundled. Exact tray order and every live animation still need real-session testing.

**Validation for v0.1.15:** see docs/TESTING.md and the packaged release test log. Real KWin rendering and PyQt6 GUI execution still require a compatible desktop.

License: GPL-3.0-or-later. See [NOTICE.md](NOTICE.md) for upstream context. No official KDE or Pardus affiliation is implied.


### 0.1.71

Dock Wave v15: 16 ms motion cadence, coalesced click topology scans, adaptive fallback refresh, unchanged resolution and native safety watchdog. Experimental glass D5 remains a separate session-only trial; this upgrade does not replace existing glass binaries.


## 0.1.137 — safe adoption of the existing Plymouth GRUB override

Fixes the boot-mascot activation path when the exact Pars Motion compatibility drop-in already exists, including the one-line configuration used during recovery. Only byte-for-byte known current or legacy files are adopted; unknown edits still stop activation. The generated GRUB file must preserve the existing theme, locale, menu entries and all unrelated settings. The transaction records whether the drop-in pre-existed so rollback preserves user-owned boot arguments and later GRUB theme changes. No GRUB, initramfs or Plymouth files are changed merely by upgrading the app.

## 0.1.136 — golden-orange planet boot mascot

Adds the user-supplied bright golden-orange planet as another independent choice in **GRUB themes → Boot animation**, alongside the nine Galaxy collection images, whale, moon and Parsu mascots. Its transparent 512×512 artwork has its own selector icon and localized label; the existing 61-frame Plymouth pipeline detects a warm gold-orange accent (#f7b039) and strengthens the glow with boot progress. Installing the app does not activate or alter Plymouth; the boot theme changes only after the user explicitly selects **Update**.

## 0.1.135 — Galaxy boot mascot collection

Adds nine user-supplied Galaxy-style images as separate choices in **GRUB themes → Boot animation**: realistic and cratered moons, a blue whale, a moonlit whale, three origami-whale designs, an orange planet and a pastel moon. Each option has its own selector icon, localized label, detected accent color and the existing 61-frame progress-linked glow. Existing Parsu, whale, white-moon and custom-image choices remain available. Installing the app does not activate or alter Plymouth; the boot theme is changed only after the user explicitly selects **Update**.
