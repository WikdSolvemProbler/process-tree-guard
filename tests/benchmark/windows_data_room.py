# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Assemble the review record for a set of Windows speed sessions.

Each session directory is replayed from its rows and must reproduce its saved summary.
The record holds an index (README.md) with every session's design, machine state, verdicts
and interval tables, and a manifest with the SHA-256 of every file it covers. Earlier
sessions can be included for comparison; they are copied and labelled exploratory.

The index opens with the verdicts of the set. The registered release rule is the verdict of
record. The contingent rule for 1.x (SPEC_Benchmark section 7) is printed beside it and is
applied only when a release session fails the original Nuewframe budget. It states the
guard's median and p95 as ratios to those of every comparison program.

    python -I tests/benchmark/windows_data_room.py --output ROOM SESSION... [--include DIR...]
"""

import argparse
import contextlib
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_release_speed as speed


def _replayed(directory):
    with contextlib.redirect_stdout(io.StringIO()):
        result = speed.replay(directory)
    return json.loads(json.dumps(result, allow_nan=False))


def _fmt(value, digits=2):
    return "" if value is None else f"{value:.{digits}f}"


def _interval_table(rows, unit):
    lines = [f"| Context | Other arm | Quantile | Guard minus other ({unit}) | Simultaneous 95% | Ratio | Direction |",
             "|---|---|---|---:|---|---:|---|"]
    for row in rows:
        low, high = row[f"simultaneous_95_{unit}"]
        lines.append(f"| {row['context']} | {row['rival']} | {row['quantile']} | "
                     f"{_fmt(row[f'guard_minus_rival_{unit}'], 3)} | [{_fmt(low, 3)}, {_fmt(high, 3)}] | "
                     f"{_fmt(row['guard_over_rival'], 3)} | {row['direction']} |")
    return lines


def _percent():
    return f"{(speed.CONTINGENT_LINE['guard_over_other_at_most'] - 1) * 100:.0f}%"


def _set_section(entries):
    """Both verdicts of the set, side by side: the registered rule first, as the verdict of
    record, and the contingent rule for 1.x beside it."""
    verdict = speed.contingent_set(entries)
    rule, percent = speed.CONTINGENT_LINE, _percent()
    lines = ["## Verdicts of this set", "",
             "The registered release rule is the verdict of record. The contingent rule for 1.x "
             "(SPEC_Benchmark.md, section 7) was registered before the final set of 1.0.0 was collected. "
             "It applies only when a release session fails the original Nuewframe budget, and it is "
             "printed beside the original verdict, never in its place. Its one condition is the same for "
             f"every comparison program: the guard's median and p95 are within {percent} of the other "
             "program's, by the simultaneous 95% interval of the ratio, in both launch contexts.", "",
             "| Session | Arms | Registered rule (verdict of record) | "
             f"Contingent rule for 1.x: guard within {percent} of each program |",
             "|---|---|---|---|"]
    for entry in entries:
        if entry["descriptive"]:
            original = conditions = "descriptive, no verdict"
        else:
            original = json.dumps(entry["finish_line"])
            conditions = json.dumps(verdict["conditions"][entry["name"]])
        arms = ", ".join(entry["arms"]) + (" (identical-build control)" if entry["control"] else "")
        lines.append(f"| {entry['name']} | {arms} | {original} | {conditions} |")
    states = verdict["original_nuewframe"]
    failed = [name for name, state in states.items() if state == "fail"]
    unjudged = [name for name, state in states.items() if state is None]
    if failed:
        budget = f"not met in {', '.join(failed)}"
    elif not states:
        budget = "no release session with a verdict in this set"
    elif unjudged:
        budget = f"no verdict in {', '.join(unjudged)}"
    else:
        budget = f"met in every release session ({', '.join(states)})"
    lines += ["", f"- Nuewframe budget under the registered rule (verdict of record): {budget}."]
    if not verdict["applied"]:
        return lines + ["- Contingent rule for 1.x: not applied, because no release session fails the "
                        "original Nuewframe budget.", ""]
    lines.append(f"- Contingent rule for 1.x: {verdict['verdict']}.")
    lines += [f"  - {reason}." for reason in verdict["reasons"]]
    if verdict["findings"]:
        lines.append("- Finding against Nuewframe, disclosed and not a release failure:")
        lines += [f"  - {finding}." for finding in verdict["findings"]]
    judged = (*rule["a_miss_fails"], *rule["a_miss_is_a_finding"])
    lines += ["", "Guard over each comparison program, as a ratio, against the limit of "
                  f"{rule['guard_over_other_at_most']:.2f}:", "",
              "| Session | Other program | Context | Quantile | Guard over other | Simultaneous 95% | State | "
              "Effect of a miss |",
              "|---|---|---|---|---:|---|---|---|"]
    for entry in entries:
        if entry["descriptive"] or entry["control"]:
            continue
        for row in entry["paired_intervals"]:
            interval = row.get("simultaneous_95_ratio")
            if row["rival"] not in judged or row["quantile"] not in rule["quantiles"] or interval is None:
                continue
            effect = "finding, not a failure" if row["rival"] in rule["a_miss_is_a_finding"] else "release failure"
            lines.append(f"| {entry['name']} | {row['rival']} | {row['context']} | {row['quantile']} | "
                         f"{_fmt(row['guard_over_rival'], 3)} | [{_fmt(interval[0], 3)}, {_fmt(interval[1], 3)}] | "
                         f"{speed.ratio_state(interval)} | {effect} |")
    stands = "The guard does not meet the original Nuewframe budget, and that verdict stands. "
    closing = {
        "pass": stands + f"Under the contingent rule its median and p95 are within {percent} of those of every "
                "comparison program, Nuewframe included.",
        "pass with finding": stands + "Under the contingent rule the release is not failed: the guard is within "
                f"{percent} of the shipping guard and of both alternatives that accept cleanup. Against Nuewframe "
                "it is not, and that is recorded above as a finding. The difference is attributed to the "
                "guarantees listed in SPEC_Benchmark.md, section 7, which the workload does not ask of Nuewframe "
                "and which the 1.x series keeps: confirmed cleanup of the whole Job, the console flush after a "
                "run that the guard ended, and self-hardening. That attribution is an analysis of the mechanisms "
                "named there: no session in this record prices a guarantee.",
        "fail": stands + "Under the contingent rule the release fails as well, for the reasons above: a miss "
                "against the shipping guard or against an alternative that accepts cleanup is not attributed "
                "to the guard's guarantees.",
        "void": stands + "The contingent rule cannot be judged on this set until the sessions named above are "
                "run again.",
    }[verdict["verdict"]]
    return lines + ["", closing, ""]


def _session_section(name, directory, relative, label):
    design = speed.get_json(directory / "design.json")
    saved = speed.get_json(directory / "summary.json") if (directory / "summary.json").exists() else None
    try:
        replayed = _replayed(directory)
        replay_note = "reproduces the saved summary" if replayed == saved else "DIFFERS from the saved summary"
    except (OSError, ValueError, KeyError) as error:
        replayed, replay_note = None, f"replay failed: {type(error).__name__}: {error}"
    summary = replayed or saved or {}
    machine = design.get("machine", {})
    forced = sum(count.get("post_endpoint_forced", 0) for count in summary.get("counts", []))
    lines = [f"## {name} ({label})", "",
             f"- Folder: `{relative}`",
             f"- Arms: {', '.join(design.get('arms', speed.ARMS))}; blocks per context: "
             f"{design.get('blocks_per_context', speed.LEGACY_BLOCKS)}; warmups: {design.get('warmup_blocks_per_context')}",
             f"- Descriptive only: {design.get('descriptive', False)}",
             f"- Subject commit: `{design.get('subject_commit')}`; controller commit: `{design.get('controller_commit')}`",
             f"- Power (AC line status): {machine.get('ac_line_status')}; affinity: {machine.get('affinity_mask')}; "
             f"driver priority: {design.get('driver_priority_class', machine.get('priority_class'))}; slot Job priority: "
             f"{design.get('slot_priority_class', 'not limited')}",
             f"- Fresh per-session copies: {'yes' if design.get('fresh_copies') else 'no'}",
             f"- Complete: {summary.get('complete')}; rows {summary.get('observed')}/{summary.get('scheduled')}; "
             f"forced drains after timing: {forced}",
             f"- Replay: {replay_note}",
             f"- Release rule: {json.dumps(summary.get('finish_line'))}"]
    entry = {"name": name, "arms": list(design.get("arms", speed.ARMS)),
             "control": bool(design.get("control", False)),
             "descriptive": bool(design.get("descriptive", False)),
             "complete": summary.get("complete") is True,
             "finish_line": summary.get("finish_line") or {},
             "paired_intervals": summary.get("paired_intervals") or []}
    if label == "registered design" and not entry["descriptive"]:
        conditions = speed.contingent_line(entry["paired_intervals"], entry["finish_line"])
        lines.append(f"- Contingent rule for 1.x, guard within {_percent()} of each program in this session: "
                     f"{json.dumps(conditions)}")
    lines += ["", "Images (SHA-256):", ""]
    for arm, image in sorted(design.get("images", {}).items()):
        lines.append(f"- {arm}: `{image['sha256']}` ({image['bytes']} bytes)")
    lines += ["", "| Context | Arm | n | Elapsed median (ms) | Elapsed p95 (ms) | Wrapper median (ms) | "
                  "Wrapper p95 (ms) | Cycles median (M) | Cycles p95 (M) |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for cell in summary.get("cells", []):
        lines.append(f"| {cell['context']} | {cell['arm']} | {cell['n']} | {_fmt(cell.get('elapsed_median_ms'))} | "
                     f"{_fmt(cell.get('elapsed_p95_ms'))} | {_fmt(cell.get('launch_wait_median_ms'))} | "
                     f"{_fmt(cell.get('launch_wait_p95_ms'))} | {_fmt(cell.get('cycles_median_megacycles'), 3)} | "
                     f"{_fmt(cell.get('cycles_p95_megacycles'), 3)} |")
    if summary.get("paired_intervals"):
        lines += ["", "Paired elapsed intervals:", "", *_interval_table(summary["paired_intervals"], "ms")]
    if summary.get("secondary_cycle_intervals"):
        lines += ["", "Paired processor cycle intervals (secondary, reported only):", "",
                  *_interval_table(summary["secondary_cycle_intervals"], "megacycles")]
    return lines + [""], entry


def build(output, sessions, include=(), notes=None):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    copied = []
    for directory in include:
        directory = Path(directory)
        target = output / "exploratory" / directory.name
        shutil.copytree(directory, target)
        copied.append(target)
    lines = ["# Windows speed sessions: review record", "",
             "Every session below was replayed from its saved rows. Release sessions are listed first; "
             "sessions under exploratory/ predate the registered design and carry no verdict.", ""]
    if notes:
        lines += [Path(notes).read_text(encoding="utf-8").rstrip(), ""]
    covered, sections, entries = [], [], []
    sessions = list(map(Path, sessions))
    names = [directory.name for directory in sessions]
    for directory in sessions:
        relative = Path(__import__("os").path.relpath(directory, output)).as_posix()
        # Two sessions with one folder name are told apart by their paths.
        name = directory.name if names.count(directory.name) == 1 else relative
        section, entry = _session_section(name, directory, relative, "registered design")
        sections += section
        entries.append(entry)
        covered.append(directory)
    for directory in copied:
        # Exploratory sessions carry no verdict and take no part in the verdicts of the set.
        sections += _session_section(directory.name, directory, directory.relative_to(output).as_posix(),
                                     "exploratory")[0]
        covered.append(directory)
    lines += _set_section(entries) + sections
    (output / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    manifest = {}
    for directory in covered:
        for path in sorted(p for p in directory.rglob("*") if p.is_file()):
            key = Path(__import__("os").path.relpath(path, output)).as_posix()
            manifest[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest["README.md"] = hashlib.sha256((output / "README.md").read_bytes()).hexdigest()
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return output / "README.md"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--include", type=Path, nargs="*", default=[], help="earlier sessions, labelled exploratory")
    parser.add_argument("--notes", type=Path, help="text placed above the sessions")
    parser.add_argument("sessions", type=Path, nargs="*")
    args = parser.parse_args()
    print(build(args.output, args.sessions, args.include, args.notes))


if __name__ == "__main__":
    main()
