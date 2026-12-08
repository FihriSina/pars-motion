"""Build static GRUB V9 assets for two native resolutions.
Optional developer tool (Pillow, NumPy); no runtime dependency or host changes.
"""
from pathlib import Path
import base64
import hashlib
import json
import math
import re
import sys
import subprocess
import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'pars_motion/grub_preview'
P = json.loads((BASE / 'profiles.json').read_text())
P['oled-black'].update(name='Graphite Black', desc='Antrasit, grafit ve yumuşak mavi vurgu',
    bg=['#252c36','#202b39','#111820'], glows=[['#405367',.13,.11,.42,.36],['#31455a',.91,.85,.48,.30]],
    waves=['#293948','#1b2633'], ink='#f1f5fa', muted='#becbd8', card='#222d3a', card_alpha=90,
    border='#728398', selection='#344b60', sel_border='#83badb', row='#2c3949', row_alpha=25)
# Lower material opacity and highlights; keep the distinct palettes.
P['ice-glass'].update(card_alpha=144, row_alpha=38, selection='#99c9ee', sel_border='#f3faff')
P['azure-modern'].update(card_alpha=135, row_alpha=50, selection='#205dbe', sel_border='#a1d8fa', terminal_bg='#071a32', terminal_ink='#ffffff')
P['pars-glass'].update(card_alpha=146, row_alpha=44, selection='#146b7c', sel_border='#89dce3')
(BASE/'profiles.json').write_text(json.dumps(P,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

# A resolution is an explicit preview target, not a change to GRUB_GFXMODE.
MODES = {
    'standard': dict(folder='themes', gfx_modes='1024x768,800x600,640x480,auto', width=1024, height=768,
        panel_width=68, center=16, azure=16, menu_height=30, menu_edge=14, row_edge=8,
        item_height=28, spacing=23, pad=6, icon=18, icon_gap=8, scrollbar=12,
        scroll_gap=5, menu_font=16, title_font=32, caption_font=15,
        title_height=48, caption_height=24, line=.9, terminal_font=16),
    'fullhd': dict(folder='themes_hd', gfx_modes='1920x1080,1680x1050,1600x900,1536x864,1366x768,1280x800,1280x720,1024x768,800x600,640x480,auto', width=1920, height=1080,
        panel_width=60, center=20, azure=20, menu_height=26, menu_edge=18, row_edge=10,
        item_height=36, spacing=26, pad=6, icon=24, icon_gap=10, scrollbar=14,
        scroll_gap=6, menu_font=26, title_font=44, caption_font=20,
        title_height=60, caption_height=30, line=1.0, terminal_font=20),
}
(BASE/'resolutions.json').write_text(json.dumps(MODES,indent=2)+'\n')

def rgb(s): return np.array(ImageColor.getrgb(s),dtype=np.float32)
def mix(a,c,t): return a*(1-t[...,None])+rgb(c)*t[...,None]

def backdrop(p,w,h,slug):
    x,y=np.meshgrid(np.linspace(0,1,w,dtype=np.float32),np.linspace(0,1,h,dtype=np.float32))
    if 'wallpaper' in p:
        img=ImageOps.fit(Image.open(ROOT/'wallpapers'/p['wallpaper']).convert('RGB'),(w,h),method=Image.Resampling.LANCZOS)
        a=np.asarray(img,dtype=np.float32)
        # Pre-bake the quiet contrast mask. No GPU blur or live image work at boot.
        mask=np.clip(p['wallpaper_shade'] + .23*np.exp(-((y-.45)/.34)**2) + .12*np.exp(-((y-.83)/.12)**2),0,.72)
        a=mix(a,p['bg'][2],mask)
        return Image.fromarray(np.clip(a,0,255).astype('uint8'),'RGB')
    t=np.clip(.65*y+.35*x,0,1)
    a=rgb(p['bg'][0])*(1-t[...,None])+rgb(p['bg'][2])*t[...,None]
    a=mix(a,p['bg'][1],.38*np.exp(-((x-.50)**2+(y-.53)**2)/.23))
    for c,cx,cy,s,alpha in p['glows']:
        a=mix(a,c,alpha*np.exp(-((x-cx)**2+(y-cy)**2)/(2*s*s)))
    for i,c in enumerate(p['waves']):
        # Broad native-resolution arcs, with subtle (not neon) edge accents.
        line=(.48+i*.20-.40*x+.12*np.sin(4.5*x+i*.9)) if slug=='azure-modern' else (.70+i*.15-.30*x+.12*np.sin(4.8*x+i*.9))
        d=y-line
        mask=1/(1+np.exp(np.clip(-d*115,-50,50)))
        a=mix(a,c,mask*(.22 if slug=='oled-black' else .31))
        a=mix(a,p['sel_border'],np.exp(-(d/.0038)**2)*(.045 if slug=='oled-black' else .11))
    # Small deterministic ordered noise prevents obvious 8-bit gradient banding.
    bayer=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]],np.float32)/16-.5
    dither=np.tile(bayer,((h+3)//4,(w+3)//4))[:h,:w]
    return Image.fromarray(np.clip(np.round(a+dither[...,None]),0,255).astype('uint8'),'RGB')

def box(size,radius,fill,alpha,border,border_alpha,line,gloss=0):
    w,h=size;k=4; W,H=w*k,h*k
    mask=Image.new('L',(W,H));ImageDraw.Draw(mask).rounded_rectangle((0,0,W-1,H-1),radius*k,fill=255)
    a=np.zeros((H,W,4),dtype=np.uint8);c=rgb(fill)
    light=np.linspace(gloss,0,H,dtype=np.float32)[:,None,None]/255
    a[:,:,:3]=np.clip(c+(255-c)*light,0,255).astype('uint8')
    im=Image.fromarray(a,'RGBA');im.putalpha(mask.point(lambda n:n*alpha//255))
    stroke=Image.new('RGBA',(W,H));ImageDraw.Draw(stroke).rounded_rectangle((0,0,W-1,H-1),radius*k,outline=(*ImageColor.getrgb(border),border_alpha),width=max(1,round(k*line)))
    return Image.alpha_composite(im,stroke).resize(size,Image.Resampling.LANCZOS)

def slices(folder,name,im,r):
    w,h=im.size; xs=[0,r,w-r,w];ys=[0,r,h-r,h]
    for i,row in enumerate((('nw','n','ne'),('w','c','e'),('sw','s','se'))):
        for j,key in enumerate(row):
            im.crop((xs[j],ys[i],xs[j+1],ys[i+1])).save(folder/f'{name}_{key}.png',optimize=True)
    im.save(folder/f'{name}_preview.png',optimize=True)


def terminal_box(folder, profile):
    """Theme-matched translucent frame for GRUB's c/e terminal views."""
    fill=profile.get('terminal_bg',profile['card'])
    border=profile.get('terminal_border',profile['border'])
    texture=box((144,144),24,fill,232,border,238,2.2,8)
    slices(folder,'terminal',texture,24)

def icons(folder, ink, size):
    """Create distinct, theme-contrast-aware GRUB icons with supersampling."""
    folder.mkdir(exist_ok=True)
    scale = 8
    side = size * scale
    primary = (*ImageColor.getrgb(ink), 255)
    stroke = max(3, round(side * 4.0 / 64))

    def point(x, y):
        return round(x * side / 64), round(y * side / 64)

    def points(values):
        return [point(x, y) for x, y in values]

    def line(draw, values, width=4):
        draw.line(points(values), fill=255, width=max(2, round(width * side / 64)), joint='curve')

    def base_mask():
        return Image.new('L', (side, side), 0)

    def colored(mask):
        image = Image.new('RGBA', (side, side), (*primary[:3], 0))
        image.putalpha(mask)
        return image.resize((size, size), Image.Resampling.LANCZOS)

    def pardus():
        mask = base_mask(); d = ImageDraw.Draw(mask)
        d.polygon(points([(9,22),(8,7),(22,14),(32,10),(42,14),(56,7),(55,22),(60,31),(57,43),(49,53),(32,60),(15,53),(7,43),(4,31)]), fill=255)
        # Negative eyes and muzzle retain contrast against both light and dark themes.
        d.ellipse((*point(18,28), *point(28,34)), fill=0)
        d.ellipse((*point(36,28), *point(46,34)), fill=0)
        d.polygon(points([(28,38),(36,38),(32,43)]), fill=0)
        line(d, [(32,43),(32,48),(27,51)], 2.5)
        line(d, [(32,48),(37,51)], 2.5)
        return colored(mask)

    def linux():
        mask = base_mask(); d = ImageDraw.Draw(mask)
        d.ellipse((*point(15,17), *point(49,61)), fill=255)
        d.ellipse((*point(20,6), *point(44,34)), fill=255)
        d.polygon(points([(15,24),(7,31),(12,49),(23,45)]), fill=255)
        d.polygon(points([(49,24),(57,31),(52,49),(41,45)]), fill=255)
        d.ellipse((*point(22,29), *point(42,54)), fill=0)
        d.ellipse((*point(24,17), *point(29,22)), fill=0)
        d.ellipse((*point(35,17), *point(40,22)), fill=0)
        d.polygon(points([(29,24),(35,24),(32,29)]), fill=0)
        return colored(mask)

    def gnu():
        mask = base_mask(); d = ImageDraw.Draw(mask)
        # A compact horned head silhouette, distinct from the Linux penguin.
        d.polygon(points([(19,19),(25,15),(39,15),(45,19),(49,31),(46,46),(39,55),(25,55),(18,46),(15,31)]), fill=255)
        line(d, [(20,22),(13,17),(10,8),(16,7),(22,15)], 5)
        line(d, [(44,22),(51,17),(54,8),(48,7),(42,15)], 5)
        d.ellipse((*point(22,29), *point(27,33)), fill=0)
        d.ellipse((*point(37,29), *point(42,33)), fill=0)
        d.polygon(points([(28,41),(36,41),(32,46)]), fill=0)
        return colored(mask)

    def debian():
        mask = base_mask(); d = ImageDraw.Draw(mask)
        spiral=[]
        for i in range(260):
            t=i/259*math.pi*4.6
            r=2.5+22.0*i/259
            spiral.append(point(32+math.cos(t)*r,32+math.sin(t)*r))
        d.line(spiral, fill=255, width=max(3, round(side*4.8/64)), joint='curve')
        return colored(mask)

    def monitor():
        mask=base_mask();d=ImageDraw.Draw(mask)
        d.rounded_rectangle((*point(7,9),*point(57,45)),radius=round(side*4/64),outline=255,width=stroke)
        line(d,[(32,45),(32,54)],5);line(d,[(20,56),(44,56)],5)
        return colored(mask)

    def windows():
        mask=base_mask();d=ImageDraw.Draw(mask)
        for x,y in ((8,9),(34,9),(8,35),(34,35)):
            d.rounded_rectangle((*point(x,y),*point(x+22,y+20)),radius=round(side*1.5/64),fill=255)
        return colored(mask)

    def chip():
        mask=base_mask();d=ImageDraw.Draw(mask)
        d.rounded_rectangle((*point(17,17),*point(47,47)),radius=round(side*3/64),outline=255,width=stroke)
        d.rounded_rectangle((*point(25,25),*point(39,39)),radius=round(side*1.5/64),outline=255,width=stroke)
        for n in (22,32,42):
            line(d,[(n,6),(n,17)],4);line(d,[(n,47),(n,58)],4)
            line(d,[(6,n),(17,n)],4);line(d,[(47,n),(58,n)],4)
        return colored(mask)

    def advanced():
        mask=base_mask();d=ImageDraw.Draw(mask)
        for y,x in ((17,22),(32,43),(47,27)):
            line(d,[(8,y),(56,y)],4)
            d.ellipse((*point(x-5,y-5),*point(x+5,y+5)),fill=255)
        return colored(mask)

    def recovery():
        mask=base_mask();d=ImageDraw.Draw(mask)
        d.polygon(points([(32,5),(53,13),(51,34),(43,49),(32,59),(21,49),(13,34),(11,13)]),outline=255,fill=0)
        line(d,[(32,19),(32,43)],5);line(d,[(21,31),(43,31)],5)
        return colored(mask)

    renderers = {
        'pardus': pardus, 'linux': linux, 'gnu-linux': linux, 'gnu': gnu,
        'debian': debian, 'os': monitor, 'windows': windows,
        'uefi-firmware': chip, 'firmware': chip,
        'advanced': advanced, 'recovery': recovery,
    }
    for name, renderer in renderers.items():
        renderer().save(folder / f'{name}.png', optimize=True)

for mode,m in MODES.items():
    for slug,v in P.items():
        if slug in ('pars-motion','pars-motion-secure'):continue
        f=BASE/m['folder']/slug;f.mkdir(parents=True,exist_ok=True)
        if '--reuse-backgrounds' not in sys.argv or not (f/'background.png').is_file():
            backdrop(v,m['width'],m['height'],slug).save(f/'background.png',compress_level=4)
        me,re_=m['menu_edge'],m['row_edge']; line=m['line']
        oled=slug=='oled-black'; ice=slug=='ice-glass'
        slices(f,'menu',box((112,112),me,v['card'],v['card_alpha'],v['border'],105 if not oled else 70,line,4),me)
        slices(f,'row',box((96,48),re_,v['row'],v['row_alpha'],v['border'],35 if not oled else 15,line,2),re_)
        slices(f,'selected',box((96,48),re_,v['selection'],248 if not ice else 240,v['sel_border'],255,line*1.8,18),re_)
        slices(f,'scroll_frame',box((8,20),2,v['card'],90,v['border'],50,line),2)
        slices(f,'scroll_thumb',box((8,20),2,v['sel_border'],200,v['sel_border'],140,line),2)
        terminal_box(f,v)
        icons(f/'icons',v['ink'],m['icon'])
        left=m['azure'] if v['mode']=='left' else m['center']; width=m['panel_width']
        (f/'theme.txt').write_text(f'''# Pars Motion - {v['name']} - GRUB visual revision 9 ({m['width']}x{m['height']})
# Static theme candidate only. No new entries, boot commands or host settings.
title-text: ""
desktop-image: "background.png"
desktop-image-scale-method: "crop"
desktop-color: "{v['bg'][0]}"
message-color: "{v.get('terminal_ink', v['ink'])}"
message-bg-color: "{v.get('terminal_bg', v['card'])}"
message-font: "Pars V6 Menu Regular {m['menu_font']}"
terminal-font: "Pars V9 Terminal Regular {m['terminal_font']}"
terminal-box: "terminal_*.png"
# Keep command and edit views inside the same centered, theme-matched glass frame.
terminal-left: "6%"
terminal-top: "6%"
terminal-width: "88%"
terminal-height: "88%"
terminal-border: "24"

+ label {{
  left = {left}%
  top = 13%
  width = {width}%
  height = {m['title_height']}
  align = "center"
  text = "Pars"
  font = "Pars V6 Title Regular {m['title_font']}"
  color = "{v['ink']}"
}}
+ label {{
  left = {left}%
  top = 25%
  width = {width}%
  height = {m['caption_height']}
  align = "center"
  text = "Önyükleme menüsü"
  font = "Pars V6 Caption Regular {m['caption_font']}"
  color = "{v['muted']}"
}}
+ boot_menu {{
  left = {left}%
  top = 35%
  width = {width}%
  height = {m['menu_height']}%
  item_font = "Pars V6 Menu Regular {m['menu_font']}"
  selected_item_font = "Pars V6 Menu Regular {m['menu_font']}"
  item_color = "{v['ink']}"
  selected_item_color = "{v['ink']}"
  icon_width = {m['icon']}
  icon_height = {m['icon']}
  item_icon_space = {m['icon_gap']}
  item_height = {m['item_height']}
  item_padding = {m['pad']}
  item_spacing = {m['spacing']}
  menu_pixmap_style = "menu_*.png"
  item_pixmap_style = "row_*.png"
  selected_item_pixmap_style = "selected_*.png"
  scrollbar = true
  scrollbar_width = {m['scrollbar']}
  scrollbar_slice = "center"
  scrollbar_left_pad = {m['scroll_gap']}
  scrollbar_right_pad = 0
  scrollbar_top_pad = 4
  scrollbar_bottom_pad = 4
  scrollbar_frame = "scroll_frame_*.png"
  scrollbar_thumb = "scroll_thumb_*.png"
}}
+ progress_bar {{
  id = "__timeout__"
  left = 31%
  top = 76%
  width = 38%
  height = 12
  fg_color = "{v['sel_border']}"
  bg_color = "{v['card']}"
  border_color = "{v['border']}"
}}
+ label {{
  left = 4%
  top = 82%
  width = 92%
  height = {m['caption_height']}
  align = "center"
  text = "Yön tuşları: Seçim     Enter Başlat     e Düzenle     c Komut satırı"
  font = "Pars V6 Caption Regular {m['caption_font']}"
  color = "{v['muted']}"
}}
''',encoding='utf-8')

import subprocess
subprocess.run([sys.executable,str(ROOT/'tools'/'generate_grub_reference_themes.py')],check=True)

# Offline browser preview uses full HD by default and supports the exact standard
# variant, with no external network, font, or browser storage dependency.
def uri(f):return 'data:image/png;base64,'+base64.b64encode(f.read_bytes()).decode('ascii')
profiles={}
for slug,v in P.items():
    entry={k:v[k] for k in ('name','desc','ink','muted','mode')};entry['variants']={}
    for mode,m in MODES.items():
        f=BASE/m['folder']/slug
        entry['variants'][mode]={'images':{n:uri(f/(n+'.png')) for n in ('background','menu_preview','row_preview','selected_preview')},'icons':{k:uri(f/'icons'/(name+'.png')) for k,name in {'linux':'pardus','advanced':'advanced','firmware':'firmware','os':'os'}.items()}}
    profiles[slug]=entry
template=(ROOT/'tools/grub_preview_template.html').read_text()
html=template.replace('__PROFILES__',json.dumps(profiles,ensure_ascii=False,separators=(',',':'))).replace('__MODES__',json.dumps(MODES,separators=(',',':')))
(BASE/'index.html').write_text(html,encoding='utf-8')

manifest={f.relative_to(BASE).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for m in MODES.values() for f in sorted((BASE/m["folder"]).rglob("*")) if f.is_file() and not f.name.endswith("_preview.png")}
(BASE/"assets_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
