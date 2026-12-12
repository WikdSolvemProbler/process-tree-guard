# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Output-observation family: the runner observes the fast path's output.

The fast child is an output workload (the stub relay here, testkit
"relay" in the shipped configuration): it emits a known stdout
line and a known stderr line. Every fast slot's streams are
captured to per-slot files and checked against the expected bytes
the configuration names; a slot that returns the expected exit
code but drops or alters the child's output is classified
"output-mismatch", never "ok". Kill slots carry no output
observation: the kill child's product is the tree it leaves,
judged by the survivor probe.
"""

import hashlib
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CAMPAIGN = os.path.join(HERE, "..", "campaign")
sys.path.insert(0, CAMPAIGN)

import plan as plan_mod          # noqa: E402
from plan import Slot            # noqa: E402
from runner import run_slot      # noqa: E402

STUB = os.path.join(CAMPAIGN, "stubs.py")
PROBE = os.path.join(CAMPAIGN, "probe.py")

EXPECTED_STDOUT = "ptg-output-stdout\n"
EXPECTED_STDERR = "error-stream\n"
STDOUT_SHA = hashlib.sha256(EXPECTED_STDOUT.encode("utf-8")).hexdigest()
STDERR_SHA = hashlib.sha256(EXPECTED_STDERR.encode("utf-8")).hexdigest()
EMPTY_SHA = hashlib.sha256(b"").hexdigest()


def output_config(fast_modes=None):
    """A stub-tier campaign configuration whose fast child is the
    relay output workload, with the expected bytes named as
    configuration data. fast_modes maps an arm to the stub mode
    its fast template uses (default "arm-fast": a faithful arm);
    the negative controls name "arm-fast-mute" (suppresses the
    child's output) or "arm-fast-garble" (alters its stdout)."""
    fast_modes = fast_modes or {}
    config = {
        "arms": {arm: {"executable": sys.executable, "templates": {
            "fast": [STUB, fast_modes.get(arm, "arm-fast"), "{timeout_s}",
                     "--", "{child}", "{child_args}"],
            "kill": [STUB, "arm-kill-tree", "{timeout_s}", "--",
                     "{child}", "{child_args}"],
        }} for arm in plan_mod.PRODUCT_ARMS},
        "children": {
            "fast": {"program": sys.executable,
                     "args": [STUB, "relay", "0"],
                     "stdin": "ptg-output-stdout",
                     "expected_stdout": EXPECTED_STDOUT,
                     "expected_stderr": EXPECTED_STDERR},
            "floor_spawn": {"program": sys.executable,
                            "args": [STUB, "exit0b"]},
            "kill": {"program": sys.executable,
                     "args": [STUB, "tree", "{marker}", "{sleep_s}"]},
        },
        "survivor_checker": [sys.executable, PROBE],
    }
    return config


class OutputCaptureTests(unittest.TestCase):
    """Stub tier, exercised on any platform: the runner captures
    each fast slot's streams and judges them against the
    configuration's expected bytes."""

    def test_fast_slot_records_matching_output_observation(self):
        config = output_config()
        rec = run_slot(Slot("measured", "guard", "fast",
                            "NO_WINDOW", 0), config)
        self.assertEqual(rec["outcome"], "ok", f"slot record: {rec!r}")
        self.assertEqual(rec["exit_code"], 0)
        self.assertEqual(rec["output_stdout_sha256"], STDOUT_SHA)
        self.assertEqual(rec["output_stderr_sha256"], STDERR_SHA)
        self.assertEqual(rec["output_stdout_len"],
                         len(EXPECTED_STDOUT))
        self.assertEqual(rec["output_stderr_len"],
                         len(EXPECTED_STDERR))
        self.assertTrue(rec["output_stdout_match"])
        self.assertTrue(rec["output_stderr_match"])

    def test_mute_arm_is_output_mismatch_with_the_expected_exit_code(self):
        # The negative control: the arm returns the expected exit
        # code (0) but suppresses both of the child's streams.
        # It must not be classified fully correct.
        config = output_config(fast_modes={"processkit": "arm-fast-mute"})
        rec = run_slot(Slot("measured", "processkit", "fast",
                            "NO_WINDOW", 0), config)
        self.assertEqual(rec["exit_code"], 0)
        self.assertEqual(rec["outcome"], "output-mismatch")
        self.assertFalse(rec["output_stdout_match"])
        self.assertFalse(rec["output_stderr_match"])
        self.assertEqual(rec["output_stdout_sha256"], EMPTY_SHA)
        self.assertIn("output did not match", rec["detail"])

    def test_garble_arm_alters_stdout_and_is_output_mismatch(self):
        config = output_config(fast_modes={"sysprims": "arm-fast-garble"})
        rec = run_slot(Slot("measured", "sysprims", "fast",
                            "NO_WINDOW", 0), config)
        self.assertEqual(rec["exit_code"], 0)
        self.assertEqual(rec["outcome"], "output-mismatch")
        self.assertFalse(rec["output_stdout_match"])
        self.assertTrue(rec["output_stderr_match"])

    def test_kill_slot_carries_no_output_observation(self):
        config = output_config()
        rec = run_slot(Slot("measured", "guard", "kill",
                            "NO_WINDOW", 0), config)
        self.assertEqual(rec["outcome"], "ok")
        for field in ("output_stdout_sha256",
                      "output_stderr_sha256",
                      "output_stdout_len", "output_stderr_len",
                      "output_stdout_match",
                      "output_stderr_match"):
            self.assertIsNone(rec[field], field)

    def test_floor_slots_carry_the_observation_their_child_defines(self):
        config = output_config()
        direct = run_slot(Slot("control", "floor-direct", "fast",
                               "NO_WINDOW", 0), config)
        self.assertEqual(direct["outcome"], "ok")
        self.assertTrue(direct["output_stdout_match"])
        self.assertTrue(direct["output_stderr_match"])
        # The floor-spawn child names no expected bytes: its
        # (empty) streams are digested, with no verdict.
        spawn = run_slot(Slot("control", "floor-spawn", "fast",
                              "NO_WINDOW", 0), config)
        self.assertEqual(spawn["outcome"], "ok")
        self.assertEqual(spawn["output_stdout_sha256"], EMPTY_SHA)
        self.assertEqual(spawn["output_stderr_sha256"], EMPTY_SHA)
        self.assertIsNone(spawn["output_stdout_match"])
        self.assertIsNone(spawn["output_stderr_match"])


class ShippedConfigTests(unittest.TestCase):
    def test_shipped_config_names_the_output_workload(self):
        cfg_path = os.path.join(HERE, "..", "benchmark",
                                "windows-release-config.json")
        with open(cfg_path, encoding="utf-8") as handle:
            config = json.load(handle)
        fast = config["children"]["fast"]
        self.assertEqual(fast["args"], ["relay", "0"])
        self.assertEqual(fast["expected_stdout"],
                         fast["stdin"] + "\n")
        self.assertEqual(fast["expected_stderr"], "error-stream\n")


if __name__ == "__main__":
    unittest.main()
