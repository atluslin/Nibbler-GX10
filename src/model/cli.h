#pragma once
#include <charconv>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string_view>
#include <type_traits>

namespace fp4::cli {
template<class T>
T number(std::string_view option, std::string_view input, T lo, T hi) {
    T v{};
    auto [end,err]=std::from_chars(input.data(),input.data()+input.size(),v);
    if(err!=std::errc{} || end!=input.data()+input.size() || !std::isfinite(v) || v<lo || v>hi){
        std::fprintf(stderr,"invalid value for %.*s (range %g..%g)\n",int(option.size()),option.data(),double(lo),double(hi));
        std::exit(2);
    }
    return v;
}
inline int context(std::string_view s) {
    int n=number("--ctx",s,256,1048576);
    if(n%256){std::fputs("--ctx must be a multiple of 256\n",stderr);std::exit(2);}
    return n;
}
}
