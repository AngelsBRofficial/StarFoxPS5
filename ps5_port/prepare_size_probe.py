#!/usr/bin/env python3
"""Size-bisection probe (V0.0.5K): relink the V0.0.5H host_main with only a SUBSET of the
recompiled game objects. Goal: learn whether the PS5 reaches main() (marker log) at smaller sizes.
Stages only eboot.bin + sce_module + sce_sys (no work/, no manifest): the guest is never loaded.
Never touches build/ps5_loader_v005h. Uses the host_main_v005h.o already compiled by prepare_v005h.py.

Examples (Ubuntu, from /mnt/d/StarFoxPS5):
  python3 ps5_port/prepare_size_probe.py --sdk "$HOME/starfox-ps5-kit" --tag A --keep sdk,subsdk0,subsdk1,subsdk2,subsdk3
  python3 ps5_port/prepare_size_probe.py --sdk "$HOME/starfox-ps5-kit" --tag B --keep none
"""
import argparse, json, re, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_v005h import run, replace_once, ROOT, OLD, BASES

H5=ROOT/'build/ps5_loader_v005h'
MODS=['main','sdk','subsdk0','subsdk1','subsdk2','subsdk3']

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--sdk',type=Path,required=True)
    p.add_argument('--tag',required=True,help='output suffix, e.g. A -> build/ps5_probe_A')
    p.add_argument('--keep',required=True,help="comma list of modules to keep, or 'none'")
    p.add_argument('--main-objs',type=int,default=0,help='with main in --keep: keep only the first N main objects (0 = all)')
    p.add_argument('--no-gc',action='store_true',help='replace --gc-sections by --no-gc-sections (needed when main_dispatch is dropped, else unreferenced main code is discarded)')
    a=p.parse_args()
    keep=set() if a.keep=='none' else set(a.keep.split(','))
    if not keep<=set(MODS): p.error('unknown module in --keep')
    obj=H5/'host_main_v005h.o'
    if not obj.exists(): raise RuntimeError('missing '+str(obj)+' (run prepare_v005h.py first)')
    kit=a.sdk.resolve()/'kit'; tools=a.sdk.resolve()/'tools/bin'
    out=ROOT/('build/ps5_probe_'+a.tag); stage=out/'PPSA99201'
    if out.exists(): raise RuntimeError('Output exists; rename or delete it yourself: '+str(out))
    out.mkdir(parents=True)
    pie=out/'probe-pie.elf'; native=out/'probe-native.elf'; fself=out/'probe.fself'
    rsp=(OLD/'normalize.rsp').read_text()
    for before,after in ((ROOT/'build/ps5_runtime_v005f/host_main.o',obj),(OLD/'normalized-pie.elf',pie),(OLD/'normalized.map',out/'probe.map')):
        rsp=replace_once(rsp,str(before),str(after))
    if a.no_gc:   # size probe only: calls into dropped main objects resolve to 0; guest is never executed
        rsp=replace_once(rsp,'"--gc-sections"','"--no-gc-sections"\n"--unresolved-symbols=ignore-all"')
    lines=rsp.split('\n'); res=[]; seen={m:0 for m in MODS}; kept={m:0 for m in MODS}
    for ln in lines:
        s=ln.strip().strip('"')
        m=re.match(r'.*/recomp/build/full/(main|sdk|subsdk[0-3])/[^/]+\.o$',s)
        if not m: res.append(ln); continue
        mod=m.group(1); seen[mod]+=1
        if mod not in keep: continue
        if mod=='main' and a.main_objs:
            if s.endswith('main_dispatch.o') or kept[mod]>=a.main_objs: continue
        kept[mod]+=1; res.append(ln)
    print('objects kept/total:',{m:f'{kept[m]}/{seen[m]}' for m in MODS},flush=True)
    (out/'probe.rsp').write_text('\n'.join(res))
    run([tools/'ld.lld','@'+str(out/'probe.rsp')],out/'link.log')
    if a.no_gc:   # pass 2: turn the guest-function imports left by dropped objects into defsym=0 (like the 5719 weak ones)
        und=run([tools/'llvm-nm','-D','--undefined-only',pie],out/'imports_pass1.txt')
        ex0=set((kit/'link/exported.txt').read_text().split())
        miss=sorted({l.split()[-1].split('@')[0] for l in und.splitlines() if len(l.split())==2 and l.split()[-1].split('@')[0] not in ex0})
        print('unknown imports (guest fns + weak RADV kept by --no-gc) resolved to 0:',len(miss),flush=True)
        txt=(out/'probe.rsp').read_text().replace('"--unresolved-symbols=ignore-all"\n','')
        (out/'probe.rsp').write_text(txt+'\n'+'\n'.join(f'"--defsym={x}=0"' for x in miss))
        pie.unlink(); run([tools/'ld.lld','@'+str(out/'probe.rsp')],out/'link2.log')
    print('PASS link (see link.log); PIE bytes:',pie.stat().st_size,flush=True)
    exported=set((kit/'link/exported.txt').read_text().split()); syms=run([tools/'llvm-nm','-D','--undefined-only',pie],out/'imports.txt')
    unknown=[l for l in syms.splitlines() if len(l.split())==2 and l.split()[-1].split('@')[0] not in exported]
    if unknown: raise RuntimeError('unknown dynamic imports: '+str(unknown[:20]))
    print('PASS no unknown dynamic imports',flush=True)
    run([tools/'ps5-native-tool','link','--in',pie,'--out',native,'--stub-dir',kit/'sdk/target/lib','--stub',kit/'lib/stubs/libSceAgc.so','--stub',kit/'lib/stubs/libSceAgcDriver.so','--module-sdk','0x02000009','--companion-sdk','0x08050001','--file-name','eboot.elf'],out/'conversion.log')
    run([tools/'ps5-native-tool','self','--sign','--in',native,'--out',fself,'--magic','0x1D3D154F'],out/'fself.log')
    insp=run([tools/'ps5-native-tool','self','--inspect','--file',fself],out/'inspect.txt'); print(insp,end='')
    if not re.search(r'^integrity:\s+valid\s*$',insp,re.M): raise RuntimeError('integrity not valid')
    tmp=out/'PPSA99201.incomplete'; tmp.mkdir(); (tmp/'sce_module').mkdir(); (tmp/'sce_sys').mkdir()
    shutil.copyfile(fself,tmp/'eboot.bin'); shutil.copyfile(kit/'title/sce_module/libc.prx',tmp/'sce_module/libc.prx')
    for n in ('icon0.png','param.json'): shutil.copyfile(ROOT/'ps5_port/v005h_template'/n,tmp/'sce_sys'/n)
    tmp.rename(stage)
    print(f'PASS PROBE {a.tag}: eboot.bin={ (stage/"eboot.bin").stat().st_size/2**20:.1f} MiB -> {stage}')
    print('Se main() for alcancado, /data/starfox-ps5/loader_v005h.log tera a linha "native main reached"; depois fecha manualmente. NAO foi testado no PS5.')

if __name__=='__main__':
    try: main()
    except Exception as e: print('BLOCKED:',e,file=sys.stderr); sys.exit(2)
