#!/usr/bin/env python3
"""Create compact, deterministic Plymouth progress artwork, no runtime Pillow."""
from pathlib import Path
from io import BytesIO
import hashlib,json
import cairosvg
from PIL import Image,ImageDraw,ImageFilter
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'pars_motion/boot_progress_assets'
OUT.mkdir(exist_ok=True)
# Existing Pars theme mascot, not a copy of Apple's logo.
source=ROOT/'pars_motion/sddm_bundle/themes/pars-glass/assets/pardus.svg'
logo=Image.open(BytesIO(cairosvg.svg2png(bytestring=source.read_bytes(),output_width=176*3,output_height=176*3))).convert('RGBA').resize((176,176),Image.Resampling.LANCZOS)
W,H=392,296
mask=Image.new('L',(W,H));mask.paste(logo.getchannel('A'),((W-176)//2,16))
blur=mask.filter(ImageFilter.GaussianBlur(13));halo=mask.filter(ImageFilter.GaussianBlur(5))
for i in range(61):
    p=i/60
    # Only a small transparent canvas changes; the plugin paints black around it.
    frame=Image.new('RGBA',(W,H));glow=Image.new('RGBA',(W,H),(255,255,255,0))
    glow.putalpha(blur.point(lambda v:round(v*(.08+.80*p))))
    frame.alpha_composite(glow)
    glow.putalpha(halo.point(lambda v:round(v*(.03+.28*p))))
    frame.alpha_composite(glow)
    white=Image.new('RGBA',(W,H),(255,255,255,0));white.putalpha(mask);frame.alpha_composite(white)
    # Fraction-linked fill and glow; no text, percent, fake delay, or rotating image.
    k=3;bar=Image.new('RGBA',(W*k,40*k));d=ImageDraw.Draw(bar)
    x,y,w,h=36,15,320,6
    d.rounded_rectangle((x*k,y*k,(x+w)*k,(y+h)*k),radius=3*k,fill=(255,255,255,48))
    if p>0:
        end=x+w*p;d.rounded_rectangle((x*k,y*k,round(end*k),(y+h)*k),radius=min(3*k,round((end-x)*k/2)),fill=(255,255,255,255))
    frame.alpha_composite(bar.resize((W,40),Image.Resampling.LANCZOS),(0,239))
    frame.save(OUT/f'progress-{i:04d}.png',optimize=True)
# One representative image for gallery; not installed into the Plymouth theme.
preview=Image.new('RGB',(1920,1080),'black');im=Image.open(OUT/'progress-0042.png');preview.paste(im,((1920-W)//2,(1080-H)//2),im)
preview.resize((960,540),Image.Resampling.LANCZOS).save(OUT/'preview.png',optimize=True)
manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.glob('progress-*.png'))}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
