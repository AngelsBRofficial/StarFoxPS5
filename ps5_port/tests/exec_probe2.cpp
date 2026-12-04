// Probe 2: where does the memory limit come from? Reports the flexible/direct memory budgets, bisects the
// largest anonymous mmap, then tries DIRECT memory (the large pool) for a 900 MiB executable region.
// Declarations follow the kit's ps5platform/kernel.h. Logs BEFORE each step and flushes. No game code.
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <unistd.h>
#include <errno.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/mman.h>

extern "C" {
int32_t sceKernelAllocateDirectMemory(int64_t search_start, int64_t search_end, size_t length, size_t alignment, int memory_type, int64_t* physical_start);
int32_t sceKernelReleaseDirectMemory(int64_t start, size_t length);
int32_t sceKernelMapDirectMemory(void** address, size_t length, int protection, int flags, int64_t direct_start, size_t alignment);
int64_t sceKernelGetDirectMemorySize(void);
int32_t sceKernelAvailableDirectMemorySize(int64_t search_start, int64_t search_end, size_t alignment, int64_t* physical_start, size_t* available);
int32_t sceKernelMprotect(const void* address, size_t length, int protection);
int32_t sceKernelMunmap(void* address, size_t length);
int32_t sceKernelAvailableFlexibleMemorySize(size_t* available);
int32_t sceKernelConfiguredFlexibleMemorySize(size_t* configured);
}

static FILE* g_log;
static void L(const char* fmt, long a = 0, long b = 0, long c = 0) {
    char buf[300];
    snprintf(buf, sizeof buf, fmt, a, b, c);
    if (g_log) { fputs(buf, g_log); fputc('\n', g_log); fflush(g_log); fsync(fileno(g_log)); }
}
static const long MIB = 1L << 20;

int main() {
    mkdir("/data/starfox-ps5", 0777);
    g_log = fopen("/data/starfox-ps5/exec_probe2.log", "w");
    L("EXEC PROBE 2: main reached");

    size_t cfg = 0, avail = 0;
    int r = sceKernelConfiguredFlexibleMemorySize(&cfg);
    L("flexible configured: ret=%ld MiB=%ld", (long)r, (long)(cfg / MIB));
    r = sceKernelAvailableFlexibleMemorySize(&avail);
    L("flexible available:  ret=%ld MiB=%ld", (long)r, (long)(avail / MIB));
    int64_t dsize = sceKernelGetDirectMemorySize();
    L("direct memory size: MiB=%ld", (long)(dsize / MIB));
    int64_t at = 0; size_t largest = 0;
    r = sceKernelAvailableDirectMemorySize(0, dsize, 0x10000, &at, &largest);
    L("direct available: ret=%ld largest MiB=%ld", (long)r, (long)(largest / MIB));

    // anonymous mmap bisect (RW, touch first/last page, unmap)
    const long sizes[] = {128, 256, 384, 512, 640, 768, 896};
    for (long mb : sizes) {
        size_t n = (size_t)mb * MIB;
        L("anon mmap RW %ld MiB ...", mb);
        void* p = mmap(nullptr, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
        if (p == MAP_FAILED) { L("  -> FAILED errno=%ld", (long)errno); break; }
        ((volatile char*)p)[0] = 1; ((volatile char*)p)[n - 1] = 1;
        L("  -> ok");
        munmap(p, n);
    }

    // direct memory: 900 MiB, map RW, touch, then RX via sceKernelMprotect, plus a tiny function call at the start
    size_t n = 900u * MIB;
    int64_t phys = 0;
    L("direct: AllocateDirectMemory %ld MiB type 12 ...", 900);
    r = sceKernelAllocateDirectMemory(0, dsize, n, 0x10000, 12, &phys);
    L("  -> ret=%ld phys=%ld", (long)r, (long)phys);
    if (r == 0) {
        void* base = nullptr;
        L("direct: MapDirectMemory RW ...");
        r = sceKernelMapDirectMemory(&base, n, 0x01 | 0x02, 0, phys, 0x10000);
        L("  -> ret=%ld addr=%ld", (long)r, (long)(intptr_t)base);
        if (r == 0) {
            ((volatile char*)base)[0] = 1; ((volatile char*)base)[n - 1] = 1;
            static const unsigned char code[] = {0xB8, 0x2A, 0x00, 0x00, 0x00, 0xC3};
            memcpy(base, code, sizeof code);
            L("direct: sceKernelMprotect RX 900 MiB ...");
            r = sceKernelMprotect(base, n, 0x01 | 0x04);
            L("  -> ret=%ld", (long)r);
            if (r == 0) {
                L("direct: calling tiny function in RX direct memory");
                int v = ((int (*)())base)();
                L("  -> returned %ld (expected 42)", (long)v);
            }
        }
    }

    L("END EXEC PROBE 2 (no game loaded). HOLD READY: close the app manually.");
    for (;;) sleep(1);
    return 0;
}
