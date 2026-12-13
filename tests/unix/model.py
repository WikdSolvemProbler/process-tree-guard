#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Finite challenge model. Enumerate witnesses and counterexamples, never native results."""

from collections import Counter, deque
from itertools import permutations, product
import json
from typing import NamedTuple

# Scope starts after a trusted launch. One original just exited with a known status.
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


class Wait(NamedTuple):
    generation: tuple
    native: int
    decoded: int


class State(NamedTuple):
    original_status: int = 23
    sealed: bool = False
    child: str = "absent"
    stop: str = "none"
    wait: Wait | None = None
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
        # A genuine wait and an accurate projection are independent.
        # A stale generation can coincidentally have the correct status.
        for decoded in (0, 23):
            yield "wait-original", s._replace(wait=Wait(ORIGINAL, s.original_status, decoded))
            for native in (0, 23):
                yield "stale-wait", s._replace(wait=Wait((17, 2), native, decoded))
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
        "original_wait": waited.generation == ORIGINAL,
        "status_projection": waited.native == waited.decoded,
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


def violations(history, original_status, reported_status, now):
    """Independent history oracle. No observer samples or check flags are inputs."""
    hazards = []
    if "reserve" in history and "publish" not in history:
        hazards.append("pending-birth")
    if "publish" in history and "peer-exit" not in history:
        hazards.append("live-peer")
    if "stale-wait" in history:
        hazards.append("wrong-generation")
    if reported_status != original_status:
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
    pending = deque((State(original_status=code), ()) for code in (0, 23))
    visited = set()
    witnesses = {}
    decisions = Counter()
    waits = {}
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
                verdicts = checks(system, state.sample, state.wait, state.stop, now)
                gates.update(verdicts)
                hazards = violations(history, state.original_status, state.wait.decoded, now)
                key = (state.original_status, state.wait.generation == ORIGINAL,
                       state.wait.native, state.wait.decoded)
                waits.setdefault(key, Counter())[bool(all(verdicts.values()))] += 1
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
                                                           original=state.original_status, native=state.wait.native,
                                                           status=state.wait.decoded, hazards=hazards))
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
            "waits": [dict(original=o, current=g, native=n, decoded=d,
                           accepted=c[True], rejected=c[False])
                      for (o, g, n, d), c in sorted(waits.items())],
            "one_gate_mutants": sorted(witnesses), "counterexamples": witnesses}


def authority_paths(system):
    # No root signaling on Darwin. Each drain requires a holder and its nonroot sweeper.
    return {"linux": ({"intake"}, {"watchdog"}, {"reaper"}),
             "darwin": ({"custodian", "primary_verifier"}, {"supervisor", "backup_verifier"})}[system]


def failure_sets(system):
    """Find minimal cuts in an idealized post-release custody graph."""
    paths = authority_paths(system)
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



# A second, cyclic model covers count conservation. No new external
# admissions after the launch gate. An active workload may create more
# work until the kernel fence is effective. Pending reservations can
# publish after all visible creators exit (a deliberate overapproximation).
class Population(NamedTuple):
    live: int
    pending: int
    unreaped: int


def population_steps(p, capacity):
    live, pending, dead = p
    if live and sum(p) < capacity:
        yield "reserve", Population(live, pending + 1, dead)
    if pending:
        yield "publish", Population(live + 1, pending - 1, dead)
        yield "cancel", Population(live, pending - 1, dead)
    if live:
        yield "exit", Population(live - 1, pending, dead + 1)
    if dead:
        yield "reap", Population(live, pending, dead - 1)


def charge_probe(held, other, *, expected=8, lower_blocked=False, upper_blocked=False):
    # Eight expected charges during custody and zero at final release,
    # plus the verifier and its new fork. Unrelated EAGAIN can make
    # the lower probe fail but cannot make the upper probe succeed.
    proposed = held + other + 2
    return (lower_blocked or proposed > expected + 1) and not upper_blocked and proposed <= expected + 2


def populations(system, capacity=8):
    """Explore a finite quotient with cycles, merging interchangeable members.
    Test the necessary closure observations, conditional on their truth.
    Other obligations (original status, ownership, deadlines) remain separate.
    """
    if system not in SYSTEMS or type(capacity) is not int or not 2 <= capacity <= 8:
        raise ValueError("use a supported system and a capacity from 2 through 8")
    initial = Population(2, 0, 0)
    queue = deque([(initial, ())])
    visited = set()
    counts = Counter()
    examples = {}
    while queue:
        p, path = queue.popleft()
        # Check each incoming edge before merging equivalent populations.
        due = 2 + path.count("reserve") - path.count("cancel") - path.count("reap")
        if due != sum(p):
            raise ValueError(("obligation lost", path))
        if p in visited:
            continue
        visited.add(p)
        next_steps = list(population_steps(p, capacity))
        for action, successor in next_steps:
            if min(successor) < 0 or sum(successor) > capacity:
                raise ValueError("invalid population")
            counts["edges"] += 1
            queue.append((successor, path + (action,)))
        if p.pending >= 2:
            counts["overlapping"] += 1
        empty_view = p.live == 0
        if system == "linux":
            # Logical obligations only. No kernel API exposes this pending
            # count. Creator retirement, exclusion of ingress and kernel
            # serialization must together rule out a future entrant.
            certificate = empty_view and not p.unreaped and not p.pending
            blind = empty_view and not p.unreaped
        else:
            # At the custodian's positive fork witness all eight held
            # reservations must still be charged. Losing a held charge can
            # substitute a workload charge without changing the probe result.
            # The second probe is fresh after retiring the held bank.
            # Compare the same remaining workload in this projection.
            certificate = charge_probe(8, sum(p)) and charge_probe(0, sum(p), expected=0)
            visible = p.live + p.unreaped
            blind = charge_probe(8, visible) and charge_probe(0, visible, expected=0)
            if due and charge_probe(7, sum(p)):
                if charge_probe(0, sum(p), expected=0):
                    raise ValueError("final probe failed to distinguish substitution")
                examples.setdefault("substitution-at-first-probe-only", path)
        if certificate:
            counts["closed"] += 1
            if due or next_steps:
                raise ValueError(("false closure", path))
        if empty_view and due:
            counts["misleading-empty-views"] += 1
        if blind and p.pending >= 2:
            # A positive witness becomes unsafe if the kernel no longer
            # accounts for in-flight admissions. Keep the late publication.
            examples.setdefault("hidden-reservations", path + ("publish",))
    return {"capacity": capacity, "states": len(visited), "counts": dict(counts),
            "broken_assumptions": examples}


def cutoff_races(system):
    """Compare competing publications under the two actual selection rules.
    Two actors sample then publish. Both publication steps complete before the final check.
    A scheduled pause can move the final check across either cutoff.
    """
    if system not in SYSTEMS:
        raise ValueError("unknown system")
    counts = Counter()
    witnesses = {}
    for order in permutations(("sample-a", "publish-a", "sample-b", "publish-b")):
        pos = {name: i for i, name in enumerate(order)}
        if any(pos["sample-" + a] > pos["publish-" + a] for a in "ab"):
            continue
        counts["orders"] += 1
        # Logical ticks. A represents W or the supervisor, B represents R
        # or the custodian. Publication can lag the original observation.
        for deadline in (0, 1, 4):
            cap = {a: min(pos["sample-" + a], deadline) + 5 for a in "ab"}
            first = min("ab", key=lambda a: pos["publish-" + a])
            expected = cap[first] if system == "linux" else min(cap.values())
            shared = cached = deadline + 5
            selected = False
            for event in order:
                if not event.startswith("publish"):
                    continue
                if system == "darwin":
                    shared = min(shared, cap[event[-1]])
                elif not selected:
                    shared = cap[event[-1]]
                    selected = True
                if event == "publish-a":
                    cached = shared
            if shared != expected:
                raise ValueError("cutoff disagreement")
            for final in range(4, 11):
                counts["decisions"] += 1
                if final < shared:
                    counts["timely"] += 1
                if expected <= final < cached:
                    counts["cached-mutant-late-acceptance"] += 1
                    witnesses.setdefault("cached", dict(order=order, deadline=deadline,
                                                         cached=cached, final=final, shared=shared))
    return {"counts": dict(counts), "counterexamples": witnesses}


def pressure(system):
    """What if the authorities share a transient or permanent failure?
    Synthetic schedules, not controller simulations or native probabilities.
    Actor loss is permanent. The time each path first runs is independent.
    A retry has no power to turn a disqualified receipt into success.
    """
    paths = authority_paths(system)
    actors = sorted(set.union(*paths))
    counts = Counter()
    examples = {}
    for bits in product((False, True), repeat=len(actors)):
        lost = {a for a, down in zip(actors, bits) if down}
        for starts in product((0, 1, 4), repeat=len(paths)):
            # Four opportunities before expiry. 4 means suspended through expiry.
            ready = [s for s, path in zip(starts, paths) if path.isdisjoint(lost) and s < 4]
            for available in (0, 1, 2, 4):
                if not ready:
                    reason = "no-runnable-path"
                elif available == 4:
                    reason = "shared-failure-through-expiry"
                elif any(t >= available for t in ready):
                    reason = "first-attempt-possible"
                elif any(t + 1 >= available for t in ready):
                    reason = "one-retry-suffices"
                else:
                    reason = "one-retry-insufficient"
                counts[reason] += 1
                if len(ready) == 1 and lost:
                    examples.setdefault(reason, dict(lost=sorted(lost), starts=starts,
                                                      resource_available=available))
    return {"paths": [sorted(p) for p in paths], "conditions": dict(counts), "examples": examples}


class JointCase(NamedTuple):
    system: str
    birth: str
    retained: int = 0
    pending_transfers: int = 0
    creator_wait: bool = True
    prior: str = "ordinary"
    unavailable: tuple = ()
    ready: int = 1
    final: int = 6
    late_veto: bool = False
    helper_wait: bool = True


def joint_cases(system):
    # One remaining recovery opportunity. Actors may miss that window
    # without being permanently dead (in particular the Darwin supervisor).
    if system == "linux":
        bases = [JointCase(system, birth, creator_wait=wait)
                 for birth, wait in product(("early", "late"), (True, False))]
        backup = authority_paths(system)[0]  # intake after both controllers
    elif system == "darwin":
        bases = [JointCase(system, birth, held, pending)
                 for held in range(9) for pending in range(9 - held)
                 for birth in ("none", "precharged", "during")]
        backup = authority_paths(system)[1]  # supervisor and backup verifier
    else:
        raise ValueError("unknown system")
    missing = [tuple(a for a, down in zip(sorted(backup), bits) if down)
               for bits in product((False, True), repeat=len(backup))]
    waits = (True, False) if system == "darwin" else (True,)
    for base, prior, absent, ready, final, veto, waited in product(
            bases, ("ordinary", "failed", "veto"), missing, (1, 3, CUTOFF), (6, CUTOFF, CUTOFF + 1),
            (False, True), waits):
        yield base._replace(prior=prior, unavailable=absent, ready=ready, final=final,
                            late_veto=veto, helper_wait=waited)


def joint_trace(case, mutant=None):
    """One fixed event order, varying admissions, authority, pressure and delays.
    A successful pass retires and reaps its visible payload targets immediately.
    One Darwin standby parker stays privileged, outside the leased UID. Track
    it separately. All unrelated evidence is good. No external payload ingress.
    """
    linux = case.system == "linux"
    p = Population(0, 1, 0) if linux else Population(1, 0, 0)
    events = [] if linux else ["privileged-parker"]

    def step(action):
        nonlocal p
        p = dict(population_steps(p, 8))[action]
        events.append(action)

    def sweep(label, held):
        events.append(label)
        # One verifier charge. On rescue assume no extra backup holds.
        # A listed live target can fork between enumeration and its exit.
        if case.birth == "during" and p.live and held + 1 + sum(p) < 8:
            step("reserve")
        while p.live:
            step("exit")
            step("reap")

    if case.birth == "early":
        step("publish")
    if case.birth == "precharged":
        step("reserve")  # before any transfers, hidden until after the probes
    # Tick 1. A veto can coexist with an effective physical stop.
    first = case.prior != "failed" and case.ready <= 1
    if first:
        sweep("first-pass", case.retained)
    else:
        events.append("first-failed")
    if case.prior == "veto":
        events.append("prior-veto")

    # Tick 2. No post-adoption stop without exact original creator retirement.
    # Late transfers can restrict the next fork but cannot repair custody.
    if p.pending and case.birth != "precharged":
        step("publish")
    if linux:
        events.append("creator-wait" if case.creator_wait else "creator-unconfirmed")
        ordinary = case.creator_wait and case.birth == "early"
    else:
        events.append("full-bank" if case.retained == 8 else "broken-bank")
        if case.pending_transfers:
            events.append("late-transfers")
        ordinary = case.retained == 8

    # Tick 3. A rescue can reduce the actual population only.
    ordinary = ordinary and first and case.prior == "ordinary"
    if not ordinary:
        if case.unavailable or not case.creator_wait:
            events.append("recovery-unavailable")
        elif case.ready > 3:
            events.append("recovery-blocked")
        elif mutant == "reuse-stop" and first:
            events.append("reused-first-stop")
        else:
            sweep("rescue-pass", case.retained + case.pending_transfers)
            if p.pending and case.birth == "during":
                step("publish")

    # Tick 4. Snapshot the payload. A rescue cannot issue a positive receipt.
    def visible_charges():
        return p.live + p.unreaped + (0 if mutant == "hidden-charge" else p.pending)

    evidence = ordinary and (not p.live and not p.unreaped if linux else
                             charge_probe(case.retained, visible_charges()))
    events.append("sample")

    # Tick 5. A separate controller can report a fault after the snapshot.
    # The parked helper either exits and is exactly waited or remains stopped.
    veto = False
    if case.late_veto:
        events.append("late-veto")
        if mutant != "ignore-late-veto":
            veto = True
    if not linux:
        events.append("parker-reaped" if case.helper_wait else "parker-stalled")
        if mutant != "skip-privileged-wait" and not case.helper_wait:
            evidence = False
        # Fresh release probe after bank retirement. A root parker is
        # invisible even if both UID probes account for every payload charge.
        evidence = evidence and charge_probe(0, visible_charges(), expected=0)
    if p.pending:
        step("publish")
    events.append("commit-check")
    observed = 4 if mutant == "cached-clock" else case.final
    accepted = evidence and not veto and observed < CUTOFF

    # Count actual obligations from history even if absent from the sample.
    due = 1 + events.count("reserve") - events.count("reap")
    if due != sum(p):
        raise ValueError(("lost joint obligation", case, events))
    helper_due = events.count("privileged-parker") - events.count("parker-reaped")
    hazards = []
    if due:
        hazards.append("payload-survivor")
    if helper_due:
        hazards.append("unreaped-helper")
    if "late-veto" in events:
        hazards.append("late-veto")
    if case.final >= CUTOFF:
        hazards.append("late")
    if any(e in events for e in ("first-failed", "prior-veto", "rescue-pass",
                                  "broken-bank", "creator-unconfirmed")):
        hazards.append("disqualified")
    if accepted:
        outcome = "unsafe-acceptance" if hazards else "accepted"
    else:
        outcome = "refused-payload-survivor" if due else "refused-payload-empty"
    return dict(events=events, payload_remaining=due, privileged_helper_due=helper_due,
                outcome=outcome, hazards=hazards)


def joint_search(system):
    """Keep reproducible paired traces for physical and decision failures."""
    counts = Counter()
    witnesses = {}
    controls = ("reuse-stop",) if system == "linux" else ("hidden-charge", "skip-privileged-wait")
    helper_due = empty_with_helper_due = 0
    for case in joint_cases(system):
        trace = joint_trace(case)
        counts[trace["outcome"]] += 1
        if trace["privileged_helper_due"]:
            helper_due += 1
            empty_with_helper_due += not trace["payload_remaining"]
        if trace["outcome"] == "unsafe-acceptance":
            raise ValueError(("joint counterexample", case, trace))
        if (case.final > CUTOFF and case.unavailable and trace["payload_remaining"] and case.creator_wait
                and case.late_veto and (system == "linux" or not case.helper_wait)
                and (case.prior, case.ready) in (("failed", 3), ("veto", 1))):
            witnesses.setdefault("late-" + case.prior, dict(case=case._asdict(), baseline=trace))
        # Seek isolated counterexamples for the individual changes. The
        # unmodified checks above still run on every compound failure.
        if len(trace["hazards"]) != 1:
            continue
        for mutation in (*controls, "cached-clock", "ignore-late-veto"):
            if mutation in witnesses:
                continue
            broken = joint_trace(case, mutation)
            if (broken["payload_remaining"] > trace["payload_remaining"]
                    or broken["outcome"] == "unsafe-acceptance"):
                witnesses[mutation] = dict(case=case._asdict(), baseline=trace, mutant=broken)
    return dict(cases=sum(counts.values()), outcomes=dict(counts), witnesses=witnesses,
                privileged_helper_due=helper_due, payload_empty_helper_due=empty_with_helper_due)


def explore():
    return {s: {"receipt_oracle": receipts(s), "faults": failure_sets(s),
                "orders": interleavings(s), "population": populations(s),
                "publication": cutoff_races(s), "pressure": pressure(s),
                "joint": joint_search(s)} for s in SYSTEMS}


if __name__ == "__main__":
    print(json.dumps(explore(), sort_keys=True, indent=2))
