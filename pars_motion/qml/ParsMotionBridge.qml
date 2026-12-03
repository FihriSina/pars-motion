// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick

// Visual-only shadow, in the moving replica's coordinates. The base is in
// native panel coordinates mapped back through the replica's scale; the tip
// deliberately overlaps the painted icon, so transparent margins do not
// leave a gap. No marker or hit target is drawn here.
Canvas {
    id: bridge
    property real anchorMid: 0
    property real anchorEdge: 0
    property real anchorHalf: 0
    property real iconMid: 0
    property real iconEdge: 0
    property real iconHalf: 0
    property real amount: 0
    property bool atTop: false
    property bool drawEnabled: false
    readonly property bool openBridge: atTop ? iconEdge>anchorEdge+.2 : iconEdge<anchorEdge-.2
    x: Math.floor(Math.min(iconMid-iconHalf,anchorMid-anchorHalf))-1
    y: Math.floor(Math.min(iconEdge,anchorEdge))-1
    width: Math.max(2,Math.ceil(Math.max(iconMid+iconHalf,anchorMid+anchorHalf))-x+1)
    height: Math.max(2,Math.ceil(Math.max(iconEdge,anchorEdge))-y+1)
    visible: drawEnabled && amount>.01 && anchorHalf>0 && iconHalf>0 && openBridge
    opacity: Math.min(1,Math.max(0,amount)*1.45)
    antialiasing: true
    function corners() {
        return [[iconMid-iconHalf-x,iconEdge-y],[iconMid+iconHalf-x,iconEdge-y],
                [anchorMid+anchorHalf-x,anchorEdge-y],[anchorMid-anchorHalf-x,anchorEdge-y]]
    }
    onPaint: {
        var ctx=getContext("2d")
        if (!ctx) return
        ctx.clearRect(0,0,width,height)
        if (!visible) return
        var p=corners()
        ctx.beginPath();ctx.moveTo(p[0][0],p[0][1])
        for (var i=1;i<p.length;++i) ctx.lineTo(p[i][0],p[i][1])
        ctx.closePath()
        // Keep the tip visible all the way to the icon, including on dark
        // themes. The icon itself is painted over the overlapping tip.
        var gradient=ctx.createLinearGradient(0,anchorEdge-y,0,iconEdge-y)
        gradient.addColorStop(0,Qt.rgba(0,0,0,.64))
        gradient.addColorStop(1,Qt.rgba(0,0,0,.46))
        ctx.fillStyle=gradient;ctx.fill()
    }
    onAvailableChanged: if (available && visible) requestPaint()
    onWidthChanged: if (visible) requestPaint()
    onHeightChanged: if (visible) requestPaint()
    onXChanged: if (visible) requestPaint()
    onYChanged: if (visible) requestPaint()
    onAnchorMidChanged: if (visible) requestPaint()
    onAnchorHalfChanged: if (visible) requestPaint()
    onAnchorEdgeChanged: if (visible) requestPaint()
    onIconMidChanged: if (visible) requestPaint()
    onIconHalfChanged: if (visible) requestPaint()
    onIconEdgeChanged: if (visible) requestPaint()
    onVisibleChanged: if (visible) requestPaint()
}
