#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Opt-in acceptance tests for an independently supervised, disposable lab only.

Run this entire driver under a separate, finite whole-tree deadline that survives
owner exit and setsid (for example, an externally enforced guest shutdown).
The acknowledgement is an operator assertion. This driver cannot verify the
external boundary. A shell timeout or a process group alone is insufficient.

Use Python 3.10+ with -I -B. Supply --guard /absolute/path/to/ptg and
--independently-supervised. Select either --lab linux-enrolled as the enrolled
nonroot caller, or --lab macos-leased --leased-uid NUMBER as root inside the
externally credential-confined lab. The number must match the provisioned UID.
On macOS use trusted executables and a Python installation readable and
executable by the leased account. No workload reads this driver from disk.
The direct-parent-loss case also requires Linux pidfd waits and child
subreaping, or macOS permission to observe the CLI's kqueue exit status.
No test installs a helper, changes policy, or clears quarantine.

The default is 57 cases. Add --expanded for eight owner and tree checks.
Linux --expanded --scale adds three larger cases. Provision room for 73
payload processes plus the helpers, their descriptors and all observer
pidfds. Insufficient capacity fails the case. These are acceptance checks,
not benchmark samples. Keep suspension disabled during the timing checks.
"""

import argparse
import base64
import errno
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
from time import monotonic

PYTHON = [sys.executable, "-I", "-B", "-S", "-X", "utf8", "-c"]
ENV = {"PATH": "/usr/bin:/bin", "PROCESS_TREE_GUARD_AUTO_TIMEOUT": "15"}
MAC_STATE = Path("/private/etc/process-tree-guard-macos")
PIPES = dict(stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
             cwd="/", env=ENV, bufsize=0, close_fds=True)
TIMEOUT = b"PROCESS_TIMEOUT"
ERROR = b"PROCESS_GUARD_ERROR:"

# Only standard streams cross the CLI. Bound the controlled workload itself
# even on a broken guard. The external lab boundary still owns all processes.
FIXTURE = r"""
import json, os, signal, sys
signal.pthread_sigmask(signal.SIG_UNBLOCK, (signal.SIGALRM, signal.SIGTERM))
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.alarm(30)
uid, mode = int(sys.argv[1]), sys.argv[2]
if os.getuid() != uid or os.geteuid() != uid or not uid:
    os._exit(88)
if mode == "streams":
    os.write(1, json.dumps(sys.argv[3:]).encode() + b"\n" + sys.stdin.buffer.read(1024))
    os.write(2, b"fixture stderr\n")
    os._exit(7)
if mode == "signal":
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    os.kill(os.getpid(), signal.SIGTERM)
    os._exit(89)
if mode.isdecimal():
    os.write(1, b"natural " + mode.encode() + b"\n")
    os._exit(int(mode))
# A waiting parent and a child in its own session. The driver alone holds
# stdin's writer. Keep both processes alive until the driver has pinned them.
read_end, write_end = os.pipe()
parent = os.getpid()
sync_r, sync_w = os.pipe()
first = os.fork()
if first == 0:
    signal.alarm(30)  # fork does not inherit alarm timers
    os.close(read_end)
    os.close(sync_w)
    os.setsid()
    if mode == "parent":
        # The session leader exits. Its own parent reaps it before allowing
        # the surviving grandchild to report a changed parent and its SID.
        if os.fork() != 0:
            os._exit(0)
        signal.alarm(30)
        if os.read(sync_r, 1) != b"R":
            os._exit(94)
    os.close(sync_r)
    os.write(1, f"READY {parent} {os.getpid()} {os.getsid(0)} {os.getppid()}\n".encode())
    if os.read(0, 1) != b"G":
        os._exit(90)
    os.write(write_end, b"G")
    os.close(write_end)
    if mode == "pressure":
        os.write(2, b"x")  # Prefilled pipe, reader held open by the driver.
        os._exit(96)  # Unexpected progress must fail the liveness check.
else:
    os.close(write_end)
    os.close(sync_r)
    if mode == "parent":
        if os.waitpid(first, 0) != (first, 0):
            os._exit(95)
        os.write(sync_w, b"R")
    os.close(sync_w)
    if os.read(read_end, 1) != b"G":
        os._exit(91)
    os.close(read_end)
    if mode in ("exit", "overlap", "success"):
        os._exit(0 if mode == "success" else 23)
    os.write(1, b"HOLDING\n")
# EOF provides a fallback on test failure. On the success path the driver
# checks native retirement before permitting EOF.
os.read(0, 1)
os._exit(92)
"""


# The two grandparent cases use identical actors and payload bytes. Every
# descendant has its own session. The primary alone consumes the command
# gate. On success the driver keeps stdin open through the retirement check.
COHORT = r"""
import os, signal, sys
signal.pthread_sigmask(signal.SIG_UNBLOCK, (signal.SIGALRM,))
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.alarm(30)
uid, shape, count, stop = sys.argv[1:]
if not int(uid) or os.getuid() != int(uid) or os.geteuid() != int(uid):
    os._exit(88)
root = os.getpid()
os.write(1, f"ROOT {root}\n".encode())
reader, writer = os.pipe()
for index in range(1, int(count) + 1):
    if os.fork():
        if shape == "deep":
            break
        continue
    signal.alarm(30)
    if writer is not None:
        os.close(writer)
        writer = None
    os.setsid()
    os.write(1, f"MEMBER {index} {os.getpid()} {os.getppid()}\n".encode())
    if shape == "wide":
        break
if os.getpid() != root:
    # Only the primary holds the writer. After it exits, stay alive
    # until killed by the guard or released by EOF on driver failure.
    os.read(reader, 1)
    os.read(0, 1)
    os._exit(92)
os.close(reader)
if os.read(0, 1) != b"G":
    os._exit(90)
if stop == "ancestor":
    os.write(1, b"HOLDING\n")
    if os.read(0, 1) != b"X":
        os._exit(91)
    os.write(1, b"RESUMED\n")
else:
    # Small, unbuffered writes. Leave both tails unread until after
    # the terminal check, including the prefix before a timeout notice.
    os.write(2, b"\x80err\x00")
    os.write(1, b"HOLDING\n\x00out\xff")
    if stop == "timeout":
        os.read(0, 1)
        os._exit(93)
os._exit(23)
"""

# For grandparent loss a waiter remains the CLI's direct parent and records
# its status. For direct parent loss this actor reports the CLI PID itself.
# Only this actor inherits the gate reader. EOF cancels on driver failure.
ANCESTOR = r"""
import os, signal, subprocess, sys
signal.alarm(20)
child = subprocess.Popen(sys.argv[3:], close_fds=True)
if sys.argv[2] == "parent":
    os.write(2, f"GUARD {child.pid}\n".encode())
os._exit(0 if os.read(int(sys.argv[1]), 1) == b"X" else 93)
"""
WAITER = r"""
import os, subprocess, sys
guard = subprocess.Popen(sys.argv[1:], close_fds=True)
os.write(2, f"GUARD {guard.pid}\n".encode())
code = guard.wait(timeout=23)
os.write(1, f"RESULT {code}\n".encode())
"""


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def enrollment(options):
    guard = options.guard
    require(not guard.name.endswith("-auto"), "Manual requires a guard path without the -auto alias")
    require(guard.is_absolute() and guard.is_file() and os.access(guard, os.X_OK),
            "supply a trusted absolute executable guard path")
    require(os.path.isabs(sys.executable), "Python must have an absolute executable path")
    require(os.getuid() == os.geteuid() and signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL,
            "use matching effective and real UIDs with default SIGCHLD")
    require(signal.SIGPIPE not in signal.pthread_sigmask(signal.SIG_BLOCK, []),
            "the SIGPIPE assertion requires an unblocked driver signal")
    if options.lab == "linux-enrolled":
        require(sys.platform == "linux" and os.getuid() and options.leased_uid is None,
                "Linux requires the enrolled nonroot caller and no leased UID")
        require(hasattr(os, "pidfd_open") and hasattr(os, "P_PIDFD"),
                "Python with pidfd_open and P_PIDFD is required")
        record = Path("/proc/self/cgroup").read_bytes()
        require(re.fullmatch(rb"0::(/[A-Za-z0-9_.-]+)+\n", record), "expected a non-root cgroup v2 domain")
        policy = Path("/etc/process-tree-guard/ordinary-linux.v1").read_bytes()
        expected = f"PTG-ORDINARY-LINUX-V1\nuid={os.getuid()}\ncgroup=".encode() + record[3:]
        require(policy == expected, "driver UID and cgroup must match ordinary enrollment")
        return [str(guard)], os.getuid()
    require(sys.platform == "darwin" and os.getuid() == 0 and options.leased_uid is not None,
            "macOS requires a root supervisor and an expected nonroot leased UID")
    policy = (MAC_STATE / "enrollment").read_bytes()
    match = re.fullmatch(rb"PTG_MACOS_EXPERIMENTAL_M8_V1 (6[0-4][0-9]{3}) 6[0-4][0-9]{3}\n", policy)
    require(match and int(match[1]) == options.leased_uid, "unexpected macOS lease enrollment")
    lease_released()
    return [str(guard), "--leased-uid"], options.leased_uid


def line(stream, until):
    data = bytearray()
    while len(data) < 128:
        left = until - monotonic()
        require(left > 0 and select.select([stream], [], [], left)[0], "fixture marker deadline")
        byte = stream.read(1)
        require(byte, f"unexpected EOF reading {data!r}")
        if byte == b"\n":
            return bytes(data)
        data.extend(byte)
    raise RuntimeError("oversized fixture marker")


def enable_adoption():
    # Dedicated Linux driver only, for the final direct-parent-loss case.
    # The guard remains the nearer subreaper for its own descendants.
    import ctypes
    prctl = ctypes.CDLL(None).prctl
    zeros = (ctypes.c_ulong(0),) * 3
    flag = ctypes.c_int()
    require(prctl(36, ctypes.c_ulong(1), *zeros) == 0 and
            prctl(37, ctypes.byref(flag), *zeros) == 0 and flag.value == 1,
            "could not enable and verify child subreaping")


def watch_cli(stack, pid, adopted):
    """Observe the CLI itself before waiting on any intermediate launcher."""
    require(pid > 1 and pid != os.getpid(), "invalid CLI PID")
    if sys.platform == "linux":
        fd = os.pidfd_open(pid)
        stack.callback(os.close, fd)
        def cli_live():
            require(not select.select([fd], [], [], 0)[0], "CLI already exiting")

        cli_live()

        def confirm(until):
            left = until - monotonic()
            require(left > 0 and select.select([fd], [], [], left)[0] and monotonic() <= until,
                    "CLI exit missing or observation late")
            if not adopted:
                return
            result = os.waitid(os.P_PIDFD, fd, os.WEXITED | os.WNOHANG)
            require(result and result.si_pid == pid and result.si_code == os.CLD_EXITED
                    and result.si_status == 125, f"unexpected adopted CLI status {result!r}")
    else:
        # XNU bsd/sys/event.h. Python omits NOTE_EXITSTATUS on some versions.
        flags = select.KQ_NOTE_EXIT | (0x04000000 if adopted else 0)
        queue = select.kqueue()
        stack.callback(queue.close)
        event = select.kevent(pid, filter=select.KQ_FILTER_PROC, fflags=flags,
                              flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT)
        require(not queue.control([event], 1, 0), "cannot watch live CLI status")

        def cli_live():
            require(not queue.control(None, 1, 0), "CLI already exiting")

        def confirm(until):
            left = until - monotonic()
            require(left > 0, "CLI observer already late")
            events = queue.control(None, 1, left)
            require(monotonic() <= until and len(events) == 1 and events[0].ident == pid
                    and not events[0].flags & select.KQ_EV_ERROR
                    and events[0].fflags & flags == flags
                    and (not adopted or os.waitstatus_to_exitcode(events[0].data) == 125),
                    f"unexpected CLI exit event {events!r}")
    return confirm, cli_live


def observe(stack, pids, session, adopted_by, double_fork):
    """Pin both live identities. No signals are delivered to observed PIDs."""
    parent, child = pids
    require(min(pids) > 1 and parent != child and os.getpid() not in pids, "invalid fixture PIDs")
    require(os.getsid(child) == session and os.getsid(parent) != session, "setsid did not isolate child")
    if double_fork:
        require(session > 1 and session not in pids and adopted_by > 0 and adopted_by not in (*pids, session),
                "descendant did not outlive its original parent")
        verify_absent((session,))
    else:
        require(session == child and adopted_by == parent, "unexpected single-fork lineage")
    return watch_members(stack, pids)


def through_lower_bound(stack, pids, guard_pid, cli_live, fixture_live, until):
    """Watch the last interval separately. Leave original exit observations intact."""
    # Register before rechecking the original pins so a reused PID cannot pass.
    # This lower bound starts before Popen, earlier than the internal deadline.
    if sys.platform == "linux":
        watch = select.poll()
        for pid in (*pids, guard_pid):
            fd = os.pidfd_open(pid)
            stack.callback(os.close, fd)
            watch.register(fd, select.POLLIN)

        def wait(left):
            return watch.poll(max(1, int(left * 1000)))
    else:
        watch = select.kqueue()
        stack.callback(watch.close)
        changes = [select.kevent(pid, filter=select.KQ_FILTER_PROC,
                                 flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                                 fflags=select.KQ_NOTE_EXIT) for pid in (*pids, guard_pid)]
        require(not watch.control(changes, len(changes), 0), "late observer registration failed")

        def wait(left):
            return watch.control(None, 1, left)
    cli_live()
    fixture_live()
    require(monotonic() < until, "missed final predeadline observation")
    while (left := until - monotonic()) > 0:
        events = wait(left)
        if events:
            observed = monotonic()
            if sys.platform == "linux":
                require(all(mask & select.POLLIN and not mask & ~(select.POLLIN | select.POLLHUP)
                            for _, mask in events), "unexpected pidfd readiness")
            else:
                require(all(not e.flags & select.KQ_EV_ERROR and e.fflags & select.KQ_NOTE_EXIT
                            for e in events), "unexpected exit observation")
            require(observed >= until, "exit observed before the deadline lower bound")
            break


def watch_members(stack, pids, *, census=False):
    """Pin the entire admitted set before the primary can leave."""
    if sys.platform == "linux":
        watch = select.poll()
        for pid in pids:
            fd = os.pidfd_open(pid)
            stack.callback(os.close, fd)
            watch.register(fd, select.POLLIN)
        require(not watch.poll(0), "fixture was already exiting")
        owner = Path("/proc/self/cgroup").read_bytes().rstrip(b"\n")
        paths = [Path(f"/proc/{pid}/cgroup").read_bytes() for pid in pids]
        require(all(path == paths[0] for path in paths) and re.fullmatch(
            re.escape(owner) + rb"/ptg-ordinary-[0-9a-f]+(?:-[0-9a-f]+){3}\n", paths[0]),
            "unexpected or split fixture cgroup")
        leaf = Path("/sys/fs/cgroup") / os.fsdecode(paths[0][4:-1])
        require(leaf.is_dir(), "fixture cgroup absent at admission")
        if census:
            actual = (leaf / "cgroup.procs").read_bytes().splitlines()
            require(sorted(map(int, actual)) == sorted(pids), "unexpected cgroup membership")

        def retired():
            events = watch.poll(0)
            require(len(events) == len(pids) and
                    all(mask & select.POLLIN and not mask & ~(select.POLLIN | select.POLLHUP)
                        for _, mask in events),
                    f"pidfds still live at guard return {events!r}")
            absent(leaf)
    else:
        watch = select.kqueue()
        stack.callback(watch.close)
        changes = [select.kevent(pid, filter=select.KQ_FILTER_PROC,
                                flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                                fflags=select.KQ_NOTE_EXIT) for pid in pids]
        require(not watch.control(changes, len(pids), 0), "fixture was already exiting or could not be observed")

        def retired():
            events = watch.control(None, len(pids), 0)
            gone = {event.ident for event in events if event.fflags & select.KQ_NOTE_EXIT
                    and not event.flags & select.KQ_EV_ERROR}
            require(gone == set(pids), f"missing native exit events for {set(pids) - gone}")

    def fixture_live():
        events = watch.poll(0) if sys.platform == "linux" else watch.control(None, len(pids), 0)
        require(not events, f"premature fixture exit {events!r}")

    def still_live(start, seconds=3):
        # A delayed cleanup can conceal an early kill on the outer stopwatch.
        # Half a second before D every pinned identity must be live. If setup
        # or scheduling consumes our margin, we cannot claim this check passed.
        until = start + seconds - 0.5
        require(monotonic() < until, "missed predeadline observation window")
        while (left := until - monotonic()) > 0:
            events = (watch.poll(max(1, int(left * 1000))) if sys.platform == "linux"
                      else watch.control(None, len(pids), left))
            require(monotonic() < start + seconds, "predeadline observation ran late")
            require(not events, f"premature fixture exit before deadline {events!r}")

    return retired, still_live, fixture_live


def verify_absent(pids):
    for pid in pids:
        try:
            os.kill(pid, 0)  # existence probe only, including retained zombies
        except ProcessLookupError:
            continue
        raise RuntimeError(f"PID {pid} still exists or was reused, cleanup unconfirmed")


def absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return
    raise RuntimeError(f"unexpected retained state {path}")


def lease_released():
    if sys.platform == "darwin":
        absent(MAC_STATE / "quarantine")


def recover(proc, *, diagnostics=True):
    if proc.stdin and not proc.stdin.closed:
        proc.stdin.close()
    proc.stdin = None
    try:
        _, err = proc.communicate(timeout=25)
        if err and diagnostics:
            print(f"guard stderr {err[:1024]!r}", file=sys.stderr)
    except subprocess.TimeoutExpired:
        print("Settlement unconfirmed. Retain external supervision.", file=sys.stderr)


def basic(cli, arguments, code, stdout=b"", stderr=b"", data=b"", executable=None):
    # communicate's local timeout never certifies settlement. Avoid run(timeout=...)
    # which would forcibly remove the very supervisor whose result we need.
    start = monotonic()
    proc = subprocess.Popen(cli + arguments, executable=executable, **PIPES)
    try:
        out, err = proc.communicate(data, timeout=23)
    except BaseException:
        recover(proc)
        raise
    elapsed = monotonic() - start
    require(proc.returncode == code and out == stdout and err == stderr,
            f"expected {code}, observed {proc.returncode}, stdout={out!r}, stderr={err!r}")
    lease_released()
    if code == 124 and stderr == TIMEOUT + b"\n":
        options = arguments[1:] if arguments[0] == "auto" else arguments
        seconds = options[1] if options[0] == "--timeout" else options[0].removeprefix("--timeout=")
        require(elapsed >= float(seconds), f"early timeout after {elapsed:.3f}s")
        return {"elapsed_seconds": round(elapsed, 6)}


def inherited_alarm(cli, mode):
    # Exec the guard on the same PID with an inherited alarm condition.
    prepare = ("import os, signal, sys\n"
               "signal.signal(signal.SIGALRM, signal.SIG_IGN)\n"
               "signal.pthread_sigmask(signal.SIG_BLOCK, [signal.SIGALRM])\n"
               "if sys.argv[1] == 'timer': signal.alarm(10)\n"
               "os.execv(sys.argv[2], sys.argv[2:])")
    return PYTHON + [prepare, mode] + cli + ["--timeout", "0", "--", "/bin/true"]


def writable_output(cli, mode):
    if mode in ("help", "auto-help", "alias-help"):
        prefix = b"process-tree-guard"
        if sys.platform == "darwin":
            prefix += b" --leased-uid"
            policy = b"Experimental macOS mode requires a root custodian, exclusive enrollment and absolute program path."
        else:
            policy = b"Requires an enrolled Linux cgroup and matching ordinary helper."
        usage = (prefix + b" --timeout SECONDS -- PROGRAM [ARG ...]\n" +
                 prefix + b" --timeout SECONDS --shell sh|bash --command-b64 BASE64\n" +
                 prefix + b" auto [--timeout SECONDS] -- PROGRAM [ARG ...]\n" +
                 prefix + b" auto [--timeout SECONDS] --shell sh|bash --command-b64 BASE64\n" +
                 policy + b"\n")
        if mode == "auto-help":
            return basic(cli, ["auto", "-h", "unused"], 0, usage)
        if mode == "alias-help":
            return basic(["ptg-auto", *cli[1:]], ["-h", "unused"], 0, usage, executable=cli[0])
        return basic([cli[0]], ["--help"], 0, usage)
    expected = b"" if mode == "timer" else ERROR + b" expected a finite timeout in (0, 86400] seconds\n"
    return basic(inherited_alarm(cli, mode), [], 125, b"", expected)


def blocked_output(cli, mode, fixture=None):
    """Leave the pipe unread through CLI exit, or close it before launch."""
    reader, writer = os.pipe()
    with os.fdopen(reader, "rb", buffering=0) as source, os.fdopen(writer, "wb", buffering=0):
        if mode == "closed-timeout-tree":
            source.close()
            return tree(cli, fixture, "timeout", blocked=(source, writer))
        os.set_blocking(writer, False)
        fill_by = monotonic() + 2
        for chunk in (b"x" * 4096, b"x"):
            while True:
                try:
                    require(monotonic() < fill_by and os.write(writer, chunk) > 0,
                            "could not fill diagnostic pipe")
                except BlockingIOError:
                    break
        os.set_blocking(writer, True)
        if mode == "timeout-tree":
            return tree(cli, fixture, "timeout", blocked=(source, writer))
        streams = {**PIPES, ("stdout" if mode == "help" else "stderr"): writer}
        if mode == "help":
            command = [cli[0], "--help"]
        elif mode == "timeout":
            command = cli + ["--timeout", "1", "--", "/bin/sh", "-c", "printf running; exec /bin/sleep 10"]
        else:
            command = inherited_alarm(cli, mode)
        started = monotonic()
        proc = subprocess.Popen(command, **streams)
        try:
            out, err = proc.communicate(timeout=8 if mode == "timeout" else 3)
        except BaseException:
            source.close()
            recover(proc)
            raise
        elapsed = monotonic() - started
        require(os.get_blocking(writer), "writer changed shared descriptor flags")
        expected = 124 if mode == "timeout" else 125
        expected_out = b"running" if mode == "timeout" else b""
        require(proc.returncode == expected and (out or b"") == expected_out and not err,
                f"blocked {mode} ended with {proc.returncode}, {out!r}, {err!r}")
        if mode == "timeout":
            require(elapsed >= 1, "blocked diagnostic masked a premature timeout")
        lease_released()
        return {"elapsed_seconds": round(elapsed, 6)}


def refused_overlap(cli):
    """The first command is pinned live and awaiting its release byte."""
    claim = MAC_STATE / "quarantine"
    held = claim.lstat()
    proc = subprocess.Popen(cli + ["--timeout", "2", "--", "/bin/echo", "overlap-admitted"], **PIPES)
    try:
        out, err = proc.communicate(timeout=8)
    except BaseException:
        recover(proc)
        raise
    expected = f" macOS preflight failed (errno {errno.EWOULDBLOCK})\n".encode()
    require(proc.returncode == 125 and not out and err == ERROR + expected,
            f"second lease did not refuse on the enrollment lock: {proc.returncode}, {err!r}")
    require(os.path.samestat(held, claim.lstat()), "competing launch changed the active quarantine")


def tree(cli, fixture, mode, *, blocked=None):
    """Observe return before EOF. No cleanup wait or grace period hides a surviving child."""
    direct = mode == "parent"
    owner = mode in ("owner", "parent")
    seconds = {"timeout": "3", "exit": "9", "success": "9", "overlap": "15", "parent": "15"}
    command = cli + (["auto", "--"] if mode == "owner" else ["--timeout", seconds[mode], "--"])
    pressure = blocked is not None and not blocked[0].closed
    command.extend(fixture + ["pressure" if pressure else mode])
    with ExitStack() as stack:
        inherited = ()
        if owner:
            read_gate, write_fd = os.pipe()
            stack.callback(os.close, read_gate)
            write_gate = stack.enter_context(os.fdopen(write_fd, "wb", buffering=0))
            inherited = (read_gate,)
            if direct and sys.platform == "linux":
                enable_adoption()
            if not direct:
                command = PYTHON + [WAITER] + command
            command = PYTHON + [ANCESTOR, str(read_gate), mode] + command
        streams = PIPES
        if blocked is not None:
            require(mode == "timeout", "only timeout uses a blocked diagnostic in the tree lane")
            streams = dict(PIPES, stderr=blocked[1])
        start = monotonic()
        proc = subprocess.Popen(command, pass_fds=inherited, **streams)
        try:
            if owner:
                guard = re.fullmatch(rb"GUARD ([0-9]+)", line(proc.stderr, start + 6))
                require(guard, "missing original CLI PID")
                guard_pid = int(guard[1])
            else:
                guard_pid = proc.pid
            confirm, cli_live = watch_cli(stack, guard_pid, direct)
            marker = line(proc.stdout, start + 6)
            match = re.fullmatch(rb"READY ([0-9]+) ([0-9]+) ([0-9]+) ([0-9]+)", marker)
            require(match, f"unexpected admission marker {marker!r}")
            pids = (int(match[1]), int(match[2]))
            session, adopted_by = int(match[3]), int(match[4])
            retired, still_live, fixture_live = observe(stack, pids, session, adopted_by, direct)
            if mode == "overlap":
                refused_overlap(cli)
                require(proc.poll() is None, "lease holder died during the refusal")
            cli_live()
            fixture_live()
            require(proc.stdin.write(b"G") == 1, "failed to release fixture")
            if mode not in ("exit", "overlap", "success"):
                require(line(proc.stdout, start + 6) == b"HOLDING", "fixture did not confirm hold")
            if mode == "timeout":
                still_live(start)
                through_lower_bound(stack, pids, guard_pid, cli_live, fixture_live, start + 3)
            if owner:
                require(proc.poll() is None and not select.select([proc.stdout, proc.stderr], [], [], 0)[0],
                        "owner or CLI returned before the requested owner exit")
                cli_live()
                fixture_live()
                require(write_gate.write(b"X") == 1, "failed to release ancestor")
            confirm(start + 12)
            elapsed = monotonic() - start
            # First observation after kernel notification, not an exit timestamp.
            # No parent polling, stream drainage or grace period before this check.
            retired()
            verify_absent(pids)
            lease_released()
            if owner:
                require(proc.wait(timeout=2) == 0, "ancestor did not exit as instructed")
                if not direct:
                    result = line(proc.stdout, start + 12)
                    require(result == b"RESULT 125", f"owner loss yielded {result!r}")
            else:
                status = proc.wait(timeout=12)
                expected = {"timeout": 124, "exit": 23, "success": 0, "overlap": 23}[mode]
                require(status == expected, f"expected exit {expected}, observed {status}")
            out, err = proc.communicate(timeout=3)
            require(not out, f"unexpected trailing output {out!r}")
            if owner:
                require(err == ERROR + b" owner exited\n",
                        f"wrong cause for owner loss {err!r}")
            elif blocked is not None:
                require(elapsed >= 3 and err is None and os.get_blocking(blocked[1]),
                        "blocked timeout ended early or changed the shared writer")
            elif mode == "timeout":
                require(elapsed >= 3 and err == TIMEOUT + b"\n",
                        f"early expiry or wrong timeout cause at {elapsed:.3f}s {err!r}")
            else:
                require(not err, f"unexpected diagnostic {err!r}")
        except BaseException:
            # Release only the private fixture and the owner gate. No group or
            # unpinned PID kills. Abort the suite and retain external containment.
            if blocked is not None:
                blocked[0].close()
            if owner:
                write_gate.close()
            recover(proc)
            raise
    return {"pids": list(pids), "session": session, "observed_ppid": adopted_by,
            "elapsed_seconds": round(elapsed, 6)}


def cohort(cli, uid, shape, count, stop):
    """One bounded acceptance case, with a pin for every declared member."""
    ancestor = stop in ("manual", "auto")
    deadline = (6 if count > 7 else 3) if stop == "timeout" else 15
    command = cli + (["auto"] if stop == "auto" else [])
    command += ["--timeout", str(deadline), "--"] + PYTHON
    command += [COHORT, str(uid), shape, str(count), "ancestor" if ancestor else stop]
    with ExitStack() as stack:
        inherited = ()
        if ancestor:
            read_gate, writer = os.pipe()
            stack.callback(os.close, read_gate)
            gate = stack.enter_context(os.fdopen(writer, "wb", buffering=0))
            inherited = (read_gate,)
            command = PYTHON + [ANCESTOR, str(read_gate), "owner"] + PYTHON + [WAITER] + command
        start = monotonic()
        proc = subprocess.Popen(command, pass_fds=inherited, **PIPES)
        try:
            admit = start + 6
            guard_pid = proc.pid
            if ancestor:
                guard = re.fullmatch(rb"GUARD ([0-9]+)", line(proc.stderr, admit))
                require(guard, "missing waiter report")
                guard_pid = int(guard[1])
            confirm, cli_live = watch_cli(stack, guard_pid, False)
            root = re.fullmatch(rb"ROOT ([0-9]+)", line(proc.stdout, admit))
            require(root, "missing root record")
            members = {0: (int(root[1]), None)}
            for _ in range(count):
                record = re.fullmatch(rb"MEMBER ([0-9]+) ([0-9]+) ([0-9]+)", line(proc.stdout, admit))
                require(record, "malformed member record")
                index, pid, parent = map(int, record.groups())
                require(1 <= index <= count and index not in members, "duplicate or extra member")
                members[index] = pid, parent
            pids = [members[i][0] for i in range(count + 1)]
            require(min(pids) > 1 and len(set(pids)) == count + 1 and
                    not set(pids).intersection({os.getpid(), proc.pid, guard_pid}), "invalid cohort")
            for i, pid in enumerate(pids[1:], 1):
                expected = pids[i - 1] if shape == "deep" else pids[0]
                require(members[i][1] == expected and os.getsid(pid) == pid, "wrong parent or session")
            retired, still_live, fixture_live = watch_members(stack, pids, census=True)
            if sys.platform == "linux":
                for i, pid in enumerate(pids[1:], 1):
                    fields = Path(f"/proc/{pid}/stat").read_bytes().rpartition(b") ")[2].split()
                    require(len(fields) > 1 and int(fields[1]) == members[i][1], "cohort parent mismatch")
            cli_live()
            fixture_live()
            require(monotonic() < admit and proc.stdin.write(b"G") == 1, "cohort release failed")
            require(line(proc.stdout, admit) == b"HOLDING", "missing hold marker")
            if ancestor:
                require(proc.poll() is None, "ancestor exited early")
                cli_live()
                fixture_live()
                require(gate.write(b"X") == 1, "ancestor release failed")
                if stop == "manual":
                    # The true parent remains alive. Require a fresh workload
                    # round trip after observing the grandparent's actual exit.
                    require(proc.wait(timeout=2) == 0, "grandparent did not exit")
                    require(not select.select([proc.stdout, proc.stderr], [], [], 0.3)[0],
                            "unexpected response to grandparent loss")
                    cli_live()
                    fixture_live()
                    require(proc.stdin.write(b"X") == 1, "manual continuation failed")
            elif stop == "timeout":
                still_live(start, deadline)
                through_lower_bound(stack, pids, guard_pid, cli_live, fixture_live, start + deadline)
            confirm(start + 12)
            elapsed = monotonic() - start
            retired()
            verify_absent(pids)
            lease_released()
            status = proc.wait(timeout=2)
            out, err = proc.communicate(timeout=3)
            expected = {"manual": 23, "auto": 125, "exit": 23, "timeout": 124}[stop]
            if ancestor:
                require(status == 0, "grandparent exit mismatch")
                expected_out = (b"RESUMED\n" if stop == "manual" else b"") + f"RESULT {expected}\n".encode()
                expected_err = ERROR + b" owner exited\n" if stop == "auto" else b""
            else:
                require(status == expected, "cohort exit mismatch")
                expected_out = b"\x00out\xff"
                expected_err = b"\x80err\x00" + (TIMEOUT + b"\n" if stop == "timeout" else b"")
            require(out == expected_out and err == expected_err, "unexpected cohort output or status")
            require(stop != "timeout" or elapsed >= deadline, "early timeout")
        except BaseException:
            if ancestor:
                gate.close()
            recover(proc, diagnostics=False)
            raise
    return {"pids": pids, "members": len(pids), "guard_pid": guard_pid,
            "member_ppids": [members[i][1] for i in range(1, count + 1)],
            "terminal_members": len(pids), "stdout_tail_bytes": len(out), "stderr_tail_bytes": len(err),
            "deadline_seconds": deadline, "elapsed_seconds": round(elapsed, 6),
            "guard_status": expected, "shape": shape, "detached_sessions": count}


def run(options):
    expanded = getattr(options, "expanded", False)
    scale = getattr(options, "scale", False)
    require(not scale or (expanded and sys.platform == "linux" and options.lab == "linux-enrolled"),
            "--scale requires --expanded in the enrolled Linux lab")
    cli, uid = enrollment(options)
    fixture = PYTHON + [FIXTURE, str(uid)]
    manual = ["--timeout", "9", "--"]
    count = 0

    def case(name, action, *args):
        nonlocal count
        try:
            evidence = action(cli, *args)
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as failure:
            if action is not cohort:
                raise
            # A TimeoutExpired repr can expose the full command and lab UID.
            reason = type(failure).__name__
            if isinstance(failure, RuntimeError) and re.fullmatch(r"[a-zA-Z -]+", str(failure)):
                reason = str(failure)
            elif isinstance(failure, OSError):
                reason += f" errno {failure.errno}"
            raise RuntimeError(f"{name} failed ({reason})") from None
        print(json.dumps({"pass": name, **(evidence or {})}), flush=True)
        count += 1

    for mode in ("help", "auto-help", "alias-help", "masked", "timer"):
        case(f"writable-{mode}", writable_output, mode)
    for mode in ("help", "masked", "timer", "timeout"):
        case(f"blocked-{mode}", blocked_output, mode)
    for status in (0, 7, 124, 125):
        case(f"natural-{status}", basic, manual + fixture + [str(status)], status, f"natural {status}\n".encode())
    case("auto", basic, ["auto", "--"] + fixture + ["0"], 0, b"natural 0\n")
    case("auto-explicit", basic, ["auto", "--timeout=1", "--", "/bin/sleep", "10"], 124,
         b"", TIMEOUT + b"\n")
    case("auto-malformed", basic, ["auto", "--timeout"], 125, b"", ERROR + b" missing timeout value\n")
    words = ["", "a b", "--", "'quoted'", "雪", "$HOME", "a\nb"]
    words.extend(['quote"inside', "trail\\", 'back\\\\slash "mix"', "ünïcode"])
    binary = b"stdin\x00\xff\n"
    case("argv-streams", basic, manual + fixture + ["streams", *words], 7,
         json.dumps(words).encode() + b"\n" + binary, b"fixture stderr\n", binary)
    encoded = base64.b64encode(b"printf 'shell-ok\\n'; exit 19").decode("ascii")
    case("shell", basic, ["--timeout", "9", "--shell", "sh", "--command-b64", encoded], 19, b"shell-ok\n")
    case("auto-shell", basic, ["auto", "--timeout", "9", "--shell", "sh", "--command-b64", encoded],
         19, b"shell-ok\n")
    option_text = base64.b64encode(b"-ptg-missing 2>/dev/null || exit 19").decode("ascii")
    case("shell-leading-dash", basic, ["--timeout", "9", "--shell", "sh", "--command-b64", option_text], 19)
    case("signal", basic, manual + fixture + ["signal"], 128 + signal.SIGTERM)
    case("pipe", basic, manual + ["/bin/sh", "-c", "kill -PIPE $$; exit 77"], 128 + signal.SIGPIPE)
    if sys.platform == "linux":
        for name, executable in [("path", "sh"), ("relative", "bin/sh")]:
            case(name, basic, manual + [executable, "-c", 'printf %s "$0"'], 0,
                 executable.encode())
    else:
        case("exclusive-lease", tree, fixture, "overlap")
        case("reject-relative", basic, manual + ["bin/sh", "-c", "exit 0"], 125,
             b"", ERROR + b" macOS requires an absolute path and a finite deadline\n")
    case("missing-timeout", basic, ["--"] + fixture + ["0"], 125,
         b"", ERROR + b" expected --timeout SECONDS or auto\n")
    case("missing-separator", basic, ["--timeout", "9"] + fixture + ["0"], 125,
         b"", ERROR + b" expected -- before the command\n")
    for value in ("0", "-1", "nan", "inf", "86401"):
        case(f"invalid-timeout-{value}", basic, ["--timeout", value, "--"] + fixture + ["0"], 125,
             b"", ERROR + b" expected a finite timeout in (0, 86400] seconds\n")
    case("short-deadline", basic, ["--timeout", ".3", "--", "/bin/sleep", "10"], 124,
         b"", TIMEOUT + b"\n")
    case("exec-refusal", basic, manual + ["/dev/null/ptg-not-a-program"], 125,
         b"", ERROR + b" exec failed (errno 20)\n")
    case("deadline", tree, fixture, "timeout")
    case("success-with-descendant", tree, fixture, "success")
    case("owner-lost", tree, fixture, "owner")
    for number in range(1, 21):
        case(f"setsid-{number:02d}", tree, fixture, "exit")
    if expanded:
        case("blocked-timeout-with-descendant", blocked_output, "timeout-tree", fixture)
        case("closed-timeout-with-descendant", blocked_output, "closed-timeout-tree", fixture)
        for action in ("manual", "auto"):
            case(f"grandparent-{action}", cohort, uid, "wide", 1, action)
        for shape, size in (("wide", 7), ("deep", 4)):
            for action in ("exit", "timeout"):
                case(f"{shape}-{size}-{action}", cohort, uid, shape, size, action)
        if scale:
            for size, action in ((24, "exit"), (72, "exit"), (72, "timeout")):
                case(f"wide-{size}-{action}", cohort, uid, "wide", size, action)
    case("manual-parent-loss-double-fork", tree, fixture, "parent")
    print(json.dumps({"lab": options.lab, "passed": count, "setsid_exit_trials": 20}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--guard", type=Path, required=True)
    parser.add_argument("--lab", choices=["linux-enrolled", "macos-leased"], required=True)
    parser.add_argument("--leased-uid", type=int, help="expected UID from macOS enrollment")
    parser.add_argument("--expanded", action="store_true",
                        help="also check unread and closed stderr, grandparent loss and small wide and deep trees")
    parser.add_argument("--scale", action="store_true",
                        help="with --expanded on Linux also check 24 and 72 descendants")
    parser.add_argument("--independently-supervised", action="store_true", required=True,
                        help="confirm the disposable lab has a separate finite whole-tree deadline")
    args = parser.parse_args()
    if sys.platform not in ("linux", "darwin") or sys.version_info < (3, 10):
        parser.error("use Python 3.10+ on the matching native Linux or macOS lab")
    try:
        run(args)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as failure:
        sys.exit(f"FAIL {failure}. Retain independent supervision until settlement is verified.")
