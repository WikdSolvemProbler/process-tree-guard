// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

/*
 * Darwin research backend, restricted to externally sealed credentials.
 * No fallback to process groups, broadcasts, root signals or bare PID kills.
 * Relevant XNU revision f6217f891ac0bb64f3d375211650a4c1ff8ca1ea:
 * bsd/kern/kern_{fork,prot,exit}.c, proc_info.c. Requalify on a real target.
 */
#ifndef _DARWIN_C_SOURCE
#define _DARWIN_C_SOURCE 1
#endif
#include "lease.h"

#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <libproc.h>
#include <mach/mach.h>
#include <mach/mig_errors.h>
#include <poll.h>
#include <pwd.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <string.h>
#include <sys/acl.h>
#include <sys/event.h>
#include <sys/file.h>
#include <sys/proc.h>
#include <sys/proc_info.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/sysctl.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define STATE_DIR "/private/etc/process-tree-guard-macos"
#define ENROLLMENT "enrollment"
#define CLAIM "quarantine"
#define PREFIX "PTG_MACOS_EXPERIMENTAL_M8_V1 "
#define NS_PER_MS UINT64_C(1000000)
#define CLEANUP_NS (5000 * NS_PER_MS)
#define FD_CAP 1024

/* The two verifiers must never signal one another. A process-local mutex
 * cannot cover an orphan, and a cross-process lock can be held by a stopped
 * verifier. Publish both identities as root before admitting any payload. */
struct ptg_verifier {
    atomic_int ready;
    pid_t pid;
    struct timeval born;
};
#define VERIFIER_BYTES (2 * sizeof(struct ptg_verifier))
_Static_assert(ATOMIC_INT_LOCK_FREE == 2, "verifier publication must be lock-free");

/* A delayed command cannot grant a fresh cleanup interval. Both holders
 * may shorten the cutoff, children only read it. Keep this on its own
 * mapping so the identity records stay sealed after publication. */
struct ptg_settlement {
    uint64_t origin;
    atomic_ullong decision;
    /* Published once by the direct parent while the child is gated. */
    atomic_int primary_pid;
    struct timeval primary_born;
    int stale_binding; /* Supervisor only. Never a reason to skip a sweep. */
    int missing_count_wait; /* Only the supervisor may authorize reuse. */
};
_Static_assert(ATOMIC_LLONG_LOCK_FREE == 2, "cutoff must be lock-free");

static int fail(int err) {
    errno = err;
    return -1;
}

enum { SEALED_FOR_DRAIN = 1, SEALED_AFTER_EXIT = 2, SEALED_FOR_OWNER = 3 };

/* The checked command plus settlement spans at most 86,405 seconds.
 * Store the full nanosecond offset from the immutable start above
 * one irrevocable birth reservation and two reason bits. A paused writer can expose neither half of a new decision. */
_Static_assert(UINT64_C(86405) * 1000000000 <= (UINT64_MAX >> 3), "settlement range");
_Static_assert(SEALED_FOR_OWNER <= 3, "seal fits the decision");

enum { STUB_RESERVED = 4 };

/* The only payload fork must win this race before any seal. Never
 * clear the reservation, even if the creator subsequently fails. */
int ptg_lease_reserve_stub(const ptg_lease *l) {
    if (!l || !l->settlement) return fail(EINVAL);
    atomic_ullong *word = &l->settlement->decision;
    unsigned long long old = atomic_load_explicit(word, memory_order_acquire);
    do {
        if (old & (3u | STUB_RESERVED)) return fail(ECANCELED);
    } while (!atomic_compare_exchange_strong_explicit(
        word, &old, old | STUB_RESERVED, memory_order_acq_rel, memory_order_acquire));
    return 0;
}

/* The absence of Q or A cannot rule out a stopped UID-dropped stub.
 * Only a committed seal with no reservation excludes a future fork. */
static int sealed_without_stub(const ptg_lease *l) {
    unsigned long long word = atomic_load_explicit(&l->settlement->decision, memory_order_acquire);
    return (word & 3u) && !(word & STUB_RESERVED);
}

static unsigned int seal_reason(const ptg_lease *l) {
    return atomic_load_explicit(&l->settlement->decision, memory_order_acquire) & 3u;
}

static uint64_t cutoff(const ptg_lease *l) {
    return l->settlement->origin +
        (atomic_load_explicit(&l->settlement->decision, memory_order_acquire) >> 3);
}

/* First reason wins. Either holder can still shorten the limit. A clock
 * failure may revoke permission without supplying a new usable bound. */
static uint64_t publish_stop(const ptg_lease *l, unsigned int reason, uint64_t end) {
    atomic_ullong *word = &l->settlement->decision;
    const uint64_t origin = l->settlement->origin;
    const uint64_t requested = end > origin ? end - origin : 0;
    unsigned long long old = atomic_load_explicit(word, memory_order_acquire);
    for (;;) {
        const uint64_t previous = old >> 3;
        const uint64_t offset = requested < previous ? requested : previous;
        const unsigned int first = old & 3u;
        const unsigned long long next = (offset << 3) | (old & STUB_RESERVED) | (first ? first : reason);
        if (next == old || atomic_compare_exchange_strong_explicit(
                word, &old, next, memory_order_acq_rel, memory_order_acquire))
            return origin + offset;
    }
}

/* Called only after the supervisor's own NOTE_EXIT. The custodian may
 * have sealed on the same exit while this observer was descheduled. */
int ptg_lease_exit_before_drain(const ptg_lease *l) {
    if (!l || !l->settlement) return 0;
    const unsigned int reason = seal_reason(l);
    return !reason || reason == SEALED_AFTER_EXIT;
}

int ptg_lease_check_launch(const ptg_lease *l) {
    if (!l || !l->settlement ||
        seal_reason(l))
        return fail(ECANCELED);
    return 0;
}

int ptg_lease_exit_wake(const ptg_lease *l) {
    return l && l->settlement && seal_reason(l) == SEALED_AFTER_EXIT;
}

int ptg_lease_owner_wake(const ptg_lease *l) {
    return l && l->settlement &&
        seal_reason(l) == SEALED_FOR_OWNER;
}

int ptg_lease_drain_wake(const ptg_lease *l) {
    return l && l->settlement &&
        seal_reason(l) == SEALED_FOR_DRAIN;
}

/* A peer seal is a reason to bound the independent event harvest, never
 * a substitute for it. Keep at most one further health interval, even
 * if the custodian stalls after publishing its decision. */
uint64_t ptg_lease_monitor_limit(const ptg_lease *l, uint64_t now, uint64_t limit) {
    if (seal_reason(l)) {
        uint64_t end = cutoff(l);
        if (end < limit) limit = end;
        if (limit > now && limit - now > 100 * NS_PER_MS) limit = now + 100 * NS_PER_MS;
    }
    return limit;
}

/* A holder can publish an earlier sample while its peer is waiting.
 * A NULL lease preserves the original preflight deadline. During rescue
 * the supervisor reserves half the interval for its next recovery step. */
static uint64_t wait_limit(const ptg_lease *l, uint64_t end, const uint64_t *split) {
    if (!l) return end;
    uint64_t stop = cutoff(l);
    if (split) {
        if (*split >= stop) return 0;
        stop = *split + (stop - *split) / 2;
    }
    return stop < end ? stop : end;
}

static uint64_t now_ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0) return UINT64_MAX;
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

static int before(uint64_t end) {
    uint64_t now = now_ns();
    if (now == UINT64_MAX) return fail(EIO);
    return now < end ? 0 : fail(ETIMEDOUT);
}

/* A nonblocking observation can still span a suspension. Recheck the
 * live limit before voluntarily sleeping, including the final fraction. */
static int pause_briefly(const ptg_lease *l, uint64_t end, const uint64_t *split) {
    uint64_t now = now_ns();
    uint64_t stop = wait_limit(l, end, split);
    if (now >= stop) return fail(now == UINT64_MAX ? EIO : ETIMEDOUT);
    uint64_t delay = stop - now < NS_PER_MS ? stop - now : NS_PER_MS;
    const struct timespec tick = {0, (long)delay};
    (void)nanosleep(&tick, NULL);
    return 0;
}

/* Under exclusive wait ownership an unreaped child cannot be replaced.
 * Allow ordinary job control of the supervisor. The detached helpers
 * instead need to remain runnable while parked. */
static int root_live(pid_t pid, pid_t parent) {
    struct proc_bsdinfo info;
    if (pid <= 1 || proc_pidinfo(pid, PROC_PIDTBSDINFO, 0, &info, sizeof info) != sizeof info ||
        info.pbi_pid != (uint32_t)pid || (parent && info.pbi_ppid != (uint32_t)parent) ||
        info.pbi_uid != 0 || info.pbi_ruid != 0 || info.pbi_status == SZOMB ||
        (parent && info.pbi_status == SSTOP) ||
        (info.pbi_flags & (PROC_FLAG_INEXIT | PROC_FLAG_TRACED))) return fail(ECHILD);
    return 0;
}

static int bank_ready(const ptg_reserves *r) {
    struct pollfd gates[PTG_MAC_LIMIT + 1];
    for (int i = 0; i <= PTG_MAC_LIMIT; ++i) {
        if (r->gate[i] < 0 || root_live(r->child[i], getpid())) return fail(ECHILD);
        gates[i] = (struct pollfd){r->gate[i], POLLIN, 0};
    }
    return poll(gates, PTG_MAC_LIMIT + 1, 0) == 0 ? 0 : fail(EPIPE);
}

/* A local wakeup outside the byte range, never a drain receipt. */
enum { CUSTODY_WAKE = 256, CUSTODY_EXPIRED = 257 };

/* Wait on the socket and the original process registrations together.
 * Readability, including EV_EOF with queued bytes, still needs recv.
 * Inspect every note before sealing. A drain byte cannot hide a bad note. */
static int custody_batch(const ptg_lease *l, int queue, int fd, uint64_t left) {
    if (left > 100 * NS_PER_MS) left = 100 * NS_PER_MS;
    const struct timespec timeout = {0, (long)left};
    struct kevent events[PTG_MAC_MAX_OWNERS + 2];
    const int slots = 2 + (int)l->owner_count;
    int seen = kevent(queue, NULL, 0, events, slots, &timeout);
    if (seen < 0) return -1;
    if (seen > slots) return fail(EPROTO);
    unsigned int reason = 0;
    uintptr_t primary = (uintptr_t)atomic_load_explicit(
        &l->settlement->primary_pid, memory_order_acquire);
    for (int n = 0; n < seen; ++n) {
        const struct kevent *e = &events[n];
        if (e->flags & EV_ERROR) return fail(EPROTO);
        if (e->filter == EVFILT_READ && e->ident == (uintptr_t)fd) continue;
        if (e->filter != EVFILT_PROC || e->fflags != NOTE_EXIT) return fail(EPROTO);
        if (e->ident == primary) {
            if (!reason) reason = SEALED_AFTER_EXIT;
            continue;
        }
        size_t i = 0;
        while (i < l->owner_count && e->ident != (uintptr_t)l->owners[i].pid) ++i;
        if (i == l->owner_count) return fail(EPROTO);
        reason = SEALED_FOR_OWNER;
    }
    if (reason) {
        /* Retain the observation across descheduling after the seal.
         * The original command limit already caps the shared minimum. */
        uint64_t observed = now_ns();
        if (observed > UINT64_MAX - CLEANUP_NS) {
            (void)publish_stop(l, reason, UINT64_MAX);
            return fail(EIO);
        }
        (void)publish_stop(l, reason, observed + CLEANUP_NS);
    }
    return seen;
}

/* Return a byte, a distinct custodian event, or -1 with a specific
 * error. Even an I/O error of ETIMEDOUT is not a clock observation. */
static int receive_watched(int fd, uint64_t end, const ptg_lease *l,
                           const ptg_reserves *bank, pid_t parent, pid_t child,
                           int exit_queue) {
    struct pollfd p = {fd, POLLIN, 0};
    int malformed = 0;
    int wake = 0; /* Retain a consumed NOTE_EXIT across EINTR or EAGAIN. */
    for (;;) {
        uint64_t now = now_ns();
        if (now == UINT64_MAX) return fail(EIO);
        if (now >= end) break;
        uint64_t limit = wait_limit(l, end, NULL);
        if (now >= limit) return fail(ECANCELED);
        /* A forked child stopped before isolate() can keep a copy of the
         * socket open. Check the original parent independently of EOF. */
        if (parent && (getppid() != parent || root_live(parent, 0))) return fail(ECHILD);
        if (child && root_live(child, getpid())) return -1;
        if (bank && bank_ready(bank)) return -1;
        /* Only the custodian's control loop watches both parent and bank.
         * A stopped supervisor may have sealed and shortened the cutoff
         * before sending D. Prefer a queued command, EOF or socket error,
         * but do not spend the remaining sweep budget waiting for D. */
        wake |= parent && bank && l &&
            seal_reason(l);
        if (l && !wake && (parent || child || bank || exit_queue >= 0)) {
            /* Health readback can itself outlast a shortened cutoff. */
            now = now_ns();
            if (now == UINT64_MAX) return fail(EIO);
            if (now >= end) break;
            limit = wait_limit(l, end, NULL);
            if (now >= limit) return fail(ECANCELED);
        }
        if (exit_queue >= 0 && !wake) {
            int seen = custody_batch(l, exit_queue, fd, limit - now);
            if (!seen || (seen < 0 && errno == EINTR)) continue;
            if (seen < 0) return -1;
            wake = seal_reason(l) != 0;
        }
        uint64_t ms = (limit - now - 1) / NS_PER_MS + 1;
        int wait_ms = ms >= 100 ? 100 : (int)ms;
        int n = poll(&p, 1, wake || exit_queue >= 0 ? 0 : wait_ms);
        if (n == 0 && wake) {
            if (before(wait_limit(l, end, NULL)) == 0) return CUSTODY_WAKE;
            if (errno != ETIMEDOUT) return -1;
            break;
        }
        if (n == 0 || (n < 0 && errno == EINTR)) continue;
        if (n < 0) return -1;
        if (p.revents & POLLNVAL) return fail(EBADF);
        if ((p.revents & POLLERR) || !(p.revents & (POLLIN | POLLHUP)))
            return fail(EIO);
        unsigned char b;
        ssize_t received = recv(fd, &b, 1, MSG_DONTWAIT);
        if (received == 0) return fail(ENODATA);
        if (received < 0) {
            if (errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK) continue;
            return -1;
        }
        if (before(wait_limit(l, end, NULL)) == 0) return b;
        if (errno != ETIMEDOUT) return -1;
        /* Before registration the custodian can receive Q, C or D.
         * After acknowledgment only D is valid. Still harvest pending
         * exits before rejecting a malformed byte at expiry. */
        if (parent && bank && b != 'D')
            malformed = exit_queue >= 0 || (b != 'Q' && b != 'C');
        break;
    }
    /* Check every expiry edge, including health readback and a receive
     * spanning D. Do not label an already queued exit as post-sweep. */
    if (exit_queue >= 0 && !wake && custody_batch(l, exit_queue, fd, 0) < 0)
        return fail(EIO);
    if (malformed) return fail(EPROTO);
    return parent && bank ? CUSTODY_EXPIRED : fail(ETIMEDOUT);
}

static int receive_command(int fd, uint64_t end) {
    return receive_watched(fd, end, NULL, NULL, 0, 0, -1);
}

static int channel(int pair[2]) {
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, pair) != 0) return -1;
    int one = 1;
    for (int i = 0; i < 2; i++) {
        if (fcntl(pair[i], F_SETFD, FD_CLOEXEC) != 0 ||
            setsockopt(pair[i], SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one) != 0) {
            int err = errno;
            close(pair[0]);
            close(pair[1]);
            return fail(err);
        }
    }
    return 0;
}

static int setup_open(const ptg_lease *l, uint64_t deadline) {
    if (before(wait_limit(l, deadline, NULL))) return -1;
    return ptg_lease_check_launch(l);
}

/* Channel setup can itself consume the remaining startup budget. On
 * either refusal or fork failure neither endpoint has an owner yet. */
static pid_t fork_with_channel(const ptg_lease *l, int pair[2], uint64_t deadline) {
    if (setup_open(l, deadline) || channel(pair)) return -1;
    pid_t p = setup_open(l, deadline) ? -1 : fork();
    if (p < 0) {
        int error = errno;
        close(pair[0]);
        close(pair[1]);
        return fail(error);
    }
    return p;
}

static int send_byte(int fd, char b) {
    ssize_t sent = send(fd, &b, 1, MSG_DONTWAIT);
    return sent == 1 ? 0 : sent < 0 ? -1 : fail(EIO);
}

/* A sparse, high descriptor can remain open above a lowered RLIMIT_NOFILE.
 * Inspect the actual descriptor list twice in the single-threaded stub. */
int ptg_lease_close_except(const int *keep, size_t n) {
    struct proc_fdinfo list[FD_CAP];
    if ((!keep && n) || n >= FD_CAP) return fail(EINVAL);
    for (int pass = 0; pass != 2; ++pass) {
        errno = 0;
        int bytes = proc_pidinfo(getpid(), PROC_PIDLISTFDS, 0, list, sizeof list);
        if (bytes < 0 || (bytes == 0 && (n || errno)) || (size_t)bytes >= sizeof list ||
            (size_t)bytes % sizeof list[0] != 0) return fail(errno ? errno : EOVERFLOW);
        size_t count = (size_t)bytes / sizeof list[0];
        for (size_t i = 0; i < count; ++i) {
            int fd = list[i].proc_fd;
            size_t k = 0;
            while (k < n && fd != keep[k]) ++k;
            if (k < n) continue;
            if (pass || fd < 0 || close(fd) != 0) return fail(EIO);
        }
        if (pass && count != n) return fail(EBADF);
    }
    return 0;
}

static int own_fd(int fd, int directory, struct stat *held) {
    struct stat s;
    if (fstat(fd, &s) != 0) return -1;
    if (held) *held = s;
    if (s.st_uid != 0 || s.st_gid != 0 ||
        (directory ? !S_ISDIR(s.st_mode) : (!S_ISREG(s.st_mode) || s.st_nlink != 1)) ||
        (s.st_mode & 07777) != (directory ? 0700 : 0600))
        return fail(EPERM);
    errno = 0;
    acl_t acl = acl_get_fd(fd);
    if (acl != NULL) {
        acl_free(acl);
        return fail(EPERM);
    }
    return errno == ENOENT ? 0 : fail(EPERM);
}

static int private_id(unsigned id) {
    return id >= 60000 && id <= 64999;
}

static unsigned parse_id(const char *p) {
    unsigned value = 0;
    for (int i = 0; i < 5; ++i) {
        if (p[i] < '0' || p[i] > '9') return 0;
        value = value * 10 + (unsigned)(p[i] - '0');
    }
    return value;
}

static int read_ids(int fd, const struct stat *held, uid_t *uid, gid_t *gid) {
    char bytes[sizeof(PREFIX "00000 00000\n")];
    const size_t prefix = sizeof(PREFIX) - 1;
    /* A short read of a larger file can look exactly like one record. */
    if (held->st_size != (off_t)(sizeof bytes - 1) ||
        pread(fd, bytes, sizeof bytes, 0) != (ssize_t)(sizeof bytes - 1) ||
        memcmp(bytes, PREFIX, prefix) != 0 ||
        bytes[prefix + 5] != ' ' || bytes[prefix + 11] != '\n') return fail(EINVAL);
    *uid = parse_id(bytes + prefix);
    *gid = parse_id(bytes + prefix + 6);
    if (!private_id(*uid) || !private_id(*gid)) return fail(EINVAL);
    return 0;
}

/* Never reopen or replace the locked file. Check the currently named
 * entries against the held objects. These samples cannot exclude an
 * administrator changing the namespace between checks. */
static int same_entry(int parent, const char *name, int fd, int directory, struct stat *held) {
    struct stat named;
    if (own_fd(fd, directory, held) ||
        fstatat(parent, name, &named, AT_SYMLINK_NOFOLLOW)) return -1;
    if (named.st_dev != held->st_dev || named.st_ino != held->st_ino ||
        (directory ? !S_ISDIR(named.st_mode) : !S_ISREG(named.st_mode))) return fail(ESTALE);
    return 0;
}

static int enrollment_current(const ptg_lease *l) {
    struct stat held;
    uid_t uid;
    gid_t gid;
    if (same_entry(AT_FDCWD, STATE_DIR, l->dirfd, 1, &held) ||
        same_entry(l->dirfd, ENROLLMENT, l->lockfd, 0, &held) ||
        read_ids(l->lockfd, &held, &uid, &gid)) return -1;
    return uid == l->uid && gid == l->gid ? 0 : fail(ESTALE);
}

/* Only the supervisor samples these bindings. An observed mismatch
 * vetoes GO and release even if later restored. Keep the physical
 * cleanup path independent of the namespace and its availability. */
static int claim_current(const ptg_lease *l) {
    struct stat held;
    if (l->settlement->stale_binding || enrollment_current(l) ||
        same_entry(l->dirfd, CLAIM, l->claimfd, 0, &held) ||
        held.st_dev != l->claim_device || held.st_ino != l->claim_inode) {
        l->settlement->stale_binding = 1;
        return fail(ESTALE);
    }
    return 0;
}

static int read_enrollment(ptg_lease *l) {
    l->dirfd = open(STATE_DIR, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    struct stat held;
    if (l->dirfd < 0 || own_fd(l->dirfd, 1, NULL) != 0) return -1;
    l->lockfd = openat(l->dirfd, ENROLLMENT, O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
    if (l->lockfd < 0 || own_fd(l->lockfd, 0, &held) != 0 ||
        flock(l->lockfd, LOCK_EX | LOCK_NB) != 0) return -1;
    return read_ids(l->lockfd, &held, &l->uid, &l->gid);
}

static int directory_check(const ptg_lease *l) {
    /* Enrollment is an explicit administrator reservation. Directory lookup
     * and the initial census catch mistakes, but cannot prevent new logins. */
    char scratch[16384];
    struct passwd pwd, *user = NULL;
    struct group grp, *group = NULL;
    int err = getpwuid_r(l->uid, &pwd, scratch, sizeof scratch, &user);
    if (err || user) return fail(err ? err : EEXIST);
    err = getgrgid_r(l->gid, &grp, scratch, sizeof scratch, &group);
    if (err || group) return fail(err ? err : EEXIST);
    return 0;
}

/* Include saved identities: a process may be signalable on that basis.
 * Never use a snapshot, even this privileged one, as a drain receipt. */
static int initial_census(const ptg_lease *l, uint64_t end) {
    int mib[] = {CTL_KERN, KERN_PROC, KERN_PROC_ALL, 0};
    /* A growing process list can invalidate a size hint. Repeated failure
     * must not hold the enrollment lock for the entire command budget. */
    enum { attempts = 3, check_interval = 256 };
    int err = 0;
    for (int attempt = 0; attempt < attempts; ++attempt) {
        size_t capacity = 0;
        if (before(end) || sysctl(mib, 4, NULL, &capacity, NULL, 0) != 0) return -1;
        if (!capacity || capacity > 64 * 1024 * 1024) return fail(EOVERFLOW);
        if (before(end)) return -1;
        struct kinfo_proc *ps = malloc(capacity);
        if (!ps) return -1;
        size_t size = capacity;
        if (before(end) || sysctl(mib, 4, ps, &size, NULL, 0) != 0) {
            err = errno;
            free(ps);
            if (err == ENOMEM || err == EINTR) continue;
            return fail(err);
        }
        err = !size || size > capacity || size % sizeof *ps ? EPROTO : 0;
        for (size_t i = 0; !err && i < size / sizeof *ps; ++i) {
            if (i % check_interval == 0 && before(end)) {
                err = errno;
                break;
            }
            if (ps[i].kp_eproc.e_pcred.p_ruid == l->uid ||
                ps[i].kp_eproc.e_pcred.p_svuid == l->uid ||
                ps[i].kp_eproc.e_ucred.cr_uid == l->uid ||
                ps[i].kp_eproc.e_pcred.p_rgid == l->gid ||
                ps[i].kp_eproc.e_pcred.p_svgid == l->gid) err = EBUSY;
            int n = ps[i].kp_eproc.e_ucred.cr_ngroups;
            const size_t groups = sizeof ps[i].kp_eproc.e_ucred.cr_groups /
                                  sizeof ps[i].kp_eproc.e_ucred.cr_groups[0];
            if (n < 0 || n > NGROUPS || (size_t)n > groups) err = EPROTO;
            for (int j = 0; !err && j < n; ++j)
                if (ps[i].kp_eproc.e_ucred.cr_groups[j] == l->gid) err = EBUSY;
        }
        free(ps);
        return err ? fail(err) : before(end);
    }
    return fail(err);
}

/* After enrollment the supervisor still needs the claim, one custodian
 * trigger, a gate for each backup child and both ends of the launch pair.
 * Refuse a known shortfall before creating persistent quarantine. This is
 * a preflight only: allocation, isolation and exact wait checks still apply. */
static int descriptor_capacity(void) {
    enum { needed = 1 + 1 + (PTG_MAC_LIMIT + 1) + 2 };
    struct proc_fdinfo list[FD_CAP];
    struct rlimit limit;
    if (getrlimit(RLIMIT_NOFILE, &limit)) return -1;
    errno = 0;
    int bytes = proc_pidinfo(getpid(), PROC_PIDLISTFDS, 0, list, sizeof list);
    if (bytes <= 0 || (size_t)bytes >= sizeof list ||
        (size_t)bytes % sizeof list[0]) return fail(errno ? errno : EOVERFLOW);
    size_t count = (size_t)bytes / sizeof list[0];
    if (count > FD_CAP - needed) return fail(EOVERFLOW);
    /* A limit can have been lowered below a sparse, inherited descriptor.
     * Such an entry takes up list space but no allocatable slot. */
    rlim_t used = 0;
    for (size_t i = 0; i < count; ++i) {
        if (list[i].proc_fd < 0) return fail(EPROTO);
        if ((rlim_t)list[i].proc_fd < limit.rlim_cur) ++used;
    }
    if (used > limit.rlim_cur || limit.rlim_cur - used < needed) return fail(EMFILE);
    return 0;
}

static int take_claim(ptg_lease *l) {
    int fd = openat(l->dirfd, CLAIM, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (fd < 0) return -1;
    l->diagnostic.claim_created = 1;
    const char msg[] = "Unconfirmed lease. Do not reuse until independently reconciled.\n";
    int bad = own_fd(fd, 0, NULL) != 0 ||
              write(fd, msg, sizeof msg - 1) != (ssize_t)(sizeof msg - 1) ||
              fsync(fd) != 0 || fsync(l->dirfd) != 0;
    struct stat st;
    l->claimfd = fd;
    if (bad || fstat(fd, &st) != 0) return fail(EIO);
    l->claim_device = st.st_dev;
    l->claim_inode = st.st_ino;
    l->claimed = 1;
    return 0;
}

static int limits(rlim_t soft, rlim_t hard) {
    const struct rlimit r = {soft, hard};
    struct rlimit got;
    if (setrlimit(RLIMIT_NPROC, &r) != 0 || getrlimit(RLIMIT_NPROC, &got) != 0)
        return -1;
    return got.rlim_cur == soft && got.rlim_max == hard ? 0 : fail(EPERM);
}

static int ids_match(const ptg_lease *l, const struct kinfo_proc *p) {
    return p->kp_eproc.e_pcred.p_ruid == l->uid &&
           p->kp_eproc.e_pcred.p_svuid == l->uid &&
           p->kp_eproc.e_ucred.cr_uid == l->uid &&
           p->kp_eproc.e_pcred.p_rgid == l->gid &&
           p->kp_eproc.e_pcred.p_svgid == l->gid &&
           p->kp_eproc.e_ucred.cr_ngroups == 1 &&
           p->kp_eproc.e_ucred.cr_groups[0] == l->gid;
}

/* A vanished process may have exited between enumeration and inspection. */
static int one_process(pid_t pid, struct kinfo_proc *p) {
    int mib[] = {CTL_KERN, KERN_PROC, KERN_PROC_PID, pid};
    size_t size = sizeof *p;
    if (sysctl(mib, 4, p, &size, NULL, 0) != 0) return -1;
    if (!size) return 0;
    if (size != sizeof *p || p->kp_proc.p_pid != pid) return fail(EPROTO);
    return 1;
}

/* XNU exposes P_LEXIT through P_WEXIT before SZOMB and can already
 * refuse task_name_for_pid in that interval. Skip a redundant signal,
 * never the accounting witness or the final census. */
static int leaving(const struct kinfo_proc *p) {
    return p->kp_proc.p_stat == SZOMB || (p->kp_proc.p_flag & P_WEXIT);
}

static int register_verifier(const ptg_lease *l, int slot) {
    struct kinfo_proc p;
    struct ptg_verifier *v = &l->verifiers[slot];
    if (one_process(getpid(), &p) != 1 || getuid() || geteuid() ||
        p.kp_proc.p_starttime.tv_sec <= 0) return fail(EPERM);
    v->pid = getpid();
    v->born = p.kp_proc.p_starttime;
    atomic_store_explicit(&v->ready, 1, memory_order_release);
    return mprotect(l->verifiers, VERIFIER_BYTES, PROT_READ);
}

static int verifier_matches(const struct ptg_verifier *v, const struct kinfo_proc *p) {
    return atomic_load_explicit(&v->ready, memory_order_acquire) &&
           v->pid == p->kp_proc.p_pid &&
           v->born.tv_sec == p->kp_proc.p_starttime.tv_sec &&
           v->born.tv_usec == p->kp_proc.p_starttime.tv_usec;
}

static int confirm_verifiers(const ptg_lease *l) {
    if (mprotect(l->verifiers, VERIFIER_BYTES, PROT_READ)) return -1;
    for (int i = 0; i < 2; ++i) {
        const struct ptg_verifier *v = &l->verifiers[i];
        struct kinfo_proc p;
        if (!atomic_load_explicit(&v->ready, memory_order_acquire) || v->pid <= 1 ||
            one_process(v->pid, &p) != 1 || !verifier_matches(v, &p) ||
            p.kp_eproc.e_ppid != (i ? getpid() : l->custodian) ||
            p.kp_eproc.e_pcred.p_ruid != 0 || p.kp_eproc.e_ucred.cr_uid != 0 ||
            leaving(&p) || p.kp_proc.p_stat == SSTOP) return fail(EPERM);
    }
    return ptg_lease_healthy(l);
}

int ptg_lease_healthy(const ptg_lease *l) {
    if (ptg_lease_watch_fd(l) < 0 || root_live(l->custodian, getpid()) ||
        bank_ready(&l->backup)) return -1;
    struct pollfd trigger = {l->trigger, POLLIN, 0};
    return poll(&trigger, 1, 0) == 0 ? 0 : fail(EPIPE);
}

static int enter_uid(const ptg_lease *l, rlim_t limit) {
    if (getuid() || geteuid() || !private_id(l->uid) || !private_id(l->gid))
        return fail(EPERM);
    /* The trusted stub prepared its own mappings. No enrolled helper needs write
     * access to shared privileged state, including short-lived probes. */
    if (l->settlement && (mprotect(l->settlement, sizeof *l->settlement, PROT_READ) ||
        mprotect(l->verifiers, VERIFIER_BYTES, PROT_READ))) return -1;
    gid_t group = l->gid;
    if (limits(limit, limit) != 0 || setgid(group) != 0 ||
        setgroups(1, &group) != 0 || setuid(l->uid) != 0) return -1;
    gid_t got;
    struct kinfo_proc self;
    if (getuid() != l->uid || geteuid() != l->uid ||
        getgid() != group || getegid() != group ||
        getgroups(1, &got) != 1 || got != group ||
        one_process(getpid(), &self) != 1 || !ids_match(l, &self))
        return fail(EPERM);
    return limits(limit, limit);
}

int ptg_lease_drop(const ptg_lease *l) {
    if (!l || !l->claimed || l->custodian <= 1 || l->trigger < 3 ||
        l->dirfd < 3 || l->lockfd < 3 || l->claimfd < 3) return fail(EINVAL);
    if (!l->verifiers || !l->settlement || munmap(l->verifiers, VERIFIER_BYTES) ||
        mprotect(l->settlement, sizeof *l->settlement, PROT_READ)) return -1;
    if (close(l->trigger) || close(l->dirfd) || close(l->claimfd) || close(l->lockfd)) return -1;
    for (int i = 0; i <= PTG_MAC_LIMIT; ++i)
        if (l->backup.gate[i] < 3 || close(l->backup.gate[i]) != 0) return -1;
    ptg_lease stripped = *l;
    stripped.verifiers = NULL;
    stripped.settlement = NULL;
    if (ptg_lease_check_launch(l)) return -1;
    return enter_uid(&stripped, PTG_MAC_LIMIT);
}

int ptg_lease_finish_gate(const ptg_lease *l) {
    /* This acquire commits permission to launch. A subsequent stop still
     * owns cleanup, including a child entering exec at that instant. */
    if (ptg_lease_check_launch(l)) return -1;
    return munmap(l->settlement, sizeof *l->settlement);
}

static int exact_wait(const ptg_lease *l, pid_t *pid, int *status, uint64_t end) {
    if (*pid <= 1) return fail(EINVAL);
    while (before(wait_limit(l, end, NULL)) == 0) {
        pid_t rc = waitpid(*pid, status, WNOHANG);
        if (rc == *pid && (WIFEXITED(*status) || WIFSIGNALED(*status))) {
            /* A late wait discharges the exact child even in preflight,
             * but cannot authorize the next startup operation. */
            *pid = 0;
            return before(wait_limit(l, end, NULL));
        }
        if (rc < 0 && errno != EINTR) return -1;
        if (pause_briefly(l, end, NULL)) return -1;
    }
    return -1;
}

/* Private status distinct from an authorized drain (0) and failure (1).
 * Only a prelaunch rollback ever requests it. */
enum { CUSTODY_CANCELLED = 2 };

static int expected_wait(const ptg_lease *l, pid_t *pid, uint64_t end, int expected) {
    int status;
    if (exact_wait(l, pid, &status, end) != 0) return -1;
    return WIFEXITED(status) && WEXITSTATUS(status) == expected ? 0 : fail(EIO);
}

static int successful_wait(const ptg_lease *l, pid_t *pid, uint64_t end) {
    return expected_wait(l, pid, end, 0);
}

static int still_live(const ptg_lease *l, const struct kinfo_proc *old) {
    struct kinfo_proc cur;
    int found = one_process(old->kp_proc.p_pid, &cur);
    if (found <= 0) return found;
    if (leaving(&cur)) return 0;
    if (!ids_match(l, &cur) ||
        cur.kp_proc.p_starttime.tv_sec != old->kp_proc.p_starttime.tv_sec ||
        cur.kp_proc.p_starttime.tv_usec != old->kp_proc.p_starttime.tv_usec)
        return fail(ESTALE);
    return 1;
}

enum { RESAMPLE = 1, HAVE_TOKEN = 2, SIGNAL_ACCEPTED = 3 };

/* Return zero only for a retired candidate. A dead Mach right during
 * exec warrants a fresh observation, never reuse of a partial token. */
static int audit_for(const ptg_lease *l, const struct kinfo_proc *p, audit_token_t *token) {
    pid_t pid = p->kp_proc.p_pid;
    mach_port_t name = MACH_PORT_NULL;
    if (pid <= 1 || task_name_for_pid(mach_task_self(), pid, &name) != KERN_SUCCESS ||
        !MACH_PORT_VALID(name)) return still_live(l, p) == 0 ? 0 : fail(EPERM);
    mach_msg_type_number_t count = TASK_AUDIT_TOKEN_COUNT;
    kern_return_t kr = task_info(name, TASK_AUDIT_TOKEN, (task_info_t)token, &count);
    if (mach_port_deallocate(mach_task_self(), name) != KERN_SUCCESS) return fail(EIO);
    if (kr == MACH_SEND_INVALID_DEST || kr == MIG_SERVER_DIED) {
        int live = still_live(l, p);
        return live == 1 ? RESAMPLE : live;
    }
    return kr == KERN_SUCCESS && count == TASK_AUDIT_TOKEN_COUNT ? HAVE_TOKEN : fail(EIO);
}

/* A PID is only a discovery hint. Use a kernel-issued audit token from a
 * name right. The signaling syscall rechecks the PID version, so an exec or
 * reuse calls for a new observation, never a signal to a bare PID. */
static int signal_bracket(const ptg_lease *l, const struct kinfo_proc *p, uint64_t end) {
    pid_t pid = p->kp_proc.p_pid;
    if (pid <= 1 || pid == getpid() || !ids_match(l, p) ||
        !private_id(l->uid) || getuid() != l->uid || geteuid() != l->uid)
        return fail(EPERM);
    audit_token_t first, second;
    int rc = audit_for(l, p, &first);
    if (rc != HAVE_TOKEN) return rc;
    struct kinfo_proc cur;
    int found = one_process(pid, &cur);
    if (found <= 0) return found;
    if (leaving(&cur)) return 0;
    if (!ids_match(l, &cur) ||
        cur.kp_proc.p_starttime.tv_sec != p->kp_proc.p_starttime.tv_sec ||
        cur.kp_proc.p_starttime.tv_usec != p->kp_proc.p_starttime.tv_usec)
        return fail(ESTALE);
    rc = audit_for(l, &cur, &second);
    if (rc != HAVE_TOKEN) return rc;
    if (memcmp(&first, &second, sizeof first) != 0) return RESAMPLE;
    if (before(end) || before(cutoff(l))) return -1;
    int err = proc_signal_with_audittoken(&second, SIGKILL);
    if (err == ESRCH) return RESAMPLE;
    /* A sweep may also move past an already retired member. Only an
     * accepted operation qualifies the dedicated startup probe. */
    return err ? fail(err) : SIGNAL_ACCEPTED;
}

/* An exec may advance the PID version while leaving the process and its
 * charge alive. Discard both tokens and repeat the entire observation.
 * Limit retries per target so one changing image cannot starve its peers. */
static int stop_one(const ptg_lease *l, const struct kinfo_proc *p, uint64_t end) {
    for (int i = 0; i < 3; ++i) {
        if (before(wait_limit(l, end, NULL))) return -1;
        int rc = signal_bracket(l, p, end);
        if (rc != RESAMPLE) return rc;
    }
    return RESAMPLE;
}

static int sweep(const ptg_lease *l, uint64_t end) {
    int mib[] = {CTL_KERN, KERN_PROC, KERN_PROC_RUID, (int)l->uid};
    struct kinfo_proc ps[4 * PTG_MAC_LIMIT];
    size_t size = sizeof ps;
    if (sysctl(mib, 4, ps, &size, NULL, 0) != 0) return -1;
    if (!size || size >= sizeof ps || size % sizeof ps[0]) return fail(EOVERFLOW);
    int bad = 0, self = 0, pending = 0;
    for (size_t i = 0; i < size / sizeof ps[0]; ++i) {
        if (before(wait_limit(l, end, NULL))) return -1;
        if (ps[i].kp_proc.p_pid == getpid()) {
            self = ids_match(l, &ps[i]);
            continue;
        }
        if (verifier_matches(&l->verifiers[0], &ps[i]) ||
            verifier_matches(&l->verifiers[1], &ps[i])) continue;
        if (leaving(&ps[i])) continue;
        int rc = stop_one(l, &ps[i], end);
        if (rc == RESAMPLE) pending = RESAMPLE;
        if (rc < 0) bad = 1; /* Still visit the other members. */
    }
    return self && !bad ? pending : fail(EIO);
}

/* With M unreaped reservations held, a successful fork capped at M+2
 * accounts for exactly those M, this verifier and the new charge. Count
 * failures are inconclusive. Any unexpected success below that threshold
 * invalidates the accounting assumption. Each witness child is waited. */
static int witness(const ptg_lease *l, rlim_t m, uint64_t end) {
    if (limits(m + 1, m + 2) != 0 || before(wait_limit(l, end, NULL))) return -1;
    pid_t check = fork();
    if (!check) _exit(0);
    if (check > 0) {
        (void)successful_wait(l, &check, end);
        return fail(EPROTO);
    }
    if (errno != EAGAIN || limits(m + 2, m + 2) != 0 ||
        before(wait_limit(l, end, NULL))) return -1;
    pid_t probe = fork();
    if (!probe) _exit(0);
    if (probe < 0) return errno == EAGAIN ? 1 : -1;
    return successful_wait(l, &probe, end);
}

/* A holder may shorten the shared deadline while a census, signal
 * bracket or witness is in progress. Revalidate before the next operation
 * and after the exact probe wait before accepting a positive result. */
static int within_settlement(const ptg_lease *l, uint64_t *end) {
    *end = wait_limit(l, *end, NULL);
    return before(*end);
}

static int verify_drained(const ptg_lease *l, uint64_t end, int rescue) {
    int bad = 0;
    if (enter_uid(l, PTG_MAC_LIMIT + 2) != 0) return -1;
    while (within_settlement(l, &end) == 0) {
        int pass = sweep(l, end);
        if (pass < 0) bad = 1; /* Permanent failures are sticky. */
        if (within_settlement(l, &end)) return -1;
        if (rescue || pass == RESAMPLE) {
            /* Require a fresh complete sweep before the fork witness.
             * A rescue never has custody to certify a receipt. */
            if (pause_briefly(l, end, NULL)) return -1;
            continue;
        }
        int result = witness(l, PTG_MAC_LIMIT, end);
        if (result == 0) {
            if (within_settlement(l, &end)) return -1;
            return bad ? fail(EIO) : 0;
        }
        if (result < 0) bad = 1;
        if (pause_briefly(l, end, NULL)) return -1;
    }
    return -1;
}

/* Backstop blocking operations with a timer rounded to microseconds.
 * Recalculate from the absolute cutoff, never from a delayed wakeup. */
static int arm_until(uint64_t end) {
    uint64_t now = now_ns();
    if (now == UINT64_MAX) return fail(EIO);
    if (now >= end || end - now > UINT64_C(86410) * 1000000000) return fail(ETIMEDOUT);
    uint64_t us = (end - now + 999) / 1000;
    struct itimerval timer = {0};
    timer.it_value.tv_sec = (time_t)(us / 1000000);
    timer.it_value.tv_usec = (suseconds_t)(us % 1000000);
    if (setitimer(ITIMER_REAL, &timer, NULL)) return -1;
    /* The relative arm can span a suspension. It is only a backstop. */
    return before(end);
}

/* The helper has no payload streams, enrollment handles or owner observers.
 * Do not inherit SIG_IGN, SA_NOCLDWAIT, or a blocked alarm from the shell. */
static int isolate(int fd, uint64_t end) {
    if (setsid() < 0 || ptg_lease_close_except(fd < 0 ? NULL : &fd, fd < 0 ? 0 : 1))
        return -1;
    struct sigaction action;
    memset(&action, 0, sizeof action);
    action.sa_handler = SIG_DFL;
    if (sigemptyset(&action.sa_mask) != 0) return -1;
    for (int sig = 1; sig < NSIG; ++sig) {
        if (sig != SIGKILL && sig != SIGSTOP && sigaction(sig, &action, NULL) != 0)
            return -1;
    }
    if (sigprocmask(SIG_SETMASK, &action.sa_mask, NULL) != 0) return -1;
    return arm_until(end);
}

/* Never initialize directory-services workers in the forking supervisor.
 * The outer lab deadline must also cover stalled kernel or filesystem I/O. */
static int check_unused_ids(const ptg_lease *l, uint64_t end) {
    if (before(end)) return -1;
    pid_t p = fork();
    if (!p) _exit(isolate(-1, end) == 0 && directory_check(l) == 0 ? 0 : 1);
    return p < 0 ? -1 : successful_wait(NULL, &p, end);
}

/* The stub count runs after custody is armed. Either the still-privileged
 * count child or its witness can stall across a shorter publication. */
static int count_check(const ptg_lease *l, uint64_t end, rlim_t expected) {
    if (before(wait_limit(l, end, NULL))) return -1;
    pid_t p = fork();
    if (!p) _exit(isolate(-1, wait_limit(l, end, NULL)) == 0 &&
                  before(wait_limit(l, end, NULL)) == 0 &&
                  (!expected || !ptg_lease_check_launch(l)) &&
                  enter_uid(l, expected + 2) == 0 && witness(l, expected, end) == 0 ? 0 : 1);
    if (p < 0) return -1;
    int result = successful_wait(l, &p, end);
    /* Before dropping privileges this child is invisible to the leased
     * census. A later empty UID cannot discharge a missing exact wait. */
    if (p > 1) l->settlement->missing_count_wait = 1;
    return result;
}

static int gated_child(const ptg_lease *l, pid_t child, struct kinfo_proc *p) {
    if (child <= 1 || one_process(child, p) != 1 || leaving(p) || p->kp_proc.p_stat == SSTOP ||
        p->kp_eproc.e_ppid != getpid() || !ids_match(l, p)) return fail(EPERM);
    siginfo_t info;
    memset(&info, 0, sizeof info);
    if (waitid(P_PID, (id_t)child, &info, WEXITED | WNOHANG | WNOWAIT) != 0)
        return -1;
    return info.si_pid == 0 ? 0 : fail(ECHILD);
}

/* Prove that this target allows the exact cross-process operation before
 * launching any workload. The controlled sibling self-retires on EOF or
 * alarm. Even a successful signal call needs a matching terminal wait. */
static int check_signal_path(const ptg_lease *l, uint64_t end) {
    int pair[2];
    pid_t target = fork_with_channel(l, pair, end);
    if (target < 0) return -1;
    if (!target) {
        if (isolate(pair[1], end) || enter_uid(l, PTG_MAC_LIMIT) ||
            send_byte(pair[1], 'R')) _exit(1);
        (void)receive_command(pair[1], end);
        _exit(1);
    }
    close(pair[1]);
    struct kinfo_proc identity;
    /* Preserve the first observed failure across shutdown, the required
     * target wait and descriptor close. A failed probe is not necessarily
     * a permission error. */
    int ready = target > 1 ? receive_command(pair[0], end) : fail(EINVAL);
    int error = 0;
    if (ready != 'R') error = ready < 0 ? errno : EPROTO;
    else if (gated_child(l, target, &identity) || before(end)) error = errno;
    else {
        pid_t sender = fork();
        if (!sender) _exit(isolate(-1, end) == 0 &&
                           enter_uid(l, PTG_MAC_LIMIT + 2) == 0 &&
                           stop_one(l, &identity, end) == SIGNAL_ACCEPTED ? 0 : 1);
        if (sender < 0) error = errno;
        else if (successful_wait(NULL, &sender, end)) error = errno;
    }
    if (error) (void)shutdown(pair[0], SHUT_WR);
    int status = 0;
    if (exact_wait(NULL, &target, &status, end)) {
        if (!error) error = errno;
    } else if (!error && (!WIFSIGNALED(status) || WTERMSIG(status) != SIGKILL)) {
        error = EPROTO;
    }
    close(pair[0]);
    return error ? fail(error) : 0;
}

/* The supervisor still owns the only GO writer. It must recheck the
 * custodian, owner and deadline after this test and before release. */
int ptg_lease_confirm_stub(const ptg_lease *l, pid_t child, uint64_t end) {
    struct kinfo_proc a, b;
    if (ptg_lease_watch_fd(l) < 0 || getuid() || geteuid()) return fail(EINVAL);
    /* A periodic health check can miss a reserve lost during the count
     * probe. Require a fresh check from the other holder before GO. */
    if (gated_child(l, child, &a) || count_check(l, end, 1) ||
        ptg_lease_healthy(l) || before(end)) return fail(EIO);
    if (a.kp_proc.p_starttime.tv_sec <= 0 ||
        atomic_load_explicit(&l->settlement->primary_pid, memory_order_acquire))
        return fail(ESTALE);
    l->settlement->primary_born = a.kp_proc.p_starttime;
    atomic_store_explicit(&l->settlement->primary_pid, child, memory_order_release);
    if (send_byte(l->trigger, 'Q') ||
        receive_watched(l->trigger, end, l, &l->backup, 0, l->custodian, -1) != 'A' ||
        gated_child(l, child, &b) || confirm_verifiers(l)) return fail(EIO);
    if (a.kp_proc.p_starttime.tv_sec != b.kp_proc.p_starttime.tv_sec ||
        a.kp_proc.p_starttime.tv_usec != b.kp_proc.p_starttime.tv_usec)
        return fail(ESTALE);
    if (before(end) || claim_current(l)) return -1;
    return before(end);
}

static void empty_bank(ptg_reserves *r) {
    memset(r, 0, sizeof *r);
    for (int i = 0; i <= PTG_MAC_LIMIT; ++i) r->gate[i] = -1;
}

/* A rescue can be the only sweep left. Use spare time for fresh passes
 * after transient pressure, leaving up to 250 ms for the holder to reap.
 * Never shorten the previous 1.5 s allowance or extend either cutoff. */
static uint64_t sweep_end(uint64_t start, uint64_t hard_end, int rescue) {
    if (start >= hard_end) return 0;
    uint64_t budget = hard_end - start;
    if (budget > CLEANUP_NS) budget = CLEANUP_NS;
    if (rescue && budget > 1500 * NS_PER_MS) {
        uint64_t spare = budget - 1500 * NS_PER_MS;
        budget -= spare < 250 * NS_PER_MS ? spare : 250 * NS_PER_MS;
    }
    return start + budget;
}

/* The verifier occupies the final slot and never changes identity until
 * instructed. Merely losing the holder cannot authorize a new sweep. */
static int parked(const ptg_lease *l, int fd, int verifier, int slot, uint64_t hard_end) {
    if (isolate(fd, hard_end) != 0 || (verifier && register_verifier(l, slot)) ||
        send_byte(fd, 'R') != 0) return -1;
    int cmd = receive_watched(fd, hard_end, l, NULL, 0, 0, -1);
    if (close(fd) != 0) return -1;
    if (cmd != 'D' && !(verifier && cmd == 'E')) return cmd == 'C' ? 0 : -1;
    uint64_t stop = cutoff(l);
    if (stop < hard_end) hard_end = stop;
    uint64_t end = sweep_end(now_ns(), hard_end, cmd == 'E');
    if (!end) return fail(ETIMEDOUT);
    if (arm_until(end) || before(wait_limit(l, end, NULL))) return -1;
    if (!verifier) return enter_uid(l, PTG_MAC_LIMIT);
    return verify_drained(l, end, cmd == 'E');
}

static int stage(ptg_reserves *r, const ptg_lease *l, int slot, uint64_t deadline,
                 pid_t supervisor) {
    for (int i = 0; i <= PTG_MAC_LIMIT; ++i) {
        int pair[2];
        pid_t p = fork_with_channel(l, pair, deadline);
        if (p < 0) return -1;
        if (!p) _exit(parked(l, pair[1], i == PTG_MAC_LIMIT, slot, deadline + CLEANUP_NS) == 0 ? 0 : 1);
        close(pair[1]);
        r->gate[i] = pair[0];
        r->child[i] = p;
        if (receive_watched(pair[0], deadline, l, NULL, supervisor, p, -1) != 'R')
            return fail(EIO);
    }
    return 0;
}

static int dispatch_slot(ptg_reserves *r, int i, char command) {
    int fd = r->gate[i];
    if (fd < 0) return fail(EBADF);
    r->gate[i] = -1;
    int rc = send_byte(fd, command);
    if (close(fd)) return -1;
    return rc;
}

static int retire(const ptg_lease *l, ptg_reserves *r, uint64_t end) {
    int bad = 0;
    for (int i = 0; i <= PTG_MAC_LIMIT; ++i)
        if (r->gate[i] >= 0 && dispatch_slot(r, i, 'C')) bad = 1;
    for (int i = 0; i <= PTG_MAC_LIMIT; ++i)
        if (r->child[i] > 1 && successful_wait(l, &r->child[i], end)) bad = 1;
    return bad ? fail(EIO) : 0;
}

/* A prelaunch cancellation records retirement only. Even an unexpected
 * command, missing clock or late observation must retire every gate. */
static int cancel_custody(const ptg_lease *l, ptg_reserves *r, uint64_t end, int cmd, int armed) {
    const int retired = retire(l, r, end);
    return cmd == 'C' && armed && !retired && !within_settlement(l, &end)
        ? CUSTODY_CANCELLED : -1;
}

/* Retain the exact children before and after the fork witness. There is
 * no asynchronous reaper in the single-threaded holder. */
static int retained(const ptg_lease *l, pid_t pid, uint64_t end, const uint64_t *split) {
    if (pid <= 1) return fail(ECHILD);
    while (before(wait_limit(l, end, split)) == 0) {
        siginfo_t info;
        memset(&info, 0, sizeof info);
        if (waitid(P_PID, (id_t)pid, &info, WEXITED | WNOWAIT | WNOHANG) == 0) {
            if (info.si_pid) {
                if (info.si_pid != pid || info.si_code != CLD_EXITED ||
                    info.si_status != 0) return fail(ECHILD);
                return before(wait_limit(l, end, split));
            }
        } else if (errno != EINTR) {
            return -1;
        }
        if (pause_briefly(l, end, split)) return -1;
    }
    return -1;
}

static int activate(const ptg_lease *l, ptg_reserves *r, uint64_t end,
                    pid_t *primary, int *status, int control) {
    int bad = 0;
    uint64_t start = now_ns();
    uint64_t fence = start < end ? end : 0;
    if (!fence) bad = 1;
    if (start < end && end - start > 250 * NS_PER_MS) fence = start + 250 * NS_PER_MS;
    for (int i = 0; i < PTG_MAC_LIMIT; ++i) {
        if (!fence || before(wait_limit(l, end, NULL))) goto cancel;
        if (dispatch_slot(r, i, 'D')) bad = 1;
    }
    for (int i = 0; i < PTG_MAC_LIMIT; ++i)
        if (retained(l, r->child[i], fence, primary ? &start : NULL)) bad = 1;
    /* The backup reserves time for a sweep even after a late wake.
     * The supervisor's backup and every broken fence are rescue-only. */
    if (before(wait_limit(l, end, NULL))) goto cancel;
    if (dispatch_slot(r, PTG_MAC_LIMIT, (bad || primary) ? 'E' : 'D')) bad = 1;
    if (primary && *primary && exact_wait(l, primary, status, end)) bad = 1;
    if (successful_wait(l, &r->child[PTG_MAC_LIMIT], end)) bad = 1;
    for (int i = 0; i < PTG_MAC_LIMIT; ++i)
        if (retained(l, r->child[i], end, NULL)) bad = 1;
    if (bad && control >= 0) {
        /* Do not reopen admission merely to announce a failed verifier.
         * Hold whatever charges remain until the supervisor finishes its
         * rescue, disconnects or the hard settlement cutoff expires. */
        (void)send_byte(control, '!');
        while (before(wait_limit(l, end, NULL)) == 0) {
            int cmd = receive_watched(control, end, l, NULL, 0, 0, -1);
            if (cmd < 0 || cmd == 'X') break;
        }
    }
    if (retire(l, r, end)) bad = 1;
    return bad ? fail(EIO) : 0;
cancel:
    /* Send cancellation to every gate still held. Exact child custody
     * and the original error remain mandatory even for partial dispatch. */
    (void)retire(l, r, end);
    return fail(EIO);
}

static uint64_t drain_end(uint64_t deadline, uint64_t start) {
    /* A failed clock read cannot grant the entire remaining run budget.
     * Retry only to bound cleanup. A second failure permits no waiting. */
    if (start == UINT64_MAX) start = now_ns();
    if (start == UINT64_MAX) return 0;
    return (start < deadline ? start : deadline) + CLEANUP_NS;
}

/* Install a private observation before acknowledging Q. The supervisor
 * owns the unreaped child and checks it again after A. No gate, enrollment
 * or payload descriptor is transferred. No lookup follows a running exec. */
static int watch_scope(const ptg_lease *l, int queue, int fd, pid_t supervisor, uint64_t deadline) {
    pid_t pid = atomic_load_explicit(&l->settlement->primary_pid, memory_order_acquire);
    if (pid <= 1 || queue < 0) return fail(EINVAL);
    struct kevent change;
    EV_SET(&change, (uintptr_t)pid, EVFILT_PROC, EV_ADD | EV_CLEAR, NOTE_EXIT, 0, NULL);
    if (kevent(queue, &change, 1, NULL, 0, NULL)) return -1;
    struct kinfo_proc p;
    if (one_process(pid, &p) != 1 || !ids_match(l, &p) || leaving(&p) ||
        p.kp_proc.p_stat == SSTOP || p.kp_eproc.e_ppid != supervisor ||
        p.kp_proc.p_starttime.tv_sec != l->settlement->primary_born.tv_sec ||
        p.kp_proc.p_starttime.tv_usec != l->settlement->primary_born.tv_usec)
        return fail(ESTALE);
    if (ptg_arm_custody_owners(l, queue, supervisor, pid, deadline)) return -1;
    /* Level-triggered so an interrupted receive cannot consume readiness. */
    EV_SET(&change, (uintptr_t)fd, EVFILT_READ, EV_ADD, 0, 0, NULL);
    return kevent(queue, &change, 1, NULL, 0, NULL);
}

/* Neither a seal nor NOTE_EXIT stands in for D. Require the real
 * command from the original live supervisor after a successful sweep.
 * No bank argument here: a seal cannot wake this second read. */
static int confirm_wake(const ptg_lease *l, int fd, pid_t supervisor, uint64_t end, int rc) {
    return rc == 0 && receive_watched(fd, end, l, NULL, supervisor, 0, -1) == 'D' &&
        getppid() == supervisor && !root_live(supervisor, 0) && !within_settlement(l, &end);
}

/* An in-time peer wake still requires confirm_wake. An independently
 * confirmed expiry can initiate a drain even when the final read consumed
 * D at the boundary. Requiring a second byte then would lose the receipt. */
static int drain_authorized(int cmd, uint64_t observed, uint64_t deadline) {
    return observed != UINT64_MAX &&
        (cmd == 'D' || (cmd == CUSTODY_EXPIRED && observed >= deadline));
}

/* The independent custodian remains root, performs no signaling, and
 * never owns a payload descriptor. EOF from the supervisor or loss of the
 * wall-clock budget triggers the same action as an explicit request. */
static int custody(const ptg_lease *l, int fd, uint64_t deadline, pid_t supervisor) {
    ptg_reserves r;
    empty_bank(&r);
    if (isolate(fd, deadline + CLEANUP_NS) || getppid() != supervisor ||
        stage(&r, l, 0, deadline, supervisor) || getppid() != supervisor ||
        root_live(supervisor, 0) || bank_ready(&r) || send_byte(fd, 'R')) {
        (void)retire(l, &r, drain_end(deadline, now_ns()));
        return -1;
    }
    int cmd = receive_watched(fd, deadline, l, &r, supervisor, 0, -1);
    int queue = -1;
    if (cmd == 'Q') {
        queue = kqueue();
        if (watch_scope(l, queue, fd, supervisor, deadline) || getppid() != supervisor ||
            root_live(supervisor, 0) || bank_ready(&r) ||
            before(deadline) || send_byte(fd, 'A')) {
            cmd = fail(EIO);
        } else {
            cmd = receive_watched(fd, deadline, l, &r, supervisor, 0, queue);
        }
    }
    /* Revoke even if the clock or the trouble notification fails. A
     * previous A cannot authorize GO after a cleanup decision. */
    uint64_t now = now_ns();
    if (now == UINT64_MAX) (void)publish_stop(l, SEALED_FOR_DRAIN, UINT64_MAX);
    uint64_t end = drain_end(deadline, now);
    if (end) end = publish_stop(l, SEALED_FOR_DRAIN, end);
    if (queue >= 0 && close(queue)) cmd = -1;
    int authorized = drain_authorized(cmd, now, deadline);
    int pending = now != UINT64_MAX && cmd == CUSTODY_WAKE;
    const int armed = arm_until(end) == 0;
    if (!armed) {
        authorized = 0;
        pending = 0;
    }
    /* An explicit D still requires the normal sweep and witness. A
     * lost startup cancellation or parent, with no possible stub, does
     * not authorize UID transfers. Never issue a drain receipt here. */
    if (cmd != 'D' && sealed_without_stub(l)) {
        return cancel_custody(l, &r, end, cmd, armed);
    }
    /* D can arrive at the timer boundary. If the control poll observed
     * expiry, a second clock read must independently establish it.
     * EOF still drives the full sweep but cannot certify the result. */
    if (!authorized && !pending) (void)send_byte(fd, '!');
    int rc = activate(l, &r, end, NULL, NULL, fd);
    if (pending) authorized = confirm_wake(l, fd, supervisor, end, rc);
    return authorized ? rc : -1;
}

static int spawn_custodian(ptg_lease *l, uint64_t deadline) {
    int pair[2];
    pid_t supervisor = getpid();
    pid_t p = fork_with_channel(l, pair, deadline);
    if (p < 0) return -1;
    if (!p) {
        int result = custody(l, pair[1], deadline, supervisor);
        _exit(result == CUSTODY_CANCELLED ? CUSTODY_CANCELLED : result == 0 ? 0 : 1);
    }
    close(pair[1]);
    l->trigger = pair[0];
    l->custodian = p;
    if (receive_watched(l->trigger, deadline, l, NULL, 0, p, -1) != 'R') return fail(EIO);
    return 0;
}

int ptg_lease_watch_fd(const ptg_lease *l) {
    if (!l || !l->claimed || l->trigger < 3 || l->custodian <= 1) return fail(EINVAL);
    return l->trigger;
}

void ptg_lease_close(ptg_lease *l) {
    if (!l) return;
    if (l->trigger >= 0) close(l->trigger);
    for (int i = 0; i <= PTG_MAC_LIMIT; ++i) {
        if (l->backup.gate[i] >= 0) close(l->backup.gate[i]);
    }
    l->diagnostic.custodian_pending = l->custodian > 1;
    if (l->settlement) {
        l->diagnostic.missing_count_wait = l->settlement->missing_count_wait != 0;
        munmap(l->settlement, sizeof *l->settlement);
    }
    l->settlement = NULL;
    if (l->verifiers) munmap(l->verifiers, VERIFIER_BYTES);
    l->verifiers = NULL;
    if (l->claimfd >= 0) close(l->claimfd);
    if (l->lockfd >= 0) close(l->lockfd);
    if (l->dirfd >= 0) close(l->dirfd);
    l->dirfd = l->lockfd = l->claimfd = l->trigger = -1;
    empty_bank(&l->backup);
}

static void rollback_helpers(ptg_lease *l, uint64_t until) {
    if (l->trigger >= 0 && send_byte(l->trigger, 'C')) l->diagnostic.rollback_failed = 1;
    if (retire(l, &l->backup, until)) l->diagnostic.rollback_failed = 1;
    if (l->custodian > 1 && expected_wait(l, &l->custodian, until, CUSTODY_CANCELLED))
        l->diagnostic.rollback_failed = 1;
}

int ptg_lease_open(ptg_lease *l, uint64_t end, const struct ptg_mac_owner *owners, size_t count) {
    if (!l || !owners || !count || count > PTG_MAC_MAX_OWNERS) return fail(EINVAL);
    memset(l, 0, sizeof *l);
    l->owners = owners;
    l->owner_count = count;
    l->dirfd = l->lockfd = l->claimfd = l->trigger = -1;
    empty_bank(&l->backup);
    struct sigaction sa;
    if (getuid() || geteuid() || getgid() || getegid() ||
        sigaction(SIGCHLD, NULL, &sa) || sa.sa_handler != SIG_DFL ||
        (sa.sa_flags & SA_NOCLDWAIT)) return fail(EPERM);
    for (int i = 0; i < 3; ++i) if (fcntl(i, F_GETFD) < 0) return -1;
    uint64_t start = now_ns();
    if (end <= start || end > UINT64_MAX - CLEANUP_NS ||
        end - start > UINT64_C(86400) * 1000000000) return fail(EINVAL);

    void *map = mmap(NULL, VERIFIER_BYTES, PROT_READ | PROT_WRITE, MAP_ANON | MAP_SHARED, -1, 0);
    if (map == MAP_FAILED) return -1;
    l->verifiers = map;
    map = mmap(NULL, sizeof *l->settlement, PROT_READ | PROT_WRITE, MAP_ANON | MAP_SHARED, -1, 0);
    if (map == MAP_FAILED) {
        int err = errno;
        ptg_lease_close(l);
        return fail(err);
    }
    l->settlement = map;
    l->settlement->origin = start;
    atomic_init(&l->settlement->decision, (end + CLEANUP_NS - start) << 3);
    atomic_init(&l->settlement->primary_pid, 0);
    l->settlement->stale_binding = 0;
    l->settlement->missing_count_wait = 0;
    for (int i = 0; i < 2; ++i) atomic_init(&l->verifiers[i].ready, 0);

    /* Verify exclusive identity before any helper can sweep. Only a gated
     * payload may be created after this function successfully returns. */
    /* The directory probe is itself a privileged child. Cover even
     * a stop between fork and isolate with the persistent claim. No UID
     * transfer may occur before its successful exact wait. */
    if (read_enrollment(l) || descriptor_capacity() || enrollment_current(l) || before(end))
        ptg_mac_failure(l, "enrollment");
    else if (take_claim(l)) ptg_mac_failure(l, "claim");
    else if (check_unused_ids(l, end)) ptg_mac_failure(l, "directory");
    else if (initial_census(l, end)) ptg_mac_failure(l, "initial-census");
    else if (claim_current(l)) ptg_mac_failure(l, "claim-readback");
    else if (count_check(l, end, 0)) ptg_mac_failure(l, "initial-count");
    else if (check_signal_path(l, end)) ptg_mac_failure(l, "signal-check");
    else if (spawn_custodian(l, end)) ptg_mac_failure(l, "custodian");
    else if (stage(&l->backup, l, 1, end, 0)) ptg_mac_failure(l, "reserves");
    else if (confirm_verifiers(l) || before(end)) ptg_mac_failure(l, "verifiers");
    else return 0;

    int err = errno;
    uint64_t until = drain_end(end, now_ns());
    /* Startup rollback precedes any launch. Narrow the wait only.
     * Waking a parked custodian here could start a sweep instead of C. */
    if (until) until = publish_stop(l, 0, until);
    rollback_helpers(l, until);
    ptg_lease_close(l);
    return fail(err ? err : EIO);
}

/* Wait for the two exact children concurrently. The custodian cannot
 * witness emptiness until the supervisor has reaped the original child. */
static int await_drain(ptg_lease *l, uint64_t start, uint64_t end,
                       pid_t *primary, int *status) {
    while (before(wait_limit(l, end, &start)) == 0) {
        if (*primary > 1) {
            pid_t rc = waitpid(*primary, status, WNOHANG);
            if (rc == *primary && (WIFEXITED(*status) || WIFSIGNALED(*status))) *primary = 0;
            else if (rc < 0 && errno != EINTR) return -1;
        }
        struct pollfd trouble = {l->trigger, POLLIN, 0};
        int events = poll(&trouble, 1, 0);
        if (events > 0 && (trouble.revents & POLLIN)) {
            char b;
            ssize_t n = recv(l->trigger, &b, 1, MSG_DONTWAIT);
            if (n > 0) return fail(EIO);
        }
        int result = 0;
        if (before(wait_limit(l, end, &start))) return -1;
        pid_t rc = waitpid(l->custodian, &result, WNOHANG);
        if (rc == l->custodian && (WIFEXITED(result) || WIFSIGNALED(result))) {
            l->custodian = 0;
            /* The split reserves recovery time while custody is unresolved.
             * Once reaped, only the live hard cutoff governs the receipt. */
            if (before(wait_limit(l, end, NULL))) return -1;
            return WIFEXITED(result) && WEXITSTATUS(result) == 0 ? 0 : fail(ECHILD);
        }
        if (rc < 0 && errno != EINTR) return -1;
        if (pause_briefly(l, end, &start)) return -1;
    }
    return -1;
}

/* Both holders can publish earlier deadlines. After the exact custodian
 * wait, only this supervisor remains and the shared minimum is final.
 * Narrow the release proof and the caller's final clock check together. */
static int release_claim(ptg_lease *l, uint64_t *until_ns) {
    if (l->settlement->missing_count_wait) return fail(ECHILD);
    if (within_settlement(l, until_ns)) return -1;
    uint64_t end = *until_ns;
    /* Only the supervisor can release. Lost supervisor, stale identity,
     * failed hold, missing wait, or an inconclusive witness leaves CLAIM. */
    if (count_check(l, end, 0) || initial_census(l, end) || before(end)) return -1;
    if (claim_current(l)) return -1;
    /* Successful unlink commits the verified release. A subsequent late
     * or failed clock read still prevents reporting a timely result. */
    if (before(end) || unlinkat(l->dirfd, CLAIM, 0) != 0) return -1;
    l->claimed = 0;
    l->diagnostic.claim_unlinked = 1;
    return before(end);
}

int ptg_lease_drain(ptg_lease *l, uint64_t *until_ns, pid_t *primary, int *status) {
    if (!until_ns || !primary || !status || *primary < 0 || *primary == 1 ||
        ptg_lease_watch_fd(l) < 0 || getuid() || geteuid()) return fail(EINVAL);
    int bad = 0;
    uint64_t end = *until_ns;
    if (end) end = publish_stop(l, SEALED_FOR_DRAIN, end);
    else (void)publish_stop(l, SEALED_FOR_DRAIN, UINT64_MAX);
    /* The independent deadline can beat this request. A closed channel
     * still requires its exact custodian wait and a successful witness. */
    if (send_byte(l->trigger, 'D') != 0) {
        if (errno != EPIPE) bad = 1;
        (void)shutdown(l->trigger, SHUT_WR);
    }
    uint64_t start = now_ns();
    if (await_drain(l, start, end, primary, status)) {
        bad = 1;
        /* Even if the holder is stopped, keep half the budget for the
         * already-forked rescue. Both exclude their pinned peer. */
        if (!sealed_without_stub(l) && before(wait_limit(l, end, NULL)) == 0) {
            l->diagnostic.rescue_attempted = 1;
            (void)activate(l, &l->backup, end, primary, status, -1);
        }
        (void)send_byte(l->trigger, 'X');
        if (l->custodian > 1) (void)successful_wait(l, &l->custodian, end);
    }
    if (retire(l, &l->backup, end)) bad = 1;
    if (*primary && exact_wait(l, primary, status, end)) bad = 1;
    if (bad || l->custodian) return fail(EIO);
    const int released = release_claim(l, until_ns);
    if (released) ptg_mac_failure(l, "release");
    return released;
}
