#!/usr/bin/env python3
"""V0.0.5P: V0.0.5O + fibras com troca de contexto própria (recomp/runtime/os/sf_fiber_x64.h) em vez de swapcontext, que mata
o app no PS5 (fiber_probe v4). fiber_probe2 (mesmo cabeçalho) passou no PS5: FINAL all-ok=1. Só hle_os.cpp (único usuário de
fibras) é recompilado e trocado no rsp; kernel_v005l.o e o resto são reaproveitados. Log: loader_v005p.log."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005o as o  # noqa: F401  (cadeia h..o; OUT=v005o)
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005p'
RT = p5.ROOT / 'recomp/runtime'
HLE_OS_OLD = str(p5.ROOT / 'build/ps5_runtime_v005f/hle_os.o')
HLE_OS_OBJ = p5.OUT / 'hle_os_v005p.o'

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005o.log', 'loader_v005p.log')
p5.source_text = source_text

_prev_replace = p5.replace_once
def replace_once(text, old, new):
    r = _prev_replace(text, old, new)
    if old.endswith('ps5_runtime_v005f/host_main.o'):   # mesmo rsp: trocar também o hle_os
        r = _prev_replace(r, HLE_OS_OLD, str(HLE_OS_OBJ))
    return r
p5.replace_once = replace_once

def compile_hle_os(sdk):
    kit = sdk.resolve() / 'kit'; tools = sdk.resolve() / 'tools/bin'
    p5.OUT.mkdir(parents=True, exist_ok=True)
    flags = [x.replace('{kit}', str(kit)) for x in json.loads((kit / 'kit.json').read_text())['target_flags']]
    HLE_OS_OBJ.unlink(missing_ok=True)
    p5.run([tools / 'clang', *flags, '-x', 'c++', '-std=c++17', '-O1', '-march=znver2', '-ffp-contract=off', '-fno-strict-aliasing',
            '-fwrapv', '-frtti', '-fexceptions', '-DSTARFOX_PS5=1', '-DIMGUI_USER_CONFIG=<os/menu_imconfig.h>', '-I' + str(RT),
            '-I' + str(RT / 'os'), '-isystem', RT / 'third_party', '-isystem', RT / 'third_party/imgui', '-c', RT / 'os/hle_os.cpp',
            '-o', HLE_OS_OBJ], p5.OUT / 'compile_hle_os.log')
    print('PASS hle_os.cpp (fibras sf_ctx_switch) compiled', flush=True)

if __name__ == '__main__':
    sdk = None
    for i, a in enumerate(sys.argv):
        if a == '--sdk' and i + 1 < len(sys.argv): sdk = Path(sys.argv[i + 1])
    if sdk is None: sys.exit('--sdk required')
    try:
        if not l.KERNEL_OBJ.exists(): raise RuntimeError('missing ' + str(l.KERNEL_OBJ))
        compile_hle_os(sdk)
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
