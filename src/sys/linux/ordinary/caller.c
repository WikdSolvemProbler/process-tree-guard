// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "lifecycle.h"
#include "bootstrap.h"
#include "bootstrap_wire.h"
#include "evidence.h"
#include "native_syscall.h"

#include <errno.h>
#include <signal.h>
#include <string.h>
#include <sys/wait.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

/* The Rust executable ignores SIGPIPE at startup. Our native child uses
 * execve directly and would otherwise inherit that choice. Library callers
 * keep their own policy. Only the one-shot CLI changes this disposition. */
int ptg220_cli_sigpipe(int ignore) {
    struct sigaction action = {0};
    action.sa_handler = ignore ? SIG_IGN : SIG_DFL;
    if (sigemptyset(&action.sa_mask) < 0) return -errno;
    return sigaction(SIGPIPE, &action, NULL) == 0 ? 0 : -errno;
}

static void close_fd(int fd) {
    if (fd >= 0) (void)close(fd);
}

static int valid_bracket(const struct ptg220_wait_record *record, uint64_t cutoff) {
    return record->frame.called == 1 && record->frame.native_size == 128 &&
        record->before_error == 0 && record->after_error == 0 &&
        record->before_ns <= record->after_ns && record->after_ns < cutoff;
}

static int consistent_wait(const struct ptg220_wait_record *record);

static int normal_root_receipt(const struct ptg220_wait_record *record, uint64_t cutoff) {
    const struct ptg_wait_frame *const frame = &record->frame;
    return valid_bracket(record, cutoff) && consistent_wait(record) && record->native_options == (WEXITED | WNOHANG) &&
        record->expected_pid > 0 && frame->pid == record->expected_pid && frame->result == 0 &&
        frame->call_errno == 0 && frame->signal_errno == 0 && frame->signo == SIGCHLD &&
        frame->uid == 0 && frame->code == CLD_EXITED && frame->status == 0;
}

static int exact_empty(const struct ptg220_wait_record *record, uint64_t cutoff, int peek) {
    const struct ptg_wait_frame *const frame = &record->frame;
    return valid_bracket(record, cutoff) && consistent_wait(record) && record->expected_pid == 0 &&
        record->native_options == (WEXITED | WNOHANG | __WALL | (peek ? WNOWAIT : 0)) &&
        frame->result == -1 && frame->call_errno == ECHILD && frame->pid == 0 && frame->signo == 0 &&
        frame->signal_errno == 0 && frame->code == 0 && frame->uid == 0 && frame->status == 0;
}

/* Wait frames are projections of the retained kernel bytes. Reject a
 * contradictory projection even if both outer messages copied it verbatim. */
static int consistent_wait(const struct ptg220_wait_record *record) {
    siginfo_t raw;
    _Static_assert(sizeof(raw) == sizeof(record->siginfo), "wait siginfo size");
    memcpy(&raw, record->siginfo, sizeof raw);
    const struct ptg_wait_frame *f = &record->frame;
    return raw.si_signo == f->signo && raw.si_errno == f->signal_errno &&
           raw.si_code == f->code && raw.si_pid == f->pid &&
           raw.si_uid == f->uid && raw.si_status == f->status;
}

/* Recovery is irreversible for reporting purposes. A successful retry
 * cannot authorize a normal result, even if every later wait succeeded. */
static int unused_action(const struct ptg220_native_action *action) {
    return !action->called && !action->native_return && !action->native_errno &&
           !action->before_ns && !action->after_ns && !action->before_error && !action->after_error;
}

static int unused_failure(const struct ptg220_settlement_failure *failure) {
    /* The entire record is initialized to zero. The size checks exclude
     * padding in both fixed-width structures before comparing the bytes. */
    _Static_assert(sizeof(struct ptg220_settlement_failure) == 4 * 4 + 8 + 56,
                   "settlement failure layout");
    static const struct ptg220_settlement_failure empty = {0};
    return memcmp(failure, &empty, sizeof empty) == 0;
}

/* Both controllers sample after classifying the wake. Only the
 * reaper can report a natural exit before the command deadline. */
static int possible_stop(const struct ptg220_stop_evidence *stop, uint64_t deadline, int watchdog) {
    if (!stop->observed_ns || stop->reserved) return 0;
    switch (stop->cause) {
        case PTG220_UNCONFIRMED:
        case PTG220_OWNER_ENDED: return 1;
        case PTG220_EXITED: return !watchdog || stop->observed_ns >= deadline;
        case PTG220_TIMED_OUT: return stop->observed_ns >= deadline;
        default: return 0;
    }
}

int ptg220_valid_scope(const struct ptg220_evidence *evidence,
                                const struct ptg220_caller_retirement *retirement,
                                uint64_t outcome, uint32_t value) {
    const uint64_t cap = evidence->cutoff;
    const struct ptg220_native_action *kill = &evidence->controller_stop[1].kill;
    const struct ptg220_native_action *retire = &evidence->retire;
    const struct ptg220_wait_record *payload = &evidence->payload;
    const struct ptg220_birth original = {.pid = payload->expected_pid, .pidfd = -1};
    if (evidence->version != PTG220_EVIDENCE_VERSION ||
        !unused_action(&evidence->fence_reaper) || !unused_action(&evidence->stop_after_reaper) ||
        evidence->stop_owner < 1 || evidence->stop_owner > 2 ||
        !evidence->deadline || evidence->final_error || evidence->watchdog_error ||
        !unused_failure(&retirement->failure) ||
        evidence->leaf_inode == 0 || evidence->leaf_mount == 0 ||
        original.pid <= 0 || payload->native_options != (WEXITED | WNOHANG) ||
        !valid_bracket(payload, cap) || !ptg220_original_terminal(&original, payload) ||
        !consistent_wait(payload) ||
        !normal_root_receipt(&evidence->reaper, cap) ||
        !exact_empty(&evidence->reaper_empty, cap, 0) ||
        !exact_empty(&evidence->watchdog_empty, cap, 0) ||
        kill->called != 1 || kill->native_return != 1 || kill->native_errno != 0 ||
        kill->before_error != 0 || kill->after_error != 0 || kill->before_ns > kill->after_ns ||
        kill->after_ns >= cap || retire->called != 1 || retire->native_return != 0 ||
        retire->native_errno != 0 || retire->before_error != 0 || retire->after_error != 0 ||
        retire->before_ns > retire->after_ns || retire->after_ns >= cap) return 0;
    const struct ptg220_wait_record *const peek = &evidence->reaper_peek;
    const struct ptg220_wait_record *const reaped = &evidence->reaper;
    if (!valid_bracket(peek, cap) || peek->native_options != (WEXITED | WNOHANG | WNOWAIT) ||
        reaped->native_options != (WEXITED | WNOHANG) || peek->expected_pid != reaped->expected_pid ||
        memcmp(&peek->frame, &reaped->frame, sizeof(peek->frame)) != 0 ||
        memcmp(peek->siginfo, reaped->siginfo, sizeof(peek->siginfo)) != 0 ||
        retirement->authenticated_ns == 0 || retirement->authenticated_ns > retirement->submit_before_ns ||
        retirement->submit_before_ns > retirement->submit_after_ns || retirement->submit_after_ns >= cap ||
        retirement->submit_before_ns > evidence->watchdog_ack_ns ||
        peek->after_ns > evidence->watchdog_ack_ns || evidence->watchdog_ack_ns > reaped->before_ns ||
        !unused_failure(&evidence->watchdog_failure)) return 0;
    const struct ptg220_stop_evidence *const first_stop =
        &evidence->controller_stop[evidence->stop_owner - 1];
    const uint64_t observed = first_stop->observed_ns;
    const struct ptg220_stop_evidence *w = &evidence->controller_stop[0];
    if (evidence->stop_owner == 1 || w->observed_ns || w->cause || w->reserved || !unused_action(&w->kill)) {
        /* Either controller can sample first and lose the CAS. Neither
         * physical action can finish before the winner's sample. */
        if (!possible_stop(w, evidence->deadline, 1) ||
            w->kill.called != 1 || w->kill.native_return != 1 || w->kill.native_errno ||
            w->kill.before_error || w->kill.after_error || !w->observed_ns ||
            w->kill.before_ns != w->observed_ns || w->kill.after_ns < w->kill.before_ns ||
            w->kill.after_ns < observed || w->kill.after_ns > peek->before_ns) return 0;
    }
    /* Enforce only causal order. In particular a send can return after
       its peer received the ACK, and either controller may be preempted. */
    /* Only a natural stop may publish a natural exec refusal. */
    if ((first_stop->cause != PTG220_EXITED && evidence->natural_exec_errno != 0) ||
        observed > kill->after_ns || retire->after_ns > peek->before_ns ||
        kill->before_ns != evidence->controller_stop[1].observed_ns ||
        kill->after_ns > payload->before_ns || payload->after_ns > evidence->reaper_empty.before_ns ||
        evidence->reaper_empty.after_ns > retire->before_ns ||
        retire->after_ns > retirement->authenticated_ns ||
        reaped->after_ns > evidence->watchdog_empty.before_ns ||
        !possible_stop(&evidence->controller_stop[1], evidence->deadline, 0) ||
        (outcome == PTG220_EXITED && (payload->frame.code != CLD_EXITED ||
                                      value != (uint32_t)payload->frame.status)) ||
        (outcome == PTG220_SIGNALED && (payload->frame.code == CLD_EXITED ||
                                        value != (uint32_t)payload->frame.status)) ||
        (outcome == PTG220_EXEC_REFUSED &&
         (payload->frame.code != CLD_EXITED || payload->frame.status != 125))) return 0;
    const uint64_t earlier = observed < evidence->deadline ? observed : evidence->deadline;
    if (observed == 0 || earlier > UINT64_MAX - PTG220_SETTLEMENT_NS ||
        cap != earlier + PTG220_SETTLEMENT_NS) return 0;

    return ptg220_stop_matches_result(first_stop->cause, evidence->natural_exec_errno, outcome, value);
}

/* This is the order of successful wait calls, not of process exits.
 * H obtains W's report, joins W, joins B and then proves its own empty
 * child set. Equal samples are valid at the clock's resolution. */
int ptg220_valid_intake(const struct ptg220_evidence *e, pid_t intake_pid, uint64_t code, uint32_t value) {
    const uint64_t end = e->cutoff;
    /* These five processes coexist before release in one PID namespace.
     * Distinct numbers are necessary, never a substitute for pidfd waits. */
    const pid_t cohort[] = {intake_pid, e->bootstrap.expected_pid, e->watchdog.expected_pid,
                            e->reaper.expected_pid, e->payload.expected_pid};
    for (size_t i = 0; i < sizeof cohort / sizeof cohort[0]; ++i) {
        if (cohort[i] <= 0) return 0;
        for (size_t j = 0; j < i; ++j)
            if (cohort[i] == cohort[j]) return 0;
    }
    /* H cannot supply A's future joins or failed-adoption records. */
    static const struct ptg220_wait_record unused = {0};
    return !e->caller_adoptees && !e->caller_drain_error &&
        !memcmp(&e->intake, &unused, sizeof unused) &&
        !memcmp(&e->caller_empty, &unused, sizeof unused) &&
        !memcmp(&e->caller_first_adoptee, &unused, sizeof unused) &&
        !memcmp(&e->caller_drain, &unused, sizeof unused) &&
        unused_failure(&e->intake_failure) &&
        e->intake_timer_verified_ns && e->intake_timer_verified_ns < end &&
        e->intake_timer_verified_ns <= e->caller_retirement.authenticated_ns &&
        ptg220_valid_scope(e, &e->caller_retirement, code, value) &&
        e->controller_stop[e->stop_owner - 1].observed_ns <= e->intake_timer_verified_ns &&
        e->intake_timer_verified_ns <= e->reaper_peek.before_ns &&
        normal_root_receipt(&e->watchdog, end) && normal_root_receipt(&e->bootstrap, end) &&
        exact_empty(&e->intake_empty, end, 0) &&
        e->caller_retirement.submit_after_ns <= e->watchdog.before_ns &&
        e->watchdog_empty.after_ns <= e->watchdog.before_ns &&
        e->watchdog.after_ns <= e->bootstrap.before_ns &&
        e->bootstrap.after_ns <= e->intake_empty.before_ns;
}

static int read_result(struct ptg220_intake *state, const struct ptg220_birth *r,
                       struct ptg220_result *result, uint64_t *cutoff,
                       struct ptg220_evidence *evidence, int *r_retired,
                       struct ptg220_caller_retirement *retirement) {
    struct ptg220_settlement_failure *const failure = &retirement->failure;
again: ;
    short events = 0;
    int polled = ptg220_intake_poll(state, state->watchdog_control, state->watchdog.pidfd,
                                   state->startup->deadline_ns + PTG220_SETTLEMENT_NS, &events);
    if (state->cutoff != 0) *cutoff = state->cutoff;
    const int expired = polled == -ETIMEDOUT;
    if (polled < 0 && !expired) return ptg220_note_settlement_failure(failure,
        PTG220_FAILURE_A_RESULT_POLL, polled, *cutoff, 0, NULL);
    if (!(events & POLLIN)) {
        return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_RESULT_POLL,
            expired ? -ETIMEDOUT : -ECHILD, *cutoff, events, NULL);
    }

    struct ptg220_bootstrap_message msg;
    struct ptg220_receive_observation observed_receive;
    int outcome = ptg220_bootstrap_receive_observed(state->watchdog_control, &msg, &observed_receive);
    if (outcome < 0) {
        return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_RESULT_RECEIVE,
            expired ? -ETIMEDOUT : outcome, *cutoff, outcome, &observed_receive);
    }
    if (msg.packet.step == PTG220_G_CREATED || msg.packet.step == PTG220_P_BIRTH) {
        outcome = expired || *r_retired ? -EPROTO : ptg220_intake_hold_object(state, &msg);
        ptg220_bootstrap_close(&msg);
        if (outcome < 0)
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_RESULT_RECEIVE,
                outcome, *cutoff, 0, &observed_receive);
        goto again;
    }
    if (msg.packet.step == PTG220_W_FAILURE) {
        const uint64_t error = msg.packet.payload;
        if (ptg220_authenticate_sender(&msg, &state->watchdog, 0, state->startup->original_ids.gid) < 0 ||
            msg.packet.pid != (uint32_t)state->watchdog.pid || msg.packet.deadline_ns != state->startup->deadline_ns ||
            msg.birth_pidfd < 0 || error == 0 || error > INT32_MAX ||
            msg.packet.cutoff_ns == 0 || msg.packet.cutoff_ns > *cutoff) {
            ptg220_bootstrap_close(&msg);
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_W_FAILURE_ENVELOPE,
                -EPROTO, *cutoff, 0, &observed_receive);
        }
        struct ptg220_evidence observed;
        outcome = ptg220_evidence_read(msg.birth_pidfd, &observed);
        ptg220_bootstrap_close(&msg);
        if (outcome < 0) {
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_SEALED_READ,
                outcome, *cutoff, 0, &observed_receive);
        }
        if (observed.deadline != state->startup->deadline_ns ||
            observed.cutoff != msg.packet.cutoff_ns || observed.watchdog_error != (int)error) {
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_SCOPE_MATCH,
                -EPROTO, *cutoff, 0, &observed_receive);
        }
        *evidence = observed;
        *cutoff = observed.cutoff;
        return expired ? ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_RESULT_POLL,
            -ETIMEDOUT, *cutoff, events, &observed_receive) : -(int)error;
    }
    if (msg.packet.step == PTG220_R_SETTLED) {
        const uint64_t accepted_cutoff = msg.packet.cutoff_ns;
        if (state->payload.pidfd < 0 || *r_retired || msg.sender != r->pid || msg.real_uid != 0 ||
            msg.real_gid != state->startup->original_ids.gid ||
            accepted_cutoff == 0 || accepted_cutoff != state->cutoff ||
            ptg220_settlement_packet(&msg, PTG220_R_SETTLED, r->pid, state->startup->deadline_ns, accepted_cutoff) != 0) {
            ptg220_bootstrap_close(&msg);
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_R_ENVELOPE,
                -EPROTO, *cutoff, 0, &observed_receive);
        }
        outcome = ptg220_authenticate_sender(&msg, r, 0, state->startup->original_ids.gid);
        ptg220_bootstrap_close(&msg);
        if (outcome < 0) {
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_R_BIND,
                outcome, *cutoff, 0, &observed_receive);
        }
        *r_retired = 1;
        if (expired) {
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_R_ACK_SEND,
                -ETIMEDOUT, *cutoff, 0, &observed_receive);
        }
        outcome = ptg220_boottime(&retirement->authenticated_ns);
        if (outcome == 0 && retirement->authenticated_ns >= *cutoff) outcome = -ETIMEDOUT;
        if (outcome < 0) {
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_R_ACK_SEND,
                outcome, *cutoff, 1, &observed_receive);
        }
        const struct ptg220_bootstrap_packet ack = {
            .version = 1, .step = PTG220_ACK_R_SETTLED, .pid = (uint32_t)r->pid,
            .deadline_ns = state->startup->deadline_ns, .cutoff_ns = *cutoff,
        };
        outcome = ptg220_boottime(&retirement->submit_before_ns);
        if (outcome == 0 && retirement->submit_before_ns >= *cutoff) outcome = -ETIMEDOUT;
        if (outcome < 0) {
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_R_ACK_SEND,
                outcome, *cutoff, 2, &observed_receive);
        }
        outcome = ptg220_bootstrap_send(state->watchdog_control, &ack, -1);
        if (outcome < 0) {
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_R_ACK_SEND,
                outcome, *cutoff, 3, &observed_receive);
        }
        outcome = ptg220_boottime(&retirement->submit_after_ns);
        if (outcome == 0 && retirement->submit_after_ns < retirement->submit_before_ns) outcome = -EPROTO;
        if (outcome == 0 && retirement->submit_after_ns >= *cutoff) outcome = -ETIMEDOUT;
        if (outcome < 0) {
            return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_R_ACK_SEND,
                outcome, *cutoff, 4, &observed_receive);
        }
        goto again;
    }
    const uint64_t code = msg.packet.payload >> 32;
    const uint32_t value = (uint32_t)msg.packet.payload;
    const struct ptg_wait_frame wait = msg.packet.native_wait;
    if (!*r_retired || ptg220_authenticate_sender(&msg, &state->watchdog, 0, state->startup->original_ids.gid) < 0 ||
        msg.packet.pid != (uint32_t)state->watchdog.pid || msg.packet.step != PTG220_W_RESULT ||
        msg.packet.deadline_ns != state->startup->deadline_ns || msg.birth_pidfd < 0 ||
        msg.packet.cutoff_ns == 0 || msg.packet.cutoff_ns != *cutoff ||
        msg.packet.owner.pid || msg.packet.owner.ppid || msg.packet.owner.start_ticks ||
        msg.packet.descriptor_count ||
        code < PTG220_EXITED || code > PTG220_EXEC_REFUSED ||
        wait.called != 1 || wait.result != 0 || wait.pid <= 0 || wait.signo != SIGCHLD ||
        (code == PTG220_EXITED && (wait.code != CLD_EXITED || value != (uint32_t)wait.status ||
                                  value > 255)) ||
        (code == PTG220_SIGNALED && ((wait.code != CLD_KILLED && wait.code != CLD_DUMPED) ||
                                   value != (uint32_t)wait.status || value == 0 || value >= NSIG)) ||
        (code == PTG220_EXEC_REFUSED && (value == 0 || value > INT32_MAX))) {
        ptg220_bootstrap_close(&msg);
        return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_W_RESULT_ENVELOPE,
            -EPROTO, *cutoff, 0, &observed_receive);
    }
    struct ptg220_evidence observed;
    outcome = ptg220_evidence_read(msg.birth_pidfd, &observed);
    ptg220_bootstrap_close(&msg);
    if (outcome < 0) {
        return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_SEALED_READ,
            outcome, *cutoff, 0, &observed_receive);
    }
    if (observed.deadline != state->startup->deadline_ns || observed.cutoff != *cutoff ||
        *cutoff != state->cutoff || observed.reaper.expected_pid != r->pid ||
        !ptg220_matches_custody(state, &observed) || ptg220_pidfd_terminal(state->payload.pidfd) != 1 ||
        !ptg220_valid_scope(&observed, retirement, code, value) ||
        memcmp(&observed.payload.frame, &wait, sizeof(wait)) != 0) {
        return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_SCOPE_MATCH,
            -EPROTO, *cutoff, 0, &observed_receive);
    }
    *evidence = observed;
    *result = (struct ptg220_result){.outcome = (enum ptg220_outcome)code, .value = (int)value,
                                   .worker_wait = wait, .evidence_fd = -1};
    return ptg220_note_settlement_failure(failure, PTG220_FAILURE_A_RESULT_POLL,
        expired ? -ETIMEDOUT : 0, *cutoff, events, &observed_receive);
}


static int original_exit_zero(const struct ptg220_birth *actor,
                              const struct ptg220_wait_record *record, uint64_t cutoff) {
    return valid_bracket(record, cutoff) && consistent_wait(record) &&
        ptg220_original_terminal(actor, record) &&
        record->native_options == (WEXITED | WNOHANG) &&
        record->frame.uid == 0 && record->frame.code == CLD_EXITED && record->frame.status == 0;
}

static int report_intake(const struct ptg220_intake *h, const struct ptg220_result *result,
                         struct ptg220_evidence *evidence, int status) {
    evidence->final_error = status < 0 ? -status : 0;
    const int sealed = ptg220_evidence_seal(evidence);
    if (sealed < 0 && status == 0) status = sealed;
    const struct ptg220_bootstrap_packet packet = {
        .version = 1, .step = status == 0 ? PTG220_H_RESULT : PTG220_H_FAILURE,
        .pid = (uint32_t)h->self.pid, .deadline_ns = h->startup->deadline_ns,
        .cutoff_ns = evidence->cutoff,
        .payload = status == 0 ? ((uint64_t)result->outcome << 32) | (uint32_t)result->value :
            (uint64_t)-status,
        .native_wait = status == 0 ? result->worker_wait : (struct ptg_wait_frame){0},
    };
    const int sent = ptg220_bootstrap_send(h->startup->channel, &packet, sealed);
    close_fd(sealed);
    return status < 0 ? status : sent;
}

/* Only after the actor has handed off its last obligation. Leave time to
 * fence a stalled helper. Intervention cannot produce a positive receipt. */
static int join_retired(const struct ptg220_birth *actor, uint64_t cutoff, int timer,
                        struct ptg220_wait_record *receipt) {
    if (cutoff < PTG220_SETTLEMENT_NS) return -EPROTO;
    const uint64_t fence = cutoff - PTG220_SETTLEMENT_NS / 8;
    int result = ptg220_join_original_with_timer(actor, fence, timer, receipt);
    if (result == -ETIME && original_exit_zero(actor, receipt, cutoff)) return 0;
    if (result == -ETIMEDOUT) {
        (void)ptg220_signal_original(actor->pidfd);
        (void)ptg220_join_original_with_timer(actor, cutoff, timer, receipt);
    }
    return result;
}

/* Failed boundary startup, before even attempting W. B cannot be
 * protecting a workload yet. A stopped B cannot poll for H's exit.
 * Use the original pidfd, then allow at most one inspection interval
 * for the exact join. On any doubt A remains the final subreaper. */
static void abort_lone_boundary(const struct ptg220_intake *h, uint64_t cutoff,
                                struct ptg220_wait_record *receipt) {
    if (h->watchdog_attempted || h->boundary.pid <= 0 || h->boundary.pidfd < 0) return;
    if (ptg220_signal_original(h->boundary.pidfd) < 0) return;
    uint64_t now;
    if (ptg220_boottime(&now) < 0 || now >= cutoff) return;
    if (cutoff - now > PTG220_INSPECTION_NS) cutoff = now + PTG220_INSPECTION_NS;
    (void)ptg220_join_original_with_timer(&h->boundary, cutoff, h->join_timer, receipt);
}

int ptg220_coordinate(struct ptg220_intake *h, int status) {
    uint64_t cutoff = h->startup->deadline_ns + PTG220_SETTLEMENT_NS;
    struct ptg220_result result = {.outcome = PTG220_UNCONFIRMED, .evidence_fd = -1};
    struct ptg220_evidence evidence = {.version = PTG220_EVIDENCE_VERSION,
        .deadline = h->startup->deadline_ns, .cutoff = cutoff};
    struct ptg220_caller_retirement retirement = {0};
    int r_retired = 0;
    if (status < 0) abort_lone_boundary(h, cutoff, &evidence.bootstrap);
    if (status == 0) status = ptg220_intake_hold_reaper(h);
    if (status < 0) {
        (void)ptg220_note_settlement_failure(&retirement.failure, PTG220_FAILURE_A_R_BIRTH,
                                            status, cutoff, 0, NULL);
    } else {
        status = read_result(h, &h->reaper, &result, &cutoff, &evidence, &r_retired, &retirement);
    }
    if (status < 0) ptg220_intake_abort(h, &cutoff);
    if (h->cutoff != 0 && h->cutoff < cutoff) cutoff = h->cutoff;
    evidence.cutoff = cutoff;
    if (status == -ETIMEDOUT && r_retired) (void)ptg220_signal_original(h->watchdog.pidfd);
    if (h->watchdog.pidfd >= 0) {
        const int joined = status == 0
            ? join_retired(&h->watchdog, cutoff, h->join_timer, &evidence.watchdog)
            : ptg220_join_original_with_timer(&h->watchdog, cutoff, h->join_timer, &evidence.watchdog);
        if (status == 0 && joined < 0) status = joined;
        if (status == 0 && !original_exit_zero(&h->watchdog, &evidence.watchdog, cutoff)) status = -EUCLEAN;
    }
    if (status < 0) ptg220_intake_recover(h, cutoff);
    if (status == 0 && (h->reaper.pidfd < 0 || ptg220_pidfd_terminal(h->reaper.pidfd) != 1)) status = -EUCLEAN;
    const int transferred = h->cutoff && h->timer_verified_ns && !h->cutoff_failure;
    if (h->boundary.pidfd >= 0 && transferred) {
        const int joined = join_retired(&h->boundary, cutoff, h->join_timer, &evidence.bootstrap);
        if (status == 0 && joined < 0) status = joined;
        if (status == 0 && !original_exit_zero(&h->boundary, &evidence.bootstrap, cutoff)) status = -EUCLEAN;
    }
    /* Keep exact A as the final subreaper in failures. H never waits on a
       sentinel that still needs H to exit before it can retire. */
    if (transferred) {
        const int drained = ptg220_intake_drain(h, cutoff, &evidence.intake_empty);
        if (status == 0 && drained < 0) status = drained;
        if (status == 0 && !exact_empty(&evidence.intake_empty, cutoff, 0)) status = -EUCLEAN;
    }
    if (status == 0 && (h->cutoff == 0 || h->timer_verified_ns == 0 || h->boundary.pidfd < 0 ||
                        h->cutoff_failure < 0 || h->timer_verified_ns >= cutoff)) status = -EUCLEAN;
    evidence.intake_timer_verified_ns = h->timer_verified_ns;
    if (h->cutoff_failure < 0) {
        (void)ptg220_note_settlement_failure(&evidence.intake_failure, PTG220_FAILURE_H_CUTOFF_TRANSFER,
                                            h->cutoff_failure, cutoff, 0, NULL);
    }
    if (status < 0 && retirement.failure.stage == PTG220_FAILURE_NONE && evidence.watchdog_error == 0) {
        (void)ptg220_note_settlement_failure(&retirement.failure, PTG220_FAILURE_H_FINAL_JOIN,
                                            status, cutoff, 0, NULL);
    }
    evidence.caller_retirement = retirement;
    return report_intake(h, &result, &evidence, status);
}

static int poll_intake_result(int channel, int hard, int peer, uint64_t limit) {
    struct pollfd fds[] = {
        {.fd = channel, .events = POLLIN}, {.fd = hard, .events = POLLIN},
        {.fd = peer, .events = POLLIN},
    };
    int status;
    do status = ptg220_poll(fds, 3, 1); while (status == -EINTR);
    if (status < 0) return status;
    if (fds[1].revents) return fds[1].revents == POLLIN ? -ETIMEDOUT : -EPROTO;
    if (fds[0].revents & POLLIN) return 0;
    if (fds[0].revents || !fds[2].revents) return -ECHILD;
    const int terminal = ptg220_pidfd_terminal(peer);
    if (terminal != 1) return terminal < 0 ? terminal : -EPROTO;
    return ptg220_recheck_result(channel, limit, &fds[0].revents);
}

static int read_intake_result(const struct ptg220_bootstrap *state, int hard,
                              struct ptg220_result *result, struct ptg220_evidence *evidence,
                              uint64_t *cutoff) {
    int status = poll_intake_result(state->channel, hard, state->intake.pidfd, *cutoff);
    if (status < 0) return status;

    struct ptg220_bootstrap_message msg;
    status = ptg220_bootstrap_receive(state->channel, &msg);
    if (status < 0) return status;
    const struct ptg220_bootstrap_packet packet = msg.packet;
    const uint64_t code = packet.payload >> 32;
    const uint32_t value = (uint32_t)packet.payload;
    const struct ptg_wait_frame *wait = &packet.native_wait;
    const int failure = packet.step == PTG220_H_FAILURE;
    status = ptg220_authenticate_sender(&msg, &state->intake, 0, getgid());
    if (status == 0 && (packet.deadline_ns != state->deadline_ns || !packet.cutoff_ns ||
        packet.cutoff_ns > *cutoff || packet.pid != (uint32_t)state->intake.pid ||
        packet.owner.pid || packet.owner.ppid || packet.owner.start_ticks || packet.descriptor_count)) {
        status = -EPROTO;
    }
    if (status == 0 && failure && (!packet.payload || packet.payload > INT32_MAX || wait->called)) {
        status = -EPROTO;
    }
    if (status == 0 && !failure && (packet.step != PTG220_H_RESULT || msg.birth_pidfd < 0 ||
        code < PTG220_EXITED || code > PTG220_EXEC_REFUSED ||
        wait->called != 1 || wait->result != 0 || wait->pid <= 0 || wait->signo != SIGCHLD ||
        (code == PTG220_EXITED && (wait->code != CLD_EXITED || value != (uint32_t)wait->status || value > 255)) ||
        (code == PTG220_SIGNALED && ((wait->code != CLD_KILLED && wait->code != CLD_DUMPED) ||
                                   value != (uint32_t)wait->status || value == 0 || value >= NSIG)) ||
        (code == PTG220_EXEC_REFUSED && (!value || value > INT32_MAX)))) status = -EPROTO;
    if (status == 0) *cutoff = packet.cutoff_ns;
    if (status == 0 && msg.birth_pidfd >= 0) {
        struct ptg220_evidence observed;
        status = ptg220_evidence_read(msg.birth_pidfd, &observed);
        if (status == 0 && (observed.deadline != state->deadline_ns || observed.cutoff != *cutoff ||
            observed.final_error != (failure ? (int)value : 0))) status = -EPROTO;
        if (status == 0 && !failure && (!ptg220_valid_intake(&observed, state->intake.pid, code, value) ||
            memcmp(&observed.payload.frame, wait, sizeof(*wait)) != 0)) status = -EPROTO;
        if (status == 0) *evidence = observed;
    }
    ptg220_bootstrap_close(&msg);
    if (status < 0) return status;
    if (failure) return -(int)value;
    *result = (struct ptg220_result){.outcome = (enum ptg220_outcome)code, .value = (int)value,
                                   .worker_wait = *wait, .evidence_fd = -1};
    return 0;
}

static int observe_caller_empty(uint64_t cutoff, struct ptg220_wait_record *record) {
    *record = (struct ptg220_wait_record){.native_options = WEXITED | WNOHANG | WNOWAIT | __WALL};
    unsigned char raw[PTG_WAIT_NATIVE_CAPACITY] = {0};
    record->before_error = ptg220_boottime(&record->before_ns);
    const int waited = ptg220_wait_adopted(1, &record->frame, raw);
    record->after_error = ptg220_boottime(&record->after_ns);
    memcpy(record->siginfo, raw, sizeof(record->siginfo));
    if (waited != -ECHILD) return waited < 0 ? waited : -EUCLEAN;
    return exact_empty(record, cutoff, 1) ? 0 : -ETIME;
}

/* An unexpected child vetoes a positive result even if the later sweep
   completes. Keep the first actual adopted wait and the final observation. */
static int drain_unexpected_adoption(int hard, uint64_t cutoff, struct ptg220_evidence *evidence) {
    int status = ptg220_rearm_deadline_fd(hard, cutoff);
    if (status < 0) return status;
    for (;;) {
        uint64_t now;
        status = ptg220_boottime(&now);
        if (status < 0) return status;
        if (now >= cutoff) return -ETIMEDOUT;
        struct ptg220_wait_record *const record = &evidence->caller_drain;
        const int waited = ptg220_record_exclusive_reap(record);
        if (waited == -ECHILD) return exact_empty(record, cutoff, 0) ? 0 : -ETIME;
        if (waited == -EINTR) continue;
        if (waited < 0) return waited;
        if (waited == 1) {
            if (evidence->caller_adoptees == 0) evidence->caller_first_adoptee = *record;
            if (evidence->caller_adoptees == UINT32_MAX) return -EOVERFLOW;
            ++evidence->caller_adoptees;
            continue;
        }
        struct pollfd bound = {.fd = hard, .events = POLLIN};
        struct timespec capped = {.tv_nsec = 50000000};
        const long polled = native(SYS_ppoll, (long)&bound, 1, (long)&capped, 0, sizeof(uint64_t));
        if (polled == -EINTR) continue;
        if (polled < 0) return (int)polled;
        if (bound.revents) return bound.revents == POLLIN ? -ETIMEDOUT : -EPROTO;
    }
}

static int refuse_before_spawn(struct ptg220_result *result, int status) {
    result->outcome = PTG220_NOT_STARTED;
    result->guard_errno = -status;
    return status;
}

int ptg220_run(const char *path, char *const argv[], char *const envp[],
               uint64_t deadline_ns, const int *original_owner_pidfds, unsigned int owner_count,
               const struct ptg220_owner_identity *originals, unsigned int owner_mode,
               struct ptg220_result *result) {
    if (result == NULL) return -EINVAL;
    *result = (struct ptg220_result){.outcome = PTG220_UNCONFIRMED, .evidence_fd = -1};
    int status = ptg220_caller_preflight();
    if (deadline_ns == 0 || deadline_ns > UINT64_MAX - PTG220_SETTLEMENT_NS) {
        status = -EOVERFLOW;
    }
    if (status < 0) return refuse_before_spawn(result, status);
    struct ptg220_descriptors descriptors;
    status = ptg220_descriptor_capture(&descriptors, deadline_ns);
    if (status < 0) return refuse_before_spawn(result, status);
    const int request = ptg220_request_capture(path, argv, envp);
    if (request < 0) {
        ptg220_descriptor_drop(&descriptors);
        return refuse_before_spawn(result, request);
    }
    uint64_t cutoff = deadline_ns + PTG220_SETTLEMENT_NS;
    /* Reserve the result timer before bootstrap can establish child custody. */
    int hard = ptg220_deadline_fd(cutoff);
    if (hard < 0) {
        close_fd(request);
        ptg220_descriptor_drop(&descriptors);
        return refuse_before_spawn(result, hard);
    }
    struct ptg220_bootstrap state;
    struct ptg220_evidence evidence = {
        .version = PTG220_EVIDENCE_VERSION, .deadline = deadline_ns, .cutoff = cutoff,
    };
    enum ptg220_failure_stage failure_stage = PTG220_FAILURE_A_BOOTSTRAP_BEGIN;
    status = ptg220_bootstrap_begin(deadline_ns, original_owner_pidfds, owner_count, originals,
                                    owner_mode, request, &descriptors, hard, &state);
    close_fd(request);
    ptg220_descriptor_drop(&descriptors);
    if (status == 0) {
        failure_stage = PTG220_FAILURE_A_BOOTSTRAP_COMMIT;
        status = ptg220_bootstrap_commit(&state);
    }
    if (status == 0) {
        failure_stage = PTG220_FAILURE_A_INTAKE_RESULT;
        status = read_intake_result(&state, hard, result, &evidence, &cutoff);
    }

    if (!state.granted && state.intake.pidfd >= 0) {
        /* No protected birth is authorized. Signal only the exact original.
           The credential transition may already prohibit A's signal. */
        (void)ptg220_signal_original(state.intake.pidfd);
    }
    close_fd(state.channel);
    close_fd(state.deadline);
    if (state.intake.pidfd >= 0) {
        const int joined = ptg220_join_original_with_timer(&state.intake, cutoff, hard, &evidence.intake);
        if (status == 0 && joined < 0) {
            status = joined;
            failure_stage = PTG220_FAILURE_A_INTAKE_JOIN;
        }
        if (status == 0 && (!original_exit_zero(&state.intake, &evidence.intake, cutoff) ||
                            evidence.intake_empty.after_ns > evidence.intake.before_ns)) {
            status = -EUCLEAN;
            failure_stage = PTG220_FAILURE_A_INTAKE_JOIN;
        }
        if (!ptg220_original_terminal(&state.intake, &evidence.intake)) {
            if (status < 0) (void)ptg220_record_original_reap(&state.intake, &evidence.intake);
        }
        if (ptg220_original_terminal(&state.intake, &evidence.intake)) {
            const int empty = observe_caller_empty(cutoff, &evidence.caller_empty);
            if (status == 0 && (empty < 0 || evidence.intake.after_ns > evidence.caller_empty.before_ns)) {
                status = empty < 0 ? empty : -EPROTO;
                failure_stage = PTG220_FAILURE_A_INTAKE_JOIN;
            }
            if (empty < 0 && evidence.caller_empty.frame.call_errno != ECHILD) {
                uint64_t now, drain_end = cutoff;
                if (ptg220_boottime(&now) == 0 && cutoff > now && cutoff - now > PTG220_SETTLEMENT_NS)
                    drain_end = now + PTG220_SETTLEMENT_NS;
                evidence.caller_drain_error = drain_unexpected_adoption(hard, drain_end, &evidence);
            }
        }
    }
    close_fd(state.intake.pidfd);
    close_fd(hard);

    evidence.cutoff = cutoff;
    evidence.final_error = status < 0 ? -status : 0;
    if (status < 0 && evidence.intake_failure.stage == PTG220_FAILURE_NONE &&
        evidence.caller_retirement.failure.stage == PTG220_FAILURE_NONE &&
        evidence.watchdog_error == 0) {
        (void)ptg220_note_settlement_failure(&evidence.intake_failure, failure_stage,
                                            status, cutoff, 0, NULL);
    }
    const int sealed = ptg220_evidence_seal(&evidence);
    if (sealed >= 0) result->evidence_fd = sealed;
    if (status == 0 && sealed < 0) status = sealed;
    if (status < 0) {
        if (!state.spawn_attempted) return refuse_before_spawn(result, status);
        result->outcome = PTG220_UNCONFIRMED;
        result->guard_errno = -status;
    }
    return status;
}
