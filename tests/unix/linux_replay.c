// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

/* Expand PTG_EXTRACT lines before compiling. Only the clocks, I/O and
 * process observations are simulated. The lease transitions, cutoff
 * publication, write records, polling and rescue decisions come from production.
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
// PTG_EXTRACT lifecycle.c|static int payload_gate(|static _Noreturn void run_payload(
// PTG_EXTRACT bootstrap_wire.c|int ptg220_authenticate_sender(|int ptg220_bootstrap_creator(

#define START UINT64_C(10000000000)
#define TICK UINT64_C(50000000)
#define LIMIT (START + UINT64_C(5000000000))
#define BIT(fd) (1u << (fd))
#define BOTH (BIT(W) | BIT(R))
#define CHECK(test) do { if (!(test) || trace.invalid) return __LINE__; } while (0)

enum { W = 3, R, P, CONTROL, KILL_FILE, EVENTS_FILE, INSPECTION, JOIN, PARENT, RETRY_TIMER, NOTIFICATION, B,
       H, W_CUSTODY, R_CUSTODY, B_CONTROL, H_REPORT };
static struct scope scope;
static struct ptg220_helper_startup startup;
static struct ptg220_terminal_timer terminal;
static struct ptg220_intake intake;
static struct replay_trace {
    uint64_t now, wake, join_end, resume_at, published, failure_until;
    uint64_t publish_in_write, publish_in_join, timer_request, first_return;
    unsigned int signaled, terminal, stalled;
    int error, writes, successful, closes, removes, prebirth, invalid;
    int interrupted, arm_error, poll_error, clock_error, populated, notifications;
    int event, queued, probes, intake_waits, timer_ticks, samples;
    int peer_exit, ready, hard_ready, probe_interrupt, duplicate;
    short probe_events;
    unsigned int setup_count, lost_slot;
    int setup_message, setup_timer, setup_reads, boundary_error;
    int first_only, notify, peer_stopped, simultaneous, peeks;
    struct ptg220_bootstrap_packet receipts[3];
    unsigned int sent, failed;
    int receiver, receipt_reads, receipt_closes;
    uint64_t closed_at;
} trace;

static void reset(int admitted) {
    trace = (struct replay_trace){.now = START};
    atomic_store(&scope.stop_owner, 0);
    atomic_store(&scope.finished, 0);
    atomic_store(&scope.kill_sent, 0);
    atomic_store(&scope.lease.phase, PREPARED | ACCEPTED | CREATE_IN_FLIGHT | CREATE_SUCCEEDED | IDENTIFIED);
    scope.evidence.deadline = LIMIT;
    scope.evidence.controller_stop[0] = (struct ptg220_stop_evidence){0};
    scope.evidence.controller_stop[1] = (struct ptg220_stop_evidence){0};
    scope.evidence.stop_after_reaper = (struct ptg220_native_action){0};
    scope.evidence.reaper.after_error = 0;
    startup.deadline_ns = LIMIT;
    startup.enrollment.parent = PARENT;
    terminal.cutoff_ns = LIMIT + PTG220_SETTLEMENT_NS;
    intake = (struct ptg220_intake){
        .scope = &scope, .startup = &startup, .terminal = &terminal,
        .watchdog = {.pidfd = W}, .reaper = {.pidfd = R}, .payload = {.pidfd = admitted ? P : -1},
        .boundary = {.pidfd = -1}, .watchdog_control = CONTROL, .inspection = INSPECTION,
        .watch_watchdog = W, .watch_reaper = R, .next_inspection = START + TICK,
        .join_timer = JOIN, .rescue = {.kill = admitted ? KILL_FILE : -1, .events = EVENTS_FILE},
    };
    if (admitted && ptg220_lease_before_birth(&scope.lease)) trace.invalid = 1;
}

static long native(long number, long fd, long how, long c, long d, long e) {
    if (number == SYS_write) {
        if (fd != NOTIFICATION || !how || c != (long)sizeof(uint64_t) || d || e ||
            trace.writes != trace.notify + 1 || !atomic_load(&scope.stop_owner)) trace.invalid = 1;
        ++trace.notify;
        return c;
    }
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
    if (fd == INSPECTION || fd == RETRY_TIMER) trace.wake = cutoff;
    else if (fd == JOIN) trace.join_end = cutoff;
    else trace.invalid = 1;
    return trace.arm_error;
}

int ptg220_pidfd_terminal(int fd) {
    if (trace.receiver && fd == H) return 0;
    if (fd != W && fd != R && fd != P) return -EBADF;
    return (trace.terminal & BIT(fd)) != 0;
}

int ptg220_signal_original(int fd) {
    if (trace.receiver && fd == H) {
        if (trace.now < LIMIT || trace.signaled) trace.invalid = 1;
        trace.signaled = BIT(H);
        return 0;
    }
    if (fd == B) {
        trace.signaled |= BIT(B);
        return trace.boundary_error;
    }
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

static ssize_t scripted_write(int fd, const char *command, size_t length) {
    if (fd != KILL_FILE || length != 1 || command[0] != '1' ||
        !(atomic_load(&scope.lease.phase) & SEALED)) trace.invalid = 1;
    ++trace.writes;
    if (trace.writes == 1 && trace.first_return) trace.now = trace.first_return;
    if (trace.writes == 1 && trace.publish_in_write) {
        publish_cutoff(0, trace.publish_in_write);
        trace.now = trace.resume_at;
    }
    if (trace.now < trace.failure_until || (trace.first_only && trace.writes == 1)) return -1;
    ++trace.successful;
    return 1;
}

#undef errno
#define errno (-trace.error)
#define write scripted_write
// PTG_EXTRACT lease.c|int ptg220_leaf_kill(|int ptg220_leaf_populated(
#undef write
#undef errno
// PTG_EXTRACT lifecycle.c|static void notify_cutoff(|static int all_owned_reaped(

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
    if (trace.receiver && block) {
        const int boundary = startup.custody == B_CONTROL;
        const int channel = boundary ? 0 : 3;
        const int timer = boundary ? 3 : 2;
        if (boundary) {
            if (count != 8 || fds[1].fd != H || fds[timer].fd != INSPECTION ||
                trace.wake != LIMIT) return -EINVAL;
        } else if (count != 4 || fds[0].fd != H || fds[1].fd != B ||
                   fds[timer].fd != JOIN || trace.join_end != LIMIT) return -EINVAL;
        if (fds[channel].fd != (trace.receipt_reads ? -1 : startup.custody)) return -EINVAL;
        if (trace.receipt_reads) {
            trace.now = LIMIT;
            fds[timer].revents = POLLIN;
        } else fds[channel].revents = POLLIN;
        return 1;
    }
    if (trace.setup_count) {
        if (!block || count != 2 + trace.setup_count || fds[0].fd != CONTROL ||
            fds[1].fd != JOIN) return -EINVAL;
        for (unsigned i = 0; i < trace.setup_count; ++i) {
            if (fds[2 + i].fd != startup.owners[i] || fds[2 + i].events != POLLIN)
                return -EINVAL;
        }
        if (trace.interrupted) return -EINTR;
        if (trace.lost_slot > trace.setup_count) return -EINVAL;
        if (trace.lost_slot) fds[1 + trace.lost_slot].revents = POLLIN;
        if (trace.setup_message) fds[0].revents = POLLIN;
        if (trace.setup_timer) fds[1].revents = POLLIN;
        return !!trace.lost_slot + trace.setup_message + trace.setup_timer;
    }
    if (trace.poll_error) return trace.poll_error;
    if (trace.interrupted) {
        --trace.interrupted;
        return -EINTR;
    }
    /* The channel was sampled before the final send and peer exit. */
    if (trace.peer_exit && block && (count == 8 || count == 3)) {
        const int peer = count == 8 ? 1 : 2;
        if (fds[0].fd != CONTROL || fds[peer].fd != W || ++trace.intake_waits != 1)
            return -EINVAL;
        if (trace.peer_exit == 1) trace.terminal |= BIT(W);
        fds[peer].revents = POLLIN;
        if (trace.duplicate) {
            if (count != 8 || fds[5].fd != W) return -EINVAL;
            fds[5].revents = POLLIN;
        }
        if (trace.ready) fds[0].revents = POLLIN;
        if (trace.hard_ready) fds[count == 8 ? 2 : 1].revents = POLLIN;
        return 1 + trace.ready + trace.hard_ready + trace.duplicate;
    }
    /* Use either tick-only wakeups or a single R exit. A later message
     * makes a needless wait observable without hanging a replay. */
    if (count == 8 && block && fds[0].fd == CONTROL) {
        ++trace.intake_waits;
        if (fds[5].fd != W || fds[6].events != POLLIN) trace.invalid = 1;
        if (trace.timer_ticks) {
            if (trace.intake_waits <= trace.timer_ticks) {
                if (fds[3].fd != INSPECTION || trace.wake != trace.now + TICK) trace.invalid = 1;
                trace.now = trace.wake;
                fds[3].revents = POLLIN;
            } else fds[0].revents = POLLIN;
            return 1;
        }
        if (trace.intake_waits == 1 && fds[6].fd == R) {
            trace.terminal |= BIT(R);
            fds[6].revents = POLLIN;
            return 1;
        }
        if (trace.intake_waits == 2 && fds[6].fd == -1) {
            fds[0].revents = POLLIN;
            return 1;
        }
        trace.invalid = 1;
        return -EINVAL;
    }
    if (count == 1 && !block && fds[0].fd == CONTROL) {
        ++trace.probes;
        if (trace.probe_interrupt) {
            trace.probe_interrupt = 0;
            return -EINTR;
        }
        if (trace.resume_at) trace.now = trace.resume_at;
        fds[0].revents = trace.probe_events | (trace.queued ? POLLIN : 0);
        return fds[0].revents != 0;
    }
    if (count == 1 && block && (fds[0].fd == INSPECTION || fds[0].fd == RETRY_TIMER)) {
        if (trace.peer_stopped) atomic_store(&scope.kill_sent, 1);
        if (trace.wake != trace.now + TICK) trace.invalid = 1;
        trace.now = trace.resume_at ? trace.resume_at : trace.wake;
        if (trace.published) publish_cutoff(0, trace.published);
        fds[0].revents = POLLIN;
        return 1;
    }
    if (count == 2 && block && fds[0].fd == RETRY_TIMER) {
        if (fds[1].fd != R || trace.wake != START + 50 * TICK) trace.invalid = 1;
        if (trace.simultaneous != 1) {
            if (trace.now < trace.wake) trace.now = trace.wake;
            fds[0].revents = POLLIN;
        }
        if (trace.simultaneous) {
            fds[1].revents = POLLIN;
            return trace.simultaneous;
        }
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

int ptg220_record_original_peek(const struct ptg220_birth *birth, struct ptg220_wait_record *record) {
    if (trace.simultaneous && birth->pidfd == R) {
        ++trace.peeks;
        *record = (struct ptg220_wait_record){.before_ns = trace.now, .after_ns = trace.now};
        return 1;
    }
    trace.invalid = 1;
    return -ECHILD;
}

// PTG_EXTRACT lifecycle.c|static int observe_reaper(|static int receive_retirement_ack(

/* Each held endpoint has a private queue. Check the transport envelope
 * here and leave the subject, cutoff and payload to the real decoder. */
int ptg220_bootstrap_send(int fd, const struct ptg220_bootstrap_packet *packet, int donated) {
    if (fd < W_CUSTODY || fd > B_CONTROL || donated != -1 || packet->version != 1 ||
        packet->reserved || terminal.cutoff_ns != LIMIT || intake.timer_verified_ns != START) {
        trace.invalid = 1;
        return -EPROTO;
    }
    const int slot = fd - W_CUSTODY;
    if (trace.sent & BIT(slot)) trace.invalid = 1;
    trace.sent |= BIT(slot);
    if (trace.failed & BIT(slot)) return slot == 0 ? -EPIPE : -EIO;
    trace.receipts[slot] = *packet;
    return 0;
}

int ptg220_bind_pidfds(int original, int reported, uint32_t expected) {
    return original == H && reported == H_REPORT && expected == 31 ? 0 : -EPROTO;
}

void ptg220_bootstrap_close(struct ptg220_bootstrap_message *msg) {
    if (msg->sender_pidfd != H_REPORT) trace.invalid = 1;
    ++trace.receipt_closes;
    msg->sender_pidfd = msg->birth_pidfd = -1;
    if (trace.closed_at) trace.now = trace.closed_at;
}

#define getpid() trace.receiver
// PTG_EXTRACT lifecycle.c|static int consume_timer_receipt(|static _Noreturn void run_reaper(
#undef getpid

static int next_event(const struct ptg220_helper_startup *start, int channel, int actor, int block) {
    ++trace.samples;
    if (start != &startup || channel != -1 || actor != intake.payload.pidfd || block) trace.invalid = 1;
    return trace.event;
}

// PTG_EXTRACT lifecycle.c|static uint64_t inspection_due(|static int take_birth(
/* The boundary has already received its two birth records. Only the
 * initial ready send and unrelated transfer operations are simulated. */
#define getpid() trace.receiver
#define notify(...) 0
#define take_birth(...) (-EPROTO)
// PTG_EXTRACT lifecycle.c|static int boundary_watch(|static int intake_receive(
#undef take_birth
#undef notify
#undef getpid
// PTG_EXTRACT caller.c|static int poll_intake_result(|static int read_intake_result(
// PTG_EXTRACT lifecycle.c|static void limit_rescue(|int ptg220_intake_drain(

/* Simulate only the handshake and the descriptor and native calls. The
 * reaper decision and both checks in the payload are production slices. */
static int replay_release(struct scope *scope, int *releases) {
    int status = 0;
#define expect(...) 0
#define notify(...) (++*releases, 0)
// PTG_EXTRACT lifecycle.c|    if (status == 0) status = expect(start, peer, w_pidfd, w, PTG220_P_HELD,|    const int released = status == 0;
#undef notify
    return status;
}

static int restore_descriptors(int fault, int *restores) {
    ++*restores;
    if (fault == 3) publish_cutoff(1, LIMIT);
    if (fault == 4) trace.now = LIMIT;
    return 0;
}

static int replay_payload(struct scope *scope, struct ptg220_helper_startup *start,
                          int fault, int *restores) {
    int result = 0;
    const int r_pidfd = R;
#define next_event(s,c,a,b) ((a) == R ? trace.event : -EINVAL)
#define ptg220_descriptor_restore(d) restore_descriptors(fault, restores)
#define native(n,...) ((n) == SYS_execve ? -ENOENT : 0)
#define leave(code) return (code)
// PTG_EXTRACT lifecycle.c|    if (result == 0) result = expect(start, gate,|static enum ptg220_outcome event_cause(
#undef leave
#undef native
#undef ptg220_descriptor_restore
#undef next_event
#undef expect

static int published_stop_cases(void) {
    for (int fault = 0; fault < 5; ++fault) {
        reset(1);
        atomic_store(&scope.exec_stage, 0);
        int releases = 0, restores = 0;
        if (fault == 1) publish_cutoff(0, LIMIT);
        CHECK(replay_release(&scope, &releases) == (fault == 1 ? -EUCLEAN : 0));
        CHECK(releases == (fault != 1));
        if (!releases) continue;
        if (fault == 2) publish_cutoff(0, LIMIT);
        CHECK(replay_payload(&scope, &startup, fault, &restores) == 125);
        CHECK(restores == (fault != 2));
        CHECK(atomic_load(&scope.exec_stage) == (fault ? 0 : 2));
        if (!fault) CHECK(scope.exec_errno == ENOENT);
    }
    reset(0);
    CHECK(!payload_gate(&scope));
    for (unsigned lane = 0; lane < 2; ++lane) {
        reset(1);
        CHECK(payload_gate(&scope));
        /* Stop selection won, but its writer has not yet sealed the lease. */
        publish_cutoff(lane, LIMIT);
        CHECK(ptg220_lease_p_can_exec(&scope.lease) && !payload_gate(&scope));
        CHECK(!trace.writes && !trace.notify && !atomic_load(&scope.kill_sent));
    }
    reset(1);
    ptg220_lease_seal(&scope.lease);
    CHECK(!atomic_load(&scope.stop_owner) && !payload_gate(&scope));
    return 0;
}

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

static int controller_stop_cases(void) {
    const int failures[] = {-EINTR, -EAGAIN, -ENOMEM};
    for (unsigned int lane = 0; lane < 2; ++lane) {
        const struct ptg220_native_action *record = &scope.evidence.controller_stop[lane].kill;
        uint64_t cutoff;
        reset(1);
        CHECK(stop_scope(&scope, &intake.rescue, lane, PTG220_EXITED, START,
                         &cutoff, NOTIFICATION) == 0);
        CHECK(cutoff == LIMIT && trace.notify == 1 && trace.writes == 1 && !trace.wake);
        CHECK(atomic_load(&scope.kill_sent) == 1 && record->native_return == 1 && !record->native_errno);

        /* Only this controller can act. H's notification must precede the
         * retry. A physical recovery must not repair the failed receipt. */
        for (unsigned int i = 0; i < sizeof failures / sizeof failures[0]; ++i) {
            reset(1);
            trace.error = failures[i];
            if (i == 0) trace.first_only = 1;
            else trace.failure_until = START + TICK;
            const int first = stop_scope(&scope, &intake.rescue, lane, PTG220_UNCONFIRMED,
                                         START, &cutoff, NOTIFICATION);
            CHECK(first == trace.error && cutoff == LIMIT && trace.notify == 1 && trace.writes == 1);
            CHECK(retry_controller_stop(&intake.rescue, first, RETRY_TIMER, cutoff, &scope, RETRY_INITIAL, NULL));
            CHECK(trace.successful == 1 && trace.writes == (i ? 3 : 2));
            CHECK(trace.now == (i ? START + TICK : START) && atomic_load(&scope.stop_owner) == lane + 1);
            CHECK(record->called == 1 && record->native_return == -1 && record->native_errno == -first);
            CHECK(record->before_ns == START && record->after_ns == START && !record->after_error);
            CHECK(!atomic_load(&scope.finished) && !atomic_load(&scope.kill_sent));
            CHECK(ptg220_recovery_at(cutoff, atomic_load(&scope.kill_sent)) == START + TICK);
        }

        /* Permanent errors, exhausted clocks, the exact W midpoint,
         * a stop by a peer, a lost timer, and sustained shortage. */
        for (int fault = 0; fault < 9; ++fault) {
            reset(1);
            trace.error = fault == 0 ? -EPERM : -ENOMEM;
            trace.failure_until = LIMIT + TICK;
            const int first = stop_scope(&scope, &intake.rescue, lane, PTG220_UNCONFIRMED,
                                         START, &cutoff, NOTIFICATION);
            CHECK(first == trace.error && trace.notify == 1);
            if (fault == 1) trace.now = LIMIT;
            if (fault == 2) trace.resume_at = LIMIT - PTG220_SETTLEMENT_NS / 2;
            if (fault == 3) atomic_store(&scope.kill_sent, 1);
            if (fault == 4) trace.peer_stopped = 1;
            if (fault == 5) trace.arm_error = -EIO;
            if (fault == 6) trace.clock_error = -EIO;
            if (fault == 7) trace.now = START + 49 * TICK;
            CHECK(!retry_controller_stop(&intake.rescue, first, RETRY_TIMER, cutoff, &scope, RETRY_INITIAL, NULL));
            const int attempts = fault == 8 ? 51 : fault < 2 || fault == 6 ? 1 : 2;
            CHECK(trace.writes == attempts && !trace.successful && record->native_errno == -first);
            CHECK(trace.now <= LIMIT && !atomic_load(&scope.finished));
            if (fault == 3 || fault == 7) CHECK(!trace.wake);
            if (fault == 8) CHECK(trace.now == START + 49 * TICK);
        }
    }

    /* W's physical stop can precede a reserved P appearing. When H
     * and W stall, R must retry for that unreleased P even if it starts
     * late. After P_RELEASE the peer's stop is current. */
    for (int fault = 0; fault < 4; ++fault) {
        reset(1);
        uint64_t cutoff;
        CHECK(stop_scope(&scope, &intake.rescue, 0, PTG220_UNCONFIRMED,
                         START, &cutoff, NOTIFICATION) == 0);
        CHECK(atomic_load(&scope.kill_sent) == 1 && trace.writes == 1);
        const struct ptg220_birth p = {.pidfd = fault == 3 ? -1 : P};
        const int released = fault == 2;
        if (fault == 1) trace.now = START + 49 * TICK;
        trace.failure_until = trace.now + TICK;
        trace.error = -ENOMEM;
        const int first = stop_scope(&scope, &intake.rescue, 1, PTG220_UNCONFIRMED,
                                     trace.now, &cutoff, NOTIFICATION);
        CHECK(first == -ENOMEM && cutoff == LIMIT && trace.notify == 2);
        CHECK(retry_controller_stop(&intake.rescue, first, RETRY_TIMER, cutoff, &scope,
                                    reaper_retry_stage(&p, released), NULL) == (fault < 2));
        CHECK(trace.writes == (fault < 2 ? 4 : 3) && trace.successful == (fault < 2 ? 2 : 1));
        CHECK(trace.wake == (fault < 2 ? trace.failure_until : 0));
        CHECK(scope.evidence.controller_stop[1].kill.native_errno == ENOMEM);
        CHECK(atomic_load(&scope.stop_owner) == 1 && !atomic_load(&scope.finished));
    }

    /* R can start just before W's fence milestone. A born P warrants
     * a retry beyond it, but never at the remaining half or C. Preserve
     * the selected owner loss even when a later write succeeds. */
    for (int released = 0; released <= 1; ++released) {
        for (int fault = 0; fault < 5; ++fault) {
            reset(1);
            scope.evidence.deadline = START;
            trace.now = fault == 3 ? LIMIT : START + 49 * TICK;
            trace.failure_until = trace.now + TICK;
            trace.error = -ENOMEM;
            if (fault == 1) trace.resume_at = trace.now + (LIMIT - trace.now) / 2;
            if (fault == 2) trace.resume_at = LIMIT;
            if (fault == 4) trace.peer_stopped = 1;
            uint64_t cutoff;
            const int first = stop_scope(&scope, &intake.rescue, 1, PTG220_OWNER_ENDED,
                                         trace.now, &cutoff, NOTIFICATION);
            CHECK(first == -ENOMEM && cutoff == LIMIT && trace.notify == 1);
            const int recovered = !fault || (fault == 4 && !released);
            CHECK(retry_controller_stop(&intake.rescue, first, RETRY_TIMER, cutoff, &scope,
                                        reaper_retry_stage(&intake.payload, released), NULL) == recovered);
            CHECK(trace.successful == recovered && trace.writes == (recovered ? 3 : fault == 3 ? 1 : 2));
            if (recovered) CHECK(trace.now == START + 50 * TICK);
            CHECK(scope.evidence.controller_stop[1].cause == PTG220_OWNER_ENDED);
            CHECK(scope.evidence.controller_stop[1].kill.native_errno == ENOMEM);
            CHECK(atomic_load(&scope.stop_owner) == 2 && !atomic_load(&scope.finished));
        }
    }

    /* A clone can cross the original stop. W's post-adoption write
     * retains its own receipt and has half of the *remaining* time. */
    for (int fault = 0; fault < 5; ++fault) {
        reset(1);
        ptg220_lease_seal(&scope.lease);
        atomic_store(&scope.kill_sent, 1);
        trace.now = LIMIT - 4 * TICK;
        scope.evidence.reaper.after_ns = trace.now;
        trace.error = fault == 1 ? -EPERM : -EAGAIN;
        if (fault) trace.failure_until = trace.now + TICK;
        if (fault == 3) trace.resume_at = LIMIT - 2 * TICK;
        if (fault == 4) trace.resume_at = LIMIT;
        CHECK(stopped_after_adoption(&scope, &intake.rescue, RETRY_TIMER, LIMIT) == (fault == 0 || fault == 2));
        CHECK(trace.writes == (fault < 2 ? 1 : fault == 2 ? 3 : 2));
        const struct ptg220_native_action *record = &scope.evidence.stop_after_reaper;
        CHECK(record->called == 1 && record->native_errno == (fault ? -trace.error : 0));
        CHECK(record->native_return == (fault ? -1 : 1) && record->before_ns == LIMIT - 4 * TICK);
        CHECK(!atomic_load(&scope.finished) && atomic_load(&scope.kill_sent) == 1 && !trace.notify);
    }
    return 0;
}

static int watchdog_retry_cases(void) {
    /* R publishes C and stalls before the physical stop. H is absent.
     * W runs just before its midpoint. A synthetic timeout error without
     * an actual timer event is not permission to continue retrying. */
    const uint64_t midpoint = START + 50 * TICK;
    /* Test the branch into the original peek, not a synthetic wait
     * receipt. A simultaneous timer cannot grant authority to fence. */
    for (int ready = 1; ready <= 2; ++ready) {
        reset(1);
        trace.simultaneous = ready;
        int expired;
        CHECK(!observe_reaper(&intake.reaper, LIMIT, RETRY_TIMER, &scope.evidence.reaper_peek,
                              &expired));
        CHECK(!expired && trace.peeks == 1 && !trace.invalid);
        CHECK(!watchdog_can_fence(&scope, &intake.rescue, RETRY_TIMER, LIMIT, expired, 0, -ENOMEM));
        CHECK(!trace.writes && !trace.signaled);
    }
    /* R's stop is not a completion. Force W's first write to return at
     * or after the midpoint, with and without an intervening R stop. */
    for (int i = 0; i < 6; ++i) {
        reset(1);
        publish_cutoff(1, LIMIT);
        trace.now = midpoint - TICK;
        trace.error = -ENOMEM;
        trace.first_only = 1;
        trace.first_return = midpoint + (i % 3) * TICK;
        uint64_t cutoff;
        const int first = stop_scope(&scope, &intake.rescue, 0, PTG220_UNCONFIRMED,
                                     trace.now, &cutoff, NOTIFICATION);
        CHECK(first == -ENOMEM && cutoff == LIMIT);
        CHECK(scope.evidence.controller_stop[0].kill.after_ns == trace.first_return);
        if (i >= 3) atomic_store(&scope.kill_sent, 1);
        int deferred, expired;
        CHECK(!retry_controller_stop(&intake.rescue, first, RETRY_TIMER, cutoff, &scope,
                                     RETRY_INITIAL, &deferred));
        CHECK(trace.writes == 1 && deferred == -ENOMEM);
        CHECK(observe_reaper(&intake.reaper, cutoff, RETRY_TIMER, &scope.evidence.reaper_peek,
                             &expired) == -ETIMEDOUT && expired);
        CHECK(trace.now == midpoint + (i % 3) * TICK);
        CHECK(watchdog_can_fence(&scope, &intake.rescue, RETRY_TIMER, cutoff, expired, 0, deferred));
        CHECK(trace.writes == 2 && trace.successful == 1 && !trace.invalid);
        CHECK(scope.evidence.controller_stop[0].kill.native_errno == ENOMEM && !atomic_load(&scope.finished));
    }
    for (int fault = 0; fault < 12; ++fault) {
        reset(1);
        publish_cutoff(1, LIMIT);
        trace.now = midpoint - (fault == 2 || fault == 3 ? 2 : 1) * TICK;
        trace.failure_until = midpoint;
        trace.error = -ENOMEM;
        uint64_t cutoff;
        const int first = stop_scope(&scope, &intake.rescue, 0, PTG220_UNCONFIRMED,
                                     trace.now, &cutoff, NOTIFICATION);
        CHECK(first == -ENOMEM && cutoff == LIMIT && trace.notify == 1);
        if (fault == 1) trace.error = -EPERM;
        if (fault == 2 || fault == 3) {
            if (fault == 2) trace.arm_error = -EIO;
            else trace.poll_error = -EIO;
        }
        int deferred;
        CHECK(!retry_controller_stop(&intake.rescue, first, RETRY_TIMER, cutoff, &scope,
                                     RETRY_INITIAL, &deferred));
        CHECK(trace.writes == 2 && deferred == (fault >= 1 && fault <= 3 ? 0 : -ENOMEM));
        trace.arm_error = fault == 4 ? -ETIMEDOUT : 0;
        trace.poll_error = 0;
        int expired;
        CHECK(observe_reaper(&intake.reaper, cutoff, RETRY_TIMER, &scope.evidence.reaper_peek,
                             &expired) == -ETIMEDOUT);
        CHECK(expired == (fault != 4));
        if (fault == 5) atomic_store(&scope.kill_sent, 1);
        if (fault == 6) atomic_store(&scope.finished, 1);
        if (fault == 8) trace.now = cutoff;
        if (fault == 9) trace.failure_until = midpoint + TICK;
        if (fault == 10) trace.failure_until = cutoff;
        if (fault == 11) {
            trace.failure_until = midpoint + TICK;
            trace.resume_at = midpoint + (cutoff - midpoint) / 2;
        }
        const int permitted = fault == 7;
        const int fence = watchdog_can_fence(&scope, &intake.rescue, RETRY_TIMER, cutoff,
                                              expired, permitted, deferred);
        CHECK(fence == (!fault || fault == 5 || fault == 6 || permitted || fault == 9));
        CHECK(trace.successful == (!fault || fault == 5 || fault == 9));
        CHECK(trace.writes == (!fault || fault == 5 ? 3 : fault == 9 ? 4 : fault == 10 ? 27 : fault == 11 ? 3 : 2));
        if (fault == 10) CHECK(trace.now == midpoint + 24 * TICK);
        CHECK(scope.evidence.controller_stop[0].kill.native_errno == ENOMEM);
        CHECK(atomic_load(&scope.stop_owner) == 2 && atomic_load(&scope.kill_sent) == (fault == 5));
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

static int reaper_loss_cases(void) {
    short seen;
    const uint64_t hard = LIMIT + PTG220_SETTLEMENT_NS;
    /* P is live and no inspection tick has elapsed. W is stalled.
     * Losing R without its final publication precludes a result even
     * if an earlier physical stop was already recorded. */
    for (int stopped = 0; stopped <= 1; ++stopped) {
        reset(1);
        trace.stalled = BIT(W);
        if (stopped) {
            intake.cutoff = LIMIT;
            atomic_store(&scope.kill_sent, 1);
        }
        CHECK(ptg220_intake_poll(&intake, CONTROL, W, hard, &seen) == -EUCLEAN && !seen);
        CHECK(trace.intake_waits == 1 && trace.probes == 1 && trace.now == START);
        CHECK(intake.watch_reaper == -1 && intake.reaper.pidfd == R && trace.terminal == BIT(R));
        uint64_t cutoff = stopped ? LIMIT : hard;
        ptg220_intake_abort(&intake, &cutoff);
        CHECK(trace.writes == 1 && trace.signaled == BOTH && cutoff == LIMIT);
    }

    /* A message arriving just after the R notification still goes
     * to the normal decoder. It does not erase the observation. */
    reset(1);
    trace.queued = 1;
    CHECK(ptg220_intake_poll(&intake, CONTROL, W, hard, &seen) == 0 && seen == POLLIN);
    CHECK(trace.intake_waits == 1 && trace.probes == 1 && !trace.writes);
    trace.queued = 0;
    CHECK(ptg220_intake_poll(&intake, CONTROL, W, hard, &seen) == -EUCLEAN && !seen);
    CHECK(trace.intake_waits == 1 && trace.probes == 2);

    /* A normally retired R may exit before H reads W's final packet.
     * B has no leaf and must continue waiting for its own handoff. */
    for (int boundary = 0; boundary <= 1; ++boundary) {
        reset(!boundary);
        if (boundary) {
            intake.terminal = NULL;
        } else {
            intake.cutoff = LIMIT;
            trace.terminal = BIT(P);
            atomic_store(&scope.kill_sent, 1);
            atomic_store(&scope.finished, 1);
        }
        const int peer = boundary ? PARENT : W;
        CHECK(ptg220_intake_poll(&intake, CONTROL, peer, hard, &seen) == 0 && seen == POLLIN);
        CHECK(trace.intake_waits == 2 && !trace.probes && !trace.writes && !trace.signaled);
        CHECK(intake.watch_reaper == -1 && intake.reaper.pidfd == R);
    }
    return 0;
}

static int setup_loss_cases(void) {
    short seen;
    const uint64_t hard = LIMIT + PTG220_SETTLEMENT_NS;
    /* H has ACKed R but has no G yet. R's first terminal observation is
     * enough to seal against any future birth, even before a tick. */
    reset(0);
    CHECK(ptg220_intake_poll(&intake, CONTROL, W, hard, &seen) == -EUCLEAN && !seen);
    CHECK(trace.intake_waits == 1 && !trace.samples && trace.now == START);
    uint64_t cutoff = hard;
    ptg220_intake_abort(&intake, &cutoff);
    CHECK(trace.prebirth == 1 && trace.signaled == BOTH && !trace.writes && cutoff == LIMIT);
    CHECK(ptg220_lease_before_birth(&scope.lease) == -ECANCELED);

    /* No setup poll before the existing inspection tick. H samples
     * loss twice. B always waits for its own independent handoff. */
    for (int fault = 0; fault < 4; ++fault) {
        reset(0);
        trace.timer_ticks = 2;
        trace.wake = intake.next_inspection;
        if (fault == 0) trace.event = -ECANCELED;
        if (fault == 1) {
            startup.deadline_ns = START + TICK;
            trace.event = -ETIMEDOUT;
        }
        if (fault == 2) intake.watch_reaper = intake.reaper.pidfd = -1;
        if (fault == 3) {
            intake.terminal = NULL;
            trace.event = -ECANCELED;
        }
        cutoff = startup.deadline_ns + PTG220_SETTLEMENT_NS;
        const int polled = ptg220_intake_poll(&intake, CONTROL, W, cutoff, &seen);
        CHECK(trace.now == START + 2 * TICK && trace.samples == (fault == 3 ? 0 : 2));
        if (fault < 2) {
            CHECK(polled == -EUCLEAN && !seen && intake.stop_pending == START + TICK);
            CHECK(trace.intake_waits == 2 && trace.probes == 1);
            ptg220_intake_abort(&intake, &cutoff);
            CHECK(trace.signaled == BOTH && trace.prebirth == 1 && !trace.writes);
            CHECK(cutoff == LIMIT + TICK);
        } else {
            CHECK(!polled && seen == POLLIN && !intake.stop_pending && !trace.probes);
            CHECK(trace.intake_waits == 3 && !trace.signaled && !trace.writes);
        }
    }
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

    /* W stopped an empty group after the reservation but before the
     * delayed birth. Both controllers now stall. Do not wait for 3/4. */
    reset(1);
    intake.payload.pidfd = -1;
    CHECK(!stop_scope(&scope, &intake.rescue, 0, PTG220_UNCONFIRMED, START,
                      &intake.cutoff, NOTIFICATION));
    CHECK(intake.cutoff == LIMIT && atomic_load(&scope.kill_sent));
    CHECK(inspect_progress(&intake, START + TICK, 1) == -EUCLEAN);
    trace.now = START + TICK;
    uint64_t selected = LIMIT;
    ptg220_intake_abort(&intake, &selected);
    CHECK(trace.writes == 2 && trace.signaled == BOTH && !trace.invalid);

    /* A successful physical write moves the next inspection. A queued
     * receipt gets decoded before the stall veto, unless C was reached. */
    reset(1);
    intake.cutoff = LIMIT;
    intake.next_inspection = LIMIT; /* inspect_cutoff initially armed C. */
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

int ptg220_join_original_with_timer(const struct ptg220_birth *birth, uint64_t until, int timer,
                                    struct ptg220_wait_record *record) {
    if (birth->pidfd != B || birth->pid != 21 || timer != JOIN ||
        trace.signaled != BIT(B) || !record) trace.invalid = 1;
    trace.join_end = until;
    return -ETIMEDOUT;
}

// PTG_EXTRACT caller.c|static void abort_lone_boundary(|int ptg220_coordinate(

/* Exercise the attempt marker at the real clone call. No pidfd is
 * published by this failing clone. The earlier branch never calls it. */
static int failed_watchdog_clone(struct ptg220_intake *h, struct ptg220_birth *birth) {
    if (!h->watchdog_attempted || birth != &h->watchdog || birth->pidfd >= 0)
        trace.invalid = 1;
    return -EAGAIN;
}

static int startup_failure(struct ptg220_intake h, int status) {
#define next_event(...) 0
#define ptg220_clone_controller(birth) failed_watchdog_clone(&h, birth)
#define enter_watchdog(...) (trace.invalid = 1)
// PTG_EXTRACT lifecycle.c|    if (status == 0) status = next_event(startup, -1, h.boundary.pidfd|    const int inherited_by_watchdog[]
#undef enter_watchdog
#undef ptg220_clone_controller
#undef next_event
    intake = h;
    return status;
}

static void initial_rollback(struct ptg220_intake *h, int status, uint64_t cutoff) {
    struct ptg220_evidence evidence = {0};
// PTG_EXTRACT caller.c|    if (status < 0) abort_lone_boundary(|    if (status == 0) status = ptg220_intake_hold_reaper(
}

static int lone_boundary_cases(void) {
    for (int i = 0; i < 6; ++i) {
        reset(0);
        intake.boundary = (struct ptg220_birth){.pid = 21, .pidfd = B};
        intake.watchdog.pidfd = intake.reaper.pidfd = -1;
        intake.watch_watchdog = intake.watch_reaper = -1;
        if (i == 2) intake.boundary.pid = 0;
        if (i == 3) trace.boundary_error = -EPERM;
        if (i == 4) trace.now = LIMIT;
        if (i == 5) trace.now = LIMIT - 1;
        const int status = startup_failure(intake, i == 1 ? 0 : -EPIPE);
        CHECK(status == (i == 1 ? -EAGAIN : -EPIPE));
        initial_rollback(&intake, status, LIMIT);
        CHECK(trace.signaled == (i == 1 || i == 2 ? 0 : BIT(B)));
        CHECK(trace.join_end == (i == 0 ? START + TICK : i == 5 ? LIMIT : 0));
    }
    return 0;
}

int ptg220_bootstrap_receive(int fd, struct ptg220_bootstrap_message *msg) {
    if (trace.receiver) {
        if (fd != startup.custody || fd < W_CUSTODY || fd > B_CONTROL || ++trace.receipt_reads != 1)
            return -EINVAL;
        *msg = (struct ptg220_bootstrap_message){
            .packet = trace.receipts[fd - W_CUSTODY], .sender = 31,
            .real_gid = startup.original_ids.gid, .sender_pidfd = H_REPORT, .birth_pidfd = -1,
        };
        return 1;
    }
    if (fd != CONTROL || !msg) trace.invalid = 1;
    return ++trace.setup_reads == 1 ? -EAGAIN : 1;
}

// PTG_EXTRACT helper_startup.c|static int intake_time(|static int caller_step(

static void prepare_transfer(void) {
    reset(1);
    /* Keep the payload deadline distinct from the earlier selected cutoff. */
    startup.deadline_ns = scope.evidence.deadline = LIMIT + 7 * TICK;
    terminal.cutoff_ns = startup.deadline_ns + PTG220_SETTLEMENT_NS;
    startup.intake = (struct ptg220_birth){.pid = 31, .pidfd = H};
    startup.boundary = intake.boundary = (struct ptg220_birth){.pid = 23, .pidfd = B};
    intake.watchdog.pid = 17;
    intake.reaper.pid = 19;
    intake.watchdog_custody = W_CUSTODY;
    intake.reaper_custody = R_CUSTODY;
    intake.boundary_control = B_CONTROL;
    publish_cutoff(1, LIMIT);
}

static int timer_transfer_cases(void) {
    const pid_t subjects[] = {17, 19, 23};
    for (unsigned mask = 0; mask < 8; ++mask) {
        prepare_transfer();
        trace.failed = mask;
        const int expected = (mask & 1) ? -EPIPE : mask ? -EIO : 0;
        CHECK(inspect_cutoff(&intake, START) == expected);
        CHECK(trace.sent == 7 && intake.cutoff == LIMIT && terminal.cutoff_ns == LIMIT);
        CHECK(trace.wake == LIMIT && intake.timer_verified_ns == START);
        /* The first failure survives a later poll, without duplicate sends. */
        trace.failed = 0;
        CHECK(inspect_cutoff(&intake, START + TICK) == expected && intake.cutoff_failure == expected);
        for (unsigned i = 0; i < 3; ++i) {
            if (mask & BIT(i)) continue;
            struct ptg220_bootstrap_message msg = {
                .packet = trace.receipts[i], .sender_pidfd = H_REPORT, .birth_pidfd = -1,
            };
            const int closed = trace.receipt_closes;
            CHECK(!consume_timer_receipt(&msg, subjects[i], startup.deadline_ns, LIMIT));
            CHECK(trace.receipt_closes == closed + 1 && msg.sender_pidfd == -1);
        }
    }
    prepare_transfer();
    trace.arm_error = -EIO;
    CHECK(inspect_cutoff(&intake, START) == -EIO && !trace.sent && !intake.timer_verified_ns);
    prepare_transfer();
    intake.terminal = NULL; /* B observes C but cannot send a receipt on H's behalf. */
    CHECK(!inspect_cutoff(&intake, START) && intake.cutoff == LIMIT && !trace.sent && !trace.timer_request);

    /* A packet can be timely at poll but late after sender binding and close.
     * All three recipients retain their own fence on rejection. */
    for (int i = 0; i < 3; ++i) {
        for (int fault = 0; fault < 8; ++fault) {
            prepare_transfer();
            CHECK(!inspect_cutoff(&intake, START));
            trace.receiver = subjects[i];
            startup.custody = W_CUSTODY + i;
            trace.closed_at = LIMIT - 1;
            if (fault == 1) trace.closed_at = LIMIT;
            if (fault == 2) trace.closed_at = LIMIT + 1;
            if (fault == 3) trace.receipts[i].pid = (uint32_t)subjects[(i + 1) % 3];
            if (fault == 4) trace.receipts[i].cutoff_ns++;
            if (fault == 5) trace.receipts[i].deadline_ns--;
            if (fault == 6) trace.receipts[i].native_wait.called = 1;
            if (fault == 7) startup.intake.pid++;
            if (i == 2) {
                struct ptg220_intake boundary = intake;
                boundary.terminal = NULL;
                boundary.cutoff = boundary.timer_verified_ns = 0;
                const int status = boundary_watch(&boundary, B_CONTROL, &startup.intake);
                CHECK(status == (fault ? -ETIMEDOUT : 0) && boundary.cutoff == LIMIT);
            } else {
                const int expected = !fault ? 0 : fault <= 2 ? -ETIME : -EPROTO;
                CHECK(finish_intake_fence(&startup, LIMIT, JOIN) == expected);
            }
            CHECK(trace.receipt_reads == 1 && trace.receipt_closes == 1);
            CHECK(trace.signaled == (fault ? BIT(H) : 0) && trace.now >= trace.closed_at);
        }
    }
    return 0;
}

static int bootstrap_phase_cases(void) {
    const enum ptg220_failure_stage stages[] = {
        PTG220_FAILURE_A_BOOTSTRAP_BEGIN, PTG220_FAILURE_A_BOOTSTRAP_COMMIT, PTG220_FAILURE_A_INTAKE_RESULT,
    };
    reset(0);
    for (int fail = 1; fail <= 3; ++fail) {
        int status, calls = 0;
#define ptg220_bootstrap_begin(...) (++calls == fail ? -EIO : 0)
#define ptg220_bootstrap_commit(...) (++calls == fail ? -EIO : 0)
#define read_intake_result(...) (++calls == fail ? -EIO : 0)
#define close_fd(...) ((void)0)
#define ptg220_descriptor_drop(...) ((void)0)
// PTG_EXTRACT caller.c|    enum ptg220_failure_stage failure_stage =|    if (!state.granted && state.intake.pidfd
#undef ptg220_descriptor_drop
#undef close_fd
#undef read_intake_result
#undef ptg220_bootstrap_commit
#undef ptg220_bootstrap_begin
        CHECK(status == -EIO && calls == fail && failure_stage == stages[fail - 1]);
        /* Run the caller's actual pre-seal projection. An earlier, more
         * specific intake error must survive the generic failing step. */
        const uint64_t cutoff = LIMIT;
        for (int prior = 0; prior <= 1; ++prior) {
            struct ptg220_evidence evidence = {.cutoff = cutoff};
            if (prior) ptg220_note_settlement_failure(&evidence.intake_failure,
                PTG220_FAILURE_A_RESULT_POLL, -ETIMEDOUT, cutoff, 0, NULL);
// PTG_EXTRACT caller.c|    evidence.final_error = status|    const int sealed = ptg220_evidence_seal(&evidence);
            CHECK(evidence.final_error == EIO && evidence.intake_failure.cutoff_ns == LIMIT);
            CHECK(evidence.intake_failure.stage == (prior ? PTG220_FAILURE_A_RESULT_POLL : stages[fail - 1]));
            CHECK(evidence.intake_failure.status == (prior ? -ETIMEDOUT : -EIO));
        }
    }
    return 0;
}

static int setup_owner_cases(void) {
    reset(1);
    startup.channel = CONTROL;
    startup.deadline = JOIN;
    startup.owner_count = PTG_OWNER_WATCH_MAX;
    for (unsigned i = 0; i < startup.owner_count; ++i) startup.owners[i] = 100 + (int)i;
    trace.setup_message = 1;
    trace.setup_count = 1;
    struct ptg220_bootstrap_message msg;
    CHECK(receive_step(&startup, PTG220_W_OWNER, &msg) == 1 && trace.setup_reads == 2);
    trace.setup_count = startup.owner_count;
    CHECK(intake_ready(&startup, trace.setup_count) == 0);
    for (unsigned i = 1; i <= trace.setup_count; ++i) {
        trace.lost_slot = i;
        CHECK(intake_ready(&startup, trace.setup_count) == -ECANCELED);
    }
    const enum ptg220_bootstrap_step steps[] = {PTG220_W_REQUEST, PTG220_W_DESCRIPTOR, PTG220_COMMIT_H};
    for (unsigned i = 0; i < sizeof steps / sizeof steps[0]; ++i) {
        trace.setup_reads = 0;
        CHECK(receive_step(&startup, steps[i], &msg) == -ECANCELED && trace.setup_reads == 1);
    }
    trace.interrupted = 1;
    trace.now = LIMIT;
    trace.setup_reads = 0;
    CHECK(receive_step(&startup, PTG220_COMMIT_H, &msg) == -ETIMEDOUT && trace.setup_reads == 1);
    trace.interrupted = 0;
    trace.setup_message = 0;
    CHECK(intake_ready(&startup, trace.setup_count) == -ECANCELED);
    trace.setup_timer = 1;
    CHECK(intake_ready(&startup, trace.setup_count) == -ETIMEDOUT);
    CHECK(intake_ready(&startup, 0) == -EPROTO);
    CHECK(intake_ready(&startup, PTG_OWNER_WATCH_MAX + 1) == -EPROTO);
    return 0;
}

static int terminal_peer_cases(void) {
    const uint64_t hard = LIMIT + PTG220_SETTLEMENT_NS;
    short seen;
    for (int caller = 0; caller < 2; ++caller) {
        for (int k = 0; k < 6; ++k) {
            reset(1);
            intake.cutoff = LIMIT;
            trace.peer_exit = k == 4 ? 2 : 1; /* 2 = pidfd observation disagrees. */
            trace.ready = k == 1;
            trace.queued = k != 2;
            trace.probe_interrupt = k == 5;
            if (k == 3) trace.resume_at = LIMIT;
            const int status = caller ? poll_intake_result(CONTROL, JOIN, W, LIMIT)
                                      : ptg220_intake_poll(&intake, CONTROL, W, hard, &seen);
            const int expected = k == 2 ? -ECHILD : k == 3 ? -ETIMEDOUT : k == 4 ? -EPROTO : 0;
            CHECK(status == expected);
            CHECK(caller || (seen == (status ? 0 : POLLIN)));
            CHECK(trace.intake_waits == 1 && !trace.writes && !trace.signaled);
            CHECK(trace.probes == (k == 1 || k == 4 ? 0 : k == 5 ? 2 : 1));
        }
        /* A final packet can share the wake with peer closure. Neither
         * a hangup alone nor a descriptor error is a readable result. */
        const short events[] = {POLLHUP | POLLIN, POLLHUP, POLLERR | POLLIN, POLLNVAL};
        const int expected[] = {0, -ECHILD, -EPROTO, -EPROTO};
        for (unsigned i = 0; i < sizeof(events) / sizeof(events[0]); ++i) {
            reset(1);
            intake.cutoff = LIMIT;
            trace.peer_exit = 1;
            trace.duplicate = !caller;
            trace.probe_events = events[i];
            const int status = caller ? poll_intake_result(CONTROL, JOIN, W, LIMIT)
                                      : ptg220_intake_poll(&intake, CONTROL, W, hard, &seen);
            CHECK(status == expected[i] && trace.intake_waits == 1 && trace.probes == 1);
            CHECK(caller || (seen == (status ? 0 : events[i]) && intake.watch_watchdog == -1));
            CHECK(intake.watchdog.pidfd == W && !trace.writes && !trace.signaled);
        }
    }
    reset(1);
    trace.peer_exit = trace.hard_ready = trace.queued = 1;
    CHECK(poll_intake_result(CONTROL, JOIN, W, LIMIT) == -ETIMEDOUT && !trace.probes);
    for (int boundary = 0; boundary < 2; ++boundary) {
        reset(1);
        if (boundary) intake.terminal = NULL;
        trace.peer_exit = trace.queued = 1;
        const uint64_t limit = boundary ? hard : LIMIT;
        CHECK(ptg220_intake_poll(&intake, CONTROL, W, limit, &seen) == -ECHILD);
        CHECK(!seen && !trace.probes);
    }
    return 0;
}

int run_cases(void) {
    /* Check equality before driving any poll loop with a frozen clock. */
    reset(1);
    intake.cutoff = LIMIT;
    CHECK(!inspect_cutoff(&intake, LIMIT - 1));
    CHECK(inspect_cutoff(&intake, LIMIT) == -ETIMEDOUT);
    int result = published_stop_cases();
    if (!result) result = timer_transfer_cases();
    if (!result) result = bootstrap_phase_cases();
    if (!result) result = reservation_cases();
    if (!result) result = stop_cases();
    if (!result) result = controller_stop_cases();
    if (!result) result = watchdog_retry_cases();
    if (!result) result = retirement_cases();
    if (!result) result = reaper_loss_cases();
    if (!result) result = setup_loss_cases();
    if (!result) result = decision_cases();
    if (!result) result = terminal_peer_cases();
    if (!result) result = lone_boundary_cases();
    if (!result) result = setup_owner_cases();
    return result;
}

#ifndef PTG_REPLAY_OBJECT
int main(void) {
    return run_cases() != 0;
}
#endif
