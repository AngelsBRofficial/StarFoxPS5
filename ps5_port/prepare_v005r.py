#!/usr/bin/env python3
"""V0.0.5R: V0.0.5Q + commit preguiçoso da memória do jogo no PS5 (memory.cpp: mem_commit_lazy só registra, mem_fault
compromete 64 KiB no 1º acesso; host_main.cpp: handler SIGSEGV/SIGBUS). Validado pela fault_probe no PS5. No v005q o jogo
comprometia 9,67 GB de memória direta de uma vez e parava em _out_of_memory. Recompila hle_os.cpp e memory.cpp (e host_main,
como sempre). Log: loader_v005r.log."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005q as q  # noqa: F401  (cadeia h..q)
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005r'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v005r.o'
RT = p5.ROOT / 'recomp/runtime'
MEM_OLD = str(p5.ROOT / 'build/ps5_runtime_v005f/memory.o')
MEM_OBJ = p5.OUT / 'memory_v005r.o'

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005q.log', 'loader_v005r.log')
p5.source_text = source_text

_prev_replace = p5.replace_once
def replace_once(text, old, new):
    r = _prev_replace(text, old, new)
    if old.endswith('ps5_runtime_v005f/host_main.o'):   # mesmo rsp: trocar também o memory.o
        r = _prev_replace(r, MEM_OLD, str(MEM_OBJ))
    return r
p5.replace_once = replace_once

def compile_memory(sdk):
    kit = sdk.resolve() / 'kit'; tools = sdk.resolve() / 'tools/bin'
    p5.OUT.mkdir(parents=True, exist_ok=True)
    flags = [x.replace('{kit}', str(kit)) for x in json.loads((kit / 'kit.json').read_text())['target_flags']]
    MEM_OBJ.unlink(missing_ok=True)
    p5.run([tools / 'clang', *flags, '-x', 'c++', '-std=c++17', '-O1', '-march=znver2', '-ffp-contract=off', '-fno-strict-aliasing',
            '-fwrapv', '-frtti', '-fexceptions', '-DSTARFOX_PS5=1', '-DIMGUI_USER_CONFIG=<os/menu_imconfig.h>', '-I' + str(RT),
            '-I' + str(RT / 'os'), '-isystem', RT / 'third_party', '-isystem', RT / 'third_party/imgui', '-c', RT / 'os/memory.cpp',
            '-o', MEM_OBJ], p5.OUT / 'compile_memory.log')
    print('PASS memory.cpp (commit preguiçoso PS5) compiled', flush=True)

if __name__ == '__main__':
    sdk = None
    for i, a in enumerate(sys.argv):
        if a == '--sdk' and i + 1 < len(sys.argv): sdk = Path(sys.argv[i + 1])
    if sdk is None: sys.exit('--sdk required')
    try:
        if not l.KERNEL_OBJ.exists(): raise RuntimeError('missing ' + str(l.KERNEL_OBJ))
        p.compile_hle_os(sdk)
        compile_memory(sdk)
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
