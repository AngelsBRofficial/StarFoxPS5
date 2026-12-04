// Fault probe: o PS5 entrega SIGSEGV/SIGBUS com si_addr e deixa retomar depois que o handler compromete a memória?
// Base do "commit preguiçoso" (como o runtime do PC): reservar a faixa do jogo sem lastro (ps5_vrange_reserve) e
// comprometer cada unidade de 64 KiB no 1º acesso (ps5_vrange_commit, memória direta). Sem código do jogo.
// Testes: thread principal, fibra (sf_fiber_x64.h), outra pthread, cópia de 4 MiB, decommit + reacesso, read() do
// kernel para memória não comprometida (esperado EFAULT: o runtime usa mem_ensure nesses caminhos).
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <pthread.h>
#include <time.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/mman.h>
#include <ps5platform/shm.h>
#include "../../recomp/runtime/os/sf_fiber_x64.h"

static FILE* g_log;
static void L(const char* fmt, long a = 0, long b = 0, long c = 0) {
    char buf[300];
    snprintf(buf, sizeof buf, fmt, a, b, c);
    if (g_log) { fputs(buf, g_log); fputc('\n', g_log); fflush(g_log); fsync(fileno(g_log)); }
}

static const size_t RANGE = 256ull << 20;
static uintptr_t g_base;
static volatile long g_faults, g_commit_fail;

static void handler(int sig, siginfo_t* si, void*) {
    const uintptr_t a = (uintptr_t)si->si_addr;
    if (a >= g_base && a < g_base + RANGE) {
        const uintptr_t u = a & ~(uintptr_t)0xffff;
        const int rc = ps5_vrange_commit((void*)u, 0x10000, PS5_SHM_READ | PS5_SHM_WRITE);
        if (rc == 0) { ++g_faults; return; }
        ++g_commit_fail;
        L("  HANDLER: commit failed rc=%ld addr=%ld", (long)rc, (long)a);
    } else {
        L("  HANDLER: unexpected signal %ld at addr %ld (outside range)", (long)sig, (long)a);
    }
    _exit(3);
}

static double now_ms() {
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

static void* g_main_sp; static void* g_fib_sp; static int g_fib_ok;
static void fiber_fn(void*) {
    volatile uint32_t* p = (volatile uint32_t*)(g_base + (32ull << 20));
    *p = 0xF1BE5; g_fib_ok = (*p == 0xF1BE5);
    sf_ctx_switch(&g_fib_sp, g_main_sp);
}
static void* thread_fn(void*) {
    volatile uint32_t* p = (volatile uint32_t*)(g_base + (48ull << 20));
    *p = 0x7EAD; return (void*)(uintptr_t)(*p == 0x7EAD);
}

int main() {
    mkdir("/data/starfox-ps5", 0777);
    g_log = fopen("/data/starfox-ps5/fault_probe.log", "w");
    L("FAULT PROBE: main reached");

    void* base = nullptr;
    int rc = ps5_vrange_reserve(RANGE, nullptr, 0x10000, &base);
    L("reserve 256 MiB: rc=%ld base=%ld", (long)rc, (long)(intptr_t)base);
    if (rc || !base) { L("END (reserve failed)"); for (;;) sleep(1); }
    g_base = (uintptr_t)base;

    struct sigaction sa; memset(&sa, 0, sizeof sa);
    sa.sa_sigaction = handler; sa.sa_flags = SA_SIGINFO; sigemptyset(&sa.sa_mask);
    int r1 = sigaction(SIGSEGV, &sa, nullptr), r2 = sigaction(SIGBUS, &sa, nullptr);
    L("sigaction SIGSEGV=%ld SIGBUS=%ld", (long)r1, (long)r2);

    L("T1 main thread: write+read at +0 (should fault once) ...");
    volatile uint32_t* p = (volatile uint32_t*)g_base;
    *p = 42;
    long v0 = *p, v1 = ((volatile uint32_t*)g_base)[100];
    L("T1 RESULT ok=%ld (value %ld, untouched-in-unit=%ld) faults=%ld", (long)(v0 == 42 && v1 == 0), v0, g_faults);

    L("T2 fiber: touch +32 MiB ...");
    void* stk = mmap(nullptr, 1 << 20, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON | MAP_STACK, -1, 0);
    g_fib_sp = sf_ctx_init(stk, 1 << 20, fiber_fn, nullptr);
    sf_ctx_switch(&g_main_sp, g_fib_sp);
    L("T2 RESULT ok=%ld faults=%ld", (long)g_fib_ok, g_faults);

    L("T3 other pthread: touch +48 MiB ...");
    pthread_t th; void* ret = nullptr;
    pthread_create(&th, nullptr, thread_fn, nullptr); pthread_join(th, &ret);
    L("T3 RESULT ok=%ld faults=%ld", (long)(uintptr_t)ret, g_faults);

    L("T4 memset 4 MiB at +64 MiB (64 units) ...");
    long f0 = g_faults; double t0 = now_ms();
    memset((void*)(g_base + (64ull << 20)), 0xAB, 4 << 20);
    double dt = now_ms() - t0;
    long ok4 = ((volatile uint8_t*)g_base)[(64ull << 20) + (4 << 20) - 1] == 0xAB;
    L("T4 RESULT ok=%ld faults_added=%ld time_us=%ld", ok4, g_faults - f0, (long)(dt * 1000));

    L("T5 decommit unit at +0, then read again (expect fault + zero) ...");
    rc = ps5_vrange_decommit((void*)g_base, 0x10000);
    f0 = g_faults;
    long v5 = *(volatile uint32_t*)g_base;
    L("T5 RESULT decommit rc=%ld value_after=%ld faults_added=%ld", (long)rc, v5, g_faults - f0);

    L("T6 kernel read() into uncommitted +128 MiB (expect -1 EFAULT, or handled) ...");
    int fd = open("/data/starfox-ps5/fault_probe.log", O_RDONLY);
    f0 = g_faults;
    errno = 0;
    long n = fd >= 0 ? (long)read(fd, (void*)(g_base + (128ull << 20)), 64) : -2;
    int e = errno;
    L("T6 RESULT read=%ld errno=%ld faults_added=%ld", n, (long)e, g_faults - f0);
    if (fd >= 0) close(fd);

    L("FINAL faults=%ld commit_fail=%ld", g_faults, g_commit_fail);
    L("END FAULT PROBE (no game loaded). HOLD READY: close the app manually.");
    for (;;) sleep(1);
    return 0;
}
