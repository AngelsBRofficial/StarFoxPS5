#!/usr/bin/env python3
"""V0.0.5N: V0.0.5M + trace_api.txt (if the file exists in /data/starfox-ps5/, the runtime logs the game's calls into the SDK per thread,
first occurrences only = bounded log: the existing --trace-api hook). Everything else as M (dump_after.txt, trace_nvn.txt).
Reuses kernel_v005l.o. Log: loader_v005n.log."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005m as m  # noqa: F401  (patches prepare_v005h; OUT=v005m)
import prepare_v005l as l
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005n'
_prev = p5.source_text

def source_text(text):
    t = _prev(text)
    t = p5.replace_once(t, '    if (trace_api) rt_call_hook = api_trace;',
        '''#ifdef STARFOX_PS5
    if (FILE* af = fopen("/data/starfox-ps5/trace_api.txt", "r")) { fclose(af); trace_api = true; HLOG("main", "N: API call tracing ON (trace_api.txt)"); }
#endif
    if (trace_api) rt_call_hook = api_trace;''')
    return t.replace('loader_v005m.log', 'loader_v005n.log')

p5.source_text = source_text

if __name__ == '__main__':
    try:
        if not l.KERNEL_OBJ.exists(): raise RuntimeError('missing ' + str(l.KERNEL_OBJ))
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
