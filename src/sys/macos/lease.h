// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

#ifndef PTG_MACOS_LEASE_H
#define PTG_MACOS_LEASE_H

#include <stddef.h>
#include <stdint.h>
#include <sys/types.h>

/* Research only. Requires an exclusive, externally credential-confined
 * account namespace. This cap changes workload behavior. */
#define PTG_MAC_LIMIT 8
#define PTG_MAC_MAX_OWNERS 248

struct ptg_mac_owner {
    pid_t pid, parent;
    uint64_t sec, usec;
};

typedef struct ptg_reserves {
    pid_t child[PTG_MAC_LIMIT + 1];
    int gate[PTG_MAC_LIMIT + 1];
} ptg_reserves;

/* Reporting only. No strings from callers, the environment or the
 * filesystem. No field in this summary authorizes lease release. */
struct ptg_mac_diagnostic {
    unsigned char stage[24];
    uint32_t claim_created, claim_unlinked, rollback_failed, rescue_attempted;
    uint32_t missing_count_wait, primary_pending, custodian_pending;
    /* Provisional monitor outcome only. Never substitutes for an exact wait. */
    uint32_t requested, drain_failed;
};
_Static_assert(sizeof(struct ptg_mac_diagnostic) == 60, "private CLI failure layout");

typedef struct ptg_lease {
    uid_t uid;
    gid_t gid;
    int dirfd, lockfd, claimfd;
    dev_t claim_device;
    ino_t claim_inode;
    pid_t custodian;
    int trigger;
    int claimed;
    ptg_reserves backup;
    /* Immutable snapshot in the supervisor and its private fork copy. */
    const struct ptg_mac_owner *owners;
    size_t owner_count;
    struct ptg_verifier *verifiers;
    struct ptg_settlement *settlement;
    struct ptg_mac_diagnostic diagnostic;
} ptg_lease;

/* Preserve the first reported phase even when rollback also fails. */
static inline void ptg_mac_failure(ptg_lease *l, const char *stage) {
    if (l->diagnostic.stage[0]) return;
    for (size_t i = 0; i + 1 < sizeof l->diagnostic.stage && stage[i]; ++i)
        l->diagnostic.stage[i] = (unsigned char)stage[i];
}

/* Single-threaded root supervisor, valid stdio, normal SIGCHLD disposition.
 * Deadlines are absolute CLOCK_MONOTONIC nanoseconds. Failed open self-closes.
 * Status functions return zero or -1. A failed identity check may leave errno unchanged. */
int ptg_lease_open(ptg_lease *lease, uint64_t until_ns,
                   const struct ptg_mac_owner *owners, size_t count);
int ptg_arm_custody_owners(const ptg_lease *lease, int queue, pid_t supervisor,
                           pid_t primary, uint64_t until_ns);

/* Monotone reservation, required before the sole trusted stub fork. */
int ptg_lease_reserve_stub(const ptg_lease *lease);
/* Trusted, forked payload stub only. Drop before processing any caller input.
 * Closes internal lease descriptors, sets both NPROC limits and changes IDs. */
int ptg_lease_drop(const ptg_lease *lease);
/* The authorization check is monotone. The trusted stub alone consumes
 * its read-only mapping at the last gate and unmaps it before exec. */
int ptg_lease_check_launch(const ptg_lease *lease);
/* Boolean observation only. Never a launch or settlement permission. */
int ptg_lease_exit_before_drain(const ptg_lease *lease);
/* A peer exit seal needs a matching supervisor observation, even at D. */
int ptg_lease_exit_wake(const ptg_lease *lease);
/* A custodian owner wake vetoes any conflicting supervisor result. */
int ptg_lease_owner_wake(const ptg_lease *lease);
/* A general drain, distinct from owner and original-exit notifications. */
int ptg_lease_drain_wake(const ptg_lease *lease);
uint64_t ptg_lease_monitor_limit(const ptg_lease *lease, uint64_t now, uint64_t limit);
int ptg_lease_finish_gate(const ptg_lease *lease);
/* While the direct child is blocked waiting for GO, bracket its UID charge. */
int ptg_lease_confirm_stub(const ptg_lease *lease, pid_t child, uint64_t until_ns);
/* Watch readability or EOF. After successful open, either signals a stop. */
int ptg_lease_watch_fd(const ptg_lease *lease);
/* Parked helpers must remain available until a drain starts. */
int ptg_lease_healthy(const ptg_lease *lease);
int ptg_lease_close_except(const int *keep, size_t n);

/* On entry *primary is the supervisor's unreaped child, or zero if already
 * waited or never created. On reap, save status and set *primary to zero.
 * Call exactly once after successful open, even if payload setup failed.
 * On success *until_ns contains the final shared settlement cutoff. */
int ptg_lease_drain(ptg_lease *lease, uint64_t *until_ns,
                    pid_t *primary, int *status);

/* Close descriptors. Never clears a quarantine. */
void ptg_lease_close(ptg_lease *lease);

#endif
