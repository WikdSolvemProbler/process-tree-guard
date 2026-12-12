// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

/* No enrollment. Replay the same predicates used at both ends
   of the native handoff, altering one observation at a time. */
#define _GNU_SOURCE
#include "lifecycle.h"
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/wait.h>
#include <sys/syscall.h>
#include <unistd.h>

#define CHECK(expr) do { if (!(expr)) return __LINE__; } while (0)

static struct ptg220_wait_record receipt(int pid, int code, int status, uint64_t at) {
    struct ptg220_wait_record r = {
        .before_ns = at, .after_ns = at + 1, .expected_pid = pid,
        .native_options = WEXITED | WNOHANG | (pid ? 0 : __WALL),
        .frame = {.called = 1, .native_size = sizeof(siginfo_t), .pid = pid,
                  .signo = pid ? SIGCHLD : 0, .code = code, .status = status,
                  .result = pid ? 0 : -1, .call_errno = pid ? 0 : ECHILD},
    };
    siginfo_t raw = {0};
    raw.si_signo = r.frame.signo;
    raw.si_code = code;
    raw.si_pid = pid;
    raw.si_status = status;
    memcpy(r.siginfo, &raw, sizeof raw);
    return r;
}

static int check(void) {
    struct pollfd fds[4] = {{.fd = 5}, {.fd = 6}, {.fd = 7}, {.fd = 8}};
    CHECK(ptg220_deadline_snapshot(NULL, 2) == PTG220_UNCONFIRMED);
    CHECK(ptg220_deadline_snapshot(fds, 1) == PTG220_UNCONFIRMED);
    CHECK(ptg220_deadline_snapshot(fds, 2) == PTG220_TIMED_OUT);
    fds[3].revents = POLLIN;
    CHECK(ptg220_deadline_snapshot(fds, 2) == PTG220_EXITED);
    fds[0].revents = POLLIN | POLLHUP;
    CHECK(ptg220_deadline_snapshot(fds, 2) == PTG220_OWNER_ENDED);
    fds[2].revents = POLLIN;
    CHECK(ptg220_deadline_snapshot(fds, 2) == PTG220_UNCONFIRMED);
    fds[2].revents = 0;
    fds[3].revents = POLLNVAL;
    CHECK(ptg220_deadline_snapshot(fds, 2) == PTG220_UNCONFIRMED);
    fds[3].fd = -1;
    fds[3].revents = 0;
    CHECK(ptg220_deadline_snapshot(fds, 2) == PTG220_UNCONFIRMED);

    struct ptg220_evidence e = {
        .version = PTG220_EVIDENCE_VERSION, .deadline = 1000,
        .cutoff = 100 + PTG220_SETTLEMENT_NS, .stop_owner = 2,
        .leaf_inode = 42, .leaf_mount = 5, .watchdog_ack_ns = 170,
        .controller_stop[1] = {.cause = PTG220_EXITED, .observed_ns = 100,
            .kill = {.called = 1, .native_return = 1, .before_ns = 100, .after_ns = 101}},
        .retire = {.called = 1, .before_ns = 130, .after_ns = 131},
        .payload = receipt(24, CLD_EXITED, 125, 110),
        .reaper_empty = receipt(0, 0, 0, 120),
        .reaper_peek = receipt(23, CLD_EXITED, 0, 150),
        .reaper = receipt(23, CLD_EXITED, 0, 180),
        .watchdog_empty = receipt(0, 0, 0, 190),
        /* The receiver may run before the sender returns from sendmsg. */
        .caller_retirement = {.authenticated_ns = 140, .submit_before_ns = 160,
                              .submit_after_ns = 175},
    };
    e.reaper_peek.native_options |= WNOWAIT;
#define VALID(kind, value) ptg220_valid_scope(&e, &e.caller_retirement, kind, value)
    CHECK(VALID(PTG220_EXITED, 125));
    const struct ptg220_evidence original = e;
#define REJECT(change) do { change; CHECK(!VALID(PTG220_EXITED, 125)); e = original; } while (0)
    REJECT(e.payload.expected_pid++);
    REJECT(e.payload.native_options |= WNOWAIT);
    REJECT(e.payload.siginfo[0] ^= 1);
    REJECT(e.payload.frame.signal_errno = EIO);
    REJECT(e.reaper_empty.native_options &= ~__WALL);
    REJECT(e.watchdog_empty.expected_pid = 23);
    REJECT(e.caller_retirement.failure.stage = PTG220_FAILURE_A_RESULT_POLL);
    REJECT(e.watchdog_error = EIO);
    REJECT(e.final_error = EIO);
    REJECT(e.retire.after_ns = 141);
    REJECT(e.controller_stop[1].kill.after_ns = 111);
    REJECT(e.watchdog_empty.before_ns = 180);
    CHECK(!VALID(PTG220_EXITED, 7));
    e.stop_owner = 1;
    e.controller_stop[0] = e.controller_stop[1];
    e.controller_stop[0].kill.after_ns = 149;
    CHECK(!VALID(PTG220_EXITED, 125));
    e.deadline = 100;
    CHECK(VALID(PTG220_EXITED, 125));
    e.controller_stop[0].kill.called = 0;
    CHECK(!VALID(PTG220_EXITED, 125));
    e.controller_stop[0].kill.called = 1;
    e.controller_stop[0].kill.native_errno = ENODEV;
    CHECK(!VALID(PTG220_EXITED, 125));
    e = original;
    e.natural_exec_errno = ENOENT;
    CHECK(VALID(PTG220_EXEC_REFUSED, ENOENT));
    e.payload = receipt(24, CLD_EXITED, 0, 110);
    CHECK(!VALID(PTG220_EXEC_REFUSED, ENOENT));
    e.natural_exec_errno = 0;
    CHECK(VALID(PTG220_EXITED, 0));
    e.payload = receipt(24, CLD_KILLED, SIGKILL, 110);
    CHECK(VALID(PTG220_SIGNALED, SIGKILL));
    e.controller_stop[1].cause = PTG220_TIMED_OUT;
    CHECK(!VALID(PTG220_TIMED_OUT, 0));
    e.deadline = 100;
    CHECK(VALID(PTG220_TIMED_OUT, 0));
    return 0;
}

/* The child exits without running a command. Retain the original pidfd
   through waitpid to exercise both live-zombie and reaped readiness masks.
   Duplicates of a live descriptor stand in for nonterminal observers. */
static int check_pending_exit(void) {
    int self = (int)syscall(SYS_pidfd_open, getpid(), 0);
    CHECK(self >= 0);
    pid_t child = fork();
    if (!child) _exit(23);
    CHECK(child > 0);
    int pidfd = (int)syscall(SYS_pidfd_open, child, 0);
    CHECK(pidfd >= 0);
    struct pollfd fds[4] = {
        {self, POLLIN, 0}, {self, POLLIN, 0}, {self, POLLIN, 0}, {pidfd, POLLIN, 0},
    };
    CHECK(poll(fds, 4, 2000) == 1);
    CHECK(ptg220_deadline_snapshot(fds, 2) == PTG220_EXITED);
    int status;
    CHECK(waitpid(child, &status, WNOHANG) == child);
    CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 23);
    CHECK(poll(fds, 4, 0) == 1);
    CHECK(ptg220_deadline_snapshot(fds, 2) == PTG220_EXITED);
    fds[2].fd = pidfd;
    CHECK(poll(fds, 4, 0) == 2);
    CHECK(ptg220_deadline_snapshot(fds, 2) == PTG220_UNCONFIRMED);
    CHECK(close(pidfd) == 0 && close(self) == 0);
    return 0;
}

int main(void) {
    int failure = check();
    if (!failure) failure = check_pending_exit();
    if (failure) fprintf(stderr, "Linux stop or receipt check failed at line %d\n", failure);
    return failure ? 1 : 0;
}
