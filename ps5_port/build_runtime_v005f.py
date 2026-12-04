#!/usr/bin/env python3
"""V0.0.5F: compile runtime candidates and audit local game objects; never links or installs a title."""
import argparse, concurrent.futures, json, os, subprocess, sys, struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RT=ROOT/'recomp/runtime'
OUT=ROOT/'build/ps5_runtime_v005f'
MODULES={'subsdk3':2,'subsdk0':3,'subsdk1':12,'subsdk2':6,'sdk':37,'main':848}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sdk',required=True,type=Path)
    ap.add_argument('--jobs',type=int,default=4)
    ap.add_argument('--runtime-only',action='store_true')
    a=ap.parse_args(); kit=a.sdk.resolve()/'kit'; tools=a.sdk.resolve()/'tools/bin'
    if not 1<=a.jobs<=16: ap.error('jobs must be 1..16')
    OUT.mkdir(parents=True,exist_ok=True)
    flags=[x.replace('{kit}',str(kit)) for x in json.loads((kit/'kit.json').read_text())['target_flags']]
    print('STARFOX PS5 RECOMP — ANGELSBR V0.0.5F RUNTIME CANDIDATES',flush=True)
    print('Target flags:',flags,flush=True)
    if not a.runtime_only:
        for mod,n in MODULES.items():
            folder=ROOT/'recomp/build/full'/mod
            entries=[Path(l.strip()) for l in (folder/'objs.txt').read_text().splitlines() if l.strip()]
            if len(entries)!=n: raise ValueError(f'{mod}: expected {n}, found {len(entries)}')
            for obj in entries:
                if not obj.is_absolute(): obj=folder/obj
                if not obj.is_file(): obj=folder/obj.name
                with obj.open('rb') as f: h=f.read(64)
                if len(h)!=64 or h[:6]!=b'\x7fELF\x02\x01' or struct.unpack_from('<HH',h,16)!=(1,62): raise ValueError(str(obj))
            print(f'PASS inventory {mod}: {n} ELF64 relocatables (not ABI proof)',flush=True)
    common=[str(tools/'clang'),*flags,'-x','c++','-std=c++17','-O1','-march=znver2','-ffp-contract=off','-fno-strict-aliasing','-fwrapv','-frtti','-fexceptions','-DSTARFOX_PS5=1','-DIMGUI_USER_CONFIG=<os/menu_imconfig.h>','-I'+str(RT),'-isystem',str(RT/'third_party'),'-isystem',str(RT/'third_party/imgui')]
    sources=[RT/'fp.cpp',RT/'runtime.cpp',*sorted((RT/'os').glob('*.cpp'))]
    # Use the native candidate instead of the desktop SDL presentation source.
    sources=[s for s in sources if s.name!='present.cpp']+[ROOT/'ps5_port/present_ps5.cpp']
    sources += [RT/'third_party/imgui'/f for f in ('imgui.cpp','imgui_draw.cpp','imgui_tables.cpp','imgui_widgets.cpp','backends/imgui_impl_vulkan.cpp')]
    sources += [ROOT/'ps5_port/fs_compat_v005f.cpp']
    def compile_one(src):
        obj=OUT/(src.stem+'.o'); obj.unlink(missing_ok=True)
        result=subprocess.run([*common,'-c',str(src),'-o',str(obj)],capture_output=True,text=True)
        (OUT/(src.stem+'.log')).write_text(result.stdout+result.stderr)
        if result.returncode: obj.unlink(missing_ok=True)
        return src.name,result.returncode==0
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        results=list(ex.map(compile_one,sources))
    for name,ok in results: print(('PASS ' if ok else 'BLOCKED ')+name,flush=True)
    total=sum(ok for _,ok in results)
    print(f'COMPILED {total}/{len(results)} translation units; details: {OUT}',flush=True)
    print('OBJECT STAGE ONLY — NO FINAL LINK / NO PLAYABLE BUILD',flush=True)
    return 0 if total==len(results) else 2
if __name__=='__main__': sys.exit(main())
