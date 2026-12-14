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
#include <mach/mach.h>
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
static void script_limit(uint64_t end) {
    atomic_store(&shared.decision, (end << 3) | (atomic_load(&shared.decision) & 7u));
}
static uint64_t shorten(const ptg_lease *l, uint64_t end) {
    return publish_stop(l, 0, end);
}
static void seal_once(const ptg_lease *l, unsigned int reason) {
    (void)publish_stop(l, reason, UINT64_MAX);
}
static void seal_launch(const ptg_lease *l) {
    seal_once(l, SEALED_FOR_DRAIN);
}
static uint64_t tick;
static uint64_t now_ns(void) { return tick; }
static long requested_delay;
static int scripted_sleep(const struct timespec *delay) {
    requested_delay = delay->tv_nsec;
    ++tick;
    return 0;
}
#define nanosleep(p,r) scripted_sleep(p)
// PTG_EXTRACT lease.c|static int before(|/* Under exclusive wait ownership
#undef nanosleep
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
static int scripted_witness(int n, uint64_t end) {
    ++witnesses;
    probe_end = end;
    if (scenario == DURING_PROBE) script_limit(tick);
    return n == PTG_MAC_LIMIT && tick < end ? 0 : -1;
}
#define witness(l,m,e) scripted_witness(m,e)
// PTG_EXTRACT lease.c|static int within_settlement(|/* Backstop blocking operations
#undef witness

static int verifier_cases(const ptg_lease *l) {
    CHECK(!sweep_end(100, 100, 1));
    CHECK(!sweep_end(UINT64_MAX, 100, 0));
    CHECK(sweep_end(7, 7 + 1000 * NS_PER_MS, 1) == 7 + 1000 * NS_PER_MS);
    CHECK(sweep_end(7, 7 + 1600 * NS_PER_MS, 1) == 7 + 1500 * NS_PER_MS);
    CHECK(sweep_end(7, 7 + 5000 * NS_PER_MS, 1) == 7 + 4750 * NS_PER_MS);
    CHECK(sweep_end(7, UINT64_MAX, 0) == 7 + CLEANUP_NS);
    CHECK(sweep_end(UINT64_MAX - 1, UINT64_MAX, 1) == UINT64_MAX);
    script_limit(3);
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
        script_limit(scenario == BEFORE_SWEEP ? tick : 3);
        int rc = verify_drained(l, 10, 0);
        CHECK((rc == 0) == (scenario == TIGHTER));
        CHECK(passes == (scenario != BEFORE_SWEEP));
        CHECK(witnesses == (scenario == DURING_PROBE || scenario == TIGHTER));
        if (scenario == TIGHTER) CHECK(probe_end == tick + 1);
    }
    return 0;
}

/* The custodian can publish an older sample after the supervisor's
 * request. Only the earlier cutoff can authorize release. */
enum release_mode { TIMELY, AT_BOUNDARY, AFTER_BOUNDARY, LATE_COUNT,
                    COUNT_EAGAIN, BUSY_CENSUS, LATE_UNLINK };
static enum release_mode release_mode;
static int unlinks;
static uint64_t count_end;
static int final_count(const ptg_lease *l, uint64_t end, int expected) {
    count_end = end;
    if (release_mode == COUNT_EAGAIN) return fail(EAGAIN);
    if (release_mode == LATE_COUNT) tick = cutoff(l);
    return expected == 0 ? 0 : -1;
}
static int unlink_claim(int dirfd) {
    if (dirfd != DIRECTORY_FD) return fail(EINVAL);
    ++unlinks;
    if (release_mode == LATE_UNLINK) tick = 5 * NS;
    return 0;
}
#define count_check(l,e,n) final_count(l,e,n)
#define unlinkat(d,n,f) unlink_claim(d)
// PTG_EXTRACT lease.c|static int release_claim(|int ptg_lease_drain(
#undef unlinkat
#undef count_check

static int release_cases(void) {
    ptg_lease l = {.uid = 62001, .gid = 62002, .dirfd = DIRECTORY_FD, .lockfd = LOCK_FD,
                   .claimfd = CLAIM_FD, .claim_device = 7, .claim_inode = CLAIM_FD, .settlement = &shared};
    mutation = ORIGINAL_BINDING;
    returned = sizeof sample;
    exhaust = 0;
    for (int i = TIMELY; i <= LATE_UNLINK; ++i) {
        release_mode = (enum release_mode)i;
        l.claimed = 1;
        l.diagnostic = (struct ptg_mac_diagnostic){.claim_created = 1};
        unlinks = 0;
        count_end = 0;
        script_limit(10 * NS);
        uint64_t until = shorten(&l, 6 * NS);
        CHECK(shorten(&l, 5 * NS) == 5 * NS);
        tick = 5 * NS - 1;
        if (release_mode == AT_BOUNDARY) tick = 5 * NS;
        if (release_mode == AFTER_BOUNDARY) tick = 5 * NS + NS / 5;
        sample.kp_eproc.e_pcred.p_svuid = release_mode == BUSY_CENSUS ? l.uid : 0;
        int rc = release_claim(&l, &until);
        if (release_mode == COUNT_EAGAIN) CHECK(errno == EAGAIN);
        if (release_mode == BUSY_CENSUS) CHECK(errno == EBUSY);
        CHECK(until == 5 * NS && (rc == 0) == (release_mode == TIMELY));
        CHECK(unlinks == (release_mode == TIMELY || release_mode == LATE_UNLINK));
        CHECK(l.claimed == !unlinks);
        CHECK(l.diagnostic.claim_created && l.diagnostic.claim_unlinked == (uint32_t)unlinks);
        CHECK(count_end == ((release_mode == AT_BOUNDARY || release_mode == AFTER_BOUNDARY)
                           ? 0 : 5 * NS));
    }
    return 0;
}

/* A parked reservation never reports exit in the recovery cases. Advance
 * one millisecond per poll, including the scripted pause_briefly tick. */
static int stalled, reservations, dispatched;
static uint64_t dispatch_tick, late_cutoff;
static int reservation_observation(pid_t pid, siginfo_t *info) {
    if (stalled) {
        if (late_cutoff) script_limit(late_cutoff);
        tick += NS_PER_MS - 1;
    } else {
        info->si_pid = pid;
        info->si_code = CLD_EXITED;
    }
    return 0;
}
static int cancellations, shorten_at;
static int log_dispatch(ptg_reserves *bank, int slot, int cmd) {
    bank->gate[slot] = -1;
    if (cmd == 'C') {
        ++cancellations;
    } else if (slot < PTG_MAC_LIMIT) {
        if (cmd != 'D' || slot != reservations) return -1;
        if (++reservations == shorten_at) script_limit(tick);
    } else {
        dispatched = cmd;
        dispatch_tick = tick;
    }
    return 0;
}
/* The peer shortens 10 to 4 during an exact wait. A late terminal
 * observation still discharges that child, never a timely receipt. */
enum wait_mode { READY_CHILD, STILL_PENDING, LATE_CHILD, LATE_PENDING, TIMED_CHILD };
static enum wait_mode waiting_mode;
static int wait_calls, forks, scripted_status, probe_owed;
static uint64_t wait_finish;
static int signal_probe;
static pid_t scripted_wait(pid_t pid, int *status) {
    ++wait_calls;
    if (signal_probe && pid == 42) {
        tick = wait_finish;
        if (signal_probe == 6) return fail(ECHILD);
        *status = signal_probe == 5 ? 0 : SIGKILL;
        return pid;
    }
    if (waiting_mode == TIMED_CHILD) tick = wait_finish;
    else if (waiting_mode != READY_CHILD) {
        script_limit(4);
        if (waiting_mode != STILL_PENDING) tick = 4;
        if (waiting_mode != LATE_CHILD) return 0;
    }
    *status = scripted_status;
    if (pid == 42) probe_owed = 0;
    return pid;
}

/* Count the verifier itself and any held or in-flight charges. Model
 * fork admission using the actual soft limit set by production code. */
static struct rlimit nproc, attempted[2];
static rlim_t charges;
static int clamp_limit;
static void prepare_probe(rlim_t expected, rlim_t present) {
    forks = wait_calls = probe_owed = clamp_limit = 0;
    charges = present + 1;
    nproc = (struct rlimit){expected + 2, expected + 2};
    attempted[0] = attempted[1] = (struct rlimit){0};
}
static int change_nproc(int resource, const struct rlimit *request) {
    if (resource != RLIMIT_NPROC || request->rlim_cur > request->rlim_max ||
        request->rlim_max > nproc.rlim_max) return fail(EPERM);
    nproc = *request;
    if (clamp_limit) --nproc.rlim_cur;
    return 0;
}
static int read_nproc(int resource, struct rlimit *actual) {
    if (resource != RLIMIT_NPROC) return fail(EINVAL);
    *actual = nproc;
    return 0;
}
static pid_t scripted_fork(void) {
    if (forks >= 2) return fail(EIO);
    attempted[forks++] = nproc;
    if (charges + probe_owed >= nproc.rlim_cur) return fail(EAGAIN);
    probe_owed = 1;
    return 42;
}
#define waitpid(p,s,f) scripted_wait(p,s)
// PTG_EXTRACT lease.c|static int exact_wait(|static int still_live(
#undef waitpid
#define setrlimit(r,p) change_nproc(r,p)
#define getrlimit(r,p) read_nproc(r,p)
// PTG_EXTRACT lease.c|static int limits(|static int ids_match(
#undef getrlimit
#undef setrlimit
#define fork() scripted_fork()
#define _exit(code) ((void)(code))
// PTG_EXTRACT lease.c|static int witness(|/* A holder may shorten the shared deadline
#undef _exit
#undef fork

static int charge_cases(const ptg_lease *l) {
    const rlim_t held[] = {0, 1, PTG_MAC_LIMIT};
    waiting_mode = READY_CHILD;
    tick = 0;
    script_limit(10);
    for (size_t i = 0; i < sizeof held / sizeof held[0]; ++i) {
        rlim_t m = held[i];
        for (rlim_t present = m ? m - 1 : 0; present <= m + 1; ++present) {
            prepare_probe(m, present);
            int result = witness(l, m, 10);
            CHECK(forks == (present < m ? 1 : 2));
            CHECK(attempted[0].rlim_cur == m + 1 && attempted[0].rlim_max == m + 2);
            if (forks == 2)
                CHECK(attempted[1].rlim_cur == m + 2 && attempted[1].rlim_max == m + 2);
            CHECK(wait_calls == (present <= m) && !probe_owed);
            if (present < m) CHECK(result < 0 && errno == EPROTO);
            if (present == m) CHECK(result == 0);
            if (present > m) CHECK(result == 1 && errno == EAGAIN);
        }
        prepare_probe(m, m);
        clamp_limit = 1;
        CHECK(witness(l, m, 10) < 0 && errno == EPERM && !forks);
    }
    return 0;
}
#undef memset
#define memset(p,v,n) (*(p) = (siginfo_t){0})
#define waitid(t,p,i,f) reservation_observation((pid_t)(p),i)
#define dispatch_slot(r,i,b) log_dispatch(r,i,b)
#define send_byte(fd,b) 0
#define receive_watched(fd,e,l,b,p,c,q) (-1)
// PTG_EXTRACT lease.c|static int retire(|static uint64_t drain_end(
#undef receive_watched
#undef send_byte
#undef dispatch_slot
#undef waitid
#undef memset

/* Exercise the two sides separately. No actual forks or credential changes. */
static int count_parent, count_calls;
#define fork() (++count_calls, count_parent ? 41 : 0)
#define _exit(code) return (code) ? -1 : 0
#define isolate(fd,e) before(e)
#define enter_uid(l,n) ((n) == nproc.rlim_max ? 0 : -1)
// PTG_EXTRACT lease.c|static int count_check(|static int gated_child(
#undef enter_uid
#undef isolate
#undef _exit
#undef fork

/* Both failing forks close the unowned socket pair, preserve errno and
 * leave no gate to cancel. A prior successful birth remains owned. */
static int fork_index, fork_failure, closed_ends, custody_result;
static int channel_count, channel_steps;
static uint64_t setup_finish;
static int setup_stop;
static int new_pair(int pair[2]) {
    if (++channel_count > 2) return fail(EMFILE);
    pair[0] = 7 + 2 * fork_index;
    pair[1] = pair[0] + 1;
    channel_steps = 0;
    return 0;
}
static int channel_setting(int fd) {
    if (fd != 7 + 2 * fork_index + channel_steps / 2) return fail(EBADF);
    if (++channel_steps == 4) {
        tick = setup_finish;
        if (setup_stop == 1) script_limit(tick);
        if (setup_stop == 2) atomic_fetch_or(&shared.decision, SEALED_FOR_DRAIN);
    }
    return 0;
}
static int mock_close(int fd) {
    if (fd < 7 || fd > 10) return fail(EBADF);
    closed_ends |= 1 << (fd - 7);
    return fail(EIO);
}
#define close(fd) mock_close(fd)
#define socketpair(f,t,p,a) new_pair(a)
#define fcntl(fd,c,v) channel_setting(fd)
#define setsockopt(fd,l,s,p,n) ((void)(p), channel_setting(fd))
#define fork() (!fork_failure ? 0 : ++fork_index == fork_failure ? fail(EAGAIN) : 42)
// PTG_EXTRACT lease.c|static int channel(|static int send_byte(
#undef setsockopt
#undef fcntl
#undef socketpair
#define _exit(code) return (code)
#define parked(l,fd,v,s,d) ((void)(l), (void)(s), 0)
#define getpid() 21
#define custody(l,fd,d,p) ((void)(p), custody_result)
#define receive_watched(fd,d,l,b,p,c,q) ((void)(p), (void)(d), 'R')
// PTG_EXTRACT lease.c|static int stage(|static int dispatch_slot(
// PTG_EXTRACT lease.c|static int spawn_custodian(|int ptg_lease_watch_fd(
#undef close
#undef fork
#undef _exit
#undef parked
#undef getpid
#undef custody
#undef receive_watched

#define send_byte(fd,b) ((fd) == 7 && (b) == 'C' ? 0 : -1)
// PTG_EXTRACT lease.c|static void rollback_helpers(|int ptg_lease_open(
#undef send_byte

/* Drive the production sender separately. Disappearance can end the
 * sweep's work on a member, but cannot prove the probe's operation. */
enum probe_case { SENDER_FAILED = 8, PROBE_ACCEPTED, PROBE_GONE_FIRST, PROBE_GONE_MIDDLE, PROBE_GONE_SECOND, PROBE_REFUSED, PROBE_CHANGED, PROBE_RETRY };
static int token_calls, operations;
static int mock_token(audit_token_t *token) {
    ++token_calls;
    if (signal_probe == PROBE_GONE_FIRST || (signal_probe == PROBE_GONE_SECOND && token_calls == 2)) return 0;
    *token = (audit_token_t){0};
    token->val[0] = (signal_probe == PROBE_CHANGED && token_calls % 2 == 0);
    return HAVE_TOKEN;
}
static int mock_operation(void) {
    ++operations;
    if (signal_probe == PROBE_REFUSED) return EPERM;
    return signal_probe == PROBE_RETRY && operations == 1 ? ESRCH : 0;
}
#define getpid() 43
#define getuid() 62001
#define geteuid() 62001
#define audit_for(l,p,t) mock_token(t)
#define one_process(pid,out) (*(out) = (struct kinfo_proc){0}, (out)->kp_proc.p_pid = (pid), signal_probe == PROBE_GONE_MIDDLE ? 0 : 1)
#define ids_match(l,p) 1
#define leaving(p) 0
#define memcmp(a,b,n) compare_bytes((const char *)(a),(const char *)(b),n)
#define proc_signal_with_audittoken(t,s) mock_operation()
// PTG_EXTRACT lease.c|static int signal_bracket(|static int sweep(
#undef proc_signal_with_audittoken
#undef memcmp
#undef leaving
#undef ids_match
#undef one_process
#undef audit_for
#undef geteuid
#undef getuid
#undef getpid

/* The target remains waitable after a failed sender fork or handshake.
 * Deliberately make close and shutdown overwrite errno. */
#define close(fd) mock_close(fd)
#define fork() (signal_probe >= PROBE_ACCEPTED ? 0 : signal_probe == 3 ? fail(EAGAIN) : 43)
#define _exit(code) return (code)
#define isolate(fd,e) before(e)
#define send_byte(fd,b) 0
#define receive_command(fd,end) (signal_probe == 4 ? 'X' : 'R')
#define gated_child(l,p,i) (*(i) = (struct kinfo_proc){0}, (i)->kp_proc.p_pid = (p), 0)
#define shutdown(fd,how) fail(EIO)
// PTG_EXTRACT lease.c|static int check_signal_path(|/* The supervisor still owns the only GO writer.
#undef shutdown
#undef gated_child
#undef send_byte
#undef isolate
#undef receive_command
#undef _exit
#undef fork
#undef close

static int signal_probe_cases(const ptg_lease *l) {
    const int errors[] = {0, ETIMEDOUT, EAGAIN, EPROTO, EPROTO, ECHILD, EIO, EIO};
    for (signal_probe = 1; signal_probe <= SENDER_FAILED; ++signal_probe) {
        fork_index = closed_ends = channel_count = wait_calls = 0;
        /* A matching target wait cannot rescue a failed sender. */
        scripted_status = signal_probe == SENDER_FAILED ? 1 << 8 : 0;
        fork_failure = 2; /* The target fork succeeds. */
        waiting_mode = READY_CHILD;
        tick = setup_finish = 0;
        wait_finish = signal_probe == 7 ? UINT64_MAX : signal_probe == 2 ? 10 : 9;
        int rc = check_signal_path(l, 10);
        int error = errors[signal_probe - 1];
        CHECK(rc == (error ? -1 : 0) && (!error || errno == error));
        CHECK(closed_ends == 3 && wait_calls == (signal_probe == 3 || signal_probe == 4 ? 1 : 2));
    }
    scripted_status = 0;
    for (signal_probe = PROBE_ACCEPTED; signal_probe <= PROBE_RETRY; ++signal_probe) {
        fork_index = closed_ends = channel_count = operations = token_calls = 0;
        tick = 0;
        CHECK(check_signal_path(l, 10) == (signal_probe == PROBE_ACCEPTED || signal_probe == PROBE_RETRY ? 0 : 1));
        CHECK(operations == (signal_probe == PROBE_RETRY ? 2 : signal_probe == PROBE_ACCEPTED || signal_probe == PROBE_REFUSED));
        if (signal_probe == PROBE_CHANGED) CHECK(token_calls == 6);
        if (signal_probe == PROBE_RETRY) CHECK(token_calls == 4);
    }
    signal_probe = 0;
    return 0;
}

static int failed_birth_cases(void) {
    ptg_lease holder = {.trigger = -1, .settlement = &shared};
    atomic_store(&shared.decision, 20ULL << 3);
    tick = 0;
    fork_failure = 1;
    fork_index = closed_ends = channel_count = 0;
    CHECK(spawn_custodian(&holder, 10) < 0 && errno == EAGAIN);
    CHECK(closed_ends == 3 && holder.trigger == -1 && !holder.custodian);
    fork_failure = 2;
    fork_index = closed_ends = channel_count = 0;
    ptg_reserves bank = {.gate = {-1, -1}};
    CHECK(stage(&bank, &holder, 0, 10, 0) < 0 && errno == EAGAIN);
    CHECK(closed_ends == 14 && bank.child[0] == 42 && bank.gate[0] == 7);
    CHECK(!bank.child[1] && bank.gate[1] == -1);
    /* Run the production socketpair and both descriptor setup paths.
     * A pause during the last setsockopt cannot buy a late fork. */
    fork_failure = 1;
    for (int which = 0; which <= 1; ++which) {
        for (setup_finish = 9; setup_finish <= 11; ++setup_finish) {
            tick = 0;
            fork_index = closed_ends = channel_count = 0;
            bank = (ptg_reserves){.gate = {-1}};
            int rc = which ? stage(&bank, &holder, 0, 10, 0) : spawn_custodian(&holder, 10);
            CHECK(rc < 0 && errno == (setup_finish < 10 ? EAGAIN : ETIMEDOUT));
            CHECK(channel_count == 1 && channel_steps == 4 && closed_ends == 3);
            CHECK(fork_index == (setup_finish < 10));
            CHECK(holder.trigger == -1 && !holder.custodian);
            CHECK(bank.gate[0] == -1 && !bank.child[0]);
        }
    }
    for (setup_stop = 1; setup_stop <= 2; ++setup_stop) {
        atomic_store(&shared.decision, 20ULL << 3);
        tick = fork_index = closed_ends = channel_count = 0;
        setup_finish = 5;
        CHECK(stage(&bank, &holder, 1, 10, 0) < 0);
        CHECK(errno == (setup_stop == 1 ? ETIMEDOUT : ECANCELED));
        CHECK(!fork_index && closed_ends == 3 && channel_count == 1);
        CHECK(stage(&bank, &holder, 1, 10, 0) < 0 && channel_count == 1);
    }
    setup_stop = 0;
    atomic_store(&shared.decision, 20ULL << 3);
    setup_finish = 0;
    channel_count = 0;
    tick = 10;
    CHECK(spawn_custodian(&holder, 10) < 0 && errno == ETIMEDOUT && !channel_count);
    return 0;
}

static int residual_cases(const ptg_lease *l) {
    waiting_mode = STILL_PENDING;
    for (int unexpected_low = 0; unexpected_low <= 1; ++unexpected_low) {
        tick = 0;
        prepare_probe(PTG_MAC_LIMIT, PTG_MAC_LIMIT - unexpected_low);
        script_limit(10);
        CHECK(witness(l, PTG_MAC_LIMIT, 10) < 0);
        CHECK(forks == 2 - unexpected_low && wait_calls == 4 && tick == 4);
        CHECK(requested_delay == 1);
    }
    /* A custodian can publish during the pre-GO count check. */
    atomic_fetch_and(&shared.decision, ~7ULL);
    for (count_parent = 0; count_parent <= 1; ++count_parent) {
        tick = 0;
        shared.missing_count_wait = 0;
        count_calls = 0;
        prepare_probe(1, 1);
        script_limit(10);
        CHECK(count_check(l, 10, 1) < 0 && tick == 4 && wait_calls == 4);
        CHECK(count_calls == 1 && forks == (count_parent ? 0 : 2));
        CHECK(shared.missing_count_wait == count_parent);
        CHECK(count_check(l, 10, 1) < 0 && count_calls == 1);
        waiting_mode = READY_CHILD;
        tick = 0;
        prepare_probe(1, 1);
        script_limit(15);
        CHECK(count_check(l, 10, 1) == 0 && wait_calls == 1);
        if (count_parent) {
            /* A full fresh release budget and another successful count cannot
             * discharge the earlier privileged child that never reported. */
            ptg_lease held = *l;
            held.claimed = 1;
            uint64_t until = 10;
            count_end = unlinks = 0;
            release_mode = TIMELY;
            CHECK(release_claim(&held, &until) < 0 && errno == ECHILD);
            CHECK(held.claimed && !unlinks && !count_end && shared.missing_count_wait);
        }
        shared.missing_count_wait = 0;
        waiting_mode = STILL_PENDING;
    }
    /* A clean cancellation is a distinct negative receipt. Only the
     * prelaunch rollback wait can accept it. */
    waiting_mode = READY_CHILD;
    tick = 0;
    script_limit(10);
    for (int failure = 0; failure < 5; ++failure) {
        ptg_reserves cancel = {.child = {42, 43}};
        cancellations = 0;
        tick = failure == 4 ? 10 : 0;
        scripted_status = failure == 3 ? 1 << 8 : 0;
        int result = cancel_custody(l, &cancel, 10, failure == 1 ? -1 : 'C', failure != 2);
        CHECK(result == (failure ? -1 : CUSTODY_CANCELLED));
        CHECK(cancellations == PTG_MAC_LIMIT + 1);
        /* Replay the actual child status mapping and supervisor wait. */
        /* The simulated child was started before the cancellation. */
        fork_failure = fork_index = channel_count = 0;
        tick = 0;
        custody_result = result;
        ptg_lease parent = {.settlement = &shared, .trigger = 7, .custodian = 42};
        for (int j = 0; j <= PTG_MAC_LIMIT; ++j) parent.backup.gate[j] = -1;
        int mapped = spawn_custodian(&parent, 10);
        CHECK(mapped == (failure ? 1 : CUSTODY_CANCELLED));
        scripted_status = mapped << 8;
        tick = failure == 4 ? 10 : 0;
        rollback_helpers(&parent, 10);
        CHECK(parent.diagnostic.rollback_failed == (failure != 0));
        CHECK((parent.custodian > 1) == (failure == 4));
    }
    tick = 0;
    for (int status = 0; status <= CUSTODY_CANCELLED; ++status) {
        scripted_status = status << 8;
        pid_t child = 42;
        CHECK((expected_wait(l, &child, 10, CUSTODY_CANCELLED) == 0) == (status == CUSTODY_CANCELLED));
        CHECK(!child);
        child = 43;
        CHECK((successful_wait(l, &child, 10) == 0) == (status == 0));
    }
    scripted_status = 0;
    waiting_mode = STILL_PENDING;
    pid_t pending = 42;
    CHECK(expected_wait(l, &pending, 10, CUSTODY_CANCELLED) < 0 && pending == 42);
    /* Cancellation still discharges every open gate, even at expiry. */
    ptg_reserves bank = {.child = {42, 43}};
    tick = 0;
    cancellations = wait_calls = 0;
    script_limit(10);
    CHECK(retire(l, &bank, 10) < 0);
    CHECK(tick == 4 && wait_calls == 4 && cancellations == PTG_MAC_LIMIT + 1);
    CHECK(retire(l, &bank, 10) < 0 && wait_calls == 4 && tick == 4);
    CHECK(cancellations == PTG_MAC_LIMIT + 1);
    for (int i = LATE_CHILD; i <= LATE_PENDING; ++i) {
        waiting_mode = (enum wait_mode)i;
        tick = 0;
        wait_calls = 0;
        pid_t pid = 42;
        script_limit(10);
        CHECK(successful_wait(l, &pid, 10) < 0 && tick == 4 && wait_calls == 1);
        CHECK(pid == (i == LATE_CHILD ? 0 : 42));
    }
    /* Preflight probes have only their original local deadline. */
    waiting_mode = STILL_PENDING;
    tick = 0;
    wait_calls = 0;
    pid_t pid = 42;
    CHECK(successful_wait(NULL, &pid, 10) < 0 && wait_calls == 10 && tick == 10);
    CHECK(requested_delay == 1);
    /* Reaping discharges the child exactly once even if the observer
     * resumed at or beyond its preflight deadline, or the clock failed. */
    waiting_mode = TIMED_CHILD;
    const uint64_t finished[] = {9, 10, 11, UINT64_MAX};
    for (size_t i = 0; i < sizeof finished / sizeof finished[0]; ++i) {
        wait_finish = finished[i];
        wait_calls = 0;
        tick = 0;
        pid = 42;
        int rc = successful_wait(NULL, &pid, 10);
        CHECK(!pid && wait_calls == 1 && (rc == 0) == (wait_finish < 10));
        if (rc < 0) CHECK(errno == (wait_finish == UINT64_MAX ? EIO : ETIMEDOUT));
    }
    waiting_mode = READY_CHILD;
    return 0;
}

/* Neither child completes. The shorter cutoff is published during the
 * supervisor's first wait, before the backup is activated. */
static pid_t pending_wait(void) {
    script_limit(10);
    return 0;
}
#define waitpid(p,s,f) (scripted_status || waiting_mode == TIMED_CHILD ? scripted_wait(p,s) : pending_wait())
#define poll(p,n,t) ((void)(p), 0)
#define recv(fd,b,n,f) ((void)(b), -1)
// PTG_EXTRACT lease.c|static int await_drain(|/* Both holders can publish earlier deadlines.
#undef recv
#undef poll
#undef waitpid

static int recovery_cases(const ptg_lease *l) {
    script_limit(20);
    tick = 0;
    pid_t child = 2;
    int wait_status = 0;
    ptg_lease waiting = *l;
    waiting.custodian = 3;
    CHECK(await_drain(&waiting, 0, 20, &child, &wait_status) < 0);
    CHECK(tick == 5 && child == 2 && waiting.custodian == 3);
    /* A clean cancellation cannot serve as a positive drain receipt. */
    tick = 0;
    child = 0;
    scripted_status = CUSTODY_CANCELLED << 8;
    CHECK(await_drain(&waiting, 0, 20, &child, &wait_status) < 0 && !waiting.custodian);
    scripted_status = 0;
    /* Preserve a clean receipt across the rescue midpoint. Refuse it at
     * the actual shared cutoff, even if the local budget is longer. */
    waiting_mode = TIMED_CHILD;
    const uint64_t finishes[] = {5, 9, 10, 11};
    for (size_t i = 0; i < sizeof finishes / sizeof finishes[0]; ++i) {
        tick = 0;
        script_limit(10);
        waiting.custodian = 3;
        wait_finish = finishes[i];
        int rc = await_drain(&waiting, 0, 20, &child, &wait_status);
        CHECK(!waiting.custodian && (rc == 0) == (wait_finish < 10));
    }
    waiting_mode = READY_CHILD;
    /* A supervisor publishes earlier while the custodian is retaining
     * its own primary bank. It must use the full shortened limit. */
    tick = NS;
    late_cutoff = tick + 200 * NS_PER_MS;
    script_limit(tick + 1000 * NS_PER_MS);
    stalled = 1;
    CHECK(retained(l, 40, tick + 1000 * NS_PER_MS, NULL) < 0 && tick == late_cutoff);
    /* A shorter C can arrive before, during or just after transfer.
     * The remaining gates get cancellation, never late activation. */
    for (shorten_at = 0; shorten_at <= PTG_MAC_LIMIT; ++shorten_at) {
        ptg_reserves bank = {0};
        for (int j = 0; j <= PTG_MAC_LIMIT; ++j) bank.child[j] = 40 + j;
        tick = NS;
        script_limit(shorten_at ? 2 * NS : NS);
        reservations = dispatched = cancellations = stalled = 0;
        CHECK(activate(l, &bank, 2 * NS, NULL, NULL, -1) < 0);
        CHECK(!dispatched && reservations == shorten_at && cancellations == PTG_MAC_LIMIT + 1 - shorten_at);
    }
    shorten_at = 0;
    for (int i = 0; i < 4; ++i) {
        ptg_reserves bank = {0};
        for (int j = 0; j <= PTG_MAC_LIMIT; ++j) bank.child[j] = 40 + j;
        /* Healthy custody, 200 ms rescue, shortened rescue, full rescue. */
        uint64_t start = NS;
        uint64_t end = start + (i < 2 ? 200 : 1000) * NS_PER_MS;
        script_limit(end);
        late_cutoff = i == 2 ? start + 200 * NS_PER_MS : 0;
        tick = start;
        reservations = dispatched = 0;
        dispatch_tick = UINT64_MAX;
        stalled = i != 0;
        pid_t primary = 0;
        int status = 0;
        int rc = activate(l, &bank, end, stalled ? &primary : NULL, &status, -1);
        CHECK((rc == 0) == !stalled && reservations == PTG_MAC_LIMIT);
        CHECK(dispatched == (stalled ? 'E' : 'D'));
        CHECK(dispatch_tick == start + (i == 0 ? 0 : i == 3 ? 250 : 100) * NS_PER_MS);
        CHECK(dispatch_tick < cutoff(l));
        if (stalled) CHECK(tick == cutoff(l));
    }
    return 0;
}

enum { PRIMARY = 7, OWNER = 11, SUPERVISOR = 21, CUSTODIAN = 24, GATE = 5 };
enum fault { NONE, REPARENTED, REUSED, EXITING, EDGE, QUEUED, LATE, REFUSED };
static enum fault fault;
static int registrations;
static pid_t parent_id;
static int identity_delay;
static int process_info(pid_t pid, struct proc_bsdinfo *p) {
    if (pid != SUPERVISOR && pid != OWNER && pid != 1) return 0;
    *p = (struct proc_bsdinfo){.pbi_pid = (uint32_t)pid, .pbi_start_tvsec = 21};
    if (pid == SUPERVISOR) p->pbi_ppid = fault == REPARENTED ? 13 : OWNER;
    if (pid == OWNER) {
        p->pbi_ppid = fault == EDGE ? 12 : 1;
        p->pbi_start_tvsec = fault == REUSED ? 41 : 42;
        if (fault == EXITING) {
            p->pbi_flags = PROC_FLAG_INEXIT;
            tick += identity_delay;
        }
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

static uint64_t arm_resume;
static int set_alarm(const struct itimerval *timer) {
    if (timer->it_value.tv_sec || timer->it_value.tv_usec != 1) return fail(EINVAL);
    tick = arm_resume;
    return 0;
}
#define setitimer(which,timer,old) set_alarm(timer)
// PTG_EXTRACT lease.c|static int arm_until(|/* The helper has no payload streams
#undef setitimer

enum batch { SEALED, INTERRUPTED, UNKNOWN_PID, BAD_EVENT, WRONG_NOTE,
             DRAIN_BYTE, PEER_EOF, ORIGINAL, OWNER_ONLY, OWNER_LAST, OWNER_FIRST, BAD_TAIL,
             CONTROL_ONLY, MIXED_EOF, FINAL_HARVEST, FINAL_ERROR, NO_EVENT, WRONG_FD, HEALTH_EXPIRY, READ_EXPIRY };
static enum batch batch;
static int attempts, samples, message;
static int next_batch(struct kevent *events, int slots, const struct timespec *timeout) {
    if (++samples > 2 || slots != 4 || timeout->tv_sec) return fail(EINVAL);
    if (batch == HEALTH_EXPIRY || (batch == READ_EXPIRY && samples == 2)) {
        if (timeout->tv_nsec) return fail(EINVAL);
    } else if (batch == FINAL_HARVEST || batch == FINAL_ERROR || batch == NO_EVENT) {
        if (samples == 1) {
            if (timeout->tv_nsec != 300) return fail(EINVAL);
            tick = 300;
            return 0;
        }
        if (timeout->tv_nsec || batch == FINAL_ERROR) return fail(EINTR);
        if (batch == NO_EVENT) return 0;
    } else if (samples != 1 || timeout->tv_nsec != 300) return fail(EINVAL);
    events[0] = (struct kevent){.filter = EVFILT_PROC, .ident = PRIMARY, .fflags = NOTE_EXIT};
    if (batch == CONTROL_ONLY || batch == MIXED_EOF || batch == WRONG_FD ||
        (batch == READ_EXPIRY && samples == 1)) {
        const int index = batch == MIXED_EOF;
        events[index] = (struct kevent){.filter = EVFILT_READ,
            .ident = batch == WRONG_FD ? 8 : 3, .flags = EV_EOF};
        return 1 + index;
    }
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
    if (++attempts > 3 || ((batch == CONTROL_ONLY || batch == MIXED_EOF) && ms))
        return fail(EIO);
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
    if (batch == READ_EXPIRY) tick = 300;
    if (reparent_on_read) parent_id = 1;
    if (message == -2) return fail(ETIMEDOUT);
    if (message < 0) return 0;
    *b = (unsigned char)message;
    return 1;
}
#define root_live(p,q) ((void)(p), (void)(q), 0)
#define bank_ready(b) ((void)(b), (batch == HEALTH_EXPIRY ? (tick = 300) : 0), 0)
#define poll(p,n,t) control_poll(p,t)
#define recv(fd,b,n,f) control_read(b)
#define kevent(k,c,n,e,m,t) ((k) == 9 ? next_batch(e,m,t) : fail(EINVAL))
// PTG_EXTRACT lease.c|enum { CUSTODY_WAKE =|static int receive_command(
// PTG_EXTRACT lease.c|static int confirm_wake(|/* The independent custodian remains root
#undef kevent
#undef recv
#undef poll

/* Follow Q through A, the real watched receive, settlement publication
 * and the final D decision. The sweep and the private channels are fake. */
static enum batch post_ack;
static int after_ack, after_sweep, sweep_rc, sweep_calls, alerts, acknowledgments;
static int custody_notice(char byte) {
    if (byte == 'R') return 0;
    if (byte == '!') {
        ++alerts;
        return 0;
    }
    if (byte != 'A') return fail(EPROTO);
    ++acknowledgments;
    batch = post_ack;
    attempts = 0;
    message = after_ack;
    return 0;
}
static int custody_sweep(const ptg_lease *l, uint64_t end) {
    if (!seal_reason(l) || end != cutoff(l)) return -1;
    ++sweep_calls;
    message = after_sweep;
    attempts = 0;
    return sweep_rc;
}
#define empty_bank(r) (*(r) = (ptg_reserves){0})
#define isolate(fd,e) before(e)
#define stage(r,l,s,d,p) before(d)
#define send_byte(fd,b) custody_notice(b)
#define kqueue() 9
#define watch_scope(l,q,fd,p,d) before(d)
#define close(fd) ((fd) == 9 ? 0 : -1)
#define activate(l,r,e,p,s,fd) custody_sweep(l,e)
// PTG_EXTRACT lease.c|static uint64_t drain_end(|/* Install a private observation
// PTG_EXTRACT lease.c|static int custody(|static int spawn_custodian(
#undef activate
#undef close
#undef watch_scope
#undef kqueue
#undef send_byte
#undef stage
#undef isolate
#undef empty_bank
#undef root_live
#undef bank_ready
#undef getpid
#undef getppid

static int drain_cases(const ptg_lease *l) {
    CHECK(drain_authorized('D', 299, 300));
    CHECK(drain_authorized('D', 300, 300));
    CHECK(!drain_authorized('D', UINT64_MAX, 300));
    CHECK(!drain_authorized(CUSTODY_EXPIRED, 299, 300));
    CHECK(drain_authorized(CUSTODY_EXPIRED, 300, 300));
    CHECK(!drain_authorized(CUSTODY_EXPIRED, UINT64_MAX, 300));
    CHECK(!drain_authorized(-1, 301, 300));
    CHECK(!drain_authorized(CUSTODY_WAKE, 301, 300));
    CHECK(!drain_authorized('C', 301, 300));
    for (int invalid = 0; invalid <= 1; ++invalid) {
        ptg_reserves bank = {0};
        atomic_store(&shared.decision, 500ULL << 3);
        parent_id = SUPERVISOR;
        tick = attempts = 0;
        batch = READ_EXPIRY;
        message = invalid ? 'X' : 'D';
        int result = receive_watched(3, 300, l, &bank, SUPERVISOR, 0, -1);
        CHECK(invalid ? (result < 0 && errno == EPROTO) : result == CUSTODY_EXPIRED);
    }
    const struct {
        enum batch events;
        int command, confirmation, failed_sweep, failed_arm, authorized, alert;
    } paths[] = {
        {CONTROL_ONLY, 'D', 0, 0, 0, 1, 0},
        {CONTROL_ONLY, 'Q', 0, 0, 0, 0, 1},
        {DRAIN_BYTE, 'D', 0, 0, 0, 1, 0},
        {READ_EXPIRY, 'D', 0, 0, 0, 1, 0},
        {READ_EXPIRY, 'Q', 0, 0, 0, 0, 1},
        {READ_EXPIRY, -2, 0, 0, 0, 0, 1},
        {NO_EVENT, 0, 0, 0, 0, 1, 0},
        {FINAL_HARVEST, 0, 0, 0, 0, 1, 0},
        {FINAL_ERROR, 0, 0, 0, 0, 0, 1},
        {PEER_EOF, -1, 0, 0, 0, 0, 1},
        {ORIGINAL, 0, 'D', 0, 0, 1, 0},
        {ORIGINAL, 0, -1, 0, 0, 0, 0},
        {ORIGINAL, 0, 'Q', 0, 0, 0, 0},
        {ORIGINAL, 0, 'D', 1, 0, 0, 0},
        {CONTROL_ONLY, 'D', 0, 0, 1, 0, 1},
        {CONTROL_ONLY, 'D', 0, 1, 0, 0, 0},
    };
    parent_id = SUPERVISOR;
    for (size_t i = 0; i < sizeof paths / sizeof paths[0]; ++i) {
        atomic_store(&shared.decision, (500ULL << 3) | STUB_RESERVED);
        tick = 0;
        batch = ORIGINAL;
        samples = attempts = sweep_calls = alerts = acknowledgments = 0;
        message = 'Q';
        post_ack = paths[i].events;
        after_ack = paths[i].command;
        after_sweep = paths[i].confirmation;
        sweep_rc = paths[i].failed_sweep ? -1 : 0;
        arm_resume = paths[i].failed_arm ? 500 : 300;
        int rc = custody(l, 3, 300, SUPERVISOR);
        CHECK(acknowledgments == 1 && sweep_calls == 1 && alerts == paths[i].alert);
        CHECK((rc == 0) == paths[i].authorized);
        if ((post_ack == READ_EXPIRY && after_ack >= 0) || post_ack == FINAL_HARVEST)
            CHECK(samples == 2 && ptg_lease_exit_wake(l));
    }
    return 0;
}

enum expiry { FIRST_EXIT, LATE_KILL, ONLY_EXEC, FINAL_EXIT, NO_EXEC, REFUSAL,
              LATE_STATUS, LOST_OWNER, QUEUE_ERROR, DIRTY_GATE, CUSTODY_EXIT,
              UNREGISTERED_PID, MIXED_OWNER, EARLY_SEAL, EXIT_SEAL, OWNER_SEAL, SEAL_AT_EXPIRY,
              MISSING_EXIT, MISSING_OWNER, BEFORE_LIMIT, AT_LIMIT, AFTER_LIMIT,
              SEAL_NEAR_D, GRACE_BEFORE, GRACE_AT, GRACE_AFTER };
static int final_note;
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
        if (step >= GRACE_BEFORE) {
            fault = REPARENTED;
            parent_id = 1;
            tick = 40;
            e->fflags = NOTE_EXEC;
            return 1;
        }
        if (step >= MISSING_EXIT) {
            seal_once(&l, step == MISSING_OWNER ? SEALED_FOR_OWNER : SEALED_AFTER_EXIT);
            if (step == MISSING_OWNER) script_limit(70);
            tick = 40;
            e->fflags = NOTE_EXEC;
            return 1;
        }
        if (step == EARLY_SEAL || step == EXIT_SEAL || step == OWNER_SEAL || step == SEAL_AT_EXPIRY) {
            tick = 40;
            seal_once(&l, (step == EARLY_SEAL || step == SEAL_AT_EXPIRY) ? SEALED_FOR_DRAIN :
                      step == EXIT_SEAL ? SEALED_AFTER_EXIT : SEALED_FOR_OWNER);
            e->fflags = NOTE_EXEC;
            return 1;
        }
        tick = 100;
        if (step == CUSTODY_EXIT) seal_once(&l, SEALED_AFTER_EXIT);
        if (step == LATE_KILL || step == REFUSAL || step == LATE_STATUS ||
            step == CUSTODY_EXIT) seal_launch(&l);
        if (step != REFUSAL && step != NO_EXEC) e->fflags |= NOTE_EXEC;
        if (step == ONLY_EXEC || step == FINAL_EXIT) e->fflags = NOTE_EXEC;
        return 1;
    }
    if (step == SEAL_NEAR_D) {
        if (polls == 3) {
            tick += (uint64_t)wait->tv_nsec;
            return 0;
        }
        if (polls != 4 || wait->tv_sec || wait->tv_nsec) return -1;
        return final_note;
    }
    if (polls == 3 && step >= GRACE_BEFORE) {
        if (wait->tv_sec || wait->tv_nsec != 20 * NS_PER_MS) return -1;
        if (identity_delay) {
            tick += 20 * NS_PER_MS - 2;
            fault = EXITING;
            return 0;
        }
        tick += 20 * NS_PER_MS - 1 + (step - GRACE_BEFORE);
        e->ident = OWNER;
        return 1;
    }
    if (polls == 3 && step >= BEFORE_LIMIT) {
        if (wait->tv_sec || wait->tv_nsec != 100 * NS_PER_MS) return -1;
        tick += 100 * NS_PER_MS - 1 + (step - BEFORE_LIMIT);
        return 1;
    }
    if (polls == 3 && (step == MISSING_EXIT || step == MISSING_OWNER)) {
        tick += (uint64_t)wait->tv_nsec;
        return 0;
    }
    if (polls == 3 && (step == EXIT_SEAL || step == OWNER_SEAL)) {
        tick = 50;
        if (step == OWNER_SEAL) e->ident = OWNER;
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
int ptg_lease_healthy(const ptg_lease *l) {
    if (step == SEAL_AT_EXPIRY && polls == 2) tick = 100;
    return l ? 0 : -1;
}
#define kevent(k,c,n,e,m,t) supervisor_event(e,t)
#define recv(g,b,n,f) gate_read(g,b)
// PTG_EXTRACT supervise.c|static int terminal(|static int launch(
#undef recv
#undef kevent

/* Keep monitor intent and the eventual drain result independent. An
 * unsuccessful drain must win even with a plausible child status. */
enum drain_mode { CLEAN_DRAIN, BAD_DRAIN, LATE_DRAIN, FAILED_RELEASE };
static enum drain_mode drain_mode;
static int proposed, issued_drains, supervisor_queue;
static int scripted_launch(struct run *r, char *const argv[]) {
    if (!argv || !argv[0]) return UNCONFIRMED;
    r->primary = PRIMARY;
    if (proposed == PENDING_REFUSAL) r->value = ENOENT;
    return proposed;
}
static int scripted_drain(ptg_lease *l, uint64_t *end, pid_t *pid, int *status) {
    ++issued_drains;
    if (drain_mode == BAD_DRAIN) return fail(ECHILD);
    *pid = 0;
    *status = proposed == PENDING_REFUSAL ? 125 << 8 :
        proposed == PENDING_AT_EXPIRY ? SIGKILL : 7 << 8;
    if (drain_mode == LATE_DRAIN) tick = *end;
    if (drain_mode == FAILED_RELEASE) {
        ptg_mac_failure(l, "release");
        return fail(ESTALE);
    }
    return 0;
}
#define kqueue() supervisor_queue
#define close(fd) ((void)(fd))
#define ptg_lease_open(l,d,o,c) ((l)->settlement = &shared, 0)
#define launch(r,a) scripted_launch(r,a)
#define ptg_lease_drain(l,e,p,s) scripted_drain(l,e,p,s)
#define ptg_lease_close(l) ((void)(l))
// PTG_EXTRACT supervise.c|static int supervise(|int ptg_macos_supervise(
#undef ptg_lease_close
#undef ptg_lease_drain
#undef launch
#undef ptg_lease_open
#undef close
#undef kqueue

static int diagnostic_cases(void) {
    struct ptg_mac_diagnostic details = {0};
    char *argv[] = {"/test", NULL};
    int value = -1;
    tick = 0;
    parent_id = OWNER;
    supervisor_queue = 9;
    fault = REFUSED;
    errno = ESRCH; /* An unrelated earlier error must not be reported. */
    CHECK(supervise(argv, 100, 0, &value, &details) == NOT_STARTED);
    CHECK(!value && !issued_drains && !details.requested && !details.drain_failed);
    CHECK(!compare_bytes((char *)details.stage, "owner-registration", sizeof "owner-registration"));
    supervisor_queue = 1;
    CHECK(supervise(argv, 100, 0, &value, &details) == NOT_STARTED && !value);
    CHECK(!compare_bytes((char *)details.stage, "queue", sizeof "queue"));
    supervisor_queue = -1;
    errno = EMFILE;
    CHECK(supervise(argv, 100, 0, &value, &details) == NOT_STARTED && value == EMFILE);
    supervisor_queue = 9;
    fault = NONE;
    const int proposed_kinds[] = {
        TIMED_OUT, OWNER_ENDED, PENDING_EXIT, PENDING_REFUSAL, PENDING_AT_EXPIRY, UNCONFIRMED
    };
    const int clean_kinds[] = {TIMED_OUT, OWNER_ENDED, EXITED, EXEC_REFUSED, TIMED_OUT, UNCONFIRMED};
    for (size_t i = 0; i < sizeof proposed_kinds / sizeof proposed_kinds[0]; ++i) {
        proposed = proposed_kinds[i];
        for (drain_mode = CLEAN_DRAIN; drain_mode <= FAILED_RELEASE; ++drain_mode) {
            tick = 0;
            issued_drains = 0;
            atomic_store(&shared.decision, 500ULL << 3);
            details = (struct ptg_mac_diagnostic){0};
            int result = supervise(argv, 100, 0, &value, &details);
            CHECK(issued_drains == 1);
            CHECK(result == (drain_mode == CLEAN_DRAIN ? clean_kinds[i] : UNCONFIRMED));
            if (result != UNCONFIRMED) {
                CHECK(!details.stage[0] && !details.drain_failed);
                if (result == EXITED) CHECK(value == 7);
                if (result == EXEC_REFUSED) CHECK(value == ENOENT);
                continue;
            }
            CHECK(details.requested == (uint32_t)proposed);
            CHECK(details.drain_failed == (drain_mode != CLEAN_DRAIN));
            CHECK(details.primary_pending == (drain_mode == BAD_DRAIN));
            const char *stage = (const char *)details.stage;
            if (drain_mode == CLEAN_DRAIN) CHECK(!compare_bytes(stage, "supervision", sizeof "supervision"));
            else if (drain_mode == FAILED_RELEASE) CHECK(!compare_bytes(stage, "release", sizeof "release"));
            else CHECK(!compare_bytes(stage, "drain", sizeof "drain"));
        }
    }
    return 0;
}

static int custody_cases(struct run *r) {
    const ptg_lease *l = &r->lease;
    ptg_reserves bank = {0};
    parent_id = SUPERVISOR;
    /* Nonzero epoch near wrap, every reason pair and both orders of
     * shorter/longer updates. One load must carry both obligations. */
    shared.origin = UINT64_MAX - 86405 * NS;
    for (unsigned int first = 1; first <= 3; ++first) {
        for (unsigned int second = 1; second <= 3; ++second) {
            atomic_store(&shared.decision, (86405 * NS) << 3);
            CHECK(cutoff(l) == UINT64_MAX && !ptg_lease_check_launch(l));
            CHECK(shorten(l, shared.origin + 73) == shared.origin + 73);
            CHECK(!seal_reason(l));
            CHECK(publish_stop(l, first, shared.origin + 59) == shared.origin + 59);
            CHECK(atomic_load(&shared.decision) == ((59ULL << 3) | first));
            CHECK(ptg_lease_check_launch(l) < 0);
            CHECK(publish_stop(l, second, UINT64_MAX) == shared.origin + 59);
            CHECK(publish_stop(l, second, shared.origin + 27) == shared.origin + 27);
            CHECK(atomic_load(&shared.decision) == ((27ULL << 3) | first));
            CHECK(sealed_without_stub(l) && ptg_lease_reserve_stub(l) < 0);
            /* Reverse the race. Even an interrupted fork or a missing
             * Q/A exchange cannot cancel the last sweep authority. */
            atomic_store(&shared.decision, (86405 * NS) << 3);
            CHECK(!sealed_without_stub(l) && !ptg_lease_reserve_stub(l));
            CHECK(ptg_lease_reserve_stub(l) < 0 && !ptg_lease_check_launch(l));
            CHECK(publish_stop(l, first, shared.origin + 59) == shared.origin + 59);
            CHECK(!sealed_without_stub(l) && ptg_lease_check_launch(l) < 0);
            CHECK(publish_stop(l, second, shared.origin + 27) == shared.origin + 27);
            CHECK(atomic_load(&shared.decision) == ((27ULL << 3) | STUB_RESERVED | first));
            CHECK(!sealed_without_stub(l));
        }
    }
    shared.origin = 0;
    atomic_store(&shared.primary_pid, PRIMARY);
    script_limit(500);
    tick = 0;
    arm_resume = 299;
    CHECK(!arm_until(300));
    tick = 0;
    arm_resume = 300;
    CHECK(arm_until(300) < 0 && errno == ETIMEDOUT);
    for (int i = SEALED; i <= READ_EXPIRY; ++i) {
        batch = (enum batch)i;
        attempts = samples = 0;
        tick = 0;
        message = (batch == READ_EXPIRY || batch == DRAIN_BYTE || batch == CONTROL_ONLY || batch == MIXED_EOF)
            ? 'D' : batch == PEER_EOF ? -1 : 0;
        atomic_fetch_and(&shared.decision, ~7ULL);
        if (batch == SEALED) seal_launch(l);
        int rc = receive_watched(3, 300, l, &bank, SUPERVISOR, 0, 9);
        if (batch == HEALTH_EXPIRY || batch == READ_EXPIRY) {
            CHECK(samples == 1 + (batch == READ_EXPIRY) && attempts == (batch == READ_EXPIRY));
            CHECK(rc == CUSTODY_EXPIRED);
            seal_launch(l);
            CHECK(ptg_lease_exit_before_drain(l));
            continue;
        }
        if (batch == FINAL_HARVEST || batch == NO_EVENT || batch == FINAL_ERROR) {
            CHECK(samples == 2 && !attempts);
            CHECK(batch == FINAL_ERROR ? (rc < 0 && errno == EIO) : rc == CUSTODY_EXPIRED);
            seal_launch(l);
            CHECK(ptg_lease_exit_before_drain(l) == (batch == FINAL_HARVEST));
            continue;
        }
        if (batch == CONTROL_ONLY || batch == MIXED_EOF) {
            CHECK(rc == 'D' && samples == 1 && attempts == 1);
            CHECK((ptg_lease_check_launch(l) < 0) == (batch == MIXED_EOF));
            continue;
        }
        if (batch == WRONG_FD || batch == BAD_EVENT || batch == UNKNOWN_PID || batch == WRONG_NOTE ||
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
            CHECK(after_drain(r, TIMED_OUT) == UNCONFIRMED);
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
    /* The event can precede the drain request or queue close by seconds.
     * A delayed second publication must not restart the cleanup clock. */
    batch = ORIGINAL;
    samples = attempts = message = 0;
    tick = 7;
    atomic_fetch_and(&shared.decision, ~7ULL);
    script_limit(60 * NS);
    CHECK(custody_batch(l, 9, 3, 300) == 1 && cutoff(l) == 7 + CLEANUP_NS);
    tick += 2 * NS;
    CHECK(shorten(l, tick + CLEANUP_NS) == 7 + CLEANUP_NS);
    batch = SEALED;
    tick = 0;
    script_limit(500);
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
    tick = 0;
    attempts = message = 0;
    CHECK(receive_watched(3, NS_PER_MS, NULL, NULL, 0, 0, -1) < 0 && errno == ETIMEDOUT);
    CHECK(tick == NS_PER_MS && attempts == 1);
    return 0;
}

static int expiry_cases(struct run *r) {
    const int expected[] = {SIGNALED, TIMED_OUT, TIMED_OUT, EXITED, UNCONFIRMED,
                            EXEC_REFUSED, EXITED, OWNER_ENDED, UNCONFIRMED, UNCONFIRMED, SIGNALED,
                            UNCONFIRMED, UNCONFIRMED, UNCONFIRMED, EXITED, OWNER_ENDED, TIMED_OUT,
                            UNCONFIRMED, UNCONFIRMED, EXITED, UNCONFIRMED, UNCONFIRMED};
    parent_id = OWNER;
    for (int i = FIRST_EXIT; i <= AFTER_LIMIT; ++i) {
        step = (enum expiry)i;
        atomic_fetch_and(&shared.decision, ~7ULL);
        script_limit(500);
        tick = 0;
        polls = 0;
        r->deadline = step >= MISSING_EXIT ? 10 * NS : 100;
        if (step >= MISSING_EXIT) script_limit(15 * NS);
        r->value = 0;
        r->status = step == REFUSAL ? 125 << 8 : (step == FINAL_EXIT || step == EXIT_SEAL || step >= BEFORE_LIMIT) ? 0 :
                    step == LATE_STATUS ? 7 << 8 : SIGKILL;
        int cause = monitor(r, GATE);
        CHECK(polls == (step == EARLY_SEAL ? 2 : 3) && after_drain(r, cause) == expected[i]);
        if (step == MISSING_EXIT) CHECK(tick == 40 + 100 * NS_PER_MS);
        if (step == MISSING_OWNER) CHECK(tick == 70);
        if (step == FIRST_EXIT || step == CUSTODY_EXIT) CHECK(r->value == SIGKILL);
        if (step == LATE_STATUS) CHECK(r->value == 7);
        if (step == REFUSAL) CHECK(r->value == ENOENT);
    }
    /* A peer-first EXIT can race the final empty kqueue poll. */
    step = ONLY_EXEC;
    atomic_fetch_and(&shared.decision, ~7ULL);
    script_limit(500);
    tick = polls = 0;
    r->deadline = 100;
    CHECK(monitor(r, GATE) == TIMED_OUT);
    seal_once(&r->lease, SEALED_AFTER_EXIT);
    CHECK(after_drain(r, TIMED_OUT) == UNCONFIRMED);
    /* Just before and at the tie D wins and permits the final harvest.
     * A strictly earlier corroboration limit forbids that extra read. */
    step = SEAL_NEAR_D;
    for (int delta = -1; delta <= 1; ++delta) {
        for (final_note = 0; final_note <= 1; ++final_note) {
            atomic_fetch_and(&shared.decision, ~7ULL);
            script_limit(15 * NS);
            tick = polls = 0;
            r->deadline = 40 + 100 * NS_PER_MS + delta;
            r->status = 23 << 8;
            int cause = monitor(r, GATE);
            /* A known EXIT already vetoes timeout before drain. A later
             * publication is checked independently by after_drain. */
            if (!final_note || delta > 0) CHECK(cause == UNCONFIRMED);
            int result = after_drain(r, cause);
            CHECK(polls == (delta > 0 ? 3 : 4));
            CHECK(result == (final_note && delta <= 0 ? EXITED : UNCONFIRMED));
            if (result == EXITED) CHECK(r->value == 23);
        }
    }
    for (step = GRACE_BEFORE; step <= GRACE_AFTER; ++step) {
        atomic_fetch_and(&shared.decision, ~7ULL);
        script_limit(15 * NS);
        tick = polls = 0;
        fault = NONE;
        parent_id = OWNER;
        r->deadline = 10 * NS;
        CHECK(monitor(r, GATE) == (step == GRACE_BEFORE ? OWNER_ENDED : UNCONFIRMED));
        CHECK(polls == 3);
    }
    /* Distinct from a queued owner event. The readback itself crosses
     * the limit although the returned batch arrived in time. */
    step = GRACE_BEFORE;
    for (identity_delay = 1; identity_delay <= 3; ++identity_delay) {
        atomic_fetch_and(&shared.decision, ~7ULL);
        script_limit(15 * NS);
        tick = polls = 0;
        fault = NONE;
        parent_id = OWNER;
        CHECK(monitor(r, GATE) == (identity_delay == 1 ? OWNER_ENDED : UNCONFIRMED));
        CHECK(polls == 3);
    }
    identity_delay = 0;
    parent_id = OWNER;
    fault = NONE;
    return 0;
}

int run_cases(void) {
    struct run r = {.primary = PRIMARY, .deadline = 100,
                    .lease = {.uid = 62001, .gid = 62002, .settlement = &shared}};
    int failure = binding_cases();
    if (!failure) failure = pressure(&r.lease);
    if (!failure) failure = verifier_cases(&r.lease);
    if (!failure) failure = release_cases();
    if (!failure) failure = failed_birth_cases();
    if (!failure) failure = signal_probe_cases(&r.lease);
    if (!failure) failure = charge_cases(&r.lease);
    if (!failure) failure = residual_cases(&r.lease);
    if (!failure) failure = recovery_cases(&r.lease);
    if (!failure) failure = owner_cases(&r);
    if (!failure) failure = custody_cases(&r);
    if (!failure) failure = drain_cases(&r.lease);
    if (!failure) failure = expiry_cases(&r);
    if (!failure) failure = diagnostic_cases();
    return failure;
}

#ifndef PTG_REPLAY_OBJECT
int main(void) { return run_cases() != 0; }
#endif
