// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

/* One-shot Darwin controller. kqueue observes owners and the original
 * process. Only the independent lease witness can certify descendant exit. */
#define _DARWIN_C_SOURCE 1
#include "lease.h"
#include <errno.h>
#include <fcntl.h>
#include <libproc.h>
#include <poll.h>
#include <signal.h>
#include <sys/event.h>
#include <sys/proc.h>
#include <sys/proc_info.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define NS UINT64_C(1000000000)
enum outcome {
    /* Private Rust ABI. Pending values occur only in failure details. */
    UNCONFIRMED = 0, EXITED = 1, SIGNALED = 2, TIMED_OUT = 3, OWNER_ENDED = 4,
    EXEC_REFUSED = 5, NOT_STARTED = 6, PENDING_EXIT = 7, PENDING_REFUSAL = 8,
    PENDING_AT_EXPIRY = 9
};

struct run {
    struct ptg_mac_owner owners[PTG_MAC_MAX_OWNERS];
    size_t count;
    int queue;
    uint64_t deadline;
    ptg_lease lease;
    pid_t primary;
    int status, value;
};

static uint64_t now_ns(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts)) return UINT64_MAX;
    return (uint64_t)ts.tv_sec * NS + (uint64_t)ts.tv_nsec;
}

static int identity(pid_t pid, struct ptg_mac_owner *owner) {
    struct proc_bsdinfo info;
    if (pid < 1 || proc_pidinfo(pid, PROC_PIDTBSDINFO, 1, &info, sizeof info) != sizeof info ||
        info.pbi_pid != (uint32_t)pid || (info.pbi_flags & PROC_FLAG_TRACED)) return -1;
    *owner = (struct ptg_mac_owner){pid, (pid_t)info.pbi_ppid, info.pbi_start_tvsec, info.pbi_start_tvusec};
    return info.pbi_status == SZOMB || (info.pbi_flags & PROC_FLAG_INEXIT);
}

static int watch(int queue, uintptr_t id, int16_t filter, uint32_t flags) {
    struct kevent change;
    EV_SET(&change, id, filter, EV_ADD | EV_CLEAR, flags, 0, NULL);
    return kevent(queue, &change, 1, NULL, 0, NULL);
}

/* Register each original, then read back the entire chain. A reused PID
 * cannot replace a queued exit notification for an earlier generation. */
enum owner_state { OWNER_UNKNOWN, OWNER_LIVE, OWNER_EXITING };

static enum owner_state check_owners(const struct run *r) {
    if (!r->count) return OWNER_UNKNOWN;
    int changed = getppid() != r->owners[0].pid;
    for (size_t i = 0; i < r->count; ++i) {
        struct ptg_mac_owner cur;
        const struct ptg_mac_owner *was = &r->owners[i];
        int exiting = identity(was->pid, &cur);
        if (exiting < 0 || cur.sec != was->sec || cur.usec != was->usec)
            return OWNER_UNKNOWN;
        /* An exact original can be exiting before NOTE_EXIT is delivered.
         * Reparenting alone does not establish which owner died. */
        if (exiting) return OWNER_EXITING;
        if (i + 1 < r->count && cur.parent != was->parent) changed = 1;
    }
    return !changed && getppid() == r->owners[0].pid ? OWNER_LIVE : OWNER_UNKNOWN;
}

static int owners_intact(const struct run *r) {
    return check_owners(r) == OWNER_LIVE;
}

static int arm(struct run *r, int automatic) {
    pid_t pid = getppid();
    if (pid <= 1) return -1; /* possible reparenting before entry */
    while (r->count < PTG_MAC_MAX_OWNERS && now_ns() < r->deadline) {
        for (size_t i = 0; i < r->count; ++i)
            if (r->owners[i].pid == pid) return -1;
        struct ptg_mac_owner *here = &r->owners[r->count];
        if (identity(pid, here) || watch(r->queue, pid, EVFILT_PROC, NOTE_EXIT)) return -1;
        ++r->count;
        if (!automatic || pid == 1)
            return owners_intact(r) && now_ns() < r->deadline ? 0 : -1;
        pid = here->parent;
    }
    return -1;
}

static int idle(int queue) {
    struct kevent ev;
    const struct timespec zero = {0, 0};
    return kevent(queue, NULL, 0, &ev, 1, &zero) == 0;
}

/* The custodian has a different parent. Validate the first link through
 * the original supervisor, then recheck exactly the captured edges after
 * installing all registrations. Manual stops at its direct owner. */
int ptg_arm_custody_owners(const ptg_lease *l, int queue, pid_t supervisor,
                           pid_t primary, uint64_t until) {
    if (!l->owners || !l->owner_count || l->owner_count > PTG_MAC_MAX_OWNERS ||
        getppid() != supervisor) return -1;
    for (size_t i = 0; i < l->owner_count; ++i) {
        pid_t pid = l->owners[i].pid;
        if (pid < 1 || pid == supervisor || pid == primary || pid == getpid() ||
            now_ns() >= until || watch(queue, pid, EVFILT_PROC, NOTE_EXIT)) return -1;
    }
    struct ptg_mac_owner current;
    if (identity(supervisor, &current) || current.parent != l->owners[0].pid) return -1;
    for (size_t i = 0; i < l->owner_count; ++i) {
        const struct ptg_mac_owner *was = &l->owners[i];
        if (now_ns() >= until || identity(was->pid, &current) ||
            current.sec != was->sec || current.usec != was->usec) return -1;
        if (i + 1 < l->owner_count &&
            (current.parent != was->parent || current.parent != l->owners[i + 1].pid)) return -1;
    }
    return getppid() == supervisor && idle(queue) && now_ns() < until ? 0 : -1;
}

/* Only this trusted stub runs before GO. It has already lost the privileged
 * account and all control descriptors when it announces readiness. */
static _Noreturn void payload(const struct run *r, int fd, char *const argv[]) {
    int keep[] = {0, 1, 2, fd};
    sigset_t empty;
    if (ptg_lease_drop(&r->lease) || ptg_lease_close_except(keep, 4) ||
        chdir("/") || sigemptyset(&empty) || sigprocmask(SIG_SETMASK, &empty, NULL) ||
        signal(SIGPIPE, SIG_DFL) == SIG_ERR || send(fd, "R", 1, MSG_DONTWAIT) != 1) _exit(125);
    struct pollfd gate = {fd, POLLIN, 0};
    for (;;) {
        uint64_t now = now_ns();
        if (now >= r->deadline) _exit(125);
        uint64_t ms = (r->deadline - now) / 1000000;
        int n = poll(&gate, 1, ms >= 100 ? 100 : (int)ms + 1);
        if (!n || (n < 0 && errno == EINTR)) continue;
        char go;
        if (n != 1 || gate.revents != POLLIN ||
            recv(fd, &go, 1, MSG_DONTWAIT) != 1 || go != 'G' || now_ns() >= r->deadline)
            _exit(125);
        break;
    }
    char *const env[] = {"PATH=/usr/bin:/bin", "HOME=/var/empty", "TMPDIR=/private/tmp", NULL};
    if (ptg_lease_finish_gate(&r->lease) || now_ns() >= r->deadline) _exit(125);
    execve(argv[0], argv, env);
    int error = errno;
    (void)send(fd, &error, sizeof error, MSG_DONTWAIT);
    _exit(125);
}

static int authorize(struct run *r, int fd) {
    struct kevent remove;
    EV_SET(&remove, fd, EVFILT_READ, EV_DELETE, 0, 0, NULL);
    char byte;
    if (recv(fd, &byte, 1, MSG_DONTWAIT) != 1 || byte != 'R' ||
        kevent(r->queue, &remove, 1, NULL, 0, NULL) ||
        ptg_lease_confirm_stub(&r->lease, r->primary, r->deadline)) return -1;
    /* Register only after the deliberate custody query/acknowledgment.
     * From now on every control-channel event means trouble. */
    int trigger = ptg_lease_watch_fd(&r->lease);
    if (trigger < 0 || watch(r->queue, trigger, EVFILT_READ, 0) ||
        !owners_intact(r) || !idle(r->queue) || now_ns() >= r->deadline ||
        ptg_lease_check_launch(&r->lease)) return -1;
    return send(fd, "G", 1, MSG_DONTWAIT) == 1 ? 0 : -1;
}

/* NOTE_EXIT can precede waitability. Record only image/gate evidence
 * here. The bounded drain collects this exact child's final status. */
static int terminal(struct run *r, int gate, int executed) {
    int error;
    ssize_t n = recv(gate, &error, sizeof error, MSG_DONTWAIT);
    if (executed) return n == 0 ? PENDING_EXIT : UNCONFIRMED;
    if (n != sizeof error || error <= 0) return UNCONFIRMED;
    r->value = error;
    return PENDING_REFUSAL;
}

static int after_drain(struct run *r, int cause) {
    /* A peer can publish EXIT between the last harvest and the drain
     * seal. Only an unwitnessed timeout enters here as TIMED_OUT.
     * A witnessed late SIGKILL is resolved separately below. */
    if (cause == TIMED_OUT && ptg_lease_exit_wake(&r->lease)) return UNCONFIRMED;
    if (ptg_lease_owner_wake(&r->lease) && cause != OWNER_ENDED) return UNCONFIRMED;
    if (cause == PENDING_REFUSAL)
        return WIFEXITED(r->status) && WEXITSTATUS(r->status) == 125
            ? EXEC_REFUSED : UNCONFIRMED;
    if (cause != PENDING_EXIT && cause != PENDING_AT_EXPIRY) return cause;
    if (WIFEXITED(r->status)) {
        r->value = WEXITSTATUS(r->status);
        return EXITED;
    }
    if (WIFSIGNALED(r->status)) {
        int sig = WTERMSIG(r->status);
        if (sig <= 0 || sig >= NSIG) return UNCONFIRMED;
        /* The independent custodian can already have intervened at D.
         * Never present its possible SIGKILL as the program's own 137. */
        if (cause == PENDING_AT_EXPIRY && sig == SIGKILL) return TIMED_OUT;
        r->value = sig;
        return SIGNALED;
    }
    return UNCONFIRMED;
}

/* Events can coalesce. Process the whole batch before selecting a cause.
 * The exact wait and positive exec observation are separate obligations. */
static int monitor(struct run *r, int gate) {
    int released = 0, executed = 0, exited = 0;
    int exit_observed_open = 0;
    uint64_t owner_grace = 0, harvest_end = r->deadline;
    for (;;) {
        uint64_t now = now_ns();
        if (now == UINT64_MAX) return UNCONFIRMED;
        /* Even at expiry, harvest any pending owner, exec and error evidence. */
        harvest_end = ptg_lease_monitor_limit(&r->lease, now, harvest_end);
        uint64_t until = owner_grace && owner_grace < harvest_end ? owner_grace : harvest_end;
        uint64_t left = now < until ? until - now : 0;
        /* Recheck identities even when NOTE_EXIT delivery is delayed. */
        if (left > NS / 10) left = NS / 10;
        struct timespec timeout = {(time_t)(left / NS), (long)(left % NS)};
        struct kevent events[PTG_MAC_MAX_OWNERS + 3];
        int n = kevent(r->queue, NULL, 0, events, PTG_MAC_MAX_OWNERS + 3, &timeout);
        if (n < 0) {
            if (errno == EINTR && now_ns() < until) continue;
            return UNCONFIRMED;
        }
        /* Timestamp observation of this batch before owner and helper
         * readbacks. GO still requires its own final deadline check. */
        now = now_ns();
        if (now == UINT64_MAX) return UNCONFIRMED;
        /* An earlier peer-corroboration cutoff bounds observation, not
         * just the requested sleep. Preserve the final harvest at D when
         * the command deadline itself was the first limit. */
        if (harvest_end < r->deadline && now >= harvest_end) return UNCONFIRMED;
        if (owner_grace && now >= owner_grace) return UNCONFIRMED;
        int ready = 0, owner_gone = 0;
        for (int i = 0; i < n; ++i) {
            const struct kevent *event = &events[i];
            if (event->flags & EV_ERROR) return UNCONFIRMED;
            if (event->filter == EVFILT_PROC && event->ident == (uintptr_t)r->primary) {
                if (!released || !event->fflags || (event->fflags & ~(NOTE_EXEC | NOTE_EXIT)))
                    return UNCONFIRMED;
                if (event->fflags & NOTE_EXEC) executed = 1;
                if ((event->fflags & NOTE_EXIT) && !exited) {
                    exited = 1;
                    /* A later seal cannot change this observation. */
                    exit_observed_open = ptg_lease_exit_before_drain(&r->lease);
                }
            } else if (event->filter == EVFILT_PROC) {
                if (event->fflags != NOTE_EXIT) return UNCONFIRMED;
                size_t owner = 0;
                while (owner < r->count && (uintptr_t)r->owners[owner].pid != event->ident)
                    ++owner;
                if (owner == r->count) return UNCONFIRMED;
                owner_gone = 1;
            } else if (event->filter == EVFILT_READ && event->ident == (uintptr_t)gate) {
                ready = 1;
            } else {
                /* Includes custodian data, EOF and unexpected events. */
                return UNCONFIRMED;
            }
        }
        if (owner_gone) return OWNER_ENDED;
        enum owner_state state = check_owners(r);
        if (state == OWNER_EXITING) {
            /* This is a new observation, distinct from the batch timestamp. */
            if ((owner_grace || harvest_end < r->deadline) && now_ns() >= until)
                return UNCONFIRMED;
            return OWNER_ENDED;
        }
        /* XNU can reparent a child before publishing NOTE_EXIT. Allow
         * one short, bounded interval for the event on the original
         * registration. Uncertainty never permits GO or a normal exit. */
        if (state != OWNER_LIVE || owner_grace) {
            if (!owner_grace) {
                owner_grace = now < r->deadline && r->deadline - now > NS / 50
                    ? now + NS / 50 : r->deadline;
            }
            if (now >= owner_grace || now >= harvest_end) return UNCONFIRMED;
            continue;
        }
        if (now >= r->deadline) {
            if (!released || ready) return UNCONFIRMED;
            /* If this batch started before expiry, make one final poll
             * after the clock sample. No grace or new deadline. Preserve
             * original events already consumed under EV_CLEAR. */
            if (left) continue;
            /* A peer observed exit but our independent registration never
             * corroborated it. Expiry must not turn that gap into 124. */
            if (!exited) return executed && !ptg_lease_exit_wake(&r->lease) ? TIMED_OUT : UNCONFIRMED;
            int cause = terminal(r, gate, executed);
            /* If admission is still open after NOTE_EXIT, no sweep
             * could have delivered the child's terminating signal. */
            if (cause == PENDING_EXIT && !exit_observed_open)
                return PENDING_AT_EXPIRY;
            return cause;
        }
        if (ptg_lease_healthy(&r->lease)) return UNCONFIRMED;
        if (exited) return terminal(r, gate, executed);
        if (now >= harvest_end) return UNCONFIRMED;
        /* A custodian in trouble can seal then stall before writing '!'.
         * During monitoring the supervisor has not requested a drain yet.
         * Do not wait out a long command budget. If D passed since the
         * batch timestamp, preserve the final expiry harvest above. */
        if (ptg_lease_drain_wake(&r->lease)) {
            uint64_t observed = now_ns();
            if (observed == UINT64_MAX || observed < r->deadline) return UNCONFIRMED;
            continue;
        }
        if (ready) {
            if (released || authorize(r, gate)) return UNCONFIRMED;
            released = 1;
        }
    }
}

static int launch(struct run *r, char *const argv[]) {
    if (ptg_lease_healthy(&r->lease) ||
        !owners_intact(r) || !idle(r->queue) || now_ns() >= r->deadline)
        return UNCONFIRMED;
    int pair[2];
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, pair)) return UNCONFIRMED;
    int result = UNCONFIRMED, yes = 1;
    if (fcntl(pair[1], F_SETFD, FD_CLOEXEC) == 0 &&
        setsockopt(pair[0], SOL_SOCKET, SO_NOSIGPIPE, &yes, sizeof yes) == 0 &&
        setsockopt(pair[1], SOL_SOCKET, SO_NOSIGPIPE, &yes, sizeof yes) == 0 &&
        now_ns() < r->deadline && !ptg_lease_reserve_stub(&r->lease) &&
        !ptg_lease_check_launch(&r->lease)) {
        pid_t child = fork();
        if (child == 0) {
            close(pair[0]);
            payload(r, pair[1], argv);
        }
        if (child > 1) r->primary = child;
    }
    close(pair[1]);
    if (r->primary > 1 && !watch(r->queue, r->primary, EVFILT_PROC, NOTE_EXEC | NOTE_EXIT) &&
        !watch(r->queue, pair[0], EVFILT_READ, 0))
        result = monitor(r, pair[0]);
    close(pair[0]);
    return result;
}

static int supervise(char *const argv[], uint64_t deadline, int automatic, int *value,
                     struct ptg_mac_diagnostic *details) {
    struct run r = {.deadline = deadline, .queue = kqueue()};
    if (r.queue < 0) {
        *value = errno;
        ptg_mac_failure(&r.lease, "queue");
        *details = r.lease.diagnostic;
        return NOT_STARTED;
    }
    if (r.queue < 3 || arm(&r, automatic)) {
        /* Identity, registration and deadline checks can fail without
         * a syscall error. Do not invent a missing owner or reuse errno. */
        close(r.queue);
        *value = 0;
        ptg_mac_failure(&r.lease, r.queue < 3 ? "queue" : "owner-registration");
        *details = r.lease.diagnostic;
        return NOT_STARTED;
    }
    if (ptg_lease_open(&r.lease, r.deadline, r.owners, r.count)) {
        *value = errno;
        ptg_mac_failure(&r.lease, "lease-open");
        *details = r.lease.diagnostic;
        close(r.queue);
        return NOT_STARTED; /* Payload launch was never attempted. */
    }
    int result = launch(&r, argv);
    r.lease.diagnostic.requested = (uint32_t)result;
    uint64_t stop = now_ns();
    if (stop == UINT64_MAX) {
        result = UNCONFIRMED;
        stop = now_ns();
    }
    /* A second clock failure gives us no safe remaining wait budget. */
    uint64_t end = stop == UINT64_MAX ? 0 :
        (stop < r.deadline ? stop : r.deadline) + 5 * NS;
    if (ptg_lease_drain(&r.lease, &end, &r.primary, &r.status) || r.primary || now_ns() >= end) {
        r.lease.diagnostic.drain_failed = 1;
        ptg_mac_failure(&r.lease, "drain");
        result = UNCONFIRMED;
    } else {
        result = after_drain(&r, result);
        if (result == UNCONFIRMED) ptg_mac_failure(&r.lease, "supervision");
    }
    ptg_lease_close(&r.lease);
    if (result == UNCONFIRMED) {
        r.lease.diagnostic.primary_pending = r.primary > 1;
        *details = r.lease.diagnostic;
    }
    close(r.queue);
    *value = r.value;
    return result;
}

int ptg_macos_supervise(char *const argv[], uint64_t budget, int automatic, int *value,
                        struct ptg_mac_diagnostic *details) {
    uint64_t start = now_ns();
    if (!details || !value || !argv || !argv[0] || argv[0][0] != '/' || !budget ||
        budget > 86400 * NS || start > UINT64_MAX - budget - 5 * NS) return UNCONFIRMED;
    return supervise(argv, start + budget, automatic, value, details);
}
