#include <cassert>
#include <cerrno>
#include <climits>
#include <cstdio>
#include <fnmatch.h>
#include <unistd.h>
extern "C" int sf5_fnmatch(const char*, const char*, int);
extern "C" long sf5_pathconf(const char*, int);
int main() {
    const char* patterns[] = {"*.spv", "*.nup", "*", "", "a?c", "a*b*c", "**x", "literal", "a*?", "*.SPV"};
    const char* names[] = {"foo.spv", ".spv", "a.nup", "A.SPV", "", "abc", "abbbc", "ax", "x", "literal", "a", "ab", "a/b/c"};
    unsigned cases = 0;
    for (auto p : patterns) for (auto n : names) {
        assert((sf5_fnmatch(p,n,0)==0)==(fnmatch(p,n,0)==0)); ++cases;
    }
    errno=0; assert(sf5_fnmatch("[a]","a",0)==FNM_NOMATCH && errno==EINVAL);
    errno=0; assert(sf5_fnmatch("*","a",FNM_PATHNAME)==FNM_NOMATCH && errno==EINVAL);
    assert(sf5_pathconf(".",_PC_PATH_MAX)==PATH_MAX);
    assert(sf5_pathconf(".",_PC_NAME_MAX)==NAME_MAX);
    errno=0; assert(sf5_pathconf("/this-path-does-not-exist-sf5",_PC_PATH_MAX)==-1 && errno==ENOENT);
    errno=0; assert(sf5_pathconf(".",-12345)==-1 && errno==EINVAL);
    std::printf("PASS %u pattern comparisons and path/error checks\n", cases);
}
