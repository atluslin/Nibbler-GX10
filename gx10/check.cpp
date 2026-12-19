#include "src/load/reader.h"
#include "src/engine/memplan.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <unistd.h>
using namespace fp4;
namespace fs=std::filesystem;
int main(){
    SystemMemory mem{};
    mem.unified=true;mem.share=mem.ram_total=mem.ram_installed=120ull<<30;mem.ram_free=112ull<<30;
    mem.share_used=mem.share-mem.ram_free;
    engine::PoolAsk a{};
    a.page_cost=1<<20;a.device_fixed=24ull<<30;a.pinned_tables=21ull<<30;a.snapshot_bytes=1<<26;
    a.kv_gib=4;
    assert(engine::plan_pool(mem,a).ok);
    mem.ram_free=10ull<<30;mem.share_used=mem.share-mem.ram_free;
    assert(!engine::plan_pool(mem,a).ok);
    char pattern[]="/tmp/nibbler-check-XXXXXX";
    auto dir=mkdtemp(pattern);assert(dir);
    alignas(4096) std::array<char,8192> src{},dst{};
    src[0]=3;src[4096]=7;
    std::array<fs::path,1> files{fs::path(dir)/"input"};
    std::ofstream(files[0],std::ios::binary).write(src.data(),src.size());
    auto q=load::ReadQueue::open(files,2);assert(q);
    for(int i=0;i<2;i++)assert((*q)->submit(0,4096*i,4096,dst.data()+4096*i,i));
    load::ReadQueue::Done done[2];
    unsigned count=0;
    while((*q)->in_flight()){
        auto n=(*q)->wait(done);assert(n&&*n);
        for(unsigned i=0;i<*n;i++)assert(done[i].bytes==4096&&!done[i].error);
        count+=*n;
    }
    assert(count==2&&src==dst);
    fs::remove_all(dir);
    std::puts("PASS 0.4.4 Linux UMA planner and aligned read queue");
}
