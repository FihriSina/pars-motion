# Plymouth progress illumination

Pars Progress renders a transparent RGBA frame over the theme's fixed black background. The generated image contains only the selected mascot, its detected-color halo, and the progress bar. It does not change the display backlight or apply a full-screen brightness overlay.

The mascot core opacity, matching halo, and progress-fill intensity share a smoothstep curve derived from the same progress fraction. The bar's filled length follows the fraction; its track remains dim and constant. The `two-step` descriptor uses Plymouth's built-in `wwoods` progress function to soften the discrete service-progress updates, while `ShowAnimationPercent=1.0` keeps the fraction within the full frame range.

The artwork remains 61 frames to preserve the existing early-boot memory budget. The pipeline and descriptor revisions are part of the content-addressed theme identity, so older immutable theme directories are not overwritten. Apply the new artwork only through **Açılış menüsü (GRUB) → Açılış animasyonu → Seçili simgeyi güncelle**.

A physical panel-backlight transition at firmware-to-kernel handoff is hardware/driver behavior and cannot be isolated to the mascot by a Plymouth PNG theme. This feature controls only the pixels in the mascot and progress-bar artwork.
