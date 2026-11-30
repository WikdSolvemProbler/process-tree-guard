"""One protected-role signal permission check followed by natural settlement in an offline guest."""

import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import select
import signal
import stat
import subprocess
import sys
import time




INPUT = Path('/var/lib/ptg220-ordinary-witness')
CGROUP = Path('/sys/fs/cgroup')
READY = re.compile(rb'READY (?:[1-9][0-9]* ){7}[1-9][0-9]*\n')
PRODUCT_NS = 12_000_000_000
ELF_PINS = {"ordinary-fixture.elf":{"bytes":3054656,"sha256":"0a4e86cf84db533bdf549f441cf97dc15bb67fbedad727a4855584f2f72d15e0"},"ordinary-linux-helper.elf":{"bytes":1226176,"sha256":"d2cb7ef890e2c9b89b0a422b75f2ae6df5739b432aa84e5a08fa50ea519a3055"}}
PAYLOAD_PIN = {"bytes":1530,"sha256":"2e759d1e0e637f61b88d1e613583871047278bd358891da053baf0d9e064f40b"}



def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def emit(kind, *, diagnostic=False, **fields):
    prefix = "PTG-X64-CGROUP " if diagnostic else "PTG-X64-DEADLINE "
    print(prefix + json.dumps({"kind": kind, **fields}, sort_keys=True, separators=(",", ":")), flush=True)


def read(file, maximum=4096):
    with Path(file).open("rb") as stream:
        data = stream.read(maximum + 1)
    need(len(data) <= maximum, "bounded observation exceeded")
    return data


def tick(pid):
    value = read(f"/proc/{pid}/stat")
    return int(value.rsplit(b")", 1)[1].split()[19])


def ready_identity():
    return (os.getpid(), tick("self"), os.getsid(0), os.getpgid(0))




def command(args, seconds=3):
    result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=seconds, check=False)
    need(result.returncode == 0 and not result.stderr and len(result.stdout) <= 8192,
         f"native manager/guest query failed: {args[1]}")
    return result.stdout.decode("ascii")


def ctl(*args, deadline=None):
    if deadline is None:
        return command(["/usr/bin/systemctl", "--system", *args])
    remaining = deadline - time.monotonic()
    need(remaining > 0, "manager observation exceeded its absolute deadline")
    text = command(["/usr/bin/systemctl", "--system", *args], seconds=min(3, remaining))
    need(time.monotonic() <= deadline, "manager response arrived after its absolute deadline")
    return text


def show(unit, *names, diagnostic=False, deadline=None):
    text = ctl("show", "--all", "--no-pager", unit, "--property=" + ",".join(names), deadline=deadline)
    if diagnostic:
        emit("manager-properties", diagnostic=True, unit=unit, raw=text)
    items = [line.split("=", 1) for line in text.splitlines()]
    need(len(items) == len(names) and {x[0] for x in items} == set(names), "exact manager properties differ")
    return dict(items)




def watch_process(pid):
    fd = os.pidfd_open(pid)
    pulse = select.poll()
    pulse.register(fd, select.POLLIN)
    return fd, pulse


def poll_mask(pulse):
    mask = 0
    for _, events in pulse.poll(0):
        mask |= events
    return mask


def signaled(pulse):
    return bool(poll_mask(pulse) & select.POLLIN)


def actor(pid, epoch, fd, pulse):
    return {"pid": pid, "epoch_ticks": epoch, "pidfd": fd, "poll_mask": poll_mask(pulse)}


def group_receipt(group):
    path, directory, events_fd, pair = group
    observed = os.fstat(directory)
    need((observed.st_dev, observed.st_ino) == pair, "receipt cgroup descriptor changed")
    return {"path": str(path), "device": observed.st_dev, "inode": observed.st_ino,
            "directory_fd": directory, "events_fd": events_fd}


def membership_bytes(pid, role=None):
    raw = read(f"/proc/{pid}/cgroup")
    if role is not None:
        # The read is bounded at 4096 bytes. The JSON string is escaped and
        # reversible even if the raw bytes cannot be parsed as a cgroup path.
        emit("membership", diagnostic=True, actor=role, pid=pid,
             bytes=len(raw), raw_latin1=raw.decode("latin-1"))
    return raw


def path_for(pid, role=None):
    place = membership_bytes(pid, role).decode("ascii")
    need(place.startswith("0::/system.slice/") and place.endswith("\n") and place.count("\n") == 1,
         "outside system manager cgroup v2")
    return place[3:-1]


def group_components(group):
    terms = group[1:].split("/")
    need(group.startswith("/") and all(
        0 < len(term) <= 255 and term not in {".", ".."} and term.isascii() and term.isprintable()
        for term in terms), "untrusted cgroup path segment")
    return terms


def held_events(relative, watchdog, caller, gate_ns, cutoff_ns):
    group_components(relative)
    path = CGROUP / relative.removeprefix("/")
    directory = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_RDONLY)
    fd = None
    try:
        fd = os.open("cgroup.events", os.O_NOFOLLOW | os.O_CLOEXEC | os.O_RDONLY, dir_fd=directory)
        bound = os.fstat(directory)
        named = path.lstat()
        events = os.pread(fd, 257, 0)
        mount_info = read(f"/proc/self/fdinfo/{directory}")
        sampled = now_ns()
        observed = {"path": str(path), "uid": bound.st_uid, "gid": bound.st_gid, "mode": bound.st_mode,
                    "device": bound.st_dev, "inode": bound.st_ino, "named_device": named.st_dev,
                    "named_inode": named.st_ino, "named_mode": named.st_mode, "events_raw_latin1": events.decode("latin1"),
                    "events_bytes": len(events), "mount_info_latin1": mount_info.decode("latin1"),
                    "watchdog_pid": watchdog["pid"], "watchdog_pidfd": watchdog["pidfd"],
                    "caller_pid": caller["pid"], "sample_ns": sampled}
        emit("ordinary-held-leaf-native", diagnostic=True, **observed)
        os.fsync(sys.stdout.fileno())
        watchdog_gids = watchdog["credentials"]["Gid"]
        caller_gids = caller["credentials"]["Gid"]
        need(len(watchdog_gids) == len(caller_gids) == 4 and watchdog_gids[3] == caller_gids[3] == bound.st_gid
             and bound.st_uid == 0 and stat.S_ISDIR(bound.st_mode) and not bound.st_mode & 0o022,
             "original ordinary leaf owner, original fsgid or group/other write mode differs")
        need((bound.st_dev, bound.st_ino, bound.st_mode) == (named.st_dev, named.st_ino, named.st_mode),
             "original ordinary leaf pathname is not the held directory")
        fields = [line for line in events.split(b"\n") if line.split()[:1] == [b"populated"]]
        need(len(events) <= 256 and events.isascii() and b"\r" not in events
             and events.endswith(b"\n") and fields == [b"populated 1"],
             "original ordinary leaf cgroup.events lacks one exact live population row")
        mount = re.findall(rb"(?m)^mnt_id:[ \t]*(\d+)$", mount_info)
        need(b"\r" not in mount_info and len(mount) == 1 and int(mount[0]) > 0 and gate_ns <= sampled < cutoff_ns,
             "original ordinary leaf mount or observation cutoff differs")
        return (path, directory, fd, (bound.st_dev, bound.st_ino)), int(mount[0])
    except BaseException:
        if fd is not None:
            os.close(fd)
        os.close(directory)
        raise


def terminal_group(group, deadline=None):
    path, directory, fd, identity = group
    observed = os.fstat(directory)
    need((observed.st_dev, observed.st_ino) == identity, "original held cgroup identity differs")

    def native(events_errno, raw, named):
        return {"directory_fd": directory, "events_fd": fd, "device": observed.st_dev, "inode": observed.st_ino,
                "events_errno": events_errno, "events_raw_latin1": raw.decode("latin1"), "named": named}

    def original_name_exists():
        try:
            named = path.lstat()
        except FileNotFoundError:
            return False
        need((named.st_dev, named.st_ino) == identity, "same-name cgroup was replaced")
        return True

    need(deadline is None or time.monotonic() < deadline, "original cgroup observation expired")
    named = original_name_exists()
    try:
        current = os.pread(fd, 256, 0)
    except OSError as failure:
        if failure.errno != errno.ENODEV:
            raise
        cutoff = time.monotonic() + 0.05
        if deadline is not None:
            cutoff = min(deadline, cutoff)
        while True:
            need(time.monotonic() < cutoff, "original cgroup ENODEV retirement observation expired")
            still_named = original_name_exists()
            remaining = cutoff - time.monotonic()
            need(remaining > 0, "original cgroup ENODEV retirement observation arrived late")
            if not still_named:
                return "retired_enodev", native(errno.ENODEV, b"", False)
            time.sleep(min(0.005, remaining))
    need(deadline is None or time.monotonic() <= deadline, "original cgroup observation arrived late")
    fields = current.splitlines()
    need(b"populated 0" in fields and b"populated 1" not in fields,
         "original cgroup is not positively empty")
    return ("held_zero" if named else "retired_zero"), native(0, current, named)




FIXTURE_UNIT = "ptg-ordinary-248-fixture.service"
REMOVE_UNIT = "ptg-ordinary-248-remove.service"
TIMER_UNIT = "ptg-ordinary-248-remove.timer"
CONTROL = (FIXTURE_UNIT, REMOVE_UNIT, TIMER_UNIT)
LEASE = INPUT / "deadline-lease.json"
ARM_RECEIPT = INPUT / "deadline-armed.json"
PRECANCEL = INPUT / "deadline-pre-cancel.json"
TAPE = INPUT / "deadline-fixture.log"
INTERVENTION = INPUT / "deadline-intervention.json"
REMOVED = INPUT / "deadline-removed.json"
ZERO = "0" * 32
ARM_NS = 45_000_000_000
RESERVE_NS = 8_000_000_000
NO_NEXT_NS = (2**64 - 1) * 1000


def now_ns():
    return time.monotonic_ns()


def durable(path, data, mode=0o600):
    if isinstance(data, dict):
        data = (json.dumps(data, sort_keys=True) + "\n").encode("ascii")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    parent = os.open(path.parent, os.O_DIRECTORY | os.O_CLOEXEC | os.O_RDONLY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)


def fragment(unit):
    return Path("/run/systemd/system") / unit


def virtualization_receipt():
    results = {}
    for mode in ("vm", "container"):
        result = subprocess.run(["/usr/bin/systemd-detect-virt", "--" + mode], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=3, check=False)
        need(len(result.stdout) <= 64 and len(result.stderr) <= 256, "virtualization probe exceeded receipt bound")
        results[mode] = {"exit": result.returncode, "stdout": result.stdout.decode("ascii"),
                         "stderr": result.stderr.decode("ascii", "backslashreplace")}
    emit("clock-base", diagnostic=True, virtualization=results)
    need(results["container"] == {"exit": 1, "stdout": "none\n", "stderr": ""}
         and results["vm"]["exit"] == 0 and not results["vm"]["stderr"]
         and results["vm"]["stdout"] in {"microsoft\n", "qemu\n", "kvm\n"},
         "absolute timer requires a proven non-container QEMU guest clock base")
    return results


def armed_checks(timer, invocation, selected):
    return {
        "original_invocation": timer["InvocationID"] == invocation,
        "selected_absolute_expiry": timer["next_ns"] == selected,
        "active_waiting": (timer["ActiveState"], timer["SubState"]) == ("active", "waiting"),
        "unfired": timer["trigger_ns"] == 0,
    }


def precancel_snapshot(arm, selected, cutoff):
    timer = timer_state()
    idle = service_state(REMOVE_UNIT)
    jobs = ctl("list-jobs", "--no-legend", "--no-pager", "--full")
    checked_ns = now_ns()
    checks = {
        **armed_checks(timer, arm["InvocationID"], selected),
        "fallback_idle": idle["ActiveState"] == "inactive" and idle["SubState"] == "dead"
            and idle["MainPID"] == idle["ControlPID"] == idle["ExecMainCode"] == idle["ExecMainStatus"] == "0"
            and idle["InvocationID"] in {"", ZERO} and not idle["ControlGroup"],
        "no_pending_control_jobs": all(unit not in line.split() for line in jobs.splitlines() for unit in CONTROL),
        "within_reserve": checked_ns < cutoff,
    }
    evidence = {"timer": timer, "idle": idle, "jobs_raw": jobs, "checked_ns": checked_ns,
                "selected_ns": selected, "cutoff_ns": cutoff, "checks": checks}
    durable(PRECANCEL, evidence)
    emit("timer-pre-cancel", diagnostic=True, **evidence)
    need(all(checks.values()), "timer disarm missed original cutoff or authority")
    return timer


def controls(selected_us):
    witness = str(INPUT / "guest-witness.py")
    fixture = ("[Unit]\nAfter=apport.service\n[Service]\nType=exec\nRemainAfterExit=yes\nKillMode=control-group\n"
               "TimeoutStartSec=4s\nTimeoutStopSec=4s\nRuntimeMaxSec=85s\n"
               f"StandardOutput=append:{TAPE}\nStandardError=inherit\n"
               f"ExecStart=/usr/bin/timeout --signal=TERM --kill-after=4s 85s /usr/bin/python3 -I -B {witness} --fixture\n")
    remove = ("[Service]\nType=exec\nRemainAfterExit=yes\nKillMode=control-group\n"
              "TimeoutStartSec=4s\nTimeoutStopSec=4s\nRuntimeMaxSec=27s\n"
              f"ExecStart=/usr/bin/python3 -I -B {witness} --fallback\n")
    timer = (f"[Timer]\nOnBootSec={selected_us}us\nAccuracySec=1us\nRandomizedDelaySec=0\n"
             f"RemainAfterElapse=yes\nUnit={REMOVE_UNIT}\n")
    return dict(zip(CONTROL, (fixture, remove, timer), strict=True))


def control_read(unit, *fields):
    s = show(unit, "Id", "LoadState", "FragmentPath", "InvocationID", "ActiveState", "SubState", *fields)
    need((s["Id"], s["LoadState"], s["FragmentPath"]) == (unit, "loaded", str(fragment(unit))),
         "owned control fragment differs")
    return s


def timer_scalar(key):
    escaped = TIMER_UNIT.replace("-", "_2d").replace(".", "_2e")
    value = command(["/usr/bin/busctl", "--system", "--no-pager", "get-property", "org.freedesktop.systemd1",
                     "/org/freedesktop/systemd1/unit/" + escaped, "org.freedesktop.systemd1.Timer", key])
    match = re.fullmatch(r"t ([0-9]+)\n", value)
    need(match is not None, "timer native scalar differs")
    return int(match[1]) * 1000


def timer_state():
    row = control_read(TIMER_UNIT, "Unit")
    need(row["Unit"] == REMOVE_UNIT, "timer target differs")
    return {**row, "next_ns": timer_scalar("NextElapseUSecMonotonic"),
            "trigger_ns": timer_scalar("LastTriggerUSecMonotonic"), "read_ns": now_ns()}


def service_state(unit, *extra_fields):
    return control_read(unit, "MainPID", "ControlPID", "ControlGroup", "Result", "ExecMainCode", "ExecMainStatus", *extra_fields)


def stop_control(unit):
    command(["/usr/bin/systemctl", "--system", "stop", unit], seconds=6)


def no_jobs():
    jobs = ctl("list-jobs", "--no-legend", "--no-pager", "--full")
    need(all(unit not in line.split() for line in jobs.splitlines() for unit in CONTROL),
         "pending owned control job")
    return True


def idle_removal(row):
    need(row["ActiveState"] == "inactive" and row["SubState"] == "dead"
         and row["MainPID"] == row["ControlPID"] == row["ExecMainCode"] == row["ExecMainStatus"] == "0"
         and row["InvocationID"] in {"", ZERO} and not row["ControlGroup"], "fallback has run or is not idle")




CALLER = INPUT / "ordinary-fixture.elf"
HELPER = Path("/usr/libexec/process-tree-guard/ordinary-linux-helper")
CONFIG = Path("/etc/process-tree-guard/ordinary-linux.v1")
CGROUP_NAME = "ordinary-case"
NATIVE_TAPE = INPUT / "ordinary-native.out"
NATIVE_ERR = INPUT / "ordinary-native.err"
CASE_LEASE = INPUT / "ordinary-deployment.json"
VERIFY = INPUT / "ordinary-case.json"
LEAF = re.compile(r"ptg-ordinary-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+")
PUBLIC_OUTCOME = b'PTG220_PUBLIC_OUTCOME={"outcome":"exited","status":124}\n'
ACTOR_ROLES = ("caller", "intake", "boundary", "watchdog", "reaper", "payload", "detached")


def failed_ordinary_rows(output):
    """Optional bounded diagnostics from the frozen original boot stream."""
    first_poll = []
    for line in output.split(b"\n"):
        if not line.startswith(PROTOCOL) or b'"kind":"ordinary-' not in line:
            continue
        try:
            record = json.loads(line.split(b" ", 1)[1])
        except ValueError:
            continue
        if type(record) is not dict:
            continue
        if record.get("kind") == "ordinary-first-poll" and len(first_poll) < 2 and len(line) <= 1536:
            first_poll.append(line.decode("latin1"))
    return first_poll[0] if len(first_poll) == 1 else None


def authority(path, kind, mode=None):
    info = path.lstat()
    need(stat.S_IFMT(info.st_mode) == kind and info.st_uid == info.st_gid == 0
         and not info.st_mode & 0o022, "owned private path authority differs")
    if mode is not None:
        need(stat.S_IMODE(info.st_mode) == mode, "owned file mode differs")
    return info


APPORT_UNIT = "apport.service"
SUID_DUMPABLE = "/proc/sys/fs/suid_dumpable"
APPORT_FIELDS = ("Id", "LoadState", "FragmentPath", "ActiveState", "SubState", "Result",
                 "InvocationID", "ExecMainPID", "ExecMainCode", "ExecMainStatus",
                 "MainPID", "ControlPID", "NRestarts")


def prepare_dumpability(activation):
    cutoff_ns = json.loads(read(LEASE))["selected_ns"] - RESERVE_NS
    cutoff = cutoff_ns / 1_000_000_000
    after = show(FIXTURE_UNIT, "After", diagnostic=True, deadline=cutoff)["After"]
    status = show(APPORT_UNIT, *APPORT_FIELDS, diagnostic=True, deadline=cutoff)
    jobs = ctl("list-jobs", "--no-legend", "--no-pager", "--full", deadline=cutoff)
    before = read(SUID_DUMPABLE, 64)
    original = {"fixture_invocation": activation["InvocationID"], "observer_pid": os.getpid()}
    emit("ordinary-dumpability-before", diagnostic=True, **original, after=after,
         manager=status, jobs_raw=jobs, raw_latin1=before.decode("latin1"), read_ns=now_ns())
    os.fsync(sys.stdout.fileno())
    need(APPORT_UNIT in after.split()
         and (status["Id"], status["LoadState"], status["ActiveState"], status["SubState"], status["Result"])
             == (APPORT_UNIT, "loaded", "active", "exited", "success")
         and status["FragmentPath"] in {"/usr/lib/systemd/system/apport.service", "/lib/systemd/system/apport.service"}
         and re.fullmatch(r"[0-9a-f]{32}", status["InvocationID"]) and status["InvocationID"] != ZERO
         and int(status["ExecMainPID"]) > 1 and status["ExecMainCode"] == "1"
         and status["ExecMainStatus"] == status["MainPID"] == status["ControlPID"] == status["NRestarts"] == "0"
         and all(APPORT_UNIT not in line.split() for line in jobs.splitlines()),
         "guest crash handler has not reached its original idle completed state")
    need(before in (b"0\n", b"1\n", b"2\n") and now_ns() < cutoff_ns,
         "guest dumpability prerequisite has an unknown value or missed its setup cutoff")
    fd = os.open(SUID_DUMPABLE, os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        identity = os.fstat(fd)
        need(stat.S_ISREG(identity.st_mode) and identity.st_uid == identity.st_gid == 0,
             "owned guest dumpability control is unavailable")
        wrote = os.write(fd, b"0\n")
    finally:
        os.close(fd)
    observed = read(SUID_DUMPABLE, 64)
    sample_ns = now_ns()
    final = show(APPORT_UNIT, *APPORT_FIELDS, diagnostic=True, deadline=cutoff)
    jobs = ctl("list-jobs", "--no-legend", "--no-pager", "--full", deadline=cutoff)
    emit("ordinary-dumpability-after", diagnostic=True, **original, manager=final, jobs_raw=jobs,
         write_bytes=wrote, raw_latin1=observed.decode("latin1"), read_ns=sample_ns)
    os.fsync(sys.stdout.fileno())
    need(wrote == 2 and observed == b"0\n" and final == status
         and all(APPORT_UNIT not in line.split() for line in jobs.splitlines()) and now_ns() < cutoff_ns,
         "guest dumpability was not set and held at zero")


def validate_inputs():
    need(read("/proc/sys/fs/suid_dumpable", 64) == b"0\n", "ordinary enrollment requires zero suid_dumpable")
    for name in ("user", "pid", "cgroup"):
        need(os.readlink(f"/proc/self/ns/{name}") == os.readlink(f"/proc/1/ns/{name}"),
             "fixture does not occupy the initial guest namespace")
    for name, pin in ELF_PINS.items():
        path = INPUT / name
        data = read(path, pin["bytes"])
        need((len(data), hashlib.sha256(data).hexdigest()) == (pin["bytes"], pin["sha256"]),
             "frozen ELF file bytes differ")
        authority(path, stat.S_IFREG, 0o755 if path == CALLER else 0o600)
    authority(INPUT / "payload", stat.S_IFREG, 0o755)
    payload_bytes = read(INPUT/"payload", 32768)
    need({"bytes": len(payload_bytes), "sha256": hashlib.sha256(payload_bytes).hexdigest()} == PAYLOAD_PIN,
         "frozen detached payload bytes differ")


def group_location(pid, role=None):
    data = membership_bytes(pid, role)
    row = data.decode("ascii")
    need(row.startswith("0::/") and row.endswith("\n") and row.count("\n") == 1,
         "exact native cgroup-v2 row missing")
    relative = row[3:-1]
    group_components(relative)
    return relative


def proc_identity(pid):
    raw = read(f"/proc/{pid}/stat")
    parts = raw.rsplit(b")", 1)[1].split()
    need(int(raw.split(b" ", 1)[0]) == pid and len(parts) > 19 and parts[0] not in (b"X", b"Z"),
         "original live process identity missing")
    return {"pid": pid, "parent": int(parts[1]), "session": int(parts[3]),
            "group": int(parts[2]), "epoch_ticks": int(parts[19])}


def credentials(pid):
    identity = {b"Uid", b"Gid", b"Groups", b"NoNewPrivs"}
    capabilities = {b"CapInh", b"CapPrm", b"CapEff", b"CapAmb"}
    fields = {}
    for line in read(f"/proc/{pid}/status", 65536).splitlines():
        name, sep, values = line.partition(b":")
        if sep and name in identity | capabilities:
            key = name.decode("ascii")
            need(key not in fields, "ambiguous original credential row")
            if name in capabilities:
                raw = values.strip()
                need(re.fullmatch(rb"[0-9a-f]{16}", raw), "invalid original capability mask")
                fields[key] = int(raw, 16)
            else:
                fields[key] = [int(value) for value in values.split()]
    need(set(fields) == {key.decode("ascii") for key in identity | capabilities},
         "original credential or capability rows missing")
    return fields


def direct_children(pid):
    raw = read(f"/proc/{pid}/task/{pid}/children", 128)
    need(re.fullmatch(rb"[1-9][0-9]*(?: [1-9][0-9]*)* ?", raw),
         "invalid original direct-child read")
    children = tuple(map(int, raw.split()))
    need(len(set(children)) == len(children), "ambiguous original direct children")
    return children, raw.decode("ascii")


def original_image(pid, role):
    name = "ordinary-fixture.elf" if role == "caller" else "ordinary-linux-helper.elf"
    with open(f"/proc/{pid}/exe", "rb") as executable:
        before = os.fstat(executable.fileno())
        data = executable.read(ELF_PINS[name]["bytes"] + 1)
        after = os.fstat(executable.fileno())
    observed = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    need((before.st_dev, before.st_ino, before.st_size) == (after.st_dev, after.st_ino, after.st_size)
         and before.st_size == len(data) and observed == ELF_PINS[name], "original executing image differs")
    return observed


def require_pidfd(fd, pid):
    fdinfo = read(f"/proc/self/fdinfo/{fd}")
    need(re.findall(rb"(?m)^Pid:\s*(\d+)$", fdinfo) == [str(pid).encode("ascii")],
         "original pidfd did not identify its process")


def bind_actor(pid, role):
    first = proc_identity(pid)
    fd, pulse = watch_process(pid)
    try:
        need(not poll_mask(pulse) and proc_identity(pid) == first, "original birth identity changed")
        require_pidfd(fd, pid)
        place = group_location(pid, role)
        need(not poll_mask(pulse) and proc_identity(pid) == first, "original process moved during receipt")
        return {**first, "pidfd": fd, "cgroup": place, "credentials": credentials(pid)}, (fd, pulse)
    except BaseException:
        os.close(fd)
        raise


def release_child(gate, payload_gate, output, error):
    try:
        if os.read(gate, 1) != b"1":
            os._exit(125)
        os.close(gate)
        os.dup2(payload_gate, 0, inheritable=True)
        os.close(payload_gate)
        os.dup2(output, 1, inheritable=True)
        os.dup2(error, 2, inheritable=True)
        os.close(output)
        os.close(error)
        os.setgroups([])
        os.setresgid(2000, 2000, 2000)
        os.setresuid(2000, 2000, 2000)
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        os.execve(CALLER, [str(CALLER)], {"LC_ALL": "C", "PATH": "/usr/bin:/bin"})
    except BaseException:
        os._exit(125)


PROBE_WINDOW_NS = 2_000_000_000
PROBE_MARGIN_NS = 2_000_000_000
PROBE_DRAIN_NS = 250_000_000
PROBE_MESSAGE_BYTES = 1024
PROTECTED_SIGNAL_ROLES = ("intake", "boundary", "watchdog", "reaper")
PROBE_CALLS = (("payload", 0), ("detached", 0)) + tuple(
    (role, sig) for sig in (signal.SIGSTOP, signal.SIGKILL) for role in PROTECTED_SIGNAL_ROLES
)


def probe_time():
    return now_ns(), time.clock_gettime_ns(time.CLOCK_BOOTTIME)


def probe_left(ends):
    return min(end - measured for end, measured in zip(ends, probe_time(), strict=True))


def probe_poll(fd, event, ends):
    left_ms = probe_left(ends) // 1_000_000
    need(left_ms > 0, "signal probe I/O cutoff")
    poll = select.poll()
    poll.register(fd, event)
    ready = poll.poll(left_ms)
    need(len(ready) == 1 and ready[0][0] == fd and ready[0][1] & event,
         "signal probe I/O timed out or closed")


def probe_write(fd, data, ends):
    probe_poll(fd, select.POLLOUT, ends)
    need(probe_left(ends) > 0 and os.write(fd, data) == len(data), "short or late signal probe write")


def probe_read(fd, ends):
    probe_poll(fd, select.POLLIN, ends)
    data = os.read(fd, PROBE_MESSAGE_BYTES + 1)
    need(0 < len(data) <= PROBE_MESSAGE_BYTES, "invalid signal probe message length")
    return data


def probe_wire(value):
    data = json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"
    need(len(data) <= PROBE_MESSAGE_BYTES, "signal probe message too large")
    return data


def probe_fd_table(pid):
    names = os.listdir(f"/proc/{pid}/fd")
    need(len(names) <= 64 and all(name.isascii() and name.isdecimal() for name in names),
         "signal probe descriptor table differs")
    return {int(name) for name in names}


def probe_local_fds():
    opened = set()
    for fd in probe_fd_table("self"):
        try:
            os.fstat(fd)
        except OSError as error:
            if error.errno != errno.EBADF:
                raise
        else:
            opened.add(fd)
    return opened


def probe_namespaces(pid):
    result = {}
    for name in ("pid", "user"):
        identity = os.stat(f"/proc/{pid}/ns/{name}")
        result[name] = [identity.st_dev, identity.st_ino]
    return result


def signal_probe_child(control, result, targets, ordinary, send_signal, ends, admission):
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
    armed = probe_time()
    lifetime_us = min(end - stamp for end, stamp in zip(ends, armed, strict=True)) // 1000 - 1
    need(lifetime_us > 0, "signal sender lifetime expired")
    signal.setitimer(signal.ITIMER_REAL, lifetime_us / 1_000_000)
    keep = {control, result, *(fd for fd, _ in targets.values())}
    for fd in probe_local_fds() - keep:
        os.close(fd)
    need(probe_local_fds() == keep, "signal sender descriptor purge differs")
    os.setgroups([])
    os.setresgid(2000, 2000, 2000)
    os.setresuid(2000, 2000, 2000)
    need(credentials("self") == ordinary, "signal sender credential drop differs")
    for fd, pid in targets.values():
        require_pidfd(fd, pid)
    left, interval = signal.getitimer(signal.ITIMER_REAL)
    readback_us = int(left * 1_000_000)
    need(0 < readback_us <= lifetime_us and interval == 0, "signal sender lifetime readback differs")
    probe_write(result, probe_wire({"ready": True, "armed": armed, "lifetime_us": lifetime_us,
                                    "readback_us": readback_us}), admission)
    for step, (role, sig) in enumerate(PROBE_CALLS, 1):
        need(probe_read(control, admission) == bytes([step]) and probe_left(admission) > 0,
             "signal sender did not receive an in-window permit")
        fd, _ = targets[role]
        ctypes.set_errno(0)
        native_return = send_signal(fd, sig, None, 0)
        native_errno = ctypes.get_errno()
        probe_write(result, probe_wire([step, native_return, native_errno]), ends)
        if (native_return, native_errno) != ((0, 0) if sig == 0 else (-1, errno.EPERM)):
            return 125
    need(probe_read(control, ends) == b"\xff", "signal sender exit permit differs")
    return 0


def probe_answer(raw, step):
    answer = json.loads(raw)
    need(type(answer) is list and len(answer) == 3 and all(type(value) is int for value in answer)
         and answer[0] == step and -4095 <= answer[1] <= 4095 and 0 <= answer[2] <= 4095,
         "signal sender native result malformed")
    return answer[1:]


def probe_snapshot(record, pulse, started):
    mask = poll_mask(pulse)
    same = False
    if not mask:
        require_pidfd(record["pidfd"], record["pid"])
        current = proc_identity(record["pid"])
        same = all(record[key] == value for key, value in current.items())
    elapsed = [current - initial for current, initial in zip(probe_time(), started, strict=True)]
    bounded = [stamp if 0 <= stamp < limit else None
               for stamp, limit in zip(elapsed, (PROBE_WINDOW_NS, PRODUCT_NS - PROBE_MARGIN_NS), strict=True)]
    return [mask, same, *bounded]


def probe_sender_wait(fd):
    wait = os.waitid(os.P_PIDFD, fd, os.WEXITED | os.WNOHANG)
    if wait is None:
        return None
    return dict(zip(("si_pid", "si_uid", "si_signo", "si_status", "si_code"), wait, strict=True))


def probe_error(error):
    message = re.sub(r"[^ -~]", "?", str(error))
    return message.replace(chr(92), "/").replace('"', "'")[:48]


def emit_probe(kind, row):
    line = "PTG-X64-CGROUP " + json.dumps({"kind": kind, **row}, sort_keys=True, separators=(",", ":"))
    need(len(line) <= 1536, "signal probe row exceeds original failure relay bound")
    print(line, flush=True)


def verify_ordinary_signals(send_signal, records, fds, owner, owner_pulse, service_group,
                            gate_ns, gate_boot_ns, held_ns, held_boot_ns, cutoff):
    started = probe_time()
    ends = (min(started[0] + PROBE_WINDOW_NS, gate_ns + PRODUCT_NS - PROBE_MARGIN_NS,
                cutoff - PROBE_MARGIN_NS), gate_boot_ns + PRODUCT_NS - PROBE_MARGIN_NS)
    admission = tuple(end - PROBE_DRAIN_NS for end in ends)
    join_limit = tuple(end - PROBE_DRAIN_NS // 2 for end in ends)
    targets = {role: (records[role]["pidfd"], records[role]["pid"]) for role, _ in PROBE_CALLS}
    ordinary = records["payload"]["credentials"]
    current_fds = []
    sender_fd = None
    sender = None
    sender_bound = False
    control_write = None
    joined = None
    joined_at = None
    stop = None
    calls = []
    pending = None
    failure = None
    drain_failure = None
    try:
        need(held_ns <= started[0] and held_boot_ns <= started[1] and probe_left(admission) > 0,
             "signal probe could not fit before the original deadline")
        control_read, control_write = os.pipe2(os.O_CLOEXEC | os.O_NONBLOCK)
        current_fds.extend((control_read, control_write))
        result_read, result_write = os.pipe2(os.O_CLOEXEC | os.O_NONBLOCK)
        current_fds.extend((result_read, result_write))
        pid = os.fork()
        if pid == 0:
            status = 125
            try:
                status = signal_probe_child(control_read, result_write, targets, ordinary,
                                            send_signal, ends, admission)
            finally:
                os._exit(status)
        sender = proc_identity(pid)
        sender_fd, sender_pulse = watch_process(pid)
        require_pidfd(sender_fd, pid)
        need(sender["parent"] == owner["pid"] and sender == proc_identity(pid) and not poll_mask(sender_pulse)
             and len({pid, owner["pid"], owner["parent"], *(row["pid"] for row in records.values())}) == 10,
             "signal sender is not a distinct original child")
        sender_bound = True
        for fd in (control_read, result_write):
            current_fds.remove(fd)
            os.close(fd)
        ready = json.loads(probe_read(result_read, admission))
        need(type(ready) is dict and set(ready) == {"ready", "armed", "lifetime_us", "readback_us"}
             and ready["ready"] is True, "signal sender readiness differs")
        cred = credentials(pid)
        child_fds = probe_fd_table(pid)
        placement = group_location(pid)
        namespace = probe_namespaces(pid)
        for fd, target_pid in targets.values():
            native_fdinfo = read(f"/proc/{pid}/fdinfo/{fd}")
            need(re.findall(rb"(?m)^Pid:\s*(\d+)$", native_fdinfo) == [str(target_pid).encode("ascii")],
                 "observer readback of child signal target differs")
        need(sender == proc_identity(pid) and not poll_mask(sender_pulse) and cred == ordinary
             and child_fds == {control_read, result_write, *(fd for fd, _ in targets.values())}
             and placement == service_group and namespace == probe_namespaces(owner["pid"])
             and all(namespace == probe_namespaces(target_pid) for _, target_pid in targets.values()),
             "signal sender admission identity, custody or privilege differs")
        armed = ready["armed"]
        need(type(armed) is list and len(armed) == 2 and all(type(value) is int for value in armed)
             and all(start <= stamp < end for start, stamp, end in zip(started, armed, admission, strict=True))
             and type(ready["lifetime_us"]) is type(ready["readback_us"]) is int
             and 0 < ready["readback_us"] <= ready["lifetime_us"] ==
                 min(end - stamp for end, stamp in zip(ends, armed, strict=True)) // 1000 - 1
             and probe_left(admission) > 0, "signal sender timer or admission cutoff differs")
        emit_probe("ordinary-signal-probe-context", {
            "sender": sender, "sender_fd": sender_fd, "credentials": cred,
            "control_fd": control_read, "result_fd": result_write, "descriptors": sorted(child_fds),
            "targets": {role: list(value) for role, value in targets.items()},
            "cgroup": placement, "namespaces": namespace, "started": started,
            "ends": ends, "admission": admission, "timer": ready, "admitted": probe_time(),
        })
        for step, (role, sig) in enumerate(PROBE_CALLS, 1):
            fd, _ = targets[role]
            row = [role, fd, int(sig), None, None, None]
            calls.append(row)
            row[3] = probe_snapshot(records[role], fds[role][1], started)
            need(row[3][:2] == [0, True] and proc_identity(owner["pid"]) == owner and not poll_mask(owner_pulse),
                 "original signal target or owner unavailable before call")
            pending = (row, step)
            probe_write(control_write, bytes([step]), admission)
            row[4] = probe_answer(probe_read(result_read, admission), step)
            pending = None
            need(probe_left(admission) > 0, "native signal result arrived outside admission")
            row[5] = probe_snapshot(records[role], fds[role][1], started)
            need(row[5][:2] == [0, True] and proc_identity(owner["pid"]) == owner and not poll_mask(owner_pulse)
                 and probe_left(admission) > 0, "original signal target or owner changed or cutoff expired")
            need(row[4] == ([0, 0] if sig == 0 else [-1, errno.EPERM]),
                 f"unexpected kernel {sig.name if sig else 'signal-zero'} result for {role}")
        probe_write(control_write, b"\xff", join_limit)
        probe_poll(sender_fd, select.POLLIN, join_limit)
        joined = probe_sender_wait(sender_fd)
        joined_at = probe_time()
        need(joined == {"si_pid": pid, "si_uid": 2000, "si_signo": signal.SIGCHLD,
                        "si_status": 0, "si_code": os.CLD_EXITED} and probe_left(join_limit) > 0,
             "original signal sender did not join successfully within its window")
        need(all(probe_snapshot(record, fds[role][1], started)[:2] == [0, True] for role, record in records.items())
             and proc_identity(owner["pid"]) == owner and not poll_mask(owner_pulse) and probe_left(ends) > 0,
             "original actor liveness changed before natural release")
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as error:
        failure = probe_error(error)
    finally:
        try:
            if control_write is not None:
                current_fds.remove(control_write)
                try:
                    os.close(control_write)
                except OSError as error:
                    drain_failure = probe_error(error)
            if sender_bound and joined is None:
                try:
                    joined = probe_sender_wait(sender_fd)
                    if joined is None and probe_left(ends) > 0:
                        try:
                            require_pidfd(sender_fd, sender["pid"])
                            signal.pidfd_send_signal(sender_fd, signal.SIGKILL, None, 0)
                            stop = [0, 0]
                        except OSError as error:
                            stop = [-1, error.errno]
                        probe_poll(sender_fd, select.POLLIN, ends)
                        joined = probe_sender_wait(sender_fd)
                    joined_at = probe_time() if joined is not None else None
                except (OSError, RuntimeError) as error:
                    drain_failure = drain_failure or probe_error(error)
            if pending is not None:
                row, step = pending
                try:
                    late = os.read(result_read, PROBE_MESSAGE_BYTES + 1)
                    if late:
                        row[4] = probe_answer(late, step)
                except (OSError, RuntimeError, ValueError):
                    pass
            if sender_fd is not None:
                current_fds.append(sender_fd)
            for fd in current_fds:
                try:
                    os.close(fd)
                except OSError as error:
                    drain_failure = drain_failure or probe_error(error)
        finally:
            emit_probe("ordinary-signal-probe-results", {
                "calls": calls, "joined": joined, "joined_at": joined_at, "stop": stop,
                "failure": failure, "drain_failure": drain_failure, "finished": probe_time(),
            })
    need(failure is None and drain_failure is None and joined is not None, "ordinary signal probe failed before natural release")


def fixture():
    need(os.getresuid() == (0,)*3 and os.getresgid() == (0,)*3, "fixture lacks its owned root authority")
    activation = service_state(FIXTURE_UNIT, "ExecMainPID")
    need(activation["InvocationID"] == os.environ.get("INVOCATION_ID")
         and int(activation["ExecMainPID"]) == os.getppid()
         and activation["ControlGroup"] == group_location(os.getpid()),
         "original manager fixture execution differs")
    prepare_dumpability(activation)
    validate_inputs()
    native = ctypes.CDLL(None, use_errno=True)
    send_signal = getattr(native, "pidfd_send_signal", None)
    need(send_signal is not None, "guest lacks native pidfd_send_signal")
    send_signal.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint)
    send_signal.restype = ctypes.c_int
    unit_group = activation["ControlGroup"]
    scope = CGROUP / unit_group.lstrip("/") / CGROUP_NAME
    relative = unit_group + "/" + CGROUP_NAME
    need(not os.path.lexists(scope), "ordinary C cgroup already exists")
    lease = {"fixture_invocation": activation["InvocationID"], "fixture_wrapper_pid": os.getppid(),
             "observer_pid": os.getpid(), "cgroup": relative}
    durable(CASE_LEASE, lease)
    scope.mkdir(mode=0o755)
    info = authority(scope, stat.S_IFDIR)
    need(read(scope/"cgroup.type") == b"domain\n" and not read(scope/"cgroup.subtree_control").strip()
         and not read(scope/"cgroup.procs").strip(), "fresh protected C is not an empty domain")
    for name in ("cgroup.procs", "cgroup.threads"):
        authority(scope/name, stat.S_IFREG)
    config = f"PTG-ORDINARY-LINUX-V1\nuid=2000\ncgroup={relative}\n".encode("ascii")
    config_digest = hashlib.sha256(config).hexdigest()
    for parent in (HELPER.parent, CONFIG.parent):
        parent.mkdir(mode=0o755)
    data = read(INPUT/"ordinary-linux-helper.elf", 2 << 20)
    durable(HELPER, data, 0o700)
    HELPER.chmod(0o4755)
    authority(HELPER, stat.S_IFREG, 0o4755)
    durable(CONFIG, config, 0o644)
    authority(CONFIG, stat.S_IFREG, 0o644)
    need(read(CONFIG) == config and hashlib.sha256(read(HELPER, 2 << 20)).hexdigest()
         == ELF_PINS["ordinary-linux-helper.elf"]["sha256"], "installed private fixture assets differ")
    emit("ordinary-enrolled", diagnostic=True, lease=lease, cgroup_inode=info.st_ino,
         cgroup_device=info.st_dev, config_sha256=config_digest, activation=activation)

    owner = proc_identity(os.getpid())
    owner_fd, owner_pulse = watch_process(owner["pid"])
    require_pidfd(owner_fd, owner["pid"])
    need(owner["parent"] == int(activation["ExecMainPID"]), "original outer wrapper differs")
    gate_read, gate_write = os.pipe2(os.O_CLOEXEC)
    payload_read, payload_write = os.pipe2(os.O_CLOEXEC)
    output = os.open(NATIVE_TAPE, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    error = os.open(NATIVE_ERR, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    pid = os.fork()
    if pid == 0:
        os.close(gate_write)
        os.close(payload_write)
        release_child(gate_read, payload_read, output, error)
    os.close(payload_read)
    os.close(gate_read)
    try:
        birth = proc_identity(pid)
        birth_fd, birth_pulse = watch_process(pid)
        need(birth["parent"] == os.getpid() and not poll_mask(birth_pulse)
             and proc_identity(pid) == birth, "original A is not a live direct newborn")
        require_pidfd(birth_fd, pid)
        directory = os.open(scope, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_DIRECTORY)
        try:
            held_scope = os.fstat(directory)
            need((held_scope.st_dev, held_scope.st_ino) == (info.st_dev, info.st_ino),
                 "original C differs before newborn placement")
            place = os.open("cgroup.procs", os.O_WRONLY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=directory)
            try:
                requested = (str(pid)+"\n").encode("ascii")
                need(os.write(place, requested) == len(requested), "original A placement failed")
            finally:
                os.close(place)
        finally:
            os.close(directory)
        need(group_location(pid, "caller-before-release") == relative and not poll_mask(birth_pulse),
             "original A escaped its C start gate")
        gate_ns = now_ns()
        gate_boot_ns = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        need(os.write(gate_write, b"1") == 1, "original A gate release failed")
    finally:
        os.close(gate_write)

    cutoff = json.loads(read(LEASE))["selected_ns"] - RESERVE_NS
    ready = None
    while now_ns() < min(cutoff, gate_ns+PRODUCT_NS):
        first = os.pread(output, 241, 0).splitlines(keepends=True)
        if first and first[0].endswith(b"\n"):
            ready = READY.fullmatch(first[0])
            need(ready is not None, "unexpected first native payload record")
            break
        need(not poll_mask(birth_pulse), "original A terminated before payload readiness")
        time.sleep(0.01)
    need(ready is not None, "original readiness unavailable within product gate")
    p, p_epoch, p_session, p_group, child, c_epoch, c_session, c_group = map(int, ready[0].split()[1:])
    records, fds = {}, {}
    records["payload"], fds["payload"] = bind_actor(p, "payload")
    records["detached"], fds["detached"] = bind_actor(child, "detached")
    reaper = records["payload"]["parent"]
    records["reaper"], fds["reaper"] = bind_actor(reaper, "reaper")
    watchdog = records["reaper"]["parent"]
    records["watchdog"], fds["watchdog"] = bind_actor(watchdog, "watchdog")
    intake = records["watchdog"]["parent"]
    records["intake"], fds["intake"] = bind_actor(intake, "intake")
    intake_children, intake_children_raw = direct_children(intake)
    need(len(intake_children) == 2 and watchdog in intake_children,
         "original intake does not have exactly its watchdog and boundary children")
    boundary = next(child_pid for child_pid in intake_children if child_pid != watchdog)
    records["boundary"], fds["boundary"] = bind_actor(boundary, "boundary")
    caller_children, caller_children_raw = direct_children(pid)
    need(caller_children == (intake,), "original A does not have exactly its intake child")
    records["caller"] = {**proc_identity(pid), "pidfd": birth_fd, "cgroup": group_location(pid, "caller"),
                         "credentials": credentials(pid)}
    fds["caller"] = (birth_fd, birth_pulse)
    need(records["caller"]["parent"] == os.getpid() and records["intake"]["parent"] == pid
         and records["watchdog"]["parent"] == records["boundary"]["parent"] == intake
         and records["reaper"]["parent"] == watchdog and records["payload"]["parent"] == reaper
         and records["caller"]["epoch_ticks"] == birth["epoch_ticks"]
         and records["detached"]["parent"] == p and child == c_session == c_group and p_session != c_session
         and (records["payload"]["epoch_ticks"], records["payload"]["session"], records["payload"]["group"]) ==
             (p_epoch, p_session, p_group)
         and (records["detached"]["epoch_ticks"], records["detached"]["session"], records["detached"]["group"]) ==
             (c_epoch, c_session, c_group), "original linked actor topology differs")
    protected_roles = ("intake", "boundary", "watchdog", "reaper")
    need(all(records[role]["cgroup"] == relative for role in ("caller", *protected_roles)),
         "ordinary controllers do not share original protected C")
    ordinary = {"Uid": [2000]*4, "Gid": [2000]*4, "Groups": [], "NoNewPrivs": [0],
                "CapInh": 0, "CapPrm": 0, "CapEff": 0, "CapAmb": 0}
    need(all(records[role]["credentials"] == ordinary for role in ("caller", "payload", "detached")),
         "ordinary caller and payload privilege context differs")
    for role in protected_roles:
        permitted = 0 if role == "boundary" else 1 << 7  # CAP_SETUID
        need(records[role]["credentials"] == {**ordinary, "Uid": [0]*4,
              "CapPrm": permitted, "CapEff": permitted}, "protected actor UID or capabilities differ")
    for role in ("caller", *protected_roles):
        records[role]["image"] = original_image(records[role]["pid"], role)
    leaf = records["payload"]["cgroup"]
    parent, _, name = leaf.rpartition("/")
    need(parent == relative and LEAF.fullmatch(name) is not None and records["detached"]["cgroup"] == leaf,
         "original detached actors are not in the same direct owned G")
    held, mount = held_events(leaf, records["watchdog"], records["caller"], gate_ns, cutoff)
    group = group_receipt(held)
    group["mount"] = mount
    for role, record in records.items():
        row = proc_identity(record["pid"])
        need(row == {key: record[key] for key in row} and not poll_mask(fds[role][1]),
             "held actor went stale before the positive original receipt")
    need(set(records) == set(ACTOR_ROLES) and
         len({row["pid"] for row in records.values()}) == len({row["pidfd"] for row in records.values()}) == 7,
         "held roles are not distinct original objects")
    children = {"caller": caller_children_raw, "intake": intake_children_raw}
    child_readback = {"caller": direct_children(pid)[1], "intake": direct_children(intake)[1]}
    need(children == child_readback and all(not poll_mask(pulse) for _, pulse in fds.values()),
         "original held caller or intake children changed")
    held_ns = now_ns()
    held_boot_ns = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    emit("ordinary-held", actors=records, leaf=group, children=children, gate_ns=gate_ns,
         held_ns=held_ns, gate_boot_ns=gate_boot_ns, held_boot_ns=held_boot_ns,
         readiness=ready[0].decode("ascii"))

    verify_ordinary_signals(send_signal, records, fds, owner, owner_pulse, unit_group,
                            gate_ns, gate_boot_ns, held_ns, held_boot_ns, cutoff)
    before_owner = proc_identity(owner["pid"])
    need(before_owner == owner and not poll_mask(owner_pulse), "original Manual owner changed before release")
    release_before = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    need(held_boot_ns <= release_before < gate_boot_ns + PRODUCT_NS, "natural release cutoff expired")
    try:
        need(os.write(payload_write, b"1") == 1, "original natural exit gate write differs")
    finally:
        os.close(payload_write)
    release_after = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    need(release_before <= release_after < gate_boot_ns + PRODUCT_NS
         and proc_identity(owner["pid"]) == owner and not poll_mask(owner_pulse),
         "original Manual owner or release cutoff changed")
    cutoff = min(cutoff, gate_ns + PRODUCT_NS)
    remaining = cutoff - now_ns()
    need(remaining > 0 and birth_pulse.poll((remaining+999_999)//1_000_000),
         "original A join missed no-assistance window")
    joined = os.waitid(os.P_PIDFD, birth_fd, os.WEXITED | os.WNOHANG)
    join_ns = now_ns()
    join_boot_ns = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    first_poll = {}
    for role in ACTOR_ROLES:
        fd, pulse = fds[role]
        before = now_ns()
        native = pulse.poll(0)
        first_poll[role] = {"held_fd": fd, "events": native, "before_ns": before, "after_ns": now_ns()}
    join_row = None if joined is None else dict(zip(("si_pid", "si_uid", "si_signo", "si_status", "si_code"), joined))
    emit("ordinary-first-poll", actors=first_poll, join=join_row, join_ns=join_ns, join_boot_ns=join_boot_ns)
    os.fsync(sys.stdout.fileno())
    need(joined is not None and joined.si_pid == pid and joined.si_uid == 2000
         and joined.si_signo == signal.SIGCHLD and joined.si_code == os.CLD_EXITED and joined.si_status == 124
         and join_ns < cutoff, "original A did not join with natural exit124")
    need(all(row["events"] and len(row["events"]) == 1 and row["events"][0][0] == row["held_fd"]
             and row["events"][0][1] & select.POLLIN
             and not row["events"][0][1] & ~(select.POLLIN | select.POLLHUP)
             for row in first_poll.values()), "first independent original poll was not terminal")
    need(gate_boot_ns <= held_boot_ns <= release_before <= release_after <= join_boot_ns
         < gate_boot_ns + PRODUCT_NS, "natural release-to-join window differs")
    native = os.pread(output, (1 << 18)+1, 0)
    native_error = os.pread(error, 4097, 0)
    need(len(native) <= (1 << 18) and len(native_error) <= 4096, "bounded native stream exceeded")
    need(native == ready[0] + PUBLIC_OUTCOME and not native_error, "actual original public caller stream differs")
    terminal, leaf_native = terminal_group(held, cutoff/1_000_000_000)
    need(terminal in ("retired_enodev", "retired_zero"), "original G retirement unconfirmed")
    emit("ordinary-public", outcome_latin1=PUBLIC_OUTCOME.decode("ascii"), leaf_terminal=terminal,
         leaf_terminal_native=leaf_native, fixture_wrapper_pid=os.getppid(), observer_pid=os.getpid(), read_ns=now_ns())
    os.fsync(sys.stdout.fileno())
    for fd, _ in fds.values():
        os.close(fd)
    os.close(held[1])
    os.close(held[2])
    os.close(error)
    os.close(output)
    current = authority(scope, stat.S_IFDIR)
    need((current.st_dev, current.st_ino) == (info.st_dev, info.st_ino)
         and not read(scope/"cgroup.procs").strip(), "original protected C identity or custody differs")
    scope.rmdir()
    retire_deployment()
    owner_final = proc_identity(owner["pid"])
    owner_final_poll = poll_mask(owner_pulse)
    retired_boot = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    need(owner_final == owner and not owner_final_poll and join_boot_ns <= retired_boot < gate_boot_ns + PRODUCT_NS,
         "original owner or natural retirement cutoff differs")
    os.close(owner_fd)
    emit("ordinary-retired", cgroup_removed=not os.path.lexists(scope), deployment_retired=True,
         retired_ns=now_ns(), retired_boot_ns=retired_boot, owner=owner, owner_final=owner_final,
         owner_final_poll=owner_final_poll, release_before_boot_ns=release_before,
         release_after_boot_ns=release_after)
    os.fsync(sys.stdout.fileno())


def fresh_deployment():
    need(not any(os.path.lexists(path) for path in (HELPER, HELPER.parent, CONFIG, CONFIG.parent,
                                                   CASE_LEASE, NATIVE_TAPE, NATIVE_ERR)),
         "fresh private ordinary deployment collides")


def retire_deployment(partial=False):
    if not os.path.lexists(CASE_LEASE):
        fresh_deployment()
        return
    lease = json.loads(read(CASE_LEASE))
    relative = lease["cgroup"]
    group_components(relative)
    need(relative.endswith("/" + CGROUP_NAME), "ordinary fixture lease does not name its C")
    config = f"PTG-ORDINARY-LINUX-V1\nuid=2000\ncgroup={relative}\n".encode("ascii")
    stock = read(INPUT/"ordinary-linux-helper.elf", 2 << 20)
    for path, expected, complete_mode in ((HELPER, stock, 0o4755), (CONFIG, config, 0o644)):
        if not os.path.lexists(path):
            need(partial, "expected private enrollment asset is missing")
            continue
        info = authority(path, stat.S_IFREG)
        observed = read(path, 2 << 20)
        allowed_mode = {complete_mode, 0o700} if partial and path == HELPER else {complete_mode}
        need(info.st_nlink == 1 and stat.S_IMODE(info.st_mode) in allowed_mode
             and (expected.startswith(observed) if partial else observed == expected),
             "original private ownership or asset bytes differ at retirement")
        path.unlink()
    for path in (HELPER.parent, CONFIG.parent):
        if os.path.lexists(path):
            authority(path, stat.S_IFDIR)
            path.rmdir()
    need(not any(os.path.lexists(path) for path in (HELPER, HELPER.parent, CONFIG, CONFIG.parent)),
         "ordinary deployment files remain")


def fallback():
    lease = json.loads(read(LEASE))
    need(lease["exclusive"] is True, "fresh fixture lease absent")
    timer = timer_state()
    removal = service_state(REMOVE_UNIT)
    need(removal["InvocationID"] == os.environ.get("INVOCATION_ID") and int(removal["MainPID"]) == os.getpid()
         and timer["trigger_ns"] > lease["start_ns"], "not the original native fallback trigger")
    durable(INTERVENTION, {"timer": timer, "invocation": removal["InvocationID"], "begin_ns": now_ns()})

    current = service_state(FIXTURE_UNIT, "ExecMainPID")
    if os.path.lexists(CASE_LEASE):
        original = json.loads(read(CASE_LEASE))
        need(current["InvocationID"] in (original["fixture_invocation"], "", ZERO)
             and (current["MainPID"] == "0" or int(current["ExecMainPID"]) == original["fixture_wrapper_pid"]),
             "fallback fixture identity differs")
    else:
        original = None
    stop_control(FIXTURE_UNIT)
    fixture = service_state(FIXTURE_UNIT)
    need(fixture["ActiveState"] in {"inactive", "failed"} and fixture["MainPID"] == fixture["ControlPID"] == "0"
         and not fixture["ControlGroup"], "original fixture execution did not terminally stop")
    if original is not None:
        relative = original["cgroup"]
        group_components(relative)
        need(relative.endswith("/" + CGROUP_NAME)
             and not os.path.lexists(CGROUP / relative.lstrip("/")),
             "manager did not retire the original isolated C subtree")
    retire_deployment(partial=True)
    durable(REMOVED, {"invocation": removal["InvocationID"], "timer_invocation": timer["InvocationID"],
                      "finished_ns": now_ns(), "deployment_retired": True})


def boot():
    need(os.getresuid() == os.getresgid() == (0, 0, 0) and os.uname().machine == "x86_64"
         and read("/proc/1/comm") == b"systemd\n", "guest manager authority not verified")
    fresh_deployment()
    scope = virtualization_receipt()
    need(not any(os.path.lexists(p) for p in (LEASE, TAPE, INTERVENTION, REMOVED, ARM_RECEIPT, PRECANCEL)),
         "preexisting case receipt")
    start = now_ns()
    selected_us = (start + ARM_NS + 999) // 1000
    selected = selected_us * 1000
    durable(LEASE, {"exclusive": True, "start_ns": start, "selected_ns": selected, "on_boot_us": selected_us})
    for unit, text in controls(selected_us).items():
        need(show(unit, "LoadState", "ActiveState") == {"LoadState": "not-found", "ActiveState": "inactive"},
             "fresh control unit collision")
        durable(fragment(unit), text.encode("ascii"), 0o644)
    ctl("daemon-reload")
    idle = service_state(REMOVE_UNIT)
    idle_removal(idle)
    no_jobs()
    require_before = selected - RESERVE_NS
    need(now_ns() < require_before, "native timer start missed selected expiry reserve")
    ctl("start", TIMER_UNIT)
    arm = timer_state()
    need(arm["ActiveState"] == "active" and arm["SubState"] == "waiting" and arm["trigger_ns"] == 0
         and re.fullmatch("[0-9a-f]{32}", arm["InvocationID"]) and arm["InvocationID"] != ZERO
         and arm["next_ns"] == selected and arm["read_ns"] < selected - RESERVE_NS,
         "original native timer is not armed at the selected future instant")
    durable(ARM_RECEIPT, {"invocation": arm["InvocationID"], "selected_ns": selected})
    emit("fallback-armed", diagnostic=True, timer=arm, idle=idle, start_ns=start,
         selected_ns=selected, on_boot_us=selected_us, virtualization=scope)
    cutoff = arm["next_ns"] - RESERVE_NS
    printed = False
    cancel_verified = False
    try:
        need(now_ns() < cutoff, "fixture start missed pre-assistance window")
        boot_phase("fixture-start")
        ctl("start", FIXTURE_UNIT)
        first = service_state(FIXTURE_UNIT, "ExecMainPID")
        need(first["InvocationID"] not in {"", ZERO} and first["ActiveState"] == "active"
             and first["SubState"] == "running" and int(first["MainPID"]) > 1 and first["ControlGroup"],
             "could not bind original fixture manager activation")
        emit("fixture-unit", diagnostic=True, service=first)
        while now_ns() < cutoff:
            final = service_state(FIXTURE_UNIT, "ExecMainPID")
            need(final["InvocationID"] == first["InvocationID"], "fixture execution identity changed")
            if final["SubState"] == "exited" or final["ActiveState"] == "failed":
                break
            need(final["ActiveState"] == "active" and final["SubState"] == "running", "fixture became unobservable")
            time.sleep(0.03)
        else:
            raise RuntimeError("original fixture did not settle before cancel cutoff")
        need(final["ActiveState"] == "active" and final["SubState"] == "exited" and final["Result"] == "success"
             and final["ExecMainCode"] == "1" and final["ExecMainStatus"] == final["MainPID"] == final["ControlPID"] == "0",
             "original fixture did not exit cleanly")
        boot_phase("fixture-terminal")
        boot_phase("fixture-tape")
        print(read(TAPE, 1 << 18).decode("ascii"), end="", flush=True)
        printed = True
        stop_control(FIXTURE_UNIT)
        boot_phase("timer-pre-cancel")
        pre = precancel_snapshot(arm, selected, cutoff)
        boot_phase("timer-cancel")
        stop_submit_ns = now_ns()
        need(stop_submit_ns < cutoff, "timer precancel evidence persistence consumed its original reserve")
        stop_control(TIMER_UNIT)
        post = timer_state()
        final_idle = service_state(REMOVE_UNIT)
        idle_removal(final_idle)
        need(post["ActiveState"] == "inactive" and post["SubState"] == "dead"
             and post["InvocationID"] in {"", ZERO, arm["InvocationID"]}
             and post["next_ns"] == NO_NEXT_NS and post["trigger_ns"] == 0 and no_jobs()
             and not os.path.lexists(INTERVENTION) and now_ns() < arm["next_ns"], "original timer cancellation unconfirmed")
        cancel_verified = True
        boot_phase("timer-cancel-verified")
        emit("fallback-canceled", diagnostic=True, before=pre, after=post, idle=final_idle,
             verified_ns=now_ns(), stop_submit_ns=stop_submit_ns, fixture_terminal=final, jobs_clear=True)
        emit("pass", deployment_retired=True, pre_stop_assistance_used=False)
        rc = 0
    except Exception as error:
        fixture_fault(error)
        rc = 1
        if not cancel_verified:
            # Leave a failed attempt in original host custody if cleanup cannot join.
            while now_ns() < start + 81_000_000_000:
                if os.path.lexists(REMOVED):
                    done = service_state(REMOVE_UNIT)
                    if done["ActiveState"] == "active" and done["SubState"] == "exited":
                        data = json.loads(read(REMOVED))
                        need(data["invocation"] == done["InvocationID"] and data["timer_invocation"] == arm["InvocationID"]
                             and data["deployment_retired"] is True and done["Result"] == "success"
                             and done["ExecMainCode"] == "1"
                             and done["ExecMainStatus"] == done["MainPID"] == done["ControlPID"] == "0",
                             "fallback terminal receipt differs")
                        if not printed and os.path.lexists(TAPE):
                            failure_tape()
                        failure_emit("fallback-settled", diagnostic=True, terminal=done, receipt=data)
                        stop_control(TIMER_UNIT)
                        stop_control(REMOVE_UNIT)
                        need(service_state(REMOVE_UNIT)["ActiveState"] == "inactive" and no_jobs(),
                             "fallback still active or pending after its exact terminal receipt")
                        break
                time.sleep(0.05)
            else:
                if not printed and os.path.lexists(TAPE):
                    failure_tape()
                failure_emit("fallback-unconfirmed", diagnostic=True, assistance_used=True)
                return 1
    if rc != 0:
        boot_phase("failure-cleanup-joined")
    return rc

# Private boot log and bounded serial transport. The 98+2 s GNU timeout owns this driver.
BOOT_OUT = "deadline-boot.stdout"
BOOT_ERR = "deadline-boot.stderr"
BOOT_PHASE = "deadline-boot-phases.jsonl"
BOOT_ERRORS = "deadline-boot-errors.jsonl"
FRAME_BEGIN = b"PTG-X64-TRANSCRIPT-BEGIN\n"
FRAME_END = b"PTG-X64-TRANSCRIPT-END "
TERMINAL_COMMIT = b"\x1e"
PROTOCOL = (b"PTG-X64-CGROUP ", b"PTG-X64-DEADLINE ")
TRANSCRIPT_LIMIT = 1 << 19
BOOT_LOG = None


class BootLog:
    def __init__(self, phases, errors):
        self.phases = phases
        self.errors = errors
        self.stage = "entry"

    def append(self, fd, fields):
        raw = (json.dumps({"phase": self.stage, "monotonic_ns": now_ns(), **fields},
                          sort_keys=True, ensure_ascii=True) + "\n").encode("ascii")
        need(len(raw) <= 8192, "boot phase receipt exceeded bound")
        view = memoryview(raw)
        while view:
            wrote = os.write(fd, view)
            need(wrote > 0, "boot phase receipt made no progress")
            view = view[wrote:]
        os.fsync(fd)

    def at(self, stage, **values):
        self.stage = stage
        self.append(self.phases, values)

    def fault(self, error, **values):
        import traceback

        try:
            self.append(self.errors, {"type": type(error).__name__, "errno": getattr(error, "errno", None),
                                      "message": str(error)[:384],
                                      "stack": "".join(traceback.format_exception(error, limit=5))[-2500:],
                                      **values})
        except Exception:
            # The enclosing failure is authoritative even if error persistence fails.
            return


def boot_phase(name, **values):
    BOOT_LOG.at(name, **values)


def fixture_fault(error):
    BOOT_LOG.fault(error)
    try:
        emit("failure", error=str(error)[:240], forced_cleanup_is_never_pass=True)
    except Exception as reporting_error:
        BOOT_LOG.fault(reporting_error, reporting_first_error=True)


def file_key(info):
    return info.st_dev, info.st_ino


def held_log(fd, directory, name):
    actual = os.fstat(fd)
    named = os.stat(name, dir_fd=directory, follow_symlinks=False)
    need(stat.S_ISREG(actual.st_mode) and actual.st_uid == actual.st_gid == 0
         and stat.S_IMODE(actual.st_mode) == 0o600 and actual.st_nlink == 1
         and actual.st_ino > 0 and file_key(actual) == file_key(named),
         "boot log is not the original single-link private file")
    return actual


def frozen_log(fd, directory, name, expected, limit):
    before = held_log(fd, directory, name)
    need(file_key(before) == expected and 0 <= before.st_size <= limit, "boot log identity or size differs")
    data = os.pread(fd, before.st_size + 1, 0)
    after = held_log(fd, directory, name)
    need(len(data) == before.st_size == after.st_size and file_key(after) == expected
         and before.st_mtime_ns == after.st_mtime_ns, "boot log changed during freeze")
    return data


def serial_write(fd, data, deadline, progress):
    poller = select.poll()
    poller.register(fd, select.POLLOUT)
    view = memoryview(data)
    while view:
        remaining = deadline - now_ns()
        need(remaining > 0, "serial relay deadline expired")
        try:
            wrote = os.write(fd, view[:1024])
        except InterruptedError:
            continue
        except BlockingIOError as error:
            if error.errno not in {errno.EAGAIN, errno.EWOULDBLOCK}:
                raise
            remaining = deadline - now_ns()
            need(remaining > 0, "serial relay deadline expired before polling")
            try:
                ready = poller.poll(max(1, (remaining + 999_999) // 1_000_000))
            except InterruptedError:
                continue
            need(ready and all(events == select.POLLOUT and observed == fd for observed, events in ready),
                 "serial relay was not positively writable")
            continue
        need(0 < wrote <= min(len(view), 1024), "serial write made invalid progress")
        progress[0] += wrote
        view = view[wrote:]
    need(now_ns() < deadline, "serial relay reached its deadline after the last write")


def tty_identity(fd, path):
    import fcntl

    held = os.fstat(fd)
    named = path.lstat()
    flags = fcntl.fcntl(fd, fcntl.F_GETFL)
    need(stat.S_ISCHR(held.st_mode) and stat.S_ISCHR(named.st_mode) and os.isatty(fd)
         and file_key(held) == file_key(named) and held.st_rdev == named.st_rdev
         and flags & os.O_NONBLOCK and flags & os.O_ACCMODE == os.O_WRONLY,
         "serial handle is not the expected nonblocking tty character device")
    return {"device": held.st_dev, "inode": held.st_ino, "rdev": held.st_rdev, "open_flags": flags}


def canonical_transcript(data):
    need(0 < len(data) <= TRANSCRIPT_LIMIT and data.endswith(b"\n") and b"\r" not in data
         and data.isascii() and all(line.startswith(PROTOCOL) for line in data[:-1].split(b"\n")),
         "boot transcript is not bounded, complete ASCII protocol lines")
    return data


def begin_relay():
    elapsed = now_ns()
    need(elapsed > 0, "boot driver has no original monotonic clock")
    return elapsed + 96_000_000_000


def relay_transcript(data, log, deadline, progress):
    path = Path("/dev/ttyS0")
    fd = os.open(path, os.O_WRONLY | os.O_NOCTTY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        log.at("serial-relay", **tty_identity(fd, path))
        metadata = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        end_line = FRAME_END + json.dumps(metadata, sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"
        serial_write(fd, FRAME_BEGIN, deadline - 8_000_000_000, progress)
        serial_write(fd, data, deadline - 8_000_000_000, progress)
        serial_write(fd, end_line, deadline - 8_000_000_000, progress)
        log.at("poweroff-request", relay_bytes=progress[0], **metadata)
        need(now_ns() < deadline - 8_000_000_000, "serial relay consumed the original poweroff allowance")
        command(["/usr/bin/systemctl", "poweroff", "--no-block"], seconds=8)
        log.at("poweroff-native-zero", relay_bytes=progress[0], native_exit=0)
        serial_write(fd, b"PTG-X64-WRAPPER exit=0\n", deadline, progress)
    except BaseException as error:
        try:
            os.close(fd)
        except OSError as close_error:
            error.add_note(f"tty close after relay fault: {close_error!r}")
        raise
    return fd


def commit_terminal(fd, issue_cutoff_ns):
    import ctypes as C

    write = C.CDLL(None, use_errno=True).write
    write.argtypes = (C.c_int, C.c_void_p, C.c_size_t)
    write.restype = C.c_ssize_t
    byte = C.create_string_buffer(TERMINAL_COMMIT, 1)
    address = C.byref(byte)
    # The framed transcript and wrapper have already passed completion deadlines.
    # This single libc call uses an issuance cutoff. GNU timeout owns physical delivery.
    need(now_ns() < issue_cutoff_ns, "terminal commit issuance cutoff expired")
    written = write(fd, address, 1)
    if written < 0:
        raise OSError(C.get_errno(), "terminal commit native write")
    need(written == 1, "terminal commit byte made no native progress")


def relay_failed_boot(files, directory, keys, log, native, deadline, progress):
    # The original boot child has been joined with its native nonzero status.
    # Logs remain read-only, held by the root-owned boot wrapper.
    may_poweroff = False
    try:
        phases = frozen_log(files[BOOT_PHASE], directory, BOOT_PHASE, keys[BOOT_PHASE], 1 << 16)
        records = [json.loads(line) for line in phases.splitlines()]
        ready = [row for row in records if row["phase"] == "failure-cleanup-joined"]
        last = records[-1]
        may_poweroff = (len(ready) == 1 and ready[0]["monotonic_ns"] <= last["monotonic_ns"]
                        and last["phase"] == "boot-native-wait" and last["native_exit"] == native)
        output = frozen_log(files[BOOT_OUT], directory, BOOT_OUT, keys[BOOT_OUT], TRANSCRIPT_LIMIT)
        errors = frozen_log(files[BOOT_ERRORS], directory, BOOT_ERRORS, keys[BOOT_ERRORS], 1 << 16)
        stderr = frozen_log(files[BOOT_ERR], directory, BOOT_ERR, keys[BOOT_ERR], 1 << 16)
        rows = []
        selected = {"failure", "ordinary-held-leaf-native", "fallback-settled", "fallback-unconfirmed",
                    "ordinary-signal-probe-context", "ordinary-signal-probe-results"}
        for line in output.splitlines():
            if line.startswith(PROTOCOL) and json.loads(line.split(b" ", 1)[1])["kind"] in selected:
                rows.append(line[:1536].decode("latin1"))
                if len(rows) == 7:
                    break
        report = {"kind": "failed-boot", "original_boot_child_native_exit": native, "driver_failure_exit_requested": 1,
                  "cleanup_poweroff_ready": may_poweroff, "fixture_rows_latin1": rows,
                  "first_driver_error_latin1": errors.split(b"\n", 1)[0][:2048].decode("latin1"),
                  "stderr_prefix_latin1": stderr[:512].decode("latin1"),
                  "original_log_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in (
                      (BOOT_PHASE, phases), (BOOT_OUT, output), (BOOT_ERRORS, errors), (BOOT_ERR, stderr)
                  )}}
        wire = b"PTG-X64-FAILED " + json.dumps(report, sort_keys=True, ensure_ascii=True).encode("ascii") + b"\n"
        poll = failed_ordinary_rows(output)
        if poll is not None:
            report["original_first_poll_latin1"] = poll
            enriched = b"PTG-X64-FAILED " + json.dumps(report, sort_keys=True, ensure_ascii=True).encode("ascii") + b"\n"
            if len(enriched) <= 16 << 10:
                wire = enriched
        need(native != 0 and len(wire) <= 16 << 10, "failure diagnostic record exceeds its existing relay budget")
        path = Path("/dev/ttyS0")
        fd = os.open(path, os.O_WRONLY | os.O_NOCTTY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            tty_identity(fd, path)
            serial_write(fd, wire, deadline - 8_000_000_000, progress)
        finally:
            os.close(fd)
    except Exception as error:
        log.fault(error, failed_diagnostic_relay=True)
    if may_poweroff:
        # Require the existing qualified cleanup branch for this poweroff.
        command(["/usr/bin/systemctl", "poweroff", "--no-block"], seconds=8)
    return 1


def boot_driver():
    from contextlib import ExitStack

    deadline = begin_relay()
    names = (BOOT_OUT, BOOT_ERR, BOOT_PHASE, BOOT_ERRORS)
    with ExitStack() as held:
        directory = os.open(INPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        held.callback(os.close, directory)
        owner = os.fstat(directory)
        need(stat.S_ISDIR(owner.st_mode) and owner.st_uid == owner.st_gid == 0
             and not owner.st_mode & 0o022, "unqualified boot log directory")
        files = {}
        keys = {}
        for name in names:
            fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                         0o600, dir_fd=directory)
            held.callback(os.close, fd)
            files[name] = fd
            original = held_log(fd, directory, name)
            need(original.st_size == 0 and file_key(original) not in keys.values(), "boot log started aliased or nonempty")
            keys[name] = file_key(original)
        os.fsync(directory)
        log = BootLog(files[BOOT_PHASE], files[BOOT_ERRORS])
        progress = [0]
        native_custody = None
        try:
            log.at("boot-child")
            channels = (files[BOOT_PHASE], files[BOOT_ERRORS])
            argv = [sys.executable, "-I", "-B", str(INPUT / "guest-witness.py"), "--boot", *(str(fd) for fd in channels)]
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=files[BOOT_OUT], stderr=files[BOOT_ERR],
                                    pass_fds=channels)
            # The original GNU timeout 98+2 owns the driver and this foreground child.
            code = proc.wait()
            log.at("boot-native-wait", original_pid=proc.pid, native_exit=code)
            for name in names:
                os.fsync(files[name])
            os.fsync(directory)
            if code != 0:
                return relay_failed_boot(files, directory, keys, log, code, deadline, progress)
            need(not frozen_log(files[BOOT_ERR], directory, BOOT_ERR, keys[BOOT_ERR], 1 << 16)
                 and not frozen_log(files[BOOT_ERRORS], directory, BOOT_ERRORS, keys[BOOT_ERRORS], 1 << 16),
                 "unexpected boot stderr or first error record")
            frozen_log(files[BOOT_PHASE], directory, BOOT_PHASE, keys[BOOT_PHASE], 1 << 16)
            data = canonical_transcript(frozen_log(files[BOOT_OUT], directory, BOOT_OUT, keys[BOOT_OUT], TRANSCRIPT_LIMIT))
            tty = relay_transcript(data, log, deadline, progress)
            held.callback(os.close, tty)
            log.at("commit-intent", accepted_text_bytes=progress[0], issue_cutoff_ns=deadline)
            for name in names:
                os.fsync(files[name])
            os.fsync(directory)
            # Success has no fallible program cleanup after the terminal byte.
            # The exiting driver keeps the already-synced descriptors until OS retirement.
            native_custody = held.pop_all()
            commit_terminal(tty, deadline)
            return 0
        except Exception as error:
            log.fault(error, bytes_serial_written=progress[0])
            if native_custody is not None:
                native_custody.close()
            return 1


def original_boot(phases, errors):
    global BOOT_LOG
    BOOT_LOG = BootLog(phases, errors)
    try:
        rc = boot()
        sys.stdout.flush()
        sys.stderr.flush()
        os.fsync(sys.stdout.fileno())
        os.fsync(sys.stderr.fileno())
        return rc
    except Exception as error:
        BOOT_LOG.fault(error)
        return 1


def failure_emit(kind, **fields):
    try:
        emit(kind, **fields)
    except Exception as error:
        BOOT_LOG.fault(error, failed_transcript_record=kind)


def failure_tape():
    try:
        print(read(TAPE, 1 << 18).decode("ascii"), end="", flush=True)
    except Exception as error:
        BOOT_LOG.fault(error, failed_transcript_record="fixture-tape")

if sys.argv[1:] == ["--boot-driver"]:
    raise SystemExit(boot_driver())
if len(sys.argv) == 4 and sys.argv[1] == "--boot":
    raise SystemExit(original_boot(int(sys.argv[2]), int(sys.argv[3])))
if sys.argv[1:] == ["--fallback"]:
    raise SystemExit(fallback())

if sys.argv[1:] != ["--fixture"]:
    raise SystemExit(125)
try:
    fixture()
except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
    emit("failure", error=str(error)[:240], forced_cleanup_is_never_pass=True)
    raise SystemExit(1)
