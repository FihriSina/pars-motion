"""Narrow KConfig edits; never reserialize unrelated panel groups."""
from __future__ import annotations
import re
from .patches import PatchError

MANAGERS={'org.kde.plasma.icontasks','org.kde.plasma.taskmanager'}
OLD='local.animated.systemsettings'
DEFAULT_LAUNCHERS='applications:systemsettings.desktop,applications:org.kde.discover.desktop,preferred://filemanager,preferred://browser'
TRAY_APPLET='org.kde.plasma.systemtray'
TRAY_CONTAINMENT='org.kde.plasma.private.systemtray'
TRAY_PREFERRED=(
    'org.kde.plasma.networkmanagement',
    'org.kde.plasma.volume',
    'org.kde.plasma.bluetooth',
    'org.kde.plasma.clipboard',
)


def _split_sections(text: str):
    sections=re.split(r'(?m)(?=^\[)',text)
    groups={}
    for i, section in enumerate(sections):
        if section.startswith('['):
            header=section.splitlines()[0]
            if header in groups:
                raise PatchError('Duplicate panel configuration groups; no layout changes made.')
            groups[header]=i
    return sections,groups


def _get(section: str, key: str):
    match=re.search(r'(?m)^'+re.escape(key)+r'=([^\n]*)$',section)
    return match.group(1) if match else None


def _set(section: str, key: str, value: str):
    pattern=r'(?m)^'+re.escape(key)+r'=[^\n]*$'
    line=f'{key}={value}'
    if re.search(pattern,section):
        return re.sub(pattern,line,section,count=1)
    return section.rstrip('\n')+'\n'+line+'\n\n'


def _list(value: str|None):
    return [x for x in (value or '').split(',') if x]


def _uniq(items):
    out=[];seen=set()
    for item in items:
        if item and item not in seen:
            out.append(item);seen.add(item)
    return out


def _reorder(items, preferred):
    items=_uniq(items)
    front=[item for item in preferred if item in items]
    rest=[item for item in items if item not in preferred]
    return front+rest


def _put_group(sections, groups, header, section):
    if header in groups:
        sections[groups[header]]=section
    else:
        groups[header]=len(sections)
        sections.append('\n'+section.lstrip('\n'))


def pin_settings(text: str, default: str=DEFAULT_LAUNCHERS, remove_legacy: bool=False) -> tuple[str,list[str]]:
    sections,groups=_split_sections(text)
    def get(section,key):
        return _get(section,key)
    panels={m.group(1) for header,i in groups.items() if (m:=re.fullmatch(r'\[Containments\]\[(\d+)\]',header)) and get(sections[i],'plugin')=='org.kde.panel'}
    managers=[]; legacy=[]
    for header,i in groups.items():
        m=re.fullmatch(r'\[Containments\]\[(\d+)\]\[Applets\]\[(\d+)\]',header)
        if not m: continue
        panel,applet=m.groups();plugin=get(sections[i],'plugin')
        if panel in panels and plugin in MANAGERS: managers.append((panel,applet))
        if panel in panels and plugin==OLD: legacy.append((panel,applet))
    choices=[m for m in managers if m[0] in {p for p,a in legacy}] or managers
    if len(choices)!=1:
        raise PatchError('Automatic pinning needs one identifiable task manager. Disable automatic pinning and pin System Settings yourself.')
    panel,applet=choices[0]
    group=f'[Containments][{panel}][Applets][{applet}][Configuration][General]'
    pinned=re.compile(r'(?:^|[/:,])(?:org\.kde\.)?systemsettings\.desktop(?=$|[?,&#;])',re.I)
    notes=[]
    if group in groups:
        i=groups[group];value=get(sections[i],'launchers')
        value=default if value is None else value
        if not pinned.search(value):
            new='applications:systemsettings.desktop'+(','+value if value else '')
            sections[i]=_set(sections[i],'launchers',new)
            notes.append('System Settings pinned without replacing the other launchers.')
    elif not pinned.search(default):
        _put_group(sections,groups,group,group+'\nlaunchers=applications:systemsettings.desktop,'+default+'\n')
        notes.append('System Settings pinned.')
    else:
        notes.append('System Settings is already in the default launcher list.')
    if remove_legacy:
        for p,a in legacy:
            if p!=panel: continue
            prefix=f'[Containments][{p}][Applets][{a}]'
            for header,i in groups.items():
                if header==prefix or header.startswith(prefix+'['): sections[i]=''
            general=f'[Containments][{p}][General]'
            if general in groups:
                i=groups[general]
                def order(m):
                    value=m.group(1);sep=';' if ';' in value else ','
                    return 'AppletOrder='+sep.join(x for x in value.split(sep) if x.strip()!=a)
                sections[i]=re.sub(r'(?m)^AppletOrder=([^\n]*)$',order,sections[i],count=1)
            notes.append(f'Legacy Animated System Settings applet {a} removed from panel; package files retained for recovery.')
    return ''.join(sections),notes


def arrange_system_tray(text: str, preferred: tuple[str,...]=TRAY_PREFERRED) -> tuple[str,list[str]]:
    sections,groups=_split_sections(text)
    panels={m.group(1) for header,i in groups.items() if (m:=re.fullmatch(r'\[Containments\]\[(\d+)\]',header)) and _get(sections[i],'plugin')=='org.kde.panel'}
    tray_ids=[]
    private_ids={m.group(1) for header,i in groups.items() if (m:=re.fullmatch(r'\[Containments\]\[(\d+)\]',header)) and _get(sections[i],'plugin')==TRAY_CONTAINMENT}
    for header,i in groups.items():
        m=re.fullmatch(r'\[Containments\]\[(\d+)\]\[Applets\]\[(\d+)\]',header)
        if not m:
            continue
        panel,applet=m.groups()
        if panel not in panels or _get(sections[i],'plugin')!=TRAY_APPLET:
            continue
        cfg=f'[Containments][{panel}][Applets][{applet}][Configuration]'
        if cfg in groups:
            tray_id=_get(sections[groups[cfg]],'SystrayContainmentId')
            if tray_id:
                tray_ids.append(tray_id)
    candidates=_uniq([i for i in tray_ids if i in private_ids])
    if not candidates and len(private_ids)==1:
        candidates=list(private_ids)
    if len(candidates)!=1:
        raise PatchError('Automatic tray ordering needs one identifiable system tray containment.')
    tray_id=candidates[0]
    header=f'[Containments][{tray_id}][General]'
    section=sections[groups[header]] if header in groups else header+'\n'
    extra=_list(_get(section,'extraItems'))
    known=_list(_get(section,'knownItems'))
    shown=_list(_get(section,'shownItems'))
    hidden=_list(_get(section,'hiddenItems'))
    visible_pool=set(extra or known or shown)
    extra2=_reorder(extra,preferred) if extra else []
    known2=_reorder(known,preferred) if known else []
    promote=[item for item in preferred if item in visible_pool]
    shown2=_uniq(promote+[item for item in shown if item not in preferred])
    hidden2=[item for item in hidden if item not in preferred]
    changed=False
    if extra2!=extra and extra:
        section=_set(section,'extraItems',','.join(extra2));changed=True
    if known2!=known and known:
        section=_set(section,'knownItems',','.join(known2));changed=True
    if shown2!=shown:
        section=_set(section,'shownItems',','.join(shown2));changed=True
    if hidden2!=hidden:
        if hidden2: section=_set(section,'hiddenItems',','.join(hidden2))
        else: section=_set(section,'hiddenItems','')
        changed=True
    if _get(section,'reverseIconOrder')!='false':
        section=_set(section,'reverseIconOrder','false');changed=True
    _put_group(sections,groups,header,section)
    notes=[]
    if changed:
        notes.append('Preferred tray configuration prepared for Wi-Fi, Audio, Bluetooth and Clipboard. Plasma determines final display order.')
        notes.append('Tray icon sizes were preserved.')
    return ''.join(sections),notes


def normal_tray_size(text: str) -> tuple[str,list[str]]:
    """Only turn off full-height scaling; keep order, applets and other settings."""
    sections,groups=_split_sections(text)
    trays=[m.group(1) for h,i in groups.items() if (m:=re.fullmatch(r'\[Containments\]\[(\d+)\]',h)) and _get(sections[i],'plugin')==TRAY_CONTAINMENT]
    if not trays:raise PatchError('No KDE system tray containment found.')
    count=0
    for ident in trays:
        header=f'[Containments][{ident}][General]'
        if header in groups:
            i=groups[header]
            if (_get(sections[i],'scaleIconsToFit') or '').lower()=='true':
                sections[i]=_set(sections[i],'scaleIconsToFit','false');count+=1
    return ''.join(sections),[f'Normal KDE tray sizing restored for {count} tray(s); other panel settings preserved.']
