#!/usr/bin/env python3
"""Build a game-independent PS5 diagnostic using the supplied DKB/Longshot kit."""
# Adapted from DKB PS5 Recomp scripts/build_smoke_ps5.py (GPL-3.0-or-later).
import argparse, json, re, subprocess, shutil, sys
from pathlib import Path
import port
from make_icon import make_icon

def run(args):
    args=list(map(str,args)); print('+', ' '.join(args[:8]),flush=True)
    result=subprocess.run(args,check=True,text=True,capture_output=True)
    if result.stdout: print(result.stdout,end='')
    if result.stderr: print(result.stderr,end='',file=sys.stderr)
    return result.stdout

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--sdk',required=True,type=Path); a=ap.parse_args()
    sdk=a.sdk.resolve(); kit=sdk/'kit'; tools=sdk/'tools/bin'; root=port.ROOT; out=port.BUILD
    port.objects(sdk)
    manifest=json.loads((kit/'kit.json').read_text()); place=lambda s:s.replace('{kit}',str(kit))
    flags=[place(f) for f in manifest['target_flags']]
    common=[*flags,'-x','c++','-std=c++17','-march=znver2','-O2','-ffp-contract=off','-fno-strict-aliasing','-fwrapv','-DSTARFOX_PS5=1','-I'+str(port.RT),'-isystem',str(port.RT/'third_party')]
    sources=['ps5_cpu_tests','ps5_diagnostic']; objs=[out/(s+'.ps5.o') for s in ['synthetic','runtime','fp']]
    for name in sources:
        obj=out/(name+'.o'); run([tools/'clang',*common,'-c',root/'ps5_port/tests'/f'{name}.cpp','-o',obj]); objs.append(obj)
    elf=out/'diagnostic-pie.elf'; sdk_lib=kit/'sdk/target/lib'; stubs=[kit/'lib/stubs'/name for name in ('libSceAgc.so','libSceAgcDriver.so')]; lk=manifest['link']
    args=['-m','elf_x86_64','-pie','--eh-frame-hdr','-z','max-page-size=0x4000','-mllvm','-emulated-tls',*[place(x) for x in lk['script']],*[place(x) for x in lk['flags']],'--version-script',kit/'link/native/app-symbols.map','--exclude-libs=ALL','--gc-sections','-e','_start',f'-Map={out}/diagnostic.map','-o',elf,kit/'obj/app_crt.o',*objs,*stubs,*[place(x) for x in lk['inputs']],'--as-needed',*sorted(sdk_lib.glob('*.so')),'--hash-style=gnu']
    rsp=out/'diagnostic.rsp'
    def link(extra=()):
        rsp.write_text(''.join('"'+str(x).replace('\\','/').replace('"','\\"')+'"\n' for x in [*args,*extra])); run([tools/'ld.lld','@'+str(rsp)])
    def imports():
        return [line.split() for line in run([tools/'llvm-nm','-D','--undefined-only',elf]).splitlines() if len(line.split())==2]
    link(); exported=set((kit/'link/exported.txt').read_text().split()); weak=[n.split('@')[0] for k,n in imports() if k in ('w','v') and n.split('@')[0] not in exported]
    if weak: link([f'--defsym={n}=0' for n in weak])
    bad=[n for k,n in imports() if k=='U' and n.split('@')[0] not in exported]
    if bad: raise RuntimeError(f'Unresolved imports: {bad}')
    dest=root/'out/PPSA99201'; dest.mkdir(parents=True,exist_ok=True)
    native=out/'diagnostic-native.elf'; eboot=dest/'eboot.bin'
    run([tools/'ps5-native-tool','link','--in',elf,'--out',native,'--stub-dir',sdk_lib,'--stub',stubs[0],'--stub',stubs[1],'--module-sdk','0x02000009','--companion-sdk','0x08050001','--file-name','eboot.elf'])
    run([tools/'ps5-native-tool','self','--sign','--in',native,'--out',eboot,'--magic','0x1D3D154F'])
    inspect=run([tools/'ps5-native-tool','self','--inspect','--file',eboot]); (out/'inspect.txt').write_text(inspect)
    if not re.search(r'\bvalid\b',inspect,re.I) or re.search(r'\binvalid\b',inspect,re.I): raise RuntimeError('FSELF inspection failed')
    (dest/'sce_sys').mkdir(exist_ok=True); (dest/'sce_module').mkdir(exist_ok=True)
    shutil.copy2(kit/'title/sce_module/libc.prx',dest/'sce_module/libc.prx')
    param=json.loads((kit/'title/sce_sys/param.json').read_text(encoding='utf-8-sig')); param.update(titleId='PPSA99201',conceptId='99201',contentId='UP9000-PPSA99201_00-STARFOXPS5DIAG01',attribute3=0x140040,contentVersion='01.000.005',localizedParameters={'defaultLanguage':'en-US','en-US':{'titleName':'StarFox PS5 Display - AngelsBR'}})
    (dest/'sce_sys/param.json').write_text(json.dumps(param,indent=2)+'\n'); make_icon(dest/'sce_sys/icon0.png'); print('PASS: linked and inspected',eboot)
if __name__=='__main__':
    try: main()
    except subprocess.CalledProcessError as e:
        print(e.stdout or '',e.stderr or '',file=sys.stderr); raise
