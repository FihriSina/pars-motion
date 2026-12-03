// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick

Item {
    id: root
    property real progress: 0
    property color accent: "#00BFAE"
    property string style: "dock"
    readonly property bool ready: true

    function smooth(t) {
        var c=Math.max(0, Math.min(1, t))
        return c * c * (3 - 2 * c)
    }
    function sub(t, a, b) {
        if (b <= a) return t >= b ? 1 : 0
        return Math.max(0, Math.min(1, (t - a) / (b - a)))
    }
    function mix(a, b, t) { return a + (b - a) * t }

    Canvas {
        anchors.fill: parent
        antialiasing: true
        renderTarget: Canvas.FramebufferObject
        onPaint: {
            var ctx=getContext("2d")
            ctx.reset()
            var s=Math.min(width, height) / 64.0
            var p=Math.max(0, Math.min(1, root.progress))
            var q=root.smooth(p)
            var pulse=Math.sin(Math.PI * p)
            function line(x1, y1, x2, y2, op) {
                if (op <= 0.001) return
                ctx.save()
                ctx.globalAlpha=op
                ctx.beginPath()
                ctx.moveTo(x1*s, y1*s)
                ctx.lineTo(x2*s, y2*s)
                ctx.stroke()
                ctx.restore()
            }
            function frame(op, scale) {
                if (op <= 0.001) return
                ctx.save()
                ctx.translate(width/2, height/2)
                ctx.scale(scale, scale)
                ctx.translate(-32*s, -32*s)
                ctx.globalAlpha=op
                ctx.beginPath()
                var inset=11*s, len=10*s
                // top-left
                ctx.moveTo(inset+len, inset); ctx.lineTo(inset, inset); ctx.lineTo(inset, inset+len)
                // top-right
                ctx.moveTo(64*s-inset-len, inset); ctx.lineTo(64*s-inset, inset); ctx.lineTo(64*s-inset, inset+len)
                // bottom-left
                ctx.moveTo(inset, 64*s-inset-len); ctx.lineTo(inset, 64*s-inset); ctx.lineTo(inset+len, 64*s-inset)
                // bottom-right
                ctx.moveTo(64*s-inset-len, 64*s-inset); ctx.lineTo(64*s-inset, 64*s-inset); ctx.lineTo(64*s-inset, 64*s-inset-len)
                ctx.stroke()
                ctx.restore()
            }
            function block(x, y, w, h, op) {
                if (op <= 0.001) return
                ctx.save()
                ctx.globalAlpha=op
                ctx.fillRect(x*s, y*s, Math.max(1.2*s, w*s), Math.max(1.2*s, h*s))
                ctx.restore()
            }
            ctx.strokeStyle=root.accent
            ctx.fillStyle=root.accent
            ctx.lineCap="round"
            ctx.lineJoin="round"
            ctx.lineWidth=Math.max(1.7, 2.5*s)

            var a=[18,24,27,32], b=[27,32,18,40], u=[33,40,44,40]
            var aO=q, bO=q, uO=q
            var cursor=[43,30,5,12,0]
            var normalO=1-q, normalY=0, fgY=0, frameO=0, frameS=1
            var marks=[]

            switch (root.style) {
            case "trace": {
                var t=root.smooth(sub(p, .08, .4))
                var s2=root.smooth(sub(p, .4, .73))
                var h=root.smooth(sub(p, .67, 1))
                a=[18,24,root.mix(18,27,t), root.mix(24,32,t)]
                b=[27,32,root.mix(27,18,s2), root.mix(32,40,s2)]
                u=[33,40,root.mix(33,44,h),40]
                aO=root.smooth(sub(p,0,.14)); bO=root.smooth(sub(p,.38,.5)); uO=h
                normalO=1-root.smooth(sub(p,0,.26))
                cursor=[42.5, 34.2, 4.8, 6.4, h]
                break
            }
            case "dock": {
                var h2=root.smooth(sub(p,.08,.83))
                aO=q; bO=q; uO=0; normalO=1-q
                cursor=[root.mix(33, 39.5, h2), root.mix(38.25, 29.5, h2), root.mix(11,5,h2), root.mix(3.5,12,h2), root.smooth(sub(p,0,.18))]
                break
            }
            case "fold": {
                var k=6.5*pulse
                a=[18+k,24+k,27,32]
                b=[27,32,18+k,40-k]
                aO=root.smooth(sub(p,0,.12)); bO=root.smooth(sub(p,0,.12)); normalO=1-root.smooth(sub(p,0,.16))
                var h3=root.smooth(sub(p,.42,1)); u=[33,40,root.mix(33,44,h3),40]; uO=h3
                cursor=[42.5, 34.2, 4.8, 6.4, h3]
                break
            }
            case "relay": {
                var h4=root.smooth(sub(p,.64,1))
                normalO=1-q; aO=q; bO=q; uO=0; cursor=[43,30,5,12,h4]
                for (var n=0;n<3;++n) {
                    var t4=sub(p,.1+n*.11,.66+n*.1)
                    marks.push([root.mix(28,43,root.smooth(t4)), 32+n*2.5, Math.sin(Math.PI*t4)*.95])
                }
                break
            }
            case "roll": {
                normalO=1-root.smooth(sub(p,.1,.72)); normalY=-21*q; fgY=21*(1-q)
                aO=root.smooth(sub(p,.02,.6)); bO=aO; uO=aO
                cursor=[43,30,5,12,aO]
                break
            }
            case "focus": {
                frameO=root.smooth(sub(p,.16,.88)); frameS=1+.16*(1-q)
                normalO=1-q; aO=q; bO=q; uO=q; cursor=[43,30,5,12,q]
                break
            }
            default:
                cursor=[43,30,5,12,q]
            }

            ctx.save()
            if (normalO > 0.001) {
                ctx.translate(0, normalY*s)
                ctx.globalAlpha=normalO * .9
                ctx.beginPath(); ctx.moveTo(18*s,24*s); ctx.lineTo(27*s,32*s); ctx.lineTo(18*s,40*s); ctx.stroke()
                ctx.beginPath(); ctx.moveTo(33*s,40*s); ctx.lineTo(44*s,40*s); ctx.stroke()
            }
            ctx.restore()

            ctx.save(); ctx.translate(0, fgY*s)
            line(a[0], a[1], a[2], a[3], aO)
            line(b[0], b[1], b[2], b[3], bO)
            line(u[0], u[1], u[2], u[3], uO)
            block(cursor[0], cursor[1], cursor[2], cursor[3], cursor[4])
            for (var m=0;m<marks.length;++m) block(marks[m][0], marks[m][1], 3.1, 1.9, marks[m][2])
            ctx.restore()
            frame(frameO, frameS)
        }
        Connections {
            target: root
            function onProgressChanged() { parent.requestPaint() }
            function onAccentChanged() { parent.requestPaint() }
            function onStyleChanged() { parent.requestPaint() }
        }
    }
}
