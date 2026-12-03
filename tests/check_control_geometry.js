// Compare actual QML equations against the approved HTML Icon Lab and Python.
// This is geometry validation, not Qt rendering or a performance benchmark.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.join(__dirname,'..');
const qml=fs.readFileSync(path.join(root,'pars_motion/qml/ParsMotionControl.qml'),'utf8');
const html=fs.readFileSync(path.join(root,'tests/control-station-icon-lab.html'),'utf8');
const q=vm.createContext({Math});
vm.runInContext(qml.split('// BEGIN CONTROL GEOMETRY')[1].split('// END CONTROL GEOMETRY')[0].replace(/^.*?\n/,''),q);
const h=vm.createContext({Math});
const start=html.indexOf('const clamp=x=>');const end=html.indexOf('let speed=',start);
vm.runInContext(html.slice(start,end)+html.slice(html.indexOf('function geometry('),html.indexOf('function renderIcon(')),h);
let count=0;const styles=['magnet','cascade','orbit','fold','aperture','signal','reference'];
const keys=['x','y','tilt','width','height','scale','trace','lead','tick','dir','t'];
for(const style of styles)for(let i=0;i<2;i++)for(let j=0;j<=1000;j++){
    const p=j/1000,a=q.geometry(style,p,i),b=h.geometry(style,p,i);
    for(const key of keys)assert.ok(Math.abs(a[key]-b[key])<1e-9,`${style}/${i}/${p}/${key}: ${a[key]} != ${b[key]}`);
    count++;
}
// Compare QML geometry with the Python app preview at the same phases.
const cp=require('node:child_process');
const result=cp.spawnSync(process.env.PARS_TEST_PYTHON||'python3',['-c',`import json;from pars_motion.control_math import geometry,DURATIONS;print(json.dumps([geometry(s,p/1000,i) for s in DURATIONS for i in range(2) for p in range(1001)]))`],{cwd:root,encoding:'utf8',maxBuffer:16*1024*1024});
assert.equal(result.status,0,result.stderr);
const python=JSON.parse(result.stdout);let n=0;
for(const style of styles)for(let i=0;i<2;i++)for(let j=0;j<=1000;j++){
    const a=q.geometry(style,j/1000,i),b=python[n++];
    for(const key of Object.keys(a))assert.ok(Math.abs(a[key]-b[key])<1e-9,`${style}/${i}/${j}/${key} mismatch`);
}
console.log(`Control geometry: ${count} HTML/QML samples and ${n} QML/Python samples matched.`);
