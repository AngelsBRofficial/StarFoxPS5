#!/usr/bin/env python3
"""V0.0.5S: V0.0.5R + registro do crash no handler do PS5 (host_main.cpp sig_ps5: sinal, endereço, rip/rsp, thread e estado
do jogo antes do relatório nativo). No v005r o jogo rodou (áudio, diálogo, vibração) e fechou com CE-108255-1 sem pista no
log, ao carregar prologue_part4_stage. Sem a linha [crash] no log => provável estouro de pilha (handler não roda).
Log: loader_v005s.log."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005r as r
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005s'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v005s.o'
r.MEM_OBJ = p5.OUT / 'memory_v005s.o'

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005r.log', 'loader_v005s.log')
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
