// Usage: chanphase.fence inserts this host-only barrier before the reader callbacks.
#include <atomic>
#include <chrono>
#include <cstdint>
#include <thread>

struct CallbackFence
{
    using Clock = std::chrono::steady_clock;
    std::atomic_uint issued{0}, claimed{0};

    bool arm(unsigned ordinal, unsigned completed)
    {
        return ordinal && completed == ordinal - 1 && claimed.load() == completed
               && issued.compare_exchange_strong(completed, ordinal);
    }

    bool claim(std::uint64_t dispatch)
    {
        const unsigned ordinal = issued.load();
        unsigned expected = ordinal - 1;
        return ordinal && dispatch == 3ULL * ordinal - 2 && claimed.compare_exchange_strong(expected, ordinal);
    }

    template <typename Pause>
    bool wait(const std::atomic_uint& completed, unsigned ordinal, Clock::time_point deadline, Pause pause) const
    {
        if(!ordinal || issued.load() != ordinal)
            return false;
        while(Clock::now() < deadline)
        {
            const unsigned count = completed.load();
            if(count == ordinal)
                return claimed.load() == ordinal;
            if(count != ordinal - 1)
                return false;
            pause();
        }
        return false;
    }

    bool wait(const std::atomic_uint& completed, unsigned ordinal) const
    {
        return wait(completed, ordinal, Clock::now() + std::chrono::seconds(2),
                    [] { std::this_thread::sleep_for(std::chrono::microseconds(50)); });
    }
};
