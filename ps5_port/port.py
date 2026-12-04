#!/usr/bin/env python3
"""First-stage tooling; no game files, no full PS5 linker or installer yet."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RT = ROOT / 'recomp/runtime'
BUILD = ROOT / 'build/ps5_port'
REQUIRED = ('tools/bin/clang', 'tools/bin/ld.lld', 'tools/bin/llvm-nm',
            'tools/bin/ps5-native-tool', 'kit/kit.json', 'kit/lib/libvulkan_radeon.ps5.a',
            'kit/lib/stubs/libSceAgc.so', 'kit/lib/stubs/libSceAgcDriver.so',
            'kit/link/exported.txt', 'kit/link/native/ps5-pie.ld',
            'kit/link/native/app-symbols.map', 'kit/link/radv-platform-local.map',
            'kit/title/sce_module/libc.prx',
            'kit/sdk/target/lib/libps5platform.a', 'kit/obj/app_crt.o')

def run(args):
    print('+', ' '.join(map(str,args)), flush=True)
    subprocess.run([str(a) for a in args], check=True)

def generate():
    sys.path.insert(0, str(ROOT/'recomp'))
    from a64.translate import translate
    from a64.common import SEQ, RET
    # Synthetic program: MOV X0,7; ADD X0,X0,35; CMP X0,42; STR/LDR; RET.
    words = (0xd28000e0,0x91008c00,0xf100a81f,0xf9000020,0xf9400022,0xd65f03c0)
    body = []
    for n, word in enumerate(words):
        insn=translate(word,0x1000+n*4)
        if insn.unimpl or insn.kind not in (SEQ,RET): raise RuntimeError(str(insn))
        body.append('    { '+insn.code+' }' if insn.kind==SEQ else '    return;')
    BUILD.mkdir(parents=True,exist_ok=True)
    path=BUILD/'synthetic.cpp'
    path.write_text('#include "cpu.h"\nvoid sf_synthetic(CPUState* ctx) {\n'+'\n'.join(body)+'\n}\n',encoding='utf-8')
    return path

def check(sdk):
    print('Upstream:', (ROOT/'recomp/VERSION').read_text().strip())
    print('SDK:', sdk if sdk else 'not provided')
    missing=[]
    for item in REQUIRED:
        ok=bool(sdk and (sdk/item).is_file())
        print(('OK      ' if ok else 'MISSING ')+item)
        if not ok: missing.append(item)
    if not missing:
        info=json.loads((sdk/'kit/kit.json').read_text())
        if not isinstance(info.get('target_flags'), list) or not isinstance(info.get('link'),dict):
            raise ValueError('Invalid kit.json schema')
    return not missing

def host():
    cxx=os.environ.get('CXX') or shutil.which('clang++') or shutil.which('g++')
    if not cxx: raise RuntimeError('C++ compiler missing (clang++/g++)')
    src=generate()
    out=BUILD/'host_smoke'
    run([cxx,'-std=c++17','-O2','-march=znver2','-ffp-contract=off','-fno-strict-aliasing','-fwrapv','-pthread','-I'+str(RT),src,RT/'runtime.cpp',RT/'fp.cpp',ROOT/'ps5_port/tests/host_smoke.cpp','-o',out])
    run([out])

def objects(sdk):
    if not check(sdk): raise RuntimeError('SDK incomplete; cannot cross-compile')
    src=generate()
    kit=sdk/'kit'
    flags=[x.replace('{kit}',str(kit)) for x in json.loads((kit/'kit.json').read_text())['target_flags']]
    cxx=sdk/'tools/bin/clang'
    run([cxx,'--version'])
    for source in (src,RT/'runtime.cpp',RT/'fp.cpp',ROOT/'ps5_port/tests/host_smoke.cpp'):
        run([cxx,*flags,'-x','c++','-std=c++17','-O2','-march=znver2','-ffp-contract=off','-fno-strict-aliasing','-fwrapv','-DSTARFOX_PS5=1','-I'+str(RT),'-c',source,'-o',BUILD/(source.stem+'.ps5.o')])
    print('Objects only; no linked or installable PS5 binary.')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['check','host-smoke','ps5-objects'])
    ap.add_argument('--sdk',type=Path,default=Path(os.environ['PS5_SDK_ROOT']) if os.environ.get('PS5_SDK_ROOT') else None)
    a=ap.parse_args(); sdk=a.sdk.resolve() if a.sdk else None
    try:
        if a.action=='check': return 0 if check(sdk) else 2
        if a.action=='host-smoke': host()
        if a.action=='ps5-objects': objects(sdk)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print('ERROR:',exc,file=sys.stderr); return 1
    return 0
if __name__=='__main__': sys.exit(main())
