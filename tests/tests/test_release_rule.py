# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Release-rule family: the registered release rule of the Windows speed set, the
contingent rule for 1.x beside it, and the verdicts that the review record prints.
These tests run anywhere; they judge hand-made intervals and replay synthetic sessions.
"""

import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))

import windows_data_room as room        # noqa: E402
import windows_release_speed as speed   # noqa: E402

RELEASE = ("guard", "baseline", "nuewframe")
RIVALS = ("guard", "sysprims", "processkit")


def contrasts(arm, median, p95, **per_context):
    """One arm's intervals in both contexts. A context named in per_context takes its own
    (median, p95) pair of intervals."""
    rows = []
    for context in speed.CONTEXTS:
        for quantile, interval in zip(speed.QUANTILES, per_context.get(context, (median, p95))):
            rows.append({"context": context, "rival": arm, "quantile": quantile,
                         "guard_minus_rival_ms": sum(interval) / 2,
                         "simultaneous_95_ms": list(interval)})
    return rows


def session(name, arms, rows, control=False, descriptive=False, complete=True):
    verdicts = {} if descriptive else speed.finish_line(rows, arms, control)
    return {"name": name, "arms": list(arms), "control": control, "descriptive": descriptive,
            "complete": complete, "finish_line": verdicts, "paired_intervals": rows}


def release(name, nuewframe_median=(0.8, 1.2), nuewframe_p95=(5.5, 8.0),
            baseline_median=(-0.9, -0.3), baseline_p95=(-1.0, 0.4), **options):
    return session(name, RELEASE, contrasts("baseline", baseline_median, baseline_p95)
                   + contrasts("nuewframe", nuewframe_median, nuewframe_p95), **options)


def control(name="control", median=(-0.1, 0.1)):
    return session(name, RELEASE, contrasts("baseline", median, (-0.5, 0.5))
                   + contrasts("nuewframe", (2.0, 2.5), (3.0, 6.0)), control=True)


def rivals(name="rivals", sysprims_p95=(-9.0, -2.0), processkit_p95=(-9.0, 0.5), **options):
    return session(name, RIVALS, contrasts("sysprims", (-6.0, -4.0), sysprims_p95)
                   + contrasts("processkit", (-7.0, -5.0), processkit_p95), **options)


def full_set(**release_options):
    """A set whose release sessions miss the original Nuewframe budget at the tail only."""
    return [control(), release("release-1", **release_options), release("release-2"), rivals()]


class OriginalRuleTests(unittest.TestCase):
    """The registered rule is the verdict of record; the contingent rule leaves it as it is."""

    def test_original_rule_figures_are_unchanged(self):
        self.assertEqual(speed.FINISH_LINE, {
            "nuewframe": {"median_upper_at_most_ms": 3.0, "p95_lower_at_most_ms": 5.0},
            "baseline": {"median_lower_at_most_ms": 0.0, "void_when_median_upper_above_ms": 1.5},
            "control": {"median_interval_contains_ms": 0.0},
            "sysprims": {"median_upper_below_ms": 0.0},
            "processkit": {"median_upper_below_ms": 0.0}})

    def test_original_verdicts_are_unchanged(self):
        meets = contrasts("baseline", (-0.9, -0.3), (-1.0, 0.4)) + contrasts("nuewframe", (2.0, 3.0), (5.0, 9.0))
        self.assertEqual(speed.finish_line(meets, RELEASE), {"baseline": "pass", "nuewframe": "pass"})
        tail = contrasts("baseline", (-0.2, 1.6), (0.0, 1.0)) + contrasts("nuewframe", (2.0, 3.0), (5.001, 9.0))
        self.assertEqual(speed.finish_line(tail, RELEASE), {"baseline": "void", "nuewframe": "fail"})
        median = contrasts("baseline", (0.1, 0.4), (0.0, 1.0)) + contrasts("nuewframe", (2.0, 3.001), (1.0, 2.0))
        self.assertEqual(speed.finish_line(median, RELEASE), {"baseline": "fail", "nuewframe": "fail"})
        self.assertEqual(speed.finish_line(contrasts("baseline", (-0.1, 0.1), (0.0, 1.0)), RELEASE, True),
                         {"control": "pass"})
        beaten = contrasts("sysprims", (-6.0, -0.001), (1.0, 2.0)) + contrasts("processkit", (-6.0, 0.0), (1.0, 2.0))
        self.assertEqual(speed.finish_line(beaten, RIVALS), {"sysprims": "pass", "processkit": "fail"})

    def test_contingent_rule_never_changes_what_it_reads(self):
        sessions = full_set()
        before = copy.deepcopy(sessions)
        speed.contingent_set(sessions)
        for entry in sessions:
            speed.contingent_line(entry["paired_intervals"], entry["finish_line"])
        self.assertEqual(sessions, before)


class ContingentSessionTests(unittest.TestCase):
    """The conditions of one session under the contingent rule for 1.x."""

    def test_contingent_rule_figures_are_the_registered_ones(self):
        self.assertEqual(speed.CONTINGENT_LINE, {
            "applies_when_original_nuewframe_is": "fail",
            "nuewframe": {"median_upper_at_most_ms": 3.0, "p95_lower_at_most_ms": 10.0},
            "baseline": {"original_verdict": "pass", "p95_lower_at_most_ms": 0.0},
            "control": {"original_verdict": "pass"},
            "sysprims": {"original_verdict": "pass", "p95_lower_at_most_ms": 0.0},
            "processkit": {"original_verdict": "pass", "p95_lower_at_most_ms": 0.0},
            "release_sessions_at_least": 2})
        self.assertEqual(speed.CONTINGENT_LINE["nuewframe"]["median_upper_at_most_ms"],
                         speed.FINISH_LINE["nuewframe"]["median_upper_at_most_ms"])

    def nuewframe(self, median, p95, **per_context):
        rows = contrasts("nuewframe", median, p95, **per_context)
        return speed.contingent_line(rows, {"nuewframe": "fail"})["nuewframe"]

    def test_nuewframe_limits_are_inclusive_and_hold_in_both_contexts(self):
        self.assertEqual(self.nuewframe((1.0, 3.0), (10.0, 14.0)), "pass")
        self.assertEqual(self.nuewframe((1.0, 3.001), (6.0, 9.0)), "fail")
        self.assertEqual(self.nuewframe((1.0, 2.0), (10.001, 14.0)), "fail")
        for context in speed.CONTEXTS:
            self.assertEqual(self.nuewframe((1.0, 2.0), (6.0, 9.0), **{context: ((1.0, 3.1), (6.0, 9.0))}), "fail")
            self.assertEqual(self.nuewframe((1.0, 2.0), (6.0, 9.0), **{context: ((1.0, 2.0), (10.5, 12.0))}), "fail")

    def test_nuewframe_limits_read_the_registered_bounds(self):
        # The median limit reads the upper bound and the tail limit reads the lower bound.
        self.assertEqual(self.nuewframe((-5.0, 3.5), (0.0, 1.0)), "fail")
        self.assertEqual(self.nuewframe((2.9, 3.0), (9.9, 500.0)), "pass")

    def test_shipping_guard_needs_its_original_pass_and_no_tail_slowdown(self):
        def judged(verdict, p95):
            rows = contrasts("baseline", (-0.5, 0.5), p95)
            return speed.contingent_line(rows, {"baseline": verdict})["baseline"]
        self.assertEqual(judged("pass", (0.0, 3.0)), "pass")
        self.assertEqual(judged("pass", (0.001, 3.0)), "fail")
        self.assertEqual(judged("fail", (-1.0, 1.0)), "fail")
        self.assertEqual(judged("void", (-1.0, 1.0)), "void")
        self.assertEqual(judged("void", (0.5, 1.0)), "fail")

    def test_cleanup_rivals_need_their_original_pass_and_no_tail_slowdown(self):
        for arm in ("sysprims", "processkit"):
            def judged(verdict, p95):
                return speed.contingent_line(contrasts(arm, (-6.0, -4.0), p95), {arm: verdict})[arm]
            self.assertEqual(judged("pass", (-3.0, 2.0)), "pass")
            self.assertEqual(judged("pass", (0.0, 2.0)), "pass")
            self.assertEqual(judged("pass", (0.2, 2.0)), "fail")
            self.assertEqual(judged("fail", (-3.0, -1.0)), "fail")

    def test_control_keeps_its_original_verdict(self):
        rows = contrasts("baseline", (-0.1, 0.1), (5.0, 6.0))
        self.assertEqual(speed.contingent_line(rows, {"control": "pass"}), {"control": "pass"})
        self.assertEqual(speed.contingent_line(rows, {"control": "fail"}), {"control": "fail"})

    def test_only_arms_with_an_original_verdict_are_judged(self):
        rows = contrasts("nuewframe", (1.0, 2.0), (6.0, 9.0)) + contrasts("noconsole", (0.0, 1.0), (0.0, 1.0))
        self.assertEqual(speed.contingent_line(rows, {}), {})


class ContingentSetTests(unittest.TestCase):
    """The contingent verdict of a whole set."""

    def test_not_applied_when_every_release_session_meets_the_original_budget(self):
        result = speed.contingent_set([control(), release("release-1", nuewframe_p95=(3.0, 6.0)),
                                       release("release-2", nuewframe_p95=(4.9, 6.0)), rivals()])
        self.assertEqual(result["original_nuewframe"], {"release-1": "pass", "release-2": "pass"})
        self.assertFalse(result["applied"])
        self.assertEqual(result["verdict"], "not applied")

    def test_shipping_guard_alone_never_applies_the_rule(self):
        # The control session judges the shipping guard against Nuewframe; that is not a release session.
        failing_control = session("control", RELEASE, contrasts("baseline", (-0.1, 0.1), (-0.5, 0.5))
                                  + contrasts("nuewframe", (3.5, 4.0), (9.0, 12.0)), control=True)
        result = speed.contingent_set([failing_control, release("release-1", nuewframe_p95=(3.0, 6.0)),
                                       release("release-2", nuewframe_p95=(3.0, 6.0)), rivals()])
        self.assertEqual(result["verdict"], "not applied")

    def test_tail_only_miss_passes_when_every_condition_holds(self):
        result = speed.contingent_set(full_set())
        self.assertEqual(result["original_nuewframe"], {"release-1": "fail", "release-2": "fail"})
        self.assertTrue(result["applied"])
        self.assertEqual((result["verdict"], result["reasons"]), ("pass", []))

    def test_one_failing_release_session_applies_the_rule_to_the_whole_set(self):
        result = speed.contingent_set([control(), release("release-1"),
                                       release("release-2", nuewframe_p95=(3.0, 6.0)), rivals()])
        self.assertEqual(result["original_nuewframe"], {"release-1": "fail", "release-2": "pass"})
        self.assertEqual(result["verdict"], "pass")

    def test_median_miss_fails_under_both_rules(self):
        result = speed.contingent_set(full_set(nuewframe_median=(2.8, 3.2), nuewframe_p95=(1.0, 2.0)))
        self.assertEqual(result["original_nuewframe"]["release-1"], "fail")
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result["reasons"], ["release-1: the nuewframe conditions are not met"])

    def test_tail_beyond_the_backstop_fails(self):
        result = speed.contingent_set(full_set(nuewframe_p95=(10.5, 14.0)))
        self.assertEqual(result["verdict"], "fail")

    def test_tail_slowdown_against_a_like_for_like_program_fails(self):
        self.assertEqual(speed.contingent_set(full_set(baseline_p95=(0.3, 1.0)))["verdict"], "fail")
        for change in ({"sysprims_p95": (0.4, 2.0)}, {"processkit_p95": (0.4, 2.0)}):
            sessions = [control(), release("release-1"), release("release-2"), rivals(**change)]
            self.assertEqual(speed.contingent_set(sessions)["verdict"], "fail")

    def test_regression_against_the_shipping_guard_fails(self):
        self.assertEqual(speed.contingent_set(full_set(baseline_median=(0.1, 0.6)))["verdict"], "fail")

    def test_failed_control_voids_the_set_whatever_else_holds(self):
        for release_options in ({}, {"nuewframe_p95": (10.5, 14.0)}):
            sessions = [control(median=(0.1, 0.3)), release("release-1", **release_options),
                        release("release-2"), rivals()]
            result = speed.contingent_set(sessions)
            self.assertEqual(result["verdict"], "void")
            self.assertIn("control: the control failed, which voids the set", result["reasons"])

    def test_missing_incomplete_or_void_sessions_void_the_set(self):
        cases = {
            "one release session": [control(), release("release-1"), rivals()],
            "no rivals session": [control(), release("release-1"), release("release-2")],
            "no control": [release("release-1"), release("release-2"), rivals()],
            "void baseline": full_set(baseline_median=(-0.4, 1.6)),
            "incomplete release": [control(), release("release-1", complete=False), release("release-2"), rivals()],
            "incomplete rivals": [control(), release("release-1"), release("release-2"), rivals(complete=False)],
            "pair roster without a baseline": [
                control(), release("release-1"), rivals(),
                session("release-2", ("guard", "nuewframe"), contrasts("nuewframe", (0.8, 1.2), (5.5, 8.0)))],
        }
        for label, sessions in cases.items():
            with self.subTest(label):
                result = speed.contingent_set(sessions)
                self.assertEqual(result["verdict"], "void")
                self.assertTrue(result["reasons"])

    def test_demonstrated_failure_outranks_a_missing_session(self):
        result = speed.contingent_set([control(), release("release-1", nuewframe_p95=(10.5, 14.0))])
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result["reasons"][0], "release-1: the nuewframe conditions are not met")

    def test_descriptive_sessions_are_not_judged(self):
        battery = release("battery-release", descriptive=True)
        self.assertEqual(speed.contingent_set([battery])["verdict"], "not applied")
        result = speed.contingent_set(full_set() + [battery])
        self.assertEqual(result["verdict"], "pass")
        self.assertNotIn("battery-release", result["conditions"])

    def test_sessions_of_a_set_need_distinct_names(self):
        with self.assertRaises(ValueError):
            speed.contingent_set([control(), release("release-1"), release("release-1"), rivals()])


def row(slot, elapsed_ns):
    out, err = (speed.RELAY[f"expected_{stream}"].encode() for stream in ("stdout", "stderr"))
    return {"slot": speed.slot_key(slot), "outcome": "ok", "original_exit": 0, "original_wait": True,
            "elapsed_ns": elapsed_ns, "launch_wait_offsets_ns": [1000, elapsed_ns - 1000],
            "active_before": 0, "active_after": 0, "forced": False,
            "output_stdout_len": len(out), "output_stdout_sha256": hashlib.sha256(out).hexdigest(),
            "output_stdout_match": True, "output_stderr_len": len(err),
            "output_stderr_sha256": hashlib.sha256(err).hexdigest(), "output_stderr_match": True}


def write_session(folder, arms, elapsed, control=False):
    """Save one synthetic session and the summary that its replay produces."""
    folder.mkdir(parents=True)
    slots = speed.schedule(arms)
    design = {"arch": "x64", "arms": list(arms), "blocks_per_context": speed.BLOCKS,
              "warmup_blocks_per_context": speed.WARMUPS, "descriptive": False, "control": control,
              "order": [speed.slot_key(slot) for slot in slots], "images": {}, "machine": {},
              "finish_line": speed.FINISH_LINE, "contingent_line": speed.CONTINGENT_LINE}
    (folder / "design.json").write_text(json.dumps(design), encoding="utf-8")
    with (folder / "rows.jsonl").open("w", encoding="utf-8") as handle:
        for slot in slots:
            handle.write(json.dumps(row(slot, elapsed(slot))) + "\n")
    with contextlib.redirect_stdout(io.StringIO()):
        summary = speed.replay(folder)
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def timing(offsets_ms, slow_extra_ms=None):
    """Elapsed time by arm: a fixed offset, a small spread by block, and a slow fifth of the
    blocks for the arms named in slow_extra_ms."""
    slow_extra_ms = slow_extra_ms or {}

    def elapsed(slot):
        slow = slow_extra_ms.get(slot.arm, 0.0) if slot.rep % 5 == 0 else 0.0
        return round((offsets_ms[slot.arm] + slow + 0.001 * (slot.rep % 7)) * 1e6)
    return elapsed


class ReviewRecordTests(unittest.TestCase):
    """The review record prints both verdicts, the registered one first."""

    def test_record_prints_both_verdicts_side_by_side(self):
        text = "\n".join(room._set_section(full_set()))
        self.assertIn("## Verdicts of this set", text)
        self.assertIn('| release-1 | guard, baseline, nuewframe | {"baseline": "pass", "nuewframe": "fail"} | '
                      '{"baseline": "pass", "nuewframe": "pass"} |', text)
        self.assertIn("| control | guard, baseline, nuewframe (identical-build control) |", text)
        self.assertIn("- Nuewframe budget under the registered rule (verdict of record): "
                      "not met in release-1, release-2.", text)
        self.assertIn("- Contingent rule for 1.x: pass.", text)
        self.assertIn("| release-1 | DETACHED | p95 | 6.750 | [5.500, 8.000] | lower bound at most 5.0 | not met | "
                      "lower bound at most 10.0 | met |", text)
        self.assertIn("| release-2 | NO_WINDOW | median | 1.000 | [0.800, 1.200] | upper bound at most 3.0 | met | "
                      "upper bound at most 3.0 | met |", text)
        self.assertIn("does not meet the original Nuewframe budget, and that verdict stands", text)
        self.assertLess(text.index("Nuewframe budget under the registered rule"),
                        text.index("Contingent rule for 1.x: pass"))

    def test_record_states_a_failure_under_both_rules(self):
        text = "\n".join(room._set_section(full_set(nuewframe_median=(2.8, 3.2))))
        self.assertIn("- Contingent rule for 1.x: fail.", text)
        self.assertIn("  - release-1: the nuewframe conditions are not met.", text)
        self.assertIn("meets neither the original Nuewframe budget nor the contingent rule", text)
        self.assertIn("| upper bound at most 3.0 | not met | upper bound at most 3.0 | not met |", text)

    def test_record_names_what_must_be_run_again(self):
        text = "\n".join(room._set_section([control(), release("release-1"), rivals()]))
        self.assertIn("- Contingent rule for 1.x: void.", text)
        self.assertIn("  - the set holds 1 release sessions and the rule needs 2.", text)
        self.assertIn("cannot be judged on this set until the sessions named above are run again", text)

    def test_record_reports_not_applied_without_the_contingent_limits(self):
        sessions = [control(), release("release-1", nuewframe_p95=(3.0, 6.0)),
                    release("release-2", nuewframe_p95=(3.0, 6.0)), rivals(),
                    release("battery-release", descriptive=True)]
        text = "\n".join(room._set_section(sessions))
        self.assertIn("met in every release session (release-1, release-2).", text)
        self.assertIn("- Contingent rule for 1.x: not applied, because no release session fails the original "
                      "Nuewframe budget.", text)
        self.assertIn("| battery-release | guard, baseline, nuewframe | descriptive, no verdict | "
                      "descriptive, no verdict |", text)
        self.assertNotIn("1.x limit", text)

    def test_record_of_a_replayed_set_carries_both_verdicts(self):
        # A synthetic set: the candidate is 1 ms above Nuewframe at the median and has a slow
        # fifth of blocks, so it misses the original budget at the tail only. The shipping
        # guard and both rivals that accept cleanup are slower, with the same slow fifth.
        release_timing = timing({"guard": 21.0, "baseline": 21.5, "nuewframe": 20.0},
                                {"guard": 7.0, "baseline": 7.0})
        sessions = {
            "control": (RELEASE, timing({"guard": 21.5, "baseline": 21.5, "nuewframe": 20.0}), True),
            "release-1": (RELEASE, release_timing, False),
            "release-2": (RELEASE, release_timing, False),
            "rivals": (RIVALS, timing({"guard": 21.0, "sysprims": 26.0, "processkit": 27.0},
                                      {"guard": 7.0, "sysprims": 7.0, "processkit": 7.0}), False),
        }
        blocks = speed.BLOCKS
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(speed, "DRAWS", 400):
            try:
                speed.set_blocks(speed.LEGACY_BLOCKS)
                root = Path(temporary)
                summaries = {name: write_session(root / name, arms, elapsed, is_control)
                             for name, (arms, elapsed, is_control) in sessions.items()}
                index = room.build(root / "data-room", [root / name for name in sessions])
                text = index.read_text(encoding="utf-8")
                digest = hashlib.sha256(index.read_bytes()).hexdigest()
                manifest = json.loads((root / "data-room" / "manifest.json").read_text(encoding="utf-8"))
            finally:
                speed.set_blocks(blocks)
        self.assertEqual(summaries["release-1"]["finish_line"], {"baseline": "pass", "nuewframe": "fail"})
        self.assertEqual(summaries["control"]["finish_line"]["control"], "pass")
        self.assertEqual(summaries["rivals"]["finish_line"], {"sysprims": "pass", "processkit": "pass"})
        self.assertNotIn("contingent", json.dumps(summaries))
        self.assertLess(text.index("## Verdicts of this set"), text.index("## control (registered design)"))
        self.assertIn("not met in release-1, release-2.", text)
        self.assertIn("- Contingent rule for 1.x: pass.", text)
        self.assertEqual(text.count("- Replay: reproduces the saved summary"), 4)
        self.assertIn('- Release rule: {"baseline": "pass", "nuewframe": "fail"}\n'
                      '- Contingent rule for 1.x, conditions of this session: '
                      '{"baseline": "pass", "nuewframe": "pass"}', text)
        self.assertEqual(manifest["README.md"], digest)


if __name__ == "__main__":
    unittest.main()
