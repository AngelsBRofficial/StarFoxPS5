#!/usr/bin/env python3
"""V0.0.5T: V0.0.5S + pilhas de fibra preguiçosas (plat_linux.h: ps5_vrange reservada de 64 MiB, topo de 256 KiB
comprometido, resto no 1º acesso via plat_fibre_fault no handler; sigaltstack por thread com fibras; SA_ONSTACK). No
v005s (com shader_cache) o jogo mostrou vídeo/menu/apresentação e morreu aos 170 s: "CreateFiberEx failed (error 12)" ->
vgame_sim morta -> watchdog -> svcBreak (coroutines do motor nunca liberadas x 64 MiB comprometidos).
Recompila hle_os, memory, host_main. Log: loader_v005t.log."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005s as s  # noqa: F401  (cadeia h..s)
import prepare_v005r as r
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005t'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v005t.o'
r.MEM_OBJ = p5.OUT / 'memory_v005t.o'

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005s.log', 'loader_v005t.log')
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
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
