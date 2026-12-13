#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline Unix study planner, replay builder and receipt auditor. Never starts a process."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from math import ceil
from pathlib import Path
import random
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEED = 61695
DRAWS = 20_000
NS = 1_000_000_000
OS = ("linux", "darwin")
EMPTY = hashlib.sha256(b"").hexdigest()
SECTIONS = {"linux": ("linux/ordinary", ("lease.c", "lifecycle.c", "caller.c", "native_control.c")),
            "darwin": ("macos", ("lease.c", "supervise.c"))}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encoded(value).encode("ascii")).hexdigest()


def unique(items):
    obj = dict(items)
    need(len(obj) == len(items), "duplicate JSON key")
    return obj


def parse(line):
    def reject(value):
        raise ValueError("use finite JSON integers")
    return json.loads(line, object_pairs_hook=unique, parse_constant=reject, parse_float=reject)


def exact(obj, names):
    need(type(obj) is dict and set(obj) == set(names), "missing or unrecognized fields")


def integer(n, top=2**63 - 1):
    return type(n) is int and 0 <= n <= top


def sha(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def source(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def extract(system):
    """Generate a translation unit from exact production slices. Fail on source drift."""
    directory, allowed = SECTIONS[system]
    parts = []
    seen = 0
    for line in source(HERE / (system + "_replay.c")).splitlines(keepends=True):
        directive = "// PTG_EXTRACT "
        if not line.startswith(directive):
            parts.append(line)
            continue
        name, start, end = line[len(directive):].rstrip("\r\n").split("|")
        need(name in allowed and start and end, "invalid extraction directive")
        lines = source(ROOT / "src" / "sys" / directory / name).splitlines(keepends=True)
        first = [i for i, row in enumerate(lines) if row.startswith(start)]
        last = [i for i, row in enumerate(lines) if row.startswith(end)]
        need(len(first) == len(last) == 1 and first[0] < last[0], "ambiguous source slice " + name + " " + start)
        parts.extend(lines[first[0]:last[0]])
        seen += 1
    need(seen, "no source slices")
    return "".join(parts)


# Negative controls apply only to generated translation units with mocked I/O.
# Each edit has a distinct expected rejection in the unmodified test body.
CHALLENGES = {
    "linux": {
        "missed-recovery": ("if (!expired || !deferred) return 0;", "if (expired || !deferred) return 0;"),
        "stale-stop": ("return released ? RETRY_RELEASED : RETRY_UNRELEASED;",
                       "return released ? RETRY_RELEASED : RETRY_INITIAL;"),
        "lost-reaper": ("h->watch_reaper < 0 &&", "h->watch_reaper < -1 &&"),
        "late-intake": ("if (!h->terminal) return 0;", "if (h->rescue.kill < 0) return 0;"),
        "single-attempt": ("if (!transient_stop_error(error) || cutoff < PTG220_SETTLEMENT_NS)",
                           "if (error || cutoff < PTG220_SETTLEMENT_NS)"),
        "inclusive-cutoff": ("now >= h->cutoff ? -ETIMEDOUT", "now > h->cutoff ? -ETIMEDOUT"),
        "stale-retry": ("limit_rescue(h, cutoff);\n    uint64_t first;", "uint64_t first;"),
        "stale-join": ("limit_rescue(h, &cutoff);\n    uint64_t now;", "uint64_t now;"),
    },
    "darwin": {
        "missed-seal": ("if (ptg_lease_drain_wake(&r->lease))", "if (0)"),
        "uncapped-count": ("int result = successful_wait(l, &p, end);",
                           "int result = successful_wait(NULL, &p, end);"),
        "missing-count": ("if (p > 1) l->settlement->missing_count_wait = 1;",
                          "if (p > 1) l->settlement->missing_count_wait = 0;"),
        "cached-release": ("if (within_settlement(l, until_ns)) return -1;",
                           "if (before(*until_ns)) return -1;"),
        "full-reserve-wait": ("fence, primary ? &start : NULL", "fence, NULL"),
        "oversize": ("held->st_size != (off_t)(sizeof bytes - 1) ||",
                     "held->st_size < (off_t)(sizeof bytes - 1) ||"),
        "restored-claim": ("l->settlement->stale_binding || enrollment_current(l)", "enrollment_current(l)"),
        "mixed-note": ("if (event->fflags != NOTE_EXIT)", "if (!(event->fflags & NOTE_EXIT))"),
    },
}


def challenge(system, name):
    variants = CHALLENGES[system]
    need(name in variants, "unknown challenge for target")
    original, altered = variants[name]
    unit = extract(system)
    need(unit.count(original) == 1 and unit.index(original) < unit.index("int run_cases(void)"),
         "ambiguous negative control")
    return unit.replace(original, altered, 1)


def arms(system):
    return ("direct", "gnu", "manual", "auto") if system == "linux" else ("manual", "auto")


def treatment_order(system, rng):
    """Each treatment occupies each position equally. Ordered predecessors balance too."""
    treatments = list(arms(system))
    rng.shuffle(treatments)
    n = len(treatments)
    row = (0, 1, 3, 2) if n == 4 else (0, 1)
    return [[treatments[(x + i) % n] for x in row] for i in range(4)]


def command(system, arm, task):
    # Symbolic executable keys resolve to the lab's pinned absolute paths.
    if arm == "direct":
        return [task]
    if arm == "gnu":
        return ["gnu", "5s", task]
    prefix = ["guard"] + (["--leased-uid"] if system == "darwin" else [])
    return prefix + (["auto"] if arm == "auto" else []) + ["--timeout", "5", "--", task]


def submitted(argv, paths):
    """Hash the actual byte vector using the adapter's pinned path bindings."""
    need(bool(argv) and all(isinstance(a, bytes) for a in argv), "expected argv bytes")
    by_path = {path: key for key, path in paths.items()}
    need(len(paths) == len(by_path) and all(isinstance(p, bytes) and p.startswith(b"/") for p in by_path),
         "ambiguous executable bindings")
    # Normalize only known executable positions. Preserve argument boundaries.
    actual = [by_path.get(a, a.hex()) if i in (0, len(argv) - 1) else a.decode("ascii")
              for i, a in enumerate(argv)]
    alias = argv[0].endswith(b"-auto") if actual[0] == "guard" else None
    return dict(argv_sha256=digest(actual), guard_auto_alias=alias)


def schedule(system):
    need(system in OS, "unsupported system")
    rng = random.Random(SEED)
    slots = []

    def append(phase, r, block, task, arm, probe=False):
        slots.append(dict(slot=len(slots), phase=phase, round=r, block=block,
                          task=task, arm=arm, probe=probe, argv=command(system, arm, task)))

    # Counterbalance the phase observer separately. No probe-on slot enters the ranking.
    for r in range(16):
        pairs = [(task, arm) for task in ("true", "false") for arm in arms(system)]
        rng.shuffle(pairs)
        for block, (task, arm) in enumerate(pairs):
            first = bool((r + arms(system).index(arm) + (task == "true")) % 2)
            for probe in (first, not first):
                append("sensitivity", r, block, task, arm, probe)
    for r in range(-2, 32):
        blocks = [(task, order) for task in ("true", "false") for order in treatment_order(system, rng)]
        rng.shuffle(blocks)
        for i, (task, order) in enumerate(blocks):
            for arm in order:
                append("warmup" if r < 0 else "primary", r, i, task, arm)
    return slots


def protocol(system):
    slots = schedule(system)
    files = ["kit.py", "behavior.py", "README.md", "model.py",
             system + "_replay.c", "test_kit.py", "test_model.py"]
    fingerprint = {name: hashlib.sha256(source(HERE / name).encode()).hexdigest() for name in files}
    return dict(version=2, system=system, sources=fingerprint, replay_sha256=hashlib.sha256(
        extract(system).encode()).hexdigest(), seed=SEED, bootstrap_seed=SEED + 1, draws=DRAWS,
        deadline_ns=5 * NS, slot_budget_ns=15 * NS, campaign_budget_ns=3600 * NS,
        cwd="/", stdin_sha256=EMPTY, environment={"PATH": "/usr/bin:/bin",
        "HOME": "/var/empty", "TMPDIR": "/private/tmp" if system == "darwin" else "/tmp"},
        round_pairs=16, rounds=32, probe_limit_ns=500_000, order_gap_limit_ns=500_000,
        scope="exploratory-headless-cli", slots=slots)


def contract(system):
    names = {"guard", "true", "false", "controller", "observer", "build", "environment", "qualification"}
    if system == "linux":
        names.update(("helper", "gnu"))
    return names


def manifest(plan, record):
    exact(record, ("protocol", "session", "revision", "identities", "resolution_ns", "origin"))
    need(record["protocol"] == digest(plan), "plan mismatch")
    need(record["origin"] in ("fixture", "lab"), "missing provenance")
    need(sha(record["session"]), "expected opaque session hash")
    need(isinstance(record["revision"], str) and re.fullmatch("[0-9a-f]{40}", record["revision"]),
         "source revision missing")
    ids = record["identities"]
    exact(ids, contract(plan["system"]))
    need(all(map(sha, ids.values())) and len(set(ids.values())) == len(ids), "invalid bindings")
    need(integer(record["resolution_ns"], 100_000) and record["resolution_ns"], "clock too coarse")
    return digest(record)


def load_lines(path, maximum):
    with path.open("rb") as stream:
        for i in range(maximum + 1):
            line = stream.readline(16385)
            if not line:
                break
            need(i < maximum and line.endswith(b"\n") and len(line) <= 16384,
                 "extra, oversized or interrupted record")
            yield parse(line.decode("utf-8"))


def quantile(data, num, den=100):
    # Integer nearest rank, including the interval endpoints.
    return sorted(data)[(num * len(data) - 1) // den]


def twice_median(data):
    ordered = sorted(data)
    return ordered[(len(data) - 1) // 2] + ordered[len(data) // 2]


def contrasts(system):
    pairs = [("manual", "auto")]
    if system == "linux":
        pairs += [("manual", "gnu"), ("auto", "gnu")]
    return [(task, a, b) for task in ("true", "false") for a, b in pairs]


def differences(system, cells):
    pairs = contrasts(system)
    rng = random.Random(SEED + 1)
    boot = {p: [] for p in pairs}
    for _ in range(DRAWS):
        selected = []
        for _ in range(16):
            i = rng.randrange(32)
            selected.extend((i, (i + 1) % 32))
        q = {key: quantile([x for i in selected for x in blocks[i]], 95)
             for key, blocks in cells.items() if key[1] != "direct"}
        for task, a, b in pairs:
            boot[task, a, b].append(q[task, a] - q[task, b])
    result = []
    for task, a, b in pairs:
        delta = [quantile([v for block in cells[task, arm] for v in block], 95) for arm in (a, b)]
        dist = sorted(boot[task, a, b])

        def interval(k):
            return [dist[ceil(DRAWS / (40 * k)) - 1], dist[DRAWS - 1 - DRAWS // (40 * k)]]
        result.append(dict(task=task, left=a, right=b, difference_ns=delta[0] - delta[1],
                           paired_95_ns=interval(1), simultaneous_ns=interval(len(pairs))))
    return result

# Streams are separate so a subject's own "success" cannot supply the independent receipt.
RUN = ("binding", "epoch", "slot", "treatment", "executable", "payload", "argv_sha256",
       "guard_auto_alias", "root_generation", "start", "launch", "wait", "end", "status", "out", "err", "result")
PROOF = ("binding", "epoch", "armed", "cutoff", "complete", "slot", "treatment", "begin", "finish",
         "deadline", "admitted", "clock", "snapshot", "remaining", "at_return", "members", "terminal",
         "forced", "empty", "observer", "probe_complete", "lost_events", "roster_sha256", "result")
OUTCOMES = ("ok", "failure", "unsupported", "invalid", "infrastructure", "interrupted", "unknown")


# Probe-on roles identify original process generations via opaque, session-local tokens.
# Additional short-lived helpers must be included in the observer's complete census.
def roles(system, arm):
    if arm == "direct":
        return {"payload"}
    if arm == "gnu":
        return {"payload", "wrapper"}
    if system == "linux":
        return {"cli", "intake", "boundary", "watchdog", "reaper", "payload"}
    return {"cli", "custodian", "payload", "directory", "signal-target", "signal-sender",
            "initial-count", "initial-witness", "stub-count", "stub-witness", "final-count",
            "final-witness", "verifier-witness", *(
        f"{bank}-{i}" for bank in ("primary", "backup") for i in range(9))}


def root_role(arm):
    return {"direct": "payload", "gnu": "wrapper"}.get(arm, "cli")


def identify(system, arm, run, proof, tokens):
    admitted, retired = proof["members"], proof["terminal"]
    if proof["complete"] is not True:
        return "missing-census"
    if not proof["observer"]:
        probe = (run["root_generation"], proof["probe_complete"], proof["lost_events"], proof["roster_sha256"])
        return None if admitted == {} and retired == [] and all(x is None for x in probe) else "observer-contamination"
    required = roles(system, arm)
    if not (type(admitted) is dict and type(retired) is list and required <= admitted.keys()
            and all(re.fullmatch(r"extra-[1-9][0-9]*", key) for key in admitted.keys() - required)
            and all(map(sha, admitted.values())) and all(map(sha, retired))
            and len(set(admitted.values())) == len(admitted) == len(retired)
            and set(admitted.values()) == set(retired) and not tokens.intersection(retired)):
        return "identity-gap"
    tokens.update(retired)
    if run["root_generation"] != admitted[root_role(arm)]:
        return "wrong-generation"
    # The outer ledger supplies this digest independently of the probe's two lists.
    if (proof["probe_complete"] is not True or not integer(proof["lost_events"], 0)
            or proof["roster_sha256"] != digest(sorted(retired))):
        return "probe-coverage"
    return None


def align(slot, row, keys, binding, session):
    exact(row, keys)
    need(row["epoch"] == session and row["binding"] == binding and integer(row["slot"]) and row["slot"] == slot["slot"]
         and row["treatment"] == digest(slot), "wrong session, order or treatment")
    need(row["result"] in OUTCOMES, "undeclared outcome")


def adjudicate(system, slot, run, proof, header, tokens):
    arm, task = slot["arm"], slot["task"]
    ids = header["identities"]
    binary = {"direct": task, "gnu": "gnu"}.get(arm, "guard")
    incomplete = run["result"] != "ok"
    for key, expected in (("executable", ids[binary]), ("payload", ids[task])):
        need(run[key] == expected or (incomplete and run[key] is None), "binary mismatch")
    problems = []
    if run["argv_sha256"] != digest(slot["argv"]) and not (incomplete and run["argv_sha256"] is None):
        problems.append("wrong-command")
    if run["guard_auto_alias"] is not (False if binary == "guard" else None) and not (
            incomplete and run["guard_auto_alias"] is None):
        problems.append("wrong-entry")
    for source_name, row in (("trial", run), ("outer", proof)):
        if row["result"] != "ok":
            problems.append(source_name + "-" + row["result"])
    if not (incomplete and all(run[k] is None for k in ("status", "out", "err"))) and not (
            integer(run["status"], 255) and run["status"] == int(task == "false")
            and run["out"] == run["err"] == EMPTY):
        problems.append("status-or-output")
    if proof["result"] != "ok" and all(proof[k] is None for k in
            proof.keys() - {"binding", "epoch", "slot", "treatment", "result"}):
        return problems
    if proof["empty"] is not True or proof["forced"] is not False:
        problems.append("outer-cleanup")
    if proof["at_return"] != "empty" or not integer(proof["remaining"]) or proof["remaining"]:
        problems.append("survivor" if proof["at_return"] == "live" else "unconfirmed")
    if proof["observer"] is not slot["probe"]:
        problems.append("wrong-observer")
    error = identify(system, arm, run, proof, tokens)
    if error:
        problems.append(error)
    if not (proof["admitted"] is True and proof["deadline"] is True):
        problems.append("infrastructure")
    return problems


def measure(slot, run, proof, header, problems):
    failed = run["result"] != "ok" or proof["result"] != "ok"
    start, launch, wait, end = (run[key] for key in ("start", "launch", "wait", "end"))
    snap, begin, finish = (proof[key] for key in ("snapshot", "begin", "finish"))
    armed, cutoff = proof["armed"], proof["cutoff"]
    clocks = [armed, start, launch, wait, snap, end, begin, finish]
    known = [t for t in clocks if t is not None]
    ordered = ((cutoff is None or integer(cutoff)) and all(map(integer, known)) and known == sorted(known)
               and (launch is None or wait is None or launch < wait))
    if not failed:
        need(ordered and clocks == known and cutoff is not None, "clock/order mismatch")
    # Retain partial failures and check every interval whose endpoints survived.
    if (not ordered or (proof["clock"] != "monotonic_ns" and (not failed or proof["clock"] is not None))
            or (launch is not None and wait is not None and not header["resolution_ns"] <= wait - launch < 5 * NS)
            or (snap is not None and wait is not None and snap - wait > 500_000)
            or (cutoff is not None and any(t >= cutoff for t in known))
            or (cutoff is not None and armed is not None and cutoff - armed != 15 * NS)
            or (cutoff is not None and launch is not None and cutoff - launch < 10 * NS)):
        problems.append("timing")
    if failed:
        return None
    return dict(slot=slot["slot"], elapsed=wait - launch, capture=end - start,
                outside=(launch - start) + (end - wait), drain=finish - begin,
                observation_lag=snap - wait, drain_gap=begin - end)


def audit(plan, header, launches, receipts):
    need(plan.get("system") in OS and digest(plan) == digest(protocol(plan["system"])),
         "expected the complete frozen study")
    binding = manifest(plan, header)
    slots = plan["slots"]
    for records, fields in ((launches, RUN), (receipts, PROOF)):
        need(len(records) <= len(slots), "extra observations")
        for slot, record in zip(slots, records):
            align(slot, record, fields, binding, header["session"])
    reasons, primary, sensitivity = Counter(), defaultdict(lambda: [[] for _ in range(32)]), defaultdict(dict)
    bad, previous, gap, tokens = {}, 0, False, set()
    first = receipts[0]["armed"] if receipts else None
    timings = defaultdict(list)
    for slot, run, proof in zip(slots, launches, receipts):
        problems = adjudicate(plan["system"], slot, run, proof, header, tokens)
        timing = measure(slot, run, proof, header, problems)
        # Never restart the campaign clock or forget a known finish after failure.
        if gap:
            problems.append("chronology-gap")
        observed = [v for source, keys in ((proof, ("armed", "snapshot", "begin", "finish")),
                                           (run, ("start", "launch", "wait", "end")))
                    for v in (source[k] for k in keys) if integer(v)]
        if observed and min(observed) < previous:
            problems.append("overlap")
        if timing is not None and slot["phase"] == "primary":
            # A previous warmup/primary receipt always exists for a complete study.
            timing["idle"] = proof["armed"] - previous
            timing["dispatch"] = run["launch"] - proof["armed"]
        if observed:
            previous = max(previous, max(observed))
        if not integer(proof["finish"]):
            gap = True
        limits = [proof["cutoff"]] if integer(proof["cutoff"]) else []
        if integer(proof["armed"]):
            limits.append(proof["armed"] + plan["slot_budget_ns"])
        if limits and (not integer(first) or max(limits) - first > plan["campaign_budget_ns"]):
            problems.append("budget")
        if problems:
            bad[slot["slot"]] = problems
            reasons.update(problems)
            continue
        reasons["ok"] += 1
        key = (slot["task"], slot["arm"])
        if slot["phase"] == "primary":
            primary[key][slot["round"]].append(timing["elapsed"])
            timings[key].append(timing)
        if slot["phase"] == "sensitivity":
            sensitivity[key][slot["round"], slot["probe"]] = timing
    n = len(slots)
    matched = min(len(launches), len(receipts))
    report = dict(scope=plan["scope"], source=header["origin"], binding=binding,
                  planned=n, launches=len(launches), receipts=len(receipts), matched_prefix=matched,
                  unpaired=list(range(matched, max(len(launches), len(receipts)))),
                  unrecorded=n - max(len(launches), len(receipts)), rejected=bad,
                  counts=dict(reasons), eligible=False)
    report["unpaired_results"] = {
        key: [row["result"] for row in seq[matched:]]
        for key, seq in (("trial", launches), ("outer", receipts))}
    if bad or matched != n:
        return report
    pooled, by_order = {}, {"on_first": {}, "off_first": {}}
    report["probe_differences_ns"] = {}
    for (task, arm), values in sensitivity.items():
        key = task + "/" + arm
        pairs = [(values[i, True], values[i, False]) for i in range(16)]
        diffs = [on["elapsed"] - off["elapsed"] for on, off in pairs]
        report["probe_differences_ns"][key] = diffs
        pooled[key] = twice_median(diffs) / 2
        for group, estimates in by_order.items():
            subset = [d for d, (on, off) in zip(diffs, pairs)
                      if (on["slot"] < off["slot"]) == (group == "on_first")]
            need(len(subset) == 8, "unbalanced probe order")
            estimates[key] = twice_median(subset) / 2
    gaps = {k: by_order["on_first"][k] - by_order["off_first"][k] for k in pooled}
    report["probe_minus_off_median_ns"] = pooled
    report["probe_order_median_ns"] = by_order
    report["probe_order_gap_ns"] = gaps

    def excessive(estimates):
        for task in ("true", "false"):
            values = [v for k, v in estimates.items() if k.startswith(task + "/")]
            if max(max(map(abs, values)), max(values) - min(values)) > plan["probe_limit_ns"]:
                return True
        return False

    if excessive(pooled):
        report["stop"] = "observer sensitivity"
        return report
    if (any(excessive(v) for v in by_order.values())
            or max(map(abs, gaps.values())) > plan["order_gap_limit_ns"]):
        report["stop"] = "probe order sensitivity"
        return report
    if header["origin"] == "fixture":
        report["stop"] = "synthetic"
        return report
    report["eligible"] = True
    report["sample"] = {}
    for task in ("true", "false"):
        stats = []
        for arm in arms(plan["system"]):
            blocks = primary[task, arm]
            need(all(len(block) == 4 for block in blocks), "missing primary cell")
            data = [v for b in blocks for v in b]
            row = dict(arm=arm, n=len(data), median_ns=twice_median(data) / 2, p95_ns=quantile(data, 95))
            linked = timings[task, arm]
            row["slowest_seven_ns"] = sorted(linked, key=lambda r: -r["elapsed"])[:7]
            for metric in ("capture", "outside", "drain_gap", "drain", "observation_lag", "idle", "dispatch"):
                samples = [r[metric] for r in linked]
                row[metric + "_ns"] = dict(median=twice_median(samples) / 2, p95=quantile(samples, 95))
            if arm == "direct":
                report.setdefault("control", {})[task] = row
            else:
                stats.append(row)
        for row in stats:
            row["place"] = 1 + sum(r["p95_ns"] < row["p95_ns"] for r in stats)
        report["sample"][task] = sorted(stats, key=lambda v: v["place"])
    report["contrasts"] = differences(plan["system"], primary)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cmd = parser.add_subparsers(dest="command", required=True)
    for name in ("extract", "plan", "audit", "challenge"):
        sub = cmd.add_parser(name)
        sub.add_argument("system", choices=OS)
        if name == "challenge":
            sub.add_argument("variant", choices=sorted(k for group in CHALLENGES.values() for k in group))
        if name == "audit":
            for key in ("header", "launches", "receipts"):
                sub.add_argument(key, type=Path)
        else:
            sub.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "audit":
        study = protocol(args.system)
        headers = list(load_lines(args.header, 1))
        need(len(headers) == 1, "missing manifest")
        records = [list(load_lines(p, len(study["slots"]))) for p in (args.launches, args.receipts)]
        report = audit(study, headers[0], *records)
        print(encoded(report))
        return 0 if report["eligible"] else 2
    if args.command == "plan":
        study = protocol(args.system)
        data = encoded(study) + "\n"
        print(digest(study))
    elif args.command == "challenge":
        data = challenge(args.system, args.variant)
    else:
        data = extract(args.system)
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        out.write(data)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as failure:
        raise SystemExit(f"invalid package: {failure}") from failure
