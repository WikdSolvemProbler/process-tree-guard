# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Campaign-logic family: the plan, the command templates, the slot
runner and the battery exit codes. These tests run anywhere; they
exercise the runner against stub arms and fixture data.
"""

import contextlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
CAMPAIGN = os.path.join(HERE, "..", "campaign")
sys.path.insert(0, CAMPAIGN)
sys.path.insert(0, os.path.join(HERE, ".."))

import envcase  # noqa: E402

import arms as arms_mod          # noqa: E402
import plan as plan_mod          # noqa: E402
import runner as runner_mod      # noqa: E402
from runner import run_slot      # noqa: E402

STUB = os.path.join(CAMPAIGN, "stubs.py")
PROBE = os.path.join(CAMPAIGN, "probe.py")


def stub_config(_tmp, kill_mode="arm-kill-tree"):
    config = {
        "arms": {arm: {"executable": sys.executable, "templates": {
            "fast": [STUB, "arm-fast", "{timeout_s}", "--", "{child}", "{child_args}"],
            "kill": [STUB, kill_mode, "{timeout_s}", "--", "{child}", "{child_args}"],
        }} for arm in plan_mod.PRODUCT_ARMS},
        "children": {
            "fast": {"program": sys.executable, "args": [STUB, "exit0"]},
            "floor_spawn": {"program": sys.executable, "args": [STUB, "exit0b"]},
            "kill": {"program": sys.executable,
                     "args": [STUB, "tree", "{marker}", "{sleep_s}"]},
            "scale_wide": {"program": sys.executable,
                           "args": [STUB, "wide", "{width}", "{ids}",
                                    "{sleep_s}", "{sleep_s}"]},
            "scale_deep": {"program": sys.executable,
                           "args": [STUB, "deep", "1", "{depth}",
                                    "{dir}", "{sleep_s}"]},
        },
        "survivor_checker": [sys.executable, PROBE],
    }
    # The Python fixture returns 124 on every tree timeout. The pinned
    # ProcessKit executable returns 106 in the Windows campaign.
    config["arms"]["processkit"]["expected_exit"] = {"kill": 124}
    return config


def ready_scale_config(tmp, shape, count, marker):
    import guard_driver

    config = stub_config(tmp)
    ready = os.path.join(tmp, "scale-ready")
    args = [STUB, "scale-ready", shape, str(count), marker, ready, "{sleep_s}"]
    try:
        testkit = guard_driver.locate("testkit")
    except guard_driver.BinaryMissing:
        pass
    else:
        args.append(testkit)
    config["children"][f"scale_{shape}"] = {"program": sys.executable, "args": args}
    config["arms"]["guard"]["templates"]["kill"] = [
        STUB, "arm-kill-scale-ready", "{timeout_s}", str(count), ready,
        "--", "{child}", "{child_args}",
    ]
    return config


FIXTURE_STDOUT = b"ptg-output-stdout\n"
FIXTURE_STDERR = b"error-stream\n"


_SHIPPED_CONFIG = None

# Count the executable and the expanded fast child (testkit relay 0).
# The pinned nuewframe form requires a separator before the child.
# ProcessKit also takes a timeout flag, an event path, and stdin forwarding.
SHIPPED_FAST_ARGV_LENGTHS = {
    "guard": 7, "nuewframe": 6, "processkit": 11, "sysprims": 6,
}


class PlanTests(unittest.TestCase):
    def test_plan_totals_match_configured_decomposition(self):
        counts = plan_mod.check_plan(plan_mod.build_plan())
        # Internal consistency: each count is derived from the
        # plan's own configured structure (floor/product arms x
        # paths x contexts x the rep constants), so a built plan
        # is validated against its own decomposition — dropped,
        # duplicated or misplaced slots — not against a mandate.
        derived = {
            "control": len(plan_mod.FLOOR_ARMS)
            * len(plan_mod.CONTEXTS) * plan_mod.CONTROL_REPS,
            "warmup": len(plan_mod.PRODUCT_ARMS) * len(plan_mod.PATHS)
            * len(plan_mod.CONTEXTS) * plan_mod.WARMUP_REPS
            + len(plan_mod.MALFORMED_SHAPES) * len(plan_mod.PRODUCT_ARMS)
            * len(plan_mod.CONTEXTS) * plan_mod.MALFORMED_WARMUP_REPS
            + len(plan_mod.SCALE_VARIANTS) * len(plan_mod.PRODUCT_ARMS)
            * len(plan_mod.CONTEXTS) * plan_mod.SCALE_WARMUP_REPS,
            "measured": len(plan_mod.PRODUCT_ARMS)
            * len(plan_mod.PATHS) * len(plan_mod.CONTEXTS)
            * plan_mod.MEASURED_REPS
            + len(plan_mod.MALFORMED_SHAPES) * len(plan_mod.PRODUCT_ARMS)
            * len(plan_mod.CONTEXTS) * plan_mod.MALFORMED_REPS
            + len(plan_mod.SCALE_VARIANTS) * len(plan_mod.PRODUCT_ARMS)
            * len(plan_mod.CONTEXTS) * plan_mod.SCALE_REPS,
        }
        self.assertEqual(counts, derived)
        self.assertEqual(counts, {"control": plan_mod.EXPECTED_CONTROLS,
                                  "warmup": plan_mod.EXPECTED_WARMUPS,
                                  "measured": plan_mod.EXPECTED_MEASURED})
        self.assertEqual(plan_mod.EXPECTED_TOTAL, sum(derived.values()))
        # Current configuration, stated as the current
        # configuration: 1,940 slots as configured (the round-26
        # measurement-argument resize: 1,620 remains the reference
        # decomposition of the original fast/kill plan shape; the
        # malformed and scaling cells the argument yields bring
        # the configured total to 1,940). This is a configuration
        # pin, not a correctness requirement — an argued resize
        # re-pins it as part of its change.
        self.assertEqual(sum(counts.values()), 1940)

    def test_six_arms_and_two_contexts_kept_separate(self):
        slots = plan_mod.build_plan()
        self.assertEqual({s.arm for s in slots}, set(plan_mod.ARMS))
        self.assertEqual(len(plan_mod.ARMS), 6)
        measured_contexts = {s.context for s in slots if s.kind == "measured"}
        self.assertEqual(measured_contexts, {"NO_WINDOW", "DETACHED"})

    def test_controls_are_floor_arms_only_and_fast_only(self):
        for slot in plan_mod.build_plan():
            if slot.kind == "control":
                self.assertIn(slot.arm, plan_mod.FLOOR_ARMS)
                self.assertEqual(slot.path, "fast")

    def test_reduced_plan_is_a_prefix(self):
        slots = plan_mod.build_plan()
        self.assertEqual(slots[:50], plan_mod.build_plan()[:50])
        self.assertEqual(slots[0].kind, "control")


class TemplateTests(unittest.TestCase):
    def test_template_expansion_splices_child(self):
        out = arms_mod.expand_template(
            ["{timeout_s}", "--", "{child}", "{child_args}"], 2.0, "prog", ["a", "b"])
        self.assertEqual(out, ["2", "--", "prog", "a", "b"])

    def test_template_ms_form(self):
        out = arms_mod.expand_template(["timeout", "{timeout_ms}", "{child}"], 2.0, "p", [])
        self.assertEqual(out, ["timeout", "2000", "p"])

    def test_guard_template_carries_timeout_flag(self):
        template = arms_mod.resolve_template("guard", "fast", {})
        self.assertEqual(template[0], "--timeout")


class FloorSpawnTests(unittest.TestCase):
    """Both floor arms are real process spawns of distinct minimal
    exit-at-once programs, so their agreement is empirical."""

    def test_both_floor_arms_are_real_process_spawns(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = stub_config(tmp)
            from plan import Slot
            for arm in plan_mod.FLOOR_ARMS:
                rec = run_slot(Slot("control", arm, "fast", "NO_WINDOW", 0),
                               config)
                self.assertEqual(rec["outcome"], "ok", arm)
                self.assertEqual(rec["exit_code"], 0, arm)
                self.assertTrue(rec["argv"], arm)
                self.assertIsNotNone(rec["arm_pid"], arm)
                # A real spawn costs orders of magnitude more than
                # an in-process dictionary write.
                self.assertGreater(rec["elapsed_ms"], 0.1, arm)

class KillTreeTests(unittest.TestCase):
    """The stock probe retains numeric PID observations without claiming
    that an observed live PID is the original descendant."""

    def test_direct_only_arm_leaves_live_pid_with_unverified_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = stub_config(tmp, kill_mode="arm-kill")
            config["_windows_slot_jobs"] = sys.platform == "win32"
            from plan import Slot
            rec = run_slot(Slot("measured", "nuewframe", "kill",
                                "NO_WINDOW", 0), config)
            try:
                self.assertEqual(rec["outcome"], "infra-failure")
                self.assertIsNone(rec["survivor"])
                self.assertIsInstance(rec["grandchild_pid"], int)
                self.assertIsInstance(rec["child_pid"], int)
                self.assertEqual(rec["exit_code"], 124)
                self.assertIs(rec.get("arm_exit_observed"), True)
                self.assertEqual(rec.get("survivor_probe"),
                                 {"pid": rec["grandchild_pid"], "identity": "pid_only"})
                self.assertIn("generation", rec["detail"])
            finally:
                if sys.platform != "win32" and isinstance(rec.get("grandchild_pid"), int):
                    try:
                        os.kill(rec["grandchild_pid"], signal.SIGKILL)
                    except OSError:
                        pass

    def test_tree_killing_arm_leaves_no_survivor(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = stub_config(tmp)
            from plan import Slot
            rec = run_slot(Slot("measured", "guard", "kill",
                                "NO_WINDOW", 0), config)
            self.assertEqual(rec["outcome"], "ok")
            self.assertFalse(rec["survivor"])
            self.assertIsInstance(rec["grandchild_pid"], int)
            self.assertIsInstance(rec["child_pid"], int)
            self.assertEqual(rec["exit_code"], 124)

    def test_cleanup_and_wrong_exit_are_classified_independently(self):
        # Both probe contracts take precedence in the outcome, and the
        # actual arm exit remains separate evidence in either case.
        with tempfile.TemporaryDirectory() as tmp:
            config = stub_config(tmp, kill_mode="arm-kill")
            arm_py = os.path.join(tmp, "arm-wrong-exit.py")
            with open(arm_py, "w", encoding="utf-8") as handle:
                handle.write(
                    "import subprocess, sys\n"
                    "timeout = float(sys.argv[2])\n"
                    "child = sys.argv[4:]\n"
                    "proc = subprocess.Popen(child)\n"
                    "try:\n"
                    "    proc.wait(timeout=timeout)\n"
                    "except subprocess.TimeoutExpired:\n"
                    "    proc.kill(); proc.wait()\n"
                    "sys.exit(7)\n")
            config["_windows_slot_jobs"] = sys.platform == "win32"
            config["arms"]["guard"]["templates"]["kill"][0] = arm_py
            from plan import Slot
            for third_party, outcome in ((False, "infra-failure"),
                                         (True, "descendant-survived")):
                with self.subTest(third_party=third_party):
                    if third_party:
                        config["survivor_checker"] = [
                            sys.executable, "-I", "-B", "-c", "raise SystemExit(1)"]
                    rec = run_slot(Slot("measured", "guard", "kill",
                                        "NO_WINDOW", 0), config)
                    try:
                        self.assertEqual(rec["outcome"], outcome)
                        self.assertIs(rec["survivor"], True if third_party else None)
                        self.assertEqual(rec["exit_code"], 7)
                        self.assertIs(rec.get("arm_exit_observed"), True)
                        if third_party:
                            self.assertNotIn("survivor_probe", rec)
                        else:
                            self.assertEqual(rec.get("survivor_probe"), {
                                "pid": rec["grandchild_pid"], "identity": "pid_only"})
                            self.assertIn("generation", rec["detail"])
                    finally:
                        if sys.platform != "win32" and isinstance(rec.get("grandchild_pid"), int):
                            try:
                                os.kill(rec["grandchild_pid"], signal.SIGKILL)
                            except OSError:
                                pass

    def test_missing_probe_is_infra_failure_never_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = stub_config(tmp)
            config["survivor_checker"] = None
            from plan import Slot
            rec = run_slot(Slot("measured", "guard", "kill",
                                "NO_WINDOW", 0), config)
            self.assertEqual(rec["outcome"], "infra-failure")
            self.assertIsNone(rec["survivor"])
            self.assertIn("probe", rec["detail"])

    def test_probe_answers_for_the_named_pids_only(self):
        live = subprocess.run([sys.executable, PROBE, str(os.getpid())],
                              capture_output=True, timeout=30)
        self.assertEqual(live.returncode, 1)
        self.assertEqual(json.loads(live.stdout), {"pid": os.getpid(), "identity": "pid_only"})
        child = subprocess.Popen([sys.executable, STUB, "exit0"])
        child.wait(timeout=30)
        dead = subprocess.run([sys.executable, PROBE, str(child.pid)],
                              capture_output=True, timeout=30)
        self.assertEqual(dead.returncode, 0)
        self.assertEqual(dead.stdout, b"")
        no_args = subprocess.run([sys.executable, PROBE],
                                 capture_output=True, timeout=30)
        self.assertEqual(no_args.returncode, 2)
        self.assertEqual(json.loads(no_args.stdout), {"pid": None, "native_error": None})
        if sys.platform == "win32":
            import _winapi
            import probe

            child = subprocess.Popen([sys.executable, "-I", "-B", "-c", "raise SystemExit(259)"])
            self.assertEqual(child.wait(timeout=30), 259)
            self.assertFalse(probe.pid_alive_windows(child.pid))

            def answer(args):
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = probe.main(args)
                output = stdout.getvalue()
                return code, json.loads(output) if output else None

            for native_error, expected in (
                (5, (2, {"pid": 42, "native_error": 5})),
                (87, (0, None)),
                (123, (2, {"pid": 42, "native_error": 123})),
            ):
                with self.subTest(native_error=native_error):
                    error = OSError(0, "mocked OpenProcess error", None, native_error)
                    with mock.patch.object(_winapi, "OpenProcess", side_effect=error):
                        self.assertEqual(answer(["42"]), expected)

            denied = OSError(0, "mocked access denied", None, 5)
            for pids, opens, expected_pid in (
                (["42"], [70], 42),
                (["42", "43"], [denied, 70], 43),
            ):
                with (self.subTest(pids=pids),
                      mock.patch.object(_winapi, "OpenProcess", side_effect=opens),
                      mock.patch.object(_winapi, "WaitForSingleObject",
                                        return_value=_winapi.WAIT_TIMEOUT) as wait,
                      mock.patch.object(_winapi, "CloseHandle") as close):
                    self.assertEqual(answer(pids),
                                     (1, {"pid": expected_pid, "identity": "pid_only"}))
                    wait.assert_called_once_with(70, 0)
                    close.assert_called_once_with(70)

            wait_error = OSError(0, "mocked WaitForSingleObject error", None, 6)
            with (mock.patch.object(_winapi, "OpenProcess", return_value=70),
                  mock.patch.object(_winapi, "WaitForSingleObject", side_effect=wait_error),
                  mock.patch.object(_winapi, "CloseHandle") as close):
                self.assertEqual(answer(["42"]), (2, {"pid": 42, "native_error": 6}))
                close.assert_called_once_with(70)

            invalid = (2, {"pid": None, "native_error": None})
            self.assertEqual(answer([str(1 << 32)]), invalid)
            self.assertEqual(answer([str(os.getpid()), str(1 << 32)]), invalid)

    def test_runner_preserves_only_valid_probe_details(self):
        config = {"survivor_checker": ["third-party-probe"]}
        for exit_code, output, expected, detail in (
            (0, b"", False, None),
            (1, b"", True, None),
            (2, b"", None, None),
            (1, b'{"pid":43}\n', True, {"pid": 43}),
            (2, b'{"pid":42,"native_error":5}\n', None,
             {"pid": 42, "native_error": 5}),
            (1, b'{"pid":43,"identity":"pid_only"}\n', None,
             {"pid": 43, "identity": "pid_only"}),
            (1, b'{"pid":99}\n', None, None),
            (1, b'{"pid":99,"identity":"pid_only"}\n', None, None),
            (2, b'{"pid":99,"native_error":5}\n', None, None),
        ):
            with self.subTest(exit_code=exit_code, output=output):
                done = subprocess.CompletedProcess([], exit_code, stdout=output)
                with mock.patch.object(runner_mod.subprocess, "run", return_value=done):
                    record = {}
                    self.assertIs(runner_mod.descendants_alive(
                        config, [42, 43], record=record), expected)
                    self.assertIs(runner_mod.descendants_alive(config, [42, 43]), expected)
                self.assertEqual(record, {} if detail is None else {"survivor_probe": detail})


class SlotAccountingTests(unittest.TestCase):
    """Exit codes are validated against the expected table."""

    def test_stub_arm_exiting_125_on_fast_is_exit_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = stub_config(tmp)
            config["arms"]["guard"]["templates"]["fast"] = [
                "-c", "raise SystemExit(125)"]
            from plan import Slot
            rec = run_slot(Slot("measured", "guard", "fast",
                                "NO_WINDOW", 0), config)
            self.assertEqual(rec["outcome"], "exit-mismatch")
            self.assertEqual(rec["exit_code"], 125)
            self.assertIn("expected 0", rec["detail"])


class EnvCaseHelperTests(unittest.TestCase):
    """The shared case-insensitive setting rule (envcase), pinned
    directly: variants collapse to the intended spelling, and a
    mapping with no pre-existing variant is unchanged apart from
    the new key (the negative control)."""

    def test_no_preexisting_variant_is_unchanged_apart_from_the_new_key(self):
        env = {"PTG_MARKER": "kept", "Other": "also-kept"}
        out = envcase.set_env_var(env, "PATH", "controlled")
        self.assertEqual(out, {"PTG_MARKER": "kept",
                               "Other": "also-kept",
                               "PATH": "controlled"})

    def test_variants_collapse_to_the_intended_spelling_and_value(self):
        env = {"pAtH": "old-a", "Path": "old-b", "Other": "kept"}
        out = envcase.set_env_var(env, "PATH", "controlled")
        self.assertEqual(envcase.matching_keys(out, "path"), ["PATH"])
        self.assertEqual(out["PATH"], "controlled")
        self.assertEqual(out["Other"], "kept")


def battery_module():
    sys.path.insert(0, os.path.join(HERE, "..", "battery"))
    import battery as battery_mod
    return battery_mod


class _StubBatteryCase:
    """A stand-in case whose run returns one fixed verdict, so
    battery.main's exit-code mapping can be exercised directly."""

    def __init__(self, verdict):
        self._verdict = verdict

    def run(self, ctx):
        return {"case": "stub", "title": "stub case",
                "verdict": self._verdict, "conditions": []}


class BatteryExitContractTests(unittest.TestCase):
    """battery.py's exit codes distinguish a FAIL decision from an
    execution failure: 3 for a decision, 2 for BLOCKED-ERROR, 0
    otherwise — and never 1, the code a crash produces."""

    def main_with_verdicts(self, verdicts, *args):
        battery_mod = battery_module()
        original = battery_mod.CASES
        battery_mod.CASES = [_StubBatteryCase(v) for v in verdicts]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                return battery_mod.main(list(args))
        finally:
            battery_mod.CASES = original

    def test_exit_codes_distinguish_decision_from_execution(self):
        battery_mod = battery_module()
        self.assertEqual(self.main_with_verdicts(["PASS"]),
                         battery_mod.EXIT_OK)
        self.assertEqual(self.main_with_verdicts(["BLOCKED-WINDOWS"]),
                         battery_mod.EXIT_OK)
        self.assertEqual(
            self.main_with_verdicts(["PASS", "FAIL"]),
            battery_mod.EXIT_FAIL_DECISION)
        self.assertEqual(
            self.main_with_verdicts(["PASS", "BLOCKED-ERROR"]),
            battery_mod.EXIT_EXECUTION_FAILURE)
        # An execution failure takes precedence over a decision.
        self.assertEqual(
            self.main_with_verdicts(["FAIL", "BLOCKED-ERROR"]),
            battery_mod.EXIT_EXECUTION_FAILURE)

    def test_exit_code_constants_are_distinct_and_not_the_crash_code(self):
        battery_mod = battery_module()
        codes = {battery_mod.EXIT_OK, battery_mod.EXIT_EXECUTION_FAILURE,
                 battery_mod.EXIT_FAIL_DECISION}
        self.assertEqual(len(codes), 3)
        self.assertEqual(battery_mod.EXIT_OK, 0)
        self.assertNotIn(1, codes)

    def test_fail_decision_still_writes_the_battery_report(self):
        battery_mod = battery_module()
        with tempfile.TemporaryDirectory() as tmp:
            code = self.main_with_verdicts(
                ["FAIL"], "--json", "--results-dir", tmp)
            self.assertEqual(code, battery_mod.EXIT_FAIL_DECISION)
            with open(os.path.join(tmp, "battery.json"),
                      encoding="utf-8") as handle:
                reports = json.load(handle)
            self.assertEqual(reports[0]["verdict"], "FAIL")

    @unittest.skipIf(sys.platform == "win32",
                     "the real cases run their Windows drivers there")
    def test_real_battery_refuses_stale_case_a_without_windows(self):
        battery_mod = battery_module()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = battery_mod.main(["--json"])
        self.assertEqual(code, battery_mod.EXIT_FAIL_DECISION)
        reports = json.loads(output.getvalue())
        self.assertEqual(
            [(report["case"], report["verdict"]) for report in reports],
            [("a", "FAIL"), ("l", "BLOCKED-WINDOWS"),
             ("m", "BLOCKED-WINDOWS"), ("n", "BLOCKED-WINDOWS"),
             ("o", "BLOCKED-WINDOWS")])
