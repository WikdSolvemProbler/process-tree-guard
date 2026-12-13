// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

/* Expand PTG_EXTRACT lines before compiling. Only the clocks, I/O and
 * process observations are simulated. The lease transitions, cutoff
 * publication, intake polling and rescue decisions come from production.
 * This replay never opens, signals or waits on a real process. */
#define _GNU_SOURCE
#include "lifecycle.h"
#include "bootstrap_wire.h"
#include <errno.h>
#include <stdatomic.h>
#include <sys/socket.h>
#include <sys/syscall.h>

// PTG_EXTRACT lease.c|enum {|static int same(
// PTG_EXTRACT lease.c|void ptg220_lease_seal(|static int control_file(
// PTG_EXTRACT lease.c|int ptg220_lease_before_birth(|int ptg220_lease_remove_sealed(
// PTG_EXTRACT lifecycle.c|struct scope {|static void close_fd(
// PTG_EXTRACT lifecycle.c|static int wait_creator_terminal(|static void notify_cutoff(

#define START UINT64_C(10000000000)
#define TICK UINT64_C(50000000)
#define LIMIT (START + UINT64_C(5000000000))
#define BIT(fd) (1u << (fd))
#define BOTH (BIT(W) | BIT(R))
#define CHECK(test) do { if (!(test) || trace.invalid) return __LINE__; } while (0)

enum { W = 3, R, P, CONTROL, KILL_FILE, EVENTS_FILE, INSPECTION, JOIN, PARENT };
static struct scope scope;
static struct ptg220_helper_startup startup;
static struct ptg220_terminal_timer terminal;
static struct ptg220_intake intake;
static struct replay_trace {
    uint64_t now, wake, join_end, resume_at, published, failure_until;
    uint64_t publish_in_write, publish_in_join, timer_request;
    unsigned int signaled, terminal, stalled;
    int error, writes, successful, closes, removes, prebirth, invalid;
    int interrupted, arm_error, poll_error, clock_error, populated, notifications;
    int event, queued, probes;
} trace;

static void reset(int admitted) {
    trace = (struct replay_trace){.now = START};
    atomic_store(&scope.stop_owner, 0);
    atomic_store(&scope.finished, 0);
    atomic_store(&scope.kill_sent, 0);
    atomic_store(&scope.lease.phase, PREPARED | ACCEPTED | CREATE_IN_FLIGHT | CREATE_SUCCEEDED | IDENTIFIED);
    scope.evidence.deadline = LIMIT;
    startup.deadline_ns = LIMIT;
    startup.enrollment.parent = PARENT;
    terminal.cutoff_ns = LIMIT + PTG220_SETTLEMENT_NS;
    intake = (struct ptg220_intake){
        .scope = &scope, .startup = &startup, .terminal = &terminal,
        .watchdog = {.pidfd = W}, .reaper = {.pidfd = R}, .payload = {.pidfd = admitted ? P : -1},
        .boundary = {.pidfd = -1}, .watchdog_control = CONTROL, .inspection = INSPECTION,
        .join_timer = JOIN, .rescue = {.kill = admitted ? KILL_FILE : -1, .events = EVENTS_FILE},
    };
    if (admitted && ptg220_lease_before_birth(&scope.lease)) trace.invalid = 1;
}

static long native(long number, long fd, long how, long c, long d, long e) {
    if (number != SYS_shutdown || fd != CONTROL || how != SHUT_WR || c || d || e) trace.invalid = 1;
    ++trace.closes;
    return 0;
}

int ptg220_boottime(uint64_t *now) {
    *now = trace.now;
    return trace.clock_error;
}

int ptg220_tighten_terminal_timer(struct ptg220_terminal_timer *timer, uint64_t cutoff) {
    if (timer != &terminal || cutoff > terminal.cutoff_ns) trace.invalid = 1;
    trace.timer_request = cutoff;
    /* program_terminal_timer leaves the prior kernel timer in place
     * when its initial clock check already sees expiry. */
    if (trace.clock_error) return trace.clock_error;
    if (trace.now >= cutoff) return -ETIMEDOUT;
    timer->cutoff_ns = cutoff;
    return 0;
}

int ptg220_rearm_deadline_fd(int fd, uint64_t cutoff) {
    if (fd == INSPECTION) trace.wake = cutoff;
    else if (fd == JOIN) trace.join_end = cutoff;
    else trace.invalid = 1;
    return trace.arm_error;
}

int ptg220_pidfd_terminal(int fd) {
    if (fd != W && fd != R && fd != P) return -EBADF;
    return (trace.terminal & BIT(fd)) != 0;
}

int ptg220_signal_original(int fd) {
    if (fd != W && fd != R) return -EBADF;
    if (!trace.closes || (!(atomic_load(&scope.lease.phase) & SEALED)) ||
        (intake.rescue.kill >= 0 && !trace.successful && !atomic_load(&scope.finished))) trace.invalid = 1;
    trace.signaled |= BIT(fd);
    if (!(trace.stalled & BIT(fd))) trace.terminal |= BIT(fd);
    return 0;
}

static void publish_cutoff(unsigned int lane, uint64_t end) {
    uint64_t selected;
    if (select_stop(&scope, lane, PTG220_UNCONFIRMED, end - PTG220_SETTLEMENT_NS, &selected) ||
        selected != end) trace.invalid = 1;
}

int ptg220_leaf_kill(const struct ptg220_leaf *leaf) {
    if (leaf != &intake.rescue || leaf->kill != KILL_FILE ||
        !(atomic_load(&scope.lease.phase) & SEALED)) trace.invalid = 1;
    ++trace.writes;
    if (trace.writes == 1 && trace.publish_in_write) {
        publish_cutoff(0, trace.publish_in_write);
        trace.now = trace.resume_at;
    }
    if (trace.now < trace.failure_until) return trace.error;
    ++trace.successful;
    return 0;
}

int ptg220_leaf_populated(const struct ptg220_leaf *leaf) {
    if (leaf != &intake.rescue) trace.invalid = 1;
    return trace.populated;
}

int ptg220_lease_remove_sealed(const struct ptg220_lease *lease, int parent,
                                const struct ptg220_leaf *leaf) {
    if (lease != &scope.lease || parent != PARENT || leaf != &intake.rescue || trace.populated ||
        (trace.terminal & BOTH) != BOTH || (intake.payload.pidfd >= 0 && !(trace.terminal & BIT(P))) ||
        !(atomic_load(&lease->phase) & SEALED)) trace.invalid = 1;
    ++trace.removes;
    return 0;
}

int ptg220_lease_recover_sealed(const struct ptg220_lease *lease, int parent, int w) {
    if (lease != &scope.lease || parent != PARENT || w != W || (trace.terminal & BOTH) != BOTH ||
        !ptg220_lease_sealed_without_birth(lease)) trace.invalid = 1;
    ++trace.prebirth;
    return 0;
}

int ptg220_poll(struct pollfd *fds, unsigned int count, int block) {
    if (trace.poll_error) return trace.poll_error;
    if (trace.interrupted) {
        --trace.interrupted;
        return -EINTR;
    }
    if (count == 1 && !block && fds[0].fd == CONTROL) {
        ++trace.probes;
        if (trace.resume_at) trace.now = trace.resume_at;
        fds[0].revents = trace.queued ? POLLIN : 0;
        return trace.queued;
    }
    if (count == 1 && block && fds[0].fd == INSPECTION) {
        if (trace.wake != trace.now + TICK) trace.invalid = 1;
        trace.now = trace.resume_at ? trace.resume_at : trace.wake;
        if (trace.published) publish_cutoff(0, trace.published);
        fds[0].revents = POLLIN;
        return 1;
    }
    if (count == 2 && block && fds[0].fd == JOIN) {
        if (fds[1].fd == R && trace.publish_in_join) {
            publish_cutoff(1, trace.publish_in_join);
            trace.now = trace.resume_at;
            trace.terminal |= BIT(R);
        }
        if (fds[1].fd == EVENTS_FILE && trace.notifications) {
            --trace.notifications;
            trace.populated = 0;
            fds[1].revents = POLLPRI | POLLERR;
        } else if (ptg220_pidfd_terminal(fds[1].fd) == 1) {
            fds[1].revents = POLLIN;
        } else {
            trace.now = trace.join_end;
            fds[0].revents = POLLIN;
        }
        return 1;
    }
    trace.invalid = 1;
    return -EINVAL;
}

/* A timer transfer is never due in the pre-published receipt scripts. */
int ptg220_bootstrap_send(int fd, const struct ptg220_bootstrap_packet *packet, int donated) {
    (void)fd;
    (void)packet;
    (void)donated;
    trace.invalid = 1;
    return -EPROTO;
}

static int next_event(const struct ptg220_helper_startup *start, int channel, int actor, int block) {
    if (start != &startup || channel != -1 || actor != P || block) trace.invalid = 1;
    return trace.event;
}

// PTG_EXTRACT lifecycle.c|static uint64_t inspection_due(|static int take_birth(
// PTG_EXTRACT lifecycle.c|static void limit_rescue(|int ptg220_intake_drain(

static int reservation_cases(void) {
    uint64_t cutoff;
    reset(0);
    CHECK(ptg220_lease_before_birth(&scope.lease) == 0 && ptg220_lease_p_can_exec(&scope.lease));
    CHECK(ptg220_lease_before_birth(&scope.lease) == -ECANCELED);
    ptg220_lease_seal(&scope.lease);
    CHECK(!ptg220_lease_p_can_exec(&scope.lease));
    CHECK(!ptg220_lease_sealed_without_birth(&scope.lease));

    reset(0);
    cutoff = LIMIT + TICK;
    trace.interrupted = 1;
    ptg220_intake_abort(&intake, &cutoff);
    CHECK(trace.prebirth == 1 && trace.signaled == BOTH && !trace.writes);
    CHECK(cutoff == LIMIT && terminal.cutoff_ns == LIMIT);
    CHECK(ptg220_lease_before_birth(&scope.lease) == -ECANCELED);

    reset(0);
    intake.reaper.pidfd = -1;
    ptg220_intake_abort(&intake, &cutoff);
    CHECK(trace.signaled == BIT(W) && !trace.prebirth);

    reset(0);
    trace.stalled = BIT(R);
    ptg220_intake_abort(&intake, &cutoff);
    CHECK(trace.signaled == BOTH && !trace.prebirth && trace.now == cutoff);

    reset(1);
    intake.rescue.kill = -1; /* Contradiction: birth occurred without custody. */
    ptg220_intake_abort(&intake, &cutoff);
    CHECK(!trace.signaled && !trace.prebirth && !trace.writes);

    reset(1);
    atomic_store(&scope.finished, 1);
    ptg220_intake_abort(&intake, &cutoff);
    ptg220_intake_recover(&intake, cutoff);
    CHECK(trace.signaled == BOTH && !trace.writes && !trace.removes);
    return 0;
}

static int stop_cases(void) {
    const int errors[] = {-EINTR, -EAGAIN, -ENOMEM};
    uint64_t cutoff = LIMIT;
    for (unsigned int i = 0; i < sizeof errors / sizeof errors[0]; ++i) {
        reset(1);
        trace.failure_until = START + UINT64_C(20000000);
        trace.error = errors[i];
        trace.interrupted = 2;
        ptg220_intake_abort(&intake, &cutoff);
        CHECK(trace.signaled == BOTH && trace.writes == 3 && trace.successful == 1);
        CHECK(trace.now == START + TICK && !trace.interrupted && cutoff == LIMIT);
        CHECK(!atomic_load(&scope.finished) && !atomic_load(&scope.kill_sent));
    }

    reset(1);
    trace.error = -ENOMEM;
    trace.failure_until = LIMIT;
    ptg220_intake_abort(&intake, &cutoff);
    CHECK(!trace.signaled && trace.writes == 51 && trace.now == START + 49 * TICK);

    reset(1);
    trace.error = -EPERM;
    trace.failure_until = LIMIT;
    ptg220_intake_abort(&intake, &cutoff);
    CHECK(!trace.signaled && trace.writes == 1 && !trace.wake);

    /* No retry at C, no scheduled retry at the midpoint, and no
     * intervention after an interruption or clock overrun consumes it. */
    for (int fault = 0; fault < 8; ++fault) {
        reset(1);
        trace.error = -EAGAIN;
        trace.failure_until = LIMIT;
        cutoff = LIMIT;
        if (fault == 0) cutoff = START;
        if (fault == 1) cutoff = START + 2 * TICK;
        if (fault == 2) trace.resume_at = START + 50 * TICK;
        if (fault == 3) trace.resume_at = LIMIT;
        if (fault == 4) trace.arm_error = -EMFILE;
        if (fault == 5) trace.poll_error = -EIO;
        if (fault == 6) trace.clock_error = -EIO;
        if (fault == 7) trace.published = START + TICK;
        ptg220_intake_abort(&intake, &cutoff);
        CHECK(!trace.signaled && trace.writes == (fault == 0 || fault == 6 ? 1 : 2));
        if (fault == 7) {
            CHECK(cutoff == trace.published && trace.timer_request == cutoff);
            CHECK(terminal.cutoff_ns == LIMIT);
        }
    }
    /* First write returns just before, exactly at or after a C
     * published by W during that write. Only the first may retry. */
    for (unsigned int i = 0; i < 3; ++i) {
        reset(1);
        cutoff = LIMIT;
        trace.error = -EAGAIN;
        trace.failure_until = LIMIT;
        trace.publish_in_write = START + TICK;
        trace.resume_at = trace.publish_in_write - 1 + i;
        ptg220_intake_abort(&intake, &cutoff);
        CHECK(!trace.signaled && !trace.wake && trace.writes == (i == 0 ? 2 : 1));
        CHECK(cutoff == trace.publish_in_write && trace.timer_request == cutoff);
        CHECK(terminal.cutoff_ns == (i == 0 ? cutoff : LIMIT));
    }
    return 0;
}

static int retirement_cases(void) {
    uint64_t cutoff = LIMIT;
    reset(1);
    intake.payload.pidfd = -1; /* A clone entered the leaf before the P handoff. */
    ptg220_intake_abort(&intake, &cutoff);
    CHECK(trace.signaled == BOTH && trace.writes == 1);
    trace.failure_until = START + TICK;
    trace.error = -ENOMEM;
    trace.notifications = trace.populated = 1;
    ptg220_intake_recover(&intake, cutoff);
    CHECK(trace.writes == 4 && trace.successful == 2 && trace.now == START + TICK);
    CHECK(trace.join_end == cutoff && trace.removes == 1 && !trace.notifications);

    for (int missing = 0; missing < 6; ++missing) {
        reset(1);
        ptg220_intake_abort(&intake, &cutoff);
        trace.terminal |= BIT(P);
        if (missing == 0) trace.terminal &= ~BIT(W);
        if (missing == 1) trace.terminal &= ~BIT(R);
        if (missing == 2) trace.terminal &= ~BIT(P);
        if (missing == 3) trace.populated = -EIO;
        if (missing == 4) trace.populated = 1;
        if (missing == 5) trace.now = cutoff;
        ptg220_intake_recover(&intake, cutoff);
        CHECK(!trace.removes && trace.now <= cutoff);
        CHECK(trace.writes == (missing == 0 || missing == 1 || missing == 5 ? 1 : 2));
    }
    /* W and R outlive the first failed write. R can publish C while
     * H waits for it, even without a P handoff to rearm the join timer. */
    for (int expired = 0; expired <= 1; ++expired) {
        reset(1);
        intake.payload.pidfd = -1;
        trace.error = -EPERM;
        trace.failure_until = START + TICK;
        ptg220_intake_abort(&intake, &cutoff);
        CHECK(!trace.signaled && trace.writes == 1 && cutoff == LIMIT);
        trace.terminal = BIT(W);
        trace.publish_in_join = START + 2 * TICK;
        trace.resume_at = expired ? trace.publish_in_join : START + TICK;
        trace.populated = 1;
        ptg220_intake_recover(&intake, cutoff);
        CHECK(trace.timer_request == trace.publish_in_join && trace.now == trace.publish_in_join);
        CHECK(terminal.cutoff_ns == (expired ? LIMIT : trace.publish_in_join));
        CHECK(!trace.removes && trace.writes == (expired ? 1 : 2));
        if (!expired) CHECK(trace.join_end == trace.publish_in_join);
    }

    reset(1);
    trace.error = -EPERM;
    trace.failure_until = LIMIT;
    ptg220_intake_abort(&intake, &cutoff);
    publish_cutoff(0, START + TICK);
    trace.terminal = BIT(W);
    ptg220_intake_recover(&intake, cutoff);
    CHECK(trace.now == START + TICK && trace.join_end == trace.now && trace.writes == 1);
    return 0;
}

static int decision_cases(void) {
    reset(1);
    uint64_t cutoff;
    CHECK(select_stop(&scope, 1, PTG220_EXITED, START, &cutoff) == 0 && cutoff == LIMIT);
    CHECK(select_stop(&scope, 0, PTG220_TIMED_OUT, LIMIT, &cutoff) == 0 && cutoff == LIMIT);
    CHECK(atomic_load(&scope.stop_owner) == 2);
    atomic_store(&scope.stop_owner, 3);
    CHECK(read_cutoff(&scope, &cutoff) == -EPROTO);

    const int events[] = {2, -ETIMEDOUT, -ECANCELED};
    for (unsigned int i = 0; i < sizeof events / sizeof events[0]; ++i) {
        reset(1);
        trace.event = events[i];
        CHECK(inspect_progress(&intake, START, 0) == 0 && !intake.stop_pending);
        CHECK(inspect_progress(&intake, START, 1) == 0 && intake.stop_pending == START);
        CHECK(inspect_progress(&intake, START + TICK, 1) == -EUCLEAN);
    }

    /* A successful physical write moves the next inspection. A queued
     * receipt gets decoded before the stall veto, unless C was reached. */
    reset(1);
    intake.cutoff = LIMIT;
    CHECK(inspect_progress(&intake, START, 1) == 0 && trace.wake == START + TICK);
    atomic_store(&scope.kill_sent, 1);
    CHECK(inspect_progress(&intake, START + TICK, 1) == 0 && trace.wake == START + 75 * TICK);
    trace.now = trace.wake;
    short seen;
    const uint64_t hard = startup.deadline_ns + PTG220_SETTLEMENT_NS;
    CHECK(hard > LIMIT);
    CHECK(ptg220_intake_poll(&intake, CONTROL, W, hard, &seen) == -EUCLEAN && !seen);
    trace.queued = 1;
    CHECK(ptg220_intake_poll(&intake, CONTROL, W, hard, &seen) == 0 && seen == POLLIN);
    trace.resume_at = LIMIT - 1;
    CHECK(ptg220_intake_poll(&intake, CONTROL, W, hard, &seen) == 0 && seen == POLLIN);
    trace.resume_at = LIMIT;
    CHECK(ptg220_intake_poll(&intake, CONTROL, W, hard, &seen) == -ETIMEDOUT);
    CHECK(trace.probes == 4 && trace.now == LIMIT);
    return 0;
}

int run_cases(void) {
    int result = reservation_cases();
    if (!result) result = stop_cases();
    if (!result) result = retirement_cases();
    if (!result) result = decision_cases();
    return result;
}

#ifndef PTG_REPLAY_OBJECT
int main(void) {
    return run_cases() != 0;
}
#endif
