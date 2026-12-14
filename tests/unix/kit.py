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
SECTIONS = {"linux": ("linux/ordinary", ("lease.c", "lifecycle.c", "caller.c", "native_control.c", "helper_startup.c", "bootstrap_wire.c")),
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
        "wrong-sealed-stage": ("ptg220_note_settlement_failure(&evidence.intake_failure, failure_stage,",
                               "ptg220_note_settlement_failure(&evidence.intake_failure, PTG220_FAILURE_A_INTAKE_JOIN,"),
        "unchecked-release": ("if (status == 0 && !payload_gate(scope)) status = -EUCLEAN;",
                              "if (status == 0 && !scope) status = -EUCLEAN;"),
        "unchecked-restore": ("if (authority != 0 || !payload_gate(scope)) result = -ECANCELED;",
                              "if (authority != 0) result = -ECANCELED;"),
        "unchecked-exec": ("now >= start->deadline_ns || !payload_gate(scope)",
                           "now >= start->deadline_ns"),
        "published-stop": ("atomic_load_explicit(&scope->stop_owner, memory_order_acquire) == 0;",
                           "1;"),
        "late-timer-receipt": ("if (status == 0 && now >= cutoff) status = -ETIME;",
                               "if (status == 0 && now > cutoff) status = -ETIME;"),
        "missed-timer-recipient": ("send_timer_receipt(h, h->reaper_custody, h->reaper.pid)",
                                   "send_timer_receipt(h, h->watchdog_custody, h->reaper.pid)"),
        "lost-timer-error": ("return h->cutoff_failure = result;\n}",
                             "return result;\n}"),
        "wrong-commit-stage": ("failure_stage = PTG220_FAILURE_A_BOOTSTRAP_COMMIT;",
                               "failure_stage = PTG220_FAILURE_A_INTAKE_RESULT;"),
        "lost-setup-set": ("step == PTG220_W_OWNER ? 1 : state->owner_count", "step == PTG220_W_OWNER ? 1 : 1"),
        "lost-attempt": ("h.watchdog_attempted = 1;", "h.watchdog_attempted = 0;"),
        "late-boundary": ("h->watchdog_attempted || h->boundary.pid <= 0", "h->boundary.pid <= 0"),
        "lost-setup-owner": ("if (fds[2 + i].revents) return -ECANCELED;",
                             "if (fds[2].revents) return -ECANCELED;"),
        "stale-result": ("if (status != 1 || !(pending.revents & POLLIN)) return -ECHILD;",
                         "if (status >= 0) return -ECHILD;"),
        "prebirth-credit": ("const int stopped = h->payload.pidfd >= 0 &&", "const int stopped ="),
        "skip-midpoint": ("if (first >= end) {\n        if (deferred)", "if (first >= cutoff) {\n        if (deferred)"),
        "missed-recovery": ("if (!expired || !deferred) return 0;", "if (!expired || deferred) return 0;"),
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
        "retired-as-accepted": ("stop_one(l, &identity, end) == SIGNAL_ACCEPTED",
                                "stop_one(l, &identity, end) >= 0"),
        "early-bad-command": ("malformed = exit_queue >= 0 || (b != 'Q' && b != 'C');",
                              "malformed = exit_queue >= 0;"),
        "io-as-expiry": ("cmd == CUSTODY_EXPIRED && observed >= deadline",
                         "(cmd == CUSTODY_EXPIRED || cmd < 0) && observed >= deadline"),
        "stale-setup": ("pid_t p = setup_open(l, deadline) ? -1 : fork();",
                        "pid_t p = before(deadline) ? -1 : fork();"),
        "probe-errno": ("return error ? fail(error) : 0;",
                        "return error ? fail(EPERM) : 0;"),
        "late-bad-command": ("malformed = exit_queue >= 0 || (b != 'Q' && b != 'C');",
                             "malformed = b != 'Q' && b != 'C';"),
        "false-empty": ("if (probe < 0) return errno == EAGAIN ? 1 : -1;",
                        "if (probe < 0) return errno == EAGAIN ? 0 : -1;"),
        "lost-request": ("r.lease.diagnostic.requested = (uint32_t)result;",
                         "r.lease.diagnostic.requested = 0;"),
        "invented-owner-errno": ("*value = 0;\n        ptg_mac_failure(&r.lease, r.queue",
                                 "*value = ESRCH;\n        ptg_mac_failure(&r.lease, r.queue"),
        "wake-as-drain": ("if (pending) authorized = confirm_wake(l, fd, supervisor, end, rc);",
                          "if (pending) authorized = 1;"),
        "lost-drain-failure": ("r.lease.diagnostic.drain_failed = 1;",
                               "r.lease.diagnostic.drain_failed = 0;"),
        "late-channel-fork": ("pid_t p = setup_open(l, deadline) ? -1 : fork();",
                              "pid_t p = fork();"),
        "late-preflight": ("*pid = 0;\n            return before(wait_limit(l, end, NULL));",
                           "*pid = 0;\n            return l ? before(wait_limit(l, end, NULL)) : 0;"),
        "late-custodian": ("if (before(wait_limit(l, end, NULL))) return -1;\n            return WIFEXITED(result)",
                           "if (before(end)) return -1;\n            return WIFEXITED(result)"),
        "loose-witness": ("limits(m + 2, m + 2) != 0",
                          "limits(m + 3, m + 3) != 0"),
        "early-witness": ("limits(m + 1, m + 2) != 0",
                          "limits(m, m + 2) != 0"),
        "unchecked-limit": ("return got.rlim_cur == soft && got.rlim_max == hard ? 0 : fail(EPERM);",
                            "return got.rlim_max == hard ? 0 : fail(EPERM);"),
        "missed-boundary-drain": ("cmd == CUSTODY_EXPIRED && observed >= deadline",
                                  "cmd == CUSTODY_EXPIRED && observed > deadline"),
        "cancel-as-drain": ("WEXITSTATUS(result) == 0 ? 0 : fail(ECHILD)",
                            "WEXITSTATUS(result) <= 2 ? 0 : fail(ECHILD)"),
        "false-cancellation": ("cmd == 'C' && armed && !retired", "cmd == 'C' && armed && retired <= 0"),
        "late-exit-seal": ("cause == TIMED_OUT && ptg_lease_exit_wake(&r->lease)", "0"),
        "missing-exit": ("executed && !ptg_lease_exit_wake(&r->lease)", "executed"),
        "late-readback": ("(owner_grace || harvest_end < r->deadline) && now_ns() >= until",
                          "(owner_grace || harvest_end < r->deadline) && now >= until"),
        "late-owner": ("owner_grace && now >= owner_grace", "owner_grace && now > owner_grace"),
        "late-corroboration": ("harvest_end < r->deadline && now >= harvest_end",
                               "harvest_end < r->deadline && now > harvest_end"),
        "lost-reservation": ("(offset << 3) | (old & STUB_RESERVED) |", "(offset << 3) |"),
        "overwritten-seal": ("(first ? first : reason)", "(reason ? reason : first)"),
        "late-publication": ("(void)publish_stop(l, reason, observed + CLEANUP_NS);",
                             "(void)publish_stop(l, reason, UINT64_MAX);"),
        "stale-alarm": ("It is only a backstop. */\n    return before(end);",
                        "It is only a backstop. */\n    return 0;"),
        "skip-harvest": ("if (now >= end) break;\n            limit = wait_limit",
                         "if (now >= end) return fail(ETIMEDOUT);\n            limit = wait_limit"),
        "late-dispatch": ("if (!fence || before(wait_limit(l, end, NULL))) goto cancel;",
                          "if (!fence || before(end)) goto cancel;"),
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
    def sensitivity(r):
        pairs = [(task, arm) for task in ("true", "false") for arm in arms(system)]
        rng.shuffle(pairs)
        for block, (task, arm) in enumerate(pairs):
            first = bool((r + arms(system).index(arm) + (task == "true")) % 2)
            for probe in (first, not first):
                append("sensitivity", r, block, task, arm, probe)
    # Bracket the timed phase without interposing probes between ranked rounds.
    for r in range(8):
        sensitivity(r)
    for r in range(-2, 32):
        blocks = [(task, order) for task in ("true", "false") for order in treatment_order(system, rng)]
        rng.shuffle(blocks)
        for i, (task, order) in enumerate(blocks):
            for arm in order:
                append("warmup" if r < 0 else "primary", r, i, task, arm)
    for r in range(8, 16):
        sensitivity(r)
    return slots


def protocol(system):
    slots = schedule(system)
    files = ["kit.py", "behavior.py", "README.md", "model.py",
             system + "_replay.c", "test_kit.py", "test_model.py"]
    fingerprint = {name: hashlib.sha256(source(HERE / name).encode()).hexdigest() for name in files}
    return dict(version=5, system=system, context="headless-pipes", sources=fingerprint, replay_sha256=hashlib.sha256(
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
    exact(record, ("protocol", "architecture", "session", "revision", "identities", "resolution_ns", "origin"))
    need(record["architecture"] in ("x86_64", "aarch64"), "unqualified architecture")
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


def load_lines(path, maximum, *, offsets=None):
    with path.open("rb") as stream:
        for i in range(maximum + 1):
            line = stream.readline(16385)
            if not line:
                break
            need(i < maximum and line.endswith(b"\n") and len(line) <= 16384,
                 "extra, oversized or interrupted record")
            row = parse(line.decode("utf-8"))
            if offsets is not None:
                offsets.append(offsets[-1] + len(line))
            yield row


class AuditFiles:
    """Keep bounded prefixes. Only the first invalid record of each input is relevant."""

    def __init__(self):
        self.offsets = {}
        self.errors = {}

    def invalid(self, name, index, reason):
        if name not in self.errors or index + 1 < self.errors[name]["line"]:
            self.errors[name] = dict(line=index + 1, byte_offset=self.offsets[name][index], reason=reason)

    def read(self, name, path, limit):
        self.offsets[name] = [0]
        records = []
        try:
            for row in load_lines(path, limit, offsets=self.offsets[name]):
                records.append(row)
        except (ValueError, RecursionError):
            self.invalid(name, len(records), "invalid-record")
        except OSError:
            self.invalid(name, len(records), "read-error")
        return records


def quantile(data, num, den=100):
    # Integer nearest rank, including the interval endpoints.
    return sorted(data)[(num * len(data) - 1) // den]


def twice_median(data):
    ordered = sorted(data)
    return ordered[(len(data) - 1) // 2] + ordered[len(data) // 2]


def contrasts(system):
    pairs = [("manual", "auto")]
    if system == "linux":
        pairs += [("manual", "gnu"), ("auto", "gnu"), ("manual", "direct"),
                  ("auto", "direct"), ("gnu", "direct")]
    return [(task, a, b) for task in ("true", "false") for a, b in pairs]


def round_draws():
    """Draw the same adjacent round pairs for every cell and endpoint."""
    rng = random.Random(SEED + 1)
    for _ in range(DRAWS):
        selected = []
        for _ in range(16):
            i = rng.randrange(32)
            selected.extend((i, (i + 1) % 32))
        yield tuple(selected)


def differences(system, cells, *, draws=None, family_endpoints=1):
    pairs = contrasts(system)
    boot = {p: [] for p in pairs}
    for selected in (round_draws() if draws is None else draws):
        need(len(selected) == 32 and all(integer(i, 31) for i in selected)
             and all(b == (a + 1) % 32 for a, b in zip(selected[::2], selected[1::2])),
             "invalid circular round pairs")
        q = {key: quantile([x for i in selected for x in blocks[i]], 95)
             for key, blocks in cells.items()}
        for task, a, b in pairs:
            boot[task, a, b].append(q[task, a] - q[task, b])
    result = []
    for task, a, b in pairs:
        delta = [quantile([v for block in cells[task, arm] for v in block], 95) for arm in (a, b)]
        dist = sorted(boot[task, a, b])
        need(len(dist) == DRAWS, "incomplete paired bootstrap")

        def interval(k):
            return [dist[ceil(DRAWS / (40 * k)) - 1], dist[DRAWS - 1 - DRAWS // (40 * k)]]
        result.append(dict(task=task, left=a, right=b, difference_ns=delta[0] - delta[1],
                           paired_95_ns=interval(1), simultaneous_ns=interval(len(pairs) * family_endpoints)))
    return result

# Streams are separate so a subject's own "success" cannot supply the independent receipt.
RUN = ("binding", "epoch", "slot", "treatment", "executable", "payload", "argv_sha256",
       "guard_auto_alias", "root_generation", "start", "launch", "wait", "end", "status", "out", "err", "result")
PROOF = ("binding", "epoch", "armed", "cutoff", "complete", "slot", "treatment", "begin", "finish",
         "deadline", "admitted", "clock", "snapshot", "remaining", "at_snapshot", "members", "terminal",
         "forced", "empty", "observer", "probe_complete", "lost_events", "roster_sha256", "outer_members", "exit_order", "retired_before_root", "result")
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


def inventory(required, members, exits):
    return (type(members) is dict and type(exits) is list and required <= members.keys()
            and members.keys() - required == {f"extra-{i + 1}" for i in range(len(members) - len(required))}
            and all(map(sha, members.values())) and all(map(sha, exits))
            and len(set(members.values())) == len(members) == len(exits)
            and set(members.values()) == set(exits))


def possible_exit_order(system, arm, ledger, exits):
    """Necessary terminal edges for the frozen, naturally exited true/false workloads."""
    if arm in ("direct", "gnu"):
        return True  # The root-last check covers both.
    index = {token: i for i, token in enumerate(exits)}
    pos = {role: index[token] for role, token in ledger.items()}
    if system == "linux":
        # The natural stop needs a terminal payload before cutoff transfer.
        # The boundary's timer receipt and reaper retirement can race.
        return (pos["payload"] < pos["reaper"] < pos["watchdog"] < pos["intake"]
                and pos["payload"] < pos["boundary"] < pos["intake"])
    # Each count child waits for its witness. The separate signal siblings
    # need no mutual order. GO requires both and the successful stub count.
    signals = [pos["signal-sender"], pos["signal-target"]]
    # The verifier can create its witness only with all eight charges held
    # and the payload charge gone. The eight exits need no mutual order.
    held = [pos[f"primary-{i}"] for i in range(8)] + [pos["payload"]]
    backup = [pos[f"backup-{i}"] for i in range(9)]
    return (pos["directory"] < pos["initial-witness"] < pos["initial-count"] < min(signals)
            and max(signals) < pos["stub-witness"] < pos["stub-count"] < min(held)
            and max(held) < pos["verifier-witness"] < pos["primary-8"] < pos["custodian"]
            and pos["custodian"] < min(backup) and max(backup) < pos["final-witness"] < pos["final-count"])


def identify(system, arm, run, proof, tokens):
    # The always-on boundary ledger establishes relative exit order. A delayed
    # wait, a snapshot and even a complete yet unordered census cannot do this.
    required, root = roles(system, arm), root_role(arm)
    ledger, exits = proof["outer_members"], proof["exit_order"]
    if proof["complete"] is not True:
        return "missing-census"
    if not inventory(required, ledger, exits) or tokens.intersection(exits):
        return "outer-identity"
    tokens.update(exits)
    if run["root_generation"] != ledger[root]:
        return "wrong-generation"
    if exits[-1] != ledger[root]:
        return "late-retirement"
    # Exit and wait custody are different obligations. A terminal process
    # can still be a zombie at root exit and disappear before the snapshot.
    done = proof["retired_before_root"]
    if not (type(done) is list and all(map(sha, done)) and len(done) == len(exits) - 1
            and set(done) == set(exits[:-1])):
        return "retirement-gap"
    # Do not assume a normal stop on failed, timed-out or interrupted trials.
    if (run["result"] == proof["result"] == "ok" and integer(run["status"], 1)
            and not possible_exit_order(system, arm, ledger, exits)):
        return "impossible-exit-order"
    admitted, retired = proof["members"], proof["terminal"]
    if not proof["observer"]:
        probe = (proof["probe_complete"], proof["lost_events"], proof["roster_sha256"])
        return None if admitted == {} and retired == [] and all(x is None for x in probe) else "observer-contamination"
    if not inventory(required, admitted, retired):
        return "identity-gap"
    if run["root_generation"] != admitted[root]:
        return "wrong-generation"
    if (proof["probe_complete"] is not True or not integer(proof["lost_events"], 0)
            or proof["roster_sha256"] != digest(sorted(exits))):
        return "probe-coverage"
    if admitted != ledger:
        return "identity-gap"
    return None


def align(slot, row, keys, binding, session):
    exact(row, keys)
    need(row["epoch"] == session and row["binding"] == binding and integer(row["slot"]) and row["slot"] == slot["slot"]
         and row["treatment"] == digest(slot), "wrong session, order or treatment")
    need(row["result"] in OUTCOMES, "undeclared outcome")


def check_binary(slot, run, header):
    arm, task = slot["arm"], slot["task"]
    ids = header["identities"]
    binary = {"direct": task, "gnu": "gnu"}.get(arm, "guard")
    incomplete = run["result"] != "ok"
    for key, expected in (("executable", ids[binary]), ("payload", ids[task])):
        need(run[key] == expected or (incomplete and run[key] is None), "binary mismatch")
    return binary


def adjudicate(system, slot, run, proof, header, tokens):
    arm, task = slot["arm"], slot["task"]
    binary = check_binary(slot, run, header)
    incomplete = run["result"] != "ok"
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
    if proof["at_snapshot"] != "empty" or not integer(proof["remaining"]) or proof["remaining"]:
        problems.append("survivor" if proof["at_snapshot"] == "live" else "unconfirmed")
    if proof["observer"] is not slot["probe"]:
        problems.append("wrong-observer")
    error = identify(system, arm, run, proof, tokens)
    if error:
        problems.append(error)
    if not (proof["admitted"] is True and proof["deadline"] is True):
        problems.append("infrastructure")
    return problems


def stream_clock_ok(row, trial, *, partial=False):
    keys = ("start", "launch", "wait", "end") if trial else ("armed", "snapshot", "begin", "finish")
    known = [row[k] for k in keys if row[k] is not None]
    if not partial and row["result"] == "ok" and (len(known) != len(keys) or (not trial and row["cutoff"] is None)):
        return False
    if not all(map(integer, known)) or known != sorted(known):
        return False
    if trial:
        return row["launch"] is None or row["wait"] is None or row["launch"] < row["wait"]
    return row["cutoff"] is None or integer(row["cutoff"])


def paired_times(run, proof):
    return [proof["armed"], run["start"], run["launch"], run["wait"],
            proof["snapshot"], run["end"], proof["begin"], proof["finish"]]


def measure(slot, run, proof, header, problems):
    failed = run["result"] != "ok" or proof["result"] != "ok"
    start, launch, wait, end = (run[key] for key in ("start", "launch", "wait", "end"))
    snap, begin, finish = (proof[key] for key in ("snapshot", "begin", "finish"))
    armed, cutoff = proof["armed"], proof["cutoff"]
    clocks = paired_times(run, proof)
    known = [t for t in clocks if t is not None]
    ordered = ((cutoff is None or integer(cutoff)) and all(map(integer, known)) and known == sorted(known)
               and (launch is None or wait is None or launch < wait))
    # Absent readings can describe an interruption. Contradictory readings
    # cannot establish a usable prefix, whatever status the adapter reports.
    need(ordered and (failed or (clocks == known and cutoff is not None)), "clock/order mismatch")
    # Retain partial failures and check every interval whose endpoints survived.
    if ((proof["clock"] != "monotonic_ns" and (not failed or proof["clock"] is not None))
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


def diagnostic(row, trial):
    """Include only typed readings, never raw output, identifiers or exception text."""
    data = {"result": row["result"]}  # Already checked against OUTCOMES by align.
    if trial:
        numbers = ("start", "launch", "wait", "end")
        intervals = (("elapsed_ns", "launch", "wait"), ("capture_ns", "start", "end"))
        if type(row["status"]) is int and -255 <= row["status"] <= 255:
            data["status"] = row["status"]
    else:
        numbers = ("armed", "cutoff", "snapshot", "begin", "finish", "remaining", "lost_events")
        intervals = (("drain_ns", "begin", "finish"),)
        for key in ("complete", "deadline", "admitted", "forced", "empty", "observer", "probe_complete"):
            if type(row[key]) is bool:
                data[key] = row[key]
        if row["at_snapshot"] in ("empty", "live", "unknown"):
            data["at_snapshot"] = row["at_snapshot"]
        if row["clock"] == "monotonic_ns":
            data["clock"] = row["clock"]
    data.update((key, row[key]) for key in numbers if integer(row[key]))
    for key, start, end in intervals:
        if start in data and end in data and data[start] <= data[end]:
            data[key] = data[end] - data[start]
    return data


def audit(plan, header, launches, receipts, *, files=None):
    need(plan.get("system") in OS and digest(plan) == digest(protocol(plan["system"])),
         "expected the complete frozen study")
    binding = manifest(plan, header)
    slots = plan["slots"]
    diagnostics = {}

    def prefix(name, records, fields):
        trial = name == "launches"
        need(len(records) <= len(slots), "extra observations")
        for slot, record in zip(slots, records):
            try:
                align(slot, record, fields, binding, header["session"])
            except ValueError:
                if files is None:
                    raise
                files.invalid(name, slot["slot"], "invalid-binding-or-schema")
                return records[:slot["slot"]]
            # An unmatched suffix still has a local clock and, for a
            # launch, executable bindings. Check it even if its peer ends.
            reason = None
            if trial:
                try:
                    check_binary(slot, record, header)
                except ValueError:
                    reason = "invalid-binary"
            if not reason and not stream_clock_ok(record, trial):
                reason = "invalid-launch-clocks" if trial else "invalid-outer-clocks"
            if reason:
                need(files is not None, "binary mismatch" if reason == "invalid-binary" else "clock/order mismatch")
                index = slot["slot"]
                files.invalid(name, index, reason)
                diagnostics.setdefault(index, {})["trial" if trial else "outer"] = diagnostic(record, trial)
                return records[:index]
        return records

    raw_launches, raw_receipts = launches, receipts
    launches = prefix("launches", launches, RUN)
    receipts = prefix("receipts", receipts, PROOF)
    # A mismatched binary or a missing reading may invalidate just
    # one row. Check whether its surviving times also contradict the
    # other stream. Never use a row that failed schema or binding.
    edge = min(len(launches), len(receipts))
    if edge in diagnostics and len(launches) != len(receipts):
        run, proof = raw_launches[edge], raw_receipts[edge]
        if stream_clock_ok(run, True, partial=True) and stream_clock_ok(proof, False, partial=True):
            known = [t for t in paired_times(run, proof) if t is not None]
            if known != sorted(known):
                for name in ("launches", "receipts"):
                    files.invalid(name, edge, "invalid-pair-clocks")
                launches, receipts = launches[:edge], receipts[:edge]
                diagnostics = {edge: dict(trial=diagnostic(run, True), outer=diagnostic(proof, False))}
    reasons, primary, sensitivity = Counter(), defaultdict(lambda: [[] for _ in range(32)]), defaultdict(dict)
    bad, previous, gap, tokens = {}, 0, False, set()
    first = receipts[0]["armed"] if receipts else None
    ordered_timings = []
    for slot, run, proof in zip(slots, launches, receipts):
        i = slot["slot"]
        problems = adjudicate(plan["system"], slot, run, proof, header, tokens)
        try:
            timing = measure(slot, run, proof, header, problems)
        except ValueError:
            if files is None:
                raise
            # Each stream is locally ordered. Only their combination failed.
            for name in ("launches", "receipts"):
                files.invalid(name, i, "invalid-pair-clocks")
            launches, receipts = launches[:i], receipts[:i]
            diagnostics[i] = dict(trial=diagnostic(run, True), outer=diagnostic(proof, False))
            diagnostics = {k: v for k, v in diagnostics.items() if k <= i}
            break
        # Never restart the campaign clock or forget a known finish after failure.
        if gap:
            problems.append("chronology-gap")
        observed = [v for source, keys in ((proof, ("armed", "snapshot", "begin", "finish")),
                                           (run, ("start", "launch", "wait", "end")))
                    for v in (source[k] for k in keys) if integer(v)]
        if observed and min(observed) < previous:
            problems.append("overlap")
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
            bad[i] = problems
            diagnostics[i] = dict(trial=diagnostic(run, True), outer=diagnostic(proof, False))
            reasons.update(problems)
            continue
        # Include every accepted pair, even if a later failure vetoes ranking.
        # Use the actual prior finish, never the chronology high-water mark.
        timing["idle"] = proof["armed"] - receipts[i - 1]["finish"] if i else None
        timing["dispatch"] = run["launch"] - proof["armed"]
        labels = {k: slot[k] for k in ("phase", "round", "block", "task", "arm", "probe")}
        ordered_timings.append(dict(labels, **timing))
        reasons["ok"] += 1
        key = (slot["task"], slot["arm"])
        if slot["phase"] == "primary":
            primary[key][slot["round"]].append(timing)
        if slot["phase"] == "sensitivity":
            sensitivity[key][slot["round"], slot["probe"]] = timing
    n = len(slots)
    matched = min(len(launches), len(receipts))
    report = dict(scope=plan["scope"], source=header["origin"], binding=binding,
                  system=plan["system"], architecture=header["architecture"], context=plan["context"],
                  revision=header["revision"], protocol=header["protocol"],
                  planned=n, launches=len(launches), receipts=len(receipts), matched_prefix=matched,
                  unpaired=list(range(matched, max(len(launches), len(receipts)))),
                  unrecorded=n - max(len(launches), len(receipts)), rejected=bad,
                  counts=dict(reasons), ordered_timings_ns=ordered_timings, eligible=False)
    report["unpaired_results"] = {
        key: [row["result"] for row in seq[matched:]]
        for key, seq in (("trial", launches), ("outer", receipts))}
    for key, rows in (("trial", launches), ("outer", receipts)):
        for i in report["unpaired"]:
            if i < len(rows):
                diagnostics.setdefault(i, {})[key] = diagnostic(rows[i], key == "trial")
    if diagnostics:
        report["diagnostics"] = diagnostics
    if files is not None and files.errors:
        report["invalid_input"] = files.errors
        return report
    if bad or matched != n:
        return report
    pooled, by_order = {}, {"on_first": {}, "off_first": {}}
    strata = {window + "_" + order: {} for window in ("early", "late") for order in by_order}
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
            # Each eight-round window contains four pairs of each order.
            for period, sample in (("early", subset[:4]), ("late", subset[4:])):
                strata[period + "_" + group][key] = twice_median(sample) / 2
    gaps = {k: by_order["on_first"][k] - by_order["off_first"][k] for k in pooled}
    report["probe_minus_off_median_ns"] = pooled
    report["probe_order_median_ns"] = by_order
    report["probe_order_gap_ns"] = gaps
    report["probe_strata_ns"] = strata

    def excessive(estimates):
        for task in ("true", "false"):
            values = [v for k, v in estimates.items() if k.startswith(task + "/")]
            if max(max(map(abs, values)), max(values) - min(values)) > plan["probe_limit_ns"]:
                return True
        return False

    # A single long disturbance can disappear from all medians. These
    # paired diagnostics do not estimate a population p95 or isolate the
    # cost of the always-on independent boundary ledger.
    report["probe_windows_ns"] = {
        k: dict(early_median=twice_median(ds[:8]) / 2, late_median=twice_median(ds[8:]) / 2,
                max_abs=max(map(abs, ds)), exceedances=sum(abs(d) > plan["probe_limit_ns"] for d in ds))
        for k, ds in report["probe_differences_ns"].items()}
    for window in report["probe_windows_ns"].values():
        window["early_minus_late"] = window["early_median"] - window["late_median"]
    if excessive(pooled):
        report["stop"] = "observer sensitivity"
        return report
    if (any(excessive(v) for v in by_order.values())
            or max(map(abs, gaps.values())) > plan["order_gap_limit_ns"]):
        report["stop"] = "probe order sensitivity"
        return report
    windows = report["probe_windows_ns"]
    if any(v["exceedances"] for v in windows.values()):
        report["stop"] = "probe excursion"
        return report
    if (any(abs(v["early_median"] - v["late_median"]) > plan["probe_limit_ns"] for v in windows.values())
            or any(excessive({k: v[period] for k, v in windows.items()})
                   for period in ("early_median", "late_median"))):
        report["stop"] = "probe window sensitivity"
        return report
    for key in pooled:
        col = [v[key] for v in strata.values()]
        if max(col) - min(col) > plan["order_gap_limit_ns"]:
            report["stop"] = "probe interaction"
            return report
    if any(excessive(v) for v in strata.values()):
        report["stop"] = "probe interaction"
        return report
    if header["origin"] == "fixture":
        report["stop"] = "synthetic"
        return report
    report["eligible"] = True
    report["sample"] = {}
    report["all_arms"] = {}
    for task in ("true", "false"):
        stats = []
        for arm in arms(plan["system"]):
            blocks = primary[task, arm]
            need(all(len(block) == 4 for block in blocks), "missing primary cell")
            linked = [timing for block in blocks for timing in block]
            data = [timing["elapsed"] for timing in linked]
            row = dict(arm=arm, n=len(data), median_ns=twice_median(data) / 2, p95_ns=quantile(data, 95))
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
        all_rows = stats + ([report["control"][task]] if "control" in report else [])
        report["all_arms"][task] = [
            dict(arm=row["arm"], p95_ns=row["p95_ns"], n=row["n"], floor=row["arm"] == "direct",
                 place=1 + sum(r["p95_ns"] < row["p95_ns"] for r in all_rows))
            for row in sorted(all_rows, key=lambda r: r["p95_ns"])]

    # A common draw selects the same physical slots for all three endpoints.
    # Compute outside per slot. Subtracting two p95s need not give its p95.
    draws = tuple(round_draws())

    def compare(metric, family_endpoints):
        cells = {key: [[row[metric] for row in block] for block in blocks]
                 for key, blocks in primary.items()}
        return differences(plan["system"], cells, draws=draws, family_endpoints=family_endpoints)

    report["contrasts"] = compare("elapsed", 1)
    descriptive = ("capture", "outside")
    report["descriptive_contrasts"] = {key: compare(key, len(descriptive)) for key in descriptive}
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
        files = AuditFiles()
        headers = files.read("header", args.header, 1)
        try:
            need(len(headers) == 1, "missing manifest")
            manifest(study, headers[0])
        except ValueError:
            files.invalid("header", 0, "invalid-manifest")
            print(encoded(dict(eligible=False, invalid_input=files.errors)))
            return 1
        records = [files.read(name, getattr(args, name), len(study["slots"]))
                   for name in ("launches", "receipts")]
        report = audit(study, headers[0], *records, files=files)
        print(encoded(report))
        if files.errors:
            return 1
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
