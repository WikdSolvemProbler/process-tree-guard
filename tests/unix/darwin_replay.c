// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

/* Expand PTG_EXTRACT lines with the indicated production ranges before
 * compiling against Darwin headers. Script only the observations. This
 * exercises decisions, not Darwin syscall behavior, delivery or timing. */
#define _DARWIN_C_SOURCE 1
#include "lease.h"
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <libproc.h>
#include <poll.h>
#include <signal.h>
#include <stdatomic.h>
#include <sys/event.h>
#include <sys/proc.h>
#include <sys/proc_info.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/sysctl.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define CHECK(expr) do { if (!(expr)) return __LINE__; } while (0)
#undef errno
static int script_error;
#define errno script_error

// PTG_EXTRACT supervise.c|#define NS UINT64_C|static uint64_t now_ns(
// PTG_EXTRACT lease.c|#define STATE_DIR|/* The two verifiers
// PTG_EXTRACT lease.c|struct ptg_settlement {|static uint64_t now_ns(
static struct ptg_settlement shared;
static uint64_t tick;
static uint64_t now_ns(void) { return tick; }
// PTG_EXTRACT lease.c|static int before(|static void pause_briefly(
// PTG_EXTRACT lease.c|static uint64_t sweep_end(|/* The verifier occupies

/* Script the held objects and named entries independently. */
enum change { ORIGINAL_BINDING, DIR_MOVED, LOCK_REPLACED, UID_CHANGED, GID_CHANGED,
              SHORT_READ, EXTRA_BYTE, OVERSIZED_PREFIX, BAD_MODE, NAME_LINK, NO_NAME, CLAIM_SWAP, BOTH_MOVED };
static enum change mutation;
enum { DIRECTORY_FD = 20, LOCK_FD, CLAIM_FD };

static int held_stat(int fd, struct stat *s) {
    if (fd < DIRECTORY_FD || fd > CLAIM_FD) return fail(EBADF);
    s->st_size = sizeof(PREFIX "00000 00000\n") - 1 + (mutation == OVERSIZED_PREFIX);
    s->st_dev = 7;
    s->st_ino = (ino_t)(fd + (fd == CLAIM_FD && mutation == BOTH_MOVED));
    s->st_mode = fd == DIRECTORY_FD ? S_IFDIR : S_IFREG;
    return 0;
}
static int named_stat(int parent, const char *name, struct stat *s, int flags) {
    int fd = *name == '/' ? DIRECTORY_FD : *name == 'e' ? LOCK_FD : CLAIM_FD;
    if (flags != AT_SYMLINK_NOFOLLOW || parent != (fd == DIRECTORY_FD ? AT_FDCWD : DIRECTORY_FD))
        return fail(EINVAL);
    if (held_stat(fd, s)) return -1;
    if (fd == DIRECTORY_FD && mutation == DIR_MOVED) ++s->st_dev;
    if (fd == LOCK_FD && mutation == LOCK_REPLACED) ++s->st_ino;
    if (fd == LOCK_FD && mutation == NAME_LINK) s->st_mode = S_IFLNK;
    if (fd == LOCK_FD && mutation == NO_NAME) return fail(ENOENT);
    if (fd == CLAIM_FD && mutation == CLAIM_SWAP) ++s->st_ino;
    return 0;
}
static ssize_t enrollment_bytes(int fd, char *p, size_t n) {
    const char sample_bytes[] = PREFIX "62001 62002\n";
    if (fd != LOCK_FD || n != sizeof sample_bytes) return fail(EINVAL);
    for (size_t i = 0; i < n; ++i) p[i] = sample_bytes[i];
    if (mutation == UID_CHANGED) p[sizeof PREFIX + 3] = '3';
    if (mutation == GID_CHANGED) p[sizeof PREFIX + 9] = '4';
    return (ssize_t)n - 1 - (mutation == SHORT_READ) + (mutation == EXTRA_BYTE);
}
static int compare_bytes(const char *a, const char *b, size_t n) {
    for (size_t i = 0; i < n; ++i) if (a[i] != b[i]) return 1;
    return 0;
}
#define own_fd(fd,dir,p) (held_stat(fd,p) || ((fd) == LOCK_FD && mutation == BAD_MODE))
#define fstatat(d,n,p,t) named_stat(d,n,p,t)
#define pread(fd,p,n,offset) enrollment_bytes(fd,p,n)
#define memcmp(a,b,n) compare_bytes(a,b,n)
// PTG_EXTRACT lease.c|static int private_id(|static int read_enrollment(
#undef memcmp
#undef pread
#undef fstatat
#undef own_fd

static int binding_cases(void) {
    ptg_lease l = {.uid = 62001, .gid = 62002, .dirfd = DIRECTORY_FD, .lockfd = LOCK_FD,
                   .claimfd = CLAIM_FD, .claim_device = 7, .claim_inode = CLAIM_FD, .settlement = &shared};
    for (int i = DIR_MOVED; i <= BOTH_MOVED; ++i) {
        shared.stale_binding = 0;
        mutation = ORIGINAL_BINDING;
        CHECK(!claim_current(&l));
        mutation = (enum change)i;
        CHECK(claim_current(&l) < 0 && errno == ESTALE);
        CHECK(l.uid == 62001 && l.gid == 62002);
        mutation = ORIGINAL_BINDING;
        CHECK(claim_current(&l) < 0 && errno == ESTALE);
    }
    shared.stale_binding = 0;
    return 0;
}

static struct kinfo_proc sample;
static int reads, exhaust;
static size_t returned;
static int census_read(const int *mib, void *out, size_t *size) {
    if (mib[2] != KERN_PROC_ALL) return fail(EINVAL);
    if (out && ++reads <= exhaust) return fail(ENOMEM);
    *size = out ? returned : sizeof sample;
    return 0;
}

static int entries, sparse;
static rlim_t soft_limit;
static int limit_read(int resource, struct rlimit *r) {
    if (resource != RLIMIT_NOFILE) return fail(EINVAL);
    r->rlim_cur = soft_limit;
    return 0;
}
static int fd_read(struct proc_fdinfo *list, size_t bytes) {
    if (entries < 0) return (int)sizeof *list - 1;
    if ((size_t)entries > bytes / sizeof *list) return fail(EOVERFLOW);
    for (int i = 0; i < entries; ++i) list[i].proc_fd = i;
    if (sparse && entries) list[entries - 1].proc_fd = sparse;
    return entries * (int)sizeof *list;
}
#define malloc(n) ((n) == sizeof sample ? &sample : NULL)
#define free(p) ((void)(p))
#define sysctl(m,n,out,s,v,k) census_read(m,out,s)
#define getrlimit(r,p) limit_read(r,p)
#define proc_pidinfo(pid,f,arg,b,s) fd_read(b,s)
// PTG_EXTRACT lease.c|static int initial_census(|static int take_claim(
#undef proc_pidinfo
#undef getrlimit
#undef sysctl
#undef free
#undef malloc

static int pressure(const ptg_lease *l) {
    tick = 0;
    returned = sizeof sample;
    reads = 0;
    exhaust = 3;
    CHECK(initial_census(l, 100) < 0 && errno == ENOMEM && reads == 3);
    reads = 0;
    exhaust = 2;
    CHECK(!initial_census(l, 100) && reads == 3);
    const size_t broken[] = {0, sizeof sample - 1, sizeof sample + 1};
    for (size_t i = 0; i < sizeof broken / sizeof *broken; ++i) {
        returned = broken[i];
        CHECK(initial_census(l, 100) < 0 && errno == EPROTO);
    }
    returned = sizeof sample;
    sample.kp_eproc.e_ucred.cr_ngroups = -1;
    CHECK(initial_census(l, 100) < 0 && errno == EPROTO);
    sample.kp_eproc.e_ucred.cr_ngroups = 0;
    sample.kp_eproc.e_pcred.p_svuid = l->uid;
    CHECK(initial_census(l, 100) < 0 && errno == EBUSY);
    sample.kp_eproc.e_pcred.p_svuid = 0;

    /* Stdio, observer queue, directory and enrollment are already open. */
    entries = 6;
    soft_limit = 12;
    CHECK(descriptor_capacity() < 0 && errno == EMFILE);
    soft_limit = 18;
    CHECK(descriptor_capacity() < 0 && errno == EMFILE);
    soft_limit = 19;
    CHECK(!descriptor_capacity());
    ++entries;
    CHECK(descriptor_capacity() < 0 && errno == EMFILE);
    sparse = 2048;
    CHECK(!descriptor_capacity());
    sparse = -1;
    CHECK(descriptor_capacity() < 0 && errno == EPROTO);
    sparse = 0;
    soft_limit = 4096;
    entries = FD_CAP - 13;
    CHECK(!descriptor_capacity());
    entries = FD_CAP - 12;
    CHECK(descriptor_capacity() < 0 && errno == EOVERFLOW);
    entries = FD_CAP;
    CHECK(descriptor_capacity() < 0 && errno == EOVERFLOW);
    entries = -1;
    CHECK(descriptor_capacity() < 0 && errno == EOVERFLOW);
    return 0;
}

// PTG_EXTRACT lease.c|enum { RESAMPLE =|/* Return zero only for a retired candidate.
enum pass_mode { COMPLETE, PERMANENT, TRANSIENT, CHURN, RESCUE,
                 BEFORE_SWEEP, DURING_SWEEP, DURING_PROBE, TIGHTER };
static uint64_t probe_end;
static int passes, witnesses;
static enum pass_mode scenario;
static int enter_uid(const ptg_lease *l, int n) {
    return l && n == PTG_MAC_LIMIT + 2 ? 0 : -1;
}
static int sweep(const ptg_lease *l, uint64_t end) {
    ++passes;
    if (!l || tick >= end) return -1;
    if (scenario == DURING_SWEEP) shorten(l, tick);
    if (scenario == TIGHTER) shorten(l, tick + 1);
    if (scenario == PERMANENT && passes == 1) return -1;
    if (scenario == CHURN || (scenario == TRANSIENT && passes == 1)) return RESAMPLE;
    return 0;
}
static int witness(int n, uint64_t end) {
    ++witnesses;
    probe_end = end;
    if (scenario == DURING_PROBE) atomic_store(&shared.cutoff, tick);
    return n == PTG_MAC_LIMIT && tick < end ? 0 : -1;
}
static void pause_briefly(void) { ++tick; }
// PTG_EXTRACT lease.c|static int within_settlement(|/* Backstop blocking operations

static int verifier_cases(const ptg_lease *l) {
    CHECK(!sweep_end(100, 100, 1));
    CHECK(!sweep_end(UINT64_MAX, 100, 0));
    CHECK(sweep_end(7, 7 + 1000 * NS_PER_MS, 1) == 7 + 1000 * NS_PER_MS);
    CHECK(sweep_end(7, 7 + 1600 * NS_PER_MS, 1) == 7 + 1500 * NS_PER_MS);
    CHECK(sweep_end(7, 7 + 5000 * NS_PER_MS, 1) == 7 + 4750 * NS_PER_MS);
    CHECK(sweep_end(7, UINT64_MAX, 0) == 7 + CLEANUP_NS);
    CHECK(sweep_end(UINT64_MAX - 1, UINT64_MAX, 1) == UINT64_MAX);
    atomic_store(&shared.cutoff, 3);
    for (int i = COMPLETE; i <= RESCUE; ++i) {
        scenario = (enum pass_mode)i;
        passes = witnesses = 0;
        tick = 0;
        int rc = verify_drained(l, 10, scenario == RESCUE);
        CHECK((rc == 0) == (scenario == COMPLETE || scenario == TRANSIENT));
        if (scenario == TRANSIENT) CHECK(passes == 2 && witnesses == 1);
        if (scenario == PERMANENT) CHECK(passes == 1 && witnesses == 1);
        if (scenario == RESCUE || scenario == CHURN) CHECK(passes == 3 && !witnesses);
    }
    for (int i = BEFORE_SWEEP; i <= TIGHTER; ++i) {
        scenario = (enum pass_mode)i;
        passes = witnesses = 0;
        tick = 1;
        atomic_store(&shared.cutoff, scenario == BEFORE_SWEEP ? tick : 3);
        int rc = verify_drained(l, 10, 0);
        CHECK((rc == 0) == (scenario == TIGHTER));
        CHECK(passes == (scenario != BEFORE_SWEEP));
        CHECK(witnesses == (scenario == DURING_PROBE || scenario == TIGHTER));
        if (scenario == TIGHTER) CHECK(probe_end == tick + 1);
    }
    return 0;
}

enum { PRIMARY = 7, OWNER = 11, SUPERVISOR = 21, CUSTODIAN = 24, GATE = 5 };
enum fault { NONE, REPARENTED, REUSED, EXITING, EDGE, QUEUED, LATE, REFUSED };
static enum fault fault;
static int registrations;
static pid_t parent_id;
static int process_info(pid_t pid, struct proc_bsdinfo *p) {
    if (pid != SUPERVISOR && pid != OWNER && pid != 1) return 0;
    *p = (struct proc_bsdinfo){.pbi_pid = (uint32_t)pid, .pbi_start_tvsec = 21};
    if (pid == SUPERVISOR) p->pbi_ppid = fault == REPARENTED ? 13 : OWNER;
    if (pid == OWNER) {
        p->pbi_ppid = fault == EDGE ? 12 : 1;
        p->pbi_start_tvsec = fault == REUSED ? 41 : 42;
        if (fault == EXITING) p->pbi_flags = PROC_FLAG_INEXIT;
    }
    return sizeof *p;
}
static int subscribe(const struct kevent *change) {
    if (!change) return fault == QUEUED;
    if (change->flags != (EV_ADD | EV_CLEAR) ||
        change->filter != EVFILT_PROC || change->fflags != NOTE_EXIT ||
        (change->ident != OWNER && change->ident != 1) || fault == REFUSED) return -1;
    ++registrations;
    return 0;
}
#define getpid() CUSTODIAN
#define getppid() parent_id
#define proc_pidinfo(pid,f,arg,b,s) process_info(pid,b)
#define kevent(k,c,n,e,m,t) ((void)(k), (void)(e), (void)(t), subscribe(c))
// PTG_EXTRACT supervise.c|static int identity(|/* Only this trusted stub
#undef proc_pidinfo
#undef kevent

static int owner_cases(struct run *r) {
    tick = 0;
    fault = NONE;
    parent_id = OWNER;
    registrations = 0;
    CHECK(!arm(r, 1) && r->count == 2 && registrations == 2);
    r->lease.owners = r->owners;
    r->lease.owner_count = r->count;
    parent_id = SUPERVISOR;
    for (int i = NONE; i <= REFUSED; ++i) {
        fault = (enum fault)i;
        registrations = 0;
        tick = fault == LATE ? 300 : 0;
        int rc = ptg_arm_custody_owners(&r->lease, 9, SUPERVISOR, PRIMARY, 300);
        CHECK((rc == 0) == (fault == NONE));
        if (!rc) CHECK(registrations == 2);
    }
    /* The same outside-scope edge change must be immaterial in Manual. */
    fault = EDGE;
    registrations = 0;
    r->lease.owner_count = 1;
    CHECK(!ptg_arm_custody_owners(&r->lease, 9, SUPERVISOR, PRIMARY, 300));
    CHECK(registrations == 1);
    r->lease.owner_count = r->count;
    fault = NONE;
    return 0;
}

enum batch { SEALED, INTERRUPTED, UNKNOWN_PID, BAD_EVENT, WRONG_NOTE,
             DRAIN_BYTE, PEER_EOF, ORIGINAL, OWNER_ONLY, OWNER_LAST, OWNER_FIRST, BAD_TAIL };
static enum batch batch;
static int attempts, samples, message;
static int next_batch(struct kevent *events, int slots) {
    if (++samples > 1 || slots != 3) return fail(EINVAL);
    events[0] = (struct kevent){.filter = EVFILT_PROC, .ident = PRIMARY, .fflags = NOTE_EXIT};
    if (batch == UNKNOWN_PID) events[0].ident = 8;
    if (batch == BAD_EVENT) events[0].flags = EV_ERROR;
    if (batch == WRONG_NOTE) events[0].fflags = NOTE_EXEC;
    if (batch == OWNER_ONLY) events[0].ident = OWNER;
    if (batch == OWNER_LAST || batch == OWNER_FIRST || batch == BAD_TAIL) {
        events[1] = events[0];
        events[batch == OWNER_LAST ? 1 : 0].ident = OWNER;
        if (batch == BAD_TAIL) events[1].flags = EV_ERROR;
        return 2;
    }
    return 1;
}
static int control_poll(struct pollfd *p, int ms) {
    if (++attempts > 3) return fail(EIO);
    if (attempts == 1 && batch == INTERRUPTED) return fail(EINTR);
    if (!message) {
        tick += (uint64_t)ms * NS_PER_MS;
        return 0;
    }
    p->revents = POLLIN;
    return 1;
}
static int reparent_on_read;
static ssize_t control_read(unsigned char *b) {
    if (reparent_on_read) parent_id = 1;
    if (message < 0) return 0;
    *b = (unsigned char)message;
    return 1;
}
#define root_live(p,q) ((void)(p), (void)(q), 0)
#define bank_ready(b) ((void)(b), 0)
#define poll(p,n,t) control_poll(p,t)
#define recv(fd,b,n,f) control_read(b)
#define kevent(k,c,n,e,m,t) ((void)(t), next_batch(e,m))
// PTG_EXTRACT lease.c|enum { CUSTODY_WAKE =|static int receive_command(
// PTG_EXTRACT lease.c|static int confirm_wake(|/* The independent custodian remains root
#undef kevent
#undef recv
#undef poll
#undef root_live
#undef bank_ready
#undef getpid
#undef getppid

enum expiry { FIRST_EXIT, LATE_KILL, ONLY_EXEC, FINAL_EXIT, NO_EXEC, REFUSAL,
              LATE_STATUS, LOST_OWNER, QUEUE_ERROR, DIRTY_GATE, CUSTODY_EXIT,
              UNREGISTERED_PID, MIXED_OWNER };
static enum expiry step;
static int polls;
static int supervisor_event(struct kevent *e, const struct timespec *wait) {
    if (++polls == 1) {
        *e = (struct kevent){.ident = GATE, .filter = EVFILT_READ};
        return 1;
    }
    *e = (struct kevent){.ident = PRIMARY, .filter = EVFILT_PROC, .fflags = NOTE_EXIT};
    ptg_lease l = {.settlement = &shared};
    if (polls == 2) {
        tick = 100;
        if (step == CUSTODY_EXIT) seal_once(&l, SEALED_AFTER_EXIT);
        if (step == LATE_KILL || step == REFUSAL || step == LATE_STATUS ||
            step == CUSTODY_EXIT) seal_launch(&l);
        if (step != REFUSAL && step != NO_EXEC) e->fflags |= NOTE_EXEC;
        if (step == ONLY_EXEC || step == FINAL_EXIT) e->fflags = NOTE_EXEC;
        return 1;
    }
    if (polls != 3 || wait->tv_sec || wait->tv_nsec) return -1;
    if (step == FIRST_EXIT) seal_launch(&l);
    if (step == UNREGISTERED_PID) {
        e->ident = CUSTODIAN;
        return 1;
    }
    if (step == MIXED_OWNER) {
        e->ident = OWNER;
        e->fflags |= NOTE_EXEC;
        return 1;
    }
    if (step == LOST_OWNER) e->ident = OWNER;
    if (step == QUEUE_ERROR) e->flags = EV_ERROR;
    return step == FINAL_EXIT || step == LOST_OWNER || step == QUEUE_ERROR;
}
static ssize_t gate_read(int gate, int *out) {
    if (gate != GATE) return fail(EINVAL);
    if (step != REFUSAL && step != DIRTY_GATE) return 0;
    *out = ENOENT;
    return sizeof *out;
}
static int authorize(struct run *r, int gate) {
    return gate == GATE ? ptg_lease_check_launch(&r->lease) : -1;
}
int ptg_lease_healthy(const ptg_lease *l) { return l ? 0 : -1; }
#define kevent(k,c,n,e,m,t) supervisor_event(e,t)
#define recv(g,b,n,f) gate_read(g,b)
// PTG_EXTRACT supervise.c|static int terminal(|static int launch(
#undef recv
#undef kevent

static int custody_cases(struct run *r) {
    const ptg_lease *l = &r->lease;
    ptg_reserves bank = {0};
    parent_id = SUPERVISOR;
    atomic_store(&shared.primary_pid, PRIMARY);
    atomic_store(&shared.cutoff, 500);
    for (int i = SEALED; i <= BAD_TAIL; ++i) {
        batch = (enum batch)i;
        attempts = samples = 0;
        tick = 0;
        message = batch == DRAIN_BYTE ? 'D' : batch == PEER_EOF ? -1 : 0;
        atomic_store(&shared.sealed, 0);
        if (batch == SEALED) seal_launch(l);
        int rc = receive_watched(3, 300, l, &bank, SUPERVISOR, 0, 9);
        if (batch == BAD_EVENT || batch == UNKNOWN_PID || batch == WRONG_NOTE ||
            batch == BAD_TAIL) {
            CHECK(rc < 0 && errno == EPROTO && !ptg_lease_check_launch(l));
            continue;
        }
        const int read_errno = errno;
        CHECK(ptg_lease_check_launch(l) < 0);
        if (batch == DRAIN_BYTE) CHECK(rc == 'D');
        else if (batch == PEER_EOF) CHECK(rc < 0 && read_errno == ENODATA);
        else CHECK(rc == CUSTODY_WAKE);
        if (batch == SEALED) CHECK(!samples && !ptg_lease_exit_before_drain(l));
        if (batch == INTERRUPTED) CHECK(samples == 1 && attempts == 2);
        if (batch == ORIGINAL) {
            seal_once(l, SEALED_FOR_OWNER);
            CHECK(ptg_lease_exit_before_drain(l) && !ptg_lease_owner_wake(l));
        }
        if (batch == OWNER_ONLY || batch == OWNER_FIRST || batch == OWNER_LAST) {
            seal_once(l, SEALED_AFTER_EXIT);
            CHECK(ptg_lease_owner_wake(l) && !ptg_lease_exit_before_drain(l));
            CHECK(after_drain(r, PENDING_EXIT) == UNCONFIRMED);
            CHECK(after_drain(r, TIMED_OUT) == UNCONFIRMED);
            CHECK(after_drain(r, PENDING_REFUSAL) == UNCONFIRMED);
            CHECK(after_drain(r, OWNER_ENDED) == OWNER_ENDED);
        }
    }
    /* A prior wake must not manufacture the second read's drain byte. */
    seal_launch(l);
    message = 'D';
    attempts = 0;
    CHECK(!confirm_wake(l, 3, SUPERVISOR, 300, -1) && !attempts);
    CHECK(confirm_wake(l, 3, SUPERVISOR, 300, 0));
    message = -1;
    CHECK(!confirm_wake(l, 3, SUPERVISOR, 300, 0) && errno == ENODATA);
    message = 'Q';
    CHECK(!confirm_wake(l, 3, SUPERVISOR, 300, 0));
    message = 'D';
    attempts = 0;
    reparent_on_read = 1;
    CHECK(!confirm_wake(l, 3, SUPERVISOR, 300, 0) && parent_id == 1);
    reparent_on_read = 0;
    parent_id = SUPERVISOR;
    CHECK(shorten(l, 150) == 150 && shorten(l, 190) == 150 && cutoff(l) == 150);
    tick = 150;
    CHECK(!confirm_wake(l, 3, SUPERVISOR, 300, 0) && errno == ECANCELED);
    tick = 300;
    CHECK(!confirm_wake(l, 3, SUPERVISOR, 300, 0) && errno == ETIMEDOUT);
    return 0;
}

static int expiry_cases(struct run *r) {
    const int expected[] = {SIGNALED, TIMED_OUT, TIMED_OUT, EXITED, UNCONFIRMED,
                            EXEC_REFUSED, EXITED, OWNER_ENDED, UNCONFIRMED, UNCONFIRMED, SIGNALED,
                            UNCONFIRMED, UNCONFIRMED};
    parent_id = OWNER;
    for (int i = FIRST_EXIT; i <= MIXED_OWNER; ++i) {
        step = (enum expiry)i;
        atomic_store(&shared.sealed, 0);
        atomic_store(&shared.cutoff, 500);
        tick = 0;
        polls = 0;
        r->value = 0;
        r->status = step == REFUSAL ? 125 << 8 : step == FINAL_EXIT ? 0 :
                    step == LATE_STATUS ? 7 << 8 : SIGKILL;
        int cause = monitor(r, GATE);
        CHECK(polls == 3 && after_drain(r, cause) == expected[i]);
        if (step == FIRST_EXIT || step == CUSTODY_EXIT) CHECK(r->value == SIGKILL);
        if (step == LATE_STATUS) CHECK(r->value == 7);
        if (step == REFUSAL) CHECK(r->value == ENOENT);
    }
    return 0;
}

int run_cases(void) {
    struct run r = {.primary = PRIMARY, .deadline = 100,
                    .lease = {.uid = 62001, .gid = 62002, .settlement = &shared}};
    int failure = binding_cases();
    if (!failure) failure = pressure(&r.lease);
    if (!failure) failure = verifier_cases(&r.lease);
    if (!failure) failure = owner_cases(&r);
    if (!failure) failure = custody_cases(&r);
    if (!failure) failure = expiry_cases(&r);
    return failure;
}

#ifndef PTG_REPLAY_OBJECT
int main(void) { return run_cases() != 0; }
#endif
