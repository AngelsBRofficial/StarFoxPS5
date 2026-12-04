#!/usr/bin/env python3
"""Build a module-loading checkpoint from the audited V0.0.5G link; no guest execution."""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path
from build_game_objects import check_module, ORDER
ROOT=Path(__file__).resolve().parents[1]
RT=ROOT/'recomp/runtime'; OLD=ROOT/'build/ps5_native_v005g'; OUT=ROOT/'build/ps5_loader_v005h'
BASES={'main':0x7104000000,'subsdk0':0x7120000000,'subsdk1':0x7122000000,'subsdk2':0x7126000000,'subsdk3':0x7130000000,'sdk':0x7140000000}

def replace_once(text,old,new):
    if text.count(old)!=1: raise RuntimeError('Unexpected source/response layout: '+old[:100])
    return text.replace(old,new)

def source_text(text):
    text=replace_once(text, 'int main(int argc, char** argv) {', '''int main(int argc, char** argv) {
#ifdef STARFOX_PS5
    mkdir("/data/starfox-ps5", 0777);
    if (FILE* marker = fopen("/data/starfox-ps5/loader_v005h.log", "w")) {
        fputs("STARFOX PS5 RECOMP ANGELSBR V0.0.5H: native main reached\\n", marker);
        fflush(marker); fclose(marker);
    }
#endif''')
    text=replace_once(text,'logpath = "/data/starfox-ps5/recomp_run.log";', 'logpath = "/data/starfox-ps5/loader_v005h.log";')
    text=replace_once(text, 'g_logfile = fopen(logpath.c_str(), "w");\n    journal_systeme();', 'g_logfile = fopen(logpath.c_str(), "a");\n    journal_systeme();')
    text=replace_once(text, '''    // Audit build only. Volatile read keeps the real startup branch in the
    // object for link validation, even at -O1. No unlock interface is exposed.
    static volatile unsigned ps5_link_audit_hold = 1;
    if (ps5_link_audit_hold) {
        HLOG("main", "BLOCKED: V0.0.5F link audit; no game execution");
        for (;;) sceKernelUsleep(1000000);
    }''', '''    HLOG("main", "V0.0.5H BEGIN actual module loading (no guest calls)");''')
    text=replace_once(text,'    load_modules(manifest);', '''    load_modules(manifest);
#ifdef STARFOX_PS5
    static volatile unsigned ps5_loader_hold = 1;
    if (ps5_loader_hold) {
        HLOG("main", "V0.0.5H loaded %zu modules; sorting registered functions", g_modules.size());
        rt_dispatch_finalize();
        uint64_t entry = find_export("_ZN2nn4init5StartEmmPFvvES2_S2_");
        HLOG("main", "dispatch functions=%zu entry=%#llx available=%d", rt_dispatch_table().size(),
             (unsigned long long)entry, entry && rt_lookup(entry) ? 1 : 0);
        if (g_modules.size() == 6 && entry && rt_lookup(entry))
            HLOG("main", "PASS V0.0.5H MODULE LOAD AND ENTRY LOOKUP; guest NOT executed");
        else HLOG("main", "BLOCKED V0.0.5H: module count or entry lookup");
        HLOG("main", "HOLD READY: close manually from PS5 menu");
        for (;;) sceKernelUsleep(1000000);
    }
#endif''')
    text=replace_once(text,'    if (!g_crashing++) {\n        print_guest_state();','''#ifdef STARFOX_PS5
    HLOG("PANIC", "V0.0.5H stopping before automatic exit; close manually");
    for (;;) sceKernelUsleep(1000000);
#endif
    if (!g_crashing++) {
        print_guest_state();''')
    return text

def run(args, logfile):
    r=subprocess.run([str(x) for x in args],capture_output=True,text=True)
    logfile.write_text(r.stdout+r.stderr)
    if r.returncode: raise RuntimeError(f'{args[0]} failed ({r.returncode}); see {logfile}: {r.stderr[-2000:]}')
    return r.stdout

def make_manifest(game):
    from build_game_objects import EXPECTED
    src=game/'recomp/build/full/manifest.txt'; entries={}; rom=[]; nup=0
    for line in src.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip() or line.startswith('#'): continue
        t=line.split(maxsplit=5)
        if t[0] in BASES:
            if len(t)!=6 or t[0] in entries: raise ValueError('invalid module line')
            v=tuple(int(x,0) for x in t[1:5]); name=t[0]
            if v!=(BASES[name],*EXPECTED[name]): raise ValueError('unexpected module layout '+name)
            check_module(game,name)
            entries[name]=f'{name} '+ ' '.join(t[1:5])+f' /app0/work/{name}.bin'
        elif t[0]=='nup': nup+=1
        elif t[0]=='romfs':
            s=line.split(maxsplit=3)
            if len(s)!=4 or s[3] not in ('data.zip','veclipse_build.cvar'): raise ValueError('unexpected romfs entry')
            if int(s[1],0)<0 or int(s[2],0)<=0: raise ValueError('invalid romfs range')
            rom.append(s)
        else: raise ValueError('unexpected manifest entry '+t[0])
    if set(entries)!=set(BASES) or nup!=1 or {x[3] for x in rom}!={'data.zip','veclipse_build.cvar'} or len(rom)!=2: raise ValueError('manifest incomplete')
    # ROMFS is not opened in this checkpoint. Do not transfer the original NUP yet.
    return '# V0.0.5H loader checkpoint; ROMFS path reserved for future integration\n'+'\n'.join(entries[x] for x in BASES)+'\nnup /data/starfox-ps5/game.nup\n'+'\n'.join(' '.join(x) for x in rom)+'\n'

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--sdk',type=Path,required=True); p.add_argument('--game',type=Path); p.add_argument('--runtime-only',action='store_true'); a=p.parse_args()
    if not a.runtime_only and not a.game: p.error('--game required')
    kit=a.sdk.resolve()/'kit'; tools=a.sdk.resolve()/'tools/bin'; OUT.mkdir(parents=True,exist_ok=True)
    manifest=None if a.runtime_only else make_manifest(a.game.resolve())
    print('STARFOX PS5 RECOMP — ANGELSBR V0.0.5H LOADER CHECKPOINT',flush=True)
    src=OUT/'host_main_v005h.cpp'; src.write_text(source_text((RT/'os/host_main.cpp').read_text()))
    flags=[x.replace('{kit}',str(kit)) for x in json.loads((kit/'kit.json').read_text())['target_flags']]
    obj=OUT/'host_main_v005h.o'; pie=OUT/'loader-pie.elf'; native=OUT/'loader-native.elf'; fself=OUT/'loader.fself'
    for q in (obj,pie,native,fself): q.unlink(missing_ok=True)
    run([tools/'clang',*flags,'-x','c++','-std=c++17','-O1','-march=znver2','-ffp-contract=off','-fno-strict-aliasing','-fwrapv','-frtti','-fexceptions','-DSTARFOX_PS5=1','-DIMGUI_USER_CONFIG=<os/menu_imconfig.h>','-I'+str(RT),'-I'+str(RT/'os'),'-isystem',RT/'third_party','-isystem',RT/'third_party/imgui','-c',src,'-o',obj],OUT/'compile.log')
    print('PASS host_main loader checkpoint compiled',flush=True)
    rsp=(OLD/'normalize.rsp').read_text()
    for before,after in ((ROOT/'build/ps5_runtime_v005f/host_main.o',obj),(OLD/'normalized-pie.elf',pie),(OLD/'normalized.map',OUT/'loader.map')): rsp=replace_once(rsp,str(before),str(after))
    if not a.runtime_only:
        for name,n in {'subsdk3':2,'subsdk0':3,'subsdk1':12,'subsdk2':6,'sdk':37,'main':848}.items():
            d=ROOT/'recomp/build/full'/name
            paths=[Path(x) for x in (d/'objs.txt').read_text().splitlines() if x.strip()]
            if len(paths)!=n: raise RuntimeError('wrong object count '+name)
            for q in paths:
                if not q.is_absolute(): q=d/q
                if str(q) not in rsp and str(d/q.name) not in rsp: raise RuntimeError('object missing from response '+str(q))
    (OUT/'loader.rsp').write_text(rsp)
    run([tools/'ld.lld','@'+str(OUT/'loader.rsp')],OUT/'link.log')
    exported=set((kit/'link/exported.txt').read_text().split()); syms=run([tools/'llvm-nm','-D','--undefined-only',pie],OUT/'imports.txt')
    unknown=[l for l in syms.splitlines() if len(l.split())==2 and l.split()[-1].split('@')[0] not in exported]
    if unknown: raise RuntimeError('unknown dynamic imports: '+str(unknown[:20]))
    print('PASS relink: no unknown dynamic imports',flush=True)
    run([tools/'ps5-native-tool','link','--in',pie,'--out',native,'--stub-dir',kit/'sdk/target/lib','--stub',kit/'lib/stubs/libSceAgc.so','--stub',kit/'lib/stubs/libSceAgcDriver.so','--module-sdk','0x02000009','--companion-sdk','0x08050001','--file-name','eboot.elf'],OUT/'conversion.log')
    run([tools/'ps5-native-tool','self','--sign','--in',native,'--out',fself,'--magic','0x1D3D154F'],OUT/'fself.log')
    inspect=run([tools/'ps5-native-tool','self','--inspect','--file',fself],OUT/'inspect.txt'); print(inspect,end='')
    if not re.search(r'^integrity:\s+valid\s*$',inspect,re.M): raise RuntimeError('integrity not valid')
    if a.runtime_only: print('PASS runtime-only conversion; no install output'); return
    stage=OUT/'PPSA99201'
    if stage.exists(): raise RuntimeError('Stage exists; rename it before rebuilding: '+str(stage))
    needed=fself.stat().st_size+sum((a.game.resolve()/'work'/(name+'.bin')).stat().st_size for name in BASES)+8*1024*1024
    if shutil.disk_usage(OUT).free < needed: raise RuntimeError('Insufficient free disk space for staging')
    final=stage; stage=OUT/'PPSA99201.incomplete'
    if stage.exists(): raise RuntimeError('Previous incomplete staging exists; inspect and rename it: '+str(stage))
    stage.mkdir(); (stage/'work').mkdir(); (stage/'sce_module').mkdir(); (stage/'sce_sys').mkdir()
    shutil.copyfile(fself,stage/'eboot.bin'); shutil.copyfile(kit/'title/sce_module/libc.prx',stage/'sce_module/libc.prx')
    for name in ('icon0.png','param.json'): shutil.copyfile(ROOT/'ps5_port/v005h_template'/name,stage/'sce_sys'/name)
    (stage/'manifest.txt').write_text(manifest)
    for name in BASES:
        path=a.game.resolve()/'work'/(name+'.bin'); shutil.copyfile(path,stage/'work'/path.name)
    (stage/'recomp.ini').write_text('[display]\nresolution = 1080\nrefresh_rate = 60\ndlss = off\nfsr = off\n')
    stage.rename(final)
    print('PASS STAGE: '+str(final),flush=True)
    print('LOADER CHECKPOINT ONLY — no guest execution; no NUP or shaders copied. Close manually.')
if __name__=='__main__':
    try: main()
    except Exception as e: print('BLOCKED:',e,file=sys.stderr); sys.exit(2)
