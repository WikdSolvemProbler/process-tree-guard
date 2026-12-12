# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Assemble the review record for a set of Windows speed sessions.

Each session directory is replayed from its rows and must reproduce its saved summary.
The record holds an index (README.md) with every session's design, machine state, verdicts
and interval tables, and a manifest with the SHA-256 of every file it covers. Earlier
sessions can be included for comparison; they are copied and labelled exploratory.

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
             f"- Release rule: {json.dumps(summary.get('finish_line'))}", "",
             "Images (SHA-256):", ""]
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
    return lines + [""]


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
    covered = []
    for directory in map(Path, sessions):
        relative = Path(__import__("os").path.relpath(directory, output)).as_posix()
        lines += _session_section(directory.name, directory, relative, "registered design")
        covered.append(directory)
    for directory in copied:
        lines += _session_section(directory.name, directory, directory.relative_to(output).as_posix(),
                                  "exploratory")
        covered.append(directory)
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
