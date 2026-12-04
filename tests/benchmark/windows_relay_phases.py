# SPDX-License-Identifier: Apache-2.0
"""Offline analysis of the native Windows x64 DETACHED relay phase diagnostic."""

import argparse
import json
import random
import sys
from collections import Counter
from itertools import product
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))


ARMS = ("guard", "nuewframe")
CONDITIONS = tuple(product(ARMS, (False, True)))
PHASES = ("pre", "payload", "post")
BLOCKS = 128
WARMUPS = 6


def lifetime(row):
    reading = row.get("windows_original_process_times") or {}
    value = reading.get("lifetime_100ns")
    if reading.get("status") == "ok" and type(value) is int and value > 0:
        return value
    return None


def join_status(row):
    phase = row.get("relay_phases") or {}
    status = phase.get("status", "missing")
    if status != "ok":
        return status if isinstance(status, str) else "invalid-status"
    values = [phase.get(f"{name}_100ns") for name in (*PHASES, "wrapper")]
    if any(type(value) is not int or value < 0 for value in values):
        return "invalid-duration"
    if sum(values[:-1]) != values[-1]:
        return "nonadditive"
    if lifetime(row) != values[-1]:
        return "wrapper-lifetime-mismatch"
    return "ok"


def intervals(series):
    from windows_release_speed import DRAWS, LENGTH, RESAMPLE_SEED, ranked

    rng = random.Random(RESAMPLE_SEED)
    sums = {name: [sum(values[(index + offset) % BLOCKS] for offset in range(LENGTH))
                   for index in range(BLOCKS)] for name, values in series.items()}
    draws = {name: [] for name in series}
    for _ in range(DRAWS):
        starts = [rng.randrange(BLOCKS) for _ in range(BLOCKS // LENGTH)]
        for name, values in sums.items():
            draws[name].append(sum(values[index] for index in starts) / (BLOCKS * 1e6))
    denominator = 40 * len(series)
    return {name: [ranked(sorted(values), p, denominator) for p in (1, denominator - 1)]
            for name, values in draws.items()}


def summarize(rows, schedule_keys):
    from windows_release_speed import valid

    schedule = [tuple(key) for key in schedule_keys]
    expected = [(kind, block) for kind, count in (("warmup", WARMUPS), ("measured", BLOCKS))
                for block in range(count) for _ in CONDITIONS]
    if ([key[:2] for key in schedule] != expected
            or any(len(key) != 4 or type(key[3]) is not bool for key in schedule)
            or set(schedule) != {(*block, *condition) for block in expected for condition in CONDITIONS}):
        raise ValueError("invalid phase schedule")
    if len(rows) > len(schedule) or any(
            row.get("slot") != [kind, block, "DETACHED", arm] or row.get("observer") is not observer
            for row, (kind, block, arm, observer) in zip(rows, schedule)):
        raise ValueError("rows differ from physical phase order")

    cells = dict(zip(schedule, rows))
    valid_keys = {key for key, row in cells.items() if valid(row)}
    natural_keys = {key for key in valid_keys if cells[key]["forced"] is False
                    and type(cells[key]["active_before"]) is int and cells[key]["active_before"] == 0}
    joins = {key: join_status(row) for key, row in cells.items() if key[3]}
    coverage = []
    for kind, count in (("warmup", WARMUPS), ("measured", BLOCKS)):
        for arm, observer in CONDITIONS:
            keys = [(kind, block, arm, observer) for block in range(count)]
            observed = [key for key in keys if key in cells]
            timed = [key for key in observed if type(cells[key].get("elapsed_ns")) is int]
            slowest = sorted(timed, key=lambda key: cells[key]["elapsed_ns"], reverse=True)[:7]
            coverage.append({"kind": kind, "arm": arm, "observer": observer, "planned": count,
                             "recorded": len(observed), "unattempted": count - len(observed),
                             "outcomes": dict(Counter(cells[key]["outcome"] for key in observed)),
                             "original_valid": sum(key in valid_keys for key in observed),
                             "natural_valid": sum(key in natural_keys for key in observed),
                             "forced": sum(cells[key]["forced"] is True for key in observed),
                             "native_lifetime_valid": sum(lifetime(cells[key]) is not None for key in observed),
                             "join_status": dict(Counter(joins[key] for key in observed)) if observer else None,
                             "slowest_seven_timed": len(slowest) if observer and kind == "measured" else None,
                             "slowest_seven_joined": sum(joins[key] == "ok" for key in slowest)
                             if observer and kind == "measured" else None})

    measured = [{condition: ("measured", block, *condition) for condition in CONDITIONS}
                for block in range(BLOCKS)]
    timing_pairs = [keys for keys in measured if all(key in natural_keys for key in keys.values())]
    overhead = {arm: [cells[keys[arm, True]]["elapsed_ns"] - cells[keys[arm, False]]["elapsed_ns"]
                      for keys in timing_pairs] for arm in ARMS}
    overhead["differential"] = [guard - rival for guard, rival in zip(*(overhead[arm] for arm in ARMS))]

    native_pairs = [keys for keys in timing_pairs if all(lifetime(cells[key]) is not None for key in keys.values())]
    native = {"on" if observer else "off": [100 * (lifetime(cells[keys[ARMS[0], observer]])
                - lifetime(cells[keys[ARMS[1], observer]])) for keys in native_pairs]
              for observer in (False, True)}
    on_pairs = [(keys[ARMS[0], True], keys[ARMS[1], True]) for keys in measured]
    on_pairs = [(guard, rival) for guard, rival in on_pairs
                if all(key in natural_keys and joins.get(key) == "ok" for key in (guard, rival))]
    phases = {name: [100 * (cells[guard]["relay_phases"][f"{name}_100ns"]
                            - cells[rival]["relay_phases"][f"{name}_100ns"])
                     for guard, rival in on_pairs] for name in PHASES}
    on_lifetimes = [100 * (lifetime(cells[guard]) - lifetime(cells[rival])) for guard, rival in on_pairs]
    if [sum(parts) for parts in zip(*phases.values())] != on_lifetimes:
        raise ValueError("paired phases differ from paired wrapper lifetimes")

    failed = []
    if len(cells) != len(schedule):
        failed.append("incomplete_schedule")
    if len(natural_keys) != len(schedule):
        failed.append("invalid_or_non_natural_slot")
    if any(key[3] and joins.get(key) != "ok" for key in schedule):
        failed.append("incomplete_exact_on_joins")
    if len(native_pairs) != BLOCKS:
        failed.append("incomplete_measured_wrapper_lifetimes")
    else:
        failed.extend(f"nonpositive_wrapper_gap_{state}" for state, values in native.items() if sum(values) <= 0)

    overhead_bounds = intervals(overhead) if len(natural_keys) == len(schedule) else {}
    if not overhead_bounds:
        failed.append("overhead_intervals_unavailable")
    for name, (low, high) in overhead_bounds.items():
        margin = 0.25 if name == "differential" else 1.0
        if not -margin < low <= high < margin:
            failed.append(f"overhead_outside_margin_{name}")

    def means_ms(series):
        return {name: mean(values) / 1e6 if values else None for name, values in series.items()}

    return {"eligible": not failed, "failed_gates": failed, "coverage": coverage,
            "overhead_pairs": len(timing_pairs), "overhead_mean_ms": means_ms(overhead),
            "overhead_simultaneous_95_ms": overhead_bounds, "wrapper_pairs": len(native_pairs),
            "wrapper_guard_minus_rival_mean_ms": means_ms(native), "phase_pairs": len(on_pairs),
            "phase_guard_minus_rival_mean_ms": means_ms({**phases, "wrapper": on_lifetimes}),
            "phase_simultaneous_95_ms": {} if failed else intervals(phases)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", required=True, type=Path, metavar="DIRECTORY")
    directory = parser.parse_args().replay
    design = json.loads((directory / "design.json").read_bytes())
    rows = [json.loads(line) for line in (directory / "rows.jsonl").read_bytes().splitlines()]
    print(json.dumps(summarize(rows, design["phase_order"]), indent=2, allow_nan=False))
