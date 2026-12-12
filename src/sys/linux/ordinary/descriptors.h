// SPDX-License-Identifier: Apache-2.0
#ifndef PTG220_DESCRIPTORS_H
#define PTG220_DESCRIPTORS_H

#include <stddef.h>
#include <stdint.h>

struct ptg220_descriptor {
    int target;
    int held;
};

struct ptg220_descriptors {
    struct ptg220_descriptor *entries;
    size_t count;
    size_t capacity;
    int borrowed; /* Only the stable caller table is borrowed. */
};

/* The single-threaded caller retains its descriptor table through transmission.
   Capture borrows the original numbers and checks CLOCK_BOOTTIME between batches.
   Only helper-side take transfers descriptor ownership on success. */
int ptg220_descriptor_capture(struct ptg220_descriptors *set, uint64_t deadline_ns);
int ptg220_descriptor_take(struct ptg220_descriptors *set, int target, int held);
int ptg220_descriptor_restore(struct ptg220_descriptors *set);
void ptg220_descriptor_drop(struct ptg220_descriptors *set);

#endif
