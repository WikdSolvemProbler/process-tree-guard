<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# benchmark

This folder holds the Windows release benchmark tools. Measurement output is written to a folder named on the command line, never here.

The [benchmark specification](../../SPEC_Benchmark.md) records the evaluation contract, review requirements and freeze gate.

- `windows_release_speed.py` runs one ordered session of the short-command relay comparison, and replays a saved session with `--replay DIRECTORY`. Run collection under `campaign/windows_slot_job.py --run SECONDS`.
- `windows_release_battery.py` runs the full set of sessions on one machine and writes its review record.
- `windows_data_room.py` assembles the review record for a set of sessions, replaying each from its rows.
- `windows_relay_job.py` and `windows_relay_phases.py` observe and analyze the phases of one relay slot.
- `windows-release-config.json` is the base configuration of the runner: the argument templates, expected exit codes and child programs.
- `windows-release-inputs.json` pins the rival release archives and executables by SHA-256.
