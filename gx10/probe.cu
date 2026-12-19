#include "src/gpu/kernels.cuh"
using namespace fp4::gpu;
namespace {
// Same instruction as src/kern/moe/moe_a8.cuh. All E2M1 values (0x2)
// and UE4M3 scales (0x38) encode 1. Each output must be exactly 64.
__global__ void product(float* out) {
    pdl_trigger();
    constexpr unsigned v=0x22222222u, scale=0x38383838u;
    float a=0,b=0,c=0,d=0;
    asm volatile("mma.sync.aligned.m16n8k64.row.col.kind::mxf4nvf4.block_scale.scale_vec::4X.f32.e2m1.e2m1.f32.ue4m3 "
        "{%0,%1,%2,%3}, {%4,%4,%4,%4}, {%4,%4}, {%0,%1,%2,%3}, %5, {0,0}, %5, {0,0};"
        : "+f"(a), "+f"(b), "+f"(c), "+f"(d) : "r"(v), "r"(scale));
    const int i=4*threadIdx.x;
    out[i]=a; out[i+1]=b; out[i+2]=c; out[i+3]=d;
}
__global__ void copy_result(float* out, float* mapped) {
    pdl_trigger();
    pdl_wait();
    mapped[threadIdx.x]=out[threadIdx.x];
    __threadfence_system();
}
}
cudaError_t enqueue_fp4_check(cudaStream_t s, float* out, float* mapped) {
    auto e=launch_pdl(product,1,32,0,s,out);
    if(e!=cudaSuccess)return e;
    return launch_pdl(copy_result,1,128,0,s,out,mapped);
}
