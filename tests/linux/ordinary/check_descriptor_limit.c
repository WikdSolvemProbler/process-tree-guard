// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "descriptors.h"

#include <assert.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>

static uint64_t boottime_ns(void) {
    struct timespec now;
    assert(clock_gettime(CLOCK_BOOTTIME, &now) == 0);
    return (uint64_t)now.tv_sec * UINT64_C(1000000000) + (uint64_t)now.tv_nsec;
}

static size_t open_fd_count(void) {
    DIR *const table = opendir("/proc/thread-self/fd");
    assert(table != NULL);
    size_t count = 0;
    errno = 0;
    const struct dirent *row;
    while ((row = readdir(table)) != NULL) {
        if (row->d_name[0] != '.') ++count;
    }
    assert(errno == 0);
    assert(closedir(table) == 0);
    return count;
}

static void check_capture(int inherited, rlim_t soft, uint64_t deadline_ns, int expected, int present) {
    struct rlimit limits;
    assert(getrlimit(RLIMIT_NOFILE, &limits) == 0);
    limits.rlim_cur = soft;
    assert(setrlimit(RLIMIT_NOFILE, &limits) == 0);

    const size_t before = open_fd_count();
    struct ptg220_descriptors captured;
    const int result = ptg220_descriptor_capture(&captured, deadline_ns);
    printf("fd %d, soft %lu, capture %d\n", inherited, (unsigned long)soft, result);
    assert(result == expected);
    if (result == 0) {
        int found = 0;
        for (size_t i = 0; i < captured.count; ++i) {
            if (captured.entries[i].target == inherited) found = 1;
        }
        assert(found == present);
        ptg220_descriptor_drop(&captured);
    }
    assert(captured.entries == NULL && captured.count == 0 && captured.capacity == 0);
    assert(open_fd_count() == before);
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

    const uint64_t now = boottime_ns();
    const uint64_t future = now + UINT64_C(5000000000);
    assert(now > 1);
    check_capture(inherited, (rlim_t)inherited + 1, now - 1, -ETIMEDOUT, 0);
    check_capture(inherited, (rlim_t)inherited + 1, future, 0, 1);
    check_capture(inherited, (rlim_t)inherited, future, -ENOTSUP, 0);
    assert(fcntl(inherited, F_SETFD, FD_CLOEXEC) == 0);
    check_capture(inherited, (rlim_t)inherited, future, 0, 0);
    return 0;
}
