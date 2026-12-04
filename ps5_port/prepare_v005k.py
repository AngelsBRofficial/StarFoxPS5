#!/usr/bin/env python3
"""V0.0.5K: staged guest start. Same package as V0.0.5H, but the runtime reads /data/starfox-ps5/stage.txt:
  (no file / 0) = identical to V0.0.5H: load modules, look up entry, hold.
  1 = also run the init sequence (RTLD data, gfx_init, HLE os/audio/hid/kbm, dispatch finalize) with a log line
      before/after each step, then hold. Guest code NOT executed.
  2 = additionally start the guest (run_main_thread -> nn::init::Start). Needs the NUP/romfs (game.nup) later.
Log: /data/starfox-ps5/loader_v005k.log. Reuses prepare_v005h.py (host_main recompiled, relinked, FSELF converted)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005h as p5

p5.OUT = p5.ROOT / 'build/ps5_loader_v005k'
_orig_source_text = p5.source_text

def source_text(text):
    t = _orig_source_text(text)
    t = p5.replace_once(t, '    static volatile unsigned ps5_loader_hold = 1;\n    if (ps5_loader_hold) {',
        '''    int k_stage = 0;
    if (FILE* sf = fopen("/data/starfox-ps5/stage.txt", "r")) { if (fscanf(sf, "%d", &k_stage) != 1) k_stage = 0; fclose(sf); }
    HLOG("main", "V0.0.5K stage=%d (0 = module load only, 1 = + init sequence, 2 = + guest start)", k_stage);
    if (k_stage < 1) {''')
    t = p5.replace_once(t, '    gfx_init();\n    hle_os_init();\n    hle_audio_init();\n    hle_hid_init();\n    hle_kbm_init();',
        '''    HLOG("main", "K: step gfx_init ...");
    gfx_init();
    HLOG("main", "K: gfx_init done; step hle_os_init ...");
    hle_os_init();
    HLOG("main", "K: hle_os_init done; step hle_audio_init ...");
    hle_audio_init();
    HLOG("main", "K: hle_audio_init done; step hle_hid_init ...");
    hle_hid_init();
    HLOG("main", "K: hle_hid_init done; step hle_kbm_init ...");
    hle_kbm_init();
    HLOG("main", "K: hle_kbm_init done");''')
    t = p5.replace_once(t, '    run_main_thread(start, 0, mainm ? mainm->base : 0, f2, f3, f4, 0x100000);',
        '''#ifdef STARFOX_PS5
    if (k_stage < 2) {
        HLOG("main", "K: PASS stage 1 (init sequence done, guest NOT started). HOLD READY: close manually");
        for (;;) sceKernelUsleep(1000000);
    }
    HLOG("main", "K: stage 2: starting guest nn::init::Start now");
#endif
    run_main_thread(start, 0, mainm ? mainm->base : 0, f2, f3, f4, 0x100000);''')
    return t.replace('loader_v005h.log', 'loader_v005k.log')

p5.source_text = source_text

if __name__ == '__main__':
    p5.main()
