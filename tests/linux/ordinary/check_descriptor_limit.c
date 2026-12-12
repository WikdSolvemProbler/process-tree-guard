// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "descriptors.h"
#include "evidence.h"
#include "request.h"

#include <assert.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/syscall.h>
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

/* A traditional F_GETLK query would ignore our own record lock. An OFD
   query uses a different owner, so it must see this process's write lock. */
static void check_lock(int fd) {
    struct flock probe = {.l_type = F_WRLCK, .l_whence = SEEK_SET, .l_len = 1};
    assert(fcntl(fd, F_OFD_GETLK, &probe) == 0);
    assert(probe.l_type == F_WRLCK && probe.l_pid == getpid());
}

static void check_capture(int inherited, rlim_t soft, uint64_t deadline_ns, int expected, int present) {
    struct rlimit limits;
    assert(getrlimit(RLIMIT_NOFILE, &limits) == 0);
    limits.rlim_cur = soft;
    assert(setrlimit(RLIMIT_NOFILE, &limits) == 0);

    check_lock(inherited);
    const size_t before = open_fd_count();
    struct ptg220_descriptors captured;
    const int result = ptg220_descriptor_capture(&captured, deadline_ns);
    printf("fd %d, soft %lu, capture %d\n", inherited, (unsigned long)soft, result);
    assert(result == expected);
    if (result == 0) {
        assert(captured.borrowed && open_fd_count() == before);
        int found = 0;
        for (size_t i = 0; i < captured.count; ++i) {
            assert(captured.entries[i].target == captured.entries[i].held);
            if (captured.entries[i].target == inherited) found = 1;
        }
        assert(found == present);
        ptg220_descriptor_drop(&captured);
    }
    assert(captured.entries == NULL && captured.count == 0 && captured.capacity == 0);
    assert(!captured.borrowed);
    check_lock(inherited);
    assert(open_fd_count() == before);
    struct rlimit after;
    assert(getrlimit(RLIMIT_NOFILE, &after) == 0);
    assert(after.rlim_cur == limits.rlim_cur && after.rlim_max == limits.rlim_max);
    assert(fcntl(inherited, F_GETFD) >= 0);
}

static void check_helper_ownership(void) {
    /* A received descriptor can already have the requested number. */
    struct ptg220_descriptors received = {0};
    const int fd = memfd_create("ptg-received", MFD_CLOEXEC);
    assert(fd >= 0);
    assert(ptg220_descriptor_take(&received, fd, fd) == 0);
    ptg220_descriptor_drop(&received);
    assert(fcntl(fd, F_GETFD) == -1 && errno == EBADF);
}

static void check_file_limit(char *const envp[]) {
    struct rlimit original;
    assert(getrlimit(RLIMIT_FSIZE, &original) == 0);
    const size_t before = open_fd_count();
    char *const argv[] = {"true", NULL};
    const int baseline = ptg220_request_capture("/bin/true", argv, envp);
    struct stat info;
    assert(baseline >= 0 && fstat(baseline, &info) == 0 && info.st_size > 0);
    assert(close(baseline) == 0);

    /* Account for the actual security label and serialized argument lengths. */
    const rlim_t request = (rlim_t)info.st_size;
    const rlim_t receipt = sizeof(struct ptg220_evidence);
    const rlim_t required = request > receipt ? request : receipt;
    const rlim_t limits[] = {0, required - 1, required};
    for (size_t i = 0; i < sizeof(limits) / sizeof(limits[0]); ++i) {
        struct rlimit limit = {.rlim_cur = limits[i], .rlim_max = original.rlim_max};
        assert(setrlimit(RLIMIT_FSIZE, &limit) == 0);
        const int fd = ptg220_request_capture("/bin/true", argv, envp);
        if (limits[i] < required) {
            assert(fd == -EFBIG);
        } else {
            assert(fd >= 0);
            struct ptg220_request readback;
            assert(ptg220_request_read(fd, &readback) == 0);
            assert(readback.length == request);
            ptg220_request_close(&readback);
            assert(close(fd) == 0);
            const struct ptg220_evidence evidence = {.version = PTG220_EVIDENCE_VERSION};
            const int sealed = ptg220_evidence_seal(&evidence);
            assert(sealed >= 0 && close(sealed) == 0);
        }
        struct rlimit after;
        assert(getrlimit(RLIMIT_FSIZE, &after) == 0);
        assert(after.rlim_cur == limit.rlim_cur && after.rlim_max == limit.rlim_max);
        assert(open_fd_count() == before);
    }
    assert(setrlimit(RLIMIT_FSIZE, &original) == 0);
}

int main(void) {
    assert(syscall(SYS_close_range, 3U, UINT_MAX, 0U) == 0);
    const int source = memfd_create("ptg-lock", MFD_CLOEXEC);
    assert(source >= 0);
    const int inherited = fcntl(source, F_DUPFD, 96);
    assert(inherited >= 96);
    struct flock lock = {.l_type = F_WRLCK, .l_whence = SEEK_SET, .l_len = 1};
    assert(fcntl(inherited, F_SETLK, &lock) == 0);

    const uint64_t now = boottime_ns();
    const uint64_t future = now + UINT64_C(5000000000);
    assert(now > 1);
    check_capture(inherited, (rlim_t)inherited + 1, now - 1, -ETIMEDOUT, 0);
    check_capture(inherited, (rlim_t)inherited + 1, future, 0, 1);
    check_capture(inherited, (rlim_t)inherited, future, -ENOTSUP, 0);
    assert(fcntl(inherited, F_SETFD, FD_CLOEXEC) == 0);
    check_capture(inherited, (rlim_t)inherited, future, 0, 0);
    assert(close(inherited) == 0 && close(source) == 0);
    check_helper_ownership();

    /* Crossing the limit would terminate this test, even under a shell that
       normally ignores or blocks SIGXFSZ. No payload or helper is needed. */
    assert(fflush(stdout) == 0);
    assert(signal(SIGXFSZ, SIG_DFL) != SIG_ERR);
    sigset_t unblocked;
    assert(sigemptyset(&unblocked) == 0 && sigaddset(&unblocked, SIGXFSZ) == 0);
    assert(sigprocmask(SIG_UNBLOCK, &unblocked, NULL) == 0);
    char *const empty[] = {NULL};
    check_file_limit(empty);
    char large[8192];
    memset(large, 'a', sizeof(large));
    large[1] = '=';
    large[sizeof(large) - 1] = '\0';
    char *const env[] = {large, NULL};
    check_file_limit(env);
    return 0;
}
