[[maybe_unused]] constexpr const char* usage = "Usage: e5-encoding (header-only CPU reference)";

#include <hip/hip_fp8.h>

#include <cstdio>

int main() {
    const __hip_fp8_e4m3_fnuz first(1.0f), second(2.0f);
    const __hip_fp8_e5m2_fnuz third(1.0f), fourth(2.0f);
    std::printf("E4M3 %02x %02x E5M2 %02x %02x\n", first.__x, second.__x, third.__x, fourth.__x);
    return !(first.__x == 0x40 && second.__x == 0x48 && third.__x == 0x40 && fourth.__x == 0x44 &&
             float(first) == 1 && float(second) == 2 && float(third) == 1 && float(fourth) == 2);
}
