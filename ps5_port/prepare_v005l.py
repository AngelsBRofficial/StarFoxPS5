#!/usr/bin/env python3
"""V0.0.5L: V0.0.5K + (1) PS5 host thread stack 16 MiB instead of 256 MiB (the 256 MiB anonymous mmap is charged to the
1 GiB flexible-memory budget and failed: 'cannot reserve the host thread stack'); size can be tuned WITHOUT rebuilding via
/data/starfox-ps5/host_stack_mb.txt (1..256 MiB); (2) logs the available flexible memory before the guest starts.
Only kernel.cpp (recompiled here) and host_main change; every other object is reused. Log: loader_v005l.log."""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_v005k  # noqa: F401  (patches prepare_v005h: stage.txt logic, OUT=v005k)
import prepare_v005h as p5

ROOT = p5.ROOT; RT = p5.RT
p5.OUT = ROOT / 'build/ps5_loader_v005l'
_prev_source_text = p5.source_text

KERNEL_OLD = 'constexpr uint64_t HOST_STACK = 256ull << 20;'
KERNEL_NEW = '''#ifdef STARFOX_PS5
static uint64_t host_stack_size() {
    static const uint64_t v = [] {
        unsigned mb = 16;
        if (FILE* f = fopen("/data/starfox-ps5/host_stack_mb.txt", "r")) {
            unsigned x = 0;
            if (fscanf(f, "%u", &x) == 1 && x >= 1 && x <= 256) mb = x;
            fclose(f);
        }
        return (uint64_t)mb << 20;
    }();
    return v;
}
#define HOST_STACK host_stack_size()
#else
constexpr uint64_t HOST_STACK = 256ull << 20;
#endif'''

def source_text(text):
    t = _prev_source_text(text)
    t = p5.replace_once(t, 'int main(int argc, char** argv) {',
        '#ifdef STARFOX_PS5\nextern "C" int32_t sceKernelAvailableFlexibleMemorySize(size_t*);\n#endif\nint main(int argc, char** argv) {')
    t = p5.replace_once(t, '    HLOG("main", "K: stage 2: starting guest nn::init::Start now");',
        '''    { size_t fa = 0; int fr = sceKernelAvailableFlexibleMemorySize(&fa);
      HLOG("main", "L: flexible memory available before guest start: ret=%d MiB=%zu", fr, fa >> 20); }
    HLOG("main", "K: stage 2: starting guest nn::init::Start now");''')
    return t.replace('loader_v005k.log', 'loader_v005l.log')

p5.source_text = source_text

_orig_replace_once = p5.replace_once
KERNEL_OBJ = p5.OUT / 'kernel_v005l.o'

def replace_once(text, old, new):
    r = _orig_replace_once(text, old, new)
    if old.endswith('ps5_runtime_v005f/host_main.o'):   # same rsp, also swap the kernel object
        r = _orig_replace_once(r, str(ROOT / 'build/ps5_runtime_v005f/kernel.o'), str(KERNEL_OBJ))
    return r

p5.replace_once = replace_once

def compile_kernel(sdk):
    kit = sdk.resolve() / 'kit'; tools = sdk.resolve() / 'tools/bin'
    src_text = (RT / 'os/kernel.cpp').read_text()
    if src_text.count(KERNEL_OLD) != 1: raise RuntimeError('kernel.cpp layout changed: HOST_STACK line not found once')
    patched = '#include <cstdio>\n' + src_text.replace(KERNEL_OLD, KERNEL_NEW)
    p5.OUT.mkdir(parents=True, exist_ok=True)
    src = p5.OUT / 'kernel_v005l.cpp'; src.write_text(patched)
    flags = [x.replace('{kit}', str(kit)) for x in json.loads((kit / 'kit.json').read_text())['target_flags']]
    KERNEL_OBJ.unlink(missing_ok=True)
    p5.run([tools / 'clang', *flags, '-x', 'c++', '-std=c++17', '-O1', '-march=znver2', '-ffp-contract=off', '-fno-strict-aliasing',
            '-fwrapv', '-frtti', '-fexceptions', '-DSTARFOX_PS5=1', '-DIMGUI_USER_CONFIG=<os/menu_imconfig.h>', '-I' + str(RT),
            '-I' + str(RT / 'os'), '-isystem', RT / 'third_party', '-isystem', RT / 'third_party/imgui', '-c', src, '-o', KERNEL_OBJ],
           p5.OUT / 'compile_kernel.log')
    print('PASS kernel.cpp (HOST_STACK 16 MiB on PS5, tunable) compiled', flush=True)

if __name__ == '__main__':
    sdk = None
    for i, a in enumerate(sys.argv):
        if a == '--sdk' and i + 1 < len(sys.argv): sdk = Path(sys.argv[i + 1])
    if sdk is None: sys.exit('--sdk required')
    try:
        compile_kernel(sdk)
        p5.main()
    except Exception as e:
        print('BLOCKED:', e, file=sys.stderr); sys.exit(2)
