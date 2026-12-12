# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Release-rule family: the registered release rule of the Windows speed set, the
normalized contingent rule for 1.x beside it, and the verdicts that the review record prints.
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


WITHIN, EDGE, BEYOND = ((0.90, 1.02), (0.88, 1.08)), ((1.02, 1.07), (1.04, 1.16)), ((1.03, 1.06), (1.15, 1.30))


def contrasts(arm, median, p95, ratios=WITHIN, **per_context):
    """One arm's intervals in both contexts: the differences in ms that the original rule
    reads, and the (median, p95) ratio intervals that the contingent rule reads. A context
    named in per_context takes its own pair of ratio intervals."""
    rows = []
    for context in speed.CONTEXTS:
        for quantile, interval, ratio in zip(speed.QUANTILES, (median, p95), per_context.get(context, ratios)):
            rows.append({"context": context, "rival": arm, "quantile": quantile,
                         "guard_minus_rival_ms": sum(interval) / 2, "simultaneous_95_ms": list(interval),
                         "guard_over_rival": sum(ratio) / 2, "simultaneous_95_ratio": list(ratio)})
    return rows


def session(name, arms, rows, control=False, descriptive=False, complete=True):
    verdicts = {} if descriptive else speed.finish_line(rows, arms, control)
    return {"name": name, "arms": list(arms), "control": control, "descriptive": descriptive,
            "complete": complete, "finish_line": verdicts, "paired_intervals": rows}


def release(name, nuewframe_p95=(5.5, 8.0), nuewframe_ratios=BEYOND, baseline_median=(-0.9, -0.3),
            baseline_ratios=WITHIN, **options):
    """A release session. By default it misses the original Nuewframe budget at the tail and
    is demonstrably more than 10% above Nuewframe at p95."""
    return session(name, RELEASE, contrasts("baseline", baseline_median, (-1.0, 0.4), baseline_ratios)
                   + contrasts("nuewframe", (0.8, 1.2), nuewframe_p95, nuewframe_ratios), **options)


def control(name="control", median=(-0.1, 0.1)):
    return session(name, RELEASE, contrasts("baseline", median, (-0.5, 0.5))
                   + contrasts("nuewframe", (2.0, 2.5), (3.0, 6.0), BEYOND), control=True)


def rivals(name="rivals", sysprims_median=(-6.0, -4.0), sysprims_ratios=WITHIN, processkit_ratios=WITHIN,
           **options):
    return session(name, RIVALS, contrasts("sysprims", sysprims_median, (-9.0, -2.0), sysprims_ratios)
                   + contrasts("processkit", (-7.0, -5.0), (-9.0, 0.5), processkit_ratios), **options)


def full_set(**release_options):
    return [control(), release("release-1", **release_options), release("release-2"), rivals()]


FINDING = "the guard is demonstrably more than 10% above nuewframe"
UNSHOWN = "the guard is not shown to be within 10% of"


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

    def test_original_verdicts_do_not_read_the_ratios(self):
        for ratios in (WITHIN, EDGE, BEYOND):
            rows = contrasts("baseline", (-0.9, -0.3), (-1.0, 0.4), ratios) + contrasts(
                "nuewframe", (2.0, 3.0), (5.0, 9.0), ratios)
            self.assertEqual(speed.finish_line(rows, RELEASE), {"baseline": "pass", "nuewframe": "pass"})

    def test_contingent_rule_never_changes_what_it_reads(self):
        sessions = full_set()
        before = copy.deepcopy(sessions)
        speed.contingent_set(sessions)
        for entry in sessions:
            speed.contingent_line(entry["paired_intervals"], entry["finish_line"])
        self.assertEqual(sessions, before)


class NormalizedConditionTests(unittest.TestCase):
    """The one condition of the contingent rule for 1.x, the same for every comparison program."""

    PROGRAMS = ("baseline", "sysprims", "processkit", "nuewframe")

    def state(self, arm, ratios=WITHIN, **per_context):
        rows = contrasts(arm, (0.0, 1.0), (0.0, 1.0), ratios, **per_context)
        return speed.contingent_line(rows, {arm: "pass"}).get(arm)

    def test_contingent_rule_figures_are_the_registered_ones(self):
        self.assertEqual(speed.CONTINGENT_LINE, {
            "applies_when_original_nuewframe_is": "fail",
            "guard_over_other_at_most": 1.10,
            "quantiles": ["median", "p95"],
            "a_miss_fails": ["baseline", "sysprims", "processkit"],
            "a_miss_is_a_finding": ["nuewframe"],
            "original_verdict_pass": ["control", "baseline", "sysprims", "processkit"],
            "release_sessions_at_least": 2})

    def test_limit_is_inclusive_and_each_state_reads_its_own_bound(self):
        self.assertEqual(speed.ratio_state([0.50, 1.10]), "within")
        self.assertEqual(speed.ratio_state([0.50, 1.1001]), "unresolved")
        self.assertEqual(speed.ratio_state([1.10, 9.0]), "unresolved")
        self.assertEqual(speed.ratio_state([1.1001, 9.0]), "miss")

    def test_condition_is_the_same_for_every_comparison_program(self):
        for ratios, expected in ((WITHIN, "within"), (EDGE, "unresolved"), (BEYOND, "miss")):
            self.assertEqual({arm: self.state(arm, ratios) for arm in self.PROGRAMS},
                             dict.fromkeys(self.PROGRAMS, expected))

    def test_condition_holds_only_in_both_contexts_and_both_quantiles(self):
        median_miss, p95_miss = ((1.12, 1.20), (0.9, 1.0)), ((0.9, 1.0), (1.12, 1.20))
        for context in speed.CONTEXTS:
            for ratios in (median_miss, p95_miss):
                self.assertEqual(self.state("nuewframe", WITHIN, **{context: ratios}), "miss")
                self.assertEqual(self.state("baseline", WITHIN, **{context: ratios}), "miss")
            self.assertEqual(self.state("sysprims", WITHIN, **{context: EDGE}), "unresolved")

    def test_a_demonstrated_miss_outranks_an_unresolved_quantile(self):
        self.assertEqual(self.state("processkit", EDGE, NO_WINDOW=BEYOND), "miss")

    def test_only_comparison_programs_with_an_original_verdict_are_judged(self):
        rows = contrasts("nuewframe", (1.0, 2.0), (6.0, 9.0)) + contrasts("noconsole", (0.0, 1.0), (0.0, 1.0))
        self.assertEqual(speed.contingent_line(rows, {}), {})
        self.assertEqual(speed.contingent_line(rows, {"nuewframe": "fail", "noconsole": "pass"}),
                         {"nuewframe": "within"})
        self.assertEqual(speed.contingent_line(contrasts("baseline", (-0.1, 0.1), (0.0, 1.0)), {"control": "pass"}), {})

    def test_a_session_saved_without_ratio_intervals_has_no_state(self):
        rows = contrasts("nuewframe", (1.0, 2.0), (6.0, 9.0))
        del rows[0]["simultaneous_95_ratio"]
        self.assertEqual(speed.contingent_line(rows, {"nuewframe": "fail"}), {})


class ContingentSetTests(unittest.TestCase):
    """The contingent verdict of a whole set, and how it reads in each case."""

    def test_not_applied_when_every_release_session_meets_the_original_budget(self):
        result = speed.contingent_set([control(), release("release-1", nuewframe_p95=(3.0, 6.0)),
                                       release("release-2", nuewframe_p95=(4.9, 6.0)), rivals()])
        self.assertEqual(result["original_nuewframe"], {"release-1": "pass", "release-2": "pass"})
        self.assertFalse(result["applied"])
        self.assertEqual((result["verdict"], result["findings"]), ("not applied", []))

    def test_shipping_guard_alone_never_applies_the_rule(self):
        # The control session judges the shipping guard against Nuewframe; that is not a release session.
        failing_control = session("control", RELEASE, contrasts("baseline", (-0.1, 0.1), (-0.5, 0.5))
                                  + contrasts("nuewframe", (3.5, 4.0), (9.0, 12.0), BEYOND), control=True)
        result = speed.contingent_set([failing_control, release("release-1", nuewframe_p95=(3.0, 6.0)),
                                       release("release-2", nuewframe_p95=(3.0, 6.0)), rivals()])
        self.assertEqual(result["verdict"], "not applied")

    def test_within_every_program_passes_and_the_original_failure_stands(self):
        sessions = [control(), release("release-1", nuewframe_ratios=WITHIN),
                    release("release-2", nuewframe_ratios=WITHIN), rivals()]
        result = speed.contingent_set(sessions)
        self.assertEqual(result["original_nuewframe"], {"release-1": "fail", "release-2": "fail"})
        self.assertEqual((result["verdict"], result["reasons"], result["findings"]), ("pass", [], []))

    def test_a_miss_against_nuewframe_is_a_finding_and_not_a_failure(self):
        result = speed.contingent_set(full_set())
        self.assertTrue(result["applied"])
        self.assertEqual(result["verdict"], "pass with finding")
        self.assertEqual(result["reasons"], [])
        self.assertEqual(result["findings"], [f"release-1: {FINDING}", f"release-2: {FINDING}"])

    def test_a_median_miss_against_nuewframe_is_a_finding_too(self):
        result = speed.contingent_set(full_set(nuewframe_ratios=((1.20, 1.30), (0.9, 1.0))))
        self.assertEqual(result["verdict"], "pass with finding")

    def test_an_unresolved_nuewframe_ratio_is_a_finding_and_never_voids(self):
        sessions = [control(), release("release-1", nuewframe_ratios=EDGE),
                    release("release-2", nuewframe_ratios=WITHIN), rivals()]
        result = speed.contingent_set(sessions)
        self.assertEqual(result["verdict"], "pass with finding")
        self.assertEqual(result["findings"], [f"release-1: {UNSHOWN} nuewframe"])

    def test_one_failing_release_session_applies_the_rule_to_the_whole_set(self):
        result = speed.contingent_set([control(), release("release-1"),
                                       release("release-2", nuewframe_p95=(3.0, 6.0)), rivals()])
        self.assertEqual(result["original_nuewframe"], {"release-1": "fail", "release-2": "pass"})
        self.assertEqual(result["verdict"], "pass with finding")
        self.assertEqual(len(result["findings"]), 2)

    def test_a_miss_against_the_shipping_guard_fails_the_release(self):
        result = speed.contingent_set(full_set(baseline_ratios=BEYOND))
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result["reasons"], ["release-1: the guard is demonstrably more than 10% above baseline"])
        self.assertEqual(len(result["findings"]), 2)

    def test_a_miss_against_a_rival_that_accepts_cleanup_fails_the_release(self):
        for arm in ("sysprims", "processkit"):
            sessions = [control(), release("release-1"), release("release-2"), rivals(**{f"{arm}_ratios": BEYOND})]
            result = speed.contingent_set(sessions)
            self.assertEqual(result["verdict"], "fail")
            self.assertEqual(result["reasons"], [f"rivals: the guard is demonstrably more than 10% above {arm}"])

    def test_an_unresolved_like_for_like_ratio_voids_the_set(self):
        cases = [full_set(baseline_ratios=EDGE),
                 [control(), release("release-1"), release("release-2"), rivals(sysprims_ratios=EDGE)]]
        for sessions, arm in zip(cases, ("baseline", "sysprims")):
            result = speed.contingent_set(sessions)
            self.assertEqual(result["verdict"], "void")
            self.assertIn(f"{UNSHOWN} {arm}", result["reasons"][0])

    def test_an_original_failure_against_a_like_for_like_program_still_fails(self):
        regression = speed.contingent_set(full_set(baseline_median=(0.1, 0.6)))
        self.assertEqual((regression["verdict"], regression["reasons"]),
                         ("fail", ["release-1: the original baseline verdict is fail"]))
        not_beaten = speed.contingent_set([control(), release("release-1"), release("release-2"),
                                           rivals(sysprims_median=(-1.0, 0.2))])
        self.assertEqual((not_beaten["verdict"], not_beaten["reasons"]),
                         ("fail", ["rivals: the original sysprims verdict is fail"]))

    def test_failed_control_voids_the_set_whatever_else_holds(self):
        for release_options in ({}, {"baseline_ratios": BEYOND}):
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
        result = speed.contingent_set([control(), release("release-1", baseline_ratios=BEYOND)])
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result["reasons"][0], "release-1: the guard is demonstrably more than 10% above baseline")

    def test_descriptive_sessions_are_not_judged(self):
        battery = release("battery-release", descriptive=True)
        self.assertEqual(speed.contingent_set([battery])["verdict"], "not applied")
        result = speed.contingent_set(full_set() + [battery])
        self.assertEqual(result["verdict"], "pass with finding")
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

    def test_record_prints_both_verdicts_and_the_finding_side_by_side(self):
        text = "\n".join(room._set_section(full_set()))
        self.assertIn("## Verdicts of this set", text)
        self.assertIn('| release-1 | guard, baseline, nuewframe | {"baseline": "pass", "nuewframe": "fail"} | '
                      '{"baseline": "within", "nuewframe": "miss"} |', text)
        self.assertIn("| control | guard, baseline, nuewframe (identical-build control) |", text)
        self.assertIn("- Nuewframe budget under the registered rule (verdict of record): "
                      "not met in release-1, release-2.", text)
        self.assertIn("- Contingent rule for 1.x: pass with finding.", text)
        self.assertIn("- Finding against Nuewframe, disclosed and not a release failure:\n"
                      f"  - release-1: {FINDING}.\n  - release-2: {FINDING}.", text)
        self.assertIn("| release-1 | nuewframe | DETACHED | p95 | 1.225 | [1.150, 1.300] | miss | finding, not a failure |", text)
        self.assertIn("| release-2 | nuewframe | NO_WINDOW | median | 1.045 | [1.030, 1.060] | within | "
                      "finding, not a failure |", text)
        self.assertIn("| release-1 | baseline | DETACHED | p95 | 0.980 | [0.880, 1.080] | within | "
                      "release failure |", text)
        self.assertIn("| rivals | sysprims | NO_WINDOW | median | 0.960 | [0.900, 1.020] | within | "
                      "release failure |", text)
        self.assertNotIn("| control | nuewframe |", text)
        self.assertIn("does not meet the original Nuewframe budget, and that verdict stands", text)
        self.assertIn("the release is not failed", text)
        self.assertIn("no session in this record prices a guarantee", text)
        self.assertLess(text.index("Nuewframe budget under the registered rule"),
                        text.index("Contingent rule for 1.x: pass with finding"))

    def test_record_states_a_pass_within_every_program(self):
        sessions = [control(), release("release-1", nuewframe_ratios=WITHIN),
                    release("release-2", nuewframe_ratios=WITHIN), rivals()]
        text = "\n".join(room._set_section(sessions))
        self.assertIn("- Contingent rule for 1.x: pass.", text)
        self.assertNotIn("Finding against Nuewframe", text)
        self.assertIn("within 10% of those of every comparison program, Nuewframe included", text)
        self.assertIn("that verdict stands", text)

    def test_record_states_a_release_failure_against_a_like_for_like_program(self):
        text = "\n".join(room._set_section(full_set(baseline_ratios=BEYOND)))
        self.assertIn("- Contingent rule for 1.x: fail.", text)
        self.assertIn("  - release-1: the guard is demonstrably more than 10% above baseline.", text)
        self.assertIn("| release-1 | baseline | DETACHED | p95 | 1.225 | [1.150, 1.300] | miss | "
                      "release failure |", text)
        self.assertIn("the release fails as well", text)
        self.assertNotIn("the release is not failed", text)

    def test_record_names_what_must_be_run_again(self):
        text = "\n".join(room._set_section([control(), release("release-1"), rivals()]))
        self.assertIn("- Contingent rule for 1.x: void.", text)
        self.assertIn("  - the set holds 1 release sessions and the rule needs 2.", text)
        self.assertIn("cannot be judged on this set until the sessions named above are run again", text)

    def test_record_reports_not_applied_without_the_ratio_table(self):
        sessions = [control(), release("release-1", nuewframe_p95=(3.0, 6.0)),
                    release("release-2", nuewframe_p95=(3.0, 6.0)), rivals(),
                    release("battery-release", descriptive=True)]
        text = "\n".join(room._set_section(sessions))
        self.assertIn("met in every release session (release-1, release-2).", text)
        self.assertIn("- Contingent rule for 1.x: not applied, because no release session fails the original "
                      "Nuewframe budget.", text)
        self.assertIn("| battery-release | guard, baseline, nuewframe | descriptive, no verdict | "
                      "descriptive, no verdict |", text)
        self.assertNotIn("Guard over each comparison program", text)

    def test_record_of_a_replayed_set_carries_both_verdicts(self):
        # A synthetic set: the candidate is 1 ms above Nuewframe at the median and has a slow
        # fifth of blocks, so it misses the original budget at the tail and is more than 10%
        # above Nuewframe at p95. The shipping guard and both rivals that accept cleanup are
        # slower than the candidate, with the same slow fifth.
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
        self.assertIn("- Contingent rule for 1.x: pass with finding.", text)
        self.assertIn(f"  - release-2: {FINDING}.", text)
        self.assertEqual(text.count("| miss | finding, not a failure |"), 4)
        self.assertEqual(text.count("| within | release failure |"), 16)
        self.assertEqual(text.count("- Replay: reproduces the saved summary"), 4)
        self.assertIn('- Release rule: {"baseline": "pass", "nuewframe": "fail"}\n'
                      '- Contingent rule for 1.x, guard within 10% of each program in this session: '
                      '{"baseline": "within", "nuewframe": "miss"}', text)
        self.assertEqual(manifest["README.md"], digest)


if __name__ == "__main__":
    unittest.main()
