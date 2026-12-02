import pathlib, re, shutil, subprocess, sys
from collections import defaultdict
repo, out = map(pathlib.Path, sys.argv[1:])
src = repo / 'src' / 'material_cursors'
configs = repo / 'src' / 'config'
theme = out / 'material_cursors'
cursors = theme / 'cursors'
render = out / 'render'
cursors.mkdir(parents=True)
render.mkdir()
renderer = shutil.which('rsvg-convert') or shutil.which('inkscape')
size = 256
rendered = {}
count = 0
for config in sorted(configs.glob('*.cursor')):
    groups = defaultdict(list)
    for raw in config.read_text().splitlines():
        parts = raw.split('#', 1)[0].split()
        if len(parts) not in (4, 5): continue
        try:
            nominal, x, y = map(int, parts[:3])
            delay = int(parts[4]) if len(parts) == 5 else None
        except ValueError: continue
        if nominal <= 0 or not (0 <= x < nominal and 0 <= y < nominal): continue
        png = pathlib.Path(parts[3]).name
        svg = re.sub(r'_\d+\.png$', '.svg', png)
        if not svg.endswith('.svg') or not (src / svg).is_file(): continue
        groups[nominal].append((x, y, svg, delay))
    if not groups: continue
    nominal = max(groups)
    lines = []
    for x, y, svg, delay in groups[nominal]:
        if svg not in rendered:
            dst = render / (str(len(rendered)) + '.png')
            if pathlib.Path(renderer).name == 'rsvg-convert':
                cmd = [renderer, '-w', str(size), '-h', str(size), '-o', str(dst), str(src / svg)]
            else:
                cmd = [renderer, '-o', str(dst), '-w', str(size), '-h', str(size), str(src / svg)]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            rendered[svg] = dst.name
        sx = min(size-1, round(x*size/nominal)); sy = min(size-1, round(y*size/nominal))
        lines.append(f'{size} {sx} {sy} {rendered[svg]}' + (f' {delay}' if delay is not None else ''))
    cfg = render / 'current.conf'
    cfg.write_text('\n'.join(lines) + '\n')
    subprocess.run(['xcursorgen', '-p', str(render), str(cfg), str(cursors / config.stem)], check=True, timeout=30)
    count += 1
# Resolve upstream aliases only when a real target is present. Never follow external paths.
links = []
for line in (repo / 'src' / 'cursorList').read_text().splitlines():
    parts = line.split()
    if len(parts) != 2: continue
    a, b = parts
    if any('/' in name or name in ('.', '..') for name in parts): continue
    links.append((a, b))
for _ in range(len(links)+1):
    changed = False
    for a, b in links:
        if not (cursors / a).exists() and not (cursors / a).is_symlink() and (cursors / b).exists():
            (cursors / a).symlink_to(b); changed = True
    if not changed: break
if not all((cursors / name).is_file() for name in ('default','pointer','text')):
    raise SystemExit('Gerekli SVG imlec sekilleri olusturulamadi.')
(theme / 'index.theme').write_text('[Icon Theme]\nName=Material Cursors\n')
for name in ('AUTHORS','LICENSE'):
    if (repo / name).is_file(): shutil.copy2(repo / name, theme / name)
shutil.rmtree(render)
(out / '.complete').write_text(f'{count} shapes at 256 px\n')
print(f'{count} adet gercek 256 px imlec hazirlandi.')
