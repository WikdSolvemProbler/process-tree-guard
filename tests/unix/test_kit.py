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


def example_exits(system, arm):
    # Construct a feasible history independently of the auditor.
    if arm == "direct":
        return ["payload"]
    if arm == "gnu":
        return ["payload", "wrapper"]
    if system == "linux":
        return ["payload", "reaper", "watchdog", "boundary", "intake", "cli"]
    return ["directory", "initial-witness", "initial-count", "signal-target", "signal-sender",
            "stub-witness", "stub-count", "payload", *(f"primary-{i}" for i in range(8)),
            "verifier-witness", "primary-8", "custodian", *(f"backup-{i}" for i in range(9)),
            "final-witness", "final-count", "cli"]


def fixture(system):
    plan = kit.protocol(system)
    header = dict(origin="fixture", protocol=kit.digest(plan), session=kit.digest("test-session"),
                  revision="b" * 40, resolution_ns=50, architecture="x86_64",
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
        names = kit.roles(system, arm)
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
                                 at_snapshot="empty", remaining=0, forced=False, empty=True, complete=True,
                                 clock="monotonic_ns", observer=slot["probe"],
                                 outer_members=ledger.copy(),
                                 retired_before_root=sorted(v for k, v in ledger.items() if k != root),
                                 exit_order=[ledger[k] for k in example_exits(system, arm)],
                                 members=ledger.copy() if slot["probe"] else {},
                                 terminal=list(ledger.values()) if slot["probe"] else []))
    return plan, header, trials, observations


class Coverage(unittest.TestCase):
    def test_driver_is_enumerable_without_a_host(self):
        for script in (behavior.COHORT, behavior.ANCESTOR, behavior.WAITER, behavior.FIXTURE):
            ast.parse(script)
        for os_name, expanded, scale, expected in [
                ("linux", False, False, 57), ("darwin", False, False, 57),
                ("linux", True, False, 65), ("darwin", True, False, 65), ("linux", True, True, 68)]:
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
            for label in ("blocked", "closed"):
                self.assertEqual(any(row["pass"] == f"{label}-timeout-with-descendant" for row in cases), expanded)
        with self.assertRaises(RuntimeError):
            behavior.run(SimpleNamespace(lab="macos-leased", expanded=True, scale=True))

    def test_blocked_tree_retirement_precedes_stream_collection(self):
        # Replay the real driver with an unread pipe and a simulated CLI.
        # Waiting for EOF would let a surviving child retire too late.
        for status, live, closed in ((124, False, False), (125, False, False),
                                     (124, True, False), (124, False, True)):
            log = []
            reader, writer = io.BytesIO(), io.BytesIO()
            mode = "closed-timeout-tree" if closed else "timeout-tree"
            flags = [True]
            fills = []

            def write(fd, chunk):
                self.assertEqual(fd, 71)
                self.assertFalse(flags[-1] or reader.closed)
                fills.append(len(chunk))
                if fills == [4096]:
                    return len(chunk)
                raise BlockingIOError

            def set_blocking(fd, value):
                self.assertEqual(fd, 71)
                flags.append(value)

            pipe = SimpleNamespace(pipe=lambda: (70, 71), write=write,
                                   fdopen=lambda fd, *a, **k: reader if fd == 70 else writer,
                                   get_blocking=lambda fd: flags[-1] and fd == 71,
                                   set_blocking=set_blocking)
            proc = SimpleNamespace(
                pid=19, stdin=io.BytesIO(), stdout=io.BytesIO(),
                wait=lambda **kw: log.append("wait") or status,
                communicate=lambda **kw: log.append("collect") or (b"", None))

            def start(*args, **kwargs):
                self.assertEqual(kwargs["stderr"], 71)
                self.assertEqual(reader.closed, closed)
                self.assertEqual(fills, [] if closed else [4096, 4096, 1])
                self.assertEqual(flags, [True] if closed else [True, False, True])
                self.assertFalse(writer.closed)
                self.assertEqual(args[0][-1], "timeout" if closed else "pressure")
                return proc

            def retired():
                log.append("retired")
                self.assertEqual(reader.closed, closed)
                self.assertFalse(proc.stdin.closed)
                if live:
                    raise RuntimeError("live member")

            records = iter([b"READY 21 22 22 21", b"HOLDING"])
            clock = iter([0] * (1 if closed else 5) + [3.2])
            with patch.multiple(behavior,
                                subprocess=SimpleNamespace(Popen=start), monotonic=lambda: next(clock),
                                os=pipe,
                                line=lambda *a: next(records),
                                watch_cli=lambda *a: (lambda t: log.append("cli"), lambda: None),
                                observe=lambda *a: (retired, lambda t: None, lambda: None),
                                through_lower_bound=lambda *a: log.append("pins"),
                                lease_released=lambda: log.append("release"),
                                verify_absent=lambda p: log.append("absent"),
                                recover=lambda p: self.assertTrue(reader.closed)):
                if live or status != 124:
                    with self.assertRaisesRegex(RuntimeError, "live member" if live else "expected exit 124"):
                        behavior.blocked_output(["guard"], mode, ["fixture"])
                    self.assertNotIn("collect", log)
                else:
                    behavior.blocked_output(["guard"], mode, ["fixture"])
                    self.assertEqual(log, ["pins", "cli", "retired", "absent", "release", "wait", "collect"])
                self.assertTrue(reader.closed and writer.closed)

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
                 for arm, delta in (("manual", 100), ("auto", 98), ("gnu", 105), ("direct", 90))}
        expected = {("manual", "auto"): 2, ("manual", "gnu"): -5, ("auto", "gnu"): -7,
                    ("manual", "direct"): 10, ("auto", "direct"): 8, ("gnu", "direct"): 15}
        for system in kit.OS:
            rows = kit.differences(system, cells)
            self.assertEqual(len(rows), 12 if system == "linux" else 2)
            for row in rows:
                delta = expected[row["left"], row["right"]]
                self.assertEqual(row["difference_ns"], delta)
                self.assertEqual(row["simultaneous_ns"], [delta, delta])

    def test_primary_and_descriptive_interval_families(self):
        # The p95 of a repeated adjacent pair is its larger round number.
        # Put three draws in each outer bin to distinguish the adjusted tails.
        cells = {(task, arm): [[i if arm == "manual" else 0] * 4 for i in range(32)]
                 for task in ("true", "false") for arm in ("manual", "auto")}
        draws = [(i, i + 1) * 16 for i, count in enumerate((3, 3, 308, 3, 3)) for _ in range(count)]
        with patch.object(kit, "DRAWS", len(draws)):
            for endpoints, interval in ((1, [2, 4]), (2, [1, 5])):
                rows = kit.differences("darwin", cells, draws=draws, family_endpoints=endpoints)
                for row in rows:
                    self.assertEqual(row["paired_95_ns"], [3, 3])
                    self.assertEqual(row["simultaneous_ns"], interval)
            for malformed in ((0,), (0, 2) * 16, (32, 1) * 16, (False, 1) * 16):
                with self.assertRaisesRegex(ValueError, "invalid circular round pairs"):
                    kit.differences("darwin", cells, draws=[malformed] * len(draws))
            with self.assertRaisesRegex(ValueError, "incomplete paired bootstrap"):
                kit.differences("darwin", cells, draws=draws[:-1])

    def test_missing_authority(self):
        for system, results in model.explore().items():
            cuts = results["faults"]["minimal_cuts"]
            self.assertTrue(cuts)
            self.assertTrue(all(len(c) == (3 if system == "linux" else 2) for c in cuts))
            oracle = results["receipt_oracle"]
            self.assertEqual(oracle["unsafe_acceptances"], 0)
            self.assertGreater(oracle["pending_decisions"], 0)
            self.assertEqual(len(oracle["one_gate_mutants"]), 11)
            lost = oracle["counterexamples"]["status_projection"]
            self.assertEqual(lost["hazards"], ["wrong-exit"])
            self.assertEqual(lost["original"], lost["native"])
            self.assertNotEqual(lost["native"], lost["status"])
            wrong = oracle["counterexamples"]["original_wait"]
            self.assertIn("wrong-generation", wrong["hazards"])
            barrier = "creator_barrier" if system == "linux" else "charged_birth"
            self.assertIn("pending-birth", oracle["counterexamples"][barrier]["hazards"])


class PrefixAudit(unittest.TestCase):
    @staticmethod
    def lines(rows):
        return b"".join(kit.encoded(row).encode() + b"\n" for row in rows)

    def check_cli(self, plan, header, launches, receipts, status=1):
        data = dict(header=header, launches=launches, receipts=receipts)

        def reader(path, mode):
            self.assertEqual(mode, "rb")
            if data[path.name] is None:
                raise OSError("private/path")
            return io.BytesIO(data[path.name])

        argv = ["kit.py", "audit", plan["system"], *data]
        output = io.StringIO()
        with patch.object(kit, "protocol", return_value=plan), patch.object(Path, "open", reader), \
                patch.object(sys, "argv", argv), patch.object(sys, "stdout", output), \
                patch.object(kit, "differences", side_effect=AssertionError("incomplete study")):
            self.assertEqual(kit.main(), status)
        self.assertNotIn("private", output.getvalue())
        report = kit.parse(output.getvalue())
        self.assertFalse(report["eligible"])
        for key in ("sample", "control", "contrasts", "descriptive_contrasts", "probe_differences_ns"):
            self.assertNotIn(key, report)
        self.assertEqual("invalid_input" in report, status == 1)
        return report

    def test_invalid_tail_vs_clean_short_prefix(self):
        p, h, r, f = fixture("darwin")
        r[1].update(result="interrupted", status=125, end=None, err="private/path")
        f[1].update(at_snapshot="live", remaining=2, forced=True)
        r[2].update(result="failure", status=False, wait=None, out="private/path")
        header, runs, prefix = self.lines([h]), self.lines(r[:3]), self.lines(f[:2])
        clean = self.check_cli(p, header, runs, prefix, status=2)
        self.assertEqual(clean["matched_prefix"], 2)
        self.assertEqual(clean["counts"]["ok"], 1)
        self.assertIn("survivor", clean["rejected"]["1"])
        self.assertEqual(clean["unpaired"], [2])
        failed, unpaired = (clean["diagnostics"][key] for key in ("1", "2"))
        self.assertEqual(failed["trial"]["status"], 125)
        self.assertEqual(failed["trial"]["elapsed_ns"], r[1]["wait"] - r[1]["launch"])
        self.assertNotIn("capture_ns", failed["trial"])
        self.assertTrue(failed["outer"]["forced"])
        self.assertEqual(failed["outer"]["remaining"], 2)
        self.assertEqual(failed["outer"]["drain_ns"], 100)
        self.assertEqual(unpaired["trial"], dict(result="failure", start=r[2]["start"],
                                                launch=r[2]["launch"], end=r[2]["end"],
                                                capture_ns=r[2]["end"] - r[2]["start"]))
        for tail in (b'{"private":', b"\xff\n", b" " * 16384 + b"\n", b'{"x":1,"x":2}\n',
                     self.lines([f[3], f[2]]) + b"{", b"[" * 3000 + b"\n"):
            with self.subTest(size=len(tail)):
                report = self.check_cli(p, header, runs, prefix + tail)
                error = report.pop("invalid_input")["receipts"]
                self.assertEqual((error["line"], error["byte_offset"]), (3, len(prefix)))
                self.assertEqual(report, clean)

    def test_unpaired_receipt_and_missing_inputs(self):
        p, h, r, f = fixture("linux")
        f[1].update(result="invalid", at_snapshot="private/path", forced=1, remaining=False,
                    clock="private/path", terminal=["private/path"])
        header, prefix, proofs = self.lines([h]), self.lines(r[:1]), self.lines(f[:2])
        report = self.check_cli(p, header, prefix + b"{", proofs)
        self.assertEqual(report["invalid_input"]["launches"]["byte_offset"], len(prefix))
        outer = report["diagnostics"]["1"]["outer"]
        self.assertEqual(outer["snapshot"], f[1]["snapshot"])
        self.assertEqual(outer["result"], "invalid")
        for key in ("at_snapshot", "forced", "remaining", "clock", "terminal"):
            self.assertNotIn(key, outer)
        self.assertEqual(self.check_cli(p, header, None, proofs)["unpaired"], [0, 1])
        for invalid in (None, b"", b"{}\n", b'{"private":'):
            error = self.check_cli(p, invalid, prefix, proofs)["invalid_input"]["header"]
            self.assertEqual((error["line"], error["byte_offset"]), (1, 0))

    def test_even_an_extra_byte_vetoes_a_complete_study(self):
        p, h, r, f = fixture("darwin")
        h["origin"] = "lab"
        for row in r + f:
            row["binding"] = kit.digest(h)
        streams = [self.lines(rows) for rows in ([h], r, f)]
        for i, name in enumerate(("header", "launches", "receipts")):
            corrupted = streams.copy()
            corrupted[i] += b"{"
            report = self.check_cli(p, *corrupted)
            self.assertEqual(report["matched_prefix"], len(r))
            self.assertEqual(report["invalid_input"][name]["byte_offset"], len(streams[i]))

    def test_local_clock_error_preserves_other_stream(self):
        for trial in (True, False):
            p, h, r, f = fixture("linux")
            if trial:
                r[1].update(result="interrupted", end=None, start=r[1]["launch"] + 1)
            else:
                f[1].update(result="interrupted", finish=None, begin=f[1]["snapshot"] - 1)
            report = self.check_cli(p, self.lines([h]), self.lines(r[:3]), self.lines(f[:3]))
            self.assertEqual(set(report["invalid_input"]), {"launches" if trial else "receipts"})
            self.assertEqual(report["unpaired"], [1, 2])
            self.assertEqual(set(report["diagnostics"]["1"]), {"trial", "outer"})
            self.assertEqual(set(report["diagnostics"]["2"]), {"outer" if trial else "trial"})

    def test_damaged_unpaired_suffix(self):
        for trial in (True, False):
            p, h, r, f = fixture("linux")
            row, peer = (r, f) if trial else (f, r)
            row[1]["wait" if trial else "finish"] = None
            peer[1]["result"] = "interrupted"
            if trial:
                peer[2]["finish"] = peer[2]["begin"] - 1
            else:
                peer[2]["executable"] = kit.EMPTY
            report = self.check_cli(p, self.lines([h]), self.lines(r[:3]), self.lines(f[:3]))
            self.assertEqual((report["launches"], report["receipts"]), (1, 2) if trial else (2, 1))
            self.assertEqual(report["unpaired"], [1])
            self.assertEqual(set(report["invalid_input"]), {"launches", "receipts"})
            self.assertEqual(set(report["diagnostics"]["2"]), {"outer" if trial else "trial"})

    def test_known_contradiction_with_missing_time(self):
        for key in ("end", "cutoff", "executable"):
            p, h, r, f = fixture("linux")
            (f if key == "cutoff" else r)[1][key] = None
            f[1]["snapshot"] = r[1]["wait"] - 1
            r[2]["end"] = f[2]["finish"] = None
            report = self.check_cli(p, self.lines([h]), self.lines(r[:3]), self.lines(f[:3]))
            self.assertEqual((report["launches"], report["receipts"]), (1, 1))
            self.assertEqual(set(report["diagnostics"]), {"1"})
            self.assertEqual({e["line"] for e in report["invalid_input"].values()}, {2})

    def test_pair_validation_preserves_earlier_rows(self):
        p, h, r, f = fixture("darwin")
        header = self.lines([h])
        first = self.lines(r[:1])
        runs = first + self.lines([dict(r[1], executable=kit.EMPTY)])
        report = self.check_cli(p, header, runs, self.lines(f[:2]))
        self.assertEqual(report["matched_prefix"], 1)
        self.assertEqual(report["invalid_input"]["launches"]["byte_offset"], len(first))
        self.assertEqual(report["unpaired"], [1])
        self.assertEqual(report["diagnostics"]["1"]["trial"]["wait"], r[1]["wait"])
        self.assertEqual(report["diagnostics"]["1"]["outer"]["finish"], f[1]["finish"])
        self.assertNotIn("executable", report["diagnostics"]["1"]["trial"])
        f[1]["snapshot"] = r[1]["wait"] - 1
        report = self.check_cli(p, header, self.lines(r[:3]), self.lines(f[:3]))
        self.assertEqual(report["matched_prefix"], 1)
        self.assertEqual(report["counts"], {"ok": 1})
        self.assertEqual(set(report["invalid_input"]), {"launches", "receipts"})
        self.assertEqual(report["diagnostics"]["1"]["outer"]["snapshot"], f[1]["snapshot"])
        r[1].update(result="interrupted", end=None)
        report = self.check_cli(p, header, self.lines(r[:3]), self.lines(f[:3]))
        self.assertEqual(report["matched_prefix"], 1)
        self.assertEqual(set(report["invalid_input"]), {"launches", "receipts"})
        self.assertEqual(report["diagnostics"]["1"]["trial"]["wait"], r[1]["wait"])
        self.assertEqual([t["slot"] for t in report["ordered_timings_ns"]], [0])
        r[1]["executable"] = kit.EMPTY
        report = self.check_cli(p, header, self.lines(r[:3]), self.lines(f[:3]))
        self.assertEqual(report["invalid_input"]["launches"]["reason"], "invalid-binary")
        self.assertEqual(report["invalid_input"]["receipts"]["reason"], "invalid-pair-clocks")
        self.assertEqual(report["unpaired"], [])


class Audit(unittest.TestCase):
    def test_synthetic_never_ranks(self):
        for system in kit.OS:
            data = fixture(system)
            self.assertEqual(data[0]["version"], 5)
            self.assertIn("test_model.py", data[0]["sources"])
            report = kit.audit(*data)
            self.assertEqual(report["stop"], "synthetic")
            self.assertNotIn("sample", report)
            self.assertNotIn("descriptive_contrasts", report)
            self.assertFalse(report["eligible"])

    def test_ordered_timings(self):
        for system in kit.OS:
            plan, header, runs, proofs = fixture(system)
            rows = kit.audit(plan, header, runs, proofs)["ordered_timings_ns"]
            self.assertEqual(len(rows), len(plan["slots"]))
            for i, (slot, run, proof, row) in enumerate(zip(plan["slots"], runs, proofs, rows)):
                labels = {k: slot[k] for k in ("slot", "phase", "round", "block", "task", "arm", "probe")}
                self.assertEqual(row, dict(
                    labels, elapsed=run["wait"] - run["launch"], capture=run["end"] - run["start"],
                    outside=run["end"] - run["start"] - row["elapsed"],
                    observation_lag=proof["snapshot"] - run["wait"],
                    drain_gap=proof["begin"] - run["end"], drain=proof["finish"] - proof["begin"],
                    idle=proof["armed"] - proofs[i - 1]["finish"] if i else None,
                    dispatch=run["launch"] - proof["armed"]))
            runs[1]["result"] = "failure"
            partial = kit.audit(plan, header, runs[:4], proofs[:3])
            self.assertFalse(partial["eligible"])
            self.assertNotIn("descriptive_contrasts", partial)
            self.assertEqual(partial["ordered_timings_ns"], [rows[0], rows[2]])
            self.assertEqual(set(partial["diagnostics"]), {1, 3})

    def test_stats_arithmetic(self):
        # An in-memory lab-shaped control exercises the reporting path, never exported.
        for system in kit.OS:
            plan, header, runs, proof = fixture(system)
            header["origin"] = "lab"
            binding = kit.digest(header)
            for row in runs + proof:
                row["binding"] = binding
            # Disjoint tails in true/manual. Eight long waits and eight long
            # capture tails reverse the capture comparison alone. The two
            # p95 increments cannot be added to recover the capture p95.
            for slot, run, receipt in zip(plan["slots"], runs, proof):
                if (slot["phase"], slot["task"], slot["arm"]) != ("primary", "true", "manual"):
                    continue
                if slot["round"] < 2:
                    run["wait"] += 200_000
                    receipt["snapshot"] += 200_000
                    delay = 200_000
                elif slot["round"] < 4:
                    delay = 2_000_000
                else:
                    continue
                run["end"] += delay
                receipt["begin"] += delay
                receipt["finish"] += delay
            with patch.object(kit, "round_draws", wraps=kit.round_draws) as draws:
                report = kit.audit(plan, header, runs, proof)
            draws.assert_called_once_with()
            self.assertTrue(report["eligible"])
            extra = report["descriptive_contrasts"]
            self.assertEqual(set(extra), {"capture", "outside"})
            for metric, rows in (("elapsed", report["contrasts"]), *extra.items()):
                observed = {(row["task"], row["left"], row["right"]): row for row in rows}
                self.assertEqual(set(observed), set(kit.contrasts(system)))
                delta = {"elapsed": -800_000, "capture": 1_000_000, "outside": 2_000_000}[metric]
                self.assertEqual(observed["true", "manual", "auto"]["difference_ns"], delta)
                flat = 0 if metric == "outside" else -1_000_000
                control = observed["false", "manual", "auto"]
                self.assertEqual(control["difference_ns"], flat)
                self.assertEqual(control["paired_95_ns"], [flat, flat])
                self.assertEqual(control["simultaneous_ns"], [flat, flat])
            for task in ("true", "false"):
                ordered = report["all_arms"][task]
                self.assertEqual([r["arm"] for r in ordered], list(kit.arms(system)))
                self.assertEqual([r["place"] for r in ordered], list(range(1, 1 + len(ordered))))
                self.assertEqual(report["architecture"], "x86_64")
                self.assertEqual(report["revision"], header["revision"])
                self.assertEqual(report["context"], "headless-pipes")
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
                           ("remaining", 1), ("complete", False), ("at_snapshot", "unknown"),
                           ("cutoff", first["finish"]), ("cutoff", first["finish"] + 1), ("deadline", 1), ("result", "unsupported")):
            with self.subTest(key=key):
                f[i] = dict(first, **{key: value})
                self.assertIn(i, kit.audit(p, h, r, f)["rejected"])
        members = dict(first["members"])
        del members["reaper"]
        f[i] = dict(first, members=members, terminal=list(members.values()))
        self.assertIn("identity-gap", kit.audit(p, h, r, f)["rejected"][i])
        f[i] = dict(first, at_snapshot="live", forced=True)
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
        f[0].update(at_snapshot="live", remaining=1, forced=True)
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
            f[i]["outer_members"]["extra-2"] = token
            self.assertFalse(kit.inventory(kit.roles(system, "manual"), f[i]["outer_members"],
                                           f[i]["exit_order"] + [token]))
            f[i]["outer_members"]["extra-1"] = f[i]["outer_members"].pop("extra-2")
            f[i]["exit_order"].insert(0, token)
            f[i]["retired_before_root"].append(token)
            f[i]["members"]["extra-1"] = token
            f[i]["terminal"].append(token)
            self.assertEqual(kit.audit(p, h, r, f)["stop"], "synthetic")
            f[i]["members"]["extra-1"] = f[i]["terminal"][-1] = kit.digest("replacement")
            self.assertIn("identity-gap", kit.audit(p, h, r, f)["rejected"][i])

    def test_probe_loss_and_contamination(self):
        p, h, r, f = fixture("linux")
        i, j = sorted((0, 1), key=lambda n: not p["slots"][n]["probe"])
        for field, value in (("lost_events", 1), ("lost_events", False), ("lost_events", None),
                             ("probe_complete", False), ("probe_complete", 1), ("roster_sha256", kit.EMPTY)):
            with self.subTest(field=field, value=value):
                bad = list(f)
                bad[i] = dict(f[i], **{field: value})
                self.assertIn("probe-coverage", kit.audit(p, h, r, bad)["rejected"][i])
        for row, field in ((f, "probe_complete"), (f, "lost_events"), (f, "roster_sha256")):
            row[j][field] = row[i][field]
            self.assertIn("observer-contamination", kit.audit(p, h, r, f)["rejected"][j])
            row[j][field] = None

    def test_linux_all_internal_exit_permutations(self):
        from itertools import permutations
        plan, header, runs, proofs = fixture("linux")
        for probe in (True, False):
            i = next(s["slot"] for s in plan["slots"] if s["arm"] == "auto" and s["probe"] == probe)
            proof, run = proofs[i], runs[i]
            roles = ["payload", "reaper", "watchdog", "boundary", "intake"]
            def ordered(names):
                return dict(proof, exit_order=[proof["outer_members"][name] for name in (*names, "cli")])

            allowed = {names for names in permutations(roles)
                       if not kit.adjudicate("linux", plan["slots"][i], run, ordered(names), header, set())}
            self.assertEqual(allowed, {
                ("payload", "boundary", "reaper", "watchdog", "intake"),
                ("payload", "reaper", "boundary", "watchdog", "intake"),
                ("payload", "reaper", "watchdog", "boundary", "intake")})
            early = ordered(["boundary", "payload", "reaper", "watchdog", "intake"])
            for trial, outer, reason in (
                (dict(run, status=124), early, "status-or-output"),
                (dict(run, result="failure"), early, "trial-failure"),
                (run, dict(early, result="failure"), "outer-failure"),
            ):
                errors = kit.adjudicate("linux", plan["slots"][i], trial, outer, header, set())
                self.assertIn(reason, errors)
                self.assertNotIn("impossible-exit-order", errors)

    def test_exit_order_respects_native_waits_without_serializing_siblings(self):
        for system in kit.OS:
            p, h, r, f = fixture(system)
            for probe in (True, False):
                i = next(s["slot"] for s in p["slots"] if s["probe"] == probe and s["arm"] == "manual")
                proof = f[i]
                ledger = proof["outer_members"]
                def exchange(a, b):
                    order = example_exits(system, "manual")
                    x, y = order.index(a), order.index(b)
                    order[x], order[y] = order[y], order[x]
                    return dict(proof, exit_order=[ledger[k] for k in order])

                if system == "linux":
                    illegal = [("payload", "reaper"), ("reaper", "watchdog"), ("watchdog", "intake"),
                               ("boundary", "intake"), ("payload", "boundary")]
                    legal = [("boundary", "watchdog")]
                else:
                    illegal = [("directory", "initial-witness"), ("initial-witness", "initial-count"),
                               ("initial-count", "signal-target"), ("signal-sender", "stub-witness"),
                               ("stub-witness", "stub-count"), ("stub-count", "payload"),
                               ("primary-7", "verifier-witness"), ("verifier-witness", "primary-8"),
                               ("primary-8", "custodian"), ("custodian", "backup-0"),
                               ("backup-8", "final-witness"), ("final-witness", "final-count")]
                    legal = [("signal-target", "signal-sender"), ("primary-0", "primary-7"),
                             ("payload", "primary-5"), ("backup-0", "backup-8")]
                for a, b in illegal + legal:
                    errors = kit.adjudicate(system, p["slots"][i], r[i], exchange(a, b), h, set())
                    self.assertEqual(errors, ["impossible-exit-order"] if (a, b) in illegal else [],
                                     (system, probe, a, b))
                f[i] = exchange(*illegal[0])
                result = kit.audit(p, h, r[:i + 1], f[:i + 1])
                self.assertIn("impossible-exit-order", result["rejected"][i])
                self.assertIn(i, result["diagnostics"])
                self.assertFalse(result["eligible"])
                f[i] = proof

    def test_a_delayed_empty_snapshot_cannot_prove_exit_order(self):
        for system in kit.OS:
            p, h, r, f = fixture(system)
            for probe in (True, False):
                i = next(s["slot"] for s in p["slots"] if s["probe"] == probe and s["arm"] == "manual")
                # All exits are in order and the snapshot is empty. One
                # owed zombie can still be reaped only after root exit.
                retired = f[i]["retired_before_root"]
                for bad in (None, retired[1:], retired + retired[:1], [r[i]["root_generation"]] + retired[1:]):
                    f[i]["retired_before_root"] = bad
                    self.assertIn("retirement-gap", kit.audit(p, h, r, f)["rejected"][i])
                f[i]["retired_before_root"] = retired
                old = f[i]["exit_order"]
                f[i]["exit_order"] = list(reversed(old))
                self.assertEqual(f[i]["at_snapshot"], "empty")
                self.assertIn("late-retirement", kit.audit(p, h, r, f)["rejected"][i])
                f[i]["exit_order"] = old[:-1]
                self.assertIn("outer-identity", kit.audit(p, h, r, f)["rejected"][i])
                f[i]["exit_order"] = old
                root = r[i]["root_generation"]
                r[i]["root_generation"] = kit.digest("wrong")
                self.assertIn("wrong-generation", kit.audit(p, h, r, f)["rejected"][i])
                r[i]["root_generation"] = root
            i = next(s["slot"] for s in p["slots"] if s["probe"] and s["arm"] == "manual")
            members = f[i]["members"]
            peer = "custodian" if system == "darwin" else "intake"
            members["payload"], members[peer] = members[peer], members["payload"]
            self.assertIn("identity-gap", kit.audit(p, h, r, f)["rejected"][i])
            with self.assertRaises(ValueError):
                kit.manifest(p, dict(h, architecture="unknown"))

    def test_rare_and_late_probe_cost(self):
        p, h, r, f = fixture("linux")
        slots = [s["slot"] for s in p["slots"] if s["probe"] and s["task"] == "true"
                 and s["arm"] == "auto"]
        primary = [s["slot"] for s in p["slots"] if s["phase"] == "primary"]
        self.assertTrue(slots[7] < min(primary) < max(primary) < slots[8])

        def shift(n, amount):
            for record, fields in ((r[n], ("wait", "end")), (f[n], ("snapshot", "begin", "finish"))):
                for field in fields:
                    record[field] += amount

        shift(slots[-1], 4_000_000)
        report = kit.audit(p, h, r, f)
        self.assertEqual(report["stop"], "probe excursion")
        self.assertEqual(report["probe_windows_ns"]["true/auto"]["exceedances"], 1)
        shift(slots[-1], -4_000_000)
        for n in slots:
            shift(n, 400_000 if n < min(primary) else -400_000)
        report = kit.audit(p, h, r, f)
        self.assertEqual(report["stop"], "probe window sensitivity")
        self.assertEqual(report["probe_windows_ns"]["true/auto"]["early_minus_late"], 800_000)

    def test_order_and_window_effects_can_cancel_together(self):
        p, h, r, f = fixture("darwin")
        for s in p["slots"]:
            if s["probe"]:
                i = s["slot"]
                shift = 400_000 if (s["round"] < 8) == (i % 2 == 0) else -400_000
                for row, keys in ((r[i], ("wait", "end")), (f[i], ("snapshot", "begin", "finish"))):
                    for k in keys:
                        row[k] += shift
        report = kit.audit(p, h, r, f)
        self.assertEqual(report["stop"], "probe interaction")
        for v in report["probe_windows_ns"].values():
            self.assertEqual(v["early_median"], v["late_median"])
        self.assertEqual(set(report["probe_order_gap_ns"].values()), {0})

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
        report = kit.audit(p, h, r, f)
        self.assertEqual(report["stop"], "observer sensitivity")
        self.assertNotIn("descriptive_contrasts", report)


if __name__ == "__main__":
    unittest.main(verbosity=2)
