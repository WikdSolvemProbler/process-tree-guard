#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Finite challenge model. Enumerate witnesses and counterexamples, never native results."""

from collections import Counter, deque
from itertools import permutations, product
import json
from typing import NamedTuple

# Scope starts after a trusted launch. One original just exited with code 23.
# One other creator can reserve one birth. A seal blocks fresh reservations,
# not the publication of an already reserved child. A successful stop can
# precede actual exit. Old generations below model delayed or misbound
# receipts, never PID reuse while an original is still held and unreaped.
ORIGINAL = (17, 3)
PEER = (29, 2)
CUTOFF = 9  # abstract ticks, unrelated to the native timing constants
SYSTEMS = ("linux", "darwin")


class Observation(NamedTuple):
    scope: int
    sealed: bool
    outstanding: int
    counted: int
    listed: tuple
    terminal: tuple


class State(NamedTuple):
    sealed: bool = False
    child: str = "absent"
    stop: str = "none"
    wait: tuple = ()
    sample: Observation | None = None


def transitions(s):
    """Each actor advances once per phase. The sample is immutable after capture."""
    if not s.sealed:
        yield "seal", s._replace(sealed=True)
        if s.child == "absent":
            yield "reserve", s._replace(child="pending")
    if s.child == "pending":
        yield "publish", s._replace(child="live")
    if s.child == "live":
        yield "peer-exit", s._replace(child="retired")
    if not s.wait:
        yield "wait-original", s._replace(wait=(ORIGINAL, 23))
        yield "stale-wait", s._replace(wait=((17, 2), 0))
    if s.stop == "none":
        yield "mandatory-stop-failed", s._replace(stop="failed")
        yield "ordinary-stop", s._replace(stop="ordinary")
        yield "backup-intervened", s._replace(stop="backup")
    if s.stop == "failed":
        yield "later-stop", s._replace(stop="after-error")
    if s.sample is not None or s.stop in ("none", "failed"):
        return
    # Test a premature sample too. Such a receipt can look empty, yet lack
    # either a closed gate or a completed barrier for in-flight births.
    listed = (PEER,) if s.child in ("live", "retired") else ()
    terminal = listed if s.child == "retired" else ()
    obs = Observation(2, s.sealed, int(s.child == "pending"), len(listed), listed, terminal)
    yield "observe", s._replace(sample=obs)
    if s.child == "live":
        # An independent count can disagree with a truncated identity list.
        yield "omit-member", s._replace(sample=obs._replace(listed=()))
        yield "stale-exit", s._replace(sample=obs._replace(terminal=((29, 1),)))
        yield "old-scope-empty", s._replace(sample=obs._replace(scope=1, counted=0, listed=()))


def checks(system, obs, waited, route, now):
    """The barrier abstracts terminal creators or a retained-charge witness.
    The auditor sees receipt data only. It never reads live kernel state.
    """
    linux = system == "linux"
    return {
        "original_wait": waited == ORIGINAL,
        "same_leaf" if linux else "same_claim": obs.scope == 2,
        "sealed_at_sample": obs.sealed,
        "creator_barrier" if linux else "charged_birth": obs.outstanding == 0,
        "member_inventory": obs.counted == len(obs.listed),
        "terminal_count": len(obs.listed) == len(obs.terminal),
        "generation_match": all(a == b for a, b in zip(obs.listed, obs.terminal)),
        "no_permanent_failure": route != "after-error",
        "ordinary_custody": route != "backup",
        "within_cutoff": now < CUTOFF,
    }


def violations(history, reported_status, now):
    """Independent history oracle. No observer samples or check flags are inputs."""
    hazards = []
    if "reserve" in history and "publish" not in history:
        hazards.append("pending-birth")
    if "publish" in history and "peer-exit" not in history:
        hazards.append("live-peer")
    if reported_status != 23:
        hazards.append("wrong-exit")
    if "mandatory-stop-failed" in history:
        hazards.append("permanent-failure-overridden")
    if "backup-intervened" in history:
        hazards.append("recovery-credited-as-success")
    if now >= CUTOFF:
        hazards.append("late-result")
    return hazards


def receipts(system):
    """Explore reachable states, merging equivalent histories. Keep a shortest
    unsafe acceptance for each single deletion. The graph includes intentionally
    broken observation schedules, not a claim that either kernel emits them.
    """
    if system not in SYSTEMS:
        raise ValueError("unknown system")
    pending = deque([(State(), ())])
    visited = set()
    witnesses = {}
    decisions = Counter()
    unsafe = pending_decisions = 0
    gates = set()
    while pending:
        state, history = pending.popleft()
        if state in visited:
            continue
        visited.add(state)
        if state.sealed and state.wait and state.sample:
            # Both prompt commitment and a descheduling through the cutoff.
            for now in (len(history), CUTOFF):
                pending_decisions += int(state.child == "pending")
                verdicts = checks(system, state.sample, state.wait[0], state.stop, now)
                gates.update(verdicts)
                hazards = violations(history, state.wait[1], now)
                if all(verdicts.values()):
                    if hazards:
                        unsafe += 1
                    decisions["accepted"] += 1
                else:
                    decisions["rejected"] += 1
                if not hazards:
                    continue
                for omitted in verdicts:
                    if all(ok for gate, ok in verdicts.items() if gate != omitted):
                        witnesses.setdefault(omitted, dict(events=history, commit_tick=now,
                                                           status=state.wait[1], hazards=hazards))
            # A pending creator can still publish. Keep its later states, too.
            if state.child != "pending":
                continue
        for event, successor in transitions(state):
            pending.append((successor, history + (event,)))
    if unsafe:
        raise ValueError(("unsafe acceptances", unsafe))
    if not decisions["accepted"] or gates != witnesses.keys():
        raise ValueError(("incomplete deletion challenge", sorted(gates - witnesses.keys())))
    return {"states": len(visited), "decisions": dict(decisions), "unsafe_acceptances": unsafe,
            "pending_decisions": pending_decisions,
            "one_gate_mutants": sorted(witnesses), "counterexamples": witnesses}


def failure_sets(system):
    """Find minimal cuts in an idealized post-release custody graph."""
    # No root signaling on Darwin. Each drain requires a holder and its nonroot sweeper.
    paths = {"linux": ({"intake"}, {"watchdog"}, {"reaper"}),
             "darwin": ({"custodian", "primary_verifier"}, {"supervisor", "backup_verifier"})}[system]
    actors = sorted(set.union(*paths))
    lost = []
    counts = Counter()
    for bits in product((False, True), repeat=len(actors)):
        down = frozenset(a for a, bit in zip(actors, bits) if bit)
        if all(down.intersection(path) for path in paths):
            lost.append(down)
        for kernel, identity in product(("progress", "no-progress"), ("bound", "unprovable")):
            if kernel != "progress":
                reason = "kernel-progress-required"
            elif identity != "bound":
                reason = "identity-required"
            elif down in lost:
                reason = "no-complete-stop-path"
            else:
                reason = "stop-path-exists-only"
            counts[reason] += 1
    return {"minimal_cuts": sorted(sorted(a) for a in lost if not any(b < a for b in lost)),
            "conditions": dict(counts)}


def interleavings(system):
    """Enumerate relative order of an admitted birth, stop, terminal proof and late work."""
    # Keep a creation already in flight distinct from subsequent exec permission.
    actors = (("reserve", "birth", "creator_done"), ("seal", "stop", "retire"), ("snapshot",))
    steps = tuple(s for actor in actors for s in actor)
    counts = Counter()
    examples = {}
    for order in permutations(steps):
        t = {s: i for i, s in enumerate(order)}
        if any(t[a] > t[b] for actor in actors for a, b in zip(actor, actor[1:])):
            continue
        if t["seal"] < t["reserve"]:
            result = "gate-closed"
        elif t["retire"] < t["creator_done"]:
            result = "no-creator-barrier"
        elif t["stop"] < t["birth"]:
            result = "post-creator-stop-required" if system == "linux" else "resample-charge-required"
        elif t["snapshot"] < t["birth"]:
            result = "early-snapshot-insufficient"
        else:
            result = "check-terminal-evidence"
        counts[result] += 1
        examples.setdefault(result, order)
    return {"schedules": dict(counts), "example_order": examples}


def explore():
    return {s: {"receipt_oracle": receipts(s), "faults": failure_sets(s),
                "orders": interleavings(s)} for s in SYSTEMS}


if __name__ == "__main__":
    print(json.dumps(explore(), sort_keys=True, indent=2))
