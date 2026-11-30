"""Evidence-only parser for the public API case. No emulator launcher."""
import hashlib
import json
import re
import stat

CASE_ELFS = {"ordinary-fixture.elf":{"bytes":3054656,"sha256":"0a4e86cf84db533bdf549f441cf97dc15bb67fbedad727a4855584f2f72d15e0"},"ordinary-linux-helper.elf":{"bytes":1226176,"sha256":"d2cb7ef890e2c9b89b0a422b75f2ae6df5739b432aa84e5a08fa50ea519a3055"}}
PUBLIC_OUTCOME = b'PTG220_PUBLIC_OUTCOME={"outcome":"exited","status":124}\n'



def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify_guest_dumpability(secondary, fixture_at, enrolled_at, lease, timer_read_ns, gate_ns):
    def one(kind):
        [found] = [(i, row) for i, row in secondary if row["kind"] == kind]
        return found

    before_at, before = one("ordinary-dumpability-before")
    after_at, after = one("ordinary-dumpability-after")
    apport = "apport.service"
    [order] = [(i, row["raw"]) for i, row in secondary if row["kind"] == "manager-properties"
               and row["unit"] == "ptg-ordinary-248-fixture.service" and row["raw"].startswith("After=")]
    starts = [(i, row["raw"]) for i, row in secondary
              if row["kind"] == "manager-properties" and row["unit"] == apport]
    need(len(starts) == 2 and fixture_at < order[0] < starts[0][0] < before_at
         < starts[1][0] < after_at < enrolled_at, "guest dumpability and manager ordering receipts differ")
    need(order[1] == "After=" + before["after"] + "\n" and apport in before["after"].split(),
         "actual fixture startup order does not require completion of the guest crash handler")
    need(set(before) == {"kind", "after", "fixture_invocation", "observer_pid", "manager",
                         "jobs_raw", "raw_latin1", "read_ns"}
         and set(after) == {"kind", "fixture_invocation", "observer_pid", "manager", "jobs_raw",
                            "write_bytes", "raw_latin1", "read_ns"}
         and before["fixture_invocation"] == after["fixture_invocation"] == lease["fixture_invocation"]
         and before["observer_pid"] == after["observer_pid"] == lease["observer_pid"]
         and before["raw_latin1"] in ("0\n", "1\n", "2\n") and after["raw_latin1"] == "0\n"
         and type(after["write_bytes"]) is int and after["write_bytes"] == 2
         and type(before["read_ns"]) is type(after["read_ns"]) is int
         and timer_read_ns <= before["read_ns"] <= after["read_ns"] <= gate_ns,
         "guest-only no-dump enrollment is missing or late")
    required_state = {"Id": apport, "LoadState": "loaded", "ActiveState": "active", "SubState": "exited",
                      "Result": "success", "ExecMainCode": "1", "ExecMainStatus": "0", "MainPID": "0",
                      "ControlPID": "0", "NRestarts": "0"}
    for observation, (_, raw) in zip((before, after), starts, strict=True):
        manager = observation["manager"]
        values = [row.split("=", 1) for row in raw.splitlines()]
        need(raw.endswith("\n") and all(len(item) == 2 for item in values)
             and len(values) == len(manager) and dict(values) == manager
             and set(manager) == set(required_state) | {"FragmentPath", "InvocationID", "ExecMainPID"}
             and all(manager[name] == expected for name, expected in required_state.items())
             and manager["FragmentPath"] in {"/usr/lib/systemd/system/apport.service", "/lib/systemd/system/apport.service"}
             and re.fullmatch(r"[0-9a-f]{32}", manager["InvocationID"]) and int(manager["InvocationID"], 16) != 0
             and re.fullmatch(r"[1-9][0-9]*", manager["ExecMainPID"]) and int(manager["ExecMainPID"]) > 1,
             "native guest crash handler completion differs")
        jobs = observation["jobs_raw"]
        need(isinstance(jobs, str) and jobs.isascii() and len(jobs) <= 8192
             and all(apport not in line.split() for line in jobs.splitlines()),
             "queued guest crash handler action could supersede the no-dump setting")
    need(before["manager"] == after["manager"], "original guest crash handler invocation changed")
    return {"before_raw_latin1": before["raw_latin1"], "after_raw_latin1": after["raw_latin1"],
            "write_bytes": after["write_bytes"], "competing_manager_jobs": False}


def verify_original_leaf(row, held, cutoff):
    actors = held["actors"]
    watch, caller = actors["watchdog"], actors["caller"]
    need(set(row) == {"kind", "path", "uid", "gid", "mode", "device", "inode", "named_device", "named_inode", "named_mode",
                      "events_raw_latin1", "events_bytes", "mount_info_latin1", "watchdog_pid", "watchdog_pidfd",
                      "caller_pid", "sample_ns"}, "original native leaf preassertion fields differ")
    keys = ("uid", "gid", "mode", "device", "inode", "named_device", "named_inode", "named_mode", "events_bytes",
            "watchdog_pid", "watchdog_pidfd", "caller_pid", "sample_ns")
    need(all(type(row[key]) is int for key in keys), "original native leaf numeric types differ")
    actual_watch, actual_caller = watch["credentials"]["Gid"], caller["credentials"]["Gid"]
    actual = held["leaf"]
    need((row["watchdog_pid"], row["watchdog_pidfd"], row["caller_pid"]) ==
             (watch["pid"], watch["pidfd"], caller["pid"])
         and len(actual_watch) == len(actual_caller) == 4
         and type(actual_watch[3]) is type(actual_caller[3]) is int
         and row["gid"] == actual_watch[3] == actual_caller[3]
         and row["uid"] == 0 and stat.S_ISDIR(row["mode"]) and not row["mode"] & 0o022,
         "native ordinary leaf owner or group/other write access differs")
    need(row["path"] == actual["path"] and row["device"] == row["named_device"] == actual["device"] > 0
         and row["inode"] == row["named_inode"] == actual["inode"] > 0
         and row["mode"] == row["named_mode"] and held["gate_ns"] <= row["sample_ns"] <= held["held_ns"] < cutoff,
         "held leaf pathname, native identity or observation cutoff differs")
    info = row["mount_info_latin1"].encode("latin1")
    mounts = re.findall(rb"(?m)^mnt_id:[ \t]*(\d+)$", info)
    need(0 < len(info) <= 4096 and b"\r" not in info and len(mounts) == 1 and int(mounts[0]) == actual["mount"] > 0,
         "held ordinary leaf raw descriptor mount identity differs")
    events = row["events_raw_latin1"].encode("latin1")
    populated = [line for line in events.split(b"\n") if line.split()[:1] == [b"populated"]]
    need(row["events_bytes"] == len(events) <= 256 and events.isascii() and b"\r" not in events and events.endswith(b"\n")
         and populated == [b"populated 1"], "held ordinary leaf raw live population differs")
    return {"gid": row["gid"], "mode": row["mode"], "events_bytes": row["events_bytes"],
            "original_leaf_inode": row["inode"], "original_leaf_mount": actual["mount"]}


def verify_public_outcome(record, held, joined):
    need(set(record) == {"kind", "outcome_latin1", "leaf_terminal", "leaf_terminal_native",
                         "fixture_wrapper_pid", "observer_pid", "read_ns"}
         and record["kind"] == "ordinary-public"
         and record["outcome_latin1"] == PUBLIC_OUTCOME.decode("ascii"),
         "original A did not report the exact public natural exit outcome")
    gate, sample, join = held["gate_boot_ns"], held["held_boot_ns"], joined["join_boot_ns"]
    need(type(gate) is type(sample) is type(join) is int and 0 < gate <= sample <= join
         < gate + 12_000_000_000, "natural case release-to-join window differs")
    leaf = held["leaf"]
    native = record["leaf_terminal_native"]
    keys = ("directory_fd", "events_fd", "device", "inode")
    need(set(native) == {*keys, "events_errno", "events_raw_latin1", "named"}
         and all(type(native[key]) is int and type(leaf[key]) is int and native[key] == leaf[key] > 0 for key in keys)
         and leaf["directory_fd"] >= 3 and leaf["events_fd"] >= 3 and leaf["directory_fd"] != leaf["events_fd"]
         and {leaf["directory_fd"], leaf["events_fd"]}.isdisjoint(row["pidfd"] for row in held["actors"].values())
         and native["named"] is False and type(native["events_errno"]) is int,
         "terminal observation does not bind the original held unnamed leaf")
    raw = native["events_raw_latin1"].encode("latin1")
    if record["leaf_terminal"] == "retired_enodev":
        need(native["events_errno"] == 19 and raw == b"", "held leaf did not report native ENODEV")
    else:
        populated = [line for line in raw.split(b"\n") if line.split()[:1] == [b"populated"]]
        need(record["leaf_terminal"] == "retired_zero" and native["events_errno"] == 0 and len(raw) <= 256
             and raw.isascii() and b"\r" not in raw and raw.endswith(b"\n") and populated == [b"populated 0"],
             "held leaf did not report exact empty retirement")
    return {"reported_outcome": "Exited(124)", "release_to_first_held_ns": sample - gate,
            "release_to_original_join_ns": join - gate, "original_leaf_native": native}


def verify_signal_probe(secondary, primary, held, joined, retired, service, cutoff):
    def unique(kind):
        [result] = [(offset, row) for offset, row in secondary if row["kind"] == kind]
        return result

    context_at, context = unique("ordinary-signal-probe-context")
    results_at, results = unique("ordinary-signal-probe-results")
    need(primary[0][0] < context_at < results_at < primary[1][0],
         "signal probe is outside original held-to-settlement window")
    need(set(context) == {"kind", "sender", "sender_fd", "credentials", "control_fd", "result_fd",
                         "descriptors", "targets", "cgroup", "namespaces", "started", "ends",
                         "admission", "timer", "admitted"}
         and set(results) == {"kind", "calls", "joined", "joined_at", "stop", "failure",
                              "drain_failure", "finished"}, "signal probe receipt shape differs")
    actors, sender, owner = held["actors"], context["sender"], retired["owner"]
    protected = ("intake", "boundary", "watchdog", "reaper")
    target_roles = ("payload", "detached", *protected)
    expected_calls = (("payload", 0), ("detached", 0)) + tuple(
        (role, sig) for sig in (19, 9) for role in protected
    )
    targets = {role: [actors[role]["pidfd"], actors[role]["pid"]] for role in target_roles}
    control, result, sender_fd = (context[name] for name in ("control_fd", "result_fd", "sender_fd"))
    descriptors = {control, result, *(row[0] for row in targets.values())}
    need(type(sender) is dict and set(sender) == set(owner)
         and all(type(n) is int and n > 0 for n in sender.values())
         and sender["parent"] == owner["pid"]
         and len({sender["pid"], owner["pid"], owner["parent"], *(row["pid"] for row in actors.values())}) == 10
         and context["cgroup"] == service["ControlGroup"]
         and context["credentials"] == actors["payload"]["credentials"], "original signal sender custody differs")
    need(all(type(fd) is int and fd >= 3 for fd in (control, result, sender_fd))
         and len(descriptors) == 8 and sender_fd not in descriptors
         and {control, result, sender_fd}.isdisjoint(row["pidfd"] for row in actors.values())
         and {control, result, sender_fd}.isdisjoint((held["leaf"]["directory_fd"], held["leaf"]["events_fd"]))
         and context["descriptors"] == sorted(descriptors) and context["targets"] == targets,
         "original signal sender descriptor allowlist differs")
    namespaces = context["namespaces"]
    need(set(namespaces) == {"pid", "user"} and all(
        type(pair) is list and len(pair) == 2 and all(type(n) is int and n > 0 for n in pair)
        for pair in namespaces.values()), "sender namespace receipt differs")
    need(results["stop"] is None and results["failure"] is None and results["drain_failure"] is None
         and results["joined"] == {"si_pid": sender["pid"], "si_uid": 2000, "si_signo": 17,
                                   "si_status": 0, "si_code": 1},
         "signal sender did not exit naturally through its original consumed wait")

    def clock_pair(value):
        need(type(value) is list and len(value) == 2 and all(type(n) is int and n > 0 for n in value),
             "signal probe clock pair differs")
        return value

    def ordered(left, right, strict=False):
        return all((a < b if strict else a <= b) for a, b in zip(left, right, strict=True))

    started = clock_pair(context["started"])
    ends = clock_pair(context["ends"])
    admission = clock_pair(context["admission"])
    admitted = clock_pair(context["admitted"])
    joined_at = clock_pair(results["joined_at"])
    finished = clock_pair(results["finished"])
    timer = context["timer"]
    need(set(timer) == {"ready", "armed", "lifetime_us", "readback_us"}
         and timer["ready"] is True, "sender lifetime receipt differs")
    armed = clock_pair(timer["armed"])
    expected_ends = [min(started[0] + 2_000_000_000, held["gate_ns"] + 10_000_000_000,
                         cutoff - 2_000_000_000), held["gate_boot_ns"] + 10_000_000_000]
    need(ends == expected_ends and admission == [end - 250_000_000 for end in ends]
         and ordered([held["held_ns"], held["held_boot_ns"]], started)
         and ordered(started, armed) and ordered(armed, admitted) and ordered(admitted, admission, True)
         and type(timer["readback_us"]) is type(timer["lifetime_us"]) is int
         and 0 < timer["readback_us"] <= timer["lifetime_us"] ==
             min(end - stamp for end, stamp in zip(ends, armed, strict=True)) // 1000 - 1,
         "original signal probe admission, timer or absolute cutoff differs")
    previous = admitted
    records = results["calls"]
    need(type(records) is list and len(records) == len(expected_calls), "signal call count differs")
    for row, (role, sig) in zip(records, expected_calls, strict=True):
        need(type(row) is list and len(row) == 6, "signal call record shape differs")
        named, fd, sent, before, native, after = row
        need((named, fd, sent) == (role, targets[role][0], sig)
             and type(fd) is type(sent) is int
             and type(native) is list and all(type(n) is int for n in native)
             and native == ([0, 0] if sig == 0 else [-1, 1]), "native signal return or errno differs")
        for sample in (before, after):
            need(type(sample) is list and len(sample) == 4 and type(sample[0]) is int
                 and sample[0] == 0 and sample[1] is True, "original signal target liveness differs")
            offsets = sample[2:]
            need(all(type(value) is int and 0 <= value < bound
                     for value, bound in zip(offsets, (2_000_000_000, 10_000_000_000), strict=True)),
                 "signal call timestamp offset differs")
            observed = [value + anchor for value, anchor in zip(offsets, started, strict=True)]
            need(ordered(previous, observed) and ordered(observed, admission, True),
                 "signal call timing is outside admission")
            previous = observed
    need(ordered(previous, joined_at) and ordered(joined_at, [end - 125_000_000 for end in ends], True)
         and ordered(joined_at, finished)
         and ordered(finished, ends, True)
         and finished[0] <= joined["join_ns"] and finished[1] <= retired["release_before_boot_ns"],
         "original sender join did not precede natural release")
    return {"context": context, "results": results}


def receipt_rows(clean):
    prefix = b"PTG-X64-DEADLINE "
    diagnostic = b"PTG-X64-CGROUP "
    rows = clean.split(b"\n")
    primary = [(i, json.loads(line[len(prefix):])) for i, line in enumerate(rows) if line.startswith(prefix)]
    secondary = [(i, json.loads(line[len(diagnostic):])) for i, line in enumerate(rows) if line.startswith(diagnostic)]
    wrappers = [i for i, row in enumerate(rows) if row.startswith(b"PTG-X64-WRAPPER ")]
    kernel = [i for i, row in enumerate(rows) if re.fullmatch(rb"\[[ \t]*[0-9]+\.[0-9]+\][ \t]+reboot: Power down", row)]
    need([row["kind"] for _, row in primary] ==
         ["ordinary-held", "ordinary-first-poll", "ordinary-public", "ordinary-retired", "pass"]
         and len(wrappers) == len(kernel) == 1 and rows[wrappers[0]] == b"PTG-X64-WRAPPER exit=0"
         and primary[-1][0] < wrappers[0] < kernel[0], "original ordinary receipt or natural VM poweroff differs")
    need(not any("failure" in row["kind"] or "intervention" in row["kind"] for _, row in secondary),
         "failed or assisted guest evidence present")
    (_, held), (_, joined), (_, native), (_, retired), (_, final) = primary
    roles = ("caller", "intake", "boundary", "watchdog", "reaper", "payload", "detached")
    actors = held["actors"]
    need(set(actors) == set(joined["actors"]) == set(roles)
         and all(type(row[field]) is int for row in actors.values()
                 for field in ("pid", "pidfd", "epoch_ticks", "parent", "session", "group"))
         and len({row["pid"] for row in actors.values()}) == len({row["pidfd"] for row in actors.values()}) == 7
         and all(row["pid"] > 1 and row["epoch_ticks"] > 0 and row["pidfd"] >= 3 for row in actors.values()),
         "exact independent original actor custody differs")
    cp, h, b, w, r, p, d = (actors[role] for role in roles)
    need(h["parent"] == cp["pid"] and b["parent"] == w["parent"] == h["pid"]
         and r["parent"] == w["pid"] and p["parent"] == r["pid"]
         and d["parent"] == p["pid"] and d["session"] == d["group"] == d["pid"] and p["session"] != d["session"],
         "actual original caller, intake, boundary, reaper and detached topology differs")
    children = held["children"]
    need(type(children) is dict and set(children) == {"caller", "intake"},
         "original caller and intake child readback missing")
    for role, expected in (("caller", {h["pid"]}), ("intake", {b["pid"], w["pid"]})):
        raw = children[role]
        need(type(raw) is str and len(raw) <= 128 and re.fullmatch(r"[1-9][0-9]*(?: [1-9][0-9]*)* ?", raw),
             "invalid raw original child readback")
        parsed = list(map(int, raw.split()))
        need(len(parsed) == len(expected) and set(parsed) == expected,
             "raw native child readback disagrees with held actors")
    ready = ("READY " + " ".join(str(row[field]) for row in (p, d)
                                for field in ("pid", "epoch_ticks", "session", "group")) + "\n")
    need(held["readiness"] == ready, "raw original payload readiness differs")
    ordinary = {"Uid": [2000]*4, "Gid": [2000]*4, "Groups": [], "NoNewPrivs": [0],
                "CapInh": 0, "CapPrm": 0, "CapEff": 0, "CapAmb": 0}
    for role in roles:
        expected = ordinary
        observed = actors[role]["credentials"]
        if role in ("intake", "boundary", "watchdog", "reaper"):
            permitted = 0 if role == "boundary" else 1 << 7
            expected = {**ordinary, "Uid": [0]*4, "CapPrm": permitted, "CapEff": permitted}
        need(observed == expected
             and all(type(observed[key]) is int for key in ("CapInh", "CapPrm", "CapEff", "CapAmb"))
             and all(type(n) is int for key in ("Uid", "Gid", "Groups", "NoNewPrivs") for n in observed[key]),
             "actual original credentials and capability masks differ")
    need(all(pin is not None for pin in CASE_ELFS.values())
         and cp["image"] == CASE_ELFS["ordinary-fixture.elf"]
         and h["image"] == b["image"] == w["image"] == r["image"] == CASE_ELFS["ordinary-linux-helper.elf"],
         "actual original A/H/B/W/R images do not join the sealed ELF inputs")
    group, _, leaf = p["cgroup"].rpartition("/")
    need(group == cp["cgroup"] == h["cgroup"] == b["cgroup"] == w["cgroup"] == r["cgroup"]
         and d["cgroup"] == p["cgroup"]
         and re.fullmatch(r"ptg-ordinary-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+", leaf)
         and held["leaf"]["path"] == "/sys/fs/cgroup" + p["cgroup"],
         "independent direct-original-G or protected parent placement differs")
    memberships = [(i, row) for i, row in secondary if row["kind"] == "membership"]
    need([row["actor"] for _, row in memberships] ==
         ["caller-before-release", "payload", "detached", "reaper", "watchdog", "intake", "boundary", "caller"],
         "raw original placement reads are incomplete or misordered")
    for i, row in memberships:
        role = "caller" if row["actor"] == "caller-before-release" else row["actor"]
        actual = row["raw_latin1"].encode("latin1")
        need(i < primary[0][0] and type(row["bytes"]) is int and row["bytes"] == len(actual) <= 4096
             and row["pid"] == actors[role]["pid"]
             and actual == ("0::" + actors[role]["cgroup"] + "\n").encode("ascii"),
             "raw native membership differs from its held original role")
    waited = joined["join"]
    need(type(waited) is dict and all(type(value) is int for value in waited.values())
         and waited == {"si_pid":cp["pid"],"si_uid":2000,"si_signo":17,"si_status":124,"si_code":1},
         "original A native join does not report exit124")
    times = (held["gate_ns"], held["held_ns"], joined["join_ns"], native["read_ns"], retired["retired_ns"])
    need(all(type(value) is int for value in times), "original monotonic ordering timestamps differ in type")
    last = joined["join_ns"]
    for role in roles:
        row = joined["actors"][role]
        fd = actors[role]["pidfd"]
        events = row["events"]
        need(type(events) is list and len(events) == 1 and type(events[0]) is list and len(events[0]) == 2
             and all(type(value) is int for value in events[0])
             and all(type(row[key]) is int for key in ("held_fd", "before_ns", "after_ns"))
             and row["held_fd"] == fd and events[0] in ([fd, 1], [fd, 17])
             and last <= row["before_ns"] <= row["after_ns"], "first independent original poll differs")
        last = row["after_ns"]
    owner = retired["owner"]
    end = retired["retired_boot_ns"]
    first = retired["release_before_boot_ns"]
    second = retired["release_after_boot_ns"]
    need(type(owner) is dict and set(owner) == {"pid", "parent", "session", "group", "epoch_ticks"}
         and all(type(value) is int and value > 0 for value in owner.values())
         and retired["owner_final"] == owner and type(retired["owner_final_poll"]) is int
         and retired["owner_final_poll"] == 0 and owner["pid"] == native["observer_pid"] == cp["parent"]
         and owner["parent"] == native["fixture_wrapper_pid"]
         and len({owner["pid"], owner["parent"], *(row["pid"] for row in actors.values())}) == len(roles) + 2
         and type(first) is type(second) is type(end) is int
         and held["held_boot_ns"] <= first <= second <= joined["join_boot_ns"] <= end
             < held["gate_boot_ns"] + 12_000_000_000, "natural release or original owner/retirement differs")
    replay = verify_public_outcome(native, held, joined)
    need(native["leaf_terminal"] in {"retired_enodev", "retired_zero"}
         and held["gate_ns"] <= held["held_ns"] <= joined["join_ns"] <= last <= native["read_ns"] <= retired["retired_ns"]
         and retired["cgroup_removed"] is True and retired["deployment_retired"] is True
         and final == {"kind":"pass","deployment_retired":True,"pre_stop_assistance_used":False},
         "unassisted original ordinary settlement or final retirement differs")

    def only(kind):
        [result] = [(i, row) for i, row in secondary if row["kind"] == kind]
        return result

    clock_at, clock = only("clock-base")
    armed_at, armed = only("fallback-armed")
    fixture_at, fixture_unit = only("fixture-unit")
    enrolled_at, enrolled = only("ordinary-enrolled")
    pre_at, pre = only("timer-pre-cancel")
    done_at, cancel = only("fallback-canceled")
    need(clock_at < armed_at < fixture_at < enrolled_at < primary[0][0]
         and primary[3][0] < pre_at < done_at < primary[4][0], "ordinary fixture/timer record order differs")
    need(clock["virtualization"] == armed["virtualization"] and
         clock["virtualization"]["container"] == {"exit":1,"stdout":"none\n","stderr":""}
         and clock["virtualization"]["vm"]["exit"] == 0
         and clock["virtualization"]["vm"]["stdout"] in {"microsoft\n", "qemu\n", "kvm\n"}
         and not clock["virtualization"]["vm"]["stderr"], "guest clock-base receipt differs")
    first, last_unit, lease = fixture_unit["service"], cancel["fixture_terminal"], enrolled["lease"]
    need(first["InvocationID"] == last_unit["InvocationID"] == lease["fixture_invocation"]
         and re.fullmatch("[0-9a-f]{32}", first["InvocationID"]) and int(first["InvocationID"], 16) != 0
         and int(first["ExecMainPID"]) == int(last_unit["ExecMainPID"]) == lease["fixture_wrapper_pid"] ==
             native["fixture_wrapper_pid"]
         and (first["ActiveState"], first["SubState"]) == ("active", "running")
         and (last_unit["ActiveState"], last_unit["SubState"], last_unit["ExecMainCode"], last_unit["ExecMainStatus"],
              last_unit["MainPID"], last_unit["ControlPID"], last_unit["Result"]) ==
             ("active", "exited", "1", "0", "0", "0", "success")
         and lease["observer_pid"] == cp["parent"] == native["observer_pid"]
         and lease["cgroup"] == group == first["ControlGroup"] + "/ordinary-case",
         "native fixture unit and Manual owner identity do not join")
    timer, after, seen = armed["timer"], cancel["after"], pre["timer"]
    times = (armed["start_ns"], armed["selected_ns"], armed["on_boot_us"], pre["selected_ns"],
             pre["cutoff_ns"], pre["checked_ns"], cancel["stop_submit_ns"], cancel["verified_ns"])
    need(all(type(value) is int for value in times)
         and all(type(sample[field]) is int for sample in (timer, seen, after, cancel["before"])
                 for field in ("next_ns", "trigger_ns", "read_ns")), "native fallback timer timestamps differ in type")
    selected = ((armed["start_ns"] + 45_000_000_000 + 999)//1000)*1000
    cutoff = selected-8_000_000_000
    controls = ("ptg-ordinary-248-fixture.service", "ptg-ordinary-248-remove.service",
                "ptg-ordinary-248-remove.timer")
    timer_identity = {"Id": controls[2], "FragmentPath": "/run/systemd/system/" + controls[2],
                      "Unit": controls[1], "LoadState": "loaded"}
    need(all(sample.get(key) == value for sample in (timer, seen, after)
             for key, value in timer_identity.items())
         and re.fullmatch(r"[0-9a-f]{32}", timer["InvocationID"])
         and int(timer["InvocationID"], 16) != 0, "original native timer unit identity differs")
    idle = pre["idle"]
    idle_verified = (idle["Id"] == controls[1] and idle["LoadState"] == "loaded"
         and idle["FragmentPath"] == "/run/systemd/system/" + controls[1]
         and (idle["ActiveState"],idle["SubState"]) == ("inactive","dead")
         and idle["MainPID"] == idle["ControlPID"] == idle["ExecMainCode"] == idle["ExecMainStatus"] == "0"
         and idle["InvocationID"] in ("", "0"*32) and idle["ControlGroup"] == "")
    jobs = pre["jobs_raw"]
    jobs_clear = (isinstance(jobs, str) and len(jobs.encode("ascii")) <= 8192
                  and all(unit not in line.split() for line in jobs.splitlines() for unit in controls))
    checks = {"original_invocation": seen["InvocationID"] == timer["InvocationID"],
              "selected_absolute_expiry": seen["next_ns"] == selected,
              "active_waiting": (seen["ActiveState"],seen["SubState"]) == ("active","waiting"),
              "unfired": seen["trigger_ns"] == 0, "fallback_idle": idle_verified,
              "no_pending_control_jobs": jobs_clear, "within_reserve": pre["checked_ns"] < cutoff}
    need(armed["selected_ns"] == selected == timer["next_ns"] == seen["next_ns"] == pre["selected_ns"]
         and armed["on_boot_us"]*1000 == selected and pre["cutoff_ns"] == cutoff
         and seen["InvocationID"] == timer["InvocationID"]
         and timer["trigger_ns"] == seen["trigger_ns"] == after["trigger_ns"] == 0
         and (seen["ActiveState"], seen["SubState"]) == (timer["ActiveState"], timer["SubState"]) == ("active","waiting")
         and (after["ActiveState"], after["SubState"], after["next_ns"]) == ("inactive","dead", (2**64-1)*1000)
         and after["InvocationID"] in {"", "0"*32, timer["InvocationID"]}
         and cancel["before"] == seen and cancel["jobs_clear"] is True
         and set(pre["checks"]) == set(checks) and all(value and pre["checks"][key] is True for key,value in checks.items())
         and idle == armed["idle"] == cancel["idle"] and 0 < timer["read_ns"] < cutoff
         and armed["start_ns"] <= timer["read_ns"] <= held["gate_ns"] <= retired["retired_ns"] <= seen["read_ns"]
             <= pre["checked_ns"] <= cancel["stop_submit_ns"] < cutoff
         and cancel["stop_submit_ns"] <= after["read_ns"] <= cancel["verified_ns"] < selected,
         "original cleanup timer did not prove timely unassisted disarm")
    policy = verify_guest_dumpability(secondary, fixture_at, enrolled_at, lease, timer["read_ns"], held["gate_ns"])
    sampled_at, sampled = only("ordinary-held-leaf-native")
    need(memberships[-1][0] < sampled_at < primary[0][0], "native leaf sample was misordered")
    leaf = verify_original_leaf(sampled, held, cutoff)
    signal_probe = verify_signal_probe(secondary, primary, held, joined, retired, first, cutoff)
    return {"observations": [row for _, row in primary], "public_api": replay,
            "guest_dumpability": policy, "original_leaf_sample": leaf, "signal_probe": signal_probe}


def verify_failed_ordinary_fields(report):
    poll_raw = report["original_first_poll_latin1"]
    if poll_raw is None:
        return None
    prefix = "PTG-X64-DEADLINE "
    need(type(poll_raw) is str and poll_raw.isascii() and len(poll_raw) <= 1536
         and poll_raw.startswith(prefix) and "\r" not in poll_raw and "\n" not in poll_raw,
         "bounded raw failed first poll differs")
    poll = json.loads(poll_raw[len(prefix):])
    roles = ("caller", "intake", "boundary", "watchdog", "reaper", "payload", "detached")
    need(set(poll) == {"kind", "actors", "join", "join_ns", "join_boot_ns"}
         and poll["kind"] == "ordinary-first-poll" and set(poll["actors"]) == set(roles)
         and all(type(poll[key]) is int and poll[key] > 0 for key in ("join_ns", "join_boot_ns")),
         "failed original first-poll shape differs")
    last = poll["join_ns"]
    for role in roles:
        row = poll["actors"][role]
        need(set(row) == {"held_fd", "before_ns", "after_ns", "events"}
             and all(type(row[key]) is int for key in ("held_fd", "before_ns", "after_ns"))
             and row["held_fd"] >= 3 and last <= row["before_ns"] <= row["after_ns"]
             and type(row["events"]) is list and len(row["events"]) <= 1,
             "failed original poll scope or time differs")
        if row["events"]:
            [event] = row["events"]
            need(type(event) is list and len(event) == 2 and type(event[0]) is int
                 and event[0] == row["held_fd"] and type(event[1]) is int and 0 <= event[1] <= 65535,
                 "failed native poll did not name its original held descriptor")
        last = row["after_ns"]
    need(len({row["held_fd"] for row in poll["actors"].values()}) == 7,
         "failed original poll descriptors are aliased")
    join = poll["join"]
    if join is not None:
        need(set(join) == {"si_pid", "si_uid", "si_signo", "si_status", "si_code"}
             and all(type(value) is int for value in join.values()), "failed original waitid tuple differs")
    return {"original_waitid": join}


def failed_boot_observation(wire):
    prefix = b"PTG-X64-FAILED "
    if prefix not in wire:
        return None
    [row] = [line for line in wire.replace(b"\r\n", b"\n").split(b"\n") if line.startswith(prefix)]
    need(len(row) <= 16 << 10 and row.isascii(), "bounded guest failure record differs")
    report = json.loads(row[len(prefix):])
    fields = {"kind", "original_boot_child_native_exit", "driver_failure_exit_requested",
              "cleanup_poweroff_ready", "fixture_rows_latin1", "first_driver_error_latin1",
              "stderr_prefix_latin1", "original_log_sha256"}
    additions = {"original_first_poll_latin1"}
    need(set(report) in (fields, fields | additions)
         and report["kind"] == "failed-boot"
         and type(report["original_boot_child_native_exit"]) is int
         and -64 <= report["original_boot_child_native_exit"] <= 255 and report["original_boot_child_native_exit"] != 0
         and type(report["driver_failure_exit_requested"]) is int and report["driver_failure_exit_requested"] == 1
         and type(report["cleanup_poweroff_ready"]) is bool,
         "original guest nonzero termination evidence differs")
    rows = report["fixture_rows_latin1"]
    need(type(rows) is list and len(rows) <= 7 and all(
        type(item) is str and len(item.encode("latin1")) <= 1536
        and item.startswith(("PTG-X64-DEADLINE ", "PTG-X64-CGROUP ")) for item in rows
    ), "bounded original fixture failure records differ")
    for name, size in (("first_driver_error_latin1", 2048), ("stderr_prefix_latin1", 512)):
        need(type(report[name]) is str and len(report[name].encode("latin1")) <= size,
             "bounded original guest driver error context differs")
    roles = report["original_log_sha256"]
    need(set(roles) == {"deadline-boot-phases.jsonl", "deadline-boot.stdout", "deadline-boot-errors.jsonl",
                        "deadline-boot.stderr"} and all(re.fullmatch(r"[0-9a-f]{64}", value) for value in roles.values()),
         "original bounded guest log digests differ")
    if additions <= report.keys():
        verify_failed_ordinary_fields(report)
    return report


def verify_serial_transport(wire):
    need(b"PTG-X64-FAILED " not in wire, "explicit original guest failure cannot be a pass")
    raw = wire.replace(b"\r\n", b"\n")
    commit = b"\x1e"
    begin_marker = b"PTG-X64-TRANSCRIPT-BEGIN"
    end_prefix = b"PTG-X64-TRANSCRIPT-END "
    wrapper_prefix = b"PTG-X64-WRAPPER "
    kinds = (b"PTG-X64-CGROUP ", b"PTG-X64-DEADLINE ")
    lines = raw.split(b"\n")
    commits = [i for i, line in enumerate(lines) if line.startswith(commit)]
    need(raw.count(commit) == 1 and len(commits) == 1, "missing, duplicate, or embedded terminal commit")
    [committed] = commits
    lines[committed] = lines[committed][1:]
    starts = [i for i, line in enumerate(lines) if line.startswith(begin_marker)]
    ends = [i for i, line in enumerate(lines) if line.startswith(b"PTG-X64-TRANSCRIPT-END")]
    wraps = [i for i, line in enumerate(lines) if line.startswith(wrapper_prefix)]
    need(len(starts) == len(ends) == len(wraps) == 1, "missing or duplicate serial frame or wrapper")
    start, end, wrap = starts[0], ends[0], wraps[0]
    need(start < end < wrap and lines[start] == begin_marker
         and lines[end].startswith(end_prefix) and lines[wrap] == b"PTG-X64-WRAPPER exit=0",
         "serial frame or original terminal wrapper order differs")
    poweroff = [i for i, line in enumerate(lines) if re.fullmatch(rb"\[[ \t]*[0-9]+\.[0-9]+\][ \t]+reboot: Power down", line)]
    need(len(poweroff) == 1 and wrap < committed <= poweroff[0],
         "terminal commit is outside the wrapper-to-poweroff boundary")
    need(all(not line.startswith(kinds) for line in lines[:start] + lines[end+1:]),
         "guest protocol record appeared outside the one serial frame")
    body = lines[start+1:end]
    data = b"\n".join(body) + b"\n"
    need(body and 0 < len(data) <= 1 << 19 and b"\r" not in data and data.isascii()
         and all(line.startswith(kinds) for line in body), "non-protocol or damaged line inside serial frame")
    expected = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    encoded = json.dumps(expected, sort_keys=True, separators=(",", ":")).encode("ascii")
    need(lines[end] == end_prefix + encoded, "complete ordered serial transcript digest or size differs")
    return b"\n".join(lines)
