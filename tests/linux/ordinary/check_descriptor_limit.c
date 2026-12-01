// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "implementation-007/descriptors.h"

#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <sys/resource.h>
#include <unistd.h>

static void check_capture(int inherited, rlim_t soft, int expected, int present) {
    struct rlimit limits;
    assert(getrlimit(RLIMIT_NOFILE, &limits) == 0);
    limits.rlim_cur = soft;
    assert(setrlimit(RLIMIT_NOFILE, &limits) == 0);

    struct ptg220_descriptors captured;
    const int result = ptg220_descriptor_capture(&captured);
    printf("fd %d, soft %lu, capture %d\n", inherited, (unsigned long)soft, result);
    assert(result == expected);
    if (result == 0) {
        int found = 0;
        for (size_t i = 0; i < captured.count; ++i) {
            if (captured.entries[i].target == inherited) found = 1;
        }
        assert(found == present);
        ptg220_descriptor_drop(&captured);
    } else {
        assert(captured.entries == NULL && captured.count == 0);
    }
    struct rlimit after;
    assert(getrlimit(RLIMIT_NOFILE, &after) == 0);
    assert(after.rlim_cur == limits.rlim_cur && after.rlim_max == limits.rlim_max);
    assert(fcntl(inherited, F_GETFD) >= 0);
}

int main(void) {
    assert(close_range(3, UINT_MAX, 0) == 0);
    const int source = open("/dev/null", O_RDONLY | O_CLOEXEC);
    assert(source >= 0);
    const int inherited = fcntl(source, F_DUPFD, 96);
    assert(inherited >= 96);

    check_capture(inherited, (rlim_t)inherited + 1, 0, 1);
    check_capture(inherited, (rlim_t)inherited, -ENOTSUP, 0);
    assert(fcntl(inherited, F_SETFD, FD_CLOEXEC) == 0);
    check_capture(inherited, (rlim_t)inherited, 0, 0);
    return 0;
}
