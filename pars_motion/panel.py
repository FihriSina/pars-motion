"""Narrow KConfig edits; never reserialize unrelated panel groups."""
from __future__ import annotations
import re
from .patches import PatchError

MANAGERS={'org.kde.plasma.icontasks','org.kde.plasma.taskmanager'}
OLD='local.animated.systemsettings'
DEFAULT_LAUNCHERS='applications:systemsettings.desktop,applications:org.kde.discover.desktop,preferred://filemanager,preferred://browser'


def pin_settings(text: str, default: str=DEFAULT_LAUNCHERS, remove_legacy: bool=False) -> tuple[str,list[str]]:
    sections=re.split(r'(?m)(?=^\[)',text)
    groups={}
    for i, section in enumerate(sections):
        if section.startswith('['):
            header=section.splitlines()[0]
            if header in groups: raise PatchError('Duplicate panel configuration groups; no layout changes made.')
            groups[header]=i
    def get(section,key):
        match=re.search(r'(?m)^'+re.escape(key)+r'=([^\n]*)$',section)
        return match.group(1) if match else None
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
            if get(sections[i],'launchers') is None:
                sections[i]=sections[i].rstrip('\n')+'\nlaunchers='+new+'\n\n'
            else:
                sections[i]=re.sub(r'(?m)^launchers=[^\n]*$',lambda _: 'launchers='+new,sections[i],count=1)
            notes.append('System Settings pinned without replacing the other launchers.')
    elif not pinned.search(default):
        sections.append('\n'+group+'\nlaunchers=applications:systemsettings.desktop,'+default+'\n')
        notes.append('System Settings pinned.')
    else:
        # The installed task manager already supplies this default; don't rewrite it.
        notes.append('System Settings is already in the default launcher list.')
    if remove_legacy:
        # Remove only the known old custom widget in the selected panel; keep its files.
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
