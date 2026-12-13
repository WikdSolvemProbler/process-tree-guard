// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

/* No enrollment. Replay the same predicates used at both ends
   of the native handoff, altering one observation at a time. */
#define _GNU_SOURCE
#include "lifecycle.h"
#include "bootstrap_wire_primitives.h"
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

/* Synthetic descriptors exercise the receiver's field checks only. No
   ownership transfer, close or kernel authority is inferred from an integer. */
static int check_startup_fields(void) {
    const uint32_t steps[] = {PTG220_START_H, PTG220_W_OWNER, PTG220_W_REQUEST,
                              PTG220_W_DESCRIPTOR, PTG220_P_BIRTH};
    for (size_t i = 0; i < sizeof steps / sizeof steps[0]; ++i) {
        const uint32_t step = steps[i];
        struct ptg220_bootstrap_message m = {
            .packet = {.version = 1, .step = step, .pid = 42, .deadline_ns = 1000},
            .sender_pidfd = 5, .birth_pidfd = step == PTG220_START_H ? -1 : 6,
        };
        if (step == PTG220_START_H || step == PTG220_W_OWNER) {
            m.packet.owner = (struct ptg220_owner_identity){.pid = 41, .ppid = 40, .start_ticks = 3};
            m.packet.payload = step == PTG220_START_H ? (1U << 16) | 3U : 1U;
        }
        if (step == PTG220_START_H) m.packet.descriptor_count = 4;
        if (step == PTG220_W_DESCRIPTOR) m.packet.payload = 77;
        CHECK(wire_startup_fields_valid(&m));
        const struct ptg220_bootstrap_message valid = m;
#define INVALID_FIELD(change) do { change; CHECK(!wire_startup_fields_valid(&m)); m = valid; } while (0)
        INVALID_FIELD(m.birth_pidfd = step == PTG220_START_H ? 6 : -1);
        INVALID_FIELD(m.packet.cutoff_ns = 1001);
        unsigned char *wait = (unsigned char *)&m.packet.native_wait;
        for (size_t j = 0; j < sizeof m.packet.native_wait; ++j) {
            INVALID_FIELD(wait[j] = 1);
        }
        if (step == PTG220_START_H) {
            INVALID_FIELD(m.packet.payload |= UINT64_C(1) << 32);
        } else {
            INVALID_FIELD(m.packet.descriptor_count = 1);
        }
        if (step != PTG220_START_H && step != PTG220_W_OWNER) {
            INVALID_FIELD(m.packet.owner.pid = 1);
            INVALID_FIELD(m.packet.owner.ppid = 1);
            INVALID_FIELD(m.packet.owner.start_ticks = 1);
            if (step == PTG220_W_DESCRIPTOR) {
                INVALID_FIELD(m.packet.payload = UINT64_C(1) << 31);
                m.packet.payload = 0;
                CHECK(wire_startup_fields_valid(&m));
            } else {
                INVALID_FIELD(m.packet.payload = 1);
            }
        }
#undef INVALID_FIELD
    }
    return 0;
}

static int check(void) {
    const uint64_t start = 100;
    CHECK(ptg220_recovery_at(start + PTG220_SETTLEMENT_NS, 0) == start + UINT64_C(50000000));
    CHECK(ptg220_recovery_at(start + PTG220_SETTLEMENT_NS, 1) == start + UINT64_C(3750000000));
    CHECK(ptg220_recovery_at(UINT64_MAX, 0) < ptg220_recovery_at(UINT64_MAX, 1));
    CHECK(ptg220_recovery_at(UINT64_MAX, 1) < UINT64_MAX);
    CHECK(ptg220_recovery_at(3, 0) == 0);
    CHECK(!ptg220_stop_matches_result(PTG220_TIMED_OUT, ENOENT, PTG220_TIMED_OUT, 0));
    CHECK(!ptg220_stop_matches_result(PTG220_OWNER_ENDED, EIO, PTG220_OWNER_ENDED, 0));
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
    struct ptg220_intake held = {.payload = {.pid = 24, .pidfd = 9},
        .rescue = {.kill = 10, .identity = {.inode = 42, .mount = 5}}};
    CHECK(ptg220_matches_custody(&held, &e));
    held.payload.pid++;
    CHECK(!ptg220_matches_custody(&held, &e));
    held.payload.pid--;
    held.rescue.identity.inode++;
    CHECK(!ptg220_matches_custody(&held, &e));
    held.rescue.identity.inode--;
    held.rescue.identity.mount++;
    CHECK(!ptg220_matches_custody(&held, &e));
    held.rescue.identity.mount--;
    held.payload.pidfd = -1;
    CHECK(!ptg220_matches_custody(&held, &e));
    const struct ptg220_evidence original = e;
#define REJECT(change) do { change; CHECK(!VALID(PTG220_EXITED, 125)); e = original; } while (0)
    REJECT(e.version--);
    REJECT(e.fence_reaper.called = 1);
    REJECT(e.stop_after_reaper.called = 1);
    REJECT(e.stop_after_reaper.native_errno = EIO);
    REJECT(e.controller_stop[0].kill.native_errno = EIO);
    REJECT(e.payload.expected_pid++);
    REJECT(e.payload.native_options |= WNOWAIT);
    REJECT(e.payload.siginfo[0] ^= 1);
    REJECT(e.payload.frame.signal_errno = EIO);
    REJECT(e.reaper_empty.native_options &= ~__WALL);
    REJECT(e.watchdog_empty.expected_pid = 23);
    REJECT(e.caller_retirement.failure.stage = PTG220_FAILURE_A_RESULT_POLL);
    REJECT(e.watchdog_failure.status = -EIO);
    REJECT(e.caller_retirement.failure.receive.called = 1);
    REJECT(e.watchdog_error = EIO);
    REJECT(e.final_error = EIO);
    REJECT(e.retire.after_ns = 141);
    REJECT(e.controller_stop[1].kill.after_ns = 111);
    REJECT(e.watchdog_empty.before_ns = 180);
    /* An earlier sample need not win. Finishing before the winner even
       sampled, on the other hand, would require a write before the CAS. */
    e.controller_stop[0] = (struct ptg220_stop_evidence){
        .cause = PTG220_UNCONFIRMED, .observed_ns = 50,
        .kill = {.called = 1, .native_return = 1, .before_ns = 50, .after_ns = 110}};
    CHECK(VALID(PTG220_EXITED, 125));
    e.controller_stop[0].cause = PTG220_TIMED_OUT;
    CHECK(!VALID(PTG220_EXITED, 125));
    e.controller_stop[0].cause = PTG220_EXITED;
    CHECK(!VALID(PTG220_EXITED, 125));
    e.controller_stop[0].cause = UINT32_MAX;
    CHECK(!VALID(PTG220_EXITED, 125));
    e.controller_stop[0].cause = PTG220_OWNER_ENDED;
    e.controller_stop[0].kill.after_ns = 100;
    CHECK(VALID(PTG220_EXITED, 125));
    e.controller_stop[0].kill.after_ns = 99;
    CHECK(!VALID(PTG220_EXITED, 125));

    e = original;
    e.intake_timer_verified_ns = 139;
    e.watchdog = receipt(22, CLD_EXITED, 0, 191);
    e.bootstrap = receipt(21, CLD_EXITED, 0, 192);
    e.intake_empty = receipt(0, 0, 0, 193);
    CHECK(ptg220_valid_intake(&e, 20, PTG220_EXITED, 125));
    const struct ptg220_evidence complete = e;
#define REJECT_INTAKE(change) do { change; CHECK(!ptg220_valid_intake(&e, 20, PTG220_EXITED, 125)); e = complete; } while (0)
    for (int pid = 21; pid <= 24; ++pid)
        CHECK(!ptg220_valid_intake(&e, pid, PTG220_EXITED, 125));
    REJECT_INTAKE(e.bootstrap = receipt(22, CLD_EXITED, 0, 192));
    REJECT_INTAKE(e.watchdog.before_ns--);
    REJECT_INTAKE(e.bootstrap.before_ns--);
    REJECT_INTAKE(e.intake_empty.before_ns--);
    REJECT_INTAKE(e.caller_retirement.submit_after_ns = 192);
    REJECT_INTAKE(e.caller_adoptees = 1);
    REJECT_INTAKE(e.caller_drain_error = -EIO);
    REJECT_INTAKE(e.caller_first_adoptee.frame.pid = 24);
    REJECT_INTAKE(e.caller_drain.siginfo[0] = 1);
    REJECT_INTAKE(e.caller_empty.frame.called = 1);
    REJECT_INTAKE(e.intake.before_ns = 1);
    REJECT_INTAKE(e.stop_owner = 0);
    REJECT_INTAKE(e.reaper_peek.before_ns = 138);
    e.reaper_peek.before_ns = 139;
    CHECK(ptg220_valid_intake(&e, 20, PTG220_EXITED, 125));
    REJECT_INTAKE(e.intake_timer_verified_ns = 99);
    e.intake_timer_verified_ns = 100;
    CHECK(ptg220_valid_intake(&e, 20, PTG220_EXITED, 125));
    REJECT_INTAKE(e.intake_timer_verified_ns = 141);
    REJECT_INTAKE(e.intake_failure.detail = 1);
    REJECT_INTAKE(e.intake_failure.stage = PTG220_FAILURE_A_INTAKE_JOIN);
#undef REJECT_INTAKE
    e = original;
    CHECK(!VALID(PTG220_EXITED, 7));
    e.stop_owner = 1;
    e.controller_stop[0] = e.controller_stop[1];
    e.controller_stop[0].kill.after_ns = 149;
    CHECK(!VALID(PTG220_EXITED, 125));
    e.deadline = 100;
    CHECK(VALID(PTG220_EXITED, 125));
    e.controller_stop[1].observed_ns = e.controller_stop[1].kill.before_ns = 0;
    CHECK(!VALID(PTG220_EXITED, 125));
    e.controller_stop[1].observed_ns = e.controller_stop[1].kill.before_ns = 100;
    e.controller_stop[1].cause = PTG220_SIGNALED;
    CHECK(!VALID(PTG220_EXITED, 125));
    e.controller_stop[1].cause = PTG220_TIMED_OUT;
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
    e.natural_exec_errno = ENOENT;
    CHECK(!VALID(PTG220_TIMED_OUT, 0));
    CHECK(!ptg220_timeout_attempted(0));
    CHECK(ptg220_timeout_attempted(1));
    CHECK(!ptg220_timeout_attempted(2));
    CHECK(!ptg220_timeout_attempted(UINT32_MAX));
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
    int failure = check_startup_fields();
    if (!failure) failure = check();
    if (!failure) failure = check_pending_exit();
    if (failure) fprintf(stderr, "Linux stop or receipt check failed at line %d\n", failure);
    return failure ? 1 : 0;
}
