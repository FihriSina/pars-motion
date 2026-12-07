"""Build the two user-supplied GRUB reference themes from their screenshots.

Developer-only asset builder. Uses Pillow, NumPy and OpenCV; none are runtime
requirements. The screenshot header, panel, rows, background and keyboard-help
strip remain the source artwork; only example menu labels are cleared so GRUB
can render the real, dynamic entries.
"""
from pathlib import Path
import cv2
import hashlib
import json
import shutil
import numpy as np
from PIL import Image, ImageOps

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'pars_motion'/'grub_preview'
PROFILES=json.loads((BASE/'profiles.json').read_text(encoding='utf-8'))
MODES=json.loads((BASE/'resolutions.json').read_text(encoding='utf-8'))
cv2.setNumThreads(1)

GEOMETRY={
    'pars-motion': {
        'rows':((369,380,1279,446),(369,447,1279,505),(369,511,1279,571)),
        'erase':((15,12,322,49),(35,12,550,48),(35,14,355,50)),
        'icon':(390,395,423,426),
    },
    'pars-motion-secure': {
        'rows':((334,357,1315,430),(334,434,1315,497),(334,506,1315,571)),
        'erase':((20,17,335,53),(65,10,600,56),(65,9,370,56)),
        'icon':(358,378,391,410),
    },
}


def clear_text(row, box, radius=5):
    """Inpaint only the static sample label/icon inside a supplied row crop."""
    rgb=np.asarray(row.convert('RGB')).copy()
    mask=np.zeros(rgb.shape[:2],dtype=np.uint8)
    x1,y1,x2,y2=box
    # The extra two-pixel margin removes antialiased glyph fringes too.
    cv2.rectangle(mask,(max(0,x1-2),max(0,y1-2)),
                  (min(rgb.shape[1]-1,x2+2),min(rgb.shape[0]-1,y2+2)),255,-1)
    bgr=cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR)
    cleaned=cv2.inpaint(bgr,mask,radius,cv2.INPAINT_TELEA)
    return Image.fromarray(cv2.cvtColor(cleaned,cv2.COLOR_BGR2RGB),'RGB')


def nine_slice(folder,name,image,radius):
    w,h=image.size
    r=max(1,min(radius,(w-2)//2,(h-2)//2))
    xs=(0,r,w-r,w);ys=(0,r,h-r,h)
    keys=(('nw','n','ne'),('w','c','e'),('sw','s','se'))
    for iy,row in enumerate(keys):
        for ix,key in enumerate(row):
            image.crop((xs[ix],ys[iy],xs[ix+1],ys[iy+1])).save(folder/f'{name}_{key}.png',optimize=True)
    image.save(folder/f'{name}_preview.png',optimize=True)


def transparent_texture(size,radius):
    return Image.new('RGBA',size,(0,0,0,0))


def reference_icon(image,box,size):
    crop=image.crop(box).convert('RGB')
    arr=np.asarray(crop,dtype=np.float32)
    hi=arr.max(axis=2);lo=arr.min(axis=2)
    # Preserve the white Pardus mark and antialiased edges; blue pixels become transparent.
    alpha=np.clip((lo-135.0)/65.0,0,1)*np.clip((88.0-(hi-lo))/45.0,0,1)
    rgba=np.zeros((arr.shape[0],arr.shape[1],4),dtype=np.uint8)
    rgba[:,:,:3]=255;rgba[:,:,3]=np.clip(alpha*255,0,255).astype('uint8')
    return Image.fromarray(rgba,'RGBA').resize((size,size),Image.Resampling.LANCZOS)


def percent(value):
    # GRUB's theme parser accepts integer percentages, not decimal tokens.
    return f"{int(round(float(value)))}%"


def build(slug,mode):
    profile=PROFILES[slug];geo=GEOMETRY[slug];layout=profile['layout'][mode]
    source=ROOT/'tools'/'grub_design_refs'/profile['reference']
    src=Image.open(source).convert('RGB')
    row_boxes=geo['rows'];erase_boxes=geo['erase']

    # Keep the exact screenshot composition. Clear only the three sample labels
    # and icon, then replace the static selected row with an unselected row.
    selected=clear_text(src.crop(row_boxes[0]),erase_boxes[0])
    normal2=clear_text(src.crop(row_boxes[1]),erase_boxes[1])
    normal3=clear_text(src.crop(row_boxes[2]),erase_boxes[2])
    # Remove the screenshot's static selected-row frame so it is not doubled
    # with GRUB's live selected-item widget. Inpaint only that row plus its glow,
    # then place the exact unselected row texture underneath the live menu.
    rgb=np.asarray(src.convert('RGB')).copy()
    mask=np.zeros(rgb.shape[:2],dtype=np.uint8)
    x1,y1,x2,y2=row_boxes[0]
    margin=20
    cv2.rectangle(mask,(max(0,x1-margin),max(0,y1-margin)),
                  (min(rgb.shape[1]-1,x2+margin),min(rgb.shape[0]-1,y2+margin)),255,-1)
    cleaned=cv2.inpaint(cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR),mask,10,cv2.INPAINT_TELEA)
    background=Image.fromarray(cv2.cvtColor(cleaned,cv2.COLOR_BGR2RGB),'RGB')
    background.paste(normal2,row_boxes[0][:2])
    background.paste(normal2,row_boxes[1][:2])
    background.paste(normal3,row_boxes[2][:2])

    # Full HD preserves the supplied 16:9 artwork. Standard uses a centered
    # 4:3 crop; all central logo, menu and keyboard-help artwork remains intact.
    if mode=='fullhd':
        scale=1920/src.width
        background=background.resize((1920,1080),Image.Resampling.LANCZOS)
    else:
        scale=768/src.height
        background=ImageOps.fit(background,(1024,768),method=Image.Resampling.LANCZOS,centering=(0.5,0.5))

    row_w=round((row_boxes[0][2]-row_boxes[0][0])*scale)
    row_h=layout['item_height']+2*layout['row_edge']
    selected=selected.resize((row_w,row_h),Image.Resampling.LANCZOS).convert('RGBA')
    # The screenshot's row crop is already the exact selected fill/border treatment.
    # Keep its rounded corners transparent so it overlays any currently selected row.
    from PIL import ImageDraw
    alpha=Image.new('L',selected.size,0)
    ImageDraw.Draw(alpha).rounded_rectangle((0,0,row_w-1,row_h-1),radius=max(4,round(layout['row_edge']*1.6)),fill=255)
    selected.putalpha(alpha)

    folder=BASE/MODES[mode]['folder']/slug
    folder.mkdir(parents=True,exist_ok=True)
    background.save(folder/'background.png',compress_level=4)

    # The exact outer panel and unselected rows are part of the reference background.
    # Transparent menu/row slices provide only GRUB's native layout insets; selected
    # is the screenshot-derived row crop, rendered dynamically by the boot menu.
    menu=transparent_texture((112,112),layout['menu_edge'])
    row=transparent_texture((96,48),layout['row_edge'])
    nine_slice(folder,'menu',menu,layout['menu_edge'])
    nine_slice(folder,'row',row,layout['row_edge'])
    nine_slice(folder,'selected',selected,layout['row_edge'])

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
    theme=f'''# Pars Motion V9 — exact user reference composition: {slug} ({MODES[mode]['width']}x{MODES[mode]['height']})
# Supplied screenshot artwork is retained; GRUB renders live entries and selection.
title-text: ""
desktop-image: "background.png"
desktop-image-scale-method: "crop"
desktop-color: "#075bb7"
message-color: "#ffffff"
message-bg-color: "#071a32"
message-font: "{menu_font}"
terminal-font: "{terminal_font}"
terminal-left: "0%"
terminal-top: "0%"
terminal-width: "100%"
terminal-height: "100%"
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
