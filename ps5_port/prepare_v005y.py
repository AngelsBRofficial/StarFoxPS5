#!/usr/bin/env python3
"""V0.0.5Y: V0.0.5X + splash do PS5 dispensada pelo runtime (vk_render.cpp: sceSystemServiceHideSplashScreen quando o jogo
desenha >= 100 draws num quadro, ou 45 s após o 1º quadro). Com sce_sys/pic1.dds a splash ficava por cima do jogo para
sempre. O pacote passa a levar icon0.png, pic0.dds e pic1.dds do usuário (ps5_port/v005h_template).
Log: loader_v005y.log."""
import sys, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005x as x  # noqa: F401  (cadeia h..x)
import prepare_v005w as w
import prepare_v005r as r
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005y'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v005y.o'
r.MEM_OBJ = p5.OUT / 'memory_v005y.o'
w.EXTRA.clear()
w.EXTRA.update({name: p5.OUT / f'{name}_v005y.o' for name in ('vk_render', 'menu', 'svc_fs')})

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005x.log', 'loader_v005y.log')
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
        sce = p5.OUT / 'PPSA99201/sce_sys'
        for name in ('pic0.dds', 'pic1.dds'):
            shutil.copyfile(p5.ROOT / 'ps5_port/v005h_template' / name, sce / name)
        print('PASS sce_sys: icon0.png, pic0.dds, pic1.dds', flush=True)
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
