#!/usr/bin/env python3
"""Optional Node regression simulation of generated KWin JS (not a live desktop test)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pars_motion.window_layout import WindowLayoutManager

node = shutil.which('node')
if not node:
    raise SystemExit('Node.js is required for this optional simulation.')
base = dict(app='app.zen_browser.zen', desktopFile='app.zen_browser.zen',
            role='', resourceName='', output='eDP-1', outputIndex=0,
            desktop=1, desktopId='one', y=0, width=835, height=939,
            minimized=False, fullScreen=False, onAllDesktops=False)
base['class'] = base['app']
targets = [dict(base, title='First', x=0, instance_index=0, class_instance_index=0),
           dict(base, title='Second', x=835, desktop=2, desktopId='two', instance_index=1, class_instance_index=1)]
snapshot = dict(windows=targets, screens=[dict(name='eDP-1', index=0, x=0, y=0, width=1670, height=940)], _login_restore=True)
script = WindowLayoutManager._apply_script(snapshot, 'test')
js = r'''
const assert = require('node:assert/strict'), vm = require('node:vm');
const source = SOURCE;
function scenario(titles, body) {
    let now=0, tick, output=[], stops=0;
    const screen={name:'eDP-1',geometry:{x:0,y:0,width:1920,height:1080}};
    const one={id:'one'},two={id:'two'};
    function make(title, n) {
        let rect={x:300,y:200,width:500,height:400}, writes=0;
        return {internalId:'00000000-0000-0000-0000-'+String(n).padStart(12,'0'),
            caption:title,desktopFileName:'app.zen_browser.zen',resourceClass:'app.zen_browser.zen',
            normalWindow:true,wantsInput:true,desktops:[one],output:screen,
            get frameGeometry(){return rect},set frameGeometry(v){writes++;rect=v},get writes(){return writes}};
    }
    const wins=titles.map((t,i)=>make(t,i+1));
    const workspace={stackingOrder:wins,desktops:[one,two],screens:[screen],
        sendClientToScreen(){throw Error('same output should not be changed')},
        clientArea(){return screen.geometry}};
    const sandbox={workspace,KWin:{MaximizeArea:1},Date:{now:()=>now},
        print:message=>output.push(JSON.parse(message.split('test:')[1])),
        QTimer:function(){this.timeout={connect:f=>tick=f};this.start=()=>{};this.stop=()=>{stops++}}};
    vm.runInNewContext(source,sandbox);
    body({wins,make,one,two,output,advance(ms){now+=ms;tick&&tick()},stops:()=>stops});
}
scenario(['Second','First'], ({wins,two,one,output})=>{
    assert.equal(output.length,1);assert.equal(output[0].applied.length,2);
    assert.equal(wins[0].desktops[0],two);assert.equal(wins[1].desktops[0],one);
    assert.equal(wins[0].frameGeometry.x,960);assert.equal(wins[0].frameGeometry.width,960);
    assert.equal(wins[1].frameGeometry.x,0);assert.equal(wins[0].writes,1);assert.equal(wins[1].writes,1);
});
scenario(['First'],({wins,make,output,advance,two})=>{
    assert.equal(wins[0].writes,1);assert.equal(output.length,0);
    wins[0].frameGeometry={x:123,y:234,width:800,height:700}; // user moves it
    advance(100);assert.equal(wins[0].writes,2);assert.equal(wins[0].frameGeometry.x,123);
    wins.push(make('Second',2));advance(100);assert.equal(wins[1].desktops[0],two);
    assert.equal(wins[1].writes,1);assert.equal(wins[0].writes,2);assert.equal(output[0].applied.length,2);
});
scenario(['Untitled'],({wins,output,advance})=>{
    assert.equal(wins[0].writes,0);advance(1201);assert.equal(output.length,1);
    assert.equal(output[0].missing.length,2);assert.equal(wins[0].writes,0);
});
scenario(['Second'],({wins,output,advance})=>{
    assert.equal(wins[0].frameGeometry.x,960);advance(1201);
    assert.equal(output[0].applied.length,1);assert.equal(output[0].missing.length,1);assert.equal(wins[0].writes,1);
});
console.log('4 KWin JS simulations passed: scaling, reversed order, late window, no repeated placement, ambiguous/missing window.');
'''.replace('SOURCE',json.dumps(script))
subprocess.run([node,'-e',js],check=True)
