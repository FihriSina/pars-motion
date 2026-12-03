// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick

Item {
    id: root
    property real progress: 0
    property color accent: "#00BFAE"
    property string motionStyle: "dock"
    readonly property bool ready: width > 0 && height > 0
    function smooth(t) { var c=Math.max(0,Math.min(1,t)); return c*c*(3-2*c) }
    function sub(t,a,b) { return Math.max(0,Math.min(1,(t-a)/(b-a))) }
    function mix(a,b,t) { return a+(b-a)*t }
    // One geometry binding, fixed scene-graph primitives, no Canvas or timers.
    function geometry(style,p) {
        p=Math.max(0,Math.min(1,p)); var q=smooth(p), pulse=Math.sin(Math.PI*p)
        var a=[18,24,27,32,q], b=[27,32,18,40,q], u=[33,40,44,40,q]
        var c=[43,30,5,12,0], normalO=1-q, normalY=0, fgY=0, frameO=0, frameS=1, marks=[[28,32,0],[28,34.5,0],[28,37,0]]
        if(style==="trace") {
            var t=smooth(sub(p,.08,.4)), s=smooth(sub(p,.4,.73)), h=smooth(sub(p,.67,1))
            a=[18,24,mix(18,27,t),mix(24,32,t),smooth(sub(p,0,.14))]
            b=[27,32,mix(27,18,s),mix(32,40,s),smooth(sub(p,.38,.5))]
            u=[33,40,mix(33,44,h),40,h]; normalO=1-smooth(sub(p,0,.26))
        } else if(style==="dock") {
            var d=sub(p,.08,.83); d=1-Math.pow(1-d,3)
            var w=mix(11,5,d), ht=mix(3.5,12,d)
            c=[mix(38.5,44.5,d)-w/2,mix(40,35.5,d)-ht/2,w,ht,smooth(sub(p,0,.18))];u[4]=0
        } else if(style==="fold") {
            var k=6.5*pulse, h2=smooth(sub(p,.42,1))
            a=[18+k,24+k,27,32,smooth(sub(p,0,.12))];b=[27,32,18+k,40-k,a[4]]
            u=[33,40,mix(33,44,h2),40,h2];normalO=1-smooth(sub(p,0,.16))
        } else if(style==="relay") {
            u[4]=0;c[4]=smooth(sub(p,.64,1))
            for(var n=0;n<3;n++){var x=sub(p,.1+n*.11,.66+n*.1);marks[n]=[mix(28,43,smooth(x)),32+n*2.5,Math.sin(Math.PI*x)*.95]}
        } else if(style==="roll") {
            normalO=1-smooth(sub(p,.1,.72));normalY=-21*q;fgY=21*(1-q);a[4]=b[4]=u[4]=smooth(sub(p,.02,.6))
        } else if(style==="focus") {frameO=smooth(sub(p,.16,.88));frameS=1+.16*(1-q)}
        return {lines:[a,b,u],cursor:c,normalO:normalO,normalY:normalY,fgY:fgY,frameO:frameO,frameS:frameS,marks:marks}
    }
    readonly property var g: geometry(motionStyle,progress)
    component Stroke: Rectangle {
        property var segment: [0,0,0,0,0]
        property real thickness: 3.5
        width: Math.sqrt(Math.pow(segment[2]-segment[0],2)+Math.pow(segment[3]-segment[1],2))+thickness
        height: thickness; radius: height/2; antialiasing: true
        x: (segment[0]+segment[2]-width)/2; y: (segment[1]+segment[3]-height)/2
        rotation: Math.atan2(segment[3]-segment[1],segment[2]-segment[0])*180/Math.PI
        opacity: segment[4]; visible: opacity > .001
    }
    Item {
        width:64;height:64;anchors.centerIn:parent;scale:Math.min(root.width,root.height)/64
        Rectangle {x:7;y:11;width:50;height:42;radius:7;color:"#17232d";border.width:1.7;border.color:"#52626e";antialiasing:true}
        Rectangle {x:11;y:15;width:42;height:34;radius:4;color:"#101a23";antialiasing:true}
        Item {
            x:11;y:15;width:42;height:34;clip:true
            Item {
                x:-11;y:-15+root.g.normalY;opacity:root.g.normalO
                Stroke {segment:[18,24,27,32,1];color:"#c6d3dd"}
                Stroke {segment:[27,32,18,40,1];color:"#c6d3dd"}
                Stroke {segment:[33,40,44,40,1];color:"#c6d3dd"}
            }
            Item {
                x:-11;y:-15+root.g.fgY
                Repeater {model:3;delegate: Stroke {required property int index;segment:root.g.lines[index];color:root.accent}}
                Rectangle {x:root.g.cursor[0];y:root.g.cursor[1];width:root.g.cursor[2];height:root.g.cursor[3];opacity:root.g.cursor[4];visible:opacity>.001;radius:1.4;color:root.accent;antialiasing:true}
                Repeater {model:3;delegate: Rectangle {required property int index; x:root.g.marks[index][0];y:root.g.marks[index][1];width:3.1;height:1.9;radius:.8;color:root.accent;opacity:root.g.marks[index][2];visible:opacity>.001;antialiasing:true}}
            }
            Item {
                x:-11;y:-15;width:64;height:64;scale:root.g.frameS;opacity:root.g.frameO;visible:opacity>.001
                Stroke {segment:[14,28,14,20,1];thickness:1.8;color:root.accent}
                Stroke {segment:[14,20,22,20,1];thickness:1.8;color:root.accent}
                Stroke {segment:[50,36,50,44,1];thickness:1.8;color:root.accent}
                Stroke {segment:[50,44,42,44,1];thickness:1.8;color:root.accent}
            }
        }
    }
}
