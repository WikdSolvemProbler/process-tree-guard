# SPDX-License-Identifier: Apache-2.0
"""Best-effort native phase observer for one Windows relay benchmark slot."""

import _winapi
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import time

import windows_slot_job as native


ASSOCIATE_COMPLETION_PORT = 7
COMPLETION_KEY = 1
ACTIVE_PROCESS_ZERO = 4
NEW_PROCESS = 6
EXIT_PROCESS = 7
ABNORMAL_EXIT_PROCESS = 8
WAIT_TIMEOUT = 258
CAPTURE_NS = 50_000_000
PACKET_LIMIT = 32


class _Association(ctypes.Structure):
    _fields_ = [("key", ctypes.c_void_p), ("port", wintypes.HANDLE)]


_create_port = native._bind(
    "CreateIoCompletionPort",
    [wintypes.HANDLE, wintypes.HANDLE, ctypes.c_size_t, wintypes.DWORD],
    wintypes.HANDLE,
)
_dequeue = native._bind(
    "GetQueuedCompletionStatus",
    [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
     ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_void_p), wintypes.DWORD],
    wintypes.BOOL,
)
_image_name = native._bind(
    "QueryFullProcessImageNameW",
    [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)],
    wintypes.BOOL,
)


class _Unobserved(Exception):
    def __init__(self, reason, winerror=None):
        super().__init__(reason)
        self.reason = reason
        self.winerror = winerror


def _require(condition, reason):
    if not condition:
        raise _Unobserved(reason)


def _native(result, reason):
    if not result:
        raise _Unobserved(reason, ctypes.get_last_error())
    return result


def _path(path):
    return os.path.normcase(os.path.normpath(path))


def _terminal(handle):
    state = _winapi.WaitForSingleObject(handle, 0)
    _require(state in (_winapi.WAIT_OBJECT_0, _winapi.WAIT_TIMEOUT), "invalid_wait")
    return state == _winapi.WAIT_OBJECT_0


def _times(handle):
    created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
    _native(native.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                                   ctypes.byref(kernel), ctypes.byref(user)), "process_times")
    return ((created.dwHighDateTime << 32) | created.dwLowDateTime,
            (exited.dwHighDateTime << 32) | exited.dwLowDateTime)


class ObservedJob(native.SlotJob):
    """Borrow the stock wrapper handle; retain at most one verified relay handle."""

    def __init__(self, relay: Path, observation: dict):
        self._observation = observation
        self._port = None
        self._armed = False
        self._launched_ns = None
        self._relay = None
        self._relay_pid = None
        self._root = None
        self._set("missing", "not_launched")
        super().__init__()
        try:
            self._expected_image = _path(relay.resolve(strict=True))
            self._port = _native(_create_port(wintypes.HANDLE(-1), None, 0, 1), "create_port")
            association = _Association(COMPLETION_KEY, self._port)
            _native(native.SetInformationJobObject(
                self._handle, ASSOCIATE_COMPLETION_PORT, ctypes.byref(association),
                ctypes.sizeof(association)), "associate_port")
            self._armed = True
        except Exception as error:
            self._failure(error, "observer_setup")
            self._close_observer_handle("_port")
        except BaseException:
            self.close()
            raise

    def _set(self, status, reason=None, winerror=None, **times):
        self._observation.clear()
        self._observation.update(status=status, **times)
        if reason is not None:
            self._observation["reason"] = reason
        if isinstance(winerror, int):
            self._observation["winerror"] = winerror

    def _failure(self, error, fallback):
        self._set("unobserved", getattr(error, "reason", fallback),
                  getattr(error, "winerror", None))

    def _close_observer_handle(self, name):
        handle = getattr(self, name)
        if handle is not None:
            try:
                _winapi.CloseHandle(handle)
            except OSError as error:
                self._failure(error, "observer_handle_close")
            else:
                setattr(self, name, None)

    def _packet(self, milliseconds):
        code, key, value = wintypes.DWORD(), ctypes.c_size_t(), ctypes.c_void_p()
        if not _dequeue(self._port, ctypes.byref(code), ctypes.byref(key),
                        ctypes.byref(value), milliseconds):
            error = ctypes.get_last_error()
            if error == WAIT_TIMEOUT and value.value is None:
                return None
            raise _Unobserved("completion_dequeue", error)
        _require(key.value == COMPLETION_KEY, "unexpected_completion_key")
        if code.value in (NEW_PROCESS, EXIT_PROCESS, ABNORMAL_EXIT_PROCESS):
            _require(value.value is not None and 0 < value.value <= 0xffffffff,
                     "invalid_notification_pid")
        return code.value, value.value

    def _member(self, handle, pid):
        seen = _native(native.GetProcessId(handle), "get_process_id")
        _require(seen == pid, "process_id_mismatch")
        member = wintypes.BOOL()
        _native(native.IsProcessInJob(handle, self._handle, ctypes.byref(member)),
                "job_membership_query")
        _require(member.value, "process_outside_job")

    def _open_relay(self, pid, deadline):
        self._relay = _native(native.OpenProcess(native.PROCESS_WAIT_QUERY, False, pid),
                              "open_notified_process")
        self._member(self._relay, pid)
        image = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(image))
        _native(_image_name(self._relay, 0, image, ctypes.byref(size)), "process_image_query")
        _require(_path(image.value) == self._expected_image, "unexpected_member_image")
        _require(time.perf_counter_ns() < deadline, "capture_deadline")
        self._relay_pid = pid

    def _capture(self, root):
        deadline = self._launched_ns + CAPTURE_NS
        packets = 0
        while packets < PACKET_LIMIT:
            _require(not _terminal(root._handle), "wrapper_ended_before_capture")
            remaining = deadline - time.perf_counter_ns()
            _require(remaining >= 1_000_000, "capture_deadline")
            packet = self._packet(min(5, remaining // 1_000_000))
            if packet is None:
                continue
            packets += 1
            code, pid = packet
            if code == NEW_PROCESS:
                if pid != root.pid:
                    self._open_relay(pid, deadline)
                    return
            elif code == ACTIVE_PROCESS_ZERO or (code == EXIT_PROCESS and pid == root.pid):
                raise _Unobserved("job_or_wrapper_ended_before_capture")
            else:
                raise _Unobserved("unexpected_notification_before_capture")
        raise _Unobserved("completion_packet_limit")

    def launch(self, *args, **kwargs):
        try:
            root = super().launch(*args, **kwargs)
        except BaseException:
            if self._armed:
                self._set("missing", "stock_launch_failed")
            self._close_observer_handle("_port")
            raise
        self._launched_ns = time.perf_counter_ns()
        if self._armed:
            self._root = root
            try:
                self._capture(root)
            except Exception as error:
                self._failure(error, "observer_capture")
                self._close_observer_handle("_relay")
            except BaseException:
                self._root = None
                try:
                    root.close()  # Stock custody has not yet reached the caller.
                except OSError as error:
                    self._failure(error, "unpublished_wrapper_close")
                finally:
                    self._close_observer_handle("_relay")
                    self._close_observer_handle("_port")
                raise
        return root

    def remaining_wait(self, timeout):
        """Charge capture to the original wait budget from stock launch return."""
        if self._launched_ns is None:
            return timeout
        elapsed = (time.perf_counter_ns() - self._launched_ns) / 1_000_000_000
        return max(0.0, timeout - elapsed)

    def _finish(self, receipt):
        _require(receipt["active_before"] == 0 and receipt["active_after"] == 0
                 and not receipt["terminated"], "forced_or_nonempty_drain")
        accounting = native.BasicAccountingInformation()
        _native(native.QueryInformationJobObject(
            self._handle, native.JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION,
            ctypes.byref(accounting), ctypes.sizeof(accounting), None), "job_accounting")
        _require(accounting.total_processes == 2 and accounting.active_processes == 0,
                 "job_not_exactly_two_assignments")
        root, relay = self._root, self._relay
        for _ in range(PACKET_LIMIT):
            packet = self._packet(0)
            if packet is None:
                break
            code, pid = packet
            if code == ACTIVE_PROCESS_ZERO and pid is None:
                continue
            _require(code in (NEW_PROCESS, EXIT_PROCESS) and pid in (root.pid, self._relay_pid),
                     "unexpected_settled_notification")
        else:
            raise _Unobserved("completion_packet_limit")
        # Stock launch assigned the wrapper atomically, and capture verified the
        # relay in this exact Job. Both original handles are still held.
        _require(_terminal(root._handle) and _terminal(relay), "process_not_terminal")
        wrapper_birth, wrapper_exit = _times(root._handle)
        relay_birth, relay_exit = _times(relay)
        if min(wrapper_birth, relay_birth, relay_exit, wrapper_exit) == 0:
            self._set("invalid", "zero_process_time")
            return
        stages = dict(pre_100ns=relay_birth - wrapper_birth,
                      payload_100ns=relay_exit - relay_birth,
                      post_100ns=wrapper_exit - relay_exit,
                      wrapper_100ns=wrapper_exit - wrapper_birth)
        if wrapper_birth <= relay_birth <= relay_exit <= wrapper_exit:
            self._set("ok", **stages)
        else:
            self._set("invalid", "invalid_process_time_order", **stages)

    def drain(self, *, deadline=None):
        try:
            receipt = super().drain(deadline=deadline)
        except BaseException:
            self._set("unobserved", "stock_drain_failed")
            raise
        else:
            if self._relay_pid is not None:
                try:
                    self._finish(receipt)
                except Exception as error:
                    self._failure(error, "observer_after_drain")
            return receipt
        finally:
            self._root = None
            self._relay_pid = None
            self._close_observer_handle("_relay")
            self._close_observer_handle("_port")

    def close(self):
        try:
            super().close()
        finally:
            self._close_observer_handle("_relay")
            self._close_observer_handle("_port")
