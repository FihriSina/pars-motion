"""Accessible, low-cost visual language for the Pars Motion Qt interface.

The palette follows WCAG contrast guidance and uses explicit interaction states.
It is intentionally static: no timers, animation loops, or background work.
"""
from __future__ import annotations

from pathlib import Path


PALETTES = {
    "dark": {
        "window": "#1B2027",
        "surface": "#252C35",
        "raised": "#2D3540",
        "field": "#202730",
        "field_hover": "#29333E",
        "border": "#718091",
        "subtle_border": "#47525E",
        "text": "#F4F7FA",
        "muted": "#C2CCD5",
        "disabled": "#84919E",
        "accent": "#42E3CF",
        "accent_text": "#42E3CF",
        "accent_hover": "#65EFDE",
        "accent_pressed": "#20BFAE",
        "accent_ink": "#062D29",
        "accent_soft": "#173F3B",
        "danger": "#FF7777",
        "danger_hover": "#FF9292",
        "danger_ink": "#3D1114",
        "danger_soft": "#4B2429",
        "tooltip": "#111820",
    },
    "light": {
        "window": "#F3F6F8",
        "surface": "#FFFFFF",
        "raised": "#EAF0F4",
        "field": "#F7FAFC",
        "field_hover": "#EFF5F7",
        "border": "#667582",
        "subtle_border": "#D0D9E0",
        "text": "#17212B",
        "muted": "#465562",
        "disabled": "#89949E",
        "accent": "#007D72",
        "accent_text": "#00665D",
        "accent_hover": "#006E64",
        "accent_pressed": "#005B53",
        "accent_ink": "#FFFFFF",
        "accent_soft": "#DDF4F0",
        "danger": "#B42318",
        "danger_hover": "#8F1C13",
        "danger_ink": "#FFFFFF",
        "danger_soft": "#FDEBE9",
        "tooltip": "#17212B",
    },
}


def _linear_channel(value: int) -> float:
    channel = value / 255.0
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
    value = color.strip().lstrip("#")
    if len(value) != 6:
        raise ValueError("Expected a six-digit RGB color")
    red, green, blue = (int(value[index:index + 2], 16) for index in (0, 2, 4))
    return 0.2126 * _linear_channel(red) + 0.7152 * _linear_channel(green) + 0.0722 * _linear_channel(blue)


def contrast_ratio(first: str, second: str) -> float:
    light, dark = sorted((relative_luminance(first), relative_luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def palette_for(dark: bool) -> dict[str, str]:
    return dict(PALETTES["dark" if dark else "light"])


def stylesheet_for(dark: bool, icon_dir: Path) -> str:
    """Return the shared Qt stylesheet for the selected system brightness."""
    colors = palette_for(dark)
    suffix = "dark" if dark else "light"

    def icon(name: str) -> str:
        path = (icon_dir / f"{name}-{suffix}.png").resolve()
        return 'url("' + str(path).replace("\\", "/").replace('"', '\\"') + '")'

    return f"""
        QWidget {{ color: {colors['text']}; }}
        QFrame#sidebar {{ background: {colors['raised']}; border-right: 1px solid {colors['subtle_border']}; }}
        QFrame#card {{ background: {colors['surface']}; border: 1px solid {colors['subtle_border']}; border-radius: 12px; }}
        QFrame#banner {{ background: {colors['raised']}; border: 1px solid {colors['subtle_border']}; border-radius: 9px; }}
        QFrame#footer {{ background: {colors['raised']}; border-top: 1px solid {colors['subtle_border']}; }}
        QLabel[active="true"] {{ color: {colors['accent_text']}; font-weight: 650; }}
        QLabel[secondary="true"] {{ color: {colors['muted']}; }}
        QTabWidget::pane {{ border: 0; }}

        QPushButton, QToolButton {{
            padding: 8px 12px; min-height: 22px;
            border: 1px solid {colors['border']}; border-radius: 8px;
            background: {colors['raised']}; color: {colors['text']};
        }}
        QPushButton:hover, QToolButton:hover {{
            background: {colors['field_hover']}; border-color: {colors['accent']};
        }}
        QPushButton:pressed, QToolButton:pressed {{
            background: {colors['field']}; border-color: {colors['accent_pressed']};
        }}
        QPushButton:focus, QToolButton:focus {{ border: 2px solid {colors['accent']}; padding: 7px 11px; }}
        QPushButton:disabled, QToolButton:disabled {{
            background: {colors['raised']}; color: {colors['disabled']}; border-color: {colors['subtle_border']};
        }}
        QPushButton#secondary {{ background: {colors['raised']}; color: {colors['text']}; }}
        QPushButton#primary, QPushButton#toggle:checked {{
            background: {colors['accent']}; color: {colors['accent_ink']};
            border: 1px solid {colors['accent']}; font-weight: 650;
        }}
        QPushButton#primary:hover, QPushButton#toggle:checked:hover {{
            background: {colors['accent_hover']}; border-color: {colors['accent_hover']};
        }}
        QPushButton#primary:pressed {{ background: {colors['accent_pressed']}; border-color: {colors['accent_pressed']}; }}
        QPushButton#danger {{ background: {colors['danger']}; color: {colors['danger_ink']}; border-color: {colors['danger']}; font-weight: 650; }}
        QPushButton#danger:hover {{ background: {colors['danger_hover']}; border-color: {colors['danger_hover']}; }}
        QPushButton#nav {{ text-align: left; padding: 12px 10px; border: 1px solid transparent; border-left: 3px solid transparent; background: transparent; }}
        QPushButton#nav:hover {{ background: {colors['field_hover']}; border-color: {colors['subtle_border']}; }}
        QPushButton#nav:checked {{ background: {colors['accent_soft']}; color: {colors['accent_text']}; border: 1px solid {colors['accent']}; border-left: 4px solid {colors['accent']}; font-weight: 700; padding-left: 8px; }}
        QPushButton#toggle {{ min-width: 64px; padding: 6px 9px; }}

        QToolButton#grubTile {{ padding: 6px; border: 2px solid {colors['border']}; background: {colors['surface']}; }}
        QToolButton#grubTile:hover {{ border: 2px solid {colors['accent']}; background: {colors['field_hover']}; }}
        QToolButton#grubTile:checked {{ border: 2px solid {colors['accent']}; background: {colors['accent_soft']}; color: {colors['accent_text']}; font-weight: 700; }}
        QToolButton#gearChoice {{ padding: 5px 3px; font-size: 11px; border: 2px solid {colors['border']}; }}
        QToolButton#gearChoice:hover {{ border: 2px solid {colors['accent']}; }}
        QToolButton#gearChoice:checked {{ border: 2px solid {colors['accent']}; background: {colors['accent_soft']}; color: {colors['accent_text']}; font-weight: 700; }}
        QToolButton#advancedToggle {{ text-align: left; color: {colors['accent_text']}; background: transparent; border: 1px solid transparent; }}
        QToolButton#advancedToggle:hover {{ background: {colors['accent_soft']}; border-color: {colors['accent']}; }}
        QToolButton::menu-indicator {{ subcontrol-origin: padding; subcontrol-position: right center; width: 14px; height: 14px; image: {icon('chevron-down')}; }}
        QToolButton#quickMenu {{ padding-right: 32px; }}

        QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
            min-height: 27px; padding: 6px 9px; border: 1px solid {colors['border']};
            border-radius: 8px; background: {colors['field']}; color: {colors['text']};
            selection-background-color: {colors['accent']}; selection-color: {colors['accent_ink']};
        }}
        QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
            background: {colors['field_hover']}; border-color: {colors['accent']};
        }}
        QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
            border: 2px solid {colors['accent']}; padding: 5px 8px;
        }}
        QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
            background: {colors['raised']}; color: {colors['disabled']}; border-color: {colors['subtle_border']};
        }}
        QLineEdit::placeholder {{ color: {colors['muted']}; }}
        QComboBox {{ padding-right: 38px; }}
        QComboBox::drop-down {{
            subcontrol-origin: padding; subcontrol-position: top right;
            width: 32px; border-left: 1px solid {colors['accent']};
            background: {colors['accent_soft']};
            border-top-right-radius: 7px; border-bottom-right-radius: 7px;
        }}
        QComboBox::drop-down:hover {{ background: {colors['accent_soft']}; }}
        QComboBox::drop-down:disabled {{ background: {colors['raised']}; border-left-color: {colors['subtle_border']}; }}
        QComboBox::down-arrow {{ image: {icon('chevron-down')}; width: 14px; height: 14px; }}
        QComboBox::down-arrow:disabled {{ image: {icon('chevron-down-disabled')}; }}
        QComboBox QAbstractItemView {{
            background: {colors['surface']}; color: {colors['text']};
            border: 1px solid {colors['border']}; outline: 0; padding: 4px;
            selection-background-color: {colors['accent']}; selection-color: {colors['accent_ink']};
        }}
        QComboBox QAbstractItemView::item {{ min-height: 30px; padding: 5px 9px; border-radius: 5px; }}
        QComboBox QAbstractItemView::item:hover {{ background: {colors['accent_soft']}; color: {colors['accent_text']}; }}
        QComboBox#grubModeBox {{ background: {colors['field']}; color: {colors['text']}; }}
        QComboBox#grubModeBox:hover {{ background: {colors['field_hover']}; color: {colors['text']}; }}
        QComboBox#grubModeBox QAbstractItemView::item {{ background: {colors['surface']}; color: {colors['text']}; }}
        QComboBox#grubModeBox QAbstractItemView::item:selected {{ background: {colors['accent']}; color: {colors['accent_ink']}; font-weight: 700; }}
        QComboBox#grubModeBox QAbstractItemView::item:hover {{ background: {colors['field_hover']}; color: {colors['text']}; }}
        QComboBox#grubModeBox QAbstractItemView::item:selected:hover {{ background: {colors['accent_hover']}; color: {colors['accent_ink']}; }}

        QSpinBox, QDoubleSpinBox {{ padding-right: 30px; }}
        QSpinBox::up-button, QDoubleSpinBox::up-button,
        QSpinBox::down-button, QDoubleSpinBox::down-button {{
            subcontrol-origin: border; width: 24px; border-left: 1px solid {colors['accent']};
            background: {colors['accent_soft']};
        }}
        QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-position: top right; border-top-right-radius: 7px; }}
        QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-position: bottom right; border-bottom-right-radius: 7px; }}
        QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{ background: {colors['accent_soft']}; }}
        QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: {icon('chevron-up')}; width: 11px; height: 11px; }}
        QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: {icon('chevron-down')}; width: 11px; height: 11px; }}

        QCheckBox, QRadioButton {{ spacing: 8px; color: {colors['text']}; }}
        QCheckBox:hover, QRadioButton:hover {{ color: {colors['accent_text']}; }}
        QCheckBox:focus, QRadioButton:focus {{ border: 2px solid {colors['accent']}; border-radius: 4px; }}
        QCheckBox::indicator {{ width: 17px; height: 17px; border: 2px solid {colors['border']}; border-radius: 4px; background: {colors['field']}; }}
        QCheckBox::indicator:hover {{ border-color: {colors['accent']}; background: {colors['accent_soft']}; }}
        QCheckBox::indicator:checked {{ background: {colors['accent']}; border: 2px solid {colors['accent']}; image: {icon('check')}; }}
        QCheckBox::indicator:disabled {{ background: {colors['raised']}; border-color: {colors['subtle_border']}; }}
        QRadioButton::indicator {{ width: 17px; height: 17px; border: 2px solid {colors['border']}; border-radius: 9px; background: {colors['field']}; }}
        QRadioButton::indicator:hover {{ border-color: {colors['accent']}; }}
        QRadioButton::indicator:checked {{ background: {colors['accent']}; border: 2px solid {colors['accent']}; image: {icon('radio-dot')}; }}

        QSlider::groove:horizontal {{ height: 5px; background: {colors['subtle_border']}; border-radius: 3px; }}
        QSlider::sub-page:horizontal {{ background: {colors['accent']}; border-radius: 3px; }}
        QSlider::add-page:horizontal {{ background: {colors['field']}; border-radius: 3px; }}
        QSlider::handle:horizontal {{ width: 17px; height: 17px; margin: -7px 0; border: 2px solid {colors['accent_ink']}; border-radius: 9px; background: {colors['accent']}; }}
        QSlider::handle:horizontal:hover {{ background: {colors['accent_hover']}; border: 2px solid {colors['accent']}; }}

        QScrollArea {{ border: none; background: transparent; }}
        QScrollBar:vertical {{ width: 11px; background: {colors['raised']}; margin: 2px; border-radius: 5px; }}
        QScrollBar::handle:vertical {{ min-height: 30px; background: {colors['border']}; border-radius: 5px; }}
        QScrollBar::handle:vertical:hover {{ background: {colors['accent']}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
        QScrollBar:horizontal {{ height: 11px; background: {colors['raised']}; margin: 2px; border-radius: 5px; }}
        QScrollBar::handle:horizontal {{ min-width: 30px; background: {colors['border']}; border-radius: 5px; }}
        QScrollBar::handle:horizontal:hover {{ background: {colors['accent']}; }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

        QListWidget, QPlainTextEdit {{ background: {colors['field']}; color: {colors['text']}; border: 1px solid {colors['border']}; border-radius: 8px; padding: 5px; }}
        QListWidget::item {{ min-height: 28px; padding: 5px 8px; border-radius: 5px; }}
        QListWidget::item:hover {{ background: {colors['field_hover']}; }}
        QListWidget::item:selected {{ background: {colors['accent_soft']}; color: {colors['accent_text']}; border-left: 3px solid {colors['accent']}; }}
        QMenu {{ background: {colors['surface']}; color: {colors['text']}; border: 1px solid {colors['border']}; padding: 5px; }}
        QMenu::item {{ padding: 7px 26px 7px 10px; border-radius: 5px; }}
        QMenu::item:selected {{ background: {colors['accent_soft']}; color: {colors['accent_text']}; }}
        QProgressBar {{ background: {colors['raised']}; border: 1px solid {colors['border']}; border-radius: 4px; text-align: center; color: {colors['text']}; }}
        QProgressBar::chunk {{ background: {colors['accent']}; border-radius: 3px; }}
        QToolTip {{ background: {colors['tooltip']}; color: #FFFFFF; border: 1px solid {colors['accent']}; padding: 6px 8px; border-radius: 5px; }}
    """
