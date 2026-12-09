"""Read-only geometry diagnostics for the Aurorae reveal backend."""
from __future__ import annotations
import json
import uuid

from .window_layout import WindowLayoutManager


def probe_script(token: str) -> str:
    return r'''var token = __TOKEN__;
function rect(g) {
    return g ? {x:g.x,y:g.y,width:g.width,height:g.height} : null;
}
function edges(g, a) {
    if (!g || !a || g.width <= 0 || g.height <= 0 || a.width <= 0 || a.height <= 0) return [];
    // A geometric contact is diagnostic only, never permission to resize.
    var tol = 1;
    if (g.x < a.x-tol || g.y < a.y-tol || g.x+g.width > a.x+a.width+tol || g.y+g.height > a.y+a.height+tol) return [];
    var out = [];
    if (Math.abs(g.x-a.x)<=tol) out.push("left");
    if (Math.abs(g.y-a.y)<=tol) out.push("top");
    if (Math.abs(g.x+g.width-a.x-a.width)<=tol) out.push("right");
    if (Math.abs(g.y+g.height-a.y-a.height)<=tol) out.push("bottom");
    return out;
}
var rows = [];
var wins = workspace.stackingOrder;
for (var i = 0; i < wins.length; ++i) {
    var w = wins[i];
    if (!w || w.deleted || !w.normalWindow || w.specialWindow || w.transient || w.modal) continue;
    var app = String(w.desktopFileName || w.resourceClass || "");
    if (!app) continue;
    var g = w.frameGeometry, c = w.clientGeometry, tile = w.tile;
    var a = w.output ? w.output.geometry : null;
    var work = null;
    try { work = workspace.clientArea(KWin.MaximizeArea, w); } catch (e) {}
    var rel = tile ? tile.relativeGeometry : null;
    var pad = tile ? Number(tile.padding) : null;
    var anchored = [];
    // Use exact normalized tile edges, not the pixel tolerance used above.
    if (tile && pad === 0 && rel) {
        if (Math.abs(rel.x)<1e-6) anchored.push("left");
        if (Math.abs(rel.y)<1e-6) anchored.push("top");
        if (Math.abs(rel.x+rel.width-1)<1e-6) anchored.push("right");
        if (Math.abs(rel.y+rel.height-1)<1e-6) anchored.push("bottom");
    }
    rows.push({app:app,frame:rect(g),client:rect(c),output:rect(a),work_area:rect(work),
        screen_contact:edges(g,a),work_area_contact:edges(g,work),
        tiled:!!tile,tile_padding:pad,tile_relative:rect(rel),tile_anchors:anchored,
        maximize_mode:Number(w.maximizeMode),top_border:g && c ? Math.round(c.y-g.y) : null});
}
print("PARS_REVEAL_INSPECT:" + token + ":" + JSON.stringify(rows));
'''.replace('__TOKEN__',json.dumps(token))


def inspect_windows(manager=None):
    token=uuid.uuid4().hex
    manager=manager or WindowLayoutManager()
    return {"read_only":True,"windows":json.loads(manager._run_kwin_script(probe_script(token),"PARS_REVEAL_INSPECT:"+token+":"))}
