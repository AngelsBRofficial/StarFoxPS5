#!/usr/bin/env python3
"""AngelsBR V0.0.5G: native format audit. Does not install or enable guest startup."""
import argparse, collections, hashlib, re, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT/'build/ps5_link_v005f'
OUT = ROOT/'build/ps5_native_v005g'

def run(args, log=None):
    result = subprocess.run([str(x) for x in args], capture_output=True, text=True)
    if log: log.write_text(result.stdout+result.stderr)
    if result.returncode: raise RuntimeError(f'{args[0]} failed ({result.returncode}): {result.stderr[-4000:]}')
    return result.stdout

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--sdk',type=Path,required=True); a=ap.parse_args()
    kit=a.sdk.resolve()/'kit'; tools=a.sdk.resolve()/'tools/bin'
    OUT.mkdir(parents=True,exist_ok=True)
    src=OLD/'candidate-pie.elf'; rsp=OLD/'link.rsp'; oldmap=OLD/'candidate.map'
    pie=OUT/'normalized-pie.elf'; native=OUT/'candidate-native.elf'; fself=OUT/'candidate.fself'
    for f in (pie,native,fself): f.unlink(missing_ok=True)
    print('STARFOX PS5 RECOMP — ANGELSBR V0.0.5G NATIVE FORMAT AUDIT (NO INSTALL)',flush=True)
    print('Original ELF:',src,src.stat().st_size,flush=True)
    exported=set((kit/'link/exported.txt').read_text().split())
    expected=set((ROOT/'ps5_port/weak_dispatch_v005g.txt').read_text().split())
    def imports(file):
        lines=run([tools/'llvm-nm','-D','--undefined-only',file]).splitlines()
        return [(k,n.split('@')[0]) for l in lines if len(l.split())==2 for k,n in [l.split()]]
    pairs=imports(src); strong={n for k,n in pairs if k=='U' and n not in exported}; weak={n for k,n in pairs if k in ('w','v') and n not in exported}
    if strong: raise RuntimeError(f'Unknown strong imports: {sorted(strong)[:30]}')
    if weak!=expected:
        (OUT/'weak_diff.txt').write_text('Unexpected:\n'+'\n'.join(sorted(weak-expected))+'\nMissing:\n'+'\n'.join(sorted(expected-weak))+'\n')
        raise RuntimeError('Weak symbol set differs from runtime baseline; see weak_diff.txt')
    print(f'PASS exact weak symbol set: {len(weak)}',flush=True)
    sections=run(['readelf','-SW',src]); m=re.search(r'\]\s+\.data\.rel\.ro\s+\S+\s+([0-9a-fA-F]+)\s+\S+\s+([0-9a-fA-F]+)',sections)
    if not m: raise RuntimeError('No .data.rel.ro section')
    start,size=(int(x,16) for x in m.groups()); found=collections.Counter()
    # Validate dynamic relocation use, not merely the number of undefined weak symbols.
    for line in run(['readelf','-rW',src]).splitlines():
        s=line.split()
        if len(s)<5 or s[4] not in weak: continue
        addr=int(s[0],16)
        if s[2]!='R_X86_64_64' or s[5:]!=['+','0'] or not start<=addr<=start+size-8:
            raise RuntimeError('Unexpected weak relocation: '+line)
        found[s[4]]+=1
    if set(found)!=weak or any(n!=1 for n in found.values()): raise RuntimeError('Unexpected weak relocation coverage')
    print(f'PASS {sum(found.values())} zero-addend pointer relocations in .data.rel.ro',flush=True)
    # Keep original V0.0.5F files untouched. Scope normalization to the observed baseline.
    mapfile=kit/'link/native/app-symbols.map'; newmap=OUT/'app-symbols.map'; txt=mapfile.read_text()
    if txt.count('_Zd*;')!=1: raise RuntimeError('Unexpected SDK visibility script')
    newmap.write_text(txt.replace('_Zd*;', '_Zd*;\n        fnmatch;\n        pathconf;'))
    data=rsp.read_text()
    for before,after in ((src,pie),(oldmap,OUT/'normalized.map'),(mapfile,newmap)):
        if str(before) not in data: raise RuntimeError(f'Expected response file path missing: {before}')
        data=data.replace(str(before),str(after))
    data+=''.join(f'"--defsym={n}=0"\n' for n in sorted(weak))
    newrsp=OUT/'normalize.rsp'; newrsp.write_text(data)
    run([tools/'ld.lld','@'+str(newrsp)],OUT/'relink_details.log')
    remaining=[(k,n) for k,n in imports(pie) if n not in exported]
    if remaining: raise RuntimeError(f'Unknown imports remain: {remaining[:20]}')
    print('PASS relink: no unknown dynamic imports',flush=True)
    run([tools/'ps5-native-tool','link','--in',pie,'--out',native,'--stub-dir',kit/'sdk/target/lib','--stub',kit/'lib/stubs/libSceAgc.so','--stub',kit/'lib/stubs/libSceAgcDriver.so','--module-sdk','0x02000009','--companion-sdk','0x08050001','--file-name','eboot.elf'],OUT/'conversion_details.log')
    print(f'PASS native ELF conversion: {native.stat().st_size} bytes',flush=True)
    run([tools/'ps5-native-tool','self','--sign','--in',native,'--out',fself,'--magic','0x1D3D154F'],OUT/'fself_details.log')
    report=run([tools/'ps5-native-tool','self','--inspect','--file',fself],OUT/'inspect.txt')
    print(report,end='')
    if not re.search(r'^integrity:\s+valid\s*$',report,re.M): raise RuntimeError('FSELF integrity not confirmed')
    h=hashlib.sha256()
    with fself.open('rb') as f:
        for chunk in iter(lambda:f.read(4*1024*1024),b''): h.update(chunk)
    print(f'PASS FSELF format: {fself.stat().st_size} bytes SHA256={h.hexdigest()}')
    print('AUDIT ONLY — guest startup gate unchanged; do not install candidate.fself.')
if __name__=='__main__':
    try: main()
    except Exception as e:
        print(f'BLOCKED: {e}',file=sys.stderr); sys.exit(2)
