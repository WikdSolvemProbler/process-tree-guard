<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# fixtures

## Contents

- [fixtures](#fixtures)
- [Files](#files)

This folder holds the fixture data of the suite. A fixture is data that a test reads as given. The exact state of the data is part of the test condition.

**Belongs here:** The environment fixture set, and the recorded data of the same kind.

**Does not belong here:** Code. Code that reads a fixture lives with the case or the test that reads it.

[↑ Back to Contents](#contents)

## Files

| File | Subject | Read by |
|---|---|---|
| `env-fixtures.json` | The named environment shapes of case l: the empty block, an empty value, an equals sign in a value, drive entries, duplicate names that differ in case, Unicode and mixed case names, the channel variable, and a 500-entry case. `battery/env_fixtures.py` generates the 500-entry case deterministically, the file carries it verbatim, and a suite test asserts that the two agree. | `battery/env_fixtures.py`, `test_battery_cases.py` |
| `scanner-corpus-summary.json` | The recorded summary of the seeded corpus of the scanner differential: the seed, the number of cases, the case count of each category, the largest payload, the digest of the payloads, the tallies of the reference verdicts and the number of guard-side comparisons for each Windows run. | `test_scanner_differential.py` |
| `battery-linux-source-audit.json` | The recorded result of the battery's source audits on the Linux tier, one report for each case. | `test_battery_cases.py` |

The scanner summary and the audit record are held to the data they describe. The suite regenerates the corpus and re-runs the audits, and it fails when a recorded field differs, so a fixture cannot drift from its source.

**Next:** The [battery folder](../battery/README.md) states the cases that read these fixtures.

[↑ Back to Contents](#contents)
