#include <fstream>
#include <iostream>

struct Trial
{
    std::string tag, filename, image;
    uint32_t word, axes;
    hipModule_t module{};
    hipFunction_t function{};
    std::vector<char> object;

    void read(const std::string& name)
    {
        std::cin >> tag >> word >> axes >> filename >> image;
        require(std::cin && axes >= 1 && axes <= 3, "probe input");
        if(tag == "panel" || tag == "strip")
        {
            std::ifstream file(filename, std::ios::binary | std::ios::ate);
            auto length = file.tellg();
            require(length > 0 && length <= (128 << 20), "object length");
            object.resize(length);
            file.seekg(0);
            file.read(object.data(), length);
            require(file && digest(object.data(), object.size()) == image, "object hash");
            check(hipModuleLoadData(&module, object.data()));
            check(hipModuleGetFunction(&function, module, name.c_str()));
        }
        else
            require(filename == "-" && image == "-", "unrequested module");
    }
};

struct StagedA
{
    const size_t rows, depth, height, step, denseBytes, bytes;
    Buffer input, dense, panel, strip;

    StagedA(size_t rows, size_t depth, size_t height, size_t step, bool packed)
        : rows(rows), depth(depth), height(height), step(step), denseBytes(rows * depth * 2),
          bytes(denseBytes + (packed ? 256 * (rows / height - 1) : 0)), input(bytes),
          dense(packed ? bytes : 0), panel(packed ? bytes : 0), strip(packed ? bytes : 0)
    {
        require(!packed || (rows % height == 0 && depth % step == 0), "partial packed tile");
    }

    void stage()
    {
        if(!dense.ptr)
            return;
        std::vector<uint16_t> original(bytes / 2), slabs(bytes / 2), stripes(bytes / 2);
        check(hipMemcpy(original.data(), input.ptr, denseBytes, hipMemcpyDeviceToHost));
        for(size_t row = 0; row < rows; ++row)
        {
            size_t base = row / height * (height * depth + 128);
            size_t inside = row % height;
            for(size_t offset = 0; offset < depth; ++offset)
            {
                auto value = original[row * depth + offset];
                slabs[base + inside * depth + offset] = value;
                stripes[base + offset / step * height * step + inside * step + offset % step] = value;
            }
        }
        check(hipMemcpy(dense.ptr, original.data(), bytes, hipMemcpyHostToDevice));
        check(hipMemcpy(panel.ptr, slabs.data(), bytes, hipMemcpyHostToDevice));
        check(hipMemcpy(strip.ptr, stripes.data(), bytes, hipMemcpyHostToDevice));
    }

    void restore(const std::string& tag, hipStream_t stream)
    {
        if(dense.ptr)
        {
            void* from = tag == "panel" ? panel.ptr : (tag == "strip" ? strip.ptr : dense.ptr);
            check(hipMemcpyAsync(input.ptr, from, bytes, hipMemcpyDeviceToDevice, stream));
        }
    }
};

static void binding(unsigned arm, const Packet& packet, void* bias, const Trial& trial)
{
    auto data = packet.bytes;
    for(size_t offset : {32U, 40U, 72U, 80U})
        std::fill_n(data.begin() + offset, 8, 0);
    unsigned biasCount = 0;
    for(size_t offset = 104; offset + 8 <= data.size(); offset += 4)
    {
        if(packet.pointer(offset) == bias)
        {
            ++biasCount;
            std::fill_n(data.begin() + offset, 8, 0);
        }
    }
    require(biasCount == 1, "zero bias pointer");
    require((data.size() == 172 || data.size() == 176 || data.size() == 204 || data.size() == 208)
                && std::all_of(data.begin() + 104, data.end(), [](unsigned byte) { return byte == 0; }),
            "unrecognized epilogue");
    std::printf("BIND %u %u %u %s ", arm, packet.shape[0], packet.shape[3], trial.image.c_str());
    for(auto byte : data)
        std::printf("%02x", unsigned(byte));
    std::printf("\n");
}
