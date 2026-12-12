# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Run the full Windows release speed set on this machine and write its review record.

The set is, in order: an identical-build control (the shipping guard against a second copy
of itself, with Nuewframe), two release sessions (candidate, shipping guard, Nuewframe), the
rival session (candidate, SysPrims, ProcessKit) and, when its builds are given, the
descriptive attribution session (one local build, the same build without console cleanup,
and the same build with advapi32.dll never loaded on an ordinary run).
Sessions are separated by a fixed gap. Each runs under windows_slot_job.py with a finite
deadline and reads its images from fresh per-session copies (windows_release_speed.py).

Dedicated processors. Every session is started suspended, placed on --bench-mask and then
resumed, so the whole session tree inherits that mask. While a session runs, a fence moves
every other process it may change, this runner included, to --fence-mask every two seconds
and restores each one afterwards, so the fence's own work stays off the measured
processors. Console hosts are exempt, because the guard's console work waits on them.
Processes started by fenced parents inherit the fence; they are returned to the full system
mask at the end.

Release sessions require mains power. --power battery runs one unfenced, descriptive release
session instead, for a battery figure that no verdict uses.

Environment: PTG_SUBJECT_SHA, GITHUB_SHA and BUILD_RUN name the candidate; PTG_BASELINE_SHA
and BASELINE_RUN name the shipping guard. The record is written to OUTPUT/data-room.
"""

import argparse
import ctypes
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = HERE.parent
sys.path.insert(0, str(HERE))
import windows_data_room

EXEMPT = {"conhost.exe", "openconsole.exe", "csrss.exe", "system", "registry", "smss.exe",
          "memory compression", "secure system"}
SESSION_DEADLINE_S = 5400
CREATE_SUSPENDED = 0x00000004
PROCESS_QUERY_LIMITED_INFORMATION, PROCESS_SET_INFORMATION = 0x1000, 0x0200

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
kernel.OpenProcess.restype = wintypes.HANDLE
kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
kernel.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t),
                                          ctypes.POINTER(ctypes.c_size_t)]
kernel.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                              ctypes.POINTER(wintypes.DWORD)]
ntdll = ctypes.WinDLL("ntdll")
ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
psapi.EnumProcesses.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]


class PowerStatus(ctypes.Structure):
    _fields_ = [("ac", ctypes.c_ubyte), ("battery", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                ("saver", ctypes.c_ubyte), ("life", wintypes.DWORD), ("full", wintypes.DWORD)]


def on_mains():
    power = PowerStatus()
    return bool(kernel.GetSystemPowerStatus(ctypes.byref(power))) and power.ac == 1


def run_on_mask(command, mask, environment, output):
    """Run one session with its mask set before its first instruction, so every process it
    starts inherits the mask whatever mask this runner holds."""
    child = subprocess.Popen(command, env=environment, stdout=output, stderr=subprocess.STDOUT,
                             creationflags=CREATE_SUSPENDED | subprocess.CREATE_NEW_PROCESS_GROUP)
    handle = wintypes.HANDLE(int(child._handle))
    try:
        if not kernel.SetProcessAffinityMask(handle, mask):
            raise ctypes.WinError(ctypes.get_last_error())
        if ntdll.NtResumeProcess(handle) != 0:
            raise OSError("the suspended session could not be resumed")
    except BaseException:
        child.kill()
        child.wait()
        raise
    return child.wait()


def pids():
    size = 4096
    while True:
        array = (wintypes.DWORD * size)()
        used = wintypes.DWORD()
        if not psapi.EnumProcesses(array, ctypes.sizeof(array), ctypes.byref(used)):
            raise ctypes.WinError(ctypes.get_last_error())
        count = used.value // ctypes.sizeof(wintypes.DWORD)
        if count < size:
            return [pid for pid in array[:count] if pid > 4]
        size *= 2


def _identity(handle):
    """(image name, creation time) so a reused process ID is never restored by mistake."""
    created, exited, kernel_time, user_time = (wintypes.FILETIME() for _ in range(4))
    if not kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in (created, exited, kernel_time, user_time))):
        return None
    buffer = ctypes.create_unicode_buffer(32768)
    length = wintypes.DWORD(len(buffer))
    if not kernel.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(length)):
        return None
    return Path(buffer.value).name.lower(), (created.dwHighDateTime << 32) | created.dwLowDateTime


def _masks(handle):
    process, system = ctypes.c_size_t(), ctypes.c_size_t()
    if not kernel.GetProcessAffinityMask(handle, ctypes.byref(process), ctypes.byref(system)):
        return None
    return process.value, system.value


class Fence:
    def __init__(self, bench, fence, log):
        self.bench, self.fence, self.log = bench, fence, log
        self.moved = {}  # pid -> (identity, original mask)
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _pass(self):
        for pid in pids():
            if pid == os.getpid() or pid in self.moved:
                continue
            handle = kernel.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SET_INFORMATION, False, pid)
            if not handle:
                continue
            try:
                identity, masks = _identity(handle), _masks(handle)
                if identity is None or masks is None or identity[0] in EXEMPT:
                    continue
                if masks[0] in (self.bench, self.fence):
                    continue
                if kernel.SetProcessAffinityMask(handle, self.fence):
                    self.moved[pid] = (identity, masks[0])
            finally:
                kernel.CloseHandle(handle)

    def _loop(self):
        while not self.stop.is_set():
            self._pass()
            self.stop.wait(2.0)

    def start(self):
        self.thread.start()

    def holding(self):
        return len(self.moved)

    def close(self):
        self.stop.set()
        self.thread.join()
        restored = strays = 0
        for pid, (identity, original) in self.moved.items():
            handle = kernel.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SET_INFORMATION, False, pid)
            if not handle:
                continue
            try:
                masks = _masks(handle)
                if _identity(handle) == identity and masks and masks[0] == self.fence:
                    restored += bool(kernel.SetProcessAffinityMask(handle, original))
            finally:
                kernel.CloseHandle(handle)
        for pid in pids():
            if pid == os.getpid():
                continue  # This runner stays behind the fence between sessions.
            handle = kernel.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SET_INFORMATION, False, pid)
            if not handle:
                continue
            try:
                masks = _masks(handle)
                if masks and masks[0] == self.fence:
                    strays += bool(kernel.SetProcessAffinityMask(handle, masks[1]))
            finally:
                kernel.CloseHandle(handle)
        self.log(f"fence released: moved {len(self.moved)}, restored {restored}, "
                 f"returned {strays} processes started inside the fence to the system mask")


def sessions(args):
    candidate = dict(PTG_SUBJECT_SHA=os.environ.get("PTG_SUBJECT_SHA", ""), BUILD_RUN=os.environ.get("BUILD_RUN", ""))
    shipping = dict(PTG_SUBJECT_SHA=os.environ.get("PTG_BASELINE_SHA", ""), BUILD_RUN=os.environ.get("BASELINE_RUN", ""))
    release = ["--guard", args.candidate, "--baseline", args.baseline, "--nuewframe", args.nuewframe]
    if args.power == "battery":
        return [("battery-release", release + ["--descriptive"], candidate)]
    planned = [("control", ["--guard", args.baseline, "--baseline", args.baseline, "--nuewframe", args.nuewframe],
                shipping),
               ("release-1", release, candidate), ("release-2", release, candidate),
               ("rivals", ["--guard", args.candidate, "--sysprims", args.sysprims, "--processkit", args.processkit],
                candidate)]
    if args.diagnostic_guard:
        planned.append(("diagnostic", ["--guard", args.diagnostic_guard, "--noconsole", args.noconsole,
                                       "--noadvapi", args.noadvapi], candidate))
    if args.only:
        # A void or unstarted session is run once in place under the same design.
        planned = [session for session in planned if session[0] in args.only]
    return planned


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("candidate", "baseline", "nuewframe", "sysprims", "processkit", "testkit"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("diagnostic-guard", "noconsole", "noadvapi"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--blocks", type=int, default=1032)
    parser.add_argument("--power", choices=("mains", "battery"), default="mains")
    parser.add_argument("--bench-mask", type=lambda text: int(text, 16), default=0x2222)
    parser.add_argument("--fence-mask", type=lambda text: int(text, 16), default=0xCCCC,
                        help="hex mask for all other processes; 0 runs unfenced")
    parser.add_argument("--gap-seconds", type=int, default=300)
    parser.add_argument("--only", nargs="+", metavar="SESSION",
                        help="run only these sessions, into an OUTPUT that does not hold them yet")
    parser.add_argument("--include", type=Path, nargs="*", default=[],
                        help="earlier sessions to place in the record as exploratory")
    args = parser.parse_args()
    if bool(args.diagnostic_guard) != bool(args.noconsole) or bool(args.noconsole) != bool(args.noadvapi):
        parser.error("--diagnostic-guard, --noconsole and --noadvapi go together")
    if args.bench_mask & args.fence_mask:
        parser.error("bench and fence masks overlap")
    args.output.mkdir(parents=True, exist_ok=bool(args.only))
    log_path = args.output / "run.log"

    def log(text):
        line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {text}"
        print(line, flush=True)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    fenced = args.fence_mask and args.power == "mains"
    if fenced and not kernel.SetProcessAffinityMask(wintypes.HANDLE(-1), args.fence_mask):
        raise ctypes.WinError(ctypes.get_last_error())
    done = []
    for index, (name, arm_args, identity) in enumerate(sessions(args)):
        if index:
            log(f"gap of {args.gap_seconds} s")
            time.sleep(args.gap_seconds)
        if args.power == "mains" and not on_mains():
            log(f"{name}: not on mains power; stopping before this session")
            break
        fence = Fence(args.bench_mask, args.fence_mask, log) if fenced else None
        try:
            if fence:
                fence.start()
                time.sleep(15)
                log(f"{name}: fence holds {fence.holding()} processes on {args.fence_mask:#x}")
            command = [sys.executable, "-I", "-B", str(TESTS / "campaign" / "windows_slot_job.py"), "--run",
                       str(SESSION_DEADLINE_S), sys.executable, "-I", "-B", str(HERE / "windows_release_speed.py"),
                       "--arch", "x64", "--testkit", str(args.testkit), "--blocks", str(args.blocks),
                       "--output", str(args.output / name), *map(str, arm_args)]
            environment = dict(os.environ, **identity)
            log(f"{name}: start, mains={on_mains()}")
            with (args.output / f"{name}.log").open("w", encoding="utf-8") as output:
                code = run_on_mask(command, args.bench_mask, environment, output)
            log(f"{name}: exit {code}, mains={on_mains()}")
        finally:
            if fence:
                fence.close()
        if (args.output / name / "design.json").exists():
            done.append(args.output / name)
    room = windows_data_room.build(args.output / "data-room", done, args.include)
    log(f"review record: {room}")
    return 0 if len(done) == len(sessions(args)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
