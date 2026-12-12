// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

/* Only the dedicated Unix CLI calls this, once, after all supervision.
 * An inherited blocking descriptor can outlive the command indefinitely.
 * Never change shared file status flags or launch a writer process. */
#define _POSIX_C_SOURCE 200809L
#ifdef __APPLE__
#define _DARWIN_C_SOURCE 1
#endif
#include <errno.h>
#include <signal.h>
#include <sys/time.h>
#include <unistd.h>

static void timeout_report_expired(int sig) {
    (void)sig;
    _exit(124);
}

static void other_report_expired(int sig) {
    (void)sig;
    _exit(125);
}

_Noreturn void ptg_cli_finish(int code, const unsigned char *bytes, size_t size) {
    if (!size) _exit(code);
    /* A dropped error message must retain its original 124 or 125.
     * Help is the only successful invocation with output of our own. */
    const int failure_code = code == 124 ? 124 : 125;
    sigset_t block, pending;
    struct itimerval previous;
    if (sigemptyset(&block) || sigaddset(&block, SIGALRM) ||
        sigaddset(&block, SIGPIPE) || sigaddset(&block, SIGXFSZ) ||
        sigaddset(&block, SIGTTOU) || sigprocmask(SIG_BLOCK, &block, NULL) ||
        getitimer(ITIMER_REAL, &previous) || previous.it_value.tv_sec ||
        previous.it_value.tv_usec || previous.it_interval.tv_sec || previous.it_interval.tv_usec ||
        sigpending(&pending) ||
        sigismember(&pending, SIGALRM) != 0) _exit(failure_code);

    /* No polling assumption about available space. Another writer can
     * fill a pipe between POLLOUT and write. Leave observable inherited timers alone. */
    struct sigaction action = {0};
    action.sa_handler = failure_code == 124 ? timeout_report_expired : other_report_expired;
    const struct itimerval limit = {.it_value = {.tv_usec = 200000}};
    if (sigemptyset(&action.sa_mask) || sigaction(SIGALRM, &action, NULL) ||
        sigemptyset(&block) || sigaddset(&block, SIGALRM) ||
        setitimer(ITIMER_REAL, &limit, NULL) || sigprocmask(SIG_UNBLOCK, &block, NULL))
        _exit(failure_code);

    const int fd = code == 0 ? STDOUT_FILENO : STDERR_FILENO;
    while (size) {
        ssize_t n = write(fd, bytes, size);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) _exit(failure_code);
        bytes += n;
        size -= (size_t)n;
    }
    _exit(code);
}
