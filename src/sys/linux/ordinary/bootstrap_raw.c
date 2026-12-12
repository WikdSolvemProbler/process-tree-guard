// SPDX-License-Identifier: Apache-2.0
#define _GNU_SOURCE
#include "bootstrap_raw.h"
#include "bootstrap_steps.h"

#if __STDC_HOSTED__ || defined(__SSP__) || defined(__SSP_ALL__) || \
    defined(__SSP_STRONG__) || defined(__SSP_EXPLICIT__)
#error "The caller-derived bootstrap requires its reviewed freestanding flags"
#endif

static _Noreturn void leave(int status) {
    (void)native(SYS_exit_group, status, 0, 0, 0, 0);
    __builtin_trap();
}

static int exec_fixed_helper(int held_image, int control) {
    if (held_image < 0 || control < 3 || held_image == control) return -EBADF;
    const long image_flags = native(SYS_fcntl, held_image, F_GETFD, 0, 0, 0);
    if (image_flags < 0) return (int)image_flags;
    const long control_flags = native(SYS_fcntl, control, F_GETFD, 0, 0, 0);
    if (control_flags < 0) return (int)control_flags;
    if (image_flags != FD_CLOEXEC || control_flags != FD_CLOEXEC) return -EPROTO;
    const long marked = native(SYS_close_range, 0, UINT_MAX, CLOSE_RANGE_CLOEXEC, 0, 0);
    if (marked < 0) return (int)marked;

    char digits[12];
    char *first = digits + sizeof(digits) - 1;
    *first = '\0';
    unsigned int value = (unsigned int)control;
    do {
        *--first = (char)('0' + value % 10);
        value /= 10;
    } while (value != 0);
    char *const arguments[] = {(char *)"ordinary-linux-helper", (char *)"--internal-v2", first, NULL};
    char *const environment[] = {NULL};
    const long inherited = native(SYS_fcntl, control, F_SETFD, 0, 0, 0);
    if (inherited < 0) return (int)inherited;
    const long result = native(SYS_execveat, held_image, (long)"", (long)arguments,
                               (long)environment, AT_EMPTY_PATH);
    /* A returning exec always enters the pre-exec failure path and exits H. */
    (void)native(SYS_fcntl, control, F_SETFD, FD_CLOEXEC, 0, 0);
    return result < 0 ? (int)result : -EPROTO;
}

long ptg220_raw_clone_h(const struct clone_args *args, size_t size,
                        const struct ptg220_bootstrap_child *child, uintptr_t stack_top);

#define PTG220_ASM_TEXT1(value) #value
#define PTG220_ASM_TEXT(value) PTG220_ASM_TEXT1(value)

/* Enter C only on the supplied stack. A synthetic zero syscall return on
   the original stack must reach the caller as -EPROTO on both targets. */
#if defined(__aarch64__)
/* Linux arm64 copy_thread preserves x2 (context) and x3 (expected SP),
   sets x0 = 0 and installs the new stack. Its top is 16-byte aligned.
   The parent keeps its link register. Start a new frame chain in H. */
__asm__(
    ".pushsection .text\n"
    ".p2align 2\n"
    ".globl ptg220_raw_clone_h\n"
    ".hidden ptg220_raw_clone_h\n"
    ".type ptg220_raw_clone_h, %function\n"
    "ptg220_raw_clone_h:\n"
    ".cfi_startproc\n"
    "hint #34\n"  /* BTI c */
    "mov x8, #" PTG220_ASM_TEXT(SYS_clone3) "\n"
    "svc #0\n"
    "cbnz x0, 1f\n"
    "mov x9, sp\n"
    "cmp x9, x3\n"
    "b.eq 2f\n"
    "mov x0, #-" PTG220_ASM_TEXT(EPROTO) "\n"
    "1: ret\n"
    "2:\n"
    ".cfi_undefined 30\n"
    "mov x29, xzr\n"
    "mov x0, x2\n"
    "bl ptg220_raw_h_child\n"
    "brk #0\n"
    ".cfi_endproc\n"
    ".size ptg220_raw_clone_h, .-ptg220_raw_clone_h\n"
    ".popsection\n"
);
#else
/* On x86-64 clone3 the child returns with RAX=0 and its new stack. The
   kernel preserves RDX, so the child can pass the copied context to the
   ordinary System V C entry without touching the application's stack. */
__asm__(
    ".pushsection .text\n"
    ".macro ptg220_clone_branch name, child\n"
    ".p2align 4\n"
    ".globl \\name\n"
    ".hidden \\name\n"
    ".type \\name,@function\n"
    "\\name:\n"
    ".cfi_startproc\n"
    "endbr64\n"
    "mov %rcx, %r8\n"
    "mov $" PTG220_ASM_TEXT(SYS_clone3) ", %eax\n"
    "syscall\n"
    "test %rax, %rax\n"
    "jnz 2f\n"
    "cmp %r8, %rsp\n"
    "je 1f\n"
    "mov $-" PTG220_ASM_TEXT(EPROTO) ", %eax\n"
    "cltq\n"
    "2: ret\n"
    "1:\n"
    ".cfi_undefined 16\n"
    "mov %rdx, %rdi\n"
    "call \\child\n"
    "ud2\n"
    ".cfi_endproc\n"
    ".size \\name, .-\\name\n"
    ".endm\n"
    "ptg220_clone_branch ptg220_raw_clone_h, ptg220_raw_h_child\n"
    ".purgem ptg220_clone_branch\n"
    ".popsection\n"
);
#endif

__attribute__((used, noinline))
static _Noreturn void ptg220_raw_h_child(const struct ptg220_bootstrap_child *child) {
    const int armed = control_arm_parent_death(child->caller, child->caller_pidfd, child->deadline_ns);
    if (armed < 0) leave(125);
    if (native(SYS_close, child->parent_control, 0, 0, 0, 0) < 0 ||
        native(SYS_close, child->parent_settlement_timer, 0, 0, 0, 0) < 0) leave(125);
    /* Only the fixed helper authenticates and consumes START_H. */
    struct pollfd fds[] = {
        {.fd = child->child_control, .events = POLLIN},
        {.fd = child->parent_timer, .events = POLLIN},
        {.fd = child->caller_pidfd, .events = POLLIN},
    };
    int polled;
    do polled = control_poll(fds, 3, 1); while (polled == -EINTR);
    uint64_t now;
    if (polled < 0 || fds[0].revents != POLLIN || fds[1].revents || fds[2].revents ||
        control_boottime(&now) < 0 || now >= child->deadline_ns ||
        native(SYS_close, child->parent_timer, 0, 0, 0, 0) < 0) leave(125);
    /* The setuid exec clears PDEATHSIG. Intake must independently recheck A. */
    (void)exec_fixed_helper(child->image, child->child_control);
    leave(125);
}

int ptg220_bootstrap_spawn(struct ptg220_birth *intake, const struct ptg220_bootstrap_child *child) {
    *intake = (struct ptg220_birth){.pidfd = -1};
    const struct clone_args args = {
        .flags = CLONE_PIDFD, .pidfd = (uintptr_t)&intake->pidfd, .exit_signal = SIGCHLD,
        .stack = (uintptr_t)child->stack, .stack_size = child->stack_size,
    };
    const long started = ptg220_raw_clone_h(&args, sizeof(args), child,
                                            args.stack + args.stack_size);
    if (started > 0) intake->pid = (pid_t)started;
    return (int)started;
}
