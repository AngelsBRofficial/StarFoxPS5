// AngelsBR: narrow POSIX compatibility for the actual StarFox call sites.
// SPDX-License-Identifier: GPL-3.0-or-later
#include <cerrno>
#include <climits>
#include <cstring>
#include <fnmatch.h>
#include <sys/stat.h>
#include <unistd.h>

// The runtime uses flags=0 with literal filenames, '*' and '?'.
// Reject unsupported bracket/escape syntax rather than silently matching it.
extern "C" int sf5_fnmatch(const char* pattern, const char* name, int flags) {
    if (!pattern || !name || flags != 0 || std::strpbrk(pattern, "[\\")) {
        errno = EINVAL;
        return FNM_NOMATCH;
    }
    const char* star = nullptr;
    const char* retry = nullptr;
    while (*name) {
        if (*pattern == '*') { star = pattern++; retry = name; }
        else if (*pattern == '?' || *pattern == *name) { ++pattern; ++name; }
        else if (star) { pattern = star + 1; name = ++retry; }
        else return FNM_NOMATCH;
    }
    while (*pattern == '*') ++pattern;
    return *pattern ? FNM_NOMATCH : 0;
}

// libc++ calls pathconf(".", _PC_PATH_MAX) for current_path().
// Return the SDK's compile-time limits, not guessed free-space information.
// This is not a full POSIX pathconf implementation or a filesystem probe.
extern "C" long sf5_pathconf(const char* path, int name) {
    if (!path) { errno = EFAULT; return -1; }
    if (name != _PC_PATH_MAX && name != _PC_NAME_MAX) { errno = EINVAL; return -1; }
    struct stat st{};
    if (stat(path, &st) != 0) return -1;
    return name == _PC_PATH_MAX ? PATH_MAX : NAME_MAX;
}
