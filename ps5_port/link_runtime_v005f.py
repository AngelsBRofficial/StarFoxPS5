#!/usr/bin/env python3
"""V0.0.5F: local experimental ELF link audit. Does not sign or install anything."""
import argparse, json, struct, subprocess, sys
from pathlib import Path
from build_runtime_v005f import ROOT, OUT, MODULES, RT

def check_obj(p):
    with p.open('rb') as f: h=f.read(64)
    if len(h)!=64 or h[:6]!=b'\x7fELF\x02\x01' or struct.unpack_from('<HH',h,16)!=(1,62):
        raise ValueError(f'Not x86-64 ELF relocatable: {p}')
    return p

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sdk',required=True,type=Path)
    ap.add_argument('--runtime-only',action='store_true',help='audit runtime without game objects; unresolved game symbols expected')
    a=ap.parse_args(); kit=a.sdk.resolve()/'kit'; tools=a.sdk.resolve()/'tools/bin'
    lk=json.loads((kit/'kit.json').read_text())['link']
    place=lambda x:x.replace('{kit}',str(kit))
    dest=ROOT/'build/ps5_link_v005f'; dest.mkdir(parents=True,exist_ok=True)
    elf=dest/'candidate-pie.elf'; elf.unlink(missing_ok=True)
    print('STARFOX PS5 RECOMP — ANGELSBR V0.0.5F LINK AUDIT (NO INSTALL)',flush=True)
    srcs=[RT/'fp.cpp',RT/'runtime.cpp',*sorted((RT/'os').glob('*.cpp'))]
    srcs=[s for s in srcs if s.name!='present.cpp']+[ROOT/'ps5_port/present_ps5.cpp']
    srcs += [RT/'third_party/imgui'/f for f in ('imgui.cpp','imgui_draw.cpp','imgui_tables.cpp','imgui_widgets.cpp','backends/imgui_impl_vulkan.cpp')]
    srcs += [ROOT/'ps5_port/fs_compat_v005f.cpp']
    rt=[check_obj(OUT/(s.stem+'.o')) for s in srcs]
    game=[]
    if not a.runtime_only:
        for mod,n in MODULES.items():
            folder=ROOT/'recomp/build/full'/mod
            entries=[Path(l.strip()) for l in (folder/'objs.txt').read_text().splitlines() if l.strip()]
            if len(entries)!=n: raise ValueError(f'{mod}: {len(entries)} != {n}')
            for obj in entries:
                if not obj.is_absolute(): obj=folder/obj
                if not obj.is_file(): obj=folder/obj.name
                game.append(check_obj(obj))
    if len(set(rt+game))!=len(rt+game): raise ValueError('Duplicate object paths')
    print(f'Objects: runtime={len(rt)} game={len(game)}',flush=True)
    sdk_lib=kit/'sdk/target/lib'; stubs=[kit/'lib/stubs'/n for n in ('libSceAgc.so','libSceAgcDriver.so')]
    args=['-m','elf_x86_64','-pie','--eh-frame-hdr','-z','max-page-size=0x4000','-mllvm','-emulated-tls',*[place(x) for x in lk['script']],*[place(x) for x in lk['flags']],'--version-script',kit/'link/native/app-symbols.map','--exclude-libs=ALL','--defsym=fnmatch=sf5_fnmatch','--defsym=pathconf=sf5_pathconf','--gc-sections','-e','_start','--error-limit=0',f'-Map={dest}/candidate.map','-o',elf,kit/'obj/app_crt.o',*rt,*game,*stubs,*[place(x) for x in lk['inputs']],'--as-needed',*sorted(sdk_lib.glob('*.so')),'--hash-style=gnu']
    rsp=dest/'link.rsp'; rsp.write_text(''.join('"'+str(x).replace('\\','/').replace('"','\\"')+'"\n' for x in args))
    result=subprocess.run([str(tools/'ld.lld'),'@'+str(rsp)],capture_output=True,text=True)
    log=dest/'link_details.log'; log.write_text(result.stdout+result.stderr)
    if result.returncode:
        elf.unlink(missing_ok=True)
        print('LINK BLOCKED: linker diagnostics follow',flush=True)
        print((result.stdout+result.stderr)[:20000],flush=True)
        print(f'Full linker log: {log}',flush=True)
        return 2
    nm=subprocess.run([str(tools/'llvm-nm'),'-D','--undefined-only',str(elf)],capture_output=True,text=True,check=True).stdout
    (dest/'imports.txt').write_text(nm)
    exported=set((kit/'link/exported.txt').read_text().split())
    bad=[]
    weak=[]
    for line in nm.splitlines():
        parts=line.split()
        if len(parts)==2 and parts[1].split('@')[0] not in exported:
            if parts[0]=='U': bad.append(parts[1])
            elif parts[0] in ('w','v'): weak.append(parts[1])
    (dest/'unknown_weak_imports.txt').write_text('\n'.join(weak)+'\n')
    print(f'Unrecognized weak imports (not installation proof): {len(weak)}',flush=True)
    if bad:
        print('LINK PRODUCED ELF, BUT UNRECOGNIZED STRONG IMPORTS:',*bad,sep='\n')
        print('NOT SUITABLE FOR INSTALLATION')
        return 3
    symbols=subprocess.run([str(tools/'llvm-nm'),str(elf)],capture_output=True,text=True,check=True).stdout
    required=('sf5_fnmatch','sf5_pathconf','_ZN3hos15run_main_threadEmmmmmmm')
    defined={line.split()[-1] for line in symbols.splitlines() if len(line.split())>=3 and line.split()[-2] in ('T','t')}
    missing=[n for n in required if n not in defined]
    if missing:
        print('LINK AUDIT BLOCKED: required code missing:',*missing,sep='\n')
        return 4
    print('PASS: filesystem compatibility and guest entry code retained')
    if a.runtime_only:
        print('PASS RUNTIME-ONLY LINK AUDIT; game objects were not included.')
        return 0
    print('PASS ELF LINK AUDIT; native conversion/signing not attempted; startup safety gate remains enabled.')
    print(f'ELF: {elf} ({elf.stat().st_size} bytes)')
    return 0
if __name__=='__main__': sys.exit(main())
