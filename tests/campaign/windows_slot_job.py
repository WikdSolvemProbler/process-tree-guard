# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Private containment for one Windows campaign slot."""

import _winapi
import base64
import sys
import ctypes
import msvcrt
import os
import subprocess
import time
from contextlib import ExitStack, contextmanager
from ctypes import wintypes
from functools import cmp_to_key


JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION = 1
JOB_OBJECT_BASIC_PROCESS_ID_LIST = 3
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
JOB_OBJECT_LIMIT_PRIORITY_CLASS = 0x0020
PROC_THREAD_ATTRIBUTE_HANDLE_LIST = 0x00020002
PROC_THREAD_ATTRIBUTE_JOB_LIST = 0x0002000D
EXTENDED_STARTUPINFO_PRESENT = 0x00080000
CREATE_UNICODE_ENVIRONMENT = 0x00000400
STARTF_USESTDHANDLES = 0x00000100
STARTF_USESHOWWINDOW = 0x00000001
CLEANUP_EXIT_CODE = 0xE0000071
CLEANUP_TIMEOUT_S = 5.0
BUILD_MEMBER_CAPTURE_S = 0.250
BUILD_MEMBER_LIMIT = 4096
PROCESS_WAIT_QUERY = 0x00101000


class StartupInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("reserved", wintypes.LPWSTR),
        ("desktop", wintypes.LPWSTR),
        ("title", wintypes.LPWSTR),
        ("x", wintypes.DWORD),
        ("y", wintypes.DWORD),
        ("width", wintypes.DWORD),
        ("height", wintypes.DWORD),
        ("columns", wintypes.DWORD),
        ("rows", wintypes.DWORD),
        ("fill", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("show", wintypes.WORD),
        ("reserved2_size", wintypes.WORD),
        ("reserved2", ctypes.c_void_p),
        ("stdin", wintypes.HANDLE),
        ("stdout", wintypes.HANDLE),
        ("stderr", wintypes.HANDLE),
    ]


class StartupInfoEx(ctypes.Structure):
    _fields_ = [("info", StartupInfo), ("attributes", ctypes.c_void_p)]


class ProcessInformation(ctypes.Structure):
    _fields_ = [
        ("process", wintypes.HANDLE),
        ("thread", wintypes.HANDLE),
        ("pid", wintypes.DWORD),
        ("tid", wintypes.DWORD),
    ]


class BasicLimitInformation(ctypes.Structure):
    _fields_ = [
        ("process_user_time", ctypes.c_int64),
        ("job_user_time", ctypes.c_int64),
        ("flags", wintypes.DWORD),
        ("min_working_set", ctypes.c_size_t),
        ("max_working_set", ctypes.c_size_t),
        ("active_process_limit", wintypes.DWORD),
        ("affinity", ctypes.c_size_t),
        ("priority_class", wintypes.DWORD),
        ("scheduling_class", wintypes.DWORD),
    ]


class ExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("basic", BasicLimitInformation),
        ("io_counters", ctypes.c_uint64 * 6),
        ("process_memory_limit", ctypes.c_size_t),
        ("job_memory_limit", ctypes.c_size_t),
        ("peak_process_memory", ctypes.c_size_t),
        ("peak_job_memory", ctypes.c_size_t),
    ]


class BasicAccountingInformation(ctypes.Structure):
    _fields_ = [
        ("total_user_time", ctypes.c_int64),
        ("total_kernel_time", ctypes.c_int64),
        ("period_user_time", ctypes.c_int64),
        ("period_kernel_time", ctypes.c_int64),
        ("total_page_faults", wintypes.DWORD),
        ("total_processes", wintypes.DWORD),
        ("active_processes", wintypes.DWORD),
        ("total_terminated_processes", wintypes.DWORD),
    ]


class BuildJobProcessIds(ctypes.Structure):
    _fields_ = [("assigned", wintypes.DWORD), ("listed", wintypes.DWORD),
                ("ids", ctypes.c_size_t * BUILD_MEMBER_LIMIT)]


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def _bind(name, args, result, library=_kernel32):
    function = getattr(library, name)
    function.argtypes = args
    function.restype = result
    return function


CreateJobObjectW = _bind(
    "CreateJobObjectW", [ctypes.c_void_p, wintypes.LPCWSTR], wintypes.HANDLE)
SetInformationJobObject = _bind(
    "SetInformationJobObject",
    [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD], wintypes.BOOL)
QueryInformationJobObject = _bind(
    "QueryInformationJobObject",
    [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
     ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL)
TerminateJobObject = _bind(
    "TerminateJobObject", [wintypes.HANDLE, wintypes.UINT], wintypes.BOOL)
InitializeProcThreadAttributeList = _bind(
    "InitializeProcThreadAttributeList",
    [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
     ctypes.POINTER(ctypes.c_size_t)], wintypes.BOOL)
UpdateProcThreadAttribute = _bind(
    "UpdateProcThreadAttribute",
    [ctypes.c_void_p, wintypes.DWORD, ctypes.c_size_t, ctypes.c_void_p,
     ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL)
DeleteProcThreadAttributeList = _bind(
    "DeleteProcThreadAttributeList", [ctypes.c_void_p], None)
CompareStringOrdinal = _bind(
    "CompareStringOrdinal",
    [wintypes.LPCWSTR, ctypes.c_int, wintypes.LPCWSTR, ctypes.c_int, wintypes.BOOL],
    ctypes.c_int)
GetConsoleCP = _bind("GetConsoleCP", [], wintypes.UINT)
OpenProcess = _bind(
    "OpenProcess", [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE)
IsProcessInJob = _bind(
    "IsProcessInJob", [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)], wintypes.BOOL)
GetProcessId = _bind("GetProcessId", [wintypes.HANDLE], wintypes.DWORD)
GetProcessTimes = _bind(
    "GetProcessTimes", [wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4, wintypes.BOOL)
CreateProcessW = _bind(
    "CreateProcessW",
    [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p,
     wintypes.BOOL, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR,
     ctypes.POINTER(StartupInfo), ctypes.POINTER(ProcessInformation)], wintypes.BOOL)


def _checked(value, operation):
    if not value:
        code = ctypes.get_last_error()
        raise ctypes.WinError(code, f"{operation}: {ctypes.FormatError(code)}")
    return value


_campaign_desktop = None


@contextmanager
def quiet_campaign_desktop():
    """Bind the actual driver and its Job roots to a nonvisible station."""
    global _campaign_desktop
    user = ctypes.WinDLL("user32", use_last_error=True)
    handle, dword, pointer = wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p
    create_station = _bind("CreateWindowStationW", [wintypes.LPCWSTR, dword, dword, pointer], handle, user)
    get_station = _bind("GetProcessWindowStation", [], handle, user)
    set_station = _bind("SetProcessWindowStation", [handle], wintypes.BOOL, user)
    close_station = _bind("CloseWindowStation", [handle], wintypes.BOOL, user)
    create_desktop = _bind("CreateDesktopW", [wintypes.LPCWSTR, wintypes.LPCWSTR, pointer,
                                             dword, dword, pointer], handle, user)
    get_desktop = _bind("GetThreadDesktop", [dword], handle, user)
    set_desktop = _bind("SetThreadDesktop", [handle], wintypes.BOOL, user)
    close_desktop = _bind("CloseDesktop", [handle], wintypes.BOOL, user)
    get_information = _bind("GetUserObjectInformationW", [handle, ctypes.c_int, pointer,
                                                           dword, ctypes.POINTER(dword)],
                            wintypes.BOOL, user)

    def read(object_handle, kind, value):
        needed = dword()
        _checked(get_information(object_handle, kind, ctypes.byref(value),
                                 ctypes.sizeof(value), ctypes.byref(needed)),
                 "GetUserObjectInformationW")
        return value

    def object_name(object_handle):
        return read(object_handle, 2, ctypes.create_unicode_buffer(256)).value  # UOI_NAME

    def is_visible(station):
        return bool(read(station, 1, (dword * 3)())[2] & 1)  # UOI_FLAGS / WSF_VISIBLE

    thread_id = _bind("GetCurrentThreadId", [], dword)()
    original_station = _checked(get_station(), "GetProcessWindowStation")
    original_desktop = _checked(get_desktop(thread_id), "GetThreadDesktop")
    previous_scope = _campaign_desktop
    station = desktop = None
    try:
        if is_visible(original_station):
            # An unnamed station works without administrator privileges.
            # The session can share that station, so give the desktop its own name.
            station = _checked(create_station(None, 0, 0x10000000, None), "CreateWindowStationW")
            _checked(set_station(station), "SetProcessWindowStation")
            if is_visible(_checked(get_station(), "GetProcessWindowStation")):
                raise OSError("test driver's window station is visible after binding")
            desktop = _checked(create_desktop(f"ptg-campaign-{os.getpid()}", None, None,
                                              0, 0x10000000, None), "CreateDesktopW")
            _checked(set_desktop(desktop), "SetThreadDesktop")
        active_station = _checked(get_station(), "GetProcessWindowStation")
        active_desktop = _checked(get_desktop(thread_id), "GetThreadDesktop")
        station_name, desktop_name = object_name(active_station), object_name(active_desktop)
        if (not station_name or not desktop_name or is_visible(active_station)
                or (station is not None and station_name != object_name(station))
                or (desktop is not None and desktop_name != object_name(desktop))):
            raise OSError("test driver's nonvisible station and desktop could not be verified")
        _campaign_desktop = f"{station_name}\\{desktop_name}"
        yield
    finally:
        _campaign_desktop = previous_scope
        if station is not None:
            cleanup_error = None

            def cleanup(function, object_handle, operation):
                nonlocal cleanup_error
                try:
                    _checked(function(object_handle), operation)
                    return True
                except OSError as error:
                    if cleanup_error is None:
                        cleanup_error = error
                    return False

            station_restored = cleanup(set_station, original_station, "restore process window station")
            if station_restored:
                desktop_restored = cleanup(set_desktop, original_desktop, "restore thread desktop")
                if desktop is not None and desktop_restored:
                    cleanup(close_desktop, desktop, "CloseDesktop")
                cleanup(close_station, station, "CloseWindowStation")
            if cleanup_error is not None:
                if sys.exc_info()[1] is None:
                    raise cleanup_error
                print(f"quiet Windows desktop cleanup failed: {cleanup_error}", file=sys.stderr)


def _cleanup_remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("build Job cleanup deadline elapsed")
    return remaining


def _process_generation(handle):
    pid = _checked(GetProcessId(handle), "GetProcessId")
    created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
    _checked(GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                            ctypes.byref(kernel), ctypes.byref(user)), "GetProcessTimes")
    birth = (created.dwHighDateTime << 32) | created.dwLowDateTime
    if not birth:
        raise OSError("process creation time unavailable")
    return pid, birth


def _wait_build_member(member, deadline):
    handle, generation = member
    milliseconds = int(_cleanup_remaining(deadline) * 1000)
    status = _winapi.WaitForSingleObject(handle, milliseconds)
    _cleanup_remaining(deadline)
    if status == _winapi.WAIT_TIMEOUT:
        raise TimeoutError("retained build process did not signal")
    if status != _winapi.WAIT_OBJECT_0:
        raise OSError(f"unexpected retained build process wait status {status:#x}")
    if _process_generation(handle) != generation:
        raise OSError("retained build process generation differs")
    _cleanup_remaining(deadline)


def _compare_env_keys(first, second):
    # CompareStringOrdinal returns 1/2/3 for less/equal/greater.
    return _checked(CompareStringOrdinal(first, -1, second, -1, True),
                    "CompareStringOrdinal(environment keys)") - 2


def _environment_block(env):
    if env is None:
        return None
    entries = list(env.items())
    for key, value in entries:
        if not isinstance(key, str) or not isinstance(value, str):
            raise TypeError("environment can only contain strings")
        if "\0" in key or "\0" in value:
            raise ValueError("embedded null character in environment")
        if not key or "=" in key[1:]:
            raise ValueError("illegal environment variable name")
    entries.sort(key=cmp_to_key(
        lambda first, second: _compare_env_keys(first[0], second[0])))
    # Stable sort keeps the last spelling/value of case-equivalent keys.
    block = "\0".join(
        f"{key}={value}" for index, (key, value) in enumerate(entries)
        if index + 1 == len(entries)
        or _compare_env_keys(key, entries[index + 1][0]) != 0)
    # create_unicode_buffer supplies the second NUL, even for an empty block.
    return ctypes.create_unicode_buffer(block + "\0")


class _Process:
    def __init__(self, argv, handle, pid):
        self._argv = argv
        self._handle = handle
        self.pid = pid

    def wait(self, timeout):
        status = _winapi.WaitForSingleObject(self._handle, max(0, int(timeout * 1000)))
        if status == _winapi.WAIT_TIMEOUT:
            raise subprocess.TimeoutExpired(self._argv, timeout)
        if status != _winapi.WAIT_OBJECT_0:
            raise OSError(f"unexpected process wait status {status:#x}")
        return _winapi.GetExitCodeProcess(self._handle)

    def close(self):
        handle = self._handle
        if handle is not None:
            _winapi.CloseHandle(handle)
            self._handle = None


class OriginalProcessCustodyError(OSError):
    """Native creation succeeded but the original handle was not published."""


class SlotJob:
    def __init__(self, *, retain_build_members=False, priority_class=None):
        self._retain_build_members = retain_build_members
        self._original_build_member = None
        self._handle = _checked(CreateJobObjectW(None, None), "CreateJobObjectW")
        try:
            limits = ExtendedLimitInformation()
            limits.basic.flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if priority_class is not None:
                # Every process in the slot, original and descendants, runs at this class.
                limits.basic.flags |= JOB_OBJECT_LIMIT_PRIORITY_CLASS
                limits.basic.priority_class = priority_class
            _checked(SetInformationJobObject(
                self._handle, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                ctypes.byref(limits), ctypes.sizeof(limits)),
                "SetInformationJobObject(KILL_ON_JOB_CLOSE)")
        except BaseException:
            self.close()
            raise

    def launch(self, argv, creationflags, *, stdin, stdout, stderr, cwd=None,
               command_line=None, env=None, hide_window=None):
        """Create the original process already in this Job, with the same stdio."""
        if self._handle is None:
            raise OSError("slot Job is closed")
        if self._original_build_member is not None:
            raise OSError("build Job already launched its original process")
        if hide_window is None:
            # This module also runs directly under python -I as the build entry.
            hide_window = os.environ.get("PTG_TEST_ALLOW_TERMINAL_POPUPS") != "1"
        command_text = subprocess.list2cmdline(argv) if command_line is None else command_line
        if "\0" in command_text:
            raise ValueError("embedded null character")
        command = ctypes.create_unicode_buffer(command_text)
        environment = _environment_block(env)
        process = ProcessInformation()
        try:
            with ExitStack() as resources:
                parent = _winapi.GetCurrentProcess()
                null_fd = None
                stdio = (wintypes.HANDLE * 3)()
                for index, stream in enumerate((stdin, stdout, stderr)):
                    if stream == subprocess.DEVNULL:
                        if null_fd is None:
                            null_fd = os.open(os.devnull, os.O_RDWR)
                            resources.callback(os.close, null_fd)
                        fd = null_fd
                    else:
                        fd = stream.fileno()
                    handle = _winapi.DuplicateHandle(
                        parent, msvcrt.get_osfhandle(fd), parent, 0, True,
                        _winapi.DUPLICATE_SAME_ACCESS)
                    resources.callback(_winapi.CloseHandle, handle)
                    stdio[index] = handle

                size = ctypes.c_size_t()
                InitializeProcThreadAttributeList(None, 2, 0, ctypes.byref(size))
                _checked(size.value, "InitializeProcThreadAttributeList(size)")
                attributes = ctypes.create_string_buffer(size.value)
                _checked(InitializeProcThreadAttributeList(
                    attributes, 2, 0, ctypes.byref(size)),
                    "InitializeProcThreadAttributeList")
                resources.callback(DeleteProcThreadAttributeList, attributes)
                jobs = (wintypes.HANDLE * 1)(self._handle)
                for attribute, values in ((PROC_THREAD_ATTRIBUTE_HANDLE_LIST, stdio),
                                          (PROC_THREAD_ATTRIBUTE_JOB_LIST, jobs)):
                    _checked(UpdateProcThreadAttribute(
                        attributes, 0, attribute, values, ctypes.sizeof(values), None, None),
                        f"UpdateProcThreadAttribute({attribute:#x})")

                startup = StartupInfoEx()
                startup.info.size = ctypes.sizeof(startup)
                startup.info.flags = STARTF_USESTDHANDLES
                # The stdio-only handle list deliberately prevents implicit
                # desktop inheritance, so name the verified context explicitly.
                if _campaign_desktop is not None:
                    startup.info.desktop = _campaign_desktop
                if hide_window or _campaign_desktop is not None:
                    startup.info.flags |= STARTF_USESHOWWINDOW
                    startup.info.show = subprocess.SW_HIDE
                startup.info.stdin, startup.info.stdout, startup.info.stderr = stdio
                startup.attributes = ctypes.cast(attributes, ctypes.c_void_p)
                flags = creationflags | EXTENDED_STARTUPINFO_PRESENT | CREATE_UNICODE_ENVIRONMENT
                try:
                    _checked(CreateProcessW(
                        None, command, None, None, True, flags, environment, cwd,
                        ctypes.byref(startup.info), ctypes.byref(process)), "CreateProcessW")
                finally:
                    if process.thread:
                        _winapi.CloseHandle(process.thread)
            if self._retain_build_members:
                parent = _winapi.GetCurrentProcess()
                retained = _winapi.DuplicateHandle(
                    parent, process.process, parent, PROCESS_WAIT_QUERY, False, 0)
                try:
                    generation = _process_generation(retained)
                    if generation[0] != process.pid:
                        raise OSError("retained original build process ID differs")
                    self._original_build_member = (retained, generation)
                except BaseException:
                    _winapi.CloseHandle(retained)
                    raise
            return _Process(argv, process.process, process.pid)
        except BaseException as error:
            if process.process:
                try:
                    _winapi.CloseHandle(process.process)
                except OSError as close_error:
                    if isinstance(error, Exception):
                        raise OriginalProcessCustodyError(
                            f"post-create failure: {error}; original handle close failed: {close_error}") from error
                    if hasattr(error, "add_note"):
                        error.add_note(f"original handle close failed: {close_error}")
                if isinstance(error, Exception):
                    raise OriginalProcessCustodyError(f"post-create failure: {error}") from error
            raise

    def _active_processes(self):
        if self._handle is None:
            raise OSError("slot Job is closed")
        accounting = BasicAccountingInformation()
        _checked(QueryInformationJobObject(
            self._handle, JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION,
            ctypes.byref(accounting), ctypes.sizeof(accounting), None),
            "QueryInformationJobObject(BasicAccountingInformation)")
        return accounting.active_processes

    def drain(self, *, deadline=None):
        """Terminate remaining members and prove the Job empty before returning."""
        local_deadline = time.monotonic() + CLEANUP_TIMEOUT_S
        deadline = local_deadline if deadline is None else min(deadline, local_deadline)
        if self._retain_build_members:
            return self._drain_build(deadline)
        before = self._active_processes()
        after = before
        if before:
            _checked(TerminateJobObject(self._handle, CLEANUP_EXIT_CODE), "TerminateJobObject")
            after = self._active_processes()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"slot Job did not drain within {CLEANUP_TIMEOUT_S:g} seconds")
            if after == 0:
                return {"active_before": before, "terminated": bool(before), "active_after": after}
            time.sleep(min(remaining, 0.005))
            after = self._active_processes()

    def drain_pricing(self, original, receipt):
        """Confirm Job emptiness and the original process under one reserve."""
        deadline = time.monotonic() + CLEANUP_TIMEOUT_S
        receipt.update(self.drain(deadline=deadline))
        receipt["original_terminal"] = None
        if original is not None:
            original.wait(timeout=_cleanup_remaining(deadline))
            receipt["original_terminal"] = True
        receipt["active_after"] = self._active_processes()
        if time.monotonic() >= deadline or receipt["active_after"]:
            raise OSError("pricing Job cleanup could not be confirmed")

    def _capture_build_members(self, deadline, retained):
        _cleanup_remaining(deadline)
        listing = BuildJobProcessIds()
        returned = wintypes.DWORD()
        _checked(QueryInformationJobObject(self._handle, JOB_OBJECT_BASIC_PROCESS_ID_LIST,
                                           ctypes.byref(listing), ctypes.sizeof(listing),
                                           ctypes.byref(returned)),
                 "QueryInformationJobObject(BasicProcessIdList)")
        _cleanup_remaining(deadline)
        count = listing.listed
        needed = BuildJobProcessIds.ids.offset + count * ctypes.sizeof(ctypes.c_size_t)
        if (count != listing.assigned or count > BUILD_MEMBER_LIMIT
                or not needed <= returned.value <= ctypes.sizeof(listing)):
            raise OSError("build Job process-ID listing incomplete")
        seen = set()
        for index in range(count):
            _cleanup_remaining(deadline)
            pid = listing.ids[index]
            if not 0 < pid <= 0xffffffff or pid in seen:
                raise OSError("build Job returned an invalid process ID")
            seen.add(pid)
            handle = _checked(OpenProcess(PROCESS_WAIT_QUERY, False, pid), "OpenProcess(build Job member)")
            try:
                member = wintypes.BOOL()
                _checked(IsProcessInJob(handle, self._handle, ctypes.byref(member)),
                         "IsProcessInJob(build Job member)")
                generation = _process_generation(handle)
                if not member.value or generation[0] != pid:
                    raise OSError("opened process is not the observed build Job member")
                _cleanup_remaining(deadline)
                retained.append((handle, generation))
            except BaseException:
                _winapi.CloseHandle(handle)
                raise

    def _drain_build(self, deadline):
        # A single snapshot and bounded handle acquisition leave most of the
        # original reserve available for stopping and waiting. A PID snapshot
        # does not cover every process generation that may enter the Job.
        now = time.monotonic()
        capture_deadline = now + min(BUILD_MEMBER_CAPTURE_S, (deadline - now) / 4)
        before = None
        capture_fault = None
        retained = []
        try:
            try:
                _cleanup_remaining(capture_deadline)
                active = self._active_processes()
                _cleanup_remaining(capture_deadline)
                before = active
                if before:
                    self._capture_build_members(capture_deadline, retained)
            except (OSError, MemoryError, OverflowError) as error:
                capture_fault = error
            finally:
                # A failed listing or partial handle capture must never
                # suppress the stop request for an active or unknown Job.
                if before is None or before:
                    _checked(TerminateJobObject(self._handle, CLEANUP_EXIT_CODE), "TerminateJobObject")

            if self._original_build_member is not None:
                _wait_build_member(self._original_build_member, deadline)
            for process in retained:
                _wait_build_member(process, deadline)
            _cleanup_remaining(deadline)
            after = self._active_processes()
            _cleanup_remaining(deadline)
            if capture_fault is not None:
                raise OSError("build Job member capture could not be confirmed") from capture_fault
            if after:
                raise OSError("build Job still has active processes after retained waits")
            return {"active_before": before, "terminated": bool(before), "active_after": after}
        finally:
            for handle, _ in retained:
                _winapi.CloseHandle(handle)

    def close(self):
        handle = self._handle
        try:
            if handle is not None:
                _winapi.CloseHandle(handle)
                self._handle = None
        finally:
            if self._original_build_member is not None:
                _winapi.CloseHandle(self._original_build_member[0])
                self._original_build_member = None


def _run_build(seconds, payload):
    deadline = time.monotonic() + seconds
    command = base64.b64decode(payload, validate=True).decode("utf-8")
    cmd = os.path.join(os.environ["SystemRoot"], "System32", "cmd.exe")
    argv = [cmd, "/c", command]
    # Preserve the original cmd.exe /c suffix verbatim, including the
    # quoted vcvars batch path and its shell command separator.
    command_line = f'"{cmd}" /c {command}'
    return _run_until(deadline, argv, command_line)


def _run_until(deadline, argv, command_line=None):
    # Keep an attached console when stdout or stderr may be a console handle.
    # A caller without a console gets a child without a visible console window.
    creationflags = 0 if GetConsoleCP() else subprocess.CREATE_NO_WINDOW
    job = SlotJob(retain_build_members=True)
    proc = None
    try:
        if deadline - time.monotonic() <= CLEANUP_TIMEOUT_S:
            return 124
        try:
            proc = job.launch(argv, creationflags, stdin=subprocess.DEVNULL,
                              stdout=sys.stdout, stderr=sys.stderr, command_line=command_line)
            code = proc.wait(deadline - CLEANUP_TIMEOUT_S - time.monotonic())
        except subprocess.TimeoutExpired:
            code = 124
        finally:
            job.drain(deadline=deadline)
        return code
    finally:
        try:
            if proc is not None:
                proc.close()
        finally:
            job.close()


if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1:3] == ["--build", "1800"]:
            result = _run_build(1800, sys.argv[3])
        elif len(sys.argv) >= 4 and sys.argv[1] == "--run":
            seconds = int(sys.argv[2])
            if not CLEANUP_TIMEOUT_S < seconds <= 7200:
                raise ValueError("deadline outside supported range")
            result = _run_until(time.monotonic() + seconds, sys.argv[3:])
        else:
            result = 125
    except (OSError, ValueError):
        result = 125
    raise SystemExit(result)
