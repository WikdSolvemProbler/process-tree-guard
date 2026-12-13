#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Independent labelled-state expansion and clock controls. No native commands."""

from collections import deque
from itertools import product
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model


def named_graph(n):
    """Use distinct slots with arbitrary reuse instead of aggregate transitions."""
    initial = "LL" + "." * (n - 2)
    pending = deque([initial])
    seen = set()
    edges = {}
    while pending:
        state = pending.popleft()
        if state in seen:
            continue
        seen.add(state)
        key = model.Population(*(state.count(c) for c in "LPR"))
        possible = set()
        for index, old in enumerate(state):
            if old == "." and "L" not in state:
                continue
            for new in {".": "P", "P": "L.", "L": "R", "R": "."}[old]:
                nxt = state[:index] + new + state[index + 1:]
                pending.append(nxt)
                possible.add(model.Population(*(nxt.count(c) for c in "LPR")))
        # Members in a given class must agree on the whole successor set.
        if edges.setdefault(key, possible) != possible:
            raise AssertionError(("unsafe merge", state, key))
    return len(seen), edges


class ReceiptTests(unittest.TestCase):
    def test_reachable_status_cases(self):
        for system in model.SYSTEMS:
            result = model.receipts(system)
            waits = result["waits"]
            self.assertEqual(len(waits), 12)
            expected = {(o, g, n, d) for o, g, n, d in product((0, 23), (False, True), (0, 23), (0, 23))
                        if not g or n == o}
            for row in waits:
                key = tuple(row[k] for k in ("original", "current", "native", "decoded"))
                expected.remove(key)
                original, current, _, decoded = key
                self.assertEqual(row["accepted"] > 0, current and decoded == original)
                self.assertGreater(row["rejected"], 0)
            self.assertFalse(expected)
            for name in ("accepted", "rejected"):
                self.assertEqual(sum(row[name] for row in waits), result["decisions"][name])

    def test_wrong_exit_is_independent_of_wrong_generation(self):
        obs = model.Observation(2, True, 0, 0, (), ())
        for identity, raw, decoded in product((model.ORIGINAL, (17, 2)), (0, 23), (0, 23)):
            for system in model.SYSTEMS:
                wait = model.Wait(identity, raw, decoded)
                verdict = model.checks(system, obs, wait, "ordinary", 1)
                self.assertEqual(verdict["original_wait"], identity == model.ORIGINAL)
                self.assertEqual(verdict["status_projection"], raw == decoded)
                self.assertEqual(all(verdict.values()), identity == model.ORIGINAL and raw == decoded)
        for original, decoded, stale in product((0, 23), (0, 23), (False, True)):
            event = "stale-wait" if stale else "wait-original"
            expected = ["wrong-generation"] if stale else []
            if original != decoded:
                expected.append("wrong-exit")
            self.assertEqual(model.violations((event,), original, decoded, 1), expected)


class PopulationTests(unittest.TestCase):
    def test_all_labelled_transitions(self):
        for n in range(2, 9):
            labelled, edges = named_graph(n)
            self.assertGreater(labelled, len(edges))
            for original, targets in edges.items():
                self.assertEqual(targets, {p for _, p in model.population_steps(original, n)})
            for system in model.SYSTEMS:
                result = model.populations(system, n)
                self.assertEqual(result["states"], len(edges))
                self.assertEqual(result["counts"]["edges"], sum(map(len, edges.values())))
                self.assertEqual(result["counts"]["closed"], 1)
                self.assertEqual(edges[model.Population(0, 0, 0)], set())

    def test_two_unseen_births_then_publication(self):
        for system in model.SYSTEMS:
            result = model.populations(system)
            self.assertGreater(result["counts"]["overlapping"], 0)
            actions = result["broken_assumptions"]["hidden-reservations"]
            state = model.Population(2, 0, 0)
            for action in actions[:-1]:
                state = dict(model.population_steps(state, 8))[action]
            self.assertEqual(state.live, 0)
            self.assertEqual(state.unreaped, 0)
            self.assertGreaterEqual(state.pending, 2)
            self.assertEqual(dict(model.population_steps(state, 8))[actions[-1]].live, 1)

    def test_charge_substitution_and_failure(self):
        # A blocked low probe can never substitute for a successful higher one.
        for lower, upper in product((False, True), repeat=2):
            for extra in range(9):
                observed = model.charge_probe(8, extra, lower_blocked=lower, upper_blocked=upper)
                self.assertEqual(observed, not upper and extra == 0)
        self.assertTrue(model.charge_probe(7, 1))
        self.assertFalse(model.charge_probe(0, 1, expected=0))
        self.assertTrue(model.charge_probe(0, 0, expected=0))
        self.assertIn("substitution-at-first-probe-only", model.populations("darwin")["broken_assumptions"])
        self.assertNotIn("substitution-at-first-probe-only", model.populations("linux")["broken_assumptions"])

    def test_obligation_loss_on_a_revisited_node(self):
        steps = model.population_steps

        def broken(state, capacity):
            for label, after in steps(state, capacity):
                if state == (0, 1, 1) and label == "cancel":
                    after = model.Population(0, 0, 0)
                yield label, after

        with patch.object(model, "population_steps", broken), self.assertRaisesRegex(ValueError, "obligation lost"):
            model.populations("linux")

    def test_overlap_not_a_one_shot_tree(self):
        state = model.Population(2, 0, 0)
        # Reuse slots more often than the peak capacity, including a cancellation.
        for _ in range(100):
            for action in ("reserve", "reserve", "cancel", "publish", "exit", "reap"):
                state = dict(model.population_steps(state, 4))[action]
            self.assertEqual(state, model.Population(2, 0, 0))


class JointTests(unittest.TestCase):
    def test_full_grid_and_delayed_decisions(self):
        for system, total, control in (("linux", 4 * 2 * 27 * 2, "reuse-stop"),
                                       ("darwin", 45 * 3 * 4 * 27 * 4, "hidden-charge")):
            report = model.joint_search(system)
            self.assertEqual(report["cases"], total)
            self.assertEqual(set(report["outcomes"]),
                             {"accepted", "refused-payload-empty", "refused-payload-survivor"})
            samples = report["witnesses"]
            hazards = {"cached-clock": "late", "ignore-late-veto": "late-veto",
                       "hidden-charge": "payload-survivor", "skip-privileged-wait": "unreaped-helper"}
            expected = {control, "cached-clock", "ignore-late-veto", "late-failed", "late-veto"}
            if system == "darwin":
                expected.add("skip-privileged-wait")
                self.assertEqual(report["privileged_helper_due"], total // 2)
                self.assertEqual(report["payload_empty_helper_due"], 4320)
            self.assertEqual(set(samples), expected)
            for key, example in samples.items():
                case = model.JointCase(**example["case"])
                baseline = example["baseline"]
                self.assertEqual(baseline, model.joint_trace(case))
                if key.startswith("late-"):
                    self.assertGreater(case.final, model.CUTOFF)
                    self.assertIn("recovery-unavailable", baseline["events"])
                    self.assertIn("first-failed" if key == "late-failed" else "first-pass", baseline["events"])
                    compound = {"late", "payload-survivor", "disqualified", "late-veto"}
                    if system == "darwin":
                        compound.add("unreaped-helper")
                    self.assertEqual(set(baseline["hazards"]), compound)
                    self.assertEqual(model.joint_trace(case, "cached-clock")["outcome"],
                                     "refused-payload-survivor")
                    continue
                broken = example["mutant"]
                self.assertEqual(broken, model.joint_trace(case, key))
                if key == "reuse-stop":
                    self.assertEqual((baseline["payload_remaining"], broken["payload_remaining"]), (0, 1))
                    self.assertEqual(broken["outcome"], "refused-payload-survivor")
                else:
                    self.assertEqual(broken["outcome"], "unsafe-acceptance")
                    self.assertEqual(broken["hazards"], [hazards[key]])
                    self.assertEqual(baseline["events"], broken["events"])

    def test_between_sample_and_commit(self):
        for clean in (model.JointCase("linux", "early"), model.JointCase("darwin", "none", retained=8)):
            self.assertEqual(model.joint_trace(clean)["outcome"], "accepted")
            faults = {"ignore-late-veto": ("late-veto", dict(late_veto=True))}
            if clean.system == "darwin":
                faults["skip-privileged-wait"] = ("parker-stalled", dict(helper_wait=False))
            for mutant, (fault, change) in faults.items():
                case = clean._replace(**change)
                trace = model.joint_trace(case)
                events = trace["events"]
                self.assertLess(events.index("sample"), events.index(fault))
                self.assertLess(events.index(fault), events.index("commit-check"))
                self.assertEqual(trace["outcome"], "refused-payload-empty")
                self.assertEqual(trace["payload_remaining"], 0)
                self.assertEqual(trace["privileged_helper_due"], int(fault == "parker-stalled"))
                self.assertEqual(model.joint_trace(case, mutant)["outcome"], "unsafe-acceptance")
                if clean.system == "darwin":
                    both = clean._replace(late_veto=True, helper_wait=False)
                    self.assertEqual(model.joint_trace(both, mutant)["outcome"], "refused-payload-empty")

    def test_linux_stop_before_publication(self):
        case = model.JointCase("linux", "late")
        self.assertEqual(model.joint_trace(case)["events"],
                         ["first-pass", "publish", "creator-wait", "rescue-pass", "exit", "reap",
                          "sample", "commit-check"])
        for missing in (dict(creator_wait=False), dict(unavailable=("intake",)), dict(ready=model.CUTOFF)):
            trace = model.joint_trace(case._replace(**missing))
            self.assertNotIn("rescue-pass", trace["events"])
            self.assertEqual(trace["outcome"], "refused-payload-survivor")
        for prior in ("ordinary", "failed", "veto"):
            recovered = model.joint_trace(case._replace(prior=prior, ready=3))
            self.assertEqual(recovered["outcome"], "refused-payload-empty")

    def test_darwin_partial_transfers_and_a_second_reservation(self):
        case = model.JointCase("darwin", "during")
        for held in range(9):
            for pending in range(9 - held):
                trial = case._replace(retained=held, pending_transfers=pending)
                trace = model.joint_trace(trial)
                # One active target plus one verifier. Each fork needs one spare slot.
                births = int(held < 6) + int(held + pending < 6)
                self.assertEqual(trace["events"].count("reserve"), births)
                self.assertEqual(trace["payload_remaining"], int(births == 2))
                self.assertEqual(trace["outcome"] == "accepted", held == 8)
        # Six stalled transfers eventually prevent another fork. Neither
        # recovery actor can perform that last sweep on its own.
        late = case._replace(pending_transfers=6)
        self.assertEqual(model.joint_trace(late)["outcome"], "refused-payload-empty")
        for actor in ("supervisor", "backup_verifier"):
            unavailable = model.joint_trace(late._replace(unavailable=(actor,)))
            self.assertEqual(unavailable["outcome"], "refused-payload-survivor")
        hidden = case._replace(birth="precharged", retained=8)
        self.assertEqual(model.joint_trace(hidden)["events"][-2:], ["publish", "commit-check"])
        self.assertEqual(model.joint_trace(hidden)["outcome"], "refused-payload-survivor")


class Timelines(unittest.TestCase):
    def test_late_publication(self):
        linux = model.cutoff_races("linux")
        mac = model.cutoff_races("darwin")
        for result in (linux, mac):
            self.assertEqual(result["counts"]["orders"], 6)
            self.assertEqual(result["counts"]["decisions"], 6 * 3 * 7)
        self.assertNotIn("cached", linux["counterexamples"])
        witness = mac["counterexamples"]["cached"]
        self.assertEqual(witness["order"], ("sample-b", "sample-a", "publish-a", "publish-b"))
        self.assertEqual(witness["final"], witness["shared"])
        self.assertLess(witness["final"], witness["cached"])

    def test_joint_stalls_and_resource_failures(self):
        for system, actors, paths in (("linux", 3, 3), ("darwin", 4, 2)):
            result = model.pressure(system)
            counts = result["conditions"]
            self.assertEqual(sum(counts.values()), 2 ** actors * 3 ** paths * 4)
            self.assertEqual(len(result["paths"]), paths)
            self.assertEqual(set(counts), {"first-attempt-possible", "one-retry-suffices",
                                           "no-runnable-path", "shared-failure-through-expiry",
                                           "one-retry-insufficient"})
            for key in ("one-retry-suffices", "one-retry-insufficient"):
                sample = result["examples"][key]
                self.assertTrue(sample["lost"])
                self.assertEqual(sample["resource_available"], 1 if key == "one-retry-suffices" else 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
