"""Scoped visual skin for the installed KDE Control Station, not a replacement applet.

The widget's models, layout, actions and page navigation remain upstream code.
Only known visual anchors are changed; unknown source shapes fail before writes.
Plasma's existing popup frame supplies compositor blur when the theme enables it.
V8 retains the proven V4 popup ownership, native frame and opacity bindings.
It adds bounded, cached directional edge highlights, real connectivity headings,
and media/slider styling without replacing the native actions or lifecycle.
"""
from __future__ import annotations
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from .patches import CONTROL, PatchError

FILES = ('FullRepresentation.qml', 'lib/Card.qml', 'lib/CardButton.qml',
         'lib/Icon.qml', 'lib/Slider.qml', 'components/CommandRun.qml',
         'components/NetworkBtn.qml', 'components/BluetoothBtn.qml', 'components/MediaPlayer.qml')
KEYS = tuple('user/' + CONTROL + name for name in FILES)
LEGACY_KEYS = KEYS[:5]
PREVIOUS_KEYS = KEYS[:6]
LAYOUT_NAMES = ('Default', 'ControlCenter', 'Flat', 'Tahoe', 'Custom')
LAYOUT_FILES = tuple('layouts/' + name + '.qml' for name in LAYOUT_NAMES)
MARKER = 'PARS_MOTION_CONTROL_GLASS_V8'
MARKER_PREFIX = 'PARS_MOTION_CONTROL_GLASS_V'
REVISION = 'V8'


def _once(text, pattern, replacement, name):
    regex = re.compile(pattern, re.M)
    matches = list(regex.finditer(text))
    if len(matches) != 1:
        raise PatchError(f'Control Station glass: incompatible source anchor {name} ({len(matches)} matches).')
    return regex.sub(replacement, text, count=1)


def _object(text, kind, ident, transform):
    # Match the native component's own indentation and complete id-bearing object.
    # Fail closed rather than guessing a brace in a JS handler or arbitrary QML.
    p = (r'^([ \t]*)' + re.escape(kind) + r'\s*\{[ \t]*\n'
         r'[ \t]*id:\s*' + re.escape(ident) + r';?[ \t]*\n'
         r'[\s\S]*?^\1\}[ \t]*(?=\n|$)')
    return _once(text, p, lambda m: transform(m.group(0)), ident)


def _line(text, prop, value, name):
    return _once(text, r'^([ \t]*)' + re.escape(prop) + r':[ \t]*[^\n]*$',
                 lambda m: m[1] + prop + ': ' + value, name)


def _binding(text, prop, next_prop, value, name):
    # Multiline bindings use a strictly identified following property.
    p = (r'^([ \t]*)' + re.escape(prop) + r':[ \t]*[\s\S]*?'
         r'(?=^\1' + re.escape(next_prop) + r':)')
    return _once(text, p, lambda m: m[1] + prop + ': ' + value + '\n', name)


# Plasma 6.3.6 CompactApplet.qml declares a QML-derived AppletPopup named
# popupWindow, and sets appletInterface to the owning PlasmoidItem. A generated
# QML subclass name is not necessarily "AppletPopup(". Verify ownership AND
# ancestry before looking only at the native content item's direct siblings.
# libplasma's DialogBackground wraps exactly one native FrameSvgItem; its path
# can be standard or solid. Never inspect other windows or alter content items.
FRAME_SELECTOR = r'''
    function parsGlassType(obj) {
        if (!obj) return "none";
        return String(obj).split("(")[0].slice(0, 96);
    }
    function parsGlassIsType(obj, name) {
        var type = parsGlassType(obj).split("::").pop();
        return type === name || type.indexOf(name + "_QML_") === 0 ||
               type.indexOf(name + "_QMLTYPE_") === 0;
    }
    function parsGlassThemeSvg(item) {
        if (!item) return false;
        var path = item.imagePath;
        return (path === "dialogs/background" || path === "solid/dialogs/background") &&
               item.fixedMargins !== undefined && item.fixedMargins !== null &&
               item.enabledBorders !== undefined;
    }
    function parsGlassProbeFrame(win, item, owner) {
        var result = {frame: null, reason: "no-window", mode: "none", windowType: parsGlassType(win),
                      children: "none"};
        if (!win) return result;
        if (!owner || win.appletInterface !== owner) {
            result.reason = "owner-mismatch"; return result;
        }
        if (win.objectName !== "popupWindow" && !parsGlassIsType(win, "AppletPopup")) {
            result.reason = "not-applet-popup"; return result;
        }
        if (!win.contentItem || !win.mainItem || !win.contentItem.children) {
            result.reason = "missing-content-or-main"; return result;
        }
        var ancestor = item;
        for (var depth = 0; ancestor && ancestor !== win.mainItem && depth < 16; ++depth)
            ancestor = ancestor.parent;
        if (ancestor !== win.mainItem || win.mainItem.parent !== win.contentItem) {
            result.reason = "main-ancestry-mismatch"; return result;
        }
        var kids = win.contentItem.children;
        var found = null, mode = "none", types = [];
        // Only the unique direct native background, never the main subtree.
        if (kids.length > 32) { result.reason = "unexpected-child-count"; return result; }
        for (var i = 0; i < kids.length; ++i) {
            var child = kids[i];
            types.push(parsGlassType(child));
            if (!child || child === win.mainItem || child.parent !== win.contentItem) continue;
            var childMode = "none";
            if (parsGlassIsType(child, "DialogBackground")) {
                childMode = "native-wrapper";
            } else if (parsGlassThemeSvg(child)) {
                childMode = "theme-svg";
            } else if (child.children && child.children.length === 1 &&
                       child.children[0] && child.children[0].parent === child && parsGlassThemeSvg(child.children[0])) {
                // A native DialogBackground may be exposed as its QQuickItem base.
                childMode = "wrapped-theme-svg";
            }
            if (childMode === "none") continue;
            if (found !== null) { result.reason = "ambiguous-background"; result.children = types.join(","); return result; }
            found = child; mode = childMode;
        }
        result.children = types.join(",");
        if (found === null) { result.reason = "no-native-background"; return result; }
        result.frame = found; result.mode = mode; result.reason = "matched";
        return result;
    }
'''


# Optical rim artwork, not backdrop refraction. The static canvas is regenerated
# only when its logical geometry changes, never on the animation tick or hover.
# Opacity is a scene-graph property; no framebuffer capture or extra blur pass.
def _optical_rim(ident, radius, enabled, alpha, outer=False):
    body = r'''Canvas {
    id: @ID@
    anchors.fill: parent
    z: @Z@
    visible: (@ENABLED@) && width <= 1200 && height <= 1400 && width * height <= 900000
    opacity: @ALPHA@
    enabled: false
    renderTarget: Canvas.Image
    antialiasing: true
    readonly property real cornerSize: @RADIUS@
    function parsRound(ctx, x, y, w, h, r) {
        r = Math.max(0, Math.min(r, w / 2, h / 2));
        ctx.beginPath();
        ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y);
        ctx.quadraticCurveTo(x + w, y, x + w, y + r);
        ctx.lineTo(x + w, y + h - r);
        ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
        ctx.lineTo(x + r, y + h);
        ctx.quadraticCurveTo(x, y + h, x, y + h - r);
        ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y);
        ctx.closePath();
    }
    function parsEdge(ctx, x, y, w, h, r) {
        @EDGE@
    }
    function parsRepaint() { if (available && visible) requestPaint(); }
    onWidthChanged: parsRepaint()
    onHeightChanged: parsRepaint()
    onCornerSizeChanged: parsRepaint()
    onVisibleChanged: parsRepaint()
    onAvailableChanged: parsRepaint()
    onPaint: {
        var ctx = getContext("2d");
        if (!ctx) return;
        var w = width, h = height;
        ctx.clearRect(0, 0, w, h);
        if (w < 8 || h < 8) return;
        var r = Math.min(cornerSize, w / 2, h / 2);
        var inset = Math.max(0.8, Math.min(2.0, Math.min(w,h) * 0.025));
        var inner = Math.min(3.5, Math.min(w,h) * 0.085);
        ctx.save();
        parsRound(ctx, 0, 0, w, h, r); ctx.clip();
        // A diagonal light field is strongest at the upper-left and lower-right.
        var rim = ctx.createLinearGradient(0, 0, w, h);
        rim.addColorStop(0, "rgba(255,255,255,0.94)");
        rim.addColorStop(0.18, "rgba(255,255,255,0.66)");
        rim.addColorStop(0.43, "rgba(255,255,255,0.10)");
        rim.addColorStop(0.65, "rgba(255,255,255,0.07)");
        rim.addColorStop(0.84, "rgba(255,255,255,0.45)");
        rim.addColorStop(1, "rgba(255,255,255,0.86)");
        // Narrow feathered inset highlights simulate a curved glass bevel.
        ctx.strokeStyle = rim;
        for (var i = 3; i >= 1; --i) {
            var pad = inset + i * inner / 3;
            if (w <= 2*pad || h <= 2*pad) continue;
            ctx.globalAlpha = (4-i)*0.065;
            ctx.lineWidth = Math.max(0.7, inner / 2);
            parsEdge(ctx, pad, pad, w-2*pad, h-2*pad, r-pad);
            ctx.stroke();
        }
        ctx.globalAlpha = @STROKE@;
        ctx.lineWidth = Math.max(0.8, Math.min(1.4, inset));
        parsEdge(ctx, inset, inset, w-2*inset, h-2*inset, r-inset);
        ctx.stroke();
        ctx.restore();
    }
}'''
    return (body.replace('@ID@', ident).replace('@RADIUS@', radius)
            .replace('@ENABLED@', enabled).replace('@ALPHA@', alpha)
            .replace('@Z@', '-1' if outer else '1').replace('@STROKE@', '0.42' if outer else '0.82')
            .replace('@EDGE@', '''// Only two corner highlights, not a duplicate closed outer rim.
        r = Math.max(0, Math.min(r, w/2, h/2));
        ctx.beginPath();
        ctx.moveTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y);
        ctx.moveTo(x+w, y+h-r); ctx.quadraticCurveTo(x+w, y+h, x+w-r, y+h);''' if outer else 'parsRound(ctx, x, y, w, h, r);'))


def _full(text):
    # The native mask, margins, focus, placement and shadows remain intact.
    # The frame's class is private in libplasma; fail closed if it differs.
    # No visibility toggles, window opacity changes, capture or global theme edits.
    root_id = re.search(r'^([ \t]*)id:\s*fullRep[ \t]*$', text, re.M)
    if not root_id:
        raise PatchError('Control Station glass: missing full representation id.')
    if re.search(r'^' + re.escape(root_id[1]) + r'(?:scale|opacity|transformOrigin)\s*:', text, re.M):
        raise PatchError('Control Station glass: existing root visual transform.')
    if 'ParsGlassKirigami' in text:
        raise PatchError('Control Station glass: conflicting import alias.')
    text = 'import org.kde.kirigami as ParsGlassKirigami\n' + text
    if not re.search(r'^import QtQuick\.Window(?:[ \t]|$)', text, re.M):
        text = 'import QtQuick.Window 2.15\n' + text
    if not re.search(r'^import QtQml(?:[ \t]|$)', text, re.M):
        text = 'import QtQml 2.15\n' + text
    return _once(text, r'^([ \t]*)id:\s*fullRep[ \t]*$', lambda m: m[0] + '''

    // PARS_MOTION_CONTROL_GLASS_V8: reveal the native compositor-blurred backdrop.
    // Only the matched popup background responds to transparency; content is opaque at rest.
''' + FRAME_SELECTOR + '''
    readonly property var parsGlassPopup: fullRep.Window.window
    readonly property bool parsGlassOpen: !!parsGlassPopup && parsGlassPopup.visible && fullRep.expanded
    property int parsGlassProbeRevision: 0
    readonly property var parsGlassProbe: {
        // Depend on the owner, main item, ancestry, child list and visibility.
        // A coalesced event-loop retry covers initial native popup attachment.
        var revision = parsGlassProbeRevision;
        if (!parsGlassOpen) return {frame: null, reason: "closed", mode: "none", windowType: "none", children: "none"};
        return parsGlassProbeFrame(parsGlassPopup, fullRep, root);
    }
    readonly property Item parsGlassNativeFrame: parsGlassProbe ? parsGlassProbe.frame : null
    readonly property real parsGlassOpacity: Math.max(0, Math.min(1, root.transparencyLevel / 100))
    readonly property real parsGlassLayerOpacity: 1 - Math.sqrt(1 - parsGlassOpacity)
    Binding {
        target: fullRep.parsGlassNativeFrame
        property: "opacity"
        value: fullRep.parsGlassLayerOpacity
        when: fullRep.parsGlassNativeFrame !== null && root.enableTransparency
        restoreMode: Binding.RestoreBindingOrValue
    }
    // StandardBackground is 0 on PlasmaWindow in Plasma 6.3.6. When a
    // containment requests the solid variant, prefer the theme's normal
    // translucent SVG for this popup alone, not the panel or other applets.
    // The original native binding is restored when disabled or closed.
    readonly property var parsGlassHintWindow: parsGlassNativeFrame !== null && parsGlassPopup &&
        typeof parsGlassPopup.backgroundHints === "number" ? parsGlassPopup : null
    Binding {
        target: fullRep.parsGlassHintWindow
        property: "backgroundHints"
        value: 0
        when: fullRep.parsGlassHintWindow !== null && root.enableTransparency && fullRep.parsGlassOpacity < 1
        restoreMode: Binding.RestoreBindingOrValue
    }
    function parsGlassRetry() {
        if (!parsGlassOpen) return;
        parsGlassProbeRevision += 1;
        var probe = parsGlassProbe;
        if (probe.frame !== null)
            console.info("PARS_MOTION_CONTROL_GLASS_FRAME_READBACK V8", "mode", probe.mode,
                         "opacity", probe.frame.opacity, "target", parsGlassLayerOpacity,
                         "transparency", 100 - root.transparencyLevel, "enabled", root.enableTransparency,
                         "backgroundHints", parsGlassPopup.backgroundHints);
        else
            console.info("PARS_MOTION_CONTROL_GLASS_FRAME_UNMATCHED V8", "reason", probe.reason,
                         "window", probe.windowType, "children", probe.children);
    }
    // Native popup owns its close, focus, placement and blur mask. Animate only
    // our content on entry; never delay closing or capture the window.
    readonly property bool parsGlassMotionAllowed: root.animations && ParsGlassKirigami.Units.veryShortDuration > 0
    property real parsGlassReveal: 1
    transformOrigin: Item.Center
    scale: 0.978 + 0.022 * parsGlassReveal
    opacity: 0.84 + 0.16 * parsGlassReveal
    NumberAnimation {
        id: parsGlassEntrance
        target: fullRep
        property: "parsGlassReveal"
        from: 0; to: 1
        duration: Math.min(220, 2 * ParsGlassKirigami.Units.veryShortDuration)
        easing.type: Easing.OutCubic
    }
    function parsGlassResetMotion() {
        parsGlassEntrance.stop(); parsGlassReveal = 1;
    }
    onParsGlassMotionAllowedChanged: if (!parsGlassMotionAllowed) parsGlassResetMotion()
    onParsGlassOpenChanged: {
        parsGlassResetMotion();
        if (parsGlassOpen) {
            if (parsGlassMotionAllowed) {
                parsGlassReveal = 0;
                parsGlassEntrance.start();
            }
            Qt.callLater(parsGlassRetry);
        }
    }
    // Native outer frame plus two decorative corner highlights. The actual
    // blur region and physical popup silhouette remain the Plasma theme's responsibility.
    readonly property string parsGlassFrameState: parsGlassProbe ? parsGlassProbe.reason + ":" + parsGlassProbe.mode : "initial"
    onParsGlassFrameStateChanged: {
        if (parsGlassNativeFrame !== null)
            console.info("PARS_MOTION_CONTROL_GLASS_FRAME_MATCH V8", "mode", parsGlassProbe.mode,
                         "transparency", 100 - root.transparencyLevel, "enabled", root.enableTransparency)
        else if (parsGlassOpen && parsGlassProbe)
            console.info("PARS_MOTION_CONTROL_GLASS_FRAME_UNMATCHED V8", "reason", parsGlassProbe.reason,
                         "window", parsGlassProbe.windowType, "children", parsGlassProbe.children);
    }
    // Native frame geometry and blur mask remain untouched.
''' + '\n' + '\n'.join('    ' + line for line in _optical_rim(
        'parsGlassOuterOptics', 'Math.min(38 * root.scale, width * 0.12, height * 0.12)',
        'fullRep.parsGlassOpen && fullRep.parsGlassNativeFrame !== null && root.enableTransparency && root.showBorders && fullRep.parsGlassLayerOpacity > 0',
        'Math.min(0.65, 1.5 * Math.sqrt(fullRep.parsGlassLayerOpacity))', outer=True).splitlines()) + '\n', 'full representation')


def _card(text):
    # Preserve the existing alias customBgColor, filled/flat states, sizing,
    # shadowWidget geometry, overflow mouse area and editable layout.
    if any(not re.search(r'property\s+bool\s+' + name + r'\s*:', text) for name in ('filled', 'roundedWidget', 'noMargins')):
        raise PatchError('Control Station glass: incompatible source card properties.')
    # Keep the original public color alias. A command's success/error color
    # remains readable at 100% transparency; its reset restores the live binding.
    text = _once(text, r'^([ \t]*)property alias customBgColor:\s*cardBg\.color[ \t]*$', lambda m: m[0] + '\n' + m[1] + 'readonly property real parsGlassBaseAlpha: root.enableTransparency ? 1 - Math.sqrt(1 - Math.max(0, Math.min(1, root.transparencyLevel / 100))) : 1\n' + m[1] + 'readonly property real parsGlassAlpha: parsGlassBaseAlpha + 1.15 * parsGlassBaseAlpha * (1 - parsGlassBaseAlpha) * (1 - parsGlassBaseAlpha)\n' + m[1] + 'readonly property real parsGlassTint: root.enableTransparency ? 0.28 * (1 - parsGlassBaseAlpha) : 0\n' + m[1] + 'readonly property color parsGlassNormalColor: !filled ? "transparent" : Qt.rgba(root.themeBgColor.r + (1 - root.themeBgColor.r) * parsGlassTint, root.themeBgColor.g + (1 - root.themeBgColor.g) * parsGlassTint, root.themeBgColor.b + (1 - root.themeBgColor.b) * parsGlassTint, parsGlassAlpha)', 'card transparency API')
    def bg(block):
        block = _binding(block, 'color', 'border.color',
            'rectangle.parsGlassNormalColor', 'card fill')
        block = _line(block, 'border.color',
            'parsGlassCardOptics.available && parsGlassCardOptics.visible ? "transparent" : Qt.rgba(1, 1, 1, (rectangle.hovered ? 0.30 : 0.14) + 0.22 * Math.sqrt(rectangle.parsGlassAlpha))', 'card rim')
        block = _line(block, 'radius',
            'Math.max(0, Math.min(width, height) * ((rectangle.roundedWidget && rectangle.noMargins) || width >= 2.15 * height ? 0.50 : rectangle.roundedWidget ? 0.46 : 0.39))', 'card radius')
        # A single inexpensive rounded gradient: no layer, shader, capture or blur.
        end = block.rfind('\n') + 1
        return block[:end] + '''        // PARS_MOTION_CONTROL_GLASS_V8: lit curved glass without extra blur.
        // Leave the status-color override of CommandRun unobscured. The
        // highlight fades to zero with the same transparency preference.
        Rectangle {
            anchors.fill: parent
            anchors.margins: parent.border.width
            radius: Math.max(0, parent.radius - parent.border.width)
            visible: rectangle.filled && rectangle.parsGlassAlpha > 0 && Qt.colorEqual(cardBg.color, rectangle.parsGlassNormalColor)
            opacity: Math.sqrt(rectangle.parsGlassAlpha)
            antialiasing: true
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, root.isDarkTheme ? 0.42 : 0.46) }
                GradientStop { position: 0.20; color: Qt.rgba(1, 1, 1, 0.18) }
                GradientStop { position: 0.52; color: Qt.rgba(1, 1, 1, 0.035) }
                GradientStop { position: 0.84; color: Qt.rgba(1, 1, 1, 0.13) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0.34) }
            }
        }
''' + '\n'.join('        ' + line for line in _optical_rim(
            'parsGlassCardOptics', 'cardBg.radius',
            'rectangle.filled && cardBg.border.width > 0 && rectangle.parsGlassAlpha > 0 && Qt.colorEqual(cardBg.color, rectangle.parsGlassNormalColor)',
            'Math.min(0.92, (rectangle.hovered ? 1.55 : 1.25) * Math.sqrt(rectangle.parsGlassAlpha))').splitlines()) + '\n' + block[end:]
    text = _object(text, 'Rectangle', 'cardBg', bg)
    def shadow(block):
        # Keep the geometry reference; remove expensive per-card FBO and shadow
        # rendering. Plasma still draws the single native window shadow.
        block = _once(block, r'^([ \t]*)visible:\s*shadow\s*$',
                      lambda m: m[1] + 'visible: false // PARS_MOTION_CONTROL_GLASS_V8', 'shadow visibility')
        return _once(block, r'^([ \t]*)layer\.enabled:\s*true\s*$',
                     lambda m: m[1] + 'layer.enabled: false', 'shadow layer')
    text = _object(text, 'Item', 'shadowContainer', shadow)
    # Change the physical card inset, not the user's grid dimensions or content margins.
    text = _object(text, 'Rectangle', 'shadowWidget', lambda b: _line(b, 'anchors.margins',
        'Math.max(2, Math.min(6, Math.round(4 * root.scale)))', 'card inset'))
    # The arrow hit area and native actions stay identical; only match its rim.
    text = _object(text, 'Rectangle', 'contentOverflowIndicator', lambda b:
        _line(b, 'radius', 'cardBg.radius', 'overflow radius'))
    return text


def _contrast_label(block):
    # Keep the original theme text color and metrics. Remove V5's hard
    # black outline; the stronger intermediate card tint supplies contrast.
    if re.search(r'^\s*(?:style|styleColor)\s*:', block, re.M):
        raise PatchError('Control Station glass: existing label style.')
    return _once(block, r'^([ \t]*)id:\s*\w+[ \t]*$', lambda m: m[0] + '\n' + m[1] +
        'style: Text.Normal // PARS_MOTION_CONTROL_GLASS_V8', 'label style')


def _button(text):
    # Keep the native aliases, button actions, optional icon-only modes and
    # long-button behavior. Explicit grid positions eliminate auto-placement
    # conflicts when a compact button needs both a heading and a status line.
    for prop in ('isLongButton', 'shouldStickIconSize', 'fullSizeIcon', 'showTitle'):
        if not re.search(r'property\s+bool\s+' + prop + r'\s*:', text):
            raise PatchError('Control Station glass: incompatible button property ' + prop)
    def grid_shape(b):
        b = _once(b, r'^([ \t]*)property bool small:[^\n]*$', lambda m: m[1] +
            'property bool small: cardButton.width < Math.max(112 * root.scale, cardButton.height * 1.30)', 'button compact breakpoint')
        b = _line(b, 'anchors.margins', 'fullSizeIcon ? 0 : Math.max(2, small ? Math.round(3 * root.scale) : Math.round(6 * root.scale))', 'button inner padding')
        b = _line(b, 'rows', 'small ? 3 : 2', 'button grid rows')
        b = _line(b, 'columns', 'small ? 1 : 2', 'button grid columns')
        b = _line(b, 'columnSpacing', 'small ? 0 : Math.max(3, Math.round(6 * root.scale))', 'button grid spacing')
        return _line(b, 'rowSpacing', '0', 'button row spacing')
    text = _object(text, 'GridLayout', 'grid', grid_shape)
    def icon_box(b):
        b = _binding(b, 'Layout.preferredHeight', 'Layout.preferredWidth',
            'Math.max(0, Math.min(parent.width * (parent.small || (!heading.visible && !title.visible) ? 0.90 : 0.34), parent.height * ((!heading.visible && !title.visible) ? (fullSizeIcon ? 1 : 0.92) : parent.small ? (heading.visible && title.visible ? 0.44 : 0.54) : shouldStickIconSize ? 0.78 : 0.76), parent.small ? Math.max(0, parent.height - (heading.visible ? heading.font.pixelSize * 1.3 : 0) - (title.visible ? title.font.pixelSize * (title.maximumLineCount === 2 ? 2.35 : 1.3) : 0)) : parent.height))', 'button icon size')
        b = _line(b, 'Layout.preferredWidth', 'Layout.preferredHeight', 'button icon aspect')
        b = _line(b, 'Layout.rowSpan', 'parent.small ? (heading.visible || title.visible ? 1 : 3) : 2', 'button icon row span')
        return _once(b, r'^([ \t]*)id:\s*icon[ \t]*$', lambda m: m[0] + '\n' + m[1] + 'Layout.row: 0\n' + m[1] + 'Layout.column: 0\n' + m[1] + 'Layout.columnSpan: parent.small || heading.visible || title.visible ? 1 : 2', 'button icon cell')
    text = _object(text, 'Item', 'icon', icon_box)
    def heading_box(b):
        b = _contrast_label(_line(b, 'font.weight', 'Font.DemiBold', 'heading weight'))
        b = _line(b, 'font.pixelSize', 'parent.small ? root.smallFontSize : root.mediumFontSize', 'heading font size')
        b = _line(b, 'visible', '!!text && (!parent.small || (showTitle && parent.height >= 60 * root.scale))', 'heading visibility')
        b = _line(b, 'Layout.rowSpan', 'title.visible ? 1 : 2', 'heading span')
        b = _line(b, 'horizontalAlignment', 'parent.small ? Qt.AlignHCenter : Qt.AlignLeft', 'heading alignment')
        b = _line(b, 'verticalAlignment', 'parent.small ? Qt.AlignVCenter : title.visible ? Qt.AlignBottom : Qt.AlignVCenter', 'heading vertical alignment')
        b = _line(b, 'Layout.fillHeight', '!parent.small', 'heading fill')
        return _once(b, r'^([ \t]*)id:\s*heading[ \t]*$', lambda m: m[0] + '\n' + m[1] + 'Layout.row: parent.small ? 1 : 0\n' + m[1] + 'Layout.column: parent.small ? 0 : 1\n' + m[1] + 'Layout.minimumWidth: 0\n' + m[1] + 'Layout.minimumHeight: 0\n' + m[1] + 'Layout.preferredHeight: parent.small ? font.pixelSize * 1.3 : implicitHeight', 'heading grid position')
    text = _object(text, 'PlasmaComponents.Label', 'heading', heading_box)
    def title_box(b):
        b = _contrast_label(_line(b, 'font.weight', 'heading.visible ? Font.Normal : Font.DemiBold', 'title weight'))
        b = _line(b, 'font.pixelSize', 'parent.small || heading.visible ? root.smallFontSize : root.mediumFontSize', 'title font size')
        b = _line(b, 'Layout.rowSpan', 'heading.visible ? 1 : 2', 'title span')
        b = _line(b, 'Layout.margins', 'parent.small ? 0 : 1', 'title margins')
        b = _line(b, 'Layout.fillHeight', '!parent.small', 'title fill')
        b = _line(b, 'verticalAlignment', 'parent.small || !heading.visible ? Qt.AlignVCenter : Qt.AlignTop', 'title vertical alignment')
        b = _line(b, 'wrapMode', 'Text.Wrap', 'title wrapping')
        b = _line(b, 'elide', 'Text.ElideRight', 'title elide')
        return _once(b, r'^([ \t]*)id:\s*title[ \t]*$', lambda m: m[0] + '\n' + m[1] + 'Layout.row: parent.small ? (heading.visible ? 2 : 1) : (heading.visible ? 1 : 0)\n' + m[1] + 'Layout.column: parent.small ? 0 : 1\n' + m[1] + 'Layout.minimumWidth: 0\n' + m[1] + 'Layout.minimumHeight: 0\n' + m[1] + 'maximumLineCount: parent.small && !heading.visible && parent.height >= 56 * root.scale ? 2 : 1\n' + m[1] + 'Layout.preferredHeight: parent.small ? font.pixelSize * (maximumLineCount === 2 ? 2.35 : 1.3) : implicitHeight', 'title grid position')
    return _object(text, 'PlasmaComponents.Label', 'title', title_box)


def _icon(text):
    # anchors.fill also occurs in the icon child; match only the rectangle's indent.
    def scoped(block):
        # The native inner icon has its own indent. Restrict to the same indentation as id.
        id_line = re.search(r'^([ \t]*)id:\s*rect\s*$', block, re.M)
        if not id_line: raise PatchError('Control Station glass: incompatible source toggle id.')
        block = _line(block, 'radius', 'Math.max(0, Math.min(width, height) / 2)', 'toggle radius')
        indent = id_line[1]
        if re.search(r'^'+re.escape(indent)+r'(?:border\.|Behavior on color)', block, re.M):
            raise PatchError('Control Station glass: unknown toggle surface styling.')
        return _once(block, r'^' + re.escape(indent) + r'anchors\.fill:\s*parent[ \t]*$', lambda m: m[0] + '''
        // PARS_MOTION_CONTROL_GLASS_V8: preserve selected/custom color.
        border.width: root.showBorders ? 1 : 0
        border.color: Qt.rgba(1, 1, 1, (icon.selected ? 0.46 : 0.16) * rect.color.a)
        // Do not recolor custom icons or change selected/inactive state.
        Rectangle {
            anchors.fill: parent
            anchors.margins: rect.border.width
            radius: Math.max(0, rect.radius - rect.border.width)
            visible: rect.color.a > 0
            opacity: rect.color.a
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, icon.selected ? 0.58 : 0.22) }
                GradientStop { position: 0.48; color: Qt.rgba(1, 1, 1, 0.025) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, icon.selected ? 0.32 : 0.16) }
            }
        }
        Behavior on color {
            enabled: root.animations && Kirigami.Units.veryShortDuration > 0
            ColorAnimation { duration: Math.min(160, Kirigami.Units.veryShortDuration); easing.type: Easing.InOutQuad }
        }''', 'toggle surface')
    return _object(text, 'Rectangle', 'rect', scoped)


def _slider(text):
    # Modify only the custom slider visuals. If the user selected Plasma sliders,
    # their existing sourceComponent selection is untouched. No input changes.
    size = 'thinSlider ? 4 : mediumSizeSlider ? 6 : 9' if re.search(r'property\s+bool\s+mediumSizeSlider\b', text) else 'thinSlider ? 4 : 9'
    text = _once(text, r'(^[ \t]*)implicitHeight:[ \t]*[^\n]*thinSlider[^\n]*\n(?=\1width:\s*slider\.availableWidth)',
                 lambda m: m[1] + 'implicitHeight: Math.max(18, Math.round(22 * root.scale)) // PARS_MOTION_CONTROL_GLASS_V8\n', 'slider track implicit height')
    # Match track width/height and border together so the handle or level cannot be accidentally changed.
    text = _once(text, r'(^[ \t]*)width:\s*slider\.availableWidth\s*\n\1height:\s*parent\.height\s*\n\1radius:\s*height\s*/\s*2\s*$',
                 lambda m: m[1] + 'width: slider.availableWidth\n' + m[1] + 'height: Math.max(1, Math.min(slider.availableHeight, Math.max(3, Math.round((' + size + ') * root.scale))))\n' + m[1] + 'radius: height / 2', 'slider track')
    # Use a soft translucent neutral track, adapted to the theme's light/dark
    # state. The fill still uses the user-selected highlight color.
    text = _once(text, r'(^[ \t]*)radius:\s*height\s*/\s*2\s*\n\1color:\s*root\.disabledBgColor\s*\n\1border\.color:[^\n]*',
                 lambda m: m[1] + 'radius: height / 2\n' + m[1] + 'color: root.isDarkTheme ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(0, 0, 0, 0.15)\n' + m[1] + 'border.color: Qt.rgba(1, 1, 1, 0.14)', 'slider track material')
    def fill(block):
        block = _line(block, 'width', 'Math.max(0, Math.min(parent.width, slider.position * Math.max(0, parent.width - handle.width) + handle.width / 2))', 'slider fill width')
        block = _line(block, 'height', 'parent.height', 'slider fill height')
        block = _once(block, r'^([ \t]*)color:\s*highlightColor\s*$', lambda m: m[0] + '\n' + m[1] + 'gradient: Gradient {\n' + m[1] + '    GradientStop { position: 0; color: Qt.lighter(highlightColor, 1.65) }\n' + m[1] + '    GradientStop { position: 1; color: highlightColor }\n' + m[1] + '}', 'slider fill sheen')
        return _once(block, r'^([ \t]*)anchors\.verticalCenter:\s*parent\.verticalCenter\s*$', lambda m:m[0] + '\n' + m[1] + 'anchors.left: slider.mirrored ? undefined : parent.left\n' + m[1] + 'anchors.right: slider.mirrored ? parent.right : undefined', 'slider RTL')
    text = _object(text, 'Rectangle', 'levelIndicator', fill)
    # handle: Rectangle differs from standalone Rectangle, use a strict prefix.
    def handle(block):
        block = _binding(block, 'implicitWidth', 'implicitHeight', 'Math.max(14, Math.round(18 * root.scale))', 'slider handle width')
        block = _binding(block, 'implicitHeight', 'radius', 'implicitWidth', 'slider handle height')
        block = _line(block, 'radius', 'height / 2', 'slider handle radius')
        block = _line(block, 'color', 'slider.pressed ? "#dfe8ef" : "#f8fafc"', 'slider handle color')
        block = _line(block, 'border.color', 'Qt.rgba(0, 0, 0, 0.12)', 'slider handle rim')
        return block
    text = _object(text, 'handle: Rectangle', 'handle', handle)
    # The title/percentage labels are present in the supported current widget.
    # Earlier source variants without either label keep their own typography.
    for label in ('title', 'secondaryTitle'):
        if re.search(r'^\s*id:\s*' + label + r'[ \t]*$', text, re.M):
            text = _object(text, 'PlasmaComponents.Label', label, _contrast_label)
    return text


def _command(text):
    # The upstream timer used to assign a snapshot of the old alpha and break
    # the live binding after a command ran. Keep its actual command, timer,
    # success/error feedback and model untouched; restore a binding instead.
    return _once(text, r'^([ \t]*)cmdRunButton\.customBgColor\s*=\s*normalBgColor\s*;?[ \t]*$',
                 lambda m: m[1] + 'cmdRunButton.customBgColor = Qt.binding(function() { return cmdRunButton.parsGlassNormalColor; }); // PARS_MOTION_CONTROL_GLASS_V8', 'command status reset')


def _network(text):
    return _once(text, r'^([ \t]*)heading:\s*isLongButton\s*\?\s*(\(isWifi[^\n]+?\))\s*:\s*""[ \t]*$',
                 lambda m: m[1] + 'heading: (isLongButton || showTitle) ? ' + m[2] + ' : "" // ' + MARKER,
                 'network heading')


def _bluetooth(text):
    return _once(text, r'^([ \t]*)heading:\s*isLongButton\s*\?\s*("Bluetooth"|i18n\("Bluetooth"\))\s*:\s*""[ \t]*$',
                 lambda m: m[1] + 'heading: (isLongButton || showTitle) ? ' + m[2] + ' : "" // ' + MARKER,
                 'bluetooth heading')


def _media(text):
    # Keep native MPRIS controls, hit box, focus, enabled state and action.
    def button(block):
        if re.search(r'^\s*background\s*:', block, re.M):
            raise PatchError('Control Station glass: existing media button background.')
        return _once(block, r'^([ \t]*)id:\s*playPauseButton[ \t]*$', lambda m: m[0] + r'''
                // PARS_MOTION_CONTROL_GLASS_V8: round glass play/pause surface.
                background: Rectangle {
                    radius: Math.min(width, height) / 2
                    color: Qt.rgba(1, 1, 1, playPauseButton.down ? 0.26 : playPauseButton.hovered ? 0.18 : 0.10)
                    border.width: root.showBorders || playPauseButton.activeFocus ? 1 : 0
                    border.color: Qt.rgba(1, 1, 1, playPauseButton.activeFocus ? 0.86 : 0.40)
                    antialiasing: true
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 1
                        radius: Math.max(0, parent.radius - 1)
                        gradient: Gradient {
                            GradientStop { position: 0; color: Qt.rgba(1,1,1,0.28) }
                            GradientStop { position: 0.55; color: "transparent" }
                            GradientStop { position: 1; color: Qt.rgba(1,1,1,0.16) }
                        }
                    }
                }
''', 'media play/pause material')
    # Upstream has a trailing comment on the ToolButton opener.
    text = _once(text, r'^([ \t]*PlasmaComponents\.ToolButton\s*\{)[ \t]*//[^\n]*\n(?=[ \t]*id:\s*playPauseButton)', lambda m: m[1]+'\n', 'media play button opener') if re.search(r'PlasmaComponents\.ToolButton\s*\{[^\n]*//[^\n]*\n[ \t]*id:\s*playPauseButton',text) else text
    return _object(text, 'PlasmaComponents.ToolButton', 'playPauseButton', button)


TRANSFORMS = dict(zip(FILES, (_full, _card, _button, _icon, _slider, _command, _network, _bluetooth, _media)))


def check_layouts(ui, source):
    # Every layout loads from the same full representation and shared library.
    # Validate the actual installed dispatch table, without changing the user's
    # layout, geometry, widget order, or Custom model.
    match = re.search(r'\bproperty\s+var\s+layouts\s*:\s*\[([^\]]+)\]', source, re.S)
    if not match or tuple(re.findall(r'"([^"\n]+)"', match[1])) != LAYOUT_FILES:
        raise PatchError('Control Station glass: expected all five native layout paths.')
    if not re.search(r'\bsource\s*:\s*(?:fullRep\.)?layouts\s*\[\s*plasmoid\.configuration\.layout\s*\]', source):
        raise PatchError('Control Station glass: incompatible layout dispatch.')
    for name in LAYOUT_FILES:
        path = Path(ui) / name
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            raise PatchError('Control Station glass: missing or linked layout: ' + name)



def check_root(source):
    # All added bindings must refer to declared upstream root properties.
    required = ('scale','isDarkTheme','themeBgColor','enableTransparency','transparencyLevel','animations','showBorders')
    if not re.search(r'^\s*id:\s*root\s*$',source,re.M) or any(not re.search(r'\bproperty\s+\w+\s+'+name+r'\s*:',source) for name in required):
        raise PatchError('Control Station glass: incompatible source root properties.')


def transform(name, source):
    if name not in TRANSFORMS:
        raise PatchError('Unexpected Control Station source: ' + name)
    if MARKER_PREFIX in source or 'PARS_MOTION_PATCH' in source:
        raise PatchError('Unmanaged Control Station skin found; refusing to overwrite.')
    updated = TRANSFORMS[name](source)
    if MARKER not in updated or updated == source:
        raise PatchError('Control Station glass transformation did not complete: ' + name)
    return updated


# Compile the actual installed source and its staged counterpart, using the
# real Qt engine. No component is instantiated; no widget commands are invoked.
# The only deferred case is the same runtime-registered Plasma import error
# with identical dependency diagnostics on both trees (as in panel preflight).
PROBE = r'''
import sys, time
from pathlib import Path
from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QApplication
from PyQt6.QtQml import QQmlEngine, QQmlComponent
app = QApplication([])
assert app.platformName() == 'offscreen'
engine = QQmlEngine()
invalid = QQmlComponent(engine)
invalid.setData(b'import QtQuick\nItem { property real focus: 0 }', QUrl.fromLocalFile('/tmp/pars-glass-negative.qml'))
assert invalid.isError(), 'Compiler negative control failed'

def compile_file(path):
    obj = QQmlComponent(engine, QUrl.fromLocalFile(str(path)))
    deadline = time.monotonic() + 10
    while obj.isLoading() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.02)
    return obj.isReady(), obj.isError(), [(Path(e.url().toLocalFile()).name, e.description()) for e in obj.errors()]

expected = 'module "org.kde.plasma.plasmoid" is not installed'
for name in sys.argv[3:]:
    base = compile_file(Path(sys.argv[1]) / name)
    patched = compile_file(Path(sys.argv[2]) / name)
    if base[0] and patched[0]:
        print('Compiled:', name, flush=True); continue
    if (base[1] and patched[1] and base[2] == patched[2] and base[2]
        and any(d == expected for _, d in base[2])
        and all(d == expected or (d.startswith('Type ') and d.endswith(' unavailable')) for _, d in base[2])):
        print('Deferred identical Plasma-runtime import:', name, flush=True); continue
    print('Control Station preflight failed:', name, '\nBaseline:', base, '\nPatched:', patched, file=sys.stderr)
    sys.exit(1)
'''


def preflight(ui, desired):
    # Refuse links, special files and unbounded copies. Stage only the real local
    # package (including relative resources), not an assumed upstream version.
    ui = Path(ui)
    package = ui.parent.parent
    total = 0
    count = 0
    for p in package.rglob('*'):
        if p.is_symlink() or not (p.is_file() or p.is_dir()):
            raise PatchError('Control Station preflight refuses linked/special package files: ' + str(p))
        if p.is_file():
            total += p.stat().st_size; count += 1
        if total > 64 * 1024 * 1024 or count > 2500:
            raise PatchError('Control Station package exceeds safe staging limits.')
    with tempfile.TemporaryDirectory(prefix='pars-control-glass-') as directory:
        staged = Path(directory) / 'package'
        shutil.copytree(package, staged)
        target_ui = staged / ui.relative_to(package)
        for name, content in desired.items():
            (target_ui / name).write_bytes(content)
        env = os.environ.copy()
        env.update(QT_QPA_PLATFORM='offscreen', QML_DISABLE_DISK_CACHE='1')
        # Keep the offscreen Qt engine away from user configuration and caches.
        env.update(XDG_CONFIG_HOME=str(Path(directory)/'config'), XDG_CACHE_HOME=str(Path(directory)/'cache'))
        try:
            result = subprocess.run([sys.executable, '-c', PROBE, str(ui), str(target_ui), *FILES, *LAYOUT_FILES],
                                    env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=120, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise PatchError('Control Station Qt preflight could not finish: ' + str(e)) from e
        print(result.stdout or '', flush=True)
        if result.returncode:
            raise PatchError('Control Station real Qt/QML preflight failed. No live files changed.')
