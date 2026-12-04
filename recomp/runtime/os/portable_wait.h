// AngelsBR Edition: experimental portable replacement for Linux futex waits.
// GPL-3.0; requires predicate updates under the same external mutex as wait().
#pragma once
#include <chrono>
#include <condition_variable>
#include <mutex>

namespace sfport {
class WaitSignal {
    std::condition_variable cv_;
public:
    template<class Pred>
    bool wait(std::unique_lock<std::mutex>& lock,
              std::chrono::steady_clock::time_point deadline,
              bool infinite, Pred ready) {
        if (infinite) { cv_.wait(lock, ready); return true; }
        return cv_.wait_until(lock, deadline, ready);
    }
    void notify() noexcept { cv_.notify_one(); }
};
}
