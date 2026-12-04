#!/usr/bin/env python3
"""V0.0.5W: V0.0.5V + abertura: (1) vk_render.cpp grava pipelines.ok no PS5 após preparar todos os shaders (sem launcher
no PS5), então as aberturas seguintes criam os shaders no 1º uso (v005v: 2380 preparados em ~4,7 s a cada abertura);
(2) menu.cpp: aviso "Settings F1" não aparece no PS5. Recompila hle_os, memory, vk_render, menu (e host_main).
Log: loader_v005w.log."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005v as v  # noqa: F401  (cadeia h..v)
import prepare_v005r as r
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005w'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v005w.o'
r.MEM_OBJ = p5.OUT / 'memory_v005w.o'
RT = p5.ROOT / 'recomp/runtime'
EXTRA = {name: p5.OUT / f'{name}_v005w.o' for name in ('vk_render', 'menu')}

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005v.log', 'loader_v005w.log')
p5.source_text = source_text

_prev_replace = p5.replace_once
def replace_once(text, old, new):
    res = _prev_replace(text, old, new)
    if old.endswith('ps5_runtime_v005f/host_main.o'):   # mesmo rsp: trocar vk_render.o e menu.o
        for name, obj in EXTRA.items():
            res = _prev_replace(res, str(p5.ROOT / f'build/ps5_runtime_v005f/{name}.o'), str(obj))
    return res
p5.replace_once = replace_once

def compile_extra(sdk):
    kit = sdk.resolve() / 'kit'; tools = sdk.resolve() / 'tools/bin'
    p5.OUT.mkdir(parents=True, exist_ok=True)
    flags = [x.replace('{kit}', str(kit)) for x in json.loads((kit / 'kit.json').read_text())['target_flags']]
    for name, obj in EXTRA.items():
        obj.unlink(missing_ok=True)
        p5.run([tools / 'clang', *flags, '-x', 'c++', '-std=c++17', '-O1', '-march=znver2', '-ffp-contract=off',
                '-fno-strict-aliasing', '-fwrapv', '-frtti', '-fexceptions', '-DSTARFOX_PS5=1',
                '-DIMGUI_USER_CONFIG=<os/menu_imconfig.h>', '-I' + str(RT), '-I' + str(RT / 'os'), '-isystem',
                RT / 'third_party', '-isystem', RT / 'third_party/imgui', '-c', RT / f'os/{name}.cpp', '-o', obj],
               p5.OUT / f'compile_{name}.log')
        print(f'PASS {name}.cpp compiled', flush=True)

if __name__ == '__main__':
    sdk = None
    for i, a in enumerate(sys.argv):
        if a == '--sdk' and i + 1 < len(sys.argv): sdk = Path(sys.argv[i + 1])
    if sdk is None: sys.exit('--sdk required')
    try:
        if not l.KERNEL_OBJ.exists(): raise RuntimeError('missing ' + str(l.KERNEL_OBJ))
        p.compile_hle_os(sdk)
        r.compile_memory(sdk)
        compile_extra(sdk)
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
