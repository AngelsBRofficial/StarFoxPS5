// Fiber probe: does ucontext (getcontext/makecontext/swapcontext), which the runtime uses for nn::os fibers and engine
// coroutines (plat_linux.h), work on this PS5? Same pattern as the runtime: stack from mmap(MAP_STACK), entry gets the
// fiber pointer as two 32-bit halves, fiber yields back and is resumed. Logs before each risky step. No game code.
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <unistd.h>
#include <errno.h>
#include <ucontext.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/mman.h>

static FILE* g_log;
static void L(const char* fmt, long a = 0, long b = 0, long c = 0) {
    char buf[300];
    snprintf(buf, sizeof buf, fmt, a, b, c);
    if (g_log) { fputs(buf, g_log); fputc('\n', g_log); fflush(g_log); fsync(fileno(g_log)); }
}

struct Fib { ucontext_t uc; ucontext_t back; int step = 0; };
static Fib g_fib;

static void fiber_fn(unsigned lo, unsigned hi) {
    Fib* f = (Fib*)(((uintptr_t)hi << 32) | lo);
    f->step = 1;
    L("  in fiber: step 1 (first run)");
    int r = swapcontext(&f->uc, &f->back);   // yield to main
    L("  in fiber: resumed, swapcontext returned %ld", (long)r);
    f->step = 2;
    swapcontext(&f->uc, &f->back);           // final yield (never resumed again)
}

static bool run_case(size_t stack_bytes, const char* name) {
    (void)name;
    L("case %ld MiB: mmap stack %ld bytes", (long)(stack_bytes >> 20), (long)stack_bytes);
    g_fib.step = 0;
    void* stk = mmap(nullptr, stack_bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON | MAP_STACK, -1, 0);
    L("  mmap result: %ld errno=%ld", (long)(intptr_t)stk, (long)errno);
    if (stk == MAP_FAILED) return false;
    int r = getcontext(&g_fib.uc);
    L("  getcontext returned %ld errno=%ld", (long)r, (long)errno);
    if (r != 0) return false;
    g_fib.uc.uc_stack.ss_sp = stk;
    g_fib.uc.uc_stack.ss_size = stack_bytes;
    g_fib.uc.uc_link = nullptr;
    makecontext(&g_fib.uc, (void (*)())fiber_fn, 2, (unsigned)(uintptr_t)&g_fib, (unsigned)((uintptr_t)&g_fib >> 32));
    L("  makecontext done; swapping INTO fiber (1st time)");
    r = swapcontext(&g_fib.back, &g_fib.uc);
    L("  back in main after 1st swap: swapcontext returned %ld, fiber step=%ld", (long)r, (long)g_fib.step);
    bool ok1 = g_fib.step == 1;
    L("  swapping INTO fiber (2nd time, resume)");
    r = swapcontext(&g_fib.back, &g_fib.uc);
    L("  back in main after 2nd swap: returned %ld, fiber step=%ld", (long)r, (long)g_fib.step);
    bool ok2 = g_fib.step == 2;
    L("  RESULT all-ok=%ld: first-run=%ld resume=%ld", (long)(ok1 && ok2), (long)ok1, (long)ok2);
    munmap(stk, stack_bytes);
    return ok1 && ok2;
}

int main() {
    mkdir("/data/starfox-ps5", 0777);
    g_log = fopen("/data/starfox-ps5/fiber_probe.log", "w");
    L("FIBER PROBE: main reached");
    run_case(1u << 20, "1MiB");
    run_case(64u << 20, "64MiB");
    L("END FIBER PROBE (no game loaded). HOLD READY: close the app manually.");
    for (;;) sleep(1);
    return 0;
}
