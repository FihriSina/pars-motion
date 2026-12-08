"""Build the two user-supplied GRUB reference themes from their screenshots.

Developer-only asset builder. Uses Pillow, NumPy and OpenCV; none are runtime
requirements. The supplied header/footer/background artwork is retained. The
menu panel and rows are converted into native GRUB widgets so their width can
be changed symmetrically without leaving the old panel baked into the wallpaper.
"""
from pathlib import Path
import cv2
import hashlib
import json
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'pars_motion'/'grub_preview'
PROFILES=json.loads((BASE/'profiles.json').read_text(encoding='utf-8'))
MODES=json.loads((BASE/'resolutions.json').read_text(encoding='utf-8'))
cv2.setNumThreads(1)

GEOMETRY={
    'pars-motion': {
        'panel':(337,347,1311,605),
        'rows':((369,380,1279,446),(369,447,1279,505),(369,511,1279,571)),
        'erase':((15,12,322,49),(35,12,550,48),(35,14,355,50)),
        'icon':(390,395,423,426),
    },
    'pars-motion-secure': {
        'panel':(305,325,1343,600),
        'rows':((334,357,1315,430),(334,434,1315,497),(334,506,1315,571)),
        'erase':((20,17,335,53),(65,10,600,56),(65,9,370,56)),
        'icon':(358,378,391,410),
    },
}


def inpaint_fast(rgb, mask, scale=1.0, radius=8):
    """Inpaint only the masked rectangle at full resolution.

    The previous implementation downscaled and enlarged the *entire* desktop
    image, which softened the untouched logo, title and keyboard-help strip.
    Keep every unmasked source pixel intact and process only a padded ROI.
    ``scale`` remains accepted for compatibility with the historical builder.
    """
    points=cv2.findNonZero(mask)
    if points is None:
        return rgb.copy()
    x,y,w,h=cv2.boundingRect(points)
    pad=max(32,int(radius)*5)
    x0=max(0,x-pad); y0=max(0,y-pad)
    x1=min(rgb.shape[1],x+w+pad); y1=min(rgb.shape[0],y+h+pad)
    roi=rgb[y0:y1,x0:x1].copy()
    roi_mask=mask[y0:y1,x0:x1]
    fixed=cv2.inpaint(cv2.cvtColor(roi,cv2.COLOR_RGB2BGR),roi_mask,
                      max(1,int(radius)),cv2.INPAINT_TELEA)
    result=rgb.copy()
    result[y0:y1,x0:x1]=cv2.cvtColor(fixed,cv2.COLOR_BGR2RGB)
    return result

def clear_text(row, box, radius=5):
    """Inpaint only the static sample label/icon inside a supplied row crop."""
    rgb=np.asarray(row.convert('RGB')).copy()
    mask=np.zeros(rgb.shape[:2],dtype=np.uint8)
    x1,y1,x2,y2=box
    cv2.rectangle(mask,(max(0,x1-2),max(0,y1-2)),
                  (min(rgb.shape[1]-1,x2+2),min(rgb.shape[0]-1,y2+2)),255,-1)
    bgr=cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR)
    cleaned=cv2.inpaint(bgr,mask,radius,cv2.INPAINT_TELEA)
    return Image.fromarray(cv2.cvtColor(cleaned,cv2.COLOR_BGR2RGB),'RGB')


def rounded_alpha(image, radius):
    alpha=Image.new('L',image.size,0)
    ImageDraw.Draw(alpha).rounded_rectangle((0,0,image.width-1,image.height-1),radius=radius,fill=255)
    return alpha.filter(ImageFilter.GaussianBlur(0.45))


def nine_slice(folder,name,image,radius):
    w,h=image.size
    r=max(1,min(radius,(w-2)//2,(h-2)//2))
    xs=(0,r,w-r,w);ys=(0,r,h-r,h)
    keys=(('nw','n','ne'),('w','c','e'),('sw','s','se'))
    for iy,row in enumerate(keys):
        for ix,key in enumerate(row):
            image.crop((xs[ix],ys[iy],xs[ix+1],ys[iy+1])).save(folder/f'{name}_{key}.png',optimize=True)
    image.save(folder/f'{name}_preview.png',optimize=True)


def reference_icon(image,box,size):
    crop=image.crop(box).convert('RGB')
    arr=np.asarray(crop,dtype=np.float32)
    hi=arr.max(axis=2);lo=arr.min(axis=2)
    alpha=np.clip((lo-135.0)/65.0,0,1)*np.clip((88.0-(hi-lo))/45.0,0,1)
    rgba=np.zeros((arr.shape[0],arr.shape[1],4),dtype=np.uint8)
    rgba[:,:,:3]=255;rgba[:,:,3]=np.clip(alpha*255,0,255).astype('uint8')
    return Image.fromarray(rgba,'RGBA').resize((size,size),Image.Resampling.LANCZOS)


def percent(value):
    # GRUB's theme parser accepts integer percentages, not decimal tokens.
    return f"{int(round(float(value)))}%"


def terminal_box_texture():
    """Blue-glass nine-slice for GRUB's command and edit terminal windows."""
    size=120
    image=Image.new('RGBA',(size,size),(0,0,0,0))
    # Low-contrast navy glass with a cyan rim, matching the supplied menu panel.
    fill=Image.new('RGBA',(size,size),(4,45,103,226))
    pix=fill.load()
    for y in range(size):
        lift=int(9*(1-y/(size-1)))
        for x in range(size):
            r,g,b,a=pix[x,y]
            pix[x,y]=(min(255,r),min(255,g+lift),min(255,b+lift),a)
    mask=Image.new('L',(size,size),0)
    ImageDraw.Draw(mask).rounded_rectangle((1,1,size-2,size-2),radius=25,fill=255)
    image.alpha_composite(Image.composite(fill,Image.new('RGBA',(size,size)),mask))
    draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((1,1,size-2,size-2),radius=25,outline=(77,225,255,238),width=2)
    draw.rounded_rectangle((5,5,size-6,size-6),radius=21,outline=(214,249,255,92),width=1)
    return image


def build(slug,mode):
    profile=PROFILES[slug];geo=GEOMETRY[slug];layout=profile['layout'][mode]
    source=ROOT/'tools'/'grub_design_refs'/profile['reference']
    src=Image.open(source).convert('RGB')
    row_boxes=geo['rows'];erase_boxes=geo['erase'];panel_box=geo['panel']
    px1,py1,px2,py2=panel_box

    # Extract the panel as a native widget. Clear all sample rows from its
    # center so GRUB can render real entries over the same glass surface.
    panel_arr=np.asarray(src.crop(panel_box).convert('RGB')).copy()
    panel_mask=np.zeros(panel_arr.shape[:2],dtype=np.uint8)
    for rx1,ry1,rx2,ry2 in row_boxes:
        cv2.rectangle(panel_mask,
            (max(0,rx1-px1-5),max(0,ry1-py1-5)),
            (min(panel_arr.shape[1]-1,rx2-px1+5),min(panel_arr.shape[0]-1,ry2-py1+5)),255,-1)
    panel_clean=inpaint_fast(panel_arr,panel_mask,scale=1.0,radius=10)
    panel=Image.fromarray(panel_clean,'RGB').convert('RGBA')

    # Remove the original full-width panel from the wallpaper. It is redrawn
    # below as a narrower, centered native GRUB menu widget.
    rgb=np.asarray(src.convert('RGB')).copy()
    background_mask=np.zeros(rgb.shape[:2],dtype=np.uint8)
    cv2.rectangle(background_mask,(max(0,px1-34),max(0,py1-30)),
                  (min(rgb.shape[1]-1,px2+34),min(rgb.shape[0]-1,py2+30)),255,-1)
    cleaned=inpaint_fast(rgb,background_mask,scale=1.0,radius=12)
    background=Image.fromarray(cleaned,'RGB')

    # Clear screenshot-only text and icons from the row surfaces. The first
    # row remains the selected style; the second row is the common normal style.
    selected=clear_text(src.crop(row_boxes[0]),erase_boxes[0])
    normal=clear_text(src.crop(row_boxes[1]),erase_boxes[1])

    # Full HD preserves the supplied 16:9 artwork. Standard uses a centered
    # 4:3 crop. Every reference component is resized from the same source scale.
    if mode=='fullhd':
        scale=1920/src.width
        background=background.resize((1920,1080),Image.Resampling.LANCZOS)
    else:
        scale=768/src.height
        background=ImageOps.fit(background,(1024,768),method=Image.Resampling.LANCZOS,centering=(0.5,0.5))

    panel=panel.resize((round(panel.width*scale),round(panel.height*scale)),Image.Resampling.LANCZOS)
    panel.putalpha(rounded_alpha(panel,round(31*scale)))
    row_w=round((row_boxes[0][2]-row_boxes[0][0])*scale)
    row_h=layout['item_height']+2*layout['row_edge']
    selected=selected.resize((row_w,row_h),Image.Resampling.LANCZOS).convert('RGBA')
    normal=normal.resize((row_w,row_h),Image.Resampling.LANCZOS).convert('RGBA')
    selected.putalpha(rounded_alpha(selected,max(4,round(layout['row_edge']*1.6))))
    normal.putalpha(rounded_alpha(normal,max(4,round(layout['row_edge']*1.6))))

    folder=BASE/MODES[mode]['folder']/slug
    folder.mkdir(parents=True,exist_ok=True)
    background.save(folder/'background.png',compress_level=4)
    nine_slice(folder,'menu',panel,round(31*scale))
    nine_slice(folder,'row',normal,layout['row_edge'])
    nine_slice(folder,'selected',selected,layout['row_edge'])
    nine_slice(folder,'terminal',terminal_box_texture(),24)

    # Keep the established scrollbar and semantically distinct distribution icons.
    source_folder=BASE/MODES[mode]['folder']/'azure-modern'
    for prefix in ('scroll_frame','scroll_thumb'):
        for part in ('nw','n','ne','w','c','e','sw','s','se'):
            shutil.copy2(source_folder/f'{prefix}_{part}.png',folder/f'{prefix}_{part}.png')
        shutil.copy2(source_folder/f'{prefix}_preview.png',folder/f'{prefix}_preview.png')
    icon_dir=folder/'icons';icon_dir.mkdir(exist_ok=True)
    for path in (source_folder/'icons').glob('*.png'):
        with Image.open(path) as icon:
            icon.convert('RGBA').resize((layout['icon'],layout['icon']),Image.Resampling.LANCZOS).save(icon_dir/path.name,optimize=True)
    reference_icon(src,geo['icon'],layout['icon']).save(icon_dir/'pardus.png',optimize=True)
    if profile.get('reserve_icon_slot'):
        blank=Image.new('RGBA',(layout['icon'],layout['icon']),(0,0,0,0))
        blank.save(icon_dir/'advanced.png',optimize=True)
        blank.save(icon_dir/'firmware.png',optimize=True)

    menu_font=f"Pars V6 Menu Regular {MODES[mode]['menu_font']}"
    terminal_font=f"Pars V9 Terminal Regular {MODES[mode]['terminal_font']}"
    theme=f'''# Pars Motion V10 — exact user reference composition: {slug} ({MODES[mode]['width']}x{MODES[mode]['height']})
# Supplied screenshot artwork is retained; GRUB renders live entries and selection.
title-text: ""
desktop-image: "background.png"
desktop-image-scale-method: "crop"
desktop-color: "#075bb7"
message-color: "#ffffff"
message-bg-color: "#071a32"
message-font: "{menu_font}"
terminal-font: "{terminal_font}"
terminal-box: "terminal_*.png"
terminal-left: "6%"
terminal-top: "6%"
terminal-width: "88%"
terminal-height: "88%"
terminal-border: "24"
+ boot_menu {{
  left = {percent(layout['left'])}
  top = {percent(layout['top'])}
  width = {percent(layout['width'])}
  height = {percent(layout['height'])}
  item_font = "{menu_font}"
  selected_item_font = "{menu_font}"
  item_color = "{profile['ink']}"
  selected_item_color = "{profile['ink']}"
  icon_width = {layout['icon']}
  icon_height = {layout['icon']}
  item_icon_space = {layout['icon_gap']}
  item_height = {layout['item_height']}
  item_padding = {layout['pad']}
  item_spacing = {layout['spacing']}
  menu_pixmap_style = "menu_*.png"
  item_pixmap_style = "row_*.png"
  selected_item_pixmap_style = "selected_*.png"
  scrollbar = true
  scrollbar_width = {layout['scrollbar']}
  scrollbar_slice = "center"
  scrollbar_left_pad = {layout['scroll_gap']}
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
  fg_color = "#4de1ff"
  bg_color = "#07356f"
  border_color = "#8adfff"
}}
'''
    (folder/'theme.txt').write_text(theme,encoding='utf-8')


def main():
    for slug in GEOMETRY:
        for mode in MODES:
            build(slug,mode)
    manifest={}
    for mode_name,mode in MODES.items():
        for slug in PROFILES:
            folder=BASE/mode['folder']/slug
            for path in sorted(folder.rglob('*')):
                if path.is_file() and not path.name.endswith('_preview.png'):
                    manifest[path.relative_to(BASE).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    (BASE/'assets_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Generated two screenshot-faithful reference themes for standard and Full HD.')

if __name__=='__main__':main()
