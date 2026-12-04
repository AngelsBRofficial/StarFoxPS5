#!/usr/bin/env python3
"""V0.0.5Z: V0.0.5Y + splash do PS5 dispensada pelo 1º quadro com conteúdo visível (vk_render.cpp: sonda 64x36 da imagem apresentada, relida a cada 8 quadros) em vez de >= 100 draws, que escondia a apresentação inicial do jogo sem save. Limite de 45 s mantido. Log: loader_v005z.log."""
import sys, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005y as y  # noqa: F401  (cadeia h..y)
import prepare_v005w as w
import prepare_v005r as r
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005z'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v005z.o'
r.MEM_OBJ = p5.OUT / 'memory_v005z.o'
w.EXTRA.clear()
w.EXTRA.update({name: p5.OUT / f'{name}_v005z.o' for name in ('vk_render', 'menu', 'svc_fs')})

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005y.log', 'loader_v005z.log')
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
