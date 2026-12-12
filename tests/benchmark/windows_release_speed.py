# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Native Windows relay comparison. Collect under windows_slot_job.py --run SECONDS.
Replay the same ordered observations without processes using --replay DIRECTORY.
"""

import argparse
import ctypes
from functools import partial
import hashlib
import itertools
import json
import os
import random
import re
import shutil
import struct
import sys
from collections import Counter
from pathlib import Path
from statistics import median

TESTS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TESTS / "campaign"), str(TESTS / "benchmark")]
from plan import Slot

ARMS = ("guard", "sysprims", "processkit")
NUEWFRAME_ARMS = ("guard", "nuewframe")
# The candidate, the shipping guard from main, and the leading rival in one session.
BASELINE_ARMS = ("guard", "baseline", "nuewframe")
# Descriptive attribution: one build, the same build without console cleanup, and the same
# build with advapi32.dll never loaded on an ordinary run, all built alike.
DIAGNOSTIC_ARMS = ("guard", "noconsole", "noadvapi")
ROSTERS = (ARMS, NUEWFRAME_ARMS, BASELINE_ARMS, DIAGNOSTIC_ARMS)
# Arms that run the guard's own command line rather than a rival's.
GUARD_BUILDS = ("baseline", "noconsole", "noadvapi")
CONTEXTS = ("DETACHED", "NO_WINDOW")
MACHINES = {"x64": 0x8664, "arm64": 0xAA64}
VERSIONS = {"sysprims": "0.5.1", "processkit": "0.3.4", "nuewframe": "1.0.0"}
INPUT_NAMES = {"sysprims": "sysprims.exe", "processkit": "processkit-cli.exe", "nuewframe": "timeout.exe"}
RELAY = {"args": ["relay", "0"], "stdin": "ptg-output-stdout",
         "expected_stdout": "ptg-output-stdout\n", "expected_stderr": "error-stream\n"}
BLOCKS, WARMUPS, DRAWS, LENGTH = 128, 6, 20000, 4
# A saved session that carries no block count is read as 128 (SPEC_Benchmark section 4).
# The hosted protocol registers 128 blocks; the local release set asks for more.
LEGACY_BLOCKS, DEFAULT_BLOCKS = 128, 128
HIGH_PRIORITY_CLASS = 0x80
ORDER_SEED, RESAMPLE_SEED = 947321, 916283
QUANTILES = ("median", "p95")
# The registered release rule (SPEC_Benchmark section 7), fixed before collection. Differences are guard minus the other arm,
# in ms, read from the simultaneous 95% intervals. Nuewframe, the fastest rival, carries a
# stated overhead budget: it accepts no cleanup, so the guard's
# post-exit work has no counterpart there. Against the previous shipping guard the session
# fails only on a demonstrated regression (lower bound above zero) and is void, to be rerun,
# when it could not have resolved a 1.5 ms regression. Rivals that accept cleanup must be
# beaten outright. When the baseline image is the guard image, byte for byte, the session
# is an identical-build control: it passes only if every median interval contains zero,
# and a failed control voids the set it belongs to.
FINISH_LINE = {"nuewframe": {"median_upper_at_most_ms": 3.0, "p95_lower_at_most_ms": 5.0},
               "baseline": {"median_lower_at_most_ms": 0.0, "void_when_median_upper_above_ms": 1.5},
               "control": {"median_interval_contains_ms": 0.0},
               "sysprims": {"median_upper_below_ms": 0.0},
               "processkit": {"median_upper_below_ms": 0.0}}
# The contingent rule for 1.x (SPEC_Benchmark section 7), registered before the final set of
# 1.0.0 was collected. It never replaces FINISH_LINE, whose verdict stays the verdict of
# record. It applies to a set only when a release session fails the original Nuewframe budget,
# and its verdict is printed beside the original one. It states one normalized condition and
# applies it in the same way to every comparison program: the ratio of the guard's quantile to
# the other program's quantile, at the median and at p95, in both contexts, read from the
# simultaneous 95% interval of the ratio. The guard is within the limit when the upper bound is
# at most the limit, and misses it when the lower bound is above the limit. A miss against a
# program that does the same work (the shipping guard, or a rival that accepts cleanup) fails
# the release. A miss against Nuewframe is recorded as a disclosed finding and fails nothing.
CONTINGENT_LINE = {"applies_when_original_nuewframe_is": "fail",
                   "guard_over_other_at_most": 1.10,
                   "quantiles": ["median", "p95"],
                   "a_miss_fails": ["baseline", "sysprims", "processkit"],
                   "a_miss_is_a_finding": ["nuewframe"],
                   "original_verdict_pass": ["control", "baseline", "sysprims", "processkit"],
                   "release_sessions_at_least": 2}



def ranked(ordered, numerator, denominator):
    """Nearest rank in a pre-sorted sample."""
    return ordered[(len(ordered) * numerator + denominator - 1) // denominator - 1]


def set_blocks(count):
    """Fix the measured block count. A new design presents every arm order equally often
    and fills whole bootstrap runs; the legacy count keeps its saved two-block remainder."""
    global BLOCKS
    if count != LEGACY_BLOCKS and (count <= 0 or count % 6 or count % LENGTH):
        raise ValueError("block count must be a positive multiple of 6 and of the run length")
    BLOCKS = count


def schedule(arms=ARMS):
    rng = random.Random(ORDER_SEED)
    permutations = tuple(itertools.permutations(arms))
    slots = []
    for phase, count in (("warmup", WARMUPS), ("measured", BLOCKS)):
        orders = {}
        for context in CONTEXTS:
            by_block = []
            # A complete cycle presents each arm ordering once.
            for _ in range(count // len(permutations)):
                cycle = list(permutations)
                rng.shuffle(cycle)
                by_block.extend(cycle)
            if count % len(permutations):
                # The legacy three-arm roster has two final measured blocks.
                start = rng.sample(arms, len(arms))
                by_block.extend((start, start[1:] + start[:1]))
            orders[context] = by_block
        first_context = [i % 2 for i in range(count)]
        rng.shuffle(first_context)
        for block, first in enumerate(first_context):
            for context in (CONTEXTS[first], CONTEXTS[1 - first]):
                for arm in orders[context][block]:
                    slots.append(Slot(phase, arm, "fast", context, block))
    return slots


def get_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def relay_phase_order():
    """Balanced four-treatment Williams squares on the same DETACHED workload."""
    rng = random.Random(712498)
    order = []
    for phase, count in (("warmup", WARMUPS), ("measured", BLOCKS)):
        for start in range(0, count, 4):
            conditions = list(itertools.product(NUEWFRAME_ARMS, (False, True)))
            rng.shuffle(conditions)
            shifts = list(range(4))
            rng.shuffle(shifts)
            for block, shift in zip(range(start, min(start + 4, count)), shifts):
                for position in (0, 1, 3, 2):
                    arm, observed = conditions[(position + shift) % 4]
                    order.append([phase, block, arm, observed])
    return order


def save(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")


def identify(path, machine, relay=False):
    image = path.read_bytes()
    offset, = struct.unpack_from("<I", image, 0x3C)
    pe_machine, = struct.unpack_from("<H", image, offset + 4)
    magic, = struct.unpack_from("<H", image, offset + 24)
    subsystem, = struct.unpack_from("<H", image, offset + 24 + 68)
    if (image[:2] != b"MZ" or image[offset:offset + 4] != b"PE\0\0"
            or pe_machine != machine or magic != 0x20B or (relay and subsystem != 2)):
        raise ValueError(f"unexpected PE machine, image format or subsystem for {path.name}")
    return {"sha256": hashlib.sha256(image).hexdigest(), "pe_machine": machine,
            "bytes": len(image), "pe_subsystem": subsystem}


def machine_record(kernel):
    """Processor, placement and power state every arm inherits from this driver."""
    from ctypes import wintypes
    import winreg
    record = {"logical_processors": os.cpu_count()}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            record["processor"] = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    except OSError:
        record["processor"] = None
    process_mask, system_mask = ctypes.c_size_t(), ctypes.c_size_t()
    kernel.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t),
                                              ctypes.POINTER(ctypes.c_size_t)]
    if kernel.GetProcessAffinityMask(wintypes.HANDLE(-1), ctypes.byref(process_mask), ctypes.byref(system_mask)):
        record["affinity_mask"] = hex(process_mask.value)
        record["system_affinity_mask"] = hex(system_mask.value)
    kernel.GetPriorityClass.argtypes = [wintypes.HANDLE]
    kernel.GetPriorityClass.restype = wintypes.DWORD
    record["priority_class"] = hex(kernel.GetPriorityClass(wintypes.HANDLE(-1)))

    class PowerStatus(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_ubyte), ("battery", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                    ("saver", ctypes.c_ubyte), ("life", wintypes.DWORD), ("full", wintypes.DWORD)]
    power = PowerStatus()
    if kernel.GetSystemPowerStatus(ctypes.byref(power)):
        record["ac_line_status"] = power.ac
        record["battery_flag"] = power.battery
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows Defender\Real-Time Protection") as key:
            record["defender_realtime_disabled"] = winreg.QueryValueEx(key, "DisableRealtimeMonitoring")[0]
    except OSError:
        record["defender_realtime_disabled"] = None
    return record


def prepare(args, arms=ARMS):
    from ctypes import wintypes
    import runner
    from windows_slot_job import CLEANUP_TIMEOUT_S

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    native, process = wintypes.USHORT(), wintypes.USHORT()
    kernel.IsWow64Process2.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.USHORT),
                                       ctypes.POINTER(wintypes.USHORT)]
    if not kernel.IsWow64Process2(wintypes.HANDLE(-1), ctypes.byref(process), ctypes.byref(native)):
        raise ctypes.WinError(ctypes.get_last_error())
    if native.value != MACHINES[args.arch] or process.value:
        raise ValueError("native host and native Python must match the requested PE architecture")
    subject, controller = (os.environ.get(key, "") for key in ("PTG_SUBJECT_SHA", "GITHUB_SHA"))
    shipping_run = os.environ.get("BUILD_RUN", "")
    baseline_run, baseline_subject = (os.environ.get(key, "") for key in ("BASELINE_RUN", "PTG_BASELINE_SHA"))
    if "baseline" in arms and (not re.fullmatch(r"[a-fA-F0-9]{40}", baseline_subject)
                               or not re.fullmatch(r"[1-9][0-9]*", baseline_run)):
        raise ValueError("a baseline arm requires BASELINE_RUN and PTG_BASELINE_SHA")
    if (any(not re.fullmatch(r"[a-fA-F0-9]{40}", sha) for sha in (subject, controller))
            or not re.fullmatch(r"[1-9][0-9]*", shipping_run)):
        raise ValueError("collection requires PTG_SUBJECT_SHA, GITHUB_SHA and BUILD_RUN")

    machine = machine_record(kernel)
    # A machine with no system battery (flag 128) reports its line status as it likes.
    flag = machine.get("battery_flag", 0)
    mains = machine.get("ac_line_status") == 1 or (flag != 255 and bool(flag & 128))
    if not mains and not args.descriptive:
        raise ValueError("a release session requires mains power; use --descriptive otherwise")

    # The same bytes start measurably slower from some paths than from a fresh copy, and
    # the penalty differs per file. Every image therefore runs from a copy made the same
    # way, at the same depth, at the start of this session.
    fresh = {}
    for name in ("testkit", *arms):
        source = getattr(args, name).resolve(strict=True)
        folder = args.output / "images" / name
        folder.mkdir(parents=True)
        fresh[name] = folder / source.name
        shutil.copyfile(source, fresh[name])
        if fresh[name].read_bytes() != source.read_bytes():
            raise OSError(f"fresh copy of {name} differs from its source")

    config = get_json(Path(__file__).with_name("windows-release-config.json"))
    config["_windows_slot_jobs"] = True
    fixture = config["children"]["fast"]
    if {key: fixture[key] for key in RELAY} != RELAY:
        raise ValueError("fast workload differs from the preregistered relay")
    fixture["program"] = str(fresh["testkit"])
    identities = {"testkit": identify(fresh["testkit"], native.value, relay=True)}
    pins = get_json(Path(__file__).with_name("windows-release-inputs.json"))[args.arch]
    for arm in GUARD_BUILDS:
        if arm in arms:
            # Every other guard build runs exactly as the candidate does.
            config["arms"][arm] = json.loads(json.dumps(config["arms"]["guard"]))
            for name, template in config["arms"][arm]["templates"].items():
                config["arms"][arm]["templates"][name] = [
                    "--timeout" if token == "{timeout_flag}" else token for token in template]
    for arm in arms:
        path = fresh[arm]
        identities[arm] = identify(path, native.value)
        if arm in INPUT_NAMES and identities[arm]["sha256"] != pins[INPUT_NAMES[arm]]["exe_sha256"]:
            raise ValueError(f"{arm} checksum differs from release {VERSIONS[arm]}")
        config["arms"][arm]["executable"] = str(path)
    if "sysprims" in arms:
        templates = config["arms"]["sysprims"]["templates"]
        templates["fast_workload"] = ["--log-level=warn", "timeout", "{timeout_ms}ms", "{child}", "{child_args}"]
    # Publish argv without runner-specific absolute paths or transient event filenames.
    argv = {arm: [arm, *["{relay}" if arg == fixture["program"] else arg
                         for arg in runner.fast_workload_argv(arm, config)[1:]]] for arm in arms}
    versions = {arm: VERSIONS[arm] for arm in arms[1:] if arm in VERSIONS}
    for arm in GUARD_BUILDS:
        if arm in arms and argv[arm][1:] != argv["guard"][1:]:
            raise ValueError(f"{arm} arguments differ from the candidate")
    if "nuewframe" in arms and argv["nuewframe"] != ["nuewframe", "10s", "--", "{relay}", "relay", "0"]:
        raise ValueError("Nuewframe arguments differ from the frozen relay protocol")
    design = {"arch": args.arch, "versions": versions, "images": identities,
                    "subject_commit": subject, "controller_commit": controller, "shipping_build_run": shipping_run,
                    "python": sys.version.split()[0], "python_machine": native.value,
                    "machine": machine, "finish_line": FINISH_LINE, "contingent_line": CONTINGENT_LINE,
                    "descriptive": bool(args.descriptive or arms == DIAGNOSTIC_ARMS),
                    "control": ("baseline" in arms
                                and identities["baseline"]["sha256"] == identities["guard"]["sha256"]),
                    "fresh_copies": "Every image, the relay included, ran from a byte-identical copy "
                                    "made with one file copy at session start under images/ARM/.",
                    "slot_priority_class": slot_priority(),
                    "windows_build": sys.getwindowsversion().build, "job_cleanup_reserve_s": CLEANUP_TIMEOUT_S,
                    "argv": argv, "relay": RELAY, "order_seed": ORDER_SEED,
                    "blocks_per_context": BLOCKS, "warmup_blocks_per_context": WARMUPS,
                    "slot_deadline_s": runner.SLOT_DEADLINE_S,
                    "method": "Mains power required for a release session. The driver runs at HIGH; each "
                              "slot Job limits every member to HIGH when the account may set it. "
                              "Whole slot includes stream setup and byte checks. Separate descriptive "
                              "launch-to-original-wait interval. Independent Job drain follows both. "
                              "Arithmetic median and nearest-rank p95. Resample paired chronological "
                              f"{LENGTH}-block circular runs jointly {DRAWS} times, seed {RESAMPLE_SEED}. "
                              f"Two-sided percentile intervals use Bonferroni .05/{planned_contrasts(arms)} within architecture. "
                              f"An arm qualifies per context only with all six valid warmups and {BLOCKS} valid "
                              "trials. Rank qualified arms; compare guard with each qualified rival. "
                              "Any missing/invalid row fails the full collection. Settled forced drains "
                              "retain command timing and are counted separately."}
    if "baseline" in arms:
        design["baseline_commit"], design["baseline_build_run"] = baseline_subject, baseline_run
    config["_windows_original_process_times"] = True
    design["arms"] = list(arms)
    design["supplementary_original_process_times"] = (
        "Retained original wrapper handle after its wait. Lifetime is native exit minus creation; "
        "kernel and user CPU are separate. Units are 100 ns ticks. Cycles are the processor cycles "
        "charged to the original process (QueryProcessCycleTime), reported as a paired secondary "
        "endpoint that no verdict uses. Status is ok, missing, not-signaled, invalid, or "
        "unavailable. This field does not affect slot eligibility.")
    return config, design


def slot_priority():
    """HIGH through the slot Job's priority-class limit when this account may set it.
    The limit needs the increase-base-priority privilege, which an unelevated account
    lacks; the session then records that the arms ran at their default class."""
    from windows_slot_job import SlotJob
    try:
        SlotJob(priority_class=HIGH_PRIORITY_CLASS).close()
    except OSError as error:
        if getattr(error, "winerror", None) == 1314:
            return "not permitted (privilege not held); arms at default class"
        raise
    return hex(HIGH_PRIORITY_CLASS)


def slot_key(slot):
    return [slot.kind, slot.rep, slot.context, slot.arm]


def observation(slot, record, *, original_process_times=False):
    pair = record.get("windows_launch_wait_ns")
    job = record.get("slot_job") or {}
    row = {"slot": slot_key(slot), "outcome": record.get("outcome"),
           "original_exit": record.get("exit_code"), "original_wait": record.get("arm_exit_observed"),
           "elapsed_ns": (round(record["elapsed_ms"] * 1e6) if record.get("elapsed_ms") is not None else None),
           "launch_wait_offsets_ns": pair, "active_before": job.get("active_before"),
           "active_after": job.get("active_after"), "forced": job.get("terminated")}
    if original_process_times:
        row["windows_original_process_times"] = record.get(
            "windows_original_process_times", {"status": "missing"})
    if row["outcome"] == "infra-failure":
        detail = record.get("detail") or ""
        if "error" in job:
            row["failure"] = "Job settlement failed"
        elif detail.startswith("slot exceeded"):
            row["failure"] = "original wait exceeded harness deadline"
        elif detail.startswith("spawn failed"):
            row["failure"] = "spawn failed"
        else:
            row["failure"] = "runner infrastructure failure"
    for stream in ("stdout", "stderr"):
        for field in ("len", "sha256", "match"):
            key = f"output_{stream}_{field}"
            row[key] = record.get(key)
    return row


def empty_job(row):
    before = row["active_before"]
    return (type(before) is int and before >= 0 and row["forced"] is bool(before)
            and type(row["active_after"]) is int and row["active_after"] == 0)


def valid(row):
    pair, elapsed = row["launch_wait_offsets_ns"], row["elapsed_ns"]
    if (row["outcome"] != "ok" or row["original_wait"] is not True
            or type(row["original_exit"]) is not int or row["original_exit"] != 0
            or not empty_job(row) or type(elapsed) is not int
            or not isinstance(pair, list) or len(pair) != 2
            or any(type(value) is not int for value in pair) or not (0 <= pair[0] < pair[1] <= elapsed)):
        return False
    for stream in ("stdout", "stderr"):
        expected = RELAY[f"expected_{stream}"].encode()
        if (row[f"output_{stream}_match"] is not True or row[f"output_{stream}_len"] != len(expected)
                or row[f"output_{stream}_sha256"] != hashlib.sha256(expected).hexdigest()):
            return False
    return True


def collect(args, arms=ARMS):
    import runner
    from windows_slot_job import quiet_campaign_desktop

    args.output.mkdir(parents=True, exist_ok=False)
    set_blocks(args.blocks)
    try:
        config, design = prepare(args, arms)
        if args.relay_phases:
            from windows_relay_job import ObservedJob
    except (OSError, KeyError, ValueError, ImportError, struct.error) as error:
        save(args.output / "preflight.json", {"arch": args.arch, "launched": 0,
                                               "error_type": type(error).__name__})
        raise
    if args.relay_phases:
        design["phase_order"] = relay_phase_order()
        design["order_seed"] = 712498
        design["method"] = ("DETACHED relay, six warmup and 128 measured four-treatment blocks. "
                            "Private Job notification observer on/off. Complete original-handle joins, "
                            "natural drainage and qualified overhead required for formal phase inference.")
        trials = [(Slot(kind, arm, "fast", "DETACHED", block), observed)
                  for kind, block, arm, observed in design["phase_order"]]
    else:
        trials = [(slot, False) for slot in schedule(arms)]
    original_process_times = True
    from windows_slot_job import SlotJob
    high = (partial(SlotJob, priority_class=HIGH_PRIORITY_CLASS)
            if design["slot_priority_class"] == hex(HIGH_PRIORITY_CLASS) else None)
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    if not kernel.SetPriorityClass(wintypes.HANDLE(-1), HIGH_PRIORITY_CLASS):
        raise ctypes.WinError(ctypes.get_last_error())
    design["driver_priority_class"] = hex(kernel.GetPriorityClass(wintypes.HANDLE(-1)))
    save(args.output / "design.json", dict(design, order=[slot_key(slot) for slot, _ in trials]))
    with (args.output / "rows.jsonl").open("x", encoding="utf-8", buffering=1) as output:
        with quiet_campaign_desktop():
            for slot, observed in trials:
                phases = {"status": "missing"} if observed else None
                factory = partial(ObservedJob, args.testkit, phases) if observed else high
                try:
                    row = observation(slot, runner.run_slot(slot, config, windows_job_factory=factory),
                                      original_process_times=original_process_times)
                except Exception as error:
                    row = observation(slot, {"outcome": "runner-error"},
                                      original_process_times=original_process_times)
                    row["error_type"] = type(error).__name__
                    row["os_error"] = getattr(error, "winerror", None) or getattr(error, "errno", None)
                if args.relay_phases:
                    row["observer"] = observed
                    if observed:
                        row["relay_phases"] = phases
                print(json.dumps(row, allow_nan=False), file=output, flush=True)
                if not empty_job(row):
                    break  # No further slots after a failure to confirm Job settlement.
    return replay(args.output)


def quantiles(values):
    ordered = sorted(values)
    return median(ordered), ranked(ordered, 95, 100)


def differences(cells, picks, arms=ARMS):
    points = {}
    for context, values in cells.items():
        samples = {arm: quantiles([series[i] for i in picks]) for arm, series in values.items()}
        if "guard" not in samples:
            continue
        for arm in arms[1:]:
            if arm not in samples:
                continue
            for index, label in enumerate(QUANTILES):
                points[context, arm, label] = samples["guard"][index] - samples[arm][index]
                points[context, arm, label + "_ratio"] = samples["guard"][index] / samples[arm][index]
    return points


def planned_contrasts(arms):
    return len(CONTEXTS) * (len(arms) - 1) * len(QUANTILES)


def intervals(cells, arms=ARMS, unit="ms"):
    """Paired block bootstrap. Elapsed cells are in ns and report ms; cycle cells report
    megacycles. Both divide by 1e6."""
    rng = random.Random(RESAMPLE_SEED)
    points = differences(cells, range(BLOCKS), arms)
    if not points:
        return []
    draws = {key: [] for key in points}
    for _ in range(DRAWS):
        starts = [rng.randrange(BLOCKS) for _ in range(BLOCKS // LENGTH)]
        picks = [(start + offset) % BLOCKS for start in starts for offset in range(LENGTH)]
        for key, value in differences(cells, picks, arms).items():
            draws[key].append(value)
    result = []
    denominator = 40 * planned_contrasts(arms)  # .025 per tail, divided by the fixed family size.
    for (context, rival, label), values in draws.items():
        if label.endswith("_ratio"):
            continue
        values.sort()
        low, high = ranked(values, 1, denominator), ranked(values, denominator - 1, denominator)
        # The ratio family has the same size and the same adjustment as the differences.
        ratios = sorted(draws[context, rival, label + "_ratio"])
        ratio_low = ranked(ratios, 1, denominator)
        ratio_high = ranked(ratios, denominator - 1, denominator)
        result.append({"context": context, "rival": rival, "quantile": label,
                       f"guard_minus_rival_{unit}": points[context, rival, label] / 1e6,
                       f"simultaneous_95_{unit}": [low / 1e6, high / 1e6],
                       "guard_over_rival": points[context, rival, label + "_ratio"],
                       "simultaneous_95_ratio": [ratio_low, ratio_high],
                       "direction": "guard lower" if high < 0 else "rival lower" if low > 0
                                    else "unresolved"})
    return result


def finish_line(contrasts, arms, control=False):
    """Apply the fixed release rule to every rival with a qualified pair in both contexts."""
    verdicts = {}
    for rival in arms[1:]:
        name = "control" if control and rival == "baseline" else rival
        rule = FINISH_LINE.get(name)
        found = {(c["context"], c["quantile"]): c for c in contrasts if c["rival"] == rival}
        if rule is None or any((context, label) not in found
                               for context in CONTEXTS for label in QUANTILES):
            continue
        checks, void = [], False
        for context in CONTEXTS:
            median_cell, p95_cell = found[context, "median"], found[context, "p95"]
            low, high = median_cell["simultaneous_95_ms"]
            if "median_upper_at_most_ms" in rule:
                checks.append(high <= rule["median_upper_at_most_ms"])
            if "median_upper_below_ms" in rule:
                checks.append(high < rule["median_upper_below_ms"])
            if "p95_lower_at_most_ms" in rule:
                checks.append(p95_cell["simultaneous_95_ms"][0] <= rule["p95_lower_at_most_ms"])
            if "median_lower_at_most_ms" in rule:
                checks.append(low <= rule["median_lower_at_most_ms"])
            if "median_interval_contains_ms" in rule:
                checks.append(low <= rule["median_interval_contains_ms"] <= high)
            if high > rule.get("void_when_median_upper_above_ms", float("inf")):
                void = True
        verdicts[name] = "fail" if not all(checks) else "void" if void else "pass"
    return verdicts


def ratio_state(interval):
    """One cell of the normalized condition, from the simultaneous interval of guard over other."""
    limit = CONTINGENT_LINE["guard_over_other_at_most"]
    low, high = interval
    return "miss" if low > limit else "within" if high <= limit else "unresolved"


def contingent_line(contrasts, verdicts):
    """The normalized condition of one session, for each comparison program that the original
    rule judged there: a miss when any context or quantile is a demonstrated miss, within when
    every one is demonstrated within, unresolved otherwise. `verdicts` is that session's
    finish_line result, which stays the verdict of record."""
    programs = (*CONTINGENT_LINE["a_miss_fails"], *CONTINGENT_LINE["a_miss_is_a_finding"])
    conditions = {}
    for name in verdicts:
        if name not in programs:
            continue
        found = {(c["context"], c["quantile"]): c.get("simultaneous_95_ratio")
                 for c in contrasts if c["rival"] == name}
        cells = [found.get((context, quantile)) for context in CONTEXTS
                 for quantile in CONTINGENT_LINE["quantiles"]]
        if any(cell is None for cell in cells):
            continue
        states = [ratio_state(cell) for cell in cells]
        conditions[name] = ("miss" if "miss" in states else "unresolved" if "unresolved" in states
                            else "within")
    return conditions


def contingent_set(sessions):
    """Judge one set under the contingent 1.x rule. Each session is a mapping with its name,
    arms, control, descriptive and complete flags, and the finish_line and paired_intervals
    of its replayed summary. The original verdicts are reported as they are and never changed."""
    judged = [session for session in sessions if not session["descriptive"]]
    if len({session["name"] for session in judged}) != len(judged):
        raise ValueError("the sessions of a set need distinct names")
    controls = [session for session in judged if session["control"]]
    releases = [session for session in judged if "nuewframe" in session["arms"] and not session["control"]]
    rivals = [session for session in judged if tuple(session["arms"]) == ARMS]
    original = {session["name"]: session["finish_line"].get("nuewframe") for session in releases}
    conditions = {session["name"]: contingent_line(session["paired_intervals"], session["finish_line"])
                  for session in judged}
    result = {"original_nuewframe": original, "conditions": conditions, "reasons": [], "findings": [],
              "applied": CONTINGENT_LINE["applies_when_original_nuewframe_is"] in original.values()}
    if not result["applied"]:
        result["verdict"] = "not applied"
        return result
    percent = f"{(CONTINGENT_LINE['guard_over_other_at_most'] - 1) * 100:.0f}%"
    failed, void, findings, control_failed = [], [], [], False
    for group, label, needed, at_least in (
            (controls, "control", ("control",), 1),
            (releases, "release", ("baseline", "nuewframe"), CONTINGENT_LINE["release_sessions_at_least"]),
            (rivals, "rivals", ("sysprims", "processkit"), 1)):
        if len(group) < at_least:
            void.append(f"the set holds {len(group)} {label} sessions and the rule needs {at_least}")
        for session in group:
            name = session["name"]
            if not session["complete"]:
                void.append(f"{name}: the session is incomplete")
            for arm in needed:
                verdict, state = session["finish_line"].get(arm), conditions[name].get(arm)
                if arm in CONTINGENT_LINE["original_verdict_pass"] and verdict != "pass":
                    if arm == "control" and verdict == "fail":
                        control_failed = True
                        void.append(f"{name}: the control failed, which voids the set")
                    elif verdict == "fail":
                        failed.append(f"{name}: the original {arm} verdict is fail")
                    else:
                        void.append(f"{name}: the original {arm} verdict is void" if verdict == "void"
                                    else f"{name}: {arm} has no original verdict")
                if arm == "control":
                    continue
                if state is None:
                    void.append(f"{name}: {arm} has no ratio intervals in both contexts")
                elif arm in CONTINGENT_LINE["a_miss_is_a_finding"]:
                    if state != "within":
                        findings.append(f"{name}: the guard is demonstrably more than {percent} above {arm}"
                                        if state == "miss" else
                                        f"{name}: the guard is not shown to be within {percent} of {arm}")
                elif state == "miss":
                    failed.append(f"{name}: the guard is demonstrably more than {percent} above {arm}")
                elif state != "within":
                    void.append(f"{name}: the guard is not shown to be within {percent} of {arm}")
    result["verdict"] = ("void" if control_failed or (void and not failed) else "fail" if failed
                         else "pass with finding" if findings else "pass")
    result["reasons"] = void + failed if result["verdict"] == "void" else failed + void
    result["findings"] = findings
    return result


def summarize(rows, arms=ARMS, descriptive=False, control=False):
    slots = schedule(arms)
    if len(rows) > len(slots) or any(row["slot"] != slot_key(slot) for row, slot in zip(rows, slots)):
        raise ValueError("rows differ from physical order")
    result = {"complete": len(rows) == len(slots) and all(map(valid, rows)),
              "scheduled": len(slots), "observed": len(rows), "counts": []}
    measured = {context: {} for context in CONTEXTS}
    cycles = {context: {} for context in CONTEXTS}
    result["cells"] = []
    for context, arm in itertools.product(CONTEXTS, arms):
        eligible = True
        for phase, planned in (("warmup", WARMUPS), ("measured", BLOCKS)):
            group = [row for row in rows if row["slot"][0] == phase and row["slot"][2:] == [context, arm]]
            admitted = [row for row in group if valid(row)]
            eligible = eligible and len(admitted) == planned
            result["counts"].append({"context": context, "arm": arm, "phase": phase,
                                     "planned": planned, "observed": len(group), "valid": len(admitted),
                                     "outcomes": dict(Counter(row["outcome"] for row in group)),
                                     "post_endpoint_forced": sum(row["forced"] is True for row in group),
                                     "job_unverified": sum(not empty_job(row) for row in group)})
            if phase == "measured" and admitted:
                elapsed = [row["elapsed_ns"] for row in admitted]
                original = [end - start for start, end in (r["launch_wait_offsets_ns"] for r in admitted)]
                if eligible:
                    measured[context][arm] = elapsed
                cell = {"context": context, "arm": arm, "n": len(admitted), "eligible": eligible}
                for name, values in (("elapsed", elapsed), ("launch_wait", original)):
                    for label, ns in zip(QUANTILES, quantiles(values)):
                        cell[f"{name}_{label}_ms"] = ns / 1e6
                counted = [(row.get("windows_original_process_times") or {}).get("cycles")
                           for row in admitted]
                if all(type(value) is int for value in counted):
                    if eligible:
                        cycles[context][arm] = counted
                    for label, value in zip(QUANTILES, quantiles(counted)):
                        cell[f"cycles_{label}_megacycles"] = value / 1e6
                result["cells"].append(cell)
    for cell in result["cells"]:
        if cell["eligible"]:
            # Ties share a rank among qualified arms for this launch context.
            cell["sample_p95_place"] = 1 + sum(
                other["elapsed_p95_ms"] < cell["elapsed_p95_ms"] for other in result["cells"]
                if other["context"] == cell["context"] and other["eligible"])
    result["cells"].sort(key=lambda c: (c["context"], c.get("sample_p95_place", len(arms) + 1), c["arm"]))
    result["paired_intervals"] = intervals(measured, arms)
    if any(cycles.values()):
        # Secondary endpoint: the original process's own processor cycles. Reported only.
        result["secondary_cycle_intervals"] = intervals(cycles, arms, unit="megacycles")
    result["finish_line"] = {} if descriptive else finish_line(result["paired_intervals"], arms, control)
    return result


def replay(directory):
    design = get_json(directory / "design.json")
    set_blocks(design.get("blocks_per_context", LEGACY_BLOCKS))
    arms = tuple(design.get("arms", ARMS))
    arch = design["arch"]
    if arch not in MACHINES or arms not in ROSTERS or ("nuewframe" in arms and arch != "x64"):
        raise ValueError("unsupported saved roster or architecture")
    with (directory / "rows.jsonl").open(encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle]
    if "phase_order" in design:
        from windows_relay_phases import summarize as summarize_phases
        phase_order = relay_phase_order()
        if (arms != NUEWFRAME_ARMS or design["phase_order"] != phase_order
                or design["order"] != [[kind, block, "DETACHED", arm] for kind, block, arm, _ in phase_order]):
            raise ValueError("unrecognized phase diagnostic design")
        result = dict(arch=arch, complete=len(rows) == len(phase_order) and all(map(valid, rows)),
                      **summarize_phases(rows, phase_order))
    else:
        if design["order"] != [slot_key(slot) for slot in schedule(arms)]:
            raise ValueError("saved design differs from the fixed schedule")
        result = dict(arch=arch, **summarize(rows, arms, design.get("descriptive", False),
                                             design.get("control", False)))
    print(json.dumps(result, indent=2, allow_nan=False))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, metavar="DIRECTORY")
    parser.add_argument("--arch", type=str.lower, choices=MACHINES)
    for arm in (*ARMS, "baseline", "nuewframe", "noconsole", "noadvapi"):
        parser.add_argument(f"--{arm}", type=Path)
    parser.add_argument("--testkit", "--relay", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--blocks", type=int, default=DEFAULT_BLOCKS,
                        help=f"measured blocks per context (default {DEFAULT_BLOCKS})")
    parser.add_argument("--descriptive", action="store_true",
                        help="allow a session off mains power; it reports no release verdict")
    parser.add_argument("--relay-phases", action="store_true", help="observe the x64 DETACHED relay lifecycle")
    args = parser.parse_args()
    if args.replay:
        if args.relay_phases or any(getattr(args, name) is not None
                                    for name in (*ARMS, "baseline", "nuewframe", "noconsole", "noadvapi",
                                                 "arch", "testkit", "output")):
            parser.error("--replay cannot be combined with collection options")
        return not replay(args.replay)["complete"]
    if (args.noconsole is None) != (args.noadvapi is None):
        parser.error("--noconsole and --noadvapi go together")
    if args.noconsole is not None:
        if any(getattr(args, name) is not None for name in ("sysprims", "processkit", "baseline", "nuewframe")):
            parser.error("the diagnostic roster takes only --guard, --noconsole and --noadvapi")
        arms = DIAGNOSTIC_ARMS
    else:
        arms = (ARMS if args.nuewframe is None else BASELINE_ARMS if args.baseline is not None
                else NUEWFRAME_ARMS)
    if args.baseline is not None and args.nuewframe is None:
        parser.error("--baseline requires --nuewframe")
    if args.relay_phases and arms != NUEWFRAME_ARMS:
        parser.error("--relay-phases requires --nuewframe without --baseline")
    if args.relay_phases and args.blocks != LEGACY_BLOCKS:
        parser.error("--relay-phases keeps its registered 128 blocks")
    if "nuewframe" in arms and (args.arch != "x64" or args.sysprims is not None or args.processkit is not None):
        parser.error("--nuewframe requires --arch x64 and excludes --sysprims and --processkit")
    if sys.platform != "win32" or not all(getattr(args, name) for name in (*arms, "arch", "testkit", "output")):
        parser.error("collection requires native Windows, --arch, --guard, --testkit, --output and "
                     "either --sysprims with --processkit or --nuewframe")
    result = collect(args, arms)
    save(args.output / "summary.json", result)
    return not result["complete"]


if __name__ == "__main__":
    raise SystemExit(main())
