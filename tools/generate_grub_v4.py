"""Build static GRUB V6 assets for two native resolutions.
Optional developer tool (Pillow, NumPy); no runtime dependency or host changes.
"""
from pathlib import Path
import base64
import hashlib
import json
import re
import sys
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
P['azure-modern'].update(card_alpha=135, row_alpha=50, selection='#205dbe', sel_border='#a1d8fa')
P['pars-glass'].update(card_alpha=146, row_alpha=44, selection='#146b7c', sel_border='#89dce3')
(BASE/'profiles.json').write_text(json.dumps(P,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

# A resolution is an explicit preview target, not a change to GRUB_GFXMODE.
MODES = {
    'standard': dict(folder='themes', width=1024, height=768, panel_width=80, center=10, azure=6,
        menu_height=30, menu_edge=14, row_edge=8, item_height=28, spacing=23, pad=6,
        icon=18, icon_gap=8, scrollbar=12, scroll_gap=5, menu_font=18, title_font=32, caption_font=15,
        title_height=48, caption_height=24, line=.9, terminal_font=14),
    'fullhd': dict(folder='themes_hd', width=1920, height=1080, panel_width=68, center=16, azure=10,
        menu_height=26, menu_edge=18, row_edge=10, item_height=38, spacing=28, pad=8,
        icon=24, icon_gap=10, scrollbar=14, scroll_gap=6, menu_font=26, title_font=44, caption_font=20,
        title_height=60, caption_height=30, line=1.0, terminal_font=16),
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

def icons(folder,ink,size):
    folder.mkdir(exist_ok=True)
    # Draw at 4x the actual target size, then downsample once. GRUB receives
    # exact-size icons and does not have to resize them at runtime.
    k=4;S=size*k;col=(*ImageColor.getrgb(ink),255)
    def p(a):return tuple(round(v*S/64) for v in a)
    def make(kind):
        im=Image.new('RGBA',(S,S));d=ImageDraw.Draw(im);t=max(1,round(S*3.5/64))
        def line(coords): d.line(p(coords),fill=col,width=t,joint='curve')
        def rect(coords,r):d.rounded_rectangle(p(coords),radius=round(r*S/64),outline=col,width=t)
        if kind=='system':
            rect((7,11,57,46),7);line((22,53,42,53));line((32,46,32,53));line((17,24,24,31,17,38));line((31,37,43,37))
        elif kind=='advanced':
            for n,x in [(16,22),(32,43),(48,25)]:line((8,n,56,n));rect((x-4,n-5,x+4,n+5),2)
        elif kind=='firmware':
            rect((15,15,49,49),4);rect((24,24,40,40),2)
            for n in (21,32,43):line((n,6,n,15));line((n,49,n,58));line((6,n,15,n));line((49,n,58,n))
        else:
            rect((10,13,54,51),6);line((10,25,54,25));line((32,25,32,51))
        return im.resize((size,size),Image.Resampling.LANCZOS)
    mapping={'gnu-linux':'system','gnu':'system','linux':'system','pardus':'system','debian':'system','os':'other','windows':'other','uefi-firmware':'firmware','firmware':'firmware','advanced':'advanced','recovery':'advanced'}
    for name,kind in mapping.items():make(kind).save(folder/f'{name}.png',optimize=True)

for mode,m in MODES.items():
    for slug,v in P.items():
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
        icons(f/'icons',v['ink'],m['icon'])
        left=m['azure'] if v['mode']=='left' else m['center']; width=m['panel_width']
        (f/'theme.txt').write_text(f'''# Pars Motion - {v['name']} - GRUB visual revision 6 ({m['width']}x{m['height']})
# Static theme candidate only. No new entries, boot commands or host settings.
title-text: ""
desktop-image: "background.png"
desktop-image-scale-method: "crop"
desktop-color: "{v['bg'][0]}"
message-color: "{v['ink']}"
message-bg-color: "{v['card']}"
message-font: "Pars V6 Menu Regular {m['menu_font']}"
terminal-font: "Pars V7 Terminal Regular {m['terminal_font']}"
# A full-screen diagnostic handoff, not a floating black window on the menu.
# Keep all native loader/error messages and the command-line available.
terminal-left: "0%"
terminal-top: "0%"
terminal-width: "100%"
terminal-height: "100%"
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
