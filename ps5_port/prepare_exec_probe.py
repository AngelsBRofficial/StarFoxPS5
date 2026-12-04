#!/usr/bin/env python3
"""Build the executable-memory probe eboot (ps5_port/tests/exec_probe.cpp) -> build/ps5_execprobe/PPSA99201.
Recipe copied from build_diagnostic.py, but links ONLY the probe (no runtime, no game code)."""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/ps5_execprobe'

def run(args):
    args = list(map(str, args)); print('+', ' '.join(args[:6]), flush=True)
    r = subprocess.run(args, text=True, capture_output=True)
    if r.returncode: raise RuntimeError(f'{args[0]} failed:\n{r.stdout}{r.stderr}')
    return r.stdout

def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('--sdk', required=True, type=Path)
    ap.add_argument('--src', default='exec_probe.cpp'); ap.add_argument('--tag', default=''); a = ap.parse_args()
    sdk = a.sdk.resolve(); kit = sdk / 'kit'; tools = sdk / 'tools/bin'
    OUT = ROOT / ('build/ps5_execprobe' + a.tag)
    if OUT.exists(): raise RuntimeError('Output exists; rename or delete it yourself: ' + str(OUT))
    OUT.mkdir(parents=True)
    manifest = json.loads((kit / 'kit.json').read_text()); place = lambda s: s.replace('{kit}', str(kit))
    flags = [place(f) for f in manifest['target_flags']]
    obj = OUT / 'exec_probe.o'
    run([tools / 'clang', *flags, '-x', 'c++', '-std=c++17', '-march=znver2', '-O1', '-fno-strict-aliasing', '-fwrapv',
         '-c', ROOT / 'ps5_port/tests' / a.src, '-o', obj])
    print('PASS compiled', flush=True)
    sdk_lib = kit / 'sdk/target/lib'; stubs = [kit / 'lib/stubs' / n for n in ('libSceAgc.so', 'libSceAgcDriver.so')]; lk = manifest['link']
    elf = OUT / 'probe-pie.elf'
    args = ['-m', 'elf_x86_64', '-pie', '--eh-frame-hdr', '-z', 'max-page-size=0x4000', '-mllvm', '-emulated-tls',
            *[place(x) for x in lk['script']], *[place(x) for x in lk['flags']], '--version-script', kit / 'link/native/app-symbols.map',
            '--exclude-libs=ALL', '--gc-sections', '-e', '_start', f'-Map={OUT}/probe.map', '-o', elf, kit / 'obj/app_crt.o', obj,
            *stubs, *[place(x) for x in lk['inputs']], '--as-needed', *sorted(sdk_lib.glob('*.so')), '--hash-style=gnu']
    rsp = OUT / 'probe.rsp'
    def link(extra=()):
        rsp.write_text(''.join('"' + str(x).replace('\\', '/').replace('"', '\\"') + '"\n' for x in [*args, *extra]))
        run([tools / 'ld.lld', '@' + str(rsp)])
    def imports():
        return [l.split() for l in run([tools / 'llvm-nm', '-D', '--undefined-only', elf]).splitlines() if len(l.split()) == 2]
    link(); exported = set((kit / 'link/exported.txt').read_text().split())
    weak = [n.split('@')[0] for k, n in imports() if k in ('w', 'v') and n.split('@')[0] not in exported]
    if weak: link([f'--defsym={n}=0' for n in weak])
    bad = [n for k, n in imports() if k == 'U' and n.split('@')[0] not in exported]
    if bad: raise RuntimeError(f'Unresolved imports: {bad}')
    print('PASS link: no unresolved imports', flush=True)
    native = OUT / 'probe-native.elf'; fself = OUT / 'probe.fself'
    run([tools / 'ps5-native-tool', 'link', '--in', elf, '--out', native, '--stub-dir', sdk_lib, '--stub', stubs[0], '--stub', stubs[1],
         '--module-sdk', '0x02000009', '--companion-sdk', '0x08050001', '--file-name', 'eboot.elf'])
    run([tools / 'ps5-native-tool', 'self', '--sign', '--in', native, '--out', fself, '--magic', '0x1D3D154F'])
    insp = run([tools / 'ps5-native-tool', 'self', '--inspect', '--file', fself])
    if not re.search(r'^integrity:\s+valid\s*$', insp, re.M): raise RuntimeError('integrity not valid')
    stage = OUT / 'PPSA99201'; tmp = OUT / 'PPSA99201.incomplete'
    tmp.mkdir(); (tmp / 'sce_module').mkdir(); (tmp / 'sce_sys').mkdir()
    shutil.copyfile(fself, tmp / 'eboot.bin'); shutil.copyfile(kit / 'title/sce_module/libc.prx', tmp / 'sce_module/libc.prx')
    for n in ('icon0.png', 'param.json'): shutil.copyfile(ROOT / 'ps5_port/v005h_template' / n, tmp / 'sce_sys' / n)
    tmp.rename(stage)
    print(f'PASS EXEC PROBE: eboot.bin={(stage/"eboot.bin").stat().st_size/2**20:.2f} MiB -> {stage}')
    print('NAO testado no PS5. Log no PS5: /data/starfox-ps5/exec_probe.log')

if __name__ == '__main__':
    try: main()
    except Exception as e: print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
