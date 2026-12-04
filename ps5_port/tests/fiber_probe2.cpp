// Fiber probe 2: valida a troca de contexto própria (recomp/runtime/os/sf_fiber_x64.h), a mesma que o runtime usa no
// PS5 no lugar de swapcontext (que matou o app na fiber_probe 1). Pilha via mmap(MAP_STACK), como CreateFiberEx.
// Testa: 1ª entrada, retorno ao main, retomada, MXCSR preservado por fibra, pilhas de 1 e 64 MiB. Sem código do jogo.
#include <stdio.h>
#include <stdint.h>
#include <unistd.h>
#include <errno.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/mman.h>
#include "../../recomp/runtime/os/sf_fiber_x64.h"

static FILE* g_log;
static void L(const char* fmt, long a = 0, long b = 0, long c = 0) {
    char buf[300];
    snprintf(buf, sizeof buf, fmt, a, b, c);
    if (g_log) { fputs(buf, g_log); fputc('\n', g_log); fflush(g_log); fsync(fileno(g_log)); }
}

static void* g_main_sp;
static void* g_fib_sp;
static int g_step;
static volatile double g_fp;

static uint32_t get_mxcsr() { uint32_t m; __asm__ volatile("stmxcsr %0" : "=m"(m)); return m; }
static void set_mxcsr(uint32_t m) { __asm__ volatile("ldmxcsr %0" : : "m"(m)); }

static void fiber_fn(void* arg) {
    g_step = 1;
    L("  in fiber: step 1 (first run), arg ok=%ld", (long)(arg == &g_step));
    volatile char big[16384]; big[0] = 1; big[16383] = 2;   // usa pilha da fibra
    g_fp = 1.5 * (double)big[16383];                         // SSE dentro da fibra
    set_mxcsr(get_mxcsr() | 0x8040);                         // FTZ/DAZ só na fibra
    sf_ctx_switch(&g_fib_sp, g_main_sp);                     // yield
    L("  in fiber: resumed, fiber mxcsr has FTZ=%ld", (long)((get_mxcsr() & 0x8040) == 0x8040));
    g_step = 2;
    sf_ctx_switch(&g_fib_sp, g_main_sp);                     // yield final (nunca retomada)
    L("  ERROR: fiber resumed after final yield");
}

static bool run_case(size_t stack_bytes) {
    L("case %ld MiB: mmap stack", (long)(stack_bytes >> 20));
    g_step = 0;
    void* stk = mmap(nullptr, stack_bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON | MAP_STACK, -1, 0);
    L("  mmap result: %ld errno=%ld", (long)(intptr_t)stk, (long)errno);
    if (stk == MAP_FAILED) return false;
    uint32_t mx0 = get_mxcsr();
    g_fib_sp = sf_ctx_init(stk, stack_bytes, fiber_fn, &g_step);
    L("  init done; switching INTO fiber (1st time)");
    sf_ctx_switch(&g_main_sp, g_fib_sp);
    bool mx_ok1 = get_mxcsr() == mx0;
    L("  back in main after 1st switch: step=%ld fp_ok=%ld main_mxcsr_ok=%ld", (long)g_step, (long)(g_fp == 3.0), (long)mx_ok1);
    bool ok1 = g_step == 1 && g_fp == 3.0 && mx_ok1;
    L("  switching INTO fiber (2nd time, resume)");
    sf_ctx_switch(&g_main_sp, g_fib_sp);
    bool mx_ok2 = get_mxcsr() == mx0;
    L("  back in main after 2nd switch: step=%ld main_mxcsr_ok=%ld", (long)g_step, (long)mx_ok2);
    bool ok2 = g_step == 2 && mx_ok2;
    L("  RESULT all-ok=%ld: first-run=%ld resume=%ld", (long)(ok1 && ok2), (long)ok1, (long)ok2);
    munmap(stk, stack_bytes);
    return ok1 && ok2;
}

int main() {
    mkdir("/data/starfox-ps5", 0777);
    g_log = fopen("/data/starfox-ps5/fiber_probe2.log", "w");
    L("FIBER PROBE 2 (own context switch): main reached");
    bool a = run_case(1u << 20);
    bool b = run_case(64u << 20);
    L("FINAL all-ok=%ld", (long)(a && b));
    L("END FIBER PROBE 2 (no game loaded). HOLD READY: close the app manually.");
    for (;;) sleep(1);
    return 0;
}
