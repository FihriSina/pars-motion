"""Source-gated Control Station 2.11.0 layout redesign (GPL-3.0).
Uses original Eliver Lara components; no new system services or popup mask.
"""
import hashlib
from .patches import PatchError

DEFAULT = 'layouts/Default.qml'
DEFAULT_SHA = 'd0a2eaf6d146227e4fa8c18dd1794f78cb1f7bc949b715e13d8c88f7921692e0'
MARKER = 'PARS_MOTION_CONTROL_GLASS_V16'
V15_MARKER = 'PARS_MOTION_CONTROL_GLASS_V15'
LEGACY_MARKER = 'PARS_MOTION_CONTROL_GLASS_V13'
PREVIOUS_MARKER = 'PARS_MOTION_CONTROL_GLASS_V14'
REVISION = 'V16'
SLIDER_SOURCES = {
    'components/BrightnessSlider.qml': ('f7160a67978feb238fe4805914e459357df920cbf1e0f2760bb8b14b3e6c8f50', 'brightnessControl'),
    'components/Volume.qml': ('3d112f1d746cfe132b2079936fd6c54bf34ab40b09e390953eadd3e0f8f80692', 'volumeControl'),
}


def slider_wrapper(name, source):
    digest, owner = SLIDER_SOURCES[name]
    if hashlib.sha256(source).hexdigest() != digest:
        raise PatchError('Modular Glass: unverified original slider wrapper: ' + name)
    text = source.decode('utf-8')
    # The Loader fills its parent, but the Item wrapper otherwise reports no
    # implicit height. Relay the real control hint only in the modular layout.
    anchor = '    property bool mediumSizeSlider: false'
    forward = '            mediumSizeSlider: ' + owner + '.mediumSizeSlider'
    if text.count(anchor) != 1 or text.count(forward) != 1:
        raise PatchError('Modular Glass: incompatible slider wrapper anchors: ' + name)
    text = text.replace(anchor, anchor + '\n    // ' + MARKER + '\n'
        '    property bool parsGlassFitContent: false\n'
        '    implicitHeight: parsGlassFitContent && sliderLoader.item ? sliderLoader.item.implicitHeight : 0')
    text = text.replace(forward, forward + '\n            parsGlassFitContent: ' + owner + '.parsGlassFitContent')
    return text.encode('utf-8')

# The original Default layout used nested 2x2 sections. Replace its layout
# only, retaining all 14 original real component types (including optional
# screenshot and command slots). No new fake controls, models or actions.
LAYOUT = '''import QtQml 2.15
import QtQuick 2.15
import QtQuick.Layouts 1.15
import "../components" as Components

// PARS_MOTION_CONTROL_GLASS_V16: actual Default layout, not a skin overlay.
// Derived from KDE Control Station 2.11.0 by Eliver Lara (GPLv3).
ColumnLayout {
    id: wrapper
    anchors.fill: parent
    anchors.margins: 0
    spacing: Math.max(2, Math.round(4 * root.scale))
    readonly property real unit: Math.max(1, root.scale * 64)
    readonly property real gap: spacing
    // A compact initial size while the native Loader is not ready. Once it
    // is ready, its actual implicitHeight (including theme controls and
    // text) is authoritative. No per-frame polling or clipping workaround.
    function sliderHeight(item, titleVisible) {
        return Math.ceil(Math.max(item.implicitHeight,
            (titleVisible ? 84 : 60) * root.scale,
            10 + 2 * Math.max(3, Math.round(5 * root.scale))
                + Math.max(24, 2 * root.largeFontSize)
                + (titleVisible ? Math.max(18, Math.ceil(root.largeFontSize * 1.4)) + 1 : 0)))
    }

    RowLayout {
        id: header
        Layout.fillWidth: true
        Layout.preferredHeight: wrapper.unit * 0.78
        Layout.maximumHeight: Layout.preferredHeight
        spacing: wrapper.gap
        visible: root.showAvatar || (root.showBattery && batteryPage.batteryControl.hasBatteries) || root.showSessionActions
        Components.UserAvatar {
            id: avatar
            isLongButton: true
            roundedWidget: true
            smallTopMargins: true
            smallBottomMargins: true
            Layout.fillWidth: true
            Layout.fillHeight: true
        }
        Components.Battery {
            id: battery
            isLongButton: true
            roundedWidget: true
            Layout.preferredWidth: wrapper.unit * 1.45
            Layout.maximumWidth: Layout.preferredWidth
        }
        Components.SystemActions {
            id: session
            roundedWidget: true
            Layout.preferredWidth: wrapper.unit * 0.78
            Layout.maximumWidth: Layout.preferredWidth
        }
    }

    RowLayout {
        id: connectivityMedia
        Layout.fillWidth: true
        Layout.preferredHeight: wrapper.unit * 2.4
        Layout.maximumHeight: Layout.preferredHeight
        spacing: wrapper.gap
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            Layout.minimumWidth: 0
            spacing: wrapper.gap
            Components.NetworkBtn {
                isLongButton: true
                roundedWidget: true
                glassEffect: true
                Layout.preferredHeight: 1
            }
            Components.BluetoothBtn {
                isLongButton: true
                roundedWidget: true
                glassEffect: true
                Layout.preferredHeight: 1
            }
        }
        Components.MediaPlayer {
            id: media
            roundedWidget: true
            glassEffect: true
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            Layout.minimumWidth: 0
            Layout.preferredHeight: 1
        }
    }

    Components.BrightnessSlider {
        id: brightnessCard
        parsGlassFitContent: true
        roundedWidget: true
        glassEffect: true
        mediumSizeSlider: true
        canTogglePage: true
        Layout.minimumHeight: wrapper.sliderHeight(brightnessCard, root.brightness_widget_title)
        Layout.preferredHeight: Layout.minimumHeight
        Layout.maximumHeight: Layout.preferredHeight
    }
    Components.Volume {
        id: volumeCard
        parsGlassFitContent: true
        roundedWidget: true
        glassEffect: true
        mediumSizeSlider: true
        Layout.minimumHeight: wrapper.sliderHeight(volumeCard, root.volume_widget_title)
        Layout.preferredHeight: Layout.minimumHeight
        Layout.maximumHeight: Layout.preferredHeight
    }

    GridLayout {
        id: quick
        Layout.fillWidth: true
        readonly property int count: Number(root.showDnd) + Number(root.showKDEConnect) + Number(root.showNightLight) + Number(root.showColorSwitcher) + Number(root.showScreenshot) + Number(root.showCmd1) + Number(root.showCmd2)
        visible: count > 0
        columns: 2
        columnSpacing: wrapper.gap
        rowSpacing: wrapper.gap
        Layout.preferredHeight: Math.ceil(count / 2) * wrapper.unit * 0.85 + Math.max(0, Math.ceil(count / 2) - 1) * rowSpacing
        Layout.maximumHeight: Layout.preferredHeight
        Components.DndButton {
            id: dnd
            roundedWidget: true
            isLongButton: true
            glassEffect: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 1
        }
        Components.KDEConnect {
            id: connect
            roundedWidget: true
            isLongButton: true
            glassEffect: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 1
        }
        Components.NightLight {
            id: night
            roundedWidget: true
            isLongButton: true
            glassEffect: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 1
        }
        Components.ColorSchemeSwitcher {
            id: scheme
            roundedWidget: true
            isLongButton: true
            glassEffect: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 1
        }
        Components.ScreenshotBtn {
            id: shot
            roundedWidget: true
            isLongButton: true
            glassEffect: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 1
        }
        Components.CommandRun {
            id: cmd1
            visible: root.showCmd1
            title: root.cmdTitle1
            icon: root.cmdIcon1
            command: root.cmdRun1
            roundedWidget: true
            isLongButton: true
            glassEffect: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 1
        }
        Components.CommandRun {
            id: cmd2
            visible: root.showCmd2
            title: root.cmdTitle2
            icon: root.cmdIcon2
            command: root.cmdRun2
            roundedWidget: true
            isLongButton: true
            glassEffect: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 1
        }
    }
}
'''

def layout(source):
    if hashlib.sha256(source).hexdigest() != DEFAULT_SHA:
        raise PatchError('Modular Glass: unverified original Default.qml; only supplied 2.11.0 source is supported.')
    return LAYOUT.encode('utf-8')
