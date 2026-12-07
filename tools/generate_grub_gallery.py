"""Build small offline gallery mockups from the exact native GRUB V9 textures.
Only a developer tool (Pillow). No fonts are bundled, and the preview menu is
explicitly illustrative. Native GRUB continues to render its actual entries.
"""
from pathlib import Path
import json
import re
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1] / 'pars_motion' / 'grub_preview'
FONT_ROOTS = (Path('/usr/share/fonts/truetype/dejavu'), Path('/usr/share/fonts/truetype/liberation2'))

def font(size, serif=False):
    names = ('DejaVuSans.ttf','LiberationSans-Regular.ttf')
    for root, name in zip(FONT_ROOTS, names):
        path = root / name
        if path.is_file(): return ImageFont.truetype(str(path),size)
    return ImageFont.load_default(size=size)

def nine_slice(canvas, folder, prefix, x, y, width, height):
    parts = {k:Image.open(folder/f'{prefix}_{k}.png').convert('RGBA') for k in ('nw','n','ne','w','c','e','sw','s','se')}
    l,r=parts['nw'].width,parts['ne'].width
    t,b=parts['nw'].height,parts['sw'].height
    xs=(x,x+l,x+width-r,x+width); ys=(y,y+t,y+height-b,y+height)
    for i, keys in enumerate((('nw','n','ne'),('w','c','e'),('sw','s','se'))):
        for j,k in enumerate(keys):
            size=(xs[j+1]-xs[j],ys[i+1]-ys[i]); assert min(size)>0
            tile=parts[k]
            if tile.size!=size:tile=tile.resize(size,Image.Resampling.BILINEAR)
            canvas.alpha_composite(tile,(xs[j],ys[i]))

def render(folder, mode, profile):
    w,h=mode['width'],mode['height']; canvas=Image.open(folder/'background.png').convert('RGBA')
    # Use the theme file itself for native positions (including left variants).
    theme=(folder/'theme.txt').read_text(); blocks=re.findall(r'\+ (label|boot_menu) \{([^}]+)\}',theme)
    for kind,body in blocks:
        props=dict(re.findall(r'(?m)^\s*(\w+)\s*=\s*(.*?)\s*$',body))
        def dim(key,extent):
            value=props[key];return round(float(value[:-1])*extent/100) if value.endswith('%') else int(value)
        x,y=dim('left',w),dim('top',h);width,height=dim('width',w),dim('height',h)
        if kind=='label':
            # Native PF2 is generated on the host; show a proportional Sans stand-in.
            label=props['text'].strip('"');title=label=='Pars'
            ImageDraw.Draw(canvas).text((x+width/2,y+height/2),label,font=font(mode['title_font'] if title else mode['caption_font'],title),fill=props['color'].strip('"'),anchor='mm')
        else:
            nine_slice(canvas,folder,'menu',x,y,width,height)
            edge,pad,row_edge=mode['menu_edge'],mode['pad'],mode['row_edge']
            row_x=x+edge+pad;row_w=width-2*(edge+pad);row_h=mode['item_height']+2*row_edge
            row_y=y+edge+pad
            # Example entries are based on the previously tested Pardus menu,
            # not injected into the bootloader. No Windows entry invented.
            rows=(('Pardus GNU/Linux','pardus'),('Pardus GNU/Linux, with Linux 6.12.118+deb13-amd64 (recovery mode)',None),('UEFI Firmware Settings',None))
            for i,(title,icon) in enumerate(rows):
                yy=row_y+i*(mode['item_height']+mode['spacing']);assert yy+row_h<=y+height-edge
                nine_slice(canvas,folder,'selected' if i==0 else 'row',row_x,yy,row_w,row_h)
                icon_x=row_x+row_edge+pad
                if icon:
                    image=Image.open(folder/'icons'/f'{icon}.png').convert('RGBA')
                    canvas.alpha_composite(image,(icon_x,yy+(row_h-image.height)//2))
                text_x=icon_x+mode['icon']+mode['icon_gap']
                ImageDraw.Draw(canvas).text((text_x,yy+row_h/2),title,font=font(mode['menu_font']),fill=profile['ink'],anchor='lm')
    # Sufficient for enlarged in-app previews without decoding full HD for cards.
    canvas.thumbnail((1200,900),Image.Resampling.LANCZOS)
    return canvas.convert('RGB')

def main():
    profiles=json.loads((BASE/'profiles.json').read_text());modes=json.loads((BASE/'resolutions.json').read_text())
    target=BASE/'gallery';target.mkdir(exist_ok=True)
    for name,mode in modes.items():
        for slug,profile in profiles.items():
            image=render(BASE/mode['folder']/slug,mode,profile)
            image.save(target/f'{slug}-{name}.png',optimize=True)
    print(f'{len(profiles)*len(modes)} offline gallery previews')

if __name__=='__main__':main()
