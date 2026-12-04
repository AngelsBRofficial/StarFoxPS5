#!/usr/bin/env python3
"""V0.0.5Q: V0.0.5P + pilhas de fibra em memória direta (plat_linux.h, STARFOX_PS5). No v005p o jogo chegou a
bootstrap.level.package_list e parou em "CreateFiberEx failed (error 12)": 64 MiB por fibra na memória flexível (~203 MiB
livres). Só hle_os.cpp é recompilado (de novo); resto igual ao v005p. Log: loader_v005q.log."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005p as p
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005q'
p.HLE_OS_OBJ = p5.OUT / 'hle_os_v005q.o'

_prev_src = p5.source_text
def source_text(text):
    return _prev_src(text).replace('loader_v005p.log', 'loader_v005q.log')
p5.source_text = source_text

if __name__ == '__main__':
    sdk = None
    for i, a in enumerate(sys.argv):
        if a == '--sdk' and i + 1 < len(sys.argv): sdk = Path(sys.argv[i + 1])
    if sdk is None: sys.exit('--sdk required')
    try:
        if not l.KERNEL_OBJ.exists(): raise RuntimeError('missing ' + str(l.KERNEL_OBJ))
        p.compile_hle_os(sdk)
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
