"""Regenerate the offline, self-contained browser preview and asset manifest."""
from pathlib import Path
import base64
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'pars_motion'/'grub_preview'
profiles=json.loads((BASE/'profiles.json').read_text(encoding='utf-8'))
modes=json.loads((BASE/'resolutions.json').read_text(encoding='utf-8'))
def uri(path):return 'data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode('ascii')

entries={}
for slug,profile in profiles.items():
    entry={k:profile[k] for k in ('name','desc','ink','muted','mode')}
    if 'layout' in profile:entry['layout']=profile['layout']
    entry['variants']={}
    for mode_name,mode in modes.items():
        folder=BASE/mode['folder']/slug
        entry['variants'][mode_name]={
            'images':{name:uri(folder/(name+'.png')) for name in ('background','menu_preview','row_preview','selected_preview')},
            'icons':{key:uri(folder/'icons'/(name+'.png')) for key,name in {'linux':'pardus','advanced':'advanced','firmware':'firmware','os':'os'}.items()},
        }
    entries[slug]=entry

template=(ROOT/'tools'/'grub_preview_template.html').read_text(encoding='utf-8')
html=template.replace('__PROFILES__',json.dumps(entries,ensure_ascii=False,separators=(',',':'))).replace('__MODES__',json.dumps(modes,separators=(',',':')))
(BASE/'index.html').write_text(html,encoding='utf-8')
manifest={}
for mode in modes.values():
    for path in sorted((BASE/mode['folder']).rglob('*')):
        if path.is_file() and not path.name.endswith('_preview.png'):
            manifest[path.relative_to(BASE).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
(BASE/'assets_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
print(f'Offline preview and manifest updated: {len(entries)} themes, {len(manifest)} assets')
