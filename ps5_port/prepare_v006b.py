#!/usr/bin/env python3
"""V0.0.6B: V0.0.6A + cortes do preto da abertura (estudo do log v005z): (1) runtime.cpp: tabela de despacho cresce em
dobro (reserve(size+1) copiava 311 mil entradas a cada função nativa: 0,84 s) e o cache só é limpo se usado;
(2) loader.cpp: módulos lidos com pread em blocos de 8 MiB, 4 fatias em paralelo (fread único: ~93 MB/s, 3,75 s);
(3) host_main.cpp: log só no arquivo no PS5 (stderr = klog lento); (4) memory.cpp: commit preguiçoso em blocos de
2 MiB (como o PC) com recuo para 64 KiB. V0.0.6A fica intacto em build/ps5_loader_v006a. Log: loader_v006b.log."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v006a as a  # noqa: F401  (cadeia h..6a)
import prepare_v005w as w
import prepare_v005r as r
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v006b'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v006b.o'
r.MEM_OBJ = p5.OUT / 'memory_v006b.o'
w.EXTRA.clear()
w.EXTRA.update({name: p5.OUT / f'{name}_v006b.o' for name in ('vk_render', 'menu', 'svc_fs', 'loader')})
RT = p5.ROOT / 'recomp/runtime'
RUNTIME_OBJ = p5.OUT / 'runtime_v006b.o'

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v006a.log', 'loader_v006b.log')
p5.source_text = source_text

_prev_replace = p5.replace_once
def replace_once(text, old, new):
    res = _prev_replace(text, old, new)
    if old.endswith('ps5_runtime_v005f/host_main.o'):   # mesmo rsp: trocar também runtime.o
        res = _prev_replace(res, str(p5.ROOT / 'build/ps5_runtime_v005f/runtime.o'), str(RUNTIME_OBJ))
    return res
p5.replace_once = replace_once

def compile_runtime(sdk):
    kit = sdk.resolve() / 'kit'; tools = sdk.resolve() / 'tools/bin'
    p5.OUT.mkdir(parents=True, exist_ok=True)
    flags = [x.replace('{kit}', str(kit)) for x in json.loads((kit / 'kit.json').read_text())['target_flags']]
    RUNTIME_OBJ.unlink(missing_ok=True)
    p5.run([tools / 'clang', *flags, '-x', 'c++', '-std=c++17', '-O1', '-march=znver2', '-ffp-contract=off',
            '-fno-strict-aliasing', '-fwrapv', '-frtti', '-fexceptions', '-DSTARFOX_PS5=1',
            '-DIMGUI_USER_CONFIG=<os/menu_imconfig.h>', '-I' + str(RT), '-I' + str(RT / 'os'), '-isystem',
            RT / 'third_party', '-isystem', RT / 'third_party/imgui', '-c', RT / 'runtime.cpp', '-o', RUNTIME_OBJ],
           p5.OUT / 'compile_runtime.log')
    print('PASS runtime.cpp compiled', flush=True)

if __name__ == '__main__':
    import shutil
    sdk = None
    for i, arg in enumerate(sys.argv):
        if arg == '--sdk' and i + 1 < len(sys.argv): sdk = Path(sys.argv[i + 1])
    if sdk is None: sys.exit('--sdk required')
    try:
        if not l.KERNEL_OBJ.exists(): raise RuntimeError('missing ' + str(l.KERNEL_OBJ))
        p.compile_hle_os(sdk)
        r.compile_memory(sdk)
        w.compile_extra(sdk)
        compile_runtime(sdk)
        p5.main()
        sce = p5.OUT / 'PPSA99201/sce_sys'
        for name in ('pic0.dds', 'pic1.dds'):
            shutil.copyfile(p5.ROOT / 'ps5_port/v005h_template' / name, sce / name)
        print('PASS sce_sys: icon0.png, pic0.dds, pic1.dds', flush=True)
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
