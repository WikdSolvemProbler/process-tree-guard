// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "evidence.h"

#include <errno.h>
#include <fcntl.h>
#include <linux/memfd.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

static const int seals = F_SEAL_SEAL | F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_WRITE;

int ptg220_evidence_seal(const struct ptg220_evidence *evidence) {
    const int fd = (int)syscall(SYS_memfd_create, "ptg-ordinary-native-receipt",
                                MFD_CLOEXEC | MFD_ALLOW_SEALING);
    if (fd < 0) return -errno;
    const ssize_t bytes = write(fd, evidence, sizeof(*evidence));
    int result = bytes < 0 ? -errno : bytes == (ssize_t)sizeof(*evidence) ? 0 : -EIO;
    if (result == 0 && fcntl(fd, F_ADD_SEALS, seals) < 0) result = -errno;
    if (result == 0) return fd;
    (void)close(fd);
    return result;
}

int ptg220_evidence_read(int fd, struct ptg220_evidence *evidence) {
    const int present = fcntl(fd, F_GET_SEALS);
    if (present < 0) return -errno;
    if ((present & seals) != seals) return -EPROTO;
    struct stat status;
    if (fstat(fd, &status) < 0) return -errno;
    if (!S_ISREG(status.st_mode) || status.st_size != (off_t)sizeof(*evidence)) return -EPROTO;
    const ssize_t bytes = pread(fd, evidence, sizeof(*evidence), 0);
    if (bytes < 0) return -errno;
    if (bytes != (ssize_t)sizeof(*evidence) || evidence->version != PTG220_EVIDENCE_VERSION) return -EPROTO;
    return 0;
}

int ptg220_failure_read(int fd, int error, struct ptg220_failure_details *out) {
    struct ptg220_evidence e;
    if (!out || error <= 0) return -EINVAL;
    int rc = ptg220_evidence_read(fd, &e);
    if (rc < 0) return rc;
    if (e.final_error != error) return -EPROTO;
    const struct ptg220_native_action *watchdog = &e.controller_stop[0].kill;
    const struct ptg220_native_action *reaper = &e.controller_stop[1].kill;
    *out = (struct ptg220_failure_details){
        .retirement_stage = e.caller_retirement.failure.stage,
        .watchdog_stage = e.watchdog_failure.stage,
        .intake_stage = e.intake_failure.stage,
        .watchdog_error = e.watchdog_error,
        .drain_error = e.caller_drain_error,
        .reaper_stop = reaper->called,
        .removal = e.retire.called,
        .fence_reaper = e.fence_reaper.called,
        .post_adoption_stop = e.stop_after_reaper.called,
        .reaper_stop_errno = reaper->native_errno,
        .removal_errno = e.retire.native_errno,
        .watchdog_stop = watchdog->called,
        .watchdog_stop_errno = watchdog->native_errno,
    };
    return 0;
}
