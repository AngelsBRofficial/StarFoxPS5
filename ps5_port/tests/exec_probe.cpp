// Executable-memory probe: can this PS5 app create RX memory at run time (needed to load native code
// from a separate file instead of linking it into eboot.bin)? Uses only libc. Logs BEFORE each risky
// step and flushes, so the last log line shows where a crash happened. No game code involved.
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <unistd.h>
#include <errno.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/mman.h>

static FILE* g_log;
static void L(const char* fmt, long a = 0, long b = 0) {
    char buf[300];
    snprintf(buf, sizeof buf, fmt, a, b);
    if (g_log) { fputs(buf, g_log); fputc('\n', g_log); fflush(g_log); fsync(fileno(g_log)); }
}

int main() {
    mkdir("/data/starfox-ps5", 0777);
    g_log = fopen("/data/starfox-ps5/exec_probe.log", "w");
    L("EXEC PROBE: main reached");
    static const unsigned char code[] = {0xB8, 0x2A, 0x00, 0x00, 0x00, 0xC3};   // mov eax,42 ; ret

    // 1) plain RW anonymous memory, 64 MiB
    size_t n1 = 64u << 20;
    L("step1: mmap RW %ld bytes", (long)n1);
    void* p1 = mmap(nullptr, n1, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    L("step1 result: %ld errno=%ld", (long)(intptr_t)p1, (long)errno);
    bool ok1 = p1 != MAP_FAILED;

    // 2) RW -> RX with mprotect (no call yet), then call the tiny function
    if (ok1) {
        memcpy(p1, code, sizeof code);
        L("step2: mprotect RW->RX 64 MiB");
        int r = mprotect(p1, n1, PROT_READ | PROT_EXEC);
        L("step2 mprotect result: %ld errno=%ld", (long)r, (long)errno);
        if (r == 0) {
            L("step2b: calling tiny function in RX memory");
            int v = ((int (*)())p1)();
            L("step2b: function returned %ld (expected 42)", (long)v);
        }
    }

    // 3) direct RWX mapping, 1 MiB (no call)
    L("step3: mmap RWX 1 MiB");
    void* p3 = mmap(nullptr, 1u << 20, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANON, -1, 0);
    L("step3 result: %ld errno=%ld", (long)(intptr_t)p3, (long)errno);

    // 4) large block, 900 MiB: RW then RX (no call): can a full-size code image be mapped?
    size_t n4 = 900ul << 20;
    L("step4: mmap RW %ld bytes", (long)n4);
    void* p4 = mmap(nullptr, n4, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    L("step4 mmap result: %ld errno=%ld", (long)(intptr_t)p4, (long)errno);
    if (p4 != MAP_FAILED) {
        L("step4b: touching first and last page");
        ((volatile char*)p4)[0] = 1;
        ((volatile char*)p4)[n4 - 1] = 1;
        L("step4b: mprotect RW->RX 900 MiB");
        int r = mprotect(p4, n4, PROT_READ | PROT_EXEC);
        L("step4b mprotect result: %ld errno=%ld", (long)r, (long)errno);
    }

    L("END EXEC PROBE (no game loaded). HOLD READY: close the app manually.");
    for (;;) sleep(1);
    return 0;
}
