#!/usr/bin/env python3
"""V0.0.5U: V0.0.5T + mem_valid conta as faixas preguiçosas como válidas no PS5 (memory.cpp). Bug do v005r: escritas da GPU
em memória do jogo ainda não tocada eram puladas (nvn_exec.cpp: semáforos/relatórios, cópias, preenchimentos, uploads com
mem_valid) -> jogo lia nulos (v005s: SIGSEGV nulo+0x30; v005t: nulo+0x230 ao entrar no jogo). mem_fault/mem_ensure usam a
checagem estrita (ps5_engagee). Log: loader_v005u.log."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005t as t  # noqa: F401  (cadeia h..t)
import prepare_v005r as r
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005u'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v005u.o'
r.MEM_OBJ = p5.OUT / 'memory_v005u.o'

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005t.log', 'loader_v005u.log')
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
