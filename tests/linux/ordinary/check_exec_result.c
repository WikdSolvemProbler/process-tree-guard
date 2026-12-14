// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "lifecycle.h"

#include <assert.h>
#include <errno.h>
#include <signal.h>
#include <unistd.h>

int main(void) {
    /* Both a natural exit 125 and a refused exec can end with wait status 125. */
    assert(ptg220_stop_matches_result(PTG220_EXITED, 0, PTG220_EXITED, 125));
    assert(!ptg220_stop_matches_result(PTG220_EXITED, 0, PTG220_EXEC_REFUSED, ENOENT));
    assert(!ptg220_stop_matches_result(PTG220_EXITED, ENOENT, PTG220_EXITED, 125));
    assert(ptg220_stop_matches_result(PTG220_EXITED, ENOENT, PTG220_EXEC_REFUSED, ENOENT));
    assert(ptg220_stop_matches_result(PTG220_EXITED, EACCES, PTG220_EXEC_REFUSED, EACCES));
    assert(!ptg220_stop_matches_result(PTG220_EXITED, ENOENT, PTG220_EXEC_REFUSED, EACCES));
    assert(!ptg220_stop_matches_result(PTG220_EXITED, -1, PTG220_EXEC_REFUSED, UINT32_MAX));
    assert(ptg220_stop_matches_result(PTG220_EXITED, 0, PTG220_SIGNALED, SIGTERM));
    assert(!ptg220_stop_matches_result(PTG220_EXITED, EACCES, PTG220_SIGNALED, SIGTERM));

    assert(ptg220_stop_matches_result(PTG220_TIMED_OUT, 0, PTG220_TIMED_OUT, 0));
    assert(ptg220_stop_matches_result(PTG220_OWNER_ENDED, 0, PTG220_OWNER_ENDED, 0));
    assert(!ptg220_stop_matches_result(PTG220_TIMED_OUT, ENOENT, PTG220_TIMED_OUT, 0));
    assert(!ptg220_stop_matches_result(PTG220_OWNER_ENDED, EACCES, PTG220_OWNER_ENDED, 0));
    assert(!ptg220_stop_matches_result(PTG220_TIMED_OUT, 0, PTG220_EXITED, 124));
    assert(!ptg220_stop_matches_result(PTG220_OWNER_ENDED, 0, PTG220_OWNER_ENDED, 1));

    /* Earlier records have the same size and cannot supply the errno evidence. */
    struct ptg220_evidence old = {.version = 3};
    struct ptg220_evidence decoded;
    int fd = ptg220_evidence_seal(&old);
    assert(fd >= 0);
    assert(ptg220_evidence_read(fd, &decoded) == -EPROTO);
    struct ptg220_failure_details details;
    assert(ptg220_failure_read(fd, EIO, &details) == -EPROTO);
    assert(close(fd) == 0);

    const struct ptg220_evidence current = {.version = PTG220_EVIDENCE_VERSION, .natural_exec_errno = ENOENT};
    fd = ptg220_evidence_seal(&current);
    assert(fd >= 0);
    assert(ptg220_evidence_read(fd, &decoded) == 0 && decoded.natural_exec_errno == ENOENT);
    assert(close(fd) == 0);
    struct ptg220_evidence bad = {.version = PTG220_EVIDENCE_VERSION, .final_error = EIO};
    const uint32_t stages[] = {
        PTG220_FAILURE_A_INTAKE_JOIN, PTG220_FAILURE_H_CUTOFF_TRANSFER,
        PTG220_FAILURE_A_BOOTSTRAP_BEGIN, PTG220_FAILURE_A_BOOTSTRAP_COMMIT,
    };
    assert(stages[0] == 23 && stages[1] == 24 && stages[2] == 26 && stages[3] == 27);
    for (unsigned i = 0; i < sizeof(stages) / sizeof(stages[0]); ++i) {
        const uint32_t watchdog = i & 1u, reaper = i >> 1;
        bad.intake_failure.stage = stages[i];
        bad.stop_after_reaper.called = !reaper;
        bad.controller_stop[0].kill.called = watchdog;
        bad.controller_stop[0].kill.native_errno = watchdog ? ENOMEM : 0;
        bad.controller_stop[1].kill.called = reaper;
        bad.controller_stop[1].kill.native_errno = reaper ? EIO : 0;
        fd = ptg220_evidence_seal(&bad);
        assert(fd >= 0);
        assert(ptg220_failure_read(fd, 0, &details) == -EINVAL);
        assert(ptg220_failure_read(fd, ECHILD, &details) == -EPROTO);
        assert(ptg220_failure_read(fd, EIO, &details) == 0);
        assert(details.intake_stage == bad.intake_failure.stage);
        assert(details.watchdog_stop == watchdog && details.watchdog_stop_errno == (watchdog ? ENOMEM : 0));
        assert(details.reaper_stop == reaper && details.reaper_stop_errno == (reaper ? EIO : 0));
        assert(details.post_adoption_stop == !reaper && !details.fence_reaper);
        assert(!details.removal && !details.watchdog_stage && !details.retirement_stage);
        assert(close(fd) == 0);
    }
    return 0;
}
