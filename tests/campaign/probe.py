# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Survivor probe: is any named process still alive?

Usage: probe.py PID [PID ...]

Exit 0 reports no observed live process and writes nothing. Exit 1
reports the first live process observed at a numeric PID as one JSON
line ({"pid":123,"identity":"pid_only"}). The probe does not verify
that this is the original process generation.
Exit 2 reports a usage or inspection error as one JSON line with
"pid" and "native_error" fields. The PID is null for invalid arguments;
the native error is null when the platform supplies no error number.
All arguments are validated first. A live process takes precedence
over an unresolved check on another PID.

On Windows the probe opens each PID for synchronization and checks
whether the handle is signaled. An access-denied open leaves liveness
unresolved. Elsewhere it uses a zero-signal probe. It checks only the
PIDs supplied for this slot.
"""

import os
import sys

ERROR_INVALID_PARAMETER = 87
MAX_WINDOWS_PID = 0xFFFFFFFF


def pid_alive_windows(pid):
    import _winapi

    if not 0 < pid <= MAX_WINDOWS_PID:
        raise OSError("process ID is outside the Windows DWORD range")
    try:
        handle = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, pid)
    except OSError as error:
        if error.winerror == ERROR_INVALID_PARAMETER:
            return False
        raise
    try:
        state = _winapi.WaitForSingleObject(handle, 0)
    finally:
        _winapi.CloseHandle(handle)
    if state == _winapi.WAIT_OBJECT_0:
        return False
    if state == _winapi.WAIT_TIMEOUT:
        return True
    raise OSError(f"unexpected process wait result: {state}")


def pid_alive_posix(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def write_failure(details):
    import json

    print(json.dumps(details))


def main(argv):
    if not argv:
        write_failure({"pid": None, "native_error": None})
        return 2
    pids = []
    for text in argv:
        try:
            pid = int(text)
        except ValueError:
            pid = 0
        if pid <= 0 or (sys.platform == "win32" and pid > MAX_WINDOWS_PID):
            write_failure({"pid": None, "native_error": None})
            return 2
        pids.append(pid)

    check = pid_alive_windows if sys.platform == "win32" else pid_alive_posix
    unresolved = None
    for pid in pids:
        try:
            alive = check(pid)
        except (OSError, OverflowError) as error:
            if unresolved is None:
                native_error = getattr(error, "winerror", None)
                if native_error is None:
                    native_error = getattr(error, "errno", None)
                unresolved = {"pid": pid, "native_error": native_error}
            continue
        if alive:
            write_failure({"pid": pid, "identity": "pid_only"})
            return 1
    if unresolved is not None:
        write_failure(unresolved)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
