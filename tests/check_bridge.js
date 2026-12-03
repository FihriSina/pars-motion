// Exercise the exact QML path-coordinate function against varied native
// offsets, scales, top/bottom panels and smaller painted icon sizes.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const qml=fs.readFileSync(path.join(__dirname,'../pars_motion/qml/ParsMotionBridge.qml'),'utf8');
const body=qml.match(/function corners\(\) \{[\s\S]*?\n    \}/)[0];
const ctx={Math};vm.createContext(ctx);vm.runInContext(body,ctx);
let n=0;const near=(a,b)=>Math.abs(a-b)<1e-8;
for(const atTop of [false,true])for(const zoom of [1,1.1,1.35,1.7])for(const shift of [-60,-25,0,25,60])for(const width of [24,36,48,64])for(const painted of [.55,.78,1]){
    const height=width, gap=2, markerHeight=3, markWidth=Math.min(width*.58,12);
    const amount=Math.max((zoom-1)/.7,Math.min(.8,Math.abs(shift)/(width*.65)));
    const lift=8*amount, iconH=height*painted;
    const anchorMid=width/2-shift/zoom, anchorHalf=markWidth/(2*zoom);
    const anchorEdge=atTop?(markerHeight-gap)/zoom:height+(gap-markerHeight)/zoom;
    const iconMid=width/2, iconHalf=width*painted*.48;
    const sign=atTop?-1:1, overlap=Math.max(1.5,iconH*.12);
    const visibleEdge=height/2+sign*(iconH/2-lift);
    const iconEdge=visibleEdge-sign*overlap;
    const x=Math.floor(Math.min(iconMid-iconHalf,anchorMid-anchorHalf))-1;
    const y=Math.floor(Math.min(iconEdge,anchorEdge))-1;
    const canvasWidth=Math.ceil(Math.max(iconMid+iconHalf,anchorMid+anchorHalf))-x+1;
    const canvasHeight=Math.ceil(Math.max(iconEdge,anchorEdge))-y+1;
    Object.assign(ctx,{anchorMid,anchorHalf,anchorEdge,iconMid,iconHalf,iconEdge,x,y});
    const p=ctx.corners();
    assert(p.every(a=>a[0]>=0&&a[1]>=0&&a[0]<canvasWidth&&a[1]<canvasHeight));n++;
    assert(near((p[2][0]+x-width/2)*zoom+shift,markWidth/2));n++;
    assert(near((p[3][0]+x-width/2)*zoom+shift,-markWidth/2));n++;
    assert(near((p[0][1]+y-visibleEdge)*sign,-overlap));n++;
    assert(near(p[1][0]-p[0][0],2*iconHalf));n++;
}
console.log(`${n}/${n} shared QML bridge coordinate checks passed (geometry, not GPU rendering).`);
