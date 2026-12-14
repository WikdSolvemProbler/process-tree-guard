// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "lifecycle.h"
#include "bootstrap_wire.h"
#include "lease.h"
#include "native_syscall.h"

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdatomic.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/eventfd.h>
#include <sys/socket.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

struct scope {
    struct ptg220_lease lease;
    _Atomic unsigned int stop_owner;
    _Atomic unsigned int finished;
    _Atomic unsigned int kill_sent;
    _Atomic unsigned int exec_stage;
    int exec_errno;
    struct ptg220_result payload_result;
    struct ptg220_evidence evidence;
};

static void close_fd(int fd) {
    if (fd >= 0) (void)native(SYS_close, fd, 0, 0, 0, 0);
}

static _Noreturn void leave(int code) {
    (void)native(SYS_exit_group, code, 0, 0, 0, 0);
    __builtin_trap();
}

static int notify(int channel, const struct ptg220_helper_startup *start,
                  enum ptg220_bootstrap_step step, pid_t pid, uint64_t details, int fd) {
    const struct ptg220_bootstrap_packet packet = {
        .version = 1, .step = step, .pid = (uint32_t)pid,
        .deadline_ns = start->deadline_ns, .payload = details,
    };
    return ptg220_bootstrap_send(channel, &packet, fd);
}

static int watch_event(const struct ptg220_helper_startup *start, int channel,
                       int actor_fd, int block, int custody) {
    if (start->owner_count < PTG_OWNER_WATCH_MIN ||
        start->owner_count > PTG_OWNER_WATCH_MAX || start->deadline < 0) return -EPROTO;
    struct pollfd fds[PTG_OWNER_WATCH_MAX + 4];
    for (unsigned int i = 0; i < start->owner_count; ++i) {
        fds[i] = (struct pollfd){.fd = start->owners[i], .events = POLLIN};
    }
    const unsigned int n = start->owner_count;
    fds[n] = (struct pollfd){.fd = start->deadline, .events = POLLIN};
    fds[n + 1] = (struct pollfd){.fd = channel, .events = POLLIN};
    fds[n + 2] = (struct pollfd){.fd = actor_fd, .events = POLLIN};
    fds[n + 3] = (struct pollfd){.fd = custody, .events = POLLRDHUP};
    int polled;
    do polled = ptg220_poll(fds, n + 3 + (custody >= 0), block); while (polled == -EINTR);
    if (polled < 0) return polled;
    if (custody >= 0 && fds[n + 3].revents) return -EPIPE;
    int lost = 0;
    for (unsigned int i = 0; i < n; ++i) {
        short mask = fds[i].revents;
        if (fds[i].fd < 0 || (mask && (!(mask & POLLIN) || (mask & ~(POLLIN | POLLHUP)))))
            return -EPROTO;
        if (mask) lost = 1;
    }
    if (fds[n].revents & ~POLLIN) return -EPROTO;
    if (fds[n + 1].revents & (POLLNVAL | POLLERR)) return -EPROTO;
    short actor = fds[n + 2].revents;
    if (actor && (!(actor & POLLIN) || (actor & ~(POLLIN | POLLHUP)))) return -EPROTO;
    if (lost) return -ECANCELED;
    if (actor) return 2;
    uint64_t now;
    const int sampled = ptg220_boottime(&now);
    if (sampled < 0) return sampled;
    if (now >= start->deadline_ns || fds[n].revents == POLLIN) return -ETIMEDOUT;
    if (fds[n].revents) return -EPROTO;
    if (fds[n + 1].revents & POLLIN) return 1;
    if (fds[n + 1].revents) return -EPIPE;
    return 0;
}

static int next_event(const struct ptg220_helper_startup *start, int channel,
                      int actor_fd, int block) {
    return watch_event(start, channel, actor_fd, block, -1);
}

/* A controller pidfd is never evidence of payload exit or owner loss. */
static int setup_event(const struct ptg220_helper_startup *start, int peer_fd) {
    const int event = next_event(start, -1, peer_fd, 0);
    return event > 0 ? -ECHILD : event;
}

static int read_step(const struct ptg220_helper_startup *start, int channel, int actor_fd,
                     pid_t pid, enum ptg220_bootstrap_step step,
                     struct ptg220_bootstrap_message *msg) {
    int result = next_event(start, channel, actor_fd, 1);
    if (result != 1) return result < 0 ? result : -ECHILD;
    result = ptg220_bootstrap_receive(channel, msg);
    if (result < 0) return result;
    const struct ptg220_birth expected = {.pid = pid, .pidfd = actor_fd};
    const struct ptg220_birth *const peer = actor_fd >= 0 ? &expected : &start->intake;
    const uid_t uid = step == PTG220_P_READY ? start->original_ids.uid : 0;
    result = ptg220_authenticate_sender(msg, peer, uid, start->original_ids.gid);
    if (result == 0 && peer->pid == pid && msg->packet.step == (uint32_t)step &&
        msg->packet.deadline_ns == start->deadline_ns && msg->packet.cutoff_ns == 0) return 0;
    ptg220_bootstrap_close(msg);
    return result < 0 ? result : -EPROTO;
}

static int expect(const struct ptg220_helper_startup *start, int channel, int actor_fd,
                  pid_t pid, enum ptg220_bootstrap_step step, pid_t subject) {
    struct ptg220_bootstrap_message message;
    int result = read_step(start, channel, actor_fd, pid, step, &message);
    if (result < 0) return result;
    result = ptg220_settlement_packet(&message, step, subject, start->deadline_ns, 0);
    ptg220_bootstrap_close(&message);
    return result;
}


static int wait_creator_terminal(int pidfd, uint64_t cutoff, int timer) {
    const int rearmed = ptg220_rearm_deadline_fd(timer, cutoff);
    if (rearmed < 0) return rearmed;
    struct pollfd fds[] = {{.fd = timer, .events = POLLIN}, {.fd = pidfd, .events = POLLIN}};
    int result;
    do result = ptg220_poll(fds, 2, 1); while (result == -EINTR);
    if (result >= 0) {
        result = ptg220_pidfd_terminal(pidfd);
        if (result == 1) {
            uint64_t now;
            result = ptg220_boottime(&now);
            if (result == 0 && now >= cutoff) result = -ETIME;
        } else if (result == 0) result = -ETIMEDOUT;
    }
    return result;
}

static int read_cutoff(const struct scope *scope, uint64_t *cutoff) {
    const unsigned int first = atomic_load_explicit(&scope->stop_owner, memory_order_acquire);
    if (first == 0) return 0;
    if (first > 2) return -EPROTO;
    uint64_t from = scope->evidence.controller_stop[first - 1].observed_ns;
    if (from > scope->evidence.deadline) from = scope->evidence.deadline;
    if (from > UINT64_MAX - PTG220_SETTLEMENT_NS) return -EOVERFLOW;
    *cutoff = from + PTG220_SETTLEMENT_NS;
    return 1;
}

static int select_stop(struct scope *scope, unsigned int lane, enum ptg220_outcome cause,
                       uint64_t selected, uint64_t *cutoff) {
    struct ptg220_stop_evidence *const current = &scope->evidence.controller_stop[lane];
    current->cause = (uint32_t)cause;
    current->observed_ns = selected;
    unsigned int open = 0;
    (void)atomic_compare_exchange_strong_explicit(&scope->stop_owner, &open, lane + 1,
                                                  memory_order_acq_rel, memory_order_acquire);
    const int valid = read_cutoff(scope, cutoff);
    return valid == 1 ? 0 : valid < 0 ? valid : -EPROTO;
}

static void notify_cutoff(int fd) {
    const uint64_t one = 1;
    /* The acquire-visible record is authoritative even if this write fails. */
    (void)native(SYS_write, fd, (long)&one, sizeof(one), 0, 0);
}

static int stop_scope(struct scope *scope, const struct ptg220_leaf *leaf,
                      unsigned int lane, enum ptg220_outcome cause, uint64_t selected,
                      uint64_t *cutoff, int notification) {
    const int selection = select_stop(scope, lane, cause, selected, cutoff);
    ptg220_lease_seal(&scope->lease);
    const int kill = leaf->kill >= 0
        ? ptg220_leaf_kill_observed(leaf, selected, &scope->evidence.controller_stop[lane].kill) : 0;
    if (kill == 0 && leaf->kill >= 0)
        atomic_store_explicit(&scope->kill_sent, 1, memory_order_release);
    if (selection == 0) notify_cutoff(notification);
    return selection < 0 ? selection : kill;
}

static int transient_stop_error(int status) {
    return status == -EINTR || status == -EAGAIN || status == -ENOMEM;
}

/* Each actor already has a private timer. A wake is permission to
 * check time and authority again, never permission to write by itself.
 * Zero means no tick fits. An observation or timer fault is distinct. */
static int wait_retry_tick(int timer, uint64_t first, uint64_t end, uint64_t *wake) {
    uint64_t now;
    if (ptg220_boottime(&now) < 0 || now < first) return -1;
    if (now >= end || end - now <= PTG220_INSPECTION_NS) return 0;
    *wake = now + PTG220_INSPECTION_NS;
    if (ptg220_rearm_deadline_fd(timer, *wake) < 0) return -1;
    struct pollfd delay = {.fd = timer, .events = POLLIN};
    int ready;
    do {
        ready = ptg220_poll(&delay, 1, 1);
        if (ready == -EINTR && (ptg220_boottime(&now) < 0 || now >= end)) return -1;
    } while (ready == -EINTR);
    return ready == 1 && delay.revents == POLLIN ? 1 : -1;
}

enum retry_stage { RETRY_INITIAL, RETRY_UNRELEASED, RETRY_RELEASED, RETRY_AFTER_WAIT, RETRY_ADOPTED };

static enum retry_stage reaper_retry_stage(const struct ptg220_birth *p, int released) {
    /* W can stop an empty leaf during R's clone. Only P_RELEASE proves
     * W completed the P_HELD exchange before W entered its stop path. */
    if (p->pidfd < 0) return RETRY_INITIAL;
    return released ? RETRY_RELEASED : RETRY_UNRELEASED;
}

/* Only after a failed physical write. Keep the original failure and
 * kill_sent untouched: a retry cannot certify settlement or postpone H.
 * W reserves its original midpoint for the fence. With a born P,
 * R has no fence duty and leaves half of its remaining time for joins.
 * After adoption a pre-clone stop says nothing about the current leaf. */
static int retry_controller_stop(const struct ptg220_leaf *leaf, int error, int timer,
                                 uint64_t cutoff, const struct scope *scope,
                                 enum retry_stage stage, int *deferred) {
    if (deferred) *deferred = 0;
    if (!transient_stop_error(error) || cutoff < PTG220_SETTLEMENT_NS) return 0;
    uint64_t first;
    if (ptg220_boottime(&first) < 0 || first >= cutoff) return 0;
    const uint64_t end = stage == RETRY_INITIAL ? cutoff - PTG220_SETTLEMENT_NS / 2
                                                : first + (cutoff - first) / 2;
    /* W's failed write itself may have crossed the midpoint. Inspect
     * the original reaper before spending any of the reserved time. */
    if (first >= end) {
        if (deferred) *deferred = error;
        return 0;
    }
    if (stage == RETRY_AFTER_WAIT && first < cutoff - PTG220_SETTLEMENT_NS / 2) return 0;
    const _Atomic unsigned int *peer = stage == RETRY_UNRELEASED || stage == RETRY_ADOPTED ||
        stage == RETRY_AFTER_WAIT
        ? NULL : &scope->kill_sent;
    int stop = ptg220_leaf_kill(leaf);
    while (transient_stop_error(stop)) {
        if (peer && atomic_load_explicit(peer, memory_order_acquire)) {
            if (deferred) *deferred = stop;
            break;
        }
        uint64_t wake, now;
        const int ready = wait_retry_tick(timer, first, end, &wake);
        if (ready < 0 || (ready && (ptg220_boottime(&now) < 0 || now < wake))) break;
        if (!ready || now >= end) {
            if (deferred) *deferred = stop;
            break;
        }
        if (peer && atomic_load_explicit(peer, memory_order_acquire)) {
            if (deferred) *deferred = stop;
            break;
        }
        stop = ptg220_leaf_kill(leaf);
    }
    return stop == 0;
}

/* Only W, and only after losing the positive path. An already authorized
 * fence takes priority. A transient write still outstanding at the regular
 * midpoint can use half the remaining interval after a real wait timeout. */
static int watchdog_can_fence(const struct scope *scope, const struct ptg220_leaf *leaf,
                              int timer, uint64_t cutoff, int expired, int permitted, int deferred) {
    if (permitted || atomic_load_explicit(&scope->finished, memory_order_acquire) == 1) return 1;
    if (!expired || !deferred) return 0;
    /* R could have sent a stop and stalled before publishing finished.
     * Only W's own fresh write can grant this recovery path a fence. */
    if (retry_controller_stop(leaf, deferred, timer, cutoff, scope, RETRY_AFTER_WAIT, NULL)) return 1;
    return atomic_load_explicit(&scope->finished, memory_order_acquire) == 1;
}

static int stopped_after_adoption(struct scope *scope, const struct ptg220_leaf *leaf,
                                  int timer, uint64_t cutoff) {
    struct ptg220_native_action *const action = &scope->evidence.stop_after_reaper;
    const int error = ptg220_leaf_kill_observed(leaf, scope->evidence.reaper.after_ns, action);
    action->before_error = scope->evidence.reaper.after_error;
    return error == 0 || retry_controller_stop(leaf, error, timer, cutoff, scope, RETRY_ADOPTED, NULL);
}

static int all_owned_reaped(uint64_t cutoff, int timer, int child_events,
                            struct ptg220_wait_record *terminal, uint32_t *joined) {
    const int rearmed = ptg220_rearm_deadline_fd(timer, cutoff);
    if (rearmed < 0) return rearmed;
    int result = 0;
    for (;;) {
        uint64_t now;
        result = ptg220_boottime(&now);
        if (result < 0) break;
        if (now >= cutoff) {
            result = -ETIMEDOUT;
            break;
        }
        result = ptg220_record_exclusive_reap(terminal);
        if (result == -ECHILD) {
            result = terminal->before_error != 0 || terminal->after_error != 0 ||
                terminal->after_ns < terminal->before_ns || terminal->after_ns >= cutoff ? -ETIME : 0;
            break;
        }
        if (result == 1) {
            if (*joined == UINT32_MAX) {
                result = -EOVERFLOW;
                break;
            }
            ++*joined;
            continue;
        }
        if (result == -EINTR) continue;
        if (result < 0) break;
        struct pollfd fds[] = {{.fd = timer, .events = POLLIN}, {.fd = child_events, .events = POLLIN}};
        result = ptg220_poll(fds, 2, 1);
        if (result == -EINTR) continue;
        if (result < 0) break;
        if (fds[0].revents || !(fds[1].revents & POLLIN)) {
            result = fds[0].revents == POLLIN ? -ETIMEDOUT : -EPROTO;
            break;
        }
        unsigned char event[128];
        const long consumed = native(SYS_read, child_events, (long)event, sizeof(event), 0, 0);
        if (consumed != (long)sizeof(event) && consumed != -EAGAIN && consumed != -EINTR) {
            result = consumed < 0 ? (int)consumed : -EPROTO;
            break;
        }
    }
    return result;
}

static int arm_reaper(void) {
    if (prctl(PR_SET_CHILD_SUBREAPER, 1L, 0L, 0L, 0L) < 0) return -errno;
    const uint64_t child_signals = UINT64_C(1) << (SIGCHLD - 1);
    const long blocked = native(SYS_rt_sigprocmask, SIG_BLOCK, (long)&child_signals, 0,
                                sizeof(child_signals), 0);
    if (blocked < 0) return (int)blocked;
    return (int)native(SYS_signalfd4, -1, (long)&child_signals, sizeof(child_signals),
                       O_CLOEXEC | O_NONBLOCK, 0);
}

/* Stop publication precedes the physical seal. A controller can be
 * descheduled between them. Check both at release and again after P
 * has restored the caller's descriptors, when it no longer has pidfds. */
static int payload_gate(const struct scope *scope) {
    return ptg220_lease_p_can_exec(&scope->lease) &&
        atomic_load_explicit(&scope->stop_owner, memory_order_acquire) == 0;
}

static _Noreturn void run_payload(struct ptg220_helper_startup *start, struct scope *scope,
                                  int gate, pid_t r, int r_pidfd) {
    const pid_t p = (pid_t)native(SYS_getpid, 0, 0, 0, 0, 0);
    int result = ptg220_restore_payload_ids(&start->original_ids);
    if (result == 0) result = ptg220_verify_inherited_security(&start->request);
    if (result == 0) result = notify(gate, start, PTG220_P_READY, p, 0, -1);
    if (result == 0) result = expect(start, gate, r_pidfd, r, PTG220_P_RELEASE, p);
    if (result == 0) {
        const int authority = next_event(start, -1, r_pidfd, 0);
        if (authority != 0 || !payload_gate(scope)) result = -ECANCELED;
    }
    if (result == 0) {
        result = ptg220_descriptor_restore(&start->descriptors);
    }
    if (result == 0) {
        const long mask = native(SYS_rt_sigprocmask, SIG_SETMASK, (long)&start->request.signal_mask,
                                 0, sizeof(start->request.signal_mask), 0);
        if (mask < 0) result = (int)mask;
    }
    if (result == 0) {
        uint64_t now;
        result = ptg220_boottime(&now);
        if (result == 0 && (now >= start->deadline_ns || !payload_gate(scope))) result = -ECANCELED;
    }
    if (result == 0) {
        atomic_store_explicit(&scope->exec_stage, 1, memory_order_release);
        const long native_result = native(SYS_execve, (long)start->request.path,
                                          (long)start->request.argv, (long)start->request.envp,
                                          0, 0);
        if (native_result < 0) {
            scope->exec_errno = (int)-native_result;
            atomic_store_explicit(&scope->exec_stage, 2, memory_order_release);
        } else {
            /* A successful exec cannot return to this image. */
            atomic_store_explicit(&scope->exec_stage, 0, memory_order_release);
        }
    }
    leave(125);
}

static enum ptg220_outcome event_cause(int event) {
    if (event == 2) return PTG220_EXITED;
    if (event == -ETIMEDOUT) return PTG220_TIMED_OUT;
    if (event == -ECANCELED) return PTG220_OWNER_ENDED;
    return PTG220_UNCONFIRMED;
}

/* A boottime read can observe expiry after the wakeup snapshot. Both
 * controllers make the same final nonblocking observation, only after
 * acquiring the payload pidfd. A dead peer is never a payload exit. */
static enum ptg220_outcome deadline_check(const struct ptg220_helper_startup *start,
                                           int peer, int payload) {
    const unsigned int n = start->owner_count;
    if (n < PTG_OWNER_WATCH_MIN || n > PTG_OWNER_WATCH_MAX) return PTG220_UNCONFIRMED;
    struct pollfd fds[PTG_OWNER_WATCH_MAX + 2];
    for (unsigned int i = 0; i < n; ++i)
        fds[i] = (struct pollfd){.fd = start->owners[i], .events = POLLIN};
    fds[n] = (struct pollfd){.fd = peer, .events = POLLIN};
    fds[n + 1] = (struct pollfd){.fd = payload, .events = POLLIN};
    if (ptg220_poll(fds, n + 2, 0) < 0) return PTG220_UNCONFIRMED;
    return ptg220_deadline_snapshot(fds, n);
}

/* Only after the sender has been bound to the original intake. Consume
 * the message once and check the clock after releasing its descriptors. */
static int consume_timer_receipt(struct ptg220_bootstrap_message *msg, pid_t subject,
                                 uint64_t deadline, uint64_t cutoff) {
    int status = cutoff ? ptg220_settlement_packet(msg, PTG220_H_TIMER_ARMED, subject,
                                                   deadline, cutoff) : -EPROTO;
    ptg220_bootstrap_close(msg);
    uint64_t now;
    if (status == 0) status = ptg220_boottime(&now);
    if (status == 0 && now >= cutoff) status = -ETIME;
    return status;
}

/* No parent acknowledgement can delay a physical scope operation. The
   remaining holder uses this only after its work or after handing it off. */
static int finish_intake_fence(const struct ptg220_helper_startup *start,
                               uint64_t cutoff, int timer) {
    int retained = ptg220_rearm_deadline_fd(timer, cutoff);
    int first = 0;
    int boundary = start->boundary.pidfd;
    int channel = start->custody;
    while (retained == 0) {
        const int intake_terminal = ptg220_pidfd_terminal(start->intake.pidfd);
        if (intake_terminal != 0) return first < 0 ? first : intake_terminal < 0 ? intake_terminal : -ECANCELED;
        uint64_t now;
        retained = ptg220_boottime(&now);
        if (retained < 0) break;
        if (now >= cutoff) {
            retained = -ETIMEDOUT;
            break;
        }
        struct pollfd fds[] = {
            {.fd = start->intake.pidfd, .events = POLLIN},
            {.fd = boundary, .events = POLLIN},
            {.fd = timer, .events = POLLIN},
            {.fd = channel, .events = POLLIN},
        };
        int result = ptg220_poll(fds, 4, 1);
        if (result == -EINTR) continue;
        if (result < 0) {
            retained = result;
            break;
        }
        if (fds[1].revents) {
            const int terminal = ptg220_pidfd_terminal(boundary);
            if (terminal != 1) {
                retained = terminal < 0 ? terminal : -EPROTO;
                break;
            }
            boundary = -1;
        }
        if (fds[2].revents && fds[2].revents != POLLIN) {
            retained = -EPROTO;
            break;
        }
        if (fds[0].revents || fds[2].revents) continue;
        if (fds[3].revents & POLLIN) {
            struct ptg220_bootstrap_message msg;
            result = ptg220_bootstrap_receive(channel, &msg);
            if (result == -EINTR || result == -EAGAIN) continue;
            if (result >= 0) {
                result = ptg220_authenticate_sender(&msg, &start->intake, 0, start->original_ids.gid);
                if (result == 0) result = consume_timer_receipt(&msg, getpid(), start->deadline_ns, cutoff);
                else ptg220_bootstrap_close(&msg);
            }
            if (result == 0) return 0;
            /* A rejected or late receipt leaves the fence with this actor. */
            first = result;
            channel = -1;
        } else if (fds[3].revents) {
            first = -EPIPE;
            channel = -1;
        }
    }
    (void)ptg220_signal_original(start->intake.pidfd);
    return first < 0 ? first : retained;
}
static _Noreturn void run_reaper(struct ptg220_helper_startup *start, struct scope *scope,
                                 int peer, pid_t w, int w_pidfd) {
    if (ptg220_arm_parent_death(w, w_pidfd, start->deadline_ns) < 0) leave(125);
    const int events = arm_reaper();
    const int self = ptg220_open_self_pidfd();
    const pid_t r = getpid();
    if (events < 0 || self < 0) leave(125);
    /* Reserve cleanup capacity before accepting the leaf or creating P. */
    const int timer = ptg220_deadline_fd(start->deadline_ns + PTG220_SETTLEMENT_NS);
    if (timer < 0 || next_event(start, -1, w_pidfd, 0) != 0 ||
        ptg220_disarm_parent_death(w, w_pidfd, start->deadline_ns) < 0) leave(125);

    int status = notify(peer, start, PTG220_R_READY, r, 0, -1);
    if (status == 0) status = expect(start, peer, w_pidfd, w, PTG220_G_OFFER, r);
    if (status == 0) status = ptg220_lease_accept(&scope->lease, start->enrollment.parent,
                                                start->enrollment.pid_namespace, w, r);
    const int accepted_reservation = status == 0;
    if (status == 0) status = notify(peer, start, PTG220_G_ACCEPTED, r, 0, -1);
    if (status == 0) status = expect(start, peer, w_pidfd, w, PTG220_G_CREATED, r);
    struct ptg220_leaf leaf = {.directory = -1, .kill = -1, .events = -1};
    if (status == 0) status = ptg220_lease_join(&scope->lease, start->enrollment.parent, &leaf);
    if (status < 0) {
        ptg220_lease_seal(&scope->lease);
        if (accepted_reservation) {
            uint64_t now, cutoff;
            const int clock = ptg220_boottime(&now);
            /* Reservation recovery joins the first stop without claiming a cgroup kill. */
            const int selection = clock < 0 ? clock
                : select_stop(scope, 1, PTG220_UNCONFIRMED, now, &cutoff);
            (void)ptg220_signal_original(w_pidfd);
            if (selection == 0) {
                notify_cutoff(start->notification);
                if (now < cutoff && wait_creator_terminal(w_pidfd, cutoff, timer) == 0) {
                    (void)ptg220_lease_recover_sealed(&scope->lease, start->enrollment.parent, w_pidfd);
                }
                (void)finish_intake_fence(start, cutoff, timer);
            }
        }
        leave(125);
    }

    int gate[2] = {-1, -1};
    struct ptg220_birth p = {.pidfd = -1};
    status = ptg220_bootstrap_pair(gate);
    if (status == 0) status = setup_event(start, w_pidfd);
    if (status == 0) status = ptg220_lease_before_birth(&scope->lease);
    if (status == 0) {
        status = ptg220_clone_payload(leaf.directory, &p);
        if (status == 0) {
            close_fd(gate[0]);
            close_fd(peer);
            if (native(SYS_close, timer, 0, 0, 0, 0) < 0 ||
                native(SYS_close, start->custody, 0, 0, 0, 0) < 0 ||
                native(SYS_close, start->channel, 0, 0, 0, 0) < 0 ||
                native(SYS_close, start->notification, 0, 0, 0, 0) < 0 ||
                native(SYS_close, start->intake.pidfd, 0, 0, 0, 0) < 0 ||
                native(SYS_close, start->boundary.pidfd, 0, 0, 0, 0) < 0) leave(125);
            run_payload(start, scope, gate[1], r, self);
        }
        if (status > 0) status = 0;
    }
    close_fd(gate[1]);
    if (status == 0) status = expect(start, gate[0], p.pidfd, p.pid, PTG220_P_READY, p.pid);
    if (status == 0) status = notify(peer, start, PTG220_P_BIRTH, p.pid, 0, p.pidfd);
    if (status == 0) status = expect(start, peer, w_pidfd, w, PTG220_P_HELD, p.pid);
    if (status == 0 && !payload_gate(scope)) status = -EUCLEAN;
    if (status == 0) status = notify(gate[0], start, PTG220_P_RELEASE, p.pid, 0, -1);
    const int released = status == 0;
    if (released) status = watch_event(start, w_pidfd, p.pidfd, 1, start->channel);
    const enum ptg220_outcome local_cause = released && status == -ETIMEDOUT
        ? deadline_check(start, w_pidfd, p.pidfd) : event_cause(status);

    uint64_t selected = 0;
    const int selection_clock = ptg220_boottime(&selected);
    if (selection_clock < 0) {
        ptg220_lease_seal(&scope->lease);
        struct ptg220_native_action *const stop = &scope->evidence.controller_stop[1].kill;
        (void)ptg220_leaf_kill_observed(&leaf, 0, stop);
        stop->before_error = selection_clock;
        leave(125);
    }
    uint64_t cutoff = 0;
    const int first_kill = stop_scope(scope, &leaf, 1, local_cause, selected, &cutoff, start->notification);
    close_fd(gate[0]);
    if (first_kill < 0)
        (void)retry_controller_stop(&leaf, first_kill, timer, cutoff, scope,
                                    reaper_retry_stage(&p, released), NULL);
    struct ptg220_result result = {0};
    const int original = p.pidfd >= 0
        ? ptg220_join_original_with_timer(&p, cutoff, timer, &scope->evidence.payload) : -ECHILD;
    result.worker_wait = scope->evidence.payload.frame;
    const int rest = all_owned_reaped(cutoff, timer, events, &scope->evidence.reaper_empty,
                                      &scope->evidence.joined_adoptees);
    const int removed = rest == 0 && (original == 0 || p.pidfd < 0)
        ? ptg220_lease_remove_observed(&scope->lease, start->enrollment.parent, &leaf,
                                       &scope->evidence.retire) : -EBUSY;
    if (first_kill < 0 || original < 0 || rest < 0 || removed < 0) {
        /* A live original W must be able to adopt immediately on failure. */
        if (cutoff != 0 && ptg220_pidfd_terminal(w_pidfd) == 1) {
            (void)finish_intake_fence(start, cutoff, timer);
        }
        leave(125);
    }
    uint64_t done;
    if (ptg220_boottime(&done) < 0 || done >= cutoff) {
        if (cutoff != 0 && ptg220_pidfd_terminal(w_pidfd) == 1) {
            (void)finish_intake_fence(start, cutoff, timer);
        }
        leave(125);
    }
    const unsigned int winner = atomic_load_explicit(&scope->stop_owner, memory_order_acquire);
    if (winner == 0 || winner > 2) leave(125);
    result.outcome = (enum ptg220_outcome)scope->evidence.controller_stop[winner - 1].cause;
    const unsigned int exec_stage = atomic_load_explicit(&scope->exec_stage, memory_order_acquire);
    /* Do not advertise a payload timeout during stub setup or a known
       exec failure. The exact wait and leaf retirement above remain due. */
    if (result.outcome == PTG220_TIMED_OUT && !ptg220_timeout_attempted(exec_stage))
        leave(125);
    if (result.outcome == PTG220_EXITED) {
        if (exec_stage == 2 && scope->exec_errno > 0) {
            scope->evidence.natural_exec_errno = scope->exec_errno;
            result.outcome = PTG220_EXEC_REFUSED;
            result.value = scope->exec_errno;
        } else if (exec_stage == 1) {
            result.value = result.worker_wait.status;
            result.outcome = result.worker_wait.code == CLD_EXITED ? PTG220_EXITED : PTG220_SIGNALED;
        } else {
            leave(125);
        }
    }
    if (result.outcome == PTG220_UNCONFIRMED) leave(125);
    scope->payload_result = result;
    atomic_store_explicit(&scope->finished, 1, memory_order_release);
    /* Only after native G retirement can A fence a stalled W without
       discarding the last live authority over a running payload. */
    const struct ptg220_bootstrap_packet retired = {
        .version = 1, .step = PTG220_R_SETTLED, .pid = (uint32_t)r,
        .deadline_ns = start->deadline_ns, .cutoff_ns = cutoff,
    };
    (void)ptg220_bootstrap_send(start->channel, &retired, -1);
    leave(finish_intake_fence(start, cutoff, timer) == 0 ? 0 : 125);
}

static int hold_payload(struct ptg220_helper_startup *start, int peer,
                         const struct ptg220_birth *r, struct ptg220_birth *p) {
    struct ptg220_bootstrap_message birth;
    int result = read_step(start, peer, r->pidfd, r->pid, PTG220_P_BIRTH, &birth);
    if (result < 0) return result;
    if (birth.packet.pid == 0 || birth.packet.pid > INT32_MAX || birth.packet.payload != 0 ||
        birth.birth_pidfd < 0 || ptg220_pidfd_terminal(birth.birth_pidfd) != 0) {
        result = -EPROTO;
    } else {
        result = ptg220_pidfd_names(birth.birth_pidfd, birth.packet.pid);
        if (result == 0) result = ptg220_pidfd_terminal(birth.birth_pidfd);
        if (result > 0) result = -ECHILD;
        if (result == 0) {
            *p = (struct ptg220_birth){.pid = (pid_t)birth.packet.pid, .pidfd = birth.birth_pidfd};
            birth.birth_pidfd = -1;
        }
    }
    ptg220_bootstrap_close(&birth);
    /* P cannot leave its trusted gate until H independently holds both
       the original pidfd and the verified leaf. No transfer of root FDs to P. */
    if (result == 0) result = notify(start->channel, start, PTG220_P_BIRTH, p->pid, 0, p->pidfd);
    if (result == 0) result = expect(start, start->channel, start->intake.pidfd,
                                     start->intake.pid, PTG220_P_HELD, p->pid);
    return result == 0 ? notify(peer, start, PTG220_P_HELD, p->pid, 0, -1) : result;
}

static void fence_reaper(struct scope *scope, const struct ptg220_birth *r,
                          uint64_t selected, uint64_t cutoff, int timer) {
    const int signaled = ptg220_signal_original(r->pidfd);
    struct ptg220_native_action *const action = &scope->evidence.fence_reaper;
    action->called = 1;
    action->native_return = signaled < 0 ? -1 : signaled;
    action->native_errno = signaled < 0 ? -signaled : 0;
    action->before_ns = selected;
    action->after_error = ptg220_boottime(&action->after_ns);

    if (action->after_error == 0 && action->after_ns < cutoff) {
        (void)ptg220_join_original_with_timer(r, cutoff, timer, &scope->evidence.reaper);
    }
    if (!ptg220_original_terminal(r, &scope->evidence.reaper)) {
        /* One nonblocking terminal observation remains diagnostic if late.
           A signal success, pidfd readability or ECHILD is not this barrier. */
        (void)ptg220_record_original_reap(r, &scope->evidence.reaper);
    }
}

static int observe_reaper(const struct ptg220_birth *r, uint64_t cutoff, int timer,
                          struct ptg220_wait_record *peek, int *expired) {
    *expired = 0;
    /* Reserve the second half for fencing, adoption and the second stop.
       The original cutoff still bounds every native wait and receipt. */
    if (cutoff < PTG220_SETTLEMENT_NS) return -EPROTO;
    const int rearmed = ptg220_rearm_deadline_fd(timer, cutoff - PTG220_SETTLEMENT_NS / 2);
    if (rearmed < 0) return rearmed;
    struct pollfd fds[] = {{.fd = timer, .events = POLLIN}, {.fd = r->pidfd, .events = POLLIN}};
    int status;
    do status = ptg220_poll(fds, 2, 1); while (status == -EINTR);
    if (status < 0) return status;
    if (!(fds[1].revents & POLLIN) || (fds[1].revents & ~(POLLIN | POLLHUP))) {
        *expired = status == 1 && fds[0].revents == POLLIN && !fds[1].revents;
        return fds[0].revents == POLLIN ? -ETIMEDOUT : -EPROTO;
    }
    status = ptg220_record_original_peek(r, peek);
    if (status != 1) return status < 0 ? status : -EPROTO;
    if (peek->before_error != 0 || peek->after_error != 0 ||
        peek->after_ns < peek->before_ns || peek->after_ns >= cutoff) return -ETIME;
    return 0;
}

static int receive_retirement_ack(const struct ptg220_helper_startup *start,
                                 const struct ptg220_birth *r, uint64_t cutoff, int timer,
                                 struct ptg220_evidence *evidence) {
    struct ptg220_settlement_failure *const failure = &evidence->watchdog_failure;
    const int rearmed = ptg220_rearm_deadline_fd(timer, cutoff);
    if (rearmed < 0) {
        return ptg220_note_settlement_failure(failure, PTG220_FAILURE_W_ACK_TIMER,
                                            rearmed, cutoff, 0, NULL);
    }
    struct pollfd fds[] = {
        {.fd = start->owners[0], .events = POLLIN},
        {.fd = start->intake.pidfd, .events = POLLIN},
        {.fd = timer, .events = POLLIN},
        {.fd = start->channel, .events = POLLIN},
    };
    int status;
    do status = ptg220_poll(fds, 4, 1); while (status == -EINTR);
    int detail = 0;
    if (status >= 0) {
        if (fds[0].revents || fds[1].revents) {
            detail = fds[0].revents ? fds[0].revents : fds[1].revents;
            status = (detail & POLLIN) && !(detail & ~(POLLIN | POLLHUP)) ? -ECANCELED : -EPROTO;
        } else if (fds[2].revents) {
            detail = fds[2].revents;
            status = detail == POLLIN ? -ETIMEDOUT : -EPROTO;
        } else if (fds[3].revents != POLLIN) {
            detail = fds[3].revents;
            status = detail & POLLHUP ? -EPIPE : -EPROTO;
        }
    }
    if (status < 0) {
        return ptg220_note_settlement_failure(failure, PTG220_FAILURE_W_ACK_POLL,
                                             status, cutoff, detail, NULL);
    }
    struct ptg220_bootstrap_message ack;
    struct ptg220_receive_observation seen;
    status = ptg220_bootstrap_receive_observed(start->channel, &ack, &seen);
    if (status < 0) {
        return ptg220_note_settlement_failure(failure, PTG220_FAILURE_W_ACK_RECEIVE,
                                             status, cutoff, 0, &seen);
    }
    if (ptg220_settlement_packet(&ack, PTG220_ACK_R_SETTLED, r->pid, start->deadline_ns, cutoff) != 0) {
        status = -EPROTO;
    } else {
        status = ptg220_authenticate_sender(&ack, &start->intake, 0, start->original_ids.gid);
        if (status == 0) {
            status = ptg220_pidfd_terminal(start->intake.pidfd);
            if (status > 0) status = -ECANCELED;
        }
    }
    ptg220_bootstrap_close(&ack);
    if (status == 0) {
        uint64_t observed = 0;
        status = ptg220_boottime(&observed);
        if (status == 0 && (observed == 0 || observed < evidence->reaper_peek.after_ns)) status = -EPROTO;
        if (status == 0 && observed >= cutoff) status = -ETIMEDOUT;
        if (status == 0) evidence->watchdog_ack_ns = observed;
    }
    return ptg220_note_settlement_failure(failure, PTG220_FAILURE_W_ACK_BIND, status, cutoff, 0, &seen);
}

/* Both controllers prefer a terminal P to expiry in the final poll.
   These are readiness observations, not exit timestamps.
   Neither controller may overturn a stop which already won the CAS. */
enum ptg220_outcome ptg220_deadline_snapshot(const struct pollfd *fds, unsigned int owners) {
    if (!fds || owners < PTG_OWNER_WATCH_MIN || owners > PTG_OWNER_WATCH_MAX) return PTG220_UNCONFIRMED;
    int owner_ended = 0;
    for (unsigned int i = 0; i < owners + 2; ++i) {
        const short events = fds[i].revents;
        if (fds[i].fd < 0 || (events && (!(events & POLLIN) || (events & ~(POLLIN | POLLHUP)))))
            return PTG220_UNCONFIRMED;
        if (i < owners && events) owner_ended = 1;
    }
    if (fds[owners].revents) return PTG220_UNCONFIRMED; /* peer controller */
    if (owner_ended) return PTG220_OWNER_ENDED;
    return fds[owners + 1].revents ? PTG220_EXITED : PTG220_TIMED_OUT;
}

static enum ptg220_outcome watch_reaper(const struct ptg220_helper_startup *start,
                                         const struct scope *scope, int reaper, int payload, int timer) {
    int event = watch_event(start, payload, reaper, 1, start->channel);
    if (event == 1) {
        /* R normally settles immediately. A stopped R must not turn an
           early P exit into a wait until D. W cannot certify early exit. */
        uint64_t now;
        if (ptg220_pidfd_terminal(payload) != 1 || ptg220_boottime(&now) < 0)
            return PTG220_UNCONFIRMED;
        if (now >= start->deadline_ns) return deadline_check(start, reaper, payload);
        uint64_t wake = start->deadline_ns - now <= PTG220_INSPECTION_NS
            ? start->deadline_ns : now + PTG220_INSPECTION_NS;
        uint64_t cutoff;
        const int published = read_cutoff(scope, &cutoff);
        if (published < 0) return PTG220_UNCONFIRMED;
        if (published && ptg220_recovery_at(cutoff, 0) < wake)
            wake = ptg220_recovery_at(cutoff, 0);
        if (wake <= now) return PTG220_UNCONFIRMED;
        if (ptg220_rearm_deadline_fd(timer, wake) < 0) return PTG220_UNCONFIRMED;
        event = watch_event(start, timer, reaper, 1, start->channel);
    }
    if (event == -ETIMEDOUT) return deadline_check(start, reaper, payload);
    return event_cause(event == 2 ? -ECHILD : event);
}

static int finish_scope(struct ptg220_helper_startup *start, struct scope *scope,
                        struct ptg220_birth *r, struct ptg220_birth *p,
                        struct ptg220_leaf *leaf, int timer, int child_events, enum ptg220_outcome local) {
    uint64_t selected = 0;
    const int selection_clock = ptg220_boottime(&selected);
    if (selection_clock < 0) {
        ptg220_lease_seal(&scope->lease);
        if (leaf->kill >= 0) {
            struct ptg220_native_action *const stop = &scope->evidence.controller_stop[0].kill;
            (void)ptg220_leaf_kill_observed(leaf, 0, stop);
            stop->before_error = selection_clock;
        }
        return selection_clock;
    }
    uint64_t cutoff = 0;
    int first_kill = 0;
    const int settled = atomic_load_explicit(&scope->finished, memory_order_acquire) == 1;
    if (!settled || read_cutoff(scope, &cutoff) != 1) {
        first_kill = stop_scope(scope, leaf, 0, local, selected, &cutoff, start->notification);
    }
    scope->evidence.cutoff = cutoff;
    const struct ptg220_native_action *request = &scope->evidence.controller_stop[0].kill;
    /* Physical recovery can enable the negative fence only. The ACK
     * and result paths still require the original first_kill == 0. */
    int deferred = 0;
    const int first_stop = (request->called && request->native_return == 1 && request->native_errno == 0) ||
        (first_kill < 0 && retry_controller_stop(leaf, first_kill, timer, cutoff, scope, RETRY_INITIAL, &deferred));
    const int unopened = ptg220_lease_sealed_without_birth(&scope->lease);
    /* Where R acquired the one-shot birth slot but never transferred P, W
       has not permitted ordinary exec. Don't exhaust the budget waiting for
       that producer before fencing it and doing the post-adoption stop. */
    const int pending_birth = p->pidfd < 0 && !unopened && first_stop &&
        atomic_load_explicit(&scope->finished, memory_order_acquire) != 1;
    int joined, expired = 0;
    if (pending_birth) {
        /* This existing fence irrevocably abandons a positive result. */
        fence_reaper(scope, r, selected, cutoff, timer);
        joined = -EUCLEAN;
    } else {
        struct ptg220_wait_record *const peek = &scope->evidence.reaper_peek;
        struct ptg220_settlement_failure *const failure = &scope->evidence.watchdog_failure;
        joined = observe_reaper(r, cutoff, timer, peek, &expired);
        if (joined < 0) {
            (void)ptg220_note_settlement_failure(failure, PTG220_FAILURE_W_R_PEEK,
                                                joined, cutoff, 0, NULL);
        }
        if (ptg220_original_terminal(r, peek)) {
            /* R may publish while W sleeps. Select only after a native peek.
               Until the ACK, leave the original zombie attached for recvmsg. */
            if (joined == 0 && first_kill == 0 && peek->frame.code == CLD_EXITED &&
                peek->frame.status == 0 &&
                atomic_load_explicit(&scope->finished, memory_order_acquire) == 1) {
                joined = receive_retirement_ack(start, r, cutoff, timer, &scope->evidence);
            } else if (joined == 0) {
                joined = first_kill < 0 ? first_kill : -EUCLEAN;
            }
            /* A nonzero joined irrevocably forbids W_RESULT. The original
               child is terminal, so an ACK failure cannot leave live work. */
            struct ptg220_wait_record *const reaped = &scope->evidence.reaper;
            const int consumed = ptg220_record_original_reap(r, reaped);
            if (joined == 0) {
                if (consumed != 1 || !ptg220_original_terminal(r, reaped) ||
                    memcmp(&peek->frame, &reaped->frame, sizeof(peek->frame)) != 0 ||
                    memcmp(peek->siginfo, reaped->siginfo, sizeof(peek->siginfo)) != 0) {
                    joined = consumed < 0 ? consumed : -EPROTO;
                } else if (reaped->before_error != 0 || reaped->after_error != 0 ||
                    reaped->before_ns < scope->evidence.watchdog_ack_ns ||
                    reaped->after_ns < reaped->before_ns || reaped->after_ns >= cutoff) {
                    joined = -ETIME;
                }
                (void)ptg220_note_settlement_failure(failure, PTG220_FAILURE_W_R_CONSUME,
                                                     joined, cutoff, consumed, NULL);
            }
        }
    }
    if (!pending_birth && joined < 0 && !ptg220_original_terminal(r, &scope->evidence.reaper)) {
        if (watchdog_can_fence(scope, leaf, timer, cutoff, expired, first_stop || unopened, deferred)) {
            fence_reaper(scope, r, selected, cutoff, timer);
        }
    }
    if (!ptg220_original_terminal(r, &scope->evidence.reaper)) return joined < 0 ? joined : -EUCLEAN;
    const struct ptg_wait_frame *const original_r = &scope->evidence.reaper.frame;
    if (joined == 0 && scope->evidence.watchdog_ack_ns != 0 &&
        original_r->code == CLD_EXITED && original_r->status == 0 &&
        atomic_load_explicit(&scope->finished, memory_order_acquire) == 1) {
        const int adopted = all_owned_reaped(cutoff, timer, child_events, &scope->evidence.watchdog_empty,
                                             &scope->evidence.joined_adoptees);
        if (first_kill < 0 || adopted < 0) return first_kill < 0 ? first_kill : adopted;
        scope->evidence.stop_owner = atomic_load_explicit(&scope->stop_owner, memory_order_acquire);
        scope->evidence.cutoff = cutoff;
        const int sealed = ptg220_evidence_seal(&scope->evidence);
        if (sealed < 0) return sealed;
        const uint64_t result = ((uint64_t)scope->payload_result.outcome << 32) |
            (uint32_t)scope->payload_result.value;
        const struct ptg220_bootstrap_packet reply = {
            .version = 1, .step = PTG220_W_RESULT, .pid = (uint32_t)getpid(),
            .deadline_ns = start->deadline_ns, .payload = result, .cutoff_ns = cutoff,
            .native_wait = scope->payload_result.worker_wait,
        };
        const int delivered = ptg220_bootstrap_send(start->channel, &reply, sealed);
        close_fd(sealed);
        return ptg220_note_settlement_failure(&scope->evidence.watchdog_failure,
            PTG220_FAILURE_W_RESULT_SEND, delivered, cutoff, 0, NULL);
    }

    /* R's original native wait follows kernel adoption and fences any last
       clone that could have entered G after W's earlier stop. A prior
       positive retirement remains evidence, never a late success. */
    if (atomic_load_explicit(&scope->finished, memory_order_acquire) == 1) {
        return joined < 0 ? joined : -EUCLEAN;
    }
    int stopped = 1;
    if (leaf->kill >= 0) {
        stopped = stopped_after_adoption(scope, leaf, timer, cutoff);
    } else if (!ptg220_lease_sealed_without_birth(&scope->lease)) {
        return -EUCLEAN;
    }
    if (p->pidfd >= 0) {
        if (!ptg220_original_terminal(p, &scope->evidence.payload)) {
            (void)ptg220_join_original_with_timer(p, cutoff, timer, &scope->evidence.payload);
        }
    }
    const int rest = all_owned_reaped(cutoff, timer, child_events, &scope->evidence.watchdog_empty,
                                      &scope->evidence.joined_adoptees);
    if (stopped && rest == 0) {
        if (leaf->directory >= 0) {
            (void)ptg220_lease_remove_observed(&scope->lease, start->enrollment.parent, leaf,
                                               &scope->evidence.retire);
        } else {
            (void)ptg220_lease_recover_own_create(&scope->lease, start->enrollment.parent);
        }
    }
    return -EUCLEAN;
}

static void report_failure(const struct ptg220_helper_startup *start, const struct scope *scope,
                           const struct ptg220_birth *r, int error) {
    struct ptg220_evidence snapshot = {
        .version = PTG220_EVIDENCE_VERSION, .deadline = start->deadline_ns, .cutoff = scope->evidence.cutoff,
        .leaf_inode = scope->evidence.leaf_inode, .leaf_mount = scope->evidence.leaf_mount,
        .reaper = scope->evidence.reaper, .fence_reaper = scope->evidence.fence_reaper,
        .stop_after_reaper = scope->evidence.stop_after_reaper,
        .watchdog_failure = scope->evidence.watchdog_failure, .reaper_peek = scope->evidence.reaper_peek,
        .watchdog_ack_ns = scope->evidence.watchdog_ack_ns,
    };
    if (r->pidfd < 0 || ptg220_original_terminal(r, &scope->evidence.reaper)) {
        snapshot = scope->evidence;
    } else {
        /* R is unjoined and may still own its half of the shared record. */
        snapshot.controller_stop[0] = scope->evidence.controller_stop[0];
    }
    snapshot.watchdog_error = -error;
    if (snapshot.cutoff == 0) snapshot.cutoff = start->deadline_ns + PTG220_SETTLEMENT_NS;
    const int sealed = ptg220_evidence_seal(&snapshot);
    if (sealed < 0) return;
    const struct ptg220_bootstrap_packet failed = {
        .version = 1, .step = PTG220_W_FAILURE, .pid = (uint32_t)getpid(),
        .deadline_ns = start->deadline_ns, .payload = (uint32_t)-error,
        .cutoff_ns = snapshot.cutoff,
    };
    (void)ptg220_bootstrap_send(start->channel, &failed, sealed);
    close_fd(sealed);
}

static int run_watchdog(struct ptg220_helper_startup *start, struct scope *scope) {
    const int events = arm_reaper();
    if (events < 0) return events;
    const int timer = ptg220_deadline_fd(start->deadline_ns + PTG220_SETTLEMENT_NS);
    if (timer < 0) {
        close_fd(events);
        return timer;
    }
    const pid_t w = getpid();
    const int w_pidfd = ptg220_open_self_pidfd();
    int peer[2] = {-1, -1};
    int status = w_pidfd < 0 ? w_pidfd : ptg220_bootstrap_pair(peer);
    if (status == 0) status = expect(start, start->channel, start->intake.pidfd,
                                     start->intake.pid, PTG220_H_START_W, w);
    if (status == 0) status = setup_event(start, -1);
    if (status == 0 && ptg220_pidfd_terminal(start->boundary.pidfd) != 0) status = -ECHILD;
    struct ptg220_birth r = {.pidfd = -1}, p = {.pidfd = -1};
    if (status == 0) {
        status = ptg220_clone_controller(&r);
        if (status == 0) {
            close_fd(peer[0]);
            close_fd(events);
            if (native(SYS_close, timer, 0, 0, 0, 0) < 0 ||
                native(SYS_close, start->custody, 0, 0, 0, 0) < 0) leave(125);
            start->custody = start->reaper_custody;
            start->reaper_custody = -1;
            run_reaper(start, scope, peer[1], w, w_pidfd);
        }
        if (status > 0) status = 0;
    }
    close_fd(peer[1]);
    const long closed_custody = native(SYS_close, start->reaper_custody, 0, 0, 0, 0);
    start->reaper_custody = -1;
    if (status == 0 && closed_custody < 0) status = (int)closed_custody;
    if (status == 0) status = notify(start->channel, start, PTG220_BIRTH_R, r.pid, 0, r.pidfd);
    if (status == 0) status = expect(start, start->channel, start->intake.pidfd,
                                     start->intake.pid, PTG220_ACK_R, r.pid);
    if (status == 0) status = expect(start, peer[0], r.pidfd, r.pid, PTG220_R_READY, r.pid);
    if (status == 0 && ptg220_pidfd_terminal(start->boundary.pidfd) != 0) status = -ECHILD;
    if (status == 0) status = ptg220_lease_prepare(&scope->lease, start->enrollment.parent,
                                                 start->enrollment.pid_namespace, w, r.pid);
    if (status == 0) status = notify(peer[0], start, PTG220_G_OFFER, r.pid, 0, -1);
    if (status == 0) status = expect(start, peer[0], r.pidfd, r.pid, PTG220_G_ACCEPTED, r.pid);
    struct ptg220_leaf leaf = {.directory = -1, .kill = -1, .events = -1};
    if (status == 0) status = setup_event(start, r.pidfd);
    if (status == 0) status = ptg220_lease_create(&scope->lease, start->enrollment.parent, &leaf);
    if (status == 0) {
        scope->evidence.leaf_inode = leaf.identity.inode;
        scope->evidence.leaf_mount = leaf.identity.mount;
    }
    /* Acquire the third handle before even the gated stub can be cloned. */
    if (status == 0) status = notify(start->channel, start, PTG220_G_CREATED, w, 0, -1);
    if (status == 0) status = expect(start, start->channel, start->intake.pidfd,
                                     start->intake.pid, PTG220_G_ACCEPTED, w);
    if (status == 0) status = notify(peer[0], start, PTG220_G_CREATED, r.pid, 0, -1);
    if (status == 0) status = hold_payload(start, peer[0], &r, &p);
    /* Holding a pidfd alone is insufficient. P_HELD must have been sent. */
    const enum ptg220_outcome cause = status == 0 ? watch_reaper(start, scope, r.pidfd, p.pidfd, timer)
        : event_cause(status > 0 ? -EPROTO : status);
    close_fd(peer[0]);
    if (r.pidfd >= 0) status = finish_scope(start, scope, &r, &p, &leaf, timer, events, cause);
    uint64_t selected_cutoff;
    if (read_cutoff(scope, &selected_cutoff) == 1) {
        const int fenced = finish_intake_fence(start, selected_cutoff, timer);
        if (status == 0 && fenced < 0) status = fenced;
    }
    if (status < 0) {
        const uint64_t cutoff = scope->evidence.cutoff != 0
            ? scope->evidence.cutoff : start->deadline_ns + PTG220_SETTLEMENT_NS;
        (void)ptg220_note_settlement_failure(&scope->evidence.watchdog_failure,
            PTG220_FAILURE_W_SETTLEMENT, status, cutoff, 0, NULL);
        report_failure(start, scope, &r, status);
    }
    ptg220_leaf_close(&leaf);
    close_fd(p.pidfd);
    close_fd(r.pidfd);
    close_fd(w_pidfd);
    close_fd(timer);
    close_fd(events);
    return status;
}

static uint64_t inspection_due(uint64_t now, uint64_t hard) {
    const uint64_t interval = PTG220_INSPECTION_NS;
    return hard - now <= interval ? hard : now + interval;
}

static int send_timer_receipt(const struct ptg220_intake *h, int channel, pid_t subject) {
    const struct ptg220_bootstrap_packet receipt = {
        .version = 1, .step = PTG220_H_TIMER_ARMED, .pid = (uint32_t)subject,
        .deadline_ns = h->startup->deadline_ns, .cutoff_ns = h->cutoff,
    };
    return ptg220_bootstrap_send(channel, &receipt, -1);
}

static int inspect_cutoff(struct ptg220_intake *h, uint64_t now) {
    if (h->cutoff_failure < 0) return h->cutoff_failure;
    if (h->cutoff != 0) return now >= h->cutoff ? -ETIMEDOUT : 0;
    uint64_t selected = 0;
    const int observed = read_cutoff(h->scope, &selected);
    if (observed < 0) return observed;
    const uint64_t hard = h->startup->deadline_ns + PTG220_SETTLEMENT_NS;
    if (observed == 0) {
        if (now >= hard) return -ETIMEDOUT;
        if (now < h->next_inspection) return 0;
        h->next_inspection = inspection_due(now, hard);
        return ptg220_rearm_deadline_fd(h->inspection, h->next_inspection);
    }
    h->cutoff = selected;
    if (now >= selected) return h->cutoff_failure = -ETIMEDOUT;
    h->next_inspection = selected;
    int result = ptg220_rearm_deadline_fd(h->inspection, selected);
    if (result < 0) return h->cutoff_failure = result;
    if (h->terminal == NULL) return 0; /* B keeps the original H fence. */

    result = ptg220_tighten_terminal_timer(h->terminal, selected);
    if (result == 0) result = ptg220_boottime(&h->timer_verified_ns);
    if (result == 0 && (!h->timer_verified_ns || h->timer_verified_ns >= selected)) result = -ETIME;
    if (result < 0) return h->cutoff_failure = result;

    /* Nobody can consume another actor's timer receipt. Try every held
       endpoint even if a failed actor cannot take its own copy. */
    if (h->watchdog.pidfd >= 0) {
        result = send_timer_receipt(h, h->watchdog_custody, h->watchdog.pid);
    }
    if (h->reaper.pidfd >= 0) {
        const int sent = send_timer_receipt(h, h->reaper_custody, h->reaper.pid);
        if (result == 0) result = sent;
    }
    if (h->boundary.pidfd >= 0) {
        const int sent = send_timer_receipt(h, h->boundary_control, h->boundary.pid);
        if (result == 0) result = sent;
    }
    return h->cutoff_failure = result;
}

/* H normally sleeps through a fast command. Its existing inspection timer
 * also covers a simultaneous W/R stall, including the gap between selection
 * and the first physical stop. Never manufacture an outcome from these polls. */
static int inspect_progress(struct ptg220_intake *h, uint64_t now, int due) {
    if (!h->terminal) return 0; /* B retains only its original deadline fence. */
    /* H can seal a pre-birth reservation even before taking G. A terminal
     * R cannot publish finished later. Keep its pidfd for recovery and
     * allow the queued-data check below. */
    if (h->reaper.pidfd >= 0 && h->watch_reaper < 0 &&
        !atomic_load_explicit(&h->scope->finished, memory_order_acquire)) return -EUCLEAN;
    if (h->cutoff) {
        /* W can stop an empty leaf while R still holds a birth reservation.
         * Once H holds P's pidfd, W must have seen P before entering its
         * stop path. R cannot stop and then clone. Only then credit either. */
        const int stopped = h->payload.pidfd >= 0 &&
            atomic_load_explicit(&h->scope->kill_sent, memory_order_acquire);
        const uint64_t check = ptg220_recovery_at(h->cutoff, stopped);
        if (now >= check) return -EUCLEAN;
        if (h->next_inspection == check) return 0;
        h->next_inspection = check;
        return ptg220_rearm_deadline_fd(h->inspection, check);
    }
    if (!due) return 0;
    const int event = next_event(h->startup, -1, h->payload.pidfd, 0);
    if (!event) return 0;
    if (event != 2 && event != -ECANCELED && event != -ETIMEDOUT) return event;
    if (h->stop_pending) return -EUCLEAN;
    h->stop_pending = now;
    return 0;
}

static int witnessed_death(int *watch, short events) {
    if (!events) return 0;
    const int terminal = ptg220_pidfd_terminal(*watch);
    if (terminal != 1) return terminal < 0 ? terminal : -EPROTO;
    *watch = -1;
    return 0;
}

/* poll can sample an empty channel before it samples the sender's
 * terminal pidfd. Once that original is terminal, check for already
 * queued data without waiting. Readiness only permits the normal decoder
 * to run, including authentication, receipt and cutoff checks. */
int ptg220_recheck_result(int channel, uint64_t limit, short *events) {
    for (;;) {
        uint64_t now;
        int status = ptg220_boottime(&now);
        if (status < 0) return status;
        if (now >= limit) return -ETIMEDOUT;
        struct pollfd pending = {.fd = channel, .events = POLLIN};
        status = ptg220_poll(&pending, 1, 0);
        if (status == -EINTR) continue;
        if (status < 0) return status;
        if (pending.revents & (POLLERR | POLLNVAL)) return -EPROTO;
        if (status != 1 || !(pending.revents & POLLIN)) return -ECHILD;
        status = ptg220_boottime(&now);
        if (status < 0) return status;
        if (now >= limit) return -ETIMEDOUT;
        *events = pending.revents;
        return 0;
    }
}

int ptg220_intake_poll(struct ptg220_intake *h, int channel, int peer,
                       uint64_t phase_limit, short *channel_events) {
    *channel_events = 0;
    for (;;) {
        uint64_t now;
        int status = ptg220_boottime(&now);
        if (status < 0) return status;
        const int due = now >= h->next_inspection;
        status = inspect_cutoff(h, now);
        /* Consume an already queued receipt before declaring a stall.
           inspect_cutoff still rejects observations at or after C. */
        if (status < 0) return status;
        if (!(*channel_events & POLLIN)) {
            status = inspect_progress(h, now, due);
            if (status == -EUCLEAN && channel >= 0) {
                /* H may have been paused between two receive calls. Only
                   queued data merits decoding, still strictly before C. */
                struct pollfd pending = {.fd = channel, .events = POLLIN};
                if (ptg220_poll(&pending, 1, 0) == 1 && (pending.revents & POLLIN)) {
                    *channel_events = pending.revents;
                    continue;
                }
            }
            if (status < 0) return status;
        }
        if (now >= phase_limit) return -ETIMEDOUT;
        if (*channel_events) return 0;

        struct pollfd fds[] = {
            {.fd = channel, .events = POLLIN},
            {.fd = peer, .events = POLLIN},
            {.fd = h->hard, .events = POLLIN},
            {.fd = h->inspection, .events = POLLIN},
            {.fd = h->cutoff ? -1 : h->watch_notification, .events = POLLIN},
            {.fd = h->watch_watchdog, .events = POLLIN},
            {.fd = h->watch_reaper, .events = POLLIN},
            {.fd = phase_limit == h->startup->deadline_ns ? h->startup->deadline : -1, .events = POLLIN},
        };
        status = ptg220_poll(fds, 8, 1);
        if (status == -EINTR) continue;
        if (status < 0) return status;
        *channel_events = fds[0].revents;
        status = witnessed_death(&h->watch_watchdog, fds[5].revents);
        if (status == 0) status = witnessed_death(&h->watch_reaper, fds[6].revents);
        if (status < 0) return status;
        if (fds[4].revents && fds[4].revents != POLLIN) h->watch_notification = -1;
        if ((fds[2].revents && fds[2].revents != POLLIN) ||
            (fds[3].revents && fds[3].revents != POLLIN) ||
            (fds[7].revents && fds[7].revents != POLLIN)) return -EPROTO;
        if (fds[1].revents) {
            const int terminal = ptg220_pidfd_terminal(peer);
            if (terminal != 1) return terminal < 0 ? terminal : -EPROTO;
            /* Even a terminal peer may have published C before dying. */
            status = ptg220_boottime(&now);
            if (status == 0) status = inspect_cutoff(h, now);
            if (status < 0) return status;
            if (!(*channel_events & POLLIN)) {
                /* Only H's result loop rechecks an empty sample. That
                 * loop also validates queued setup transfers. Leave the
                 * initial handshake and boundary polling unchanged. */
                if (!h->terminal || phase_limit <= h->startup->deadline_ns ||
                    channel < 0 || *channel_events) return -ECHILD;
                status = ptg220_recheck_result(channel, h->cutoff ? h->cutoff : phase_limit,
                                               channel_events);
                if (status < 0) return status;
            }
        }
    }
}

static int take_birth(struct ptg220_bootstrap_message *msg, enum ptg220_bootstrap_step step,
                      uint64_t deadline, struct ptg220_birth *birth) {
    if (birth->pidfd >= 0 || msg->birth_pidfd < 0 || msg->packet.pid == 0 ||
        msg->packet.pid > INT32_MAX) return -EPROTO;
    struct ptg220_bootstrap_message envelope = *msg;
    envelope.birth_pidfd = -1;
    const pid_t pid = (pid_t)msg->packet.pid;
    int status = ptg220_settlement_packet(&envelope, step, pid, deadline, 0);
    if (status == 0) status = ptg220_pidfd_names(msg->birth_pidfd, msg->packet.pid);
    if (status == 0) status = ptg220_pidfd_terminal(msg->birth_pidfd);
    if (status > 0) status = -ECHILD;
    if (status < 0) return status;
    *birth = (struct ptg220_birth){.pid = pid, .pidfd = msg->birth_pidfd};
    msg->birth_pidfd = -1;
    return 0;
}

static int boundary_watch(struct ptg220_intake *b, int channel, const struct ptg220_birth *intake) {
    const struct ptg220_helper_startup *const start = b->startup;
    const uint64_t hard = start->deadline_ns + PTG220_SETTLEMENT_NS;
    int status = notify(channel, start, PTG220_B_READY, getpid(), 0, -1);
    if (status < 0) return status;
    for (;;) {
        short events;
        status = ptg220_intake_poll(b, channel, intake->pidfd, hard, &events);
        if (status < 0) {
            if (status != -ECHILD || ptg220_pidfd_terminal(intake->pidfd) != 1) {
                (void)ptg220_signal_original(intake->pidfd);
            }
            return status;
        }
        if (!(events & POLLIN)) {
            channel = -1; /* Closing a channel cannot transfer or release custody. */
            continue;
        }
        struct ptg220_bootstrap_message msg;
        status = ptg220_bootstrap_receive(channel, &msg);
        if (status == -EINTR || status == -EAGAIN) continue;
        if (status < 0) {
            channel = -1;
            continue;
        }
        status = ptg220_authenticate_sender(&msg, intake, 0, start->original_ids.gid);
        if (status == 0 && msg.packet.step == PTG220_H_TIMER_ARMED) {
            status = consume_timer_receipt(&msg, getpid(), start->deadline_ns, b->cutoff);
            if (status == 0) return 0;
            channel = -1;
            continue;
        }
        if (status == 0 && msg.packet.step == PTG220_H_WATCH_W && b->reaper.pidfd < 0) {
            status = take_birth(&msg, PTG220_H_WATCH_W, start->deadline_ns, &b->watchdog);
            if (status == 0) b->watch_watchdog = b->watchdog.pidfd;
        } else if (status == 0 && msg.packet.step == PTG220_H_WATCH_R && b->watchdog.pidfd >= 0) {
            status = take_birth(&msg, PTG220_H_WATCH_R, start->deadline_ns, &b->reaper);
            if (status == 0) {
                b->watch_reaper = b->reaper.pidfd;
                status = notify(channel, start, PTG220_B_HOLDING_R, b->reaper.pid, 0, -1);
            }
        } else if (status == 0) {
            status = -EPROTO;
        }
        ptg220_bootstrap_close(&msg);
        if (status < 0) channel = -1; /* Retain the original deadline fence on rejection. */
    }
}

static int intake_receive(struct ptg220_intake *h, int channel, const struct ptg220_birth *actor,
                           struct ptg220_bootstrap_message *msg) {
    short events;
    int status = ptg220_intake_poll(h, channel, actor->pidfd, h->startup->deadline_ns, &events);
    if (status < 0) return status;
    if (!(events & POLLIN)) return -EPIPE;
    status = ptg220_bootstrap_receive(channel, msg);
    if (status < 0) return status;
    status = ptg220_authenticate_sender(msg, actor, 0, h->startup->original_ids.gid);
    if (status < 0) ptg220_bootstrap_close(msg);
    return status;
}

static int expect_boundary(struct ptg220_intake *h, enum ptg220_bootstrap_step step, pid_t subject) {
    struct ptg220_bootstrap_message msg;
    int status = intake_receive(h, h->boundary_control, &h->boundary, &msg);
    if (status < 0) return status;
    status = ptg220_settlement_packet(&msg, step, subject, h->startup->deadline_ns, 0);
    ptg220_bootstrap_close(&msg);
    return status;
}

int ptg220_intake_hold_reaper(struct ptg220_intake *h) {
    struct ptg220_bootstrap_message msg;
    int status = intake_receive(h, h->watchdog_control, &h->watchdog, &msg);
    if (status < 0) return status;
    status = take_birth(&msg, PTG220_BIRTH_R, h->startup->deadline_ns, &h->reaper);
    ptg220_bootstrap_close(&msg);
    if (status < 0) return status;
    h->watch_reaper = h->reaper.pidfd;
    status = notify(h->boundary_control, h->startup, PTG220_H_WATCH_R, h->reaper.pid, 0, h->reaper.pidfd);
    if (status == 0) status = expect_boundary(h, PTG220_B_HOLDING_R, h->reaper.pid);
    if (status == 0) status = next_event(h->startup, -1, h->boundary.pidfd, 0);
    if (status > 0) status = -ECHILD;
    if (status == 0) {
        status = notify(h->watchdog_control, h->startup, PTG220_ACK_R, h->reaper.pid, 0, -1);
    }
    return status;
}

/* Use W's authenticated channel for both transfers. Failure packets stay
 * available to the regular evidence decoder at either handoff. */
int ptg220_intake_hold_object(struct ptg220_intake *h, struct ptg220_bootstrap_message *msg) {
    const struct ptg220_helper_startup *const s = h->startup;
    int status = ptg220_authenticate_sender(msg, &h->watchdog, 0, s->original_ids.gid);
    if (status < 0) return status;
    if (h->cutoff || h->payload.pidfd >= 0) return -EPROTO;
    if (h->rescue.kill < 0) {
        status = ptg220_settlement_packet(msg, PTG220_G_CREATED, h->watchdog.pid, s->deadline_ns, 0);
        if (status == 0)
            status = ptg220_lease_join(&h->scope->lease, s->enrollment.parent, &h->rescue);
        if (status == 0) status = setup_event(s, h->boundary.pidfd);
        if (status == 0)
            status = notify(h->watchdog_control, s, PTG220_G_ACCEPTED, h->watchdog.pid, 0, -1);
    } else {
        status = take_birth(msg, PTG220_P_BIRTH, s->deadline_ns, &h->payload);
        if (status == 0) status = setup_event(s, h->boundary.pidfd);
        if (status == 0)
            status = notify(h->watchdog_control, s, PTG220_P_HELD, h->payload.pid, 0, -1);
    }
    return status;
}

static void limit_rescue(struct ptg220_intake *h, uint64_t *cutoff) {
    uint64_t first = h->stop_pending, published;
    if (read_cutoff(h->scope, &published) == 1 && published < *cutoff) *cutoff = published;
    if ((first || ptg220_boottime(&first) == 0) &&
        first < *cutoff && *cutoff - first > PTG220_SETTLEMENT_NS)
        *cutoff = first + PTG220_SETTLEMENT_NS;
    if (*cutoff < h->terminal->cutoff_ns)
        (void)ptg220_tighten_terminal_timer(h->terminal, *cutoff);
}

/* H has already vetoed success. Keep the immediate retry, then let a
 * transient resource shortage clear. Spend at most the first half of
 * the remaining window scheduling retries. Use the idle inspection fd
 * so the join timer still bounds the later populated check without P. */
static int rescue_stop(struct ptg220_intake *h, uint64_t *cutoff) {
    int stop = ptg220_leaf_kill(&h->rescue);
    if (!transient_stop_error(stop)) return stop;
    /* The first write itself can stall across publication of C. */
    limit_rescue(h, cutoff);
    uint64_t first;
    if (ptg220_boottime(&first) < 0 || first >= *cutoff) return stop;
    stop = ptg220_leaf_kill(&h->rescue);
    while (transient_stop_error(stop)) {
        limit_rescue(h, cutoff);
        if (*cutoff <= first) break;
        const uint64_t end = first + (*cutoff - first) / 2;
        uint64_t wake, now;
        if (wait_retry_tick(h->inspection, first, end, &wake) != 1) break;
        /* A controller may have published an earlier stop while H slept. */
        limit_rescue(h, cutoff);
        if (*cutoff <= first || ptg220_boottime(&now) < 0 || now < wake ||
            now >= first + (*cutoff - first) / 2) break;
        stop = ptg220_leaf_kill(&h->rescue);
    }
    return stop;
}

/* Only the irrevocably negative H path can intervene. Half-close first
 * so either active controller can act even if H's own stop fails. */
void ptg220_intake_abort(struct ptg220_intake *h, uint64_t *cutoff) {
    if (h->watchdog_control >= 0)
        (void)native(SYS_shutdown, h->watchdog_control, SHUT_WR, 0, 0, 0);
    if (!h->scope || h->watchdog.pidfd < 0) return;
    limit_rescue(h, cutoff);
    ptg220_lease_seal(&h->scope->lease);
    if (h->rescue.kill < 0) {
        /* G was never acknowledged. Fence before waiting, while H still
           owns W's zombie and the lease name cannot be reassigned. No R
           descriptor means no ACK_R and therefore no possible G. */
        if (!ptg220_lease_sealed_without_birth(&h->scope->lease)) return;
        (void)ptg220_signal_original(h->watchdog.pidfd);
        if (h->reaper.pidfd < 0) return;
        (void)ptg220_signal_original(h->reaper.pidfd);
        if (wait_creator_terminal(h->watchdog.pidfd, *cutoff, h->join_timer) == 0 &&
            wait_creator_terminal(h->reaper.pidfd, *cutoff, h->join_timer) == 0)
            (void)ptg220_lease_recover_sealed(&h->scope->lease, h->startup->enrollment.parent,
                                              h->watchdog.pidfd);
        return;
    }
    const int retired = atomic_load_explicit(&h->scope->finished, memory_order_acquire);
    if (retired || rescue_stop(h, cutoff) == 0) {
        /* A failed write alone never releases the other kill authorities. */
        (void)ptg220_signal_original(h->reaper.pidfd);
        (void)ptg220_signal_original(h->watchdog.pidfd);
    }
    limit_rescue(h, cutoff);
}

/* No wait for B here. Without a verified timer transfer B needs H's exit.
 * Only terminal original W and R transfer exclusive removal authority to H.
 * A is still the final subreaper, and recovery can never certify success. */
void ptg220_intake_recover(struct ptg220_intake *h, uint64_t cutoff) {
    if (h->rescue.kill < 0 || ptg220_pidfd_terminal(h->watchdog.pidfd) != 1) return;
    limit_rescue(h, &cutoff);
    const uint64_t join_end = cutoff;
    if (wait_creator_terminal(h->reaper.pidfd, cutoff, h->join_timer) < 0 ||
        atomic_load_explicit(&h->scope->finished, memory_order_acquire)) return;
    /* Either controller could have published C before its final exit. */
    limit_rescue(h, &cutoff);
    uint64_t now;
    if (ptg220_boottime(&now) < 0 || now >= cutoff) return;
    /* Fence a clone already in progress when H first sealed the gate. */
    (void)rescue_stop(h, &cutoff);
    if (h->payload.pidfd >= 0) {
        if (wait_creator_terminal(h->payload.pidfd, cutoff, h->join_timer) < 0) return;
    } else if (cutoff < join_end && ptg220_rearm_deadline_fd(h->join_timer, cutoff) < 0) {
        return;
    }
    for (;;) {
        if (ptg220_boottime(&now) < 0 || now >= cutoff) return;
        const int populated = ptg220_leaf_populated(&h->rescue);
        if (populated < 0) return;
        if (!populated) {
            (void)ptg220_lease_remove_sealed(&h->scope->lease, h->startup->enrollment.parent, &h->rescue);
            return;
        }
        struct pollfd watch[] = {{.fd = h->join_timer, .events = POLLIN},
                                 {.fd = h->rescue.events, .events = POLLPRI}};
        const int ready = ptg220_poll(watch, 2, 1);
        if (ready == -EINTR) continue;
        if (ready < 0 || watch[0].revents || !(watch[1].revents & POLLPRI)) return;
    }
}

int ptg220_intake_drain(struct ptg220_intake *h, uint64_t cutoff,
                        struct ptg220_wait_record *empty) {
    uint32_t adopted = 0;
    const int drained = all_owned_reaped(cutoff, h->join_timer, h->children, empty, &adopted);
    return drained == 0 && adopted != 0 ? -EUCLEAN : drained;
}

struct intake_links {
    int boundary[2];
    int watchdog[2];
    int watchdog_timer[2];
    int reaper_timer[2];
    int boundary_hard;
    int boundary_inspection;
};

static int close_inherited(const int *fds, size_t count) {
    int error = 0;
    for (size_t i = 0; i < count; ++i) {
        if (fds[i] < 0) continue;
        const long closed = native(SYS_close, fds[i], 0, 0, 0, 0);
        if (closed < 0 && error == 0) error = (int)closed;
    }
    return error;
}

static _Noreturn void enter_boundary(struct ptg220_intake *h, const struct intake_links *links) {
    const int unused[] = {
        h->startup->channel, h->hard, h->inspection, h->join_timer, h->children,
        links->boundary[0], links->watchdog[0], links->watchdog[1],
        links->watchdog_timer[0], links->watchdog_timer[1], links->reaper_timer[0], links->reaper_timer[1],
    };
    if (close_inherited(unused, sizeof(unused) / sizeof(unused[0])) < 0) leave(125);
    ptg220_helper_drop_startup(h->startup);
    if (ptg220_drop_fence_capabilities() < 0) leave(125);
    h->terminal = NULL;
    h->hard = links->boundary_hard;
    h->inspection = links->boundary_inspection;
    leave(boundary_watch(h, links->boundary[1], &h->self) == 0 ? 0 : 125);
}

static _Noreturn void enter_watchdog(struct ptg220_intake *h, const struct intake_links *links) {
    const int unused[] = {
        h->startup->channel, h->hard, h->inspection, h->join_timer, h->children,
        links->boundary[0], links->watchdog[0], links->watchdog_timer[0], links->reaper_timer[0],
    };
    if (close_inherited(unused, sizeof(unused) / sizeof(unused[0])) < 0) leave(125);
    struct ptg220_helper_startup *const start = h->startup;
    start->intake = h->self;
    start->boundary = h->boundary;
    start->channel = links->watchdog[1];
    start->custody = links->watchdog_timer[1];
    start->reaper_custody = links->reaper_timer[1];
    start->notification = h->notification;
    leave(run_watchdog(start, h->scope) == 0 ? 0 : 125);
}

static int reserve_fd(int *fd, int value) {
    *fd = value;
    return value < 0 ? value : 0;
}

static int reserve_intake(struct ptg220_intake *h, struct intake_links *links) {
    uint64_t now;
    int status = ptg220_boottime(&now);
    if (status < 0) return status;
    if (now >= h->startup->deadline_ns) return -ETIMEDOUT;
    const uint64_t hard = h->startup->deadline_ns + PTG220_SETTLEMENT_NS;
    h->next_inspection = inspection_due(now, hard);
    status = reserve_fd(&h->hard, ptg220_deadline_fd(hard));
    if (status == 0) status = reserve_fd(&h->inspection, ptg220_deadline_fd(h->next_inspection));
    if (status == 0) status = reserve_fd(&h->join_timer, ptg220_deadline_fd(hard));
    if (status == 0) status = reserve_fd(&links->boundary_hard, ptg220_deadline_fd(hard));
    if (status == 0) {
        status = reserve_fd(&links->boundary_inspection, ptg220_deadline_fd(h->next_inspection));
    }
    if (status == 0) {
        status = reserve_fd(&h->notification, (int)native(SYS_eventfd2, 0, EFD_NONBLOCK | EFD_CLOEXEC, 0, 0, 0));
        h->watch_notification = h->notification;
    }
    if (status == 0) status = reserve_fd(&h->children, arm_reaper());
    if (status == 0) status = reserve_fd(&h->self.pidfd, ptg220_open_self_pidfd());
    if (status == 0) status = ptg220_bootstrap_pair(links->boundary);
    if (status == 0) status = ptg220_bootstrap_pair(links->watchdog);
    if (status == 0) status = ptg220_bootstrap_pair(links->watchdog_timer);
    if (status == 0) status = ptg220_bootstrap_pair(links->reaper_timer);
    if (status < 0) return status;
    h->scope = mmap(NULL, sizeof(*h->scope), PROT_READ | PROT_WRITE, MAP_ANONYMOUS | MAP_SHARED, -1, 0);
    if (h->scope == MAP_FAILED) {
        h->scope = NULL;
        return -errno;
    }
    ptg220_lease_init(&h->scope->lease);
    atomic_init(&h->scope->stop_owner, 0);
    atomic_init(&h->scope->finished, 0);
    atomic_init(&h->scope->kill_sent, 0);
    atomic_init(&h->scope->exec_stage, 0);
    h->scope->evidence.version = PTG220_EVIDENCE_VERSION;
    h->scope->evidence.deadline = h->startup->deadline_ns;
    return next_event(h->startup, -1, -1, 0);
}

int ptg220_supervise(struct ptg220_helper_startup *startup, struct ptg220_terminal_timer *terminal) {
    struct ptg220_intake h = {
        .startup = startup, .terminal = terminal, .self = {.pid = getpid(), .pidfd = -1},
        .boundary = {.pidfd = -1}, .watchdog = {.pidfd = -1}, .reaper = {.pidfd = -1},
        .payload = {.pidfd = -1}, .rescue = {.directory = -1, .kill = -1, .events = -1},
        .boundary_control = -1, .watchdog_control = -1, .watchdog_custody = -1, .reaper_custody = -1,
        .hard = -1, .inspection = -1, .notification = -1, .join_timer = -1, .children = -1,
        .watch_notification = -1, .watch_watchdog = -1, .watch_reaper = -1,
    };
    struct intake_links links = {
        .boundary = {-1, -1}, .watchdog = {-1, -1}, .watchdog_timer = {-1, -1}, .reaper_timer = {-1, -1},
        .boundary_hard = -1, .boundary_inspection = -1,
    };
    int status = reserve_intake(&h, &links);
    h.boundary_control = links.boundary[0];
    h.watchdog_control = links.watchdog[0];
    h.watchdog_custody = links.watchdog_timer[0];
    h.reaper_custody = links.reaper_timer[0];
    if (status == 0) {
        const int child = ptg220_clone_controller(&h.boundary);
        if (child == 0) enter_boundary(&h, &links);
        status = child < 0 ? child : 0;
    }
    const int inherited_by_boundary[] = {links.boundary[1], links.boundary_hard, links.boundary_inspection};
    const int closed_boundary = close_inherited(inherited_by_boundary,
        sizeof(inherited_by_boundary) / sizeof(inherited_by_boundary[0]));
    links.boundary[1] = -1;
    links.boundary_hard = -1;
    links.boundary_inspection = -1;
    if (status == 0 && closed_boundary < 0) status = closed_boundary;
    if (status == 0) status = expect_boundary(&h, PTG220_B_READY, h.boundary.pid);
    if (status == 0) status = next_event(startup, -1, h.boundary.pidfd, 0);
    if (status > 0) status = -ECHILD;
    if (status == 0) {
        h.watchdog_attempted = 1;
        const int child = ptg220_clone_controller(&h.watchdog);
        if (child == 0) enter_watchdog(&h, &links);
        status = child < 0 ? child : 0;
    }
    const int inherited_by_watchdog[] = {links.watchdog[1], links.watchdog_timer[1], links.reaper_timer[1]};
    const int closed_watchdog = close_inherited(inherited_by_watchdog,
        sizeof(inherited_by_watchdog) / sizeof(inherited_by_watchdog[0]));
    if (status == 0 && closed_watchdog < 0) status = closed_watchdog;
    if (status == 0) {
        h.watch_watchdog = h.watchdog.pidfd;
        status = notify(h.boundary_control, startup, PTG220_H_WATCH_W, h.watchdog.pid, 0, h.watchdog.pidfd);
    }
    if (status == 0) status = notify(h.watchdog_control, startup, PTG220_H_START_W, h.watchdog.pid, 0, -1);

    status = ptg220_coordinate(&h, status);
    ptg220_leaf_close(&h.rescue);
    const int held[] = {
        h.payload.pidfd, h.boundary_control, h.watchdog_control, h.watchdog_custody, h.reaper_custody,
        h.self.pidfd, h.boundary.pidfd, h.watchdog.pidfd, h.reaper.pidfd,
        h.hard, h.inspection, h.join_timer, h.children, h.notification,
    };
    (void)close_inherited(held, sizeof(held) / sizeof(held[0]));
    if (h.scope != NULL) (void)munmap(h.scope, sizeof(*h.scope));
    return status;
}
