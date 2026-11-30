// SPDX-License-Identifier: Apache-2.0
#ifndef PTG220_BOOTSTRAP_RAW_H
#define PTG220_BOOTSTRAP_RAW_H

#include "native_control.h"
#include <stddef.h>

struct ptg220_bootstrap_child {
    uint64_t deadline_ns;
    pid_t caller;
    int caller_pidfd;
    int parent_control;
    int child_control;
    int parent_timer;
    int parent_settlement_timer;
    int image;
    void *stack;
    size_t stack_size;
};

/* Only the original A returns. Its direct H child uses the raw exec path. */
int ptg220_bootstrap_spawn(struct ptg220_birth *intake, const struct ptg220_bootstrap_child *child);

#endif
