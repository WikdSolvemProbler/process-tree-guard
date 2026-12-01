// SPDX-License-Identifier: Apache-2.0
#ifndef PTG220_BOOTSTRAP_H
#define PTG220_BOOTSTRAP_H

#include "native_control.h"
#include "owners.h"
#include "descriptors.h"

struct ptg220_bootstrap {
    uint64_t deadline_ns;
    struct ptg220_birth intake;
    int channel;
    int deadline;
    const int *owners;
    unsigned int owner_count;
    int spawn_attempted;
    int commit_attempted;
    int enrollment_refusal_errno;
    int granted;
};

/* A owns the direct H birth. No payload admission precedes a verified H. */
int ptg220_bootstrap_begin(uint64_t deadline_ns, const int *owner_pidfds, unsigned int owner_count,
                           const struct ptg220_owner_identity *owners, unsigned int owner_mode,
                           int immutable_request, const struct ptg220_descriptors *descriptors,
                           int caller_settlement_timer, struct ptg220_bootstrap *state);
int ptg220_bootstrap_commit(struct ptg220_bootstrap *state);

#endif
