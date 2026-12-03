// SPDX-License-Identifier: GPL-3.0-or-later
// Compare exact outputs with v0.1.44 geometry; this is not a Qt/GPU benchmark.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
function load(file,name,weightName){const q=fs.readFileSync(path.join(__dirname,'../pars_motion/qml',file),'utf8');const f=n=>q.match(new RegExp('^    function '+n+'\\([^\\n]*\\) \\{[\\s\\S]*?^    \\}','m'))[0];const c=vm.createContext({Math});vm.runInContext(f(weightName)+'\n'+f(name),c);return c[name]}
    function referenceWeight(d) {
        d=Math.abs(d)
        return d>=3 ? 0 : (1+Math.cos(Math.PI*d/3))/2
    }
    function referencePositions(items, waveFocusX, amount, left, right) {
        // Solve magnification and neighbour spacing without changing native geometry.
        // Uniform scaling and exact idle geometry, including wide clocks/widgets.
        var n=items.length, scales=[], centers=[], half=[]
        amount=Math.max(0,Math.min(1,amount))
        for (var pass=0;pass<14;++pass) {
            scales=[]; centers=[]; half=[]
            for (var i=0;i<n;++i) {
                var a=items[i]
                var distance=Math.max(0,Math.abs(a.cx-waveFocusX)-Math.max(0,(a.w-a.pitch)/2))
                var sc=1+.7*amount*referenceWeight(distance/a.pitch)
                scales.push(sc); half.push(a.w*(a.extra || 1)*sc/2)
                if (!i) centers.push(a.cx)
                else {
                    var b=items[i-1], natural=a.cx-b.cx
                    var needed=natural+Math.max(0,half[i]+half[i-1]+2-Math.max(natural,(a.w*(a.extra || 1)+b.w*(b.extra || 1))/2+2))
                    centers.push(centers[i-1]+needed)
                }
            }
            if (!n || centers[n-1]+half[n-1]-centers[0]+half[0]<=right-left+.001) break
            amount=pass>=11 ? 0 : amount*.75
        }
        if (!n || amount<=0) return items.map(function(a) {return {scale:1,cx:a.cx}})
        var k=0
        while (k+1<n && items[k+1].cx<waveFocusX) ++k
        var j=Math.min(n-1,k+1), f=j===k?0:Math.max(0,Math.min(1,(waveFocusX-items[k].cx)/Math.max(1,items[j].cx-items[k].cx)))
        var shift=(items[k].cx+(items[j].cx-items[k].cx)*f)-(centers[k]+(centers[j]-centers[k])*f)
        shift=Math.max(left+half[0]-centers[0],Math.min(right-half[n-1]-centers[n-1],shift))
        return items.map(function(a,i) {return {scale:scales[i],cx:centers[i]+shift}})
    }
    function referenceTaskWeight(distance) {
        var d = Math.abs(distance)
        return d >= 3 ? 0 : (1 + Math.cos(Math.PI * d / 3)) / 2
    }
    function referenceTaskPositions(items, focus, strength, left, right) {
        if (!items.length) return []
        var n = items.length, scales = [], centers = [], half = []
        var amount = Math.max(0, Math.min(1, strength))
        for (var pass = 0; pass < 13; ++pass) {
            scales = []; centers = []; half = []
            for (var i = 0; i < n; ++i) {
                var a = items[i]
                var sc = 1 + .7 * amount * referenceTaskWeight((a.cx-focus)/Math.max(1,a.pitch))
                scales.push(sc); half.push(a.w*a.extra*sc/2)
                if (i === 0) centers.push(a.cx)
                else {
                    var b = items[i-1], natural = a.cx-b.cx
                    var needed = natural + Math.max(0, half[i]+half[i-1]+2-Math.max(natural, (a.w*a.extra+b.w*b.extra)/2+2))
                    centers.push(centers[i-1]+needed)
                }
            }
            if (centers[n-1]+half[n-1]-centers[0]+half[0] <= right-left+.001) break
            if (pass === 11) amount = 0
            else amount *= .75
        }
        // Zero strength must never move an existing native icon.
        if (amount <= 0) return items.map(function(a) { return {scale:1,cx:a.cx} })
        var k = 0
        while (k+1 < n && items[k+1].cx < focus) ++k
        var j = Math.min(n-1,k+1), f = j === k ? 0 : Math.max(0,Math.min(1,(focus-items[k].cx)/Math.max(1,items[j].cx-items[k].cx)))
        var shift = (items[k].cx+(items[j].cx-items[k].cx)*f)-(centers[k]+(centers[j]-centers[k])*f)
        shift = Math.max(left+half[0]-centers[0], Math.min(right-half[n-1]-centers[n-1], shift))
        return items.map(function(a,i) { return {scale:scales[i],cx:centers[i]+shift} })
    }
const panel=load('ParsMotionPanelWave.qml','positions','weight'), task=load('ParsMotionState.qml','wavePositions','waveWeight');
let seed=1234567, rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/2**32), count=0;
for(let sample=0;sample<15000;sample++){
 let n=1+Math.floor(rand()*48),items=[],x=50;
 for(let i=0;i<n;i++){let w=15+rand()*75,pitch=15+rand()*60,extra=i%5===0?1.12:1;x+=w/2;items.push({cx:x,w,pitch,extra});x+=w/2+rand()*20}
 let focus=rand()*x,amount=sample%10===0?0:rand(),right=x+(rand()-.5)*120;
 for(let [previous,current] of [[referencePositions,panel],[referenceTaskPositions,task]]){
  assert.equal(JSON.stringify(previous(items,focus,amount,0,right)),JSON.stringify(current(items,focus,amount,0,right)));count++
 }
}
console.log(`${count}/${count} exact geometry comparisons passed (v0.1.44 vs current).`);
