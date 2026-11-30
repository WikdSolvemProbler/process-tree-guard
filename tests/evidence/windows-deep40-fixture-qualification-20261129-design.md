# Prospective deep-40 fixture qualification

This is a fixed eight-slot Windows fixture-qualification run. It addresses incomplete presentation in the published [q307 campaign](windows-current-competitors-q307-20261129-summary.json). In q307, one DETACHED guard slot recorded native exit 124 and only 35 of the required 40 distinct level PIDs. The published observations cannot determine why the other five were not recorded.

Use the exact four q307 executables, original TestKit fixture and survivor checker, and current canonical Windows campaign runner at `9b799f8`. Run one deep-40 slot for each arm and each launch context, in this fixed order:

| Slot | Arm | Context |
| --- | --- | --- |
| 1 | processkit | `NO_WINDOW` |
| 2 | guard | `DETACHED` |
| 3 | nuewframe | `NO_WINDOW` |
| 4 | sysprims | `DETACHED` |
| 5 | sysprims | `NO_WINDOW` |
| 6 | nuewframe | `DETACHED` |
| 7 | guard | `NO_WINDOW` |
| 8 | processkit | `DETACHED` |

Each subject gets the same predeclared five-second timeout. The fixture remains `deep 1 40 <marker-directory> 30`. The slot, survivor checker and Job drain bounds remain 30, 10 and five seconds respectively, inside one 420-second whole-tree guard. Launch contexts, quiet policy, affinity mask `0xf000`, working directory, and elapsed endpoints follow the existing runner. All slots use its atomic per-slot Windows Job. There is no load or free-memory admission check. One existing TestKit carrier starts the cohort directly on a private, nonvisible window station. The driver verifies that station before its first launch intent. No PowerShell runs on the private station. The fixture caps its child at 120 seconds and can spend up to five more waiting for that child to exit. The ordinary carrier independently waits up to 125 seconds for the fixture process. That wait can run out before the fixture reports an exit. The outer 420-second guard then retains tree-cleanup responsibility. The standard console launch flags for each arm stay unchanged. The private station and its cap are part of this cohort’s context.

The scale route sends standard input, output and error to NUL. No scale stream files are expected. The existing survivor probe checks published numeric PIDs before the outer drain; its aggregate result is not proof of every original process generation.

A fully presented tree requires all 40 distinct level PIDs under the existing scale predicate. Survivor probing and exit classification retain the old rules. Record every attempted slot and its returned row, and stop if Job cleanup is unconfirmed. A short count remains invalid for full-tree qualification. Forced outer cleanup remains separate from the original in-path survivor observation. There are no warmups, retries, replacements, exclusions, pricing slots, or adaptive deadlines. If the station cap interrupts the run, keep the recorded prefix and mark the remaining slots unattempted. The prior design was withheld before execution because quiet behavior of the real rival children had not been established.

This run can qualify presentation of the changed five-second workload for the actual slots. With one slot per cell, it supplies no performance comparison or reliability estimate. It cannot replace q307 rows, settle the manual check, or change the original campaign verdict.
