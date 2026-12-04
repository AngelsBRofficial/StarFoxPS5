#!/usr/bin/env python3
"""V0.0.5M: V0.0.5L + diagnostics driven by files in /data/starfox-ps5/ (no rebuild to change them):
  dump_after.txt : seconds S -> after S s, then +15 s, +30 s, the runtime logs a dump of every guest thread
                   (state, entry, lr, callers chain, last svc) via kernel_dump_threads(): shows where a silent game waits.
  trace_nvn.txt  : if the file exists, every NVN call is logged (heavy; use after the dump).
Reuses the kernel_v005l.o already built by prepare_v005l.py. Log: loader_v005m.log."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005l as l  # noqa: F401  (patches prepare_v005h; OUT=v005l, kernel object swap)
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005m'
_prev = p5.source_text

def source_text(text):
    t = _prev(text)
    t = p5.replace_once(t, '    if (dump_after > 0)\n        std::thread([dump_after] {',
        '''#ifdef STARFOX_PS5
    if (FILE* tf = fopen("/data/starfox-ps5/trace_nvn.txt", "r")) { fclose(tf); g_trace_nvn = true; HLOG("main", "M: NVN call tracing ON (trace_nvn.txt)"); }
    if (FILE* df = fopen("/data/starfox-ps5/dump_after.txt", "r")) {
        double ds = 0;
        const bool okd = fscanf(df, "%lf", &ds) == 1;
        fclose(df);
        if (okd && ds > 0) {
            HLOG("main", "M: thread dumps scheduled at +%.0f s, +%.0f s, +%.0f s (dump_after.txt)", ds, ds + 15, ds + 30);
            std::thread([ds] {
                for (int i = 0; i < 3; i++) {
                    std::this_thread::sleep_for(std::chrono::duration<double>(i == 0 ? ds : 15.0));
                    HLOG("main", "M: thread dump #%d", i + 1);
                    kernel_dump_threads();
                    HLOG("main", "M: thread dump #%d done", i + 1);
                }
            }).detach();
        }
    }
#endif
    if (dump_after > 0)
        std::thread([dump_after] {''')
    return t.replace('loader_v005l.log', 'loader_v005m.log')

p5.source_text = source_text

if __name__ == '__main__':
    try:
        if not l.KERNEL_OBJ.exists(): raise RuntimeError('missing ' + str(l.KERNEL_OBJ) + ' (run prepare_v005l.py first)')
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
