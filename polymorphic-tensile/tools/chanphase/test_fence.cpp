// Usage: compiled and run on CPU by chanphase.test_fence, no HIP runtime.
#include "fence.hpp"
#include <cstdio>
#include <cstdlib>
#include <vector>

static void check(bool condition)
{
    if(!condition)
        std::abort();
}

static std::vector<unsigned> simulate(bool delay)
{
    CallbackFence gate;
    std::atomic_uint completed{0};
    std::vector<unsigned> trace;
    for(unsigned ordinal = 1; ordinal <= 5824; ++ordinal)
    {
        const unsigned dispatch = 3 * ordinal - 2;
        check(gate.arm(ordinal, completed.load()));
        check(gate.claim(dispatch));
        if(delay && ordinal == 423)
        {
            std::atomic_bool release{false};
            std::thread callback([&] {
                while(!release.load())
                    std::this_thread::yield();
                trace.push_back(dispatch);
                ++completed;
            });
            check(completed.load() == 422 && completed != ordinal);
            check(gate.wait(completed, ordinal, CallbackFence::Clock::now() + std::chrono::seconds(2),
                            [&] { release.store(true); }));
            callback.join();
        }
        else
        {
            trace.push_back(dispatch);
            ++completed;
            check(gate.wait(completed, ordinal));
        }
        check(completed == ordinal && trace.size() == ordinal);
    }
    return trace;
}

int main()
{
    CallbackFence gate;
    std::atomic_uint completed{0};
    check(!gate.claim(1) && !gate.arm(2, 0));
    check(gate.arm(1, 0) && !gate.arm(1, 0));
    check(!gate.claim(4) && gate.claim(1) && !gate.claim(1));
    check(!gate.wait(completed, 1, CallbackFence::Clock::now(), [] { std::abort(); }));
    check(!gate.arm(2, completed.load()));
    completed = 2;
    check(!gate.wait(completed, 1));
    const auto synchronous = simulate(false);
    const auto deferred = simulate(true);
    check(synchronous == deferred);
    for(unsigned dispatch : deferred)
        std::printf("%u\n", dispatch);
}
