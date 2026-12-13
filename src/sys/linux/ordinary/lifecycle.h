// SPDX-License-Identifier: Apache-2.0
#ifndef PTG220_LIFECYCLE_H
#define PTG220_LIFECYCLE_H

#include "helper_startup.h"
#include "native_control.h"
#include "owners.h"
#include "evidence.h"
#include "lease.h"

enum ptg220_outcome {
    PTG220_UNCONFIRMED = 0,
    PTG220_EXITED = 1,
    PTG220_SIGNALED = 2,
    PTG220_TIMED_OUT = 3,
    PTG220_OWNER_ENDED = 4,
    PTG220_EXEC_REFUSED = 5,
    /* Local caller failure only. The helper wire accepts outcomes 1 through 5. */
    PTG220_NOT_STARTED = 6,
};

static inline int ptg220_stop_matches_result(uint32_t cause, int32_t natural_exec_errno,
                                            uint64_t outcome, uint32_t value) {
    /* A natural stop may be refined by the payload wait or exec result. */
    switch (outcome) {
        case PTG220_EXITED:
        case PTG220_SIGNALED:
            return cause == PTG220_EXITED && natural_exec_errno == 0;
        case PTG220_EXEC_REFUSED:
            return cause == PTG220_EXITED && natural_exec_errno > 0 &&
                (uint32_t)natural_exec_errno == value;
        case PTG220_TIMED_OUT:
        case PTG220_OWNER_ENDED:
            return cause == outcome && natural_exec_errno == 0 && value == 0;
        default:
            return 0;
    }
}

/* Stage 1 is the last point before execve. This records an attempt,
 * never a promise that the application reached its first instruction. */
static inline int ptg220_timeout_attempted(unsigned int stage) {
    return stage == 1;
}

/* Recovery budgets are subdivisions of the original settlement window.
 * No milestone can move either the payload deadline or the final cutoff. */
#define PTG220_INSPECTION_NS UINT64_C(50000000)
static inline uint64_t ptg220_recovery_at(uint64_t cutoff, int stopped) {
    if (cutoff < PTG220_SETTLEMENT_NS) return 0;
    return stopped ? cutoff - PTG220_SETTLEMENT_NS / 4
                   : cutoff - PTG220_SETTLEMENT_NS + PTG220_INSPECTION_NS;
}

/* Private predicates shared by the controllers and native consistency tests. */
enum ptg220_outcome ptg220_deadline_snapshot(const struct pollfd *fds, unsigned int owners);
int ptg220_valid_intake(const struct ptg220_evidence *evidence, pid_t intake_pid, uint64_t outcome, uint32_t value);
int ptg220_valid_scope(const struct ptg220_evidence *evidence,
                       const struct ptg220_caller_retirement *retirement,
                       uint64_t outcome, uint32_t value);

struct ptg220_result {
    enum ptg220_outcome outcome;
    int value;
    int guard_errno;
    struct ptg_wait_frame worker_wait;
    int evidence_fd;
};

_Static_assert(sizeof(struct ptg220_result) == 56, "private Rust/C result ABI");

struct scope;

struct ptg220_intake {
    struct ptg220_helper_startup *startup;
    struct scope *scope;
    struct ptg220_terminal_timer *terminal;
    struct ptg220_birth self;
    int watchdog_attempted;
    struct ptg220_birth boundary;
    struct ptg220_birth watchdog;
    struct ptg220_birth reaper;
    struct ptg220_birth payload;
    struct ptg220_leaf rescue;
    uint64_t stop_pending;
    int boundary_control;
    int watchdog_control;
    int watchdog_custody;
    int reaper_custody;
    int hard;
    int inspection;
    int notification;
    int join_timer;
    int children;
    int watch_notification;
    int watch_watchdog;
    int watch_reaper;
    uint64_t next_inspection;
    uint64_t cutoff;
    uint64_t timer_verified_ns;
    int cutoff_failure;
};

static inline int ptg220_matches_custody(const struct ptg220_intake *h, const struct ptg220_evidence *e) {
    return h->payload.pidfd >= 0 && h->rescue.kill >= 0 &&
        h->payload.pid == e->payload.expected_pid &&
        h->rescue.identity.inode == e->leaf_inode && h->rescue.identity.mount == e->leaf_mount;
}

int ptg220_supervise(struct ptg220_helper_startup *startup, struct ptg220_terminal_timer *terminal);
int ptg220_coordinate(struct ptg220_intake *intake, int startup_status);
int ptg220_recheck_result(int channel, uint64_t limit, short *events);
int ptg220_intake_poll(struct ptg220_intake *intake, int channel, int peer, uint64_t phase_limit,
                       short *channel_events);
int ptg220_intake_hold_reaper(struct ptg220_intake *intake);
struct ptg220_bootstrap_message;
int ptg220_intake_hold_object(struct ptg220_intake *intake, struct ptg220_bootstrap_message *msg);
void ptg220_intake_recover(struct ptg220_intake *intake, uint64_t cutoff);
void ptg220_intake_abort(struct ptg220_intake *intake, uint64_t *cutoff);
int ptg220_intake_drain(struct ptg220_intake *intake, uint64_t cutoff,
                        struct ptg220_wait_record *empty);

/* Native private entry consumed after OriginalInvocation capture. */
int ptg220_run(const char *path, char *const argv[], char *const envp[],
               uint64_t deadline_ns, const int *original_owner_pidfds, unsigned int owner_count,
               const struct ptg220_owner_identity *originals, unsigned int owner_mode,
               struct ptg220_result *result);

#endif
