#!/usr/bin/env python3
"""V0.0.5X: V0.0.5W + medição da abertura: svc_fs.cpp loga a cada ~1 s de leitura quantas leituras do game.nup, MB e tempo
esperando o disco (v005w: 7,6 s de tela preta carregando frontend.level — disco ou CPU?). Recompila também svc_fs.
Log: loader_v005x.log."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005w as w
import prepare_v005r as r
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005x'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v005x.o'
r.MEM_OBJ = p5.OUT / 'memory_v005x.o'
w.EXTRA.clear()
w.EXTRA.update({name: p5.OUT / f'{name}_v005x.o' for name in ('vk_render', 'menu', 'svc_fs')})

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005w.log', 'loader_v005x.log')
p5.source_text = source_text

if __name__ == '__main__':
    sdk = None
    for i, a in enumerate(sys.argv):
        if a == '--sdk' and i + 1 < len(sys.argv): sdk = Path(sys.argv[i + 1])
    if sdk is None: sys.exit('--sdk required')
    try:
        if not l.KERNEL_OBJ.exists(): raise RuntimeError('missing ' + str(l.KERNEL_OBJ))
        p.compile_hle_os(sdk)
        r.compile_memory(sdk)
        w.compile_extra(sdk)
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
