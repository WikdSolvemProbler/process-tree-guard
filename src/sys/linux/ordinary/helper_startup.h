// SPDX-License-Identifier: Apache-2.0
#ifndef PTG220_HELPER_STARTUP_H
#define PTG220_HELPER_STARTUP_H

#include "credentials.h"
#include "native_control.h"
#include "enrollment.h"
#include "owner_watch.h"
#include "request.h"
#include "descriptors.h"
#include <stdint.h>

struct ptg220_helper_startup {
    int channel;
    int owners[PTG_OWNER_WATCH_MAX];
    unsigned int owner_count;
    pid_t caller;
    uint64_t deadline_ns;
    int deadline;
    struct ptg220_birth intake;
    struct ptg220_birth boundary;
    int custody;
    int reaper_custody;
    int notification;
    struct ptg220_enrollment enrollment;
    struct ptg220_ids original_ids;
    struct ptg220_request request;
    struct ptg220_descriptors descriptors;
};

/* Success authenticates ordinary A and installs H\x27s first native bound. */
int ptg220_helper_take_intake(int channel, struct ptg220_helper_startup *state, struct ptg220_terminal_timer *terminal);
void ptg220_helper_drop_startup(struct ptg220_helper_startup *state);

#endif
