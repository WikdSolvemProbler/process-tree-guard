#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline checks. No process creation or live enrollment is allowed here."""

import ast
from contextlib import ExitStack
import io
from collections import Counter
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def no_launch(event, _args):
    if event in ("subprocess.Popen", "os.fork", "os.posix_spawn", "os.spawn", "os.exec", "os.system"):
        raise AssertionError(event)


if __name__ == "__main__":
    sys.addaudithook(no_launch)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import behavior
import kit
import model


def fixture(system):
    plan = kit.protocol(system)
    header = dict(origin="fixture", protocol=kit.digest(plan), session=kit.digest("test-session"),
                  revision="b" * 40, resolution_ns=50,
                  identities={key: kit.digest(key) for key in kit.contract(system)})
    binding = kit.digest(header)
    trials, observations = [], []
    generations = iter(range(1, 100_000))
    for slot in plan["slots"]:
        task, arm, n = slot["task"], slot["arm"], slot["slot"]
        common = dict(binding=binding, epoch=header["session"], slot=n, treatment=kit.digest(slot), result="ok")
        armed = 20_000_000 * n
        start = armed + 1000
        wait = start + 2000 + (kit.arms(system).index(arm) + 1) * 1_000_000
        executable = {"gnu": "gnu", "direct": task}.get(arm, "guard")
        paths = {k: b"/bin/" + k.encode() for k in ("guard", "gnu", "true", "false")}
        argv = [paths.get(k, k.encode()) for k in slot["argv"]]
        names = kit.roles(system, arm) if slot["probe"] else ()
        ledger = {role: kit.digest(["fixture", next(generations)]) for role in sorted(names)}
        root = {"direct": "payload", "gnu": "wrapper"}.get(arm, "cli")
        trials.append(dict(**common, **kit.submitted(argv, paths), executable=header["identities"][executable],
                           root_generation=ledger.get(root),
                           payload=header["identities"][task],
                           start=start, launch=start + 2000,
                           wait=wait, end=wait + 500, status=int(task == "false"), out=kit.EMPTY, err=kit.EMPTY))
        roster = sorted(ledger.values())
        observations.append(dict(**common, armed=armed, cutoff=armed + 15 * kit.NS, begin=wait + 800,
                                 roster_sha256=kit.digest(roster) if slot["probe"] else None,
                                 probe_complete=True if slot["probe"] else None,
                                 lost_events=0 if slot["probe"] else None,
                                 snapshot=wait + 150, finish=wait + 900, deadline=True, admitted=True,
                                 at_return="empty", remaining=0, forced=False, empty=True, complete=True,
                                 clock="monotonic_ns", observer=slot["probe"],
                                 members=ledger.copy(), terminal=list(ledger.values())))
    return plan, header, trials, observations


class Coverage(unittest.TestCase):
    def test_driver_is_enumerable_without_a_host(self):
        for script in (behavior.COHORT, behavior.ANCESTOR, behavior.WAITER, behavior.FIXTURE):
            ast.parse(script)
        for os_name, expanded, scale, expected in [
                ("linux", False, False, 57), ("darwin", False, False, 57),
                ("linux", True, False, 63), ("darwin", True, False, 63), ("linux", True, True, 66)]:
            cases = []
            opts = SimpleNamespace(lab="linux-enrolled" if os_name == "linux" else "macos-leased",
                                   expanded=expanded, scale=scale)

            def stub(*args):
                return {}

            def capture(line, **kwargs):
                cases.append(kit.parse(line))
            with patch.multiple(behavior, sys=SimpleNamespace(platform=os_name),
                                signal=SimpleNamespace(SIGPIPE=13, SIGTERM=15),
                                enrollment=lambda _: (["/guard"], 64001), print=capture, basic=stub,
                                blocked_output=stub, writable_output=stub, tree=stub, cohort=stub, create=True):
                behavior.run(opts)
            self.assertEqual(cases.pop()["passed"], expected)
            self.assertEqual(len({row["pass"] for row in cases}), expected)
        with self.assertRaises(RuntimeError):
            behavior.run(SimpleNamespace(lab="macos-leased", expanded=True, scale=True))

    def test_terminal_window(self):
        # Script both APIs. The calls must be registered before original pins
        # are checked, and the final observation clock decides the boundary.
        for system in kit.OS:
            for observed in (2.999, 3.0):
                log = []
                fake = SimpleNamespace(
                    register=lambda pid, _: log.append(pid), poll=lambda *_: [(21, 1)],
                    control=lambda changes, *_: (log.extend(changes) or []) if changes
                    else [SimpleNamespace(fflags=1, flags=0)], close=lambda: None)
                api = SimpleNamespace(poll=lambda: fake, kqueue=lambda: fake, kevent=lambda p, **kw: p,
                                      KQ_FILTER_PROC=1, KQ_EV_ADD=1, KQ_EV_ONESHOT=2, KQ_NOTE_EXIT=1,
                                      KQ_EV_ERROR=4, POLLIN=1, POLLHUP=16)
                clock = iter((2.6, 2.7, observed))
                with patch.multiple(behavior, select=api, sys=SimpleNamespace(platform=system),
                                    monotonic=lambda: next(clock),
                                    os=SimpleNamespace(pidfd_open=lambda p: p, close=lambda _: None)), ExitStack() as stack:
                    args = (stack, [21], 19, lambda: log.append("cli"), lambda: log.append("pins"), 3)
                    if observed < 3:
                        with self.assertRaisesRegex(RuntimeError, "lower bound"):
                            behavior.through_lower_bound(*args)
                    else:
                        behavior.through_lower_bound(*args)
                    self.assertEqual(log, [21, 19, "cli", "pins"])

    def test_extractions(self):
        for system in kit.OS:
            code = kit.extract(system)
            self.assertNotIn("// PTG_EXTRACT", code)
            self.assertIn("int run_cases(void)", code)
            self.assertIn("int main(void)", code)

    def test_negative_controls(self):
        for system in kit.OS:
            unit = kit.extract(system)
            controls = {kit.challenge(system, name) for name in kit.CHALLENGES[system]}
            self.assertEqual(len(controls), len(kit.CHALLENGES[system]))
            self.assertGreaterEqual(len(controls), 5)
            self.assertNotIn(unit, controls)
            for control in controls:
                self.assertEqual(control[control.index("int run_cases(void)"):],
                                 unit[unit.index("int run_cases(void)"):])
            with self.assertRaises(ValueError):
                kit.challenge(system, "unknown")

    def test_order_and_sample_sizes(self):
        for system in kit.OS:
            plan = kit.schedule(system)
            self.assertEqual(plan, kit.schedule(system))
            arms = kit.arms(system)
            self.assertEqual(len(plan), 336 * len(arms))
            self.assertEqual([r["slot"] for r in plan], list(range(len(plan))))
            for task in ("true", "false"):
                for group in range(32):
                    a = [s["arm"] for s in plan if s["phase"] == "primary"
                         and s["round"] == group and s["task"] == task]
                    orders = list(zip(*(a[i::len(arms)] for i in range(len(arms)))))
                    self.assertEqual(len(orders), 4)
                    self.assertTrue(all(set(o) == set(arms) for o in orders))
                    for column in zip(*orders):
                        self.assertEqual(set(Counter(column).values()), {4 // len(arms)})
                    adjacent = Counter(p for o in orders for p in zip(o, o[1:]))
                    self.assertEqual(len(adjacent), len(arms) * (len(arms) - 1))
                    self.assertEqual(set(adjacent.values()), {4 // len(arms)})
            self.assertEqual(kit.quantile(list(range(1, 129)), 95), 122)

    def test_paired_statistics(self):
        # Common drift cancels only when the same rounds are drawn in each arm.
        cells = {(task, arm): [[i * i * 500 + delta] * 4 for i in range(32)]
                 for task in ("true", "false")
                 for arm, delta in (("manual", 100), ("auto", 98), ("gnu", 105))}
        expected = {("manual", "auto"): 2, ("manual", "gnu"): -5, ("auto", "gnu"): -7}
        for system in kit.OS:
            rows = kit.differences(system, cells)
            self.assertEqual(len(rows), 6 if system == "linux" else 2)
            for row in rows:
                delta = expected[row["left"], row["right"]]
                self.assertEqual(row["difference_ns"], delta)
                self.assertEqual(row["simultaneous_ns"], [delta, delta])

    def test_missing_authority(self):
        for system, results in model.explore().items():
            cuts = results["faults"]["minimal_cuts"]
            self.assertTrue(cuts)
            self.assertTrue(all(len(c) == (3 if system == "linux" else 2) for c in cuts))
            oracle = results["receipt_oracle"]
            self.assertEqual(oracle["unsafe_acceptances"], 0)
            self.assertGreater(oracle["pending_decisions"], 0)
            self.assertEqual(len(oracle["one_gate_mutants"]), 10)
            barrier = "creator_barrier" if system == "linux" else "charged_birth"
            self.assertIn("pending-birth", oracle["counterexamples"][barrier]["hazards"])


class Audit(unittest.TestCase):
    def test_synthetic_never_ranks(self):
        for system in kit.OS:
            data = fixture(system)
            self.assertEqual(data[0]["version"], 2)
            self.assertIn("test_model.py", data[0]["sources"])
            report = kit.audit(*data)
            self.assertEqual(report["stop"], "synthetic")
            self.assertNotIn("sample", report)
            self.assertFalse(report["eligible"])

    def test_stats_arithmetic(self):
        # An in-memory lab-shaped control exercises the reporting path, never exported.
        for system in kit.OS:
            plan, header, runs, proof = fixture(system)
            header["origin"] = "lab"
            binding = kit.digest(header)
            for row in runs + proof:
                row["binding"] = binding
            report = kit.audit(plan, header, runs, proof)
            self.assertTrue(report["eligible"])
            for task in ("true", "false"):
                for row in report["sample"][task]:
                    self.assertEqual(row["n"], 128)
                    self.assertEqual(row["outside_ns"]["median"], 2500)
                    self.assertEqual(row["drain_gap_ns"]["p95"], 300)
                    for slow in row["slowest_seven_ns"]:
                        self.assertEqual(slow["elapsed"] + slow["outside"], slow["capture"])

    def test_arm_dependent_idle(self):
        p, h, r, f = fixture("darwin")
        h["origin"] = "lab"
        binding = kit.digest(h)
        delay = 0
        for slot, run, receipt in zip(p["slots"], r, f):
            if slot["phase"] == "primary" and slot["arm"] == "auto":
                delay += kit.NS
            run["binding"] = receipt["binding"] = binding
            for record, keys in ((run, ("start", "launch", "wait", "end")),
                                 (receipt, ("armed", "cutoff", "snapshot", "begin", "finish"))):
                for key in keys:
                    record[key] += delay
        report = kit.audit(p, h, r, f)
        for task, rows in report["sample"].items():
            for row in rows:
                self.assertEqual(row["dispatch_ns"]["p95"], 3000)
                self.assertEqual(row["idle_ns"]["median"] > kit.NS, row["arm"] == "auto")
                for slow in row["slowest_seven_ns"]:
                    i = slow["slot"]
                    self.assertEqual(slow["idle"], f[i]["armed"] - f[i - 1]["finish"])

    def test_irregular_results(self):
        plan, header, runs, proof = fixture("linux")
        report = kit.audit(plan, header, runs[:100], proof[:80])
        self.assertEqual(report["unpaired"], list(range(80, 100)))
        self.assertEqual(report["unrecorded"], len(runs) - 100)
        self.assertFalse(report["eligible"])
        runs[99]["slot"] = 98
        with self.assertRaises(ValueError):
            kit.audit(plan, header, runs[:100], proof[:80])
        for line in ('{"foo":1,"foo":2}', '{"status":NaN}', '{"time":0.5}'):
            with self.assertRaises(ValueError):
                kit.parse(line)

    def test_order_binding_and_clocks(self):
        plan, header, runs, proof = fixture("darwin")
        mutations = [("launch", True), ("start", -1), ("end", 14), ("epoch", kit.digest("other")),
                     ("slot", False), ("executable", kit.EMPTY), ("treatment", kit.EMPTY)]
        for key, value in mutations:
            with self.subTest(key=key), self.assertRaises(ValueError):
                kit.audit(plan, header, [dict(runs[0], **{key: value})], proof[:1])
        with self.assertRaises(ValueError):
            kit.audit(plan, header, runs[1:2], proof[:1])
        with self.assertRaises(ValueError):
            kit.audit(plan, header, runs[:1], [dict(proof[0], snapshot=runs[0]["wait"] - 1)])
        with self.assertRaises(ValueError):
            kit.audit(plan, dict(header, protocol=kit.EMPTY), runs, proof)

    def test_faults_do_not_cancel(self):
        p, h, r, f = fixture("linux")
        i = next(s["slot"] for s in p["slots"] if s["probe"] and s["arm"] == "manual")
        first = f[i]
        for key, value in (("forced", True), ("empty", False), ("admitted", False),
                           ("members", {}), ("terminal", []), ("observer", False), ("remaining", False),
                           ("remaining", 1), ("complete", False), ("at_return", "unknown"),
                           ("cutoff", first["finish"]), ("cutoff", first["finish"] + 1), ("deadline", 1), ("result", "unsupported")):
            with self.subTest(key=key):
                f[i] = dict(first, **{key: value})
                self.assertIn(i, kit.audit(p, h, r, f)["rejected"])
        members = dict(first["members"])
        del members["reaper"]
        f[i] = dict(first, members=members, terminal=list(members.values()))
        self.assertIn("identity-gap", kit.audit(p, h, r, f)["rejected"][i])
        f[i] = dict(first, at_return="live", forced=True)
        r[i]["status"] = 125
        self.assertEqual(set(kit.audit(p, h, r, f)["rejected"][i]),
                         {"survivor", "outer-cleanup", "status-or-output"})

    def test_interruption_before_arming(self):
        p, h, r, f = fixture("linux")
        for row in (r[0], f[0]):
            row["result"] = "interrupted"
            for k in row.keys() - {"binding", "epoch", "slot", "treatment", "result"}:
                row[k] = None
        report = kit.audit(p, h, r[:1], f[:1])
        self.assertEqual(report["rejected"][0], ["trial-interrupted", "outer-interrupted"])
        self.assertFalse(report["eligible"])
        f[0].update(at_return="live", remaining=1, forced=True)
        r[0]["status"] = 125
        problems = kit.audit(p, h, r[:1], f[:1])["rejected"][0]
        self.assertTrue({"survivor", "outer-cleanup", "status-or-output"} <= set(problems))
        r[0]["payload"] = kit.EMPTY
        with self.assertRaises(ValueError):
            kit.audit(p, h, r[:1], f[:1])

    def test_automatic_alias(self):
        p, h, r, f = fixture("linux")
        i = next(s["slot"] for s in p["slots"] if s["arm"] == "manual")
        task = p["slots"][i]["task"]
        paths = {"guard": b"/bin/ptg-auto", task: b"/bin/" + task.encode()}
        submitted = kit.submitted([paths["guard"], b"--timeout", b"5", b"--", paths[task]], paths)
        self.assertEqual(submitted["argv_sha256"], r[i]["argv_sha256"])
        r[i].update(submitted)
        self.assertIn("wrong-entry", kit.audit(p, h, r, f)["rejected"][i])
        with self.assertRaisesRegex(RuntimeError, "alias"):
            behavior.enrollment(SimpleNamespace(guard=Path("ptg-auto")))

    def test_record_framing(self):
        for data in (b"{}", b"{}\n{}\n", b"{}" + b" " * 16382 + b"\n"):
            with patch.object(Path, "open", return_value=io.BytesIO(data)), self.assertRaises(ValueError):
                list(kit.load_lines(Path("test"), 1))

    def test_command_and_generation_substitution(self):
        p, h, r, f = fixture("darwin")
        i, j = [s["slot"] for s in p["slots"] if s["arm"] == "auto" and s["probe"]][:2]
        r[i]["argv_sha256"] = kit.digest(kit.command("darwin", "manual", p["slots"][i]["task"]))
        self.assertIn("wrong-command", kit.audit(p, h, r, f)["rejected"][i])
        r[i]["argv_sha256"] = kit.digest(p["slots"][i]["argv"])
        key = "payload"
        old = f[j]["members"][key]
        index = f[j]["terminal"].index(old)
        f[j]["terminal"][index] = kit.digest("stale")
        self.assertIn("identity-gap", kit.audit(p, h, r, f)["rejected"][j])
        f[j]["terminal"][index] = f[j]["members"][key] = f[i]["members"][key]
        self.assertIn("identity-gap", kit.audit(p, h, r, f)["rejected"][j])

    def test_probe_binds_independent_root_and_roster(self):
        for system in kit.OS:
            p, h, r, f = fixture(system)
            i, j = [s["slot"] for s in p["slots"] if s["arm"] == "manual"
                    and s["task"] == "true" and s["probe"]][:2]
            # Both ledgers remain internally complete, distinct and fully retired.
            for key in ("members", "terminal", "roster_sha256"):
                f[i][key], f[j][key] = f[j][key], f[i][key]
            report = kit.audit(p, h, r, f)
            for n in (i, j):
                self.assertIn("wrong-generation", report["rejected"][n])
            self.assertNotIn("sample", report)

            # Restore the records, then lose a transient from both probe lists.
            for key in ("members", "terminal", "roster_sha256"):
                f[i][key], f[j][key] = f[j][key], f[i][key]
            token = kit.digest(["extra", i])
            f[i]["roster_sha256"] = kit.digest(sorted(f[i]["terminal"] + [token]))
            self.assertIn("probe-coverage", kit.audit(p, h, r, f)["rejected"][i])
            f[i]["members"]["extra-1"] = token
            f[i]["terminal"].append(token)
            self.assertEqual(kit.audit(p, h, r, f)["stop"], "synthetic")
            f[i]["members"]["extra-1"] = f[i]["terminal"][-1] = kit.digest("replacement")
            self.assertIn("probe-coverage", kit.audit(p, h, r, f)["rejected"][i])

    def test_probe_loss_and_contamination(self):
        p, h, r, f = fixture("linux")
        i, j = sorted((0, 1), key=lambda n: not p["slots"][n]["probe"])
        for field, value in (("lost_events", 1), ("lost_events", False), ("lost_events", None),
                             ("probe_complete", False), ("probe_complete", 1), ("roster_sha256", kit.EMPTY)):
            with self.subTest(field=field, value=value):
                bad = list(f)
                bad[i] = dict(f[i], **{field: value})
                self.assertIn("probe-coverage", kit.audit(p, h, r, bad)["rejected"][i])
        for row, field in ((r, "root_generation"), (f, "probe_complete"), (f, "lost_events"), (f, "roster_sha256")):
            row[j][field] = row[i][field]
            self.assertIn("observer-contamination", kit.audit(p, h, r, f)["rejected"][j])
            row[j][field] = None

    def test_failed_slot_retains_clock_evidence(self):
        p, h, r, f = fixture("linux")
        r[0]["result"] = "failure"
        f[0]["finish"] = f[2]["armed"] + 1
        result = kit.audit(p, h, r[:3], f[:3])
        self.assertIn("trial-failure", result["rejected"][0])
        for i in (1, 2):
            self.assertIn("overlap", result["rejected"][i])
        f[0]["finish"] = f[0]["cutoff"]
        self.assertIn("timing", kit.audit(p, h, r[:1], f[:1])["rejected"][0])
        f[0].update(armed=None, finish=None, result="interrupted")
        result = kit.audit(p, h, r[:2], f[:2])
        self.assertTrue({"chronology-gap", "budget"} <= set(result["rejected"][1]))
        self.assertFalse(result["eligible"])

    def test_overlap_and_expiry_with_missing_endpoints(self):
        p, h, r, f = fixture("darwin")
        f[1].update(result="interrupted", armed=None, finish=None, begin=f[1]["cutoff"])
        r[1]["start"] = f[0]["finish"] - 1
        bad = kit.audit(p, h, r[:3], f[:3])["rejected"]
        self.assertTrue({"outer-interrupted", "overlap", "timing"} <= set(bad[1]))
        self.assertTrue({"overlap", "chronology-gap"} <= set(bad[2]))

    def test_rebound_plan_cannot_omit_warmups(self):
        p, h, r, f = fixture("darwin")
        keep = [s["slot"] for s in p["slots"] if s["phase"] != "warmup"]
        p["slots"] = [dict(p["slots"][old], slot=i) for i, old in enumerate(keep)]
        h["protocol"] = kit.digest(p)
        binding = kit.digest(h)

        def rebind(rows):
            return [dict(rows[old], slot=i, binding=binding, treatment=kit.digest(p["slots"][i]))
                    for i, old in enumerate(keep)]

        with self.assertRaisesRegex(ValueError, "frozen study"):
            kit.audit(p, h, rebind(r), rebind(f))

    def test_campaign_requires_full_slot(self):
        p, h, r, f = fixture("linux")
        delay = 3590 * kit.NS
        for row, keys in ((r[1], ("start", "launch", "wait", "end")),
                          (f[1], ("armed", "snapshot", "begin", "finish", "cutoff"))):
            for key in keys:
                row[key] += delay
        report = kit.audit(p, h, r[:2], f[:2])
        self.assertIn("budget", report["rejected"][1])
        f[1].update(cutoff=None, result="interrupted")
        self.assertIn("budget", kit.audit(p, h, r[:2], f[:2])["rejected"][1])

    def test_probe_pair_order_cannot_cancel(self):
        for system in kit.OS:
            # Every second trial is slower. Balanced signs hide this in the pooled median.
            for delay in (250_000, 250_001, 2_000_000):
                p, h, r, f = fixture(system)
                for s in p["slots"]:
                    i = s["slot"]
                    if s["phase"] == "sensitivity" and i % 2:
                        for row, keys in ((r[i], ("wait", "end")), (f[i], ("snapshot", "begin", "finish"))):
                            for key in keys:
                                row[key] += delay
                report = kit.audit(p, h, r, f)
                self.assertEqual(set(report["probe_minus_off_median_ns"].values()), {0})
                self.assertEqual(set(report["probe_order_gap_ns"].values()), {-2 * delay})
                self.assertEqual(report["stop"], "synthetic" if delay == 250_000 else "probe order sensitivity")

    def test_excess_probe_cost(self):
        p, h, r, f = fixture("darwin")
        for s in p["slots"]:
            if s["probe"] and s["arm"] == "auto":
                i = s["slot"]
                for row, keys in ((r[i], ("wait", "end")), (f[i], ("snapshot", "begin", "finish"))):
                    for key in keys:
                        row[key] += 500_001
        self.assertEqual(kit.audit(p, h, r, f)["stop"], "observer sensitivity")


if __name__ == "__main__":
    unittest.main(verbosity=2)
