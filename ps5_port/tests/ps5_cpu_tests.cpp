#include "cpu.h"
#include "os/portable_wait.h"
#include <atomic>
#include <chrono>
#include <cstdio>
#include <thread>

extern void sf_synthetic(CPUState*);
extern void rt_dispatch_finalize();
using namespace std::chrono_literals;
extern int sf_report_line(const char*);
int sf_cpu_tests() {
    CPUState ctx{};
    alignas(16) uint64_t mem = 0;
    ctx.x[1] = reinterpret_cast<uintptr_t>(&mem);
    const uint64_t address = 0x1000;
    const RecompFn fn = sf_synthetic;
    rt_register_functions(&address, &fn, 1);
    rt_dispatch_finalize();
    if (rt_lookup(address) != fn || rt_lookup(address+4) != nullptr) return 1;
    rt_call(&ctx, address);
    if (ctx.x[0] != 42 || ctx.x[2] != 42 || mem != 42 || !ctx.zf || ctx.nf || !ctx.cf || ctx.vf) return 2;
    sf_report_line("PASS: synthetic ARM64 translation, arithmetic, NZCV, memory, dispatch");
    std::mutex m;
    sfport::WaitSignal signal;
    bool ready = false;
    {
        std::unique_lock<std::mutex> lock(m);
        if (signal.wait(lock, std::chrono::steady_clock::now()+5ms, false, [&]{return ready;})) return 3;
        if (!lock.owns_lock()) return 4;
    }
    sf_report_line("PASS: wait timeout");
    for (int i=0; i<100; ++i) {
        ready = false;
        std::unique_lock<std::mutex> lock(m);
        std::thread notifier([&]{std::lock_guard<std::mutex> g(m); ready=true; signal.notify();});
        bool result=signal.wait(lock,std::chrono::steady_clock::now()+1s,false,[&]{return ready;});
        lock.unlock(); notifier.join();
        if (!result) return 5;
    }
    sf_report_line("PASS: 100 concurrent notifications");
    {
        std::unique_lock<std::mutex> lock(m);
        if (!signal.wait(lock,{},true,[&]{return ready;})) return 6;
    }
    sf_report_line("PASS: pre-signaled infinite wait");
    return 0;
}
