#!/usr/bin/env python3
"""Run all nine QML themes in isolated, noninteractive SDDM greeter test mode."""
import os, re, shutil, struct, subprocess, tempfile, time, uuid, zlib
from pathlib import Path
from update import SLUGS, HERE, manifest, sha

def png(path,w,h):
    def chunk(t,data): return struct.pack('>I',len(data))+t+data+struct.pack('>I',zlib.crc32(t+data)&0xffffffff)
    rows=b''.join(b'\x00'+bytes((218,118,75,255))*w for _ in range(h))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))

def run_greeter(binary,theme,kind,base):
    sentinel='PARS_SDDM_'+kind.upper()+'_PASS'
    log=base/(theme.name+'-'+kind+'.log')
    env=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_QUICK_BACKEND='software',QT_IM_MODULE='',QT_LOGGING_RULES='qml.debug=true')
    # Isolated nonexistent socket: no daemon connection, login or power action possible.
    command=[binary,'--test-mode','--theme',str(theme),'--socket',str(base/('no-socket-'+uuid.uuid4().hex)),'-platform','offscreen']
    p=None
    try:
        with log.open('wb') as out:
            p=subprocess.Popen(command,stdout=out,stderr=subprocess.STDOUT,env=env,start_new_session=True)
            until=time.monotonic()+22
            while time.monotonic()<until:
                text=log.read_text(errors='replace')
                if 'PARS_SDDM_TEST_FAIL' in text: break
                if sentinel in text:
                    time.sleep(.35); break
                if p.poll() is not None: break
                time.sleep(.1)
    finally:
        if p is not None and p.poll() is None:
            p.terminate()
            try: p.wait(timeout=2)
            except subprocess.TimeoutExpired: p.kill(); p.wait()
    text=log.read_text(errors='replace')
    # Do not treat a running fallback theme or a timeout as success. Ignore
    # only unrelated greeter socket messages and a missing native avatar.
    fatal=re.search(r'PARS_SDDM_TEST_FAIL|Fallback to embedded theme|(?:Type|Reference|Syntax|Range)Error:|Cannot assign to non-existent property|is not a type|Binding loop detected|module .* is not installed|Unable to assign \[undefined\]|Cannot open:.*assets/.*\.svg|Error decoding:.*assets/.*\.svg',text,re.I)
    if sentinel not in text or fatal:
        print(text[-10000:]); raise RuntimeError(f'{theme.name}: {kind} Qt testi basarisiz. Kurulum yapilmadi.')
    print(f'{theme.name}: {kind} Qt testi BASARILI',flush=True)

def main():
    if os.geteuid()==0: raise RuntimeError('Testi normal masaustu kullanicisi ile, sudo olmadan calistirin.')
    binary=shutil.which('sddm-greeter-qt6')
    if not binary: raise RuntimeError('sddm-greeter-qt6 bulunamadi. Kurulum yapilmadi.')
    m=manifest()
    with tempfile.TemporaryDirectory(prefix='pars-sddm-qa-') as tmp:
        base=Path(tmp)
        for slug in SLUGS:
            source=HERE/'themes'/slug
            original=(source/'Main.qml').read_bytes()
            if sha(original)!=m[slug]['new_sha256']: raise RuntimeError(f'{slug}: hash uyusmazligi')
            for kind in ('native','mock'):
                dest=base/kind/slug; shutil.copytree(source,dest)
                text=original.decode('utf-8').rstrip(); assert text.endswith('}')
                (dest/'Main.qml').write_text(text[:-1]+(HERE/(kind+'-test.qmlpart')).read_text()+'\n}\n',encoding='utf-8')
                if kind=='mock':
                    png(dest/'assets/test-square.png',180,180); png(dest/'assets/test-wide.png',300,160)
                run_greeter(binary,dest,kind,base)
        print(f'{len(SLUGS)} tema x 2 Qt test kosusu basarili. Oturum, SDDM servisi ve aktif tema degismedi.')
if __name__=='__main__':
    try: main()
    except Exception as e: raise SystemExit('HATA: '+str(e))
