# Pars Motion 0.1.164 - bounded duplicate-window startup checkpoint

The 0.1.163 live log showed two pending Zen Browser windows with the same generic caption on desktop 1; the last emitted report was at 2.176 s, not a final inventory. Retain exact-title and uniquely remaining generic-caption matching. For unresolved duplicate targets only, add one non-repeating 8-second KWin startup checkpoint using a single-shot timer. It reuses the original observer's claimed/retired windows and applies at most one placement per window; it does not retry a placed window, start another automatic restore, poll geometry, or guess between indistinguishable generic captions. Pending duplicate windows can also be reconsidered on frame/client geometry, activation or output events when their caption, readiness or output changed. Log report elapsed time, checkpoint status and readiness. Existing 30-second observation budget, manual apply, proportional screen mapping, application launch ownership, user movement safeguards and persistent-rule behavior remain unchanged. If both captions remain generic or are not the recorded titles, placement can still remain unresolved. Live KDE/Zen validation is required; no guarantee of zero startup motion.

# Pars Motion 0.1.163 - remaining browser window and asynchronous geometry verification

Recover a uniquely remaining duplicate window whose caption is the shared application suffix of every saved title (for example, Zen Browser) when every sibling slot has been identified by an exact title, only one unmatched candidate remains on the correct output and a saved sibling/target desktop, and no external reassignment or interactive move has retired it. It may move to its saved desktop and receive a single geometry request. Existing desktop-aligned fallback remains intact. Duplicate windows with explicitly unready surfaces wait for readiness. Log asynchronous frame-geometry readbacks during the existing 30-second login interval, distinguishing pending, confirmed, changed-after-confirmation and user-controlled results; do not repeat geometry requests. The `unverified_geometry` field distinguishes an issued request from confirmed placement. Existing proportional screen mapping, KDE app-launch ownership, snapshots and autostart remain unchanged. A newly opened generic window during the observation interval could be mistaken for the sole remaining saved window; exact identity cannot be proven from a generic caption. No continuous timer, extra restore pass, persistent rule, or browser data change. Live KDE/Zen testing is required; a compositor/client can still cause transient movement.

# Pars Motion 0.1.162 - desktop-aligned duplicate-window recovery

Fix a session-restore race reported on Zen Browser: an external desktop assignment could retire an unmatched duplicate before its real caption appeared. Exact titles still have priority. A duplicate with a compatible external assignment may remain pending; if all other slots in its group are successfully claimed and exactly one eligible unmatched candidate remains on the unique saved desktop and output, it may receive one geometry-only placement. Conflicting titles, ambiguous candidates, interactive movement, incompatible or subsequent different desktop assignments, and fullscreen/minimized candidates remain protected. The signal cannot identify the actor; a user assignment to the unique saved desktop during the login interval may also allow one geometry-only placement, but the desktop is not changed. Existing proportional geometry mapping, 30-second bound, session ownership, and one-shot placement are retained. Log saved/current screen geometry and requested/immediate window geometry. No browser launch, navigation, session-data change, persistent rules or polling. Live testing is required.

# Pars Motion 0.1.161 - late-window observation and diagnostics

Extends the login-only observation budget from 8 to 30 seconds. Existing unique-title matching for duplicate application windows, per-window retirement, and external desktop/interactive-move protection are retained. Additional KWin readiness, visibility, role and eligibility signals can reconsider an unmatched window. The result includes bounded local `observed_windows` diagnostics for saved application identities (first/last seen time, title, eligibility and retirement reason). No geometry polling, KWin timer, additional restore attempt, persistent rule, or application launch is introduced. Manual Apply stays one-shot. A missing browser window must still be restored by KDE/the browser; this release does not manufacture new browser windows or alter browser data. Existing snapshots, autostart and all unrelated features are retained. Live KDE/Zen validation is required.

# Pars Motion 0.1.160 - valid autostart and bounded event placement

Fix literal escaped newlines in the managed KDE autostart file. Existing installations must run `pars-motion window-layout repair-autostart --yes` to repair the owned file and update its digest without recapturing the layout. During an eight-second login observation, KWin window and identity events can place a matching window at most once. No KWin timer, repeated geometry enforcement, application launch, or persistent rules. The observation wait is in a separate Python process; manual Apply is still one pass. Ambiguous duplicate titles are left alone. Matching manual launches inside this brief login interval may also be placed; after the interval they are not. Browser session restoration remains the browser/KDE responsibility. Live testing remains required.

# Pars Motion 0.1.159 - one-pass login placement

- Removes the 3.5-second automatic catch-up timer after a user reported that disabling the layout autostart eliminated a startup movement delay. This is a targeted mitigation, not a verified root-cause fix.
- One placement pass only; no automatic application launch or retries. Do not rewrite correct virtual desktop or output assignments. Preserve exact identity matching and skip interactive windows. Unload the temporary synchronous KWin script before reading its result from the journal.
- Late windows remain untouched unless the user explicitly applies the saved layout. Existing snapshots, autostart entry format, Reveal, effects, GPU and boot configuration are unchanged. Live KDE validation remains required.

# Pars Motion 0.1.158 - verified-behavior consolidation

- Packages the 0.1.157 implementation without changing the Reveal animation, geometry bridge, effect code, or session restoration behavior. Version and release documentation only.
- Development-machine user confirmed that the last corner-contact correction works. This is a single-machine observation, not general live KWin certification.
- Existing verified Aurorae override, preferences, window snapshots and boot configuration are retained. No explicit reapply, rebuild or logout is required solely for this package update. The opt-in Reveal backend remains experimental; its existing compatibility checks and recovery path are unchanged.

# Pars Motion 0.1.157 - Reveal corner contact

- Borderless Wayland toplevels at two perpendicular physical output edges now qualify for optional titlebar-space reclamation even if KDE has restored only their geometry, not a tile association. A Qt-only read-only QObject bridge observes the owning window and output. It never changes placement, tiling, focus, shortcuts or saved sessions. Floating and single-edge windows retain their client area. Unknown state fails closed.
- The optional bridge is compiled locally and a separate-process QML import/behavior probe must succeed before installing a verified next-login overlay. No native binary is shipped and the old verified override remains unchanged on build or probe failure. Qt6 Qml development files are required for this mode. Actual KWin visual behavior still needs live testing.
- Retains the 0.1.156 blur mask fix and original SVG controls. No changes to layout, GPU, boot or other effect modules.

# Pars Motion 0.1.156 - Reveal mask and edge diagnostics

- Clears the non-maximized Aurorae decoration blur mask when a borderless header is fully hidden, restoring the original mask when visible. Content blur and global KWin effects are untouched. Maximized Aurorae uses a rectangular frame mask in C++; a collapsed 3px strip can still be blurred.
- Checks actual KWin edge flags and vertical maximization. Pixel-aligned floating windows remain fixed; the decoration API cannot establish their tile identity. No changes to session restoration or automatic tiling.
- Adds `titlebar inspect`, a read-only temporary KWin script to compare actual tile state, padding, frame/client geometry and edge contact. No layout snapshot changes. Live KWin/QML testing remains required.

# Pars Motion 0.1.155 - adaptive Reveal and single apply

- Decouples visual header hiding from geometry reclamation. Floating borderless windows retain full top-border height; only KWin-reported edge-snapped or maximized borderless windows can collapse it. Bordered windows keep their frame. Reset reveal state when snap state changes.
- Replaces separate Reveal install/enable/save/disable/refresh buttons with one master checkbox and the Appearance Save and apply footer. Local syntax checks, verified backup/recovery and explicit next-login staging remain. Old receipts are recognized and marked for an explicit update.
- Does not alter window-layout, GPU, boot, or other effect implementations. Live Qt/KWin validation remains required.

# Pars Motion 0.1.154 - Reveal and late-window recovery

- Allows editing enabled, verified Aurorae overrides for the next login. Syntax-checks the replacement, saves the previous verified directory and rolls back on a write failure. No automatic theme switch.
- Enables full collapse for eligible normal borderless windows when maximized-only is disabled. Side/bottom-bordered windows retain their frames in visual-only mode. Keeps original SVG assets, three logical pixels of hover area and discrete border changes; uses a faster-starting OutCubic reveal and InOutCubic hide. Actual client resize and hover behavior need live testing.
- Bounded 3.5-second login catch-up: desktop-file identity may match a changed window class; notification count prefixes are ignored. Deferred windows must acquire a new identity without changing geometry or desktop, and already placed windows are never moved again. KDE still owns app launching; no blank replacement browser or duplicate PWA is launched.
- `window-layout inspect` reads the current eligible windows without touching the stored snapshot. Assignment log records the requested desktop and immediately observed desktop ID. This does not prove subsequent app-side placement or session restoration.

# Pars Motion 0.1.153 - experimental full titlebar collapse

- Adds opt-in full collapse within the already opt-in Aurorae Reveal feature. Maximized windows retain the original theme and native buttons. Background and controls fade and slide together. Only the maximized top border is reduced, to a 3 logical pixel hover zone after the hide animation, and restored before reveal. No frame-by-frame geometry animation. One client-area change per completed transition remains unavoidable and may be visible.
- Fixed-geometry visual-only mode remains selectable. Non-maximized windows use visual-only behavior if included. No automatic activation or change to saved layout, boot or GPU settings.
- Requires local QML syntax check and real desktop testing. Old verified overrides can still be disabled.

# Pars Motion 0.1.152 — Aurorae visual-only Reveal prototype

- Preserves the installed Aurorae SVG renderer's original title bar assets, buttons and all border geometry. Animates only the native caption and buttons; the background strip remains.
- Explicit user-local override, strict source anchors, required local Qt syntax check, hashed recovery receipt, and no KWin config or system QML writes. Logout/login required to activate and restore.
- Existing legacy native module remains available for recovery only. Exceptions match title text because the installed KDecoration3 QML API does not expose the application class. No automatic migration or activation.
- Isolated tests and structural check against the supplied renderer passed; real Qt parsing and live desktop testing remain required. No window-layout or boot changes.

# Pars Motion 0.1.151 — bounded session restore and Reveal readiness

- Positions existing windows immediately when the login script runs. A maximum 1.2-second catch-up considers only newly mapped windows; each window is handled at most once. A session claim and lock prevent duplicate automatic invocations. Ambiguous incomplete multi-window groups are left alone unless their titles match.
- Maps saved logical geometry to current output dimensions and clamps to usable screen geometry. Existing snapshots are preserved. This does not guarantee placement before a window is first drawn by KDE.
- Automatic extra application launch is disabled, including old opt-in snapshots, because KDE and PWA startup can race. KDE/app session restoration owns reopening. Missing windows are reported rather than launched again.
- Pars Reveal distinguishes a protected KWin process environment from a missing plugin path. If systemd's session environment contains the expected path, an explicit activation may attempt the verified module with existing runtime readback and rollback. This is indirect evidence, not proof of KWin's environment. No native module or active decoration is automatically changed.
- Optional Node simulation and focused Python regression tests; live KDE testing remains required.

# Pars Motion 0.1.150 — experimental Pars Reveal

Adds a separately built KDecoration3 server-side titlebar module and an independent Appearance card with hover preview, animation duration, idle delay, window-class exceptions and a maximized-only initial test mode. Disabled by default. The previous decoration is recorded before explicit activation and can be restored. Application upgrade does not activate the module or change layout, shortcuts, effects, graphics or boot settings. See docs/TITLEBAR.md for limitations and test requirements.

# Pars Motion 0.1.149 — safe multi-window session restoration

- Fixes greedy window matching that could let one restored browser window take another window's saved position. Matching now assigns all target/candidate pairs globally; exact title and desktop identity take priority, and saved instance order outranks temporary geometry.
- Adds a class-wide instance ordinal fallback for cases where KWin temporarily omits a desktop-file ID. Distinct desktop-entry IDs remain separate, so installed web apps/PWAs are not confused with their parent browser.
- Changes missing-app launch behavior: Pars Motion launches an application only when KDE restored none of that application's windows, and launches it once. If one or more windows already exist, Pars Motion never starts the same app again just to fill a window count; the application's own session restore is responsible for its remaining windows and tab contents.
- Reports match strategy and partial application-window restoration. Does not alter KWin shortcuts, Super-key bindings, virtual-desktop definitions, GRUB, Plymouth, initramfs, or browser profiles.
- Adds regression coverage for the global-pairing strategy, ordinal-over-geometry precedence, missing desktop-file fallback, and no duplicate app launch when a matching window already exists.

# Pars Motion 0.1.148 — generic multi-application session restoration

- Generalizes window identity beyond browser-specific IDs: KWin desktop-file ID is preferred, with resource class/resource name as a safe geometry-only fallback. Detached browser windows, installed web apps/PWAs and ordinary KDE applications use the same capture and matching path.
- Adds an opt-in **Launch applications missing from the restored KDE session** setting. Missing apps are started through their XDG desktop-entry IDs (or their desktop `Exec` entry when `gtk-launch` is unavailable); Pars Motion waits for their KWin windows and restores their saved geometry. No Zen, Brave or other browser-specific branch is used.
- Preserves separate windows of the same application, including minimized and full-screen normal windows. Window matching uses desktop identity, class, role, resource name, normalized title, instance order and saved geometry.
- Makes session restoration bounded and reports partial results instead of waiting indefinitely when an app does not restore every saved window. Each app remains responsible for its own documents, browser tabs and URLs; its own previous-session option must be enabled for those contents to return.
- Clarifies that saving replaces the previous snapshot with currently open windows. Close windows you no longer want restored, then save again to forget them. One-shot session mode does not create permanent placement rules for later manual launches.
- Adds regression tests for generic desktop-entry launching, multiple same-app windows, field-code expansion, and partial session restoration. No background polling service, browser-specific settings, GRUB, Plymouth or initramfs changes are introduced by the app upgrade.

# Pars Motion 0.1.147 — Çoklu tarayıcı penceresi geri yükleme

- Aynı uygulama sınıfına sahip birden fazla pencere artık oturum modunda ayrı ayrı kaydedilir. Ayrılmış tarayıcı sekmeleri, pencere başlığı, resourceName ve örnek sırasıyla eşleştirilir.
- Oturum modu açıklamaları, kapatılan pencerelerin Pars Motion tarafından başlatılmadığını ve sonradan elle açılan pencerelerin eski konuma taşınmadığını açıkça belirtir.
- "Aynı uygulamanın ayrı pencerelerini kaydet" seçeneği eklendi; varsayılan olarak açıktır.
- Kalıcı KWin kuralları, aynı uygulamanın birden fazla penceresini güvenle ayıramadığı için çoklu pencere gruplarında engellenir; tarayıcılar için oturum modu önerilir.
- Tarayıcı sekme içeriklerinin ve URL'lerinin tarayıcının kendi oturum geri yükleme ayarıyla yönetildiği açıklığa kavuşturuldu.

# Pars Motion 0.1.146 — isolated Plymouth helper import fix

- Fixes the privileged Plymouth helper when it runs `boot_splash.py` directly under Python isolated mode (`-I`). The helper now resolves the installed package root and imports the shared artwork frame count with a valid package context.
- Adds a regression test that executes the exact direct, isolated helper entry point and verifies that the command-line parser loads successfully.
- Preserves the 0.1.145 per-element mascot/progress illumination, `wwoods` progress smoothing, 61-frame artwork, selected mascot, existing boot transaction, rollback records, GRUB configuration and active initramfs. App/package upgrade alone does not alter boot files; **Seçili simgeyi güncelle** remains an explicit action.

# Pars Motion 0.1.145 — progressive mascot and progress-bar illumination

- The Plymouth mascot core now fades from a restrained initial opacity to full brightness as the boot fraction advances; the detected-color halo grows on the same eased curve.
- The progress track stays dim and stable while the filled segment brightens progressively in sync with its fill position. The PNG background remains transparent, so the effect is confined to the mascot and progress bar rather than applying a screen-wide brightness overlay.
- Generated Pars Progress themes now use Plymouth's built-in `wwoods` asymptotic progress function instead of direct linear mapping, reducing abrupt jumps when systemd reports progress in discrete service updates. `ShowAnimationPercent=1.0` remains in place to preserve the safe 0–1 range.
- Bumps the artwork pipeline and immutable theme descriptor revisions so existing generated theme directories are preserved and the updated frames stage into a new content-addressed directory.
- Retains the 61-frame memory footprint, selected mascot, black background, native `two-step` plugin, dialogs, update mode, GRUB theme, and existing rollback transaction. The app upgrade alone does not modify active boot files; users explicitly choose **Seçili simgeyi güncelle** to apply the new effect.
- Adds regression tests for per-element alpha ramping, stable transparent background, progress-bar brightness, and the `wwoods` descriptor setting.

# Pars Motion 0.1.144 — system-wide launcher consistency

- The packaged desktop entry now invokes `/usr/bin/pars-motion gui` by absolute path. All accounts launching from the shared application menu therefore use the root-owned system package even if a per-user `~/.local/bin/pars-motion` shadows the shell PATH.
- Keeps the per-user launcher and per-user settings intact; terminal PATH resolution remains user-controlled.
- Adds a regression test for the absolute system launcher. No GRUB, Plymouth, initramfs, EFI, or active boot configuration is changed by this application/package update.

# Pars Motion 0.1.143 - safe Plymouth progress range

- Generated Pars Progress themes now set `ShowAnimationPercent=1.0` for the `two-step` module. With `UseEndAnimation=false`, this avoids the plugin's default 0.9 scaling from sending a progress value above 1.0 into a 61-frame animation for normal systemd progress values in the 0-1 range.
- Adds a descriptor revision to the content-addressed theme directory name. Existing immutable themes are left untouched; applying the selected mascot stages a new theme directory and rebuilds the verified initramfs through the existing backup/rollback transaction.
- Preserves the native `two-step` module, 61 progress frames, boot/shutdown/reboot animation choices, password dialogs, update progress bars, GRUB theme, EFI files and user preferences.
- App upgrade alone does not change active boot configuration. Users explicitly apply **Seçili simgeyi güncelle** to migrate an existing managed Pars Progress theme; the existing transaction backup and restore path remains authoritative.
- Adds regression tests for the 1.0 progress range and immutable-theme migration. No Plymouth, initramfs, GRUB or EFI files are modified by the application upgrade itself.

# Pars Motion 0.1.142 — root-only GRUB status-read fix

- Fixes the remaining unprivileged boot-display status error: the desktop UI no longer opens `/boot/grub/grub.cfg` (mode 0600) or the private Plymouth rollback journal. It derives the saved quiet/normal mode only from the exact recognized root-owned, readable Pars Motion drop-in.
- Keeps privileged apply/restore strict: the administrator operation still verifies the private transaction journal, generated GRUB Linux-entry arguments, checksums and external-drift guards before writing.
- Adds regression coverage proving that read-only status works when the generated GRUB configuration is inaccessible, while unknown or modified public drop-ins remain rejected. No file permissions are broadened; no boot settings, theme, mascot, initramfs or EFI files are changed by the app upgrade.

# Pars Motion 0.1.141 — unprivileged boot-display status fix

- Fixes the GRUB / Plymouth display-status control attempting to read the root-only `/boot/.pars-motion-progress/journal.json` from the desktop user session.
- The read-only UI now derives status from the exact recognized public GRUB drop-in and generated GRUB Linux-entry arguments.
- Privileged apply and restore operations continue to verify the private transaction journal, adopted-drop checksum and rollback state before changing files.
- Adds regression tests for inaccessible private journals and rejection of unknown or externally edited public drop-ins.

# Pars Motion 0.1.140 — integrated quiet boot and shutdown display control

- Adds an in-app control on the Boot animation page to hide or restore kernel console errors and all systemd service-status text on screen. Quiet mode uses `loglevel=0`, `systemd.show_status=false` and `rd.systemd.show_status=false`; system journal logging remains enabled.
- Applies the display mode only to verified normal Linux GRUB entries. Recovery entries, the selected GRUB theme, Turkish locale, Plymouth artwork, initramfs and EFI files are preserved.
- Adds strict recognition of the exact quiet-mode compatibility drop-in, updates the adopted rollback checksum, and keeps quiet-mode arguments intact when restoring a pre-existing Plymouth override. Unknown or externally edited files are refused.
- Adds a reversible in-app switch between quiet mode and the previous error-visible mode; no reboot occurs automatically.
- Preserves quiet display mode when changing the selected Plymouth mascot, including owned and pre-existing compatibility drop-ins.
- Adds regression coverage for owned and adopted drop-ins, normal/recovery entry preservation, external drift refusal, CLI dispatch, integrated GUI controls and mascot updates.
- The application upgrade itself does not change current boot settings. The new quiet display option is applied only when the user enables it in Pars Motion.

# Pars Motion 0.1.139 — V9 terminal helper migration and GRUB resolution contrast

- Recognizes the exact 1,401-byte V9-only terminal-color helper installed by the 0.1.138-era theme collection and migrates it atomically to the V10-aware helper. The migration is byte-exact; modified or unknown helper files remain blocked.
- Adds a regression test for activating Ice Glass Full HD from V9 while adopting the exact legacy helper, preserving the selected theme, locale, boot entries and original GRUB defaults.
- Improves the Standard / Full HD selector: the selected popup row now uses a high-contrast accent background with readable foreground text, while hover and unselected states use the normal field palette.
- Does not alter GRUB or Plymouth during app upgrade. The V10 theme remains an explicit user action; no automatic reboot is performed.

# Pars Motion 0.1.138 — GRUB timeout bar and quiet boot/shutdown status

- Adds the native GRUB `__timeout__` progress bar to all 12 available theme profiles (10 main themes and two reference themes) in Standard and Full HD layouts. It fills during the existing five-second automatic boot countdown; the timeout value and boot entries are unchanged.
- Introduces immutable V10 theme assets and a guarded V9-to-V10 migration. Existing V9 themes remain on disk for rollback; the active theme is not changed by the application upgrade.
- Changes Pars Progress kernel arguments to show only systemd errors (`systemd.show_status=error` and `rd.systemd.show_status=error`) while retaining kernel error visibility and the existing Plymouth splash. Previously issued `auto` arguments remain recognized for safe restore.
- Adds an explicit, rollback-backed quiet-status helper for the exact previously adopted Plymouth drop-in. It verifies the GRUB diff, preserves the selected theme and Turkish locale, updates the adopted rollback checksum, and never edits initramfs or reboots.
- Does not change the selected Plymouth mascot, initramfs, boot timeout, SDDM, panel effects or GPU configuration during app upgrade. The user explicitly applies the V10 GRUB theme and quiet-status helper.

# Pars Motion 0.1.137 — adopt the verified Plymouth compatibility drop-in safely

- Fixes boot-splash activation when the exact Plymouth GRUB compatibility drop-in already exists, including the one-line form created during the 0.1.136 recovery steps.
- Accepts only byte-for-byte known current or legacy Pars Motion argument files; unknown or edited overrides remain blocked. The generated GRUB candidate must still contain the complete recognized arguments in every normal Linux entry, and the normalized candidate must match the prior configuration exactly.
- Records whether the drop-in pre-existed and its SHA-256 in the root-owned transaction journal. Rollback preserves a pre-existing drop-in and its boot arguments, while removing only a drop-in created by the transaction.
- Preserves later GRUB visual-theme changes during rollback and retains the existing native `grub-script-check`, initramfs member verification, fallback-kernel protection and no-automatic-reboot behavior.
- Adds regression tests for adopting the exact one-line recovery file, rejecting modified files, requiring matching GRUB arguments, and preserving pre-existing settings on rollback.
- App upgrade itself does not modify GRUB, Plymouth, initramfs or boot settings; activation remains an explicit user action.

# Pars Motion 0.1.136 — additional golden-orange planet mascot

- Adds the user-supplied bright golden-orange planet as a separate selectable boot mascot beside the existing nine Galaxy images, blue whale, white moon and original Parsu choices.
- Converts the supplied WebP artwork to a transparent 512×512 RGBA PNG, removes only the edge-connected black background, and registers its own selector icon and localized label in English, Turkish, German, French and Spanish.
- Uses the existing image-aware accent detection and 61-frame Plymouth artwork pipeline; the new mascot has a warm gold-orange glow (#f7b039) that strengthens with boot progress.
- Preserves all existing mascot IDs, selection preferences, custom-image import, preview layout and explicit Seçili simgeyi güncelle activation.
- Does not change the active Plymouth theme, initramfs, GRUB parameters, boot timing, SDDM, Dock Wave, panel QML or user preferences during app upgrade.

# Pars Motion 0.1.135 — nine additional Galaxy boot mascots

- Adds the nine supplied Galaxy-style images as separate selectable entries in the existing Açılış animasyonu picker: realistic moon, blue whale, moonlit whale, cratered moon, three origami-whale variants, orange planet and pastel moon.
- Bundles transparent 512×512 PNG artwork, shows each image as its own selector icon and uses the existing local preview and 61-frame Plymouth glow pipeline. Each image keeps its detected accent color; the glow strengthens with the estimated boot fraction.
- Preserves the existing Parsu, Mavi Balina, Beyaz Ay and custom-image choices, selected-mascot preference, current preview layout and explicit Seçili simgeyi güncelle activation.
- Does not change the active Plymouth theme, initramfs, GRUB parameters, boot timing, SDDM, Dock Wave, panel QML or user preferences during app upgrade.

# Pars Motion 0.1.134 — selectable whale and white moon boot mascots

- Adds two separate built-in Plymouth mascot choices to the existing Açılış animasyonu selector: a luminous blue whale and a white full moon.
- Uses the existing alpha-safe artwork pipeline and fraction-linked 61-frame glow generation; the whale glow follows its detected cyan-blue accent and the moon glow remains white, growing with boot progress.
- Keeps the current preview layout, custom-image import, selected-mascot preference, Plymouth two-step plugin, progress bar, active theme and boot configuration unchanged until the user explicitly chooses Seçili simgeyi güncelle.
- Leaves the Galaxy Store reference images out of this release until the user supplies the actual icon files; each supplied image can then be added as its own selectable mascot.

# Pars Motion 0.1.133 — theme-matched SDDM power confirmation panels

- Reworks the shutdown, restart and suspend confirmation overlay in all nine Pars SDDM themes so its surface, border, scrim, corner geometry, divider and secondary button follow the selected theme rather than sharing one hard-coded dark-teal panel.
- Adds action-specific power, reboot and sleep SVG artwork to the confirmation panel while preserving the existing SDDM power API calls, explicit confirmation, Escape cancellation and keyboard focus flow.
- Extends the isolated SDDM mock test to verify all three action-to-icon mappings without invoking real shutdown, restart or suspend operations.
- Keeps the active SDDM theme, SDDM service, PAM, session settings, login flow, Dock Wave, boot splash and user preferences unchanged. SDDM theme files update only after the user explicitly runs the theme collection update.

# Pars Motion 0.1.132 — render-synchronised Control Station click motion

- Drives the Control Station icon's open/close transition with Qt Quick `FrameAnimation`, so progress updates are synchronised to rendered frames instead of the generic `NumberAnimation` timer.
- Preserves the existing motion styles, duration scaling, geometry equations, exact endpoints, and continuous reversal from the current progress value.
- Runs the frame clock only while the Control Station icon is opening or closing; it remains stopped when settled and is not instantiated for Dock Wave replicas. Emits one bounded frame-count/elapsed-time summary when a click transition completes, never a per-frame log.
- Leaves Dock Wave's existing 144 Hz frame clock, placement solver, panel geometry, native task interaction, launcher animation, and user preferences unchanged.
- Adds regression tests for render-clock use, transient activation, replica isolation, and reversal continuity.

# Pars Motion 0.1.131 — suppress insignificant replica transform writes

- Applies a subpixel deadband to Dock Wave replica X and scale updates, avoiding QML notifications for changes smaller than 1/64 logical pixel and 1/4096 scale units; Y geometry remains exact.
- Adds separate X, Y and scale write counters plus a bounded subpixel-skip counter so the next live report identifies which replica properties drive apply cost.
- Keeps the 144 Hz FrameAnimation cadence, placement equations, interaction geometry, native task synchronization and tray transforms unchanged.
- Avoids populating reusable crowded-layout weight/width arrays on the common non-crowded path; the arrays are filled only when a fit retry is required.
- Adds regression tests for deadband boundaries, non-finite values, workspace reuse and crowded-layout numerical parity.

# Pars Motion 0.1.130 — reuse Dock Wave placement workspace and profile placement writes

- Reuses the Dock Wave solver arrays and result records across render frames, avoiding repeated per-frame array and object allocation in the active placement path.
- Reuses the already calculated magnification weights and item widths in the crowded-panel fit path instead of evaluating cosine weights a second time.
- Extends the bounded 10-second performance summary with solver time, replica-apply time, replica property-write count, processed item count and native tray transform-write count.
- Keeps the existing placement equations, geometry bounds, task synchronization, native tray behavior and 144 Hz FrameAnimation cadence unchanged.
- Adds regression coverage for workspace reuse and numerical parity in normal, crowded and idle layouts.

# Pars Motion 0.1.129 — reduce redundant task-replica property updates

- Task-copy synchronization now compares native task and indicator values before assigning replica properties, avoiding redundant QML change notifications while the pointer moves.
- The standalone task-wave fallback reuses the same changed-only metadata synchronization and avoids rewriting unchanged geometry properties.
- Adds bounded task-copy synchronization counters (calls, elapsed milliseconds and changed property writes) to the existing 10-second panel performance summary.
- Preserves native 144 Hz FrameAnimation cadence, pointer sampling, task interaction, indicator state, panel geometry and existing user preferences.

# Pars Motion 0.1.128 — identify Plasma CPU consumers by thread

- Extends the read-only phased performance sampler with per-thread CPU measurements for Plasma and KWin, identifying whether the GUI, render or worker threads dominate panel-hover load.
- Adds a privacy-limited inventory of active Plasma applet plugin IDs only; applet settings and user content are not collected.
- Retains the three-phase idle/hover/recovery comparison and existing QML work counters.
- No runtime animation cadence, panel layout, GPU setting or user preference is changed by this diagnostic-focused release.

# Pars Motion 0.1.127 — profile active panel work and reduce repeated geometry synchronization

- Adds a bounded, 10-second active-wave QML profile summary for tick, pointer sampling, group discovery and placement work. It aggregates counters and emits one journal record rather than logging per frame.
- Reduces moving-pointer full-panel geometry discovery from 96 ms to 128 ms; settled discovery moves from 192 ms to 256 ms. Slow-frame backoff is adjusted proportionally, while held-click recovery remains 32 ms.
- Reduces task-copy synchronization from 64 ms to 96 ms. Native pointer sampling and the 144 Hz FrameAnimation render cadence remain unchanged.
- Throttles tray-focus diagnostics to one record per 3 seconds and native pointer-observer diagnostics to one per 10 seconds.
- Includes the new PERF summary in the read-only performance report.
- Adds regression tests for profiling-window bounds, counter reset, scan cadence and diagnostic throttling.

# Pars Motion 0.1.126 — reduce active pointer callback and geometry scan overhead

- Active FrameAnimation now consumes the latest native pointer state directly; repeated HoverHandler/MouseArea events no longer allocate a Qt.callLater callback for every render tick.
- Moving-pointer full-panel geometry discovery is reduced from 64 ms to 96 ms while the 144 Hz render-clock animation remains unchanged.
- Held-click recovery remains at 32 ms; settled and slow-frame discovery retain their existing bounded intervals.
- Native panel child and tray delegate topology changes invalidate cached geometry immediately, so the slower discovery cadence does not delay structural updates.
- Added regression coverage for callback coalescing, geometry scan cadence, and immediate topology invalidation.

# Pars Motion 0.1.125 — reduce panel hover overhead and add phased diagnostics

- Expose a cheap task-applet pointer-activity boolean so the panel coordinator does not build filtered task-art lists or map geometry just to evaluate hover activity.
- Use the cheap activity signal before asking for native pointer geometry; retain the existing geometry fallback for older state objects.
- Throttle high-frequency POINTER and TRAY_FOCUS diagnostics independently by event code, preventing interleaved events from bypassing duplicate suppression and flooding the journal.
- Add a read-only three-phase panel performance sampler comparing idle baseline, panel hover and idle recovery CPU/GPU usage, plus relevant recent QML/OpenGL and kernel DRM messages.
- Preserve Dock Wave frame cadence, native KDE artwork, panel layout and user preferences.

# Pars Motion 0.1.124 — include verification support assets in DEB package

- Include the GRUB VM helper and design-reference fixtures beside the installed test suite so packaged verification does not fail on missing source assets.
- Include the read-only panel diagnostic script at the project-relative docs path expected by the installed regression test, while retaining its user-facing copy under /usr/share/doc.
- Keep the v0.1.123 tray-observer lifecycle and polling changes unchanged.

# Pars Motion 0.1.123 — safe tray observer lifecycle and lower scan overhead

- Make tray observer cleanup tolerant of QML objects already destroyed by their native delegate parent; stale cleanup can no longer abort the observer synchronization pass.
- Centralize cleanup of handlers, mouse-signal bridges and transform effects, including component teardown and effect replacement.
- Skip recursive MouseArea discovery while the visible tray delegate topology is unchanged; repeat the deep walk at a bounded interval and immediately when the delegate list changes.
- Reduce fallback observer polling from 500/1500 ms to 750/2500 ms while preserving native pointer events and active frame-clock animation.
- Add regression coverage for already-destroyed QML objects and observer topology scan throttling.

# Pars Motion 0.1.122 — stop repeated Dock Wave rebuilds on disappearing native items

- When a native panel delegate disappears during an active Dock Wave, report its plugin and slot index, restore the native panel, and wait for pointer exit before retrying. This prevents repeated overlay create/destroy cycles while Plasma is replacing a delegate.
- Keep the fallback local to the affected hover interaction; other Pars Motion effects and panel layout remain unchanged.
- Add a regression test for the pointer-exit retry guard.

# Pars Motion 0.1.121 — panel diagnostics and frame-health reporting

- Panel tray-observer failures now include the bounded QML exception stack instead of the generic "observer sync failed" message.
- Active Dock Wave frame-delay reports include measured frame gaps and the native-fallback decision; recovery is reported after a sustained healthy interval. No extra timer or continuous polling was added.
- Added a read-only target diagnostic report for Plasma/KWin, display modes, DRM/GPU driver details, short process CPU/RSS sampling, and filtered recent panel/kernel journal entries.
- No GRUB, Plymouth, SDDM, panel layout, animation preference, or window-layout setting is changed by the diagnostic script.

# Pars Motion 0.1.120 — GUI, GRUB and window restoration refinements

- Fixed GRUB terminal color helper theme selection.
- Restored the verified Lunar Shore preview asset.
- Improved boot splash layout for narrow screens and German translations.
- Updated GUI regression tests and current feature expectations.
- Verified system launcher selection for automatic window restoration.

# Pars Motion 0.1.119 — correct system autostart launcher

- System installations now prefer /usr/bin/pars-motion for automatic window restoration.
- Prevents the older user-local launcher from being selected accidentally.
- Adds regression coverage for system launcher selection.

# Pars Motion 0.1.118 — reliable session window restoration

- Retries KDE window discovery for up to 90 seconds.
- Marks restoration complete only after all saved windows are applied.
- Adds regression tests for partial restoration and timeout handling.

# Pars Motion 0.1.117 — exclude Pars Motion from saved window layouts

- Excludes the Pars Motion control window itself from session snapshots and persistent KWin application rules. Saving from the GUI now captures only the user's desktop applications, not the layout-management window.
- Generates the KWin probe exclusion list from one shared Python set so status reporting and actual capture cannot drift apart.
- Preserves the session-based and application-rules modes from v0.1.116.

# Pars Motion 0.1.115 — session-scoped window layout restoration

- Corrected the v0.1.114 window-layout design: saving a layout no longer writes per-application KWin Remember rules.
- The saved snapshot is restored once at KDE autostart phase 2, after KSMServer has reopened the previous session. Later manual app launches are not repositioned.
- Uses a one-shot KWin script and plain rectangle-like geometry objects supported by KWin 6; removes the unsupported `Qt.rect()` call that caused `Qt is not defined`.
- The v0.1.114 state is migrated on the next save: only Pars Motion-owned Remember rules are removed, and the original KWin rules file is restored when it has not been externally changed. Other KWin rules are preserved.
- Screen-capture utilities including Flameshot and Spectacle are excluded from the saved application layout.
- Automatic restore can be disabled and the saved snapshot removed from the Pars Motion page or CLI.

# Pars Motion 0.1.114 — Wayland window layout save/restore

- Added a Wayland/KWin window-layout manager for KDE Plasma 6.3.6. It captures normal application windows through the KWin scripting API: desktop-file identity, resource class/role, frame geometry, virtual-desktop ID and output.
- Added reversible KWin Remember rules for position, size, virtual desktop and screen. Users can still move or resize windows after they open; rules do not permanently force geometry.
- Added CLI commands `window-layout save|apply|status|restore` and a dedicated Window Layout page in the Pars Motion GUI.
- Save does not launch or close applications and does not alter KDE's session restore mode. KDE remains responsible for reopening apps; KWin rules place matching windows when they appear.
- Existing `kwinrulesrc` rules are preserved. Pars Motion stores the original file, removes only its own rules on restore, and preserves external edits.
- Duplicate same-class windows without distinct roles are skipped rather than assigned overlapping positions. The current implementation targets the user's single-output Wayland configuration and records output identity for verification.

# Pars Motion 0.1.113 — SDDM teması ile KDE kilit ekranını eşitleme

- Dokuz Pars SDDM temasının `assets/background.jpg` görseli KDE kilit ekranına otomatik eşitlenir.
- Görseller doğrulanmış paket manifestine göre kontrol edilir ve `~/.local/share/pars-motion/lockscreen/` altına kullanıcı kapsamında kopyalanır.
- Yalnızca `kscreenlockerrc` içindeki `WallpaperPlugin`, `Image` ve `PreviewImage` değerleri yönetilir. Parola, saat, kullanıcı fotoğrafı, kilit süresi, oturum ve güç davranışları değiştirilmez.
- İlk eşitlemede önceki değerler `~/.local/state/pars-motion/lockscreen-wallpaper.json` içinde saklanır. Tema değişimleri yedeklenen ilk kullanıcı değerlerini korur; kullanıcı bu üç değerden birini dışarıdan değiştirirse yeni değer geri yükleme hedefi olarak yakalanır.
- SDDM tema aktivasyonu başarılı olduktan sonra kilit ekranı eşitlenir. SDDM aktivasyonu başarısızsa kilit ekranı ayarlarına dokunulmaz.
- SDDM temasını geri yükleme/rollback işlemi, yönetilen kilit ekranı değerlerini de geri yükler. Dışarıdan değiştirilmiş değerlerin üzerine yazılmaz.
- `lockscreen-theme status|sync|restore` CLI komutları eklendi.
- Kilit ekranı QML dosyaları ve kimlik doğrulama mekanizması değiştirilmedi.

# Pars Motion 0.1.112 — text-free terminal wallpaper for the two reference themes

- Added `terminal-background.png` in Standard and Full HD for `Pars Motion` and `Pars Motion Secure` only. These images remove the baked-in logo, title/subtitle and keyboard-help strip so GRUB command/edit text cannot overlap wallpaper lettering.
- Kept the original `background.png` files unchanged for the normal boot-menu screen.
- QEMU previews use the text-free wallpaper only for those two themes; all other ten themes continue using their existing background in `c` and `e`.
- The managed live GRUB helper now emits the terminal-only background command for the two reference themes and retains the existing color palettes for every theme.
- Added exact v0.1.111 helper and staged-theme migrations. Unrecognized files are still rejected without overwrite.

# Pars Motion 0.1.111 — keep the selected theme visible in GRUB terminal modes

- Fixed the QEMU preview configuration: it now explicitly loads the selected theme wallpaper into `gfxterm` and loads `gfxmenu` before entering the menu. Previously, the menu used the theme's `desktop-image`, but leaving it with `c` or `e` returned to a plain black gfxterm screen because the disposable test configuration had no `background_image` command.
- Applied the same wallpaper setup to the temporary `preview.cfg` generated for each theme.
- The `c` command window can now use the theme's existing `terminal-box` nine-slice and terminal palette. The `e` editor keeps the theme wallpaper and readable terminal colors; GRUB's built-in entry editor does not expose the full gfxmenu widget tree.
- No menu artwork, menu geometry, theme backgrounds, boot entries, or persistent host GRUB settings were changed.

# Pars Motion 0.1.110 — sharp GRUB artwork and themed terminal views

- Fixed reference-theme blur by inpainting only the masked panel ROI at full source resolution; untouched logo, title, footer and background pixels are no longer downsampled/upscaled.
- Added palette-matched terminal-box nine-slice assets and centered terminal geometry to all 12 GRUB themes, in Standard and Full HD variants.
- Made gfxterm text backgrounds transparent (black is GRUB gfxterm transparent) so the terminal-box and theme wallpaper remain visible in both `c` and `e` views.
- Extended managed color policy to every theme; exact v0.1.109 settings and helper are accepted for safe in-place migration.
- Preserved all existing boot entries, theme menu layouts and unrelated settings.

# Pars Motion 0.1.109

- Narrow the Pars Motion and Pars Motion Secure menu panels by approximately 10%, with exact horizontal centering and equal side margins in Standard and Full HD.
- Move the supplied screenshot panel and normal/selected row artwork into native GRUB nine-slice widgets; remove the old full-width panel and sample rows from the wallpaper so the panel itself scales with the live menu.
- Add a blue-glass nine-slice terminal box, compact centered terminal geometry, and white-on-blue terminal colors for the `c` command line and `e` editor.
- Persist terminal colors with an exact, inert-unless-selected `/etc/grub.d/06_pars_motion_terminal_colors` helper; preserve the non-visual configuration comparison and rollback checks.
- Update the offline gallery and browser preview to use each reference theme's own geometry and baked-in header/footer.
- Preserve the active Azure Modern V9 theme, all previous themes, EFI settings, boot entries, and no-reboot installation behavior.

---

# Pars Motion 0.1.108

- Fix GRUB theme parser failures in Pars Motion and Pars Motion Secure: convert all four layout percentages to integer tokens, as required by GRUB's theme parser.
- Add regression coverage to prevent decimal percentage values from entering generated GRUB theme files.
- Preserve both screenshot-derived designs, all existing themes, and the currently active Azure Modern V9 configuration.
- Installation still does not activate GRUB or reboot the host.

---

# Pars Motion 0.1.107

- Added two screenshot-matched GRUB themes: Pars Motion and Pars Motion Secure.
- Preserved all existing themes and native dynamic boot-menu behavior.
- Updated gallery previews, offline browser preview and asset manifest for both resolutions.
- No host GRUB/Plymouth activation or reboot is performed by installation.

---

# Pars Motion 0.1.106 — Exact migration for the observed V6 GRUB override

- Recognize one byte-exact V6 Azure Modern Full HD drop-in captured from the target (`1920x1080,1024x768,800x600,640x480,auto`). This safely permits the V9 migration that was previously blocked while retaining strict refusal for all other unknown drop-ins.
- Preserve the observed V6 theme path, marker and background path as a single exact legacy state. Existing journal, candidate validation, non-visual byte comparison, atomic writes and rollback are unchanged.
- Add a regression test that verifies exact recognition, V6-to-V9 activation, and restore. No host GRUB files are changed by application installation.

# Pars Motion 0.1.105 — First system keyboard layout in QEMU GRUB preview

- Read the first enabled layout and matching variant from the active KDE `~/.config/kxkbrc`; fall back to `/etc/default/keyboard` when KDE layout switching is disabled or unavailable.
- Compile the selected XKB layout into a temporary GRUB `.gkb` file with `grub-kbdcomp` (or the `ckbcomp` + `grub-mklayout` fallback).
- Load the map only in the disposable QEMU GRUB test, adding GRUB's AT/USB keyboard input modules while retaining the firmware console fallback.
- Do not change `/etc/default/grub`, `/etc/grub.d`, `/boot/grub/grub.cfg`, EFI variables, or the host keyboard configuration. No reboot is required.
- If no configured XKB layout or compiler tools are available, report the condition rather than silently claiming that the system layout was applied.
- Focused keyboard-layout parsing/compiler tests and GRUB preview regression tests are included. Native QEMU/GRUB execution remains a target-side check if those tools are unavailable in the build environment.

# Pars Motion 0.1.104 — Centered GRUB V9 and terminal readability

- Correct the horizontal geometry for all ten GRUB designs: the 68% Standard panel starts at 16%, and the 60% Full HD panel starts at 20%. The title, subtitle and boot menu share the same centered bounds; the footer remains centered independently. Update the native theme files, generator, resolution metadata, browser preview, manifest and 20 gallery previews together.
- Add a separate GRUB V9 revision. Preserve V8/V7/V6/V5/V4 managed drop-in recognition, migration and restore behavior; staging V9 never overwrites the user's already-staged V8 files.
- Increase the terminal font to 16 px Standard / 20 px Full HD. Generate a distinct `Pars V9 Terminal` PF2 font with a larger descender reserve and cell height; menu/title/caption font sizes remain unchanged. Give Azure Modern's terminal messages white text on a dark navy background.
- Update the disposable QEMU script to use V9 fonts and show the long recovery submenu plus `c`/`e` checks. Install the helper beside the app so it remains available after the temporary installer directory is removed. The VM uses a temporary ISO and temporary firmware variables; it does not reboot the host or write to host disks.
- Do not change Plymouth kernel arguments or suppress boot errors. The supplied boot journal was captured without access to the system journal, so it does not identify the brief post-splash text source. A privileged, read-only system-journal capture is still needed before changing status visibility.
- Candidate status: offline unit/asset tests and shell syntax checks are reported in the release report. QEMU/GRUB native binaries are unavailable in the build environment, so no VM or real GRUB rendering pass is claimed.

# Pars Motion 0.1.103 — D4 boot artwork and GRUB V8 candidate

- Keep the Plymouth canvas and 61-frame timing at 392 × 296; upgrade the image pipeline to premultiplied-alpha resampling to avoid dark fringes around antialiased mascot edges. Regenerate the bundled default frames and manifest with the same preview/runtime renderer. The frame payload is 2,783,994 bytes (2.65 MiB), excluding initramfs compression overhead.
- Add three independent mascot choices: eye-accent white face, fully filled white front head, and a white side-profile cheetah illustration. Preserve all existing mascot choices and custom-image support. New side-profile artwork is an original project illustration, not an official Pardus brand asset.
- Add GRUB V8 visual assets with 8× supersampled, semantically distinct Pardus-inspired cat, Linux penguin, GNU, Debian spiral, Windows, firmware, recovery and generic OS icons. Keep the 10 themes and both bundled background resolutions.
- Synchronize native GRUB layout, `resolutions.json`, theme generator, browser preview and gallery. Keep the Standard panel at 68% and Full HD at 60%; use a 16 px Standard menu font so a long recovery entry fits within the compact panel. Keep three visible rows and the scrollbar.
- Use only graphics modes at or below the bundled 1920 × 1080 Full HD assets. Preserve the exact pre-V8 GRUB override strings and V7/V6/V5/V4 restore paths; the new V8 theme remains a separate staged revision.
- Do not change Plymouth kernel arguments or activate GRUB/Plymouth during ordinary application installation. The source of post-progress boot messages still needs a read-only target boot-log diagnosis. V7 terminal PF2 metrics are retained; `c`/`e` descender rendering still needs a real GRUB test.
- Candidate validation: targeted artwork/Plymouth/GRUB/preview/localization tests and core verification results are recorded in the release report. PyQt6, native GRUB tools and a live Plymouth boot path are unavailable in the build environment; this is not a stable-release claim.

# Pars Motion 0.1.102 — Preserve GRUB locale

- Preserve the exact native gettext header when C.UTF-8 regeneration omits it; require byte-for-byte equality after removing only the intended Plymouth arguments. Recheck the final candidate with grub-script-check before publication. All other differences still block activation. No UI, effect, power or recovery changes.

# Pars Motion 0.1.100 — Accessible interaction colors

- Add a shared dark/light visual token system for controls, cards, navigation, menus, and status labels.
- Give combo boxes a dedicated tinted drop-down area and high-contrast chevron; style spin-box arrows consistently.
- Clarify primary, secondary, destructive, selected, hover, pressed, disabled, and keyboard-focus states.
- Improve checkbox, radio, slider, list, popup-menu, tooltip, and scrollbar affordances.
- Replace low-contrast native disclosure arrows with accent-colored chevron icons.
- Preserve all actions, settings, and native feature logic. Styling is static and adds no timers or background work.
- Validate the palette against WCAG contrast targets: 4.5:1 for text and 3:1 for meaningful control indicators. Real Qt/Plasma rendering still requires target-machine validation.

## 0.1.99 — Separate GRUB and Plymouth actions
- Remove the shared sticky footer from the combined GRUB/Plymouth page. Keep the GRUB apply and undo-selection actions inside the GRUB section, with its current/selected status shown locally; Plymouth keeps its own Enable/Update and Restore actions. This prevents an unrelated GRUB action/status from remaining visible while the user is configuring the boot animation.
- Make the GRUB apply button explicitly say it changes the boot-menu theme, add a clear step heading and explain that the boot animation is configured separately. Keep the optional one-time test, resolution, restore, previews, all ten themes, mascot choices, custom image support, preflight checks and rollback behavior.
- Update GUI interaction tests for section-local actions and footer isolation. Qt GUI tests require PyQt6 and target-device confirmation; native GRUB/Plymouth behavior is unchanged.

## 0.1.98 - GRUB workflow simplification
- Remove the duplicate theme selector; the visual gallery is now the only visible way to choose a design. Keep the existing selection model and all ten themes.
- Move the primary apply action to the persistent footer so it remains visible while browsing the gallery. Show an explicit selected marker on the chosen card and clarify that the larger preview never changes settings.
- Move resolution, one-time testing and restore actions into a clearly described collapsed options area. Keep every operation and the existing safety/rollback flow.
- Replace legacy revision jargon and technical footer instructions with concise status messages. Hide the unrelated effects counter outside the effects page.
- Update the GUI interaction tests for the single-selection flow and fixed apply action.

## 0.1.97 — Simplified boot settings
- Reorganize the GRUB page into a clear choose → preview → apply flow. Rename the permanent action, show the current/selected state in plain language, and remove the duplicate generic footer apply button from this page while retaining the selection-cancel action and Ctrl+S shortcut.
- Move the optional one-time GRUB test into a collapsed Advanced options section. Explain that it does not change the permanent theme; after staging, show the reboot/GRUB-console steps and the exact `source` command with a copy control. Keep the local per-theme preview and all ten designs.
- Simplify the boot-animation page: logo choice, detected glow color, preview, readiness message, and one clear Enable/Update action. Show Restore only when a managed backup exists. Move status refresh and raw theme/kernel diagnostics into collapsed Advanced information; the quick status check remains automatic and the full safety check still runs before any write.
- Replace successful raw-log dialogs with plain-language outcomes and collapsible technical details. Add tooltips and translations for the new guidance. No boot capability, safety check, rollback, theme, image option, or action was removed; advanced operations remain available.
- 106 focused non-GUI tests passed (Plymouth, artwork, GRUB, preview and localization). The full non-GUI suite exceeded the five-minute execution window; Qt GUI interaction tests could not run because PyQt6 is unavailable in this build environment. Target-device GUI and native boot rendering remain to be verified.

## 0.1.96 — Fontconfig cache compatibility
- Allow only the exact generated Fontconfig cache blobs (`var/cache/fontconfig/*-le64.cache-N`) to be absent when rebuilding a candidate initramfs; these derived cache files can be regenerated. All other non-theme archive members remain protected by the existing strict comparison.
- Add regression tests for the observed Pardus cache entries and ensure unrecognized files and critical members such as cryptsetup still block activation.

## 0.1.95 — Selectable, color-aware Plymouth mascot
- Replace the fixed white Parsu in Pars Progress with three bundled artwork choices: white line-art, golden Parsu and cream Parsu. Add a custom-image picker; persist the selection per user and preview it before activation.
- Remove a flat, edge-connected image background, fit the subject to the Plymouth frame, detect its dominant foreground color and render a soft matching glow whose intensity rises across all 61 fraction-linked frames. The progress bar continues to follow Plymouth's estimated boot fraction.
- Generate custom frames with the Python standard library after Qt converts the selected file to RGBA PNG; no Pillow runtime dependency, daemon, timer or new boot process. Cache frame sets by image checksum and stage each selection in its own immutable, content-addressed Plymouth theme. Switching a managed active mascot first restores the verified previous initramfs and then stages the new theme; rollback and GRUB safeguards remain in place.
- Hide Plymouth boot-status text beneath the mascot while retaining genuine kernel/firmware errors and native update/password dialogs. Validate the generated frame manifest, SHA-256 hashes, PNG dimensions, chunk CRCs and candidate initramfs membership before publication. Preserve native password-dialog assets, update modes, recovery entries, fallback kernel images and the original spinner journal.
- Increase the separate GRUB V7 terminal font descent reserve and maximum cell height to give lower glyph strokes more room in edit/command-line screens; the change affects only terminal metrics, not glyph bitmaps or menu typography.
- 91 targeted artwork, Plymouth, GRUB and localization regression tests pass. The full project suite did not complete within the five-minute environment limit; target-native Plymouth/Qt GUI rendering still requires verification. This build environment does not include PyQt6 or a live Plymouth/GRUB boot path.

## 0.1.94 — GRUB V7 terminal metrics and Pars Progress
- Retain all ten V6 designs and the validated background/menu/heading fonts. Give the separate local terminal PF2 explicit extra ascent/descent and cell height, without modifying glyph bitmaps; stage all 20 V7 variants separately and recognize the previous V6 override. Native `c`/`e` rendering remains a target test.
- Add a black Plymouth two-step theme using the existing white Parsu artwork and 61 fraction-linked, compact pre-rendered frames (progress bar and increasing logo glow). Retain native dialog assets and native update progress modes; no spinner frames or forced completion delay in the new theme. The displayed fraction is Plymouth's estimate, not exact measured boot work. The GUI includes an illustrative still and an explicit activation action.
- Require a running one-time `plymouth.ignore-udev` boot before first activation. Add only that tested compatibility option, `loglevel=4`, `systemd.show_status=error` and `rd.systemd.show_status=error` to normal GRUB Linux command lines. Never add debug flags; keep error reporting, recovery entries, existing menu entries, saved default and EFI unchanged. Earlier firmware/GRUB messages and genuine failures may still be visible.
- Build and verify the running kernel initramfs in isolation, including every new theme asset's checksum. Generate a candidate GRUB configuration with a private defaults-directory bind and reject all differences except the four exact normal-entry parameters. Keep the previous spinner journal and fallback kernel images; restore the previous animation/config and remove only the managed parameters, even after a later visual theme change. Unknown/stale states refuse writes. No package or driver installation, automatic restart or new resident service.
- 511/511 core tests passed (including 15 new progress fixture tests and two terminal/migration tests). Native Plymouth/GRUB tools, QEMU and PyQt6 unavailable in the build environment. Native rendering, full UI interaction, driver handoff and glyph clipping are not measured; validate on the target before calling the fixes visually verified.

## 0.1.93 — GRUB V6 compatibility and Plymouth diagnostics
- Fix the unquoted `terminal-border` global property in all 20 theme variants. Explicitly validate theme grammar and PNG IHDR, chunk CRCs, non-interlaced 8-bit RGB/RGBA format, dimensions and asset references before staging. Select the validated theme background for the secondary Debian GRUB wallpaper path; reject unexpected background commands and preserve nonvisual boot configuration comparisons.
- Recognize V4 and V5 managed overrides and stage V6 separately; preserve existing themes, EFI, boot entries and rollback controls. No boot changes during app installation.
- Add `boot-splash diagnose` (administrator-authorized, read-only checks): actual initramfs spinner assets, renderers, early graphics modules, managed backup/image checksums and preflight result. Require graphical renderer in new Plymouth candidates. Actual display and splash timing remain hardware-dependent.
- 494 core tests passed, including 40 GRUB and 25 Plymouth tests. Native GRUB/QEMU and live Plymouth rendering not available in the build environment; test the selected theme in a disposable VM before persistent activation.

## 0.1.92 — Frame-clock panel motion / launcher morph
- Drive active combined-panel and task-fallback motion from Qt Quick FrameAnimation (Qt 6.4+). Stop the frame clock at rest; preserve 500 ms idle fallback and use 64 ms stationary-hover maintenance. Native passive pointer events wake motion, and deliberate maintenance ticks cannot trigger the overload detector.
- Start launcher expansion/reversal directly from cached native signals; avoid duplicate geometry scans on popup events. Defer GPU readbacks and nonessential appearance reads during the morph. Use a direct Kirigami native-icon mirror for supported sources; retain ShaderEffectSource for unknown/custom sources and native restore on failure. Keep one shared phase and all 28 styles, colors and existing durations.
- Cache the classic gear rotor; animate only the accent hub opacity. Preserve existing folder, Konsole, tray and Control Station effects, user selections, reduced-motion preference and transaction safeguards. No new persistent service, no boot/login changes.
- 487 core tests and 282 mixed-panel JS simulation checks passed. Simulated 60–240 Hz callbacks do not measure rendered FPS. Target Qt/Wayland rendering, exact frame pacing and power measurements are unverified; run the local preflight before applying.

## 0.1.91 — Panel scheduling / power optimization
- Reduce idle launcher polling (50 to 250 ms), panel pointer fallback (160 to 500 ms), and tray discovery (500 to 1500 ms). Preserve 16 ms active wave cadence and native immediate signal paths; avoid repeated missing-launcher probes.
- Coalesce duplicate ticks, wake and tray-discovery bursts; reduce settled-hover discovery and non-live capture refresh work without changing panel geometry or artwork. Keep existing overload fallback and live task-copy updates.
- Visible connected Wi-Fi only, 5-second fallback and immediate native icon updates; task model scan coalesces within 40 ms instead of indefinitely deferring on frequent signals.
- Update live readiness markers to panel v16 / task v11. Existing guarded refresh-icons transaction, panel layout and user selections preserved. GRUB, Plymouth, SDDM and native effects unchanged.
- 481 core tests and 280 mock-panel JS checks passed. Target Qt/Wayland and hardware measurements remain unverified.

## 0.1.90 — Optional native Plymouth spinner
- Add an independently authorized Plymouth card in the GRUB gallery, initial status, native spinner activation and verified restoration.
- Build only the running kernel's initramfs in a private mount namespace, validate candidate membership and embedded theme configuration, preserve a fallback kernel, and keep a root-only automatic backup and recovery journal. Reject unknown layouts, missing dependencies, active package updates and stale backups.
- No new runtime service, no automatic package installation/reboot, no changes to GRUB V5 assets, kernel arguments, EFI or SDDM. The spinner does not run in GRUB itself.
- 475 core tests passed; native archive read/extract fixture passed. Real Plymouth/boot and Qt interaction remain unverified.

## 0.1.89 — GRUB V5 proportional type and diagnostic handoff
- Preserve ten designs and their native-resolution backgrounds; replace small V4 monospace menu text and decorative title with locally generated proportional outline-derived PF2 fonts (HD menu/title/caption 26/44/20, standard 18/32/15). Validate exact names, Turkish and ASCII glyphs, and font metrics. PF2 remains a bitmap format; pixel-free text cannot be promised.
- Increase selection contrast and row/panel space; proportional background crop prevents stretching. Regenerate all 20 illustrative gallery previews and the browser preview.
- Full-screen native terminal geometry replaces the floating diagnostic window; loader/error messages and command access remain visible. This is not a spinner and the console may still be dark. No kernel arguments, Plymouth, initramfs, boot entries, EFI, or GRUB installation changes.
- Recognize exact V4 overrides and migrate only on explicit selection, including same-theme upgrades. New assets stage separately under pars-motion-v5; V4 files and existing backup/recovery paths remain available. Nonvisual comparison remains strict.
- 453 core tests passed, including 36 GRUB unit/fixture tests. Actual grub-mkfont, GRUB rendering, Plymouth, and Qt GUI were not tested in this container. Target native checks are required. SDDM unchanged from 0.1.88.

## 0.1.88 — Dedicated GRUB gallery / SDDM 1.0.10
- GRUB is a separate sidebar page, with ten selectable cards, twenty resolution-specific mockups, and an enlarged offline preview independent of selection. Page-local Apply and Discard do not commit hidden drafts. Native GRUB assets, transaction checks, and rollback are unchanged.
- Nine SDDM themes use original SVG glyphs, bounded high-density rasterization and existing icon-only hover; the authentication status is centered, unboxed and fixed in place. Existing native authentication and power confirmation stay intact.
- Known 1.0.9 QML hashes are accepted. Only approved new vector assets are installed before QML changes. Prior QML is backed up, and failure removes newly added assets. Explicit rollback restores older QML and leaves unused SVGs harmlessly present.
- Core: 449 passing tests. Actual 0.1.87 SDDM file migration, rollback and reinstall tested in a temporary root. Qt GUI and actual greeter rendering remain unverified here; local SDDM preflight checks both native/mock models and SVG decoding.

## 0.1.87 — Shared footer and GRUB staging fix
- Apply stages the requested GRUB theme automatically before the existing guarded transaction.
- The current-page footer tracks GRUB, inline control/terminal colors and changed glass profiles; unrelated drafts and separate privileged confirmations are retained.
- GRUB selection is initialized from the recognized managed override; no implicit selection or activation.

## 0.1.86 — SDDM 1.0.9 icon-only hover

- Nine themes: original-color bitmap opacity and hue-preserving glyph brightness, with unchanged icon-button backgrounds. Keyboard focus remains visible through a border.
- Preserve the existing login status and authentication code, assets, layout, and GRUB V4. Versioned QML migration from 1.0.8 with local preflight and rollback. No new animation, shader, layer, or timer.

## 0.1.85 — GRUB V4 / SDDM 1.0.8

- Ten GRUB themes: retain four V3 designs, add Forest Mist, Violet Haze, Amber Dawn, Ember Night, Lunar Shore and Crystal Blue. Five new appearances use existing wallpapers and baked-in contrast; Ember Night uses abstract static artwork.
- Reuse the exact local Bilge PF2 fonts (Terminus 16/14 and Ashbury TR 54); no bundled font files. Both 1024x768 and 1920x1080 assets; prefer existing Bilge resolution for comparable text size.
- Appearance card adds explicit staging, guarded native activation and restore. Verify assets, native GRUB syntax, real nonvisual cfg content, and preserve existing boot entries. Automatic rollback journal and backups. No bootloader reinstall, EFI edits or automatic reboot.
- All nine SDDM variants use one fixed centered status region and a stable login button, with a lightweight static busy badge. Versioned migration from the previous known QML checksums and local Qt native/mock preflight before writes. No new continuous timer or background effect.
- Actual target GRUB V4 and SDDM runtime remain to be tested; no claim of pixel-free text or measured power savings.

## 0.1.84 — GRUB V3 Compact Glass

- Slimmer regular-weight typography, tighter layouts and anti-aliased native-resolution static artwork for 1024x768 and 1920x1080. OLED Black is now Graphite Black (the existing `oled-black` identifier is retained).
- VM lab defaults to Full HD, with an explicit standard-resolution alternative and locally validated PF2 fonts. No live boot activation or host configuration changes.

## 0.1.83 — GRUB preview geometry V2

Fix GRUB 2.12 row overlap, equalize slice padding, validate scroll track width, increase font sizes using locally generated PF2 files, and align offline preview with 1024x768. Isolated VM tester includes all four themes. No live GRUB activation.

## 0.1.82 — GRUB preview lab (not installed or activated)

- Four offline, neutral-name theme candidates: Ice Glass, Azure Modern, Pars Glass and OLED Black.
- Appearance opens an offline HTML preview; `pars-motion grub-preview` prints its local path without initializing the desktop engine.
- Theme definitions use GRUB’s own `boot_menu`; no hard-coded OS entries, no OS probing, no changes to menu generation or default boot selection.
- No bootloader installation, privileged action, service, EFI or disk changes. Existing 0.1.81 behavior is preserved.
- Real GRUB rendering/boot and target Qt tests are separate and not certified by the preview.

# Changelog

## 0.1.81 - Restore original Dolphin

- Remove the optional Dolphin sidebar/window themes and their GUI, CLI, packaging and launcher. Restore the pre-Dolphin codebase from 0.1.78 while retaining the V17 directory-creation fix from 0.1.79. User installer removes the previous generated launcher and dedicated theme preferences/cache. Other modules and original Dolphin settings remain unchanged.

## 0.1.78 - Rounded Glass V17 (target validation candidate)

- Opt-in, per-Control-Station 2.11.0 rounded frame and matching native shadow (34 logical px). A small local Qt/QML helper validates Plasma Wayland popup ownership, mask and shadow. V16 modular cards, layout, controls and other profiles are preserved.
- Build and offscreen module/KSvg checks precede transactional installation. Fallback to native V16 frame on incompatible live geometry/ownership. No KWin effect, custom GPU shader, global theme edit or polling. Actual Qt/KDE build, screenshot and power require target verification.

## 0.1.77 - Modular Glass V16 (target validation candidate)

- Restore native paired icon background/glyph bindings after V15 made selected Wi-Fi and Bluetooth icons nearly invisible on the target. Clearer card fill, a subtle native gradient and visible single border. Preserve V14 slider geometry and all original actions, custom colors, layouts and preferences.
- Recognize V15 for transactional updates; keep physical outside corners, blur and shadow owned by Plasma. No added GPU effects or timers. Actual target rendering and power are not verified.

## 0.1.76 - Modular Glass V15 (target validation candidate)

- Keep the V14 Default layout and slider sizing; brighter translucent card material, gentler borders, softer non-capsule card corners and system-accent selected icons. Explicit custom colors and icons stay unchanged.
- Reduce native enclosing frame tint at intermediate transparency. Physical outer radius, blur mask and shadow remain Plasma theme-owned; no custom mask, compositor plugin, extra layer or timer. V14 is recognized as an update candidate. Actual Qt/KDE appearance and power require target verification.

## 0.1.75 - Modular Glass V14 (target validation candidate)

- Fix V13 slider clipping: real native implicit height is propagated through the original brightness/volume Loader wrappers, with compact vertical padding and a conservative initial size hint. Preserve native controls, title/percentage, thin/flat and theme slider settings.
- Only Modular Default opts in; preserve other layouts, V10/V11/V12, V13 transaction rollback and Wave V15. No new timer, blur, shader or native library.
- V13 status remains readable and offers a V14 update. Real Qt/KDE and energy validation remain required.

## 0.1.74 - Modular Glass V13 (target validation candidate)

- Uses the actual supplied KDE Control Station 2.11.0 source. Replaces the Default layout with horizontal connectivity capsules, adjacent media, thin full-width sliders, and a visibility-aware quick-action grid. Other layout choices remain intact.
- New reversible `modular` profile, retains V10/V11/V12. The original Default layout is hash-gated and backed up in the same transaction.
- Lighter card fill, softer radii, native frame/mask/shadow and no new compositor effect. Existing native blur and input remain. Live Qt/KDE appearance and power still require target verification.


## 0.1.73 - Cupertino Glass V12 (validation candidate)

- New selectable Cupertino profile, derived from the installed widget QML via the V11 ownership/transaction path. The real theme frame becomes less visually dominant at intermediate transparency settings; mask, shadow and blur stay theme-owned.
- Rounded-square, capsule and circular card geometry; live theme-accent tint, a single native gradient rectangle with antialiasing, thin custom slider and pill handle, simpler toggle and media surfaces. No new Canvas, ShaderEffect, capture, timers or native library.
- Preserve all five layouts, status colors, original models and selected colors. Tahoe is the closest existing layout to the modular reference; never switch layout automatically. V10 and V11 remain selectable in GUI and CLI.
- Dock Wave V15 and all native sources/assets unchanged. Real target Qt rendering, outer silhouette, visual match and power still require validation.

## 0.1.72 — Native Glass V11 (validation candidate)

- Default native QML profile: preserve V4 opacity, native blur, five layouts and models; restore Plasma theme-owned mask/shadow.
- Replace added Canvas/ShaderEffect rims with antialiased Qt Quick card material. No additional capture, blur, timer or native library update.
- Reversible V10 profile, manifest migration/removal of owned assets, strict preflight and drift checks. Dock Wave V15 unchanged.
- Target Qt/QML rendering, outer corners and power remain unverified; no true optical refraction claimed.

## 0.1.71 - Dock Wave v15

- Native-click discovery coalesced to 32 ms; immediate invalidation and bounded model-gap recovery retained.
- Overload reduces background discovery and fallback artwork refresh, not animation cadence or capture resolution. Native watchdog retained.
- Avoid unchanged replica/tray property writes; settled tray geometry snaps without changing maximum magnification.
- V10 skin and experimental native installation policy unchanged. D4/D5 are separate trials, not integrated into the full application.


## 0.1.70 — Low Power Optical Glass V10 (validation candidate)

- Scope a 52 logical-pixel rounded frame to Control Station, narrow the highlights and sliders, and remove artwork extending outside the popup. Preserve V4 opacity, V9 transactional mask binding, native shadow, all five layouts and fallback.
- Add a separate opt-in experimental KWin refraction source plugin, with exact ABI checks, a 1 MiB RGBA8 texture cap, four edge bands and no scheduled repaint or CPU readback. It never replaces stock Blur. Runtime draw verification is required before persistent activation. The native build and target power use remain unverified; see docs/glass-refraction.md.

## 0.1.69 — Native Rounded Glass (validation candidate)

- Scoped KSvg nine-slice popup mask and mandatory native mask preflight; V4 opacity preserved.
- Optional GPU bevel shader, static fallback, no desktop capture or global compositor changes.
- Transactional asset install, drift checks, rollback and legacy migration.
- Real optical backdrop refraction not implemented. Live Plasma verification remains required.

## 0.1.68 - Optical Glass V8 (validation candidate)

- Directional rounded glass edge highlights, thinner sliders, stronger material sheen.
- Real native Network/Bluetooth headings and media play/pause material; preserve original actions and icon-only choices.
- Extend reversible allowlist from six to nine original widget files; recognize five- and six-file legacy receipts.
- Keep V4 native frame/mask and full transparency endpoint. No backdrop capture or physical refraction; live target verification required.

## 0.1.67 — Control Station Adaptive Liquid Glass (validation candidate)

- Redesign the actual shared card radii, insets and adaptive button grid; reserve text space and show compact headings/status where height permits. Preserve original five layout files and user model, icons, color options, native slider selection and actions.
- Refine neutral translucent glass, state icon highlights and custom slider proportions while retaining the full transparency range, Flat/unfilled semantics and command-state colors.
- Keep the V4 native popup selector, reversible opacity/backgroundHints and entry lifecycle unchanged apart from revision labels. No additional blur, global theme changes or native mask changes.
- Add production-expression geometry checks and keep existing fail-closed preflight, migration and rollback. Actual Qt/KWin acceptance remains required.

## 0.1.66 — Control Station Radiant Glass (validation candidate)

- Keep the verified V4/V5 native popup selector, reversible frame opacity and background hints, native blur mask, opening motion and dismissal unchanged. Remove the duplicate inner rim, retain native outer frame and physical silhouette.
- All five layouts retain their own sizing, ordering, user configuration and actions. Shared pill-shaped cards use a stronger intermediate tint and rounded edge-light reflections; both ends of the transparency range remain exact. Flat cards stay unfilled, border preferences and command result colors are preserved.
- Remove hard text outlines. Keep existing icon source, selected state, user accent and custom colors; add a subtle rounded highlight only on existing colored icon surfaces. Custom slider has a glossy accent-colored fill, a neutral track and round handle; thin/medium/normal options, native slider mode, value/wheel/click logic and RTL alignment are preserved.
- No global theme edit, new blur pass, texture capture, per-card FBO or recurring timer. Existing staged native Qt/QML preflight, drift checks and reversible transactions remain mandatory. Live rendering needs target validation; actual outer window shape remains theme-dependent.

## 0.1.65 — Control Station Liquid Glass refinements (validation candidate)

- Preserve the V4 native frame selector, ownership checks, opacity formula and reversible background hint exactly. Five native layouts, Custom arrangement, actions, themes and configuration stay unchanged.
- Refine the card tint curve while preserving zero and full opacity endpoints, subtle vertical reflection and hover rim. Add a passive rounded inner contour only when native backdrop is recognized and transparency is high; the physical popup shape and blur mask remain Plasma theme dependent.
- Add a single content entrance transition (2.2% scale, 16% fade, up to 220 ms, KDE/user motion setting aware), reset on close. Native dismissal is unchanged; no delayed close, background timer, capture, extra blur, or per-card shadow layer.
- Add contrast outlines to shared card and slider labels at high transparency; keep the theme text color. Refine custom slider track and handle, and align fill with handle center in both directions. Native slider setting, clicks, wheel, and value models remain untouched.
- Upgrade the six managed files from V4 through the existing staged Qt preflight and rollback mechanism. Live Qt/KWin visual validation remains necessary.

## 0.1.64 — Control Station owned popup recognition (validation candidate)

- Address the reported V3 `FRAME_UNMATCHED` on Control Station 2.11.0: validate the native popup's owning applet and main-content ancestry rather than relying on an exact Qt class string. Recognize QML-derived classes and the native theme SVG structure. Reject foreign, ambiguous or unknown windows; log the reason and readback.
- Prefer the native standard background for this popup alone while transparency is enabled and restore the prior binding on close/disable. Preserve native blur mask, all five layout files, slider mapping and all existing effects. Actual target rendering remains unverified.

## 0.1.63 — Control Station Live Transparency (validation candidate)

- Glass V3 uses the complete native widget transparency range in both the recognized popup frame and common filled card surfaces. Respect the existing reversed UI slider (100 - stored opacity), restore the native frame when transparency is disabled, and keep icon/text opacity and border preferences independent. Reevaluate recognition on popup visibility, and log match/unmatched states.
- Validate all five actual layout files and the upstream dispatcher: Default, ControlCenter, Flat, Tahoe and Custom. Stage and compile each layout during target preflight, without overwriting layout files or the Custom model. Flat cards remain flat. Preserve native slider choice, component visibility, status colors and command actions.
- Restore a live card color binding after a custom command status flash; six managed files, automatic detection of the previous five-file V1/V2 manifest, original backups and undo. No added timers, capture, blur shaders or global theme edits. Real target rendering still required.

## 0.1.62 — Control Station Frosted Backdrop (validation candidate)

- Glass V2: reveal the compositor backdrop by binding only the recognized Plasma 6.3.6 AppletPopup DialogBackground item opacity, preserving its native blur mask, margins, focus and shadow. The private class is matched conservatively; unfamiliar window/frame types fall back to card-only glass. No whole-window opacity, capture, global theme or KWin settings change.
- Reduce card tint and rim opacity, use pill radii, remove redundant inner frame. Existing widget layout, controls, compact icon, custom colors and unrelated animation sources remain intact.
- Detect managed Glass V1 and offer an explicit update in upgrade.sh and the Control Station card. Original five files remain the rollback baseline. Real target Qt/KWin appearance verification is still required.

## 0.1.61 — Control Station Glass (validation candidate)

- Separate, reversible user-local popup skin for compatible KDE Control Station packages: nearly pill-shaped translucent cards, a subtle gradient rim, rounded icon surfaces, gentle state transitions and thinner custom sliders. Native layout, controls, models, settings and compact icon are preserved.
- Retain the standard Plasma popup and its compositor-provided blur/shadow; no per-tile blur, screen capture, new service or polling. Disable the original per-card shadow render layer in Glass mode. Outer popup radius, transparency and actual blur remain theme/KWin-dependent.
- `control-glass on/off/status`, independent Control Station card action and optional consent during upgrade. Five allowlisted source files; exact original backups, drift checks, real target Qt/QML staging, existing transaction/rollback; unknown widget structures are rejected before writes.
- Existing 0.1.60 native and panel animation sources and bundled assets unchanged.

## 0.1.60 — Custom Icons

- Per-effect custom artwork picker and central management for all nine managed panel icon slots, with save/cancel/reset and independent persistent preferences.
- Launcher target retains the 28 style options and transition pose; task/tray/Control Station retain existing animation/status glyphs as a corner badge when custom art is selected.
- Bounded, content-addressed static PNG imports; local-only static SVG validation; atomic shared color/artwork preference updates and drift checks. No extra QML polling or per-frame decoding.
- New lazy managed QML component, task/panel readiness revisions v10/v14, staged preflight, scoped refresh and rollback tests. No changes to native KWin libraries, themes or personal wallpapers.

## 0.1.59 — Fluid Launcher & Turkish Emblems (validation candidate)

- Launcher Motion: a reversible shared phase (520 ms opening, 420 ms closing before KDE duration scaling), eased scale, rotation and overlapping opacity. Same pose on Dock Wave replicas and preview; native artwork and hit targets retained.
- Cached static themed-icon capture; live capture only for complex artwork during a visible transition. Prewarmed glyphs, bounded applet geometry scans and cached GUI sprites. Real FPS is not yet measured.
- Added Crescent, Crescent and Star, Reverse Crescent and Turkish Flag; all 24 previous IDs and choices preserved. Crescent symbols use the launcher color override; the flag retains red and white.
- Panel readiness marker v13 and existing hash-based artwork refresh/rollback. Existing native effects, SDDM, wallpapers and user choices unchanged.

## 0.1.58 — Soft Wave Edges & Compact Pure (validation candidate)
- Feathered, curved alpha edges on the three layered Japanese wave sprites in both modes; no rectangular outline in close-up preview. The other nine vector styles, organic deformation and existing timing remain unchanged.
- One reusable 384×128 CPU alpha mask; no additional GL texture or idle work, one preview sprite lookup per visible frame. Wind Shift native artwork revision 4 gates previous libraries.
- Update original Pardus Flow Pure to 1.0.7 in place: 260×40 password input, 30×30 login action, preserved avatar and native authentication; versioned known-file backup and updated preview. Other eight theme directories unchanged.
- Add mask parity, zero border, feathering, migration, and target Qt greeter geometry tests.

## 0.1.57 — Organic Wind Motion (validation candidate)

- Optional global shape animation for all 12 Wind Shift styles: non-affine Bezier control-point deformation with style-specific traveling waves and crest curl. Lightweight mode remains the exact existing path; legacy INI defaults to off.
- One existing 1350 ms clock; lazily cached 81 deformation phases at most, no new idle timers, no full-screen rendering. Native frame cache shared across strokes and outputs, invalidated by artwork/color changes. GUI uses the identical deformation model.
- Add persistent checkbox, CLI --organic / --no-organic, runtime organic revision/readback and upload counters. Preserve previous settings, binary upgrade backups and all unrelated features. Target Qt/KWin test required.

## 0.1.56 — Japanese Wave Collection (validation candidate)

- Add Blue Breaker, Foam Twins and Kanagawa Crest, three original layered vector redraws based on the supplied wave references, without backgrounds. Preserve all nine wind styles, positions, colors, size, intensity and 1350 ms timing.
- New waves rise, advance, flatten and fade in one bounded track. Cache a 384×128 transparent artwork texture; no per-frame raster generation or extra timers. Selected color tints the six-tone palette; Ice White preserves the reference-inspired blues.
- Share vector/palette data in GUI and native; require artwork revision 3 and all 12 style IDs in live capability readback. Preserve previous binary backup, preferences and cursor fixes; real target GUI/KWin testing required.

## 0.1.55 — GUI verification hotfix (validation candidate)

- Correct stale SDDM activation assertions: independently verify all nine themes, including original Pure and Pure Slim.
- Verify Fast Shake startup is already enabled after activation, manual startup toggles, independent Capsule Scroll state and disabling.
- Keep mandatory target preflight, native binaries/revisions, animation behavior and user settings unchanged. Target Qt suite still required.

## 0.1.54 — Native verification & expressive wind (validation candidate)

- Coordinated explicit native maintenance in upgrade.sh and native-update; report actual app path, style catalog, disk/live revisions and event/paint counters via native-report.
- Fast Shake checks actual KWin Capsule Scroll loaded state, accepts normalized wheel deltas, immediately submits a visible magnified capsule, and uses faster entry/longer idle hold; retains scale and regular cursor behavior.
- Preserve six previous Wind Shift styles and add Anime Gust Arc, Tidal Crest and Silk Current, with larger whole-wave silhouettes and fewer cached draw calls. Add optional detail preview and one-shot live wind demo.
- Use version-specific app rollback backups; preserve startup, settings, themes and all assets. Real target native/Qt verification is still required.

## 0.1.53 — Magnified Capsule Scroll & six Wind styles (validation candidate)

- Fast Shake retains its exact live magnification on vertical scroll and, when Capsule Scroll is loaded, renders the same enlarged capsule with directional motion. One cursor-hide owner; regular-sized Capsule Scroll and other live cursor shapes remain unchanged. A single finite active clock and two cached scene images drive the enlarged capsule.
- Add Anime Wind, Anime Waves and Wave Flow to the three existing Wind Shift styles; share vector commands between GUI and native art. Preserve 1350 ms timing, nine positions, two sizes, tint, intensity and independent activation.
- Explicit coordinated cursor library upgrade and live capability readback (`cursor-scroll-status`), plus Wind Shift artwork revision and safe upgrade. No automatic startup preference changes during native replacement.
- Source/core and geometry checks are separate from required real target Qt/QML, KWin build and live visual/performance tests.

## 0.1.52 — Slim SDDM & persistent activation

- Add independent Pardus Flow Pure Slim 1.0.6; keep Flow Pure 1.0.5 exactly. Modernize seven original themes in place, with versioned verified file backups.
- Preserve native login, session, keyboard, user and power model bindings. No SDDM configuration, PAM, session restart or automatic theme selection.
- GUI/CLI/bulk native enable persists verified KWin startup; disable clears startup. Fresh/updated undiscovered plugin remains pending until verified.
- Preserve Wind Shift timing and all unrelated effects/assets. SDDM real greeter preflight required before install.

## 0.1.51 — Wind Shift sustained motion (validation candidate)

- Replace gesture-progress-driven wind with a finite, independent 1350 ms burst at normal KDE animation speed. Quick successful swipes retain the running animation; cancellation fades out within 220 ms at normal speed. No change to the desktop slide duration.
- Soft attack, sustained stroke opacity and gradual dissolution; no full-screen effects or new idle timers. One shared clock, frame-cached stroke geometry, deferred texture uploads, and cached GUI sprite.
- Native timing capability revision requires an explicit safe Wind Shift rebuild, even for a 0.1.50 position-capable library. All user settings and unrelated effect implementations remain unchanged.
- KDE/Wayland runtime, native ABI and visual performance still require target validation.

## 0.1.50 — Wind Shift position and scoped effects (validation candidate)

- Nine logical screen zones; bottom middle (8) by default. Medium 300 x 145 and small 210 x 100 logical pixels, both capped at 84% of the selected cell.
- Legacy Wind Shift settings retain style, tint and intensity. Interactive position selector, finite two-direction preview, size and scoped reset.
- Explicit bulk activation includes Wind Shift; panel-only and desktop-only scopes, separate recommended design defaults preserving colors. Individual result reporting; panel and native rollback remain independent.
- Wind Shift native capability marker, verified backup, atomic replacement and compositor-session gate; old libraries require an explicit update and a new login.
- Full KDE/Wayland validation remains required.

## 0.1.49 — Scroll-preserved live cursor

- Fast Shake keeps its actual enlarged cursor scale on nonzero scroll events in either direction, including events during the shrink or grow transition. Renew the hold with the configured duration (minimum 550 ms while scrolling); the existing live cursor shape and hotspot remain in use.
- Capsule Scroll defers when the native cursor is hidden by another effect; normal-size scrolling retains the existing capsule design.
- Explicit `upgrade-cursor-scroll.sh` builds and checks both installed user-local native libraries before replacement, preserving verified backups, startup preferences and panel configuration. A new login is required.
- No live KWin ABI or rendering verification in the development environment.

## 0.1.48 — Konsole and centered Wind Shift

- Rebased the terminal collection on the complete 0.1.47 source.
- Install missing terminal QML atomically with managed task artwork; preserve Control Station.
- Independent terminal style, recommended colors, custom tint and reversible settings.
- Experimental, opt-in Wind Shift native effect with three center-only styles.
- Retain offscreen GUI test cleanup and add terminal preflight.


## 0.1.47 — Control Station live wave and colors

- Replace periodic snapshots of the animated Control Station artwork during Dock Wave with an on-demand native vector mirror. Share the original phase, style, geometry and colors; no extra capture, animation timer or preference polling in the mirror. The original hit target, custom widget image, native fallback and existing wave geometry remain unchanged.
- Defer Control Station appearance reads while a transition runs, and use a fixed vector knob with a scale transform. Keep all seven curves and Magnetic Lock as the default.
- Add a direct color selector and independent Apply Color/Reset controls to the animation card; synchronize with the Icon Colors page. Preserve five existing recommendations and add Pars Gold and Soft Violet for Control Station only. Explicit colors affect both resting and active artwork; Automatic retains the original neutral-to-accent motion.
- Install the panel-side mirror dependency transactionally, verify panel readiness v12, and extend the real target preflight to check the live mirror. No actual Qt/KDE frame-rate measurement in the build environment.

## 0.1.46 — Control Station icon motion

- Integrate the six approved icon motions with Magnetic Lock as the default and retain the original Switch Slide as an explicit choice.
- Match the HTML prototype and Qt widget preview using native QML rectangle geometry. A single reversible timeline runs only on expansion changes; no new animation timer, Canvas or shader. Honor the existing KDE animation duration and per-icon color.
- Save Control Station style independently in a reversible user preference transaction; preserve all existing selections, layout, and 24 Launcher Motion styles.
- Extend target preflight to compile the actual Control Station QML and exercise open/reverse/close. Core and JavaScript tests do not substitute for real Qt/KDE rendering.

## 0.1.45 — Dock Wave focused optimization

- Keep native geometry, 1.7x zoom, both wave styles, easing, live task/tray/launcher art and watchdogs. Cache invariant geometry only for crowded-panel fit retries; the single-pass path remains lightweight.
- Stable hover checks topology at 128 ms rather than 64 ms (240 vs 120 ms under existing adaptive mode). Movement and native clicks retain the former cadence. Identical layout updates skip redundant transform solves; new or failed tray transforms retry.
- Avoid unnecessary synchronous tray discovery on first hover when native pointer data is already available. Re-check presentation only when a replica becomes ready or the first frame has arrived; restore native artwork on failure as before.
- Require updated runtime readiness markers v11 (panel) and v9 (task). Modernize the standalone mixed-panel mock to the live-first design and add deterministic exact geometry equivalence checks. No wallpaper, sound, SDDM, or GUI assets changed. Real Qt/KDE rendering remains to be verified locally.

## 0.1.44 — Wallpaper cache correctness hotfix

- Fix the v0.1.43 import regression on local filesystems where equal-size writes can share modification and change timestamps. A two-second quiet window prevents caching freshly modified files; settled files keep their bounded digest cache.
- Verify copied bytes before publishing a new wallpaper, including equal-size source changes with identical stat metadata.
- Add deterministic regression tests for coarse timestamps, the quiet window, and copy integrity. Preserve the full local preflight; no tests disabled and no desktop feature removed.

## 0.1.43 — Responsiveness without feature removal

- Move wallpaper scanning, decoding, preview, imports and Plasma read/apply to Qt workers. Preserve verified apply semantics, selection drafts and native slideshow.
- File-versioned bounded LRU thumbnails and in-memory SHA-256 reuse; original images unchanged.
- Remove full KDE cache rebuild on application launch; reuse theme scan, color choices and gallery layout when unchanged.
- Cache parsed QML preferences and reduce idle launcher geometry work while retaining native expansion signals and the 50 ms fallback.
- Keep all existing SDDM, sound, gear and icon assets byte-identical. Local Qt and QML verification required; panel refresh separately authorized.

## 0.1.42 — Two minimal Flow login themes

- Add Pardus Flow Signature (small upper-left branding) and Pardus Flow Pure (no decorative branding).
- Preserve the six existing SDDM theme directories and active theme; extend the verified recovery helper migration from 1.0.4.
- Share a reconstructed clean background; all login and power controls remain native QML/SDDM, with Alt+K, Alt+S, Alt+U shortcuts.
- Require 16 local greeter test runs. No wallpaper library, slideshow, panel or animation changes.

## 0.1.41 — Wallpaper library and native slideshow

- Seventh page for desktop wallpapers; single image and selected native Plasma slideshow.
- Interval presets and 5–86400-second custom duration, shuffle/name sorting, image positioning, per-display scope.
- Search, bounded thumbnail pages, preview, selection retention, explicit Apply and live configuration readback.
- Persistent user library, optional `wallpapers/` source import, SHA-256 deduplication and 80 friendly names.
- No wallpaper gallery assets in the release archive; SDDM 1.0.4 and panel assets unchanged.

## 0.1.40 — Pardus Fluent and Pardus Flow

- Add two SDDM Qt6 themes based on approved concept images. Preserve four existing theme payloads and native authentication, user/session models, power confirmation and Turkish layout initialization. Flow hides the keyboard selector; Alt+K opens it.
- Migrate only the known previous recovery helper, without changing the active theme or user configuration. Local greeter tests are required before privileged installation.
- No panel or color changes from 0.1.39.

## 0.1.39 — Effective icon colors and recommended palettes

- Resolve existing per-icon overrides, Pars Motion accent, KDE/Plasma palette and folder choice at startup and when returning to the application. Show automatic HEX values without writing them as custom overrides. Mark unreadable values rather than claiming the Qt fallback is active.
- Restore the existing five recommended colors in each independent selector, with swatches and an optional custom color picker initialized to the effective color. Preserve staged edits and explicit reset behavior.
- Keep the v0.1.38 panel and SDDM payloads byte-identical. Upgrade from v0.1.38 updates only the user-level application after local GUI checks; no Plasma restart or SDDM change.

## 0.1.38 — Immediate Dock Wave, live launcher/tray, SDDM 1.0.3

- Wake on pointer entry and panel reveal; present each ready icon independently rather than waiting for all GPU readbacks. Refresh tray geometry and prefer live icon copies. Preserve native inputs and safety fallback.
- Draw launcher morphs live from the shared timeline; supersample the complete logical glyph viewport without clipping. Preserve all 24 styles and preferences.
- Update four SDDM themes: prefer available Turkish Q on initialization, preserve manual choice, show a visible selection button and pointer-selectable rows, and use Pardus branding. No input method or SDDM service changes.
- Add staged upgrade, prior application backup and theme rollback. Core and optional JS checks passed; Qt and target Wayland runtime remain unverified.

## 0.1.37 — Independent colors, SDDM and tray recovery

- Add 11 independent per-animation color overrides with individual reset; preserve global KDE accent and existing folder palette. Retain original multicolor designs unless customized.
- Route full-height single-row tray artwork through the existing input-transparent overflow surface; keep lightweight native transforms where vertical headroom permits. Preserve click cells, adaptive readback budget and watchdog.
- Release idle overflow windows and captured images; bypass the image cache for transient copies. Coalesce appearance preference reads and load sound libraries/SDDM thumbnails on demand.
- Integrate the exact four Pars SDDM 1.0.2 themes and test-mode preview. Never auto-select a theme or restart the display manager. Validate and preserve existing themes, back up explicit selection changes.
- Keep existing sound themes, 24 Launcher Motion styles, pointer effects, geometry and original transaction mechanism. Real Qt/Wayland and memory measurements remain outstanding.

## 0.1.36 — System Sounds

- Added a dedicated, localized System Sounds page, local archive import, installed theme discovery, event search, individual preview and demo playback.
- Added personal theme creation with content-addressed per-event overrides and reversible KDE sound selection, without modifying source themes or animation settings.
- Bundled three explicitly licensed, unchanged upstream archives; Enchanted and Smooth use the user's locally downloaded files. Existing local themes are retained.
- Sound theme selection uses KDE's KConfig notification mechanism; no persistent audio process or global input interception.
- Preserved v0.1.35 Dock Wave source and 24 launcher styles. Core and audio-decode checks completed; real Qt/KDE integration remains unverified.

## 0.1.35 — Adaptive Dock Wave performance

- Limit asynchronous GPU readbacks to one outstanding request, including stale overlay generations; bound capture resolution and refresh static artwork less often. Preserve morph end frames and native tray transforms.
- Cache panel and tray geometry, reuse discovered tray mouse areas, throttle launcher painted-bound searches and avoid solving stationary layouts on every tick. Skip Canvas repaint requests for hidden connection shadows.
- Adapt the timer from 16 ms to 33 ms after repeated delays. Restore native panel artwork after major or sustained delays or rapid overlay rebuilds, temporarily suppress standalone task overflow, and wait before retry.
- Keep all 24 launcher designs, the v0.1.34 logical viewport, geometry, click targets and existing preference/transaction mechanisms.
- Add simulation checks for delayed and stale captures, readback budget, adaptive mode, watchdog, final morph frames and rebuild loops. Real Qt and target Wayland tests are outstanding.

## 0.1.34 — Fix clipped Launcher Motion canvas viewport

- Keep the Canvas logical viewport equal to its visible QML item size instead of multiplying canvasSize by the screen DPR. The previous mismatch left the default visible window at the smaller item size and clipped most of the glyph; this caused the half-visible Anadolu Ufku sun.
- Retain DPR-aware native ShaderEffectSource capture for the original icon and Dock Wave morph frames; Qt Quick composes the logical Canvas at the display scale.
- Add a regression test covering the full logical viewport and the complete Anadolu Ufku drawing coordinates. All 24 launcher designs, Dock Wave V8, tray transforms, fixed shadow and native click targets remain unchanged.
- Live Plasma/Wayland appearance still requires target verification.


## 0.1.33 — Launcher glyph bounds and clipping fix

- Draw Launcher Motion artwork inside the native icon's actual painted bounds instead of the larger compact applet layout box.
- Fit every glyph to a centred square with uniform scaling, preserving circles and preventing tall/wide applet containers from cropping the selected design.
- Keep the full native capture and click target intact; pass the painted bounds to Dock Wave's fixed indicator bridge.
- Preserve all 24 launcher styles, the selected style, system-tray transforms, and Dock Wave V8 behavior. Live Wayland rendering still requires target verification.

## 0.1.32 - Smooth, high-DPI Launcher Motion

- Render Launcher Motion glyphs on a device-pixel-ratio-aware Canvas and capture native icon artwork at higher resolution. The canvas is no longer repainted on every animation frame; scene-graph transforms animate the already-rendered vector artwork.
- Use directional cubic easing, a restrained scale/rotation range and a slightly longer transition for a calmer KDE-native morph.
- Increase Dock Wave pointer/strength easing and refresh launcher morph captures at a higher cadence while the menu is transitioning; decode updated widget images asynchronously with mipmaps.
- Preserve the 24 launcher styles, native launcher click target, system-tray transforms, fixed indicator bridge and Dock Wave V8 geometry. Live Wayland rendering must still be checked on the target desktop.

## 0.1.31 — Launcher / Dock Wave integration fix

- Dock Wave now captures the active Launcher Motion morph artwork rather than the hidden native compact icon, so the launcher remains in the shared magnification group.
- Preserve the native applet hit target and painted launcher bounds; the morph overlay is restored after the transparent wave surface stops.
- Add a one-time `LAUNCHER_WAVE_CAPTURE` diagnostic and target-side regression checks. System-tray live transforms and fixed-shadow geometry are unchanged.
- Live Qt/Wayland rendering still requires verification on the target Pardus session.


## 0.1.30 — Launcher Motion

- Add an optional native KDE Kickoff/Kicker launcher morph with 24 selectable designs, including the 17 Pars concepts, Pardus-themed Bilge/Anadolu concepts, and Anadolu Ufku.
- Preserve the live launcher icon with ShaderEffectSource, retain the native click target, and reverse the selected morph when the launcher menu closes.
- Add a localized Launcher Motion card, in-app preview, persisted style selector, and reversible preference transaction.
- Keep Dock Wave V8, live tray transforms, task indicators, and shadow geometry unchanged. Launcher QML preflight is added; live Wayland appearance still requires target testing.


## 0.1.29 — Dock Wave V8

- Use painted icon bounds and overlapping, darker straight-sided shadow tips instead of empty icon slots; custom folder and gear geometry are handled separately.
- Fixed style includes pinned launchers and KDE application launchers, using invisible anchor points where no running-window indicator exists. Native indicators and follow mode are preserved.
- Read the existing style preference in the panel coordinator; add shared bridge geometry preflight and transactional upgrade coverage. V7 live system-tray transforms are unchanged.

## 0.1.28 — Dock Wave V7

- Render visible tray delegates through live native transforms instead of image capture; use actual delegate mouse signals and a local wave if the shared overflow surface is unavailable.
- Keep tray cell geometry fixed, preserve existing scale/press bindings via additive transforms or reversible binding fallback. Native panel bounds may limit enlargement.
- Fixed indicator style now has a straight-edged quadrilateral from the stationary line to the moving icon corners, including a matching preview. Follow mode remains unchanged.
- Add real offscreen Qt transform/restore smoke test to target preflight and new simulation checks. Live Wayland and third-party panel effects still require testing.

## 0.1.27 — Dock Wave V6

- Observe each visible system-tray delegate directly, with a native nested mouse-area fallback and compact artwork capture.
- Transfer native playing/muted audio badges into both wave renderers after presentation; preserve original input and native fade timing.
- Add reversible optional fixed running lines with a soft contact shadow, a matching preview, and `wave-style fixed|follow`. Default remains follow.
- Record tray focus and presented tray counts; live Wayland rendering still requires target verification.

## 0.1.26 — Unified Dock Wave V5

- One panel-wide wave for supported task delegates and widgets; exclusive task ownership and native fallback. Live task copies preserve model replacement, with bounded hold through click gaps.
- Replace the stationary native running line while Dock Wave is enabled with a compact moving indicator and soft shadow on magnification. Native click and drag handlers remain unchanged.
- Handle small native layout jitter; distinguish group resets, prepared copies, presentation, and capture failures.
- Compile task artwork/controller in target Qt preflight; require versioned panel and task readiness on new live startup. Simulated tests do not verify compositor rendering.

## 0.1.25 — Plasma-context-aware QML preflight

- Compile the controller and exact injected QML fragments under the native QtQuick import version; compare pristine and patched native roots. Defer only the identical single runtime-registered plasmoid import failure, never claim full native compilation in that case.
- Preserve strict negative controls, full automated suite, and mandatory live startup/rollback. Ready marker uses warning severity and failed-attempt panel journal diagnostics survive rollback in command output.
- No change to wave geometry, existing icons, other effects, or native click behavior.

## 0.1.24 — Native panel import compatibility

- Remove the redundant `HoverHandler.blocking` assignment from injected QtQuick 2.15 code; the Qt 6 default is non-blocking.
- Preflight both the packaged controller and an isolated, patched copy of the actual installed panel package; preserve its native imports and helpers. Refuse unmanaged patches and checksum drift.
- Recognize versioned-property QML errors in live rollback diagnostics. Retain previous task Dock Wave and other effects.
- Target KDE compilation and live widget behavior still require verification.

## 0.1.23 — Panel Wave QML FINAL-property hotfix

- Rename the QQuickItem-conflicting `focus` coordinate to `waveFocusX`. The geometry, native input observers, task Dock Wave V4 and pointer effects are unchanged.
- Add a regression check against inherited Item property names and recognize the explicit FINAL-property diagnostic during rollback verification.
- `bash verify.sh --install-deps --panel-qml` requires the target Qt engine to reject a known invalid control and compile the actual Panel Wave QML with the installed KDE modules before running the full suite. Missing Qt QML bindings are installed only with explicit approval. Compilation is not live rendering.

## 0.1.22 — Panel Wave V2
- Native passive hover observer in each applet container; explicit panel containment and screen rectangle bindings.
- Isolate failed captures, retry compact-to-native artwork, and preserve other groups.
- Bounded visual overflow uses screen geometry rather than the native task-slot boundary.
- Journal state, hover, capture and presentation diagnostics. No changes to the proven task wave or native cursor plugin.
- Real Plasma Wayland validation remains necessary.

## 0.1.21 — Panel Wave
- Automatically discover visible native panel widgets and single-row tray entries; preserve independent task-manager wave V4.
- Uniform overflow scaling, dynamic spacing, native click targets and fail-safe restoration; horizontal panels only.
- Existing Dock Wave switch and CLI also control the panel extension. Reversible upgrade, QML readiness check and mixed-icon preview.
- Live widget capture and rendering require validation on Plasma 6.3.6 Wayland.

## 0.1.20 — Fast Shake trigger timing
- New `TriggerDuration` setting, 50–600 ms, default 120 ms, independent of grow, shrink and hold times.
- Native Fast Shake Vector 0.1.3 detects fast reversals while rejecting straight movement, small jitter and separate gestures across pauses. Existing cursor artwork and scale animation are unchanged.
- Trigger slider and numeric input in the Fast Shake settings dialog. Old local libraries show an explicit update button instead of an inactive setting.
- `upgrade-shake --yes` builds the local plugin, checks the library, backs up the old inode and replaces it atomically without reloading KWin. Log out/in once to activate new code. `shake trigger-ms [milliseconds]` reads or saves just that preference.
- Dock Wave V4, all panel QML, the Capsule Scroll plugin and theme assets are unchanged. Mandatory C++ detector regression is added to the Python test suite; it needs a C++ compiler.
- Full GUI and KWin plugin compilation/live-session verification must be performed on the target KDE system.

## 0.1.19 — Persistent overflow artwork

- Keep independent artwork instances across native launcher, startup and window delegate replacement; avoid rebuilding neighbours.
- Preserve last valid decoration, click focus and surface geometry across short model gaps, transient row changes and invalid pointer coordinates.
- Suppress native icons only after the matching replica has been presented; retain native fallback for overlay failure, menus and dragging.
- 139 core tests and 23 extracted-QML JavaScript checks passed; 18 GUI tests and live Plasma rendering remain unverified.

## 0.1.18 — Continuous Dock Wave activation

- Remove press-triggered wave reset and native icon reveal; retain current focus and scale across temporary hover loss.
- Start custom opening art on accepted launcher activation with bounded anticipation and model confirmation. Move ordinary startup feedback into the overflow artwork; retain native fallback.
- Update native activation hooks and artwork together, including the GUI Update icons transaction. Preserve all other choices and panel geometry.
- 136 core tests and 12 simulated QML JavaScript transition checks passed; 18 GUI tests blocked by missing PyQt6. Live Plasma validation remains required.

## 0.1.17 — Overflow Dock Wave (experimental)

- Restore exact normal-size native icon geometry; remove idle reservation.
- Use a separate transparent, non-focusable, click-through Plasma surface with the same live artwork, bottom-anchored scaling and dynamic spacing. Preserve original task click regions and restore native icons when the surface fails.
- Cancel for clicks, drags, menus and unsupported panels. Preview matches the new overflow geometry. Existing preferences and transaction system retained.
- 131 core tests passed; 18 GUI tests require PyQt6. Real Plasma/Wayland rendering is not verified.

## 0.1.16 — Dock Wave

- Replaced the old single-icon hover effect using the same persistent feature ID.
- Passive shared pointer observer, three-pitch cosine falloff, 140 ms easing, proportional scaling capped by real native task cells; supports horizontal single-row icon-only task managers.
- Interactive Qt preview and dedicated `dock-wave on/off/status` commands. Existing layout, theme and effect selections preserved; safe transactional update/undo retained.
- Added nine core regression tests and one mandatory GUI test. Previous two source assertions now tolerate indentation inside the new visual wrapper without weakening the original artwork checks.
- 129 core tests passed; 20,000 direct JavaScript geometry cases passed. Full suite blocked by missing PyQt6 (18 GUI tests pending). Real Plasma integration must be validated separately.

## 0.1.15 — Runnable strict Qt verification

- Add a real offscreen Qt rendering and click preflight, run in a child process to detect import and platform failures.
- Add opt-in APT dependency preparation, Qt-only and GUI-only modes, and interpreter selection. Never substitute a fake Qt binding or skip mandatory GUI tests.
- Isolate test home/config/cache/state/runtime paths. Include the runner and tests in user-level installations as well as DEB packages.
- Preserve all 130 existing tests and add seven runner regression tests. 120 core tests passed; the 17 real GUI tests remain blocked in the build container. No full pass or live KDE validation is claimed.

## 0.1.14 — Sidebar, visual choices and strict tests

- Add side navigation, responsive category-filtered effect gallery, selectable gear thumbnails and contextual controls.
- Shared page-aware Save & apply and discard actions; keyboard shortcuts.
- Fix initial theme discovery, preserve current theme and pending choices, and apply changed appearance settings only.
- Require all GUI tests with a no-skip runner; CI installs PyQt6. Build status: core passed, full run blocked by missing Qt runtime.
- No changes to installed panel QML, native effect sources or existing gear artwork.

## 0.1.13 — Unified effect and artwork workflow

- Preserve all existing panel, cursor and appearance modules, including all four Settings artwork styles.
- One staged Save & apply workflow for panel choices, palette and gear. Gear settings participate in verified transactions, rollback and undo; preference-only saves never restart Plasma.
- Bulk enable updates older managed artwork and saves pending artwork choices even if the active effects are unchanged. Bulk disable leaves saved artwork preferences alone.
- Compact navigation and search, clearer card titles, automatic gear preview on selection and less redundant text. Existing native binaries, themes, panel layout and startup choices are preserved.

## 0.1.12 — Selectable centred Settings gears

- Add three fixed-size, pure-rotation V2 preview designs alongside classic Soft Gear.
- Save the selected style in a dedicated user preference; add a preview selector and `gear-style` CLI.
- Refresh the task state and preferences together with artwork while retaining all other panel settings.

## 0.1.11 — Restore animated Dolphin folder

- Restore the original V6/V7 layered folder artwork from the 0.1.0 package at full centered task icon size, including document and cover motion. Remove the corner badge.
- Include the folder QML itself in transactional icon refresh; keep existing preferences, panel layout, and native cursor effects.

## 0.1.10 — Dolphin icon hotfix

- Restore the direct task icon layout and provide a theme folder fallback for Dolphin, independently of its animation toggle. Retain the 0.1.9 gear, Konsole and clipboard adjustments. Apply using the existing reversible icon refresh. Live KDE verification is still required.

## 0.1.9 — Panel icon refinement

- Center the System Settings gear and hub on one shared origin, with neutral grey and live accent on the hub. Keep the theme icon as fallback and when the effect is off.
- Enlarge the theme Konsole icon and its cursor overlay by 12%, with a small downward correction and reduced lift.
- Increase the clipboard scale from 1.08 to 1.24 without changing the tray layout.
- Add a conditional Update icons shortcut and `pars-motion refresh-icons` to update existing managed artwork in a reversible transaction without changing enabled effects, layout or palette.

## 0.1.8 — Control Centre / Vector Edition

- Compact visual effects screen, searchable previews and section shortcuts.
- Fixed bulk install/enable and disable actions for all supported effects.
- Fast Shake Vector 0.1.2 native source, settings, startup and optional private SVG cursor generation.
- Reuse existing native plugins; avoid double activation of stock Shake Cursor; verified effect-only reconfiguration.
- Preserve appearance, panel layout and clock preference across bulk on/off; report partial operations.
- Move technical explanations to tooltips and maintenance dialogs. Keep the five language catalogs.

## 0.1.7 — Capsule Scroll Smooth Morph

- Replaced the Firefox-only cursor experiment with native KWin 6.3.6 Wayland controls in Appearance.
- Detect and reuse the independently installed effect, verify actual runtime loaded state, and provide separate opt-in login activation.
- Bundle the approved Classic + Smooth Morph native sources and corrected Qt6/CMake setup for optional user-level installation; do not replace existing binaries.
- Retain the earlier panel and theme features and all five languages.
- 81 headless tests passed; 7 optional Qt GUI tests skipped. Native C++ compilation and combined real-session GUI require local validation.

## 0.1.6 — Appearance manager and icon-theme integration

- Added a user-scoped appearance manager for icon themes, cursor themes, Aurorae window decorations, Plasma styles, Qt application styles, and GTK themes.
- Added recommended Tela, Material Cursors, user-supplied KDE Store links, Darkly, and Graphite GTK profile. Tela and Graphite can be installed into the current user account without sudo.
- Kept original application icons from the selected icon theme; Dolphin and System Settings animations are now small overlays rather than replacement artwork.
- Added Firefox-only scroll-direction cursor export based on the active Xcursor theme; no system-wide Wayland scroll hook is claimed.
- Added hicolor PNG icon sizes, desktop file association, and post-install icon/desktop cache refresh.
- Theme application is user-scoped and backed up; it does not replace panel layout or global look-and-feel.
- Added user-selected KDE color schemes and a custom/automatic Pars Motion accent shared by all animation overlays.
- 79 headless tests passed; six optional Qt GUI smoke tests skipped because PyQt6 is unavailable in the build environment.


## 0.1.5 — localized, direct settings experience

- Three-tab gallery, search, responsive cards, explicit On/Off state, shared save/review/discard.
- Five interface languages with a persistent in-app selector and localized graphical password dialog; existing drafts survive a language switch.
- Fresh installation starts with no chosen effects; existing selections are retained.
- Palette changes are reversible transactions and can be saved together with toggles. Ordinary saves do not prepare unselected modules that appear later.
- QML artwork unchanged from 0.1.4. Normal tray repair and terminal-free authorization retained.
- 60 automated headless tests passed; six Qt smoke tests skipped (PyQt6 unavailable). Live KDE verification remains necessary.

## 0.1.4 — Live preferences and panel sizing (alpha)

- The GUI runs a hidden worker and uses a graphical, unprivileged sudo askpass dialog only for privileged file changes. Passwords are not retained; sudo policy remains unchanged.
- The first Apply prepares available native components together (optional Control Station only when selected). Subsequent changes to prepared features and Google Sans (when available) write per-user settings, without root or restarting Plasma. QML reads these settings every 2.5 seconds.
- Existing native icon/clock appearance is restored when a feature is disabled, while its patch remains prepared. Restore originals removes the prepared patches. Undo includes live preference changes.
- Ordering no longer changes tray icon sizing. A separate normal-size action disables full-height scaling in existing KDE system trays without replacing applet groups, icon visibility, or order. The panel restarts for this explicit repair.
- Compatibility remains Plasma 6.3.6 only; live KDE verification is still needed. Existing legacy migration requires clean backups.

## 0.1.3 — Usability update (alpha)

- Reorganized the manager into Overview, App icons, System tray, Colors & clock, and Backup & help.
- Added individual animated previews, Wi-Fi/volume demonstration sliders, installed/staged status, selection counts, localized review and confirmation, and a terminal-result bridge.
- Exposed undo, restore, recovery, and backup folder actions. Fixed preservation of a deliberately empty managed selection.
- Clipboard documents now spread while the history popup is open and fold on close. No clipboard content is accessed by the animation.
- Re-read panel configuration after stopping Plasma. Automatic layout options are explicit and opt-in. Plasma still controls actual tray ordering.
- Preserved the version gate (Plasma 6.3.6), hash checks, backups, and all other artwork. 39 headless tests passed; 3 optional GUI tests skipped locally. Real Plasma/Qt visual verification remains pending.

## 0.1.2 — Tray update (alpha)

- Increased tray artwork scale and added a preferred tray layout configuration option.
- Revised clipboard history artwork.

## 0.1.1 — Clipboard update (alpha)

- Added layered document animation and a separate preview.

## 0.1.0 — Initial alpha

- Selective task, system tray, clock, and Control Station animations; five folder palettes; Qt manager and CLI; reversible QML transactions.
