#include <algorithm>
// Exercise the same device selection, memory allocator, graph and completion protocol as the engine.
#include "src/gpu/kernels.h"
#include "src/gpu/stream.h"
#include <cstdio>

cudaError_t enqueue_fp4_check(cudaStream_t stream, float* output, float* mapped);

static fp4::Result<void> test_device() {
    using namespace fp4;
    auto device = gpu::start();
    if (!device) return std::unexpected(device.error());
    std::puts(gpu::describe(*device).c_str());
    auto arena = gpu::Arena::create(4096);
    if (!arena) return std::unexpected(arena.error());
    auto dst = (*arena)->mapped(128 * sizeof(float), "probe");
    if (!dst) return std::unexpected(dst.error());
    auto done = gpu::DoneWord::create(**arena);
    if (!done) return std::unexpected(done.error());
    auto stream = gpu::Stream::create(device->priority_greatest);
    if (!stream) return std::unexpected(stream.error());
    auto s = stream->get();
    auto graph = gpu::Graph::capture(s, [&]() -> Result<void> {
        FP4_CUDA(enqueue_fp4_check(s, static_cast<float*>((*arena)->device_base()), static_cast<float*>(dst->dev)));
        FP4_CUDA(gpu::enqueue_done(s, done->device_ptr(), 42, true));
        return {};
    });
    if (!graph) return std::unexpected(graph.error());
    auto* output = static_cast<float*>(dst->host);
    for (int step=0; step<3; ++step) {
        std::fill_n(output, 128, -1.f);
        done->reset(0);
        FP4_TRY(graph->launch(s));
        FP4_TRY(done->wait(42, s, 10000));
        FP4_TRY(stream->sync());
        for (int i=0;i<128;++i)
            if (output[i]!=64.f) return fail("FP4 MMA mismatch on replay {}, lane result {}: {}",step,i,output[i]);
    }
    return {};
}
int main() {
    auto r=test_device();
    if(!r){std::fprintf(stderr,"GX10 CUDA probe failed: %s\n",r.error().message.c_str());return 1;}
    std::puts("GX10 OK: NVFP4 MMA + PDL + CUDA Graph replay + mapped memory");
}
