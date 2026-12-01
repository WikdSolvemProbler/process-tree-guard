// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "bootstrap.h"
#include "bootstrap_raw.h"
#include "bootstrap_steps.h"
#include "enrollment.h"
#include "native_syscall.h"

#include <errno.h>
#include <signal.h>
#include <stddef.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <unistd.h>

static void close_fd(int fd) {
    if (fd >= 0) (void)native(SYS_close, fd, 0, 0, 0, 0);
}

static int send_h(struct ptg220_bootstrap *state, const struct ptg220_bootstrap_packet *packet,
                  int attachment) {
    for (;;) {
        const int sent = ptg220_bootstrap_send(state->channel, packet, attachment);
        if (sent != -EAGAIN && sent != -EINTR) return sent;
        struct pollfd fds[PTG_OWNER_WATCH_MAX + 3] = {
            {.fd = state->channel, .events = POLLOUT},
            {.fd = state->intake.pidfd, .events = POLLIN}, {.fd = state->deadline, .events = POLLIN},
        };
        for (unsigned int i = 0; i < state->owner_count; ++i) {
            fds[i + 3] = (struct pollfd){.fd = state->owners[i], .events = POLLIN};
        }
        const int ready = ptg220_poll(fds, state->owner_count + 3, 1);
        if (ready == -EINTR) continue;
        if (ready < 0) return ready;
        if (fds[1].revents) return -ECHILD;
        if (fds[2].revents) return -ETIMEDOUT;
        for (unsigned int i = 0; i < state->owner_count; ++i) {
            if (fds[i + 3].revents) return -ECANCELED;
        }
        if (fds[0].revents != POLLOUT) return -EPIPE;
    }
}

/* The newborns cannot depend on the application's stack or TLS mappings. The
   private allocation has a read-only context and one guarded raw stack. */
static int prepare_child(const struct ptg220_bootstrap_child *input, void **allocation,
                         size_t *length, const struct ptg220_bootstrap_child **child) {
    const size_t stack_size = 64 * 1024;
    const long native_page = sysconf(_SC_PAGESIZE);
    if (native_page <= 0 || native_page > (long)stack_size) return -ENOTSUP;
    const size_t page = (size_t)native_page;
    if (sizeof(*input) > page || stack_size % page != 0) return -ENOTSUP;
    const size_t size = 3 * page + stack_size;
    unsigned char *base = mmap(NULL, size, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_STACK,
                               -1, 0);
    if (base == MAP_FAILED) return -errno;
    *allocation = base;
    *length = size;
    struct ptg220_bootstrap_child *context = (void *)base;
    unsigned char *stack = base + 2 * page;
    if (mprotect(base, page, PROT_READ | PROT_WRITE) < 0 ||
        mprotect(stack, stack_size, PROT_READ | PROT_WRITE) < 0) return -errno;
    *context = *input;
    context->stack = stack;
    context->stack_size = stack_size;
    if (mprotect(base, page, PROT_READ) < 0) return -errno;
    *child = context;
    return 0;
}

int ptg220_bootstrap_begin(uint64_t deadline_ns, const int *owner_pidfds, unsigned int owner_count,
                           const struct ptg220_owner_identity *owners, unsigned int owner_mode,
                           int immutable_request, const struct ptg220_descriptors *descriptors,
                           int caller_settlement_timer, struct ptg220_bootstrap *state) {
    *state = (struct ptg220_bootstrap){
        .deadline_ns = deadline_ns, .owners = owner_pidfds, .owner_count = owner_count,
        .intake = {.pidfd = -1}, .channel = -1, .deadline = -1,
    };
    if (owner_pidfds == NULL || owners == NULL || owner_count < PTG_OWNER_WATCH_MIN ||
        owner_count > PTG_OWNER_WATCH_MAX || descriptors == NULL ||
        deadline_ns > UINT64_MAX - PTG220_SETTLEMENT_NS || immutable_request < 0 ||
        caller_settlement_timer < 0) return -EINVAL;
    const int caller = ptg220_caller_preflight();
    if (caller < 0) return caller;
    const int verified = ptg220_verify_owners(owner_pidfds, owners, owner_count, owner_mode);
    if (verified < 0) return verified;
    for (unsigned int i = 0; i < owner_count; ++i) {
        const int terminal = ptg220_pidfd_terminal(owner_pidfds[i]);
        if (terminal != 0) return terminal < 0 ? terminal : -ECANCELED;
    }
    int status = ptg220_validate_invocation_deadline(deadline_ns);
    if (status < 0) return status;
    const pid_t a = (pid_t)native(SYS_getpid, 0, 0, 0, 0, 0);
    if ((uint32_t)a != owners[0].pid) return -EPROTO;
    int channel[2] = {-1, -1};
    const int image = ptg220_open_fixed_helper();
    if (image < 0) return image;
    const int timer = ptg220_deadline_fd(deadline_ns);
    status = timer < 0 ? timer : ptg220_bootstrap_pair(channel);
    if (status == 0 && channel[1] < 3) status = -ENOTSUP;
    void *child_allocation = NULL;
    size_t child_bytes = 0;
    const struct ptg220_bootstrap_child *child = NULL;
    if (status == 0) {
        const struct ptg220_bootstrap_child context = {
            .deadline_ns = deadline_ns, .caller = a, .caller_pidfd = owner_pidfds[0],
            .image = image, .parent_control = channel[0], .child_control = channel[1],
            .parent_timer = timer, .parent_settlement_timer = caller_settlement_timer,
        };
        status = prepare_child(&context, &child_allocation, &child_bytes, &child);
    }
    const uint64_t blocked = UINT64_MAX & ~(UINT64_C(1) << (SIGKILL - 1)) &
        ~(UINT64_C(1) << (SIGSTOP - 1));
    uint64_t original_mask = 0;
    int masked = 0;
    if (status == 0) {
        const long changed = native(SYS_rt_sigprocmask, SIG_SETMASK, (long)&blocked,
                                     (long)&original_mask, sizeof(blocked), 0);
        if (changed < 0) status = (int)changed;
        else masked = 1;
    }
    if (status == 0) {
        /* From this point, a failure alone cannot establish that no child was born. */
        state->spawn_attempted = 1;
        status = ptg220_bootstrap_spawn(&state->intake, child);
    }
    long restoration = 0;
    if (masked) restoration = native(SYS_rt_sigprocmask, SIG_SETMASK, (long)&original_mask,
                                     0, sizeof(original_mask), 0);
    const int unmap_error = child_bytes != 0 && munmap(child_allocation, child_bytes) < 0 ? errno : 0;
    close_fd(image);
    close_fd(channel[1]);
    if (status < 0 || state->intake.pidfd < 0) {
        close_fd(timer);
        close_fd(channel[0]);
        return status < 0 ? status : -EPROTO;
    }
    state->channel = channel[0];
    state->deadline = timer;
    if (restoration < 0) return (int)restoration;
    if (unmap_error != 0) return -unmap_error;

    struct ptg220_bootstrap_packet start = {
        .version = 1, .step = PTG220_START_H, .pid = (uint32_t)state->intake.pid,
        .deadline_ns = deadline_ns, .payload = ((uint64_t)owner_mode << 16) | owner_count,
        .owner = owners[0], .descriptor_count = descriptors->count,
    };
    status = send_h(state, &start, -1);
    start.descriptor_count = 0;
    for (unsigned int i = 1; status == 0 && i < owner_count; ++i) {
        start.step = PTG220_W_OWNER;
        start.payload = i;
        start.owner = owners[i];
        status = send_h(state, &start, owner_pidfds[i]);
    }
    if (status == 0) {
        start.step = PTG220_W_REQUEST;
        start.payload = 0;
        start.owner = (struct ptg220_owner_identity){0};
        status = send_h(state, &start, immutable_request);
    }
    for (size_t i = 0; status == 0 && i < descriptors->count; ++i) {
        start.step = PTG220_W_DESCRIPTOR;
        start.payload = (unsigned int)descriptors->entries[i].target;
        status = send_h(state, &start, descriptors->entries[i].held);
    }
    return status;
}

int ptg220_bootstrap_commit(struct ptg220_bootstrap *state) {
    struct ptg220_bootstrap_message ready;
    int status = receive_intake_startup(state->channel, state->deadline, state->owners,
                                        state->owner_count, state->deadline_ns, &ready);
    if (status < 0) return status;
    if (ready.packet.step == PTG220_H_ENROLLMENT_REFUSAL) {
        status = ptg220_authenticate_sender(&ready, &state->intake, getuid(), getgid());
        const uint64_t reported = ready.packet.payload;
        ready.packet.payload = 0;
        if (status == 0 && (reported != EXDEV ||
            ptg220_settlement_packet(&ready, PTG220_H_ENROLLMENT_REFUSAL, state->intake.pid,
                                     state->deadline_ns, 0) < 0)) status = -EPROTO;
        ptg220_bootstrap_close(&ready);
        if (status < 0) return status;
        uint64_t observed;
        status = ptg220_boottime(&observed);
        if (status < 0) return status;
        if (observed >= state->deadline_ns) return -ETIMEDOUT;
        state->enrollment_refusal_errno = (int)reported;
        return -(int)reported;
    }
    status = ptg220_authenticate_sender(&ready, &state->intake, 0, getgid());
    if (status == 0) status = ptg220_settlement_packet(&ready, PTG220_H_READY,
        state->intake.pid, state->deadline_ns, state->deadline_ns + PTG220_SETTLEMENT_NS);
    ptg220_bootstrap_close(&ready);
    if (status < 0) return status;
    state->commit_attempted = 1;
    status = send_step(state->channel, state->deadline_ns, PTG220_COMMIT_H, state->intake.pid, -1);
    if (status == 0) state->granted = 1;
    return status;
}
