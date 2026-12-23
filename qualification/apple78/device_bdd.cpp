// Portable host-policy tests. No Metal device is emulated.
#include "metal/DeviceCapabilities.hpp"
#ifndef ADMISSION_ONLY
#include "metal/GgufRepackPipelines.hpp"
#include "ops/KernelSelection.hpp"
#endif
#include <iostream>
#include <stdexcept>
#include <string_view>

using namespace splash;
static void expect(bool ok, std::string_view scenario) {
    if (!ok) throw std::runtime_error(std::string(scenario));
}

static DeviceCapabilities mac(unsigned family, unsigned cores) {
    DeviceCapabilities d;
    d.macosMajor = 26;
    d.macosMinor = 4;
    d.appleGpuFamily = family;
    d.gpuCoreCount = cores;
    d.physicalMemoryBytes = 64ull << 30;
    d.recommendedMaxWorkingSetBytes = 48ull << 30;
    d.maxBufferLengthBytes = 16ull << 30;
    d.maxThreadgroupMemoryBytes = 32768;
    d.maxThreadgroupWidth = 1024;
    d.hasUnifiedMemory = true;
    return d;
}

int main() try {
    for (unsigned family : {7u, 8u}) {
        auto d = mac(family, 32);
        if (auto error = d.validationError()) {
            std::cerr << "FAIL Apple" << family << " admission: " << *error << '\n';
            return 1;
        }
    }
    std::cout << "PASS eligible Apple7/8 admission\n";
#ifndef ADMISSION_ONLY
    using namespace splash::ops;
    for (unsigned family : {7u, 8u, 9u, 10u, 11u}) {
        for (unsigned cores : {0u, 8u, 10u, 16u, 19u, 24u, 32u, 38u}) {
            const auto d = mac(family, cores);
            expect(!d.validationError(), "eligible GPU rejected");
            const bool legacy = family <= 8;
            const auto kind = legacy ? GpuClass::Apple7 : family == 9 ? GpuClass::Apple9 :
                              family == 10 ? GpuClass::Apple10 : GpuClass::Apple11;
            expect(d.gpuClass() == kind, "GPU class");
            const auto k = KernelCalibration::of(d);
            expect(k.simdgroupMma == legacy, "SIMD MMA selection");
            expect(k.cores == (cores ? cores : DeviceCapabilities::kAssumedGpuCores), "core count");
            expect(std::string_view(metal::ggufRepackPipeline(kind)) ==
                   (legacy ? "gguf_repack_apple7_8" : "gguf_repack"), "GGUF repack");
            expect(std::string_view(metal::expertLoadPipeline(kind)) ==
                   (legacy ? "moe_expert_load_apple7_8" : "moe_expert_load"), "expert load");
            for (unsigned n = 1; n <= 65; ++n) {
                const LinearWorkload w{{4096, 2048}, n};
                UnitFormats formats;
                const unsigned first = legacy && n >= 33 && n <= 56 ? 32 : 0;
                expect(decodePassRows(k, StepKind::Decode, w, formats) == first, "decode row boundary");
                expect(!decodePassRows(k, StepKind::Prefill, w, formats), "prefill split");
                formats.registerTakes = false;
                expect(!decodePassRows(k, StepKind::Decode, w, formats), "ineligible format split");
            }
        }
    }
    std::cout << "PASS 40 family/core profiles and 7800 decode/prefill decisions\n";
    auto refuse = [](auto change, std::string_view reason) {
        auto d = mac(7, 24);
        change(d);
        expect(d.validationError() == reason, reason);
    };
    refuse([](auto &d){d.appleGpuFamily = 6;}, "apple_gpu_family_7_required");
    refuse([](auto &d){d.macosMinor = 3;}, "macos_26_4_required");
    refuse([](auto &d){d.maxThreadgroupWidth--;}, "threadgroup_width_below_1024");
    refuse([](auto &d){d.maxThreadgroupMemoryBytes--;}, "threadgroup_memory_below_32_kib");
    refuse([](auto &d){d.hasUnifiedMemory = false;}, "unified_memory_required");
    refuse([](auto &d){d.recommendedMaxWorkingSetBytes = 0;}, "recommended_working_set_unavailable");
    refuse([](auto &d){d.recommendedMaxWorkingSetBytes = d.physicalMemoryBytes+1;},
           "recommended_working_set_exceeds_physical_memory");
    std::cout << "PASS 7 rejection scenarios\n";
#endif
    return 0;
} catch (const std::exception &e) {
    std::cerr << "FAIL " << e.what() << '\n';
    return 1;
}
