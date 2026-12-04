#!/usr/bin/env python3
"""V0.0.5O: V0.0.5N + verbose.txt (a number in /data/starfox-ps5/verbose.txt sets g_verbose; 2 = log EVERY svc of every guest
thread (number, args, caller pc) via the existing HDBG("svc") line). Used to see what thread 268 does right after it unmaps the
four NVN pools (on Windows it then maps 94 MiB and the game loads the bootstrap level; on PS5 it goes silent).
Reuses kernel_v005l.o. Log: loader_v005o.log."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005n as n  # noqa: F401  (patches prepare_v005h; OUT=v005n)
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005o'
_prev = p5.source_text

def source_text(text):
    t = _prev(text)
    t = p5.replace_once(t, '    if (trace_api) rt_call_hook = api_trace;',
        '''#ifdef STARFOX_PS5
    if (FILE* vf = fopen("/data/starfox-ps5/verbose.txt", "r")) {
        int vv = 0;
        if (fscanf(vf, "%d", &vv) == 1 && vv >= 0 && vv <= 4) { g_verbose = vv; HLOG("main", "O: verbosity set to %d (verbose.txt)", vv); }
        fclose(vf);
    }
#endif
    if (trace_api) rt_call_hook = api_trace;''')
    return t.replace('loader_v005n.log', 'loader_v005o.log')

p5.source_text = source_text

if __name__ == '__main__':
    try:
        if not l.KERNEL_OBJ.exists(): raise RuntimeError('missing ' + str(l.KERNEL_OBJ))
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
