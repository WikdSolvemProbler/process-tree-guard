// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "helper_startup.h"
#include "bootstrap_wire.h"
#include "native_control.h"

#include <errno.h>
#include <signal.h>
#include <sys/prctl.h>
#include <unistd.h>

void ptg220_helper_drop_startup(struct ptg220_helper_startup *state) {
    ptg220_descriptor_drop(&state->descriptors);
    ptg220_request_close(&state->request);
    for (unsigned int i = 0; i < state->owner_count; ++i) {
        if (state->owners[i] >= 0) (void)close(state->owners[i]);
    }
    if (state->deadline >= 0) (void)close(state->deadline);
    if (state->enrollment.parent >= 0) (void)close(state->enrollment.parent);
    if (state->enrollment.pid_namespace >= 0) (void)close(state->enrollment.pid_namespace);
    state->owner_count = 0;
    state->deadline = -1;
    state->enrollment = (struct ptg220_enrollment){.parent = -1, .pid_namespace = -1};
}

/* A queued stream can bypass the timer wait for every receive. */
static int intake_time(const struct ptg220_helper_startup *state) {
    uint64_t now;
    const int result = ptg220_boottime(&now);
    if (result < 0) return result;
    return now < state->deadline_ns ? 0 : -ETIMEDOUT;
}

/* After the original owner set has been verified, losing any owner
 * cancels a blocked handoff even if A itself has stopped executing. */
static int intake_ready(const struct ptg220_helper_startup *state, unsigned int count) {
    if (!count || count > PTG_OWNER_WATCH_MAX || count > state->owner_count) return -EPROTO;
    struct pollfd fds[2 + PTG_OWNER_WATCH_MAX];
    fds[0] = (struct pollfd){.fd = state->channel, .events = POLLIN};
    fds[1] = (struct pollfd){.fd = state->deadline, .events = POLLIN};
    for (unsigned int i = 0; i < count; ++i) {
        if (state->owners[i] < 0) return -EPROTO;
        fds[2 + i] = (struct pollfd){.fd = state->owners[i], .events = POLLIN};
    }
    const int ready = ptg220_poll(fds, 2 + count, 1);
    if (ready < 0) return ready;
    if (fds[1].revents) return -ETIMEDOUT;
    for (unsigned int i = 0; i < count; ++i)
        if (fds[2 + i].revents) return -ECANCELED;
    return fds[0].revents & POLLIN ? 0 : -EPIPE;
}

static int receive_step(struct ptg220_helper_startup *state, enum ptg220_bootstrap_step step,
                        struct ptg220_bootstrap_message *message) {
    int received;
    for (;;) {
        received = ptg220_bootstrap_receive(state->channel, message);
        if ((received != -EAGAIN && received != -EINTR) || state->deadline < 0) break;
        /* The initial owner transfer is still building an unverified set. */
        const int ready = intake_ready(state, step == PTG220_W_OWNER ? 1 : state->owner_count);
        if (ready == -EINTR) {
            const int budget = intake_time(state);
            if (budget < 0) return budget;
            continue;
        }
        if (ready < 0) return ready;
    }
    return received;
}

static int caller_step(struct ptg220_helper_startup *state, uid_t uid,
                       enum ptg220_bootstrap_step step, struct ptg220_bootstrap_message *message) {
    const int received = receive_step(state, step, message);
    if (received < 0) return received;
    if (message->sender != state->caller || message->real_uid != uid || message->real_gid != getgid() ||
        message->packet.step != (uint32_t)step || message->packet.pid != (uint32_t)getpid() ||
        (step != PTG220_START_H && message->packet.descriptor_count != 0) ||
        (state->deadline_ns != 0 && message->packet.deadline_ns != state->deadline_ns) ||
        ptg220_pidfd_terminal(state->owners[0]) != 0 ||
        ptg220_pidfd_terminal(message->sender_pidfd) != 0 ||
        ptg220_bind_pidfds(state->owners[0], message->sender_pidfd, (uint32_t)state->caller) != 0) {
        ptg220_bootstrap_close(message);
        return -EPROTO;
    }
    return 0;
}

int ptg220_helper_take_intake(int channel, struct ptg220_helper_startup *state,
                              struct ptg220_terminal_timer *terminal) {
    *state = (struct ptg220_helper_startup){
        .channel = channel, .deadline = -1, .enrollment = {.parent = -1, .pid_namespace = -1},
    };
    uid_t uid;
    const int caller = ptg220_bootstrap_creator(channel, &state->caller, &uid);
    if (caller < 0) return caller;
    state->owners[0] = caller;
    state->owner_count = 1;
    struct ptg220_bootstrap_message start;
    int result = caller_step(state, uid, PTG220_START_H, &start);
    if (result < 0) goto done;
    const uint32_t offered_count = (uint32_t)start.packet.payload & UINT32_C(0xffff);
    const uint32_t owner_mode = ((uint32_t)start.packet.payload >> 16) & UINT32_C(0xffff);
    const uint64_t descriptor_count = start.packet.descriptor_count;
    struct ptg220_owner_identity originals[PTG_OWNER_WATCH_MAX];
    originals[0] = start.packet.owner;
    state->deadline_ns = start.packet.deadline_ns;
    if (offered_count < PTG_OWNER_WATCH_MIN || offered_count > PTG_OWNER_WATCH_MAX || owner_mode > 1 ||
        originals[0].pid != (uint32_t)state->caller ||
        (start.packet.payload >> 32) != 0 || getppid() != state->caller || start.birth_pidfd >= 0 ||
        uid != getuid() || uid == 0) result = -EPROTO;
    ptg220_bootstrap_close(&start);
    if (result < 0) goto done;
    result = ptg220_validate_invocation_deadline(state->deadline_ns);
    if (result < 0) goto done;
    state->deadline = ptg220_deadline_fd(state->deadline_ns);
    if (state->deadline < 0) {
        result = state->deadline;
        goto done;
    }
    struct rlimit descriptor_limit;
    if (getrlimit(RLIMIT_NOFILE, &descriptor_limit) < 0) {
        result = -errno;
        goto done;
    }
    if (descriptor_count > descriptor_limit.rlim_cur) {
        result = -EOVERFLOW;
        goto done;
    }

    enum { check_interval = 64 };
    for (unsigned int i = 1; i < offered_count; ++i) {
        if (i % check_interval == 0 && (result = intake_time(state)) < 0) goto done;
        struct ptg220_bootstrap_message authority;
        result = caller_step(state, uid, PTG220_W_OWNER, &authority);
        if (result < 0) goto done;
        if (authority.packet.payload != i || authority.birth_pidfd < 0 ||
            ptg220_pidfd_terminal(authority.birth_pidfd) != 0) result = -EPROTO;
        if (result == 0) {
            state->owners[state->owner_count++] = authority.birth_pidfd;
            originals[i] = authority.packet.owner;
            authority.birth_pidfd = -1;
        }
        ptg220_bootstrap_close(&authority);
        if (result < 0) goto done;
    }
    result = intake_time(state);
    if (result < 0) goto done;
    result = ptg220_verify_owners(state->owners, originals, state->owner_count, owner_mode);
    if (result < 0) goto done;

    result = intake_time(state);
    if (result < 0) goto done;
    struct ptg220_bootstrap_message immutable;
    result = caller_step(state, uid, PTG220_W_REQUEST, &immutable);
    if (result < 0) goto done;
    result = immutable.birth_pidfd >= 0 && immutable.packet.payload == 0
        ? ptg220_request_read(immutable.birth_pidfd, &state->request) : -EPROTO;
    ptg220_bootstrap_close(&immutable);
    if (result < 0) goto done;
    unsigned int open_stdio = 0;
    for (uint64_t i = 0; i < descriptor_count; ++i) {
        if (i % check_interval == 0 && (result = intake_time(state)) < 0) goto done;
        struct ptg220_bootstrap_message descriptor;
        result = caller_step(state, uid, PTG220_W_DESCRIPTOR, &descriptor);
        if (result < 0) goto done;
        if (descriptor.packet.payload > INT32_MAX || descriptor.birth_pidfd < 0) result = -EPROTO;
        else result = ptg220_descriptor_take(&state->descriptors, (int)descriptor.packet.payload,
                                               descriptor.birth_pidfd);
        if (result == 0) {
            descriptor.birth_pidfd = -1;
            if (descriptor.packet.payload <= 2) open_stdio |= 1U << descriptor.packet.payload;
        }
        ptg220_bootstrap_close(&descriptor);
        if (result < 0) goto done;
    }
    if ((7U ^ open_stdio) != state->request.closed_stdio) {
        result = -ESTALE;
        goto done;
    }

    result = intake_time(state);
    if (result < 0) goto done;
    int parent_signal = -1;
    if (prctl(PR_GET_PDEATHSIG, &parent_signal, 0L, 0L, 0L) < 0) {
        result = -errno;
        goto done;
    }
    if (parent_signal != 0) {
        result = -EPERM;
        goto done;
    }
    result = ptg220_read_enrollment(state->deadline_ns, &state->enrollment);
    if (result == 0) result = ptg220_verify_inherited_security(&state->request);
    if (result == 0) result = ptg220_restrict_privileged_helper(&state->original_ids);
    if (result == 0) result = ptg220_restore_soft_stack(&state->request.stack);
    const uint64_t hard = state->deadline_ns + PTG220_SETTLEMENT_NS;
    if (result == 0) result = ptg220_arm_terminal_timer(terminal, hard);
    if (result == 0) result = ptg220_separate_helper_ids();
    if (result < 0) goto done;
    const struct ptg220_bootstrap_packet ready = {
        .version = 1, .step = PTG220_H_READY, .pid = (uint32_t)getpid(),
        .deadline_ns = state->deadline_ns, .cutoff_ns = hard,
    };
    result = ptg220_bootstrap_send(channel, &ready, -1);
    if (result == 0) {
        struct ptg220_bootstrap_message commit;
        result = caller_step(state, uid, PTG220_COMMIT_H, &commit);
        if (result == 0) {
            if (getppid() != state->caller ||
                ptg220_settlement_packet(&commit, PTG220_COMMIT_H, getpid(), state->deadline_ns, 0) < 0) {
                result = -EPROTO;
            }
            ptg220_bootstrap_close(&commit);
        }
    }
    if (result == 0) result = intake_time(state);
    if (result == 0) result = ptg220_verify_owners(state->owners, originals, state->owner_count, owner_mode);
    if (result == 0) result = intake_time(state);

done:
    if (result < 0) ptg220_helper_drop_startup(state);
    return result;
}
