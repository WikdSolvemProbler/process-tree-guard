// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

/* Native, unprivileged test of the actual freestanding bootstrap object.
   The child execs this test image. No installed helper or cgroup is used.
   Keep the surrounding finite test supervision active throughout. */
#define _GNU_SOURCE
#include "bootstrap_raw.h"
#include "native_control_primitives.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <unistd.h>

#ifdef NDEBUG
#error "The bootstrap test requires assertions"
#endif

enum { TEST_EXIT = 42 };

static int after_exec(int argc, char **argv, char **envp) {
    assert(argc == 3 && !strcmp(argv[0], "ordinary-linux-helper"));
    assert(!strcmp(argv[1], "--internal-v2") && envp[0] == NULL);
    char *end = NULL;
    const long control = strtol(argv[2], &end, 10);
    assert(*end == '\0' && control >= 3 && control <= INT_MAX);
    assert(fcntl((int)control, F_GETFD) == 0);
    assert(control_parent_death_signal(SIGKILL) == 0);
    /* This descriptor lacked CLOEXEC in the caller. Only the control
       socket should cross the raw child's close_range and execveat. */
    int sentinel = -1;
    assert(recv((int)control, &sentinel, sizeof(sentinel), MSG_DONTWAIT) == (ssize_t)sizeof(sentinel));
    assert(sentinel >= 3 && sentinel != control);
    assert(fcntl(sentinel, F_GETFD) == -1 && errno == EBADF);
    return TEST_EXIT;
}

static void check_spawn(int expired) {
    uint64_t now = 0;
    assert(control_boottime(&now) == 0 && now > 1);
    const uint64_t cutoff = now + 5 * ns_per_second;
    const int timer = control_deadline_fd(cutoff);
    const int settlement = control_deadline_fd(cutoff);
    const int original = control_open_self_pidfd();
    const int image = open("/proc/self/exe", O_RDONLY | O_CLOEXEC);
    const int sentinel = open("/dev/null", O_RDONLY);
    assert(timer >= 3 && settlement >= 3 && original >= 3 && image >= 3 && sentinel >= 3);
    assert(fcntl(sentinel, F_GETFD) == 0 && control_pidfd_terminal(original) == 0);
    int pair[2];
    assert(socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC | SOCK_NONBLOCK, 0, pair) == 0);
    assert(send(pair[0], &sentinel, sizeof(sentinel), MSG_NOSIGNAL) == (ssize_t)sizeof(sentinel));

    const long page = sysconf(_SC_PAGESIZE);
    const size_t stack_size = 64 * 1024;
    assert(page > 0 && stack_size % (size_t)page == 0);
    const size_t length = stack_size + 2 * (size_t)page;
    unsigned char *memory = mmap(NULL, length, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_STACK, -1, 0);
    assert(memory != MAP_FAILED);
    assert(mprotect(memory + page, stack_size, PROT_READ | PROT_WRITE) == 0);
    const struct ptg220_bootstrap_child child = {
        .deadline_ns = expired ? now - 1 : cutoff, .caller = getpid(), .caller_pidfd = original,
        .parent_control = pair[0], .child_control = pair[1], .parent_timer = timer,
        .parent_settlement_timer = settlement, .image = image,
        .stack = memory + page, .stack_size = stack_size,
    };
    struct ptg220_birth birth;
    const int started = ptg220_bootstrap_spawn(&birth, &child);
    if (started < 0) fprintf(stderr, "native clone3 failed: %s\n", strerror(-started));
    assert(started > 0 && birth.pid == started && birth.pidfd >= 3);
    assert(munmap(memory, length) == 0);
    assert(close(pair[1]) == 0);
    struct ptg220_wait_record record = {0};
    const int joined = control_join_original_with_timer(&birth, cutoff, &record, settlement, 0);
    if (joined != 0) {
        (void)control_signal_original(birth.pidfd);
        fprintf(stderr, "native child join failed: %s\n", strerror(-joined));
        abort();
    }
    assert(record.frame.pid == started && record.frame.code == CLD_EXITED);
    assert(record.frame.status == (expired ? 125 : TEST_EXIT));
    assert(control_pidfd_terminal(birth.pidfd) == 1);
    assert(control_record_wait(&birth, &record) == -ECHILD);
    const int owned[] = {birth.pidfd, pair[0], timer, settlement, original, image, sentinel};
    for (size_t i = 0; i < sizeof(owned) / sizeof(*owned); ++i) assert(close(owned[i]) == 0);
}

int main(int argc, char **argv, char **envp) {
    if (argc != 1) return after_exec(argc, argv, envp);
    assert(prctl(PR_SET_NO_NEW_PRIVS, 1UL, 0UL, 0UL, 0UL) == 0);
    errno = EDOM;
    assert(native(SYS_close, -1, 0, 0, 0, 0) == -EBADF && errno == EDOM);
    assert(native(SYS_getpid, 0, 0, 0, 0, 0) == getpid());
    check_spawn(0);
    check_spawn(1);
    puts("Native bootstrap exec, descriptor isolation, expired entry and pidfd waits passed.");
    return 0;
}
