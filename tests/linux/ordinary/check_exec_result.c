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
    assert(close(fd) == 0);

    const struct ptg220_evidence current = {.version = PTG220_EVIDENCE_VERSION, .natural_exec_errno = ENOENT};
    fd = ptg220_evidence_seal(&current);
    assert(fd >= 0);
    assert(ptg220_evidence_read(fd, &decoded) == 0 && decoded.natural_exec_errno == ENOENT);
    assert(close(fd) == 0);
    return 0;
}
