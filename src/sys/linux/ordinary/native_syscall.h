// SPDX-License-Identifier: Apache-2.0
#ifndef PTG220_NATIVE_SYSCALL_H
#define PTG220_NATIVE_SYSCALL_H

#if !defined(__linux__) || !defined(__LP64__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__ || \
    !(defined(__x86_64__) || defined(__aarch64__))
#error "Ordinary Linux requires little-endian x86-64 or AArch64 Linux LP64"
#endif

#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <sys/syscall.h>
#include <time.h>

/* Keep the post-clone paths independent of libc and TLS errno. */
static inline long native(long number, long a, long b, long c, long d, long e) {
#if defined(__aarch64__)
    /* Linux arm64 returns the raw result (including -errno) in x0. */
    register long x0 __asm__("x0") = a;
    register long x1 __asm__("x1") = b;
    register long x2 __asm__("x2") = c;
    register long x3 __asm__("x3") = d;
    register long x4 __asm__("x4") = e;
    register long x8 __asm__("x8") = number;
    __asm__ volatile("svc #0" : "+r" (x0)
                     : "r" (x1), "r" (x2), "r" (x3), "r" (x4), "r" (x8)
                     : "memory", "cc");
    return x0;
#else
    register long r10 __asm__("r10") = d;
    register long r8 __asm__("r8") = e;
    long result;
    __asm__ volatile("syscall" : "=a" (result)
                     : "a" (number), "D" (a), "S" (b), "d" (c), "r" (r10), "r" (r8)
                     : "rcx", "r11", "memory", "cc");
    return result;
#endif
}

static const uint64_t ns_per_second = UINT64_C(1000000000);

static inline int control_boottime(uint64_t *now_ns) {
    struct timespec now;
    const long result = native(SYS_clock_gettime, CLOCK_BOOTTIME, (long)&now, 0, 0, 0);
    if (result < INT_MIN || result > 0) return -EPROTO;
    if (result < 0) return (int)result;
    if (now.tv_sec < 0 || now.tv_nsec < 0 || (uint64_t)now.tv_nsec >= ns_per_second ||
        (uint64_t)now.tv_sec > (UINT64_MAX - (uint64_t)now.tv_nsec) / ns_per_second) {
        return -EOVERFLOW;
    }
    *now_ns = (uint64_t)now.tv_sec * ns_per_second + (uint64_t)now.tv_nsec;
    return 0;
}

#endif
