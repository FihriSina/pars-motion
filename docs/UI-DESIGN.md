# Pars Motion UI visual system

## Principles

- Preserve the KDE/Plasma dark or light environment; choose the matching Pars Motion semantic palette from the Qt window brightness.
- Use teal only for clear actions and affordances: primary actions, dropdown chevrons, keyboard focus, selected navigation and active controls.
- Use neutral raised surfaces for secondary actions. Reserve red for explicitly destructive actions.
- Never communicate state with color alone: selected cards also have a check/label and a stronger border; checkboxes and radio buttons retain their native marks.
- Keep focus visible for keyboard users. Hover, pressed, disabled and selected states must remain distinct.
- Keep styling static. Do not add timers, polling, blur, or animation loops for decoration.

## Semantic palette

| Role | Dark | Light |
|---|---|---|
| Window | `#1B2027` | `#F3F6F8` |
| Surface | `#252C35` | `#FFFFFF` |
| Raised surface | `#2D3540` | `#EAF0F4` |
| Input surface | `#202730` | `#F7FAFC` |
| Control border | `#718091` | `#667582` |
| Main text | `#F4F7FA` | `#17212B` |
| Secondary text | `#C2CCD5` | `#465562` |
| Accent | `#42E3CF` | `#007D72` |
| Accent-soft surface | `#173F3B` | `#DDF4F0` |
| Destructive | `#FF7777` | `#B42318` |

## Contrast targets

The palette is checked in `tests/test_ui_theme.py`. WCAG 2.2 guidance calls for at least 4.5:1 for normal text and 3:1 for meaningful non-text control indicators. The UI uses a 2 px accent border for keyboard focus and distinct shapes/marks in addition to color. The actual rendered Qt/Plasma palette must still be reviewed on a target desktop.

## Control states

- **Primary action:** filled accent surface with a contrasting foreground.
- **Secondary action:** raised neutral surface with a visible border.
- **Destructive action:** red semantic surface; use only for destructive operations.
- **Dropdown:** tinted arrow compartment and high-contrast chevron; focused fields use a 2 px accent border.
- **Hover/pressed:** subtle surface changes without changing layout.
- **Selected:** accent-soft surface plus a stronger border, check, or selected label.
- **Disabled:** muted text and neutral surface; no hover feedback.

## Design references

- KDE Human Interface Guidelines — Getting Input: standard controls and hover/outline affordances: https://develop.kde.org/hig/getting_input/
- KDE Human Interface Guidelines — Communicating Status Changes: use color strategically, red for destructive actions, and never rely on color alone: https://develop.kde.org/hig/status_changes/
- KDE Human Interface Guidelines — Accessibility and Inclusiveness: visible keyboard focus and system color-scheme testing: https://develop.kde.org/hig/accessibility/
- W3C WCAG 2.2 — Contrast (Minimum): https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum
- W3C WCAG 2.2 — Non-text Contrast: https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast
